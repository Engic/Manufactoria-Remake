"""第三轮设计：蛋形轮廓、细箭杆写入器、三箭头等长分支器、无缝人字纹传送带。

只出设计图，不接游戏，不动版本号。
"""
import math
import os
from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = "shots/design"
S = 512
SS = 4
U = S * SS

EDGE = (0x16, 0x16, 0x16)
STEEL_HI = (0xe4, 0xe4, 0xde)
STEEL_DK = (0xa0, 0xa0, 0x99)
RING = (0xf2, 0xf2, 0xec)
CHAR = (0x3a, 0x3a, 0x34)
CHAR_HI = (0x54, 0x54, 0x4c)
INK = {"b": (0x4c, 0x86, 0xe2), "r": (0xd0, 0x2e, 0x2e),
       "g": (0x3a, 0xc6, 0x3a), "y": (0xf2, 0xc6, 0x2e)}
GREY_ARROW = (0x8d, 0x8d, 0x84)


def E(v):
    return int(v * SS)


def mask_dilate(mask, r):
    if r <= 0:
        return mask
    return mask.filter(ImageFilter.GaussianBlur(r * 0.6)).point(
        lambda v: 255 if v > 110 else 0)


def mask_erode(mask, r):
    if r <= 0:
        return mask
    return mask.filter(ImageFilter.GaussianBlur(r * 0.6)).point(
        lambda v: 255 if v > 165 else 0)


def grad(size, top, bot):
    g = Image.new("RGB", (size, size), top)
    d = ImageDraw.Draw(g)
    for y in range(size):
        t = y / max(1, size - 1)
        d.line([(0, y), (size, y)],
               fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return g


def egg_mask():
    """蛋形：细头朝左，粗头朝右（鸡蛋横放）。"""
    m = Image.new("L", (U, U), 0)
    cx, cy = 262.0, 256.0
    a, b = 238.0, 234.0
    pts = []
    for k in range(720):
        t = 2 * math.pi * k / 720
        ct, st = math.cos(t), math.sin(t)
        w = 0.70 + 0.30 * ((ct + 1) / 2.0) ** 0.90
        pts.append(((cx + a * ct) * SS, (cy + b * st * w) * SS))
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m.filter(ImageFilter.GaussianBlur(E(2))).point(
        lambda v: 255 if v > 128 else 0)


def egg_plate():
    """蛋形底板：黑描边 + 暖灰渐变 + 内圈亮边。"""
    mask = egg_mask()
    out = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    black = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    black.paste(EDGE + (255,), (0, 0), mask_dilate(mask, E(9)))
    out.alpha_composite(black)
    plate = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    plate.paste(grad(U, STEEL_HI, STEEL_DK).convert("RGBA"), (0, 0), mask)
    out.alpha_composite(plate)
    band = ImageChops.subtract(mask_erode(mask, E(12)), mask_erode(mask, E(26)))
    ring = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    ring.paste(RING + (235,), (0, 0), band)
    out.alpha_composite(ring)
    return out, mask


def clip(im, mask):
    out = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    return out


def shadow(shape_img, dx=8, dy=12, blur=12, alpha=80):
    lay = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    lay.paste((0, 0, 0, alpha), (0, 0), shape_img.split()[3])
    lay = lay.filter(ImageFilter.GaussianBlur(E(blur)))
    out = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    out.alpha_composite(lay, (E(dx), E(dy)))
    return out


def radial_disc(cx, cy, r, hi=CHAR_HI, lo=CHAR, steps=48):
    lay = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(steps):
        t = i / (steps - 1.0)
        rr = r * (1 - t * 0.97)
        c = tuple(int(hi[k] + (lo[k] - hi[k]) * t) for k in range(3))
        d.ellipse([E(cx - rr), E(cy - rr), E(cx + rr), E(cy + rr)], fill=c + (255,))
    d.arc([E(cx - r), E(cy - r), E(cx + r), E(cy + r)], 190, 340,
          fill=(255, 255, 255, 80), width=E(7))
    return lay


# ---------------------------------------------------------------- 传送带：人字纹（严格周期）
RAIL = 68
FACE_H = S - 2 * RAIL
CHEV_N = 4                      # 4 × 128 = 512，格宽是整数倍周期
PITCH = S / CHEV_N
CHEV_T = 62
CHEV_OUT = 15


CHEV_M = 30          # 人字两端离导轨的留白，避免锯齿顶到导轨


def chev_poly(ax, s0, s1):
    top, bot = CHEV_M, FACE_H - CHEV_M
    h = (bot - top) / 2.0
    cyy = FACE_H / 2.0
    k = 0.70710678
    A0 = (ax + 1.41421356 * s0, cyy)
    T0 = (ax + h + k * s0, top + k * s0)
    B0 = (ax + h + k * s0, bot - k * s0)
    A1 = (ax + 1.41421356 * s1, cyy)
    T1 = (ax + h + k * s1, top + k * s1)
    B1 = (ax + h + k * s1, bot - k * s1)
    return [(x * SS, y * SS) for x, y in (A0, T0, T1, A1, B1, B0)]


def belt_face():
    im = Image.new("RGBA", (U, int(FACE_H * SS)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for y in range(int(FACE_H * SS)):
        t = y / float(FACE_H * SS - 1)
        v = int(0xc8 + (0xac - 0xc8) * t)
        d.line([(0, y), (U, y)], fill=(v, v, v - 5, 255))
    for i in range(-1, CHEV_N + 1):
        ax = i * PITCH
        d.polygon(chev_poly(ax, -CHEV_OUT, CHEV_T + CHEV_OUT), fill=EDGE + (255,))
        d.polygon(chev_poly(ax, 0, CHEV_T), fill=(0x4c, 0x4c, 0x43, 255))
        d.polygon(chev_poly(ax, 0, 14), fill=(0x74, 0x74, 0x68, 255))
        d.polygon(chev_poly(ax, CHEV_T - 16, CHEV_T), fill=(0x33, 0x33, 0x2d, 255))
    return im.resize((S, FACE_H), Image.LANCZOS)


def belt_rails():
    im = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for y0, y1, c0, c1 in ((0, RAIL, 0x5c, 0x22), (S - RAIL, S, 0x3d, 0x1e)):
        for y in range(y0, y1):
            t = (y - y0) / float(RAIL)
            v = int(c0 + (c1 - c0) * t)
            d.line([(0, y * SS), (U, y * SS)], fill=(v, v, v - 5, 255))
    d.line([(0, RAIL * SS), (U, RAIL * SS)], fill=(0x96, 0x96, 0x8c, 255), width=int(11 * SS))
    d.line([(0, (S - RAIL) * SS), (U, (S - RAIL) * SS)],
           fill=(0x7c, 0x7c, 0x72, 255), width=int(11 * SS))
    for cx in (128, 384):
        for cy_ in (34, S - 34):
            r = 13
            d.ellipse([E(cx - r), E(cy_ - r), E(cx + r), E(cy_ + r)],
                      fill=(0xb4, 0xb4, 0xac, 255), outline=EDGE, width=E(7))
    for k in range(26):
        a = int(70 * (1 - k / 26.0) ** 2)
        d.line([(0, E(RAIL + k)), (U, E(RAIL + k))], fill=(0, 0, 0, a), width=SS)
        d.line([(0, E(S - RAIL - k)), (U, E(S - RAIL - k))],
               fill=(0, 0, 0, int(a * 0.5)), width=SS)
    return im.resize((S, S), Image.LANCZOS)


FACE = None
RAILS = None


def belt_frame(phase, n=None):
    """phase 0..1：整幅履带面按 1/5 节距循环滚动（朝左行进）。"""
    global FACE, RAILS
    if FACE is None:
        FACE = belt_face()
        RAILS = belt_rails()
    shift = int(round(PITCH * phase)) % S
    out = RAILS.copy()
    out.alpha_composite(ImageChops.offset(FACE, -shift, 0), (0, RAIL))
    return out


# ---------------------------------------------------------------- 写入器
QUAD = {"r": (180, 270), "b": (-90, 0), "y": (90, 180), "g": (0, 90)}
W_CX, W_CY, W_R = 330, 256, 150


def writer(color):
    im, mask = egg_plate()
    lay = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx, cy, r = W_CX, W_CY, W_R
    lay.alpha_composite(radial_disc(cx, cy, r))
    a0, a1 = QUAD[color]
    sec = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    ImageDraw.Draw(sec).pieslice([E(cx - r), E(cy - r), E(cx + r), E(cy + r)],
                                 a0, a1, fill=INK[color] + (255,))
    lay.alpha_composite(sec)
    d.line([(E(cx - r + 6), E(cy)), (E(cx + r - 6), E(cy))], fill=EDGE, width=E(15))
    d.line([(E(cx), E(cy - r + 6)), (E(cx), E(cy + r - 6))], fill=EDGE, width=E(15))
    d.ellipse([E(cx - r), E(cy - r), E(cx + r), E(cy + r)], outline=EDGE, width=E(14))
    d.ellipse([E(cx - 44), E(cy - 44), E(cx + 44), E(cy + 44)],
              fill=CHAR_HI + (255,), outline=EDGE, width=E(12))
    d.ellipse([E(cx - 29), E(cy - 29), E(cx + 29), E(cy + 29)],
              fill=(0x20, 0x20, 0x1c, 255))
    d.arc([E(cx - 36), E(cy - 36), E(cx + 36), E(cy + 36)], 200, 320,
          fill=(255, 255, 255, 90), width=E(6))

    # 细箭杆：与水平分格线同宽同色，进盘后与分格线并成一条
    d.line([(E(120), E(cy)), (E(cx - r + 2), E(cy))], fill=EDGE, width=E(15))
    # 钝角等腰三角形箭头（整体纯黑，与轮廓同色）
    tip, base, hh = 36, 130, 112
    tri = [(tip, cy), (base, cy - hh), (base, cy + hh)]
    d.polygon([(x * SS, y * SS) for x, y in tri], fill=EDGE + (255,))
    im.alpha_composite(clip(lay, mask))

    gl = Image.new("RGBA", (U, U), (255, 255, 255, 0))
    ImageDraw.Draw(gl).ellipse([E(150), E(24), E(420), E(140)], fill=(255, 255, 255, 80))
    im.alpha_composite(clip(gl.filter(ImageFilter.GaussianBlur(E(12))), mask))
    return im


# ---------------------------------------------------------------- 分支器
B_CX, B_CY = 262, 256
B_L = 184
B_HEAD, B_HW, B_SHAFT = 92, 62, 30


def branch(kind, swap=False):
    """swap=False → _l（上 up、下 down）；True → _r（上下互换，朝向不变）。

    颜色上下顺序必须跟原版素材一致：原版 pull_gy_l.png 是「黄上、绿下」，
    pull_rb_l.png 是「蓝上、红下」。引擎侧 Puller.direct 逐字照抄原版
    Puller.as（gy 分支 fork -= 2），所以只要美术摆放对，语义就自动对。
    """
    up, down = {"rb": ("b", "r"), "gy": ("y", "g")}[kind]
    if swap:
        up, down = down, up
    im, mask = egg_plate()
    lay = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx, cy = B_CX, B_CY

    def arrow(ang, color):
        x1, y1 = cx + B_L * math.cos(ang), cy + B_L * math.sin(ang)
        bx, by = x1 - math.cos(ang) * B_HEAD, y1 - math.sin(ang) * B_HEAD
        px, py = -math.sin(ang), math.cos(ang)
        pts = [(cx + px * B_SHAFT, cy + py * B_SHAFT),
               (bx + px * B_SHAFT, by + py * B_SHAFT),
               (bx + px * B_HW, by + py * B_HW), (x1, y1),
               (bx - px * B_HW, by - py * B_HW),
               (bx - px * B_SHAFT, by - py * B_SHAFT),
               (cx - px * B_SHAFT, cy - py * B_SHAFT)]
        art = Image.new("RGBA", (U, U), (0, 0, 0, 0))
        ad = ImageDraw.Draw(art)
        poly = [(x * SS, y * SS) for x, y in pts]
        ad.polygon(poly, fill=color + (255,))
        ad.line(poly + [poly[0]], fill=EDGE + (255,), width=E(14), joint="curve")
        lay.alpha_composite(art)

    arrow(math.pi, GREY_ARROW)
    arrow(-math.pi / 2, INK[up])
    arrow(math.pi / 2, INK[down])

    im.alpha_composite(clip(lay, mask))

    # 输入端：黑色直圆筒 + 伸进盘内的直管（可凸出盘外）
    tube = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    td = ImageDraw.Draw(tube)
    td.rounded_rectangle([E(262), E(cy - 46), E(504), E(cy + 46)], radius=E(42),
                         fill=(0x26, 0x26, 0x22, 255), outline=EDGE, width=E(12))
    td.ellipse([E(424), E(cy - 46), E(504), E(cy + 46)], fill=(0x2e, 0x2e, 0x29, 255),
               outline=EDGE, width=E(12))
    td.ellipse([E(436), E(cy - 30), E(485), E(cy + 30)], fill=(0x08, 0x08, 0x07, 255))
    td.arc([E(430), E(cy - 39), E(498), E(cy + 24)], -82, 30,
           fill=(0x76, 0x76, 0x6c, 255), width=E(7))
    im.alpha_composite(tube)

    hub = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    hub.alpha_composite(radial_disc(cx, cy, 56))
    hd = ImageDraw.Draw(hub)
    hd.ellipse([E(cx - 56), E(cy - 56), E(cx + 56), E(cy + 56)], outline=EDGE, width=E(13))
    hd.ellipse([E(cx - 24), E(cy - 24), E(cx + 24), E(cy + 24)],
               fill=CHAR_HI + (255,), outline=EDGE, width=E(9))
    hd.ellipse([E(cx - 12), E(cy - 12), E(cx + 12), E(cy + 12)],
               fill=(0x20, 0x20, 0x1c, 255))
    im.alpha_composite(hub)

    gl = Image.new("RGBA", (U, U), (255, 255, 255, 0))
    ImageDraw.Draw(gl).ellipse([E(150), E(24), E(420), E(140)], fill=(255, 255, 255, 80))
    im.alpha_composite(clip(gl.filter(ImageFilter.GaussianBlur(E(12))), mask))
    return im


def main():
    for f in range(5):
        fr = belt_frame(f / 5.0)
        for pref, tf in (("l", lambda x: x),
                         ("r", lambda x: x.transpose(Image.FLIP_LEFT_RIGHT)),
                         ("u", lambda x: x.transpose(Image.ROTATE_270)),
                         ("d", lambda x: x.transpose(Image.ROTATE_90))):
            tf(fr).save(os.path.join(OUT, "belt_%s_%d.png" % (pref, f)))
    for c in "brgy":
        writer(c).save(os.path.join(OUT, "push_%s_l.png" % c))
    for kind in ("rb", "gy"):
        branch(kind).save(os.path.join(OUT, "pull_%s_l.png" % kind))
        branch(kind, swap=True).save(os.path.join(OUT, "pull_%s_r.png" % kind))
    print("ok")


if __name__ == "__main__":
    main()
