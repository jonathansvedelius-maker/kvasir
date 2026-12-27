// Files dropped on the window. Blood 0.0.25 has no event for this on Windows.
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
