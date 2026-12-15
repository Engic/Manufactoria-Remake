"""窗口与视口：屏幕面、4:3 夹取、屏幕↔逻辑坐标换算。

这一层只认 pygame，不认游戏内容：不知道关卡、不知道状态机，也不碰 ctypes。
换平台（手机上换成 Surface/texture、或者用 Kivy/SDL2 的另一套后端）时，
把 `screen / view / scale` 这三样按同样语义供出去就能接上。
"""

import pygame


class Window:
    """一个可拉伸、长宽比锁死 4:3 的窗口（无头模式下就是个 Surface）。"""

    def __init__(self, logical=(320, 240), scale=3, headless=False, title=None):
        self.logical = (int(logical[0]), int(logical[1]))
        self.headless = headless
        self.default_size = (self.logical[0] * int(scale), self.logical[1] * int(scale))
        if title:
            pygame.display.set_caption(title)
        if headless:
            try:                              # 只为让 convert_alpha 有视频模式，不真的开窗
                pygame.display.set_mode((1, 1))
            except pygame.error:
                pass
            self.screen = pygame.Surface(self.default_size)
        else:
            # 窗口可以拉伸，但长宽比锁死在 320:240：拉宽/拉高会带动另一边，
            # 所以画面永远铺满窗口、不留黑边（见 fit_size）。
            self.screen = pygame.display.set_mode(self.default_size, pygame.RESIZABLE)
        self.raw_size = self.screen.get_size()   # 用户上一次报来的原始尺寸（未夹）
        self.scale = float(scale)
        self.view = pygame.Rect(0, 0, *self.screen.get_size())
        self.view_surf = self.screen

    # ---- 外观 ----
    def set_icon(self, surf):
        """换窗口图标；拿不到设备时静默失败。"""
        if self.headless:
            return False
        try:
            pygame.display.set_icon(surf)
            return True
        except (pygame.error, OSError):
            return False

    def clear(self, color):
        if not self.headless:
            self.screen.fill(color)

    def flip(self):
        if not self.headless and pygame.display.get_surface() is not None:
            pygame.display.flip()

    # ---- 尺寸 ----
    def fit_size(self, size, current=None):
        """把窗口尺寸夹成 4:3：横向纵向永远联动，画面才能铺满、不留黑边。

        判方向要和"上一次用户报过来的原始尺寸"（raw_size）比，不能和当前窗口比：
        Windows 拖动时会把没在拖的那一边按拖动起点还原，拿窗口尺寸做基准会来回打架。
        """
        w0, h0 = self.logical
        if current is None:
            current = self.raw_size or self.screen.get_size()
        w, h = max(1, int(size[0])), max(1, int(size[1]))
        cw, ch = int(current[0]), int(current[1])
        dw, dh = abs(w - cw), abs(h - ch)
        if dw == 0 and dh == 0:                 # 同尺寸的重复事件：别动
            return self.screen.get_size()
        if dw >= dh:                            # 横向主导（含拖角时两边一起动）
            h = int(round(w * h0 / float(w0)))
        else:                                   # 纵向主导
            w = int(round(h * w0 / float(h0)))
        w = max(w0 // 2, w)                     # 别缩到看不清
        return (w, max(h0 // 2, int(round(w * h0 / float(w0)))))

    def layout(self, size=None):
        """按窗口尺寸算视口：窗口已被 fit_size 锁成 4:3，所以视口基本就是整窗。

        返回 (view_surf, scale)。画布、缩放比、鼠标换算都跟着视口走，不做版面重排。
        """
        if size is None:
            size = self.screen.get_size()
        w0, h0 = self.logical
        sw, sh = size
        s = min(sw / float(w0), sh / float(h0))
        vw, vh = max(1, int(round(w0 * s))), max(1, int(round(h0 * s)))
        self.view = pygame.Rect((sw - vw) // 2, (sh - vh) // 2, vw, vh)
        self.scale = s
        self.view_surf = self.screen.subsurface(self.view)
        return self.view_surf, s

    def resize(self, size):
        """按给定尺寸重建显示面（无头时换个 Surface），返回新的 screen。"""
        self.raw_size = (int(size[0]), int(size[1]))
        if self.headless:
            self.screen = pygame.Surface(self.raw_size)
        else:
            self.screen = pygame.display.set_mode(self.raw_size, pygame.RESIZABLE)
        return self.screen

    def adopt_display(self):
        """把 SDL 重建过的显示面拿回来（钩子已经夹好尺寸时用，不再 set_mode）。"""
        surf = pygame.display.get_surface()
        if surf is not None:
            self.screen = surf
        return self.screen

    def reset(self):
        """恢复默认窗口尺寸，返回新的 screen。"""
        return self.resize(self.default_size)

    # ---- 坐标 ----
    def to_logical(self, pos):
        """屏幕坐标 → 逻辑坐标（320x240）；落在黑边上就当成画面外的点。"""
        v = self.view
        if not v.collidepoint(pos):
            return (-999, -999)
        return (int((pos[0] - v.x) / self.scale), int((pos[1] - v.y) / self.scale))
