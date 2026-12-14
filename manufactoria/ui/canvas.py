"""逻辑画布：把 320x240 直接画到屏幕像素上，以及文字"先记账后绘制"的状态。

原版是 Flixel 的相机缩放；这里反着做——文字不画在 320x240 上再放大（8-9 号字放大
3 倍只会糊成一团），而是先把要画的字记在 `_pending` 里，整张画面放大到屏幕分辨率后
再用「屏幕尺寸」的字号直接画上去：字号翻 3 倍、笔画不再互相吃，字形干净。

`SCALE`（屏幕宽/320）、`_pending`、`_measure`（字宽缓存）是全包唯一的可变量，
所以只住在这个模块里：谁要改就 `canvas.SCALE = ...`，别的模块一律读
`canvas.SCALE`，不会出现"改了副本"的坑。
"""

from .. import assets
import pygame


SCALE = 3.0


_pending = []


_measure = {}


class Canvas:
    """把 320x240 的「逻辑画布」直接画到屏幕像素上。

    原来是把所有东西先画进 320x240 的小画布，最后整体放大 3 倍——那样再清晰的
    素材也只剩 3 倍马赛克。现在每次 blit 都按 SCALE 直接落到屏幕分辨率的
    像素上：高清素材从 4 倍（乃至 512 方形）重采样到目标大小，细节留得住；
    本来就只有 1 倍的图（临时拼出来的方块之类）用最近邻放大，保持像素感的锐利。

    对外接口刻意和 pygame.Surface 保持一致（blit/fill/set_clip/get_clip/
    get_width/get_height/get_size/get_at），这样 states/ 与 ui/fields.py 里
    那一堆 surf.blit(...) 一行都不用改。
    """

    MAX_CACHE = 3000

    def __init__(self, surf, k):
        self.surf = surf
        self.k = float(k)
        self.clip = None
        self._cache = {}

    # ---- 尺寸（逻辑坐标）----
    def get_width(self):
        return int(round(self.surf.get_width() / self.k))

    def get_height(self):
        return int(round(self.surf.get_height() / self.k))

    def get_size(self):
        return (self.get_width(), self.get_height())

    def get_rect(self):
        return pygame.Rect(0, 0, self.get_width(), self.get_height())

    # ---- 裁剪（记录的是逻辑矩形）----
    def set_clip(self, rect):
        if rect is None:
            self.clip = None
            self.surf.set_clip(None)
            return
        r = pygame.Rect(rect)
        self.clip = r
        self.surf.set_clip(pygame.Rect(int(round(r.x * self.k)), int(round(r.y * self.k)),
                                       max(1, int(round(r.w * self.k))),
                                       max(1, int(round(r.h * self.k)))))

    def get_clip(self):
        return self.clip if self.clip is not None else self.get_rect()

    # ---- 取色（测试脚本用；按屏幕像素取）----
    def get_at(self, pos):
        return self.surf.get_at((int(round(pos[0] * self.k)), int(round(pos[1] * self.k))))

    # ---- 绘制 ----
    def fill(self, color, rect=None, special_flags=0):
        if rect is None:
            self.surf.fill(color, None, special_flags)
            return
        r = pygame.Rect(rect)
        self.surf.fill(color, (int(round(r.x * self.k)), int(round(r.y * self.k)),
                               max(1, int(round(r.w * self.k))),
                               max(1, int(round(r.h * self.k)))), special_flags)

    def blit(self, src, dest, area=None, special_flags=0):
        if isinstance(dest, pygame.Rect):
            dx, dy = dest.x, dest.y
        else:
            dx, dy = dest[0], dest[1]
        raw, f, lw, lh = _unpack(src)
        if area is None:
            box = None
            sw, sh = lw, lh
        else:
            ar = pygame.Rect(area)
            box = (int(round(ar.x * f)), int(round(ar.y * f)),
                   max(1, int(round(ar.w * f))), max(1, int(round(ar.h * f))))
            sw, sh = ar.w, ar.h
        dw = max(1, int(round(sw * self.k)))
        dh = max(1, int(round(sh * self.k)))
        img = self._resample(src, raw, f, box, dw, dh)
        alpha = raw.get_alpha()
        if alpha is not None and alpha < 255:
            img = img.copy()
            img.set_alpha(alpha)
        return self.surf.blit(img, (int(round(dx * self.k)), int(round(dy * self.k))),
                              None, special_flags)

    def blit_raw(self, surface, dest):
        """原样贴（不缩放），dest 仍是逻辑坐标 —— 给「已经自己算好像素」的场合用。"""
        if isinstance(dest, pygame.Rect):
            dx, dy = dest.x, dest.y
        else:
            dx, dy = dest[0], dest[1]
        return self.surf.blit(surface, (int(round(dx * self.k)), int(round(dy * self.k))))

    def _resample(self, src, raw, f, box, dw, dh):
        key = (id(src), box, dw, dh)
        hit = self._cache.get(key)
        if hit is not None:
            return hit[1]
        if box is None:
            part = raw
        else:
            part = raw.subsurface(pygame.Rect(box))
        if (part.get_width(), part.get_height()) == (dw, dh):
            out = part
        elif f > 1.01:
            out = pygame.transform.smoothscale(part, (dw, dh))
        else:
            out = pygame.transform.scale(part, (dw, dh))   # 1 倍图：像素感放大
        if len(self._cache) > self.MAX_CACHE:
            self._cache.clear()
        self._cache[key] = (src, out)      # 顺手攥住 src，防止 id 被复用
        return out


def _unpack(src):
    """取出 (真实像素, 倍率, 逻辑宽, 逻辑高)。"""
    if hasattr(src, "f"):
        return src.surf, src.f, src.w, src.h
    w, h = src.get_size()
    return src, 1.0, w, h


def hd_size(size):
    """320 空间里的字号 -> 屏幕像素字号。"""
    return max(6, int(round(size * SCALE)))


def flush(surf):
    """把所有排队的文字画到已经放大好的屏幕表面上。"""
    canvas = isinstance(surf, Canvas)
    for s, x, y, size, color, italic, clip in _pending:
        img = assets.font(hd_size(size), italic).render(s, True, color)
        if canvas:                             # 少见：直接喂画布，clip 本来就是逻辑坐标
            surf.set_clip(clip)
        elif clip is None:
            surf.set_clip(None)
        else:
            surf.set_clip(pygame.Rect(int(round(clip.x * SCALE)),
                                      int(round(clip.y * SCALE)),
                                      max(1, int(round(clip.w * SCALE))),
                                      max(1, int(round(clip.h * SCALE)))))
        surf.blit(img, (int(round(x * SCALE)), int(round(y * SCALE))))
    surf.set_clip(None)
    del _pending[:]
