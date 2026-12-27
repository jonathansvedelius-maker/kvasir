"""Draws the app icon: a drop of blood with a carved K rune. Needs Pillow. Run from the project folder."""
import math
from PIL import Image, ImageDraw, ImageFilter

S = 2048


def drop(cx, top, r, n=400):
    """Outline of a drop with its round end down."""
    cy = top + r * 2.05
    a = math.asin(r / (cy - top))
    pts = [(cx, top)]
    for i in range(n + 1):
        t = -a + (math.pi + 2 * a) * i / n
        pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return pts


def art(margin):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    box = (margin, margin, S - margin, S - margin)
    shade = Image.linear_gradient("L").resize((S, S))
    plate = Image.composite(Image.new("RGBA", (S, S), "#0e0c10"), Image.new("RGBA", (S, S), "#2a2630"), shade)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, (S - 2 * margin) * 0.225, fill=255)
    im.paste(plate, (0, 0), mask)
    w = S - 2 * margin
    shape = Image.new("L", (S, S), 0)
    ImageDraw.Draw(shape).polygon(drop(S / 2, margin + w * 0.10, w * 0.255), fill=255)
    shape = shape.filter(ImageFilter.GaussianBlur(S / 160)).point(lambda v: min(255, max(0, (v - 118) * 24)))
    red = Image.composite(Image.new("RGBA", (S, S), "#a3182a"), Image.new("RGBA", (S, S), "#f4505a"), shade)
    im.paste(red, (0, 0), shape)
    d = ImageDraw.Draw(im)
    x, y, k = S / 2, margin + w * 0.625, w * 0.125
    line = [(x + k * 0.55, y - k * 1.15), (x - k * 0.6, y), (x + k * 0.55, y + k * 1.15)]
    d.line(line, fill="#fff4ee", width=int(w * 0.062), joint="curve")
    for p in (line[0], line[2]):
        r = w * 0.031
        d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill="#fff4ee")
    return im


# macOS wants air around the shape, Windows does not.
art(int(S * 0.098)).resize((1024, 1024), Image.LANCZOS).save("assets/kvasir-mac.png")
win = art(int(S * 0.02))
win.resize((512, 512), Image.LANCZOS).save("assets/kvasir.png")
win.resize((256, 256), Image.LANCZOS).save("assets/kvasir.ico", sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
