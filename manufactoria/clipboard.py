"""系统剪贴板读写。

`pygame.scrap` 在 SDL2 下时灵时不灵（要窗口有焦点、只认 NUL 结尾的 UTF-8、
有的系统上 put 完自己 get 还是空的），原版是靠 Flash 的 `System.setClipboard`。
Windows 上直接用 Win32 的剪贴板 API 最稳，其他平台退回 `pygame.scrap`。
"""

import ctypes
import sys

import pygame

_CF_UNICODETEXT = 13
_GMEM_MOVEABLE = 0x0002


def _win_set(text):
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    if not u.OpenClipboard(None):
        return False
    try:
        u.EmptyClipboard()
        buf = ctypes.create_unicode_buffer(text)
        size = ctypes.sizeof(buf)
        h = k.GlobalAlloc(_GMEM_MOVEABLE, size)
        if not h:
            return False
        p = k.GlobalLock(h)
        if not p:
            return False
        ctypes.memmove(p, buf, size)
        k.GlobalUnlock(h)
        if not u.SetClipboardData(_CF_UNICODETEXT, h):
            return False
        return True
    finally:
        u.CloseClipboard()


def _win_get():
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    if not u.IsClipboardFormatAvailable(_CF_UNICODETEXT):
        return ""
    if not u.OpenClipboard(None):
        return ""
    try:
        h = u.GetClipboardData(_CF_UNICODETEXT)
        if not h:
            return ""
        p = k.GlobalLock(h)
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p)
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def set_text(text):
    if sys.platform == "win32":
        try:
            if _win_set(text):
                return True
        except Exception:                      # noqa: BLE001
            pass
    try:
        pygame.scrap.init()
        pygame.scrap.put(pygame.SCRAP_TEXT, text.encode("utf-8"))
        return True
    except Exception:                          # noqa: BLE001
        return False


def get_text():
    if sys.platform == "win32":
        try:
            got = _win_get()
            if got:
                return got.replace("\x00", "").strip()
        except Exception:                      # noqa: BLE001
            pass
    try:
        pygame.scrap.init()
        data = pygame.scrap.get(pygame.SCRAP_TEXT) or b""
        return data.decode("utf-8", "ignore").replace("\x00", "").strip()
    except Exception:                          # noqa: BLE001
        return ""


# --------------------------------------------------------------- 剪贴板历史
# 系统级的「Win+V 剪贴板历史」是 Windows 自己的面板，能不能弹出来看用户有没有
# 在设置里开启，程序既管不了也读不到。所以这里自己记一份：程序里复制的、粘进来
# 的、以及系统剪贴板每次变化时的内容（包括用户从 Win+V 里挑的那条）都留一笔，
# 输入框里用 Ctrl+Shift+V 挑一条粘进去。

HIST_MAX = 12
_HIST = []
_seq = None


def remember(text):
    """把一截文字记进历史（最新的在最前，重复的只留一条）。"""
    text = (text or "").strip()
    if not text:
        return False
    if _HIST and _HIST[0] == text:
        return False
    if text in _HIST:
        _HIST.remove(text)
    _HIST.insert(0, text)
    del _HIST[HIST_MAX:]
    return True


def history():
    return list(_HIST)


def clear_history():
    del _HIST[:]


def poll():
    """每帧调一次：系统剪贴板一变（谁拷的都算）就记一笔。"""
    global _seq
    if sys.platform != "win32":
        return False
    try:
        now = int(ctypes.windll.user32.GetClipboardSequenceNumber())
    except Exception:                          # noqa: BLE001
        return False
    if _seq is None:
        _seq = now                             # 启动时只记基线，别把旧内容当新拷的
        return False
    if now == _seq:
        return False
    _seq = now
    return remember(get_text())


def sequence():
    """当前剪贴板序号（测试用；非 Windows 返回 None）。"""
    if sys.platform != "win32":
        return None
    try:
        return int(ctypes.windll.user32.GetClipboardSequenceNumber())
    except Exception:                          # noqa: BLE001
        return None
