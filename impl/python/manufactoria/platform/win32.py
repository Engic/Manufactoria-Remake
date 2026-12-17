"""Windows 专属：拖动窗口时保 4:3（WM_SIZING 钩子）与 Win+V 合成键识别。

消息常量与纯逻辑在 `messages.py`，本模块只放真正调用 Win32 API 的窗口过程注入。
非 Windows 平台不会导入本模块（见 `platform/__init__.py`），而是用 `portable.py`
的空钩子 + `game.py` 里 pygame VIDEORESIZE 的事后夹取兜底。

为什么要自己接窗口过程：
- 拖动窗口边框时，系统先问"这个尺寸行不行"（WM_SIZING），只有在这里改尺寸才
  真能"拉横向纵向跟着动"；在事件循环里事后 set_mode 会被系统的拖动回环按旧值
  还原，所以那两个方向永远有一个不跟。
- Win+V 里挑一条时，系统临时把剪贴板换成那条，再发一对 WM_KEYDOWN/WM_KEYUP，
  但 lParam 只剩 1（扫描码位全是 0）。SDL 靠扫描码认键，认不出来就丢掉——所以
  这种键在 pygame 里根本收不到（SDL 2.30.3 才修，见 libsdl-org/SDL#9613）；
  pygame 2.6.1 带的是 SDL 2.28）。只能自己在窗口过程里接。
"""

import sys

import pygame

from .messages import WM_SIZING, WinVPasteTap, fit_aspect_rect

_CWP = None


def _call_prev(prev, h, msg, wparam, lparam):
    """把消息转给原来的窗口过程（SDL 自己的那个）。"""
    global _CWP
    import ctypes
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
    import ctypes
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