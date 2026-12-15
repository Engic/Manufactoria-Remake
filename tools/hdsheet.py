"""把素材分组拼成对照大图，方便看清里面的像素字（只读 assets/，不写回）。

    python tools/hdsheet.py ui robots components text backgrounds slides
"""

import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "core", "assets")
OUT = os.path.join(ROOT, "shots")

GROUPS = {
    "ui": ("UI", 4, 10),
    "robots": ("Robots", 4, 10),
    "components": ("Components", 4, 10),
    "queue": ("Queue", 4, 10),
    "text": ("", 4, 6),
    "backgrounds": ("Backgrounds", 2, 12),
    "slides": ("Slides", 2, 8),
}

TEXT_FILES = ("help_1.png", "help_2.png", "help_3.png", "help_4.png", "help_4b.png",
              "key.png", "spacebar.png")


def collect(group):
    sub, factor, _ = GROUPS[group]
    folder = os.path.join(ASSETS, sub) if sub else ASSETS
    names = []
    for name in sorted(os.listdir(folder)):
        if not name.lower().endswith(".png"):
            continue
        if not sub and name not in TEXT_FILES:
            continue
        names.append((name, os.path.join(folder, name)))
    return names, factor


def sheet(group, cols=8):
    names, factor = collect(group)
    _, _, pad = GROUPS[group]
    imgs = []
    for name, path in names:
        src = Image.open(path).convert("RGBA")
        big = src.resize((src.width * factor, src.height * factor), Image.NEAREST)
        imgs.append((name, big))
    cw = max(i.width for _, i in imgs) + pad
    ch = max(i.height for _, i in imgs) + pad + 12
    rows = (len(imgs) + cols - 1) // cols
    out = Image.new("RGB", (cols * cw, rows * ch), (40, 40, 40))
    d = ImageDraw.Draw(out)
    for k, (name, img) in enumerate(imgs):
        x = (k % cols) * cw + pad // 2
        y = (k // cols) * ch + 10
        d.text((x, y - 10), name, fill=(150, 150, 150))
        out.paste(img, (x, y), img)
    path = os.path.join(OUT, "hd_%s.png" % group)
    out.save(path)
    print("wrote", os.path.basename(path), out.width, "x", out.height, len(imgs), "张")


def sheet_files(spec, factor=3, cols=6, pad=10, out_name="hd_pick.png"):
    names = [s.strip() for s in spec.split(",") if s.strip()]
    imgs = []
    for rel in names:
        path = os.path.join(ASSETS, rel.replace("/", os.sep))
        src = Image.open(path).convert("RGBA")
        imgs.append((os.path.basename(rel), src.resize(
            (src.width * factor, src.height * factor), Image.NEAREST)))
    cw = max(i.width for _, i in imgs) + pad
    ch = max(i.height for _, i in imgs) + pad + 12
    rows = (len(imgs) + cols - 1) // cols
    out = Image.new("RGB", (cols * cw, rows * ch), (40, 40, 40))
    d = ImageDraw.Draw(out)
    for k, (name, img) in enumerate(imgs):
        x = (k % cols) * cw + pad // 2
        y = (k // cols) * ch + 10
        d.text((x, y - 10), name, fill=(150, 150, 150))
        out.paste(img, (x, y), img)
    path = os.path.join(OUT, out_name)
    out.save(path)
    print("wrote", os.path.basename(path), out.width, "x", out.height, len(imgs), "张")


if __name__ == "__main__":
    args = sys.argv[1:] or ["ui"]
    for g in args:
        if g.startswith("files:"):
            body = g[6:]
            spec, _, opts = body.partition("|")
            factor = 3
            for opt in opts.split(","):
                if opt.startswith("x"):
                    factor = int(opt[1:])
            sheet_files(spec, factor=factor)
        else:
            sheet(g)
