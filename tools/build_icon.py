"""Generate the Mosaic Piano application icon."""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

SIZE = 512

# The rounded panel is assembled first, then everything is clipped to it.
panel = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
pd = ImageDraw.Draw(panel)
for y in range(SIZE):
    t = y / (SIZE - 1)
    r = int(9 + 5 * (1 - t))
    g = int(15 + 7 * (1 - t))
    b = int(23 + 10 * (1 - t))
    pd.line([(0, y), (SIZE, y)], fill=(r, g, b, 255))

glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
for cx, cy, color, radius in [
    (158, 128, (63, 196, 183), 160),
    (354, 148, (234, 180, 95), 155),
    (146, 360, (100, 146, 239), 145),
    (362, 366, (239, 112, 164), 160),
]:
    for i in range(20, 0, -1):
        alpha = int(2 + 18 * (i / 20) ** 2)
        rr = int(radius * i / 20)
        gd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=color + (alpha,))
panel.alpha_composite(glow)

mask = Image.new("L", (SIZE, SIZE), 0)
ImageDraw.Draw(mask).rounded_rectangle((10, 10, SIZE - 11, SIZE - 11), radius=116, fill=255)
panel.putalpha(mask)

img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
img.alpha_composite(panel)
draw = ImageDraw.Draw(img)

# Inner border.
draw.rounded_rectangle((10, 10, SIZE - 11, SIZE - 11), radius=116,
                       outline=(66, 76, 91, 255), width=4)
draw.rounded_rectangle((17, 17, SIZE - 18, SIZE - 18), radius=110,
                       outline=(255, 255, 255, 18), width=2)

# Mosaic of four tiles.
gap = 30
margin = 104
tile_w = (SIZE - margin * 2 - gap) // 2
tiles = [
    (margin, margin, (104, 231, 211)),
    (margin + tile_w + gap, margin, (255, 206, 119)),
    (margin, margin + tile_w + gap, (123, 167, 255)),
    (margin + tile_w + gap, margin + tile_w + gap, (255, 139, 185)),
]
for x, y, color in tiles:
    draw.rounded_rectangle((x, y, x + tile_w, y + tile_w), radius=34, fill=color + (255,))
    draw.rounded_rectangle((x + 6, y + 6, x + tile_w - 6, y + tile_w - 6),
                           radius=28, outline=(255, 255, 255, 42), width=3)

# Small gold baseline.
draw.rounded_rectangle((margin, SIZE - 86, SIZE - margin, SIZE - 79), radius=4,
                       fill=(229, 194, 122, 175))

img.save(ASSETS / "icon.png")
img.save(ASSETS / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                     (128, 128), (256, 256)])
print("wrote icon files")
