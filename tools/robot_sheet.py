"""机器人图标：原像素 vs 高清，按游戏里的真实尺寸并排（左原图、右高清）。

    python tools/robot_sheet.py out.png [倍数]
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = int(sys.argv[2]) if len(sys.argv) > 2 else 5
font = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 15)

ORDER = ["toaster", "coffee", "lava", "fishbot", "flybot", "catbot", "bearbot", "rcbot",
         "realcarbot", "stiltsbot", "dogbot", "soldier", "officer", "general", "tankbot",
         "spybot", "and", "childbot", "police", "judge", "teacher", "android",
         "academician", "engineer", "rocket", "plane", "rplane", "mech", "seraphim",
         "ophanim", "metatron"]


def find_hd(n):
    for d in ("hd/gen/keyed2", "hd/gen/keyed"):
        p = os.path.join(ROOT, d, n + ".png")
        if os.path.exists(p):
            return Image.open(p).convert("RGBA")
    return None


side = 15 * K
cw, ch = side * 2 + 18, side + 22
COLS = 8
rows = (len(ORDER) + COLS - 1) // COLS
sheet = Image.new("RGB", (cw * COLS, ch * rows), (232, 232, 232))
d = ImageDraw.Draw(sheet)
for i, n in enumerate(ORDER):
    before = Image.open(os.path.join(ROOT, "core", "assets", "Robots", n + ".png")).convert("RGBA")
    before = before.resize((side, side), Image.NEAREST)
    hd = find_hd(n)
    ox = (i % COLS) * cw
    oy = (i // COLS) * ch
    sheet.paste(before, (ox + 2, oy + 18), before)
    d.text((ox + 3, oy + 1), n, font=font, fill=(40, 40, 40))
    if hd:
        after = hd.resize((side, side), Image.LANCZOS)
        sheet.paste(after, (ox + side + 10, oy + 18), after)
out = sys.argv[1]
sheet.save(out)
print(out, sheet.size)
