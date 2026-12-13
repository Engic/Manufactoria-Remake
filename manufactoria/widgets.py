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
    """可聚焦的输入框（名字框 / 描述框 / 分享串框共用），编辑行为按正常输入框来。

    早先这版是 "点一下＝全选，光标永远在末尾" 的简化复刻，改名和写描述时很难受
    （点了中间也插不进字、光标位置也不对）。现在跟 SaveLoadState 那种框一样：

    - 点一下按点击处放光标，按住拖选、Shift+点/Shift+方向键扩选，双击不用管；
    - Ctrl+A 全选、Ctrl+C/X/V 复制剪切粘贴，Backspace/Delete 只删选中的或光标旁那一个；
    - Home/End 走行首行尾（Ctrl 走整串首尾），上下键按视觉行走，多行时回车换行；
    - 没有滚动条：超出框能装下的容量就不收新字，画的时候也裁在边框里侧，
      所以字永远出不了框。

    `align="center"`（名字框）时每行按行宽居中，光标和选区也跟着居中算。
    """

    PAD = 3
    SEL_COLOR = (0x60, 0x80, 0xC0, 0xA0)
    TEXT_INPUT = False       # 由 Game.set_state 按界面开关：开着时字符只从 TEXTINPUT 来

    def __init__(self, rect, text="", size=8, max_len=138, align="left",
                 multiline=False, allow=None):
        self.rect = pygame.Rect(rect)
        self.size = size
        self.align = align
        self.multiline = multiline
        self.max_len = max_len
        self.allow = allow or (lambda ch: ch.isprintable() and ch not in ";|")
        self.focused = False
        self.on_enter = None
        self.on_change = None
        self.on_focus = None         # 拿到焦点时通知别人（同一页两个框要互斥失焦）
        self._text = text or ""
        self._drag = None            # None / "caret"
        self._grab = 0               # 按下时光标的位置（拖选时当锚点）
        self._cache()
        self.caret = len(self._text)
        self.anchor = None

    # ---------------------------------------------------------------- 文本
    @property
    def text(self):
        return self._text

    @text.setter
    def text(self, s):
        """直接赋值也要重折行：否则行缓存停在旧串，画出来是一片空白。"""
        self._text = s or ""
        if getattr(self, "_cw", None):
            self._wrap()
            self.caret = min(self.caret, len(self._text))
            self.anchor = None

    @property
    def cap(self):
        """框里最多能装几个字：每行字数 × 能看的行数，再压到 max_len。"""
        return min(self.max_len if self.max_len else 10 ** 9, self._per * self._rows)

    # ---------------------------------------------------------------- 几何
    def _cache(self):
        """等宽字体，直接按字宽算每行几个字、框里能看几行。"""
        self._lh = draw.line_h(self.size) + 1
        self._cw = max(1.0, draw.text_w("0" * 10, self.size) / 10.0)
        self._per = max(1, int((self.rect.w - 2 * self.PAD) // self._cw))
        rows = max(1, int((self.rect.h - 2 * self.PAD) // self._lh))
        self._rows = rows if self.multiline else 1
        self._wrap()

    def _wrap(self):
        """按字宽硬折行，显式的 \n 另起一行（空串有一行空行，光标才好画）。"""
        per, text, n = self._per, self._text, len(self._text)
        lines, a, i = [], 0, 0
        while i < n:
            if text[i] == "\n":
                lines.append((a, i))
                i += 1
                a = i
                continue
            if i - a >= per:
                lines.append((a, i))
                a = i
                continue
            i += 1
        lines.append((a, n))
        self._lines = lines

    def _line_of(self, i):
        i = max(0, min(i, len(self._text)))
        for k, (a, b) in enumerate(self._lines):
            if a <= i < b:
                return k
        # 落在末尾/空行：取最后一条能容纳它的行（自动折行边界停在上一行末尾）
        for k in range(len(self._lines) - 1, -1, -1):
            a, b = self._lines[k]
            if a <= i <= b:
                return k
        return max(0, len(self._lines) - 1)

    def _line_x0(self, k):
        """这一行正文的起始 x（居中时按行宽算偏移）。"""
        a, b = self._lines[k]
        x = self.rect.x + self.PAD
        if self.align == "center":
            x += (self.rect.w - 2 * self.PAD - (b - a) * self._cw) / 2.0
        return x

    def _caret_xy(self):
        k = self._line_of(self.caret)
        return (self._line_x0(k) + (self.caret - self._lines[k][0]) * self._cw,
                self.rect.y + self.PAD + k * self._lh)

    def caret_pos(self):
        """光标在 320 空间里的像素位置（测试和无头渲染都用得到）。"""
        return self._caret_xy()

    def _pos_to_caret(self, pos):
        k = int((pos[1] - self.rect.y - self.PAD) // self._lh)
        k = max(0, min(k, len(self._lines) - 1))
        a, b = self._lines[k]
        col = int(round((pos[0] - self._line_x0(k)) / self._cw))
        return max(a, min(a + max(0, col), b))

    # ---------------------------------------------------------------- 选区
    def selection(self):
        if self.anchor is None or self.anchor == self.caret:
            return None
        return (min(self.anchor, self.caret), max(self.anchor, self.caret))

    def selected_text(self):
        sel = self.selection()
        return self._text[sel[0]:sel[1]] if sel else ""

    def select_all(self):
        self.anchor, self.caret = 0, len(self._text)

    def _changed(self):
        self.caret = max(0, min(self.caret, len(self._text)))
        if self.on_change:
            self.on_change(self._text)

    # ---------------------------------------------------------------- 编辑
    def hit(self, pos):
        return self.rect.collidepoint(pos)

    def focus(self, select=False):
        if self.on_focus:
            self.on_focus()
        self.focused = True
        self.caret = len(self._text)
        self.anchor = 0 if (select and self._text) else None

    def blur(self):
        self.focused = False
        self.anchor = None
        self._drag = None

    def set_text(self, s, keep_cursor=False):
        self._text = s or ""
        self._wrap()
        if not keep_cursor:
            self.caret = len(self._text)
        self.caret = max(0, min(self.caret, len(self._text)))
        self.anchor = None

    def _move(self, to, extend):
        old = self.caret
        self.caret = max(0, min(to, len(self._text)))
        if extend:
            if self.anchor is None:
                self.anchor = old
        else:
            self.anchor = None

    def delete_selection(self):
        sel = self.selection()
        if not sel:
            return False
        self._text = self._text[:sel[0]] + self._text[sel[1]:]
        self.caret = sel[0]
        self.anchor = None
        self._wrap()
        self._changed()
        return True

    def insert(self, s, kind=None):
        """插入一截字（打一个字、粘一段都走这里）。框装不下就把多的丢掉。"""
        s = "".join(ch for ch in (s or "") if ch == "\n" or self.allow(ch))
        if not self.multiline:
            s = s.replace("\n", " ")
        sel = self.selection()
        room = self.cap - (len(self._text) - (sel[1] - sel[0] if sel else 0))
        if room <= 0 or not s:
            return False
        s = s[:room]
        if sel:
            self._text = self._text[:sel[0]] + s + self._text[sel[1]:]
            self.caret = sel[0] + len(s)
        else:
            self.caret = max(0, min(self.caret, len(self._text)))
            self._text = self._text[:self.caret] + s + self._text[self.caret:]
            self.caret += len(s)
        self.anchor = None
        self._wrap()
        self._changed()
        return True

    # ---------------------------------------------------------------- 事件
    def handle(self, e, app=None):
        """返回 True 表示这个事件被输入框吃掉了。"""
        mpos = app.mouse if app is not None else getattr(e, "pos", (0, 0))

        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if not self.rect.collidepoint(mpos):
                if self.focused:
                    self.blur()
                return False
            shift = bool(getattr(e, "mod", 0) & pygame.KMOD_SHIFT)
            if not self.focused and self.on_focus:
                self.on_focus()
            self.focused = True
            self.caret = self._pos_to_caret(mpos)
            self._grab = self.caret
            self.anchor = self._grab if shift else None
            self._drag = "caret"
            return True

        if e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self._drag = None
            return False

        if e.type == pygame.MOUSEMOTION:
            if self._drag == "caret" and getattr(e, "buttons", (0,))[0]:
                self.caret = self._pos_to_caret(mpos)
                self.anchor = self._grab if self.caret != self._grab else None
                return True
            return False

        if e.type == pygame.TEXTINPUT:
            if not self.focused:
                return False
            self.insert(e.text)
            return True

        if e.type != pygame.KEYDOWN or not self.focused:
            return False

        mod = getattr(e, "mod", 0)
        ctrl = bool(mod & pygame.KMOD_CTRL)
        shift = bool(mod & pygame.KMOD_SHIFT)
        key = e.key

        if key == pygame.K_ESCAPE:
            self.blur()
            return True
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if self.multiline and not ctrl:
                self.insert("\n")
                return True
            self.blur()
            if self.on_enter:
                self.on_enter()
            return True
        if ctrl and key == pygame.K_a:
            self.select_all()
            return True
        if ctrl and key in (pygame.K_c, pygame.K_x):
            sel = self.selected_text()
            if not sel and key == pygame.K_c:
                sel = self._text                  # 没选中就整串（分享串框要这个）
            if sel:
                if app is not None and hasattr(app, "clipboard_set"):
                    app.clipboard_set(sel)
                else:
                    clipboard.set_text(sel)
            if key == pygame.K_x:
                if not self.delete_selection():
                    self._text = ""
                    self.caret = 0
                    self._wrap()
                    self._changed()
            return True
        if ctrl and key == pygame.K_v:
            got = ""
            if app is not None and hasattr(app, "clipboard_get"):
                got = app.clipboard_get()
            else:
                got = clipboard.get_text()
            if got:
                self.insert(got)
            return True
        if key == pygame.K_BACKSPACE:
            if not self.delete_selection() and self.caret > 0:
                self._text = self._text[:self.caret - 1] + self._text[self.caret:]
                self.caret -= 1
                self.anchor = None
                self._wrap()
                self._changed()
            return True
        if key == pygame.K_DELETE:
            if not self.delete_selection() and self.caret < len(self._text):
                self._text = self._text[:self.caret] + self._text[self.caret + 1:]
                self.anchor = None
                self._wrap()
                self._changed()
            return True
        if key in (pygame.K_LEFT, pygame.K_RIGHT):
            step = -1 if key == pygame.K_LEFT else 1
            sel = self.selection()
            if sel and not shift:                 # 无 Shift 的方向键先收掉选区
                self._move(sel[0] if step < 0 else sel[1], False)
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
                self._move(0 if key == pygame.K_HOME else len(self._text), shift)
            else:
                a, b = self._lines[self._line_of(self.caret)]
                self._move(a if key == pygame.K_HOME else b, shift)
            return True
        if key == pygame.K_TAB:
            self.blur()
            return True

        if self.TEXT_INPUT:
            return True                           # 字从 TEXTINPUT 来，KEYDOWN 的 unicode 别再用
        uni = getattr(e, "unicode", "") or ""
        if len(uni) != 1 or not self.allow(uni):
            return True
        self.insert(uni)
        return True

    # ---------------------------------------------------------------- 绘制
    def draw(self, surf):
        draw.field(surf, self.rect)            # 四个框共用同一套细边框
        inner = pygame.Rect(self.rect.x + self.PAD, self.rect.y + self.PAD,
                            self.rect.w - 2 * self.PAD, self.rect.h - 2 * self.PAD)
        old = surf.get_clip() if hasattr(surf, "get_clip") else None
        try:
            surf.set_clip(inner)               # 装不下的内容裁在边框里侧
        except (AttributeError, pygame.error):
            old = None
        sel = self.selection()
        for k, (a, b) in enumerate(self._lines[:self._rows]):
            ty = self.rect.y + self.PAD + k * self._lh
            x0 = self._line_x0(k)
            if sel:
                sa, sb = max(sel[0], a), min(sel[1], b)
                if sa < sb:
                    band = pygame.Surface((max(1, int((sb - sa) * self._cw)),
                                           max(1, int(self._lh))), pygame.SRCALPHA)
                    band.fill(self.SEL_COLOR)
                    surf.blit(band, (x0 + (sa - a) * self._cw, ty))
            if b > a:
                draw.text(surf, self._text[a:b], x0, ty, self.size, draw.WHITE)
        if self.focused:                       # 光标：真按光标位置画
            cx, cy = self._caret_xy()
            draw.rect(surf, draw.WHITE, (int(cx), int(cy), 1, max(1, int(self._lh) - 1)))
        if old is not None:
            try:
                surf.set_clip(old)
            except (AttributeError, pygame.error):
                pass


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
    def _clip_get(self, app):
        if app is not None and hasattr(app, "clipboard_get"):
            return app.clipboard_get()
        return clipboard.get_text()

    def _clip_set(self, app, s):
        if app is not None and hasattr(app, "clipboard_set"):
            return app.clipboard_set(s)
        return clipboard.set_text(s)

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

        if ctrl and key == pygame.K_z and not shift:
            self.undo()
            return True
        if (ctrl and key == pygame.K_y) or (ctrl and shift and key == pygame.K_z):
            self.redo()
            return True
        if ctrl and shift and key == pygame.K_v:
            return True                        # Ctrl+Shift+V 没用，吃掉别外泄
        if ctrl and key == pygame.K_a:
            self.select_all()
            return True
        if ctrl and key in (pygame.K_c, pygame.K_x):
            sel = self.selected_text()
            if not sel:
                sel = self.text                    # 没选中就整串（这框主要用来搬存档码）
            if sel:
                self._clip_set(app, sel)
            if key == pygame.K_x:
                if self.selection():
                    self.delete_selection("cut")
                else:
                    self._replace(0, len(self.text), "", "cut")
            return True
        if ctrl and key == pygame.K_v:
            got = self._clip_get(app)
            if got:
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

class SelectField:
    """条目列表：rows 行可见 + 右侧细滚动条（跟纸带面板同款，没有上下箭头）。

    条目想放多少放多少：滑块长度按「总条数 / 可见行数」算，滚轮滚、按住滑块拖、
    点轨道空白处直接跳；选中行变了会自动滚到看得见的地方。
    """

    PAD = 2
    BAR = 8                       # 滚动条宽（跟纸带面板的 TAPE_BAR_W 一样）
    TRACK_COLOR = (0x5A, 0x5A, 0x5A)
    THUMB_COLOR = (0xC8, 0xC8, 0xC8)

    def __init__(self, rect, rows=8):
        self.rect = pygame.Rect(rect)
        self.rows = rows
        self.items = []
        self.selection = 0
        self.scroll = 0.0         # 最上面那条是第几条（可带小数，拖滑块时用）
        self._drag = None
        self._grab = 0.0
        self.on_select = None

    # ---------------------------------------------------------------- 数据
    def load(self, items):
        self.items = list(items)
        if self.selection >= len(self.items):
            self.selection = max(0, len(self.items) - 1)
        self._clamp()
        self.scroll_to_selection()

    @property
    def max_scroll(self):
        """最多能往下滚几条。"""
        return max(0, len(self.items) - self.rows)

    def _clamp(self):
        top = float(self.max_scroll)
        self.scroll = 0.0 if self.scroll < 0 else (top if self.scroll > top else self.scroll)

    def scroll_to_selection(self):
        if self.selection < self.scroll:
            self.scroll = float(self.selection)
        elif self.selection >= self.scroll + self.rows:
            self.scroll = float(self.selection - self.rows + 1)
        self._clamp()

    # ---------------------------------------------------------------- 几何
    @property
    def inner_h(self):
        return self.rect.h - 2 * self.PAD

    @property
    def row_h(self):
        return self.inner_h / float(max(1, self.rows))

    def body_rect(self):
        """条目区：右侧一条留给滚动条，不管现在用不用的上。"""
        return pygame.Rect(self.rect.x + self.PAD, self.rect.y + self.PAD,
                           self.rect.w - 2 * self.PAD - self.BAR - 1, self.inner_h)

    def track_rect(self):
        return pygame.Rect(self.rect.right - self.BAR - 1, self.rect.y + self.PAD,
                           self.BAR, self.inner_h)

    def row_rect(self, index):
        body = self.body_rect()
        y = self.rect.y + self.PAD + (index - self.scroll) * self.row_h
        return pygame.Rect(body.x, int(round(y)), body.w, int(round(self.row_h)))

    def _thumb(self):
        track = self.track_rect()
        h = max(6, int(round(track.h * self.rows / float(max(1, len(self.items))))))
        span = max(1, self.max_scroll)
        y = track.y + int(round((track.h - h) * min(max(0.0, self.scroll), span) / span))
        return pygame.Rect(track.x, y, track.w, h), span

    def _scroll_from_y(self, y):
        """轨道上的 y -> 偏移（0 = 最上面是第一条）。"""
        track = self.track_rect()
        thumb, span = self._thumb()
        walk = max(1, track.h - thumb.h)
        t = (y - self._grab * thumb.h - track.y) / float(walk)
        t = 0.0 if t < 0 else (1.0 if t > 1 else t)
        return t * span

    # ---------------------------------------------------------------- 交互
    def click(self, pos):
        """返回选中的绝对行号；碰到滚动条返回 'bar'；别的地方 None。"""
        if not self.rect.collidepoint(pos):
            return None
        track = self.track_rect()
        if track.collidepoint(pos):
            if self.max_scroll <= 0:
                return None
            thumb, _span = self._thumb()
            if thumb.collidepoint(pos):
                self._drag = "bar"
                self._grab = (pos[1] - thumb.y) / float(max(1, thumb.h))
            else:                            # 点轨道空白处 = 直接跳过去
                self._drag = "bar"
                self._grab = 0.5
                self.scroll = self._scroll_from_y(pos[1])
                self._clamp()
            return "bar"
        body = self.body_rect()
        if not body.collidepoint(pos) or not self.items:
            return None
        index = int((pos[1] - body.y) // self.row_h + self.scroll)
        index = max(0, min(len(self.items) - 1, index))
        self.selection = index
        self.scroll_to_selection()
        if self.on_select:
            self.on_select(index)
        return index

    def move(self, pos):
        if self._drag == "bar":
            self.scroll = self._scroll_from_y(pos[1])
            self._clamp()
            return True
        return False

    def release(self):
        was = self._drag
        self._drag = None
        return bool(was)

    def wheel(self, dy):
        """滚轮：dy > 0 = 往上滚（看更前面的条目）。"""
        if self.max_scroll <= 0:
            return False
        self.scroll -= dy
        self._clamp()
        return True

    # ---------------------------------------------------------------- 绘制
    def draw(self, surf):
        draw.field(surf, self.rect)            # 和名字/描述/纸带同一个框
        body = self.body_rect()
        old = surf.get_clip() if hasattr(surf, "get_clip") else None
        try:                                   # 滚出去的行裁在框里
            surf.set_clip(pygame.Rect(body.x, body.y, body.w, body.h))
        except (AttributeError, pygame.error):
            old = None
        for i, label in enumerate(self.items):
            rect = self.row_rect(i)
            if rect.bottom <= body.y or rect.y >= body.bottom:
                continue
            selected = i == self.selection
            color = (0xC0, 0xC0, 0xC0) if selected else ((0x88, 0x88, 0x88) if i % 2
                                                         else (0x99, 0x99, 0x99))
            draw.rect(surf, color, rect)
            text = label
            while text and draw.text_w(text, 8) > rect.w - 4:
                text = text[:-1]
            draw.text(surf, text, rect.x + 2, rect.y + 1, 8,
                      (0x10, 0x10, 0x10) if selected else draw.WHITE)
        if old is not None:
            try:
                surf.set_clip(old)
            except (AttributeError, pygame.error):
                pass
        if self.max_scroll > 0:                # 装不下才有滚动条：一条细轨 + 滑块
            track = self.track_rect()
            draw.rect(surf, self.TRACK_COLOR, track)
            thumb, _span = self._thumb()
            draw.rect(surf, self.THUMB_COLOR, thumb)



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

    def label_positions(self):
        """两段说明文字的左边 x：off 与 on 只隔一个空格，整串在开关正上方居中。"""
        w_off = draw.text_w(self.off_text, 8)
        gap = draw.text_w(" ", 8)
        total = w_off + gap + draw.text_w(self.on_text, 8)
        x0 = self.x + 15 - total / 2.0
        return x0, x0 + w_off + gap

    def draw(self, surf):
        pre = "dialb" if self.lamps == "bg" else "dial"
        off_lit = self.OFF_COLOR_BLUE if self.lamps == "bg" else self.OFF_COLOR
        surf.blit(assets.ui("%s_%s.png" % (pre, "on" if self.on else "off")),
                  (self.x, self.y))
        x_off, x_on = self.label_positions()
        draw.text(surf, self.off_text, x_off, self.y - 12, 8,
                  off_lit if not self.on else (0x60, 0x60, 0x60))
        draw.text(surf, self.on_text, x_on, self.y - 12, 8,
                  self.ON_COLOR if self.on else (0x60, 0x60, 0x60))
