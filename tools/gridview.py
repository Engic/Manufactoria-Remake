"""给一张素材加坐标网格放大，方便量位置。

    python tools/gridview.py Backgrounds/folders.png 3
"""

import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    rel = sys.argv[1]
    s = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    src = Image.open(os.path.join(ROOT, "core", "assets", rel.replace("/", os.sep))).convert("RGBA")
    out = Image.new("RGB", (src.width * s, src.height * s), (30, 30, 30))
    out.paste(src, (0, 0), src)
    d = ImageDraw.Draw(out)
    for x in range(0, src.width, 20):
        d.line([(x * s, 0), (x * s, out.height)], fill=(0, 255, 0))
        d.text((x * s + 2, 2), str(x), fill=(0, 255, 0))
    for y in range(0, src.height, 20):
        d.line([(0, y * s), (out.width, y * s)], fill=(0, 255, 0))
        d.text((2, y * s + 1), str(y), fill=(0, 255, 0))
    name = "shots/grid_" + rel.replace("/", "_")
    out.save(os.path.join(ROOT, name))
    print(name, out.size)


if __name__ == "__main__":
    main()
