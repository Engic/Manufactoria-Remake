"""主菜单：关卡地图、悬停说明与气泡。"""


import pygame

from .. import assets, draw
from ..engine import render_time
from ..levels import BONUS_OFFSET, LEVELS, MAIN_COUNT, label, tag
from ..save import BEATEN, LOCKED, UNLOCKED

from .base import State, _block_fits
from .render import POSITIONS


_MENU_TXT = {}


def menu_text_sizes():
    """(名字字号, 说明字号)：全主菜单一套，按当前缩放缓存。"""
    key = round(draw.SCALE, 3)
    hit = _MENU_TXT.get(key)
    if hit is not None:
        return hit
    main = [lv for lv in LEVELS if lv.index < MAIN_COUNT]
    name_sz = 14
    while name_sz > 8 and max(draw.text_w(label(lv.index), name_sz) for lv in main) > 150:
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
        self.buttons = []
        self.buttons = [draw.Button((x, 40, 20, 20), assets.ui(icon), short, long_)
                     for x, icon, short, long_ in [
                         (80, "camera_button.png", "Education!",
                          "Re-watch educational presentations! Don't go blind!"),
                         (123, "cog.png", "Level Editor!", "Make new levels! Edit old ones!"),
                         (166, "input_tab.png", "Load a level!", "Paste a level code from a friend "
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
        self.tooltip = draw.Tooltip()

    def level_button(self, surf, idx, rect, mouse):
        state = self.app.save.unlocked[idx]
        color = {LOCKED: (0xD0, 0x16, 0x16), UNLOCKED: (0xDF, 0xDF, 0xDF),
                 BEATEN: (0x16, 0xD0, 0x16)}[state]
        moused = rect.collidepoint(mouse) and state != LOCKED
        if moused and pygame.mouse.get_pressed()[0]:
            surf.blit(assets.ui("levelbutton_shadow.png"), rect.move(1, 1))
            rect = rect.move(-1, -1)
        draw.rect(surf, color, rect)
        surf.blit(assets.ui("levelbutton_border.png"), rect)
        surf.blit(assets.robot_icon(LEVELS[idx].robot), (rect.x + 2, rect.y + 2))
        if state == LOCKED:
            surf.blit(assets.ui("levelbutton_cover.png"), rect)
        return moused

    def draw(self, surf):
        surf.fill(draw.BG)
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
                draw.line(surf, col, core, pc, 3)

        hovered = None
        for idx, rect in self.levels:
            if self.level_button(surf, idx, rect, mouse):
                hovered = idx
        self.hovered = hovered

        # 左下信息栏（原版：名字、时间、零件数、世界观文案）；字号全菜单统一
        name_sz, fluff_sz = menu_text_sizes()
        if hovered is not None:
            lv = LEVELS[hovered]
            draw.text(surf, label(hovered), 5, 70, name_sz)
            if self.app.save.unlocked[hovered] == BEATEN:
                t = self.app.save.times.get(lv.name)
                p = self.app.save.parts.get(lv.name)
                draw.text(surf, "Best time: " + (render_time(t) if t else "(no record)"), 5, 95, fluff_sz)
                draw.text(surf, "Fewest parts: " + (str(p) if p else "(no record)"), 5, 115, fluff_sz)
            draw.text_block(surf, lv.fluff, 5, 165, 95, fluff_sz, max_y=232)

        draw.text(surf, "v1.30l!", 320 - draw.text_w("v1.30l!") - 2, 225)

        # 悬停说明：优先关卡按钮，其次顶部按钮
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
        self.tooltip.size = fluff_sz        # 气泡字号跟着左下说明走，别一大一小
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, mouse)

    def handle(self, e):
        from .confirm import ConfirmResetState
        from .help import CreditsState
        from .level_select import LevelSelectState
        from .saveload import SaveLoadState
        from .story import IntroState, TabState, intro_deck_for
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            for idx, rect in self.levels:
                if rect.collidepoint(pos) and self.app.save.unlocked[idx] != LOCKED:
                    deck = intro_deck_for(self.app, idx)
                    if deck is not None:                 # 新工具第一次登场：先播过场
                        self.app.set_state(IntroState(self.app, deck, index=idx))
                    else:
                        self.app.open_level(idx)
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
                    return


class _Desc:
    def __init__(self, short, long_):
        self.short, self.long = short, long_

    def describe(self, verbose):
        return self.long if verbose else self.short
