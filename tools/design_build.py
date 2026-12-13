"""组装设计稿：把 AI 出的白底图扣底归一化、派生颜色变体、补画传送带与准星光标，
输出到 shots/design/（只做设计预览，不接入游戏、不动版本号）。"""
import math
import os
from PIL import Image, ImageDraw, ImageFilter, ImageChops

OUT = "shots/design"
S = 512
EDGE = (0x16, 0x16, 0x16)

INK = {"b": (0x4c, 0x86, 0xe2), "r": (0xd0, 0x2e, 0x2e),
       "g": (0x3a, 0xc6, 0x3a), "y": (0xf2, 0xc6, 0x2e)}


# ---------------------------------------------------------------- 工具
def key_white(path, thresh=44):
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    for pt in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        ImageDraw.floodfill(im, pt, (0, 0, 0, 0), thresh=thresh)
    px = im.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a and r > 238 and g > 238 and b > 238:
                px[x, y] = (255, 255, 255, 0)
    return im.crop(im.getbbox())


def fit(im, size=S, margin=0.0):
    w, h = im.size
    k = size * (1 - margin) / max(w, h)
    im = im.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return canvas


def variant(im, src, dst, region=None):
    """把图里某个色相（blue / red）换成另一个，保留明暗；region 限定只改一块区域。"""
    px = im.load()
    x0, y0, x1, y1 = [int(v) for v in (region or (0, 0, im.width, im.height))]
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b, a = px[x, y]
            if not a:
                continue
            ok = {"b": b > r + 30 and b > g + 16,
                  "r": r > g + 45 and r > b + 45}[src]
            if not ok:
                continue
            v = max(r, g, b) / 255.0
            t = INK[dst]
            px[x, y] = (min(255, int(t[0] * v)), min(255, int(t[1] * v)),
                        min(255, int(t[2] * v)), a)
    return im


# ---------------------------------------------------------------- 传送带（程序生成，可无缝循环）
SS = 4
U = S * SS


def belt_frame(phase, n=6):
    """一格履带：上下两条深灰导轨（带铆钉），中间浅灰履带面上 5 条深灰斜纹（帧间平移）。"""
    im = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rail = 68
    for y in range(rail, S - rail):
        t = (y - rail) / max(1, (S - 2 * rail))
        v = int(0xd2 + (0xb8 - 0xd2) * t)
        d.line([(0, y * SS), (U, y * SS)], fill=(v, v, v - 4, 255), width=SS)
    # 斜纹（左倾 62°，帧间整体平移 → 履带往左跑）
    pitch = S / n
    bw, dx = 40, 290
    for i in range(-1, n + 2):
        x0 = (i + phase) * pitch
        pts = [(x0, 0), (x0 + bw, 0), (x0 + bw - dx, S), (x0 - dx, S)]
        pts = [(x * SS, y * SS) for x, y in pts]
        d.polygon(pts, fill=(0x44, 0x44, 0x3c, 255))
        d.line(pts + [pts[0]], fill=EDGE + (255,), width=int(8 * SS), joint="curve")
    # 导轨
    for y0, y1 in ((0, rail), (S - rail, S)):
        for y in range(y0, y1):
            t = (y - y0) / rail
            v = int(0x5c + (0x22 - 0x5c) * t) if y0 == 0 else int(0x3d + (0x1e - 0x3d) * t)
            d.line([(0, y * SS), (U, y * SS)], fill=(v, v, v - 5, 255), width=SS)
    d.line([(0, rail * SS), (U, rail * SS)], fill=(0x96, 0x96, 0x8c, 255), width=int(11 * SS))
    d.line([(0, (S - rail) * SS), (U, (S - rail) * SS)],
           fill=(0x7c, 0x7c, 0x72, 255), width=int(11 * SS))
    for cx in (128, 384):
        for cy in (34, S - 34):
            r = 13
            d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS],
                      fill=(0xb4, 0xb4, 0xac, 255), outline=EDGE, width=int(7 * SS))
            d.ellipse([(cx - r * 0.4) * SS, (cy - r * 0.6) * SS,
                       (cx + r * 0.2) * SS, (cy - r * 0.05) * SS],
                      fill=(0xea, 0xea, 0xe2, 255))
    # 带面内侧投影（用叠加层做真正的 alpha 混合）
    ov = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for k in range(34):
        a = int(72 * (1 - k / 34.0) ** 2)
        od.line([(0, (rail + k) * SS), (U, (rail + k) * SS)], fill=(0, 0, 0, a),
                width=SS)
        od.line([(0, (S - rail - k) * SS), (U, (S - rail - k) * SS)],
                fill=(0, 0, 0, int(a * 0.55)), width=SS)
    im.alpha_composite(ov)
    return im.resize((S, S), Image.LANCZOS)


def belt_frame_b(phase, n=4):
    """方案 B：宽履带板（4 块/格），块间留透明沟槽，块面带一点倾斜与高光。"""
    im = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rail = 68
    for y in range(rail, S - rail):
        t = (y - rail) / max(1, (S - 2 * rail))
        v = int(0xd8 + (0xbe - 0xd8) * t)
        d.line([(0, y * SS), (U, y * SS)], fill=(v, v, v - 4, 255), width=SS)
    pitch = S / n
    for i in range(-1, n + 1):
        x0 = (i + phase) * pitch
        w, dx = 74, 26
        top, bot = rail + 18, S - rail - 18
        pts = [(x0, top), (x0 + w, top), (x0 + w - dx, bot), (x0 - dx, bot)]
        pts = [(x * SS, y * SS) for x, y in pts]
        d.polygon(pts, fill=(0x3c, 0x3c, 0x35, 255))
        d.line(pts + [pts[0]], fill=EDGE + (255,), width=int(9 * SS), joint="curve")
        d.line([(x0 + 14, top + 20), (x0 + 14 - dx, bot - 20)],
               fill=(0x6c, 0x6c, 0x62, 255), width=int(8 * SS))
    for y0, y1 in ((0, rail), (S - rail, S)):
        for y in range(y0, y1):
            t = (y - y0) / rail
            v = int(0x5c + (0x22 - 0x5c) * t) if y0 == 0 else int(0x3d + (0x1e - 0x3d) * t)
            d.line([(0, y * SS), (U, y * SS)], fill=(v, v, v - 5, 255), width=SS)
    d.line([(0, rail * SS), (U, rail * SS)], fill=(0x96, 0x96, 0x8c, 255), width=int(11 * SS))
    d.line([(0, (S - rail) * SS), (U, (S - rail) * SS)],
           fill=(0x7c, 0x7c, 0x72, 255), width=int(11 * SS))
    for cx in (128, 384):
        for cy in (34, S - 34):
            r = 13
            d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS],
                      fill=(0xb4, 0xb4, 0xac, 255), outline=EDGE, width=int(7 * SS))
    return im.resize((S, S), Image.LANCZOS)


def belts():
    frames = [belt_frame(f / 5.0) for f in range(5)]
    frames_b = [belt_frame_b(f / 5.0) for f in range(5)]
    out = {"l": frames,
           "r": [f.transpose(Image.FLIP_LEFT_RIGHT) for f in frames],
           "u": [f.transpose(Image.ROTATE_270) for f in frames],
           "d": [f.transpose(Image.ROTATE_90) for f in frames],
           "bl": frames_b,
           "br": [f.transpose(Image.FLIP_LEFT_RIGHT) for f in frames_b],
           "bu": [f.transpose(Image.ROTATE_270) for f in frames_b],
           "bd": [f.transpose(Image.ROTATE_90) for f in frames_b]}
    return out


# ---------------------------------------------------------------- 准星光标（程序生成）
def bar(d, x0, y0, x1, y1, w, color, caps=True):
    r = w / 2
    d.line([(x0, y0), (x1, y1)], fill=color, width=int(w))
    if caps:
        for x, y in ((x0, y0), (x1, y1)):
            d.ellipse([x - r, y - r, x + r, y + r], fill=color)


def cur_select(size=128):
    F = 4
    n = size * F
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = n / 2
    arms = [(c + 14 * F, c, c + 56 * F, c), (c - 14 * F, c, c - 56 * F, c),
            (c, c + 14 * F, c, c + 56 * F), (c, c - 14 * F, c, c - 56 * F)]
    for x0, y0, x1, y1 in arms:
        bar(d, x0, y0, x1, y1, 19 * F, (255, 255, 255, 255))
    for x0, y0, x1, y1 in arms:
        bar(d, x0, y0, x1, y1, 13 * F, EDGE + (255,))
    # 四角括号
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = c + sx * 46 * F, c + sy * 46 * F
            segs = [((x, y), (x + sx * 20 * F, y)), ((x, y), (x, y + sy * 20 * F))]
            for a, b in segs:
                bar(d, a[0], a[1], b[0], b[1], 18 * F, (255, 255, 255, 255))
            for a, b in segs:
                bar(d, a[0], a[1], b[0], b[1], 12 * F, EDGE + (255,))
    return im.resize((size, size), Image.LANCZOS)


def cur_x(size=128):
    F = 4
    n = size * F
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a, b = 26 * F, (size - 26) * F
    for w, c in ((20 * F, (255, 255, 255, 255)), (13 * F, EDGE + (255,))):
        bar(d, a, a, b, b, w, c)
        bar(d, b, a, a, b, w, c)
    return im.resize((size, size), Image.LANCZOS)


def glove_silhouette(parts, outset=22):
    """按部件并集出手套剪影：黑描边 + 白填充（一次成形，避免手指画成竖条）。"""
    m = Image.new("L", (512, 512), 0)
    d = ImageDraw.Draw(m)
    for kind, box, rad in parts:
        if kind == "r":
            d.rounded_rectangle(box, radius=rad, fill=255)
        else:
            d.ellipse(box, fill=255)
    out = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    black = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    big = m.filter(ImageFilter.GaussianBlur(outset * 0.6)).point(lambda v: 255 if v > 110 else 0)
    black.paste(EDGE + (255,), (0, 0), big)
    out.alpha_composite(black)
    white = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    white.paste((255, 255, 255, 255), (0, 0), m)
    out.alpha_composite(white)
    return out


def cur_fist(size=128):
    """米老鼠式白手套握拳（3 指 + 拇指），手背朝外，圆胖可爱。"""
    body = [("r", (126, 176, 386, 412), 118)]
    knuck = [("e", (x - 56, 128, x + 56, 240), 0) for x in (184, 262, 340)]
    thumb = [("r", (344, 194, 484, 336), 66)]
    im = glove_silhouette(body + knuck + thumb, outset=16)
    d = ImageDraw.Draw(im)
    for x in (223, 301):                              # 指节分隔
        d.line([(x, 138), (x, 200)], fill=EDGE + (255,), width=9)
    d.arc([318, 196, 430, 322], 216, 24, fill=EDGE + (255,), width=9)   # 虎口
    cuff = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    ImageDraw.Draw(cuff).rounded_rectangle([150, 376, 374, 468], radius=44,
                                          fill=(255, 255, 255, 255),
                                          outline=EDGE + (255,), width=16)
    im.alpha_composite(cuff)
    d = ImageDraw.Draw(im)
    for y in (408, 438):
        d.line([(180, y), (344, y)], fill=EDGE + (255,), width=8)
    return im.resize((size, size), Image.LANCZOS)


def cur_point(size=128):
    """米老鼠式白手套指向（食指 + 2 蜷指 + 拇指），手背朝外，圆胖可爱。"""
    body = [("r", (118, 214, 372, 436), 108)]
    knuck = [("e", (x - 44, 196, x + 44, 284), 0) for x in (300, 366)]
    index = [("r", (188, 44, 272, 330), 42)]
    thumb = [("r", (336, 240, 470, 372), 60)]
    im = glove_silhouette(body + knuck + index + thumb, outset=16)
    d = ImageDraw.Draw(im)
    d.line([(333, 204), (333, 254)], fill=EDGE + (255,), width=9)
    d.arc([312, 238, 420, 356], 216, 24, fill=EDGE + (255,), width=9)   # 虎口
    cuff = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    ImageDraw.Draw(cuff).rounded_rectangle([132, 404, 356, 496], radius=44,
                                          fill=(255, 255, 255, 255),
                                          outline=EDGE + (255,), width=16)
    im.alpha_composite(cuff)
    d = ImageDraw.Draw(im)
    for y in (436, 466):
        d.line([(162, y), (326, y)], fill=EDGE + (255,), width=8)
    return im.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------- 组装
def main():
    arts = {}
    arts["source"] = fit(key_white(os.path.join(OUT, "g_source.png")), margin=0.02)
    arts["dest"] = fit(key_white(os.path.join(OUT, "g_dest.png")))
    arts["select_cursor"] = cur_select()
    arts["move_cursor"] = fit(key_white(os.path.join(OUT, "g_move2.png")), 128)
    arts["fist_cursor"] = cur_fist()
    arts["point_cursor"] = cur_point()
    arts["x_cursor"] = cur_x()
    for n, a in arts.items():
        a.save(os.path.join(OUT, n + ".png"))
    print("saved", len(arts))


if __name__ == "__main__":
    main()
