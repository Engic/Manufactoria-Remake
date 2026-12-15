"""
Win+V（系统剪贴板历史）端到端：真窗口里喂一对合成 Ctrl+V。

系统在 Win+V 面板里选中一条时，会临时把剪贴板换成那条，再发一对合成的
WM_KEYDOWN/WM_KEYUP（Ctrl、V），但 lParam 只剩 1、扫描码位全 0。SDL 靠扫描码认键，
认不出来就把这对键丢掉（SDL 2.30.3 才修，libsdl-org/SDL#9613；pygame 2.6.1 带的是
SDL 2.28）。本作自己在窗口过程里认这种键、当场读剪贴板，再交给事件循环落到拿焦点的
框里——这条链路只有真窗口才有窗口过程，所以单独一套，headless 那几套替不了。

    .\.venv\Scripts\python.exe tools\winv.py

跑法上要不设 SDL_VIDEODRIVER（run_tests.py 会为这套单独去掉）。建不出真窗口就
SKIP，不当失败。会临时改写系统剪贴板，跑完还原。
"""

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "impl", "python"))  # 代码在 impl/python 下

import pygame  # noqa: E402

from manufactoria import clipboard  # noqa: E402
from manufactoria.states import MenuState, SaveLoadState  # noqa: E402

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
VK_CONTROL = 0x11
VK_V = 0x56
PASTE = "?lvl=7&code=c12:6f3;"

FAILED = []


def check(name, cond, detail=""):
    print(("[OK  ] " if cond else "[FAIL] ") + name + ("  → %r" % (detail,)
                                                      if detail != "" else ""))
    if not cond:
        FAILED.append(name)


def pump(g, hwnd, msg, wparam, lparam, want):
    """把一条消息塞进窗口队列，转事件、喂界面，直到框里出现 want 或超时。"""
    import ctypes

    user32 = ctypes.windll.user32
    user32.PostMessageW(hwnd, msg, wparam, lparam)
    box = lambda: getattr(g.state, "box", None)
    deadline = time.time() + 1.5
    while time.time() < deadline:
        pygame.event.pump()
        g.handle_events()
        b = box()
        if want and b is not None and want in b.text:
            return True
        time.sleep(0.02)
    return False


def main():
    if sys.platform != "win32":
        print("SKIP  不是 Windows，没有 Win+V 这回事")
        return 0
    if os.environ.get("SDL_VIDEODRIVER", "").lower() in ("dummy", "offscreen"):
        print("SKIP  当前是无头驱动，装不了窗口过程（这套要真窗口）")
        return 0

    pygame.init()
    try:
        from manufactoria.game import Game
        g = Game(scale=1)
    except Exception as exc:                       # noqa: BLE001
        print("SKIP  建不出真窗口：%r" % (exc,))
        return 0

    try:
        hwnd = pygame.display.get_wm_info()["window"]
        g.ensure_aspect_hook()
        check("窗口过程挂上了", bool(getattr(g, "aspect_hook", False)) and
              getattr(g, "_hook_hwnd", None) == hwnd, hwnd)

        saved = clipboard.get_text()               # 用户的剪贴板，跑完要还回去
        try:
            g.save.unlocked[6] = 1
            g.open_level(6)
            g.set_state(SaveLoadState(g, 6))
            g.state.box.set_text("")
            g.state.box.focused = True

            clipboard.set_text(PASTE)
            ok = pump(g, hwnd, WM_KEYDOWN, VK_V, 1, PASTE)
            check("Win+V 合成的 V 键能把剪贴板内容送进存档框", ok, g.state.box.text)
            check("落地后不重复粘一遍", g.wm_paste is None, g.wm_paste)

            # 合成的 Ctrl 键自己不能被当成粘贴（它也是 lParam=1）
            g.state.box.set_text("")
            pump(g, hwnd, WM_KEYDOWN, VK_CONTROL, 1, "")
            check("合成 Ctrl 键不会误粘", g.wm_paste is None and
                  g.state.box.text == "", g.state.box.text)

            # 带真实扫描码的 V 键走 SDL 那条老路：没有 Ctrl 按下，就是打了个字母 v
            g.state.box.set_text("")
            pump(g, hwnd, WM_KEYDOWN, VK_V, 0x002F0001, "v")
            check("普通 V 键只打个字母、不触发粘贴",
                  g.state.box.text == "v" and g.wm_paste is None, g.state.box.text)

            g.set_state(MenuState(g))              # 没有编辑框的界面上不能炸
            pump(g, hwnd, WM_KEYDOWN, VK_V, 1, "")
            check("不在存档界面时 Win+V 静默丢弃", g.wm_paste is None, g.wm_paste)
        finally:
            clipboard.set_text(saved)
    finally:
        pygame.quit()

    print("")
    if FAILED:
        print("有 %d 条没过：%s" % (len(FAILED), "；".join(FAILED)))
        return 1
    print("Win+V 通路全绿。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
