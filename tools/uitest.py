"""界面联动测试：用合成事件驱动整套流程，不需要真人点。

    python tools/uitest.py
"""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

import pygame  # noqa: E402

from manufactoria.game import Game  # noqa: E402
from manufactoria.levels import LEVELS  # noqa: E402
from manufactoria.tiles import DOWN, Belt  # noqa: E402
from manufactoria.states import (BuildState, EndState, FailureState, HelpState,  # noqa: E402
                                 IntroState, MalevolenceState, MenuState, RunState,
                                 SCENE_COLOR, SCENE_INTRO, SuccessState, TabState)

FAILED = []


def check(name, cond, detail=""):
    print(("[OK  ] " if cond else "[FAIL] ") + name + (("  " + str(detail)) if detail else ""))
    if not cond:
        FAILED.append(name)


def click(game, x, y, button=1):
    game.mouse = (x, y)
    game.state.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                         {"pos": (x, y), "button": button}))


def release(game, x, y, button=1):
    game.mouse = (x, y)
    game.state.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (x, y), "button": button}))


def key(game, k):
    game.state.handle(pygame.event.Event(pygame.KEYDOWN, {"key": k, "unicode": "", "mod": 0}))


def pump(game, seconds, dt=1 / 60):
    for _ in range(max(1, int(seconds / dt))):
        game.dt = dt
        game.time += dt
        game.frame = int(game.time * 10)
        game.state.update(dt)
        game.state.draw(game.canvas)


def fresh():
    game = Game(scale=1)
    game.save.path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_uitest_save.json")
    game.save.unlocked = [0] * 31
    game.save.unlocked[0] = 1
    game.save.times, game.save.parts, game.save.solutions = {}, {}, {}
    game.set_state(MenuState(game))
    return game


def main():
    game = fresh()

    # 1. 主菜单点第一关
    from manufactoria.states import POSITIONS
    x, y = POSITIONS[0]
    click(game, x + 9, y + 9)
    check("主菜单点关卡 → 进入建造", isinstance(game.state, BuildState), type(game.state).__name__)

    # 2. 进盘面默认是选择模式（选择工具一直都有，也不用担心"删除模式"误删）
    check("进盘面默认是选择工具", game.state.tool == "select", game.state.tool)
    key(game, pygame.K_1)                      # 拿传送带
    check("按 1 拿起传送带", game.state.tool is Belt, game.state.tool)
    key(game, pygame.K_s)                      # 原版默认朝向是「左」，按 S 转成「下」
    for cy in (6, 7, 8):
        click(game, 12 * 16 + 8, cy * 16 + 8)
        release(game, 12 * 16 + 8, cy * 16 + 8)
    check("放上 3 个元件", game.board.parts_used() == 3, game.board.parts_used())

    # 3. 悬停元件格出说明
    game.state.tooltip.set(None)
    game.mouse = (10, 85)
    game.state.draw(game.canvas)
    pump(game, 1.0)
    check("悬停出简短说明", "Conveyor" in (game.state.tooltip.text or ""),
          game.state.tooltip.text)
    pump(game, 2.0)
    check("久悬停出详细说明", "Pushes the robot" in (game.state.tooltip.text or ""),
          game.state.tooltip.text)

    # 4. 悬停已放置的元件
    game.state.tooltip.set(None)
    game.mouse = (12 * 16 + 8, 7 * 16 + 8)
    game.state.draw(game.canvas)
    pump(game, 1.0)
    check("悬停盘面元件出说明", "Conveyor" in (game.state.tooltip.text or ""),
          game.state.tooltip.text)

    # 5. 按 Run → MALEVOLENCE → 跑 → 成功
    game.state.tool = None
    key(game, pygame.K_r)
    check("按 R 进入 MALEVOLENCE", isinstance(game.state, MalevolenceState),
          type(game.state).__name__)
    for _ in range(600):
        if isinstance(game.state, RunState):
            break
        pump(game, 1 / 60)
    check("MALEVOLENCE 结束后开始跑动", isinstance(game.state, RunState),
          type(game.state).__name__)
    for _ in range(1200):
        if isinstance(game.state, SuccessState):
            break
        pump(game, 1 / 60)
    check("过关进入成功界面", isinstance(game.state, SuccessState), type(game.state).__name__)
    check("第 1 关记为已通关", game.save.unlocked[0] == 2, game.save.unlocked[0])
    hist = game.save.history(0)        # 通关的那一版立刻就是「最新 + 通过」
    check("过关的这一版立刻存成最新并标成功",
          bool(hist) and hist[0]["ok"]
          and hist[0]["code"] == "?lvl=1&code=" + game.board.dump(), hist[:1])
    check("第 2 关解锁", game.save.unlocked[1] >= 1, game.save.unlocked[1])

    # 6. 失败：断路（只有一节带子）
    game.board = None
    game.open_level(0, code="c12:6f3;")
    key(game, pygame.K_r)
    for _ in range(600):
        if isinstance(game.state, RunState):
            break
        pump(game, 1 / 60)
    game.state.slider.set_scale(50)
    for _ in range(4000):
        if isinstance(game.state, FailureState):
            break
        pump(game, 1 / 60)
    check("短机器跑不通 → 失败界面", isinstance(game.state, FailureState),
          type(game.state).__name__)

    # 7. 失败界面按 Esc 回盘面，机器还在，可以直接改
    key(game, pygame.K_ESCAPE)
    check("失败后可回盘面继续改", isinstance(game.state, BuildState), type(game.state).__name__)
    check("机器没被清空", game.board.parts_used() == 1, game.board.parts_used())

    # 8. 右键删元件
    click(game, 12 * 16 + 8, 6 * 16 + 8, button=3)
    check("右键删除元件", game.board.parts_used() == 0, game.board.parts_used())

    # 9. 帮助页：原版就一整页，点 back 回盘面
    build = game.state
    game.set_state(HelpState(game, build))
    game.state.draw(game.canvas)
    click(game, 20, 225)                              # back 按钮 (10,215,20,20)
    check("帮助页 back 回到盘面", game.state is build, type(game.state).__name__)

    # 10. 幻灯片过场：右键翻页、翻完直接进第 1 关并记住看过
    game.save.scenes = [False] * 6
    game.set_state(IntroState(game, SCENE_INTRO, index=0))
    for _ in range(7):
        key(game, pygame.K_RIGHT)
    check("序章翻完进第 1 关", type(game.state).__name__ == "BuildState",
          type(game.state).__name__)
    check("序章记为看过", game.save.scene_seen(SCENE_INTRO), game.save.scenes)

    # 11. 书架只列看过的过场
    game.save.scenes = [True, False, False, False, False, True]
    game.set_state(TabState(game))
    check("书架只贴看过的书签", len(game.state.tabs) == 2, len(game.state.tabs))
    game.state.draw(game.canvas)
    click(game, 260, 10)                              # 第 6 个书签 → 结尾信
    check("书签 6 是结尾信", type(game.state).__name__ == "EndState",
          type(game.state).__name__)

    # 12. 新工具第一次登场先播过场
    game.save.scenes = [True] * 6
    game.save.unlocked = [2] * len(LEVELS)
    game.save.scenes[SCENE_COLOR] = False
    game.set_state(MenuState(game))
    click(game, *game.state.levels[8][1].center)      # Robocars!（tools=COLOR）
    check("颜色关先播颜色过场", type(game.state).__name__ == "IntroState"
          and game.state.deck == SCENE_COLOR, type(game.state).__name__)
    game.save.scenes = [True] * 6

    # 10. 31 关全都能画出来（覆盖各尺寸盘面和元件栏）
    game.set_state(MenuState(game))
    bad = []
    for i in range(31):
        try:
            game.open_level(i)
            game.state.draw(game.canvas)
        except Exception as exc:                      # noqa: BLE001
            bad.append((i, repr(exc)))
    check("31 关界面都能渲染", not bad, bad[:3])

    # 11. 存档往返：dig 出来的存档码能还原
    game.open_level(9, code="c12:2f3;p12:3f3;c11:3f0;")
    code = game.board.dump()
    game.open_level(9, code=code)
    check("存档码往返", game.board.dump() == code, (code, game.board.dump()))

    # 13. 关卡编辑器：菜单 → 关卡列表 → 新建 → 编辑 → 保存 → 试玩
    from manufactoria import custom
    from manufactoria.states import LevelEditState, LevelSelectState

    game.save.custom = []
    custom.refresh(game.save)
    game.set_state(MenuState(game))
    click(game, 134, 60)                              # 主菜单 Level Editor! 按钮
    check("菜单进关卡列表", isinstance(game.state, LevelSelectState),
          type(game.state).__name__)
    check("列表 32 个槽", len(game.state.list.items) == custom.CUSTOM_MAX,
          len(game.state.list.items))

    click(game, 250, 195)                              # 空槽上的 New Level!
    check("进编辑器", isinstance(game.state, LevelEditState), type(game.state).__name__)

    editor = game.state
    click(game, 100, 20)                               # 名字框
    game.state.handle(pygame.event.Event(pygame.KEYDOWN,   # Ctrl+A 全选，再整体覆盖
                                         {"key": pygame.K_a, "unicode": "", "mod": pygame.KMOD_CTRL}))
    for ch in "Test Level":
        game.state.handle(pygame.event.Event(pygame.KEYDOWN,
                                             {"key": pygame.K_a, "unicode": ch, "mod": 0}))
    check("名字能输入", editor.name_field.text == "Test Level", editor.name_field.text)
    editor.name_field.set_text("Robofriends!")

    click(game, 155, 60)                               # 测试列表第 1 行
    click(game, 142, 145)                              # Test −（只剩一条时不删）
    click(game, 169, 145)                              # Test +
    check("加一条测试", len(editor.io) == 2, len(editor.io))
    for i in range(3):
        click(game, 230, 24)                           # 蓝色按钮（1）→ 往输入里塞 b
    check("颜色按钮能往纸带里塞符号", editor.io[1].input == "bbb", editor.io[1].input)
    click(game, 230, 156)                              # 灰色按钮（5）= 删一个
    check("灰色按钮删一个符号", editor.io[1].input == "bb", editor.io[1].input)
    click(game, 230, 90)                               # 黄色按钮（3）
    click(game, 230, 123)                              # 绿色按钮（4）
    check("黄/绿按钮没对调", editor.io[1].input == "bbyg", editor.io[1].input)

    click(game, 300, 225)                              # Output! 页签
    check("切到输出页", editor.io_is_out == editor.OUT, editor.io_is_out)

    click(game, 263, 188)                              # Accept 开关 → Reject
    check("Accept/Reject 开关", editor.io[1].accepts in ("x", "bb", ""),
          editor.io[1].accepts)

    click(game, 65, 225)                               # 保存并退出
    check("保存后回列表", isinstance(game.state, LevelSelectState),
          type(game.state).__name__)
    check("槽 0 有自建关卡", game.state.level() is not None and
          game.state.level().name == "Robofriends!", game.state.code_for(0)[:40])

    click(game, 210, 195)                              # Play!
    check("试玩进盘面", isinstance(game.state, BuildState), type(game.state).__name__)
    check("自定义关盘面尺寸", game.state.level.dim == 13, game.state.level.dim)
    game.state.board = None
    game.set_state(BuildState(game, custom.CUSTOM_OFFSET))
    game.state.board.put(12, 6, Belt(DOWN))
    game.state.start_run()
    check("自定义关跳过 MALEVOLENCE", isinstance(game.state, RunState),
          type(game.state).__name__)

    # Filter/Output 拨盘：原版 updateTest(resetOutput) 不管站在哪一页都重置输出值，
    # 所以停在 Input 页拨它也必须有反应（曾经被 commit_test 的 IN 分支忽略掉）。
    game.set_state(LevelEditState(game, custom.CUSTOM_OFFSET))
    ed = game.state
    ed.list.selection = 0
    ed.io[0] = custom.TestString("bb", "*", "Test 1")
    ed.load_current()
    click(game, 156, 188)                              # Filter → Output
    check("拨盘能拨到 Output", ed.mode_out and ed.io[0].accepts == "",
          (ed.mode_out, ed.io[0].accepts))
    check("拨盘不冲掉输入串", ed.io[0].input == "bb", ed.io[0].input)
    click(game, 156, 188)                              # Output → Filter
    check("拨回 Filter 写成 x", (not ed.mode_out) and ed.io[0].accepts == "x",
          (ed.mode_out, ed.io[0].accepts))

    # 判定表：accept / reject / output 三种混在一关里
    io = [custom.TestString("", "*", "Test 1"),
          custom.TestString("b", "r", "Test 2"),
          custom.TestString("rr", "x", "Test 3")]
    judge = custom.make_judge(io)
    check("accept 判定", judge("", True, "x") and not judge("", False, ""))
    check("output 判定", judge("b", True, "r") and not judge("b", True, "b"))
    check("reject 判定", judge("rr", False, "") and not judge("rr", True, "rr"))
    check("未列出的输入一律失败", not judge("gg", True, "gg"))
    check("序列化往返", custom.parse(custom.serialize("A b", "d e", io, 9, True)) is not None)

    # ---- 声音（v2.0.5）：场景切换立即静音、同名顶替、主菜单左下角两个开关 + 音量阶梯 ----
    from manufactoria import audio
    check("混音器起来了", audio._ok)
    audio.set_bgm_enabled(True)
    audio.set_sfx_enabled(True)
    game.set_state(MenuState(game))
    check("主菜单放 bgm_menu", audio._bgm_loaded == "bgm_menu")
    audio.play("success")
    audio.loop("machine_loop")
    game.set_state(IntroState(game, SCENE_INTRO))
    check("切场景立刻掐断上一场景的音效/循环/BGM",
          "success" not in audio._sfx_ch and "machine_loop" not in audio._loop_playing
          and audio._bgm_loaded == "bgm_intro"
          and "projector_loop" in audio._loop_playing)
    game.set_state(MenuState(game))
    game.save.settings.pop("bgm_volume", None)          # 不依赖本机存档里的已有音量
    check("缺省 bgm_volume 默认 20%", game.save.bgm_volume == 20, game.save.bgm_volume)
    game.set_bgm_volume(20)
    check("默认 BGM 相对音量 20%", game.save.bgm_volume == 20
          and abs(audio._bgm_master - 0.2) < 1e-6, (game.save.bgm_volume, audio._bgm_master))
    from manufactoria.states.menu import BGM_RECT, SFX_RECT, VOL_RECT
    bx, by = BGM_RECT.center
    sx, sy = SFX_RECT.center
    vy = VOL_RECT.centery
    click(game, bx, by)                                # BGM 开关（左下角）→ 关
    check("BGM 开关：关掉并写进存档", (not audio.bgm_on) and audio._bgm_loaded is None
          and game.save.bgm_enabled is False)
    click(game, sx, sy)                                # SFX 开关 → 关
    check("SFX 开关：关掉并写进存档", (not audio.sfx_on) and game.save.sfx_enabled is False)
    click(game, bx, by)                                # 再打开
    check("BGM 开关重开：接着放当前场景的曲子", audio.bgm_on and audio._bgm_loaded == "bgm_menu")
    click(game, sx, sy)
    check("SFX 开关重开", audio.sfx_on)
    click(game, VOL_RECT.x + 25, vy)                   # 音量阶梯第 6 档（60%）
    check("音量阶梯：点击设 60% 并生效",
          game.save.bgm_volume == 60 and abs(audio._bgm_master - 0.6) < 1e-6,
          (game.save.bgm_volume, audio._bgm_master))
    click(game, VOL_RECT.x + 1, vy)                    # 最左空白 → 0 档
    check("音量阶梯：最左 0 档", game.save.bgm_volume == 0 and audio._bgm_master == 0.0,
          (game.save.bgm_volume, audio._bgm_master))
    click(game, VOL_RECT.x + 25, vy)                   # 按在第 6 档
    game.mouse = (VOL_RECT.x + 39, vy)                 # 拖到最右一根（第 10 档 = 100%）
    game.state.handle(pygame.event.Event(pygame.MOUSEMOTION,
                                         {"pos": (VOL_RECT.x + 39, vy), "rel": (14, 0), "buttons": (1, 0, 0)}))
    game.state.handle(pygame.event.Event(pygame.MOUSEBUTTONUP,
                                         {"pos": (VOL_RECT.x + 39, vy), "button": 1}))
    check("音量阶梯：可拖动到 100%", game.save.bgm_volume == 100
          and abs(audio._bgm_master - 1.0) < 1e-6, (game.save.bgm_volume, audio._bgm_master))
    game.save.settings["bgm_volume"] = "oops"
    check("bgm_volume 写坏回落 20", game.save.bgm_volume == 20)
    game.save.set_setting("bgm_volume", 20)
    import json
    st = json.load(open(game.save.path, encoding="utf-8"))["settings"]
    check("开关与音量落盘进 settings", st.get("bgm") is True and st.get("sfx") is True
          and st.get("bgm_volume") == 20, st)
    audio.play("rotate")
    ch1 = audio._sfx_ch.get("rotate")
    audio.play("rotate")
    check("同一音效连触：同一条通道重放（后一次顶前一次）", audio._sfx_ch.get("rotate") is ch1)
    audio.play("flip")
    check("不同音效各占通道（可叠加）", audio._sfx_ch.get("flip") is not ch1)
    audio.stop_all()

    if os.path.exists(game.save.path):
        os.remove(game.save.path)
    pygame.quit()

    print()
    if FAILED:
        print("失败 %d 项：%s" % (len(FAILED), FAILED))
        raise SystemExit(1)
    print("全部通过")


if __name__ == "__main__":
    main()

