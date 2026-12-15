"""把 n 个像素机器人按 2x2 拼成一张洋红底参考图，交给 image_edit 一次画四个。

    python tools/robot_sheet4.py batch1 toaster coffee lava fishbot
"""
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "core", "assets", "Robots")
OUT = os.path.join(ROOT, "hd", "ref")
K = 20
CELL = 15 * K + 40          # 340
BG = (255, 0, 255, 255)

name = sys.argv[1]
robots = sys.argv[2:]
sheet = Image.new("RGBA", (CELL * 2, CELL * 2), BG)
for i, r in enumerate(robots[:4]):
    im = Image.open(os.path.join(SRC, r + ".png")).convert("RGBA")
    big = im.resize((im.width * K, im.height * K), Image.NEAREST)
    x = (i % 2) * CELL + (CELL - big.width) // 2
    y = (i // 2) * CELL + (CELL - big.height) // 2
    sheet.paste(big, (x, y), big)
p = os.path.join(OUT, "quad_" + name + ".png")
sheet.save(p)
print(p, sheet.size, robots)
