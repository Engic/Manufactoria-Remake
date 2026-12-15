"""只出一张主菜单截图（用于前后对照）。

    python tools/shot_menu.py shots/菜单_像素.png
"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

import pygame  # noqa: E402

from manufactoria import ui  # noqa: E402

from manufactoria.game import Game  # noqa: E402
from manufactoria.levels import LEVELS  # noqa: E402
from manufactoria.states import MenuState, W, H  # noqa: E402

game = Game(scale=3, level=0, code="")
game.save.unlocked = [2] * len(LEVELS)
game.set_state(MenuState(game))
game.mouse = (150, 120)
ui.canvas.SCALE = 3.0
surf = pygame.Surface((W * 3, H * 3)).convert()
game.state.draw(ui.Canvas(surf, 3))
ui.flush(surf)
pygame.image.save(surf, sys.argv[1])
print("wrote", sys.argv[1])
