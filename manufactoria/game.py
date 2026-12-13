"""应用外壳：320x240 内部画布 + 整数倍放大，状态切换，鼠标坐标换算。"""

import ctypes
import os
import sys

import pygame

from . import assets, audio, clipboard, cursors, custom, draw, share
from .levels import LEVELS, get as get_level
from .save import Save
from .states import BuildState, IntroState, MenuState, W, H
from .tiles import Board

SCALE = 3
PORT_VERSION = "1.6.0"        # 这个 Python 移植版自己的版本号（跟原版 1.30l 无关）

# Windows 的 WM_SIZING：拖动窗口边框时系统先问"这个尺寸行不行"，可以在这里改。
# 只有它能真正做到"拉横向纵向跟着动"——在事件循环里事后 set_mode 会被系统的
# 拖动回环按旧值还原，所以那两个方向永远有一个不跟。
WM_SIZING = 0x0214
WMSZ = {"left": 1, "right": 2, "top": 3, "topleft": 4, "topright": 5,
        "bottom": 6, "bottomleft": 7, "bottomright": 8}

# Win+V 里挑一条时的「合成 Ctrl+V」。系统顺手把剪贴板临时换成那条，再发一对
# WM_KEYDOWN/WM_KEYUP，但 lParam 只剩 1（扫描码位全是 0）。SDL 靠扫描码认键，
# 认不出来就直接丢掉——所以这种键在 pygame 里根本收不到（SDL 2.30.3 才修，
# 见 libsdl-org/SDL#9613；pygame 2.6.1 带的是 SDL 2.28）。只能自己在窗口过程里接。
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
VK_CONTROL = 0x11
VK_V = 0x56


WM_CHAR = 0x0102


def is_winv_paste_key(msg, wparam, lparam):
    """这条窗口消息是不是 Win+V 合成的那个 V 键（按下或抬起）。

    按下的 lParam 是 1；抬起的是 0xC0000001。两种都得认，不然 SDL 会拿这半个键
    自己去翻译出个 'v' 字符钉在框里。
    """
    if msg not in (WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP):
        return False
    if int(lparam) not in (1, 0xC0000001):     # 正常按键的 lParam 带扫描码
        return False
    return int(wparam) == VK_V


class WinVPasteTap:
    """窗口过程里认 Win+V 的那个小状态机。

    认出合成键：当场读剪贴板（系统随后就换回去了，晚一步就是旧内容），记进
    `pending` 等事件循环落地；同时把这一对键连同它翻译出来的那个 WM_CHAR 一起
    吞掉——SDL 认不出键码会丢掉 KEYDOWN，却照样把键翻译成 'v' 字符送进输入框。
    吞字符只吞紧跟的一枚，来下一个真按键就作废，免得误吞用户后来敲的字。
    """

    def __init__(self, read_clipboard):
        self.read_clipboard = read_clipboard
        self.pending = None
        self.eat_char = False

    def feed(self, msg, wparam, lparam):
        """喂一条窗口消息；返回 True 表示这条不用再给 SDL/DefWindowProc。"""
        if is_winv_paste_key(msg, wparam, lparam):
            if msg in (WM_KEYDOWN, WM_SYSKEYDOWN):
                try:
                    got = self.read_clipboard()
                except Exception:               # noqa: BLE001
                    got = ""
                if got:
                    self.pending = got
                    self.eat_char = True
            return True
        if msg == WM_CHAR and self.eat_char:
            self.eat_char = False               # 只吞这一枚
            return True
        if msg in (WM_KEYDOWN, WM_SYSKEYDOWN, WM_SYSKEYUP):
            self.eat_char = False               # 来了别的按键，作废
        return False

    def take(self):
        got, self.pending = self.pending, None
        return got


def fit_aspect_rect(edge, box, nonclient=(0, 0)):
    """把候选窗口矩形（left, top, right, bottom）改成客户区 4:3。

    edge 用 WMSZ 的数值；nonclient 是窗口比客户区多出来的宽/高（边框+标题栏）。
    返回改好的矩形；按拖哪条边决定固定哪条边，所以拖起来手感是连续的。
    """
    left, top, right, bottom = box
    bw, bh = nonclient
    cw = max(8, (right - left) - bw)
    ch = max(8, (bottom - top) - bh)

    def ch_of(w):
        return max(8, int(round(w * H / float(W))))

    def cw_of(h):
        return max(8, int(round(h * W / float(H))))

    if edge in (WMSZ["left"], WMSZ["right"]):
        ch = ch_of(cw)
    elif edge in (WMSZ["top"], WMSZ["bottom"]):
        cw = cw_of(ch)
    else:                                   # 四个角：以宽度为准
        ch = ch_of(cw)

    if edge in (WMSZ["left"], WMSZ["topleft"], WMSZ["bottomleft"]):
        left = right - (cw + bw)            # 左边界在动，右边界不动
    else:
        right = left + cw + bw
    if edge in (WMSZ["top"], WMSZ["topleft"], WMSZ["topright"]):
        top = bottom - (ch + bh)            # 上边界在动，下边界不动
    else:
        bottom = top + ch + bh
    return (left, top, right, bottom)


_CWP = None


def _call_prev(prev, h, msg, wparam, lparam):
    """把消息转给原来的窗口过程（SDL 自己的那个）。"""
    global _CWP
    if _CWP is None:
        f = ctypes.windll.user32.CallWindowProcW
        f.restype = ctypes.c_long
        f.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
                      ctypes.c_void_p, ctypes.c_void_p]
        _CWP = f
    return _CWP(prev, h, msg, wparam, lparam)


def install_aspect_hook(game):
    """在窗口过程里拦 WM_SIZING，把拖出来的尺寸当场夹成 4:3。失败就返回 False。"""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        hwnd = pygame.display.get_wm_info()["window"]
        GetWindowRect = user32.GetWindowRect
        GetClientRect = user32.GetClientRect
        wr, cr = ctypes.create_string_buffer(16), ctypes.create_string_buffer(16)
        GetWindowRect(hwnd, wr)
        GetClientRect(hwnd, cr)
        box = ctypes.cast(wr, ctypes.POINTER(ctypes.c_long * 4)).contents
        cli = ctypes.cast(cr, ctypes.POINTER(ctypes.c_long * 4)).contents
        bw = (box[2] - box[0]) - cli[2]
        bh = (box[3] - box[1]) - cli[3]

        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_uint,
                                     ctypes.c_void_p, ctypes.c_void_p)

        tap = getattr(game, "wm_tap", None)
        if tap is None:
            tap = WinVPasteTap(clipboard.get_text)
            game.wm_tap = tap

        def proc(h, msg, wparam, lparam):
            if msg == WM_SIZING:
                try:
                    rect = ctypes.cast(lparam, ctypes.POINTER(ctypes.c_long * 4)).contents
                    fixed = fit_aspect_rect(int(wparam), tuple(rect), (bw, bh))
                    for i in range(4):
                        rect[i] = fixed[i]
                    return 1                   # TRUE：就用这个矩形
                except Exception:               # noqa: BLE001  钩子里绝不能抛出去
                    pass
            if tap is not None and tap.feed(msg, wparam, lparam):
                got = tap.take()               # 读到的先放兜里，交给事件循环落地
                if got:
                    game.wm_paste = got
                return 0
            return _call_prev(prev_addr, h, msg, wparam, lparam)

        new = WNDPROC(proc)
        SetWindowLongPtr = user32.SetWindowLongPtrW
        SetWindowLongPtr.restype = ctypes.c_void_p
        SetWindowLongPtr.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        prev_addr = SetWindowLongPtr(hwnd, -4, ctypes.cast(new, ctypes.c_void_p))
        if not prev_addr:
            return False
        game._wndproc = new                   # 保住引用，别被 GC 掉
        game._old_wndproc = prev_addr
        game._hook_hwnd = hwnd
        return True
    except Exception:                          # noqa: BLE001  某些锁定的桌面会失败
        return False


class Game:
    def __init__(self, scale=SCALE, level=None, code=None, headless=False):
        pygame.init()
        # 按住一个键要像正常输入框那样自动重复：系统默认的 500ms 起、~31 次/秒
        pygame.key.set_repeat(400, 40)
        pygame.display.set_caption("Manufactoria 1.30l — Python port v%s" % PORT_VERSION)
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
            cursors.hide_system()             # 系统箭头换成自己画的光标
        # 不再有 320x240 的中间小画布：所有绘制按 view 的比例直接落到屏幕像素上，
        # 高清素材才能真正显示出来（见 draw.Canvas）。
        self.raw_size = self.screen.get_size()   # 用户上一次报来的原始窗口尺寸（未夹）
        self.aspect_hook = False
        if not headless:
            self.aspect_hook = install_aspect_hook(self)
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

    def ensure_aspect_hook(self):
        """set_mode 可能把窗口重建掉，钩子跟着丢；句柄变了就重新挂一次。"""
        if getattr(self, "headless", False) or sys.platform != "win32":
            return
        try:
            hwnd = pygame.display.get_wm_info()["window"]
        except (pygame.error, KeyError):
            return
        if getattr(self, "_hook_hwnd", None) == hwnd and self.aspect_hook:
            return
        self.aspect_hook = False
        self.aspect_hook = install_aspect_hook(self)

    def reset_window(self):
        """恢复默认窗口尺寸（3 倍 = 960x720）。"""
        self.raw_size = self.default_size
        if getattr(self, "headless", False):
            self.screen = pygame.Surface(self.default_size)
            self.layout()
            return
        self.screen = pygame.display.set_mode(self.default_size, pygame.RESIZABLE)
        self.layout()
        self.ensure_aspect_hook()

    def set_state(self, state):
        if type(self.state).__name__ in ("RunState", "MalevolenceState"):
            audio.stop_loop()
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
            if e.type == pygame.VIDEORESIZE and not getattr(self, "headless", False):
                # Windows 上由 WM_SIZING 钩子当场把尺寸夹成 4:3，这里只管重排；
                # 别的平台（或钩子没装上）退回到"事后 set_mode 纠正"的老办法。
                self.raw_size = (e.w, e.h)
                if getattr(self, "aspect_hook", False):
                    # 尺寸已被钩子夹好，这里只把 SDL 重建过的显示面拿回来（不 set_mode，
                    # 否则会和系统的拖动回环打架）
                    surf = pygame.display.get_surface()
                    if surf is not None:
                        self.screen = surf
                else:
                    want = self.fit_size(self.raw_size)
                    if want != self.screen.get_size():
                        self.screen = pygame.display.set_mode(want, pygame.RESIZABLE)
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
        draw.SCALE = self.scale
        self.canvas.k = draw.SCALE
        if not getattr(self, "headless", False):
            self.screen.fill((0, 0, 0))         # 视口以外是黑边
        self.state.draw(self.canvas)
        # 鼠标形象自己画（原版那五个光标）；窗口里系统箭头要藏掉，否则两个叠在一起
        if not getattr(self, "headless", False):
            cursors.draw(self.canvas, self.state.cursor_name(), self.mouse)
        draw.flush(self.view_surf)
        if pygame.display.get_surface() is not None and not getattr(self, "headless", False):
            pygame.display.flip()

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
        old = draw.SCALE
        draw.SCALE = self.scale
        out = pygame.Surface((W * self.scale, H * self.scale)).convert()
        cv = draw.Canvas(out, self.scale)
        self.state.draw(cv)
        draw.flush(out)
        draw.SCALE = old
        pygame.image.save(out, path)
        return path
