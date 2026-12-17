"""运行界面（按 R 之后的演示台）。"""


import pygame

from .. import assets, audio, keys, ui

from ..levels import FINAL_LEVEL, get as get_level, label

from .base import State
from .render import draw_board_paper, draw_tiles
from .runner import Runner, SliderBar
from .tape import (
    draw_tape_panel, tape_panel_bar_move, tape_panel_bar_press, tape_panel_bar_release,
    tape_panel_wheel)


class RunState(State):
    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.board = app.board.clone()
        self.source_opened = True
        tests = []
        if app.malevo and app.malevo.get("enigma"):
            tests.append(app.malevo["enigma"])
        tests.extend(self.level.tests)
        self.tests = tests
        self.test_no = 0
        # 左下角：返回 (5..25) + 速度条 (28..73) + 暂停键 (73..93)。
        # 13x13 盘面的纸边从 x=95 起，所以这一串到 93 为止，跟棋盘留 2px 不碰着；
        # 暂停键紧贴速度条右端，中间不留空。
        self.slider = SliderBar(28, 215)     # 原版默认 sliderPos=4 → timeScale 1.0
        self.back = ui.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Back to the machine! (ESC!)")
        self.pause_rect = pygame.Rect(73, 215, 20, 20)
        self._speed = 4                      # 暂停前记下的档位，继续时还原
        self.tooltip = ui.Tooltip()
        self._pressed = False
        self.runner = None
        self.times = []
        self.result = None
        self.stopped = False
        self.spawn()

    def spawn(self):
        self.runner = Runner(self.board, self.tests[self.test_no])
        self.runner.sprite = assets.robot_icon(self.level.robot)
        self.runner.bot.accepted = False
        self.times.append(0)

    def enter(self):
        audio.bgm("bgm_run")
        audio.loop("machine_loop")
        audio.play("run_start")
        self._was_running = True
        self._last_cell = None
        self._tick_cd = 0.0

    def _toggle_pause(self):
        """暂停/继续：不动界面，只把 timescale 归零/还原。

        机器停下/再启动的声音（run_stop / run_start）和循环底噪的起停由 update() 按
        实际运行状态统一处理——用空格暂停、把滑块拖到最左、机器跑完，走的是同一套。
        """
        if self.slider.scale > 0:
            self._speed = self.slider.scale
            self.slider.halt()
        else:
            self.slider.set_scale(self._speed)

    def handle(self, e):
        from .build import BuildState
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.app.set_state(BuildState(self.app, self.index))
                audio.play("ui_back")
            elif e.key == pygame.K_SPACE:
                self._toggle_pause()
            elif e.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                # 原版没有这三档，是这里加的便利键；正路是拖滑块或 A/D
                self.slider.set_scale({pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 4}[e.key])
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if tape_panel_bar_press(5, 10, 88, 205, self.level.binary, self.app.mouse):
                return
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(BuildState(self.app, self.index))
                audio.play("ui_back")
            elif self.pause_rect.collidepoint(self.app.mouse):
                self._toggle_pause()
            else:
                self.slider.press(self.app.mouse)
        elif e.type == pygame.MOUSEMOTION:
            if tape_panel_bar_move(5, 10, 88, 205, self.app.mouse):
                return
            self.slider.drag_to(self.app.mouse)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            if tape_panel_bar_release(5, 10, 88, 205):
                return
            self.slider.release()
        elif e.type == pygame.MOUSEWHEEL:
            n = len(self.runner.bot.tape.data) if self.runner is not None else 0
            tape_panel_wheel(5, 10, 88, 205, self.level.binary, self.app.mouse, e.y, n)

    def update(self, dt):
        from .end_state import EndState
        from .menu import _Desc
        from .story import SCENE_LETTER, scene_seen
        from .verdict import FailureState, SuccessState
        kb = pygame.key.get_pressed()
        self.slider.update(dt, left=keys.held("a") or kb[pygame.K_LEFT],
                           right=keys.held("d") or kb[pygame.K_RIGHT])
        # 原版 Tooltip：滑块与暂停按钮都要能悬浮出说明
        if self.slider.rect.collidepoint(self.app.mouse):
            self.tooltip.set(_Desc(self.slider.describe(False), self.slider.describe(True)))
        elif self.pause_rect.collidepoint(self.app.mouse):
            self.tooltip.set(_Desc("Pause!" if self.slider.scale > 0 else "Resume!",
                                   "Pause the machine, or set it going again! (Space!)"))
        elif self.back.rect.collidepoint(self.app.mouse):
            self.tooltip.set(_Desc("Back!", "Back to the machine! (ESC!)"))
        else:
            self.tooltip.set(None)
        self.tooltip.update(dt)

        if self.runner is None or self.stopped:
            return
        # 运行状态 → 声音：停下（暂停 / 滑块拖到 0）放 run_stop 并停循环底噪，再启动放 run_start
        alive = self.slider.scale > 0
        if alive and not self._was_running:
            audio.play("run_start")
            audio.loop("machine_loop")
        elif not alive and self._was_running:
            audio.play("run_stop")
            audio.stop_loop("machine_loop")
        self._was_running = alive
        # 原版 FlxG.timeScale：0 = 暂停，0.25..50 倍速。dt 乘上去，机器与闪烁一起变速
        self.runner.step(dt * self.slider.scale)
        # 纸带走一格：轻滴一声（高速时按时间间隔节流，免得同一帧里连响成一片）
        self._tick_cd = max(0.0, self._tick_cd - dt)
        if alive and self.runner.cell != self._last_cell:
            self._last_cell = self.runner.cell
            if self._tick_cd <= 0.0 and not self.runner.bot.dead:
                audio.play("tape_tick")
                self._tick_cd = 0.18
        if not self.runner.bot.dead and self.runner.age > self.runner.time_limit:
            self.app.set_state(FailureState(self.app, self.index, self.tests[self.test_no],
                                            None, str(self.runner.bot.tape), timeout=True))
            return
        if self.runner.done:
            bot = self.runner.bot
            out = str(bot.tape)
            ok = self.level.verdict(self.tests[self.test_no], bot.accepted, out)
            if not ok:
                self.result = ("fail", self.tests[self.test_no], bot.accepted, out)
                self.app.set_state(FailureState(self.app, self.index, self.tests[self.test_no],
                                                bot.accepted, out))
                return
            self.test_no += 1
            if self.test_no >= len(self.tests):
                res = self.app.malevo or {}
                self.app.save.mark_beaten(self.index, res.get("time"), self.board.parts_used(),
                                          self.board.dump())
                # 原版 RunState：打通最后一关（Engineers!）先放着那封信，看完才回主菜单
                if self.index == FINAL_LEVEL and not scene_seen(self.app, SCENE_LETTER):
                    self.app.set_state(EndState(self.app))
                    return
                self.app.set_state(SuccessState(self.app, self.index))
                return
            audio.play("test_pass")           # 这一条测试过了，接着跑下一条
            self.board.source.opened = True
            self.spawn()
            self._last_cell = None

    def draw(self, surf):
        surf.fill(ui.BG)
        runner = self.runner
        draw_tape_panel(surf, 5, 10, runner.bot.tape.data if runner else [],
                        binary=self.level.binary, w=88)
        draw_board_paper(surf, self.board)
        draw_tiles(surf, self.board, self.app.frame)
        if runner:
            runner.draw(surf, self.app.frame)
        # 原版 RunState 底部：只有速度滑块和暂停按钮，没有别的字
        self.slider.draw(surf)
        surf.blit(assets.ui("pause.png" if self.slider.scale > 0 else "play.png"), (73, 215))
        # 跑的时候棋盘页顶上的关卡名+编号跟着挪过来，同一位置（INT-6.1）
        ui.centered(surf, label(self.index), 200, 2)
        self.back.draw(surf, self.app.mouse)
        self.tooltip.draw(surf, self.app.mouse)


# ------------------------------------------------------------ 自编输入（沙盒）
