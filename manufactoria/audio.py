"""音效：直接用原版 sound/ 里的素材。

原版的背景音乐（TRUNC.mp3）没有随仓库发布，所以只有机器运转声和幻灯机那几段。
音频设备不存在、或者 mixer 起不来的时候，全部静默降级，不影响游戏。
"""

import os

import pygame

from . import assets

SOUND_DIR = os.path.join(assets.ASSET_DIR, "sound")

_ok = False
_cache = {}
_looping = None


def init():
    global _ok
    try:
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.mixer.init()
        pygame.mixer.set_num_channels(8)
        _ok = True
    except (pygame.error, AttributeError):
        _ok = False
    return _ok


def _load(name):
    if not _ok:
        return None
    if name in _cache:
        return _cache[name]
    path = os.path.join(SOUND_DIR, name)
    snd = None
    if os.path.exists(path):
        try:
            snd = pygame.mixer.Sound(path)
        except pygame.error:
            snd = None
    _cache[name] = snd
    return snd


def play(name, volume=0.7):
    snd = _load(name)
    if snd is not None:
        snd.set_volume(volume)
        snd.play()


def loop(name, volume=0.45):
    """循环播放（机器运转声），重复调用不会叠音。"""
    global _looping
    snd = _load(name)
    if snd is None:
        return
    if _looping is name:
        return
    stop_loop()
    snd.set_volume(volume)
    snd.play(loops=-1)
    _looping = name


def stop_loop():
    global _looping
    if _looping is None:
        return
    snd = _load(_looping)
    if snd is not None:
        snd.stop()
    _looping = None
