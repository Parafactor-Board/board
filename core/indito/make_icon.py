"""Draws the ParaFactor Board icon (core/assets/icon.ico): a white board hexagon with a 'P' on a blue tile.
Used by the launcher window / taskbar and compiled into the exe by build.ps1.

    python core/indito/make_icon.py
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "assets" / "icon.ico"
SIZE = 512
BLUE = (31, 83, 141)
BLUE_LIGHT = (52, 120, 196)
FONT = r"C:\Windows\Fonts\segoeuib.ttf"
SIZES = [(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)]


def draw():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for y in range(SIZE):   # vertical gradient, light at the top
        t = y / SIZE
        d.line([(0, y), (SIZE, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(BLUE_LIGHT, BLUE)) + (255,))
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=SIZE // 5, fill=255)
    img.putalpha(mask)

    c, r = SIZE / 2, SIZE * 0.40
    hexagon = [(c + r * math.cos(math.radians(90 + 60 * i)), c + r * math.sin(math.radians(90 + 60 * i))) for i in range(6)]
    d = ImageDraw.Draw(img)
    d.polygon(hexagon, fill=(255, 255, 255, 255))
    font = ImageFont.truetype(FONT, int(SIZE * 0.50))
    d.text((c + SIZE * 0.015, c + SIZE * 0.01), "P", font=font, fill=BLUE + (255,), anchor="mm")
    return img


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    draw().save(OUT, sizes=SIZES)
    print(OUT)


if __name__ == "__main__":
    main()
