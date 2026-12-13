"""HD Q 版卡通风元件 / 光标设计稿生成器（只出设计图，不接进游戏）。

输出到 shots/design/：
  元件单帧 512px、整条动画序列、光标 128px、对照表、1:1 盘面预演。
风格锚点：本项目自己的 HD UI（黑描边 #161616 + 内圈亮边 + 暖灰底 #c6c6c1 + 渐变），
颜色取自 hd/gen/ui/{blue,red,green,yellow}_up.png。
"""
import os
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join("shots", "design")

# ---------------- 调色板（对齐 HD UI） ----------------
EDGE = (0x16, 0x16, 0x16)
WHITE = (0xff, 0xff, 0xff, 255)
STEEL_HI = (0xdd, 0xdd, 0xd7)
STEEL = (0xc6, 0xc6, 0xc1)
STEEL_DK = (0x9a, 0x9a, 0x94)
CHAR = (0x3a, 0x3a, 0x34)
CHAR_HI = (0x50, 0x50, 0x49)
INK = {
    "b": (0x4c, 0x86, 0xe2),
    "r": (0xd0, 0x2e, 0x2e),
    "g": (0x3a, 0xc6, 0x3a),
    "y": (0xf2, 0xc6, 0x2e),
}
OLIVE = (0xd9, 0xd7, 0x16)

S = 512          # 一格的成品边长（f = 512/15 ≈ 34.13）
SS = 4           # 超采样
U = S * SS


def px(*vals):
    return [v * SS for v in vals]


def new_cell(box=(0, 0, S, S)):
    im = Image.new("RGBA", (U, U), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def down(im, size=S):
    return im.resize((size, size), Image.LANCZOS)


def grad_v(size, top, bot, y0=0, y1=None):
    y1 = size if y1 is None else y1
    g = Image.new("RGB", (size, size), top)
    d = ImageDraw.Draw(g)
    for y in range(size):
        t = min(1.0, max(0.0, y / max(1, size - 1)))
        c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (size, y)], fill=c)
    return g


def fill_shape(im, mask_draw, mask_box, color_top, color_bot, radius=0):
    """用竖渐变填充形状（圆角矩形/椭圆都走这个）。"""
    mask = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(mask)
    mask_box = [v * SS for v in mask_box]
    if radius == "ellipse":
        md.ellipse(mask_box, fill=255)
    else:
        md.rounded_rectangle(mask_box, radius=int(radius * SS), fill=255)
    g = grad_v(im.size[0], color_top, color_bot)
    im.paste(g, (0, 0), mask)


def stroke_outline(im, radius, box, width, color=EDGE):
    d = ImageDraw.Draw(im)
    b = [v * SS for v in box]
    if radius == "ellipse":
        for i in range(width):
            d.ellipse([b[0] - i * SS // 2, b[1] - i * SS // 2,
                       b[2] + i * SS // 2, b[3] + i * SS // 2],
                      outline=color, width=max(1, SS // 2))
    else:
        d.rounded_rectangle(b, radius=int(radius * SS), outline=color,
                            width=int(width * SS))


def gloss(im, box, alpha=70):
    """左上高光。"""
    lay = Image.new("RGBA", im.size, (255, 255, 255, 0))
    d = ImageDraw.Draw(lay)
    b = [v * SS for v in box]
    d.ellipse(b, fill=(255, 255, 255, alpha))
    lay = lay.filter(ImageFilter.GaussianBlur(6 * SS))
    im.alpha_composite(lay)


def plate(box=(8, 8, S - 8, S - 8), radius=110, hi=STEEL_HI, lo=STEEL_DK,
          edge=EDGE, ew=15):
    """通用底板：黑描边 + 暖灰渐变 + 左上高光 + 内圈亮边。"""
    im, d = new_cell()
    fill_shape(im, d, box, hi, lo, radius)
    # 内圈亮边（跟 HD 按钮同款）
    inner = [box[0] + 20, box[1] + 20, box[2] - 20, box[3] - 20]
    d2 = ImageDraw.Draw(im)
    d2.rounded_rectangle([v * SS for v in inner], radius=int((radius - 20) * SS),
                         outline=(0xf2, 0xf2, 0xec, 255), width=int(9 * SS))
    stroke_outline(im, radius, box, ew)
    gloss(im, (box[0] + 30, box[1] + 26, box[0] + 210, box[1] + 150), 90)
    return im


def drum(cx, cy, r, hi=CHAR_HI, lo=CHAR, ring=STEEL):
    """中央鼓/轮：黑边 + 深灰鼓面 + 顶高光。"""
    im, d = new_cell()
    fill_shape(im, d, (cx - r, cy - r, cx + r, cy + r), hi, lo, "ellipse")
    stroke_outline(im, "ellipse", (cx - r, cy - r, cx + r, cy + r), 13)
    gloss(im, (cx - r * 0.7, cy - r * 0.85, cx + r * 0.1, cy - r * 0.1), 80)
    return im


def arrow_left(x0, x1, cy, shaft, head, color=(0xd9, 0xd9, 0xd3), ew=13):
    """朝左的粗箭头（Q 版：钝头、圆角、黑描边）。"""
    im, d = new_cell()
    tip = x0
    pts = [(tip, cy), (tip + head, cy - head * 0.85), (tip + head, cy - shaft),
           (x1, cy - shaft), (x1, cy + shaft), (tip + head, cy + shaft),
           (tip + head, cy + head * 0.85)]
    d.polygon([(x * SS, y * SS) for x, y in pts], fill=color + (255,))
    d.line([(x * SS, y * SS) for x, y in pts] + [(pts[0][0] * SS, pts[0][1] * SS)],
           fill=EDGE, width=int(ew * SS), joint="curve")
    gloss(im, (tip + head * 0.3, cy - shaft * 0.9, x1, cy - shaft * 0.1), 90)
    return im


def capsule(box, color, ew=12):
    im, d = new_cell()
    fill_shape(im, d, box, tuple(min(255, int(c * 1.25)) for c in color), color, 999)
    stroke_outline(im, 999, box, ew)
    gloss(im, (box[0] + 18, box[1] + 10, box[0] + (box[2] - box[0]) * 0.5,
               box[1] + (box[3] - box[1]) * 0.5), 120)
    return im


# ---------------------------------------------------------------- 元件
def belt(direction, frame):
    """传送带单帧。方向 l/r 竖条 5 帧，u/d 横条 5 帧；这里出 512 单帧。"""
    im, d = new_cell()
    off = frame / 5.0
    horiz = direction in ("l", "r")
    if horiz:
        rails = [(0, 0, S, 88), (0, S - 88, S, S)]
        deck = (0, 88, S, S - 88)
    else:
        rails = [(0, 0, 88, S), (S - 88, 0, S, S)]
        deck = (88, 0, S - 88, S)
    fill_shape(im, d, deck, (0xe6, 0xe6, 0xe0), (0xc4, 0xc4, 0xbe), 0)
    # 履带板：沿运动方向排 5 片，菱形/人字，帧间整体平移
    n = 5
    step = S / n
    for i in range(n):
        t = (i + off) % n
        base = (t - 1) * step
        if horiz:
            x0 = base
            w = step * 0.62
            h = deck[3] - deck[1]
            pts = [(x0, deck[1] + 16), (x0 + w, deck[1] + 16),
                   (x0 + w - h * 0.34, deck[1] + h * 0.5),
                   (x0 + w, deck[3] - 16), (x0, deck[3] - 16),
                   (x0 - h * 0.34 + w * 0.0, deck[1] + h * 0.5)]
            if direction == "r":
                pts = [(S - x, y) for x, y in pts]
        else:
            y0 = base
            hh = step * 0.62
            w = deck[2] - deck[0]
            pts = [(deck[0] + 16, y0), (deck[0] + 16, y0 + hh),
                   (deck[0] + w * 0.5, y0 + hh - w * 0.34),
                   (deck[2] - 16, y0 + hh), (deck[2] - 16, y0),
                   (deck[0] + w * 0.5, y0 + w * 0.34)]
            if direction == "d":
                pts = [(x, S - y) for x, y in pts]
        d.polygon([(x * SS, y * SS) for x, y in pts], fill=CHAR + (255,))
        d.line([(x * SS, y * SS) for x, y in pts] + [(pts[0][0] * SS, pts[0][1] * SS)],
               fill=EDGE, width=int(7 * SS), joint="curve")
    # 两侧导轨
    for r in rails:
        fill_shape(im, d, r, (0x4a, 0x4a, 0x44), (0x26, 0x26, 0x22), 0)
    if horiz:
        d.line([(0, 88 * SS), (S * SS, 88 * SS)], fill=(0x6e, 0x6e, 0x66, 255),
               width=int(10 * SS))
        d.line([(0, (S - 88) * SS), (S * SS, (S - 88) * SS)],
               fill=(0x6e, 0x6e, 0x66, 255), width=int(10 * SS))
    else:
        d.line([(88 * SS, 0), (88 * SS, S * SS)], fill=(0x6e, 0x6e, 0x66, 255),
               width=int(10 * SS))
        d.line([((S - 88) * SS, 0), ((S - 88) * SS, S * SS)],
               fill=(0x6e, 0x6e, 0x66, 255), width=int(10 * SS))
    return im


def writer(color):
    im = plate()
    im.alpha_composite(drum(256, 262, 168))
    im.alpha_composite(arrow_left(96, 366, 262, 64, 150))
    im.alpha_composite(capsule((300, 54, 440, 178), INK[color]))
    return im


def branch(kind, flip=False):
    """分支器：左出灰箭头 + 上下两个彩色出入口。kind: rb / gy / 01"""
    im = plate()
    im.alpha_composite(drum(256, 256, 172))
    im.alpha_composite(arrow_left(30, 236, 256, 52, 118))
    a, b = {"rb": ("b", "r"), "gy": ("g", "y"), "01": ("b", "r")}[kind]
    if kind == "01":
        # 1（蓝条）/ 0（红环）
        im.alpha_composite(capsule((300, 96, 356, 208), INK[a]))
        badge, bd = new_cell()
        bd.rounded_rectangle([302 * SS, 300 * SS, 420 * SS, 418 * SS],
                             radius=40 * SS, outline=INK[b] + (255,), width=34 * SS)
        im.alpha_composite(badge)
    else:
        im.alpha_composite(capsule((300, 84, 404, 188), INK[a]))
        im.alpha_composite(capsule((300, 328, 404, 432), INK[b]))
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im


def source_frame(frame, total=8):
    im, d = new_cell()
    hole = 34 + frame * 16
    fill_shape(im, d, (46, 46, S - 46, S - 46), STEEL_HI, STEEL_DK, "ellipse")
    stroke_outline(im, "ellipse", (46, 46, S - 46, S - 46), 16)
    # 8 颗铆钉
    import math
    for i in range(8):
        a = math.radians(i * 45 + 12)
        cx = 256 + math.cos(a) * 176
        cy = 256 + math.sin(a) * 176
        r = 26
        d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS],
                  fill=STEEL_HI + (255,), outline=EDGE, width=int(7 * SS))
    # 中央虹膜：深色孔 + 四片刀
    d.ellipse([(256 - hole - 44) * SS, (256 - hole - 44) * SS,
               (256 + hole + 44) * SS, (256 + hole + 44) * SS],
              fill=CHAR + (255,), outline=EDGE, width=int(13 * SS))
    d.ellipse([(256 - hole) * SS, (256 - hole) * SS, (256 + hole) * SS,
               (256 + hole) * SS], fill=(0x14, 0x14, 0x12, 255))
    for i in range(4):
        a0 = math.radians(45 * i + frame * 11)
        a1 = math.radians(45 * i + 45 + frame * 11)
        rr = hole + 40
        d.pieslice([(256 - rr) * SS, (256 - rr) * SS, (256 + rr) * SS,
                    (256 + rr) * SS], a0 * 57.3, a1 * 57.3, fill=STEEL + (255,),
                   outline=EDGE, width=int(9 * SS))
    return im


def dest_frame(frame, total=6):
    im, d = new_cell()
    fill_shape(im, d, (30, 30, S - 30, S - 30), (0xe8, 0xe6, 0x4a), (0xa8, 0xa6, 0x0a), 120)
    stroke_outline(im, 120, (30, 30, S - 30, S - 30), 15)
    inner = (78, 78, S - 78, S - 78)
    fill_shape(im, d, inner, CHAR_HI, CHAR, 80)
    stroke_outline(im, 80, inner, 12)
    gap = 40 + frame * 22
    d.rounded_rectangle([(256 - gap) * SS, 96 * SS, (256 + gap) * SS, (S - 96) * SS],
                        radius=40 * SS, fill=(0x12, 0x12, 0x10, 255))
    gloss(im, (70, 50, 250, 150), 70)
    return im


# ---------------------------------------------------------------- 光标（128px, f=8）
def cur_select():
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    def bar(x0, y0, x1, y1, w=9):
        d.line([(x0, y0), (x1, y1)], fill=(255, 255, 255, 255), width=w + 6)
        d.line([(x0, y0), (x1, y1)], fill=EDGE + (255,), width=w)
    c = 64
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        bar(c + dx * 18, c + dy * 18, c + dx * 60, c + dy * 60)
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        x, y = c + sx * 46, c + sy * 46
        bar(x, y, x + sx * 14, y, 8)
        bar(x, y, x, y + sy * 14, 8)
    return im


def cur_move():
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    def bar(pts, w=9):
        d.line(pts, fill=(255, 255, 255, 255), width=w + 6, joint="curve")
        d.line(pts, fill=EDGE + (255,), width=w, joint="curve")
    for a in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        ax, ay = a
        bar([(64, 64), (64 + ax * 48, 64 + ay * 48)])
        tipx, tipy = 64 + ax * 64, 64 + ay * 64
        px_, py_ = -ay, ax
        head = [(tipx, tipy),
                (tipx - ax * 18 + px_ * 14, tipy - ay * 18 + py_ * 14),
                (tipx - ax * 18 - px_ * 14, tipy - ay * 18 - py_ * 14)]
        d.polygon(head, fill=(255, 255, 255, 255))
        d.line(head + [head[0]], fill=(255, 255, 255, 255), width=10, joint="curve")
        d.polygon(head, fill=EDGE + (255,))
    return im


def glove(kind):
    """Q 版白手套：kind = fist / point。"""
    W = 128
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    FILL = (0xf7, 0xf7, 0xf2, 255)
    def blob(box, r):
        d.rounded_rectangle(box, radius=r, fill=FILL, outline=EDGE, width=8)
    if kind == "fist":
        blob((30, 34, 100, 118), 26)              # 手背
        for i, x in enumerate((36, 55, 74, 91)):  # 蜷起的四指
            blob((x, 22 + (i % 2) * 4, x + 20, 52), 10)
        blob((16, 56, 44, 92), 14)                # 拇指
        d.arc((44, 62, 96, 108), 200, 330, fill=STEEL_DK + (255,), width=4)
    else:
        blob((34, 44, 96, 118), 24)               # 手背
        blob((44, 12, 66, 56), 11)                # 食指
        for i, x in enumerate((66, 84)):          # 其余两指
            blob((x, 34 + i * 6, x + 18, 60 + i * 6), 9)
        blob((18, 62, 46, 96), 14)                # 拇指
        d.arc((46, 66, 94, 110), 200, 330, fill=STEEL_DK + (255,), width=4)
    return im


def cur_x():
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for w, c in ((22, (255, 255, 255, 255)), (14, EDGE + (255,))):
        d.line([(26, 26), (102, 102)], fill=c, width=w)
        d.line([(102, 26), (26, 102)], fill=c, width=w)
    return im


# ---------------------------------------------------------------- 组装
def strip(frames, horiz):
    if horiz:
        im = Image.new("RGBA", (S * len(frames), S), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            im.alpha_composite(f, (i * S, 0))
    else:
        im = Image.new("RGBA", (S, S * len(frames)), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            im.alpha_composite(f, (0, i * S))
    return im


def grid_frames(frames, cols):
    rows = (len(frames) + cols - 1) // cols
    im = Image.new("RGBA", (S * cols, S * rows), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        im.alpha_composite(f, ((i % cols) * S, (i // cols) * S))
    return im


def sheet():
    """设计总览：浅灰纸面 + 深色条，两种底色看对比。"""
    groups = [
        ("belt_l", [down(belt("l", f)) for f in range(5)]),
        ("belt_r", [down(belt("r", f)) for f in range(5)]),
        ("belt_u", [down(belt("u", f)) for f in range(5)]),
        ("belt_d", [down(belt("d", f)) for f in range(5)]),
    ]
    single = [("push_b_l", down(writer("b"))), ("push_r_l", down(writer("r"))),
              ("push_g_l", down(writer("g"))), ("push_y_l", down(writer("y"))),
              ("pull_rb_l", down(branch("rb"))),
              ("pull_gy_l", down(branch("gy"))),
              ("pull_01_l", down(branch("01"))),
              ("source", down(source_frame(7))), ("dest", down(dest_frame(5)))]
    curs = [("select", cur_select()), ("move", cur_move()),
            ("fist", glove("fist")), ("point", glove("point")), ("x", cur_x())]

    cell, pad, label = 150, 12, 22
    cols = 5
    rows = 2 + 2 + 1
    W = cols * (cell + pad) + pad
    H = rows * (cell + label + pad) + pad
    im = Image.new("RGBA", (W, H), (0xef, 0xee, 0xea, 255))
    d = ImageDraw.Draw(im)
    y = pad
    idx = 0
    all_items = []
    for name, frames in groups:
        all_items.append((name, frames[2]))
    for name, fi in single:
        all_items.append((name, fi))
    for name, fi in curs:
        all_items.append((name, fi.resize((cell, cell), Image.LANCZOS)))
    for i, (name, fi) in enumerate(all_items):
        cx = pad + (i % cols) * (cell + pad)
        cy = pad + (i // cols) * (cell + label + pad)
        dark = (i // cols) % 2 == 1
        if dark:
            d.rectangle((cx - 4, cy - 4, cx + cell + 4, cy + cell + 18),
                        fill=(0x2a, 0x2a, 0x26))
        im.alpha_composite(fi.resize((cell, cell), Image.LANCZOS), (cx, cy))
        d.text((cx + 2, cy + cell + 4), name, fill=(20, 20, 20))
    return im


def mock():
    """1:1 盘面预演：3 倍窗口下的样子（每格 45px）。"""
    T = 45
    cols, rows = 7, 4
    im = Image.new("RGBA", (cols * T + 40, rows * T + 40), (0xa1, 0xa1, 0xa1, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((20, 20, 20 + cols * T, 20 + rows * T), fill=(0xcc, 0xcc, 0xc8))
    for i in range(cols + 1):
        d.line([(20 + i * T, 20), (20 + i * T, 20 + rows * T)], fill=(0x9a, 0x9a, 0x96))
    for j in range(rows + 1):
        d.line([(20, 20 + j * T), (20 + cols * T, 20 + j * T)], fill=(0x9a, 0x9a, 0x96))
    lay = [
        (0, 0, down(source_frame(7))), (1, 0, down(belt("r", 0))),
        (2, 0, down(belt("r", 1))), (3, 0, down(writer("b"))),
        (4, 0, down(belt("r", 2))), (5, 0, down(branch("rb"))),
        (1, 1, down(belt("d", 0))), (3, 1, down(belt("d", 1))),
        (5, 1, down(belt("d", 2))),
        (6, 0, down(belt("r", 3))),
        (6, 1, down(dest_frame(3))),
        (2, 2, down(writer("r"))), (4, 2, down(branch("01"))),
        (2, 3, down(belt("u", 0))), (4, 3, down(belt("u", 1))),
    ]
    for cx, cy, art in lay:
        im.alpha_composite(art.resize((T, T), Image.LANCZOS), (20 + cx * T, 20 + cy * T))
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    # 元件整条动画
    for dname in "lrud":
        strip([down(belt(dname, f)) for f in range(5)], dname in "lr").save(
            os.path.join(OUT, "belt_%s.png" % dname))
    for c in "brgy":
        down(writer(c)).save(os.path.join(OUT, "push_%s_l.png" % c))
    for k in ("rb", "gy", "01"):
        down(branch(k)).save(os.path.join(OUT, "pull_%s_l.png" % k))
        down(branch(k, flip=True)).save(os.path.join(OUT, "pull_%s_r.png" % k))
    grid_frames([down(source_frame(f)) for f in range(8)], 4).save(
        os.path.join(OUT, "pipe.png"))
    grid_frames([down(dest_frame(f)) for f in range(6)], 3).save(
        os.path.join(OUT, "shaft.png"))
    for n, f in (("select_cursor", cur_select()), ("move_sprite", cur_move()),
                 ("clenched_hand", glove("fist")), ("open_hand", glove("point")),
                 ("x_cursor", cur_x())):
        f.save(os.path.join(OUT, n + ".png"))
    sheet().save(os.path.join(OUT, "_sheet.png"))
    mock().save(os.path.join(OUT, "_mock.png"))
    print("done", len(os.listdir(OUT)))


if __name__ == "__main__":
    main()
