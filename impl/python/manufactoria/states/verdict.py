"""MALEVOLENCE 扫描页与成功 / 失败判决页。"""

import random

import pygame

from .. import assets, audio, ui

from ..engine import malevo_scan
from ..levels import get as get_level, is_custom, label
from ..tiles import Destination, Source

from .base import State
from .tape import mini_tape


class MalevolenceState(State):
    """原版：跑机器前先用「恶意引擎」把长度 <= mal_len 的所有串全试一遍找反例。"""

    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.board = app.board.clone()
        self.gen = None
        self.timer = 0.0
        self.result = None
        self.trials_hint = 0
        self.back = ui.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Give up on this test! (ESC!)")

    def enter(self):
        audio.bgm("bgm_malevolence")
        audio.loop("malevolence_loop")

    def handle(self, e):
        from .build import BuildState
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(BuildState(self.app, self.index))
                audio.play("ui_back")
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.set_state(BuildState(self.app, self.index))
            audio.play("ui_back")

    def update(self, dt):
        from .run_state import RunState
        self.timer += dt
        if self.gen is None:
            if self.timer < 0.5:          # 先让 "BROODS" 显示出来
                return
            self.gen = malevo_scan(self.level, self.board)
            return
        try:
            for _ in range(6):
                next(self.gen)
        except StopIteration as stop:
            self.result = stop.value
            self.app.malevo = self.result
            self.app.set_state(RunState(self.app, self.index))

    def draw(self, surf):
        surf.fill(ui.BG)
        # 关卡名 + 编号：跑完一关无论成败都要知道自己在哪一关（INT-6.1）
        ui.centered(surf, label(self.index), 160, 8, 9, (0x40, 0, 0))
        if self.result is None:
            ui.centered(surf, "THE MALEVOLENCE ENGINE BROODS.", 160, 100, 14, (0x40, 0, 0))
        else:
            ui.centered(surf, "THE MALEVOLENCE ENGINE HAS FOUND NO FLAW!", 160, 100, 8,
                          (0x40, 0, 0))
        self.back.draw(surf, self.app.mouse)


# ---------------------------------------------------------------- 成功 / 失败


class SuccessState(State):
    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.res = app.malevo or {}
        self.remember = random.choice(["SEES ALL", "GUARDS YOU FROM ERROR", "IS ALWAYS WATCHING",
                                       "ABHORS FALSEHOOD", "HATES CHEATS & LIARS",
                                       "NEVER SLEEPS", "EXISTS TO SERVE"])
        self.tooltip = ui.Tooltip()

    def enter(self):
        audio.bgm("bgm_success")
        audio.play("success")
        audio.play("stamp")              # 通过的战果盖进存档记录

    def handle(self, e):
        from .entry import entry_state
        from .run_state import RunState
        if e.type == pygame.KEYDOWN or (e.type == pygame.MOUSEBUTTONDOWN):
            pos = self.app.mouse
            if e.type == pygame.MOUSEBUTTONDOWN and pygame.Rect(5, 215, 20, 20).collidepoint(pos):
                self.app.set_state(entry_state(self.app))
                audio.play("ui_back")
            elif e.type == pygame.MOUSEBUTTONDOWN and pygame.Rect(107, 214, 20, 20).collidepoint(pos):
                self.app.malevo = None
                if is_custom(self.index):            # 自定义关没有 MALEVOLENCE 扫描
                    self.app.set_state(RunState(self.app, self.index))
                else:
                    self.app.set_state(MalevolenceState(self.app, self.index))
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                self.app.set_state(entry_state(self.app))
                audio.play("ui_back")

    def draw(self, surf):
        from .menu import _Desc
        surf.blit(assets.bg("success.png"), (0, 0))
        ui.centered(surf, "Success!", 160, 4, 16, ui.DARK_GREEN)
        # 关卡名 + 编号（INT-6.1）：左上角空着，放在这儿不挤正文
        ui.text(surf, label(self.level.index), 8, 6, 9, ui.DARK_GREEN)
        res = self.res
        total = res.get("time") or 0
        trials = res.get("trials") or 1
        slow_raw = res.get("slowest_str") or ""
        # 原版：空串会被标成 (THE EMPTY STRING)
        slow = "'%s'" % slow_raw if slow_raw else "(THE EMPTY STRING)"
        if not is_custom(self.index):
            if res.get("timed_out"):
                body = ("YOUR MACHINE RAN FOR SO LONG THAT THE MALEVOLENCE ENGINE RAN OUT OF "
                        "PATIENCE, GIVING UP ENTIRELY ON THE STRING '%s'. YOU CAN DO BETTER THAN "
                        "THIS. YOUR VERY MOST DISAPPOINTING TEST WAS %s, AT %d TIME UNITS."
                        % (res.get("enigma") or "", slow, res.get("slowest") or 0))
            else:
                avg = "%.2f" % (total / trials)
                body = ("YOUR MACHINE TOOK %d TIME UNITS TO COMPLETE THE MALEVOLENCE ENGINE "
                        "TRIALS, OVER %d TESTS. YOU AVERAGED %s TIME UNITS PER TEST, THE SLOWEST "
                        "BEING %s, AT %d TIME UNITS."
                        % (total, trials, avg, slow, res.get("slowest") or 0))
            ui.text_block(surf, body, 8, 50, 140, 9, (0x10, 0x10, 0x10))
            ui.text_block(surf, "REMEMBER: IT " + self.remember + ".",
                            8, 176, 140, 9, (0x60, 0, 0))
        else:
            # 原版自定义关的成功页：左栏逐条列每个测试的用时，下面总计。
            # 这里没有逐测试计时，就把测试条数和盘面尺寸写清楚。
            lines = ["CUSTOM LEVEL: %s" % label(self.level.index),
                     "TESTS PASSED: %d" % len(self.level.tests),
                     "GRID: %d x %d" % (self.level.dim, self.level.dim),
                     "BINARY: %s" % ("YES" if self.level.binary else "NO")]
            y = 50
            for ln in lines:
                ui.text(surf, ln, 8, y, 9, (0x10, 0x10, 0x10))
                y += 18

        parts = {}
        for tile in self.app.board.cells.values():
            if isinstance(tile, (Source, Destination)):
                continue
            parts[tile.name] = parts.get(tile.name, 0) + 1
        py = 50
        for name, n in sorted(parts.items()):
            ui.text(surf, "%s: %d" % (name, n), 175, py, 9, (0x10, 0x10, 0x10))
            py += 20
        total_parts = sum(parts.values())
        ui.text(surf, "Total Parts: %d" % total_parts, 230, 210, 9, (0x10, 0x10, 0x10))
        if not is_custom(self.index):
            best = self.app.save.parts.get(self.level.name)
            ui.text(surf, "Fewest Parts: %s" % (best if best else total_parts),
                      230, 222, 9, (0x10, 0x10, 0x10))
        # 原版：图标即按钮，说明只在悬浮气泡里
        surf.blit(assets.ui("run.png"), (107, 214))
        surf.blit(assets.ui("back.png"), (5, 215))
        target = None
        if pygame.Rect(107, 214, 20, 20).collidepoint(self.app.mouse):
            target = _Desc("Re-run!", "Run the machine again! Marvel at your prowess!")
        elif pygame.Rect(5, 215, 20, 20).collidepoint(self.app.mouse):
            target = _Desc("Back!", "Choose another level!")
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)


class FailureState(State):
    def __init__(self, app, index, test, accepted, out, timeout=False):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.test = test
        self.accepted = accepted
        self.out = out
        self.timeout = timeout
        # 原版 FailureState 的 validOutput：'*'（该接受）/ 'x'（该拒绝）/ 目标串（输出关）。
        # 官方关整关只有一种；自定义关可以一条一条混着来，所以按测试串取。
        judge = self.level.judge
        if hasattr(judge, "mode_for"):
            self.mode = judge.mode_for(test) or "reject"
        else:
            self.mode = "output" if self.level.is_output else (
                "accept" if self.level.verdict(test, True, "") else "reject")
        self.is_output_test = self.mode == "output"
        self.expect_accept = self.mode == "accept"
        if self.is_output_test:
            self.expected = (judge.expected_for(test) if hasattr(judge, "expected_for")
                             else self.level.expected(test))
        else:
            self.expected = ""
        self.tooltip = ui.Tooltip()

    def enter(self):
        audio.bgm("bgm_failure")
        audio.play("failure")

    def handle(self, e):
        from .build import BuildState
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            if pygame.Rect(5, 215, 20, 20).collidepoint(pos):
                self.app.set_state(BuildState(self.app, self.index))
                audio.play("ui_back")
            elif self.app.save.is_beaten(1) and pygame.Rect(29, 215, 20, 20).collidepoint(pos):
                self.app.malevo = None
                self.app.set_state(MalevolenceState(self.app, self.index))
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.app.set_state(BuildState(self.app, self.index))
                audio.play("ui_back")
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.app.set_state(BuildState(self.app, self.index))   # Enter = Retry
                audio.play("ui_back")

    def right_label(self):
        """右栏那句「本该怎样」。原版 FailureState 里由 validOutput 决定：

        - 'x'（该接受）→ 左 ACCEPTED / 右 REJECT!（说明你接受错了）
        - '*'（该拒绝）→ 左 REJECTED / 右 ACCEPT!
        - 输出关 → 只画两条纸带，没有这句

        等价写法就是「这关对这个串的真实期望」。早先这里写成了动作的反面，
        于是「该拒绝」的串在页面上显示成 ACCEPT!，看起来像游戏要求接受、
        自己明明接受了却判失败。
        """
        if self.timeout:
            return "REJECT!"
        if self.is_output_test:
            return ""
        return "ACCEPT!" if self.expect_accept else "REJECT!"

    @staticmethod
    def label(surf, s, cx, y, size, color, max_w):
        """按栏宽缩字号、按中线居中；三栏共用，保证同一字号同一基线。"""
        size = ui.fit_size(s, size, max_w=max_w, min_size=5)
        ui.text(surf, s, cx - ui.text_w(s, size) / 2.0, y, size, color)

    def draw(self, surf):
        from .menu import _Desc
        surf.blit(assets.bg("failure.png"), (0, 0))
        mini_tape(surf, 17, 13, self.test)
        light = (0xF0, 0xEC, 0xEC)
        # 关卡名 + 编号（INT-6.1）：三张卡片从 y=8 起，只有最上面那条 8px 的深红边空着
        ui.centered(surf, label(self.level.index), 160, 0, 8, light)
        pink = (0xFF, 0xCE, 0xCE)      # 原版 "ACCEPTED" 用的就是这个偏粉的颜色
        mint = (0xCE, 0xFF, 0xCE)      # 原版 "REJECT!" 用的淡绿
        cap = (0xE4, 0xE4, 0xE4)
        # 三栏共用一套中线/宽度/基线，别各画各的
        col_l, col_m, col_r = 54, 159, 264
        col_w = (95, 107, 97)
        head_y, head_size = 92, 15
        cap_y, cap_size = 193, 11
        # 中栏：机器人交出的结果   右栏：本该如此
        if self.timeout:
            self.label(surf, "TIMEOUT", col_m, head_y, head_size, pink, col_w[1])
            self.label(surf, self.right_label(), col_r, head_y, head_size, mint, col_w[2])
            why = "Looped forever on '%s'." % self.test
            for i, ln in enumerate(ui.wrap(why, col_w[1], 8)):
                self.label(surf, ln, col_m, 118 + i * 9, 8, light, col_w[1])
        elif self.is_output_test:
            # 原版 FailureState：输出关左栏是「你交出来的纸带」，右栏是「本该交出的」；
            # 被拒时左栏改写成 REJECTED 文字，没有额外标签
            if self.accepted:
                mini_tape(surf, 122, 13, self.out)
            else:
                self.label(surf, "REJECTED", col_m, head_y, head_size, pink, col_w[1])
            mini_tape(surf, 227, 13, self.expected)
        else:
            # 接受/拒绝关：左栏是「你做了什么」，右栏是「本该怎么做」
            self.label(surf, "ACCEPTED" if self.accepted else "REJECTED",
                       col_m, head_y, head_size, pink, col_w[1])
            self.label(surf, self.right_label(), col_r, head_y, head_size, mint, col_w[2])
        # 三栏标题：同一字号、同一基线（位图里已经不烘字了）
        self.label(surf, "INPUT ROBOT", col_l, cap_y, cap_size, cap, col_w[0])
        self.label(surf, "OUTPUT ROBOT", col_m, cap_y, cap_size, cap, col_w[1])
        self.label(surf, "VALID OUTPUT", col_r, cap_y, cap_size, cap, col_w[2])
        # 原版这儿是 Retry(107,219) + Re-run(191,219)。Retry 干的事和「返回上层」一样，
        # 所以只留左下角的返回键（回棋盘），Re-run 并排放在它右边、同样是左下角。
        surf.blit(assets.ui("back.png"), (5, 215))
        target = None
        if pygame.Rect(5, 215, 20, 20).collidepoint(self.app.mouse):
            target = _Desc("Back!", "Back to the machine! (ESC!)")
        if self.app.save.is_beaten(1):
            surf.blit(assets.ui("run.png"), (29, 215))
            if pygame.Rect(29, 215, 20, 20).collidepoint(self.app.mouse):
                target = _Desc("Re-run!", "Run the machine again! See what went wrong!")
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)


# ---------------------------------------------------------------- 存档 / 分享码

# 解析在 `share.py`（存档层也要用，不能反向依赖 states）

# 存档码输入框只收这些字符（机器码的 ident/坐标/朝向、分享串的 ?&=、自定义关的 ;|*_）
