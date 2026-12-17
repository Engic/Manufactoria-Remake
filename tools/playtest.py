"""当玩家玩一遍：跑真实交互，找 bug。

    python tools/playtest.py

不是单元测试，而是按「一个玩家会怎么点」来驱动：选关、摆件、按 R、看结果、
回盘面改机器、开关卡、存档。凡是行为和原版/直觉不符的，记一条 BUG。
"""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

import pygame  # noqa: E402

from manufactoria import ui

from manufactoria.game import Game, fit_aspect_rect, WMSZ  # noqa: E402
from manufactoria.levels import LEVELS  # noqa: E402
from manufactoria.states import (BuildState, FailureState, HelpState,  # noqa: E402
                                 InputState, MalevolenceState, MenuState, POSITIONS,
                                 RunState, SaveLoadState, SuccessState, W, H)
from manufactoria.tiles import (BLUE, DOWN, LEFT, RED, RIGHT, UP,  # noqa: E402
                                Belt, Bridge, Board)

BUGS = []
NOTES = []


def bug(name, detail=""):
    print("[BUG ] " + name + (("  → " + str(detail)) if detail else ""))
    BUGS.append(name)


def ok(name, detail=""):
    print("[ok  ] " + name + (("  → " + str(detail)) if detail else ""))


def note(name, detail=""):
    NOTES.append(name)
    print("[note] " + name + (("  → " + str(detail)) if detail else ""))


def click(game, x, y, button=1, motion=False):
    game.mouse = (x, y)
    game.state.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                         {"pos": (x, y), "button": button}))


def move(game, x, y):
    game.mouse = (x, y)
    game.state.handle(pygame.event.Event(pygame.MOUSEMOTION,
                                         {"pos": (x, y), "rel": (0, 0), "buttons": (1, 0, 0)}))


def up(game, x, y):
    game.mouse = (x, y)
    game.state.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (x, y), "button": 1}))


def key(game, k, mod=0, uni=""):
    game.state.handle(pygame.event.Event(pygame.KEYDOWN,
                                         {"key": k, "unicode": uni, "mod": mod}))


def tick(game, seconds, dt=1 / 60):
    for _ in range(max(1, int(seconds / dt))):
        game.advance(dt)                # 计时器、提示倒计时都在这条路上
        game.state.draw(game.canvas)


def wait_for(game, cls, seconds=30.0):
    t = 0.0
    while t < seconds:
        if isinstance(game.state, cls):
            return True
        tick(game, 1 / 60)
        t += 1 / 60
    return isinstance(game.state, cls)


def cell(x, y):
    return x * 16 + 8, y * 16 + 8


def fresh(tmp_save):
    game = Game(scale=1)
    game.save.path = tmp_save
    game.save.unlocked = [0] * len(LEVELS)
    game.save.unlocked[0] = 1
    game.save.times, game.save.parts, game.save.solutions = {}, {}, {}
    game.malevo = None
    game.set_state(MenuState(game))
    return game


DIGITS = {pygame.K_1: "Belt", pygame.K_4: "BluePusher", pygame.K_5: "RedPusher",
          pygame.K_6: "BlueRedPuller", pygame.K_7: "GreenPusher",
          pygame.K_8: "YellowPusher", pygame.K_9: "GreenYellowPuller"}


def place(game, gx, gy, digit=None, facing=None):
    """按玩家习惯摆一个件：选工具（已选中就不再按，再按是取消）、定朝向、点格子。

    注意：同一个数字键按第二次是「取消选择」——原版就是这样，别写成每次都按。
    """
    if digit is not None and getattr(game.state.tool, "__name__", None) != DIGITS[digit]:
        key(game, digit)
    if facing is not None:
        key(game, facing)
    click(game, *cell(gx, gy))
    up(game, *cell(gx, gy))


# ------------------------------------------------------------------ 场景
def play_level0(game):
    print("\n--- 第 1 关 Robotoast!（传送带） ---")
    click(game, *POSITIONS[0][:2])
    click(game, POSITIONS[0][0] + 9, POSITIONS[0][1] + 9)
    if not isinstance(game.state, BuildState):
        return bug("主菜单点第 1 关没进去", type(game.state).__name__)

    place(game, 12, 6, pygame.K_1, pygame.K_s)
    place(game, 12, 7, pygame.K_1, pygame.K_s)
    place(game, 12, 8, pygame.K_1, pygame.K_s)
    if game.board.parts_used() != 3:
        bug("摆 3 节带子后零件数不对", game.board.parts_used())
    else:
        ok("摆上 3 节带子")

    key(game, pygame.K_r)
    if not isinstance(game.state, MalevolenceState):
        return bug("按 R 没有先进恶意引擎", type(game.state).__name__)
    wait_for(game, RunState, 20)
    wait_for(game, SuccessState, 20)
    if not isinstance(game.state, SuccessState):
        return bug("第 1 关过不了", type(game.state).__name__)
    ok("第 1 关通关", "time=%s parts=%s" % (game.save.times.get("Robotoast!"),
                                            game.save.parts.get("Robotoast!")))
    if game.save.parts.get("Robotoast!") != 3:
        bug("通关零件数记录不对", game.save.parts)
    if game.save.unlocked[1] != 1:
        bug("第 2 关没解锁", game.save.unlocked[1])
    else:
        ok("第 2 关已解锁")
    if game.save.unlocked[2] != 0:
        bug("第 3 关不该解锁", game.save.unlocked[2])


def play_level1(game):
    print("\n--- 第 2 关 Robocoffee!（首个分支器） ---")
    game.save.scenes = [True] * 6               # 过场本身另有测试，这里直接开盘面
    game.set_state(MenuState(game))
    click(game, POSITIONS[1][0] + 9, POSITIONS[1][1] + 9)
    if not isinstance(game.state, BuildState):
        return bug("第 2 关进不去", type(game.state).__name__)
    st = game.state
    if not any(cls is not None and getattr(cls, "__name__", "") == "BlueRedPuller"
               for _, cls, need, hot in st.palette_hits if need is not None):
        note("工具格里没找到 B/R 分支（可能未解锁）")

    # 分支器在 (12,6) 朝下：蓝→左，红→右
    place(game, 12, 6, pygame.K_6, pygame.K_s)
    if not isinstance(game.board.get(12, 6), object) or game.board.get(12, 6) is None:
        return bug("分支器没放上去")
    place(game, 13, 6, pygame.K_1, pygame.K_d)     # 红：往右赶出盘外
    for gy in (6, 7, 8):
        place(game, 11, gy, pygame.K_1, pygame.K_s)  # 蓝：绕下来
    place(game, 11, 9, pygame.K_1, pygame.K_d)     # 回到出口列
    if game.board.parts_used() != 6:
        bug("第 2 关摆了 6 个件但计数是 %s" % game.board.parts_used(), game.board.dump())
    code = game.board.dump()
    note("第 2 关机器存档码", code)

    key(game, pygame.K_r)
    wait_for(game, RunState, 20)
    wait_for(game, SuccessState, 60)
    if isinstance(game.state, SuccessState):
        ok("第 2 关通关", "parts=%s time=%s" % (game.save.parts.get("Robocoffee!"),
                                               game.save.times.get("Robocoffee!")))
    elif isinstance(game.state, FailureState):
        bug("第 2 关这个解应该能过，但失败了",
            "test=%r accepted=%r out=%r" % (game.state.test, game.state.accepted, game.state.out))
    else:
        bug("第 2 关卡在中途", type(game.state).__name__)


def play_editing(game):
    print("\n--- 盘面编辑：选中/旋转/桥/右键/清空 ---")
    game.open_level(9, code="")             # Robostilts! 满工具档，9x9
    st = game.state
    click(game, 10, 85)                     # 传送带工具
    place(game, 10, 4, pygame.K_1, pygame.K_s)
    belt = game.board.get(10, 4)
    if belt is None:
        return bug("带子没放上（(10,4) 可能出界）")

    # 选择工具 + 旋转
    st.tool = "select"
    click(game, *cell(10, 4))
    if st.selected != (10, 4):
        bug("选择工具没选中带子", st.selected)
    else:
        ok("选择工具选中带子")
    key(game, pygame.K_e)                   # 顺时针
    if game.board.get(10, 4).facing != (3 + 1) % 4:
        bug("选中后按 E 没有旋转", game.board.get(10, 4).facing)
    else:
        ok("选中后按 E 能旋转")

    # 叠桥：shift + 点在带子上，且方向垂直
    game.state.tool = None
    place(game, 10, 8, pygame.K_1, pygame.K_s)   # 先放一节朝下的带子
    belt2 = game.board.get(10, 8)
    if belt2 is None:
        return bug("第二节点没放上")
    key(game, pygame.K_d)                        # 现在朝右，与朝下的带子垂直
    import unittest.mock as mock
    with mock.patch.object(pygame.key, "get_mods", lambda: pygame.KMOD_SHIFT):
        click(game, *cell(10, 8))
        up(game, *cell(10, 8))
    tile = game.board.get(10, 8)
    if not isinstance(tile, Bridge):
        bug("shift 点击带子没有叠出桥", type(tile).__name__)
    else:
        ok("shift 点击叠出桥")
        code = game.board.dump()
        game.open_level(9, code=code)
        if not isinstance(game.board.get(10, 8), Bridge):
            bug("桥的存档码往返丢了", code)
        else:
            ok("桥能存成存档码再读回来")

    # 右键：入口/出口不能删，普通件能删
    game.open_level(0, code="c12:6f3;")
    click(game, *cell(12, 5), button=3)
    if game.board.get(12, 5) is None:
        bug("右键把入口删掉了")
    else:
        ok("右键删不掉入口")
    click(game, *cell(12, 9), button=3)
    if game.board.get(12, 9) is None:
        bug("右键把出口删掉了")
    click(game, *cell(12, 6), button=3)
    if game.board.parts_used() != 0:
        bug("右键没删掉带子", game.board.parts_used())
    else:
        ok("右键能删带子")

    # 清空按钮
    game.open_level(0, code="c12:6f3;c12:7f3;")
    st = game.state
    click(game, 39, 225)                    # Clear (29,215)
    if game.board.parts_used() != 0:
        bug("Clear 按钮没清空", game.board.parts_used())
    else:
        ok("Clear 按钮清空盘面")
    if isinstance(game.state, BuildState) and game.state.board is not game.board:
        bug("Clear 之后 state.board 和 app.board 不是同一块")


def play_drag(game):
    print("\n--- 拖动：铺带子 / 空手拖删除 ---")
    game.open_level(0, code="")
    game.state.tool = None
    key(game, pygame.K_1)                   # 传送带
    key(game, pygame.K_s)
    x, y = cell(12, 6)
    click(game, x, y)                       # 按下后一路拖到 (12,8)
    for gy in (7, 8):
        move(game, *cell(12, gy))
    up(game, x, y + 32)
    if game.board.parts_used() != 3:
        bug("按住拖过去没有沿途铺带子", game.board.parts_used())
    else:
        ok("按住拖动沿途铺了 3 节带子")

    game.state.tool = None                  # 空手 = 删除模式
    click(game, *cell(12, 6))
    for gy in (7, 8):
        move(game, *cell(12, gy))
    up(game, *cell(12, 8))
    if game.board.parts_used() != 0:
        bug("空手拖动没有沿途删干净", game.board.dump())
    else:
        ok("空手拖动沿途删除")


def play_timeout(game):
    print("\n--- 死循环机器：应该报 TIMEOUT，而不是干等或假通过 ---")
    # (12,8) 朝上，(12,7)/(12,6) 朝下 → 机器人在 7、8 之间来回，永远到不了出口
    game.open_level(0, code="c12:8f1;c12:6f3;c12:7f3;")
    game.malevo = None
    key(game, pygame.K_r)
    wait_for(game, RunState, 20)
    if not isinstance(game.state, RunState):
        return bug("死循环机器没进运行界面", type(game.state).__name__)
    key(game, pygame.K_3)                   # 4 倍速，省时间
    if not wait_for(game, FailureState, 120):
        return bug("死循环机器一直跑不出来", type(game.state).__name__)
    if not getattr(game.state, "timeout", False):
        bug("死循环被判成普通失败，没有标 TIMEOUT")
    else:
        ok("死循环被标成 TIMEOUT")


def play_endbuttons(game):
    print("\n--- 成功/失败页的按钮都点得到 ---")
    # 成功页：先过第 1 关
    game.open_level(0, code="c12:6f3;c12:7f3;c12:8f3;")
    game.malevo = None
    key(game, pygame.K_r)
    wait_for(game, RunState, 20)
    wait_for(game, SuccessState, 60)
    if not isinstance(game.state, SuccessState):
        return bug("复跑第 1 关没成功", type(game.state).__name__)
    move(game, 117, 224)                    # 悬停到 Re-run 图标
    tick(game, 0.2)
    click(game, 117, 224)
    if not isinstance(game.state, MalevolenceState):
        bug("成功页点 Re-run 没重跑", type(game.state).__name__)
    else:
        ok("成功页 Re-run → 重跑")
        wait_for(game, RunState, 20)
        key(game, pygame.K_ESCAPE)
    game.set_state(SuccessState(game, 0))
    click(game, 15, 225)                    # 左下角返回 (5,215)
    if not isinstance(game.state, MenuState):
        bug("成功页点 Back 没回主菜单", type(game.state).__name__)
    else:
        ok("成功页 Back → 主菜单")

    # 失败页
    game.open_level(0, code="c12:6f3;")
    game.malevo = None
    key(game, pygame.K_r)
    wait_for(game, RunState, 20)
    if not wait_for(game, FailureState, 60):
        return bug("短机器没失败", type(game.state).__name__)
    click(game, 15, 225)                    # 左下角返回 → 回棋盘
    if not isinstance(game.state, BuildState):
        bug("失败页点返回没回盘面", type(game.state).__name__)
    else:
        ok("失败页 返回 → 回盘面（只回棋盘，不回主菜单）")
    game.set_state(FailureState(game, 0, "", False, ""))
    click(game, 39, 225)                    # Re-run（挪到左下角、返回键右边）
    if not isinstance(game.state, MalevolenceState):
        bug("失败页点 Re-run 没重跑", type(game.state).__name__)
    else:
        ok("失败页 Re-run → 重跑")


def play_hover(game):
    print("\n--- 满盘悬浮：气泡不该崩、该有字 ---")
    game.open_level(9, code="c10:4f3;p11:4f2;")
    st = game.state
    targets = []
    for rect, cls, need, hot in st.palette_hits:
        targets.append((rect.center, "palette %r" % cls))
    for b in st.buttons + list(st.side_buttons):
        targets.append((b.rect.center, "button " + (b.short or "?")))
    targets.append((cell(10, 4), "tile belt"))
    targets.append((cell(11, 4), "tile puller"))
    targets.append((cell(12, st.board.inv), "source"))
    bad = 0
    for pos, label in targets:
        try:
            move(game, *pos)
            tick(game, 1.0)                 # 原版 0.75s 才出短说明
            if st.tooltip.target is None:
                bad += 1
                note("悬浮没有气泡", label)
            elif not st.tooltip.text:
                bad += 1
                note("气泡是空的", label)
        except Exception as exc:                       # noqa: BLE001
            bug("悬浮就崩", (label, repr(exc)))
            return
    if bad:
        bug("%d 个元件/按钮悬浮没说明" % bad)
    else:
        ok("全部元件与按钮都有悬浮说明", "%d 个位置" % len(targets))


def play_run_ui(game):
    print("\n--- 运行界面：滑块调速/暂停/停止/Esc ---")
    game.open_level(0, code="c12:6f3;c12:7f3;c12:8f3;")
    game.malevo = None
    key(game, pygame.K_r)
    wait_for(game, RunState, 20)
    if not isinstance(game.state, RunState):
        return bug("R 之后没进运行界面", type(game.state).__name__)
    key(game, pygame.K_3)
    if game.state.slider.scale < 3.5:
        bug("按 3 没切成 4 倍速", game.state.slider.scale)
    key(game, pygame.K_1)
    if abs(game.state.slider.scale - 1) > 0.01:
        bug("按 1 没切成 1 倍速", game.state.slider.scale)
    # 点滑块条最右端 → 原版 timescales 最高档 50x
    click(game, 30 + 45 - 4, 225)
    if game.state.slider.scale < 20:
        bug("拖到最右没上高速", game.state.slider.scale)
    # 拖到最左 → timeScale 0，机器冻结（原版的暂停）
    drag = game.state.slider
    drag.slider_x = 4
    before = game.state.runner.age
    tick(game, 0.5)
    if game.state.runner.age != before:
        bug("滑块最左（0x）机器没有暂停",
            "%s -> %s" % (before, game.state.runner.age))
    else:
        ok("滑块拖到最左 = 暂停，机器不动")
    key(game, pygame.K_ESCAPE)
    if not isinstance(game.state, BuildState):
        bug("运行中按 Esc 没回盘面", type(game.state).__name__)
    elif game.board.parts_used() != 3:
        bug("Esc 回盘面后机器丢了", game.board.parts_used())
    else:
        ok("运行中 Esc 回盘面，机器还在")


def play_held_controls(game):
    print("\n--- 手里拿着件：W/S 设朝向、箭头按钮能转、鼠标下有预览 ---")
    game.save.unlocked[0] = 1
    game.open_level(0, code="")
    key(game, pygame.K_1)                   # 拿传送带
    key(game, pygame.K_s)                   # 朝下
    if game.state.facing != 3:
        bug("按 S 没把手里带子设成朝下", game.state.facing)
    else:
        ok("按 S 手里带子朝下")
    key(game, pygame.K_w)
    if game.state.facing != 1:
        bug("按 W 没设成朝上", game.state.facing)
    else:
        ok("按 W 手里带子朝上")

    # 手持件点右侧四个按钮（原版 UIClick → selectedButton.rotateCW/flip）。
    # 列位置：CW 56 / CCW 80 / H 104 / V 128（4x4 一格 24 的节距，undo 仍在 160）
    key(game, pygame.K_a)
    click(game, 87, 64)                     # CW (79,56)：左 → 上
    if game.state.facing != 1:
        bug("手持件点 CW 按钮没转", game.state.facing)
    else:
        ok("手持件点 CW 按钮能转")
    click(game, 87, 88)                     # CCW (79,80)：上 → 左
    if game.state.facing != 0:
        bug("手持件点 CCW 按钮没转", game.state.facing)
    else:
        ok("手持件点 CCW 按钮能转")
    click(game, 87, 112)                    # H (79,104)：左 → 右
    if game.state.facing != 2:
        bug("手持件点 H 按钮没反向", game.state.facing)
    else:
        ok("手持件点 H 按钮能反向")
    click(game, 87, 136)                    # V (79,128)：朝右的带子竖直翻不动（上下对称）
    if game.state.facing != 2:
        bug("手持件点 V 按钮不该把带子转 180°", game.state.facing)
    else:
        ok("手持件点 V 按钮不动带子的朝向")

    # 鼠标下要有半透明的件预览（原版 mouse.cursor = component）
    key(game, pygame.K_s)
    game.mouse = cell(12, 6)
    game.frame = 10
    game.state.draw(game.canvas)
    with_ghost = [game.canvas.get_at((12 * 16 + i, 6 * 16 + j))[:3]
                  for i in range(16) for j in range(16)]
    game.state.tool = None
    game.state.draw(game.canvas)
    without = [game.canvas.get_at((12 * 16 + i, 6 * 16 + j))[:3]
               for i in range(16) for j in range(16)]
    if with_ghost == without:
        bug("手持件没有跟着鼠标的预览，看不出当前朝向")
    else:
        ok("手持件在鼠标格里有半透明预览")

    # 大小写/Shift/Caps Lock 不该影响键位（SDL 在这时会给出大写键值 65..90）
    for ch, want in (("w", UP), ("a", LEFT), ("s", DOWN), ("d", RIGHT)):
        game.state.facing = 9
        game.state.handle(pygame.event.Event(
            pygame.KEYDOWN, {"key": ord(ch.upper()), "unicode": ch.upper(),
                             "scancode": getattr(pygame, "KSCAN_" + ch.upper()),
                             "mod": pygame.KMOD_SHIFT}))
        if game.state.facing != want:
            bug("大写 %s 没生效" % ch.upper(), game.state.facing)
    else:
        ok("大写 WASD（Shift/Caps）照样能设朝向")


def play_wasd_hint(game):
    print("\n--- 第 1/2 关的 WASD 键帽提示 ---")

    def w_region(g):
        # W 键帽在鼠标正上方 20px：中心 (200,84)，18×18 键帽；这块不与鼠标格重叠
        return [g.canvas.get_at((px, py))[:3]
                for px in range(191, 210) for py in range(75, 94)]

    game.save.unlocked[0] = 1
    game.open_level(0, code="")
    key(game, pygame.K_1)
    game.mouse = cell(12, 6)
    game.frame = 10
    game.state.draw(game.canvas)
    with_hint = w_region(game)
    game.state.tool = None
    game.state.draw(game.canvas)
    without = w_region(game)
    diff = sum(1 for a, b in zip(with_hint, without) if a != b)
    if diff < 50:
        bug("第 1 关手持件时鼠标上方没有 W 键帽", "%d 个像素变化" % diff)
    else:
        ok("第 1 关有 WASD 键帽提示", "%d 个像素变化" % diff)

    # 第 3 关以后不再出现（原版只给 PROTO1/PROTO2）
    game.open_level(2, code="")
    key(game, pygame.K_1)
    game.mouse = cell(12, 6)
    game.state.draw(game.canvas)
    with_hint = w_region(game)
    game.state.tool = None
    game.state.draw(game.canvas)
    without = w_region(game)
    diff = sum(1 for a, b in zip(with_hint, without) if a != b)
    if diff >= 50:
        bug("第 3 关不该再有 WASD 键帽", "%d 个像素变化" % diff)
    else:
        ok("第 3 关不再显示 WASD 键帽")


def play_wasd_poll(game):
    """输入法/焦点吞掉 KEYDOWN 时，WASD 还得能用（原版是轮询物理键）。"""
    print("\n--- WASD 轮询兜底（一个 KEYDOWN 都不发） ---")
    from manufactoria import keys as keys_mod

    game.open_level(0, code="")
    key(game, pygame.K_1)                   # 手里拿着传送带
    if game.state.tool is not Belt:
        return bug("数字 1 没拿到传送带", game.state.tool)

    real_held = keys_mod.held
    try:
        for name, face in (("w", UP), ("d", RIGHT), ("s", DOWN), ("a", LEFT)):
            keys_mod.held = lambda ch, _n=name: ch == _n
            tick(game, 0.1)                 # 一帧就够了，但多跑几帧验幂等
            if game.state.facing != face:
                bug("只按键不产生事件时 %s 没改朝向" % name.upper(), game.state.facing)
                break
        else:
            ok("不发 KEYDOWN 也能用 WASD 定朝向")

        # 按住不放不能越转越歪（朝向是赋值，不是累加）
        keys_mod.held = lambda ch: ch == "a"
        tick(game, 0.5)
        if game.state.facing != LEFT:
            bug("按住 A 半秒后朝向不是左（累加了？）", game.state.facing)
        else:
            ok("按住不放不会累积旋转")
    finally:
        keys_mod.held = real_held
    game.state.tool = None


def play_select_transform(game):
    print("\n--- 选中元件后旋转/翻转（选择工具要第 2 关通关才给） ---")
    # 模拟「第 2 关已通关」的存档
    game.save.unlocked[0] = 2
    game.save.unlocked[1] = 2
    game.open_level(9, code="")             # Robostilts! 满工具档，9x9
    game.state.tool = None
    place(game, 10, 4, pygame.K_1, pygame.K_a)      # 朝左的带子
    if game.board.get(10, 4) is None:
        return bug("带子没放上")

    # 点工具格里的选择工具（(29,76) 那格）——进盘面默认就是它，这里再点一次是切换
    game.state.tool = "select"
    game.state.set_selection([])
    if game.state.tool != "select":
        return bug("点选择工具没选中它", game.state.tool)
    click(game, *cell(10, 4))               # 点元件 = 选中
    if game.state.selected != (10, 4):
        return bug("选择工具点元件没选中", game.state.selected)
    ok("选择工具能选中元件")

    # H：水平镜像（原版 SelectTool.flip → hmirror），朝左的带子应该翻成朝右
    key(game, pygame.K_h)
    if game.board.get(10, 4).facing != 2:
        bug("选中后按 H 没翻转（朝左应翻成朝右）", game.board.get(10, 4).facing)
    else:
        ok("H 翻转选中件")
    # V：竖直镜像，朝右的带子上下对称、朝向不变
    key(game, pygame.K_v)
    if game.board.get(10, 4).facing != 2:
        bug("朝右的带子按 V 不该变朝向", game.board.get(10, 4).facing)
    else:
        ok("V 不会把左右朝向的带子转过头")
    # 空格不再翻转（翻转已经搬到 H/V）
    key(game, pygame.K_SPACE)
    if game.board.get(10, 4).facing != 2:
        bug("空格不该再翻转选中件", game.board.get(10, 4).facing)
    else:
        ok("空格不再翻转")

    # A/W/S/D：和手里拿着件时一样是**绝对朝向**（W 朝上、A 朝左、S 朝下、D 朝右）
    key(game, pygame.K_w)
    if game.board.get(10, 4).facing != 1:
        bug("选中后按 W 没朝上", game.board.get(10, 4).facing)
    else:
        ok("W 让选中件朝上")
    key(game, pygame.K_a)
    if game.board.get(10, 4).facing != 0:
        bug("选中后按 A 没朝左", game.board.get(10, 4).facing)
    else:
        ok("A 让选中件朝左")
    key(game, pygame.K_s)
    if game.board.get(10, 4).facing != 3:
        bug("选中后按 S 没朝下", game.board.get(10, 4).facing)
    else:
        ok("S 让选中件朝下")
    key(game, pygame.K_d)
    if game.board.get(10, 4).facing != 2:
        bug("选中后按 D 没朝右", game.board.get(10, 4).facing)
    else:
        ok("D 让选中件朝右")
    # 方向键同理
    key(game, pygame.K_LEFT)
    if game.board.get(10, 4).facing != 0:
        bug("选中后按 ← 没朝左", game.board.get(10, 4).facing)
    else:
        ok("← 让选中件朝左")
    key(game, pygame.K_d)
    # Q/E 是相对旋转，和右侧按钮一致（E = 顺时针）
    key(game, pygame.K_e)
    if game.board.get(10, 4).facing != 3:
        bug("选中后按 E 没顺时针转", game.board.get(10, 4).facing)
    else:
        ok("E 顺时针转选中件")

    # 右侧四个按钮：CW / CCW / H / V（两行转向在上、两行镜像在下）
    key(game, pygame.K_q)                   # 先回到 2
    click(game, 87, 64)                     # CW (79,56)
    if game.board.get(10, 4).facing != 3:
        bug("CW 按钮没转选中件", game.board.get(10, 4).facing)
    else:
        ok("CW 按钮转选中件")
    click(game, 87, 88)                     # CCW (79,80)
    if game.board.get(10, 4).facing != 2:
        bug("CCW 按钮没转选中件", game.board.get(10, 4).facing)
    else:
        ok("CCW 按钮转选中件")
    click(game, 87, 112)                    # H (79,104)
    if game.board.get(10, 4).facing != 0:
        bug("H 按钮没翻选中件（朝右应翻成朝左）", game.board.get(10, 4).facing)
    else:
        ok("H 按钮翻选中件")
    click(game, 87, 136)                    # V (79,128)
    if game.board.get(10, 4).facing != 0:
        bug("V 按钮不该把朝左的带子转成别的朝向", game.board.get(10, 4).facing)
    else:
        ok("V 按钮不动左右朝向的带子")

    # 朝上的带子 H 不变（原版 hmirror 只动左右朝向），V 才翻成朝下
    game.open_level(9, code="c10:4f1;")
    game.state.tool = "select"          # 进盘面默认就是选择工具（再点一次是切换掉）
    click(game, *cell(10, 4))
    key(game, pygame.K_h)
    if game.board.get(10, 4).facing != 1:
        bug("朝上的带子按 H 不该变朝向", game.board.get(10, 4).facing)
    else:
        ok("上下朝向的件按 H 不镜像（与原版 hmirror 一致）")
    key(game, pygame.K_v)
    if game.board.get(10, 4).facing != 3:
        bug("朝上的带子按 V 没翻成朝下", game.board.get(10, 4).facing)
    else:
        ok("V 把朝上的带子翻成朝下")

    # 分支器：H 切镜像，V 切镜像 + 转 180°
    game.open_level(9, code="p10:4f2;")
    game.state.tool = "select" 
    click(game, *cell(10, 4))
    before = (game.board.get(10, 4).flip, game.board.get(10, 4).facing)
    key(game, pygame.K_h)
    after = (game.board.get(10, 4).flip, game.board.get(10, 4).facing)
    # 原版 hmirror：镜像位取反，偶数朝向再 +2（朝右 f2 镜像后要写成朝左 f0）
    want = (not before[0], (before[1] + 2) % 4 if before[1] % 2 == 0 else before[1])
    if after != want:
        bug("分支器按 H 没切镜像", after)
    else:
        ok("分支器 H 切镜像", "%s → %s" % (before, after))
    # V∘H 等于 180° 旋转（竖直镜像 = 水平镜像再转 180°）：朝向 +2、镜像位不变
    key(game, pygame.K_v)
    after2 = (game.board.get(10, 4).flip, game.board.get(10, 4).facing)
    if after2 != (before[0], (before[1] + 2) % 4):
        bug("V∘H 不等于 180° 旋转", (before, after, after2))
    else:
        ok("V∘H = 转 180°", "%s → %s → %s" % (before, after, after2))
    key(game, pygame.K_v)                   # 再按一次 V 回到 H 之后的样子
    if (game.board.get(10, 4).flip, game.board.get(10, 4).facing) != after:
        bug("按两次 V 没回到原样", game.board.get(10, 4).facing)
    else:
        ok("两次 V 回到原样")

    # 手里拿着件时：H 反向（原版 BuildButton.flip），V 只对分支器额外转 180°
    game.open_level(9, code="")
    key(game, pygame.K_1)
    key(game, pygame.K_a)
    key(game, pygame.K_h)
    if game.state.facing != 2:
        bug("手里的带子按 H 没反向", game.state.facing)
    else:
        ok("手里的件按 H 反向")

    # 选中高亮不能把元件盖住（原版是 0x80808080 的半透明灰罩）
    game.open_level(9, code="c10:4f0;")
    game.state.tool = "select" 
    click(game, *cell(10, 4))
    game.state.draw(game.canvas)
    white = 0
    for px in range(10 * 16, 11 * 16):
        for py in range(4 * 16, 5 * 16):
            if game.canvas.get_at((px, py))[:3] == (255, 255, 255):
                white += 1
    if white > 128:
        bug("选中格被白块盖住，看不出元件朝向", "%d/256 纯白像素" % white)
    else:
        ok("选中高亮是半透明罩，元件仍可见", "%d/256 纯白像素" % white)


def play_select_move(game):
    print("\n--- 进盘面默认选择工具 / 拖放 / 框选整组平移 ---")
    game.save.unlocked[0] = 2
    game.save.unlocked[1] = 2
    game.open_level(9, code="c10:4f1;c13:3f2;c14:3f2;")
    if game.state.tool != "select":
        bug("第 2 关通关后进盘面没默认拿起选择工具", game.state.tool)
    else:
        ok("进盘面默认拿着选择工具")

    # 刚进盘面随手点一下盘面 = 选中，不该删
    click(game, *cell(10, 4))
    up(game, *cell(10, 4))
    if game.board.get(10, 4) is None:
        bug("默认进来点一下盘面就把元件删了", game.board.dump())
    else:
        ok("默认进来点盘面只是选中", game.state.selected)

    # 拖到空格：整件搬过去
    click(game, *cell(10, 4))
    move(game, *cell(10, 5))
    move(game, *cell(11, 5))
    up(game, *cell(11, 5))
    if game.board.get(11, 5) is None or game.board.get(10, 4) is not None:
        bug("拖动没把元件搬到空格", game.board.dump())
    else:
        ok("选中后拖到空格能搬走")

    # 拖到被占的格：松手要回原位
    click(game, *cell(11, 5))
    move(game, *cell(13, 3))
    up(game, *cell(13, 3))
    if game.board.get(11, 5) is None or game.board.get(13, 3) is None:
        bug("拖到被占的格没回原位", game.board.dump())
    else:
        ok("拖到被占的格整体回原位")

    # 框选右边两件，一起往下一格
    click(game, *cell(13, 5))               # 按在空格 → 拉框
    move(game, *cell(13, 4))
    move(game, *cell(14, 3))
    up(game, *cell(14, 3))
    if sorted(game.state.sel) != [(13, 3), (14, 3)]:
        bug("框选没选中框里的两件", game.state.sel)
    else:
        ok("框选选中两件")
    click(game, *cell(13, 3))
    move(game, *cell(13, 4))
    up(game, *cell(13, 4))
    if game.board.get(13, 4) is None or game.board.get(14, 4) is None \
            or game.board.get(13, 3) is not None or game.board.get(14, 3) is not None:
        bug("整组平移没搬走", game.board.dump())
    else:
        ok("框选整组能一起平移", game.state.sel)

    # 整组平移只要有一格放不下就整体不动
    place(game, 12, 4, pygame.K_1, pygame.K_d)      # 左边挡一节带子
    game.state.tool = "select"
    game.state.set_selection([(13, 4), (14, 4)])
    before = game.board.dump()
    click(game, *cell(13, 4))
    move(game, *cell(12, 4))
    up(game, *cell(12, 4))
    if game.board.dump() != before or sorted(game.state.sel) != [(13, 4), (14, 4)]:
        bug("有一格挡住时整组平移没整体回原位", game.board.dump())
    else:
        ok("整组里只要有一格放不下就整体不动")


def play_tool_toggle(game):
    print("\n--- 工具切换不再掉进删除模式 / 选择工具能切空手 / 本关没有的元件藏起来 ---")
    game.save.unlocked[0] = 2
    game.save.unlocked[1] = 2
    game.open_level(9, code="")
    game.state.tool = "select"
    click(game, 38, 85)                     # 再点一次选择工具 = 空手态（绝不是删除模式）
    if game.state.tool == "select":
        bug("再点选择工具没进空手态", game.state.tool)
    elif game.state.tool is None:
        bug("再点选择工具掉进了删除模式", game.state.tool)
    else:
        ok("再点选择工具进空手态", game.state.tool)
    click(game, 38, 85)                     # 再点一次回到选择态
    if game.state.tool != "select":
        bug("再点一次没回到选择态", game.state.tool)
    else:
        ok("再点一次回到选择态")
    game.state.tool = None
    key(game, pygame.K_1)                   # 拿起带子
    key(game, pygame.K_1)                   # 再按一次
    if game.state.tool != "select":
        bug("再按一次元件键没回选择模式", game.state.tool)
    else:
        ok("再按一次元件键回选择模式")
    game.state.tool = "select"
    key(game, pygame.K_3)                   # 垃圾仍是显式删除模式
    if game.state.tool is not None:
        bug("按 3 没进垃圾（删除）模式", game.state.tool)
    else:
        ok("按 3 进垃圾（删除）模式")
    game.state.tool = Belt
    click(game, 5, 500)                     # 点盘面外面 = 放下手里的件
    if game.state.tool != "select":
        bug("点盘面外面没回选择模式", game.state.tool)
    else:
        ok("点盘面外面回选择模式")

    # 第 1 关只有传送带：其余格子连同数字键帽都该是空白背景
    game.save.unlocked[0] = 1
    game.open_level(0, code="")
    game.state.draw(game.canvas)
    bg = game.canvas.get_at((25, 14))[:3]
    blank = [game.canvas.get_at(p)[:3] for p in ((10, 14), (10, 50), (37, 14), (63, 50))]
    if any(c != bg for c in blank):
        bug("第 1 关还画着本关没有的元件格", blank)
    else:
        ok("第 1 关只留可用的工具格", "背景 %s" % (bg,))
    if game.canvas.get_at((10, 86))[:3] == bg:
        bug("连传送带那格也被藏了")
    else:
        ok("传送带那格还在")


def play_window(game):
    print("\n--- 窗口缩放：长宽比锁定（横纵联动）+ 鼠标换算 + 恢复默认尺寸 ---")
    game.screen = pygame.Surface((960, 720))
    game.raw_size = (960, 720)
    game.layout()
    if tuple(game.fit_size((1100, 720))) != (1100, 825) \
            or tuple(game.fit_size((900, 720))) != (900, 675):
        bug("横向拉伸/压缩没有带动高度",
            (game.fit_size((1100, 720)), game.fit_size((900, 720))))
    else:
        ok("横向拉动时高度跟着联动（1100 宽→825 高；900 宽→675 高）")
    game.raw_size = (960, 720)
    if tuple(game.fit_size((960, 900))) != (1200, 900) \
            or tuple(game.fit_size((960, 600))) != (800, 600):
        bug("纵向拉伸/压缩没有带动宽度",
            (game.fit_size((960, 900)), game.fit_size((960, 600))))
    else:
        ok("纵向拉动时宽度跟着联动（900 高→1200 宽；600 高→800 宽）")
    # Windows 拖动时会把没拖的那一边按旧值报回来：连续纵向拖动必须一直跟着走
    game.raw_size = (960, 800)
    if tuple(game.fit_size((960, 820))) != (1093, 820) \
            or tuple(game.fit_size((960, 860))) != (1147, 860):
        bug("连续纵向拖动时宽度没持续联动",
            (game.fit_size((960, 820)), game.fit_size((960, 860))))
    else:
        ok("连续纵向拖动，宽度每帧都跟着重算")
    game.raw_size = (960, 860)
    game.screen = pygame.Surface((1147, 860))
    if game.fit_size((960, 860)) != (1147, 860):
        bug("重复同一个尺寸事件会被算歪", game.fit_size((960, 860)))
    else:
        ok("重复的同一尺寸事件不动窗口（不会自己抖）")
    game.screen = pygame.Surface((1200, 900))
    game.raw_size = (1200, 900)
    game.layout()
    if tuple(game.screen.get_size()) != (1200, 900) or tuple(game.view) != (0, 0, 1200, 900) \
            or abs(game.scale - 3.75) > 1e-6:
        bug("缩放后视口没铺满",
            (game.screen.get_size(), tuple(game.view), round(game.scale, 3)))
    else:
        ok("缩放后画面铺满窗口，没有黑边")
    if game.to_logical((600, 450)) != (160, 120):
        bug("鼠标换算不对", game.to_logical((600, 450)))
    else:
        ok("鼠标按视口换算回逻辑坐标")
    game.reset_window()
    if game.screen.get_size() != game.default_size \
            or abs(game.scale - game.default_size[0] / 320.0) > 1e-6:
        bug("恢复默认窗口尺寸没回到默认大小", (game.screen.get_size(), game.scale))
    else:
        ok("恢复默认窗口尺寸", game.screen.get_size())

    # Windows 上真正干活的是 WM_SIZING 钩子：拖哪条边就夹哪条边（含边框修正）
    if fit_aspect_rect(WMSZ["right"], (0, 0, 1000, 600)) != (0, 0, 1000, 750) \
            or fit_aspect_rect(WMSZ["bottom"], (0, 0, 800, 800)) != (0, 0, 1067, 800):
        bug("WM_SIZING 夹取：拖边时另一边没跟上",
            (fit_aspect_rect(WMSZ["right"], (0, 0, 1000, 600)),
             fit_aspect_rect(WMSZ["bottom"], (0, 0, 800, 800))))
    else:
        ok("拖右边→高度跟到 750；拖下边→宽度跟到 1067")
    if fit_aspect_rect(WMSZ["left"], (100, 0, 1100, 600)) != (100, 0, 1100, 750) \
            or fit_aspect_rect(WMSZ["top"], (0, 100, 800, 900)) != (0, 100, 1067, 900):
        bug("WM_SIZING 夹取：拖左边/上边时另一边被带跑了",
            (fit_aspect_rect(WMSZ["left"], (100, 0, 1100, 600)),
             fit_aspect_rect(WMSZ["top"], (0, 100, 800, 900))))
    else:
        ok("拖左边/上边时，没拖的那条边原地不动")
    if fit_aspect_rect(WMSZ["right"], (0, 0, 1016, 639), (16, 39)) != (0, 0, 1016, 789):
        bug("WM_SIZING 夹取没扣掉边框/标题栏",
            fit_aspect_rect(WMSZ["right"], (0, 0, 1016, 639), (16, 39)))
    else:
        ok("夹的是客户区 4:3，边框标题栏尺寸已算进去")


def play_select_rotate(game):
    print("\n--- 多选：WASD 不各自转向，Q/E 整组刚体转 90°，落不下就整组退回 ---")
    game.save.unlocked[0] = 2
    game.save.unlocked[1] = 2
    game.open_level(9, code="c10:4f1;c11:4f1;c10:5f1;")      # L 形三件，都朝上
    st = game.state
    st.tool = "select"
    st.set_selection([(10, 4), (11, 4), (10, 5)])
    key(game, pygame.K_w)                      # 多选时 WASD 该完全没反应
    if any(game.board.cells[c].facing != 1 for c in ((10, 4), (11, 4), (10, 5))):
        bug("多选按 W 把件各自转向了", {c: game.board.cells[c].facing for c in game.board.cells})
    else:
        ok("多选时 WASD 不碰元件")

    key(game, pygame.K_e)                      # 整组顺时针 90°
    cells = sorted(c for c, _t in st.sel_carry or ())
    if cells != [(10, 4), (11, 4), (11, 5)]:
        bug("Q/E 没把整组顺时针转 90°", cells)
    else:
        ok("E 把 L 形整组转了 90°", cells)
    if any(t.facing != 2 for _c, t in st.sel_carry):
        bug("转整组时朝向没跟着转", [t.facing for _c, t in st.sel_carry])
    else:
        ok("整组转向时每件的朝向一起转")
    click(game, 300, 200)                      # 点盘面外 = 取消选择，落下
    up(game, 300, 200)
    if sorted(game.board.cells) != [(10, 4), (11, 4), (11, 5), (12, 3), (12, 11)]:
        bug("取消选择时整组没落盘", sorted(game.board.cells))
    else:
        ok("取消选择时整组落盘")

    # 转完压到别的件：允许暂时重叠，取消选择时整组退回原位
    game.open_level(9, code="c10:6f2;c11:6f2;c11:5f0;")
    st = game.state
    st.tool = "select"
    st.set_selection([(10, 6), (11, 6)])
    key(game, pygame.K_e)                      # 绕相邻格中心转成竖的，正好压到 (11,5) 那件
    if not st.sel_carry or st.carry_ok():
        bug("转过之后压到别的件却没标成放不下", st.sel_carry)
    else:
        ok("重叠时算放不下（还允许先这么摆着）")
    click(game, 300, 200)
    up(game, 300, 200)
    if game.board.get(10, 6) is None or game.board.get(11, 6) is None:
        bug("放不下时没退回原位", sorted(game.board.cells))
    else:
        ok("放不下时整组退回转之前的位置")
    if [game.board.cells[c].facing for c in ((10, 6), (11, 6))] != [2, 2]:
        bug("退回原位了但朝向还是转过的",
            {c: game.board.cells[c].facing for c in ((10, 6), (11, 6))})
    else:
        ok("退回时朝向也一起还原（不是转了 90° 的样子）")


def play_ctrl_select(game):
    print("\n--- Ctrl+左键：加减单个元件 / Ctrl 拉框加减多选 / 有冲突时不许动 ---")
    game.save.unlocked[0] = 2
    game.save.unlocked[1] = 2
    game.open_level(9, code="c10:4f1;c11:4f1;c12:4f1;")
    st = game.state
    st.tool = "select"
    cx = lambda c: (c[0] * 16 + 8, c[1] * 16 + 8)

    old_mods = pygame.key.get_mods
    pygame.key.get_mods = lambda: pygame.KMOD_CTRL
    try:
        st.set_selection([(10, 4)])
        click(game, *cx((11, 4)))
        up(game, *cx((11, 4)))
        if sorted(st.sel) != [(10, 4), (11, 4)]:
            bug("Ctrl 点没选中的件没加成多选", st.sel)
        else:
            ok("Ctrl+点：在已有选区上加进一个")

        click(game, *cx((10, 4)))
        up(game, *cx((10, 4)))
        if st.sel != [(11, 4)]:
            bug("Ctrl 点已选中的件没反选掉", st.sel)
        else:
            ok("Ctrl+点：已选中的反选掉")

        click(game, *cx((11, 4)))
        move(game, *cx((12, 4)))
        up(game, *cx((12, 4)))
        if sorted(st.sel) != [(12, 4)]:
            bug("Ctrl 拉框没按「反选已选/选中未选」算", st.sel)
        else:
            ok("Ctrl 拉框：框内已选的反掉、没选的加上")

        # 整组刚体转过、压着别的件（carry_ok 为假）时，Ctrl 操作一律不生效
        game.open_level(9, code="c10:6f2;c11:6f2;c11:5f0;")
        st = game.state
        st.tool = "select"
        st.set_selection([(10, 6), (11, 6)])
        key(game, pygame.K_e)                  # 绕相邻格中心转成竖的，压到 (11,5)
        before = list(st.sel)
        click(game, *cx((11, 5)))
        up(game, *cx((11, 5)))
        if st.sel != before or st.sel_carry is None:
            bug("有重叠冲突时 Ctrl 选还生效了", (before, st.sel, st.sel_carry is None))
        else:
            ok("有重叠冲突时 Ctrl 选完全不生效（先解决冲突）")
    finally:
        pygame.key.get_mods = old_mods


def play_undo_redo(game):
    print("\n--- undo / redo：进关状态为底、一笔拖放算一步、多选整段算一步 ---")
    game.save.unlocked[0] = 2
    game.save.unlocked[1] = 2
    game.open_level(0, code="")
    st = game.state
    base = game.board.dump()
    st.tool = Belt

    click(game, 12 * 16 + 8, 6 * 16 + 8)       # 按住往下拖，一笔放 3 节带子
    move(game, 12 * 16 + 8, 7 * 16 + 8)
    move(game, 12 * 16 + 8, 8 * 16 + 8)
    up(game, 12 * 16 + 8, 8 * 16 + 8)
    if game.board.parts_used() != 3:
        return bug("拖放没放上 3 节", game.board.parts_used())
    click(game, 87, 168)                       # 旋转列正下方的 undo 按钮
    up(game, 87, 168)
    if game.board.parts_used() != 0:
        bug("undo 按钮没生效", game.board.parts_used())
    else:
        ok("undo 按钮（CW/Flip/CCW 下面那个）能点")
    click(game, 87, 192)                       # redo 按钮
    up(game, 87, 192)
    if game.board.parts_used() != 3:
        bug("redo 按钮没生效", game.board.parts_used())
    else:
        ok("redo 按钮能点")

    st.do_undo()
    if game.board.parts_used() != 0:
        bug("一笔拖放没算成一步", game.board.parts_used())
    else:
        ok("一次拖动放的 3 节带子 = 一步，undo 全回去了")
    st.do_undo()
    if game.board.parts_used() != 0 or game.board.dump() != base:
        bug("undo 到底了还在动", game.board.parts_used())
    else:
        ok("一直 undo 到底 = 刚进关卡时的状态")
    st.do_redo()
    if game.board.parts_used() != 3:
        bug("redo 没把 3 节带子放回来", game.board.parts_used())
    else:
        ok("redo 把上一步恢复回来")

    # 多选：选择→刚体转→取消选择 只算一步；选区里按 undo 自动退出选择再退
    game.open_level(9, code="c10:4f1;c11:4f1;c10:5f1;")
    st = game.state
    st.tool = "select"
    before = game.board.dump()
    st.set_selection([(10, 4), (11, 4), (10, 5)])
    key(game, pygame.K_e)                      # 整组转 90°
    if not st.selecting() or not st.can_undo():
        bug("选择状态下 undo 该是亮的（按下去自动退出选择）",
            (st.selecting(), st.can_undo()))
    else:
        ok("选择状态下 undo 亮着，按下去自动退出选择")
    st.do_undo()
    if st.selecting():
        bug("选区里 do_undo 没退出选区", st.sel)
    else:
        ok("do_undo 顺手退出了选区")
    if game.board.dump() != before:
        bug("选区里按 undo 没回到选择之前", (before, game.board.dump()))
    else:
        ok("选区里按 undo = 先退出选择再退一步，回到选之前")
    st.do_redo()
    after = game.board.dump()
    if after == before:
        return bug("整组转完和转之前一样？", after)
    ok("redo 把整组转过的局面恢复回来")


def play_bonus_hidden(game):
    print("\n--- 隐藏关：主线没全通之前菜单上不出现 ---")
    from manufactoria.levels import BONUS_OFFSET, MAIN_COUNT
    save = game.save
    keep = list(save.unlocked)
    try:
        save.unlocked = [0] * len(LEVELS)
        save.unlocked[0] = 1
        game.set_state(MenuState(game))
        shown = {i for i, _ in game.state.levels}
        if any(i >= BONUS_OFFSET for i in shown):
            bug("刚开局菜单上就有隐藏关", sorted(i for i in shown if i >= BONUS_OFFSET))
        elif len(shown) != 28:
            bug("主线关卡数不对", len(shown))
        else:
            ok("刚开局只显示主线的 %d 关，隐藏关一个都不露" % len(shown))

        # 只打死主线最后一关之前的所有关（Engineers! 还没通）
        for lv in LEVELS[:MAIN_COUNT]:
            if lv.name != "Engineers!":
                save.unlocked[lv.index] = 2
        save.update_unlocks()
        game.set_state(MenuState(game))
        shown = {i for i, _ in game.state.levels}
        if any(i >= BONUS_OFFSET for i in shown):
            bug("Engineers! 没通隐藏关就出来了", sorted(i for i in shown if i >= BONUS_OFFSET))
        else:
            ok("主线差最后一关时隐藏关仍不出现")

        for lv in LEVELS[:MAIN_COUNT]:
            save.unlocked[lv.index] = 2
        save.update_unlocks()
        game.set_state(MenuState(game))
        shown = {i for i, _ in game.state.levels}
        bonus = sorted(i for i in shown if i >= BONUS_OFFSET)
        if bonus != [BONUS_OFFSET, BONUS_OFFSET + 1, BONUS_OFFSET + 2]:
            bug("主线全通后三个隐藏关没出来", bonus)
        else:
            ok("主线全通 → Seraphim/Ophanim/Metatron 一起出现在底下那排")

        # 点到隐藏关能进去（Seraphim 是 UNLOCKED，能开）
        game.save.unlocked[BONUS_OFFSET] = 1
        x, y = POSITIONS[BONUS_OFFSET]
        click(game, x + 9, y + 9)
        if getattr(game.state, "index", None) != BONUS_OFFSET:
            bug("隐藏关按钮点不进去", type(game.state).__name__)
        else:
            ok("Seraphim 解锁后能点进去")

        save.unlocked[BONUS_OFFSET + 1] = 1
        x, y = POSITIONS[BONUS_OFFSET + 1]
        game.set_state(MenuState(game))
        click(game, x + 9, y + 9)
        if getattr(game.state, "index", None) != BONUS_OFFSET + 1:
            bug("Ophanim 点不进去", type(game.state).__name__)
        else:
            ok("Ophanim 也能进")
    finally:
        save.unlocked = keep


def play_select_rigid(game):
    print("\n--- 整组刚性：Ctrl 追加选出来的怪形状，转 90° 不许变形/重叠 ---")

    def one(shape, name):
        game.save.unlocked[9] = 1
        code = "".join("c%d:%df1;" % (x, y) for x, y in shape)
        game.open_level(9, code=code)
        st = game.state
        st.tool = "select"
        for c in reversed(shape):                 # Ctrl 追加的先后顺序和盘面顺序无关
            st.toggle_selection_cells([c])
        if set(st.sel) != set(shape):
            return bug("Ctrl 没把元件都选上", sorted(st.sel))
        before = list(st.sel)
        st.rotate_selection(1)
        after = [c for c, _t in st.sel_carry]
        if len(set(after)) != len(after):
            return bug("%s 转完有元件重叠（不是刚体）" % name, after)
        # 任意两格的位移向量必须正好是被转过的那个（刚体的定义）
        for i in range(len(before)):
            for j in range(i + 1, len(before)):
                dx = before[i][0] - before[j][0]
                dy = before[i][1] - before[j][1]
                ex, ey = -dy, dx                   # 90° 顺时针（屏幕 y 朝下）
                gx = after[i][0] - after[j][0]
                gy = after[i][1] - after[j][1]
                if (gx, gy) != (ex, ey):
                    return bug("%s 相对位置变了" % name,
                               ((before[i], before[j]), (after[i], after[j]), (ex, ey)))
        # 转四次回到原形状与原位置（中心取整后不该漂）
        for _ in range(3):
            st.rotate_selection(1)
        back = [c for c, _t in st.sel_carry]
        if sorted(back) != sorted(shape):
            return bug("%s 转一圈没回到原位" % name, (sorted(shape), sorted(back)))
        st.settle_selection()
        landed = [c for c in shape if game.board.get(*c) is not None]
        if len(landed) != len(shape):
            return bug("%s 落盘丢了件" % name, (len(shape), len(landed)))
        ok("%s：转 90° 保持刚体、无重叠，转回原样后能落盘" % name)

    one([(10, 4), (11, 4), (12, 4), (10, 5)], "3x2 的 L（宽奇高偶，以前就是这种会散）")
    one([(10, 4), (11, 4), (10, 5), (11, 5), (12, 4)], "5 件的歪形状")
    one([(10, 4), (12, 6)], "两件斜对角")


def play_leave_keeps_machine(game):
    print("\n--- Esc 回主菜单再进关卡：机器该还在 ---")
    game.open_level(0, code="")
    place(game, 12, 6, pygame.K_1, pygame.K_s)
    place(game, 12, 7, pygame.K_1, pygame.K_s)
    if game.board.parts_used() != 2:
        return bug("两节带子没摆上", game.board.parts_used())
    key(game, pygame.K_ESCAPE)              # 直接按 Esc 走人（不点 Main Menu 按钮）
    if not isinstance(game.state, MenuState):
        return bug("盘面按 Esc 没回主菜单", type(game.state).__name__)
    click(game, *POSITIONS[0][:2])
    click(game, POSITIONS[0][0] + 9, POSITIONS[0][1] + 9)
    if not isinstance(game.state, BuildState):
        return bug("回不到第 1 关", type(game.state).__name__)
    if game.board.parts_used() != 2:
        bug("Esc 离开后机器丢了（没存档）", game.board.parts_used())
    else:
        ok("Esc 离开再回来机器还在")

    # 自动存档：在盘面待 16 秒应该写盘
    path = game.save.path
    before = open(path, encoding="utf-8").read()
    place(game, 12, 8, pygame.K_1, pygame.K_s)
    tick(game, 16.5)
    after = open(path, encoding="utf-8").read()
    if after == before:
        bug("盘面待了 16 秒也没自动存档")
    elif "c12:8" not in after:
        bug("自动存档没存上新摆的件")
    else:
        ok("盘面 15 秒自动存档")


def play_stale_malevo(game):
    print("\n--- 改了机器还重跑：恶意引擎要不要重扫 ---")
    game.open_level(0, code="c12:6f3;")     # 只有一节带子，肯定失败
    game.malevo = None
    key(game, pygame.K_r)
    wait_for(game, RunState, 20)
    wait_for(game, FailureState, 30)
    if not isinstance(game.state, FailureState):
        return bug("短机器居然没失败", type(game.state).__name__)
    stale = game.malevo
    key(game, pygame.K_ESCAPE)              # 回盘面
    place(game, 12, 7, pygame.K_1, pygame.K_s)
    place(game, 12, 8, pygame.K_1, pygame.K_s)
    if game.malevo is not None:
        bug("改完机器（回盘面后）恶意引擎的旧结果还留着，下次按 R 不会重扫", stale)
    else:
        ok("改完机器后恶意引擎结果已作废")
    key(game, pygame.K_r)
    if isinstance(game.state, MalevolenceState):
        ok("改完机器后按 R 会重新扫")
    elif isinstance(game.state, RunState):
        bug("改完机器后按 R 直接开跑，跳过了恶意引擎")


def play_toast(game):
    print("\n--- 空盘面按 R 的提示 ---")
    game.open_level(0, code="")
    key(game, pygame.K_r)
    if not game.toast:
        bug("空盘面按 R 没有任何提示")
        return
    ok("空盘面按 R 有提示", game.toast)
    tick(game, 4.0)
    if game.toast:
        bug("提示不会自己消失（toast 没设倒计时）", game.toast)
    else:
        ok("提示 4 秒后消失")


def play_save_load(game):
    print("\n--- 存档码：Save/Load 界面、分享串、Input 沙盒 ---")
    game.open_level(0, code="c12:6f3;c12:7f3;")
    click(game, 63, 122)                    # Save / Load (53,112)
    if not isinstance(game.state, SaveLoadState):
        bug("Save 按钮没进 Save/Load 界面", type(game.state).__name__)
        return
    want = "?lvl=1&code=" + game.board.dump()
    if game.state.text != want:
        bug("Save/Load 框里的分享串不对", (game.state.text, want))
    else:
        ok("Save/Load 框里是 ?lvl=1&code=... 分享串", game.state.text)

    # 点框只放光标（不再自动全选复制）；Ctrl+A 再 Ctrl+C 才复制
    click(game, 100, 30)
    if not game.state.box.focused or game.state.box.caret == len(game.state.text):
        bug("点框没有把光标放到点的地方", (game.state.box.focused, game.state.box.caret))
    else:
        ok("点框 = 把光标放在点的位置（不自动拷贝）", game.state.box.caret)
    key(game, pygame.K_a, mod=pygame.KMOD_CTRL)
    key(game, pygame.K_c, mod=pygame.KMOD_CTRL)
    if game.state.box.selected_text() != game.state.text:
        bug("Ctrl+A 没全选", game.state.box.selected_text()[:20])
    else:
        ok("Ctrl+A 全选、Ctrl+C 复制（没剪贴板就提示）")

    # 粘一个别人给的串：先全选再粘（否则就是插在光标处，标准输入框行为）
    game.clipboard_get = lambda: "?lvl=2&code=c11:6f3;c12:7f3;"
    key(game, pygame.K_a, mod=pygame.KMOD_CTRL)
    game.state.paste_in()
    if game.state.text != "?lvl=2&code=c11:6f3;c12:7f3;":
        bug("全选后粘贴没替换掉框里的内容", game.state.text)
    else:
        ok("全选后粘贴 = 整串替换")
    game.state.load_from()
    if not isinstance(game.state, BuildState) or game.state.index != 1:
        bug("载入串没切到第 2 关", type(game.state).__name__)
    elif game.board.parts_used() != 2:
        bug("载入串后盘面上的件数不对", game.board.parts_used())
    else:
        ok("载入串 → 第 2 关、2 个件", game.board.dump())
    del game.clipboard_get                      # 恢复真实剪贴板

    # 只有机器码、没有 lvl= 也能载
    game.open_level(0, code="")
    click(game, 63, 122)
    game.state.text = "c12:6f3;c12:7f3;"
    game.state.load_from()
    if game.board.parts_used() != 2:
        bug("没有 lvl= 的裸机器码载不进来", game.board.parts_used())
    else:
        ok("裸机器码（无 lvl=）也能载入")

    # 乱码 → "Malformed string!"
    game.open_level(0, code="")
    click(game, 63, 122)
    game.state.text = "hello there"
    game.state.load_from()
    if game.state.text != "Malformed string!":
        bug("乱码没有提示 Malformed string!", game.state.text)
    else:
        ok("乱码提示 Malformed string!")

    # 没解锁的关不许跳（原版 unlocked[level] 才切）
    game.save.unlocked = [0] * len(LEVELS)
    game.save.unlocked[0] = 1
    game.open_level(0, code="")
    click(game, 63, 122)
    game.state.text = "?lvl=9&code=c11:6f3;"
    game.state.load_from()
    if isinstance(game.state, SaveLoadState) and "not unlocked" in (game.toast or ""):
        ok("跳到没解锁的关会被挡住", game.toast)
    else:
        bug("居然跳进了没解锁的关", (type(game.state).__name__, game.toast))

    # 每关存历史：载入别人的码就成了这一关「最新那一版」（尚未通过），老解留在下面
    game.save.unlocked[0] = 2
    game.save.solutions[LEVELS[0].name] = [{"code": "c12:6f3;", "ok": True}]
    game.open_level(0, code="c12:6f3;")
    click(game, 63, 122)
    game.state.text = "c11:6f3;"
    game.state.load_from()
    from manufactoria import share
    hist = game.save.history(0)
    if (not hist or hist[0]["code"] != "?lvl=1&code=c11:6f3;" or hist[0]["ok"]):
        bug("载入的码没成为最新那一版（尚未通过）", hist)
    elif not (len(hist) > 1 and hist[1] == {"code": "?lvl=1&code=c12:6f3;", "ok": True}):
        bug("老的成功机器没留在历史里", hist)
    else:
        ok("载入的码是最新一版，老解留在历史里")
    game.open_level(0)
    if share.code_of(game.save.solution(0)) != "c11:6f3;":
        bug("再进这一关没装上最新那一版", game.save.solution(0))
    else:
        ok("再进这一关装上的是最新那一版")

    # 点 Load 按钮也能载（不是只有回车）；按钮挪到返回按钮右边了
    game.open_level(0, code="")
    click(game, 63, 122)
    game.state.text = "c12:6f3;"
    click(game, *(game.state.load_btn.center))
    if game.board.parts_used() != 1:
        bug("点 Load 按钮没载入", game.board.parts_used())
    else:
        ok("点 Load 按钮能载入")

    # 从主菜单进来（没有当前关卡）：粘一个带 lvl= 的串，能跳到那关
    game.save.unlocked = [0] * len(LEVELS)
    game.save.unlocked[0] = game.save.unlocked[1] = game.save.unlocked[2] = 2
    game.set_state(MenuState(game))
    click(game, 176, 60)                    # 顶部 "Load a level!"
    if not isinstance(game.state, SaveLoadState):
        bug("主菜单的 Load a level 没进存档界面", type(game.state).__name__)
    else:
        ok("主菜单有 Load a level 入口")
        game.state.text = "?lvl=3&code=c11:6f3;c11:7f3;c11:8f3;"
        click(game, *(game.state.load_btn.center))
        if isinstance(game.state, BuildState) and game.state.index == 2 \
                and game.board.parts_used() == 3:
            ok("主菜单粘串 → 直接进第 3 关，机器重建好了", game.board.dump())
        else:
            bug("主菜单粘串没进对关卡",
                (type(game.state).__name__, getattr(game.state, "index", None),
                 game.board.parts_used()))
        key(game, pygame.K_ESCAPE)

    # Input 沙盒
    game.save.unlocked[1] = 2                        # Input 按钮要 PROTO2 通关
    game.open_level(0, code="c12:6f3;c12:7f3;")
    click(game, 38, 122)                    # Input (28,112) → 原版 InputState
    if not isinstance(game.state, InputState):
        bug("Input 按钮没进自编输入界面", type(game.state).__name__)
        return
    if game.state.slider.scale != 0:
        bug("InputState 进来时滑块不在最左（原版是停着的）", game.state.slider.scale)
    else:
        ok("Input 进了自编输入界面，机器人先停着")
    # 按 1（蓝）两次 → 纸带两个蓝
    key(game, pygame.K_1)
    key(game, pygame.K_1)
    tape = game.state.runner.bot.tape.data
    if tape != [BLUE, BLUE]:
        bug("色按钮没把符号塞进纸带", tape)
    else:
        ok("热键 1 往纸带塞了两个蓝符号")
    key(game, pygame.K_5)                   # 灰 = 删掉尾部一个
    if len(game.state.runner.bot.tape.data) != 1:
        bug("灰色按钮没删掉符号", game.state.runner.bot.tape.data)
    else:
        ok("灰色按钮删掉纸带尾部符号")
    # 点右侧蓝色按钮本体（304,32 起，一档 30）
    click(game, 304 + 8, 32 + 30 + 8)       # 第二个：红
    if game.state.runner.bot.tape.data[-1:] != [RED]:
        bug("点红色按钮没塞红符号", game.state.runner.bot.tape.data)
    else:
        ok("点色按钮塞进红符号")
    # 拖滑块到最右 → 机器跑起来
    game.state.slider.slider_x = 40
    age = game.state.runner.age
    tick(game, 0.3)
    if game.state.runner.age <= age:
        bug("InputState 里滑块拉起来机器也不跑", game.state.runner.age)
    else:
        ok("InputState 里能调速让机器跑")
    st = game.state
    before_tape = list(st.runner.bot.tape.data)
    st.runner.age = 999.0
    scale_before = st.slider.scale
    click(game, 83, 225)                    # Reset 键 (73,215)
    st = game.state
    if not isinstance(st, InputState):
        bug("InputState 的 Reset 键不是「重跑」而是跳走了", type(st).__name__)
    elif st.runner.age > 0.5 or st.slider.scale != scale_before:
        bug("InputState 的 Reset 没把机器人送回入口 / 动了速度",
            (st.runner.age, st.slider.scale, scale_before))
    elif list(st.runner.bot.tape.data) != before_tape:
        bug("InputState 的 Reset 把没消耗完的输入串也吃掉了",
            (before_tape, list(st.runner.bot.tape.data)))
    else:
        ok("InputState 的 Reset 把机器人送回入口、保留剩余输入串、不动速度")
    # 机器人跑完（撞死/到达）之后，还能接着喂符号、机器人重新上线
    game.state.runner.done = True
    key(game, pygame.K_1)
    if game.state.runner.done or game.state.runner.bot.tape.data[-1:] != [BLUE]:
        bug("InputState 跑完以后再按键，机器人没重新上线",
            (game.state.runner.done, game.state.runner.bot.tape.data))
    else:
        ok("InputState 跑完还能继续输入，机器人重新上线")
    click(game, 15, 225)                    # 返回 (5,215)
    if not isinstance(game.state, BuildState):
        bug("InputState 的返回按钮回不去盘面", type(game.state).__name__)
    else:
        ok("InputState 的返回按钮回盘面")


def play_fail_buttons(game):
    print("\n--- 失败界面：只留左下角返回 + Re-run ---")
    game.save.unlocked[1] = 2                        # Re-run 要 PROTO2 通关
    game.open_level(0, code="c12:6f3;c12:8f3;")     # 缺一节，必然失败
    game.malevo = None
    key(game, pygame.K_r)
    wait_for(game, FailureState, 60)
    if not isinstance(game.state, FailureState):
        return bug("这台机器居然没失败", type(game.state).__name__)
    # Retry 已经取消，左下角只有并排的「返回 + Re-run」两个键，右边那块是空的
    surf = pygame.Surface((W, H)).convert()
    game.state.draw(ui.Canvas(surf, 1))     # 1 倍画布，坐标就是像素坐标
    hit = sum(1 for x in range(52, 76) for y in range(215, 236)
              if surf.get_at((x, y))[:3] != surf.get_at((60, 230))[:3])
    if hit >= 20:
        bug("Retry 按钮没删干净，左下角还有 %d 个像素" % hit)
    else:
        ok("失败页 Retry 按钮已取消", "%d 个像素" % hit)
    click(game, 63, 225)                    # 两个键右边是空的：不该跳走
    if not isinstance(game.state, FailureState):
        bug("点失败页空白处居然跳走了", type(game.state).__name__)
        return
    ok("点失败页空白处不再有任何反应")
    game.open_level(0, code="c12:6f3;c12:8f3;")
    game.malevo = None
    key(game, pygame.K_r)
    wait_for(game, FailureState, 60)
    if isinstance(game.state, FailureState):
        click(game, 39, 225)                # Re-run（左下角）
        if not isinstance(game.state, MalevolenceState) or True:
            if isinstance(game.state, (FailureState, BuildState)):
                bug("点 Re-run 没重跑", type(game.state).__name__)
            else:
                ok("点 Re-run 重跑机器", type(game.state).__name__)
    # Enter = Retry
    game.open_level(0, code="c12:6f3;c12:8f3;")
    game.malevo = None
    key(game, pygame.K_r)
    wait_for(game, FailureState, 60)
    if isinstance(game.state, FailureState):
        key(game, pygame.K_RETURN)
        if isinstance(game.state, BuildState):
            ok("失败界面按 Enter = Retry")
        else:
            bug("失败界面按 Enter 没回盘面", type(game.state).__name__)
    # 左下角返回键 (5,215) 要真能点
    game.open_level(0, code="c12:6f3;c12:8f3;")
    game.malevo = None
    key(game, pygame.K_r)
    wait_for(game, FailureState, 60)
    if isinstance(game.state, FailureState):
        click(game, 15, 225)                # 返回 (5,215)
        if isinstance(game.state, BuildState):
            ok("失败页左下角返回键回盘面")
        else:
            bug("失败页左下角返回键点不动", type(game.state).__name__)


def play_fail_labels(game):
    print("\n--- 失败页右栏「本该怎样」不能写反 ---")
    idx = [i for i, lv in enumerate(LEVELS) if lv.name == "Androids!"][0]
    # Androids!：若干个蓝、再同样多个红。br 该接受，rb 该拒绝。
    accept_case = FailureState(game, idx, "rb", True, "")     # 该拒绝，你却接受了
    if accept_case.right_label() != "REJECT!":
        bug("该拒绝的串，右栏写成了 %r" % accept_case.right_label())
    else:
        ok("该拒绝的串 → 右栏 REJECT!")
    reject_case = FailureState(game, idx, "br", False, "")    # 该接受，你却拒了
    if reject_case.right_label() != "ACCEPT!":
        bug("该接受的串，右栏写成了 %r" % reject_case.right_label())
    else:
        ok("该接受的串 → 右栏 ACCEPT!")
    out_case = FailureState(game, 7, "brbrbbbrb", True, "rbrb")   # 输出关
    if out_case.right_label() != "":
        bug("输出关右栏不该有文字标签", out_case.right_label())
    else:
        ok("输出关只画纸带，不写标签")
    # 判定本身也要和 AS3 一致：拿原文那段逻辑逐串对一遍
    def as3(s):
        if len(s) % 2 == 1:
            return False
        for ch in s[:len(s) // 2]:
            if ch != "b":
                return False
        for ch in s[len(s) // 2:]:
            if ch != "r":
                return False
        return True
    lv = LEVELS[idx]
    bad = []
    from itertools import product
    for n in range(0, 11):
        for tup in product("br", repeat=n):
            s = "".join(tup)
            if lv.verdict(s, True, "") != as3(s):
                bad.append(s)
    if bad:
        bug("Androids! 判定与 AS3 不一致", bad[:6])
    else:
        ok("Androids! 判定与 AS3 逐串一致（长度 0–10 全枚举）")


def play_all_levels_run(game):
    print("\n--- 用户那条崩溃路径：摆好机器按 R，MALEVOLENCE 不许炸 ---")
    saved = list(game.save.unlocked)
    game.save.unlocked = [2] * len(LEVELS)
    bad = []
    # 就是 RC Cars!（第 8 关，index 7）这一类「输出关」当初会栽在空串上，
    # 干脆全 31 关都按一遍 R，每关推进几秒看会不会抛异常。
    for lv in LEVELS:
        game.save.unlocked[lv.index] = 2
        game.open_level(lv.index, code="")
        st = game.state
        st.tool = Belt
        st.facing = DOWN
        st.place((12, 6))
        game.malevo = None
        try:
            key(game, pygame.K_r)
            for _ in range(180):
                if not isinstance(game.state, MalevolenceState):
                    break
                tick(game, 1 / 60)
        except Exception as exc:                       # noqa: BLE001
            import traceback
            traceback.print_exc()
            bad.append((lv.name, repr(exc)))
    if bad:
        bug("有的关卡按 R 就把 MALEVOLENCE 跑崩了", bad[:3])
    else:
        ok("31 关摆好机器按 R 都不崩", "%d 关" % len(LEVELS))
    game.save.unlocked = saved


def play_menu(game):
    print("\n--- 主菜单：锁着的关、顶部五个按钮 ---")
    game.set_state(MenuState(game))
    locked = next(i for i in range(len(LEVELS)) if game.save.unlocked[i] == 0)
    click(game, POSITIONS[locked][0] + 9, POSITIONS[locked][1] + 9)
    if not isinstance(game.state, MenuState):
        bug("点锁着的关卡居然进去了", (locked, type(game.state).__name__))
    else:
        ok("锁着的关卡点不进去")

    game.set_state(MenuState(game))
    logo_box = pygame.Rect(8, 8, 304, 62)       # 放大后的主菜单 LOGO 逻辑区域 (8,8)-(312,70)
    bs = game.state.buttons
    if (len(bs) == 6 and all(logo_box.contains(b.rect) for b in bs)
            and bs[-1].rect.right == logo_box.right
            and all(b.rect.bottom == logo_box.bottom for b in bs)
            and len({bs[i + 1].rect.x - bs[i].rect.x for i in range(5)}) == 1):
        ok("顶部六按钮都在 LOGO 方框内，间距一致且右/下缘对齐")
    else:
        bug("顶部按钮排没有对齐 LOGO 方框", [(b.rect.x, b.rect.y, b.rect.w, b.rect.h) for b in bs])
    for x, want in ((92, "TabState"), (134, "LevelSelectState"), (176, "SaveLoadState"),
                    (218, "ConfirmResetState"), (260, "CreditsState")):
        game.set_state(MenuState(game))
        click(game, x, 60)
        name = type(game.state).__name__
        if name != want:
            bug("主菜单顶部按钮 (x=%d) 应该进 %s，实际 %s" % (x, want, name))
        else:
            ok("主菜单顶部按钮 → %s" % want)
            if name in ("IntroState", "TabState", "CreditsState", "LevelSelectState",
                        "ConfirmResetState"):
                key(game, pygame.K_ESCAPE)
                if not isinstance(game.state, MenuState):
                    bug("%s 按 Esc 回不到主菜单" % want, type(game.state).__name__)


def play_help(game):
    print("\n--- 帮助页（原版单页） ---")
    game.open_level(0)
    build = game.state
    game.set_state(HelpState(game, build))
    game.state.draw(game.canvas)
    for _ in range(3):
        click(game, 160, 200)                  # 页面空白处点一下不该翻页、不该跑
    if not isinstance(game.state, HelpState):
        bug("帮助页点空白处乱跳", type(game.state).__name__)
    else:
        ok("帮助页点空白处不动")
    click(game, 20, 225)                       # 左下角 back
    if isinstance(game.state, BuildState):
        ok("帮助页 back 回盘面")
    else:
        bug("帮助页 back 没回盘面", type(game.state).__name__)


def play_persistence(game, path):
    print("\n--- 存档落盘 ---")
    game.save.write()
    from manufactoria.save import Save
    s2 = Save(path)
    if s2.is_beaten(0) != game.save.is_beaten(0):
        bug("存档重读后通关状态不一致")
    else:
        ok("存档重读一致", {LEVELS[i].name: s for i, s in enumerate(s2.unlocked) if s})


def play_fuzz(game):
    print("\n--- 乱点 3000 次（不该崩） ---")
    import random
    rnd = random.Random(20261212)
    game.set_state(MenuState(game))
    keys = [pygame.K_r, pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5,
            pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_a, pygame.K_s,
            pygame.K_d, pygame.K_w, pygame.K_q, pygame.K_e, pygame.K_SPACE,
            pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_LEFT, pygame.K_RIGHT]
    crashes = []
    for i in range(3000):
        try:
            r = rnd.random()
            if r < 0.55:
                click(game, rnd.randint(0, 319), rnd.randint(0, 239),
                      button=1 if rnd.random() < 0.85 else 3)
                maybe_up = True
            elif r < 0.75:
                key(game, rnd.choice(keys))
                maybe_up = False
            else:
                move(game, rnd.randint(0, 319), rnd.randint(0, 239))
                maybe_up = False
            if maybe_up and rnd.random() < 0.7:
                up(game, game.mouse[0], game.mouse[1])
            if i % 3 == 0:
                tick(game, 1 / 60)
        except Exception as exc:                       # noqa: BLE001
            import traceback
            crashes.append((i, type(game.state).__name__, repr(exc),
                            "tool=%r" % getattr(game.state, "tool", "?")))
            if len(crashes) == 1:
                traceback.print_exc()
            if len(crashes) > 3:
                break
    if crashes:
        bug("乱点就崩", crashes[:2])
    else:
        ok("3000 次乱点没崩", type(game.state).__name__)


def main():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_playtest_save.json")
    if os.path.exists(path):
        os.remove(path)
    game = fresh(path)

    play_level0(game)
    play_level1(game)
    play_editing(game)
    play_drag(game)
    play_hover(game)
    play_run_ui(game)
    play_timeout(game)
    play_endbuttons(game)
    play_held_controls(game)
    play_wasd_hint(game)
    play_wasd_poll(game)
    play_select_transform(game)
    play_select_move(game)
    play_tool_toggle(game)
    play_select_rotate(game)
    play_ctrl_select(game)
    play_undo_redo(game)
    play_bonus_hidden(game)
    play_select_rigid(game)
    play_window(game)
    play_leave_keeps_machine(game)
    play_stale_malevo(game)
    play_toast(game)
    play_save_load(game)
    play_fail_buttons(game)
    play_fail_labels(game)
    play_all_levels_run(game)
    play_menu(game)
    play_help(game)
    play_persistence(game, path)
    play_fuzz(game)

    if os.path.exists(path):
        os.remove(path)
    pygame.quit()

    print()
    if NOTES:
        print("备注 %d 条：%s" % (len(NOTES), NOTES))
    if BUGS:
        print("发现 %d 个 bug：%s" % (len(BUGS), BUGS))
        raise SystemExit(1)
    print("没发现问题")


if __name__ == "__main__":
    main()
