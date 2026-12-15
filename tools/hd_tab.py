"""书架签条重绘：几何图形 + 干净的斜边 + Consolas Bold 字（不再拿马赛克图上涂）。

原图结构（逐行量出来的）：
    顶边一条亮线 → 中间平涂色 → 左边沿一条亮线 → 右边沿一条暗线
    左边是斜的（每行往左约 0.45 像素），右边贴到画布边缘被切平。

这里照这个结构重画：先在 32 倍上画矢量色块（多边形 + 边线），再降到 8 倍，
所以斜边是真正的斜线，不会出现台阶或波浪。字按原图墨迹框定字号并居中。

    python tools/hd_tab.py            # 全部签条 -> hd/x8-tab/
"""

import os
import sys
from collections import Counter

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "core", "assets")
OUT = os.path.join(ROOT, "hd")
FONT_PATH = r"C:\Windows\Fonts\consolab.ttf"
S = 8                                   # 主版倍数
S_LIST = (8, 4)                         # 同时出一份 4 倍，方便接回现有 4 倍素材包
SS = 4                                  # 内部超采样倍数

TABS = [
    ("UI/t0.png", "Intro."), ("UI/t1.png", "Branch"),
    ("UI/t2.png", "Writing"), ("UI/t3.png", "Colors"),
    ("UI/t4.png", "Binary"), ("UI/t5.png", "Epilog."),
    ("UI/tab1.png", "Orientation"), ("UI/tab2.png", "Writing"),
    ("UI/tab3.png", "Colors"), ("UI/tab4.png", "Binary"),
]


def _mode(colors):
    c = Counter(c for c in colors if c[3] > 40)
    return c.most_common(1)[0][0] if c else (128, 128, 128, 255)


def geometry(px, w, h):
    """量出左边沿斜率和右边沿位置，顺便取四种颜色（都取众数，避开字）。"""
    left = []
    for y in range(h):
        xs = [x for x in range(w) if px[x, y][3] > 10]
        if xs:
            left.append((y, min(xs), max(xs)))
    x_top = left[0][1]
    x_bot = left[-1][1]
    body = [px[x, y] for y in range(1, h) for x in range(w // 2, w - 1)]
    top = _mode([px[x, 0] for x in range(x_top, w)])
    edge_l = _mode([px[a, y] for y, a, _ in left])
    edge_r = _mode([px[b, y] for y, _, b in left])
    return dict(x_top=x_top, x_bot=x_bot, base=_mode(body), top=top,
                edge_l=edge_l, edge_r=edge_r)


def ink_box(px, w, h, base):
    """原图里字的墨迹范围（阈值取底色亮度的一半），用来定字号和位置。"""
    lim = (sum(base[:3]) / 3.0) * 0.5
    xs, ys = [], []
    for y in range(1, h):
        for x in range(2, w - 1):
            c = px[x, y]
            if c[3] > 40 and sum(c[:3]) / 3.0 < lim:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return (min(xs), min(ys), max(xs) + 1, max(ys) + 1)


def draw_tab(geo, w, h, text, out_size, text_fg, ink):
    W, H = out_size
    img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    sx, sy = W * SS / float(w), H * SS / float(h)

    def P(x, y):
        return (x * sx, y * sy)

    x_top, x_bot = geo["x_top"] - 0.5, geo["x_bot"] - 0.5
    d.polygon([P(x_top, 0), P(w, 0), P(w, h), P(x_bot, h)], fill=geo["base"])
    d.rectangle([P(x_top, 0), P(w, 1)], fill=geo["top"])                 # 顶边亮线
    d.line([P(x_top, 0), P(x_bot, h)], fill=geo["edge_l"],
           width=max(2, int(1.0 * sx)))                                  # 左边沿亮线
    d.line([P(w - 1, 0), P(w - 1, h)], fill=geo["edge_r"],
           width=max(2, int(1.0 * sx)))                                  # 右边沿暗线
    img = img.resize((W, H), Image.LANCZOS)

    # 字：按原图墨迹范围定字号，再在同一个框里居中
    x0, y0, x1, y1 = ink
    tx0, ty0 = x0 * W / float(w), y0 * H / float(h)
    tw, th = (x1 - x0) * W / float(w), (y1 - y0) * H / float(h)
    font = ImageFont.truetype(FONT_PATH, 6)
    for size in range(6, 600):
        f = ImageFont.truetype(FONT_PATH, size)
        l, t, r, b = f.getbbox(text)
        if (r - l) > tw * 1.02 or (b - t) > th * 1.02:
            break
        font = f
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((0, 0), text, font=font, fill=text_fg, anchor="la")
    bb = layer.getbbox()
    dx = tx0 + (tw - (bb[2] - bb[0])) / 2.0 - bb[0]
    dy = ty0 + (th - (bb[3] - bb[1])) / 2.0 - bb[1]
    img.paste(layer, (int(round(dx)), int(round(dy))), layer)
    return img


def main():
    picks = [a.lower() for a in sys.argv[1:]]
    for rel, text in TABS:
        if picks and not any(p in rel.lower() for p in picks):
            continue
        src = Image.open(os.path.join(ASSETS, rel.replace("/", os.sep))).convert("RGBA")
        px = src.load()
        w, h = src.size
        geo = geometry(px, w, h)
        ink = ink_box(px, w, h, geo["base"]) or (geo["x_top"] + 2, 2, w - 2, h - 2)
        img = draw_tab(geo, w, h, text, (w * S, h * S), (0, 0, 0, 255), ink)
        for s in S_LIST:
            im = img if s == S else draw_tab(geo, w, h, text, (w * s, h * s),
                                             (0, 0, 0, 255), ink)
            dst = os.path.join(OUT, "x%d-tab" % s, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            im.save(dst)
        print("tab", rel, img.size, text, "ink", ink)


if __name__ == "__main__":
    main()

