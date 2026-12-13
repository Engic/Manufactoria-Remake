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
        self.headless = headless
        self.scale = float(scale)
        self.default_size = (W * scale, H * scale)
        if headless:
            try:                              # 只为让 convert_alpha 有视频模式，不真的开窗
                pygame.display.set_mode((1, 1))
            except pygame.error:
                pass
            self.screen = pygame.Surface(self.default_size)
        else:
            # 窗口可以拉伸，但长宽比锁死在 320:240：拉宽/拉高会带动另一边，
            # 所以画面永远铺满窗口、不留黑边（见 fit_size）。
            self.screen = pygame.display.set_mode(self.default_size, pygame.RESIZABLE)
            try:                              # 窗口图标用原版那张
                pygame.display.set_icon(assets.bg("Manufactoria-icon.png").surf)
            except (pygame.error, OSError):
                pass
        # 不再有 320x240 的中间小画布：所有绘制按 view 的比例直接落到屏幕像素上，
        # 高清素材才能真正显示出来（见 draw.Canvas）。
        self.raw_size = self.screen.get_size()   # 用户上一次报来的原始窗口尺寸（未夹）
        self.layout()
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
    def fit_size(self, size, current=None):
        """把窗口尺寸夹成 4:3：横向纵向永远联动，画面才能铺满、不留黑边。

        判方向要和"上一次用户报过来的原始尺寸"（raw_size）比，不能和当前窗口比：
        Windows 拖动时会把没在拖的那一边按拖动起点还原，拿窗口尺寸做基准会来回打架。
        """
        if current is None:
            current = self.raw_size or self.screen.get_size()
        w, h = max(1, int(size[0])), max(1, int(size[1]))
        cw, ch = int(current[0]), int(current[1])
        dw, dh = abs(w - cw), abs(h - ch)
        if dw == 0 and dh == 0:                 # 同尺寸的重复事件：别动
            return self.screen.get_size()
        if dw >= dh:                            # 横向主导（含拖角时两边一起动）
            h = int(round(w * H / float(W)))
        else:                                   # 纵向主导
            w = int(round(h * W / float(H)))
        w = max(W // 2, w)                      # 别缩到看不清
        return (w, max(H // 2, int(round(w * H / float(W)))))

    def layout(self, size=None):
        """按窗口尺寸算视口：窗口已被 fit_size 锁成 4:3，所以视口基本就是整窗。

        画布、缩放比、鼠标换算都跟着视口走，不做任何版面重排。
        """
        if size is None:
            size = self.screen.get_size()
        sw, sh = size
        s = min(sw / float(W), sh / float(H))
        vw, vh = max(1, int(round(W * s))), max(1, int(round(H * s)))
        self.view = pygame.Rect((sw - vw) // 2, (sh - vh) // 2, vw, vh)
        if abs(s - self.scale) > 1e-6:
            draw._measure.clear()              # 字宽缓存是按旧缩放算的
        self.scale = s
        self.view_surf = self.screen.subsurface(self.view)
        self.canvas = draw.Canvas(self.view_surf, s)

    def to_logical(self, pos):
        """屏幕坐标 → 320x240 逻辑坐标；落在黑边上就当成画面外的点。"""
        v = self.view
        if not v.collidepoint(pos):
            return (-999, -999)
        return (int((pos[0] - v.x) / self.scale), int((pos[1] - v.y) / self.scale))

    def reset_window(self):
        """恢复默认窗口尺寸（3 倍 = 960x720）。"""
        self.raw_size = self.default_size
        if getattr(self, "headless", False):
            self.screen = pygame.Surface(self.default_size)
            self.layout()
            return
        self.screen = pygame.display.set_mode(self.default_size, pygame.RESIZABLE)
        self.layout()

    def set_state(self, state):
        if type(self.state).__name__ in ("RunState", "MalevolenceState"):
            audio.stop_loop()
        old = getattr(self, "state", None)
        if type(old).__name__ == "BuildState" and getattr(old, "index", None) is not None:
            # 离开盘面前存机器（原版 autosave）：按 Esc 回主菜单也不会丢
            try:                                  # 选出整组转过还没落盘的，先收/退
                old.settle_selection()
            except Exception:                     # noqa: BLE001
                pass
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
                self.layout()
                continue
            if e.type == pygame.VIDEORESIZE and not getattr(self, "headless", False):
                # 长宽比锁死：拉哪边都带动另一边（SDL 没有原生的 aspect lock，
                # 所以自己算完再 set_mode 一次，尺寸没变就不动以免抖动/递归）
                self.raw_size = (e.w, e.h)
                want = self.fit_size(self.raw_size)
                if want != self.screen.get_size():
                    self.screen = pygame.display.set_mode(want, pygame.RESIZABLE)
                self.layout()
                continue
            if getattr(e, "pos", None):
                self.mouse = self.to_logical(e.pos)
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
        self.mouse = self.to_logical(pygame.mouse.get_pos())
        self.advance(min(self.clock.tick(60) / 1000.0, 0.05))

    def draw(self):
        # 文字按屏幕分辨率绘制，所以先把缩放比告诉 draw
        draw.SCALE = self.scale
        self.canvas.k = draw.SCALE
        if not getattr(self, "headless", False):
            self.screen.fill((0, 0, 0))         # 视口以外是黑边
        self.state.draw(self.canvas)
        draw.flush(self.view_surf)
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
