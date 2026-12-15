"""主菜单 MANUFACTORIA 字标：把 M / N / R 三个字母按描出来的几何重画。

原图是 271x55 的位图，斜笔全是台阶。这里把 M、N、R 的轮廓写成多边形
（N、R 的碗里那个孔单独列出来），在 16 倍画布上：黑底 → 轮廓往里收 1 像素
填竖向灰渐变（顶上 234 收到 184），再降到 8 倍。斜边是真斜线，粗细和该字母的横竖笔一致。

    python tools/hd_logo.py            # -> hd/x8-logo/Manufactoria.png + 对照图
"""

import math
import os

from PIL import Image, ImageChops, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "core", "assets", "Backgrounds", "Manufactoria.png")
OUT_DIR = os.path.join(ROOT, "hd", "x8-logo")
SHOTS = os.path.join(ROOT, "shots")
OUT = 8          # 成品倍数
SS = 2           # 再叠一层超采样（实际 16 倍画）

# 轮廓一律用字形框内的局部坐标；holes 是字母里挖空的孔
GLYPHS = {
    "M": dict(
        box=(0, 0, 57, 55),
        outer=[(0, 0), (14, 0), (28.5, 14.5), (43, 0), (57, 0), (57, 55),
               (43, 55), (43, 13), (28.5, 27.5), (14, 13), (14, 55), (0, 55)],
        holes=[],
        w_top=2.0,
    ),
    "N": dict(
        box=(82, 3, 99, 28),
        # 左竖 + 斜笔 + 右竖；斜笔与左竖之间那条缝往下开口
        outer=[(0, 0), (5, 0), (13, 16), (13, 0), (17, 0), (17, 25),
               (12.5, 25), (4, 7.3), (4, 25), (0, 25)],
        holes=[],
        w_top=1.0,
    ),
    "R": dict(
        box=(215, 3, 232, 28),
        # 竖干 0..5、顶横、碗右 13..17、碗底、斜腿（左上与竖干之间有开口缝）
        outer=[(0, 0), (17, 0), (17, 15), (9, 15), (17, 23), (17, 25),
               (12, 25), (5, 17), (5, 25), (0, 25)],
        holes=[[(5, 4), (13, 4), (13, 11), (5, 11)]],
        w_top=1.0,
    ),
}


def gradient_image(size, h_src, span=16.0):
    """竖向渐变：顶边 234，往下 span 个源像素收到 184，之后平。"""
    w, hh = size
    img = Image.new("RGB", (1, hh))
    px = img.load()
    for y in range(hh):
        t = min(1.0, max(0.0, (y * h_src / float(hh)) / span))
        v = int(round(234 + (184 - 234) * t))
        px[0, y] = (v, v, v)
    return img.resize(size)


def _area(pts):
    s = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        s += x0 * y1 - x1 * y0
    return s / 2.0


def inset_poly(pts, d):
    """把多边形整体往内收 d（d<0 就是外扩），顶点用相邻两条边求交，角是尖的。"""
    pts = list(pts)
    if _area(pts) < 0:
        pts.reverse()
    n = len(pts)
    lines = []
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln          # 顺时针多边形，这个方向指向内部
        lines.append(((p[0] + nx * d, p[1] + ny * d),
                      (q[0] + nx * d, q[1] + ny * d)))
    out = []
    for i in range(n):
        (p1, q1) = lines[i - 1]
        (p2, q2) = lines[i]
        d1 = (q1[0] - p1[0], q1[1] - p1[1])
        d2 = (q2[0] - p2[0], q2[1] - p2[1])
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            out.append(p2)
            continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out


def build(name, spec):
    x0, y0, x1, y1 = spec["box"]
    w, h = x1 - x0, y1 - y0
    k = OUT * SS                                    # 源图 1 像素 = k 画布像素
    pad = 8
    W, H = w * k + pad * 2, h * k + pad * 2

    def T(pts):
        return [(x * k + pad, y * k + pad) for x, y in pts]

    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    d.polygon(T(spec["outer"]), fill=255)
    for p in spec["holes"]:
        d.polygon(T(p), fill=0)
    # 有的字母右边贴边，裁到字形框内
    clip = Image.new("L", (W, H), 0)
    ImageDraw.Draw(clip).rectangle([pad, pad, pad + w * k - 1, pad + h * k - 1],
                                   fill=255)
    mask = ImageChops.multiply(mask, clip)

    inner = Image.new("L", (W, H), 0)
    di = ImageDraw.Draw(inner)
    di.polygon(T(inset_poly(spec["outer"], spec["w_top"])), fill=255)
    for p in spec["holes"]:
        di.polygon(T(inset_poly(p, -spec["w_top"])), fill=0)   # 孔外扩
    inner = ImageChops.multiply(inner, clip)

    box = (pad, pad, pad + w * k, pad + h * k)
    mask, inner = mask.crop(box), inner.crop(box)
    w2, h2 = mask.size

    body = Image.new("RGBA", (w2, h2), (0, 0, 0, 0))
    body.paste((0, 0, 0, 255), (0, 0), mask)
    body.paste(gradient_image((w2, h2), h).convert("RGBA"), (0, 0), inner)

    return body.resize((w * OUT, h * OUT), Image.LANCZOS)


def main():
    src = Image.open(SRC).convert("RGBA")
    big = src.resize((src.width * OUT, src.height * OUT), Image.NEAREST)
    os.makedirs(OUT_DIR, exist_ok=True)

    for name, spec in GLYPHS.items():
        g = build(name, spec)
        x0, y0, x1, y1 = spec["box"]
        # 先把原图这块擦干净，否则旧字的台阶会从新字形边上露出来
        big.paste((0, 0, 0, 0),
                  (max(0, (x0 - 1) * OUT), max(0, (y0 - 1) * OUT),
                   (x1 + 1) * OUT, (y1 + 1) * OUT))
        big.paste(g, (x0 * OUT, y0 * OUT), g.split()[3])
        print("glyph", name, g.size)

    big.save(os.path.join(OUT_DIR, "Manufactoria.png"))

    # 对照：上=原图硬放大，下=新图
    pad = 12
    sheet = Image.new("RGB", (big.width + pad * 2, src.height * OUT * 2 + pad * 3),
                      (250, 250, 250))
    old = src.resize((src.width * OUT, src.height * OUT), Image.NEAREST)
    sheet.paste(Image.alpha_composite(
        Image.new("RGBA", old.size, (250, 250, 250, 255)), old).convert("RGB"),
        (pad, pad))
    sheet.paste(Image.alpha_composite(
        Image.new("RGBA", big.size, (250, 250, 250, 255)), big).convert("RGB"),
        (pad, pad * 2 + old.height))
    os.makedirs(SHOTS, exist_ok=True)
    sheet.save(os.path.join(SHOTS, "logo_new.png"))
    print("sheet", sheet.size)


if __name__ == "__main__":
    main()
