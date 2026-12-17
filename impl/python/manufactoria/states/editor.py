"""关卡编辑器：自定义关的名字、描述、测试与输入输出。"""


import pygame

from .. import assets, audio, custom, ui

from ..levels import CUSTOM_OFFSET, get as get_level
from ..tiles import Board

from .base import State
from .tape import (
    disc_index, draw_tape_panel, tape_panel_bar_move, tape_panel_bar_press,
    tape_panel_bar_release, tape_panel_wheel)


class LevelEditState(State):
    """原版 LevelEditState：名字、描述、盘面大小、二进制开关、最多 8 条测试、纸带输入。

    版面（2026-12 重排）：名字框 (5,10,200,22) 与下面两个框的外边界同宽；描述框
    (5,38,97,90) 与测试列表 (108,38,97,90) 同 y、同高、同宽，四个框共用同一套 1px
    细边框；两个开关 Normal/Binary、Filter/Output 落在同一条横线 y=176 上，各在自己
    框的正下方，Reject/Accept 开关（只有 Output+Filter 时才出现，那时纸带不画）也放在
    y=176，三个开关的说明文字自然同高；两组 ± 都只留出「比两位数字略宽」的空当，
    标签行 y=129、± 行 y=141；纸带 (240,10) 76x213；五个符号按钮 (207, 20+30i) 是
    Writer 转盘的样子；Input!/Output! 页签 (240,215)/(296,215) 左右对称；左下
    Cancel/Test/Save 在 (5,215)/(30,215)/(55,215)。
    """

    IN, OUT = False, True
    FILTER, OUTPUT = False, True

    def __init__(self, app, slot):
        super().__init__(app)
        self.slot = slot
        self.index = CUSTOM_OFFSET + slot
        self.app.editor_slot = slot
        self.loading = True
        lv = get_level(self.index)
        self.name_field = ui.TextField(
            (5, 10, 200, 22), lv.name if lv else "Level Name!", size=16, max_len=20,
            align="center")
        self.desc_field = ui.TextField(
            (5, 38, 97, 90), lv.desc if lv else "Level description!", size=8, multiline=True)
        self.name_field.on_focus = self.desc_field.blur    # 两个框只有一个拿焦点
        self.desc_field.on_focus = self.name_field.blur
        self.dim = lv.dim if lv else 13
        self.binary = ui.Dial(38, 176, "Normal", "Binary", on=bool(lv and lv.binary), lamps="bg")
        self.io = ([t.copy() for t in lv.io] if lv else custom.default_tests())
        self.mode_out = self.FILTER
        self.accept = True
        self.io_is_out = self.IN
        self.tape = ""
        self.out_memo = {}          # 测试序号 -> 拨回 Output 时要还原的那条输出圆点串
        self.output_dial = ui.Dial(141, 176, "Filter", "Output",
                                        on=self.mode_out, lamps="bg")
        # Reject/Accept 塞进右列那个框里：水平跟另两个开关同一条线，竖直正对框的中线
        self.accept_dial = ui.Dial(263, 176, "Reject", "Accept", on=self.accept)
        self.list = ui.SelectField((108, 38, 97, 90), rows=8)
        self.list.load([t.name for t in self.io])
        self.list.selection = 0
        self.list.on_select = self.select_test

        # 两组 ± 用同一个空当：中间只比两位数字宽一点（13 是最宽的情况）
        gap = ui.text_w("13", 8) + 10
        span = 9 + gap + 9
        size_x, test_x = 53 - span // 2, 156 - span // 2
        self.buttons = {
            "size_minus": pygame.Rect(size_x, 141, 9, 9),
            "size_plus": pygame.Rect(size_x + 9 + gap, 141, 9, 9),
            "test_minus": pygame.Rect(test_x, 141, 9, 9),
            "test_plus": pygame.Rect(test_x + 9 + gap, 141, 9, 9),
            "cancel": pygame.Rect(5, 215, 20, 20),
            "test": pygame.Rect(30, 215, 20, 20),
            "save": pygame.Rect(55, 215, 20, 20),
            "in_tab": pygame.Rect(240, 215, 20, 20),
            "out_tab": pygame.Rect(296, 215, 20, 20),
        }
        # 五个按钮的次序跟 Input 界面一致：1 蓝 / 2 红 / 3 黄 / 4 绿 / 5 删一个，
        # 每个下面挂一个数字键帽；列距 33 是「16 的按钮 + 12 的键帽 + 一点缝」
        self.colors = [(222, 16 + 33 * i) for i in range(5)]
        # 别写成 "brgy"[i-1]——那个串的第 3 位是 g，黄绿会反过来。
        self.color_letters = ("b", "r", "y", "g", "")
        self.tooltip = ui.Tooltip()
        self.dirty_tape = True
        self.load_current()
        self.loading = False

    def enter(self):
        audio.bgm("bgm_build")

    # ---- 测试串编辑 ----
    def current(self):
        return self.io[self.list.selection] if self.io else None

    def load_current(self):
        test = self.current()
        if test is None:
            return
        if test.mode == "output":
            self.mode_out = self.OUTPUT
        else:
            self.mode_out = self.FILTER
            self.accept = test.accepts == custom.ACCEPT
        if self.io_is_out == self.IN:
            self.tape = test.input
        else:
            self.tape = self.out_text() if self.mode_out == self.OUTPUT else ""

    def out_text(self):
        """这个测试记着的输出圆点串：Filter 态的测试靠 out_memo 记，Output 态看 accepts。"""
        test = self.current()
        if test is None:
            return ""
        if test.mode == "output":
            return test.accepts
        return self.out_memo.get(self.list.selection, "")

    def select_test(self, index):
        if not self.loading:
            self.commit_test()
        self.load_current()

    def commit_test(self, reset_output=False):
        """把当前编辑的东西写回选中的测试。

        原版 `updateTest(resetOutput)` 的关键点：`resetOutput` 不管当前在哪一页都生效
        （Filter → 'x'、Output → ''），否则站在 Input 页拨 Filter/Output 开关会像没反应。
        """
        test = self.current()
        if test is None:
            return
        text_in = self.tape if self.io_is_out == self.IN else test.input
        if reset_output:
            text_out = custom.REJECT if self.mode_out == self.FILTER else ""
        elif self.io_is_out == self.OUT:
            if self.mode_out == self.FILTER:
                text_out = custom.ACCEPT if self.accept else custom.REJECT
            else:
                text_out = self.tape
        elif self.mode_out == self.FILTER:
            text_out = custom.ACCEPT if self.accept else custom.REJECT
        else:
            # 站在 Input 页把拨盘拨到 Output：用记忆里的串，别把别处的输出清掉
            text_out = self.out_memo.get(self.list.selection,
                                         test.accepts if test.mode == "output" else "")
        if text_out not in (custom.ACCEPT, custom.REJECT):
            self.out_memo[self.list.selection] = text_out
        self.io[self.list.selection] = custom.TestString(
            text_in, text_out, "Test %d" % (self.list.selection + 1))
        self.list.load([t.name for t in self.io])
        self.list.selection = min(self.list.selection, len(self.io) - 1)

    def toggle_output_mode(self):
        """拨 Filter/Output：只在**离开 Output 页**时才把输出串收起来，来回拨不丢串。"""
        self.commit_test()                  # 先按当前模式把页面上的串记进测试
        self.mode_out = not self.mode_out
        if self.mode_out == self.FILTER:
            self.accept = False             # 跟原版 resetOutput 一致：拨回 Filter 默认 Reject
        if self.io_is_out == self.OUT:
            if self.mode_out == self.FILTER:
                self.out_memo[self.list.selection] = self.tape      # 收进记忆，页面清空
                self.tape = ""
            else:
                self.tape = self.out_text()                          # 拨回来：原串还原
        self.dirty_tape = True
        self.commit_test()                  # 再按新模式写回（Filter 就写 * 或 x）
        self.list.load([t.name for t in self.io])
        self.list.selection = min(self.list.selection, len(self.io) - 1)

    def toggle_to_input(self):
        if self.io_is_out == self.OUT:
            self.commit_test()
            self.io_is_out = self.IN
            self.tape = self.current().input

    def toggle_to_output(self):
        if self.io_is_out == self.IN:
            self.commit_test()
            self.io_is_out = self.OUT
            self.tape = self.out_text() if self.mode_out == self.OUTPUT else ""

    def push_symbol(self, letter):
        # 串可以任意长（原版限 50 个，框装不下就滚）
        if letter:
            self.tape += letter
            audio.play("place_part")
        if self.io_is_out == self.IN:
            self.commit_test()

    def press_color(self, i):
        """第 i 个符号按钮：0-3 往纸带上塞一个色，4 是把尾巴上一个删掉。"""
        if i >= 4:
            self.pop_symbol()
        else:
            self.push_symbol(self.color_letters[i])

    def pop_symbol(self):
        if self.tape:
            self.tape = self.tape[:-1]
            audio.play("remove_part")
        if self.io_is_out == self.IN:
            self.commit_test()

    # ---- 关卡 ----
    def build_level(self):
        self.commit_test()
        io = [custom.TestString(t.input, t.accepts) for t in self.io]
        lv = custom.build(self.index, self.name_field.text, self.desc_field.text,
                          io, self.dim, self.binary.on)
        return lv, io

    def store(self):
        lv, io = self.build_level()
        code = custom.serialize(lv.name, lv.desc, io, self.dim, self.binary.on)
        self.app.save.set_custom(self.slot, code)
        custom.refresh(self.app.save)
        return lv

    def to_select(self, sound="ui_back"):
        from .level_select import LevelSelectState
        self.app.set_state(LevelSelectState(self.app))
        if sound:
            audio.play(sound)

    def test_level(self):
        from .build import BuildState
        lv = self.store()
        self.app.board = Board(lv.dim)
        self.app.malevo = None
        self.app.level_entry = "select"
        self.app.undo_keep.pop(self.index, None)   # 编辑器试玩 = 一块全新的空盘
        self.app.set_state(BuildState(self.app, self.index))
        audio.play("ui_click")

    # ---- 事件 ----
    def handle(self, e):
        fields = (self.name_field, self.desc_field)
        for field in fields:
            if field.handle(e, self.app):
                if field.focused:                 # 两个框只有一个能拿着焦点
                    for other in fields:
                        if other is not field:
                            other.blur()
                return
        if e.type == pygame.KEYDOWN and pygame.K_1 <= e.key <= pygame.K_5:
            self.press_color(e.key - pygame.K_1)      # 热键跟按钮上的数字一致，按住会连发
            return
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            if (self.io_is_out == self.IN or self.mode_out == self.OUTPUT):
                if tape_panel_bar_press(240, 10, 76, 205, self.binary.on, pos):
                    return
            for field in (self.name_field, self.desc_field):
                if field.hit(pos):
                    field.focus()          # handle() 里已经按点击处放好光标了
                    return
            picked = self.list.click(pos)
            if picked == "bar" or isinstance(picked, int):
                return
            if self.binary.hit(pos):
                self.binary.click()
                audio.play("ui_click")
                return
            if self.mode_dial_hit(pos):
                audio.play("ui_click")
                return
            for i, (x, y) in enumerate(self.colors):
                if pygame.Rect(x, y, 16, 16).collidepoint(pos):
                    self.press_color(i)
                    return
            r = self.buttons
            if r["size_minus"].collidepoint(pos):
                self.dim = max(5, self.dim - 2)
                audio.play("ui_click")
                return
            if r["size_plus"].collidepoint(pos):
                self.dim = min(13, self.dim + 2)
                audio.play("ui_click")
                return
            if r["test_minus"].collidepoint(pos):
                if len(self.io) > 1:
                    self.io.pop()
                    self.out_memo.clear()
                    self.list.load([t.name for t in self.io])
                    self.list.selection = min(self.list.selection, len(self.io) - 1)
                    self.load_current()
                    audio.play("ui_click")
                return
            if r["test_plus"].collidepoint(pos):
                self.commit_test()                 # 条数不设上限，列表自己滚
                self.out_memo.clear()
                self.io.append(custom.TestString(
                    "", "" if self.mode_out == self.OUTPUT else custom.ACCEPT,
                    "Test %d" % (len(self.io) + 1)))
                self.list.load([t.name for t in self.io])
                self.list.selection = len(self.io) - 1
                self.list.scroll_to_selection()
                self.load_current()
                audio.play("ui_click")
                return
            if r["in_tab"].collidepoint(pos):
                self.toggle_to_input()
                audio.play("ui_click")
                return
            if r["out_tab"].collidepoint(pos):
                self.toggle_to_output()
                audio.play("ui_click")
                return
            if r["cancel"].collidepoint(pos):
                self.to_select()
                return
            if r["test"].collidepoint(pos):
                self.test_level()
                return
            if r["save"].collidepoint(pos):
                self.store()
                self.to_select("stamp")          # 存关：盖个章
                return
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.to_select()
        elif e.type == pygame.MOUSEMOTION:
            if not self.list.move(self.app.mouse):
                tape_panel_bar_move(240, 10, 76, 205, self.app.mouse)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self.list.release()
            tape_panel_bar_release(240, 10, 76, 205)
        elif e.type == pygame.MOUSEWHEEL and self.list.rect.collidepoint(self.app.mouse):
            self.list.wheel(e.y)
        elif e.type == pygame.MOUSEWHEEL:
            if self.io_is_out == self.IN or self.mode_out == self.OUTPUT:
                tape_panel_wheel(240, 10, 76, 205, self.binary.on, self.app.mouse, e.y,
                                 len(self.tape))

    def mode_dial_hit(self, pos):
        """Filter/Output 与 Reject/Accept 两个开关（用矩形近似原版 Dial 的 30x25）。"""
        if self.output_dial.hit(pos):
            self.toggle_output_mode()
            return True
        if self.io_is_out == self.OUT and self.mode_out == self.FILTER:
            if self.accept_dial.hit(pos):
                self.accept = not self.accept
                self.commit_test()
                return True
        return False

    # ---- 绘制 ----
    def draw(self, surf):
        from .menu import _Desc
        surf.blit(assets.bg("leveledit.png"), (0, 0))
        self.name_field.draw(surf)
        self.desc_field.draw(surf)

        ui.centered(surf, "LEVEL SIZE:", 53, 129, 8, ui.WHITE)
        digits = str(self.dim)
        r = self.buttons
        mid = (r["size_minus"].right + r["size_plus"].x) / 2.0
        ui.text(surf, digits, mid - ui.text_w(digits, 8) / 2, 141, 8, ui.WHITE)
        surf.blit(assets.ui("minus_up.png"), r["size_minus"].topleft)
        surf.blit(assets.ui("plus_up.png"), r["size_plus"].topleft)
        self.binary.draw(surf)

        ui.centered(surf, "TESTS:", 156, 129, 8, ui.WHITE)
        self.list.draw(surf)
        surf.blit(assets.ui("minus_up.png"), r["test_minus"].topleft)
        surf.blit(assets.ui("plus_up.png"), r["test_plus"].topleft)

        # 背景图右列自带一条旧的队列装饰（左侧阴影 + 右侧亮边），跟现在统一的 1px 细框不搭，先盖平
        ui.rect(surf, ui.BG, (234, 0, 86, 215), 0)

        # 右列那个框常驻（Output+Filter 页里放的是 Reject/Accept 开关），
        # 五个符号按钮就在框左边，编辑哪条纸带都得看得见、点得着
        show_tape = self.io_is_out == self.IN or self.mode_out == self.OUTPUT
        if show_tape:
            from ..tiles import SYMBOL_OF
            draw_tape_panel(surf, 240, 10, [SYMBOL_OF[ch] for ch in self.tape],
                            binary=self.binary.on)
        else:
            ui.field(surf, pygame.Rect(240, 10, 76, 205))
        for i, (x, y) in enumerate(self.colors):
            surf.blit(ui.symbol_disc(disc_index(i), 16), (x, y))
            ui.keycap(surf, pygame.Rect(x, y, 16, 16), i + 1)

        self.output_dial.on = self.mode_out
        self.output_dial.draw(surf)
        if self.io_is_out == self.OUT and self.mode_out == self.FILTER:
            self.accept_dial.on = self.accept
            self.accept_dial.draw(surf)

        tabs = ("in_tab", "out_tab")
        for key, name in zip(tabs, ("input_tab.png", "output_tab.png")):
            img = assets.ui(name)
            if (key == "in_tab") == (self.io_is_out == self.IN):
                img = ui.tint(img, (0xFF, 0xFF, 0xFF))
            else:
                img = ui.tint(img, (0x80, 0x80, 0x80))
            surf.blit(img, self.buttons[key].topleft)

        surf.blit(ui.tint(assets.ui("back.png"), (0xFF, 0x80, 0x80)), (5, 215))
        surf.blit(assets.ui("run.png"), (30, 215))
        surf.blit(ui.tint(assets.ui("floppy.png"), (0x80, 0xFF, 0x80)), (55, 215))

        target = None
        mouse = self.app.mouse
        for key, short, long_ in (
                ("size_minus", "Smaller!", "Shrink the grid by two!"),
                ("size_plus", "Bigger!", "Grow the grid by two!"),
                ("test_minus", "Remove test!", "Delete the last test!"),
                ("test_plus", "Add test!", "Add another test!"),
                ("cancel", "Cancel!", "Return to the level-selection screen without saving!"),
                ("test", "Test!", "Test your new level!"),
                ("save", "Save and exit!", "Save your level, and return to the level-selection screen!"),
                ("in_tab", "Input!",
                 "Switch to viewing/modifying the input test string for this test!"),
                ("out_tab", "Output!",
                 "Switch to viewing/modifying the output value for this test!")):
            if self.buttons[key].collidepoint(mouse):
                target = _Desc(short, long_)
                break
        if target is None and self.binary.hit(mouse):
            target = _Desc("Binary!", "Binary levels only ever use blue and red!")
        if target is None:
            names = (("blue", 1), ("red", 2), ("yellow", 3), ("green", 4))
            for i, (x, y) in enumerate(self.colors):
                if pygame.Rect(x, y, 16, 16).collidepoint(mouse):
                    if i < 4:
                        target = _Desc("Add a %s symbol! (%d!)" % names[i],
                                       "Put a %s symbol on the end of the string! (Key %d!)"
                                       % (names[i][0], i + 1))
                    else:
                        target = _Desc("Delete! (5!)",
                                       "Remove the last symbol from the string! (Key 5!)")
                    break
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, mouse)
