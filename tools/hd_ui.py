"""把界面图标按「理解结构后重画」的方式做成高清矢量版。

不放大、不插值：每个图标用几何图元（圆、圆角矩形、多边形、圆弧）在 12 倍超采样
画布上重画，再 LANCZOS 缩到 8 倍（20 px 图标 → 160×160），所以圆是真圆、斜线是真斜线。

    python tools/hd_ui.py            # 全部重画到 hd/gen/ui/
    python tools/hd_ui.py run back   # 只画指定几个

风格：深色描边 + 平涂色块 + 金属灰底板，和已重绘的主菜单五个图标、机器人保持一致。
"""

import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "hd", "gen", "ui")

SS = 12          # 超采样
SCALE = 8        # 输出倍率（相对逻辑像素）
FONT = "C:/Windows/Fonts/consolab.ttf"
SYMBOL_FONT = "C:/Windows/Fonts/seguisym.ttf"     # Segoe UI Symbol：带 ♪ (U+266A)

INK = (22, 22, 22)
INK_SOFT = (58, 58, 58)
LINE = (120, 120, 118)
PLATE_T = (160, 160, 158)
PLATE_B = (118, 118, 116)
METAL_T = (208, 208, 205)
METAL_B = (162, 162, 159)
WHITE = (236, 236, 232)
GREEN = (58, 198, 58)
GREEN_D = (30, 128, 38)
RED = (208, 46, 46)
RED_D = (148, 30, 28)
BLUE = (76, 134, 226)
YELLOW = (242, 198, 46)
BEIGE = (232, 228, 206)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class C:
    """逻辑坐标画布（单位＝原图像像素），内部 12 倍超采样。"""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (int(round(w * SS)), int(round(h * SS))), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def p(self, x, y):
        return (x * SS, y * SS)

    def pts(self, seq):
        return [(x * SS, y * SS) for x, y in seq]

    def bx(self, box):
        x0, y0, x1, y1 = box
        return [x0 * SS, y0 * SS, x1 * SS, y1 * SS]

    # --- 基础图元 ---
    def grad_box(self, box, r, top, bot):
        x0, y0, x1, y1 = self.bx(box)
        w, h = int(round(x1 - x0)), int(round(y1 - y0))
        if w <= 0 or h <= 0:
            return
        grad = Image.new("RGB", (1, h))
        gd = ImageDraw.Draw(grad)
        for i in range(h):
            gd.point((0, i), lerp(top, bot, i / max(1, h - 1)))
        grad = grad.resize((w, h))
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1],
                                               radius=r * SS, fill=255)
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        layer.paste(grad, (int(round(x0)), int(round(y0))))
        self.img.paste(layer, (0, 0),
                       Image.composite(mask, Image.new("L", mask.size, 0), layer.split()[3]))

    def rrect(self, box, r, fill=None, outline=None, lw=0):
        x0, y0, x1, y1 = self.bx(box)
        if fill:
            self.d.rounded_rectangle([x0, y0, x1, y1], radius=r * SS, fill=fill)
        if outline and lw:
            self.d.rounded_rectangle([x0, y0, x1, y1], radius=r * SS,
                                     outline=outline, width=max(1, int(round(lw * SS))))

    def poly(self, seq, fill=None, outline=None, lw=0):
        pts = self.pts(seq)
        if fill:
            self.d.polygon(pts, fill=fill)
        if outline and lw:
            self.d.line(pts + [pts[0]], fill=outline, width=max(1, int(round(lw * SS))),
                        joint="curve")

    def ell(self, box, fill=None, outline=None, lw=0):
        x0, y0, x1, y1 = self.bx(box)
        if fill:
            self.d.ellipse([x0, y0, x1, y1], fill=fill)
        if outline and lw:
            self.d.ellipse([x0, y0, x1, y1], outline=outline,
                           width=max(1, int(round(lw * SS))))

    def line(self, seq, color, lw, cap=True):
        pts = self.pts(seq)
        self.d.line(pts, fill=color, width=max(1, int(round(lw * SS))), joint="curve")
        if cap:
            r = lw * SS / 2.0
            for x, y in pts:
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=color)

    def arc(self, box, a0, a1, color, lw, cap=True):
        x0, y0, x1, y1 = self.bx(box)
        self.d.arc([x0, y0, x1, y1], a0, a1, fill=color, width=max(1, int(round(lw * SS))))
        if cap:
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            rx = (x1 - x0) / 2.0 - lw * SS / 2.0
            ry = (y1 - y0) / 2.0 - lw * SS / 2.0
            for ang in (a0, a1):
                mx = cx + rx * math.cos(math.radians(ang))
                my = cy + ry * math.sin(math.radians(ang))
                r = lw * SS / 2.0
                self.d.ellipse([mx - r, my - r, mx + r, my + r], fill=color)

    def text(self, box, s, size, fill=INK, stroke=0, stroke_fill=INK, anchor="mm", font=None):
        font = ImageFont.truetype(font or FONT, int(round(size * SS)))
        if len(box) == 2:
            cx, cy = box[0] * SS, box[1] * SS
        else:
            x0, y0, x1, y1 = self.bx(box)
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        self.d.text((cx, cy), s, font=font, fill=fill, anchor=anchor,
                    stroke_width=int(round(stroke * SS)), stroke_fill=stroke_fill)

    def save(self, name):
        os.makedirs(OUT, exist_ok=True)
        img = self.img.resize((int(round(self.w * SCALE)), int(round(self.h * SCALE))),
                              Image.LANCZOS)
        path = os.path.join(OUT, name + ".png")
        img.save(path)
        return path


# ---------------------------------------------------------------- 底座
def plate(c, box=(0.6, 0.6, 19.4, 19.4), r=2.6, hi=True):
    c.grad_box(box, r, PLATE_T, PLATE_B)
    c.rrect(box, r, outline=INK, lw=1.25)
    if hi:
        x0, y0, x1, y1 = box
        c.rrect((x0 + 1.0, y0 + 1.0, x1 - 1.0, y1 - 1.0), r=max(0.6, r - 1.0),
                outline=(190, 190, 187), lw=0.55)


def plate16(c, box=(0.5, 0.5, 15.5, 15.5), r=2.8):
    c.grad_box(box, r, METAL_T, METAL_B)
    c.rrect(box, r, outline=INK, lw=1.2)
    x0, y0, x1, y1 = box
    c.rrect((x0 + 0.9, y0 + 0.9, x1 - 0.9, y1 - 0.9), r=max(0.6, r - 0.9),
            outline=(240, 240, 236), lw=0.55)


def plate9(c, box=(0.5, 0.5, 8.5, 8.5), r=1.8):
    c.grad_box(box, r, METAL_T, (150, 150, 147))
    c.rrect(box, r, outline=INK, lw=1.0)


def ring_arrow(c, cx, cy, r, a0, a1, w, color, hcolor, head=2.0, ccw=False):
    """细环箭头：描边圆环 + 末端三角，读起来像「转一圈」。"""
    box = (cx - r, cy - r, cx + r, cy + r)
    c.arc(box, a0, a1, color, w + 1.2, cap=True)
    c.arc(box, a0, a1, hcolor, w, cap=True)
    a = math.radians(a1)
    t = (math.sin(a), -math.cos(a)) if ccw else (-math.sin(a), math.cos(a))
    n = (math.cos(a), math.sin(a))
    base = (cx + r * math.cos(a), cy + r * math.sin(a))
    tip = (base[0] + t[0] * head * 1.5, base[1] + t[1] * head * 1.5)
    p1 = (base[0] + n[0] * head * 0.95, base[1] + n[1] * head * 0.95)
    p2 = (base[0] - n[0] * head * 0.95, base[1] - n[1] * head * 0.95)
    c.poly([tip, p1, p2], fill=hcolor, outline=color, lw=1.1)


def band(c, cx, cy, r_out, r_in, a0, a1, fill, outline=INK, lw=1.2, steps=48):
    """扇环（粗圆弧的实心版），从一个角扫到另一个角，带描边。"""
    outer = [(cx + r_out * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
              cy + r_out * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
             for i in range(steps + 1)]
    inner = [(cx + r_in * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
              cy + r_in * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
             for i in range(steps, -1, -1)]
    c.poly(outer + inner, fill=fill, outline=outline, lw=lw)


def head_at(c, cx, cy, r_mid, ang, size, fill, outline=INK, lw=1.0, ccw=False):
    """在扇环端点接一个三角箭头（ccw=True 表示箭头朝逆时针方向）。"""
    a = math.radians(ang)
    base = (cx + r_mid * math.cos(a), cy + r_mid * math.sin(a))
    if ccw:
        t = (math.sin(a), -math.cos(a))
    else:
        t = (-math.sin(a), math.cos(a))
    n = (math.cos(a), math.sin(a))
    tip = (base[0] + t[0] * size * 1.55, base[1] + t[1] * size * 1.55)
    p1 = (base[0] + n[0] * size * 0.98, base[1] + n[1] * size * 0.98)
    p2 = (base[0] - n[0] * size * 0.98, base[1] - n[1] * size * 0.98)
    c.poly([tip, p1, p2], fill=fill, outline=outline, lw=lw)


# ---------------------------------------------------------------- 传输/运行类
def i_run():
    c = C(20, 20)
    plate(c)
    # 干净的等边三角：不留台阶、不缺角
    c.poly([(7.0, 4.4), (15.6, 10.0), (7.0, 15.6)], fill=(246, 246, 243),
           outline=INK, lw=1.6)
    c.poly([(8.6, 6.6), (13.6, 10.0), (8.6, 13.4)], fill=(255, 255, 252))
    return c


def i_play():
    c = C(20, 20)
    plate(c)
    c.poly([(7.0, 4.4), (15.6, 10.0), (7.0, 15.6)], fill=GREEN, outline=INK, lw=1.6)
    c.poly([(8.6, 6.6), (13.6, 10.0), (8.6, 13.4)], fill=(96, 222, 96))
    return c


def i_stop():
    c = C(20, 20)
    plate(c)
    c.rrect((4.6, 4.6, 15.4, 15.4), 1.6, fill=RED, outline=INK, lw=1.6)
    c.rrect((5.9, 5.7, 14.1, 9.0), 0.9, fill=(228, 86, 86))
    return c


def i_pause():
    """暂停：两根竖条，和 run 的三角同一套 plate + 粗描边。"""
    c = C(20, 20)
    plate(c)
    for x in (5.0, 10.9):
        c.rrect((x, 4.6, x + 4.4, 15.4), 0.8, fill=(246, 246, 243), outline=INK, lw=1.5)
    return c


def i_clear():
    c = C(20, 20)
    plate(c)
    # 圆头粗叉 + 深色描边，和 run/back 同一套观感
    for a, b in (((5.2, 5.2), (14.8, 14.8)), ((14.8, 5.2), (5.2, 14.8))):
        c.line([a, b], INK, 6.8)
    for a, b in (((5.2, 5.2), (14.8, 14.8)), ((14.8, 5.2), (5.2, 14.8))):
        c.line([a, b], RED, 4.2)
    c.line([(6.6, 6.0), (8.9, 8.3)], (240, 128, 122), 1.2)
    return c


def i_back():
    c = C(20, 20)
    plate(c)
    # 粗壮的左向箭头（带短尾巴）：一眼读作「返回 / 取消」
    c.poly([(16.2, 7.8), (8.8, 7.8), (8.8, 4.2), (3.0, 10.0), (8.8, 15.8),
            (8.8, 12.2), (16.2, 12.2)], fill=(250, 250, 247), outline=INK, lw=1.6)
    c.poly([(14.2, 9.3), (9.6, 9.3), (9.6, 6.9), (6.2, 10.0), (9.6, 13.1),
            (9.6, 10.7), (14.2, 10.7)], fill=(255, 255, 252))
    return c


def i_retry():
    c = C(20, 20)
    plate(c)
    # 同一形状镜像，箭头落在右上：读作「重来」
    band(c, 10.0, 10.3, 7.1, 5.0, 160, 342, WHITE, INK, 1.25)
    head_at(c, 10.0, 10.3, 6.05, 342, 1.95, WHITE, INK, 1.25)
    return c


def _wrench_head(cx, cy, axis_deg, R=3.05, jaw_out=1.95, jaw_in=0.85, notch=1.15, tip=0.55, steps=22):
    """开口扳手头：后半是圆的，前方两条平钳口伸出，中间一道 U 形开口。"""
    th = math.radians(axis_deg)
    ux, uy = math.cos(th), math.sin(th)
    nx, ny = -uy, ux

    def P(a, b):
        return (cx + a * ux + b * nx, cy + a * uy + b * ny)

    a_edge = math.sqrt(max(0.01, R * R - jaw_out * jaw_out))
    ang = math.degrees(math.atan2(-jaw_out, a_edge))
    pts = [P(R + tip, jaw_out), P(R + tip, jaw_in), P(notch, jaw_in),
           P(notch, -jaw_in), P(R + tip, -jaw_in), P(R + tip, -jaw_out)]
    # 从右下沿后脑绕到右上（绕过整颗头，只留前面的开口）
    span = 360 + 2 * ang
    for i in range(steps + 1):
        a = math.radians(ang - span * i / steps)
        pts.append(P(R * math.cos(a), R * math.sin(a)))
    return pts


def i_edit():
    """开口扳手（照 🛠️ 那个工具的造型）：斜柄 + 圆头 + 两条平钳口，中间是真正的 U 形开口。"""
    c = C(20, 20)
    plate(c)
    MET = (241, 241, 236)
    c.line([(5.2, 15.4), (10.4, 10.2)], INK, 3.4)
    c.line([(5.2, 15.4), (10.4, 10.2)], MET, 1.75)
    c.line([(5.9, 14.4), (10.1, 10.0)], (255, 255, 252), 0.5)
    c.poly(_wrench_head(12.1, 7.9, -45), fill=MET, outline=INK, lw=1.25)
    return c


def i_edit_cross():
    """另一种造型：🛠️ 那对交叉的锤子 + 扳手（只做备选预览，未接进游戏）。"""
    c = C(20, 20)
    MET = (241, 241, 236)
    # 锤子：木柄从左下到右上，锤头在右上
    c.line([(5.0, 15.6), (12.6, 8.0)], (128, 88, 46), 3.2)
    c.line([(5.0, 15.6), (12.6, 8.0)], (186, 136, 78), 1.8)
    c.poly([(10.8, 4.9), (15.5, 4.4), (16.0, 7.4), (11.3, 7.9)],
           fill=(172, 172, 168), outline=INK, lw=1.1)
    # 扳手：柄从右下到左上，头在左上
    c.line([(15.2, 15.6), (9.6, 10.0)], INK, 3.1)
    c.line([(15.2, 15.6), (9.6, 10.0)], MET, 1.6)
    c.poly(_wrench_head(8.0, 8.4, -45, R=2.75, jaw_out=1.6, jaw_in=0.52, notch=1.3),
           fill=MET, outline=INK, lw=1.1)
    return c


def i_cw():
    c = C(16, 16)
    plate16(c)
    band(c, 8.0, 8.0, 5.9, 4.2, 60, 350, INK, INK, 0.7)
    head_at(c, 8.0, 8.0, 5.05, 350, 1.6, INK, INK, 0.7)
    return c


def i_ccw():
    c = C(16, 16)
    plate16(c)
    band(c, 8.0, 8.0, 5.9, 4.2, 10, 300, INK, INK, 0.7)
    head_at(c, 8.0, 8.0, 5.05, 10, 1.6, INK, INK, 0.7, ccw=True)
    return c


def i_floppy():
    c = C(20, 20)
    plate(c)
    # 3.5 寸软盘：右上切角、金属滑片、白标签
    c.poly([(4.2, 3.6), (14.2, 3.6), (16.0, 5.4), (16.0, 16.4), (4.2, 16.4)],
           fill=(216, 220, 226), outline=INK, lw=1.5)
    c.poly([(14.2, 3.6), (14.2, 5.4), (16.0, 5.4)], fill=(150, 156, 164),
           outline=INK, lw=1.2)
    c.rrect((8.2, 4.2, 13.4, 8.6), 0.4, fill=(120, 124, 130), outline=INK, lw=1.1)
    c.rrect((11.4, 4.5, 13.2, 8.3), 0.3, fill=(206, 208, 212))
    c.rrect((6.0, 10.2, 14.2, 15.8), 0.4, fill=(247, 247, 243), outline=INK, lw=1.1)
    for y in (11.6, 13.0, 14.4):
        c.line([(7.2, y), (13.0, y)], (92, 92, 90), 1.1, cap=False)
    return c


def i_new():
    c = C(20, 20)
    plate(c)
    c.poly([(4.8, 3.0), (12.6, 3.0), (15.2, 5.6), (15.2, 16.8), (4.8, 16.8)],
           fill=WHITE, outline=INK, lw=1.4)
    c.poly([(12.6, 3.0), (12.6, 5.6), (15.2, 5.6)], fill=(198, 198, 194),
           outline=INK, lw=0.9)
    for y in (8.0, 10.2, 12.4, 14.6):
        c.line([(6.8, y), (13.2, y)], (72, 72, 70), 1.5, cap=False)
    return c


def i_huh():
    c = C(20, 20)
    plate(c)
    c.text((10.0, 10.4), "?", 19.5, fill=(250, 250, 246), stroke=1.6, stroke_fill=INK)
    return c


def i_garbage():
    c = C(20, 20)
    c.poly([(5.4, 6.6), (14.6, 6.6), (13.6, 18.2), (6.4, 18.2)],
           fill=(226, 226, 222), outline=INK, lw=1.5)
    for x in (7.8, 10.0, 12.2):
        c.line([(x, 8.4), (x, 16.6)], (128, 128, 124), 1.3, cap=False)
    c.rrect((3.6, 4.0, 16.4, 6.3), 0.7, fill=(206, 206, 202), outline=INK, lw=1.3)
    c.rrect((8.8, 2.2, 11.2, 4.1), 0.5, fill=(170, 170, 166), outline=INK, lw=1.1)
    return c


def i_cog():
    c = C(20, 20)
    plate(c)
    # 齿轮整体缩到 80%（半径全乘 0.8）：原先齿顶几乎顶到内框，缩完留出一圈间距
    teeth, cx, cy = 8, 10.0, 10.0
    pts = []
    for i in range(teeth * 4):
        ang = math.radians(i * 90.0 / teeth - 90)
        r = 6.8 if i % 4 in (1, 2) else 5.2
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    c.poly(pts, fill=(150, 150, 147), outline=INK, lw=1.1)
    c.ell((cx - 4.16, cy - 4.16, cx + 4.16, cy + 4.16), fill=(176, 176, 173),
          outline=INK, lw=1.1)
    c.ell((cx - 2.16, cy - 2.16, cx + 2.16, cy + 2.16), fill=(108, 108, 106),
          outline=INK, lw=1.1)
    return c


def i_flip():
    c = C(16, 16)
    plate16(c)
    c.line([(5.4, 8.0), (10.6, 8.0)], INK, 2.6, cap=False)
    c.poly([(5.2, 5.0), (1.6, 8.0), (5.2, 11.0)], fill=INK)
    c.poly([(10.8, 5.0), (14.4, 8.0), (10.8, 11.0)], fill=INK)
    return c


# ---------------------------------------------------------------- 小件
def i_plus(sign):
    c = C(9, 9)
    # 浅色小键帽 + 黑色符号（和原版一致），单层框
    c.grad_box((0.4, 0.4, 8.6, 8.6), 1.6, (216, 216, 212), (166, 166, 162))
    c.rrect((0.4, 0.4, 8.6, 8.6), 1.6, outline=INK, lw=1.0)
    c.line([(1.6, 1.3), (7.4, 1.3)], (246, 246, 242), 0.7, cap=False)
    col = (44, 44, 42)
    if sign == "+":
        c.line([(4.5, 2.1), (4.5, 6.9)], col, 1.5, cap=False)
        c.line([(2.1, 4.5), (6.9, 4.5)], col, 1.5, cap=False)
    else:
        c.line([(2.1, 4.5), (6.9, 4.5)], col, 1.5, cap=False)
    return c


def i_scroll(up=True):
    c = C(15, 15)
    c.grad_box((0.4, 0.4, 14.6, 14.6), 1.8, (154, 154, 152), (118, 118, 116))
    c.rrect((0.4, 0.4, 14.6, 14.6), 1.8, outline=INK, lw=1.2)
    if up:
        pts = [(7.5, 2.2), (13.2, 11.4), (1.8, 11.4)]
    else:
        pts = [(7.5, 12.8), (13.2, 3.6), (1.8, 3.6)]
    c.poly(pts, fill=(226, 226, 223), outline=INK, lw=1.2)
    return c


def i_hotkey():
    c = C(12, 12)
    # 单层键帽：外框整体缩一点，数字直接压在帽面上（不再套内框）
    c.grad_box((1.1, 1.1, 10.9, 10.9), 1.7, (226, 226, 222), (178, 178, 174))
    c.rrect((1.1, 1.1, 10.9, 10.9), 1.7, outline=INK, lw=1.2)
    c.line([(2.4, 2.0), (9.6, 2.0)], (247, 247, 243), 0.8, cap=False)
    return c


def i_select_icon():
    c = C(16, 16)
    c.rrect((0.4, 3.0, 15.4, 12.6), 0.8, fill=(139, 139, 137))
    c.rrect((0.4, 3.0, 15.4, 12.6), 0.8, outline=INK, lw=1.1)
    c.rrect((1.3, 3.9, 14.5, 12.0), 0.6, fill=(139, 139, 137), outline=(203, 203, 200),
            lw=0.9)
    return c


def i_sliderbar():
    """原版 Buttons/SliderBar：顶部 0 / 1 / 8 / 50 四个数字 + 短刻度，下面一条粗导轨。

    刻度中心对齐滑块第 0/4/18/36 档（slider_x = x+1+档位，推钮宽 7 → 中心 x+4.5+档位）。
    """
    c = C(45, 20)
    c.grad_box((0.4, 0.4, 44.6, 19.6), 1.4, (168, 168, 165), (130, 130, 127))
    c.rrect((0.4, 0.4, 44.6, 19.6), 1.4, outline=INK, lw=1.1)
    marks = ((4.5, "0"), (8.5, "1"), (22.5, "8"), (40.5, "50"))
    for cx, label in marks:
        c.text((cx if label != "50" else 39.0, 5.1), label, 6.0, INK)
    # 数字下的短刻度线
    for cx, _ in marks:
        c.line([(cx, 7.4), (cx, 8.8)], (44, 44, 42), 1.0, cap=False)
    # 导轨：一条贯穿全宽的粗黑线（推钮就压在上面走）
    c.rrect((2.2, 8.8, 42.8, 10.8), 0.5, fill=(52, 52, 50))
    # 下方浅槽 + 槽底细线
    c.rrect((2.2, 10.8, 42.8, 15.5), 0, fill=(116, 116, 113))
    c.line([(2.2, 15.5), (42.8, 15.5)], (44, 44, 42), 0.9, cap=False)
    return c


def i_slider():
    c = C(7, 8)
    # 原版是一根浅蓝的细推钮
    c.rrect((2.0, 0.4, 5.0, 7.6), 0.8, fill=(150, 196, 246), outline=INK, lw=0.9)
    c.line([(2.9, 1.4), (2.9, 6.6)], (226, 242, 255), 0.8, cap=False)
    c.line([(4.1, 1.4), (4.1, 6.6)], (108, 160, 220), 0.7, cap=False)
    return c


def i_x():
    c = C(11, 11)
    for a, b in (((1.5, 1.5), (9.5, 9.5)), ((9.5, 1.5), (1.5, 9.5))):
        c.line([a, b], INK, 4.0, cap=False)
    return c


# ---------------------------------------------------------------- 按钮/拨盘
def i_letter_button(letter, red=False):
    c = C(20, 20)
    if red:
        c.grad_box((0.6, 0.6, 19.4, 19.4), 2.6, (218, 82, 82), (162, 34, 34))
        c.rrect((0.6, 0.6, 19.4, 19.4), 2.6, outline=INK, lw=1.25)
        c.rrect((1.7, 1.6, 18.3, 2.6), r=0.8, fill=(240, 136, 136))
    else:
        plate(c)
    c.text((10.0, 10.4), letter, 15.0, fill=WHITE, stroke=1.2, stroke_fill=INK)
    return c


def _octagon(cx, cy, r):
    return [(cx + r * math.cos(math.radians(22.5 + 45 * i)),
             cy + r * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]


def _spark(c, cx, cy, r, col):
    """四角星火花：原版颜色按钮中间那颗小标记。"""
    pts = []
    for i in range(8):
        rr = r if i % 2 == 0 else r * 0.34
        a = math.radians(-90 + 45 * i)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    c.poly(pts, fill=col, outline=INK, lw=0.55)


def i_round_button(kind):
    c = C(16, 16)
    # 原版是八角形金属钮 + 中间一颗彩色小火花，这里照结构重画
    c.poly(_octagon(8.0, 8.0, 7.7), fill=(46, 46, 44), outline=INK, lw=0.9)
    c.poly(_octagon(8.0, 8.0, 6.5), fill=(170, 170, 166))
    c.poly(_octagon(8.0, 8.0, 5.6), fill=(198, 198, 193), outline=(120, 120, 116), lw=0.6)
    if kind == "grey_up":
        _spark(c, 8.0, 8.0, 3.0, (132, 132, 128))
    else:
        col = {"green_up": GREEN, "red_up": RED, "yellow_up": YELLOW,
               "blue_up": BLUE}[kind]
        _spark(c, 8.0, 8.0, 3.1, col)
        c.ell((6.9, 6.1, 7.9, 7.1), fill=(255, 255, 250))
    return c


def i_dial(on=True, lamps="rg"):
    """旋钮开关（原版 Dial）：上方两颗指示灯**永远是左红右绿**（Normal/Binary、Filter/Output
    这两个用左蓝右绿），指针指向哪边哪边就亮，另一边只是同一色相的暗版；旋钮本体是正圆。"""
    c = C(30, 25)
    if lamps == "bg":
        left_col, left_dim = BLUE, (28, 66, 150)
    else:
        left_col, left_dim = RED, RED_D
    LY, LR = 3.5, 3.1                       # 灯心 y、半径
    for cx, col, dim, lit in ((3.7, left_col, left_dim, not on), (26.3, GREEN, GREEN_D, on)):
        if lit:
            # 亮：外扩一圈同色光晕 + 实心灯 + 白高光
            c.ell((cx - LR - 1.1, LY - LR - 1.1, cx + LR + 1.1, LY + LR + 1.1),
                  fill=lerp(col, (255, 255, 255), 0.62))
            c.ell((cx - LR - 0.4, LY - LR - 0.4, cx + LR + 0.4, LY + LR + 0.4),
                  fill=col, outline=INK, lw=0.7)
            c.ell((cx - LR * 0.62, LY - LR * 0.72, cx + LR * 0.10, LY - LR * 0.02),
                  fill=(255, 255, 246))
        else:
            # 暗：同色相压暗，仍有深色描边
            c.ell((cx - LR - 0.2, LY - LR - 0.2, cx + LR + 0.2, LY + LR + 0.2),
                  fill=dim, outline=(38, 38, 36), lw=0.7)
            c.ell((cx - LR * 0.55, LY - LR * 0.62, cx + LR * 0.18, LY - LR * 0.02),
                  fill=lerp(dim, (255, 255, 255), 0.20))
    # 正圆旋钮：外墨边 → 金属底 → 亮面 → 内圈
    cx, cy, R = 15.0, 15.7, 9.15
    c.ell((cx - R, cy - R, cx + R, cy + R), fill=INK)
    c.ell((cx - R + 0.85, cy - R + 0.85, cx + R - 0.85, cy + R - 0.85), fill=(196, 196, 190))
    c.ell((cx - R + 1.75, cy - R + 1.75, cx + R - 1.75, cy + R - 1.75), fill=(238, 237, 231))
    c.ell((cx - R + 3.0, cy - R + 3.0, cx + R - 3.0, cy + R - 3.0),
          fill=(207, 206, 198), outline=(150, 150, 146), lw=0.85)
    c.arc((cx - R + 1.15, cy - R + 1.15, cx + R - 1.15, cy + R - 1.15), 196, 268,
          (252, 252, 248), 1.0)
    # 指针：从圆心伸向亮着的那颗灯
    ang = math.radians(-58 if on else -122)
    ux, uy = math.cos(ang), math.sin(ang)
    nx, ny = -uy, ux
    L, W0, W1 = 7.9, 1.85, 0.95
    c.poly([(cx + nx * W0, cy + ny * W0), (cx + ux * L + nx * W1, cy + uy * L + ny * W1),
            (cx + ux * L - nx * W1, cy + uy * L - ny * W1), (cx - nx * W0, cy - ny * W0)],
           fill=(248, 248, 244), outline=INK, lw=1.0)
    c.ell((cx - 1.55, cy - 1.55, cx + 1.55, cy + 1.55), fill=(228, 228, 222),
          outline=INK, lw=0.85)
    return c


def _dashes(c, a, b, color, lw=1.8, dash=4.0, gap=2.6):
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    t = 0.0
    while t < length:
        t2 = min(length, t + dash)
        x0 = a[0] + (b[0] - a[0]) * t / length
        y0 = a[1] + (b[1] - a[1]) * t / length
        x1 = a[0] + (b[0] - a[0]) * t2 / length
        y1 = a[1] + (b[1] - a[1]) * t2 / length
        c.line([(x0, y0), (x1, y1)], color, lw, cap=False)
        t += dash + gap


def i_levelbutton(kind):
    c = C(19, 19)
    if kind in ("border", "shadow"):
        color = YELLOW if kind == "border" else (26, 26, 26)
        c.rrect((0.5, 0.5, 18.5, 18.5), 1.0, outline=INK if kind == "border" else (26, 26, 26),
                lw=0.9)
        _dashes(c, (1.45, 1.45), (17.55, 1.45), color, 1.1, 2.5, 1.7)
        _dashes(c, (1.45, 17.55), (17.55, 17.55), color, 1.1, 2.5, 1.7)
        _dashes(c, (1.45, 1.45), (1.45, 17.55), color, 1.1, 2.5, 1.7)
        _dashes(c, (17.55, 1.45), (17.55, 17.55), color, 1.1, 2.5, 1.7)
    else:
        c.rrect((0.6, 0.6, 6.2, 18.4), 0.5, fill=(158, 158, 154), outline=INK, lw=1.0)
        c.rrect((12.8, 0.6, 18.4, 18.4), 0.5, fill=(158, 158, 154), outline=INK, lw=1.0)
        c.line([(3.4, 1.6), (3.4, 17.4)], (196, 196, 192), 0.9, cap=False)
        c.line([(15.6, 1.6), (15.6, 17.4)], (196, 196, 192), 0.9, cap=False)
    return c


def i_tab_text(word):
    c = C(20, 20)
    c.poly([(1.2, 0.8), (18.8, 0.8), (18.8, 19.2), (1.2, 19.2)], fill=BEIGE,
           outline=INK, lw=1.3)
    c.text((10.0, 10.2), word, 10.6, fill=(40, 40, 38))
    return c


def i_load_button():
    """主菜单「Load a level!」专用：跟左右两个（cog / reset_button）同一块圆角金属底板 + in。

    原来这里复用的是编辑器 In/Out 标签的米色纸片（input_tab.png），方角、没底板，
    混在五个圆角按钮里格格不入。编辑器还得用那张纸片，所以另起一张只给主菜单用。
    """
    c = C(20, 20)
    plate(c)
    c.text((10.0, 10.4), "in", 11.0, fill=WHITE, stroke=1.1, stroke_fill=INK)
    return c


def _red_plate(c, box=(0.6, 0.6, 19.4, 19.4), r=2.6):
    """关掉状态的底板：和 rreset_button 同一块红底板（渐变 + 墨线 + 顶部高光条）。"""
    c.grad_box(box, r, (218, 82, 82), (162, 34, 34))
    c.rrect(box, r, outline=INK, lw=1.25)
    x0, y0, x1, _y1 = box
    c.rrect((x0 + 1.1, y0 + 1.0, x1 - 1.1, y0 + 2.0), r=0.8, fill=(240, 136, 136))


def i_bgm_button(on=True):
    """主菜单 BGM 开关：和顶部一排同一个圆角金属底板；白色音符字符 ♪ 居中，关掉换红底板。"""
    c = C(20, 20)
    if on:
        plate(c)
    else:
        _red_plate(c)
    glyph = (250, 250, 246)
    # 直接用 ♪（U+266A）的字形：Segoe UI Symbol，白填充 + 墨线描边，anchor 居中
    c.text((10.0, 10.0), "\u266a", 18.0, fill=glyph, stroke=1.25, stroke_fill=INK,
           anchor="mm", font=SYMBOL_FONT)
    return c


def i_camera_button():
    """主菜单 Education!：跟顶排其它图标同一块圆角金属底板（plate）+ 摄像机。"""
    c = C(20, 20)
    plate(c)
    # 三脚架（先画在机身后面）
    for a, b in (((10.0, 12.8), (6.6, 17.6)), ((10.0, 12.8), (13.4, 17.6)),
                 ((10.0, 12.8), (10.0, 18.1))):
        c.line([a, b], INK, 2.1)
        c.line([a, b], (92, 92, 90), 1.0)
    c.rrect((8.1, 12.1, 11.9, 13.7), 0.45, fill=(96, 96, 94), outline=INK, lw=1.05)
    # 镜头筒：右侧两级（方筒 + 端环）
    c.rrect((14.0, 8.3, 17.0, 11.1), 0.5, fill=(104, 104, 102), outline=INK, lw=1.1)
    c.rrect((16.3, 7.6, 18.0, 11.8), 0.6, fill=(126, 126, 124), outline=INK, lw=1.1)
    # 机身：金属灰渐变圆角块
    c.grad_box((3.0, 6.9, 14.4, 12.4), 1.25, (196, 196, 192), (150, 150, 146))
    c.rrect((3.0, 6.9, 14.4, 12.4), 1.25, outline=INK, lw=1.35)
    c.line([(4.6, 7.9), (12.8, 7.9)], (226, 226, 222), 0.55, cap=False)
    # 两只大眼睛（白眼球 + 黑瞳孔）
    for cx in (7.1, 12.3):
        c.ell((cx - 1.95, 3.35, cx + 1.95, 7.25), fill=(250, 250, 247), outline=INK, lw=1.35)
        c.ell((cx - 0.52, 4.72, cx + 0.52, 5.76), fill=INK)
    return c


def i_credits_button():
    """主菜单 Credits!：同款圆角金属底板 + 笑脸。"""
    c = C(20, 20)
    plate(c)
    c.ell((6.35, 7.15, 8.25, 9.05), fill=INK)
    c.ell((11.75, 7.15, 13.65, 9.05), fill=INK)
    c.arc((5.3, 5.9, 14.7, 14.3), 22, 158, INK, 1.9, cap=True)
    return c


def i_window_default():
    """主菜单 Default size!：同款圆角金属底板 + 右上/左下双头箭头。"""
    c = C(20, 20)
    plate(c)
    c.line([(6.5, 13.5), (13.5, 6.5)], INK, 2.5)
    # 右上箭头
    c.poly([(15.3, 4.7), (10.2, 5.3), (14.7, 9.8)], fill=INK)
    # 左下箭头
    c.poly([(4.7, 15.3), (5.3, 10.2), (9.8, 14.7)], fill=INK)
    return c


def i_sfx_button(on=True):
    """主菜单音效开关：同一块底板 + 白色喇叭和两道声波弧，关掉换红底板。"""
    c = C(20, 20)
    if on:
        plate(c)
    else:
        _red_plate(c)
    glyph = (250, 250, 246)
    c.poly([(3.8, 8.0), (7.0, 8.0), (10.6, 4.8), (10.6, 15.2), (7.0, 12.0), (3.8, 12.0)],
           fill=glyph, outline=INK, lw=1.5)
    for box in ((11.4, 7.2, 14.8, 12.8), (12.0, 5.2, 16.8, 14.8)):
        c.arc(box, -52, 52, INK, 2.5, cap=True)
        c.arc(box, -52, 52, glyph, 1.1, cap=True)
    return c


# ---------------------------------------------------------------- 音量阶梯
VOL_MAX = 10            # 10 档：0%..100%，每档 10%
VOL_W, VOL_H = 46, 20
VOL_X0, VOL_PITCH, VOL_BAR_W = 5.6, 3.6, 2.4
VOL_BASE_Y = 16.2


def _volume_steps(lit):
    """BGM 相对音量阶梯：同款圆角金属底板，里面 10 根从左到右逐级升高的音量条。

    lit=False 是底层（全部空槽），lit=True 是点亮层（全部亮）；运行时把亮层按
    当前档位裁掉右边再叠到底层上，就得到"亮前 N 根"的效果。
    """
    c = C(VOL_W, VOL_H)
    plate(c, box=(0.6, 0.6, VOL_W - 0.6, VOL_H - 0.6), r=2.6)
    for i in range(VOL_MAX):
        h = 3.2 + i * 0.98
        x = VOL_X0 + i * VOL_PITCH
        box = (x, VOL_BASE_Y - h, x + VOL_BAR_W, VOL_BASE_Y)
        if lit:
            c.grad_box(box, 0.45, (176, 214, 252), (96, 152, 224))
            c.rrect(box, 0.45, outline=INK, lw=0.55)
        else:
            c.grad_box(box, 0.45, (88, 88, 86), (58, 58, 56))
            c.rrect(box, 0.45, outline=(24, 24, 22), lw=0.5)
    return c


def i_volume_steps():
    return _volume_steps(False)


def i_volume_steps_on():
    return _volume_steps(True)


ICONS = {
    "run": i_run,
    "play": i_play,
    "stop": i_stop,
    "pause": i_pause,
    "clear": i_clear,
    "back": i_back,
    "retry": i_retry,
    # "edit": i_edit,        # 已改用用户给的线稿：tools/hd_wrench_from_image.py
    "floppy": i_floppy,
    "new": i_new,
    "huh": i_huh,
    "garbage": i_garbage,
    "cog": i_cog,
    "cw_button": i_cw,
    "ccw_button": i_ccw,
    "flip_button": i_flip,
    "plus_up": lambda: i_plus("+"),
    "plus_down": lambda: i_plus("+"),
    "minus_up": lambda: i_plus("-"),
    "minus_down": lambda: i_plus("-"),
    "scroll_up": lambda: i_scroll(True),
    "scroll_down": lambda: i_scroll(False),
    "hotkey": i_hotkey,
    "select_icon": i_select_icon,
    "sliderbar": i_sliderbar,
    "slider": i_slider,
    "x": i_x,
    "grey_up": lambda: i_round_button("grey_up"),
    "green_up": lambda: i_round_button("green_up"),
    "red_up": lambda: i_round_button("red_up"),
    "yellow_up": lambda: i_round_button("yellow_up"),
    "blue_up": lambda: i_round_button("blue_up"),
    "dial_on": lambda: i_dial(True),
    "dial_off": lambda: i_dial(False),
    "dialb_on": lambda: i_dial(True, "bg"),
    "dialb_off": lambda: i_dial(False, "bg"),
    "levelbutton_border": lambda: i_levelbutton("border"),
    "levelbutton_shadow": lambda: i_levelbutton("shadow"),
    "levelbutton_cover": lambda: i_levelbutton("cover"),
    "input_tab": lambda: i_tab_text("in"),
    "output_tab": lambda: i_tab_text("out"),
    "load_button": i_load_button,
    # 顶部三个原为位图外框的图标（v2.0.9 起全部改走同款 plate 底板，形状/尺寸与 cog 完全一致）
    "camera_button": i_camera_button,
    "credits_button": i_credits_button,
    "window_default": i_window_default,
    "bgm_on": lambda: i_bgm_button(True),
    "bgm_off": lambda: i_bgm_button(False),
    "sfx_on": lambda: i_sfx_button(True),
    "sfx_off": lambda: i_sfx_button(False),
    "volume_steps": i_volume_steps,
    "volume_steps_on": i_volume_steps_on,
    "intro_button": lambda: i_letter_button("I"),
    "reset_button": lambda: i_letter_button("R"),
    "rreset_button": lambda: i_letter_button("R", red=True),
}


def main():
    names = sys.argv[1:] or sorted(ICONS)
    for n in names:
        if n not in ICONS:
            print("!! 没有画法:", n)
            continue
        p = ICONS[n]().save(n)
        im = Image.open(p)
        print("%-20s %dx%d" % (n, im.width, im.height))


if __name__ == "__main__":
    main()
