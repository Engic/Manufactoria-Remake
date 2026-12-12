"""高清素材预览图：并排对比原版硬放大 / Scale2x 平滑放大。

    python tools/hdpreview.py icons
    python tools/hdpreview.py text
"""

import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "shots")

ICONS = [
    "Robots/minirobo.png", "Robots/android.png", "Robots/carbot.png",
    "Robots/metatron.png", "Robots/toaster.png", "Robots/judge.png",
    "Components/belt_r.png", "Components/pull_rb_l.png", "Components/pipe.png",
    "Queue/writehead.png", "Components/shaft.png", "Queue/binaryBox.png",
    "UI/cog.png", "UI/dial_on.png", "UI/grey_up.png", "UI/plus_up.png",
    "UI/back.png", "UI/scroll_up.png", "UI/play.png", "UI/floppy.png",
    "UI/levelbutton_border.png", "UI/selection_box.png", "UI/sliderbar.png",
    "UI/clenched_hand.png", "UI/light_green_on.png", "UI/t4.png",
]

TEXTS = ["UI/t0.png", "UI/t1.png", "UI/t2.png", "UI/t3.png", "UI/t4.png",
         "UI/t5.png", "UI/tab1.png", "UI/tab2.png", "UI/tab3.png", "UI/tab4.png",
         "Backgrounds/credits.png", "Backgrounds/folders.png",
         "Backgrounds/success.png", "Backgrounds/failure.png"]


def cell(img, pad=8):
    box = Image.new("RGB", (img.width + pad, img.height + pad), (34, 34, 34))
    box.paste(img, (pad // 2, pad // 2), img if img.mode == "RGBA" else None)
    return box


def icons_sheet():
    items = []
    for rel in ICONS:
        a = Image.open(os.path.join(ROOT, "hd", "x4", rel.replace("/", os.sep))).convert("RGBA")
        b = Image.open(os.path.join(ROOT, "hd", "smooth", rel.replace("/", os.sep))).convert("RGBA")
        items.append((os.path.basename(rel), cell(a), cell(b)))
    cw = max(max(x.width, y.width) for _, x, y in items)
    ch = max(x.height for _, x, _ in items) + 16
    cols = 6
    rows = (len(items) + cols - 1) // cols
    out = Image.new("RGB", (cols * (cw * 2 + 6), rows * ch), (34, 34, 34))
    d = ImageDraw.Draw(out)
    for k, (name, a, b) in enumerate(items):
        x = (k % cols) * (cw * 2 + 6)
        y = (k // cols) * ch
        d.text((x + 4, y + 2), name, fill=(160, 160, 160))
        out.paste(a, (x, y + 14))
        out.paste(b, (x + cw, y + 14))
    out.save(os.path.join(OUT, "hd_icons_cmp.png"))
    print("hd_icons_cmp.png", out.size)


def text_sheet():
    rows = []
    for rel in TEXTS:
        a = Image.open(os.path.join(ROOT, "hd", "x4", rel.replace("/", os.sep))).convert("RGBA")
        b = Image.open(os.path.join(ROOT, "hd", "x4-text", rel.replace("/", os.sep))).convert("RGBA")
        rows.append((rel, a, b))
    W = max(a.width + b.width + 40 for _, a, b in rows)
    H = sum(max(a.height, b.height) + 22 for _, a, b in rows) + 10
    out = Image.new("RGB", (W, H), (34, 34, 34))
    d = ImageDraw.Draw(out)
    y = 4
    for rel, a, b in rows:
        d.text((6, y), rel + "    左=原版×4   右=Consolas Bold", fill=(150, 150, 150))
        out.paste(a, (6, y + 14), a)
        out.paste(b, (a.width + 40, y + 14), b)
        y += max(a.height, b.height) + 22
    out.save(os.path.join(OUT, "hd_text_cmp.png"))
    print("hd_text_cmp.png", out.size)


if __name__ == "__main__":
    for what in (sys.argv[1:] or ["icons", "text"]):
        {"icons": icons_sheet, "text": text_sheet}[what]()
