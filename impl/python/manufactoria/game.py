"""应用外壳：把窗口层、存档、状态机串起来，跑主循环。

分三层看这个包：
- `platform/`  —— 窗口怎么开、怎么缩放、Windows 的那些钩子（移植时换掉这一包）
- `game.py`    —— 本文件：装配、状态切换、事件分发、主循环
- `states/`    —— 各个界面本身，只管画和响应

窗口/视口相关的东西由 `self.win`（`platform.Window`）持有；Game 上留了一层
同名只读属性（`canvas / view / view_surf / scale / screen / raw_size`），
所以界面和 tools/ 里的用法一句都不用改。
"""

import sys

import pygame

from . import assets, audio, clipboard, cursors, custom, share, ui
from .ui import canvas

from .levels import get as get_level
from .platform import (Window, WM_CHAR, WM_KEYDOWN, WM_KEYUP, WM_SIZING,  # noqa: F401
                       WM_SYSKEYDOWN, WM_SYSKEYUP, WMSZ, VK_CONTROL, VK_V,
                       WinVPasteTap, fit_aspect_rect, install_aspect_hook,
                       is_winv_paste_key)
from .save import Save
from .states import BuildState, IntroState, MenuState, W, H
from .tiles import Board

SCALE = 3
PORT_VERSION = "2.0.13"        # 这个 Python 移植版自己的版本号（跟原版 1.30l 无关）

__all__ = ["Game", "SCALE", "PORT_VERSION", "fit_aspect_rect", "install_aspect_hook",
           "is_winv_paste_key", "WinVPasteTap", "WM_SIZING", "WMSZ", "WM_KEYDOWN",
           "WM_KEYUP", "WM_SYSKEYDOWN", "WM_SYSKEYUP", "WM_CHAR", "VK_CONTROL", "VK_V"]


class Game:
    def __init__(self, scale=SCALE, level=None, code=None, headless=False):
        pygame.init()
        # 按住一个键要像正常输入框那样自动重复：系统默认的 500ms 起、~31 次/秒
        pygame.key.set_repeat(400, 40)
        # 关掉 SDL 的文本输入：默认开着时，中文输入法会把字母键吞进 IME，
        # KEYDOWN 根本不进游戏（WASD 像坏了一样，还随 CapsLock 时灵时不灵）。
        # 只有 SaveLoadState 那个输入框才需要它。
        try:
            pygame.key.stop_text_input()
        except AttributeError:
            pass

        self.win = Window(logical=(W, H), scale=scale, headless=headless,
                          title="Manufactoria Python port v%s (original v1.30l)" % PORT_VERSION)
        if not headless:
            try:                              # 窗口图标用原版那张
                self.win.set_icon(assets.bg("Manufactoria-icon.png").surf)
            except (pygame.error, OSError):
                pass
            cursors.hide_system()             # 系统箭头换成自己画的光标

        self.aspect_hook = False
        if not headless:
            self.aspect_hook = install_aspect_hook(self, (W, H))
        self.layout()

        self.clock = pygame.time.Clock()
        self.save = Save(assets.save_path())
        audio.init()
        audio.set_bgm_enabled(self.save.bgm_enabled)
        audio.set_sfx_enabled(self.save.sfx_enabled)
        audio.set_bgm_volume(self.save.bgm_volume / 100.0)
        self.save.update_unlocks()
        custom.refresh(self.save)              # 把存档里的 32 段自定义关解出来
        self.level_entry = "menu"              # 原版 Manufactoria.levelEntry
        self.editor_slot = 0
        self.board = None
        self.malevo = None
        # 每一关的 undo/redo 栈：{关卡号: (undo_stack, redo_stack)}。
        # 进关时清一次（open_level），从运行/自编输入等下级界面回到盘面时接着用。
        self.undo_keep = {}
        self.toast = None
        self.toast_timer = 0.0
        self.dt = 0.0
        self.frame = 0
        self.time = 0.0
        self.mouse = (0, 0)
        self.running = True
        self.wm_paste = None              # 窗口过程里接到的 Win+V 内容，等事件循环落地
        self.wm_tap = WinVPasteTap(clipboard.get_text)   # 窗口过程用的那个状态机
        self.state = MenuState(self)
        self.state.enter()
        if level is not None and get_level(level) is not None:
            self.open_level(level, code)
        elif not self.save.unlocked[1] and not self.save.scene_seen(0):
            # 原版 Manufactoria 启动：还没打过第 2 关就先放序章幻灯片，看完直接进第 1 关
            self.set_state(IntroState(self, 0, index=0))

    # ---- 窗口（转给 platform.Window，界面上照旧用 game.canvas / game.scale…）----
    @property
    def screen(self):
        return self.win.screen

    @screen.setter
    def screen(self, surf):
        # 测试里会把显示面换成离屏 Surface（playtest 就这么干）。
        # 注意别顺手改 raw_size：它是"用户上一次报来的原始尺寸"，由 VIDEORESIZE 维护。
        self.win.screen = surf

    @property
    def view(self):
        return self.win.view

    @view.setter
    def view(self, rect):
        self.win.view = rect

    @property
    def view_surf(self):
        return self.win.view_surf

    @view_surf.setter
    def view_surf(self, surf):
        self.win.view_surf = surf

    @property
    def scale(self):
        return self.win.scale

    @property
    def raw_size(self):
        return self.win.raw_size

    @raw_size.setter
    def raw_size(self, size):
        self.win.raw_size = size

    @property
    def default_size(self):
        return self.win.default_size

    @property
    def headless(self):
        return self.win.headless

    @headless.setter
    def headless(self, value):
        self.win.headless = value

    def fit_size(self, size, current=None):
        return self.win.fit_size(size, current)

    def to_logical(self, pos):
        return self.win.to_logical(pos)

    def layout(self, size=None):
        """按窗口尺寸重算画布：字宽缓存跟着缩放比走，所以换比例时要清掉。"""
        old = getattr(self, "canvas", None)
        surf, s = self.win.layout(size)
        if old is None or abs(old.k - s) > 1e-6:
            canvas._measure.clear()              # 字宽缓存是按旧缩放算的
        self.canvas = ui.Canvas(surf, s)

    def ensure_aspect_hook(self):
        """set_mode 可能把窗口重建掉，钩子跟着丢；句柄变了就重新挂一次。"""
        if self.headless or sys.platform != "win32":
            self.aspect_hook = False
            return
        try:
            hwnd = pygame.display.get_wm_info()["window"]
        except (pygame.error, KeyError):
            return
        if getattr(self, "_hook_hwnd", None) == hwnd and self.aspect_hook:
            return
        self.aspect_hook = False
        self.aspect_hook = install_aspect_hook(self, (W, H))

    def reset_window(self):
        """恢复默认窗口尺寸（3 倍 = 960x720）。"""
        self.win.reset()
        self.layout()
        self.ensure_aspect_hook()

    # ---- 状态 ----
    def set_state(self, state):
        # 场景切换：上一场景的音效、循环底噪与 BGM 当场全部掐断；
        # 新场景在 enter() 里重新点 BGM / 循环 / 开场音（ui_click 之类也在切换之后放）。
        audio.stop_all()
        old = getattr(self, "state", None)
        upto = type(state).__name__ in ("MenuState", "LevelSelectState")
        if type(old).__name__ == "BuildState" and getattr(old, "index", None) is not None:
            # 离开盘面前存机器（原版 autosave）：按 Esc 回主菜单也不会丢。
            # 存的是「尚未通过」的最新一条；真正比对老串、去重、提升，留到回主菜单时做。
            try:                                  # 选出整组转过还没落盘的，先收/退
                old.settle_selection()
            except Exception:                     # noqa: BLE001
                pass
            try:
                self.save.save_solution(old.index, old.board.dump())
                if upto:
                    self.save.settle(old.index)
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
        self.undo_keep.pop(index, None)     # 从菜单进关 = undo 的新起点
        self.board = Board(lv.dim)
        saved = code if code is not None else self.save.solution(index)
        if saved:
            self.board.load(share.code_of(saved))
        self.malevo = None
        self.set_state(BuildState(self, index))

    def save_board(self):
        st = self.state
        idx = getattr(st, "index", None)
        if idx is not None and self.board is not None:
            self.save.save_solution(idx, self.board.dump())

    def set_audio(self, kind, on):
        """主菜单左下角两个声音开关（kind = "bgm" / "sfx"）：立即生效并写进存档。"""
        on = bool(on)
        if kind == "bgm":
            self.save.set_setting("bgm", on)
            audio.set_bgm_enabled(on)
        else:
            self.save.set_setting("sfx", on)
            audio.set_sfx_enabled(on)

    def set_bgm_volume(self, level):
        """主菜单 BGM 音量阶梯（0..100，每档 10）：立即生效并写进存档。"""
        level = max(0, min(100, int(level)))
        self.save.set_setting("bgm_volume", level)
        audio.set_bgm_volume(level / 100.0)

    def say(self, text, seconds=2.0):
        self.toast = text
        self.toast_timer = seconds

    # ---- 剪贴板（用于导入/导出原版存档码）----
    def clipboard_set(self, text):
        return clipboard.set_text(text)

    def clipboard_get(self):
        return clipboard.get_text()

    def paste_to_focus(self, text):
        """把一截文字塞进当前界面里正在编辑的框（没有就丢掉）。"""
        box = getattr(self.state, "box", None)
        if box is not None and getattr(box, "focused", False):
            box.insert(text, "paste")
            return True
        return False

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
            if e.type == pygame.VIDEORESIZE and not self.headless:
                # Windows 上由 WM_SIZING 钩子当场把尺寸夹成 4:3，这里只管重排；
                # 别的平台（或钩子没装上）退回到"事后 set_mode 纠正"的老办法。
                self.win.raw_size = (e.w, e.h)
                if self.aspect_hook:
                    # 尺寸已被钩子夹好，这里只把 SDL 重建过的显示面拿回来（不 set_mode，
                    # 否则会和系统的拖动回环打架）
                    self.win.adopt_display()
                else:
                    want = self.fit_size(self.win.raw_size)
                    if want != self.screen.get_size():
                        self.win.resize(want)
                self.layout()
                continue
            if getattr(e, "pos", None):
                self.mouse = self.to_logical(e.pos)
            self.state.handle(e)
        if self.wm_paste:                       # Win+V 挑的那条：送到正在编辑的框里
            got, self.wm_paste = self.wm_paste, None
            self.paste_to_focus(got)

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
        canvas.SCALE = self.scale
        self.canvas.k = canvas.SCALE
        self.win.clear((0, 0, 0))               # 视口以外是黑边
        self.state.draw(self.canvas)
        # 文字是"先记账、整屏放大之后再画"（见 ui/canvas.py 的 _pending），所以必须先冲
        # 到屏幕上，再贴光标——否则界面上的字会压住卡通光标，看着像被啃掉一块。
        ui.flush(self.view_surf)
        # 鼠标形象自己画（原版那五个光标）；窗口里系统箭头要藏掉，否则两个叠在一起。
        # 它永远是最后落笔的一层：任何延后绘制的东西都得排在它前面。
        if not self.headless:
            cursors.draw(self.canvas, self.state.cursor_name(), self.mouse)
        self.win.flip()

    def run(self):
        try:
            while self.running:
                self.handle_events()
                self.update()
                self.draw()
        finally:
            self.settle_exit()                  # 关程序也要把最新那条跟老串对一次
            pygame.quit()

    def settle_exit(self):
        """退出程序时收尾：正在盘面上就先把机器存成「尚未通过」，再跟历史比一次。"""
        st = getattr(self, "state", None)
        idx = getattr(st, "index", None)
        if type(st).__name__ != "BuildState" or idx is None:
            return
        try:
            self.save.save_solution(idx, self.board.dump())
            self.save.settle(idx)
        except Exception:                       # noqa: BLE001
            pass

    def shot(self, path):
        """无头渲染一帧存图，供测试/对比用。"""
        old = canvas.SCALE
        canvas.SCALE = self.scale
        out = pygame.Surface((W * self.scale, H * self.scale)).convert()
        cv = ui.Canvas(out, self.scale)
        self.state.draw(cv)
        ui.flush(out)
        canvas.SCALE = old
        pygame.image.save(out, path)
        return path
