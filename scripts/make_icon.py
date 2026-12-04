"""Draws the app icon: a play triangle above two subtitle bars. Writes assets\app.ico and app\static\icon.ico."""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
N = 1024


def draw():
    top, bottom = (120, 86, 214), (30, 20, 52)
    grad = Image.new("RGB", (N, N))
    g = ImageDraw.Draw(grad)
    for y in range(N):
        k = y / (N - 1)
        g.line([(0, y), (N, y)], fill=tuple(round(a + (b - a) * k) for a, b in zip(top, bottom)))
    mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(mask).rounded_rectangle([24, 24, N - 24, N - 24], radius=220, fill=255)
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    play = [(372, 170), (372, 570), (722, 370)]
    d.polygon(play, fill="white")
    d.line(play + play[:2], fill="white", width=56, joint="curve")  # soft corners
    d.rounded_rectangle([180, 670, 844, 760], radius=45, fill="white")
    d.rounded_rectangle([280, 810, 744, 892], radius=41, fill=(255, 107, 129))
    return img


img = draw()
sizes = [(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)]
for out in (ROOT / "assets" / "app.ico", ROOT / "app" / "static" / "icon.ico"):
    out.parent.mkdir(exist_ok=True)
    img.save(out, sizes=sizes)
img.resize((256, 256), Image.LANCZOS).save(ROOT / "assets" / "preview.png")
