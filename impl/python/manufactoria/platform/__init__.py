"""平台层：所有"跟操作系统/窗口系统打交道"的东西都在这一包里。

- `window.Window` —— 屏幕面、4:3 夹取、屏幕↔逻辑坐标（只认 pygame）
- `messages` —— 跨平台的窗口消息常量与纯 Python 辅助（Win+V 判定、4:3 夹取几何）
- `win32` —— Windows 专属：WM_SIZING 窗口过程钩子、Win+V 合成键识别
- `portable` —— 非 Windows 的空钩子（重排由 pygame VIDEORESIZE 兜底）

游戏逻辑（`game.py`、`states/`、`engine.py`…）一律只从本包导入，不直接碰 ctypes，
也不直接导入某个平台的实现；平台差异由这里按 `sys.platform` 分流。
"""

import sys

from .window import Window
from .messages import (WM_CHAR, WM_KEYDOWN, WM_KEYUP, WM_SIZING, WM_SYSKEYDOWN,
                       WM_SYSKEYUP, WMSZ, VK_CONTROL, VK_V, WinVPasteTap,
                       fit_aspect_rect, is_winv_paste_key)

if sys.platform == "win32":
    from .win32 import install_aspect_hook
else:
    from .portable import install_aspect_hook

__all__ = ["Window", "WinVPasteTap", "fit_aspect_rect", "install_aspect_hook",
           "is_winv_paste_key", "WM_SIZING", "WMSZ", "WM_KEYDOWN", "WM_KEYUP",
           "WM_SYSKEYDOWN", "WM_SYSKEYUP", "WM_CHAR", "VK_CONTROL", "VK_V"]