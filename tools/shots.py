"""生成一组成品截图，用于对照原版布局。

    python tools/shots.py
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
from manufactoria.states import (BuildState, FailureState, HelpState,  # noqa: E402
                                 MalevolenceState, MenuState, RunState,
                                 SuccessState, W, H)

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shots")


def render(game):
    """和 Game.draw 一样：直接把画面按 3 倍画到一块 960x720 的表面上。"""
    ui.canvas.SCALE = 3.0
    surf = pygame.Surface((W * 3, H * 3)).convert()
    game.state.draw(ui.Canvas(surf, 3))
    ui.flush(surf)
    return surf


def save(game, name):
    path = os.path.join(OUT, name)
    pygame.image.save(render(game), path)
    print("wrote", name)


def pump(game, seconds, dt=1 / 60):
    for _ in range(int(seconds / dt)):
        game.dt = dt
        game.time += dt
        game.frame = int(game.time * 10)
        game.state.update(dt)


def main():
    game = Game(scale=3, level=0, code="c12:6f3;c12:7f3;c12:8f3;")
    game.save.path = os.path.join(OUT, "_shot_save.json")   # 别弄脏真实存档
    save(game, "01_build.png")

    game.state.start_run()
    save(game, "02_malevolence.png")
    for _ in range(60 * 10):
        if type(game.state).__name__ == "RunState":
            break
        pump(game, 1 / 60)
    pump(game, 0.7)
    save(game, "03_run.png")

    pump(game, 6.0)
    save(game, "04_success.png")

    # 失败界面：把带子朝上，机器人顶出盘面
    game.open_level(0, code="c12:6f3;c12:7f3;c12:8f3;c13:8f0;")
    game.board.put(12, 8, None) if False else None
    st = game.state
    st.tool = None
    game.board.cells.pop((12, 8))
    from manufactoria.tiles import Belt, UP
    game.board.put(12, 8, Belt(UP))
    st.start_run()
    for _ in range(60 * 10):
        if type(game.state).__name__ == "RunState":
            break
        pump(game, 1 / 60)
    game.state.slider.set_scale(50)
    pump(game, 45.0)
    save(game, "05_failure.png")

    # 全解锁后的菜单（看关卡图配色和机器人图标）
    game.save.unlocked = [2] * len(LEVELS)
    game.set_state(MenuState(game))
    game.mouse = (150, 120)
    save(game, "06_menu_solved.png")

    # 帮助页（原版单页）
    game.set_state(HelpState(game, BuildState(game, 9)))
    save(game, "07_help.png")

    # 悬浮说明气泡（停 1.2 秒出详细说明）
    game.set_state(BuildState(game, 9))
    game.mouse = (10, 85)
    for _ in range(int(1.2 * 60)):
        game.dt = 1 / 60
        render(game)
    save(game, "08_tooltip.png")

    # 手持件：鼠标下的半透明预览 + 第 1 关的 WASD 键帽提示
    game.save.unlocked[0] = 1
    game.open_level(0, code="")
    from manufactoria.tiles import Belt, DOWN
    st = game.state
    st.tool = Belt
    st.facing = DOWN
    game.mouse = (12 * 16 + 8, 6 * 16 + 8)
    save(game, "09_wasd_hint.png")

    # 自编输入界面（原版 InputState）：色按钮喂纸带 + 速度滑块
    game.open_level(0, code="c12:6f3;c12:7f3;")
    st = game.state
    st.tool = None
    st.on_button(st.input_btn)
    game.malevo = None
    st = game.state
    st.slider.slider_x = st.slider.x + 4 + 6
    st.runner.bot.tape.push(1)
    st.runner.bot.tape.push(4)
    game.mouse = (312, 40)
    for _ in range(4):
        game.dt = 1 / 60
        game.time += 1 / 60
        st.update(1 / 60)
    save(game, "10_input.png")

    # 存档 / 分享码界面（原版 SaveLoadState）
    game.open_level(0, code="c12:6f3;c12:7f3;c12:8f3;")
    st = game.state
    st.on_button(st.save_btn)
    game.mouse = (100, 30)
    save(game, "11_saveload.png")

    # 幻灯机过场（原版 IntroState）：序章第 1 张 + 分支第 2 张
    from manufactoria.states import (CreditsState, EndState, IntroState,  # noqa: F401
                                     SCENE_BRANCH, SCENE_INTRO, TabState)
    game.save.scenes = [False] * 6
    game.set_state(IntroState(game, SCENE_INTRO))
    save(game, "12_intro_slide1.png")
    game.state.page = 4
    save(game, "13_intro_slide5.png")
    game.set_state(IntroState(game, SCENE_BRANCH))
    game.state.page = 1
    save(game, "14_intro_branch.png")

    # 书架（原版 TabState）：只贴看过的书签
    game.save.scenes = [True, True, True, False, False, True]
    game.set_state(TabState(game))
    game.mouse = (60, 10)
    save(game, "15_tabs.png")

    # 结尾那封信
    game.set_state(EndState(game))
    save(game, "16_end_letter.png")

    # 制作人员
    game.set_state(CreditsState(game))
    game.mouse = (300, 220)
    save(game, "17_credits.png")

    # 重置进度确认（左下角也要有返回键）
    from manufactoria.states import ConfirmResetState
    game.set_state(ConfirmResetState(game))
    game.mouse = (290, 120)
    save(game, "24_confirm_reset.png")

    pygame.quit()


if __name__ == "__main__":
    main()

