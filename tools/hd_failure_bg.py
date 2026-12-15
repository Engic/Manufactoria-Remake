"""生成失败判决页背景：三张等高的圆角卡片，直接按 4 倍尺寸画（真高清，不是放大）。

原图 `assets/Backgrounds/failure.png`（320×240）三张卡片一张都不完整：左卡顶边完整、底边掉在
页外，中卡顶边在页外、底边完整，右卡顶边低 2px、底边同样掉在页外。之前用"拼母卡 + 9 宫格拉
伸"重排，圆角是 1px 台阶拼出来的，放大到 960 宽之后满屏毛刺，所以改成直接按数学画。

配色从原图采样（页面底色和卡片内部同值，卡片全靠四边渐变才看得出来）：

    底色 (114,9,10)   上/左内阴影 → (93,11,13)   下/右暖光 → (138,53,36)
    上、左衰减 10.5px  右 9.5px  下 12.5px      圆角半径 5px

阴影/暖光按"离哪条边最近、法线朝哪"算，两条边叠加（角上本来就比边上暗一点，原图也是）。
输出 1280×960 到 `hd/gen/bg/failure.png`，同时降采样成 320×240 覆盖 `assets/` 里那张。

    python tools/hd_failure_bg.py
"""

import math
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET = os.path.join(ROOT, "core", "assets", "Backgrounds", "failure.png")
HD_OUT = os.path.join(ROOT, "hd", "gen", "bg", "failure.png")

S = 4                                    # 4 倍
W, H = 320, 240
PAGE = (114, 9, 10)
DARK = (93, 11, 13)                      # 上/左内阴影最深处
GLOW = (138, 53, 36)                     # 下/右暖光最亮处
PANELS = [(7, 102), (106, 213), (216, 313)]
TOP_Y, BOT_Y = 8, 210
RADIUS = 5.0
L_DARK = 10.5                            # 上/左阴影衰减长度
L_RIGHT = 9.5
L_BOTTOM = 12.5


def draw_card(img, x0, x1):
    """把一张卡片（含四边渐变）画到 img 上，坐标是逻辑 320 空间。"""
    px = img.load()
    hw = (x1 - x0 + 1) / 2.0
    hh = (BOT_Y - TOP_Y + 1) / 2.0
    cx = x0 + hw
    cy = TOP_Y + hh
    r = RADIUS

    # 4 倍画出整张卡片，逐像素算距离/法线
    w_hd = int(round((x1 - x0 + 1) * S))
    h_hd = int(round((BOT_Y - TOP_Y + 1) * S))
    card = Image.new("RGB", (w_hd, h_hd), PAGE)
    cpx = card.load()
    for j in range(h_hd):
        ly = TOP_Y + (j + 0.5) / S               # 逻辑坐标
        for i in range(w_hd):
            lx = x0 + (i + 0.5) / S
            qx = abs(lx - cx) - (hw - r)
            qy = abs(ly - cy) - (hh - r)
            ax = max(qx, 0.0)
            ay = max(qy, 0.0)
            d = math.hypot(ax, ay) + min(max(qx, qy), 0.0) - r   # <0 在里面
            if d > 0:
                continue
            dist = -d
            # 外法线
            if qx > 0 and qy > 0:
                nx = math.copysign(qx, lx - cx) / math.hypot(qx, qy)
                ny = math.copysign(qy, ly - cy) / math.hypot(qx, qy)
            elif qx > qy:
                nx, ny = (1.0 if lx > cx else -1.0), 0.0
            else:
                nx, ny = 0.0, (1.0 if ly > cy else -1.0)

            dark = max(0.0, -nx) * max(0.0, 1 - dist / L_DARK) + \
                max(0.0, -ny) * max(0.0, 1 - dist / L_DARK)
            gl_r = max(0.0, nx) * max(0.0, 1 - dist / L_RIGHT)
            gl_b = max(0.0, ny) * max(0.0, 1 - dist / L_BOTTOM)
            dark = min(1.0, dark)
            glow = min(1.0, gl_r + gl_b)

            col = [PAGE[k] + dark * (DARK[k] - PAGE[k]) + glow * (GLOW[k] - PAGE[k])
                   for k in range(3)]
            cpx[i, j] = tuple(max(0, min(255, int(round(v)))) for v in col)

    # 圆角外的抗锯齿：用 4 倍掩盖一下边缘
    mask = Image.new("L", (w_hd, h_hd), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, w_hd - 1, h_hd - 1], radius=r * S, fill=255)
    base = Image.new("RGB", (w_hd, h_hd), PAGE)
    base.paste(card, (0, 0), mask)
    img.paste(base, (int(round(x0 * S)), int(round(TOP_Y * S))))


def main():
    hd = Image.new("RGB", (W * S, H * S), PAGE)
    for x0, x1 in PANELS:
        draw_card(hd, x0, x1)
    os.makedirs(os.path.dirname(HD_OUT), exist_ok=True)
    hd.save(HD_OUT)
    hd.resize((W, H), Image.LANCZOS).save(ASSET)
    print("bg ->", HD_OUT)


if __name__ == "__main__":
    main()
