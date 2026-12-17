"""非 Windows 平台（macOS / Linux）的平台钩子。

- 拖动窗口保持 4:3：没有 WM_SIZING 钩子可接，`install_aspect_hook()` 返回 False，
  由 `game.py` 的 pygame VIDEORESIZE 分支事后 `Window.fit_size()` + `resize()`
  纠正（窗口内容仍按 4:3 视口绘制，不会留黑边）。
- Win+V 合成键：系统没有这条链路，`Game.wm_paste` 永远为空；普通 Ctrl/Cmd+V
  由 SDL 正常送进输入框，剪贴板读写走 `clipboard.py` 的本平台实现。
"""


def install_aspect_hook(game, logical=(320, 240)):
    """非 Windows 没有窗口过程可挂；返回 False，重排走事件循环兜底。"""
    return False