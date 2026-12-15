"""Windows 专属：拖动窗口时保 4:3（WM_SIZING 钩子）、Win+V 合成键识别。

这两件事都靠 Win32 窗口过程，别的平台整条链路都不生效（`install_aspect_hook`
直接返回 False，Win+V 也不存在）。所以平台相关的东西全集中在这一个文件里，
移植到手机时整包换掉即可，不必动游戏逻辑。

为什么要自己接窗口过程：
- 拖动窗口边框时，系统先问"这个尺寸行不行"（WM_SIZING），只有在这里改尺寸才
  真能"拉横向纵向跟着动"；在事件循环里事后 set_mode 会被系统的拖动回环按旧值
  还原，所以那两个方向永远有一个不跟。
- Win+V 里挑一条时，系统临时把剪贴板换成那条，再发一对 WM_KEYDOWN/WM_KEYUP，
  但 lParam 只剩 1（扫描码位全是 0）。SDL 靠扫描码认键，认不出来就丢掉——所以
  这种键在 pygame 里根本收不到（SDL 2.30.3 才修，见 libsdl-org/SDL#9613；
  pygame 2.6.1 带的是 SDL 2.28）。只能自己在窗口过程里接。
"""

import ctypes
import sys

import pygame

WM_SIZING = 0x0214
WMSZ = {"left": 1, "right": 2, "top": 3, "topleft": 4, "topright": 5,
        "bottom": 6, "bottomleft": 7, "bottomright": 8}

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


def fit_aspect_rect(edge, box, nonclient=(0, 0), logical=(320, 240)):
    """把候选窗口矩形（left, top, right, bottom）改成客户区 4:3。

    edge 用 WMSZ 的数值；nonclient 是窗口比客户区多出来的宽/高（边框+标题栏）；
    logical 是客户区的逻辑尺寸。返回改好的矩形；按拖哪条边决定固定哪条边，
    所以拖起来手感是连续的。
    """
    left, top, right, bottom = box
    bw, bh = nonclient
    w0, h0 = logical
    cw = max(8, (right - left) - bw)
    ch = max(8, (bottom - top) - bh)

    def ch_of(w):
        return max(8, int(round(w * h0 / float(w0))))

    def cw_of(h):
        return max(8, int(round(h * w0 / float(h0))))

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


def install_aspect_hook(game, logical=(320, 240)):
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
            tap = WinVPasteTap(game.clipboard_get)
            game.wm_tap = tap

        def proc(h, msg, wparam, lparam):
            if msg == WM_SIZING:
                try:
                    rect = ctypes.cast(lparam, ctypes.POINTER(ctypes.c_long * 4)).contents
                    fixed = fit_aspect_rect(int(wparam), tuple(rect), (bw, bh), logical)
                    for i in range(4):
                        rect[i] = fixed[i]
                    return 1                   # TRUE：就用这个矩形
                except Exception:              # noqa: BLE001  钩子里绝不能抛出去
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
