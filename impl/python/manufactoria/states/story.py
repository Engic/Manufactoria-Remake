"""开场动画、Tab 菜单与结束动画（原版的 intro deck）。"""

import random

import pygame

from .. import assets, audio, keys, ui

from ..levels import BASIC, COLOR, WRITING, get as get_level, is_custom

from .base import State


SCENE_INTRO, SCENE_BRANCH, SCENE_OUTPUT, SCENE_COLOR, SCENE_BINARY, SCENE_LETTER = range(6)


DECKS = {
    SCENE_INTRO: ("0.png", "1.png", "2.png", "3.png", "4.png", "5.png", "6.png"),
    SCENE_BRANCH: ("brh_0.png", "brh_1.png", "brh_2.png"),
    SCENE_OUTPUT: ("ot_01.png", "ot_02.png", "ot_03.png", "ot_04.png", "ot_05.png"),
    SCENE_COLOR: ("c_0.png", "c_1.png", "c_2.png", "c_3.png"),
    SCENE_BINARY: ("bin_0.png", "bin_1.png"),
}


DECK_TIP = "Press RIGHT to advance, LEFT to go back, or ESCAPE to skip."

# 片子在墙上的位置：原版 projector.draw(plate, 80, 10)，片子 160x200


SLIDE_POS = (80, 10)


def projected_slide(name):
    """一张片子投到墙上的样子。

    原版是 plate.blend = "multiply"、alpha .6，再 screen 合成到墙上。这里取等价观感：
    片子先乘上 light.png（中间亮、四角暗），再整张贴上去；墙面额外叠一层很淡的
    加法光晕，并按帧抖强度（原版 projector.alpha = .7 + rand*.1）。
    """
    plate = assets.image("Slides/" + name).copy()
    light = assets.image("Slides/light.png")
    w, h = plate.get_size()
    # 在真实像素上做 multiply：先把 light.png 的对应区域裁成片子大小
    src = pygame.Rect(round(SLIDE_POS[0] * light.f), round(SLIDE_POS[1] * light.f),
                      round(w * light.f), round(h * light.f))
    part = light.surf.subsurface(src)
    if part.get_size() != plate.surf.get_size():
        part = pygame.transform.smoothscale(part, plate.surf.get_size())
    plate.surf.blit(part, (0, 0), None, pygame.BLEND_RGB_MULT)
    return plate


def scene_seen(app, i):
    return app.save.scene_seen(i)


def intro_deck_for(app, index):
    """原版 LevelButton/MenuButton：新工具第一次登场时先播对应的过场，播过就不再播。

    顺序照抄：分支 → 输出 → 颜色 → 二进制，各取第一个没看过的。
    """
    lv = get_level(index)
    if lv is None or is_custom(index):
        return None
    if lv.tools >= BASIC and not scene_seen(app, SCENE_BRANCH):
        return SCENE_BRANCH
    if lv.tools >= WRITING and not scene_seen(app, SCENE_OUTPUT):
        return SCENE_OUTPUT
    if lv.tools >= COLOR and not scene_seen(app, SCENE_COLOR):
        return SCENE_COLOR
    if lv.binary and not scene_seen(app, SCENE_BINARY):
        return SCENE_BINARY
    return None


def _back_button(x, y):
    return ui.Button((x, y, 20, 20), assets.ui("back.png"), "Main Menu!",
                       "Return to Main Menu! (Choose another level?)")


class TabState(State):
    """原版主菜单那个「Education!」按钮：folders.png 上贴已看过的过场书签（UI/t0..t5）。

    书签只有看完过场才出现——和原版一样，用 save.data.scenes 记。
    """

    def __init__(self, app):
        super().__init__(app)
        self.tabs = []
        for i in range(6):
            if scene_seen(app, i):
                img = assets.ui("t%d.png" % i)
                self.tabs.append((i, ui.Button((i * 50 + 10, 2, img.get_width(),
                                                  img.get_height()), img)))
        self.back = _back_button(5, 215)
        self.tooltip = ui.Tooltip()

    def enter(self):
        audio.bgm("bgm_intro")

    def handle(self, e):
        from .end_state import EndState
        from .menu import MenuState
        pos = self.app.mouse
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(pos):
                self.app.set_state(MenuState(self.app))
                audio.play("ui_back")
                return
            for deck, btn in self.tabs:
                if btn.rect.collidepoint(pos):
                    if deck == SCENE_LETTER:          # 第 6 个书签是结尾那封信
                        self.app.set_state(EndState(self.app, from_tabs=True))
                    else:
                        self.app.set_state(IntroState(self.app, deck))
                    audio.play("ui_click")
                    return
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.set_state(MenuState(self.app))
            audio.play("ui_back")

    def draw(self, surf):
        surf.blit(assets.bg("folders.png"), (0, 0))
        for _deck, btn in self.tabs:
            btn.draw(surf, self.app.mouse)
        self.back.draw(surf, self.app.mouse)
        self.tooltip.set(self.back if self.back.hit(self.app.mouse) else None)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)


class IntroState(State):
    """原版幻灯片过场：墙上投一张片子，RIGHT/D/点一下看下一张，LEFT/A 回上一张，ESC 跳过。

    从关卡进来（index 不为 None）看完就直接开盘面；从书架进来就回书架。
    """

    def __init__(self, app, deck=SCENE_INTRO, index=None):
        super().__init__(app)
        self.deck = deck
        self.index = index
        self.slides = DECKS[deck]
        self.page = 0
        self._plates = {}
        self.back = ui.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Leave the slides! (ESC!)")

    def plate(self):
        name = self.slides[min(self.page, len(self.slides) - 1)]
        if name not in self._plates:
            self._plates[name] = projected_slide(name)
        return self._plates[name]

    def enter(self):
        audio.bgm("bgm_intro")
        audio.loop("projector_loop")

    def next(self):
        self.page += 1
        if self.page >= len(self.slides):
            self.exit("slide_advance")
        else:
            audio.play("slide_advance")

    def exit(self, sound="ui_back"):
        self.app.save.mark_scene(self.deck)
        if self.index is not None:
            self.app.open_level(self.index)
        else:
            self.app.set_state(TabState(self.app))
        if sound:
            audio.play(sound)

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(self.app.mouse):
                self.exit()
            else:
                self.next()
        elif e.type == pygame.KEYDOWN:
            ch = keys.letter(e)
            if e.key == pygame.K_ESCAPE:
                self.exit()
            elif e.key == pygame.K_RIGHT or ch == "d":
                self.next()
            elif e.key == pygame.K_LEFT or ch == "a":
                if self.page > 0:
                    self.page -= 1
                    audio.play("slide_advance")

    def draw(self, surf):
        surf.blit(assets.bg("intro.png"), (0, 0))
        # 墙面那层很淡的加法光晕：先在屏幕像素上存一份，每帧只改亮度
        k = getattr(surf, "k", 1.0)
        if getattr(self, "_glow_k", None) != k:
            light = assets.image("Slides/light.png").surf
            self._glow = pygame.transform.smoothscale(
                light, (max(1, int(320 * k)), max(1, int(240 * k))))
            self._glow_k = k
        glow = self._glow.copy()
        v = int(255 * (0.10 + random.random() * 0.06))
        glow.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
        if hasattr(surf, "blit_raw"):
            surf.blit_raw(glow, (0, 0))
        else:
            surf.blit(glow, (0, 0))
        surf.blit(self.plate(), SLIDE_POS)
        self.back.draw(surf, self.app.mouse)
        ui.centered(surf, DECK_TIP, 160, 226, 8, (0xFF, 0xFF, 0xFF))
