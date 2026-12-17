"""主菜单：关卡地图、悬停说明与气泡。"""


import pygame

from .. import assets, audio, ui

from ..engine import render_time
from ..levels import BONUS_OFFSET, LEVELS, MAIN_COUNT, label, tag
from ..save import BEATEN, LOCKED, UNLOCKED

from .base import State, _block_fits
from .render import POSITIONS


_MENU_TXT = {}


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
    while fluff_sz > 5 and not all(_block_fits(lv.fluff, 5, 165, 95, 232, fluff_sz) for lv in main):
        fluff_sz -= 1
    _MENU_TXT[key] = (name_sz, fluff_sz)
    return _MENU_TXT[key]


class MenuState(State):
    def enter(self):
        self.hovered = None
        self.app.level_entry = "menu"          # 从菜单进的关，退出时回菜单
        audio.bgm("bgm_menu")
        # 右下角两个声音开关：BGM / 音效。图标沿用原版 audion / audioff（亮=开，红叉=关），
        # 状态记在存档 settings.bgm / settings.sfx。
        self.toggles = [("bgm", pygame.Rect(289, 194, 29, 12), "BGM"),
                        ("sfx", pygame.Rect(289, 206, 29, 12), "SFX")]
        self._hot = None
        self._hot_ready = False
        self.buttons = []
        self.buttons = [ui.Button((x, 40, 20, 20), assets.ui(icon), short, long_)
                     for x, icon, short, long_ in [
                         (80, "camera_button.png", "Education!",
                          "Re-watch educational presentations! Don't go blind!"),
                         (123, "cog.png", "Level Editor!", "Make new levels! Edit old ones!"),
                         (166, "load_button.png", "Load a level!", "Paste a level code from a friend "
                                                                "and rebuild that machine!"),
                         (209, "reset_button.png", "Reset!", "Reset your game! Erase all game progress! Permanent!"),
                         (252, "credits_button.png", "Credits!", "WHO IS RESPONSIBLE FOR THIS? Find out!"),
                         (295, "window_default.png", "Default size!",
                          "Back to the normal window size (960x720)!")]]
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
        surf.blit(assets.bg("Manufactoria.png"), (8, 4))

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
            ui.text(surf, label(hovered), 5, 70, name_sz)
            if self.app.save.unlocked[hovered] == BEATEN:
                t = self.app.save.times.get(lv.name)
                p = self.app.save.parts.get(lv.name)
                ui.text(surf, "Best time: " + (render_time(t) if t else "(no record)"), 5, 95, fluff_sz)
                ui.text(surf, "Fewest parts: " + (str(p) if p else "(no record)"), 5, 115, fluff_sz)
            ui.text_block(surf, lv.fluff, 5, 165, 95, fluff_sz, max_y=232)

        ui.text(surf, "v1.30l!", 320 - ui.text_w("v1.30l!") - 2, 225)

        # 右下角声音开关：原版 audion / audioff 图标 + BGM / SFX 标签（悬停变白，关掉时压暗）
        hot_toggle = None
        for key, rect, name in self.toggles:
            on = getattr(audio, key + "_on")
            hot = rect.collidepoint(mouse)
            if hot:
                hot_toggle = key
            surf.blit(assets.ui("audion.png" if on else "audioff.png"), (rect.x, rect.y))
            col = (0xFF, 0xFF, 0xFF) if hot else ((0x20, 0x20, 0x20) if on else (0x68, 0x68, 0x68))
            ui.text(surf, name, rect.x + 12, rect.y + 1, 8, col)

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
                ("toggle", hot_toggle) if hot_toggle is not None else None)
        if not self._hot_ready:
            self._hot, self._hot_ready = hot_key, True
        elif hot_key != self._hot:
            self._hot = hot_key
            if hot_key is not None:
                audio.play("ui_hover")

    def handle(self, e):
        from .confirm import ConfirmResetState
        from .help import CreditsState
        from .level_select import LevelSelectState
        from .saveload import SaveLoadState
        from .story import IntroState, TabState, intro_deck_for
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            for key, rect, _name in self.toggles:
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
