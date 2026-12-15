"""通用控件：悬停气泡（Tooltip）与按钮（Button）。"""

import pygame

from .colors import TOOLTIP_BG, WHITE
from .shapes import rect
from .text import line_h, text, text_w, wrap
class Tooltip:
    """原版 Tooltip.as：记录当前悬停按钮，0.75s 出简短说明，2.5s 换成详细说明。"""

    SHORT_TIME = 0.75
    LONG_TIME = 2.5

    def __init__(self, size=8):
        self.target = None
        self.hover = 0.0
        self.text = ""
        self.size = size          # 全游戏统一 8；主菜单会把它压到和左下说明同一个字号

    def set(self, target):
        if target is self.target:
            return
        # 每帧都会新建描述对象，用文本内容判断「还是同一个东西」
        if target is not None and self.target is not None:
            same = (target.describe(False) == self.target.describe(False)
                    and target.describe(True) == self.target.describe(True))
            if same:
                self.target = target
                return
        self.target = target
        self.hover = 0.0
        self.text = ""

    def update(self, dt):
        if self.target is None:
            self.text = ""
            return
        self.hover += dt
        if self.hover >= self.LONG_TIME:
            self.text = self.target.describe(True) or ""
        elif self.hover >= self.SHORT_TIME:
            self.text = self.target.describe(False) or ""

    def draw(self, surf, mouse):
        if not self.text:
            return
        size = self.size
        lines = wrap(self.text, 118, size)
        w = max(text_w(ln, size) for ln in lines) + 4
        lh = line_h(size)
        h = len(lines) * lh + 2
        x, y = mouse[0] + 5, mouse[1] + 5
        if x + w > 320:
            x = 320 - w
        if y + h > 240:
            y = 239 - h
        rect(surf, TOOLTIP_BG, (x, y + 1, w, h))
        for i, ln in enumerate(lines):
            text(surf, ln, x + 1, y + 2 + i * lh, size, WHITE)


class Button:
    """最小按钮：矩形 + 图标 + 描述，供悬停说明和点击检测使用。"""

    def __init__(self, rect, img=None, short="", long="", key=None, enabled=True):
        self.rect = pygame.Rect(rect)
        self.img = img
        self.short = short
        self.long = long
        self.key = key
        self.enabled = enabled
        self.hover = False

    def hit(self, pos):
        return self.enabled and self.rect.collidepoint(pos)

    def describe(self, verbose):
        return (self.long if verbose else self.short) if self.enabled else ""

    def draw(self, surf, pos, pressed=False):
        self.hover = self.hit(pos)
        if self.img is not None:
            surf.blit(self.img, (self.rect.x, self.rect.y))
        elif self.enabled:
            rect(surf, (0xC0, 0xC0, 0xC0), self.rect)
        else:
            rect(surf, (0x80, 0x80, 0x80), self.rect)
