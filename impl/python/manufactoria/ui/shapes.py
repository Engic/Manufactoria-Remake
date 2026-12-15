"""几何原语：矩形、线、贴图居中、着色。"""

from .. import assets
import pygame

from .canvas import Canvas, _unpack

def blit_center(surf, art, rect):
    """把图摆在 rect（逻辑矩形）正中。

    偏移量按设备像素取整，所以 19x19 的格子里放 16x16 的图时，3 倍下左右各
    留 4 像素、6 倍下各留 9 像素——不会因为 1.5 个逻辑像素的四舍五入偏到一边。
    """
    _raw, _f, lw, lh = _unpack(art)
    k = float(getattr(surf, "k", 1.0))
    dx = ((rect[2] - lw) * k) // 2 / k
    dy = ((rect[3] - lh) * k) // 2 / k
    return surf.blit(art, (rect[0] + dx, rect[1] + dy))


def rect(surf, color, r, width=0):
    """pygame.draw.rect 的逻辑坐标版。"""
    if not isinstance(surf, Canvas):
        return pygame.draw.rect(surf, color, r, width)
    rr = pygame.Rect(r)
    k = surf.k
    w = max(1, int(round(rr.w * k)))
    h = max(1, int(round(rr.h * k)))
    border = max(1, int(round(width * k))) if width else 0
    return pygame.draw.rect(surf.surf, color,
                            (int(round(rr.x * k)), int(round(rr.y * k)), w, h), border)


def rect_dev(surf, color, x, y, w, h):
    """按逻辑坐标给、但允许「半格」的高度：细到设备的 1–2 像素才画得出细线。"""
    k = float(getattr(surf, "k", 1.0))
    raw = surf.surf if isinstance(surf, Canvas) else surf
    return pygame.draw.rect(raw, color,
                            (int(round(x * k)), int(round(y * k)),
                             max(1, int(round(w * k))), max(1, int(round(h * k)))))


def line(surf, color, a, b, width=1):
    """pygame.draw.line 的逻辑坐标版。"""
    if not isinstance(surf, Canvas):
        return pygame.draw.line(surf, color, a, b, width)
    k = surf.k
    return pygame.draw.line(surf.surf, color,
                            (int(round(a[0] * k)), int(round(a[1] * k))),
                            (int(round(b[0] * k)), int(round(b[1] * k))),
                            max(1, int(round(width * k))))


def sprite(surf, img, x, y, angle=0, alpha=255):
    if angle % 360 == 0 and alpha >= 255:
        surf.blit(img, (int(x), int(y)))
        return
    art = img if isinstance(img, assets.Art) else assets.Art(img)
    rot = art.rotate(-angle) if angle % 360 else art       # Flash 角度是顺时针
    if alpha < 255:
        rot = tint(rot, (255, 255, 255), alpha)
    surf.blit(rot, (int(x + img.get_width() / 2 - rot.get_width() / 2),
                    int(y + img.get_height() / 2 - rot.get_height() / 2)))


def tint(img, color, alpha=255):
    """给整张图染色（原版用 sprite.color 做死亡闪色）。"""
    art = img if isinstance(img, assets.Art) else assets.Art(img)
    out = art.copy()
    out.surf.fill(color + (alpha,), None, pygame.BLEND_RGBA_MULT)
    return out
