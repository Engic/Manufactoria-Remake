"""输入界面：编辑待输入的纸带、Reset、跑一遍。"""


import pygame

from .. import assets, audio, keys, ui

from ..levels import get as get_level
from ..tiles import BLUE, RED, YELLOW, GREEN

from .base import State
from .render import draw_board_paper, draw_tiles
from .runner import Runner, SliderBar
from .tape import (
    draw_tape_panel, tape_panel_bar_move, tape_panel_bar_press, tape_panel_bar_release,
    tape_panel_wheel)


class InputState(State):
    """原版 States/InputState.as：自己往纸带上塞符号，拿机器试。

    进界面时滑块在最左（暂停），右侧四个色按钮（热键 1–4）往纸带尾部 push，
    灰色的那个把最后一个符号删掉；速度照样能拖。机器人跑到终点或撞死就自动停。

    左下第三个按钮是 Reset（不是 Run 界面那个暂停键）：把机器人送回入口重新跑，
    纸带上**没吃完的**符号原样留着，速度也不动。
    """

    SYMBOLS = [(BLUE, "blue_up.png"), (RED, "red_up.png"),
               (YELLOW, "yellow_up.png"), (GREEN, "green_up.png")]   # 第二个字段已不用

    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.board = app.board.clone()
        self.runner = Runner(self.board, "")
        self.runner.sprite = assets.robot_icon(self.level.robot)
        # 和 Run 界面同样的左下一串：返回 + 速度条 + 紧贴的按钮（这里是 Reset）
        self.slider = SliderBar(28, 215, 0)     # 原版 InputState 一开始停在最左
        self.back = ui.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Back to the machine! (ESC!)")
        self.reset_rect = pygame.Rect(73, 215, 20, 20)
        self.tooltip = ui.Tooltip()
        self._pressed = False
        self.buttons = []
        y = 32
        for i, (color, _png) in enumerate(self.SYMBOLS):
            self.buttons.append((pygame.Rect(304, y + i * 30, 16, 16), color,
                                 ui.symbol_disc(color, 16), i + 1))
        y_grey = 32 + len(self.SYMBOLS) * 30
        self.buttons.append((pygame.Rect(304, y_grey, 16, 16), None,
                             ui.symbol_disc(0, 16), 5))
        self._was_running = False
        self._announced = False
        self._last_cell = None
        self._tick_cd = 0.0

    def enter(self):
        audio.bgm("bgm_run")

    def _reset(self):
        """Reset：机器人回入口重跑，纸带上没吃完的符号留着，速度档位不动。"""
        self._restart()

    def _restart(self):
        """机器跑完了还接着按键：带着现在的纸带重新放一个机器人，接着跑。"""
        tape = list(self.runner.bot.tape.data)
        self.runner = Runner(self.board, "")
        self.runner.bot.tape.data = tape
        self.runner.sprite = assets.robot_icon(self.level.robot)
        self._announced = False
        self._last_cell = None

    def handle(self, e):
        from .build import BuildState
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.app.set_state(BuildState(self.app, self.index))
                audio.play("ui_back")
                return
            if e.key == pygame.K_SPACE:
                self._reset()
                audio.play("ui_click")
                return
            if pygame.K_1 <= e.key <= pygame.K_5:
                self._feed(e.key - pygame.K_0)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if tape_panel_bar_press(5, 10, 88, 205, self.level.binary, self.app.mouse):
                return
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(BuildState(self.app, self.index))
                audio.play("ui_back")
                return
            if self.reset_rect.collidepoint(self.app.mouse):
                self._reset()
                audio.play("ui_click")
                return
            for rect, color, _png, hot in self.buttons:
                if rect.collidepoint(self.app.mouse):
                    self._feed(hot)
                    return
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
            tape_panel_wheel(5, 10, 88, 205, self.level.binary, self.app.mouse, e.y,
                             len(self.runner.bot.tape.data))

    def _feed(self, hot):
        """点色按钮：原版 FastColorButton.onClick → queue.push(type, true) / queue.pull。"""
        if self.runner.done:
            self._restart()                  # 跑完了还能接着喂：机器人重新上线
        if hot >= 1 and hot <= len(self.SYMBOLS):
            self.runner.bot.tape.push(self.SYMBOLS[hot - 1][0])
            audio.play("place_part")
        elif self.runner.bot.tape.data:
            self.runner.bot.tape.data.pop()      # 灰色：把尾巴上那个符号去掉
            audio.play("remove_part")

    def update(self, dt):
        from .menu import _Desc
        kb = pygame.key.get_pressed()
        self.slider.update(dt, left=keys.held("a") or kb[pygame.K_LEFT],
                           right=keys.held("d") or kb[pygame.K_RIGHT])
        alive = (not self.runner.done) and self.slider.scale > 0
        if alive:
            if not self._was_running:
                audio.play("run_start")
                audio.loop("machine_loop")
            self._tick_cd = max(0.0, self._tick_cd - dt)
            if self.runner.cell != self._last_cell:
                self._last_cell = self.runner.cell
                if self._tick_cd <= 0.0 and not self.runner.bot.dead:
                    audio.play("tape_tick")
                    self._tick_cd = 0.18
        elif self._was_running:
            audio.play("run_stop")
            audio.stop_loop("machine_loop")
        self._was_running = alive
        if not self.runner.done:
            self.runner.step(dt * self.slider.scale)
        elif not self._announced:
            self._announced = True
            if self.runner.bot.accepted:
                audio.play("test_pass")      # 机器人走到终点
            else:
                audio.play("test_fail")      # 半路撞死

        target = None
        if self.slider.rect.collidepoint(self.app.mouse):
            target = _Desc(self.slider.describe(False), self.slider.describe(True))
        elif self.reset_rect.collidepoint(self.app.mouse):
            target = _Desc("Reset!", "Send the robot back to the entrance, "
                                     "keeping what's left of the string! (Space!)")
        elif self.back.rect.collidepoint(self.app.mouse):
            target = _Desc("Back!", "Back to the machine! (ESC!)")
        else:
            for rect, color, _png, hot in self.buttons:
                if rect.collidepoint(self.app.mouse):
                    if color is None:
                        target = _Desc("Delete!", "Remove the last symbol from the string!")
                    else:
                        names = {BLUE: "Blue", RED: "Red", YELLOW: "Yellow", GREEN: "Green"}
                        target = _Desc(names[color] + "!",
                                       "Add a %s symbol to the string!" % names[color])
                    break
        self.tooltip.set(target)
        self.tooltip.update(dt)

    def draw(self, surf):
        surf.fill(ui.BG)
        draw_tape_panel(surf, 5, 10, self.runner.bot.tape.data,
                        binary=self.level.binary, w=88)
        draw_board_paper(surf, self.board)
        draw_tiles(surf, self.board, self.app.frame)
        self.runner.draw(surf, self.app.frame)
        self.slider.draw(surf)
        surf.blit(assets.ui("rreset_button.png"), (73, 215))
        self.back.draw(surf, self.app.mouse)
        for rect, _color, disc, hot in self.buttons:
            surf.blit(disc, rect.topleft)
            cap = assets.ui("hotkey.png")
            cx = rect.x + (rect.w - cap.get_width()) / 2
            cy = rect.bottom
            surf.blit(cap, (cx, cy))
            n = str(hot)
            ui.text(surf, n, cx + (cap.get_width() - ui.text_w(n, 7)) / 2,
                      cy + (cap.get_height() - ui.line_h(7)) / 2, 7, (0x30, 0x30, 0x30))
        self.tooltip.draw(surf, self.app.mouse)


# ---------------------------------------------------------------- MALEVOLENCE
