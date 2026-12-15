"""关卡编辑器两个界面的截图（不碰真实存档）。

    python tools/editshots.py
"""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

import pygame  # noqa: E402

from manufactoria import custom, ui  # noqa: E402

from manufactoria.game import Game  # noqa: E402
from manufactoria.save import Save  # noqa: E402
from manufactoria.states import LevelEditState, LevelSelectState, W, H  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shots")
TMP = os.path.join(OUT, "_editor_save.json")


def render(game):
    ui.canvas.SCALE = 3.0
    surf = pygame.Surface((W * 3, H * 3)).convert()
    game.state.draw(ui.Canvas(surf, 3))
    ui.flush(surf)
    return surf


def save(game, name):
    pygame.image.save(render(game), os.path.join(OUT, name))
    print("wrote", name)


def main():
    game = Game(scale=3, level=0)
    if os.path.exists(TMP):
        os.remove(TMP)
    game.save = Save(TMP)
    game.save.unlocked = [0] * len(game.save.unlocked)
    game.save.unlocked[0] = 1
    custom.refresh(game.save)
    game.level_entry = "menu"

    io = [custom.TestString("", "*", "Test 1"),
          custom.TestString("b", "r", "Test 2"),
          custom.TestString("bb", "x", "Test 3")]
    game.save.set_custom(0, custom.serialize("Robofriends!", "OUTPUT: Turn every blue into a red.",
                                             io, 9, False))
    custom.refresh(game.save)

    game.set_state(LevelSelectState(game))
    game.mouse = (210, 190)
    save(game, "18_levelselect.png")

    game.set_state(LevelEditState(game, 0))
    game.mouse = (140, 160)
    save(game, "19_leveledit.png")

    game.set_state(LevelEditState(game, 1))          # 空槽：默认一条空测试
    game.mouse = (30, 30)
    save(game, "20_leveledit_new.png")

    # 输入串编辑页：右侧五个颜色按钮 + 纸带（原版 ColorButton 那一排）
    game.set_state(LevelEditState(game, 0))
    ed = game.state
    ed.list.selection = 1
    ed.io_is_out = ed.IN
    ed.load_current()
    save(game, "21_editor_colors.png")

    # 同一个 Filter/Output 拨盘的两种含义：Filter（判接受/拒绝）与 Output（判输出串）
    # 都切到 Output 页，这样一眼能看出「Filter 时没有纸带、出现 Reject/Accept 拨盘」。
    game.set_state(LevelEditState(game, 0))
    editor = game.state
    game.mouse = (150, 160)
    editor.list.selection = 0                        # Test 1 = 接受（*）→ Filter 态
    editor.io_is_out = editor.OUT
    editor.load_current()
    save(game, "22_editor_filter.png")
    editor.list.selection = 1                        # Test 2 = 输出 r → Output 态
    editor.load_current()
    save(game, "23_editor_output.png")
    if os.path.exists(TMP):
        os.remove(TMP)
    pygame.quit()


if __name__ == "__main__":
    main()
