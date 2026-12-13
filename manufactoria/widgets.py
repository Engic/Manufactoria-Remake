"""关卡编辑器用到的小控件：原版 FlxInputText / SelectField / Dial 的复刻。

原版这三个都是 Flixel 里的类：
- `FlxInputText`：灰底白框的输入框，`backgroundColor = (~color) ^ 0x888888`，
  `borderColor = color`；名字框 16 号居中、描述框 8 号多行。
- `SelectField`：8 行列表 + 右侧滚动条（scroll_up / scroll_down / 页码）。
- `Dial`：`dial_on/off.png` 加左右两行小字，关着的那半粉、开着的那半绿。
"""

import pygame

from . import assets, clipboard, draw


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


class EditBox:
    """真正能编辑的多行输入框（存档码框用的那种）。

    和上面的 `TextField` 不同：`TextField` 是原版 FlxInputText 的简化复刻（点一下＝全选），
    这个像记事本：

    - 点击定位光标、拖选、Shift+方向键扩选、Ctrl+A 全选、Ctrl+C/X/V 复制剪切粘贴；
    - Backspace / Delete 只删选中的或光标旁那一个，任何位置都能插字；
    - Home / End 走行首行尾（Ctrl 走整串首尾），上下键按视觉行移动；
    - 内容超过框高时自动滚到光标处，并在右侧出现可拖动、可滚轮的滚动条；
    - 只收 `allow(ch)` 放行的字符，粘贴进来的脏字符会被滤掉。
    """

    PAD = 3
    BAR = 4                     # 滚动条宽（逻辑像素）
    SEL_COLOR = (0x60, 0x80, 0xC0, 0x70)
    HIST_ROWS = 6               # 剪贴板历史一次列几条
    TYPING_GAP = 800            # 连续打字/连删合成一步 undo 的时间窗（毫秒）

    def __init__(self, rect, text="", size=7, allow=None, max_len=4000,
                 bg=(0xFF, 0xFF, 0xFF), fg=(0x10, 0x10, 0x10),
                 border=(0x40, 0x40, 0x40), placeholder=""):
        self.rect = pygame.Rect(rect)
        self.size = size
        self.allow = allow or (lambda ch: ch.isprintable())
        self.max_len = max_len
        self.bg, self.fg, self.border = bg, fg, border
        self.placeholder = placeholder
        self._text = text or ""
        self.caret = len(self.text)
        self.anchor = None               # 选区的另一端；None = 没有选区
        self.scroll = 0.0                # 首行行号（可以是小数，滚动条拖动时用）
        self.focused = False
        self._drag = None                # None / "caret" / "bar"
        self._bar_grab = 0.0
        self._lines = [(0, len(self.text))]
        self._wrap_w = None
        self._undo = []                  # (text, caret, anchor) 快照栈
        self._redo = []
        self._last_kind = None
        self._last_ms = 0
        self.history = None              # 打开剪贴板历史时是那几条文字
        self.hist_sel = 0
        self._cache()

    # ---------------------------------------------------------------- 文本
    @property
    def text(self):
        return self._text

    @text.setter
    def text(self, s):
        """直接赋值也要重折行：否则行缓存停在旧串，画出来是一片空白。"""
        self._text = s or ""
        if getattr(self, "_cw", None):
            self._rewrap()

    # ---------------------------------------------------------------- 几何
    def _cache(self):
        """重算「每行几个字 / 有几行 / 框里能看几行」。等宽字体，直接按字宽算。"""
        self._lh = draw.line_h(self.size) + 1
        self._cw = max(1.0, draw.text_w("0" * 10, self.size) / 10.0)
        self._visible = max(1, int((self.rect.h - 2 * self.PAD) // self._lh))
        self._rewrap()

    def _rewrap(self):
        inner = self.rect.w - 2 * self.PAD
        per = max(1, int(inner // self._cw))
        lines, i, n = [], 0, len(self.text)
        if n == 0:
            self._lines = [(0, 0)]
            self._per = per
            return
        while i < n:
            lines.append((i, min(i + per, n)))
            i += per
        self._lines = lines
        self._per = per
        # 行数超出可视区 → 右侧要占一条滚动条，正文宽度得让出来，重折一次
        if len(lines) > self._visible:
            per = max(1, int((inner - self.BAR - 1) // self._cw))
            if per != self._per:
                lines, i = [], 0
                while i < n:
                    lines.append((i, min(i + per, n)))
                    i += per
                self._lines = lines
                self._per = per
        self._clamp_scroll()

    @property
    def overflow(self):
        return len(self._lines) > self._visible

    def _clamp_scroll(self):
        top = max(0, len(self._lines) - self._visible)
        self.scroll = 0.0 if self.scroll < 0 else (top if self.scroll > top else self.scroll)

    def _line_of(self, i):
        i = max(0, min(i, len(self.text)))
        for k, (a, b) in enumerate(self._lines):
            if a <= i < b:
                return k
        return len(self._lines) - 1

    def _x_of(self, i):
        k = self._line_of(i)
        a = self._lines[k][0]
        return self.rect.x + self.PAD + (i - a) * self._cw

    def _caret_xy(self):
        k = self._line_of(self.caret)
        return self._x_of(self.caret), self.rect.y + self.PAD + (k - self.scroll) * self._lh

    def caret_pos(self):
        """光标在 320 空间里的像素位置（测试和无头渲染都用得到）。"""
        return self._caret_xy()

    def _pos_to_caret(self, pos):
        k = int((pos[1] - self.rect.y - self.PAD) // self._lh) + int(self.scroll)
        k = max(0, min(k, len(self._lines) - 1))
        a, b = self._lines[k]
        col = int(round((pos[0] - self.rect.x - self.PAD) / self._cw))
        return max(a, min(a + max(0, col), b))

    def _bar_rects(self):
        track = pygame.Rect(self.rect.right - self.BAR - 1, self.rect.y + 1,
                            self.BAR, self.rect.h - 2)
        n = max(1, len(self._lines))
        h = max(8, int(track.h * self._visible / n))
        top = track.y + int((track.h - h) * (self.scroll / max(1, n - self._visible)))
        return track, pygame.Rect(track.x, top, track.w, h)

    # ---------------------------------------------------------------- 编辑
    def set_text(self, s, keep_caret=False):
        self.text = (s or "")[:self.max_len]
        if not keep_caret:
            self.caret = len(self.text)
            self.scroll = 0.0
        self.anchor = None
        self._rewrap()
        self.scroll_to_caret()
        del self._undo[:]                  # 换了一份内容，之前那些步数不算数了
        del self._redo[:]
        self._last_kind = None

    # ---------------------------------------------------------------- 撤销
    def _push_undo(self, kind):
        now = pygame.time.get_ticks()
        if (kind in ("type", "delete") and self._last_kind == kind
                and now - self._last_ms < self.TYPING_GAP):
            self._last_ms = now            # 连着敲的几个字算一步
            del self._redo[:]
            return
        self._undo.append((self.text, self.caret, self.anchor))
        if len(self._undo) > 200:
            del self._undo[0]
        del self._redo[:]
        self._last_kind = kind
        self._last_ms = now

    def _restore(self, snap):
        self._text = snap[0]
        self.caret = min(snap[1], len(self._text))
        self.anchor = None if snap[2] is None else min(snap[2], len(self._text))
        self._rewrap()
        self.scroll_to_caret()

    def can_undo(self):
        return bool(self._undo)

    def can_redo(self):
        return bool(self._redo)

    def undo(self):
        if not self._undo:
            return False
        self._redo.append((self.text, self.caret, self.anchor))
        self._restore(self._undo.pop())
        self._last_kind = None
        return True

    def redo(self):
        if not self._redo:
            return False
        self._undo.append((self.text, self.caret, self.anchor))
        self._restore(self._redo.pop())
        self._last_kind = None
        return True

    def select_all(self):
        self.anchor = 0
        self.caret = len(self.text)

    def selection(self):
        if self.anchor is None or self.anchor == self.caret:
            return None
        return (min(self.anchor, self.caret), max(self.anchor, self.caret))

    def selected_text(self):
        sel = self.selection()
        return self.text[sel[0]:sel[1]] if sel else ""

    def _replace(self, a, b, s, kind="edit"):
        self._push_undo(kind)
        self.text = self.text[:a] + s + self.text[b:]
        self.text = self.text[:self.max_len]
        self.caret = a + len(s)
        self.anchor = None
        self._rewrap()
        self.scroll_to_caret()

    def delete_selection(self, kind="delete"):
        sel = self.selection()
        if sel:
            self._replace(sel[0], sel[1], "", kind)
            return True
        return False

    def insert(self, s, kind=None):
        """插入一截文字：滤掉 allow 不放行的字符，替换掉选区。"""
        s = "".join(ch for ch in s if self.allow(ch))
        if not s:
            return False
        if kind is None:
            kind = "type" if len(s) == 1 else "paste"
        sel = self.selection()
        if sel:
            self._replace(sel[0], sel[1], s, kind)
        else:
            self._replace(self.caret, self.caret, s, kind)
        return True

    def scroll_to_caret(self):
        k = self._line_of(self.caret)
        if k < self.scroll:
            self.scroll = float(k)
        elif k >= self.scroll + self._visible:
            self.scroll = float(k - self._visible + 1)
        self._clamp_scroll()

    # ---------------------------------------------------------------- 剪贴板
    # Windows 自带的 Win+V 面板程序管不了（开关在系统设置里），所以自己留一份
    # 最近用过的文字：程序里复制的、粘进来的、系统剪贴板变过的都记，Ctrl+Shift+V
    # 打开列表挑一条粘。
    def _clip_get(self, app):
        if app is not None and hasattr(app, "clipboard_get"):
            return app.clipboard_get()
        return clipboard.get_text()

    def _clip_set(self, app, s):
        if app is not None and hasattr(app, "clipboard_set"):
            return app.clipboard_set(s)
        return clipboard.set_text(s)

    def _clip_history(self, app):
        if app is not None and hasattr(app, "clipboard_history"):
            return app.clipboard_history()
        return clipboard.history()

    def _clip_remember(self, app, s):
        return clipboard.remember(s)

    def history_open(self):
        return self.history is not None

    def _hist_rects(self):
        items = self.history or []
        rows = max(1, min(len(items), self.HIST_ROWS))
        rh = int(self._lh) + 2
        return pygame.Rect(self.rect.x, self.rect.bottom + 2, self.rect.w,
                           rows * rh + 4), rh, rows

    def open_history(self, app=None, items=None):
        got = list(items) if items is not None else list(self._clip_history(app))
        if not got:
            return False
        self.history = got[:self.HIST_ROWS]
        self.hist_sel = 0
        return True

    def close_history(self):
        self.history = None

    def move_history(self, step):
        if not self.history:
            return False
        n = len(self.history)
        self.hist_sel = (self.hist_sel + step) % n
        return True

    def choose_history(self, i=None, app=None):
        if not self.history:
            return False
        i = self.hist_sel if i is None else i
        i = max(0, min(i, len(self.history) - 1))
        got = self.history[i]
        self.close_history()
        if self.insert(got, "paste"):
            self._clip_remember(app, got)
            return True
        return False

    def _move(self, to, extend):
        old = self.caret
        self.caret = max(0, min(to, len(self.text)))
        if extend:
            if self.anchor is None:
                self.anchor = old            # 扩选从「原来的光标」起，不是从新位置起
        else:
            self.anchor = None
        self.scroll_to_caret()

    # ---------------------------------------------------------------- 事件
    def handle(self, e, app=None):
        """返回 True 表示这个事件被输入框吃掉了。"""
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = app.mouse if app is not None else e.pos
            if self.history is not None:       # 历史列表开着：先看点在不在列表上
                rect, rh, rows = self._hist_rects()
                if rect.collidepoint(pos):
                    row = int((pos[1] - rect.y - 2) // rh)
                    if 0 <= row < rows:
                        return self.choose_history(row, app)
                    return True
                self.close_history()           # 点别处就收起来，接着按正常点法走
            if not self.rect.collidepoint(pos):
                self.focused = False
                self.anchor = None
                return False
            self.focused = True
            if self.overflow:
                track, thumb = self._bar_rects()
                if track.collidepoint(pos):
                    if thumb.collidepoint(pos):
                        self._drag = "bar"
                        self._bar_grab = (pos[1] - thumb.y) / max(1, thumb.h)
                    else:                        # 点空白 = 翻到那一页
                        self.scroll = self._scroll_from_y(pos[1] - self._lh * self._visible / 2)
                        self._clamp_scroll()
                    return True
            shift = bool(getattr(e, "mod", 0) & pygame.KMOD_SHIFT)
            old = self.caret
            self.caret = self._pos_to_caret(pos)
            self.anchor = old if shift else None    # Shift+点 = 从原光标扩选过来
            self._drag = "caret"
            return True

        if e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self._drag = None
            return False

        if e.type == pygame.MOUSEMOTION:
            if self._drag == "caret" and (e.buttons[0] if hasattr(e, "buttons") else 0):
                self.caret = self._pos_to_caret((app.mouse if app is not None else e.pos))
                if self.anchor is None:
                    self.anchor = self.caret
                self.scroll_to_caret()
                return True
            if self._drag == "bar":
                y = (app.mouse if app is not None else e.pos)[1] - self._bar_grab * 8
                self.scroll = self._scroll_from_y(y)
                self._clamp_scroll()
                return True
            return False

        if e.type == pygame.MOUSEWHEEL:
            pos = app.mouse if app is not None else (self.rect.centerx, self.rect.centery)
            if self.rect.collidepoint(pos) and self.overflow:
                self.scroll -= e.y * 2
                self._clamp_scroll()
                return True
            return False

        if e.type == pygame.TEXTINPUT:
            # 真机上的字符只从 TEXTINPUT 来（SDL 文本输入开着，KEYDOWN 的 unicode
            # 也带着同一个字，两处都插就会变成打一个字出两个）
            if self.focused and self.insert(e.text):
                return True
            return self.focused

        if e.type != pygame.KEYDOWN or not self.focused:
            return False

        mod = getattr(e, "mod", 0)
        ctrl = bool(mod & pygame.KMOD_CTRL)
        shift = bool(mod & pygame.KMOD_SHIFT)
        key = e.key

        if self.history is not None:           # 历史列表开着时只认这几个键
            if key == pygame.K_ESCAPE:
                self.close_history()
                return True
            if key in (pygame.K_UP, pygame.K_DOWN):
                self.move_history(-1 if key == pygame.K_UP else 1)
                return True
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                return self.choose_history(None, app)
            if key in (pygame.K_HOME, pygame.K_END):
                self.hist_sel = 0 if key == pygame.K_HOME else len(self.history) - 1
                return True
            self.close_history()               # 别的键：收起列表，照常处理

        if ctrl and key == pygame.K_z and not shift:
            self.undo()
            return True
        if (ctrl and key == pygame.K_y) or (ctrl and shift and key == pygame.K_z):
            self.redo()
            return True
        if ctrl and shift and key == pygame.K_v:
            if not self.open_history(app):
                self._last_kind = "noop"
                return True                    # 历史是空的：吃掉这个键，别插进脏东西
            return True
        if ctrl and key == pygame.K_a:
            self.select_all()
            return True
        if ctrl and key in (pygame.K_c, pygame.K_x):
            sel = self.selected_text()
            if not sel:
                sel = self.text                    # 没选中就整串（这框主要用来搬存档码）
            if sel:
                self._clip_set(app, sel)
                self._clip_remember(app, sel)
            if key == pygame.K_x:
                if self.selection():
                    self.delete_selection("cut")
                else:
                    self._replace(0, len(self.text), "", "cut")
            return True
        if ctrl and key == pygame.K_v:
            got = self._clip_get(app)
            if got:
                self._clip_remember(app, got)
                self.insert(got, "paste")
            return True
        if key == pygame.K_BACKSPACE:
            if not self.delete_selection() and self.caret > 0:
                self._replace(self.caret - 1, self.caret, "", "delete")
            return True
        if key == pygame.K_DELETE:
            if not self.delete_selection() and self.caret < len(self.text):
                self._replace(self.caret, self.caret + 1, "", "delete")
            return True
        if key in (pygame.K_LEFT, pygame.K_RIGHT):
            step = -1 if key == pygame.K_LEFT else 1
            if self.selection() and not shift:     # 无 Shift 的方向键先收掉选区
                self.caret = self.selection()[0] if step < 0 else self.selection()[1]
                self.anchor = None
                self.scroll_to_caret()
                return True
            self._move(self.caret + step, shift)
            return True
        if key in (pygame.K_UP, pygame.K_DOWN):
            step = -1 if key == pygame.K_UP else 1
            k0 = self._line_of(self.caret)
            col = self.caret - self._lines[k0][0]
            k = max(0, min(k0 + step, len(self._lines) - 1))
            a, b = self._lines[k]
            self._move(min(a + col, b), shift)
            return True
        if key in (pygame.K_HOME, pygame.K_END):
            if ctrl:
                self._move(0 if key == pygame.K_HOME else len(self.text), shift)
            else:
                a, b = self._lines[self._line_of(self.caret)]
                self._move(a if key == pygame.K_HOME else b, shift)
            return True
        if key == pygame.K_TAB:
            return True
        return True                            # 焦点在框里，别的键也不外泄（Esc/Enter 除外）

    def _scroll_from_y(self, y):
        track, thumb = self._bar_rects()
        span = max(1, track.h - thumb.h)
        t = (y - track.y) / span
        t = 0.0 if t < 0 else (1.0 if t > 1 else t)
        return t * max(0, len(self._lines) - self._visible)

    # ---------------------------------------------------------------- 绘制
    def draw(self, surf):
        draw.rect(surf, self.bg, self.rect)
        draw.rect(surf, (0x20, 0x20, 0x20) if self.focused else self.border,
                  self.rect, 1)
        inner = pygame.Rect(self.rect.x + self.PAD, self.rect.y + self.PAD,
                            self.rect.w - 2 * self.PAD, self.rect.h - 2 * self.PAD)
        old_clip = surf.get_clip() if hasattr(surf, "get_clip") else None
        try:
            surf.set_clip(inner)
        except (AttributeError, pygame.error):
            old_clip = None
        sel = self.selection()
        top = int(self.scroll)
        for k in range(top, min(len(self._lines), top + self._visible + 1)):
            a, b = self._lines[k]
            ty = self.rect.y + self.PAD + (k - self.scroll) * self._lh
            if sel:
                sa, sb = max(sel[0], a), min(sel[1], b)
                if sa < sb:
                    band = pygame.Surface((max(1, int((sb - sa) * self._cw)),
                                           int(self._lh)), pygame.SRCALPHA)
                    band.fill(self.SEL_COLOR)
                    surf.blit(band, (self._x_of(sa), ty))
            if b > a:
                draw.text(surf, self.text[a:b], self.rect.x + self.PAD, ty,
                          self.size, self.fg)
        if not self.text and self.placeholder:
            draw.text(surf, self.placeholder[:self._per],
                      self.rect.x + self.PAD, self.rect.y + self.PAD,
                      self.size, (0x80, 0x80, 0x80))
        if old_clip is not None:
            try:
                surf.set_clip(old_clip)
            except (AttributeError, pygame.error):
                pass
        if self.overflow:                       # 右侧滚动条
            track, thumb = self._bar_rects()
            draw.rect(surf, (0xE0, 0xE0, 0xE0), track)
            draw.rect(surf, (0x80, 0x80, 0x80), track, 1)
            draw.rect(surf, (0x58, 0x58, 0x58), thumb)
        if self.focused:                        # 光标（图片里那根竖线）
            cx, cy = self._caret_xy()
            draw.rect(surf, (0, 0, 0), (int(cx), int(cy), 1, int(self._lh) - 1))

    def draw_popup(self, surf):
        """剪贴板历史列表（贴在框下面）。单独一个方法，让界面最后再画它，压在别的字上面。"""
        if not self.history:
            return
        if isinstance(surf, draw.Canvas) and draw.SCALE > 1.05:
            # 缩放模式下文字是排队到最后才画的。先把已经排队的字落到画布上，
            # 否则底板会先铺、提示文字后到，从列表里透出来。
            draw.flush(surf.surf)
        rect, rh, rows = self._hist_rects()
        draw.rect(surf, (0x10, 0x10, 0x10), rect)
        draw.rect(surf, (0xC0, 0xC0, 0xC0), rect, 1)
        for i in range(rows):
            y = rect.y + 2 + i * rh
            if i == self.hist_sel:
                draw.rect(surf, (0x30, 0x50, 0x90), (rect.x + 1, y, rect.w - 2, rh))
            s = self.history[i]
            if len(s) > 48:
                s = s[:47] + ".."
            draw.text(surf, s, rect.x + 4, y + 1, self.size, (0xF0, 0xF0, 0xF0))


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
