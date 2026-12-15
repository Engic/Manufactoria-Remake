"""平台层：所有"跟操作系统/窗口系统打交道"的东西都在这一包里。

- `window.Window` —— 屏幕面、4:3 夹取、屏幕↔逻辑坐标（只认 pygame）
- `win32` —— Windows 专属：拖动保比例的窗口过程钩子、Win+V 合成键识别

游戏逻辑（`game.py`、`states/`、`engine.py`…）一律不直接碰 ctypes，
换平台时只需要提供同样语义的 `Window`（以及把 `win32` 换成目标平台的那份）。
"""

from .window import Window
from .win32 import (WM_CHAR, WM_KEYDOWN, WM_KEYUP, WM_SIZING, WM_SYSKEYDOWN,
                    WM_SYSKEYUP, WMSZ, VK_CONTROL, VK_V, WinVPasteTap,
                    fit_aspect_rect, install_aspect_hook, is_winv_paste_key)

__all__ = ["Window", "WinVPasteTap", "fit_aspect_rect", "install_aspect_hook",
           "is_winv_paste_key", "WM_SIZING", "WMSZ", "WM_KEYDOWN", "WM_KEYUP",
           "WM_SYSKEYDOWN", "WM_SYSKEYUP", "WM_CHAR", "VK_CONTROL", "VK_V"]
