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
