"""关卡编辑器用到的小控件：原版 FlxInputText / SelectField / Dial 的复刻。

原版这三个都是 Flixel 里的类：
- `FlxInputText`：灰底白框的输入框，`backgroundColor = (~color) ^ 0x888888`，
  `borderColor = color`；名字框 16 号居中、描述框 8 号多行。
- `SelectField`：8 行列表 + 右侧滚动条（scroll_up / scroll_down / 页码）。
- `Dial`：`dial_on/off.png` 加左右两行小字，关着的那半粉、开着的那半绿。
"""

import pygame

from . import assets, draw


class TextField:
    """可聚焦的输入框。点击即聚焦并全选（原版 LevelSelectState 就是这么干的）。"""

    def __init__(self, rect, text="", size=8, max_len=138, align="left",
                 multiline=False, allow=None):
        self.rect = pygame.Rect(rect)
        self.text = text or ""
        self.size = size
        self.max_len = max_len
        self.align = align
        self.multiline = multiline
        self.allow = allow or (lambda ch: ch.isprintable() and ch not in ";|")
        self.focused = False
        self.cursor = len(self.text)
        self.select_all = False
        self.on_enter = None
        self.on_change = None

    # ---- 状态 ----
    def hit(self, pos):
        return self.rect.collidepoint(pos)

    def focus(self, select=True):
        self.focused = True
        self.cursor = len(self.text)
        self.select_all = bool(select and self.text)

    def blur(self):
        self.focused = False
        self.select_all = False

    def set_text(self, s, keep_cursor=False):
        self.text = s or ""
        if not keep_cursor:
            self.cursor = len(self.text)
        self.select_all = False

    def _changed(self):
        self.cursor = min(self.cursor, len(self.text))
        if self.on_change:
            self.on_change(self.text)

    # ---- 事件 ----
    def handle(self, e, app=None):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.hit(app.mouse if app else e.pos):
                self.focus(select=True)
            else:
                self.blur()
            return False
        if e.type != pygame.KEYDOWN or not self.focused:
            return False

        mod = getattr(e, "mod", 0)
        ctrl = bool(mod & pygame.KMOD_CTRL)
        if e.key == pygame.K_ESCAPE:
            self.blur()
            return True
        if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.blur()
            if self.on_enter:
                self.on_enter()
            return True
        if ctrl and e.key == pygame.K_a:
            self.select_all = True
            return True
        if ctrl and e.key in (pygame.K_c, pygame.K_x):
            if app is not None:
                text = self.text if self.select_all else self.text[:self.cursor]
                app.clipboard_set(text)
            if e.key == pygame.K_x and self.select_all:
                self.text = ""
                self.cursor = 0
                self.select_all = False
                self._changed()
            return True
        if ctrl and e.key == pygame.K_v:
            if app is not None:
                got = app.clipboard_get()
                if got:
                    self.set_text(got[:self.max_len])
                    self._changed()
            return True
        if e.key == pygame.K_BACKSPACE:
            if self.select_all:
                self.text = ""
            elif self.cursor > 0:
                self.text = self.text[:self.cursor - 1] + self.text[self.cursor:]
                self.cursor -= 1
            self.select_all = False
            self._changed()
            return True
        if e.key == pygame.K_DELETE:
            if self.select_all:
                self.text = ""
            else:
                self.text = self.text[:self.cursor] + self.text[self.cursor + 1:]
            self.select_all = False
            self._changed()
            return True
        if e.key == pygame.K_LEFT:
            self.cursor = max(0, self.cursor - 1)
            self.select_all = False
            return True
        if e.key == pygame.K_RIGHT:
            self.cursor = min(len(self.text), self.cursor + 1)
            self.select_all = False
            return True
        if e.key == pygame.K_HOME:
            self.cursor = 0
            return True
        if e.key == pygame.K_END:
            self.cursor = len(self.text)
            return True

        uni = getattr(e, "unicode", "") or ""
        if len(uni) != 1 or not self.allow(uni):
            return True
        if not self.multiline and uni in "\n\r\t":
            return True
        if self.select_all:
            self.text = ""
            self.cursor = 0
            self.select_all = False
        if len(self.text) >= self.max_len:
            return True
        self.text = self.text[:self.cursor] + uni + self.text[self.cursor:]
        self.cursor += 1
        self._changed()
        return True

    # ---- 绘制 ----
    def draw(self, surf):
        if self.size >= 12:                   # 名字框：灰底白框
            draw.rect(surf, (0x88, 0x88, 0x88), self.rect)
            draw.rect(surf, draw.WHITE, self.rect, 1)
        else:
            draw.rect(surf, (0x8C, 0x8C, 0x8C), self.rect)
            draw.rect(surf, (0xB8, 0xB8, 0xB8), self.rect, 1)
        pad = 3
        width = self.rect.w - pad * 2
        lines = draw.wrap(self.text, width, self.size)
        lh = draw.line_h(self.size) + 1
        max_lines = max(1, int((self.rect.h - pad * 2) // lh))
        if len(lines) > max_lines:            # 太多行就滚到底，保证光标看得见
            lines = lines[-max_lines:]
        for i, ln in enumerate(lines):
            ty = self.rect.y + pad + i * lh
            if self.align == "center":
                draw.text(surf, ln, self.rect.x + (self.rect.w - draw.text_w(ln, self.size)) / 2,
                          ty, self.size, draw.WHITE)
            else:
                draw.text(surf, ln, self.rect.x + pad, ty, self.size, draw.WHITE)
        if not self.focused:
            return
        # 光标：把 text[:cursor] 折行后放在最后一行的末尾
        before = draw.wrap(self.text[:self.cursor], width, self.size) or [""]
        cx = self.rect.x + pad + draw.text_w(before[-1], self.size)
        row = min(len(before) - 1, max_lines - 1)
        cy = self.rect.y + pad + max(0, row) * lh
        draw.rect(surf, draw.WHITE, (int(cx), int(cy), 1, int(lh)))


class SelectField:
    """原版 SelectField：8 行条目 + 右侧滚动条。"""

    def __init__(self, rect, rows=8):
        self.rect = pygame.Rect(rect)
        self.rows = rows
        self.items = []
        self.page = 0
        self.selection = 0
        self.on_select = None

    # ---- 数据 ----
    def load(self, items):
        self.items = list(items)
        if self.selection >= len(self.items):
            self.selection = max(0, len(self.items) - 1)

    def page_count(self):
        return max(1, (len(self.items) + self.rows - 1) // self.rows)

    def row_rect(self, row):
        inner_h = (self.rect.h - 4) / self.rows
        return pygame.Rect(self.rect.x + 2, int(self.rect.y + 2 + row * inner_h),
                           self.rect.w - 20, int(inner_h))

    def scroll_rects(self):
        bar_x = self.rect.right - 18
        return (pygame.Rect(bar_x, self.rect.y + 2, 16, self.rect.h - 4),
                pygame.Rect(bar_x, self.rect.y + 2, 16, 16),
                pygame.Rect(bar_x, self.rect.bottom - 17, 16, 15))

    # ---- 交互 ----
    def click(self, pos):
        """返回 'up' / 'down' / 选中的绝对行号 / None。"""
        if not self.rect.collidepoint(pos):
            return None
        _bar, up, down = self.scroll_rects()
        if up.collidepoint(pos):
            self.page = (self.page - 1) % self.page_count()
            return "page"
        if down.collidepoint(pos):
            self.page = (self.page + 1) % self.page_count()
            return "page"
        if pos[0] > self.rect.right - 20:
            return None
        inner_h = (self.rect.h - 4) / self.rows
        row = int((pos[1] - self.rect.y - 2) // inner_h)
        row = max(0, min(self.rows - 1, row))
        index = self.page * self.rows + row
        if index >= len(self.items):
            return None
        self.selection = index
        if self.on_select:
            self.on_select(index)
        return index

    # ---- 绘制 ----
    def draw(self, surf):
        draw.rect(surf, (0x76, 0x76, 0x76), self.rect)
        for row in range(self.rows):
            index = self.page * self.rows + row
            rect = self.row_rect(row)
            selected = index == self.selection
            color = (0xC0, 0xC0, 0xC0) if selected else ((0x88, 0x88, 0x88) if row % 2
                                                         else (0x99, 0x99, 0x99))
            draw.rect(surf, color, rect)
            label = self.items[index] if index < len(self.items) else "-"
            draw.text(surf, label[:16], rect.x + 2, rect.y + 1, 8,
                      (0x10, 0x10, 0x10) if selected else draw.WHITE)
        bar, up, down = self.scroll_rects()
        draw.rect(surf, (0xAA, 0xAA, 0xAA), bar)
        surf.blit(assets.ui("scroll_up.png"), up.topleft)
        surf.blit(assets.ui("scroll_down.png"), down.topleft)
        num = str(self.page)
        draw.text(surf, num, bar.x + (16 - draw.text_w(num, 8)) / 2,
                  self.rect.centery - 4, 8, (0x10, 0x10, 0x10))


class Dial:
    """原版 Dial：一个 30x25 的开关，左边写 off 文案（粉）、右边写 on 文案（绿）。

    lamps：指示灯配色。``"rg"`` = 左红右绿（Reject/Accept、No/Yes），
    ``"bg"`` = 左蓝右绿（Normal/Binary、Filter/Output）。指针永远指向亮着的那颗。
    """

    OFF_COLOR = (0xFF, 0xB0, 0xB0)
    ON_COLOR = (0xB0, 0xFF, 0xB0)
    # 左蓝右绿那套：off 文案跟着左灯变成淡蓝，纯度同样压低
    OFF_COLOR_BLUE = (0xB8, 0xD2, 0xFF)

    def __init__(self, x, y, off_text, on_text, on=False, lamps="rg"):
        self.x, self.y = x, y
        self.off_text = off_text
        self.on_text = on_text
        self.on = on
        self.lamps = lamps
        self.rect = pygame.Rect(x, y, 30, 25)
        self.on_click = None

    def hit(self, pos):
        return self.rect.collidepoint(pos)

    def toggle(self):
        self.on = not self.on
        if self.on_click:
            self.on_click()

    def click(self):
        self.toggle()

    def draw(self, surf):
        pre = "dialb" if self.lamps == "bg" else "dial"
        off_lit = self.OFF_COLOR_BLUE if self.lamps == "bg" else self.OFF_COLOR
        surf.blit(assets.ui("%s_%s.png" % (pre, "on" if self.on else "off")),
                  (self.x, self.y))
        draw.text(surf, self.off_text, self.x - 22, self.y - 15, 8,
                  off_lit if not self.on else (0x60, 0x60, 0x60))
        draw.text(surf, self.on_text, self.x + 20, self.y - 15, 8,
                  self.ON_COLOR if self.on else (0x60, 0x60, 0x60))
