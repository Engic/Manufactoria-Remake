"""帮助页与致谢页。"""


import pygame

from .. import assets, audio, ui


from .base import State


class HelpState(State):
    """原版 HelpState：就一整页——两块红底、三张小图加一张运行图，说明全是原话。

    坐标照抄 AS3：红块 (5,5,310,125) 与 (5,130,90,80)；三个说明栏 x=10/110/220、
    图 y=65；下半三栏 x=100/164/236、y=145。原版标题字号 8、正文默认白色。
    """

    WHITE = (0xF0, 0xF0, 0xF0)

    def __init__(self, app, back=None):
        super().__init__(app)
        self.back_state = back
        self.back = ui.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Go back to building your machine!")
        self.tooltip = ui.Tooltip()

    def enter(self):
        audio.bgm("bgm_build")

    def leave(self):
        from .build import BuildState
        self.app.set_state(self.back_state if self.back_state is not None
                           else BuildState(self.app, 0))
        audio.play("ui_back")

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(self.app.mouse):
                self.leave()
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.leave()

    def draw(self, surf):
        surf.fill((0, 0, 0))                      # 原版 FlxState 底色是黑
        red = (0xD8, 0x30, 0x30)
        ui.rect(surf, red, (5, 5, 310, 125))
        ui.rect(surf, red, (5, 130, 90, 80))

        ui.centered(surf, "The Only Things You Need To Know!", 160, 8, 9, (0, 0, 0))

        w = self.WHITE
        ui.text_block_fit(surf, "Click on a component in the sidebar to pick it up!",
                            10, 20, 90, 62, 8, 5, w)
        ui.text_block_fit(surf, "Use WASD to set which way it points...",
                            110, 20, 100, 62, 8, 5, w)
        ui.text_block_fit(surf, "And click (or click and drag!) anywhere on the grid to place it!",
                            220, 20, 90, 62, 8, 5, w)
        surf.blit(assets.image("help_1.png"), (10, 65))
        surf.blit(assets.image("help_2.png"), (110, 65))
        surf.blit(assets.image("help_3.png"), (220, 65))

        ui.text_block_fit(surf, "Then press the 'run' button to see what your machine does!",
                            10, 130, 88, 172, 8, 5, w)
        surf.blit(assets.image("help_4b.png"), (10, 175))

        # 原版这个标题是黑色画在黑底上（照抄等于看不见），这里改成白色
        ui.centered(surf, "Other Useful Things!", 202, 130, 9, w)
        ui.text_block_fit(surf, "While using the 'select' tool (hotkey '2'!), Shift-C copies, "
                                  "Shift-V pastes, and 'Delete' deletes!",
                            100, 145, 62, 212, 8, 5, w)
        ui.text_block_fit(surf, "1 through 9 select components, and WASD, arrow-keys, mousewheel, "
                                  "and the numpad all rotate!",
                            164, 145, 68, 212, 8, 5, w)
        ui.text_block_fit(surf, "Remember: build to match the description, not the tests! If you "
                                  "build it right, your machine will pass for ANY test!",
                            236, 145, 82, 212, 8, 5, w)

        self.back.draw(surf, self.app.mouse)
        self.tooltip.set(self.back if self.back.hit(self.app.mouse) else None)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)


class CreditsState(State):
    """原版 CreditsState：credits.png 标题图 + 原文四段致谢 + 网站与版权。"""

    def __init__(self, app):
        from .story import _back_button
        super().__init__(app)
        self.back = _back_button(5, 215)
        self.tooltip = ui.Tooltip()

    def enter(self):
        audio.bgm("bgm_menu")

    def handle(self, e):
        from .menu import MenuState
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(MenuState(self.app))
                audio.play("ui_back")
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.set_state(MenuState(self.app))
            audio.play("ui_back")

    def draw(self, surf):
        surf.fill((0, 0, 0))
        surf.blit(assets.bg("credits.png"), (10, 25))
        ui.text(surf, "THANKS TO:", 120, 77)

        body = [
            (90, "Adam Saltsman - creator of the splendid Flixel! http://www.flixel.org - "
                 "'it's not half bad!'"),
            (113, "Zach Barth - made ALCHEMY, KOHCTPYKTOP, and other direct inspirations! "
                  "(zachtronicsindustries.com)"),
            (136, "Daniele Micciancio - teaches a mean CSE class! (In the best possible sense.) "
                  "Taught me everything I know!"),
            (159, "All of my playtesters - in alpha (Ethan Feinberg, Kelsey Higham, Roland Phung, "
                  "David Zhang), and in beta, the innumerable, amazing TIGSwarm. Thank you. You "
                  "helped make Manufactoria the game it deserves to be."),
        ]
        for i, (y, text) in enumerate(body):
            limit = body[i + 1][0] - 3 if i + 1 < len(body) else 206
            ui.text_block_fit(surf, text, 15, y, 290, limit, 8, 5)

        ui.text_block_fit(surf, "Visit the website: pleasingfungus.com!", 150, 208, 140, 218,
                            8, 5, align="right")
        ui.text(surf, "(C) Nicholas Feinberg, 2010", 32, 220)

        self.back.draw(surf, self.app.mouse)
        self.tooltip.set(self.back if self.back.hit(self.app.mouse) else None)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)
