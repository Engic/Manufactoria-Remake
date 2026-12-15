"""程序画出来的小图标：颜色圆盘、纸带圆点、打印头、键帽。"""

from .. import assets
import pygame

from . import canvas
from .canvas import hd_size
from .colors import BLACK, DISC_COLORS, DISC_GREY, DISC_QUADRANT
from .shapes import rect, rect_dev
from .text import text

_DISC_ART = {}


def _quadrant_points(cx, cy, r, quarter, steps=24):
    """返回某一格（0 右上 / 1 左上 / 2 左下 / 3 右下）的扇形多边形。"""
    import math
    a0 = [0, 90, 180, 270][quarter]
    pts = [(cx, cy)]
    for i in range(steps + 1):
        a = math.radians(a0 + 90.0 * i / steps)
        pts.append((cx + r * math.cos(a), cy - r * math.sin(a)))
    return pts


def symbol_disc(color_index, size=16):
    """一个 size×size 的转盘按钮（匹配 Writer 元件中心那个盘），返回 assets.Art。

    内部按 8 倍超采样画，交给 Canvas 重采样到屏幕像素，边缘才不毛。
    """
    key = (color_index, size)
    art = _DISC_ART.get(key)
    if art is not None:
        return art
    ss = 8
    n = max(8, int(size)) * ss
    surf = pygame.Surface((n, n), pygame.SRCALPHA)
    c = n / 2.0
    r_plate = c - 1
    r_disc = r_plate * 0.86                       # 黑圈的圆心半径
    ring = max(2, int(r_disc * 0.10))
    # 底板：浅灰圆片，像元件本体那样把黑圈托出来
    pygame.draw.circle(surf, (233, 233, 228), (int(c), int(c)), int(r_plate))
    # 四格：本体色 + 三个灰格
    lit = DISC_QUADRANT.get(color_index)
    for q in range(4):
        col = DISC_COLORS[color_index] if q == lit else DISC_GREY
        pygame.draw.polygon(surf, col, _quadrant_points(c, c, r_disc, q))
    # 十字隔条与黑圈
    for a, b in (((c - r_disc, c), (c + r_disc, c)), ((c, c - r_disc), (c, c + r_disc))):
        pygame.draw.line(surf, BLACK, a, b, ring)
    pygame.draw.circle(surf, BLACK, (int(c), int(c)), int(r_disc), ring)
    # 中心小孔：黑环 + 深色孔 + 一点高光弧（照抄元件盘的样子）
    r_hub = r_disc * 0.32
    pygame.draw.circle(surf, BLACK, (int(c), int(c)), int(r_hub))
    pygame.draw.circle(surf, (36, 36, 34), (int(c), int(c)), int(r_hub * 0.72))
    hub_rect = pygame.Rect(int(c - r_hub * 0.8), int(c - r_hub * 0.8),
                           int(r_hub * 1.6), int(r_hub * 1.6))
    pygame.draw.arc(surf, (238, 238, 232), hub_rect, 1.75, 2.95,
                    max(1, int(r_hub * 0.16)))
    art = assets.Art(surf, float(ss), (size, size))
    _DISC_ART[key] = art
    return art


def keycap(surf, rect, hot, live=True):
    """快捷键帽：12x12 小键盘帽 + 居中数字（原版 Hotkey.as），挂在 rect 下边中间。"""
    cap = assets.ui("hotkey.png")
    cx = rect.centerx - cap.get_width() // 2
    cy = rect.bottom + 2
    surf.blit(cap, (cx, cy))
    n = str(hot)
    f = assets.font(hd_size(7))
    gw, gh = f.size(n)
    text(surf, n, cx + (cap.get_width() - gw / canvas.SCALE) / 2,
         cy + (cap.get_height() - gh / canvas.SCALE) / 2 - 0.4, 7,
         (0x30, 0x30, 0x30) if live else (0x78, 0x78, 0x78))


_DOT_ART = {}


def symbol_dot(rgb, size=9):
    """纸带上的圆点：平涂色圆片，8 倍超采样后交给 Canvas 重采样。

    以前是拿 9x9 的 stacksymbol-s.png 帧最近邻放大，3 倍屏上一眼马赛克。
    """
    key = (tuple(rgb), int(size))
    art = _DOT_ART.get(key)
    if art is not None:
        return art
    ss = 8
    n = int(size) * ss
    surf = pygame.Surface((n, n), pygame.SRCALPHA)
    c = n / 2.0
    pygame.draw.circle(surf, tuple(rgb), (int(c), int(c)), int(c - ss * 0.35))
    art = assets.Art(surf, float(ss), (size, size))
    _DOT_ART[key] = art
    return art


_HEAD_ART = {}


def writer_disc(size=9):
    """打印臂头上的转盘：缩小版的符号按钮——四色齐、十字隔条、中心小孔，外面一圈细边。"""
    key = int(size)
    art = _HEAD_ART.get(key)
    if art is not None:
        return art
    ss = 8
    n = int(size) * ss
    surf = pygame.Surface((n, n), pygame.SRCALPHA)
    c = n / 2.0
    r = c - ss * 0.28                             # 外沿跟圆点差不多大
    ring = max(3, int(ss * 0.55))                 # 外面那圈薄边（整圈实心，9px 上才不掉）
    edge = (26, 26, 24)
    r_in = r - ring                               # 四瓣收在薄边里面
    pygame.draw.circle(surf, edge, (int(c), int(c)), int(r))        # 整块深色底盘
    for q in range(4):                            # 0 右上蓝 / 1 左上红 / 2 左下黄 / 3 右下绿
        pygame.draw.polygon(surf, DISC_COLORS[q + 1], _quadrant_points(c, c, r_in, q))
    for a, b in (((c - r_in, c), (c + r_in, c)), ((c, c - r_in), (c, c + r_in))):
        pygame.draw.line(surf, edge, a, b, max(1, int(ss * 0.34)))   # 十字分割线
    # 中心小圆洞：黑环 + 深孔 + 一点高光弧
    r_hub = r_in * 0.30
    pygame.draw.circle(surf, edge, (int(c), int(c)), int(r_hub + ring * 0.55))
    pygame.draw.circle(surf, (38, 38, 36), (int(c), int(c)), max(1, int(r_hub)))
    hub = pygame.Rect(int(c - r_hub), int(c - r_hub), int(r_hub * 2), int(r_hub * 2))
    pygame.draw.arc(surf, (236, 236, 230), hub, 1.75, 2.95, max(1, int(ss * 0.16)))
    art = assets.Art(surf, float(ss), (size, size))
    _HEAD_ART[key] = art
    return art


_HEAD_SHADOW = {}


def _head_shadow(width, dot):
    """打印臂的影子：跟头一个形状（圆 + 直臂）的淡黑块，画一次按宽度缓存。"""
    key = (int(width), int(dot))
    art = _HEAD_SHADOW.get(key)
    if art is None:
        ss = 4
        w = int(width + dot / 2.0 + 3)
        h = int(dot + 5)
        mask = pygame.Surface((int(round(w * ss)), int(round(h * ss))), pygame.SRCALPHA)
        cx_, cy_ = dot / 2.0 * ss, (dot / 2.0 + 1) * ss
        pygame.draw.rect(mask, (255, 255, 255, 255),
                         (int(round(cx_)), int(round(cy_ - 3.5 * ss)),
                          int(round(width * ss)), int(round(7 * ss))))
        pygame.draw.circle(mask, (255, 255, 255, 255), (int(cx_), int(cy_)),
                           int(round(dot / 2.0 * ss)))
        mask.fill((0, 0, 0, 255), None, pygame.BLEND_RGBA_MULT)        # 形状变黑
        mask.fill((255, 255, 255, 44), None, pygame.BLEND_RGBA_MULT)   # 整体压到 ~17%
        art = assets.Art(mask, float(ss), (w, h))
        _HEAD_SHADOW[key] = art
    return art


def writehead(surf, cx, cy, width, dot=9):
    """打印臂：四色转盘（盘心 = 圆点中心）+ 一条直臂，上沿一条高光亮线、下沿一条阴影暗线，
    底下压一条跟头同形状的淡影。
    """
    if width < 1:
        return
    width = max(1, int(round(width)))
    # 全对齐到整像素：圆点按钮本身就画在整格上，臂头也落在整格才不差半像素
    x0 = int(round(cx - dot / 2.0))
    y0 = int(round(cy - dot / 2.0))
    top = int(round(cy - 3.5))
    surf.blit(_head_shadow(width, dot), (x0, y0 + 1))
    # 直臂：本体平涂一色，上沿一条很细的高光、下沿一条一样细的近黑线，两头对称
    rect(surf, (0xC2, 0xC2, 0xBA), (cx, top, width, 7))
    rect_dev(surf, (0xF2, 0xF2, 0xEA), cx, top, width, 0.5)
    rect_dev(surf, (0x2A, 0x2A, 0x24), cx, top + 6.5, width, 0.5)
    surf.blit(writer_disc(dot), (x0, y0))
