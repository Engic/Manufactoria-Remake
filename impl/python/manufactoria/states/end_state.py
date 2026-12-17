"""结局页。"""


import pygame

from .. import assets, audio, keys, ui


from .base import State


class EndState(State):
    """原版结尾（打通 Engineers! 后那封信）：一张信纸，两页手写正文。"""

    def __init__(self, app, from_tabs=False):
        super().__init__(app)
        self.page = 0
        self.from_tabs = from_tabs
        self.back = ui.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Done reading! (ESC!)")

    def enter(self):
        audio.bgm("bgm_intro")

    def exit(self, sound="ui_back"):
        from .menu import MenuState
        from .story import SCENE_LETTER, TabState
        self.app.save.mark_scene(SCENE_LETTER)
        # 原版：看完回哪儿取决于你是从书架翻出来的、还是刚打通最后一关
        self.app.set_state(TabState(self.app) if self.from_tabs else MenuState(self.app))
        if sound:
            audio.play(sound)

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(self.app.mouse):
                self.exit()
                return
            self.page += 1
            if self.page > 1:
                self.exit("slide_advance")
            else:
                audio.play("slide_advance")
        elif e.type == pygame.KEYDOWN:
            ch = keys.letter(e)
            if e.key == pygame.K_ESCAPE:
                self.exit()
            elif e.key == pygame.K_RIGHT or ch == "d":
                self.page += 1
                if self.page > 1:
                    self.exit("slide_advance")
                else:
                    audio.play("slide_advance")
            elif e.key == pygame.K_LEFT or ch == "a":
                if self.page > 0:
                    self.page -= 1
                    audio.play("slide_advance")

    def draw(self, surf):
        from .story import DECK_TIP
        surf.blit(assets.image("Slides/letter_flat.png"), (0, 0))
        surf.blit(assets.image("Slides/lettertext%d.png" % self.page), (80, 20))
        self.back.draw(surf, self.app.mouse)
        ui.centered(surf, DECK_TIP, 160, 226, 8, (0xFF, 0xFF, 0xFF))
