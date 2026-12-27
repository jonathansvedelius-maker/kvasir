// What Blood 0.0.25 has no call for on Windows: dropped files, the list of fonts and default apps.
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

static BOOL CALLBACK accept_files(HWND hwnd, LPARAM found) {
    if (IsWindowVisible(hwnd)) {
        DragAcceptFiles(hwnd, TRUE);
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
