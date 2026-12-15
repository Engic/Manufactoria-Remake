"""按键识别：按物理位置认键，跟大小写、Caps Lock、Shift 都无关。

原版是 Flixel 的 `FlxG.keys.A`——每帧轮询键盘状态，物理键就是那个键，从来没有
「大写没反应」这回事。这里照这个语义来：SDL 在某些平台（以及开着输入法时）会把
KEYDOWN 的 `key` 变成大写字母的键值，只比 `K_a` 就会漏掉，所以先认 scancode，
再认 key，最后拿 unicode 兜底。
"""

import pygame

_LETTERS = "abcdefghijklmnopqrstuvwxyz"

# 字母 -> (scancode, keycode)
_TABLE = {}
for _ch in _LETTERS:
    _TABLE[_ch] = (getattr(pygame, "KSCAN_" + _ch.upper(), None),
                   getattr(pygame, "K_" + _ch))


def letter(e):
    """KEYDOWN 事件 -> 'a'..'z'，认不出就是 None。"""
    code = getattr(e, "scancode", None)
    if code:
        for ch, (scan, _key) in _TABLE.items():
            if scan is not None and code == scan:
                return ch
    for ch, (_scan, key) in _TABLE.items():
        if e.key == key:
            return ch
    uni = (getattr(e, "unicode", "") or "").lower()
    if len(uni) == 1 and uni in _LETTERS:
        return uni
    return None


def held(*letters):
    """轮询物理键（原版 FlxG.keys 的用法）：任意一个按着就为真。"""
    keys = pygame.key.get_pressed()
    for ch in letters:
        scan, key = _TABLE[ch]
        try:
            if scan is not None and keys[scan]:
                return True
            if keys[key]:
                return True
        except (IndexError, KeyError):
            pass
    return False
