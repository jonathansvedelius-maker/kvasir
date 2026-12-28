"""End-to-end check of the built program on Windows, with made-up files only.

    python e2e.py path/to/kvasir.exe [folder for screenshots] [app or page]

The last argument runs only one half of the checks, so that both can run at the same time.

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
    for i, h in enumerate(tops):
        if title(h).endswith("Kvasir"):
            alive = u.SendMessageTimeoutW(w.HWND(h), 0, None, None, 2, 2000, ctypes.byref(ctypes.c_size_t()))
            print("     %s answers: %s" % (ascii(title(h)), bool(alive)))
            if out:
                shot(h, os.path.join(out, "failed-%d.png" % i))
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
half = sys.argv[3] if len(sys.argv) > 3 else ""
# The height of the first line of a page, from the top of the window.
LINK = 82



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


def picture(path, color, size=(300, 200)):
    row = b"\0" + bytes(color) * size[0]
    part = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", *size, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(row * size[1])) + part(b"IEND", b""))


def spot(h, x, y):
    """A point on a page in pixels of the window: x from the left edge of the text, y from the top of the window."""
    r = w.RECT()
    u.GetClientRect(h, ctypes.byref(r))
    scale = u.GetDpiForWindow(h) / 96
    wide = r.right / scale
    return round(((wide - min(wide - 56, 760)) / 2 + x) * scale), round(y * scale)


def look(h, x, y):
    """The colour at such a point."""
    outer, at = w.RECT(), w.POINT(0, 0)
    u.GetWindowRect(h, ctypes.byref(outer))
    u.ClientToScreen(h, ctypes.byref(at))
    px, py = spot(h, x, y)
    return pixel(h, px + at.x - outer.left, py + at.y - outer.top)


def click(h, x, y, down=0x201, held=1):
    px, py = spot(h, x, y)
    for msg, keys in [(0x200, 0), (down, held), (down + 1, 0)]:
        u.PostMessageW(h, msg, keys, py << 16 | px)
        time.sleep(0.05)
    time.sleep(0.2)


def command(h, name):
    press(h, 0x70)
    write_text(h, name)
    press(h, 0x0D)


def keep(h, name):
    if out:
        os.makedirs(out, exist_ok=True)
        time.sleep(0.2)
        shot(h, os.path.join(out, name + ".png"))


def mouse(h, x, y, right=False):
    """A click at a point of the window's inside."""
    scale = u.GetDpiForWindow(h) / 96
    at = round(y * scale) << 16 | round(x * scale)
    down, held = (0x204, 2) if right else (0x201, 1)
    for msg, keys in [(0x200, 0), (down, held), (down + 1, 0)]:
        u.PostMessageW(h, msg, keys, at)
        time.sleep(0.05)
    time.sleep(0.25)


def menu(d):
    """The right-click menu. A line of it is 28 high, there is 5 above the first, and 9 between groups."""
    name, note = os.path.join(d, "menu.ts"), os.path.join(d, "menu.md")
    with open(name, "w", newline="\n") as f:
        f.write("one\ntwo\nthree\n")
    with open(note, "w", newline="\n") as f:
        f.write("[A link to follow](https://example.com)\n\nText.\n")
    p = subprocess.Popen([exe, note, name])
    try:
        h = window(p.pid)
        until(lambda: title(h) == "menu.ts - Kvasir", "a file for the right-click menu opens")
        time.sleep(0.3)
        mouse(h, 100, 71, right=True)
        keep(h, "menu-text")
        mouse(h, 160, 71 + 5 + 28 * 4 + 18 + 14)
        until(lambda: title(h).startswith("•"), "a right click opens a menu, and a click in it runs the command")
        command(h, "save")
        until(lambda: title(h) == "menu.ts - Kvasir", "the file is saved")
        assert open(name).read() == "one\n// two\nthree\n", "FAIL: the menu worked on another line: %r" % open(name).read()
        if os.environ.get("CI"):
            # Only on a build machine, because this replaces what is on the clipboard.
            mouse(h, 100, 50, right=True)
            mouse(h, 160, 50 + 5 + 28 + 14)
            time.sleep(0.3)
            mouse(h, 100, 50, right=True)
            mouse(h, 160, 50 + 5 + 56 + 14)
            until(lambda: title(h).startswith("•"), "Copy and Paste in the menu work")
            command(h, "save")
            until(lambda: title(h) == "menu.ts - Kvasir", "the file is saved")
            got = open(name).read()
            assert got.count("one") == 2, "FAIL: copy and paste gave %r" % got
        mouse(h, 60, 20, right=True)
        until(lambda: title(h) == "menu.md - Kvasir", "a right click on a tab brings it to the front")
        keep(h, "menu-tab")
        press(h, 0x1B)
        assert title(h) == "menu.md - Kvasir"
        px, py = spot(h, 40, LINK)
        scale = u.GetDpiForWindow(h) / 96
        mouse(h, px / scale, py / scale, right=True)
        keep(h, "menu-page")
        # Close the tab from its menu.
        mouse(h, 60, 20, right=True)
        mouse(h, 60, 20, right=True)
        mouse(h, 100, 36 + 5 + 14)
        until(lambda: title(h) == "menu.ts - Kvasir", "Close tab in the menu of a tab closes it")
    finally:
        p.kill(), p.wait()
    # Another program saves the file too. Enter must not replace that version.
    both = os.path.join(d, "both.txt")
    with open(both, "w") as f:
        f.write("one")
    p = subprocess.Popen([exe, both])
    try:
        h = window(p.pid)
        until(lambda: title(h) == "both.txt - Kvasir", "a file that another program also changes opens")
        write_text(h, "x")
        until(lambda: title(h).startswith("•"), "the text is unsaved")
        with open(both, "w") as f:
            f.write("other")
        time.sleep(1.5)
        command(h, "save")
        time.sleep(0.5)
        keep(h, "changed")
        press(h, 0x0D)
        time.sleep(1)
        assert open(both).read() == "other" and title(h).startswith("•"), "FAIL: Enter replaced the version of another program"
        print("ok   Enter keeps the version another program saved")
    finally:
        p.kill(), p.wait()
    # More files than there is room for: the rest are behind a button beside the tabs.
    many = [os.path.join(d, "many%d.txt" % i) for i in range(9)]
    for x in many:
        open(x, "w").close()
    p = subprocess.Popen([exe] + many)
    try:
        h = window(p.pid)
        until(lambda: title(h) == "many8.txt - Kvasir", "nine files open")
        time.sleep(0.3)
        keep(h, "many-tabs")
        # The button has a fixed place from the right, and the window is narrower on a small screen.
        r = w.RECT()
        u.GetClientRect(h, ctypes.byref(r))
        mouse(h, r.right * 96 / u.GetDpiForWindow(h) - 215, 20)
        write_text(h, "many0")
        keep(h, "many-files")
        press(h, 0x0D)
        until(lambda: title(h) == "many0.txt - Kvasir", "the button beside the tabs lists the files that do not fit")
    finally:
        p.kill(), p.wait()


def pages(d, config):
    """Markdown as pages: pictures, links between files, searching, changes on disk and one window for all files."""
    import _winapi, winreg
    red, green, blue = "C81E28", "1EC828", "1428DC"
    docs, far = os.path.join(d, "docs"), os.path.join(d, "far")
    os.makedirs(docs), os.makedirs(far), os.makedirs(config, exist_ok=True)
    picture(os.path.join(docs, "röd bild.png"), (200, 30, 40))
    picture(os.path.join(far, "secret.png"), (30, 200, 40))
    _winapi.CreateJunction(far, os.path.join(docs, "shortcut"))

    def put(name, text):
        with open(os.path.join(docs, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    put("one.md", "[Vidare till det andra dokumentet](two.md#m%C3%A5l)\n\n![Röd](r%C3%B6d%20bild.png)\n\nSlut.\n")
    put("two.md", "# Två\n\n" + "Text.\n\n" * 80 + "## Mål\n\n![Röd](<röd bild.png>)\n\n" + "Mer.\n\n" * 80)
    put("three.md", "[Genvägen](shortcut/secret.md)\n\n![Hemlig](shortcut/secret.png)\n\nSlut.\n")
    put("shortcut/secret.md", "# Secret\n")
    kept = os.path.join(config, "settings.json")
    with open(kept, "w") as f:
        f.write('{"theme": "Codex"}')
    p = subprocess.Popen([exe, os.path.join(docs, "one.md")])
    try:
        h = window(p.pid)
        until(lambda: title(h) == "one.md - Kvasir", "a Markdown file opens")
        keep(h, "page-picture")
        until(lambda: look(h, 100, 200) == red, "it opens as a page, with its picture")
        click(h, 40, LINK)
        until(lambda: title(h) == "two.md - Kvasir", "a link opens another file")
        time.sleep(0.5)
        keep(h, "page-heading")
        until(lambda: look(h, 100, 230) == red, "it goes to the heading in the link")
        command(h, "previous tab")
        until(lambda: title(h) == "one.md - Kvasir", "the first file is still in its tab")
        click(h, 40, LINK, 0x207, 0x10)
        until(lambda: title(h) == "two.md - Kvasir", "the middle button follows a link too")

        # A second start gives its files to the window that is open, also with a path from its own folder.
        q = subprocess.Popen([exe, "three.md"], cwd=docs)
        until(lambda: q.poll() is not None, "a second start ends by itself")
        assert q.returncode == 0, q.returncode
        until(lambda: title(h) == "three.md - Kvasir", "its file opens in the first window")
        time.sleep(0.8)
        keep(h, "page-shortcut")
        seen = {look(h, 100, y) for y in range(90, 300, 15)}
        assert green not in seen, "FAIL: a picture was read through a link to another folder"
        print("ok   a picture behind a link to another folder is not read")
        click(h, 30, LINK)
        time.sleep(0.4)
        assert title(h) == "three.md - Kvasir", "FAIL: %s was opened through a link to another folder" % ascii(title(h))
        print("ok   a file behind a link to another folder is not opened")
        # Another settings folder is another Kvasir.
        q = subprocess.Popen([exe, os.path.join(docs, "two.md")], env=dict(os.environ, KVASIR_CONFIG=os.path.join(d, "other")))
        try:
            other = window(q.pid)
            until(lambda: title(other) == "two.md - Kvasir", "a start with other settings gets its own window")
            assert title(h) == "three.md - Kvasir", title(h)
        finally:
            q.kill(), q.wait()

        # Searching stays on the page and goes to the hit.
        command(h, "previous tab")
        until(lambda: title(h) == "two.md - Kvasir", "back to the long page")
        press(h, 0x24)
        time.sleep(0.5)
        reds = lambda: any(look(h, 100, y) == red for y in range(100, 700, 40))
        assert not reds(), "FAIL: Home did not go to the top of the page"
        command(h, "find")
        write_text(h, "mål")
        until(reds, "searching goes to the hit on the page")
        keep(h, "page-find")
        press(h, 0x1B)
        write_text(h, "x")
        assert title(h) == "two.md - Kvasir", "FAIL: searching left the page"
        print("ok   the page is still there after the search")

        # Another program writes the file. The page changes and stays a page.
        command(h, "previous tab")
        until(lambda: title(h) == "one.md - Kvasir", "back to the first page")
        picture(os.path.join(docs, "blå.png"), (20, 40, 220))
        put("one.md", "Ny första rad.\n\n![Blå](blå.png)\n")
        until(lambda: look(h, 100, 200) == blue, "a change on disk shows on the page")
        keep(h, "page-reloaded")
        press(h, 0x1B)
        write_text(h, "x")
        until(lambda: title(h).startswith("•"), "Escape goes to the text")
    finally:
        p.kill(), p.wait()
    # Several files opened at the same moment, the way File Explorer does it, share one window.
    ps = [subprocess.Popen([exe, os.path.join(docs, n)]) for n in ("one.md", "two.md", "three.md")]
    try:
        until(lambda: sum(x.poll() is None for x in ps) == 1, "three starts at the same time become one window")
        assert all(x.returncode == 0 for x in ps if x.poll() is not None)
        h = window(next(x.pid for x in ps if x.poll() is None))
        names = set()
        for _ in range(3):
            time.sleep(0.3)
            names.add(title(h))
            command(h, "previous tab")
        assert names == {"one.md - Kvasir", "two.md - Kvasir", "three.md - Kvasir"}, names
        print("ok   all three files are in it")
        # More files than a window takes at once. None of them may be lost.
        many = ["many%d.txt" % i for i in range(70)]
        for n in many:
            put(n, n)
        q = subprocess.Popen([exe] + many, cwd=docs)
        ps.append(q)
        other = window(q.pid)
        until(lambda: title(other) == "many69.txt - Kvasir", "too many files for the open window get a window of their own")
        assert "many" not in title(h), title(h)
        command(other, "next tab")
        until(lambda: title(other) == "many0.txt - Kvasir", "and all of them are in it")
    finally:
        for x in ps:
            x.kill(), x.wait()
    # The theme follows Windows. The test only reads that setting.
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            dark = winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except OSError:
        dark = False
    with open(kept, "w") as f:
        f.write('{"theme": "Claude", "followSystem": true, "lightTheme": "Aquilora", "darkTheme": "Codex"}')
    p = subprocess.Popen([exe])
    try:
        h = window(p.pid)
        until(lambda: middle(h) == ("181818" if dark else "FFFFFF"), "the theme follows Windows, which is %s" % ("dark" if dark else "light"))
    finally:
        p.kill(), p.wait()
    # The northern lights.
    for theme in ["Aurora", "Aurora Light"]:
        with open(kept, "w") as f:
            f.write('{"theme": "%s"}' % theme)
        p = subprocess.Popen([exe, os.path.join(docs, "two.md")])
        try:
            h = window(p.pid)
            until(lambda: title(h) == "two.md - Kvasir", "a page in %s opens" % theme)
            until(lambda: len({look(h, x, 300) for x in (-150, -60, 850)}) > 1, "the northern lights are behind it")
            keep(h, "page-" + theme.lower().replace(" ", "-"))
            a = cpu(p.pid)
            time.sleep(3)
            print("     they cost %.1f %% of one core" % ((cpu(p.pid) - a) / 3 * 100))
        finally:
            p.kill(), p.wait()
    os.remove(kept)


with tempfile.TemporaryDirectory() as d:
    # The test has its own settings folder and never touches the user's.
    config = os.path.join(d, "config")
    os.environ["KVASIR_CONFIG"] = config
    if half != "app":
        pages(d, config)
        menu(d)
    if half == "page":
        print("PASS")
        sys.exit()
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
            p.kill(), p.wait()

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
        p.kill(), p.wait()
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
        p.kill(), p.wait()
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
            p.kill(), p.wait()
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
            p.kill(), p.wait()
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
        p.kill(), p.wait()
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
            f.write('{"theme": "%s", "markdownAsPage": false}' % theme)
        p = subprocess.Popen([exe, note])
        try:
            h = window(p.pid)
            until(lambda: title(h) == "note.md - Kvasir", "a Markdown file opens as text when pages are turned off")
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
            p.kill(), p.wait()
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
        for name, color in [("Aurora", "131A2B"), ("Aquilora", "FFFFFF"), ("Aurora Light", "EBEFF5"), ("Claude", "262624"), ("Codex", "181818"), ("Kvasir Light", "FCFAF8")]:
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
        p.kill(), p.wait()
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
            p.kill(), p.wait()
print("PASS")
