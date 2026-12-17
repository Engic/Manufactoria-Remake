"""主菜单：关卡地图、悬停说明与气泡。"""


import pygame

from .. import assets, audio, ui

from ..engine import render_time
from ..levels import BONUS_OFFSET, LEVELS, MAIN_COUNT, label, tag
from ..save import BEATEN, LOCKED, UNLOCKED

from .base import State, _block_fits
from .render import MENU_LEVEL_BOX, MENU_LOGO_RECT, MENU_MARGIN, POSITIONS


_MENU_TXT = {}
_LOGO = {}

# 主菜单整体布局（v2.0.15）：四边留白 8，LOGO 等比放大到 (8,8)-(312,70)；
# 关卡选择区 (8,78)-(312,232) 左右与 LOGO 对齐，底边离窗口底 8 = LOGO 上方留白。
LOGO_RECT = pygame.Rect(*MENU_LOGO_RECT)
LEVEL_BOX = pygame.Rect(MENU_LEVEL_BOX[0], MENU_LEVEL_BOX[1],
                        MENU_LEVEL_BOX[2] - MENU_LEVEL_BOX[0],
                        MENU_LEVEL_BOX[3] - MENU_LEVEL_BOX[1])

# 顶部 6 个按钮在 LOGO 方框内靠右下：y=50..70 贴 LOGO 下缘，间距 42（22px 空隙），
# 最右按钮右缘 312 贴 LOGO 右边界。
TOP_BUTTON_Y = LOGO_RECT.bottom - 20
TOP_BUTTON_STEP = 42
TOP_BUTTON_X0 = LOGO_RECT.right - 20 - 5 * TOP_BUTTON_STEP      # 82
TOP_BUTTON_ICONS = [
    ("camera_button.png", "Education!",
     "Re-watch educational presentations! Don't go blind!"),
    ("cog.png", "Level Editor!", "Make new levels! Edit old ones!"),
    ("load_button.png", "Load a level!", "Paste a level code from a friend "
                                           "and rebuild that machine!"),
    ("reset_button.png", "Reset!", "Reset your game! Erase all game progress! Permanent!"),
    ("credits_button.png", "Credits!", "WHO IS RESPONSIBLE FOR THIS? Find out!"),
    ("window_default.png", "Default size!",
     "Back to the normal window size (960x720)!"),
]

# 左下角声音控件：关卡选择区内靠左靠下，三个控件底缘贴选择区底边 y=232。
_CTRL_Y = LEVEL_BOX.bottom - 20                                  # 212
BGM_RECT = pygame.Rect(LEVEL_BOX.left, _CTRL_Y, 20, 20)
VOL_RECT = pygame.Rect(BGM_RECT.right + 3, _CTRL_Y, 46, 20)
SFX_RECT = pygame.Rect(VOL_RECT.right + 3, _CTRL_Y, 20, 20)
FLUFF_BOTTOM = _CTRL_Y
INFO_X = LEVEL_BOX.left
INFO_W = SFX_RECT.right - INFO_X                                 # 92（与声音控件右缘对齐）
INFO_Y = 165
VER_SIZE = 6                                                     # 版本号缩小，贴选择区底边外侧
# 音量阶梯几何（跟 tools/hd_ui.py 里 VOL_X0/VOL_PITCH/VOL_BAR_W/VOL_MAX 一致）
VOL_X0, VOL_PITCH, VOL_BAR_W, VOL_MAX = 5.6, 3.6, 2.4, 10


def _menu_logo():
    """LOGO 按新逻辑尺寸 (304x62) 渲染；仍从高清原图重采样，不糊。"""
    art = _LOGO.get("art")
    if art is None:
        base = assets.bg("Manufactoria.png")
        art = assets.Art(base.surf, base.f, (LOGO_RECT.w, LOGO_RECT.h))
        _LOGO["art"] = art
    return art


def vol_from_x(px):
    """鼠标横坐标 → 音量档位 0..10：点在第 i 根条上就亮到第 i 根（档位 i+1），
    最左空白处是 0 档（0%）。"""
    rel = px - VOL_RECT.x - (VOL_X0 + VOL_BAR_W / 2.0)
    idx = int(round(rel / VOL_PITCH))
    return max(0, min(VOL_MAX, idx + 1))


def vol_lit_width(level):
    """亮 level 根条时，点亮层要保留的逻辑宽度（裁到最后一根亮条的右缘，再留半个槽）。"""
    if level <= 0:
        return 0.0
    return VOL_X0 + (level - 1) * VOL_PITCH + VOL_BAR_W + (VOL_PITCH - VOL_BAR_W) / 2.0


def menu_text_sizes():
    """(名字字号, 说明字号)：全主菜单一套，按当前缩放缓存。"""
    key = round(ui.canvas.SCALE, 3)
    hit = _MENU_TXT.get(key)
    if hit is not None:
        return hit
    main = [lv for lv in LEVELS if lv.index < MAIN_COUNT]
    name_sz = 14
    while name_sz > 8 and max(ui.text_w(label(lv.index), name_sz) for lv in main) > 150:
        name_sz -= 1
    fluff_sz = 9
    while fluff_sz > 5 and not all(_block_fits(lv.fluff, INFO_X, INFO_Y, INFO_W, FLUFF_BOTTOM, fluff_sz)
                               for lv in main):
        fluff_sz -= 1
    _MENU_TXT[key] = (name_sz, fluff_sz)
    return _MENU_TXT[key]


class MenuState(State):
    def enter(self):
        self.hovered = None
        self.app.level_entry = "menu"          # 从菜单进的关，退出时回菜单
        audio.bgm("bgm_menu")
        # 左下角两个声音开关：BGM / 音效，高清圆角按钮图标（开=金属底板，关=红底板），
        # 状态记在存档 settings.bgm / settings.sfx；BGM 按钮右边是音量阶梯
        # （0..10 档，存 settings.bgm_volume 百分比）。
        self.toggles = [("bgm", BGM_RECT), ("sfx", SFX_RECT)]
        self._vol_drag = False
        self._hot = None
        self._hot_ready = False
        # 顶部 6 个按钮排在 LOGO 方框（逻辑区域 x=8..279、y=4..59）内：
        # 间距 36（16px 空隙，中心距 36），整排右缘贴 LOGO 右边界 x=279、下缘贴下边界 y=59。
        self.buttons = []
        self.buttons = [ui.Button((TOP_BUTTON_X0 + i * TOP_BUTTON_STEP, TOP_BUTTON_Y, 20, 20),
                                  assets.ui(icon), short, long_)
                        for i, (icon, short, long_) in enumerate(TOP_BUTTON_ICONS)]
        # 原版 MenuState.deployButtons："add secret levels?" —— 只有 Seraphim 解锁之后
        # （= 主线最后一关 Engineers! 通关）那一排隐藏关才建出来，之前菜单上根本看不到。
        bonus_visible = bool(self.app.save.unlocked[BONUS_OFFSET])
        self.levels = []
        for idx, (x, y) in POSITIONS.items():
            if idx >= MAIN_COUNT + 3:
                continue
            if idx >= BONUS_OFFSET and not bonus_visible:
                continue
            self.levels.append((idx, pygame.Rect(x, y, 19, 19)))
        self.tooltip = ui.Tooltip()

    def level_button(self, surf, idx, rect, mouse):
        state = self.app.save.unlocked[idx]
        color = {LOCKED: (0xD0, 0x16, 0x16), UNLOCKED: (0xDF, 0xDF, 0xDF),
                 BEATEN: (0x16, 0xD0, 0x16)}[state]
        moused = rect.collidepoint(mouse) and state != LOCKED
        if moused and pygame.mouse.get_pressed()[0]:
            surf.blit(assets.ui("levelbutton_shadow.png"), rect.move(1, 1))
            rect = rect.move(-1, -1)
        ui.rect(surf, color, rect)
        surf.blit(assets.ui("levelbutton_border.png"), rect)
        surf.blit(assets.robot_icon(LEVELS[idx].robot), (rect.x + 2, rect.y + 2))
        if state == LOCKED:
            surf.blit(assets.ui("levelbutton_cover.png"), rect)
        return moused

    def draw(self, surf):
        surf.fill(ui.BG)
        mouse = self.app.mouse
        surf.blit(_menu_logo(), LOGO_RECT.topleft)

        for b in self.buttons:
            b.draw(surf, mouse)

        # 关卡之间的连线（父关→子关），3px，父关已通关则绿色。
        # 底下那排三个隐藏关（Seraphim/Ophanim/Metatron）自己在一条横线上相连，
        # 但不和主网络相连——Seraphim 的 parents 里写着 Engineers!，那条要跳过，
        # 否则会横穿整个菜单。所以只保留"同侧"的父子连线。
        for idx, rect in self.levels:
            lv = LEVELS[idx]
            core = (rect.centerx, rect.centery)
            for parent in lv.parents:
                pidx = next((l.index for l in LEVELS if l.name == parent), None)
                if pidx is None or pidx not in POSITIONS:
                    continue
                if (pidx >= BONUS_OFFSET) != (idx >= BONUS_OFFSET):
                    continue
                px, py = POSITIONS[pidx]
                # 中心必须和 core 用同一套算法（19px 图标 +9），原来这里写成 +10，
                # 于是每一段"水平"连线都歪了 1px，看着就是全部有点斜。
                pc = (px + 9, py + 9)
                col = (0x36, 0xF0, 0x36) if self.app.save.unlocked[pidx] == BEATEN else (0xCF, 0xCF, 0xCF)
                ui.line(surf, col, core, pc, 3)

        hovered = None
        for idx, rect in self.levels:
            if self.level_button(surf, idx, rect, mouse):
                hovered = idx
        self.hovered = hovered

        # 左下信息栏（原版：名字、时间、零件数、世界观文案）；字号全菜单统一
        name_sz, fluff_sz = menu_text_sizes()
        if hovered is not None:
            lv = LEVELS[hovered]
            ui.text(surf, label(hovered), INFO_X, LEVEL_BOX.top, name_sz)
            if self.app.save.unlocked[hovered] == BEATEN:
                t = self.app.save.times.get(lv.name)
                p = self.app.save.parts.get(lv.name)
                ui.text(surf, "Best time: " + (render_time(t) if t else "(no record)"), INFO_X, 103, fluff_sz)
                ui.text(surf, "Fewest parts: " + (str(p) if p else "(no record)"), INFO_X, 123, fluff_sz)
            ui.text_block(surf, lv.fluff, INFO_X, INFO_Y, INFO_W, fluff_sz, max_y=FLUFF_BOTTOM)

        # 右下角只显示移植版自己的版本号：缩小、贴关卡选择区底边外侧，右缘对齐选择区右边
        from ..game import PORT_VERSION
        ver = "v" + PORT_VERSION
        ui.text(surf, ver, LEVEL_BOX.right - ui.text_w(ver, VER_SIZE), LEVEL_BOX.bottom, VER_SIZE)

        # 左下角声音控件：BGM / SFX 两个圆角按钮 + 中间的 BGM 音量阶梯
        hot_toggle = None
        for key, rect in self.toggles:
            on = getattr(audio, key + "_on")
            if rect.collidepoint(mouse):
                hot_toggle = key
            surf.blit(assets.ui(key + ("_on.png" if on else "_off.png")), (rect.x, rect.y))
        vol_level = max(0, min(VOL_MAX, int(round(self.app.save.bgm_volume / 10.0))))
        hot_vol = VOL_RECT.collidepoint(mouse)
        surf.blit(assets.ui("volume_steps.png"), VOL_RECT)
        if vol_level > 0:
            surf.set_clip(pygame.Rect(VOL_RECT.x, VOL_RECT.y,
                                      int(round(vol_lit_width(vol_level))), VOL_RECT.h))
            surf.blit(assets.ui("volume_steps_on.png"), VOL_RECT)
            surf.set_clip(None)

        # 悬停说明：优先关卡按钮，其次顶部按钮、声音开关
        target = None
        if hovered is not None:
            lv = LEVELS[hovered]
            if self.app.save.unlocked[hovered] == LOCKED:
                target = _Desc("Locked! " + tag(lv.index),
                               "These robots are not yet ready for testing.")
            else:
                target = _Desc("Test robotic " + lv.name.lower().rstrip("!") + " " + tag(lv.index),
                               lv.fluff)
        else:
            target = next((b for b in self.buttons if b.hit(mouse)), None)
            if target is None and hot_toggle is not None:
                on = getattr(audio, hot_toggle + "_on")
                if hot_toggle == "bgm":
                    target = _Desc("Music: " + ("On!" if on else "Off!"),
                                   "Background music is " + (
                                       "playing! Click to turn it off." if on
                                       else "muted! Click to turn it on."))
                else:
                    target = _Desc("Sound Effects: " + ("On!" if on else "Off!"),
                                   "Sound effects are " + (
                                       "on! Click to mute them." if on
                                       else "muted! Click to turn them on."))
            elif target is None and hot_vol:
                target = _Desc("Music Volume: %d%%!" % (vol_level * 10),
                               "Click or drag along the stairs to set how loud the music is. "
                               "The leftmost step (0%) silences it; the BGM button mutes it outright.")
        self.tooltip.size = fluff_sz        # 气泡字号跟着左下说明走，别一大一小
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, mouse)

        # 悬停音效：移到新的可悬停对象上时轻轻响一下（第一次进菜单不算）
        if hovered is not None:
            hot_key = ("level", hovered)
        else:
            bi = next((i for i, b in enumerate(self.buttons) if b.hit(mouse)), None)
            hot_key = ("btn", bi) if bi is not None else (
                ("toggle", hot_toggle) if hot_toggle is not None else (
                    ("vol",) if hot_vol else None))
        if not self._hot_ready:
            self._hot, self._hot_ready = hot_key, True
        elif hot_key != self._hot:
            self._hot = hot_key
            if hot_key is not None:
                audio.play("ui_hover")

    def set_vol_from_mouse(self):
        """按住音量阶梯拖动：把 BGM 音量设成鼠标所在档位；档位变了返回 True。"""
        weight = vol_from_x(self.app.mouse[0]) * 10
        if weight == self.app.save.bgm_volume:
            return False
        self.app.set_bgm_volume(weight)
        return True

    def handle(self, e):
        from .confirm import ConfirmResetState
        from .help import CreditsState
        from .level_select import LevelSelectState
        from .saveload import SaveLoadState
        from .story import IntroState, TabState, intro_deck_for
        if e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self._vol_drag = False
            return
        if e.type == pygame.MOUSEMOTION:
            if self._vol_drag and self.set_vol_from_mouse():
                audio.play("ui_hover")
            return
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            if VOL_RECT.collidepoint(pos):
                self._vol_drag = True
                self.set_vol_from_mouse()
                audio.play("ui_click")
                return
            for key, rect in self.toggles:
                if rect.collidepoint(pos):
                    self.app.set_audio(key, not getattr(audio, key + "_on"))
                    audio.play("ui_click")
                    return
            for idx, rect in self.levels:
                if rect.collidepoint(pos) and self.app.save.unlocked[idx] != LOCKED:
                    deck = intro_deck_for(self.app, idx)
                    if deck is not None:                 # 新工具第一次登场：先播过场
                        self.app.set_state(IntroState(self.app, deck, index=idx))
                    else:
                        self.app.open_level(idx)
                    audio.play("ui_click")
                    return
            for i, b in enumerate(self.buttons):
                if b.rect.collidepoint(pos):
                    if i == 0:
                        self.app.set_state(TabState(self.app))
                    elif i == 1:
                        self.app.set_state(LevelSelectState(self.app))
                    elif i == 2:
                        self.app.set_state(SaveLoadState(self.app, None))
                    elif i == 3:
                        self.app.set_state(ConfirmResetState(self.app))
                    elif i == 4:
                        self.app.set_state(CreditsState(self.app))
                    else:
                        self.app.reset_window()          # 恢复默认窗口尺寸
                    audio.play("ui_click")
                    return


class _Desc:
    def __init__(self, short, long_):
        self.short, self.long = short, long_

    def describe(self, verbose):
        return self.long if verbose else self.short
