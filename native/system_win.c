// What Blood 0.0.25 has no call for on Windows: dropped files, files from a second start of the app,
// the list of fonts, default apps and how Windows is set.
#include <windows.h>
#include <shellapi.h>
#include <stdint.h>
#include <string.h>

#define MAX_WAITING 64
#define MAX_PATH_UNITS 32768

static wchar_t *g_files[MAX_WAITING];
static unsigned g_count;

// WM_DROPFILES is a posted message, so a hook on this thread's queue sees it before the window does.
static LRESULT CALLBACK on_message(int code, WPARAM wp, LPARAM lp) {
    MSG *m = (MSG *)lp;
    if (code == HC_ACTION && wp == PM_REMOVE && m->message == WM_DROPFILES) {
        HDROP drop = (HDROP)m->wParam;
        UINT n = DragQueryFileW(drop, 0xFFFFFFFFu, NULL, 0);
        for (UINT i = 0; i < n && g_count < MAX_WAITING; i++) {
            UINT len = DragQueryFileW(drop, i, NULL, 0);
            if (len == 0 || len >= MAX_PATH_UNITS) continue;
            wchar_t *s = HeapAlloc(GetProcessHeap(), 0, (len + 1) * sizeof(wchar_t));
            if (!s) break;
            DragQueryFileW(drop, i, s, len + 1);
            g_files[g_count++] = s;
        }
        DragFinish(drop);
        m->message = WM_NULL;
    }
    return CallNextHookEx(NULL, code, wp, lp);
}

// ---- One window for all files

#define HAND_OVER 0x4B564152u
#define MAX_HANDED (MAX_PATH_UNITS * 4)

static wchar_t g_scope[64];
static HWND g_window;
static WNDPROC g_before;

// A window takes files only from a start with the same settings folder.
static void set_scope(const uint8_t *home, size_t n) {
    uint64_t h = 14695981039346656037ull;
    for (size_t i = 0; i < n; i++) h = (h ^ home[i]) * 1099511628211ull;
    wsprintfW(g_scope, L"Kvasir.%08x%08x", (unsigned)(h >> 32), (unsigned)h);
}

static LRESULT CALLBACK on_window(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg == WM_COPYDATA) {
        const COPYDATASTRUCT *c = (const COPYDATASTRUCT *)lp;
        if (c && c->dwData == HAND_OVER) {
            if (!c->lpData || c->cbData == 0 || c->cbData > MAX_HANDED * sizeof(wchar_t) || c->cbData % sizeof(wchar_t)) return 0;
            const wchar_t *s = (const wchar_t *)c->lpData;
            size_t n = c->cbData / sizeof(wchar_t), from = 0;
            unsigned before = g_count;
            // All files or none. After a no, the other start opens them in a window of its own.
            int ok = s[n - 1] == 0;
            for (size_t i = 0; ok && i < n; i++) {
                if (s[i] != 0) continue;
                size_t len = i - from;
                wchar_t *copy = NULL;
                if (len > 0 && len < MAX_PATH_UNITS && g_count < MAX_WAITING) copy = HeapAlloc(GetProcessHeap(), 0, (len + 1) * sizeof(wchar_t));
                if (copy) {
                    memcpy(copy, s + from, (len + 1) * sizeof(wchar_t));
                    g_files[g_count++] = copy;
                } else ok = 0;
                from = i + 1;
            }
            if (!ok) {
                while (g_count > before) HeapFree(GetProcessHeap(), 0, g_files[--g_count]);
                return 0;
            }
            if (IsIconic(hwnd)) ShowWindow(hwnd, SW_RESTORE);
            SetForegroundWindow(hwnd);
            return 1;
        }
    }
    return CallWindowProcW(g_before, hwnd, msg, wp, lp);
}

static BOOL CALLBACK find_open(HWND hwnd, LPARAM found) {
    if (!GetPropW(hwnd, g_scope)) return TRUE;
    *(HWND *)found = hwnd;
    return FALSE;
}

// Gives the files to an open window and returns 1 when it took them. The first start holds a mutex until it
// ends, so that several files opened at the same time wait for its window instead of making one each.
uint64_t kvasir_hand_over(const uint8_t *home, size_t home_n, const uint8_t *files, size_t files_n) {
    set_scope(home, home_n);
    int first = CreateMutexW(NULL, FALSE, g_scope) != NULL && GetLastError() != ERROR_ALREADY_EXISTS;
    if (first || files_n == 0 || files_n > MAX_HANDED) return 0;
    HWND to = NULL;
    for (int i = 0; i < 60 && !to; i++) {
        EnumWindows(find_open, (LPARAM)&to);
        if (!to) Sleep(50);
    }
    if (!to) return 0;
    wchar_t *all = HeapAlloc(GetProcessHeap(), 0, MAX_HANDED * sizeof(wchar_t));
    char *line = HeapAlloc(GetProcessHeap(), 0, files_n + 1);
    wchar_t *wide = HeapAlloc(GetProcessHeap(), 0, MAX_PATH_UNITS * sizeof(wchar_t));
    size_t used = 0, from = 0;
    int ok = all && line && wide;
    // The other window has its own working folder, so every path is made whole here.
    for (size_t i = 0; ok && i <= files_n; i++) {
        if (i < files_n && files[i] != '\n') continue;
        size_t len = i - from;
        if (len > 0) {
            memcpy(line, files + from, len);
            line[len] = 0;
            int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, line, -1, wide, MAX_PATH_UNITS);
            DWORD room = (DWORD)(MAX_HANDED - used);
            DWORD got = n > 1 ? GetFullPathNameW(wide, room, all + used, NULL) : 0;
            if (got == 0 || got >= room) ok = 0;
            else used += got + 1;
        }
        from = i + 1;
    }
    DWORD_PTR taken = 0;
    if (ok && used > 0) {
        DWORD pid = 0;
        GetWindowThreadProcessId(to, &pid);
        // This start has the right to come to the front, and passes it on.
        AllowSetForegroundWindow(pid);
        COPYDATASTRUCT c = { HAND_OVER, (DWORD)(used * sizeof(wchar_t)), all };
        if (!SendMessageTimeoutW(to, WM_COPYDATA, 0, (LPARAM)&c, SMTO_ABORTIFHUNG, 3000, &taken)) taken = 0;
    }
    if (all) HeapFree(GetProcessHeap(), 0, all);
    if (line) HeapFree(GetProcessHeap(), 0, line);
    if (wide) HeapFree(GetProcessHeap(), 0, wide);
    return taken == 1;
}

// How Windows is set: 1 for dark apps, 2 for no animations, and 4 when the window is minimised.
uint64_t kvasir_system(void) {
    uint64_t flags = 0;
    DWORD light = 1, size = sizeof(light);
    if (RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize", L"AppsUseLightTheme", RRF_RT_REG_DWORD, NULL, &light, &size) == ERROR_SUCCESS && light == 0) flags |= 1;
    BOOL moves = TRUE;
    if (SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, &moves, 0) && !moves) flags |= 2;
    if (g_window && IsIconic(g_window)) flags |= 4;
    return flags;
}

static BOOL CALLBACK accept_files(HWND hwnd, LPARAM found) {
    if (IsWindowVisible(hwnd)) {
        DragAcceptFiles(hwnd, TRUE);
        if (!g_window) {
            g_window = hwnd;
            g_before = (WNDPROC)SetWindowLongPtrW(hwnd, GWLP_WNDPROC, (LONG_PTR)on_window);
            if (g_before && g_scope[0]) SetPropW(hwnd, g_scope, (HANDLE)1);
        }
        *(uint64_t *)found = 1;
    }
    return TRUE;
}

// Stage 1 runs after the window has opened.
uint64_t kvasir_watch_files(uint64_t stage) {
    if (stage != 1) return 1;
    uint64_t found = 0;
    if (!SetWindowsHookExW(WH_GETMESSAGE, on_message, NULL, GetCurrentThreadId())) return 0;
    EnumThreadWindows(GetCurrentThreadId(), accept_files, (LPARAM)&found);
    return found;
}

// Copies the next path as UTF-8 and returns its length, or 0 when there is none.
uint64_t kvasir_next_file(uint8_t *out, size_t cap) {
    while (g_count > 0) {
        wchar_t *s = g_files[0];
        g_count--;
        memmove(g_files, g_files + 1, g_count * sizeof(g_files[0]));
        int n = WideCharToMultiByte(CP_UTF8, 0, s, -1, NULL, 0, NULL, NULL);
        // The count includes the final zero, which is not part of the path.
        int ok = n > 1 && (size_t)n <= cap && WideCharToMultiByte(CP_UTF8, 0, s, -1, (char *)out, n, NULL, NULL) == n;
        HeapFree(GetProcessHeap(), 0, s);
        if (ok) return (uint64_t)n - 1;
    }
    return 0;
}

struct names {
    uint8_t *out;
    size_t cap;
    size_t used;
};

static int CALLBACK add_font(const LOGFONTW *f, const TEXTMETRICW *m, DWORD type, LPARAM p) {
    (void)m;
    struct names *n = (struct names *)p;
    // Names with @ are for vertical text. Raster fonts cannot be drawn by DirectWrite.
    if ((f->lfPitchAndFamily & 3) != FIXED_PITCH || type == RASTER_FONTTYPE) return 1;
    if (f->lfFaceName[0] == L'@' || f->lfCharSet == SYMBOL_CHARSET) return 1;
    char name[LF_FACESIZE * 4];
    int len = WideCharToMultiByte(CP_UTF8, 0, f->lfFaceName, -1, name, sizeof(name), NULL, NULL);
    if (len < 2 || n->used + (size_t)len > n->cap) return 1;
    name[len - 1] = '\n';
    memcpy(n->out + n->used, name, (size_t)len);
    n->used += (size_t)len;
    return 1;
}

// Writes the names of the installed fonts with fixed width, one on each line, and returns the length.
// A name can come more than once.
uint64_t kvasir_fonts(uint8_t *out, size_t cap) {
    struct names n = { out, cap, 0 };
    LOGFONTW all = { .lfCharSet = DEFAULT_CHARSET };
    HDC dc = GetDC(NULL);
    if (!dc) return 0;
    EnumFontFamiliesExW(dc, &all, add_font, (LPARAM)&n, 0);
    ReleaseDC(NULL, dc);
    return n.used;
}

// Opens Kvasir's page among the default apps in Settings. Windows lets only the person make the choice.
// Returns 2 when the page opened, 3 when the installer has not registered the app, and 6 on failure.
uint64_t kvasir_make_default(uint64_t start) {
    static uint64_t result;
    if (!start) return result;
    if (RegGetValueW(HKEY_CURRENT_USER, L"Software\\RegisteredApplications", L"Kvasir", RRF_RT_REG_SZ, NULL, NULL, NULL) != ERROR_SUCCESS) return result = 3;
    // Older versions of Windows ignore the name and show the whole list.
    HINSTANCE r = ShellExecuteW(NULL, L"open", L"ms-settings:defaultapps?registeredAppUser=Kvasir", NULL, NULL, SW_SHOWNORMAL);
    return result = (INT_PTR)r > 32 ? 2 : 6;
}
