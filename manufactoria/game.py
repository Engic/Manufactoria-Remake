"""应用外壳：320x240 内部画布 + 整数倍放大，状态切换，鼠标坐标换算。"""

import os

import pygame

from . import assets, audio, clipboard, custom, draw
from .levels import LEVELS, get as get_level
from .save import Save
from .states import BuildState, IntroState, MenuState, W, H
from .tiles import Board

SCALE = 3


class Game:
    def __init__(self, scale=SCALE, level=None, code=None, headless=False):
        pygame.init()
        pygame.display.set_caption("Manufactoria 1.30l — Python port")
        # 关掉 SDL 的文本输入：默认开着时，中文输入法会把字母键吞进 IME，
        # KEYDOWN 根本不进游戏（WASD 像坏了一样，还随 CapsLock 时灵时不灵）。
        # 只有 SaveLoadState 那个输入框才需要它。
        try:
            pygame.key.stop_text_input()
        except AttributeError:
            pass
        self.scale = scale
        if headless:
            self.screen = pygame.Surface((W * scale, H * scale))
        else:
            self.screen = pygame.display.set_mode((W * scale, H * scale))
            try:                              # 窗口图标用原版那张
                pygame.display.set_icon(assets.bg("Manufactoria-icon.png").surf)
            except (pygame.error, OSError):
                pass
        # 不再有 320x240 的中间小画布：所有绘制按 3 倍直接落到屏幕像素上，
        # 高清素材才能真正显示出来（见 draw.Canvas）。
        self.canvas = draw.Canvas(self.screen, scale)
        self.clock = pygame.time.Clock()
        audio.init()
        self.save = Save(assets.save_path())
        self.save.update_unlocks()
        custom.refresh(self.save)              # 把存档里的 32 段自定义关解出来
        self.level_entry = "menu"              # 原版 Manufactoria.levelEntry
        self.editor_slot = 0
        self.board = None
        self.malevo = None
        self.toast = None
        self.toast_timer = 0.0
        self.dt = 0.0
        self.frame = 0
        self.time = 0.0
        self.mouse = (0, 0)
        self.running = True
        self.state = MenuState(self)
        self.state.enter()
        if level is not None and get_level(level) is not None:
            self.open_level(level, code)
        elif not self.save.unlocked[1] and not self.save.scene_seen(0):
            # 原版 Manufactoria 启动：还没打过第 2 关就先放序章幻灯片，看完直接进第 1 关
            self.set_state(IntroState(self, 0, index=0))

    # ---- 状态 ----
    def set_state(self, state):
        if type(self.state).__name__ in ("RunState", "MalevolenceState"):
            audio.stop_loop()
        old = getattr(self, "state", None)
        if type(old).__name__ == "BuildState" and getattr(old, "index", None) is not None:
            # 离开盘面前存机器（原版 autosave）：按 Esc 回主菜单也不会丢
            try:
                self.save.save_solution(old.index, old.board.dump())
            except Exception:                     # noqa: BLE001
                pass
        self.state = state
        # 只有分享码输入框需要 SDL 文本输入（要收 unicode / IME 上屏）
        try:
            if type(state).__name__ == "SaveLoadState":
                pygame.key.start_text_input()
            else:
                pygame.key.stop_text_input()
        except AttributeError:
            pass
        state.enter()

    def open_level(self, index, code=None):
        lv = get_level(index)
        if lv is None:
            return
        self.board = Board(lv.dim)
        saved = code if code is not None else self.save.solution(index)
        if saved:
            self.board.load(saved)
        self.malevo = None
        self.set_state(BuildState(self, index))

    def save_board(self):
        st = self.state
        idx = getattr(st, "index", None)
        if idx is not None and self.board is not None:
            self.save.save_solution(idx, self.board.dump())

    def say(self, text, seconds=2.0):
        self.toast = text
        self.toast_timer = seconds

    # ---- 剪贴板（用于导入/导出原版存档码）----
    def clipboard_set(self, text):
        return clipboard.set_text(text)

    def clipboard_get(self):
        return clipboard.get_text()

    # ---- 主循环 ----
    def handle_events(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                self.running = False
                continue
            if e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                pygame.display.toggle_fullscreen()
                continue
            if getattr(e, "pos", None):
                self.mouse = tuple(int(v / self.scale) for v in e.pos)
            self.state.handle(e)

    def advance(self, dt):
        """按固定 dt 走一帧（主循环和无头测试共用同一套计时/提示逻辑）。"""
        self.dt = dt
        self.time += dt
        self.frame = int(self.time * 10)
        if self.toast_timer > 0:
            self.toast_timer -= dt
            if self.toast_timer <= 0:
                self.toast = None
        self.state.update(dt)

    def update(self):
        self.mouse = tuple(int(v / self.scale) for v in pygame.mouse.get_pos())
        self.advance(min(self.clock.tick(60) / 1000.0, 0.05))

    def draw(self):
        # 文字按屏幕分辨率绘制，所以先把缩放比告诉 draw
        draw.SCALE = self.screen.get_width() / float(W)
        self.canvas.k = draw.SCALE
        self.state.draw(self.canvas)
        draw.flush(self.screen)
        if pygame.display.get_surface() is not None and not getattr(self, "headless", False):
            pygame.display.flip()

    def run(self):
        while self.running:
            self.handle_events()
            self.update()
            self.draw()
        pygame.quit()

    def shot(self, path):
        """无头渲染一帧存图，供测试/对比用。"""
        old = draw.SCALE
        draw.SCALE = self.scale
        out = pygame.Surface((W * self.scale, H * self.scale)).convert()
        cv = draw.Canvas(out, self.scale)
        self.state.draw(cv)
        draw.flush(out)
        draw.SCALE = old
        pygame.image.save(out, path)
        return path
