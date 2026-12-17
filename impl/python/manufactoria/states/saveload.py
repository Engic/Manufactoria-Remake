"""存档界面：导入 / 导出分享串。"""


import pygame

from .. import assets, audio, custom, share, ui

from ..levels import CUSTOM_MAX, CUSTOM_OFFSET, LEVELS, get as get_level, is_custom
from ..save import LOCKED
from ..tiles import Board

from .base import State


SHARE_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    "?&=;:,.|*_-+/")


def parse_share_string(text):
    """原版 SaveLoadState.load：从 '?lvl=3&code=c11:6f3;' 里解出关卡与机器码。

    关卡号是 1 起（原版 `lvl=(FlxG.level+1)`），返回的 level 是 0 起；没写 lvl 就是 None。
    没有 'code=' 时整串都当机器码，方便直接粘 'c11:6f3;'。
    """
    return share.parse(text)


class SaveLoadState(State):
    """原版 States/SaveLoadState.as：一个大输入框 + 剪贴板。

    原版的输入框里是 `?lvl=N&code=...`（浏览器地址栏用的分享串）。这里照样：
    - 框是真正能编辑的（`ui.EditBox`）：点击定位光标、拖选、Ctrl+A/C/X/V、
      Backspace/Delete、Home/End、超出时右侧滚动条；只收合法字符；
    - Enter 或底部 Load 按钮把串解析出来载入；
    - 串里带 lvl=N 就切到那一关（只允许已解锁的关，和原版一致）。

    每关现在存一串历史（最新在前，只有最新那条可能还没通关），载入的机器就是这一关
    「当前那一版」，不再有覆盖与否的开关——会不会顶掉老串由「布局是否相同」决定。

    `index` 为 None 时（从主菜单进来）没有当前关卡，框是空的，专门用来粘别人的串。
    """

    def __init__(self, app, index=None):
        super().__init__(app)
        self.index = index
        self.copied_hint = 0.0
        self.tooltip = ui.Tooltip()
        # 输入框高度按用户要求翻倍（原版 60 → 120），字号缩小到 7 以便一行塞更多字；
        # 内容超出时框里出滚动条，框本身可以像记事本一样编辑。
        self.field = pygame.Rect(5, 5, 310, 120)
        self.box = ui.EditBox(
            self.field, size=7, max_len=4000,
            allow=lambda ch: ch in SHARE_CHARS,
            placeholder="Paste a level code here, like ?lvl=3&code=c12:6f3;")
        self.back = pygame.Rect(5, 215, 20, 20)
        # 载入按钮挪到返回按钮右边，和它同高同 y（原来孤零零待在框里）
        self.load_btn = pygame.Rect(28, 215, 20, 20)
        self.hint_y = 130
        if index is not None:
            self.box.set_text(self.share_string(index))

    # 老代码/测试都直接读写 state.text，这里让它就是框里的文字
    @property
    def text(self):
        return self.box.text

    @text.setter
    def text(self, value):
        self.box.set_text(value)

    def share_string(self, index):
        ctm = None
        slot = custom.slot_of(index)
        if slot is not None:                 # 原版：自定义关把整关串一起带上
            ctm = self.app.save.custom_codes()[slot] or None
        return share.make(index, self.app.board.dump(), ctm)

    def enter(self):
        audio.bgm("bgm_build" if self.index is not None else "bgm_menu")
        if self.index is not None:
            self.box.set_text(self.share_string(self.index))
        self.box.focused = True       # 进来就能直接敲，不用先点一下

    # ---- 载入 ----
    def load_from(self):
        from .build import BuildState
        app = self.app
        lvl, code = parse_share_string(self.text)
        start = self.index if self.index is not None else 0
        if lvl is not None:
            if not (0 <= lvl < CUSTOM_OFFSET + CUSTOM_MAX):
                self.text = "Malformed string!"
                audio.play("error")
                return
            if lvl < len(LEVELS) and app.save.unlocked[lvl] == LOCKED:
                app.say("Level %d is not unlocked yet." % (lvl + 1), 2.5)
                audio.play("error")
                return
            if lvl >= CUSTOM_OFFSET:
                # 自定义关：字符串里必须带整关定义，先装进槽里
                slot = lvl - CUSTOM_OFFSET
                spec = custom.parse(self.text)
                if spec is None:
                    self.text = "Malformed string!"
                    audio.play("error")
                    return
                app.save.set_custom(slot, custom.serialize(*spec))
                custom.refresh(app.save)
                app.level_entry = "select"
                app.editor_slot = slot
            start = lvl
        board = Board(get_level(start).dim)
        n = board.load(code)
        if not n:
            self.text = "Malformed string!"
            audio.play("error")
            return
        app.board = board
        # 原版 load 末尾会 saveLevel()：机器落到目标关。现在它只是这一关「当前那一版」，
        # 跟老串比对、去重、把重复的老串提前，等退出这一关时再做（见 Save.settle）。
        # 存的串一律是 board.dump()（标准次序），粘进来的次序再乱也会被归正。
        app.save.save_solution(start, board.dump())
        app.say("Loaded %d parts into %s." % (n, get_level(start).name), 2.5)
        app.set_state(BuildState(app, start))
        audio.play("stamp")               # 读档成功：机器已落到盘面上

    def go_back(self):
        from .build import BuildState
        from .level_select import LevelSelectState
        from .menu import MenuState
        if self.index is None:
            self.app.set_state(MenuState(self.app))
        elif is_custom(self.index):
            self.app.set_state(LevelSelectState(self.app))
        else:
            self.app.set_state(BuildState(self.app, self.index))
        audio.play("ui_back")

    def copy_out(self):
        """把选区（没选区就是整串）复制到剪贴板。"""
        got = self.box.selected_text() or self.box.text
        if got and self.app.clipboard_set(got):
            self.copied_hint = 2.0
            return True
        self.app.say("No clipboard available.", 2.0)
        return False

    def paste_in(self):
        """在光标处粘贴（替换选区）。老入口保留着，playtest 还在用。"""
        got = self.app.clipboard_get()
        if not got:
            self.app.say("The clipboard is empty.", 2.0)
            return False
        self.box.insert(got, "paste")
        self.copied_hint = 0.0
        return True

    # ---- 事件 ----
    def handle(self, e):
        # Esc / Enter 是界面级的，先于输入框处理（否则会被框全吃掉）
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.go_back()
                return
            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.load_from()
                return
        if self.box.handle(e, self.app):
            return

        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            if self.back.collidepoint(pos):
                self.go_back()
            elif self.load_btn.collidepoint(pos):
                self.load_from()

    def update(self, dt):
        from .menu import _Desc
        if self.copied_hint > 0:
            self.copied_hint = max(0.0, self.copied_hint - dt)
        mouse = self.app.mouse
        target = None
        if self.field.collidepoint(mouse):
            target = _Desc("Edit the code!",
                           "Click to put the cursor, drag or Shift+arrows to select. "
                           "Ctrl+A/C/X/V work like any text box, Ctrl+Z/Y undo/redo, "
                           "and Win+V picks an older one straight into the box. Enter loads it.")
        elif self.back.collidepoint(mouse):
            target = _Desc("Back!", "Back to the board!")
        elif self.load_btn.collidepoint(mouse):
            target = _Desc("Load!", "Load the code in the box! (Or just press Enter!)")
        self.tooltip.set(target)
        self.tooltip.update(dt)

    # ---- 绘制 ----
    def draw(self, surf):
        surf.fill(ui.BG)
        self.box.draw(surf)
        ui.text_block(surf,
                        "Copy this string and send it to others to share your machine! "
                        "Edit or paste a code into the box, then press Enter to load.",
                        5, self.hint_y, 310, 8, (0x20, 0x20, 0x20))
        # 每关存一条历史：最新在前，只有最新那条可能还没通关，所以这里不再需要
        # OVERWRITE 开关——布局跟老串一样就只是把它提到最新，不一样才多留一条。
        ui.text_block(surf,
                        "This machine becomes this level's newest version. Old versions "
                        "are kept: a layout equal to an earlier successful one is just "
                        "moved back to the top, never stored twice.",
                        5, 150, 310, 8, (0x20, 0x20, 0x20))
        surf.blit(assets.ui("run.png"), self.load_btn.topleft)
        surf.blit(assets.ui("back.png"), self.back.topleft)
        if self.copied_hint > 0:
            ui.centered(surf, "Copied to clipboard!", 160, 190, 10, ui.DARK_GREEN)
        self.tooltip.draw(surf, self.app.mouse)


# ---------------------------------------------------------------- 杂项界面

# 原版 IntroState 的六段过场（save.data.scenes 的六个槽）：
# 0 序章 / 1 分支 / 2 输出 / 3 颜色 / 4 二进制 / 5 结尾那封信
