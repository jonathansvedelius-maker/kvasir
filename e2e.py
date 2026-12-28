"""End-to-end check of the built program on Windows, with made-up files only.

    python e2e.py path/to/kvasir.exe [folder for screenshots]

Messages are posted to the test window alone. The windows open on a desktop of their own, which is
never shown, so they do not disturb the person at the computer, whose keys do not reach them either.
"""
import ctypes, json, os, struct, subprocess, sys, tempfile, time, zlib
from ctypes import wintypes as w

u, g, k = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.kernel32
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
for fn, args, res in [
    (u.PostMessageW, [w.HWND, w.UINT, w.WPARAM, w.LPARAM], w.BOOL), (u.GetWindowDC, [w.HWND], w.HDC),
    (g.CreateCompatibleDC, [w.HDC], w.HDC), (g.CreateCompatibleBitmap, [w.HDC, ctypes.c_int, ctypes.c_int], w.HBITMAP),
    (g.SelectObject, [w.HDC, w.HGDIOBJ], w.HGDIOBJ), (u.PrintWindow, [w.HWND, w.HDC, w.UINT], w.BOOL),
    (g.GetDIBits, [w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT], ctypes.c_int),
    (g.GetPixel, [w.HDC, ctypes.c_int, ctypes.c_int], w.DWORD), (g.DeleteObject, [w.HGDIOBJ], w.BOOL), (g.DeleteDC, [w.HDC], w.BOOL), (u.ReleaseDC, [w.HWND, w.HDC], ctypes.c_int),
    (k.OpenProcess, [w.DWORD, w.BOOL, w.DWORD], w.HANDLE), (k.GetProcessTimes, [w.HANDLE] + [ctypes.c_void_p] * 4, w.BOOL),
]:
    fn.argtypes, fn.restype = args, res


def hidden():
    """Runs this test again on a desktop that is never shown, and returns its exit code."""
    names = "cb reserved desktop title x y w h xc yc fill flags show cb2 reserved2 stdin stdout stderr".split()
    kinds = [w.DWORD] + [w.LPWSTR] * 3 + [w.DWORD] * 8 + [w.WORD] * 2 + [ctypes.c_void_p] + [w.HANDLE] * 3
    Start = type("Start", (ctypes.Structure,), {"_fields_": list(zip(names, kinds))})
    u.CreateDesktopW.argtypes = [w.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, w.DWORD, w.DWORD, ctypes.c_void_p]
    u.CreateDesktopW.restype = k.GetStdHandle.restype = w.HANDLE
    k.SetHandleInformation.argtypes = k.WaitForSingleObject.argtypes = None
    name = "kvasir-test-%d" % os.getpid()
    if not u.CreateDesktopW(name, None, None, 0, 0x10000000, None):
        raise SystemExit("FAIL: no hidden desktop")
    std = [w.HANDLE(k.GetStdHandle(n)) for n in (-10, -11, -12)]
    for h in std:
        k.SetHandleInformation(h, 1, 1)
    start = Start(cb=ctypes.sizeof(Start), desktop=name, flags=0x100, stdin=std[0], stdout=std[1], stderr=std[2])
    made = (w.HANDLE * 3)()
    line = ctypes.create_unicode_buffer(subprocess.list2cmdline([sys.executable] + sys.argv))
    env = dict(os.environ, KVASIR_HIDDEN="1")
    block = ctypes.create_unicode_buffer("".join("%s=%s\0" % x for x in sorted(env.items())) + "\0")
    if not k.CreateProcessW(None, line, None, None, True, 0x400, block, None, ctypes.byref(start), made):
        raise SystemExit("FAIL: the test did not start on the hidden desktop")
    code = w.DWORD()
    k.WaitForSingleObject(w.HANDLE(made[0]), -1)
    k.GetExitCodeProcess(w.HANDLE(made[0]), ctypes.byref(code))
    return code.value


if "KVASIR_HIDDEN" not in os.environ:
    sys.stdout.flush()
    sys.exit(hidden())


def window(pid, limit=15):
    found = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(h, _):
        p = w.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h):
            found.append(h)
        return True

    end = time.time() + limit
    while time.time() < end:
        u.EnumWindows(each, 0)
        if found:
            return found[0]
        time.sleep(0.01)
    raise SystemExit("FAIL: no window")


def title(h):
    b = ctypes.create_unicode_buffer(300)
    u.GetWindowTextW(h, b, 300)
    return b.value


def until(test, what, limit=8):
    end = time.time() + limit
    while time.time() < end:
        if test():
            print("ok  ", what)
            return
        time.sleep(0.02)
    # Tells a program that has stopped from one that has lost what was typed.
    tops = []
    each = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(lambda h, _: tops.append(h) or True)
    u.EnumWindows(each, 0)
    for h in tops:
        if title(h).endswith("Kvasir"):
            alive = u.SendMessageTimeoutW(w.HWND(h), 0, None, None, 2, 2000, ctypes.byref(ctypes.c_size_t()))
            print("     %s answers: %s" % (ascii(title(h)), bool(alive)))
            if out:
                shot(h, os.path.join(out, "failed.png"))
    raise SystemExit("FAIL: " + what)


def shot(h, path):
    r = w.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    W, H = r.right - r.left, r.bottom - r.top
    dc = u.GetWindowDC(h)
    mem = g.CreateCompatibleDC(dc)
    bmp = g.CreateCompatibleBitmap(dc, W, H)
    g.SelectObject(mem, bmp)
    u.PrintWindow(h, mem, 2)
    head = ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, W, -H, 1, 32, 0, 0, 0, 0, 0, 0))
    raw = ctypes.create_string_buffer(W * H * 4)
    g.GetDIBits(mem, bmp, 0, H, raw, head, 0)
    g.DeleteObject(bmp), g.DeleteDC(mem), u.ReleaseDC(h, dc)
    rows = bytearray()
    for y in range(H):
        line = raw.raw[y * W * 4:(y + 1) * W * 4]
        rgb = bytearray(W * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = line[2::4], line[1::4], line[0::4]
        rows += b"\0" + rgb
    part = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(bytes(rows), 6)) + part(b"IEND", b""))


def cpu(pid):
    h = k.OpenProcess(0x1000, False, pid)
    t = [ctypes.c_ulonglong() for _ in range(4)]
    k.GetProcessTimes(h, *[ctypes.byref(x) for x in t])
    k.CloseHandle(h)
    return (t[2].value + t[3].value) / 1e7


CHAR, KEYDOWN, CLOSE = 0x102, 0x100, 0x10
exe = os.path.abspath(sys.argv[1])
out = sys.argv[2] if len(sys.argv) > 2 else None



def pixel(h, x, y):
    """The colour at a point of the window, counted from its top left corner."""
    r = w.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    dc = u.GetWindowDC(h)
    mem = g.CreateCompatibleDC(dc)
    bmp = g.CreateCompatibleBitmap(dc, r.right - r.left, r.bottom - r.top)
    g.SelectObject(mem, bmp)
    u.PrintWindow(h, mem, 2)
    c = g.GetPixel(mem, x, y)
    g.DeleteObject(bmp), g.DeleteDC(mem), u.ReleaseDC(h, dc)
    return "%02X%02X%02X" % (c & 255, c >> 8 & 255, c >> 16 & 255)


def middle(h):
    r = w.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return pixel(h, (r.right - r.left) // 2, (r.bottom - r.top) * 3 // 4)


def press(h, key):
    u.PostMessageW(h, KEYDOWN, key, 1)
    time.sleep(0.25)


def write_text(h, text):
    for c in text:
        u.PostMessageW(h, CHAR, ord(c), 1)
    time.sleep(0.25)


def settings(path):
    """The settings on disk, or nothing in the moment when the app is writing them."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (PermissionError, json.JSONDecodeError):
        return {}


with tempfile.TemporaryDirectory() as d:
    # The test has its own settings folder and never touches the user's.
    config = os.path.join(d, "config")
    os.environ["KVASIR_CONFIG"] = config
    name = os.path.join(d, ".env")
    before = "\ufeff# demo\r\nPORT=3000\r\nNAME=\"Å ä ö\"\r\n\r\nLAST=1".encode("utf-8")
    open(name, "wb").write(before)

    t0 = time.time()
    p = subprocess.Popen([exe, name])
    try:
        h = window(p.pid)
        until(lambda: title(h) == ".env - Kvasir", "the file is open right from the command line")
        print("     ready after %.2f s" % (time.time() - t0))
        time.sleep(0.5)
        for c in "Ny=":
            u.PostMessageW(h, CHAR, ord(c), 1)
        until(lambda: title(h).startswith("•"), "typing marks the tab as unsaved")
        assert open(name, "rb").read() == before
        time.sleep(0.4)
        if out:
            os.makedirs(out, exist_ok=True)
            shot(h, os.path.join(out, "real.png"))
        u.PostMessageW(h, CLOSE, 0, 0)
        time.sleep(0.6)
        assert p.poll() is None, "FAIL: closed without asking"
        print("ok   closing with unsaved text asks first")
        if out:
            shot(h, os.path.join(out, "real-ask.png"))
        u.PostMessageW(h, KEYDOWN, 0x0D, 0x001C0001)
        until(lambda: p.poll() is not None, "Enter saves and closes")
        assert p.returncode == 0, p.returncode
        want = before[:3] + b"Ny=" + before[3:]
        got = open(name, "rb").read()
        assert got == want, (got, want)
        print("ok   only the typed bytes changed; BOM, CRLF and å ä ö are kept")
    finally:
        if p.poll() is None:
            p.kill()

    big = os.path.join(d, "big.ts")
    with open(big, "w", newline="\n") as f:
        for i in range(100_000):
            f.write("export const value%d: number = compute(%d, \"text\"); // note\n" % (i, i))
    size = os.path.getsize(big) / 1e6
    t0 = time.time()
    p = subprocess.Popen([exe, big])
    try:
        h = window(p.pid)
        until(lambda: title(h) == "big.ts - Kvasir", "a %.1f MB file with 100,000 lines opens" % size)
        print("     ready after %.2f s" % (time.time() - t0))
        time.sleep(1.5)
        a = cpu(p.pid)
        time.sleep(3)
        print("     idle CPU %.1f %% of one core" % ((cpu(p.pid) - a) / 3 * 100))
        a = cpu(p.pid)
        for _ in range(100):
            u.PostMessageW(h, CHAR, ord("x"), 1)
            time.sleep(0.03)
        until(lambda: title(h).startswith("•"), "typing works in the large file")
        time.sleep(1)
        assert cpu(p.pid) > 0, "FAIL: the CPU counter does not work"
        print("     CPU since start: %.0f ms" % (cpu(p.pid) * 1000))
        print("     100 keys cost %.0f ms of CPU each" % ((cpu(p.pid) - a) * 10))
    finally:
        p.kill()
    # A file dropped on the window opens in a tab. The name has letters outside ASCII on purpose.
    late = os.path.join(d, "släpp.json")
    with open(late, "w") as f:
        f.write("{}")
    p = subprocess.Popen([exe])
    try:
        h = window(p.pid)
        until(lambda: title(h) == "Untitled - Kvasir", "starting without a file gives an empty tab")
        # DROPFILES: offset of the names, point, non-client flag, wide flag, then names ending in two zeros.
        data = struct.pack("<IiiII", 20, 50, 50, 0, 1) + (late + "\0\0").encode("utf-16-le")
        k.GlobalAlloc.restype = k.GlobalLock.restype = ctypes.c_void_p
        k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]
        mem = k.GlobalAlloc(0x2042, len(data))
        ctypes.memmove(k.GlobalLock(mem), data, len(data))
        k.GlobalUnlock(mem)
        u.PostMessageW(h, 0x233, mem, 0)
        until(lambda: title(h) == "släpp.json - Kvasir", "a file dropped on the window opens")
    finally:
        p.kill()
    # Scrolling: down with some sideways movement in it, then far to the right, where the text must stay in view.
    tall = os.path.join(d, "tall.ts")
    with open(tall, "w", newline="\n") as f:
        f.write("".join("let v%d = 1\n" % i for i in range(400)))
    p = subprocess.Popen([exe, tall])
    try:
        h = window(p.pid)
        until(lambda: title(h) == "tall.ts - Kvasir", "a file for scrolling opens")
        time.sleep(0.4)
        r = w.RECT()
        u.GetClientRect(h, ctypes.byref(r))
        at = w.POINT(r.right // 2, r.bottom // 2)
        client = at.y << 16 | at.x
        u.ClientToScreen(h, ctypes.byref(at))
        screen = ctypes.c_int32((at.y & 0xFFFF) << 16 | at.x & 0xFFFF).value
        for _ in range(40):
            u.PostMessageW(h, 0x20E, 40 << 16, screen)
            u.PostMessageW(h, 0x20A, (-120 & 0xFFFF) << 16, screen)
            time.sleep(0.03)
        time.sleep(0.5)
        if out:
            shot(h, os.path.join(out, "real-scroll.png"))
        for _ in range(60):
            u.PostMessageW(h, 0x20E, 120 << 16, screen)
        time.sleep(1.8)
        if out:
            shot(h, os.path.join(out, "real-scrolled.png"))
        u.PostMessageW(h, 0x201, 1, client)
        u.PostMessageW(h, 0x202, 0, client)
        time.sleep(0.2)
        u.PostMessageW(h, CHAR, ord("Z"), 1)
        until(lambda: title(h).startswith("•"), "a click after scrolling puts the caret in the text")
        u.PostMessageW(h, CLOSE, 0, 0)
        time.sleep(0.4)
        u.PostMessageW(h, KEYDOWN, 0x0D, 0x001C0001)
        until(lambda: p.poll() is not None, "the scrolled file is saved")
        line = next(i for i, s in enumerate(open(tall).read().split("\n")) if "Z" in s)
        # Without scrolling the click lands on about line 15.
        assert line > 40, "FAIL: the wheel did not scroll down, line %d" % line
        print("ok   the wheel scrolls down although it also moves sideways")
    finally:
        if p.poll() is None:
            p.kill()
    # Typing before the app is ready. The window takes the keys as soon as it exists.
    early = os.path.join(d, "early.txt")
    with open(early, "w") as f:
        f.write("x")
    for _ in range(3):
        p = subprocess.Popen([exe, early])
        try:
            h = window(p.pid)
            for c in "abc":
                u.PostMessageW(h, CHAR, ord(c), 1)
            until(lambda: title(h) == "• early.txt - Kvasir", "what is typed during the start is kept")
        finally:
            p.kill()
    # Several files at once, the last one new. They are read while the window is being made.
    p = subprocess.Popen([exe, late, big, os.path.join(d, "new.ts")])
    try:
        h = window(p.pid)
        until(lambda: title(h) == "new.ts - Kvasir", "several files on the command line open, the last one in front")
        u.PostMessageW(h, KEYDOWN, 0x70, 1)
        time.sleep(0.25)
        write_text(h, "previous tab")
        press(h, 0x0D)
        until(lambda: title(h) == "big.ts - Kvasir", "the files are in the same order as on the command line")
    finally:
        p.kill()
    # Markdown as a page, and back to the text.
    note = os.path.join(d, "note.md")
    sample = """# Kvasir på svenska

En editor med **fet**, *kursiv*, ~~struken~~ och `kod i texten`. Läs mer på [webbplatsen](https://example.com) eller i [listan](#listor).

## Listor

- Första punkten är så lång att den måste brytas över flera rader, för annars syns det inte om raderna hamnar rätt under varandra i listan.
  - En punkt inuti
- [x] Klart
- [ ] Kvar att göra
1. Ett
2. Två

> Ett citat som någon har sagt.
>
> Med två stycken.

```ts
export function load(path: string): number {
  return path.length * 2; // en kommentar
}
```

| Tema | Ljust | Beskrivning |
|---|:-:|---|
| Aurora | Nej | Mörkblått med starka färger |
| Aquilora | **Ja** | Vitt med `blått` |

---

Slut.
"""
    with open(note, "w", encoding="utf-8", newline="\n") as f:
        f.write(sample)
    os.makedirs(config, exist_ok=True)
    for theme in ["Aurora", "Aquilora"]:
        with open(os.path.join(config, "settings.json"), "w") as f:
            f.write('{"theme": "%s"}' % theme)
        p = subprocess.Popen([exe, note])
        try:
            h = window(p.pid)
            until(lambda: title(h) == "note.md - Kvasir", "a Markdown file opens as text")
            time.sleep(0.3)
            if out:
                shot(h, os.path.join(out, "md-text-%s.png" % theme.lower()))
            press(h, 0x70)
            write_text(h, "as a page")
            u.PostMessageW(h, KEYDOWN, 0x0D, 1)
            # The page must be there at once, and not first at the next blink of the caret.
            time.sleep(0.15)
            back = pixel(h, 40, 125)
            assert any(pixel(h, x, 125) != back for x in range(186, 260)), "FAIL: the page is empty at first"
            time.sleep(0.35)
            if out:
                shot(h, os.path.join(out, "md-page-%s.png" % theme.lower()))
            # The heading must be at the top of the page, and not only its line.
            back = pixel(h, 40, 125)
            assert any(pixel(h, x, 125) != back for x in range(186, 260)), "FAIL: the heading is not where it should be"
            write_text(h, "x")
            press(h, 0x0D)
            assert title(h) == "note.md - Kvasir", "FAIL: typing on the page changed the text"
            print("ok   typing on the page does not change the text")
            press(h, 0x23)
            time.sleep(0.5)
            if out:
                shot(h, os.path.join(out, "md-end-%s.png" % theme.lower()))
            press(h, 0x1B)
            time.sleep(0.2)
            write_text(h, "x")
            until(lambda: title(h).startswith("•"), "Escape goes back to the text, which can be edited")
        finally:
            p.kill()
    os.remove(os.path.join(config, "settings.json"))
    # Themes and settings.
    themes = os.path.join(config, "themes")
    os.makedirs(themes)
    mine, kept = os.path.join(themes, "test.json"), os.path.join(config, "settings.json")
    theme = lambda color: '{"name": "Test", "type": "dark", "colors": {"background": "%s"}}' % color
    with open(mine, "w") as f:
        f.write(theme("#203040"))
    with open(kept, "w") as f:
        f.write('{"theme": "Test", "font": "Consolas", "fontSize": 18}')
    code = os.path.join(d, "code.ts")
    with open(code, "w", newline="\n") as f:
        f.write('import { readFile } from "node:fs";\n\n// Reads the settings.\nexport class Settings {\n  size: number = 13.5;\n}\n\nexport async function load(path: string): Promise<Settings> {\n  const raw = JSON.parse(await readFile(path, "utf8"));\n  if (!raw.size) return new Settings();\n  return { size: raw.size };\n}\n')
    p = subprocess.Popen([exe, code])
    try:
        h = window(p.pid)
        until(lambda: middle(h) == "203040", "the theme in the settings is used from the start")
        with open(mine, "w") as f:
            f.write(theme("#402030"))
        until(lambda: middle(h) == "402030", "a saved theme file changes the colours at once")
        press(h, 0x70)
        write_text(h, "change theme")
        press(h, 0x0D)
        time.sleep(0.4)
        if out:
            shot(h, os.path.join(out, "real-themes.png"))
        write_text(h, "kvasir light")
        press(h, 0x0D)
        until(lambda: middle(h) == "FCFAF8", "a theme from the list is used")
        for name, color in [("Aurora", "131A2B"), ("Aquilora", "FFFFFF"), ("Claude", "262624"), ("Codex", "181818"), ("Kvasir Light", "FCFAF8")]:
            press(h, 0x70)
            write_text(h, "change theme")
            press(h, 0x0D)
            write_text(h, name.lower())
            press(h, 0x0D)
            until(lambda: middle(h) == color, "the theme %s is used" % name)
            if out:
                shot(h, os.path.join(out, "theme-%s.png" % name.lower().replace(" ", "-")))
        until(lambda: settings(kept).get("theme") == "Kvasir Light", "the choice is kept")
        now = settings(kept)
        assert now["font"] == "Consolas" and now["fontSize"] == 18, now
        press(h, 0x70)
        write_text(h, "change font")
        press(h, 0x0D)
        time.sleep(0.4)
        if out:
            shot(h, os.path.join(out, "real-fonts.png"))
        write_text(h, "courier new")
        press(h, 0x0D)
        until(lambda: settings(kept).get("font") == "Courier New", "a font from the list is used and kept")
    finally:
        p.kill()
    if os.environ.get("CI"):
        # Only on a build machine, because this replaces what is on the clipboard.
        subprocess.run("clip", input="Here you are:\n" + theme("#0A2A1A").replace("Test", "From AI"), text=True, check=True)
        p = subprocess.Popen([exe])
        try:
            h = window(p.pid)
            time.sleep(0.5)
            press(h, 0x70)
            write_text(h, "add theme")
            press(h, 0x0D)
            until(lambda: middle(h) == "0A2A1A", "a theme is added from the clipboard")
            assert os.path.exists(os.path.join(themes, "from-ai.json"))
        finally:
            p.kill()
print("PASS")
