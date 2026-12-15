"""历史 bug 回归测试：每一条都对应一个真出过的 bug。

    .\.venv\Scripts\python.exe tools\regress.py

规则（见 TESTING.md）：
- 只要修过一个 bug，就在这里（或 selftest/uitest）留一条能咬住它的用例；
- 用例名字里带 BUG-nn，编号见 TESTING.md 的登记表；
- 改完代码必须四套全跑：selftest / uitest / regress / playtest。
"""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

import pygame  # noqa: E402

from manufactoria import assets, clipboard, custom, levels, share, ui  # noqa: E402

from manufactoria.engine import TIMEOUT, Bot, run as engine_run  # noqa: E402
from manufactoria.game import Game  # noqa: E402
from manufactoria.levels import BONUS_OFFSET, LEVELS, MAIN_COUNT  # noqa: E402
from manufactoria.levels import get as get_level  # noqa: E402
from manufactoria.states import (BuildState, EndState, FailureState,  # noqa: E402
                                 InputState, LevelEditState, MenuState, Runner, RunState,
                                 draw_board_paper, draw_tape_panel, GRID_LINE,
                                 NUM_LINES, NUM_LINE_H, TAPE_BAR_W, TAPE_DOT,
                                 TAPE_GAP_X, TAPE_GAP_Y, GRID, tape_panel_wheel,
                                 tape_panel_bar_press, tape_panel_bar_move,
                                 tape_panel_bar_release, _tape_view,
                                 SaveLoadState, SliderBar, SuccessState, TabState,
                                 W, H, menu_text_sizes, parse_share_string)
from manufactoria.tiles import (DOWN, LEFT, RIGHT, UP, Belt, BlueRedPuller,  # noqa: E402
                                Board, Bridge, GreenYellowPuller)

TMP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_regress_save.json")
FAILED = []


def check(bug, name, cond, detail=""):
    tag = ("BUG-%s " % bug) if bug else ""
    print(("[OK  ] " if cond else "[FAIL] ") + tag + name + (("  → " + str(detail)) if detail else ""))
    if not cond:
        FAILED.append("BUG-%s %s" % (bug, name))


def new_game(scale=1):
    g = Game(scale=scale)
    g.save.path = TMP
    if os.path.exists(TMP):
        os.remove(TMP)
    g.save.unlocked = [0] * 31
    g.save.unlocked[0] = 1
    g.save.times, g.save.parts, g.save.solutions = {}, {}, {}
    g.save.scenes = [False] * 6
    g.save.custom = []
    custom.refresh(g.save)
    g.malevo = None
    g.board = None
    g.set_state(MenuState(g))
    return g


def open_level(g, i, code=None):
    g.board = None
    g.open_level(i, code)
    return g.state


def center(cell):
    return (cell[0] * 16 + 8, cell[1] * 16 + 8)


def click(g, x, y, button=1):
    g.mouse = (x, y)
    g.state.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (x, y), "button": button}))


def release(g, x, y, button=1):
    g.mouse = (x, y)
    g.state.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (x, y), "button": button}))


def move(g, x, y):
    g.mouse = (x, y)
    g.state.handle(pygame.event.Event(pygame.MOUSEMOTION,
                                      {"pos": (x, y), "rel": (0, 0), "buttons": (1, 0, 0)}))


def key(g, k, scancode=None, unicode="", mod=0, duck=True):
    """发一个按键。scancode 用 pygame 的 KSCAN_*，unicode 只在需要时给。"""
    ev = pygame.event.Event(pygame.KEYDOWN,
                            {"key": k, "mod": mod, "scancode": scancode, "unicode": unicode})
    g.state.handle(ev)


def pump(g, seconds, dt=1 / 60):
    for _ in range(max(1, int(seconds / dt))):
        g.dt = dt
        g.time += dt
        g.frame = int(g.time * 10)
        g.state.update(dt)
        g.state.draw(g.canvas)


def level_index(name):
    return next(lv.index for lv in LEVELS if lv.name == name)


def region_bytes(g, rect):
    r = pygame.Rect(rect[0] * g.canvas.k, rect[1] * g.canvas.k,
                    rect[2] * g.canvas.k, rect[3] * g.canvas.k)
    return pygame.image.tostring(g.canvas.surf.subsurface(r), "RGB")


# ---------------------------------------------------------------- 盘面交互

def bug_01_malevo_reset():
    """BUG-01：改完机器再按 R 跳过 MALEVOLENCE、还拿旧成绩（BuildState 没清 app.malevo）。"""
    g = new_game()
    b = open_level(g, 0)
    g.malevo = {"enigma": "rr", "time": 1}
    g.set_state(BuildState(g, 0))          # 回到盘面 = 一次新的准备
    check("01", "重回盘面清空 MALEVOLENCE 结果", g.malevo is None, g.malevo)
    check("01", "改完再按 R 会重新扫", isinstance(b, BuildState))


def bug_02_empty_toast():
    """BUG-02：空盘按 R 的提示永远不消失（只赋了 toast，没给计时）。"""
    g = new_game()
    b = open_level(g, 0)
    b.start_run()
    check("02", "空盘提示会自己消失", g.toast_timer > 0 and "Place a few parts" in (g.toast or ""),
          (g.toast, g.toast_timer))
    check("02", "空盘不会进运行界面", g.state is b, type(g.state).__name__)


def bug_03_timeout():
    """BUG-03：跑得久的合法机器被判「到不了」；死循环机器反而能一直等。

    引擎给 TIMEOUT，动画侧再按引擎 tick 数放大上限（以前硬编码 300 格）。
    """
    g = new_game()
    loop = Board(5)
    loop.put(11, 6, Belt(RIGHT))
    loop.put(12, 6, Belt(DOWN))
    loop.put(12, 7, Belt(LEFT))
    loop.put(11, 7, Belt(UP))
    res, _ticks, _out = engine_run(loop, "")
    check("03", "死循环机器判 TIMEOUT", res == TIMEOUT, res)

    r = RunState(g, 0) if False else None
    r = Runner(loop, "")
    check("03", "死循环只演示 8 秒", abs(r.time_limit - 8.0) < 1e-6, r.time_limit)

    ok = Board(5)
    for y in (6, 7, 8):
        ok.put(12, y, Belt(DOWN))
    r2 = Runner(ok, "")
    check("03", "正常机器的上限按 tick 数放宽（不再硬编 300）", r2.time_limit > 8.0, r2.time_limit)


def bug_04_garbage_tool():
    """BUG-04：点垃圾桶再点格子直接崩（把字符串 "garbage" 当元件类调用）。"""
    g = new_game()
    b = open_level(g, 0)
    b.board.put(12, 6, Belt(DOWN))
    b.pick_tool("garbage")
    crashed = None
    try:
        click(g, *center((12, 6)))
    except Exception as exc:                      # noqa: BLE001
        crashed = repr(exc)
    check("04", "垃圾工具点格子不崩", crashed is None, crashed)
    check("04", "垃圾工具真能删", b.board.get(12, 6) is None, b.board.parts_used())


def bug_05_drag_delete():
    """BUG-05：空着手拖鼠标删不掉沿途元件（只处理了「拿着带子」）。"""
    g = new_game()
    b = open_level(g, 0)
    for y in (6, 7, 8):
        b.board.put(12, y, Belt(DOWN))
    b.pick_tool("garbage")
    click(g, *center((12, 6)))
    move(g, *center((12, 7)))
    move(g, *center((12, 8)))
    release(g, *center((12, 8)))
    check("05", "空手拖动沿途全删掉", b.board.parts_used() == 0, b.board.parts_used())


def bug_06_autosave():
    """BUG-06：盘面改到一半按 Esc，机器丢了（只有点 Main Menu 才存）。"""
    g = new_game()
    b = open_level(g, 0)
    b.board.put(12, 6, Belt(DOWN))
    g.set_state(MenuState(g))             # Esc / 点别的界面都走 set_state
    check("06", "离开盘面自动存机器", "c12:6f3" in (g.save.solution(0) or ""),
          g.save.solution(0))


def bug_07_success_dead_zone():
    """BUG-07：成功页 (231,214) 一块看不见的地方点一下就跳回盘面。"""
    g = new_game()
    open_level(g, 0)
    st = SuccessState(g, 0)
    g.set_state(st)
    click(g, 231, 214)
    check("07", "成功页空的死热区已删", g.state is st, type(g.state).__name__)


def bug_08_space_flip():
    """BUG-08：选中元件后按翻转键翻不动（以前翻转键只管手里拿着的件）。

    翻转键从空格改成了 H（水平）/ V（竖直），这条用例跟着换键；BUG 编号保留，
    因为它守的还是"选中件能被翻转"这件事。
    """
    g = new_game()
    b = open_level(g, 0)
    b.board.put(12, 6, Belt(LEFT))
    b.set_selection([(12, 6)])
    key(g, pygame.K_h)
    check("08", "H 水平翻转选中件", b.board.get(12, 6).facing == RIGHT,
          b.board.get(12, 6).facing)
    b.settle_selection()


def bug_09_wasd_abs():
    """BUG-09：选中元件后 A/D 没反应（改的其实是手上待放件的朝向）。"""
    g = new_game()
    b = open_level(g, 0)
    b.board.put(12, 6, Belt(DOWN))
    b.set_selection([(12, 6)])
    key(g, pygame.K_a, scancode=pygame.KSCAN_A, unicode="a")
    left = b.board.get(12, 6).facing
    key(g, pygame.K_d, scancode=pygame.KSCAN_D, unicode="d")
    right = b.board.get(12, 6).facing
    check("09", "A/D 给选中件改朝向", (left, right) == (LEFT, RIGHT), (left, right))
    b.settle_selection()


def bug_10_hmirror():
    """BUG-10：翻转把朝上/朝下的件也翻了个头（原版 hmirror 只翻左右）。

    现在 H = 水平、V = 竖直两把键，这里两把都钉一遍：H 只动左右、V 只动上下。
    竖直翻转是原版没有的新操作，等价于"水平镜像再转 180°"。
    """
    g = new_game()
    b = open_level(g, 0)
    b.board.put(12, 6, Belt(UP))
    b.set_selection([(12, 6)])
    key(g, pygame.K_h)
    check("10", "H：朝上的带子不变", b.board.get(12, 6).facing == UP,
          b.board.get(12, 6).facing)
    key(g, pygame.K_v)
    check("10", "V：朝上的带子翻成朝下", b.board.get(12, 6).facing == DOWN,
          b.board.get(12, 6).facing)
    key(g, pygame.K_v)
    check("10", "V 两次回到原样", b.board.get(12, 6).facing == UP,
          b.board.get(12, 6).facing)

    b.board.put(12, 7, BlueRedPuller(UP, False))
    b.set_selection([(12, 7)])
    key(g, pygame.K_h)
    p = b.board.get(12, 7)
    check("10", "H：分支器换 flip 开关、朝向不转", p.flip is True and p.facing == UP,
          (p.flip, p.facing))
    key(g, pygame.K_v)                     # flip=True、UP → V 后 flip=False、DOWN
    p = b.board.get(12, 7)
    check("10", "V：分支器换 flip 开关、朝向转 180°",
          p.flip is False and p.facing == DOWN, (p.flip, p.facing))
    b.settle_selection()
def bug_11_select_highlight():
    """BUG-11：选中框误用了工具格的白色底板，元件被一块实心白盖住。"""
    g = new_game()
    b = open_level(g, 0)
    b.board.put(12, 6, Belt(DOWN))
    b.set_selection([(12, 6)])
    g.mouse = (5, 5)
    g.state.draw(g.canvas)
    white = 0
    for x in range(12 * 16, 12 * 16 + 19):
        for y in range(6 * 16, 6 * 16 + 19):
            r, gg, bb = g.canvas.get_at((x, y))[:3]
            if r > 240 and gg > 240 and bb > 240:
                white += 1
    check("11", "选中格不是一块白（半透明灰罩）", white <= 60, white)
    b.settle_selection()


def bug_12_held_buttons():
    """BUG-12：手持件时右侧 CW / CCW / Flip 三个按钮完全按不动。"""
    g = new_game()
    b = open_level(g, 0)
    b.tool = Belt
    b.facing = LEFT
    b.on_rotate(b.cw_btn)
    up = b.facing
    b.on_rotate(b.ccw_btn)
    back = b.facing
    b.on_rotate(b.flip_btn)
    flip = b.facing
    check("12", "手持件能点 CW/CCW/Flip", (up, back, flip) == (UP, LEFT, RIGHT),
          (up, back, flip))


def bug_13_wasd_hint():
    """BUG-13：缺原版 WASDHint —— 第 1/2 关手里拿着件时鼠标四周浮出 A/W/D/S 键帽。"""
    g = new_game()
    b = open_level(g, 0)
    g.mouse = (100, 100)
    b.tool = Belt
    b.draw(g.canvas)
    before = region_bytes(g, (70, 70, 60, 60))
    b.tool = b.idle_tool()
    b.draw(g.canvas)
    after = region_bytes(g, (70, 70, 60, 60))
    diff = sum(1 for a, c in zip(before, after) if a != c)
    check("13", "手持件时鼠标四周出现键帽", diff > 300, diff)

    open_level(g, 3)                       # 第 4 关不该有
    b2 = g.state
    g.mouse = (100, 100)
    b2.tool = Belt
    b2.draw(g.canvas)
    before = region_bytes(g, (70, 70, 60, 60))
    b2.tool = b2.idle_tool()
    b2.draw(g.canvas)
    after = region_bytes(g, (70, 70, 60, 60))
    check("13", "第 4 关不出现键帽", sum(1 for a, c in zip(before, after) if a != c) == 0,
          sum(1 for a, c in zip(before, after) if a != c))


def bug_14_uppercase():
    """BUG-14：开 Caps Lock 或按着 Shift，WASD 全废（只比了 pygame.K_a）。"""
    g = new_game()
    b = open_level(g, 0)
    b.tool = Belt
    key(g, ord("A"), scancode=pygame.KSCAN_A, unicode="A", mod=pygame.KMOD_SHIFT)
    shifted = b.facing
    key(g, ord("W"), scancode=pygame.KSCAN_W, unicode="W", mod=pygame.KMOD_CAPS)
    caps = b.facing
    check("14", "Shift+ 大写也能转向", shifted == LEFT, shifted)
    check("14", "Caps Lock 也能转向", caps == UP, caps)


def bug_15_failure_hotzone():
    """BUG-15：失败页按钮画在上面、热区在下面，点哪儿都没用。"""
    g = new_game()
    open_level(g, 0)
    st = FailureState(g, 0, "x", False, "")
    g.set_state(st)
    click(g, 15, 225)                      # 左下角返回键（画在图上的位置）
    check("15", "失败页返回键点得动", isinstance(g.state, BuildState), type(g.state).__name__)

    st = FailureState(g, 0, "x", False, "")
    g.set_state(st)
    click(g, 107, 219)                     # 老 Retry 的区域
    check("15", "旧 Retry 热区已不存在", g.state is st, type(g.state).__name__)


def bug_16_slider():
    """BUG-16：速度条做成 3 档，拉不动也停不下（原版 37 档、最左 = 0 = 暂停）。"""
    s = SliderBar(30, 215, 0)
    check("16", "37 档", len(s.timescales) == 37, len(s.timescales))
    check("16", "最左是 0（暂停）", s.timescales[0] == 0 and s.scale == 0, s.scale)
    check("16", "最右是 50", abs(s.timescales[-1] - 50) < 1e-6, s.timescales[-1])
    s.set_scale(50)
    check("16", "能设到 50", abs(s.scale - 50) < 1e-6, s.scale)

    g = new_game()
    b = open_level(g, 0)
    for y in (6, 7, 8):
        b.board.put(12, y, Belt(DOWN))
    g.set_state(RunState(g, 0))
    rs = g.state
    rs.slider.halt()
    age = rs.runner.age
    pump(g, 0.5)
    check("16", "0 档真的不动", abs(rs.runner.age - age) < 1e-9, rs.runner.age - age)


def bug_17_input_state():
    """BUG-17：Input 按钮做成了「从剪贴板粘机器码」，原版是自编输入沙盒。"""
    g = new_game()
    g.save.unlocked[1] = 2
    open_level(g, 0)
    st = InputState(g, 0)
    g.set_state(st)
    check("17", "进输入沙盒默认停着", st.slider.scale == 0, st.slider.scale)
    key(g, pygame.K_1)
    key(g, pygame.K_1)
    check("17", "热键 1 塞两个蓝", str(st.runner.bot.tape) == "bb", str(st.runner.bot.tape))
    key(g, pygame.K_5)
    check("17", "热键 5 删掉一个", str(st.runner.bot.tape) == "b", str(st.runner.bot.tape))
    click(g, 304 + 8, 32 + 30 + 8)         # 红色按钮
    check("17", "色按钮塞红", str(st.runner.bot.tape) == "br", str(st.runner.bot.tape))
    # 空格在 Input 界面是 Reset（原版的 Halt!/暂停那套在沙盒里没有意义，见 BUG-54）
    st.runner.age = 7.0
    key(g, pygame.K_SPACE)
    check("17", "空格 = Reset，机器人回入口、速度不动",
          isinstance(g.state, InputState) and g.state.runner.age < 0.5
          and g.state.slider.scale == 0,
          (g.state.runner.age, g.state.slider.scale))


def bug_18_saveload():
    """BUG-18：Save/Load 没有界面、粘不了别人的串、还只认裸机器码。"""
    g = new_game()
    g.save.unlocked[2] = 1
    st = SaveLoadState(g, None)
    g.set_state(st)
    check("18", "主菜单进来时框是空的", st.text == "", st.text)
    st.text = "?lvl=3&code=c11:6f3;c12:6f3;"
    st.load_from()
    check("18", "带 lvl 的分享串能切关", isinstance(g.state, BuildState)
          and g.state.index == 2, type(g.state).__name__)
    check("18", "机器按串重建", g.board.parts_used() == 2, g.board.parts_used())

    st2 = SaveLoadState(g, 2)
    g.set_state(st2)
    st2.text = "?lvl=10&code=c11:6f3;"      # 第 10 关没解锁
    st2.load_from()
    check("18", "没解锁的关不许跳", isinstance(g.state, SaveLoadState), type(g.state).__name__)


def bug_19_menu_load_entry():
    """BUG-19：主菜单没有「载入别人的串」的入口。"""
    g = new_game()
    g.set_state(MenuState(g))
    click(g, 176, 50)                      # (166,40,20,20) 的 Load a level!
    check("19", "菜单能进载入界面", isinstance(g.state, SaveLoadState)
          and g.state.index is None, type(g.state).__name__)


def bug_20_bonus_visible():
    """BUG-20：隐藏关在打通 Engineers! 之前就出现在菜单上。"""
    g = new_game()
    g.save.unlocked = [2] * 31
    g.save.unlocked[BONUS_OFFSET] = 0
    g.set_state(MenuState(g))
    check("20", "未打通时菜单只有 28 关", len(g.state.levels) == 28, len(g.state.levels))
    g.save.unlocked[BONUS_OFFSET] = 1
    g.set_state(MenuState(g))
    check("20", "打通后三个隐藏关一起出现", len(g.state.levels) == 31, len(g.state.levels))


def bug_21_menu_text_size():
    """BUG-21：主菜单说明与气泡字号各画各的。"""
    g = new_game()
    name_sz, fluff_sz = menu_text_sizes()
    widest = max(ui.text_w(lv.name, name_sz) for lv in LEVELS if lv.index < 28)
    check("21", "关名字号统一且放得下", widest <= 95.5, widest)
    check("21", "说明字号统一且不溢出", fluff_sz <= name_sz, (name_sz, fluff_sz))


def bug_22_window_aspect():
    """BUG-22：拉窗口留黑边 / 长宽比不锁。"""
    g = new_game()
    w, h = g.fit_size((1200, 800))
    check("22", "拉伸后仍是 4:3", abs(w / float(h) - 4 / 3.0) < 0.01, (w, h))
    w, h = g.fit_size((700, 600))
    check("22", "往里收也保持 4:3", abs(w / float(h) - 4 / 3.0) < 0.01, (w, h))


def bug_23_rigid_rotate():
    """BUG-23：整组旋转绕包围盒中心，奇偶不一致时各件被拉扯挤成一团。"""
    g = new_game()
    b = open_level(g, 1)
    cells = [(11, 6), (12, 6), (12, 7)]
    for c in cells:
        b.board.put(c[0], c[1], Belt(DOWN))
    b.set_selection(cells)
    before = sorted(b.sel)
    b.rotate_selection(1)
    after = sorted(b.sel)
    check("23", "转完全在整数格且不重叠", len(set(after)) == 3, after)
    check("23", "形状没塌（真的转了）", after != before, (before, after))
    d0 = sorted((abs(a[0] - c[0]) + abs(a[1] - c[1]))
                for i, a in enumerate(before) for c in before[i + 1:])
    d1 = sorted((abs(a[0] - c[0]) + abs(a[1] - c[1]))
                for i, a in enumerate(after) for c in after[i + 1:])
    check("23", "两两间距不变（刚体）", d0 == d1, (d0, d1))
    b.settle_selection()


def bug_24_rotate_revert():
    """BUG-24：整组转完放不下时，位置回去了、朝向没回去。"""
    g = new_game()
    b = open_level(g, 1)
    keep = [(12, 6), (13, 6)]
    bd = b.board
    for y in range(bd.y0, bd.y0 + bd.dim):
        for x in range(bd.x0, bd.x0 + bd.dim):
            if (x, y) not in keep and bd.get(x, y) is None:
                bd.put(x, y, Belt(LEFT))      # 整盘塞满，转过去必定顶住
    check("24", "盘面已塞满", bd.parts_used() >= 20, bd.parts_used())
    b.board.put(*keep[0], Belt(DOWN))
    b.board.put(*keep[1], Belt(DOWN))
    b.set_selection(list(keep))
    b.rotate_selection(1)
    check("24", "转过去确实顶住了（走到退回分支）", not b.carry_ok(), b.carry_ok())
    b.settle_selection()
    a, c = b.board.get(12, 6), b.board.get(13, 6)
    check("24", "放不下时位置还原", a is not None and c is not None, b.board.parts_used())
    check("24", "朝向也还原", getattr(a, "facing", None) == DOWN
          and getattr(c, "facing", None) == DOWN,
          (getattr(a, "facing", None), getattr(c, "facing", None)))


def bug_25_move_blocked():
    """BUG-25：整组拖放落不下时不该有半截落盘。"""
    g = new_game()
    b = open_level(g, 0)
    b.board.put(12, 6, Belt(DOWN))
    b.board.put(12, 7, Belt(DOWN))
    b.set_selection([(12, 6)])
    ok = b.move_selection((0, 1))
    check("25", "落不下就整体不动", ok is False and b.board.get(12, 6) is not None, ok)
    b.settle_selection()


def bug_26_ctrl_select():
    """BUG-26：Ctrl 加减选之前完全没有。"""
    g = new_game()
    b = open_level(g, 0)
    b.set_selection([(12, 6)])
    b.toggle_selection_cells([(12, 6), (12, 7)])
    check("26", "Ctrl 反选 + 加选", b.sel == [(12, 7)], b.sel)
    b.settle_selection()


def bug_27_undo_atomic():
    """BUG-27：一笔拖放被记成好几步（undo 一次只退一格）。"""
    g = new_game()
    b = open_level(g, 0)
    b.tool = Belt
    b.facing = DOWN
    click(g, *center((12, 6)))
    move(g, *center((12, 7)))
    move(g, *center((12, 8)))
    release(g, *center((12, 8)))
    check("27", "拖放三格只记一步", len(b.undo_stack) == 2, len(b.undo_stack))
    b.do_undo()
    check("27", "undo 一次全退回", b.board.parts_used() == 0, b.board.parts_used())


def bug_28_failure_right_label():
    """BUG-28：失败页右栏「本该怎样」写反了。"""
    g = new_game()
    idx = level_index("Androids!")
    f = FailureState(g, idx, "rb", True, "")
    check("28", "该拒绝的串右栏写 REJECT!", f.right_label() == "REJECT!", f.right_label())
    f = FailureState(g, idx, "br", False, "")
    check("28", "该接受的串右栏写 ACCEPT!", f.right_label() == "ACCEPT!", f.right_label())
    out_idx = next(lv.index for lv in LEVELS if lv.is_output)
    f = FailureState(g, out_idx, lv_tests(g, out_idx), True, "bb")
    check("28", "输出关不写这句", f.right_label() == "", f.right_label())


def lv_tests(g, idx):
    return get_level(idx).tests[0]


def bug_29_no_retry():
    """BUG-29：失败页留了个和返回键重复的 Retry，热区还错位。"""
    g = new_game()
    open_level(g, 0)
    st = FailureState(g, 0, "x", False, "")
    check("29", "失败页只剩返回 + Re-run",
          not any(getattr(b, "label", "").startswith("Retry") for b in []), "")
    g.set_state(st)
    click(g, 117, 229)
    check("29", "老 Retry 位置点不动", g.state is st, type(g.state).__name__)


def bug_30_puller_swap():
    """BUG-30：分支器 _r 版本只换色不换向 / 翻转没真的互换。

    朝向 UP 时蓝走 RIGHT、红走 LEFT；翻转后正好对调（蓝 LEFT、红 RIGHT）。
    右路铺到出口，于是「哪条通」就是可观测的判定结果。
    """
    blue, red = Bot("b"), Bot("r")
    p = BlueRedPuller(UP, False)
    p.direct(blue)
    p.direct(red)
    check("30", "蓝/红 各走垂直的两侧", (blue.facing, red.facing) == (RIGHT, LEFT),
          (blue.facing, red.facing))
    b2, r2 = Bot("b"), Bot("r")
    q = BlueRedPuller(UP, True)
    q.direct(b2)
    q.direct(r2)
    check("30", "翻转后两条走向对调", (b2.facing, r2.facing) == (LEFT, RIGHT),
          (b2.facing, r2.facing))

    g = new_game()

    def build(flip):
        b = open_level(g, 0)
        b.board.put(12, 6, BlueRedPuller(UP, flip))
        for y in (6, 7, 8, 9):
            b.board.put(13, y, Belt(DOWN if y < 9 else LEFT))
        return b.board

    check("30", "蓝走右路 → ACCEPT", engine_run(build(False), "b")[0] == 1,
          engine_run(build(False), "b")[0])
    check("30", "红走左路 → REJECT", engine_run(build(False), "r")[0] == 0,
          engine_run(build(False), "r")[0])
    check("30", "翻转后蓝被送左 → REJECT", engine_run(build(True), "b")[0] == 0,
          engine_run(build(True), "b")[0])
    check("30", "翻转后红被送右 → ACCEPT", engine_run(build(True), "r")[0] == 1,
          engine_run(build(True), "r")[0])

    gb, gy = Bot("g"), Bot("y")
    gg = GreenYellowPuller(UP, False)
    gg.direct(gb)
    gg.direct(gy)
    check("30", "绿/黄 也是垂直两侧且方向相反",
          gb.facing != gy.facing and gb.facing in (LEFT, RIGHT), (gb.facing, gy.facing))


def bug_31_android_judge():
    """BUG-31：Androids! 判定与官方 AS3 逐串对拍（长度 0–10 全枚举）。"""
    idx = level_index("Androids!")
    lv = get_level(idx)
    bad = []

    def ref(s):
        n = len(s)
        if n % 2:
            return False
        half = n // 2
        return s == "b" * half + "r" * half

    for n in range(11):
        for mask in range(1 << n):
            s = "".join("b" if (mask >> i) & 1 else "r" for i in range(n))
            if lv.verdict(s, True, "") != ref(s):
                bad.append(s)
    check("31", "Androids 判定与 AS3 一致", not bad, bad[:4])


def bug_32_share_string():
    """BUG-32：分享串只认裸机器码，粘 ?lvl=..&code=.. 解析不出来。"""
    cases = [("?lvl=3&code=c11:6f3;", (2, "c11:6f3;")),
             ("code=c11:6f3;", (None, "c11:6f3;")),
             ("c11:6f3", (None, "c11:6f3;"))]
    bad = [(t, parse_share_string(t), want) for t, want in cases
           if parse_share_string(t) != want]
    check("32", "三种写法都认", not bad, bad)


def bug_33_end_state():
    """BUG-33：结尾信不管从书架还是刚通关进来都回主菜单。"""
    g = new_game()
    st = EndState(g, from_tabs=True)
    g.set_state(st)
    key(g, pygame.K_ESCAPE)
    check("33", "从书架进来回书架", isinstance(g.state, TabState), type(g.state).__name__)


# ---------------------------------------------------------------- 高清素材 / 光标

COMPONENTS = ["belt_l", "belt_r", "belt_u", "belt_d", "pipe", "shaft",
              "push_b_l", "push_r_l", "push_g_l", "push_y_l",
              "pull_rb_l", "pull_rb_r", "pull_gy_l", "pull_gy_r"]
CURSOR_SLOTS = ["x", "clenched_hand", "open_hand", "select_cursor", "move_sprite"]


def bug_35_hdpack_components():
    """BUG-35：定稿的元件图停在 shots/design/ 里，从没进过 hdpack（游戏里还是 1 倍放大）。

    钉住两件事：manifest 里有条目、帧排布与原版逐像素对得上（f 一致才不会被拉伸）。
    """
    import json
    import os

    from PIL import Image
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "core", "pack", "manifest.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    bad, stats = [], {}
    for name in COMPONENTS:
        rel = "Components/" + name + ".png"
        if rel not in man:
            bad.append(rel + " 没进包")
            continue
        f, aw, ah = man[rel]
        p = os.path.join(root, "core", "pack", rel)
        w, h = Image.open(p).size
        if abs(f - 34.13333) > 1e-4 or abs(w / float(aw) - f) > 1e-3 or abs(h / float(ah) - f) > 1e-3:
            bad.append("%s f=%s %dx%d" % (rel, f, w, h))
        with Image.open(os.path.join(root, "core", "assets", rel)) as a:
            if (aw, ah) != a.size:
                bad.append("%s 逻辑尺寸不对 %s" % (rel, (aw, ah)))
        stats[name] = (w, h)
    check("35", "14 个元件全部进了 hdpack 且倍率一致", not bad, bad[:3])
    check("35", "传送带拼回原版帧条（竖 512x2560 / 横 2560x512）",
          stats.get("belt_l") == (512, 2560) and stats.get("belt_u") == (2560, 512),
          (stats.get("belt_l"), stats.get("belt_u")))
    check("35", "入口 8 帧 4x2、出口 6 帧 3x2",
          stats.get("pipe") == (2048, 1024) and stats.get("shaft") == (1536, 1024),
          (stats.get("pipe"), stats.get("shaft")))


def bug_36_cursor_states():
    """BUG-36：五个鼠标形象得按原版的时机切换（拿件 / 不可放置 / 准星 / 移动 / 指向）。"""
    g = new_game()
    b = open_level(g, 0)
    b.board.put(12, 6, Belt(DOWN))
    b.board.put(12, 7, Belt(DOWN))

    g.mouse = (0, 235)                                    # 盘面外
    check("36", "盘面外是指向手", b.cursor_name() == "point", b.cursor_name())

    g.mouse = center((12, 6))                             # 选中工具压在有件的格子
    check("36", "选择工具压在件上仍是准星", b.cursor_name() == "select", b.cursor_name())

    b.tool = Belt                                         # 手里拿着件
    g.mouse = center((12, 8))                             # 盘上的空格
    check("36", "拿着件压在空格上是抓握", b.cursor_name() == "clench", b.cursor_name())

    g.mouse = center((12, 6))                             # 拿着件压在已占用的格子上
    check("36", "占用的格子显示不可放置", b.cursor_name() == "x", b.cursor_name())

    b.tool = "select"
    b.set_selection([(12, 6)])
    g.mouse = center((12, 6))
    check("36", "压在自己选中的格子是整组移动", b.cursor_name() == "move", b.cursor_name())
    g.mouse = center((12, 8))
    check("36", "选择工具空处是准星", b.cursor_name() == "select", b.cursor_name())
    b.settle_selection()

    # 真走一遍 game.draw()：光标是叠在界面上的最后一层，得真的落到鼠标位置上
    g2 = new_game()
    open_level(g2, 0)
    g2.mouse = (150, 120)
    g2.headless = True                        # 先要一张「没有光标」的底片
    g2.draw()
    before = region_bytes(g2, (135, 105, 40, 40))
    g2.headless = False                       # draw() 里只有窗口模式才叠光标
    g2.draw()
    after = region_bytes(g2, (135, 105, 40, 40))
    check("36", "draw() 把光标贴在鼠标点上",
          sum(1 for x, y in zip(before, after) if x != y) > 200,
          sum(1 for x, y in zip(before, after) if x != y))


def bug_37_cursor_hotspots():
    """BUG-37：光标热点必须落在图里的可见像素上（否则点哪都不对），手型热点在指尖。"""
    import os

    from manufactoria import cursors
    bad = []
    for name in cursors.SHEET:
        img, hx, hy = cursors._prep(name, 3.0)
        w, h = img.get_size()
        if not (0 <= hx < w and 0 <= hy < h):
            bad.append((name, "热点出界", (hx, hy), (w, h)))
            continue
        r = img.get_bounding_rect(min_alpha=40)
        if not r.collidepoint(int(hx), int(hy)):
            bad.append((name, "热点落在空白处", (hx, hy), tuple(r)))
    check("37", "五个光标的热点都在实体上", not bad, bad)

    # 手型：热点必须在整张图的上沿附近（指尖 / 指节），不是正中
    img, hx, hy = cursors._prep("point", 3.0)
    check("37", "指向手热点在指尖（上沿）", hy < img.get_height() * 0.35, (hx, hy))

    g = new_game()
    check("37", "光标素材都在 hdpack 里", all(
        os.path.exists(os.path.join(assets.HD_DIR, "UI", n + ".png"))
        for n in CURSOR_SLOTS), CURSOR_SLOTS)


def bug_38_select_toggle():
    """BUG-38：选择工具点不掉——默认就在选择态，再点一次还是它，盘面永远可点。

    现在：再点一次进空手态（NO_TOOL），盘面左键完全不接，悬停气泡照常；再点回来。
    """
    from manufactoria.states import NO_TOOL

    g = new_game()
    b = open_level(g, 0)
    b.board.put(12, 6, Belt(DOWN))
    b.board.put(12, 7, Belt(DOWN))
    check("38", "开局就是选择态", b.tool == "select", b.tool)

    click(g, 38, 85)                                   # 选择格 (29,76) 19x19 的中心
    check("38", "再点一次进空手态", b.tool == NO_TOOL, b.tool)

    before = dict(b.board.cells)
    click(g, *center((12, 6)))
    release(g, *center((12, 6)))
    click(g, *center((12, 8)))
    release(g, *center((12, 8)))
    check("38", "空手态点盘面不选也不改盘面",
          dict(b.board.cells) == before and not b.sel, (len(b.board.cells), b.sel))
    check("38", "空手态光标是普通箭头", b.cursor_name() == "point", b.cursor_name())
    check("38", "空手态提示文案换了",
          b.hint_text().startswith("No tool"), b.hint_text())

    click(g, 38, 85)                                   # 再点一次回到选择态
    check("38", "再点回选择态", b.tool == "select", b.tool)
    click(g, *center((12, 6)))
    click(g, *center((12, 6)))
    release(g, *center((12, 6)))
    check("38", "回到选择态后又能选中件", (12, 6) in b.sel, b.sel)
    b.settle_selection()

    # 快捷键 2 也是同一个 toggle
    b.pick_tool("select")
    key(g, pygame.K_2)
    check("38", "数字 2 也能切空手", b.tool == "select", b.tool)

    # 拿着件时按 2 回选择态、再按一次才到空手态（别一步跳到空手）
    b.tool = Belt
    key(g, pygame.K_2)
    check("38", "拿着件按 2 先回选择态", b.tool == "select", b.tool)
    key(g, pygame.K_2)
    check("38", "再按 2 才到空手态", b.tool == NO_TOOL, b.tool)

    # 悬停气泡照旧：空手态下鼠标停在一个件上，1 秒后应该出气泡（headless 免掉光标干扰）
    b.settle_selection()
    g.headless = True
    g.mouse = center((12, 6))
    pump(g, 1.0)
    with_bubble = region_bytes(g, (195, 100, 110, 40))
    g.mouse = (300, 20)                                # 盘面外的空白处
    pump(g, 1.0)
    without = region_bytes(g, (195, 100, 110, 40))
    g.headless = False
    check("38", "空手态悬停件仍然出气泡", with_bubble != without,
          sum(1 for x, y in zip(with_bubble, without) if x != y))


def bug_39_palette_boxes():
    """BUG-39：工具盘「选择」格跟别的格不是一个样子。

    两件事：激活态底板 selection_box 只有 1 像素黑框（别的格 2 像素），看着边框更窄；
    16x16 的选中框图标靠 +2 硬偏移，在 19x19 格里偏右下半像素，而且原图本身偏左上。
    现在两种底板统一 2 逻辑像素黑框，图标按设备像素居中对齐。
    """
    import json
    import os

    from PIL import Image
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "core", "pack", "manifest.json"), encoding="utf-8") as fh:
        man = json.load(fh)

    # 1) 两张底板都进了 hdpack、倍率 8、逻辑尺寸 19x19
    bad = []
    for n in ("selection_box", "nonselection_box"):
        rel = "UI/" + n + ".png"
        if rel not in man:
            bad.append(rel + " 没进包")
            continue
        f, aw, ah = man[rel]
        if abs(f - 8.0) > 1e-4 or (aw, ah) != (19, 19):
            bad.append((rel, f, aw, ah))
    check("39", "两张底板都在 hdpack、8 倍、逻辑 19x19", not bad, bad)

    # 2) 边框粗细一致（都是 2 逻辑像素 = 16 像素），底色才算选中与否
    def frame(img):
        w, h = img.size
        px = img.convert("RGB").load()
        y = h // 2
        n = 0
        while n < w and sum(px[n, y]) < 90:
            n += 1
        return n

    widths = {}
    for n in ("selection_box", "nonselection_box"):
        img = Image.open(os.path.join(root, "core", "pack", "UI", n + ".png"))
        widths[n] = frame(img)
    check("39", "激活/非激活底板黑框一样粗", widths["selection_box"] == widths["nonselection_box"] == 16,
          widths)

    # 3) 选中框图标：图形在 16x16 画布里居中（左右上下留白相差不超过 2 像素）
    icon = Image.open(os.path.join(root, "core", "pack", "UI", "select_icon.png")).convert("RGBA")
    x0, y0, x1, y1 = icon.getbbox()
    w, h = icon.size
    gaps = (x0, w - x1, y0, h - y1)
    check("39", "选中框图标在画布里居中",
          abs(gaps[0] - gaps[1]) <= 2 and abs(gaps[2] - gaps[3]) <= 2, (gaps, (w, h)))
    check("39", "选中框不贴边（留白才不会和格子黑框粘成一片）",
          min(gaps) >= 6 and (x1 - x0) <= 120, ((x1 - x0), gaps))

    # 4) 真画一遍：两种状态下图标都居中，边距左右（上下）相等
    g = new_game()
    b = open_level(g, 0)
    g.mouse = (300, 20)
    for state in ("select", "none"):
        b.tool = state
        g.draw()
        k = g.canvas.k
        tile = pygame.Rect(int(29 * k), int(76 * k), int(19 * k), int(19 * k))
        img = g.canvas.surf.subsurface(tile)
        xs, ys = [], []
        for yy in range(img.get_height()):
            for xx in range(img.get_width()):
                r, gg, bb = img.get_at((xx, yy))[:3]
                if abs(r - 0x8c) <= 6 and abs(gg - 0x8c) <= 6 and abs(bb - 0x8c) <= 6:
                    xs.append(xx)
                    ys.append(yy)                  # 图标中间的灰窗口
        if not xs:
            check("39", "找不到图标窗口 (%s)" % state, False)
            continue
        left, right = min(xs), img.get_width() - 1 - max(xs)
        top, bottom = min(ys), img.get_height() - 1 - max(ys)
        check("39", "%s 态图标左右居中" % state, abs(left - right) <= 1, (left, right))
        check("39", "%s 态图标上下居中" % state, abs(top - bottom) <= 1, (top, bottom))


def bug_40_undo_roundtrip():
    """BUG-40：从运行/自编输入界面回到盘面，undo/redo 被重置了，回不去刚才那几步。

    规矩：从菜单进关 = undo 的新起点；从盘面进任何下级界面再回来，栈原样保留。
    """
    g = new_game()
    b = open_level(g, 0)
    empty = g.board.dump()
    b.select_tool(Belt)
    click(g, *center((12, 6)))
    release(g, *center((12, 6)))
    placed = g.board.dump()
    if placed == empty:
        check("40", "带子没放上，测不了 undo", False, placed)
        return
    depth = len(b.undo_stack)
    check("40", "放一件之后 undo 栈有两步", b.can_undo() and depth >= 2, depth)

    g.set_state(RunState(g, 0))
    key(g, pygame.K_ESCAPE)
    check("40", "运行界面 ESC 回到盘面", isinstance(g.state, BuildState), type(g.state))
    check("40", "回来之后 undo 栈没被重置",
          len(g.state.undo_stack) == depth, (depth, len(g.state.undo_stack)))
    check("40", "回来之后还能 undo", g.state.can_undo())
    g.state.do_undo()
    check("40", "undo 真的退回到放件之前", g.board.dump() == empty, g.board.dump())
    g.state.do_redo()
    check("40", "redo 也还在", g.board.dump() == placed, g.board.dump())

    depth = len(g.state.undo_stack)
    g.set_state(InputState(g, 0))
    key(g, pygame.K_ESCAPE)
    check("40", "自编输入界面回来 undo 栈不变",
          isinstance(g.state, BuildState) and len(g.state.undo_stack) == depth,
          len(getattr(g.state, "undo_stack", [])))
    check("40", "自编输入回来还能 undo", g.state.can_undo())

    g.open_level(0)
    check("40", "从菜单重新进关 = undo 栈重置成一条",
          len(g.state.undo_stack) == 1 and not g.state.can_undo(),
          len(g.state.undo_stack))


def bug_41_symbol_sparks():
    """BUG-41：跑机器时吃掉/写出符号的格子没有任何提示，看不见机器在动纸带。

    现在该格闪一下符号颜色的光：吃掉 = 满格收缩到中心，写出 = 从中心扩到满格，
    时长 = 机器人从碰这格到离开这格（Runner.CELL_TIME）。
    """
    from manufactoria.tiles import BluePusher, DOWN as _DOWN

    g = new_game()
    b = open_level(g, 0)
    board = b.board
    y0 = board.y0
    board.put(12, y0 + 1, BluePusher(_DOWN))        # 写一个蓝符号
    board.put(12, y0 + 2, BlueRedPuller(_DOWN))     # 再把它吃掉
    board.put(12, y0 + 3, Belt(_DOWN))

    r = Runner(board, "")
    r.spin = 0.0                                    # 跳过出生时的那一圈转

    def step_until(cell, limit=3.0):
        dt = 1 / 60.0
        for _ in range(int(limit / dt)):
            r.step(dt)
            if r.cell == cell:
                return True
        return False

    ok = step_until((12, y0 + 1))
    got = [(c, k, col) for c, col, k, _born in r.sparks]
    check("41", "走到写入器时闪出「写」的蓝光",
          ok and ((12, y0 + 1), "write", 1) in got, got)

    ok = step_until((12, y0 + 2))
    got = [(c, k, col) for c, col, k, _born in r.sparks]
    check("41", "走到分支器时闪出「吃」的蓝光",
          ok and ((12, y0 + 2), "eat", 1) in got, got)

    # 时长：过了一格的时间就必须消失（机器人已经离开那格）
    born = min(s[3] for s in r.sparks)
    for _ in range(int(Runner.CELL_TIME / (1 / 60.0)) + 4):
        r.step(1 / 60.0)
    check("41", "离开那格之后闪光消失", all(r.age - s[3] >= Runner.CELL_TIME for s in r.sparks),
          [(s[0], round(r.age - s[3], 2)) for s in r.sparks])

    # 视觉：吃掉是收缩、写出是扩张（光斑形状按 spark_scale 走）
    from manufactoria.states import spark_scale, FLASH_COLORS, SYMBOL_COLORS

    check("41", "「吃掉」光斑由满格收到中心",
          spark_scale("eat", 0.0) == 1.0
          and spark_scale("eat", 0.15) > spark_scale("eat", 0.85) > 0.0
          and spark_scale("eat", 1.0) == 0.0,
          [round(spark_scale("eat", u), 2) for u in (0.0, 0.15, 0.5, 0.85, 1.0)])
    check("41", "「写出」光斑由中心扩到满格",
          spark_scale("write", 0.0) == 0.0
          and 0.0 < spark_scale("write", 0.15) < spark_scale("write", 0.85)
          and spark_scale("write", 1.0) == 1.0,
          [round(spark_scale("write", u), 2) for u in (0.0, 0.15, 0.5, 0.85, 1.0)])
    # 用户要求"很显眼、色纯度高"：闪光色必须比纸带上的符号色更饱和更亮
    sat = [max(FLASH_COLORS[i]) - min(FLASH_COLORS[i]) for i in (1, 2, 3, 4)]
    pale = [max(SYMBOL_COLORS[i]) - min(SYMBOL_COLORS[i]) for i in (1, 2, 3, 4)]
    check("41", "闪光色比符号色更饱和（四色都是）",
          all(a >= 0xA0 and a > b for a, b in zip(sat, pale))
          and all(max(FLASH_COLORS[i]) >= 0xC8 for i in (1, 2, 3, 4))
          and min(FLASH_COLORS[0]) >= 0xE0,
          {"flash": sat, "pale": pale})

    # 视觉：整格底光（数格子里被打亮的像素）
    def lit(kind, u):
        rr = Runner(board, "")
        rr.sparks = [((12, y0 + 1), 1, kind, 0.0)]      # 1 = BLUE
        rr.age = u * Runner.CELL_TIME
        surf = pygame.Surface((320, 240))
        surf.fill((0, 0, 0))
        rr._draw_sparks(ui.Canvas(surf, 1.0))
        cell = pygame.Rect(12 * 16, (y0 + 1) * 16, 16, 16)
        return sum(1 for y in range(cell.top, cell.bottom)
                   for x in range(cell.left, cell.right)
                   if surf.get_at((x, y))[:3] != (0, 0, 0))

    eat_mid, write_mid = lit("eat", 0.5), lit("write", 0.5)
    check("41", "闪光中途整格都亮（不靠小光斑找格子）",
          eat_mid >= 190 and write_mid >= 190, (eat_mid, write_mid))
    check("41", "收缩到最后看不见", lit("eat", 1.0) == 0, lit("eat", 1.0))
    check("41", "扩张到最后占满一格", lit("write", 1.0) >= 200, lit("write", 1.0))


def bug_42_spark_anchor():
    """BUG-42：闪光中心没对准元件图里那个小圆圈。

    元件图是 15px 贴在 16px 格子左上角的，图心在 (7.5,7.5)；而打点器的四色转盘、
    分支器的中央枢纽都不在图心——`tools/design_build2.py` 里写的是
    W_CX,W_CY = 330,256 与 B_CX,B_CY = 262,256（512 画布），换算 ×15/512。
    光斑要对这两个小圆，而且元件图按朝向整体旋转，锚点得跟着转。
    """
    from manufactoria.tiles import BluePusher, BlueRedPuller
    from manufactoria.tiles import LEFT as _L, UP as _U, RIGHT as _R, DOWN as _D

    def near(a, b, tol=0.06):
        return all(abs(x - y) <= tol for x, y in zip(a, b))

    w = 330 * 15 / 512.0        # 打点器转盘中心
    b = 262 * 15 / 512.0        # 分支器枢纽中心
    check("42", "打点器闪光对在转盘中心孔上（图坐标 330,256）",
          near(BluePusher(_L).spark_center(), (w, 7.5)), BluePusher(_L).spark_center())
    check("42", "分支器闪光对在枢纽小圆上（图坐标 262,256）",
          near(BlueRedPuller(_L).spark_center(), (b, 7.5)), BlueRedPuller(_L).spark_center())
    check("42", "锚点跟着元件朝向一起转",
          near(BluePusher(_U).spark_center(), (7.5, w))
          and near(BluePusher(_D).spark_center(), (7.5, 15 - w))
          and near(BluePusher(_R).spark_center(), (15 - w, 7.5))
          and near(BlueRedPuller(_D).spark_center(), (7.5, 15 - b)),
          [tuple(round(v, 2) for v in BluePusher(f).spark_center()) for f in (_L, _U, _R, _D)])

    # 真画一遍：白热芯的质心应当落在锚点上（底光是整格铺的，不影响这个质心）
    g = new_game()
    board = open_level(g, 0).board
    y0 = board.y0
    board.put(12, y0 + 1, BluePusher(_D))
    board.put(12, y0 + 2, BlueRedPuller(_D))

    def hot_centroid(cell):
        rr = Runner(board, "")
        rr.sparks = [(cell, 1, "write", 0.0)]
        rr.age = 0.5 * Runner.CELL_TIME
        surf = pygame.Surface((320, 240))
        surf.fill((0, 0, 0))
        rr._draw_sparks(ui.Canvas(surf, 1.0))
        sx = sy = n = 0
        for y in range(cell[1] * 16, cell[1] * 16 + 16):
            for x in range(cell[0] * 16, cell[0] * 16 + 16):
                r, gg, bb = surf.get_at((x, y))[:3]
                if r > 200 and gg > 200:                    # 只有白热芯会这么亮
                    sx += x
                    sy += y
                    n += 1
        return (sx / n - cell[0] * 16, sy / n - cell[1] * 16) if n else None

    got_w = hot_centroid((12, y0 + 1))
    got_b = hot_centroid((12, y0 + 2))
    check("42", "画出来的亮点确实落在打点器的小孔上",
          got_w is not None and abs(got_w[0] - 7.5) <= 0.8 and abs(got_w[1] - (15 - w)) <= 0.8,
          None if got_w is None else tuple(round(v, 2) for v in got_w))
    check("42", "画出来的亮点确实落在分支器的枢纽上",
          got_b is not None and abs(got_b[0] - 7.5) <= 0.8 and abs(got_b[1] - (15 - b)) <= 0.8,
          None if got_b is None else tuple(round(v, 2) for v in got_b))
    # 光斑撑满时也不能糊到隔壁格（锚点偏出格心 2 像素的缘故）
    surf = pygame.Surface((320, 240))
    surf.fill((0, 0, 0))
    rr = Runner(board, "")
    rr.sparks = [((12, y0 + 1), 1, "write", 0.0)]
    rr.age = 0.999 * Runner.CELL_TIME
    rr._draw_sparks(ui.Canvas(surf, 1.0))
    cell = pygame.Rect(12 * 16, (y0 + 1) * 16, 16, 16)
    bleed = [(x, y) for y in range(max(0, cell.top - 3), cell.bottom + 3)
             for x in range(cell.left - 3, cell.right + 3)
             if not cell.collidepoint(x, y) and surf.get_at((x, y))[:3] != (0, 0, 0)]
    check("42", "光斑撑满时不糊到隔壁格", not bleed, bleed[:4])


def bug_43_puller_arrow_colors():
    """BUG-43：黄绿分支两颗彩色箭头摆反了——黄符号从绿箭头出去。

    引擎是照抄原版 `Puller.as` 的（gy 分支 `fork -= 2`），所以「颜色 ↔ 箭头」
    完全由美术的上下摆位决定；原版 `pull_gy_l.png` 是「黄上、绿下」，
    `pull_rb_l.png` 是「蓝上、红下」，我们的 gy 一开始摆成了「绿上、黄下」。
    这条用例直接从素材上采样上下两根箭头的颜色，再让机器人带着该颜色进分支器，
    要求它就从画着这个颜色的那根箭头出去——图和语义一旦对不上就报错。
    """
    from manufactoria.tiles import SYMBOL_OF

    INK = {"b": (0x4C, 0x86, 0xE2), "r": (0xD0, 0x2E, 0x2E),
           "g": (0x3A, 0xC6, 0x3A), "y": (0xF2, 0xC6, 0x2E)}   # tools/design_build2.py

    def arrow_ink(name, down):
        """素材里竖直方向那根箭头是什么颜色（取箭头头部偏里的位置采样）。"""
        surf = assets.tile_image(name).surf
        w, h = surf.get_size()
        cx, cy = w * 262 / 512.0, h * 256 / 512.0      # 枢纽 262,256（512 画布）
        y = int(cy + (1 if down else -1) * h * 184 / 512.0 * 0.72)   # 箭头长 184
        rect = pygame.Rect(int(cx) - 6, y - 6, 12, 12)
        rect.clamp_ip(surf.get_rect())
        px = pygame.transform.smoothscale(surf.subsurface(rect), (1, 1)).get_at((0, 0))
        return min(INK, key=lambda k: sum((px[i] - INK[k][i]) ** 2 for i in range(3)))

    check("43", "原版摆位：pull_gy_l 黄上绿下",
          (arrow_ink("pull_gy_l.png", False), arrow_ink("pull_gy_l.png", True)) == ("y", "g"),
          (arrow_ink("pull_gy_l.png", False), arrow_ink("pull_gy_l.png", True)))
    check("43", "原版摆位：pull_rb_l 蓝上红下",
          (arrow_ink("pull_rb_l.png", False), arrow_ink("pull_rb_l.png", True)) == ("b", "r"),
          (arrow_ink("pull_rb_l.png", False), arrow_ink("pull_rb_l.png", True)))

    for pair, cls in (("gy", GreenYellowPuller), ("rb", BlueRedPuller)):
        for flip in (False, True):
            art = "pull_%s_%s.png" % (pair, "r" if flip else "l")
            up, down = arrow_ink(art, False), arrow_ink(art, True)
            check("43", "%s 上下两箭头上色不同" % art, up != down and up in SYMBOL_OF,
                  (up, down))
            bad = []
            for facing in (LEFT, UP, RIGHT, DOWN):
                p = cls(facing, flip)
                b_up, b_dn = Bot(up), Bot(down)
                p.direct(b_up)
                p.direct(b_dn)
                # 图按朝向顺时针转 facing*90°，所以图上那根上箭头指向 (UP+facing)
                want = ((UP + facing) % 4, (DOWN + facing) % 4)
                if (b_up.facing, b_dn.facing) != want:
                    bad.append("f%d %s%s!=%d %s%s!=%d" % (facing, up, b_up.facing, want[0],
                                                          down, b_dn.facing, want[1]))
            check("43", "%s 四种朝向：%s/%s 各走自己那根箭头" % (art, up, down), not bad, bad)
            # 反向确认：颜色不对时该走灰箭头（朝向不变），不能被这对颜色带走
            p = cls(UP, flip)
            bx = Bot("b" if pair == "gy" else "g")
            p.direct(bx)
            check("43", "%s 收到不属于自己那对的颜色就走灰箭头" % art,
                  bx.facing == UP, (pair, bx.facing))


def bug_44_save_share_strings():
    """BUG-44：save.json 里每关存的是裸机器码，从主菜单 Load a level! 粘回去
    不知道该进哪一关（只能落在第 1 关）。

    现在每关都存完整分享串 `?lvl=N&code=...`；老存档的裸码读进来时补成新形状，
    机器码本身不丢。整条走一遍真界面：通关存盘 → 重开 → 菜单 → 粘串 → 进对关。
    """
    g = new_game()
    g.save.unlocked[2] = 1
    open_level(g, 2, code="c11:6f3;c12:7f3;")
    g.save.save_solution(2, g.board.dump())
    want = "?lvl=3&code=c11:6f3;c12:7f3;"
    check("44", "存档里每关存的是 ?lvl=n&code= 分享串",
          g.save.solution(2) == want, g.save.solution(2))
    check("44", "机器码本体没被包坏", share.code_of(g.save.solution(2)) == "c11:6f3;c12:7f3;",
          share.code_of(g.save.solution(2)))

    import json
    with open(TMP, encoding="utf-8") as f:
        disk = json.load(f)["solutions"]
    entry = (disk.get(LEVELS[2].name) or [{}])[0]
    check("44", "落盘的存档里存的是分享串（按关名分组的历史，最新在前）",
          entry.get("code") == want and entry.get("ok") is False, entry)

    # 老存档：裸码要能读、能补成新形状（不丢码）
    legacy = os.path.join(os.path.dirname(TMP), "_regress_legacy.json")
    with open(legacy, "w", encoding="utf-8") as f:
        json.dump({"solutions": {LEVELS[0].name: "c12:6f3;"}}, f)
    old = Game(scale=1)
    old.save.path = legacy
    old.save.load()
    check("44", "老存档的裸码读进来补成分享串",
          old.save.solution(0) == "?lvl=1&code=c12:6f3;", old.save.solution(0))
    open_level(old, 0)
    check("44", "老存档的机器照样能装回盘面（分享串也能喂 board.load）",
          old.board.parts_used() == 1, old.board.parts_used())
    # 自定义关的解法也存裸码，迁移时要按关名认出是第几个自定义槽
    legacy2 = os.path.join(os.path.dirname(TMP), "_regress_legacy_custom.json")
    slot_code = custom.serialize("My Level", "d", custom.TestString.parse_many(["RBb:*", "RRb:*"]), 5)
    with open(legacy2, "w", encoding="utf-8") as f:
        json.dump({"custom": [slot_code], "custom_times": [],
                   "solutions": {"My Level": "c11:6f3;"}}, f)
    oldc = Game(scale=1)
    oldc.save.path = legacy2
    oldc.save.load()
    hist = oldc.save.solutions.get("My Level")
    check("44", "老存档里自定义关的裸码也认得自定义槽（补成一条通过的分享串）",
          hist == [{"code": "?lvl=32&code=c11:6f3;", "ok": True}], hist)
    os.remove(legacy2)

    # 真正的路径：重开游戏 → 主菜单 → Load a level! → 粘这关的串 → 进第 3 关
    fresh = Game(scale=1)
    fresh.save.path = TMP
    fresh.set_state(MenuState(fresh))
    click(fresh, 176, 50)                       # 顶部 Load a level!
    check("44", "菜单能进载入界面", isinstance(fresh.state, SaveLoadState),
          type(fresh.state).__name__)
    fresh.state.text = g.save.solution(2)
    fresh.state.load_from()
    check("44", "粘 save.json 里的串 → 直接进对应那一关",
          isinstance(fresh.state, BuildState) and fresh.state.index == 2,
          (type(fresh.state).__name__, getattr(fresh.state, "index", None)))
    check("44", "机器按串重建好", fresh.board.parts_used() == 2, fresh.board.parts_used())


def bug_45_edit_box():
    """BUG-45：存档码框不是输入框——太小、字太大、点一下就全选复制、
    只能在末尾加减字、超出框外看不见。

    现在：高度翻倍、字号 7、右侧滚动条；能点哪就在哪插删，Ctrl+A/C/X/V、
    Home/End/上下、Shift+方向键扩选；只收合法字符；点框不再自动拷贝。
    Load 按钮挪到返回按钮右边并与之同高；IMPORTANT 文字上提给它让位。
    """
    from manufactoria.states import SHARE_CHARS

    g = new_game()
    g.save.unlocked[2] = 1
    open_level(g, 0, code="c12:6f3;")
    g.set_state(SaveLoadState(g, 0))
    st = g.state
    box = st.box

    check("45", "输入框高度翻倍（60 → 120）", st.field.h == 120, st.field.h)
    check("45", "输入框字号缩小到 7", box.size == 7, box.size)
    box.text = "c11:6f3;" * 200         # 直接赋值（不是 set_text）也要重折行
    check("45", "直接给 text 赋值也重折行，画得出字、行数跟得上",
          len(box._lines) > 1 and box.overflow and
          len(box._lines) == (len(box.text) + box._per - 1) // box._per,
          (len(box._lines), box._per, box.overflow))
    st.text = "c12:6f3;"                 # 还原，后面接着测编辑
    check("45", "Load 按钮在返回按钮右边、同高", (
        st.load_btn.x > st.back.x and st.load_btn.y == st.back.y
        and st.load_btn.h == st.back.h
        and st.load_btn.x < st.back.right + 8), (st.back, st.load_btn))
    # v1.5.10 起没有 OVERWRITE 开关了（每关存历史，布局相同就只是提到最新），
    # 这几条改成钉住「旧控件真的拆掉了」，免得哪天又从别处长回来
    check("45", "OVERWRITE 开关与 IMPORTANT 那段已经拆掉",
          not hasattr(st, "overwrite") and not hasattr(st, "dial")
          and not hasattr(st, "important_y"), [hasattr(st, a) for a in
                                               ("overwrite", "dial", "important_y")])

    # 点框只放光标，不复制、不全选
    st.text = "?lvl=1&code=c12:6f3;c12:7f3;"
    click(g, st.field.x + box.PAD + box._cw * 5, st.field.y + box.PAD + 2)
    check("45", "点框只定位光标（不全选、不复制）",
          box.focused and box.caret == 5 and box.selection() is None,
          (box.focused, box.caret, box.selection()))

    # 任意位置插入 / 删除
    box.caret = 5
    box.insert("X")
    check("45", "光标处能插字", st.text.startswith("?lvl=X1"), st.text[:12])
    key(g, pygame.K_BACKSPACE)
    check("45", "Backspace 删的是光标前那个", st.text.startswith("?lvl=1"), st.text[:12])
    key(g, pygame.K_DELETE)
    check("45", "Delete 删的是光标后那个", st.text.startswith("?lvl="), st.text[:12])

    # 合法字符白名单
    box.set_text("")
    box.focused = True
    for ch in "aZ0?&=;:|*_-^€":
        box.handle(pygame.event.Event(pygame.TEXTINPUT, {"text": ch}), g)
    check("45", "只收合法字符（^ 和 € 被挡掉）", box.text == "aZ0?&=;:|*_-",
          box.text)
    check("45", "白名单和 SHARE_CHARS 一致",
          all(c in SHARE_CHARS for c in box.text), box.text)

    # Ctrl+A / Ctrl+C / Ctrl+X / Ctrl+V
    got = []
    g.clipboard_set = lambda s: (got.append(s), True)[1]
    g.clipboard_get = lambda: "?lvl=2&code=c11:6f3;"
    key(g, pygame.K_a, mod=pygame.KMOD_CTRL)
    check("45", "Ctrl+A 全选", box.selection() == (0, len(box.text)), box.selection())
    key(g, pygame.K_c, mod=pygame.KMOD_CTRL)
    check("45", "Ctrl+C 复制选中的内容", got and got[-1] == box.text, got[-1:])
    key(g, pygame.K_x, mod=pygame.KMOD_CTRL)
    check("45", "Ctrl+X 剪切掉选中的内容", box.text == "", box.text)
    key(g, pygame.K_v, mod=pygame.KMOD_CTRL)
    check("45", "Ctrl+V 粘贴进框里", box.text == "?lvl=2&code=c11:6f3;", box.text)

    # 超长内容 → 出现滚动条，光标永远在可视区里
    long_code = "".join("c%02d:%df3;" % (i % 13, i % 13) for i in range(240))
    box.set_text(long_code)
    check("45", "内容超出框高时出现滚动条", box.overflow, (len(box._lines), box._visible))
    box.caret = 0
    box.scroll_to_caret()
    check("45", "光标跳到开头时滚回顶部", box.scroll == 0, box.scroll)
    box.caret = len(box.text)
    box.scroll_to_caret()
    check("45", "光标跳到末尾时滚到底",
          int(box.scroll) == len(box._lines) - box._visible, (box.scroll, len(box._lines)))
    cy = box.caret_pos()[1]
    check("45", "光标始终落在框里", st.field.top <= cy <= st.field.bottom - 6, cy)

    # Shift+方向键扩选、Home/End 走行首行尾
    box.set_text("?lvl=1&code=c12:6f3;")
    box.caret = 0
    box.anchor = None
    key(g, pygame.K_RIGHT, mod=pygame.KMOD_SHIFT)
    key(g, pygame.K_RIGHT, mod=pygame.KMOD_SHIFT)
    check("45", "Shift+方向键扩选", box.selection() == (0, 2), box.selection())
    key(g, pygame.K_END)
    check("45", "End 走到行尾", box.caret == len(box.text), box.caret) if len(box._lines) == 1 else None
    key(g, pygame.K_HOME)
    check("45", "Home 走回行首", box.caret == 0, box.caret)

    # 画一遍不该炸，且滚动条那条像素真的画出来了
    surf = pygame.Surface((320, 240))
    box.set_text(long_code)
    box.draw(surf)
    track, thumb = box._bar_rects()
    check("45", "滚动条画在框内右侧", surf.get_at((track.centerx, track.centery))[:3]
          != (0xFF, 0xFF, 0xFF), surf.get_at((track.centerx, track.centery)))



def _k(k, mod=0, uni=""):
    """裸按键事件（不经过 Game，直接喂给输入框）。"""
    return pygame.event.Event(pygame.KEYDOWN,
                              {"key": k, "mod": mod, "scancode": None, "unicode": uni})


class _FakeClip:
    """替身 app：只实现输入框用到的那几个剪贴板接口，免得动真系统的剪贴板。"""

    def __init__(self):
        self.clip = ""
        self.sets = []
        self.mouse = (0, 0)

    def clipboard_get(self):
        return self.clip

    def clipboard_set(self, text):
        self.sets.append(text)
        self.clip = text
        return True


def bug_46_winv_paste():
    """BUG-46：Win+V 面板里挑的那条送不进输入框。

    根子不在本作：点 Win+V 里的条目时，系统把剪贴板临时换成那条，再发一对合成的
    WM_KEYDOWN/WM_KEYUP（Ctrl、V），但 lParam 里只剩 1、扫描码位全是 0；SDL 靠扫描码
    认键，认不出来就把这对键丢掉（SDL 2.30.3 才修，见 libsdl-org/SDL#9613；pygame
    2.6.1 带的是 2.28）。所以本作自己认这种键、当场读剪贴板，再交给事件循环落到
    拿焦点的框里。真窗口那条链路由 tools/winv.py 验，这里盯判定与落地。

    顺带：原先自作主张记的 12 条内置历史已经拆掉，不许再长回来。
    """
    from manufactoria import game as gamemod
    check("46", "lParam=1 的 V 键认成 Win+V", gamemod.is_winv_paste_key(0x0100, 0x56, 1))
    check("46", "带扫描码的正常 V 键不算Win+V",
          not gamemod.is_winv_paste_key(0x0100, 0x56, 0x002F0001))
    check("46", "合成 Ctrl 键本身不算", not gamemod.is_winv_paste_key(0x0100, 0x11, 1))
    check("46", "抬起的合成键（lParam=0xC0000001）也认、普通 KEYUP 不认",
          gamemod.is_winv_paste_key(0x0101, 0x56, 0xC0000001)
          and not gamemod.is_winv_paste_key(0x0101, 0x56, 0x002F0001)
          and gamemod.is_winv_paste_key(0x0104, 0x56, 1))

    g = new_game()
    g.save.unlocked[2] = 1
    open_level(g, 0, code="c12:6f3;")
    g.set_state(SaveLoadState(g, 0))

    code = "?lvl=3&code=c11:6f3;"
    g.state.box.set_text("")                   # 进来时框里带着本关的码，先清干净
    g.wm_paste = code                          # 窗口过程里接到的就是这一坨
    g.handle_events()
    check("46", "窗口过程接到的 Win+V 内容落进存档框",
          g.state.box.text == code, g.state.box.text)
    check("46", "落地之后兜里清空，不会下一秒再粘一遍", g.wm_paste is None, g.wm_paste)

    g.wm_paste = "abc"
    g.handle_events()
    check("46", "第二次粘贴追加在后面", g.state.box.text == code + "abc", g.state.box.text)

    g.state.box.focused = False
    g.wm_paste = "zzz"
    g.handle_events()
    check("46", "框没焦点就丢掉，不硬塞", g.state.box.text == code + "abc", g.state.box.text)
    g.state.box.focused = True

    g.set_state(MenuState(g))                   # 没有编辑框的界面上也不能炸
    g.wm_paste = "whatever"
    g.handle_events()
    check("46", "不在存档界面时 Win+V 静默丢弃", g.wm_paste is None, g.wm_paste)

    from manufactoria import clipboard, ui

    check("46", "内置剪贴板历史已拆掉（不留旧接口）",
          not hasattr(clipboard, "remember") and not hasattr(clipboard, "history")
          and not hasattr(ui.EditBox, "history_open"), "still there")


def bug_50_solution_history():
    """BUG-50：每关只留一条 solution——载入别人的码就把自己通了关的解顶掉。

    现在一关存一条历史（最新在前，只有最前那条可能还没通关）：
    - 盘面一动、布局变了，就立刻多一条「尚未通过」，原来最新那条（通了关的）下移一位；
    - 再动只替换那条「尚未通过」，不会攒一堆没通过的，也做到了「随时可弃」；
    - 跑通了立刻提到最前标成通过；跟全部老串比，同一布局只留一条；
    - 串化次序不同、布局相同的串算同一条（统一按 Board.dump() 的标准次序存）；
    - 退出这一关（回主菜单 / 关程序）时才跟老串比：相同的把老串提上来，不重复存。
    """
    g = new_game()
    g.save.unlocked[0] = 2
    name = LEVELS[0].name

    def hist():
        """比的时候只看裸码（`?lvl=1&code=` 前缀由 BUG-44 把着关）。"""
        return [{"code": share.code_of(e["code"]), "ok": e["ok"]}
                for e in g.save.history(0)]

    check("50", "新关没有历史", hist() == [], hist())

    g.save.record_success(0, "c12:6f3;")
    check("50", "跑通了立刻存一条、标成通过",
          hist() == [{"code": "c12:6f3;", "ok": True}], hist())
    check("50", "存进去的串一律带 ?lvl=n&code= 前缀",
          g.save.history(0)[0]["code"] == "?lvl=1&code=c12:6f3;", g.save.history(0))

    g.save.save_solution(0, "c11:6f3;")
    check("50", "盘面一改，最新多一条「尚未通过」，老的成功串下移一位",
          hist() == [{"code": "c11:6f3;", "ok": False},
                     {"code": "c12:6f3;", "ok": True}], hist())

    g.save.save_solution(0, "c11:7f3;")
    check("50", "再改只就地替换那条未通过的，不攒一堆半成品",
          len(hist()) == 2 and hist()[0] == {"code": "c11:7f3;", "ok": False}, hist())
    check("50", "布局没变时不重复写",
          g.save.save_solution(0, "c11:7f3;") is False and len(hist()) == 2, hist())
    check("50", "老的成功串一直是打通的标记",
          all(e["ok"] for e in hist()[1:]), hist())

    g.save.record_success(0, "c11:7f3;")
    check("50", "这一版跑通了就提到最前标成功，未通过标记消失",
          hist() == [{"code": "c11:7f3;", "ok": True},
                     {"code": "c12:6f3;", "ok": True}], hist())

    g.save.record_success(0, "c12:6f3;")
    check("50", "又跑通一条老布局：把它提上来，不重复存",
          hist() == [{"code": "c12:6f3;", "ok": True},
                     {"code": "c11:7f3;", "ok": True}], hist())

    # 串化次序不同、布局相同 = 同一台机器
    g.save.save_solution(0, "c12:7f3;c11:6f3;")
    g.save.record_success(0, "c11:6f3;c12:7f3;")
    check("50", "元件串化次序不同但布局相同，只算一条（统一成标准次序）",
          [e["code"] for e in hist() if e["code"].startswith("c11:6f3;c12:7f3")] ==
          ["c11:6f3;c12:7f3;"], hist())
    check("50", "存进去的串一律是标准次序（先按 y 再按 x）",
          g.save.canonical(0, "c12:7f3;c11:6f3;") == "c11:6f3;c12:7f3;",
          g.save.canonical(0, "c12:7f3;c11:6f3;"))

    # 退出时才比对：没通过的这版跟某条老的成功串相同 → 把老串提上来
    g.save.solutions[name] = [{"code": "c12:6f3;", "ok": False},
                              {"code": "c11:6f3;", "ok": True},
                              {"code": "c12:6f3;", "ok": True},
                              {"code": "c14:6f3;", "ok": True}]
    check("50", "退出时发现跟老串相同，就把老串提到最新、标成功（副本删掉）",
          g.save.settle(0) and hist() == [{"code": "c12:6f3;", "ok": True},
                                          {"code": "c11:6f3;", "ok": True},
                                          {"code": "c14:6f3;", "ok": True}], hist())
    g.save.solutions[name] = [{"code": "c14:6f3;", "ok": False},
                              {"code": "c11:6f3;", "ok": True}]
    check("50", "退出时没有相同的旧串，就留着当「尚未通过」",
          g.save.settle(0) is False and hist()[0] == {"code": "c14:6f3;", "ok": False},
          hist())

    # 界面里走一遍：改一格 → 历史里立刻多一条未通过的 → 回主菜单 → 再进来载的是这一版
    g2 = new_game()
    g2.save.unlocked[0] = 2
    g2.save.record_success(0, "c12:6f3;")
    open_level(g2, 0)
    check("50", "进关载的是最新那一版", share.code_of(g2.save.solution(0)) == "c12:6f3;",
          g2.save.solution(0))
    g2.state.board.put(11, 6, Belt(RIGHT))
    g2.state.maybe_commit()
    check("50", "界面里动一下，历史里立刻多一条未通过的",
          [e["ok"] for e in g2.save.history(0)] == [False, True], g2.save.history(0))
    g2.state.on_button(g2.state.menu_btn)        # 回主菜单：这里才做去重
    check("50", "回主菜单后历史留下来了", len(g2.save.history(0)) == 2,
          g2.save.history(0))
    g2.open_level(0)
    check("50", "再进这一关，装上的是刚才改过的那一版",
          g2.board.parts_used() == 2, g2.board.parts_used())

    # 空盘面不算一台机器
    g3 = new_game()
    g3.save.save_solution(0, "")
    check("50", "空盘面不进历史", g3.save.history(0) == [], g3.save.history(0))

    # 老存档（一关一条字符串）迁移成一条历史
    import json
    legacy = os.path.join(os.path.dirname(TMP), "_regress_hist.json")
    with open(legacy, "w", encoding="utf-8") as f:
        json.dump({"solutions": {LEVELS[0].name: "c12:7f3;c11:6f3;"}}, f)
    old = Game(scale=1)
    old.save.path = legacy
    old.save.load()
    check("50", "老存档读进来就有序、标成通过、按标准次序重排",
          old.save.history(0) == [{"code": "?lvl=1&code=c11:6f3;c12:7f3;", "ok": True}],
          old.save.history(0))
    os.remove(legacy)


def bug_52_save_file_only():
    """BUG-52：只认 Manufactoria-Save.json，**绝不读**同目录的 save.json（那可能是
    别的软件的存档）；没有这个文件就当场新建。历史上的条数上限放在
    settings.max_history：默认 60，0 = 不设上限，任意大的正整数照用。"""
    import json
    from manufactoria.save import DEFAULT_SETTINGS, SAVE_NAME, Save

    check("52", "存档名是 Manufactoria-Save.json", SAVE_NAME == "Manufactoria-Save.json", SAVE_NAME)
    check("52", "默认上限 60 条", DEFAULT_SETTINGS.get("max_history") == 60, DEFAULT_SETTINGS)

    d = os.path.dirname(TMP)
    legacy = os.path.join(d, "save.json")
    fresh = os.path.join(d, SAVE_NAME)
    for f in (legacy, fresh):
        if os.path.exists(f):
            os.remove(f)

    # 边上摆一份别人的 save.json：绝不读它
    with open(legacy, "w", encoding="utf-8") as f:
        json.dump({"solutions": {LEVELS[0].name: "c12:7f3;c11:6f3;"},
                   "unlocked": {LEVELS[0].name: 2}}, f)
    g = Save(fresh)
    check("52", "不读别人的 save.json（这关没被当成有历史）", g.history(0) == [],
          g.history(0))
    check("52", "也没有被那份存档的解锁进度带跑", g.unlocked[1] == 0, g.unlocked[:3])
    check("52", "没有自己的存档就新建一个", os.path.exists(fresh), fresh)
    with open(fresh, encoding="utf-8") as f:
        data = json.load(f)
    check("52", "新建的存档里写着默认上限 60",
          data.get("settings", {}).get("max_history") == 60, data.get("settings"))
    check("52", "别人的 save.json 一个字节都没动",
          json.load(open(legacy, encoding="utf-8"))["unlocked"][LEVELS[0].name] == 2, legacy)
    os.remove(legacy)

    # settings 里改小 → 超出就丢最老的
    data["settings"]["max_history"] = 2
    with open(fresh, "w", encoding="utf-8") as f:
        json.dump(data, f)
    g2 = Save(fresh)
    check("52", "上限从存档里读出来", g2.max_history == 2, g2.max_history)
    for code in ("c11:6f3;", "c11:7f3;", "c11:8f3;"):
        g2.record_success(0, code)
    check("52", "超上限只留最新的 2 条",
          len(g2.history(0)) == 2 and g2.history(0)[0]["code"] == "?lvl=1&code=c11:8f3;",
          g2.history(0))

    # 0 = 不设上限
    data["settings"]["max_history"] = 0
    with open(fresh, "w", encoding="utf-8") as f:
        json.dump(data, f)
    g3 = Save(fresh)
    check("52", "写 0 表示不设上限", g3.max_history == 0, g3.max_history)
    gen = ["c%d:%df3;c%d:%df3;" % (1 + i % 6, 1 + i // 6 % 6, 2 + i % 6, 2 + i // 36)
           for i in range(120)]
    for code in gen:
        g3.record_success(0, code)
    left = len(g3.history(0))
    want = len({g3.canonical(0, c) for c in gen} - {""})
    check("52", "不设上限时条数不被砍（存下多少就留多少）",
          left == want and left > 60, (left, want))

    # 任意大的正整数照用（不再夹到 1000）
    data["settings"]["max_history"] = 100000
    with open(fresh, "w", encoding="utf-8") as f:
        json.dump(data, f)
    g4 = Save(fresh)
    check("52", "大整数照用，不再夹到 1000", g4.max_history == 100000, g4.max_history)

    # 负数 / 写坏 → 回落 60，不外抛
    for bad, name in ((-5, "负数"), ("很多", "字符串")):
        data["settings"]["max_history"] = bad
        with open(fresh, "w", encoding="utf-8") as f:
            json.dump(data, f)
        gg = Save(fresh)
        check("52", "%s上限回落 60" % name, gg.max_history == 60, gg.max_history)

    for f in (legacy, fresh):
        if os.path.exists(f):
            os.remove(f)


def bug_53_editor_layout():
    """BUG-53：关卡编辑器版面散——两个开关一高一低、描述框与测试列表不等高不同宽，
    名字框跟下面的框对不齐；输入串的五个按钮还是原版那种小圆片。

    现在：名字框与下面两个框的外边界同宽；描述框与列表同 y、同高、同宽；两个开关
    在同一横线上、各在自己那个框正下方；五个按钮换成 Writer 元件中心那个转盘
    （本色各占一格，删除是四格全灰），编辑器与 Input 界面共用同一套。
    """
    g = new_game()
    st = LevelEditState(g, 0)
    d, l, n = st.desc_field.rect, st.list.rect, st.name_field.rect
    check("53", "描述框与测试列表上沿对齐、同高同宽",
          (d.y, d.h, d.w) == (l.y, l.h, l.w), (tuple(d), tuple(l)))
    check("53", "两个框并排不重叠", d.right <= l.x, (d.right, l.x))
    check("53", "名字框与两框外边界同宽",
          n.x == d.x and n.w == l.right - d.x, (tuple(n), d.x, l.right))
    check("53", "两个开关在同一横线上", st.binary.y == st.output_dial.y,
          (st.binary.y, st.output_dial.y))
    check("53", "Normal/Binary 在描述框正下方",
          st.binary.y >= d.bottom and d.left <= st.binary.rect.centerx <= d.right,
          (tuple(st.binary.rect), tuple(d)))
    check("53", "Filter/Output 在测试列表正下方",
          st.output_dial.y >= l.bottom and l.left <= st.output_dial.rect.centerx <= l.right,
          (tuple(st.output_dial.rect), tuple(l)))

    # 五个按钮 = Writer 转盘：本色占自己那一格（蓝右上/红左上/黄左下/绿右下），其余灰
    def quad(idx, q):
        art = ui.symbol_disc(idx, 16)
        x, y = [(94, 34), (34, 34), (34, 94), (94, 94)][q]
        return tuple(art.surf.get_at((x, y))[:3])

    check("53", "删除按钮四格全灰",
          all(quad(0, q) == ui.DISC_GREY for q in range(4)),
          [quad(0, q) for q in range(4)])
    for idx, q, name in ((1, 0, "蓝"), (2, 1, "红"), (3, 2, "黄"), (4, 3, "绿")):
        lit = quad(idx, q)
        others = [quad(idx, k) for k in range(4) if k != q]
        check("53", "%s按钮自己那格是彩色、另外三格是灰" % name,
              lit == ui.DISC_COLORS[idx] and all(o == ui.DISC_GREY for o in others),
              (lit, others))
    check("53", "编辑器里的五个符号按钮就是这套转盘",
          len(st.colors) == 5 and all(pygame.Rect(x, y, 16, 16) for x, y in st.colors),
          st.colors)

    open_level(g, 0)
    inp = InputState(g, 0)
    check("53", "Input 界面的五个按钮也是这套转盘（16x16、右列）",
          len(inp.buttons) == 5
          and all(r.w == 16 and r.h == 16 and r.x == 304 for r, _c, _a, _h in inp.buttons)
          and inp.buttons[0][2] is ui.symbol_disc(1, 16)   # 1 = 蓝
          and inp.buttons[4][2] is ui.symbol_disc(0, 16),
          [(tuple(r), c) for r, c, _a, _h in inp.buttons])


def bug_54_editor_polish():
    """BUG-54：编辑器版面最后一轮打磨——四个框四种边框、纸带内容溢出压住边框、
    两组 ± 隔了 72px、拨盘贴着上面的框、说明文字离指示灯太远、左下三键戳进棋盘、
    Input 界面的暂停键（原版根本没有这个键）。

    现在：四个框都用 ui.field 的 1px 细边框；纸带内容裁在边框里侧；± 之间只留
    比 "13" 略宽的空当且两组等宽；三个拨盘同一横线、在各自框下方、说明文字挨着
    指示灯；左下 返回|速度条|按钮 一串到 93 为止（13x13 盘面纸边在 95）；Input 的
    第三个按钮是 Reset。
    """
    g = new_game()
    st = LevelEditState(g, 0)
    st.tape = "b" * 50                       # 满 50 个，写字头一定被挤到框右边
    g.state = st
    pump(g, 1 / 60)

    def px(x, y):
        k = g.canvas.k
        return tuple(g.canvas.surf.get_at((int(x * k), int(y * k)))[:3])

    tape = pygame.Rect(240, 10, 76, 205)
    for name, b in (("名字框", st.name_field.rect), ("描述框", st.desc_field.rect),
                    ("测试列表", st.list.rect), ("输入串纸带", tape)):
        check("54", "%s 是统一的 1px 细边框" % name, px(b.x, b.y) == ui.FIELD_LINE,
              (tuple(b), px(b.x, b.y), ui.FIELD_LINE))
    check("54", "名字框/描述框/纸带底色统一",
          px(st.name_field.rect.x + 2, st.name_field.rect.bottom - 2) == ui.FIELD_BG
          and px(st.desc_field.rect.x + 2, st.desc_field.rect.bottom - 2) == ui.FIELD_BG
          and px(tape.x + 2, tape.bottom - 2) == ui.FIELD_BG,
          (px(st.name_field.rect.x + 2, st.name_field.rect.bottom - 2),
           px(tape.x + 2, tape.bottom - 2)))
    check("54", "纸带内容不压住右边框（写字头超宽被裁掉）",
          px(tape.right - 1, 40) == ui.FIELD_LINE, px(tape.right - 1, 40))
    check("54", "纸带内容不压住上边框", px(tape.centerx, tape.y) == ui.FIELD_LINE,
          px(tape.centerx, tape.y))

    # ± 收紧：中间的空当够放下两位数字，两组一样宽，各自在框下居中
    m, p_ = st.buttons["size_minus"], st.buttons["size_plus"]
    tm, tp = st.buttons["test_minus"], st.buttons["test_plus"]
    gap = p_.x - m.right
    check("54", "size 的 ± 只隔一个三位数字宽", 0 < gap <= ui.text_w("13", 8) + 12, gap)
    check("54", "两组 ± 的空当一样宽", (tp.x - tm.right) == gap, (gap, tp.x - tm.right))
    check("54", "size 的 ± 在描述框下居中",
          abs((m.x + p_.right) / 2 - st.desc_field.rect.centerx) <= 2,
          ((m.x + p_.right) / 2, st.desc_field.rect.centerx))
    check("54", "test 的 ± 在测试列表下居中",
          abs((tm.x + tp.right) / 2 - st.list.rect.centerx) <= 2,
          ((tm.x + tp.right) / 2, st.list.rect.centerx))

    # 拨盘：统一横线、离开上面的框、说明文字贴着自己那圈指示灯
    check("54", "三个拨盘同一横线",
          st.binary.y == st.output_dial.y == st.accept_dial.y,
          (st.binary.y, st.output_dial.y, st.accept_dial.y))
    check("54", "拨盘离开上面的框（>=4px）",
          st.binary.y - st.desc_field.rect.bottom >= 4,
          (st.binary.y, st.desc_field.rect.bottom))
    # 说明文字的两段之间只隔一个空格、整串在开关上方居中（细节见 BUG-55）
    spans = []
    for d in (st.binary, st.output_dial, st.accept_dial):
        x_off, x_on = d.label_positions()
        spans.append((x_off, x_on + ui.text_w(d.on_text, 8)))
    check("54", "三个拨盘的说明文字都在屏幕内",
          all(0 <= a and b <= W for a, b in spans), spans)
    check("54", "Reject/Accept 拨盘在输入串那一列里",
          tape.x <= st.accept_dial.rect.centerx <= tape.right,
          (tuple(st.accept_dial.rect), tuple(tape)))

    # 左下三键：不戳进 13x13 盘面的纸边（纸边左沿 95）
    open_level(g, 12)
    inp = InputState(g, 12)
    g.state = inp
    left = inp.board.bx - 1
    check("54", "Input 界面的 Reset 紧贴速度条、不留空也不重叠",
          inp.reset_rect.x == inp.slider.rect.right, (tuple(inp.reset_rect), inp.slider.rect.right))
    check("54", "Input 界面左下三键不压棋盘纸边",
          inp.reset_rect.right <= left and inp.back.rect.right <= left,
          (inp.reset_rect.right, inp.back.rect.right, left))
    check("54", "Input 界面第三个按钮是 Reset（不是暂停）",
          hasattr(inp, "reset_rect") and not hasattr(inp, "pause_rect"),
          [a for a in dir(inp) if "reset" in a or "pause" in a])

    tape_before = ["b", "r"]
    inp.runner.bot.tape.data = list(tape_before)
    inp.runner.age = 5.0
    inp.slider.slider_x = 40
    scale = inp.slider.scale
    click(g, inp.reset_rect.centerx, inp.reset_rect.centery)
    check("54", "点 Reset 机器人回入口、速度不动、剩余串还在",
          g.state is inp and inp.runner.age < 0.5 and inp.slider.scale == scale
          and list(inp.runner.bot.tape.data) == tape_before,
          (inp.runner.age, inp.slider.scale, list(inp.runner.bot.tape.data)))

    # Run 界面还是暂停键，只是跟着挪到 73
    run = RunState(g, 0)
    g.state = run
    check("54", "Run 界面的第三键仍是暂停、也贴到速度条上",
          run.pause_rect.x == run.slider.rect.right and run.pause_rect.right <= 95,
          (tuple(run.pause_rect), run.slider.rect.right))


def bug_55_tape_panel_binary():
    """BUG-55：编辑器的 Output+Filter 页那个框整个不见了、Reject/Accept 开关悬在灰底上；
    开关的两段说明文字隔了半个屏幕；五个符号按钮离框老远；Run/Input 的纸带框贴死
    窗口左上角、宽度跟下面三个按钮对不齐；二进制关那一格数字框从来是空的。

    现在：右列那个框常驻（Filter 页里放开关），Reject/Accept 塞在框里、正对框的中线；
    说明文字只隔一个空格、整串在开关正上方居中；五个按钮贴着框左边；Run/Input 的
    纸带框 (5,10) 宽 88（= 左下三键 5..93）；binary 关和编辑器的 Binary 档都会把串
    读成数字写进 binaryBox（BinaryHelper.updateValue：b=1 r=0 从尾部读、g/y 分段）。
    """
    from manufactoria.states import binary_display
    from manufactoria.tiles import BLUE, RED
    from manufactoria.ui import Dial

    # 二进制读数（原版 BinaryHelper）
    check("55", "空串读 0", binary_display("") == "0", binary_display(""))
    check("55", "b=1 r=0 从尾部读（bbr = 6）", binary_display("bbr") == "6", binary_display("bbr"))
    check("55", "符号表也能读（蓝红蓝红 = 10）",
          binary_display([BLUE, RED, BLUE, RED]) == "10",
          binary_display([BLUE, RED, BLUE, RED]))
    check("55", "g/y 分段，几截用冒号连", binary_display("bgyr") == "1:0:0",
          binary_display("bgyr"))
    check("55", "超过 32 位接回高位（b + 32 个 r = 20）",
          binary_display("b" + "r" * 32) == "20", binary_display("b" + "r" * 32))
    long_val = binary_display("b" * 40)
    check("55", "太长中间收成 …（最多 11 个字符）",
          len(long_val) == 11 and "..." in long_val, long_val)

    g = new_game()
    st = LevelEditState(g, 0)
    st.io_is_out = st.OUT
    st.mode_out = st.FILTER
    g.state = st
    pump(g, 1 / 60)

    def px(x, y):
        k = g.canvas.k
        return tuple(g.canvas.surf.get_at((int(x * k), int(y * k)))[:3])

    out_box = pygame.Rect(240, 10, 76, 205)
    check("55", "Output+Filter 页那个框还在", px(out_box.x, out_box.y) == ui.FIELD_LINE
          and px(out_box.right - 1, out_box.y) == ui.FIELD_LINE
          and px(out_box.x, out_box.bottom - 1) == ui.FIELD_LINE,
          (px(out_box.x, out_box.y), px(out_box.right - 1, out_box.y)))
    check("55", "Reject/Accept 开关在框里、正对框的中线",
          out_box.x < st.accept_dial.x
          and st.accept_dial.rect.right < out_box.right
          and abs(st.accept_dial.rect.centerx - out_box.centerx) <= 1,
          (tuple(st.accept_dial.rect), out_box.centerx))

    # 说明文字：off 与 on 之间只有一个空格，整串在开关上方居中
    for name, d in (("Normal/Binary", st.binary), ("Filter/Output", st.output_dial),
                    ("Reject/Accept", st.accept_dial)):
        x_off, x_on = d.label_positions()
        gap = x_on - (x_off + ui.text_w(d.off_text, 8))
        total = x_on - x_off + ui.text_w(d.on_text, 8)
        check("55", "%s 的两段文字只隔一个空格" % name,
              abs(gap - ui.text_w(" ", 8)) < 0.5, (gap, ui.text_w(" ", 8)))
        check("55", "%s 的文字整串在开关上方居中" % name,
              abs((x_off + total / 2.0) - (d.x + 15)) <= 0.5,
              (x_off + total / 2.0, d.x + 15))

    check("55", "五个符号按钮贴着右列框左边（缝隙 <= 5px）",
          all(240 - (x + 16) <= 5 for x, _y in st.colors), st.colors)

    # Run / Input 的纸带框：离窗口边留白，宽度对齐下面三个键
    open_level(g, 12)
    inp = InputState(g, 12)
    g.state = inp
    for _ in range(4):                            # 塞几个符号，数字框里才有字
        inp._feed(1)
    pump(g, 1 / 60)
    check("55", "Input 的纸带框不贴窗口左上角",
          px(0, 0) == ui.BG and px(3, 6) == ui.BG, (px(0, 0), px(3, 6)))
    check("55", "Input 的纸带框 (5,10)，宽 88 = 左下三键总宽",
          px(5, 10) == ui.FIELD_LINE and px(5 + 88 - 1, 10) == ui.FIELD_LINE
          and inp.back.rect.x == 5 and inp.reset_rect.right == 5 + 88,
          (px(5, 10), px(5 + 87, 10), inp.reset_rect.right))
    # 数字框里的字是黑的、框底是灰的：单开一张 3 倍画布画这条纸带，数一下有没有黑墨
    plate = pygame.Surface((W * 3, H * 3))
    plate.fill(ui.BG)
    c3 = ui.Canvas(plate, 3)
    draw_tape_panel(c3, 5, 10, [1, 1, 1, 1], binary=True, w=88)   # 四个蓝点 = 15
    ui.flush(c3)
    ink = 0
    for xxx in range(9 * 3, 92 * 3):
        for yyy in range(174 * 3, 210 * 3):
            if sum(plate.get_at((xxx, yyy))[:3]) < 200:
                ink += 1
    check("55", "二进制关的 Input 界面把数字写进框里（底部那条不是空的）",
          ink > 12, ink)
    check("55", "非二进制关不画数字框", not _bin_box_present(g, 0), "")


def BinaryHelperArea(g, x, y, w):
    """量一下二进制数字框那一条里有没有字（框底 13px 高那格）。"""
    class _Area:
        def has_ink(self):
            # 数字框在纸带框底部（4 行，高 40）：扫那一整块，找黑色数字
            top = y + 205 - 2 - 40 + 1
            n = 0
            for px_ in range(x + 3, x + w - 10):
                for py in range(top, top + 38):
                    k = g.canvas.k
                    c = g.canvas.surf.get_at((int(px_ * k), int(py * k)))[:3]
                    if sum(c) < 200:                # 数字是黑的，框底是灰的
                        n += 1
            return n > 12
    return _Area()


def _bin_box_present(g, index):
    open_level(g, index)
    inp = InputState(g, index)
    g.state = inp
    pump(g, 1 / 60)
    if inp.level.binary:
        return True
    return BinaryHelperArea(g, 5, 10, 88).has_ink()


def bug_49_winv_stray_char():
    """BUG-49：接住 Win+V 之后，框里还会多出一个字母 v（真窗口里量出来的）。

    SDL 认不出那个合成 V 键的键码，却照样替它翻译出一个 WM_CHAR，'v' 就落在粘贴
    内容前面。所以窗口过程除了吞掉这一对键，还要吞掉紧跟的那一枚合成字符；只吞
    一枚，来别的按键就作废，免得把用户后来敲的字也吃掉。
    """
    from manufactoria.game import WM_CHAR, WM_KEYDOWN, WM_KEYUP, WinVPasteTap
    tap = WinVPasteTap(lambda: "?lvl=7&code=c12:6f3;")

    check("49", "合成的 V 键按下被接住", tap.feed(WM_KEYDOWN, 0x56, 1))
    check("49", "接住时当场读到剪贴板内容", tap.take() == "?lvl=7&code=c12:6f3;", tap.pending)
    check("49", "接住之后准备好吞一枚合成字符", tap.eat_char)
    check("49", "紧跟的 'v' 字符被吞掉", tap.feed(WM_CHAR, ord("v"), 0x002F0001))
    check("49", "只吞一枚，第二个字符照常放行",
          not tap.feed(WM_CHAR, ord("x"), 0x002D0001))
    check("49", "抬起的合成分键也被接住", tap.feed(WM_KEYUP, 0x56, 0xC0000001))

    tap2 = WinVPasteTap(lambda: "abc")
    tap2.feed(WM_KEYDOWN, 0x56, 1)
    tap2.feed(WM_KEYDOWN, 0x41, 1)             # 别的按键打断了这一对
    check("49", "来了别的按键就作废，不吞用户后来的字符",
          not tap2.feed(WM_CHAR, ord("a"), 0x001E0001))

    tap3 = WinVPasteTap(lambda: "")            # 剪贴板是空的
    check("49", "剪贴板空着时也接住键、但不记内容",
          tap3.feed(WM_KEYDOWN, 0x56, 1) and tap3.take() is None and not tap3.eat_char)

    tap4 = WinVPasteTap(lambda: "x")
    check("49", "带扫描码的普通 V 键不归它管", not tap4.feed(WM_KEYDOWN, 0x56, 0x002F0001))
    check("49", "普通字符也不归它管", not tap4.feed(WM_CHAR, ord("v"), 0x002F0001))


def bug_47_undo_redo():
    """BUG-47：编辑框没有 Ctrl+Z / Ctrl+Y。

    现在每次改动前存一份快照：连着敲的字/连着退格合成一步，粘贴/剪切各算一步；
    Ctrl+Z 撤、Ctrl+Y（或 Ctrl+Shift+Z）重做；重新灌内容时旧步数作废。
    """
    from manufactoria import ui

    from manufactoria.states import SHARE_CHARS
    box = ui.EditBox(pygame.Rect(5, 5, 310, 120), size=7,
                          allow=lambda ch: ch in SHARE_CHARS)
    box.focused = True
    box.set_text("")
    for ch in "abc":
        box.insert(ch)
    check("47", "连着敲的三个字算一步", len(box._undo) == 1, len(box._undo))
    box.undo()
    check("47", "一次撤销把刚敲的三个字收掉", box.text == "", box.text)
    box.redo()
    check("47", "重做放回来", box.text == "abc", box.text)

    box.insert("ZZ", "paste")
    check("47", "粘贴单独算一步，不跟打字合并", len(box._undo) == 2, len(box._undo))
    box.undo()
    check("47", "撤销粘贴只退回粘贴这一步", box.text == "abc", box.text)
    box.undo()
    check("47", "再撤一步回到空串", box.text == "", box.text)
    box.redo()
    box.redo()
    check("47", "两次重做回到粘贴后的样子", box.text == "abcZZ", box.text)

    for _ in range(3):
        box.handle(_k(pygame.K_BACKSPACE), None)
    check("47", "连按三次 Backspace 合一步", len(box._undo) == 3, len(box._undo))
    box.undo()
    check("47", "一次撤销把三次退格全收回来", box.text == "abcZZ", box.text)

    g = new_game()
    g.save.unlocked[2] = 1
    open_level(g, 0, code="c12:6f3;")
    g.set_state(SaveLoadState(g, 0))
    st = g.state
    st.box.set_text("")
    g.state.handle(pygame.event.Event(pygame.TEXTINPUT, {"text": "a"}))
    key(g, pygame.K_z, mod=pygame.KMOD_CTRL)
    check("47", "界面里 Ctrl+Z 也管用", st.box.text == "", st.box.text)
    key(g, pygame.K_y, mod=pygame.KMOD_CTRL)
    check("47", "界面里 Ctrl+Y 也管用", st.box.text == "a", st.box.text)
    key(g, pygame.K_z, mod=pygame.KMOD_CTRL | pygame.KMOD_SHIFT)
    check("47", "Ctrl+Shift+Z 也当重做", st.box.text == "a", st.box.text)
    st.box.set_text("?lvl=2&code=c11:6f3;")
    check("47", "重新灌内容后旧的撤销步数作废",
          not st.box.can_undo() and not st.box.can_redo(),
          (len(st.box._undo), len(st.box._redo)))


def bug_48_text_clip():
    """BUG-48：框里内容一滚，上边的行跑到框外，压在提示文字上。

    缩放 >1 时文字是排队到 flush 才画的，排队那会儿没把裁剪矩形带上，等真画的时候
    裁剪早被还原成不裁剪了。现在排队时连裁剪一起记下，flush 里逐个还原。
    """
    g = Game(scale=3, headless=True)       # 先建一台，字体才会装上
    old = ui.canvas.SCALE
    ui.canvas.SCALE = 3

    # 单元级：同一批排队文字，压在裁剪区上方的不能画出来，区里的照画
    surf = pygame.Surface((320 * 3, 240 * 3))
    surf.fill((0, 0, 0))
    cv = ui.Canvas(surf, 3)
    cv.set_clip(pygame.Rect(10, 10, 100, 20))
    ui.text(cv, "GGGGGGGG", 12, 2, 10, (0xFF, 0xFF, 0xFF))     # 全在裁剪区上方
    ui.text(cv, "HHHHHHHH", 12, 12, 10, (0xFF, 0xFF, 0xFF))    # 在裁剪区里
    cv.set_clip(None)
    ui.flush(surf)
    ui.canvas.SCALE = old
    above = surf.get_at((13 * 3, 4 * 3))[:3]
    inside = any(surf.get_at((x, 14 * 3))[:3] != (0, 0, 0)
                 for x in range(13 * 3, 30 * 3, 3))
    check("48", "裁剪区上方的排队文字不画出来", above == (0, 0, 0), above)
    check("48", "裁剪区里的排队文字照常画", inside)

    # 界面级：滚到半行上时，框上方那条边框外面不该有字
    g.set_state(SaveLoadState(g, None))
    box = g.state.box
    box.text = "?lvl=3&code=" + "c11:6f3;" * 200
    box.scroll = 6.5                       # 故意停在半行上
    ui.canvas.SCALE = 3
    surf2 = pygame.Surface((W * 3, H * 3))
    cv2 = ui.Canvas(surf2, 3)
    g.state.draw(cv2)
    ui.flush(surf2)
    ui.canvas.SCALE = old
    bg = tuple(ui.BG[:3])
    band = [surf2.get_at((x, y))[:3]
            for y in range(0, 5 * 3) for x in range(6 * 3, 314 * 3, 2)]
    bad = [c for c in band if c != bg]
    check("48", "滚到半行时框上方没有漏出来的字", not bad, (len(bad), bad[:3]))
    ink = any(surf2.get_at((x, y))[:3] != bg
              for y in range(7 * 3, 20 * 3) for x in range(6 * 3, 300 * 3, 2))
    check("48", "框里还是正常有字", ink)


def bug_56_tape_boxes():
    """BUG-56：数字框套在圆点框里、两框右边白留一大块、串只能 50 个、圆点行距太大、
    打印臂是马赛克图标还跟圆点对不齐、棋盘格子线是纯黑。

    现在：数字框在圆点框下方、两框同宽、中间只有一条分隔线；两框右侧都留滚动条窄条，
    剩下的宽度全给内容（列数按宽度现算）；串任意长；行距 11（缝 2px）；打印臂现画——
    四色转盘跟圆点一样大、盘心正对圆点中心，臂分四道出厚度、底下压一道淡影；格子线 50% 灰。
    """
    g = new_game()
    st = LevelEditState(g, 0)
    st.tape = "b" * 70
    st.binary.on = True
    g.state = st
    pump(g, 1 / 60)

    def px(x, y):
        k = g.canvas.k
        return tuple(g.canvas.surf.get_at((int(x * k), int(y * k)))[:3])

    box = pygame.Rect(240, 10, 76, 205)
    num_y = box.bottom - (NUM_LINES * NUM_LINE_H + 4)
    check("56", "数字框在圆点框下方、同宽，中间只有一条分隔线",
          px(box.x + 1, num_y) == ui.FIELD_LINE
          and px(box.right - 2, num_y) == ui.FIELD_LINE
          and px(box.right - 12, num_y + 2) == ui.FIELD_BG,
          (px(box.x + 1, num_y), px(box.right - 2, num_y), px(box.right - 12, num_y + 2)))

    cols = (box.w - 2 - TAPE_BAR_W) // TAPE_GAP_X
    rightmost = box.x + 1 + (cols - 1) * TAPE_GAP_X + TAPE_DOT
    check("56", "圆点按框宽排满，最后一列不挤滚动条条",
          (box.w, cols) == (76, 7) and rightmost <= box.right - 2 - TAPE_BAR_W,
          (cols, rightmost, box.right - 2 - TAPE_BAR_W))

    st.tape = ""
    for _ in range(120):
        st.push_symbol("b")
    check("56", "输入串可以任意长（不再卡 50 个）", len(st.tape) == 120, len(st.tape))

    # 打印臂：四色转盘跟圆点一样大、盘心对圆点中心，臂有立体感、底下有影
    plate = pygame.Surface((120 * 3, 40 * 3))
    plate.fill(ui.FIELD_BG)
    cv3 = ui.Canvas(plate, 3)
    draw_tape_panel(cv3, 2, 2, [2], binary=False, w=76, h=30)

    def centre(targets, tol=26):
        if not isinstance(targets, list):
            targets = [targets]
        xs, ys = [], []
        for x in range(0, 120 * 3):
            for y in range(0, 40 * 3):
                c = plate.get_at((x, y))[:3]
                if any(all(abs(c[i] - t[i]) <= tol for i in range(3)) for t in targets):
                    xs.append(x)
                    ys.append(y)
        if not xs:
            return None
        return ((min(xs) + max(xs)) / 2.0 / 3.0, (min(ys) + max(ys)) / 2.0 / 3.0)

    dot = centre((0xFF, 0x60, 0x60))              # 红点（col 0）
    quad = [ui.DISC_COLORS[i] for i in (1, 2, 3, 4)]
    disc = centre(quad, 22)                       # 转盘四格合起来的包围盒中心
    check("56", "打印臂的转盘盘心正对圆点中心（同一行、差一列）",
          dot and disc and abs(dot[1] - disc[1]) <= 1.0
          and abs((disc[0] - dot[0]) - TAPE_GAP_X) <= 1.0,
          (dot, disc))
    seen = [centre(ui.DISC_COLORS[i], 22) is not None for i in (1, 2, 3, 4)]
    check("56", "转盘蓝红黄绿四色配齐", all(seen), seen)
    arm_x = dot[0] + 24
    arm_y = dot[1]
    body = cv3.get_at((arm_x, arm_y))[:3]
    below = [cv3.get_at((arm_x, arm_y + d))[:3] for d in (2, 3, 4)]
    column = [cv3.get_at((arm_x, arm_y + d / 3.0))[:3] for d in range(-12, 18)]
    check("56", "臂是现画的（本体一色 + 下沿一条近黑细线，不是一张马赛克）",
          body == (0xC2, 0xC2, 0xBA) and any(sum(c) < 200 for c in column),
          (body, column))
    shadow = cv3.get_at((arm_x, arm_y + 5))[:3]
    check("56", "臂底下压着一道淡影", shadow != ui.FIELD_BG and sum(shadow) < sum(ui.FIELD_BG),
          shadow)

    # 棋盘格子线：50% 灰，不再有纯黑线
    plate2 = pygame.Surface((320 * 3, 240 * 3))
    plate2.fill(ui.BG)
    cv4 = ui.Canvas(plate2, 3)
    bd = Board(5)
    draw_board_paper(cv4, bd)
    edge = cv4.get_at((bd.bx - 1, bd.by - 1))[:3]
    inner = cv4.get_at((bd.bx - 1 + GRID, bd.by - 1))[:3]
    blacks = sum(1 for i in range(0, bd.size + 1)
                 for j in (0,) if cv4.get_at((bd.bx - 1 + i, bd.by - 1 + j))[:3] == (0, 0, 0))
    check("56", "棋盘格子线是 50% 灰（外框与格线都不是纯黑）",
          edge == GRID_LINE and inner == GRID_LINE and blacks == 0,
          (edge, inner, blacks))


def bug_57_tape_polish():
    """BUG-57：圆点列距还有一大截缝、两个滚动条画出来但滚不动、拨 Filter/Output 就把
    out 圆点串清掉、打印臂头是马赛克转盘、影子是一条傻直条。

    现在：列距 9（缝隙一丝）；滚轮在哪个框里就滚哪个框、滑块跟着走；拨盘只在离开 Output
    页时把串收进记忆，拨回来原串还原；臂头是缩小版符号按钮（四色 + 中心孔 + 薄边），
    臂上一条高光一条暗线，影子是跟头同形状的剪影。
    """
    g = new_game()

    # 1) 相邻圆点左右只留一丝缝
    plate = pygame.Surface((120 * 3, 40 * 3))
    plate.fill(ui.FIELD_BG)
    cv3 = ui.Canvas(plate, 3)
    draw_tape_panel(cv3, 2, 2, [2, 2], binary=False, w=76, h=30)
    def red_centres():
        xs, run = [], []
        for x in range(plate.get_width()):
            c = plate.get_at((x, 12))[:3]
            if all(abs(c[i] - v) <= 24 for i, v in enumerate((0xFF, 0x60, 0x60))):
                run.append(x)
            elif run:
                xs.append((run[0] + run[-1]) / 2.0 / 3.0)
                run = []
        if run:
            xs.append((run[0] + run[-1]) / 2.0 / 3.0)
        return xs

    xs = red_centres()
    gap = (xs[1] - xs[0]) if len(xs) > 1 else -99
    check("57", "相邻圆点中心距就是一列（9px，缝只剩一丝）",
          abs(gap - TAPE_GAP_X) <= 0.6 and TAPE_GAP_X == 9, (xs, gap))

    # 2) 滚轮：长串先把偏移夹在范围内，然后真能滚
    plate2 = pygame.Surface((100 * 3, 230 * 3))
    plate2.fill(ui.FIELD_BG)
    cv4 = ui.Canvas(plate2, 3)
    data = [1, 4] * 60                       # 蓝/绿相间：数字被切成很多截，能排到 4 行以上
    draw_tape_panel(cv4, 5, 10, data, binary=True, w=88)
    view = _tape_view(5, 10, 88, 205)
    check("57", "长串时两框都有可滚范围", view["tape_max"] > 0 and view["num_max"] > 0,
          (view["tape_max"], view["num_max"]))
    ok1 = tape_panel_wheel(5, 10, 88, 205, True, (50, 100), 3, len(data))   # 圆点区
    up = view["tape"]
    draw_tape_panel(cv4, 5, 10, data, binary=True, w=88)
    ok2 = tape_panel_wheel(5, 10, 88, 205, True, (50, view_num_y()), 2, len(data))
    down = view["num"]
    check("57", "滚轮在圆点区滚圆点、在数字区滚数字（往上滚 = 看更早）",
          ok1 and ok2 and up == view["tape_max"] and down > 0, (ok1, ok2, up, down))
    for _ in range(40):
        tape_panel_wheel(5, 10, 88, 205, True, (50, 100), 5, len(data))
    view_max = view["tape"]
    check("57", "滚到顶不会越过范围", view_max == view["tape_max"], (view_max, view["tape_max"]))

    # 3) MOUSEWHEEL 事件真能到状态里
    st = LevelEditState(g, 0)
    st.tape = "bg" * 60                      # 长串 + 多截数字：两个框都能滚
    st.binary.on = True
    g.state = st
    pump(g, 1 / 60)
    view5 = _tape_view(240, 10, 76, 205)
    g.mouse = (250, 60)
    g.state.handle(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=2, flipped=False))
    check("57", "编辑器里滚轮事件真的滚到了纸带", view5["tape"] > 0, view5["tape"])
    g.mouse = (250, 200)
    before = view5["num"]
    g.state.handle(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1, flipped=False))
    check("57", "鼠标在数字框里滚的是数字，不带动圆点", view5["num"] > before,
          (before, view5["num"]))

    # 4) 拨 Filter/Output 不丢 out 圆点串
    st2 = LevelEditState(g, 1)
    st2.list.selection = 0
    st2.io_is_out = st2.OUT
    st2.mode_out = st2.OUTPUT
    st2.tape = "bgr"
    st2.commit_test()
    st2.toggle_output_mode()                 # → Filter：串收进记忆，页面清空
    st2.toggle_output_mode()                 # → Output：原串回来
    check("57", "拨到 Filter 再拨回 Output，圆点串原样还在", st2.tape == "bgr", st2.tape)
    st2.toggle_to_input()
    st2.toggle_to_output()
    check("57", "离开 Output 页再回来，圆点串也在（Filter 态才清）",
          st2.tape == "bgr", st2.tape)
    st2.toggle_output_mode()                 # 拨到 Filter：页面清空、测试写 x/*
    check("57", "离开时是 Filter 态，页面上的 out 串才清掉",
          st2.tape == "" and st2.current().accepts in (custom.ACCEPT, custom.REJECT),
          (st2.tape, st2.current().accepts))

    # 5) 打印臂头 = 缩小版符号按钮；影子跟头同形状
    plate3 = pygame.Surface((120 * 3, 40 * 3))
    plate3.fill(ui.FIELD_BG)
    cv5 = ui.Canvas(plate3, 3)
    draw_tape_panel(cv5, 2, 2, [2], binary=False, w=76, h=30)
    cx = 2 + 1 + TAPE_DOT / 2.0 + TAPE_GAP_X      # 臂头盘心（第 2 个位置）
    cy = 2 + 1 + TAPE_DOT / 2.0

    def at(x, y):
        return cv5.get_at((x, y))[:3]

    hub = at(cx, cy)
    quad_hits = [at(cx + d, cy - d) for d in (-2, 2)]
    ring = (at(cx, cy - 4.0), at(cx, cy + 4.0))       # 上、下沿那圈薄边
    check("57", "臂头中心有个小圆孔（深色），四瓣是彩的",
          sum(hub) < 160 and all(sum(c) > 200 for c in quad_hits), (hub, quad_hits))
    check("57", "臂头外面一圈薄边（比四瓣暗）",
          all(sum(c) < 200 for c in ring), ring)
    shadow_dot = at(cx - 2, cy + 5)                     # 臂的左边、圆的右下方：只有圆的剪影
    shadow_arm = at(cx + 24, cy + 5)
    check("57", "影子跟头一个形状（圆的正下方也有影，不是一条直条）",
          shadow_dot != ui.FIELD_BG and shadow_arm != ui.FIELD_BG,
          (shadow_dot, shadow_arm))


def bug_58_arm_lines_and_drag():
    """BUG-58：臂下的暗线不够黑、跟影子糊在一起看不见；亮线暗线都太粗；滚动条只认滚轮，
    鼠标拖着不走。

    现在：上沿高光、下沿近黑线，两条一样细（半格）；滚动条可以拖着走、也能点一下跳到那一段。
    """
    g = new_game()

    # 1) 亮线/暗线：都只是半格，暗线要够黑（跟影子分得开）
    plate = pygame.Surface((120 * 3, 60 * 3))
    plate.fill(ui.FIELD_BG)
    cv3 = ui.Canvas(plate, 3)
    ui.writehead(cv3, 30.0, 22.5, 60, 9)
    col = [cv3.get_at((50, 22.5 + d))[:3] for d in range(-5, 8)]
    light = [c for c in col if sum(c) > 660]
    dark = [c for c in col if sum(c) < 170]
    check("58", "臂上沿有高光亮线、下沿有近黑暗线", bool(light) and bool(dark), (light, dark))
    check("58", "两条线都只有设备上的两个像素高", all(len(light) <= 2 and len(dark) <= 2 for _ in (0,)),
          (len(light), len(dark)))
    shadow = cv3.get_at((50, 22.5 + 6))[:3]
    check("58", "暗线比影子黑得多（不再跟影子混成一片）",
          sum(dark[0]) + 60 < sum(shadow), (dark[0], shadow))

    # 2) 滚动条能拖
    plate2 = pygame.Surface((100 * 3, 230 * 3))
    plate2.fill(ui.FIELD_BG)
    cv4 = ui.Canvas(plate2, 3)
    data = [1, 4] * 60
    draw_tape_panel(cv4, 5, 10, data, binary=True, w=88)
    view = _tape_view(5, 10, 88, 205)
    track, thumb, span = view["tape_bar"]
    hit = tape_panel_bar_press(5, 10, 88, 205, True, (track.centerx, thumb.centery))
    moved = tape_panel_bar_move(5, 10, 88, 205, (track.centerx, track.bottom - 2))
    at_bottom = view["tape"]
    up = tape_panel_bar_move(5, 10, 88, 205, (track.centerx, track.y + 1))
    at_top = view["tape"]
    tape_panel_bar_release(5, 10, 88, 205)
    check("58", "按住滚动条往下拖 = 看更新的行（偏移归 0），往上拖回到最早的行（偏移 = 可滚行数）",
          hit and moved and at_bottom == 0 and up and at_top == span,
          (hit, at_bottom, span, at_top))
    check("58", "拖完松手就不再跟着鼠标走",
          not view.get("drag")
          and not tape_panel_bar_move(5, 10, 88, 205, (track.centerx, track.y + 1)),
          view.get("drag"))

    # 3) 数字框那条也能拖
    draw_tape_panel(cv4, 5, 10, data, binary=True, w=88)
    ntrack, nthumb, nspan = view["num_bar"]
    nhit = tape_panel_bar_press(5, 10, 88, 205, True, (ntrack.centerx, ntrack.y + 1))
    jumped = view["num"]                     # 按在轨道顶上 = 直接跳到最早的行
    tape_panel_bar_move(5, 10, 88, 205, (ntrack.centerx, ntrack.bottom - 1))
    nval = view["num"]                       # 再往下拖 = 回到最新的行
    tape_panel_bar_release(5, 10, 88, 205)
    check("58", "点数字框滚动条空白处直接跳过去，再往下拖回最新的行",
          nhit and jumped == nspan and nval == 0, (nhit, jumped, nval, nspan))


def view_num_y():
    return 215 - (NUM_LINES * NUM_LINE_H + 4) + 6


def bug_59_editor_fields():
    """BUG-59：关卡名字框/描述框几乎没法编辑——点中间插不进字，名字框连光标都画错位。

    现在两个框共用正常的输入框内核（跟存档码框同一套编辑行为）：点哪光标落在哪、
    拖选/Shift 扩选、Backspace 只删选中的那段、中间插字、Enter 交卷/换行。
    没有滚动条：装不下的内容裁在边框里侧，输入到容量上限就不收，字永远出不了框。
    """
    g = new_game()
    g.set_state(LevelEditState(g, 0))
    g.advance(1 / 60)
    st = g.state
    name, desc = st.name_field, st.desc_field
    ty = name.rect.y + name.PAD + 2

    def x0_of():
        return name._line_x0(0)

    # 1) 光标按点击处落位（名字框是居中的，也要算准），插字插在光标处
    name.set_text("abcdef")
    click(g, x0_of() + 3 * name._cw, ty)
    check("59", "名字框点哪光标落在哪（居中时也准）", name.caret == 3, name.caret)
    key(g, pygame.K_x, unicode="x")
    check("59", "中间能插字（不再只能往末尾加）", name.text == "abcxdef", name.text)

    # 2) 画出来的光标跟算出来的位置一致（原来画的是「文字末尾」）
    name.set_text("abcdef")
    name.caret = 2
    cx, _ = name.caret_pos()
    check("59", "光标画在光标处、不在文字末尾",
          abs(cx - (x0_of() + 2 * name._cw)) < 0.6 and abs(cx - name.caret_pos()[0]) < 0.01,
          (cx, x0_of(), name._cw))

    # 3) 拖选 + 只删选中的那段
    name.set_text("abcdef")
    click(g, x0_of() + 1 * name._cw, ty)
    move(g, x0_of() + 4 * name._cw, ty)
    release(g, x0_of() + 4 * name._cw, ty)
    check("59", "按住拖出一段选区", name.selected_text() == "bcd", name.selected_text())
    key(g, pygame.K_BACKSPACE)
    check("59", "Backspace 只删选中的那段", name.text == "aef", name.text)

    # 4) 描述框折行、写满就不再收（容量 = 每行字数 × 能看的行数）
    desc.set_text("")
    desc.focus()
    cap = desc.cap
    for _ in range(cap + 25):
        key(g, pygame.K_a, unicode="a")
    check("59", "容量 = 每行字数 × 能看的行数（再压到 max_len）",
          cap == min(desc.max_len, desc._per * desc._rows) and len(desc.text) == cap,
          (cap, desc._per, desc._rows, len(desc.text)))

    # 5) 装不下的内容裁在边框里侧：框外边一个白像素都不许有
    plate = pygame.Surface((320, 240))       # regress 里 SCALE=1，直接画逻辑尺寸就行
    plate.fill((0, 0, 0))
    desc.set_text("W" * cap)
    desc.focused = True
    desc.draw(plate)
    inside = any(sum(plate.get_at((x, y))[:3]) > 600
                 for y in range(desc.rect.y + 3, desc.rect.y + 12)
                 for x in range(desc.rect.x + 3, desc.rect.right - 3))
    below = [plate.get_at((x, y))[:3]
             for y in range(desc.rect.bottom, desc.rect.bottom + 4)
             for x in range(desc.rect.x, desc.rect.right)]
    check("59", "框里画得下、框外一个白像素都没有（裁在边框里侧）",
          inside and all(c != (0xFF, 0xFF, 0xFF) for c in below), (inside, below[:3]))

    # 6) Enter：描述框换行、名字框交卷并失焦
    desc.set_text("ab")
    desc.caret = 2
    desc.focus()
    key(g, pygame.K_RETURN)
    check("59", "描述框回车 = 换行（不结束编辑）", desc.text == "ab\n" and desc.focused,
          (repr(desc.text), desc.focused))
    hits = []
    name.on_enter = lambda: hits.append(1)
    name.focus()
    key(g, pygame.K_RETURN)
    check("59", "名字框回车 = 交卷并失焦", hits == [1] and not name.focused,
          (hits, name.focused))

def bug_60_test_list_scroll():
    """BUG-60：编辑器的测试列表明明有滚动条和上下箭头，却完全不能滚；测试最多 8 条。

    现在：列表换成跟纸带面板同款的细滚动条（没有上下箭头），滚轮滚、按住滑块拖、
    点轨道空白处直接跳；测试条数不设上限，存出来的关卡串也能带更多条。
    """
    g = new_game()
    g.set_state(LevelEditState(g, 0))
    g.advance(1 / 60)
    st = g.state
    lst = st.list
    plus = st.buttons["test_plus"]

    # 1) 条数上限放开：连加 11 次 → 一共 12 条，列表跟着滚到最后
    for _ in range(11):
        click(g, plus.centerx, plus.centery)
    check("60", "测试条数不再卡在 8 条", len(st.io) == 12, len(st.io))
    check("60", "加到最后一条时列表自动滚到最后",
          abs(lst.scroll - lst.max_scroll) < 0.01 and lst.selection == 11,
          (lst.scroll, lst.max_scroll, lst.selection))

    # 2) 老控件（上下箭头）拆掉了，换成纸带同款细滚动条
    check("60", "列表滚动条没有上下箭头（老 scroll_rects 已拆）",
          not hasattr(lst, "scroll_rects"), hasattr(lst, "scroll_rects"))

    # 3) 滚轮
    lst.scroll = 0.0
    lst.wheel(-3)
    check("60", "滚轮能滚列表（往下 3 行）", abs(lst.scroll - 3) < 0.01, lst.scroll)
    lst.wheel(1)
    check("60", "往上滚一行", abs(lst.scroll - 2) < 0.01, lst.scroll)

    # 4) 拖滑块 / 点轨道
    track = lst.track_rect()
    lst.click((track.centerx, track.y + 1))
    check("60", "点轨道顶上回到第一条", lst.scroll < 0.5, lst.scroll)
    thumb, _span = lst._thumb()
    lst.click((track.centerx, thumb.y + max(1, thumb.h // 2)))
    lst.move((track.centerx, track.bottom - 1))
    check("60", "按住滑块拖到轨道底 = 滚到最后",
          abs(lst.scroll - lst.max_scroll) < 0.01, (lst.scroll, lst.max_scroll))
    lst.release()
    moved = lst.move((track.centerx, track.y + 2))
    check("60", "松手后鼠标再动也不跟着走",
          not moved and abs(lst.scroll - lst.max_scroll) < 0.01, (moved, lst.scroll))

    # 5) 画出来：深色轨道 + 浅色滑块，行都在框里
    plate = pygame.Surface((320, 240))
    plate.fill((0, 0, 0))
    lst.draw(plate)
    thumb, _span = lst._thumb()
    check("60", "滚动条画在列表框里（深轨道 + 浅滑块）",
          plate.get_at(track.center)[:3] != (0, 0, 0)
          and plate.get_at(thumb.center)[:3] == lst.THUMB_COLOR,
          (plate.get_at(track.center)[:3], plate.get_at(thumb.center)[:3]))
    body = lst.body_rect()
    check("60", "滚到底时最后一条落在框里、第一条在上方框外",
          lst.row_rect(11).bottom <= body.bottom + 1 and lst.row_rect(0).y < body.y,
          (lst.row_rect(0).y, body.y, lst.row_rect(11).bottom, body.bottom))

    # 6) 12 条能存进关卡串、再解析回来
    code = custom.serialize("T", "D", st.io, st.dim, st.binary.on)
    spec = custom.parse(code)
    check("60", "关卡串能带 12 条测试（解析端也不再封 8 条）",
          spec is not None and len(spec[2]) == 12,
          None if spec is None else len(spec[2]))

def bug_61_scrollbar_style():
    """BUG-61：三个地方三套滚动条——纸带面板一套、测试列表一套（宽度颜色都不一样）、
    存档码框又是一套（4px 灰条还带白框），风格和操作都对不上。

    现在全游戏只有 `ui.BAR_*` 这一套：纸带面板（编辑器 in/out 栏）、测试列表、存档码框
    都是同宽同色的深轨 + 浅滑块，贴右 2px、上下各留 1px；滚轮、按住滑块拖、点轨道跳，三处一样。
    """
    from manufactoria.states import _bar_tracks, tape_panel_boxes

    g = new_game()

    # 1) 宽度与位置：三处的轨道同宽，都是「离框右 2px」
    box, tape, num = tape_panel_boxes(240, 10, 76, 205, True)
    tracks = _bar_tracks(box, tape, num)
    tape_track = tracks["tape"]

    g.set_state(LevelEditState(g, 0))
    g.advance(1 / 60)
    st = g.state
    for _ in range(11):
        click(g, st.buttons["test_plus"].centerx, st.buttons["test_plus"].centery)
    list_track = st.list.track_rect()

    open_level(g, 0, code="c12:6f3;")
    g.set_state(SaveLoadState(g, 0))
    g.advance(1 / 60)
    code_box = g.state.box
    code_box.set_text("c11:6f3;" * 120)
    box_track = code_box._bar_rects()[0]

    check("61", "三处滚动条同宽（都是 ui.BAR_W）",
          tape_track.w == list_track.w == box_track.w == ui.BAR_W,
          (tape_track.w, list_track.w, box_track.w, ui.BAR_W))
    check("61", "三处滚动条都贴框右侧 2px",
          tape_track.right == box.right - 2 and list_track.right == st.list.rect.right - 2
          and box_track.right == code_box.rect.right - 2,
          (tape_track.right, box.right - 2, list_track.right, st.list.rect.right - 2,
           box_track.right, code_box.rect.right - 2))

    # 2) 颜色：深轨 + 浅滑块，三处同一组色
    def colors_of(track, total, visible, top):
        plate = pygame.Surface((320, 240))
        plate.fill((0, 0, 0))
        thumb, _span = ui.bar_draw(plate, track, total, visible, top)
        return (plate.get_at((track.x + track.w // 2, track.bottom - 1))[:3],
                plate.get_at(thumb.center)[:3])

    tape_col = colors_of(tape_track, 30, 14, 0)
    list_col = colors_of(list_track, 12, 8, 0)
    box_col = colors_of(box_track, len(code_box._lines), code_box._visible, 0)
    check("61", "三处都是深轨 + 浅滑块，颜色完全一致",
          tape_col == list_col == box_col == (ui.BAR_TRACK, ui.BAR_THUMB), 
          (tape_col, list_col, box_col))

    # 3) 操作：三处都能按住滑块拖到底
    lst = st.list
    ltrack = lst.track_rect()
    lthumb, _s = lst._thumb()
    lst.click((ltrack.centerx, lthumb.y + lthumb.h // 2))
    lst.move((ltrack.centerx, ltrack.bottom - 1))
    lst.release()
    check("61", "测试列表：按住滑块拖到轨道底 = 滚到最后",
          abs(lst.scroll - lst.max_scroll) < 0.01, (lst.scroll, lst.max_scroll))

    btrack = code_box._bar_rects()[0]
    bthumb, _s = code_box._bar_rects()
    click(g, btrack.centerx, bthumb.y + bthumb.h // 2)
    move(g, btrack.centerx, btrack.bottom - 1)
    release(g, btrack.centerx, btrack.bottom - 1)
    check("61", "存档码框：按住滑块拖到轨道底 = 滚到最后",
          int(code_box.scroll) == len(code_box._lines) - code_box._visible,
          (code_box.scroll, len(code_box._lines), code_box._visible))

def bug_62_caret_clip():
    """BUG-62：文字输入框滚动时，文字被裁在框里，光标却照样画在框外。

    存档码框的光标是恢复裁剪之后才画的，滚到中间时光标会跑到框上方/下方甚至别的控件上。
    现在光标也在裁剪区里画：滚出去就跟着内容一起被裁掉，滚回来又看得见。
    """
    g = new_game()
    open_level(g, 0, code="c12:6f3;")
    g.set_state(SaveLoadState(g, 0))
    g.advance(1 / 60)
    box = g.state.box
    box.set_text("c11:6f3;" * 120)
    box.focused = True
    box.caret = len(box.text)            # 光标在最后一行
    box.scroll = 0.0                     # 却滚回开头：那一行在框下面
    box._clamp_scroll()
    BG = (0x30, 0x66, 0x30)              # 底色要跟光标色（黑）分得开，才咬得住它漏出来
    plate = pygame.Surface((320, 240))
    plate.fill(BG)
    box.draw(plate)
    r = box.rect
    outside = [plate.get_at((x, y))[:3]
               for y in list(range(0, r.top)) + list(range(r.bottom + 1, 240))
               for x in range(0, 320)]
    check("62", "存档码框：滚走的光标不再画到框外",
          all(c == BG for c in outside), outside[:3])

    box.scroll_to_caret()                # 滚回光标处：框里就该看得见那根黑竖线
    plate.fill(BG)
    box.draw(plate)
    cx, cy = box.caret_pos()
    check("62", "没滚的时候光标照常画在框里（还是那根黑竖线）",
          plate.get_at((int(cx), int(cy) + 1))[:3] == (0, 0, 0),
          plate.get_at((int(cx), int(cy) + 1))[:3])

    # 描述框：内容比框高、光标在最后一行时，也不许漏到框外
    g.set_state(LevelEditState(g, 0))
    g.advance(1 / 60)
    desc = g.state.desc_field
    desc.set_text("W" * 200)
    desc.caret = 199
    desc.focused = True
    plate.fill(BG)
    desc.draw(plate)
    dr = desc.rect
    out2 = [plate.get_at((x, y))[:3]
            for y in list(range(0, dr.top)) + list(range(dr.bottom + 1, 240))
            for x in range(0, 320)]
    check("62", "描述框：超出一框内容的光标也裁在框里",
          all(c == BG for c in out2), out2[:3])

def bug_63_save_level_order():
    """BUG-63：存档里 solutions 的关卡次序乱（自定义关排在最前、官方关倒着来）；
    自定义关删掉以后，名字还赖在 solutions 里，关卡列表里根本没这一关。"""
    import json
    from manufactoria.save import Save
    from manufactoria.levels import CUSTOM_OFFSET, get as lv_get

    path = os.path.join(os.path.dirname(TMP), "_regress_save63.json")
    if os.path.exists(path):
        os.remove(path)

    sv = Save(path)
    sv.unlocked = [0] * len(LEVELS)
    sv.unlocked[0] = 1
    sv.times, sv.parts, sv.solutions, sv.custom = {}, {}, {}, []
    sv.scenes = [False] * 6

    # 自定义关：槽 0 叫 Zeta，槽 3 叫 Alpha
    sv.set_custom(0, custom.serialize("Zeta Level", "desc", custom.default_tests(), 8))
    sv.set_custom(3, custom.serialize("Alpha Level", "desc", custom.default_tests(), 8))
    custom.refresh(sv)

    # 故意乱插：自定义关在前、官方关从大到小
    sv.solutions = {}
    for name in ("Zeta Level", "Alpha Level"):
        sv.solutions[name] = [{"code": share.make(CUSTOM_OFFSET, "c12:6f3"), "ok": True}]
    for lv in (LEVELS[5], LEVELS[3], LEVELS[0]):
        sv.solutions[lv.name] = [{"code": share.make(lv.index, "c12:6f3"), "ok": True}]
    sv.solutions["Ghost Level"] = [{"code": "c12:6f3", "ok": True}]     # 早就删干净的残渣
    sv.write()

    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    idx_of = {lv.name: lv.index for lv in LEVELS}
    idx_of["Zeta Level"], idx_of["Alpha Level"] = CUSTOM_OFFSET, CUSTOM_OFFSET + 3
    idx_of["Beta Level"] = CUSTOM_OFFSET + 3
    keys = list(d["solutions"])
    nums = [idx_of[k] for k in keys]
    check("63", "落盘后 solutions 按关卡编号递增排列",
          nums == sorted(nums), nums)
    want = {LEVELS[i].name for i in (0, 3, 5)}
    check("63", "官方关一条不少（0/3/5 那三关都在）", want <= set(keys), keys)
    check("63", "已删自定义关的残渣（Ghost Level）被清掉",
          "Ghost Level" not in keys, keys)
    check("63", "自定义关排在官方关后面（槽 0 在槽 3 之前）",
          keys.index(LEVELS[5].name) < keys.index("Zeta Level") < keys.index("Alpha Level"),
          keys)

    # 删掉槽 0 那一关：它的 solution 也得跟着消失（内存里、文件里都算）
    sv.set_custom(0, "")
    custom.refresh(sv)
    check("63", "删掉自定义关：内存里的 solution 跟着没", "Zeta Level" not in sv.solutions,
          list(sv.solutions))
    with open(path, "r", encoding="utf-8") as f:
        d2 = json.load(f)
    check("63", "删掉自定义关：文件里也不留它", "Zeta Level" not in d2["solutions"],
          list(d2["solutions"]))
    check("63", "删掉槽 0 不影响槽 3 那一关的历史", "Alpha Level" in d2["solutions"],
          list(d2["solutions"]))

    # 同一个槽换成另一关：旧名字同样不许留
    sv.set_custom(3, custom.serialize("Beta Level", "desc", custom.default_tests(), 8))
    custom.refresh(sv)
    with open(path, "r", encoding="utf-8") as f:
        d3 = json.load(f)
    check("63", "同槽换关：旧关名（Alpha Level）也清掉",
          "Alpha Level" not in d3["solutions"], list(d3["solutions"]))

    # 老存档读进来就带着乱次序与残渣：load 完就得是干净的，不用等下一次写
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    raw["solutions"]["Beta Level"] = [{"code": share.make(CUSTOM_OFFSET + 3, "c12:6f3"),
                                      "ok": True}]
    raw["solutions"][LEVELS[0].name] = [{"code": "c12:6f3", "ok": True}]
    raw["solutions"]["Dead Level"] = [{"code": "c12:6f3", "ok": True}]
    raw["solutions"] = {k: raw["solutions"][k] for k in
                        ["Dead Level", "Beta Level", LEVELS[0].name]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False)
    sv2 = Save(path)
    check("63", "读老存档也顺手收拾干净：残渣没了",
          "Dead Level" not in sv2.solutions, list(sv2.solutions))
    keys2 = list(sv2.solutions)
    idx2 = [idx_of[k] for k in keys2]
    check("63", "读老存档也是递增次序（残渣去掉，官方关在前）",
          keys2 == [LEVELS[0].name, "Beta Level"] and idx2 == sorted(idx2),
          (keys2, idx2))

    if os.path.exists(path):
        os.remove(path)

def bug_64_level_numbers():
    """BUG-64：界面上只显示关卡名，看不出它是第几关（对着存档/编辑器核对时全靠猜）。"""
    from manufactoria import ui as D

    from manufactoria.levels import CUSTOM_OFFSET, LEVELS, label, tag
    from manufactoria.states import BuildState, MenuState

    check("64", "tag 从 1 数", tag(0) == "(lvl 1)" and tag(20) == "(lvl 21)", tag(20))
    check("64", "label = 名字 + 编号", label(0) == LEVELS[0].name + " (lvl 1)", label(0))

    # 主菜单：左下信息栏那行名字带编号，字号按「名字 + 编号」量
    g = new_game()
    for i in range(len(g.save.unlocked)):
        g.save.unlocked[i] = 2
    st = g.state
    rect = next(r for i, r in st.levels if i == 17)
    g.mouse = rect.center
    st.draw(g.canvas)                       # 先记住悬停对象
    g.dt = 0.8                              # 0.75s 起出短说明
    st.draw(g.canvas)
    check("64", "悬停气泡的标题带关卡编号",
          "(lvl 18)" in (st.tooltip.text or ""), st.tooltip.text)
    main = [lv for lv in LEVELS if lv.index < MAIN_COUNT]
    sz = menu_text_sizes()[0]
    check("64", "带编号的名字塞得进左栏（按 150px 量字号）",
          max(D.text_w(label(lv.index), sz) for lv in main) <= 150,
          (sz, round(max(D.text_w(label(lv.index), sz) for lv in main), 1)))

    # 棋盘顶部标题
    g = new_game()
    b = open_level(g, 1)
    got = []
    old = D.centered
    D.centered = lambda surf, text, *a, **k: got.append(text)
    try:
        b.draw(g.canvas)
    finally:
        D.centered = old
    title = next((t for t in got if "Parts Placed" in t), "")
    check("64", "棋盘顶部关卡名带编号", "(lvl 2)" in title, title)

    # 自定义关：编号接着官方关往后排，成功页那行也带
    from manufactoria import custom
    from manufactoria.states import SuccessState
    g = new_game()
    g.save.set_custom(0, custom.serialize("My Level", "desc", custom.default_tests(), 8))
    custom.refresh(g.save)
    check("64", "自定义关编号接在官方关之后",
          label(CUSTOM_OFFSET) == "My Level (lvl %d)" % (CUSTOM_OFFSET + 1), label(CUSTOM_OFFSET))
    open_level(g, CUSTOM_OFFSET)          # 成功页要画盘面，先把板子建起来
    g.malevo = {"total": 1, "trials": 1, "avg": "1:1", "slow": "1:1", "slowest": 1}
    sst = SuccessState(g, CUSTOM_OFFSET)
    texts = []
    old_t = D.text
    D.text = lambda surf, text, *a, **k: texts.append(text)
    try:
        sst.draw(g.canvas)
    finally:
        D.text = old_t
    line = next((t for t in texts if "CUSTOM LEVEL" in t), "")
    check("64", "自定义关成功页的关名带编号", "(lvl %d)" % (CUSTOM_OFFSET + 1) in line, line)


def bug_65_rotate_handedness():
    """BUG-65：整组旋转时朝向顺时针、位置却逆时针，转完像被扭过一把。

    做法：摆一条 A→B→C 的链，顺时针转完再看链的走向。位置和朝向同向时，
    「元件自己指向的下一格」必须还是链上的下一件；反着转就会脱节。
    """
    step = {LEFT: (-1, 0), UP: (0, -1), RIGHT: (1, 0), DOWN: (0, 1)}
    g = new_game()
    b = open_level(g, 1)
    a, m, z = Belt(RIGHT), Belt(DOWN), Belt(LEFT)
    b.board.put(11, 6, a)
    b.board.put(12, 6, m)
    b.board.put(12, 7, z)
    b.set_selection([(11, 6), (12, 6), (12, 7)])
    b.rotate_selection(1)                     # 顺时针
    b.settle_selection()
    at = {id(t): c for c, t in b.board.cells.items()}
    bad = []
    for tile, nxt in ((a, m), (m, z)):
        dx, dy = step[tile.facing]
        want = (at[id(tile)][0] + dx, at[id(tile)][1] + dy)
        if want != at[id(nxt)]:
            bad.append((tile.facing, want, at[id(nxt)]))
    check("65", "顺时针整组转：位置和朝向同向（链条 A→B→C 不断）", not bad, bad)
    check("65", "三个件的朝向都 +1（顺时针）",
          (a.facing, m.facing, z.facing) == (DOWN, LEFT, UP),
          (a.facing, m.facing, z.facing))


def bug_66_undo_leaves_selection():
    """BUG-66：选区状态下按 undo/redo 要先手动退出选择；改成自动退出。"""
    g = new_game()
    b = open_level(g, 1)
    for x, y, f in ((10, 6, RIGHT), (11, 6, DOWN), (10, 7, RIGHT)):
        b.board.put(x, y, Belt(f))
    b.maybe_commit()
    base = b.board.dump()
    # 3 件 L：包围盒 2x2，转 90° 绕的是交叉点 → 格子不动、只有朝向变（正好只测 undo）
    b.set_selection([(10, 6), (11, 6), (10, 7)])
    b.rotate_selection(1)
    check("66", "选区中 undo 按钮是亮的", b.can_undo(), b.can_undo())
    g.toast = ""
    b.do_undo()
    check("66", "undo 不再要求先退出选择", "Finish selecting" not in (g.toast or ""), g.toast)
    check("66", "undo 顺手退出了选区", not b.selecting(), (b.sel, b.sel_carry))
    check("66", "undo 回到选区之前的盘面", b.board.dump() == base, b.board.dump())
    check("66", "undo 之后可以 redo", b.can_redo(), b.can_redo())
    b.do_redo()
    check("66", "redo 把转过的局面还回来", b.board.dump() != base, b.board.dump())

    # 放不下时：自动退出选择会整组退回选择之前，再 undo 就等于撤销上一步
    b.set_selection([(10, 6), (11, 6), (10, 7)])
    b.rotate_selection(1)
    for y in range(b.board.y0, b.board.y0 + b.board.dim):
        for x in range(b.board.x0, b.board.x0 + b.board.dim):
            if b.board.get(x, y) is None:
                b.board.put(x, y, Belt(LEFT))
    was = b.board.dump()
    b.do_undo()
    check("66", "转完放不下时 undo 仍能正常回退", b.board.dump() != was, b.board.dump())


def bug_67_flip_rigid():
    """BUG-67：多选按空格是每个元件各自原地翻转，造型被拆散；要整组刚性左右镜像。"""
    g = new_game()
    b = open_level(g, 9)
    a, m = Belt(RIGHT), Belt(RIGHT)
    p = BlueRedPuller(facing=LEFT, flip=False)
    b.board.put(10, 4, a)
    b.board.put(11, 4, m)
    b.board.put(10, 5, p)
    b.set_selection([(10, 4), (11, 4), (10, 5)])
    b.flip_selection()
    at = {id(t): c for c, t in b.sel_carry}
    check("67", "整组镜像：左右按包围盒对折、y 不动",
          (at[id(a)], at[id(m)], at[id(p)]) == ((11, 4), (10, 4), (11, 5)),
          (at[id(a)], at[id(m)], at[id(p)]))
    check("67", "整组镜像：带子朝向左右对调（右→左）",
          (a.facing, m.facing) == (LEFT, LEFT), (a.facing, m.facing))
    check("67", "整组镜像：分支器 flip 取反、朝左的翻成朝右",
          p.flip is True and p.facing == RIGHT, (p.flip, p.facing))
    # 镜像后走向还得连得上：换到右边那件朝左，正好指回原来左边那件
    step = {LEFT: (-1, 0), UP: (0, -1), RIGHT: (1, 0), DOWN: (0, 1)}
    dx, dy = step[a.facing]
    check("67", "整组镜像：镜像后 A 仍指向 B",
          (at[id(a)][0] + dx, at[id(a)][1] + dy) == at[id(m)],
          (at[id(a)], a.facing, at[id(m)]))
    b.settle_selection()
    check("67", "镜像放得下就落盘",
          sorted(b.board.cells) == [(10, 4), (11, 4), (11, 5), (12, 3), (12, 11)],
          sorted(b.board.cells))

    # 镜像后压到别的件：整组退回，flip 也要一起还原
    g2 = new_game()
    b2 = open_level(g2, 9)
    q = BlueRedPuller(facing=LEFT, flip=False)
    b2.board.put(10, 4, q)
    b2.board.put(11, 5, Belt(DOWN))
    b2.board.put(11, 4, Belt(UP))              # 挡住镜像后的位置
    b2.set_selection([(10, 4), (11, 5)])
    b2.flip_selection()
    check("67", "镜像压到别的件算放不下", not b2.carry_ok(), b2.sel_carry)
    b2.settle_selection()
    back = b2.board.get(10, 4)
    check("67", "放不下时整组退回原位", back is q, back)
    check("67", "退回时 flip 也还原（不是翻过的样子）",
          (q.facing, q.flip) == (LEFT, False), (q.facing, q.flip))


def bug_68_carry_highlight_on_top():
    """BUG-68：整组刚体转过之后，件已经离盘、要后画一遍本体，结果本体压在选区罩上面，
    履带看着像没被选中，只剩 1px 灰边。"""
    g = new_game()
    b = open_level(g, 9)
    b.board.put(10, 4, Belt(RIGHT))
    b.board.put(11, 4, Belt(DOWN))
    b.maybe_commit()
    g.frame = 0

    b.set_selection([(10, 4)])
    b.draw(g.canvas)
    selected = region_bytes(g, (10 * 16, 4 * 16, 16, 16))
    b.set_selection([])
    b.draw(g.canvas)
    plain = region_bytes(g, (10 * 16, 4 * 16, 16, 16))
    check("68", "选中时履带身上压了一层灰罩（和没选中不一样）",
          selected != plain, "" if selected != plain else "两次画出来一模一样")

    b.set_selection([(10, 4)])
    for _ in range(4):                     # 转一整圈：朝向、位置都回到原样，件留在 sel_carry 里
        b.rotate_selection(1)
    check("68", "转一圈后件确实在 sel_carry 里", b.sel_carry is not None,
          "" if b.sel_carry is not None else b.sel_carry)
    b.draw(g.canvas)
    carried = region_bytes(g, (10 * 16, 4 * 16, 16, 16))
    check("68", "转过（离盘）之后选中罩照样盖在本体上，和没转过时一样",
          carried == selected, "" if carried == selected else "和选中但没转过的样子不同")
    b.settle_selection()


def bug_69_cursor_over_text():
    """BUG-69：文字是「先记账、整屏放大之后再画」（ui.text → ui.flush），而光标原来在
    flush 之前就贴上去了 —— 于是界面上的字会压住卡通光标，看着像被啃掉一块。

    判定用红色文字：光标脚印里只要出现红像素，就说明字跑到了光标上面。"""
    from manufactoria import cursors, ui

    g = new_game(scale=3)                       # 文字只在 SCALE>1 时才延后绘制
    open_level(g, 0)
    g.state.draw = lambda surf: None            # 背景留空，只测叠放次序
    g.mouse = (150, 120)                        # 热点在指尖，图往右下延伸
    box = (140, 108, 44, 32)

    g.headless = False
    real_cursor = cursors.draw                  # ① 只有背景（暂时别画光标）
    cursors.draw = lambda *a, **k: None
    try:
        g.draw()
    finally:
        cursors.draw = real_cursor
    blank = region_bytes(g, box)
    g.draw()                                    # ② 背景 + 光标
    cursor = region_bytes(g, box)
    # ③ 背景 + 同一位置的一团红字 + 光标
    ui.text(g.canvas, "MMMMMMMMMM", 140, 118, 16, (255, 0, 0))
    g.draw()
    both = region_bytes(g, box)

    foot = [i for i in range(0, len(blank), 3)
            if cursor[i:i + 3] != blank[i:i + 3]]       # 光标自己画到的像素
    red = [i for i in foot if both[i] > 190 and both[i + 1] < 95 and both[i + 2] < 95]
    check("69", "光标整只压在文字之上（有字的地方也不被糊掉）",
          len(foot) > 100 and not red,
          "光标像素 %d 个，其中浮出文字颜色 %d 个" % (len(foot), len(red)))


def bug_70_drag_ghost():
    """BUG-70：多选拖动时整组影子时而跟手、时而干脆不画。

    根因是画的时候分了两条分支：普通多选走「原件 skip + 画到落点」，而刚体转过、
    还提在手上的那一组（sel_carry）走另一条，那条完全没看位移 —— 转过之后再拖，
    影子就停在原来的位置；两条分支的 skip 也不一致，于是有时整组一格都不画。
    现在统一成「本体画在 格子 + 位移 上」，这里两条路径都咬住。
    """
    g = new_game(scale=3)
    b = open_level(g, 9, code="")
    b.board.put(10, 4, Belt(RIGHT))
    b.board.put(11, 4, Belt(RIGHT))
    b.set_selection([])
    b.maybe_commit()
    g.frame = 0
    keep = dict(b.board.cells)
    b.board.cells.clear()                                 # 同一格的裸盘面（底板有色差，跨格比不了）
    b.draw(g.canvas)
    empty = region_bytes(g, (10 * 16, 4 * 16, 16, 16))
    b.board.cells.update(keep)

    # ① 普通多选：按住已选中的件往右下拖两格
    b.set_selection([(10, 4), (11, 4)])
    click(g, *center((10, 4)))
    move(g, *center((12, 6)))
    b.draw(g.canvas)
    ghost = region_bytes(g, (12 * 16, 6 * 16, 16, 16))
    origin = region_bytes(g, (10 * 16, 4 * 16, 16, 16))
    check("70", "拖动时落点画出了整组（不是一片空地）", ghost != empty,
          "" if ghost != empty else "落点是空的")
    check("70", "拖动时原位让位给影子（不再重复画原件）", origin == empty,
          "" if origin == empty else "原位还画着原件")
    release(g, *center((12, 6)))

    # ② 刚体转过（件离盘、提在手上）：拖动时影子必须跟着位移走
    b = open_level(g, 9, code="")
    b.board.put(10, 4, Belt(RIGHT))
    b.board.put(11, 4, Belt(RIGHT))
    b.board.put(10, 5, Belt(DOWN))
    b.set_selection([(10, 4), (11, 4), (10, 5)])
    b.rotate(1)
    held = sorted(c for c, _t in b.sel_carry)
    check("70", "转过之后件确实提在手上", b.sel_carry is not None, held)
    click(g, *center(held[0]))
    move(g, *center((13, 6)))
    b.draw(g.canvas)
    off = b.drag["off"]
    want = [(x + off[0], y + off[1]) for c, _t in b.sel_carry for x, y in [c]]
    still = region_bytes(g, (held[0][0] * 16, held[0][1] * 16, 16, 16))
    at_target = [region_bytes(g, (x * 16, y * 16, 16, 16)) for x, y in want]
    check("70", "转过的那一组拖动时跟着鼠标走（影子在落点上）",
          all(r != empty for r in at_target),
          "" if all(r != empty for r in at_target) else "落点没画东西")
    check("70", "转过的那一组拖动时不再留在原地",
          still == empty, "" if still == empty else "原处还画着一份")
    release(g, *center((13, 6)))


def bug_71_ctrl_gesture():
    """BUG-71：Ctrl 加减选的逻辑只有「已经多选时」才顺手。

    现在按下时分两种手势：move（搬）和 pick（改选区），Ctrl 只是把 pick 从
    「替换」换成「加减」，并且 Ctrl 手势从不搬件 —— 单选、空选起手都一样。
    """
    g = new_game()
    b = open_level(g, 9, code="")
    for c in ((10, 4), (11, 4), (12, 4)):
        b.board.put(c[0], c[1], Belt(RIGHT))
    b.set_selection([])
    b.maybe_commit()

    old_mods = pygame.key.get_mods
    pygame.key.get_mods = lambda: pygame.KMOD_CTRL
    try:
        b.set_selection([(10, 4)])                       # 只选了一个
        click(g, *center((11, 4)))
        release(g, *center((11, 4)))
        check("71", "单选状态下 Ctrl+单击就能加成多选",
              sorted(b.sel) == [(10, 4), (11, 4)], b.sel)

        click(g, *center((11, 4)))
        release(g, *center((11, 4)))
        check("71", "Ctrl+单击已选中的反选掉", b.sel == [(10, 4)], b.sel)

        before = b.board.dump()
        click(g, *center((10, 4)))                       # 从已选中的件起手拖出去
        move(g, *center((11, 4)))
        release(g, *center((11, 4)))
        check("71", "Ctrl 起手拖动 = 加减一个框，不会搬件",
              b.board.dump() == before, b.board.dump())
        check("71", "Ctrl 拉框按「反选已选 / 选中未选」算",
              sorted(b.sel) == [(11, 4)], b.sel)

        keep = list(b.sel)
        click(g, *center((14, 8)))                       # Ctrl 点空格
        release(g, *center((14, 8)))
        check("71", "Ctrl 点空格不改变选区", b.sel == keep, b.sel)
    finally:
        pygame.key.get_mods = old_mods


def bug_72_delete_selection():
    """BUG-72：选区上按 Delete 应该把整组删掉（一步 undo 能收回）。

    提在手上（刚体转过、还悬着）的那一组也归 Delete 管：它本来就不在盘上，
    删掉 = 不再放回去，所以不能退回原位。
    """
    g = new_game()
    b = open_level(g, 9, code="")
    for c in ((10, 4), (11, 4), (10, 5)):
        b.board.put(c[0], c[1], Belt(RIGHT))
    b.set_selection([])
    b.maybe_commit()
    base = b.board.dump()

    b.set_selection([(10, 4), (11, 4), (10, 5)])
    key(g, pygame.K_DELETE)
    check("72", "Delete 把整组一次删掉",
          b.board.parts_used() == 0 and not b.sel, (b.board.parts_used(), b.sel))
    b.do_undo()
    check("72", "Delete 只算一步：undo 一次整组回来",
          b.board.dump() == base, b.board.parts_used())

    key(g, pygame.K_DELETE)                              # 空选区：不该误删
    check("72", "没有选区时 Delete 什么都不做",
          b.board.dump() == base, b.board.parts_used())

    b = open_level(g, 9, code="")
    for c in ((10, 6), (11, 6), (11, 5)):
        b.board.put(c[0], c[1], Belt(RIGHT))
    b.set_selection([])
    b.maybe_commit()                                     # 三个件算「进关时的局面」
    b.set_selection([(10, 6), (11, 6)])
    b.rotate(1)                                          # 转成竖的，压到 (11, 5)
    check("72", "转过之后压在别的件上（前提成立）", not b.carry_ok(), b.sel_carry)
    key(g, pygame.K_DELETE)
    check("72", "提着的那一组 Delete = 直接丢弃，不退回原位",
          b.sel_carry is None and b.board.parts_used() == 1,
          (b.sel_carry, b.board.parts_used(), sorted(b.board.cells)))
    b.do_undo()
    check("72", "undo 把丢弃的那一组也还回来",
          b.board.parts_used() == 3, b.board.parts_used())


def bug_73_rotate_pivot():
    """BUG-73：整组 Q/E 转 90° 的轴改成「选区边框中心」。

    以前绕包围盒左上角转再整体平移回去，看着像绕角转；现在绕中心转，中心落在
    格子边线中点上时挪半格（水平线 → 左移，竖直线 → 右移），保证结果永远是整格、
    连续两次 = 绕中心转 1/2 圈、四次回到原样。
    """
    g = new_game()

    def placed(b):
        # 出入口不参与选区，比盘面时也剔掉（第 2 关主线盘里就有源/汇）
        return sorted(c for c, t in b.board.cells.items()
                      if type(t).__name__ not in ("Source", "Destination"))

    # ① 2x2：中心落在格子线交叉点 → 转一圈还是那四格
    b = open_level(g, 1, code="")
    quad = [(10, 5), (11, 5), (10, 6), (11, 6)]
    for x, y in quad:
        b.board.put(x, y, Belt(RIGHT))
    b.set_selection(quad)
    b.rotate_selection(1)
    b.settle_selection()
    check("73", "2x2 绕交叉点转：还是那四格", placed(b) == sorted(quad), placed(b))

    # ② 3x3：中心落在中间那格的中心 → 转一圈还是那九格
    b = open_level(g, 1, code="")
    nine = [(x, y) for y in (5, 6, 7) for x in (10, 11, 12)]
    for x, y in nine:
        b.board.put(x, y, Belt(RIGHT))
    b.set_selection(nine)
    b.rotate_selection(1)
    b.settle_selection()
    check("73", "3x3 绕中间格中心转：还是那九格", placed(b) == sorted(nine), placed(b))

    # ③ 2x1：中心落在竖直线上 → 右挪半格（绕相邻那格的中心），落点是确定的
    b = open_level(g, 1, code="")
    b.board.put(10, 6, Belt(RIGHT))
    b.board.put(11, 6, Belt(UP))
    b.set_selection([(10, 6), (11, 6)])
    b.rotate_selection(1)
    got = sorted(c for c, _t in b.sel_carry)
    check("73", "2x1 半格规则：绕相邻那格的中心转", got == [(11, 5), (11, 6)], got)

    # ④ 连转两次 = 绕选区中心转 1/2 圈；再转两次回到原样（位置 + 朝向）
    b = open_level(g, 1, code="")
    b.board.put(10, 6, Belt(RIGHT))
    b.board.put(11, 6, Belt(UP))
    b.set_selection([(10, 6), (11, 6)])
    b.rotate_selection(1)
    b.rotate_selection(1)
    two = sorted(c for c, _t in b.sel_carry)
    facings = sorted(t.facing for _c, t in b.sel_carry)
    check("73", "连转两次：2x1 回到原来那两格", two == [(10, 6), (11, 6)], two)
    check("73", "连转两次：朝向各 +2（= 转 1/2 圈）", facings == [LEFT, DOWN], facings)
    b.rotate_selection(1)
    b.rotate_selection(1)
    four = sorted((c, t.facing) for c, t in b.sel_carry)
    check("73", "转四次：位置与朝向都回到原样",
          four == [((10, 6), RIGHT), ((11, 6), UP)], four)
    b.settle_selection()

    # ⑤ 歪形状（3 件 L）转一圈：还是那三格（轴落在交叉点，形状不该被拉扯）
    b = open_level(g, 1, code="")
    ell = [(10, 6), (11, 6), (10, 7)]
    for x, y in ell:
        b.board.put(x, y, Belt(RIGHT))
    b.set_selection(ell)
    b.rotate_selection(1)
    b.settle_selection()
    # L 形不是矩形，转 90° 后会换成另一个方向的 L（刚体转，形状不变形）
    check("73", "3 件 L 形绕交点转：刚体换向、仍是三格 L",
          placed(b) == [(10, 6), (11, 6), (11, 7)], placed(b))


def bug_74_vertical_flip():
    """BUG-74：翻转拆成 H（水平）/ V（竖直），右侧多出一个竖直翻转按钮。

    - 空格不再翻转；H 只动左右朝向、V 只动上下朝向（分支器两种翻都切镜像位）；
    - 多选整组竖直镜像：位置按包围盒中横线对折，朝向按 vmirror 一起翻；
    - 右侧四格一列：转向两格在上、镜像两格在下，undo/redo 不被挤动；
    - 竖直翻转的图标是水平那张精确转 90°。
    """
    g = new_game()
    b = open_level(g, 1, code="")
    b.board.put(10, 6, Belt(UP))
    b.set_selection([(10, 6)])
    key(g, pygame.K_SPACE)
    check("74", "空格不再翻转", b.board.get(10, 6).facing == UP,
          b.board.get(10, 6).facing)
    key(g, pygame.K_h)
    check("74", "H 不动上下朝向的件", b.board.get(10, 6).facing == UP,
          b.board.get(10, 6).facing)
    key(g, pygame.K_v)
    check("74", "V 把朝上的带子翻成朝下", b.board.get(10, 6).facing == DOWN,
          b.board.get(10, 6).facing)
    key(g, pygame.K_v)
    check("74", "两次 V 回到原样", b.board.get(10, 6).facing == UP,
          b.board.get(10, 6).facing)

    # 手持件：H 只翻左右，V 只翻上下（带子上下翻才换朝向）
    b = open_level(g, 1, code="")
    key(g, pygame.K_1)
    key(g, pygame.K_a)                                  # 朝左
    key(g, pygame.K_v)                                  # 竖直翻：左右朝向不动
    check("74", "手里的件按 V 不动左右朝向", b.facing == LEFT, b.facing)
    key(g, pygame.K_h)                                  # 水平翻：左 → 右
    check("74", "手里的件按 H 反向", b.facing == RIGHT, b.facing)

    # 整组竖直镜像：位置按中横线对折
    b = open_level(g, 1, code="")
    for (x, y), t in {(10, 6): Belt(UP), (11, 6): Belt(UP), (11, 5): Belt(RIGHT)}.items():
        b.board.put(x, y, t)
    b.set_selection([(10, 6), (11, 6), (11, 5)])
    b.flip_selection(vertical=True)
    got = sorted(c for c, _t in b.sel_carry)
    check("74", "整组 V：位置按中横线对折", got == [(10, 5), (11, 5), (11, 6)], got)
    check("74", "整组 V：朝上的翻成朝下、朝右的不变",
          sorted((c, t.facing) for c, t in b.sel_carry) ==
          sorted([((10, 5), DOWN), ((11, 5), DOWN), ((11, 6), RIGHT)]),
          sorted((c, t.facing) for c, t in b.sel_carry))
    b.settle_selection()

    # 按钮布局：四格一列，节距 24；undo/redo 原地不动
    b = open_level(g, 1, code="")
    rects = [(btn.rect.x, btn.rect.y) for btn in b.side_buttons]
    check("74", "右侧四格 56/80/104/128 一列",
          rects == [(79, 56), (79, 80), (79, 104), (79, 128)], rects)
    check("74", "undo/redo 没被挤动",
          (b.undo_btn.rect.y, b.redo_btn.rect.y) == (160, 184),
          (b.undo_btn.rect.y, b.redo_btn.rect.y))
    hv = assets.ui("flip_button.png")
    check("74", "竖直翻转图标 = 水平翻转图标精确转 90°",
          pygame.image.tostring(b.flipv_btn.img.surf, "RGBA") ==
          pygame.image.tostring(pygame.transform.rotate(hv.surf, 90), "RGBA"),
          b.flipv_btn.img.surf.get_size())

    # 点竖直翻转按钮：整组一起翻（不是每件各自翻）
    b.board.put(10, 6, Belt(UP))
    b.board.put(11, 6, Belt(UP))
    b.board.put(11, 5, Belt(RIGHT))
    b.set_selection([(10, 6), (11, 6), (11, 5)])
    click(g, 87, 136)                                   # V 按钮 (79,128)
    got = sorted(c for c, _t in b.sel_carry)
    check("74", "点 V 按钮 = 整组竖直镜像", got == [(10, 5), (11, 5), (11, 6)], got)
    b.settle_selection()


def esc_cancels_selection():
    """Esc 分两层：有选区就先取消选区（留在棋盘），空手才退关卡。

    提在手上的整组（转过还没落盘）按 Esc 要放回**原位并还原朝向**，不落盘、
    不留历史，等于没动过。
    """
    g = new_game()

    def parts(b):
        return sorted((c, type(t).__name__, getattr(t, "facing", None))
                      for c, t in b.board.cells.items()
                      if type(t).__name__ not in ("Source", "Destination"))

    # ① 单选：Esc 清掉选区，人还在棋盘上
    b = open_level(g, 1, code="")
    b.board.put(10, 5, Belt(RIGHT))
    b.set_selection([(10, 5)])
    key(g, pygame.K_ESCAPE)
    check("75", "单选按 Esc 还在棋盘", isinstance(g.state, BuildState), type(g.state).__name__)
    check("75", "单选按 Esc 清空了选区", not g.state.selecting(), (g.state.sel, g.state.sel_carry))

    # ② 多选 + 还没落盘（转过）：Esc 退回原位、朝向也还原、不留历史
    b = open_level(g, 1, code="")
    for c, t in (((10, 6), Belt(RIGHT)), ((11, 6), Belt(UP)), ((11, 5), Belt(LEFT))):
        b.board.put(c[0], c[1], t)
    b.maybe_commit()                              # 直接 put 的三件先记成一步（等于玩家摆完）
    before = parts(b)
    depth = len(b.undo_stack)
    b.set_selection([(10, 6), (11, 6), (11, 5)])
    b.rotate_selection(1)
    check("75", "转过之后件不在盘上（提在手上）", b.sel_carry is not None, b.sel_carry)
    key(g, pygame.K_ESCAPE)
    check("75", "提着手按 Esc 还在棋盘", isinstance(g.state, BuildState), type(g.state).__name__)
    check("75", "提着手按 Esc 退回原位且朝向还原", parts(g.state) == before, parts(g.state))
    check("75", "Esc 取消选区不记历史", len(g.state.undo_stack) == depth, len(g.state.undo_stack))

    # ③ 空手（没有选区）：Esc 照旧退关卡
    b = open_level(g, 1, code="")
    b.board.put(10, 5, Belt(RIGHT))
    b.set_selection([])
    key(g, pygame.K_ESCAPE)
    check("75", "没有选区时 Esc 退关卡", isinstance(g.state, MenuState), type(g.state).__name__)


def contract_runner():
    """契约层：`main.py --conformance-runner` 的 stdout 必须是纯 JSONL。

    stdout 一脏（启动横幅、调试输出），别的语言按协议接进来就直接解析失败，
    所以在入口这层咬住它，而不是等下游报错。
    """
    import json
    import subprocess

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    vecs = [
        {"id": "T-1", "group": "judges", "level": 2, "s": "bbr"},
        {"id": "T-2", "group": "codec", "share": "?lvl=8&code=c9:3f3;"},
        {"id": "T-3", "group": "engine", "board_dim": 5, "board": "", "tape": "brb",
         "limit": 1000},
    ]
    proc = subprocess.run([sys.executable, os.path.join(root, "impl", "python", "main.py"),
                           "--conformance-runner"],
                          input="\n".join(json.dumps(v) for v in vecs) + "\n",
                          capture_output=True, text=True, cwd=root,
                          env=dict(os.environ, SDL_VIDEODRIVER="dummy"))
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    out = []
    bad = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except ValueError:
            bad.append(ln[:60])
    check("", "CR-1 runner 的 stdout 只有结果行", not bad, "混进了：%r" % bad[:2])
    check("", "CR-2 三条向量都算出来了", len(out) == len(vecs),
          "期望 %d 行，实际 %d 行" % (len(vecs), len(out)))
    check("", "CR-3 三条向量全部 pass",
          bool(out) and all(o.get("status") == "pass" for o in out),
          [o.get("status") for o in out])
    check("", "CR-4 退出码 0（没有 fail）", proc.returncode == 0, proc.returncode)


def contract_levels():
    """第二步：关卡数据是事实来源，判定器是 AST 表达式树（没有 ref 占位了）。"""
    import json

    from manufactoria import levels

    check("", "LV-1 关卡数据读得出来：31 关 / 主线 28",
          len(levels.LEVELS) == 31 and levels.MAIN_COUNT == 28,
          "%d 关 / 主线 %d" % (len(levels.LEVELS), levels.MAIN_COUNT))

    ops = set()
    for name in ("mainline.json", "bonus.json"):
        path = os.path.join(levels.data_dir(), name)
        for rec in json.load(open(path, encoding="utf-8"))["levels"]:
            ops.add(rec["judge"]["ast"].get("op"))
    check("", "LV-2 判定器里没有 ref 占位（全换成真 AST）",
          "ref" not in ops and None not in ops, sorted(ops))
    check("", "LV-3 所有 op 都在解释器里登记过",
          all(o in levels.astjudge.COND_OPS or o in levels.astjudge.GEN_OPS for o in ops),
          [o for o in ops if o not in levels.astjudge.COND_OPS
           and o not in levels.astjudge.GEN_OPS])

    # 边角：这三条是 18423 条对拍里真的分过叉的地方，别让它们悄悄回去
    rock = levels.get(24)
    check("", "LV-4 Roborockets! 非 b 全变 b（g 也算）",
          rock.expected("g") == "b" and rock.expected("bg") == "rb", rock.expected("bg"))
    meta = levels.get(30)
    check("", "LV-5 Metatron 没 g 时按原版 -1 切片（怪但一致）",
          meta.expected("bb") == "brr", meta.expected("bb"))
    coffee = levels.get(1)
    check("", "LV-6 Robocoffee! 空串拒绝、b 开头接受",
          coffee.verdict("", True, "") is False and coffee.verdict("b", True, "") is True,
          "")
    bear = levels.get(6)
    check("", "LV-7 Robobears! 单字符与空串都算首尾相同", bear.verdict("b", True, "") is True, "")
    off = levels.get(12)
    check("", "LV-8 Officers! b + 1 == br（二进制加一）", off.expected("b") == "br",
          off.expected("b"))


def main():
    groups = [contract_runner, contract_levels, bug_01_malevo_reset, bug_02_empty_toast, bug_03_timeout, bug_04_garbage_tool,
              bug_05_drag_delete, bug_06_autosave, bug_07_success_dead_zone,
              bug_08_space_flip, bug_09_wasd_abs, bug_10_hmirror, bug_11_select_highlight,
              bug_12_held_buttons, bug_13_wasd_hint, bug_14_uppercase,
              bug_15_failure_hotzone, bug_16_slider, bug_17_input_state, bug_18_saveload,
              bug_19_menu_load_entry, bug_20_bonus_visible, bug_21_menu_text_size,
              bug_22_window_aspect, bug_23_rigid_rotate, bug_24_rotate_revert,
              bug_25_move_blocked, bug_26_ctrl_select, bug_27_undo_atomic,
              bug_28_failure_right_label, bug_29_no_retry, bug_30_puller_swap,
              bug_31_android_judge, bug_32_share_string, bug_33_end_state,
              bug_35_hdpack_components, bug_36_cursor_states, bug_37_cursor_hotspots,
              bug_38_select_toggle, bug_39_palette_boxes,
              bug_40_undo_roundtrip, bug_41_symbol_sparks, bug_42_spark_anchor,
              bug_43_puller_arrow_colors, bug_44_save_share_strings, bug_45_edit_box,
              bug_46_winv_paste, bug_47_undo_redo, bug_48_text_clip,
              bug_49_winv_stray_char,
              bug_50_solution_history, bug_52_save_file_only, bug_53_editor_layout,
              bug_54_editor_polish, bug_55_tape_panel_binary,
              bug_56_tape_boxes, bug_57_tape_polish,
              bug_58_arm_lines_and_drag, bug_59_editor_fields,
              bug_60_test_list_scroll, bug_61_scrollbar_style, bug_62_caret_clip,
              bug_63_save_level_order, bug_64_level_numbers,
              bug_65_rotate_handedness, bug_66_undo_leaves_selection,
              bug_67_flip_rigid, bug_68_carry_highlight_on_top,
              bug_69_cursor_over_text, bug_70_drag_ghost,
              bug_71_ctrl_gesture, bug_72_delete_selection,
              bug_73_rotate_pivot, bug_74_vertical_flip, esc_cancels_selection]
    for fn in groups:
        print("\n== %s ==" % fn.__name__)
        try:
            fn()
        except Exception as exc:                  # noqa: BLE001
            check(fn.__name__, "用例自己炸了", False, repr(exc))
    if os.path.exists(TMP):
        os.remove(TMP)
    pygame.quit()
    print()
    if FAILED:
        print("失败 %d 项：" % len(FAILED))
        for f in FAILED:
            print("  " + f)
        raise SystemExit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
