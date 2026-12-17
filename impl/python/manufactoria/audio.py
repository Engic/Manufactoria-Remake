"""音效与背景音乐。

素材都在 `core/assets/sound/`：
- 音效 `*.wav`：22.05 kHz 单声道 16 bit（`audio_preview/tools/process_sfx.py` 的成品转码而来）；
- 背景音乐 `bgm_*_loop.ogg`：44.1 kHz 立体声 Vorbis，严格无缝循环版（首尾交叉淡化），
  `pygame.mixer.music` 流式播放，`loops=-1` 无限循环。

所有播放都是异步的，不阻塞任何操作。通道规划（共 15 条，固定不共享）：
- 0..2   循环底噪（machine_loop / projector_loop / malevolence_loop），一个场景可同时响几条；
- 3..14  一次性音效。
BGM 不占混音通道，走 `pygame.mixer.music`。

快速操作时的取舍：
- **不同音效**同时触发 → 各占一条通道，叠加（听得出是两件事：放件 + 旋转）；
- **同一音效**还没放完又被触发 → 后一次在当前通道上重新起头，顶掉前一次
  （不在两条通道上叠同一段波形，避免相位叠加成爆音/糊成一片，每一下都清清楚楚）；
- 12 条一次性通道全被占满时 → 抢最久没响过的那条（LRU），旧声音不会无限堆积。

场景切换：`Game.set_state()` 一开始就调 `stop_all()`，上一场景的音效、循环底噪、
BGM 当场全部掐断；新场景要在自己的 `enter()` 里重新点 BGM / 循环 / 开场音。
点按钮带来的 `ui_click` / `ui_back` 也在切换**之后**才放，所以不会被这一刀切掉
（它算新场景里的操作反馈）。

开关：`set_bgm_enabled()` / `set_sfx_enabled()`（主菜单左下角两个开关，状态记在存档
`settings.bgm` / `settings.sfx`）。关掉音效时循环底噪也算音效一起停，再打开会恢复
当前场景请求过的循环。BGM 相对音量另有一个玩家可调的总倍率 `set_bgm_volume()`（0..1，
主菜单 BGM 按钮右边的音量阶梯，存 `settings.bgm_volume` 百分比 0..100）：实际音量 =
场景表里的 BGM_VOLUME × 这个倍率。音频设备不存在、mixer 起不来时全部静默降级，不影响游戏。
"""

import os

import pygame

from . import assets

SOUND_DIR = os.path.join(assets.ASSET_DIR, "sound")

LOOP_CHANNELS = 3
SFX_CHANNELS = 12
TOTAL_CHANNELS = LOOP_CHANNELS + SFX_CHANNELS

# 一次性音效的默认音量。素材本身已按响度分档（见 audio_preview/README.md），
# 这里只给被峰值天花板压低的瞬态声补一点，其余基本拉平。
SFX_VOLUME = {
    "ui_hover": 0.75, "type_tick": 0.8, "tape_tick": 0.85,
    "ui_click": 0.8, "ui_back": 0.8, "error": 0.8,
    "tool_select": 0.8, "place_part": 0.8, "remove_part": 0.8, "rotate": 0.85,
    "flip": 0.95, "undo": 0.95, "redo": 0.8, "stamp": 0.95,
    "run_start": 0.9, "run_stop": 0.95, "test_pass": 0.95, "test_fail": 0.85,
    "success": 0.85, "failure": 0.9, "slide_advance": 0.85,
}
DEFAULT_SFX_VOLUME = 0.8

# 循环底噪与 BGM 的场景音量（BGM 素材统一约 -18 LUFS，叠上循环底噪后留余量）
LOOP_VOLUME = {"machine_loop": 0.5, "projector_loop": 0.35, "malevolence_loop": 0.5}
DEFAULT_LOOP_VOLUME = 0.45
BGM_VOLUME = {
    "bgm_menu": 0.55, "bgm_intro": 0.45, "bgm_levels": 0.55, "bgm_build": 0.5,
    "bgm_run": 0.55, "bgm_malevolence": 0.5, "bgm_success": 0.6, "bgm_failure": 0.55,
}
DEFAULT_BGM_VOLUME = 0.55

_ok = False
_cache = {}
bgm_on = True               # 背景音乐开关（存档 settings.bgm）
sfx_on = True               # 音效开关（存档 settings.sfx，含循环底噪）
_loop_chs = []
_sfx_pool = []
_loop_playing = {}          # 循环名 -> Channel
_loop_want = {}             # 循环名 -> 音量（当前场景请求的循环；关掉音效再开要恢复）
_sfx_ch = {}                # 音效名 -> Channel（同名只留一条通道）
_sfx_tick = {}              # 音效名 -> 最近一次触发的序号（LRU 用）
_clock = 0
_bgm_want = None            # 当前场景请求的 BGM 名
_bgm_volume = DEFAULT_BGM_VOLUME
_bgm_master = 1.0           # 玩家可调的 BGM 相对音量（0..1，存档 settings.bgm_volume）
_bgm_loaded = None          # mixer.music 里已经 load 的名字


def _bgm_real_volume():
    """当前场景 BGM 音量 × 玩家音量阶梯倍率（夹在 0..1）。"""
    return max(0.0, min(1.0, _bgm_volume * _bgm_master))


def init():
    """初始化混音器。成功返回 True；没有音频设备就静默降级返回 False。"""
    global _ok, _loop_chs, _sfx_pool
    try:
        try:
            pygame.mixer.quit()          # pygame.init() 可能已用默认参数开过，先关掉重开
        except pygame.error:
            pass
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.mixer.init()
        pygame.mixer.set_num_channels(TOTAL_CHANNELS)
        pygame.mixer.set_reserved(LOOP_CHANNELS)   # 给 Sound.play() 的自动分配划出界限
        _loop_chs = [pygame.mixer.Channel(i) for i in range(LOOP_CHANNELS)]
        _sfx_pool = [pygame.mixer.Channel(LOOP_CHANNELS + i) for i in range(SFX_CHANNELS)]
        _ok = True
    except (pygame.error, AttributeError):
        _ok = False
    return _ok


def _find(name, ext):
    if not name:
        return None
    fname = name if os.path.splitext(name)[1] else "%s.%s" % (name, ext)
    path = os.path.join(SOUND_DIR, fname)
    return path if os.path.exists(path) else None


def _load(name):
    if not _ok:
        return None
    if name in _cache:
        return _cache[name]
    path = _find(name, "wav")
    snd = None
    if path is not None:
        try:
            snd = pygame.mixer.Sound(path)
        except pygame.error:
            snd = None
    _cache[name] = snd
    return snd


# ---------------------------------------------------------------- 一次性音效

def play(name, volume=None):
    """放一条一次性音效，立即返回（不阻塞）。

    同一个名字还没放完又触发：在它自己那条通道上重新起头（后一次顶掉前一次）。
    不同的名字各占一条通道叠加；12 条都占着就抢最久没响过的那条。
    """
    global _clock
    if not _ok or not sfx_on:
        return
    snd = _load(name)
    if snd is None:
        return
    _clock += 1
    vol = SFX_VOLUME.get(name, DEFAULT_SFX_VOLUME) if volume is None else float(volume)
    ch = _sfx_ch.get(name)
    if ch is None:
        busy = set(_sfx_ch.values())
        ch = next((c for c in _sfx_pool if c not in busy), None)
        if ch is None:
            victim = min(_sfx_ch, key=lambda k: _sfx_tick.get(k, 0))
            ch = _sfx_ch.pop(victim)
            _sfx_tick.pop(victim, None)
        _sfx_ch[name] = ch
    ch.set_volume(vol)
    ch.play(snd)                         # Channel.play 会先停掉这条通道上旧的，再重新起头
    _sfx_tick[name] = _clock


# ---------------------------------------------------------------- 循环底噪

def loop(name, volume=None):
    """当前场景的循环底噪（可同时几条）。重复请求同一个名字只调音量，不重头放。"""
    vol = LOOP_VOLUME.get(name, DEFAULT_LOOP_VOLUME) if volume is None else float(volume)
    _loop_want[name] = vol
    if not _ok or not sfx_on:
        return
    ch = _loop_playing.get(name)
    if ch is not None:
        ch.set_volume(vol)
        return
    snd = _load(name)
    if snd is None:
        return
    used = set(_loop_playing.values())
    ch = next((c for c in _loop_chs if c not in used), None)
    if ch is None:
        return
    ch.set_volume(vol)
    ch.play(snd, loops=-1)
    _loop_playing[name] = ch


def stop_loop(name=None):
    """停掉一条循环底噪（name 给定）或当前场景的全部循环（name=None）。"""
    if name is None:
        _loop_want.clear()
    else:
        _loop_want.pop(name, None)
        ch = _loop_playing.pop(name, None)
        if ch is not None:
            ch.stop()
        return
    for _n, ch in list(_loop_playing.items()):
        ch.stop()
    _loop_playing.clear()


# ---------------------------------------------------------------- 背景音乐

def bgm(name, volume=None):
    """请求当前场景的 BGM（循环 ogg）。同一首已经在放就只调音量，不重头放。"""
    global _bgm_want, _bgm_volume
    vol = BGM_VOLUME.get(name, DEFAULT_BGM_VOLUME) if volume is None else float(volume)
    _bgm_want, _bgm_volume = name, vol
    if not _ok or not bgm_on or not name:
        return
    try:
        if _bgm_loaded == name and pygame.mixer.music.get_busy():
            pygame.mixer.music.set_volume(_bgm_real_volume())
            return
    except pygame.error:
        pass
    _start_bgm()


def set_bgm_volume(volume):
    """玩家可调的 BGM 相对音量（0..1，主菜单音量阶梯）。只改当前在放的 BGM 的实际音量，
    不改场景表里的 BGM_VOLUME；关着 BGM 时也一样记住，重新打开时按新倍率放。"""
    global _bgm_master
    _bgm_master = max(0.0, min(1.0, float(volume)))
    if not _ok:
        return
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.set_volume(_bgm_real_volume())
    except pygame.error:
        pass


def _start_bgm():
    global _bgm_loaded
    path = _find(_bgm_want, "ogg")
    if path is None:
        _bgm_loaded = None
        return
    try:
        pygame.mixer.music.stop()
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(_bgm_real_volume())
        pygame.mixer.music.play(-1)
        _bgm_loaded = _bgm_want
    except pygame.error:
        _bgm_loaded = None


def stop_bgm():
    """停掉 BGM 并忘掉当前场景的请求（场景切换用 stop_all）。"""
    global _bgm_want, _bgm_loaded
    _bgm_want = None
    _bgm_loaded = None
    if _ok:
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass


def stop_all():
    """场景切换：立即掐断上一场景的全部音效、循环底噪与 BGM。"""
    global _bgm_want, _bgm_loaded
    _bgm_want = None
    _bgm_loaded = None
    _loop_want.clear()
    _loop_playing.clear()
    _sfx_ch.clear()
    _sfx_tick.clear()
    if not _ok:
        return
    try:
        pygame.mixer.music.stop()
    except pygame.error:
        pass
    for c in _loop_chs + _sfx_pool:
        try:
            c.stop()
        except pygame.error:
            pass


# ---------------------------------------------------------------- 开关

def set_bgm_enabled(on):
    """背景音乐开关。关掉立即停；打开时把当前场景请求过的那首从头放起。"""
    global bgm_on, _bgm_loaded
    on = bool(on)
    if on == bgm_on:
        return
    bgm_on = on
    if not _ok:
        return
    if on:
        if _bgm_want:
            _start_bgm()
    else:
        _bgm_loaded = None
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass


def set_sfx_enabled(on):
    """音效开关（含循环底噪）。关掉立即全停；打开时恢复当前场景请求过的循环。"""
    global sfx_on
    on = bool(on)
    if on == sfx_on:
        return
    sfx_on = on
    if not _ok:
        return
    if on:
        want = list(_loop_want.items())
        _loop_want.clear()
        for name, vol in want:
            loop(name, vol)
    else:
        for ch in _sfx_pool:
            try:
                ch.stop()
            except pygame.error:
                pass
        for ch in list(_loop_playing.values()):
            ch.stop()
        _loop_playing.clear()
        _sfx_ch.clear()
        _sfx_tick.clear()