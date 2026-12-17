"""重置存档的确认页。"""


import pygame

from .. import assets, audio, ui

from ..levels import LEVELS

from .base import State


class ConfirmResetState(State):
    def __init__(self, app):
        super().__init__(app)
        self.back = ui.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Keep my progress! (ESC!)")

    def enter(self):
        audio.bgm("bgm_menu")

    def handle(self, e):
        from .menu import MenuState
        if e.type == pygame.MOUSEBUTTONDOWN:
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(MenuState(self.app))
                audio.play("ui_back")
            elif pygame.Rect(100, 120, 50, 20).collidepoint(self.app.mouse):
                self.app.save = type(self.app.save)(self.app.save.path)
                self.app.save.unlocked = [0] * len(LEVELS)
                self.app.save.unlocked[0] = 1
                self.app.save.times = {}
                self.app.save.parts = {}
                self.app.save.solutions = {}
                self.app.save.scenes = [False] * 6      # 原版 Reset 连「看过哪些过场」一起清
                self.app.save.write()
                self.app.set_state(MenuState(self.app))
                audio.play("stamp")
            else:
                self.app.set_state(MenuState(self.app))
                audio.play("ui_back")
        elif e.type == pygame.KEYDOWN:
            self.app.set_state(MenuState(self.app))
            audio.play("ui_back")

    def draw(self, surf):
        surf.fill(ui.BG)
        ui.centered(surf, "Reset all progress?", 160, 80, 16)
        ui.centered(surf, "This erases every beaten level and record. Permanent!", 160, 104)
        for rect, col, label in (((100, 120, 50, 20), (0xC0, 0x20, 0x20), "YES"),
                                 ((170, 120, 50, 20), (0x30, 0x30, 0x30), "NO")):
            ui.rect(surf, col, rect)
            ui.centered(surf, label, rect[0] + rect[2] / 2.0,
                          rect[1] + (rect[3] - ui.line_h(9)) / 2.0, 9,
                          (0xFF, 0xFF, 0xFF))
        self.back.draw(surf, self.app.mouse)
