"""全部界面状态：主菜单（关卡图）/ 建造 / 运行 / MALEVOLENCE / 成功 / 失败 / 帮助。

布局数值照抄原版 AS3：
- 左栏 0..76（工具面板），右区 76..320 是盘面地板
- 工具格：绿/黄/绿黄 y=4，蓝/红/红蓝 y=40，带/选择/垃圾 y=76，列 x=2/29/55
- 动作按钮：(3,112) Run (28,112) Input (53,112) Save (3,215) Help (29,215) Clear (54,215) Menu
"""

import random

import pygame

from . import assets, audio, custom, draw, keys, share, widgets
from .engine import ACCEPT, TIMEOUT_TICKS, TIMEOUT, Tape, malevo_scan, render_time
from .levels import (BASIC, BONUS_OFFSET, COLOR, CUSTOM_MAX, CUSTOM_OFFSET, FINAL_LEVEL, FULL,
                     LEVELS, MAIN_COUNT, PROTO, TOOL_TIPS, WRITING, get as get_level,
                     is_custom, label, tag)
from .save import BEATEN, LOCKED, UNLOCKED
from .tiles import (GRID, LEFT, DOWN, UP, RIGHT, BLUE, RED, YELLOW, GREEN,
                    BluePusher, BlueRedPuller,
                    Board, Belt, Bridge, Destination, GreenPusher,
                    GreenYellowPuller, RedPusher, Source, YellowPusher)

W, H = 320, 240
ROBOT_SPEED = 30.0            # 原版 Robot.SPEED = 30 px/s
SPIN_TIME = 1.0
FLASH_TIME = 2.0

SYMBOL_COLORS = [(0xAA, 0xAA, 0xAA), (0x80, 0x96, 0xFF), (0xFF, 0x60, 0x60),
                 (0xFF, 0xFD, 0x80), (0x60, 0xFF, 0x60)]

# 吃/写符号的闪光用纯色高亮版（比纸带上的符号色更饱和、更亮）
FLASH_COLORS = [(0xF5, 0xF5, 0xF5), (0x1E, 0x4B, 0xFF), (0xFF, 0x14, 0x14),
                (0xFF, 0xC8, 0x00), (0x00, 0xD8, 0x18)]


def spark_scale(kind, u):
    """闪光光斑占一格的边长比：吃掉是 1→0 收缩，写出是 0→1 扩张。"""
    u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
    return (1.0 - u) if kind == "eat" else u


# ---------------------------------------------------------------- 关卡图布局

def level_graph():
    """复刻 Manufactoria.loadLevels 里的 buttonLayout：按解锁波次分列。"""
    unlocked = [0] * len(LEVELS)
    unlocked[0] = 1
    cols = []
    while True:
        beaten = {LEVELS[i].name for i, s in enumerate(unlocked) if s == 2}
        for lv in LEVELS[:MAIN_COUNT]:
            if unlocked[lv.index] == 0 and lv.unlocked_by(beaten):
                unlocked[lv.index] = 1
        row = [lv.index for lv in LEVELS[:MAIN_COUNT] if unlocked[lv.index] == 1]
        if not row:
            break
        for i in row:
            unlocked[i] = 2
        cols.append(row)
    return cols


GRAPH = level_graph()


def graph_positions():
    icon = 19
    n = len(GRAPH)
    col_sep = (320 - n * icon) / (n + 1)
    out = {}
    for i, col in enumerate(GRAPH):
        x = int(i * icon + (i + 1) * col_sep)
        row_sep = (160 - len(col) * icon) / (len(col) + 1)
        for j, lv in enumerate(col):
            out[lv] = (x, int(j * icon + (j + 1) * row_sep + 70))
    if n:
        for k in range(BONUS_OFFSET, MAIN_COUNT + 3):
            out[k] = (int(104 + (k - BONUS_OFFSET) * (col_sep + icon)), 204)
    return out


POSITIONS = graph_positions()


# ---------------------------------------------------------------- 公共绘制

GRID_LINE = (0x80, 0x80, 0x80)     # 棋盘格子线：50% 灰（原素材是纯黑，太扎眼）
_GRID_PLATE = {}


def _grid_plate():
    """grid.png 的黑线换成 50% 灰，纸色和左上角那圈淡阴影照旧（只改一次，缓存）。"""
    plate = _GRID_PLATE.get("plate")
    if plate is not None:
        return plate
    plate = assets.bg("grid.png").copy()
    s = plate.surf
    for py in range(s.get_height()):
        for px_ in range(s.get_width()):
            r, g_, b, a = s.get_at((px_, py))
            if a > 200 and r + g_ + b < 120:       # 实心黑线（阴影的 alpha 很低，不动）
                s.set_at((px_, py), GRID_LINE + (255,))
    _GRID_PLATE["plate"] = plate
    return plate


def draw_board_paper(surf, board):
    """原版 BuildState 的底板：grid.png 只在盘面窗口里露出来，其余是 #a1a1a1。

    grid.png 的格子线画在每格右边/下边，所以最后一格的右/下线就是盘面外框；
    以前取到 size+2 宽、描边再画在 size+2 上，右边和下边就叠成 2px、比左边上边粗。
    现在素材只取到 size+1、描边也画在 size+1，四条外边线都是同一条 1px 线。
    格子线是 50% 灰（`GRID_LINE`），不是素材里那种纯黑。
    """
    plate = _grid_plate()             # 244x240，画在 (76,0)
    x, y, size = board.bx, board.by, board.size
    src = pygame.Rect(x - 1 - 76, y - 1, size + 1, size + 1)
    surf.blit(plate, (x - 1, y - 1), src)
    draw.rect(surf, GRID_LINE, (x - 1, y - 1, size + 1, size + 1), 1)


def draw_selection_mask(surf, cells, sel_color=None):
    """选区罩：原版 SelectTool 的选中框是 createGraphic(w, h, 0x80808080)——半透明灰罩，
    不是实心方块（不然元件被盖住，转了朝向也看不出来）。放不下时换成红罩。

    单独拎出来，好让「已经离盘、要后画一遍本体」的整组（刚体转过/正在拖）
    把罩子盖在**本体之后**，不然履带被压成没选中的样子，只剩 1px 灰边。
    """
    box_ = pygame.Surface((GRID, GRID), pygame.SRCALPHA)
    box_.fill(sel_color or (0x80, 0x80, 0x80, 0x80))
    for hx, hy in cells:
        surf.blit(box_, (hx * GRID, hy * GRID))


def draw_tiles(surf, board, frame=0, highlight=None, skip=(), sel_color=None):
    """画盘面上的元件。

    highlight 可以是一格，也可以是一串格子（多选/拖动预览）；skip 里的格子只画选中框、
    不画本体（拖动时本体画在鼠标那头）。
    """
    if highlight and isinstance(highlight[0], int):
        highlight = [highlight]
    skip = set(skip)
    cells = [k for k in board.cells if k not in skip]
    for (x, y) in cells:
        tile = board.cells[(x, y)]
        if isinstance(tile, (Source, Destination)):
            continue
        tile.draw(surf, x * GRID, y * GRID, frame)
    board.source.draw(surf, 12 * GRID, board.inv * GRID)
    board.dest.draw(surf, 12 * GRID, (board.dim + board.inv - 1) * GRID)
    draw_selection_mask(surf, highlight or (), sel_color)


# 纸带圆点与行距：圆点直径 9，列距 9（只留一丝缝）、行距 11（缝 2px）
TAPE_DOT = 9
TAPE_GAP_X = 9
TAPE_GAP_Y = 11
TAPE_COLS = 5           # 只给失败/成功页那排小纸带用，大框的列数按宽度现算
TAPE_BAR_W = 8          # 纸带框/数字框右侧留出来给竖向滚动条的窄条
NUM_LINES = 4           # 二进制数字框至少 4 行
NUM_LINE_H = 9


def draw_symbol(surf, x, y, color_index, alpha=255):
    """纸带上的一个圆点：高分辨率圆片（draw.symbol_dot），不再是 9x9 帧放大的马赛克。"""
    art = draw.symbol_dot(SYMBOL_COLORS[color_index], TAPE_DOT)
    if alpha >= 255:
        surf.blit(art, (x, y))
        return
    img = art.copy()
    img.surf.fill((255, 255, 255, alpha), None, pygame.BLEND_RGBA_MULT)
    surf.blit(img, (x, y))


def binary_display(data, max_len=11):
    """BinaryHelper.updateValue：把纸带上这一串读成二进制显示用的数字。

    g/y 是分隔符，把串切成几截；每截里 b=1、r=0，从**尾部**开始读（最后一个是低位），
    几截用 ":" 连起来。超过 32 位的截拆成高/低两半再接回去（原版 ASSUMPTION 那段）。
    整截里有非二进制符号才给 "(?)"，正常的分隔之后是遇不到的。
    """
    from .tiles import LETTER_OF
    s = "".join(ch if isinstance(ch, str) else LETTER_OF[ch] for ch in data)
    parts = s.split("g") if "g" in s else [s]
    segs = []
    for chunk in parts:
        segs.extend(chunk.split("y"))
    out = []
    for seg in segs:
        lo = hi = 0
        for i in range(1, min(len(seg), 31) + 1):
            if seg[-i] == "b":
                lo |= 1 << (i - 1)
        for i in range(32, len(seg) + 1):
            if seg[-i] == "b":
                hi |= 1 << (i - 32)
        val = str(lo) if not hi else str(hi) + str(lo)
        out.append(val)
    text = out[0] if out else "0"
    for extra in out[1:]:
        if extra:
            text += ":" + extra
    if max_len and len(text) > max_len:           # 原版 MAX_LENGTH = 11：太长中间收成 "..."
        keep = max_len - 3
        text = text[:keep - keep // 2] + "..." + text[-(keep // 2):]
    return text


def disc_index(i):
    """第 i 个符号按钮对应的转盘代号：0-3 → 1-4（蓝红黄绿），4 → 0（灰 = 删一个）。"""
    return 0 if i >= 4 else i + 1


def _tape_rows(data, cols=TAPE_COLS):
    return max(1, (len(data) + cols - 1) // cols)


def _bar_thumb(track, total, visible, top):
    """滑块该在哪、能走多远（全游戏共用 draw.bar_thumb 那一套）。"""
    return draw.bar_thumb(track, total, visible, top)


def _scroll_bar(surf, track, total, visible, top=0):
    """内容装不下时画一条滚动条（统一外观见 draw.BAR_*）。"""
    return draw.bar_draw(surf, track, total, visible, top)


def tape_panel_boxes(x, y, w=76, h=205, binary=False):
    """面板的两块：上面圆点框、下面数字框（binary 才有），同宽、中间一条分隔线。"""
    box = pygame.Rect(x, y, w, h)
    num = None
    if binary:
        nh = NUM_LINES * NUM_LINE_H + 4
        num = pygame.Rect(box.x, box.bottom - nh, box.w, nh)
    tape = pygame.Rect(box.x + 1, box.y + 1, box.w - 2 - TAPE_BAR_W,
                       ((num.y - 1) if num is not None else (box.bottom - 1)) - (box.y + 1))
    return box, tape, num


_TAPE_VIEW = {}          # 面板矩形 -> 滚到哪了（按面板记住，来回换界面也不丢）


def _tape_view(x, y, w, h):
    key = (int(x), int(y), int(w), int(h))
    view = _TAPE_VIEW.get(key)
    if view is None:
        view = {"tape": 0, "num": 0, "n": -1, "tape_max": 0, "num_max": 0,
                "tape_bar": None, "num_bar": None, "drag": None}
        _TAPE_VIEW[key] = view
    return view


def tape_panel_wheel(x, y, w, h, binary, pos, dy, n):
    """滚轮：鼠标压在哪个框里就滚哪个框（往上滚 = 看更早的行）。返回有没有吃掉。"""
    _box, tape, num = tape_panel_boxes(x, y, w, h, binary)
    view = _tape_view(x, y, w, h)
    if view["n"] != n:                    # 串一变就回到最新那一行
        view["n"] = n
        view["tape"] = 0
        view["num"] = 0
    if num is not None and num.collidepoint(pos):
        view["num"] = max(0, min(view["num_max"], view["num"] + int(dy)))
        return True
    if tape.collidepoint(pos):
        view["tape"] = max(0, min(view["tape_max"], view["tape"] + int(dy)))
        return True
    return False


def _bar_tracks(box, tape, num):
    """两条滚动条的轨道（跟 draw_tape_panel 里画的完全同一处）。"""
    tracks = {"tape": draw.bar_track(box, tape.y + 1, tape.bottom - 1)}
    if num is not None:
        tracks["num"] = draw.bar_track(box, num.y + 2, num.bottom - 2)
    return tracks


def _drag_to(view, pos):
    which, grab = view["drag"]
    bar = view.get(which + "_bar")
    if bar is None:                     # 拖动中内容变了、条没了
        view["drag"] = None
        return
    track, thumb, span = bar
    room = max(1, track.h - thumb.h)
    frac = (pos[1] - track.y - grab) / float(room)
    # 滑块越往下 = 越靠内容末尾（偏移 0 = 最新那行在底下），跟绘制时的滑块位置同一套方向
    view[which] = max(0, min(span, span - int(round(frac * span))))


def tape_panel_bar_press(x, y, w, h, binary, pos):
    """按在滚动条上：拖滑块或直接跳到那一段。返回有没有吃掉这次点击。"""
    box, tape, num = tape_panel_boxes(x, y, w, h, binary)
    view = _tape_view(x, y, w, h)
    for which in ("tape", "num"):
        bar = view.get(which + "_bar")
        if bar is None:
            continue
        track, thumb, _span = bar
        if track.collidepoint(pos):
            grab = (pos[1] - thumb.y) if thumb.collidepoint(pos) else thumb.h / 2.0
            view["drag"] = (which, grab)
            _drag_to(view, pos)
            return True
    return False


def tape_panel_bar_move(x, y, w, h, pos):
    """拖着滚动条走。返回 True = 正在拖，这次鼠标移动归它。"""
    view = _tape_view(x, y, w, h)
    if not view.get("drag"):
        return False
    _drag_to(view, pos)
    return True


def tape_panel_bar_release(x, y, w, h):
    view = _tape_view(x, y, w, h)
    had = bool(view.get("drag"))
    view["drag"] = None
    return had


def _binary_lines(box, data):
    """把数字拆成一行一行（每行几个字按框宽算，优先在 ":" 后面断）。"""
    text = binary_display(data, max_len=0)        # 框里给足行数，不必再截断
    per = max(1, int((box.w - 2 - TAPE_BAR_W) / 4.0))   # 7 号字一个数字宽 4
    lines, cur = [], ""
    for seg in text.split(":"):
        piece = seg + ":"
        if cur and len(cur) + len(piece) > per:
            lines.append(cur.rstrip(":"))
            cur = piece
        else:
            cur += piece
    if cur:
        lines.append(cur.rstrip(":"))
    while any(len(ln) > per for ln in lines):    # 单截就超宽：硬切
        out = []
        for ln in lines:
            if len(ln) > per:
                out.extend([ln[:per], ln[per:]])
            else:
                out.append(ln)
        lines = out
    return lines or [""]


def draw_tape_panel(surf, x, y, data, binary=False, w=76, h=205):
    """输入串：上面一框放圆点、下面一框放二进制数字，两框同宽、中间就一条分隔线。

    两个框右侧都留一条竖滚动条的窄条，剩下的宽度全给内容（列数按框宽现算）；装不下
    默认滚到看得见打印臂那一行，两个框都能用滚轮往上翻（`tape_panel_wheel`）。
    """
    box, tape, num = tape_panel_boxes(x, y, w, h, binary)
    draw.field(surf, box)
    if num is not None:
        draw.rect(surf, draw.FIELD_LINE, (num.x + 1, num.y, num.w - 2, 1))   # 中间就一条线
    view = _tape_view(x, y, w, h)
    if view["n"] != len(data):
        view["n"] = len(data)
        view["tape"] = 0
        view["num"] = 0

    cols = max(1, tape.w // TAPE_GAP_X)
    rows = _tape_rows(data, cols)
    vis = max(1, tape.h // TAPE_GAP_Y)
    base = max(0, rows - vis)                     # 跟着打印臂时最上面那一行
    view["tape_max"] = base
    sc = max(0, base - min(view["tape"], base))
    prev = surf.get_clip()
    surf.set_clip(pygame.Rect(tape.x, tape.y, tape.w, tape.h))
    for i in range(sc * cols, min(len(data), (sc + vis) * cols)):
        col, row = i % cols, i // cols - sc
        draw_symbol(surf, tape.x + col * TAPE_GAP_X, tape.y + row * TAPE_GAP_Y, data[i])
    # 打印臂：转盘正压在下一个要打的位置上（盘心 = 圆点中心），臂往右铺开
    idx = len(data)
    hx, hy = idx % cols, idx // cols - sc
    if 0 <= hy < vis:
        cx = tape.x + hx * TAPE_GAP_X + TAPE_DOT / 2.0
        cy = tape.y + hy * TAPE_GAP_Y + TAPE_DOT / 2.0
        draw.writehead(surf, cx, cy, max(1, tape.right - cx), TAPE_DOT)
    surf.set_clip(prev)
    tracks = _bar_tracks(box, tape, num)
    view["tape_bar"] = None
    if rows > vis:
        thumb, span = _scroll_bar(surf, tracks["tape"], rows, vis, sc)
        view["tape_bar"] = (tracks["tape"], thumb, span)
    if num is not None:
        lines = _binary_lines(num, data)
        view["num_max"] = max(0, len(lines) - NUM_LINES)
        view["num"] = min(view["num"], view["num_max"])
        start = max(0, len(lines) - NUM_LINES - view["num"])
        for k, ln in enumerate(lines[start:start + NUM_LINES]):
            draw.text(surf, ln, num.x + 2, num.y + 2 + k * NUM_LINE_H, 7, draw.BLACK)
        view["num_bar"] = None
        if len(lines) > NUM_LINES:
            thumb, span = _scroll_bar(surf, tracks["num"], len(lines), NUM_LINES, start)
            view["num_bar"] = (tracks["num"], thumb, span)


def mini_tape(surf, x, y, s):
    """失败/成功界面的小纸带（PseudoQueue）。"""
    surf.blit(assets.image("Queue/tape-s.png"), (x, y))
    from .tiles import SYMBOL_OF
    for i, ch in enumerate(s[:15]):
        line, pos = divmod(i, 5)
        draw_symbol(surf, x + 3 + pos * 15, y + 10 + line * 16, SYMBOL_OF[ch])


# ---------------------------------------------------------------- 状态基类

class State:
    def __init__(self, app):
        self.app = app

    def enter(self):
        pass

    def handle(self, e):
        pass

    def update(self, dt):
        pass

    def draw(self, surf):
        pass

    def cursor_name(self):
        """要画哪个鼠标形象（见 cursors.SHEET）。默认是指向手。"""
        return "point"

    # 便捷：把按钮列表画出来并返回被点的按钮
    def draw_buttons(self, surf, mouse):
        hit = None
        for b in getattr(self, "buttons", []):
            b.draw(surf, mouse)
            if b.hit(mouse):
                hit = b
        return hit


# ---------------------------------------------------------------- 主菜单

# 左下说明区（x=5、y=165、宽 95、下沿 232）与悬停气泡共用的字号。
# 原版每关各自缩字号，同一关里名字大、正文小、气泡又是另一个尺寸，看着乱；
# 这里干脆全菜单统一：取"最长那段也整块放得下"的最大字号。
_MENU_TXT = {}


def _block_fits(s, x, y, width, max_y, size):
    """text_block_fit 的判定条件（抄一遍，好在不画的时候先试字号）。"""
    longest = max((draw.text_w(w, size) for para in s.split("\n") for w in para.split(" ")),
                  default=0)
    if longest > width:
        return False
    lines = draw.wrap(s, width, size)
    return y + len(lines) * (draw.line_h(size) + 1) <= max_y + 0.5


def menu_text_sizes():
    """(名字字号, 说明字号)：全主菜单一套，按当前缩放缓存。"""
    key = round(draw.SCALE, 3)
    hit = _MENU_TXT.get(key)
    if hit is not None:
        return hit
    main = [lv for lv in LEVELS if lv.index < MAIN_COUNT]
    name_sz = 14
    while name_sz > 8 and max(draw.text_w(label(lv.index), name_sz) for lv in main) > 150:
        name_sz -= 1
    fluff_sz = 9
    while fluff_sz > 5 and not all(_block_fits(lv.fluff, 5, 165, 95, 232, fluff_sz) for lv in main):
        fluff_sz -= 1
    _MENU_TXT[key] = (name_sz, fluff_sz)
    return _MENU_TXT[key]


class MenuState(State):
    def enter(self):
        self.hovered = None
        self.app.level_entry = "menu"          # 从菜单进的关，退出时回菜单
        self.buttons = []
        self.buttons = [draw.Button((x, 40, 20, 20), assets.ui(icon), short, long_)
                     for x, icon, short, long_ in [
                         (80, "camera_button.png", "Education!",
                          "Re-watch educational presentations! Don't go blind!"),
                         (123, "cog.png", "Level Editor!", "Make new levels! Edit old ones!"),
                         (166, "input_tab.png", "Load a level!", "Paste a level code from a friend "
                                                                "and rebuild that machine!"),
                         (209, "reset_button.png", "Reset!", "Reset your game! Erase all game progress! Permanent!"),
                         (252, "credits_button.png", "Credits!", "WHO IS RESPONSIBLE FOR THIS? Find out!"),
                         (295, "window_default.png", "Default size!",
                          "Back to the normal window size (960x720)!")]]
        # 原版 MenuState.deployButtons："add secret levels?" —— 只有 Seraphim 解锁之后
        # （= 主线最后一关 Engineers! 通关）那一排隐藏关才建出来，之前菜单上根本看不到。
        bonus_visible = bool(self.app.save.unlocked[BONUS_OFFSET])
        self.levels = []
        for idx, (x, y) in POSITIONS.items():
            if idx >= MAIN_COUNT + 3:
                continue
            if idx >= BONUS_OFFSET and not bonus_visible:
                continue
            self.levels.append((idx, pygame.Rect(x, y, 19, 19)))
        self.tooltip = draw.Tooltip()

    def level_button(self, surf, idx, rect, mouse):
        state = self.app.save.unlocked[idx]
        color = {LOCKED: (0xD0, 0x16, 0x16), UNLOCKED: (0xDF, 0xDF, 0xDF),
                 BEATEN: (0x16, 0xD0, 0x16)}[state]
        moused = rect.collidepoint(mouse) and state != LOCKED
        if moused and pygame.mouse.get_pressed()[0]:
            surf.blit(assets.ui("levelbutton_shadow.png"), rect.move(1, 1))
            rect = rect.move(-1, -1)
        draw.rect(surf, color, rect)
        surf.blit(assets.ui("levelbutton_border.png"), rect)
        surf.blit(assets.robot_icon(LEVELS[idx].robot), (rect.x + 2, rect.y + 2))
        if state == LOCKED:
            surf.blit(assets.ui("levelbutton_cover.png"), rect)
        return moused

    def draw(self, surf):
        surf.fill(draw.BG)
        mouse = self.app.mouse
        surf.blit(assets.bg("Manufactoria.png"), (8, 4))

        for b in self.buttons:
            b.draw(surf, mouse)

        # 关卡之间的连线（父关→子关），3px，父关已通关则绿色。
        # 底下那排三个隐藏关（Seraphim/Ophanim/Metatron）自己在一条横线上相连，
        # 但不和主网络相连——Seraphim 的 parents 里写着 Engineers!，那条要跳过，
        # 否则会横穿整个菜单。所以只保留"同侧"的父子连线。
        for idx, rect in self.levels:
            lv = LEVELS[idx]
            core = (rect.centerx, rect.centery)
            for parent in lv.parents:
                pidx = next((l.index for l in LEVELS if l.name == parent), None)
                if pidx is None or pidx not in POSITIONS:
                    continue
                if (pidx >= BONUS_OFFSET) != (idx >= BONUS_OFFSET):
                    continue
                px, py = POSITIONS[pidx]
                # 中心必须和 core 用同一套算法（19px 图标 +9），原来这里写成 +10，
                # 于是每一段"水平"连线都歪了 1px，看着就是全部有点斜。
                pc = (px + 9, py + 9)
                col = (0x36, 0xF0, 0x36) if self.app.save.unlocked[pidx] == BEATEN else (0xCF, 0xCF, 0xCF)
                draw.line(surf, col, core, pc, 3)

        hovered = None
        for idx, rect in self.levels:
            if self.level_button(surf, idx, rect, mouse):
                hovered = idx
        self.hovered = hovered

        # 左下信息栏（原版：名字、时间、零件数、世界观文案）；字号全菜单统一
        name_sz, fluff_sz = menu_text_sizes()
        if hovered is not None:
            lv = LEVELS[hovered]
            draw.text(surf, label(hovered), 5, 70, name_sz)
            if self.app.save.unlocked[hovered] == BEATEN:
                t = self.app.save.times.get(lv.name)
                p = self.app.save.parts.get(lv.name)
                draw.text(surf, "Best time: " + (render_time(t) if t else "(no record)"), 5, 95, fluff_sz)
                draw.text(surf, "Fewest parts: " + (str(p) if p else "(no record)"), 5, 115, fluff_sz)
            draw.text_block(surf, lv.fluff, 5, 165, 95, fluff_sz, max_y=232)

        draw.text(surf, "v1.30l!", 320 - draw.text_w("v1.30l!") - 2, 225)

        # 悬停说明：优先关卡按钮，其次顶部按钮
        target = None
        if hovered is not None:
            lv = LEVELS[hovered]
            if self.app.save.unlocked[hovered] == LOCKED:
                target = _Desc("Locked! " + tag(lv.index),
                               "These robots are not yet ready for testing.")
            else:
                target = _Desc("Test robotic " + lv.name.lower().rstrip("!") + " " + tag(lv.index),
                               lv.fluff)
        else:
            target = next((b for b in self.buttons if b.hit(mouse)), None)
        self.tooltip.size = fluff_sz        # 气泡字号跟着左下说明走，别一大一小
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, mouse)

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            for idx, rect in self.levels:
                if rect.collidepoint(pos) and self.app.save.unlocked[idx] != LOCKED:
                    deck = intro_deck_for(self.app, idx)
                    if deck is not None:                 # 新工具第一次登场：先播过场
                        self.app.set_state(IntroState(self.app, deck, index=idx))
                    else:
                        self.app.open_level(idx)
                    return
            for i, b in enumerate(self.buttons):
                if b.rect.collidepoint(pos):
                    if i == 0:
                        self.app.set_state(TabState(self.app))
                    elif i == 1:
                        self.app.set_state(LevelSelectState(self.app))
                    elif i == 2:
                        self.app.set_state(SaveLoadState(self.app, None))
                    elif i == 3:
                        self.app.set_state(ConfirmResetState(self.app))
                    elif i == 4:
                        self.app.set_state(CreditsState(self.app))
                    else:
                        self.app.reset_window()          # 恢复默认窗口尺寸
                    return


class _Desc:
    def __init__(self, short, long_):
        self.short, self.long = short, long_

    def describe(self, verbose):
        return self.long if verbose else self.short


def entry_state(app):
    """原版 Manufactoria.levelEntry：从关卡出去回哪儿（主菜单或编辑器关卡列表）。"""
    if getattr(app, "level_entry", "menu") == "select":
        return LevelSelectState(app)
    return MenuState(app)


# ---------------------------------------------------------------- 建造

# 空手态：选择工具再点一次就进入这个状态——盘面不接任何动作，只剩悬停气泡。
# 不能用 None（那是垃圾工具的删除模式），所以给它一个独立的字符串哨兵。
NO_TOOL = "none"

PALETTE = [
    # (x, y, 元件类, 快捷键数字, 需要的工具档)
    (2, 4, GreenPusher, 7, COLOR),
    (29, 4, YellowPusher, 8, COLOR),
    (55, 4, GreenYellowPuller, 9, FULL),
    (2, 40, BluePusher, 4, WRITING),
    (29, 40, RedPusher, 5, WRITING),
    (55, 40, BlueRedPuller, 6, BASIC),
    (2, 76, Belt, 1, PROTO),
]


def tool_available(level, need):
    t = level.tools
    if need == PROTO:
        return True
    if need == BASIC:
        return t >= BASIC
    if need == WRITING:
        return t in (WRITING, FULL)
    if need == COLOR:
        return t in (COLOR, FULL)
    return t == FULL


def brush_icon(cls, facing=LEFT, flip=False, frame=0):
    """手里那件元件的图标（15x15 逻辑尺寸，直接返回高清 Art，不再拼小画布）。"""
    if cls is Belt:
        img = assets.tile_image({LEFT: "belt_l.png", UP: "belt_u.png",
                                 RIGHT: "belt_r.png", DOWN: "belt_d.png"}[facing])
        n = frame % 5
        src = (0, n * 15, 15, 15) if facing in (LEFT, RIGHT) else (n * 15, 0, 15, 15)
        return img.subsurface(src)
    if cls is BlueRedPuller:
        inst = BlueRedPuller(facing, flip)
    elif cls is GreenYellowPuller:
        inst = GreenYellowPuller(facing, flip)
    else:
        inst = cls(facing)
    img = assets.tile_image(inst.art())
    return img.rotate(-90 * inst.facing) if inst.facing else img


class BuildState(State):
    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        if app.board is None or app.board.dim != self.level.dim:
            app.board = Board(self.level.dim)
        self.board = app.board
        # 进盘面的默认工具：见 idle_tool()。以前默认 tool=None 是"删除模式"，
        # 一进盘面随手点一下就把元件删了。
        self.tool = self.idle_tool()
        self.facing = LEFT
        self.flip = False
        self.selected = None        # (x, y) 选中的主格（多选时是第一个）
        self.sel = []               # 多选：选中的格子列表，顺序 = 拖放时的对应顺序
        self.sel_carry = None       # 整组刚体转 90° 后：[(格子, 元件)]，件已从盘上拿起
        self.sel_home = None        # 拿起前的原位，放不下时整组退回这里
        self.drag = None            # 选择工具的拖动/框选状态，见 _on_down_select
        self.dragging = False
        self.last_cell = None
        self.tooltip = draw.Tooltip()
        self.buttons = []
        self.palette_hits = []
        self.autosave = 0.0
        # undo/redo：整盘存档码快照，底 = 第一次进这一关时的机器。
        # 进出运行/自编输入/帮助/存档这些下级界面不会重置它——只有从菜单重新进关才重来
        # （`Game.open_level()` 负责把这一关的栈清掉）。
        keep = app.undo_keep.get(index)
        if keep is None:
            self.undo_stack = [self.board.dump()]
            self.redo_stack = []
        else:
            self.undo_stack, self.redo_stack = keep
        app.undo_keep[index] = (self.undo_stack, self.redo_stack)

    def update(self, dt):
        # 原版 BuildState 每 15 秒自动存一次机器
        self.autosave += dt
        if self.autosave >= 15.0:
            self.autosave = 0.0
            self.app.save_board()
        self.poll_direction()

    def poll_direction(self):
        """兜底：原版是 FlxG.keys 查询物理键状态，不靠按键事件。

        中文输入法激活或窗口刚获得焦点时，KEYDOWN 可能根本进不来（WASD
        看起来完全失灵）。这里每帧直接读键盘状态补朝向：幂等（只赋值，
        不累积旋转），所以按住不放也不会转飞。选中元件时同样按这个规则给
        选区改朝向——和手里拿着件时的 WASD 完全一致。
        """
        if self.tool in (None, "garbage"):
            return
        for ch, face in (("a", LEFT), ("w", UP), ("s", DOWN), ("d", RIGHT)):
            if keys.held(ch):
                if self.sel_carry is not None or len(self.sel) > 1:
                    continue            # 多选/整组转过之后不跟着 WASD 各自转向
                if self.sel:
                    self.set_facing(face)
                elif self.tool != "select":
                    self.facing = face

    def enter(self):
        # 原版 BuildState.create 里 MALEVOLENCE_TIME = 0：回到盘面就得重扫，
        # 否则改了机器还拿旧成绩、旧反例跑，等于白扫。
        self.app.malevo = None
        self.buttons = []
        # 动作按钮（原版 BuildState.create）
        self.run_btn = draw.Button((3, 112, 20, 20), assets.ui("run.png"), "Run!",
                                   "Run your machine! See if it works!")
        self.input_btn = draw.Button((28, 112, 20, 20), assets.ui("edit.png"), "Input!",
                                     "Create your own set of input! Experiment with your machine!")
        self.save_btn = draw.Button((53, 112, 20, 20), assets.ui("floppy.png"), "Save / Load!",
                                    "Copy this machine's code to the clipboard, or paste "
                                    "somebody else's code in!")
        self.help_btn = draw.Button((54, 215, 20, 20), assets.ui("huh.png"), "Help!",
                                    "Confused about controls? Want advanced techniques? Well...")
        self.clear_btn = draw.Button((29, 215, 20, 20), assets.ui("clear.png"), "Clear!",
                                     "Erase the current machine! Destroy all parts! Permament! Be careful!")
        self.menu_btn = draw.Button((5, 215, 20, 20), assets.ui("back.png"), "Main Menu!",
                                    "Return to Main Menu! (Choose another level?)")
        # undo/redo：和右侧旋转列同尺寸（16×16）、同款板子（黑边 + 内圈白边），
        # 排在 CCW(128) 正下方：组内节距 24 和上面那组一样，与上组之间留 16。
        self.undo_btn = draw.Button((79, 160, 16, 16), assets.ui("undo.png"), "Undo!",
                                    "Step back one change! Back to how the level started, if you keep going.")
        self.redo_btn = draw.Button((79, 184, 16, 16), assets.ui("redo.png"), "Redo!",
                                    "Put back the change you just undid!")
        self.buttons = [self.run_btn]
        # 原版：Input 按钮要 PROTO2（第 2 关）通关后才出现，而且自定义关没有
        if self.app.save.is_beaten(1) and not is_custom(self.index):
            self.buttons.append(self.input_btn)
        self.buttons += [self.save_btn, self.help_btn, self.clear_btn, self.menu_btn,
                         self.undo_btn, self.redo_btn]
        # 工具格：位置固定，先把命中区域建好（不用等第一次绘制）
        self.palette_hits = [(pygame.Rect(x, y, 19, 19), cls, need, hot)
                             for x, y, cls, hot, need in PALETTE]
        self.palette_hits.append((pygame.Rect(29, 76, 19, 19), "select", PROTO, 2))
        self.palette_hits.append((pygame.Rect(55, 76, 19, 19), "garbage", PROTO, 3))
        # 旋转/翻转（只在选中或拿着分支器时可用）。这一组和下面的 undo/redo 用
        # 同一套节距 24（16 的图标 + 8 的缝），两组之间留 16 分出一组。
        self.cw_btn = draw.Button((79, 80, 16, 16), assets.ui("cw_button.png"), "Rotate CW!",
                                  "Rotate the current selection clockwise by 90 degrees!")
        self.flip_btn = draw.Button((79, 104, 16, 16), assets.ui("flip_button.png"), "Flip!",
                                    "Flip the current selection horizontally!")
        self.ccw_btn = draw.Button((79, 128, 16, 16), assets.ui("ccw_button.png"), "Rotate CCW!",
                                   "Rotate the current selection counterclockwise by 90 degrees!")

    # ---- 输入 ----
    def idle_tool(self):
        """空手时手里的东西：选择模式（选择工具一直都有，不按通关解锁）。

        以前空手 = tool=None = 删除模式，点一下盘面就删件，太容易误删；
        真正的删除只走垃圾工具（tool=None 只由它显式设置）。
        """
        return "select"

    def cell_at(self, pos):
        x, y = pos[0] // GRID, pos[1] // GRID
        return (x, y) if self.board.in_bounds(x, y) else None

    def cursor_name(self):
        """照原版 BuildState.updateCursor + SelectTool 的优先级挑光标。

        - 正在框选 / 拖放整组 / 刚体转过的件还提在手上 → 抓握
        - 选择工具：格子外是指向手，压在自己选中的格子上是整组移动，其余是准星
        - 删格工具与拿着件：压在有元件的格子上（出入口除外）→ 不可放置
        - 拿着件压在空格上 → 抓握；其余 → 指向手
        """
        if self.drag or self.sel_carry is not None:
            return "clench"
        if self.tool == NO_TOOL:              # 空手态：只有普通箭头，点盘面没反应
            return "point"
        cell = self.cell_at(self.app.mouse)
        occ = self.board.get(*cell) if cell else None
        solid = occ is not None and not isinstance(occ, (Source, Destination))
        if self.tool == "select":
            if cell is None:
                return "point"
            if self.sel and cell in self.sel:
                return "move"
            return "select"
        if solid:
            return "x"
        if self.tool is None:                 # 删除模式，空格子上没什么可指
            return "point"
        return "clench" if cell else "point"

    def hint_text(self):
        """底部那行提示（原版 toolText）。"""
        if self.tool is None:
            return "Click or drag to delete components!"
        if self.tool == NO_TOOL:
            return "No tool in hand — click a tool on the left!"
        if self.tool == "select":
            if self.sel_carry is not None or len(self.sel) > 1:
                return "Q/E = turn the whole group; space flips; drag to move!"
            if self.sel:
                return "Drag to move; W/A/S/D = face, space flips!"
            return "Click a component, or drag a box over several! Ctrl = add/remove"
        if self.tool is Belt:
            return "Click or drag to place; shift-click to bridge!"
        if self.tool in (BlueRedPuller, GreenYellowPuller):
            return "Click to place; space to flip!"
        return "Click to place!"

    def select_tool(self, cls):
        if self.tool is cls and cls != "select":
            self.tool = self.idle_tool()      # 再点一次 = 放下手里的件，回选择模式
            self.settle_selection()
            return
        self.settle_selection()
        self.tool = cls

    def pick_tool(self, cls):
        """工具格点选。select 是选中工具，garbage 是「进删除模式」。

        选择工具是 toggle：默认就在选择态，再点一次回到空手态（NO_TOOL），
        盘面点不动、只剩悬停气泡；再点一次又回到选择态。
        """
        if cls == "select":
            self.settle_selection()
            self.tool = NO_TOOL if self.tool == "select" else "select"
        elif cls == "garbage":
            self.settle_selection()
            self.tool = None                  # 原版 GarbageButton
        else:
            self.select_tool(cls)

    # ---- 选区 ----
    def set_selection(self, cells):
        self.sel = [tuple(c) for c in cells]
        self.selected = self.sel[0] if self.sel else None

    def sel_items(self):
        """选区的 [(格子, 元件)]：没转过时件还在盘上，转过之后在 sel_carry 里。"""
        if self.sel_carry is not None:
            return list(self.sel_carry)
        out = []
        for c in self.sel:
            t = self.board.get(*c)
            if t is not None:
                out.append((tuple(c), t))
        return out

    def begin_carry(self):
        """把整组从盘上"拿起来"（进 sel_carry），并记住原位，好在放不下时整体退回。"""
        if self.sel_carry is not None:
            return
        items = self.sel_items()
        for c, _t in items:
            self.board.cells.pop(c, None)
        self.sel_carry = items
        # 原位快照连朝向（和分支器的 flip 位）一起记：刚体转向/镜像都是直接改
        # part.facing / part.flip 的，退回时必须一起还原，否则位置回来了、
        # 每个件还是转过（翻过）的样子。
        self.sel_home = [(c, t, [(getattr(p, "facing", None), getattr(p, "flip", None))
                                 for p in self._each_part(t)])
                         for c, t in items]
        self.set_selection([c for c, _t in items])

    def carry_ok(self):
        """拿起来的这一组现在放得回盘里吗：都在盘内、不互相压、也不压别的件。"""
        if self.sel_carry is None:
            return True
        cells = [c for c, _t in self.sel_carry]
        if len(set(cells)) != len(cells):        # 自己跟自己重叠
            return False
        for c in cells:
            if not self.board.in_bounds(*c) or self.board.get(*c) is not None:
                return False
        return True

    def settle_selection(self):
        """放下拿起来的整组：放得下就落盘，放不下就整组退回转之前的位置。"""
        if self.sel_carry is None:
            self.set_selection([])
            return
        items, home = self.sel_carry, self.sel_home
        if self.carry_ok():
            for c, t in items:
                self.board.cells[c] = t
        else:
            for c, t, snap in home:
                for p, (f, fl) in zip(self._each_part(t), snap):
                    if f is not None and hasattr(p, "facing"):
                        p.facing = f
                    if fl is not None and hasattr(p, "flip"):
                        p.flip = fl
                self.board.cells[c] = t
            self.app.say("No room there!", 1.2)
        self.sel_carry = None
        self.sel_home = None
        self.set_selection([])

    def rotate_selection(self, delta):
        """Q/E：把整个选区当刚体绕中心转 90°——位置和朝向一起转。

        转完可能自己重叠或压到别的件／出界：先允许，取消选择时再判定，
        还放不下就整组退回转之前的位置（见 settle_selection）。
        """
        if not self.sel:
            return
        self.begin_carry()
        xs = [c[0] for c, _t in self.sel_carry]
        ys = [c[1] for c, _t in self.sel_carry]
        # 绕"包围盒左上角那一格"（整数格）转 90°，转完再把结果的包围盒左上角
        # 平移回原位。整数格上转 90° 只有"绕格子中心转 + 整格平移"才不会出现
        # 半格坐标；以前绕包围盒中心转，宽高奇偶不一致时中心落在半格上，取整
        # 之后各件的相对位置被拉扯，Ctrl 追加选出来的怪形状就会挤成一团。
        ox, oy = min(xs), min(ys)
        out = []
        for (x, y), tile in self.sel_carry:
            # 朝向那边 +1 是顺时针（见 tiles.py 的 _rotate），所以位置也必须按顺时针转：
            # 屏幕坐标 y 朝下时，顺时针 90° 是 (u, v) -> (-v, u)。以前写反了，位置逆时针、
            # 朝向顺时针，整组转出来像被扭过。
            if delta > 0:                                    # 顺时针（屏幕坐标 y 朝下）
                nx, ny = ox - (y - oy), oy + (x - ox)
            else:
                nx, ny = ox + (y - oy), oy - (x - ox)
            for p in self._each_part(tile):
                if hasattr(p, "facing"):
                    p.facing = (p.facing + (1 if delta > 0 else -1)) % 4
            out.append(((nx, ny), tile))
        dx = ox - min(c[0] for c, _t in out)                 # 整体挪回去，留在原地转
        dy = oy - min(c[1] for c, _t in out)
        out = [((x + dx, y + dy), tile) for (x, y), tile in out]
        self.sel_carry = out
        self.set_selection([c for c, _t in out])

    def selectable(self, x, y):
        tile = self.board.get(x, y)
        return tile is not None and not isinstance(tile, (Source, Destination))

    def box_cells(self, a, b):
        """一个矩形范围内能选的格子（出入口不算），按行优先排序。"""
        x0, x1 = sorted((a[0], b[0]))
        y0, y1 = sorted((a[1], b[1]))
        return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
                if self.selectable(x, y)]

    def select_box(self, a, b):
        """框选：把一个矩形范围内的元件全选上（出入口不算）。"""
        self.set_selection(self.box_cells(a, b))

    def toggle_selection_cells(self, cells):
        """Ctrl 多选：碰到已经选中的就反选，否则加进来。"""
        cur = list(self.sel)
        for c in cells:
            c = tuple(c)
            if c in cur:
                cur.remove(c)
            else:
                cur.append(c)
        self.set_selection(cur)

    def can_move_to(self, off):
        """选区整体平移 off 格是否放得下：每一格都得在盘内、且空格或本来就在选区里。"""
        dx, dy = off
        if self.sel_carry is not None:
            cells = [(x + dx, y + dy) for (x, y), _t in self.sel_carry]
            if len(set(cells)) != len(cells):
                return False
            return all(self.board.in_bounds(*c) and self.board.get(*c) is None for c in cells)
        mine = set(self.sel)
        for x, y in self.sel:
            t = (x + dx, y + dy)
            if not self.board.in_bounds(*t):
                return False
            if t in mine:
                continue
            if self.board.get(*t) is not None:
                return False
        return True

    def move_selection(self, off):
        """把整个选区平移 off 格。只有**全部**目标格都能放下才动手；
        任何一格放不下就整体不动（元件留在原位），返回 False。"""
        dx, dy = off
        if not self.sel or (dx, dy) == (0, 0):
            return True
        if self.sel_carry is not None:            # 拿起中的整组随便挪，落不落得下等松手再判
            self.sel_carry = [((x + dx, y + dy), t) for (x, y), t in self.sel_carry]
            self.set_selection([c for c, _t in self.sel_carry])
            return True
        if not self.can_move_to(off):
            return False
        targets = [(x + dx, y + dy) for x, y in self.sel]
        tiles = [self.board.cells.pop(c) for c in self.sel]
        for t, tile in zip(targets, tiles):
            self.board.cells[t] = tile
        self.set_selection(targets)
        return True

    def place(self, cell):
        x, y = cell
        cur = self.board.get(x, y)
        if self.tool is None:                      # 删除模式
            self.settle_selection()
            self.board.remove(x, y)
            return
        if self.tool is Belt and cur is not None and isinstance(cur, Belt) \
                and (pygame.key.get_mods() & pygame.KMOD_SHIFT) \
                and cur.facing % 2 != self.facing % 2:
            self.board.cells[cell] = Bridge(facing=(self.facing << 1) + (cur.facing >> 1))
            return
        if isinstance(cur, (Source, Destination)):
            return
        if self.tool is Belt:
            tile = Belt(self.facing)
        elif self.tool in (BlueRedPuller, GreenYellowPuller):
            tile = self.tool(self.facing, self.flip)
        else:
            tile = self.tool(self.facing)
        self.board.put(x, y, tile)

    def flip_tool(self):
        """手上的件翻转（原版 BuildButton.flip）：分支器切镜像，其他件反向。"""
        if self.tool in (BlueRedPuller, GreenYellowPuller):
            self.flip = not self.flip
        elif self.tool is not None and self.tool not in ("select", NO_TOOL):
            self.facing = (self.facing + 2) % 4

    # ---- 选中元件的旋转/翻转（对整个选区生效）----
    @staticmethod
    def _each_part(tile):
        if isinstance(tile, Bridge):
            return (tile.over, tile.under)
        return (tile,)

    def hmirror_parts(self, tile):
        """原版 hmirror：一件左右镜像。分支器换 png_flip 那一版，偶数朝向再 +2。"""
        for p in self._each_part(tile):
            if isinstance(p, (BlueRedPuller, GreenYellowPuller)):
                p.flip = not p.flip
                if p.facing % 2 == 0:
                    p.facing = (p.facing + 2) % 4
            elif hasattr(p, "facing") and p.facing % 2 == 0:
                p.facing = (p.facing + 2) % 4

    def flip_selected(self):
        """选中已放的件翻转（原版 SelectTool.flip → 每个成员 hmirror）。"""
        for _cell, tile in self.sel_items():
            self.hmirror_parts(tile)

    def flip_selection(self):
        """空格：把整个选区当刚体左右镜像——位置按包围盒左右对折，朝向按 hmirror 一起翻。

        多选时不能各件原地翻：那会把摆好的造型拆散（朝左的还朝左、朝右的翻成朝左，
        相对走向全乱）。整体镜像后每一件的左右关系和朝向同时反，跑起来才是镜像机。
        """
        if not self.sel:
            return
        self.begin_carry()
        xs = [c[0] for c, _t in self.sel_carry]
        left, right = min(xs), max(xs)
        out = []
        for (x, y), tile in self.sel_carry:
            self.hmirror_parts(tile)
            out.append(((left + (right - x), y), tile))
        self.sel_carry = out
        self.set_selection([c for c, _t in out])

    def set_facing(self, face):
        """把选区里每个元件直接朝 face（UP/LEFT/DOWN/RIGHT）——和手里拿着件时按 WASD 一样。

        桥按两个半件的相对关系整体转（同一格里的十字不会塌成一条直线）。
        """
        for cell in self.sel:
            tile = self.board.get(*cell)
            if tile is None:
                continue
            parts = self._each_part(tile)
            head = parts[0]
            if not hasattr(head, "facing"):
                continue
            delta = (face - head.facing) % 4
            for p in parts:
                if hasattr(p, "facing"):
                    p.facing = (p.facing + delta) % 4

    def rotate(self, delta):
        if self.tool is not None and self.tool not in ("select", NO_TOOL):
            # 原版 BuildState.UIClick → selectedButton.rotateCW()/rotateCCW()：
            # 手里拿的件也能用右侧箭头按钮转
            self.facing = (self.facing + delta) % 4
        elif self.sel:
            if len(self.sel) > 1 or self.sel_carry is not None:
                self.rotate_selection(delta)      # 多选 = 整组刚体转 90°
                return
            for cell in self.sel:
                tile = self.board.get(*cell)
                if tile is None:
                    continue
                for p in self._each_part(tile):
                    if hasattr(p, "facing"):
                        p.facing = (p.facing + delta) % 4

    def handle(self, e):
        self._on_event(e)
        self.maybe_commit()          # 每个动作结束后看一眼：盘面变了就记一步

    def _on_event(self, e):
        pos = self.app.mouse
        if e.type == pygame.KEYDOWN:
            ch = keys.letter(e)          # 认物理键：大写、Caps Lock、Shift 都算
            if pygame.key.get_mods() & pygame.KMOD_CTRL:
                if ch == "z":
                    self.do_undo()
                    return
                if ch == "y":
                    self.do_redo()
                    return
            face = {"a": LEFT, "w": UP, "d": RIGHT, "s": DOWN}.get(ch)
            if face is not None:
                # 和手里拿着件时的 WASD 同一套：W 朝上、A 朝左、S 朝下、D 朝右（绝对朝向，
                # 不是转 90 度）。单选时改那件；多选/整组转过之后 WASD 不管用——那会让
                # 每个件各自转向、把摆好的造型打乱，整组要用 Q/E 刚体转。
                if self.sel_carry is not None or len(self.sel) > 1:
                    pass
                elif self.sel:
                    self.set_facing(face)
                else:
                    self.facing = face
            elif ch == "q":
                self.rotate(-1)
            elif ch == "e":
                self.rotate(1)
            elif ch == "r":
                self.start_run()
            elif e.key in (pygame.K_LEFT, pygame.K_UP, pygame.K_RIGHT, pygame.K_DOWN):
                face = {pygame.K_LEFT: LEFT, pygame.K_UP: UP,
                        pygame.K_RIGHT: RIGHT, pygame.K_DOWN: DOWN}[e.key]
                if self.sel_carry is not None or len(self.sel) > 1:
                    pass
                elif self.sel:
                    self.set_facing(face)
                else:
                    self.facing = face
            elif e.key == pygame.K_SPACE:
                if self.sel:
                    if self.sel_carry is not None or len(self.sel) > 1:
                        self.flip_selection()   # 多选：整组刚性左右镜像
                    else:
                        self.flip_selected()    # 原版 SelectTool：空格翻转选中件
                else:
                    self.flip_tool()
            elif e.key == pygame.K_ESCAPE:
                self.settle_selection()           # 转过还没落盘的先收好/退回再走
                self.app.set_state(entry_state(self.app))
            elif pygame.K_1 <= e.key <= pygame.K_9:
                n = e.key - pygame.K_0
                for x, y, cls, hot, need in PALETTE:
                    if hot == n and tool_available(self.level, need):
                        self.pick_tool(cls)
                # 数字 2/3 是选择工具和垃圾（第 2 关通关后才给）
                if n == 2:
                    self.pick_tool("select")
                elif n == 3:
                    self.pick_tool("garbage")
            return

        if e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 3:                     # 右键：取消/删除
                cell = self.cell_at(pos)
                if cell:
                    self.board.remove(*cell)
                    self.set_selection([c for c in self.sel if c != cell])
                else:
                    self.tool = self.idle_tool()      # 点空地 = 放下手里的件，回选择模式
                    self.settle_selection()
                return
            if e.button != 1:
                return
            # 按钮
            for b in self.buttons:
                if b.rect.collidepoint(pos):
                    self.on_button(b)
                    return
            for b in (self.cw_btn, self.flip_btn, self.ccw_btn):
                if b.rect.collidepoint(pos) and (self.tool or self.sel):
                    self.on_rotate(b)
                    return
            # 工具格（藏起来的那格子点了也没反应）
            for rect, cls, need, hot in self.palette_hits:
                if rect.collidepoint(pos):
                    if cls == "select":
                        self.pick_tool(cls)
                    elif cls == "garbage" or tool_available(self.level, need):
                        self.pick_tool(cls)
                    return
            cell = self.cell_at(pos)
            if self.tool == NO_TOOL:
                # 空手态：盘面不接任何动作（元件、选区都不碰），悬停气泡照常
                self.drag = None
                self.dragging = False
                return
            if cell is None:
                # 点到盘面外面：手里拿着件就放下（回选择模式），选着东西就取消选择
                if self.tool not in (None, "select", NO_TOOL):
                    self.tool = self.idle_tool()
                self.settle_selection()           # 整组转过还没落盘的，先收/退
                self.drag = None
                return
            if self.tool == "select" or self.sel_carry is not None:
                if pygame.key.get_mods() & pygame.KMOD_CTRL:
                    self._ctrl_select(cell)
                else:
                    self._down_select(cell)
                return
            self.place(cell)
            self.dragging = True
            self.last_cell = cell
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            if self.drag:
                self._up_select()
            self.dragging = False
            self.last_cell = None
        elif e.type == pygame.MOUSEMOTION:
            if self.drag:
                self._move_select(pos)
            elif self.dragging:
                cell = self.cell_at(pos)
                if cell and cell != self.last_cell:
                    # 原版 dragClick：拿着带子沿途铺，空着手沿途删，别的件只认单击
                    if self.tool is Belt:
                        self.place(cell)
                    elif self.tool is None:
                        self.board.remove(*cell)
                    self.last_cell = cell

    # ---- 选择工具：点选 / 拖动 / 框选 ----
    def _down_select(self, cell):
        """按下左键：

        - 按在已选中的元件上 → 开始拖动整组；
        - 按在别的元件上 → 改成只选它，并开始拖它；
        - 按在空格上 → 清空选择并开始拉框。

        整组刚体转过的件在 sel_carry 里（盘上是空的），按在它们身上照样能拖。
        """
        if self.sel_carry is not None:
            if cell in self.sel:
                self.drag = {"mode": "move", "from": cell, "off": (0, 0)}
                return
            self.settle_selection()           # 按别处 = 收下/退回这一组
        if self.selectable(*cell):
            if cell not in self.sel:
                self.set_selection([cell])
            self.drag = {"mode": "move", "from": cell, "off": (0, 0)}
        else:
            self.set_selection([])
            self.drag = {"mode": "band", "a": cell, "b": cell}

    def _ctrl_select(self, cell):
        """Ctrl+左键：在已有选区上加减单个元件（拖出去就是加减一个框）。

        整组刚体转过、还悬在手里的那一组先落地；落地会失败（有重叠冲突）时
        整个操作直接不做——先把冲突解决掉再说。
        """
        if self.sel_carry is not None:
            if not self.carry_ok():
                return
            self.settle_selection()
        if not self.selectable(*cell):
            # 从空格起手也能 Ctrl 拉框（框里的件照样加减），单击空处不改变选区
            self.drag = {"mode": "ctrlband", "a": cell, "b": cell, "base": list(self.sel)}
            return
        self.drag = {"mode": "ctrlband", "a": cell, "b": cell, "base": list(self.sel)}
        self.toggle_selection_cells([cell])

    def _drag_offset(self, cell):
        """把位移夹在盘内：整组往外拖到越界之前就停住（松手也就落在那儿）。"""
        dx, dy = cell[0] - self.drag["from"][0], cell[1] - self.drag["from"][1]
        xs = [c[0] for c in self.sel]
        ys = [c[1] for c in self.sel]
        lo_x, hi_x = self.board.x0 - min(xs), self.board.x0 + self.board.dim - 1 - max(xs)
        lo_y, hi_y = self.board.y0 - min(ys), self.board.y0 + self.board.dim - 1 - max(ys)
        return max(lo_x, min(hi_x, dx)), max(lo_y, min(hi_y, dy))

    def _move_select(self, pos):
        cell = self.cell_at(pos)
        if cell is None:
            return
        if self.drag["mode"] in ("band", "ctrlband"):
            self.drag["b"] = cell
        else:
            self.drag["off"] = self._drag_offset(cell)

    def _up_select(self):
        d, self.drag = self.drag, None
        if d["mode"] == "ctrlband":
            if d["a"] != d["b"]:              # 拉出框了：框内整体加减（按下那格已加过，回滚重算）
                self.set_selection(list(d["base"]))
                self.toggle_selection_cells(self.box_cells(d["a"], d["b"]))
            return
        if d["mode"] == "band":
            if d["a"] != d["b"]:
                self.select_box(d["a"], d["b"])
            return
        off = d["off"]
        if off != (0, 0) and not self.move_selection(off):
            self.app.say("No room there!", 1.2)


    # ---- undo / redo ----
    def selecting(self):
        """正在选/正在拖：这一段里不记中间步骤（undo/redo 会先替用户退出选区）。"""
        return bool(self.sel) or self.sel_carry is not None

    def maybe_commit(self):
        """把当前盘面记成一步。选择/拖放/框选过程中不记——整段只算一个原子操作。"""
        if self.selecting() or self.drag or self.dragging:
            return
        cur = self.board.dump()
        if cur != self.undo_stack[-1]:
            self.undo_stack.append(cur)
            self.redo_stack.clear()
            # 布局一变就是这一关的「最新一版」（尚未通过），立刻落盘；跟老串比对、去重
            # 留到退出这一关的时候（Save.settle），中途比会把挪来挪去弄脏历史。
            if getattr(self, "index", None) is not None:
                self.app.save.save_solution(self.index, cur)

    def _restore(self, code):
        for c in [c for c, t in self.board.cells.items()
                  if not isinstance(t, (Source, Destination))]:
            del self.board.cells[c]
        self.board.load(code)
        self.selected = None

    def can_undo(self):
        return self.selecting() or len(self.undo_stack) > 1

    def can_redo(self):
        return self.selecting() or bool(self.redo_stack)

    def leave_selection_for_history(self):
        """undo/redo 前先替用户退出选区：放得下就落盘，放不下整组退回选择前的局面。"""
        if self.selecting():
            self.settle_selection()

    def do_undo(self):
        self.leave_selection_for_history()
        self.maybe_commit()
        if len(self.undo_stack) < 2:
            self.app.say("Nothing to undo!", 1.0)
            return
        self.redo_stack.append(self.undo_stack.pop())
        self._restore(self.undo_stack[-1])
        self.app.malevo = None

    def do_redo(self):
        self.leave_selection_for_history()
        self.maybe_commit()
        if not self.redo_stack:
            self.app.say("Nothing to redo!", 1.0)
            return
        code = self.redo_stack.pop()
        self.undo_stack.append(code)
        self._restore(code)
        self.app.malevo = None

    def on_rotate(self, b):
        if b is self.cw_btn:
            self.rotate(1)
        elif b is self.ccw_btn:
            self.rotate(-1)
        else:
            if self.tool == "select" and self.sel:
                if self.sel_carry is not None or len(self.sel) > 1:
                    self.flip_selection()       # 多选：整组刚性左右镜像
                else:
                    self.flip_selected()
            else:
                self.flip_tool()

    def on_button(self, b):
        if b is self.menu_btn:
            self.settle_selection()
            self.app.save_board()
            self.app.set_state(entry_state(self.app))
        elif b is self.help_btn:
            self.settle_selection()
            self.app.set_state(HelpState(self.app, self))
        elif b is self.run_btn:
            self.start_run()
        elif b is self.clear_btn:
            self.sel_carry = self.sel_home = None
            self.app.board = Board(self.level.dim)
            self.board = self.app.board
            self.set_selection([])
        elif b is self.undo_btn:
            self.do_undo()
        elif b is self.redo_btn:
            self.do_redo()
        elif b is self.save_btn:
            # 原版 StateTransitionButton(53, 112, SaveLoadState)
            self.settle_selection()
            self.app.save_board()
            self.app.set_state(SaveLoadState(self.app, self.index))
        elif b is self.input_btn:
            # 原版 StateTransitionButton(28, 112, InputState)
            self.settle_selection()
            self.app.save_board()
            self.app.set_state(InputState(self.app, self.index))

    def start_run(self):
        self.settle_selection()
        if self.board.parts_used() == 0:
            self.app.say("Place a few parts first!", 2.0)
            return
        self.app.save_board()
        # 原版自定义关没有 MALEVOLENCE 扫描（malevolenceLength = -1），直接跑
        if self.app.malevo is None and not is_custom(self.index):
            self.app.set_state(MalevolenceState(self.app, self.index))
        else:
            self.app.set_state(RunState(self.app, self.index))

    # ---- 绘制 ----
    def keycap(self, surf, x, y, hot, live=True):
        """快捷键：原版 Hotkey.as —— 12x12 小键盘帽 + 居中数字，不可用时压暗。"""
        cap = assets.ui("hotkey.png")
        cx, cy = x + 3, y + 21
        surf.blit(cap, (cx, cy))
        n = str(hot)
        # 按数字字形自身的高度居中（不能拿行高算，行高含上下留白，看起来会偏下）
        f = assets.font(draw.hd_size(7))
        gw, gh = f.size(n)
        draw.text(surf, n, cx + (cap.get_width() - gw / draw.SCALE) / 2,
                  cy + (cap.get_height() - gh / draw.SCALE) / 2 - 0.4, 7,
                  (0x30, 0x30, 0x30) if live else (0x78, 0x78, 0x78))

    @staticmethod
    def _key_down(key):
        """键帽变白用：按物理键轮询（原版 FlxG.keys），不吃大小写。"""
        try:
            return keys.held(key) if isinstance(key, str) else bool(
                pygame.key.get_pressed()[key])
        except Exception:                     # noqa: BLE001
            return False

    def draw_wasd_hint(self, surf, mouse):
        """原版 WASDHint：第 1/2 关手里拿着件时，鼠标周围浮出 A W D S 键帽。"""
        cap = assets.image("key.png")
        idle = draw.tint(cap, (0xB8, 0xB8, 0xB8))
        hot = draw.tint(cap, (0xFF, 0xFF, 0xFF))
        for ch, letter_, (dx, dy) in (("a", "A", (-20, 0)), ("w", "W", (0, -20)),
                                      ("d", "D", (20, 0)), ("s", "S", (0, 20))):
            cx, cy = mouse[0] + dx, mouse[1] + dy
            surf.blit(hot if self._key_down(ch) else idle, (cx - 9, cy - 9))
            draw.centered(surf, letter_, cx, cy - draw.line_h(7) / 2, 7, (0x20, 0x20, 0x20))
        if self.tool in (BlueRedPuller, GreenYellowPuller):
            bar = draw.tint(assets.image("spacebar.png"), (0xB8, 0xB8, 0xB8))
            surf.blit(bar, (mouse[0] - 36, mouse[1] + 40))

    def draw(self, surf):
        surf.fill(draw.BG)
        draw_board_paper(surf, self.board)
        mouse = self.app.mouse
        # 拖动中：原件不画（skip），改画到鼠标落点上；落点放不下就整体标红
        moving = bool(self.drag) and self.drag.get("mode") == "move" and self.drag["off"] != (0, 0)
        off = self.drag["off"] if moving else (0, 0)
        ok = True
        if moving:
            ok = self.can_move_to(off)
        bad_color = (0xC0, 0x30, 0x30, 0x70)
        if self.sel_carry is not None:
            # 整组刚体转过的件已经离盘：先画盘面，再按当前位置画这一组本体，
            # 最后把选区罩盖在本体上（顺序反了会把罩子压在底下，履带看着像没选中）
            ok = self.carry_ok()
            cells = [c for c, _t in self.sel_carry]
            draw_tiles(surf, self.board, self.app.frame)
            for (cx, cy), tile in self.sel_carry:
                tile.draw(surf, cx * GRID, cy * GRID, self.app.frame)
            draw_selection_mask(surf, cells, None if ok else bad_color)
        else:
            target = [(x + off[0], y + off[1]) for x, y in self.sel]
            draw_tiles(surf, self.board, self.app.frame,
                       skip=self.sel if moving else ())
            if moving:
                for (x, y), (tx, ty) in zip(self.sel, target):
                    tile = self.board.get(x, y)
                    if tile is not None:
                        tile.draw(surf, tx * GRID, ty * GRID, self.app.frame)
            if self.sel:
                draw_selection_mask(surf, target, None if ok else bad_color)
        # 框选：半透明灰罩 + 边框（和选中框同一个色号）
        if self.drag and self.drag.get("mode") in ("band", "ctrlband"):
            (ax, ay), (bx, by) = self.drag["a"], self.drag["b"]
            r = pygame.Rect(min(ax, bx) * GRID, min(ay, by) * GRID,
                            (abs(ax - bx) + 1) * GRID, (abs(ay - by) + 1) * GRID)
            band = pygame.Surface(r.size, pygame.SRCALPHA)
            band.fill((0x80, 0x80, 0x80, 0x50))
            surf.blit(band, r.topleft)
            draw.rect(surf, (0xE0, 0xE0, 0xE0), r, 1)

        for rect, cls, need, hot in self.palette_hits:
            # 本关没有的元件整个藏起来（连数字键帽也不画）——原版就是这样，
            # 留一排灰格子加锁只会让新手莫名其妙
            if cls in ("select", "garbage") or not tool_available(self.level, need):
                continue
            x, y = rect.x, rect.y
            box = assets.ui("selection_box.png" if self.tool is cls else "nonselection_box.png")
            surf.blit(box, (x, y))
            icon = brush_icon(cls, self.facing, self.flip, self.app.frame // 3)
            surf.blit(icon, (x + 2, y + 2))
            self.keycap(surf, x, y, hot, True)

        # 选择工具（一直都有）/ 垃圾（垃圾就是删除模式，所以 tool=None 时它才是选中的那格）
        surf.blit(assets.ui("selection_box.png" if self.tool == "select" else "nonselection_box.png"),
                  (29, 76))
        # 16x16 的图标放进 19x19 的格子：按设备像素居中，别靠 +2 那种硬偏移
        draw.blit_center(surf, assets.ui("select_icon.png"), (29, 76, 19, 19))
        self.keycap(surf, 29, 76, 2, True)

        surf.blit(assets.ui("selection_box.png" if self.tool is None else "nonselection_box.png"),
                  (55, 76))
        surf.blit(assets.ui("garbage.png"), (57, 78))
        self.keycap(surf, 55, 76, 3, True)

        for b in self.buttons + [self.cw_btn, self.flip_btn, self.ccw_btn]:
            b.draw(surf, mouse)

        # 关卡名 + 零件数（原版 nameAndParts）
        placed = self.board.parts_used() + (len(self.sel_carry) if self.sel_carry else 0)
        title = "%s Parts Placed: %d" % (label(self.level.index), placed)
        best = self.app.save.parts.get(self.level.name)
        if best:
            title += "; Best: %d" % best
        draw.centered(surf, title, 200, 2)

        # 侧栏说明
        draw.text_block_fit(surf, self.level.desc, 3, 136, 70, 212, 9, 6)

        # 底部提示（原版 toolText）
        draw.centered(surf, self.hint_text(), 200, 225)

        if self.app.toast:
            draw.centered(surf, self.app.toast, 200, 210, 8, (0x20, 0x40, 0x90))

        # 手里的件挂在鼠标上（原版 activateComponent：FlxG.mouse.cursor = component），
        # 这样按 W/A/S/D 能立刻看见朝向变了
        held = self.tool is not None and self.tool not in ("select", NO_TOOL)
        if held:
            hc = self.cell_at(mouse)
            if hc is not None and not isinstance(self.board.get(*hc), (Source, Destination)):
                ghost = brush_icon(self.tool, self.facing, self.flip,
                                   self.app.frame // 3).copy()
                ghost.set_alpha(150)
                surf.blit(ghost, (hc[0] * GRID + 1, hc[1] * GRID + 1))
            # 原版 WASDHint 只在前两关出现
            if self.level.index in (0, 1) and not (pygame.key.get_mods() & pygame.KMOD_SHIFT):
                self.draw_wasd_hint(surf, mouse)

        # 悬停说明：元件格 / 已放元件 / 动作按钮
        target = None
        for rect, cls, need, hot in self.palette_hits:
            if rect.collidepoint(mouse):
                if cls == "select":
                    target = _Desc("Select!", "Pick up components to rotate or flip them!")
                elif cls == "garbage":
                    target = _Desc("Garbage!", "Click to delete components!")
                elif tool_available(self.level, need):
                    target = _Desc(cls.name, cls.desc)
                break
        if target is None:
            cell = self.cell_at(mouse)
            if cell:
                tile = self.board.get(*cell)
                if tile is not None and not isinstance(tile, (Source, Destination)):
                    target = _Desc(tile.name, tile.desc)
                elif isinstance(tile, (Source, Destination)):
                    target = _Desc(tile.name, tile.desc)
        if target is None:
            target = next((b for b in self.buttons + [self.cw_btn, self.flip_btn, self.ccw_btn]
                           if b.hit(mouse)), None)
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, mouse)


# ---------------------------------------------------------------- 运行

class SliderBar:
    """原版 Buttons/SliderBar.as：拖滑块调速，A/D（或 ←/→）连续调速，最左 = 0 = 暂停。

    37 档 timeScale：0, 0.25, 0.5, 0.75, 1, 然后 1→8 均分 14 档，再 8→50 均分 18 档。
    """

    KEYSCROLLSPEED = 10.0

    def __init__(self, x, y, slider_pos=4):
        self.x, self.y = x, y
        self.bar = assets.ui("sliderbar.png")
        self.knob = assets.ui("slider.png")
        self.w, self.h = self.bar.get_size()
        self.rect = pygame.Rect(x, y, self.w, self.h)
        self.slider_x = float(x + slider_pos + 1)
        self.dragging = False
        self.grab = 0.0
        ts = [i / 4.0 for i in range(5)]                       # 0 .. 1
        ts += [(i - 5) * 7 / 13.0 + 1 for i in range(5, 19)]   # 1 .. 8
        ts += [(i - 19) * 42 / 17.0 + 8 for i in range(19, 37)]  # 8 .. 50
        self.timescales = ts

    @property
    def index(self):
        return max(0, min(len(self.timescales) - 1, int(self.slider_x) - self.x - 1))

    @property
    def scale(self):
        return self.timescales[self.index]

    def set_scale(self, want):
        """按倍率就近设滑块（给 1/2/3 这类额外快捷键用）。"""
        best = min(range(len(self.timescales)), key=lambda i: abs(self.timescales[i] - want))
        self.slider_x = self.x + best + 1

    def halt(self):
        self.slider_x = self.x + 1

    def _clamp(self):
        lo = self.x + 1
        hi = self.x + self.w - self.knob.get_width() - 1
        self.slider_x = max(lo, min(hi, self.slider_x))

    def press(self, mouse):
        """左键按下：点在条上就开始拖（原位按=/ 抓滑块）。"""
        if not self.rect.collidepoint(mouse):
            return False
        self.dragging = True
        knob = pygame.Rect(int(self.slider_x), self.y + 9, *self.knob.get_size())
        self.grab = (self.slider_x - mouse[0]) if knob.collidepoint(mouse) \
            else self.knob.get_width() / 2
        self.drag_to(mouse)
        return True

    def drag_to(self, mouse):
        if self.dragging:
            self.slider_x = mouse[0] + self.grab
            self._clamp()

    def release(self):
        self.dragging = False

    def update(self, dt, left=False, right=False):
        """键盘调速（原版：A/D，越慢挪得越细腻）。"""
        step = dt * self.KEYSCROLLSPEED / (self.scale if self.scale > 0 else 1.0)
        if left and not right:
            self.slider_x -= step
            self._clamp()
        elif right and not left:
            self.slider_x += step
            self._clamp()

    def draw(self, surf):
        surf.blit(self.bar, (self.x, self.y))
        surf.blit(self.knob, (int(self.slider_x), self.y + 9))

    def describe(self, verbose=False):
        if verbose:
            return "Change the speed at which the machine runs! Hotkey: A/D!"
        return "Speed: %dx!" % int(self.scale)


class Runner:
    """一个带纸带的机器人在盘面上跑（原版 Robot.as 的动画版）。"""

    # 走过一格要多久（游戏秒）：闪烁的持续时间就是它——机器人碰这个格子到离开这个格子
    CELL_TIME = GRID / ROBOT_SPEED

    def __init__(self, board, test):
        from .engine import Bot
        self.board = board
        self.bot = Bot(test)
        self.cell = (12, board.inv)
        self.t = 0.0
        self.spin = SPIN_TIME
        self.flash = FLASH_TIME
        self.done = False
        self.sprite = assets.robot_icon("minirobo")
        # 吃/写符号的格子闪光：[(格子, 颜色, "eat"/"write", 出生的 age)]
        self.sparks = []
        board.source.opened = True
        board.source.direct(self.bot)     # 入口先把朝向设成向下
        board.source.opened = False
        # 先用无头引擎算一遍这条串要跑多久，免得把「跑得久」误判成「跑不到」：
        # 原版没有动画超时，这里只是为了别让人对着死循环干等到天荒地老。
        from .engine import run as engine_run, TIMEOUT as _TIMEOUT
        res, ticks, _ = engine_run(board.clone(), test)
        self.age = 0.0
        # 动画比引擎慢（原版机器人 30px/s ≈ 每秒 1.9 格），所以按引擎 tick 数
        # 放一个很宽松的上限：只要动画没有跑飞，正常机器绝不会碰到它。
        cell_time = GRID / ROBOT_SPEED
        self.time_limit = 8.0 if res == _TIMEOUT else ticks * cell_time * 2.0 + 5.0

    def step(self, dt):
        self.age += dt
        self.sparks = [s for s in self.sparks if self.age - s[3] < self.CELL_TIME]
        if self.spin > 0:
            self.spin = max(0.0, self.spin - dt)
            return
        if self.bot.dead:
            rate = 2.0 if self.bot.accepted else 1.0
            self.flash = max(0.0, self.flash - dt * rate)
            if self.flash <= 0:
                self.done = True
            return
        self.t += dt * ROBOT_SPEED / GRID
        while self.t >= 1.0 and not self.bot.dead:
            self.t -= 1.0
            from .tiles import DELTA
            dx, dy = DELTA[self.bot.facing]
            nx, ny = self.cell[0] + dx, self.cell[1] + dy
            if not self.board.in_bounds(nx, ny):
                self.bot.die(False)
                self.t = 0.0
                break
            self.cell = (nx, ny)
            tile = self.board.get(nx, ny)
            if tile is None:
                self.bot.die(False)
                self.t = 0.0
                break
            tape = self.bot.tape.data
            before, head = len(tape), (tape[0] if tape else None)
            tile.direct(self.bot)
            after = len(self.bot.tape.data)
            if after > before:                       # 打点器：尾部多了一个符号
                self.sparks.append(((nx, ny), self.bot.tape.data[-1], "write", self.age))
            elif after < before and head is not None:  # 分支器：吃掉了头上那个符号
                self.sparks.append(((nx, ny), head, "eat", self.age))
            if self.bot.dead:
                self.t = 0.0
                break

    def render_pos(self):
        from .tiles import DELTA
        px = self.cell[0] * GRID
        py = self.cell[1] * GRID
        if not self.bot.dead:
            dx, dy = DELTA[self.bot.facing]
            px += dx * self.t * GRID
            py += dy * self.t * GRID
        return px, py

    def _draw_sparks(self, surf):
        """吃/写符号的格子闪光（画在机器人下面）。

        吃掉一个符号：满格的颜色光芒收缩到中心消失；
        写出一个符号：从中心一点扩到满格。时长 = 机器人从碰这格到离开这格。
        这是"过一下"的高亮提示：整格底光 + 纯色光斑 + 固定半径白热芯，
        要艳、要显眼，元件被盖住没关系（飞过去就没了）。
        """
        if not self.sparks:
            return
        k = surf.k if hasattr(surf, "k") else 1.0
        for (cx, cy), color, kind, born in self.sparks:
            u = (self.age - born) / self.CELL_TIME
            s = spark_scale(kind, u)
            u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
            if s <= 0.04:
                continue
            base = FLASH_COLORS[color]
            # 光斑（本体 + 白热芯）要对准元件图里那个小圆圈，不是格子中心
            tile = self.board.cells.get((cx, cy))
            ax, ay = (tile.spark_center() if tile is not None
                      else (GRID * 0.5 - 0.5, GRID * 0.5 - 0.5))
            ax = cx * GRID + ax
            ay = cy * GRID + ay
            # 整格底色：不管光斑收缩到多小，这一格始终整格发亮，一眼就能看见"这格动过"
            # （内缩 1 逻辑像素，别把格子的黑框一起糊掉；两头各留一点淡入淡出，免得硬闪硬灭）
            w = min(1.0, u / 0.10, (1.0 - u) / 0.18)
            a_wash = int(185 * max(0.0, w))
            if a_wash > 6:
                inset = 1.0
                wash = max(2, int(round((GRID - inset * 2) * k)))
                sheet = pygame.Surface((wash, wash), pygame.SRCALPHA)
                pygame.draw.rect(sheet, base + (a_wash,), pygame.Rect(0, 0, wash, wash))
                surf.blit_raw(sheet, (cx * GRID + inset, cy * GRID + inset))
            # 光斑本体：纯色，随 s 缩放；外面一层稍暗、里面一层接近纯色，整体是实打实的艳色
            for frac, a, mix in ((1.00, 242, 0.00), (0.72, 255, 0.05)):
                s2 = s * frac
                if s2 <= 0.04:
                    continue
                size = max(2, int(round(GRID * s2 * k)))
                rgb = tuple(int(c + (255 - c) * mix) for c in base)
                glow = pygame.Surface((size, size), pygame.SRCALPHA)
                pygame.draw.rect(glow, rgb + (a,),
                                 pygame.Rect(0, 0, size, size),
                                 border_radius=max(1, size // 5))
                # 光斑张开后可能比锚点偏出的余量大，夹在格子内，别糊到隔壁格
                span = GRID * s2
                gx = min(max(ax - span * 0.5, cx * GRID), cx * GRID + GRID - span)
                gy = min(max(ay - span * 0.5, cy * GRID), cy * GRID + GRID - span)
                surf.blit_raw(glow, (gx, gy))
            # 白热芯：固定小半径的亮点（不跟着 s 一起铺满整格，否则大片发白反而显得不艳）
            hs = min(0.42 * s, 4.5 / GRID)
            if hs > 0.12:
                size = max(2, int(round(GRID * hs * k)))
                rgb = tuple(int(c + (255 - c) * 0.85) for c in base)
                hot = pygame.Surface((size, size), pygame.SRCALPHA)
                pygame.draw.rect(hot, rgb + (255,), pygame.Rect(0, 0, size, size),
                                 border_radius=max(1, size // 3))
                surf.blit_raw(hot, (ax - GRID * hs * 0.5, ay - GRID * hs * 0.5))

    def draw(self, surf, frame):
        self._draw_sparks(surf)
        img = self.sprite
        px, py = self.render_pos()
        if self.spin > 0:
            frac = 1.0 - self.spin / SPIN_TIME
            frac = max(0.02, frac)
            size = max(1, int(15 * frac))
            # 先在屏幕像素上重采样到目标大小，再转——直接转高清原图会糊一圈
            k = surf.k if hasattr(surf, "k") else 1.0
            small = pygame.transform.smoothscale(
                img.surf, (max(1, int(round(size * k))), max(1, int(round(size * k)))))
            scaled = pygame.transform.rotate(small, 720 * (1 - frac))
            surf.blit_raw(scaled, (px + 7.5 - scaled.get_width() / k / 2,
                                   py + 7.5 - scaled.get_height() / k / 2))
            return
        if self.bot.dead and self.flash > 0:
            alpha = int(255 * self.flash / FLASH_TIME)
            color = (0x60, 0xFF, 0x60) if self.bot.accepted else (0xFF, 0x60, 0x60)
            img = draw.tint(img, color, alpha)
            surf.blit(img, (px + 0.5, py + 0.5))
            return
        surf.blit(img, (px + 0.5, py + 0.5))


class RunState(State):
    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.board = app.board.clone()
        self.source_opened = True
        tests = []
        if app.malevo and app.malevo.get("enigma"):
            tests.append(app.malevo["enigma"])
        tests.extend(self.level.tests)
        self.tests = tests
        self.test_no = 0
        # 左下角：返回 (5..25) + 速度条 (28..73) + 暂停键 (73..93)。
        # 13x13 盘面的纸边从 x=95 起，所以这一串到 93 为止，跟棋盘留 2px 不碰着；
        # 暂停键紧贴速度条右端，中间不留空。
        self.slider = SliderBar(28, 215)     # 原版默认 sliderPos=4 → timeScale 1.0
        self.back = draw.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Back to the machine! (ESC!)")
        self.pause_rect = pygame.Rect(73, 215, 20, 20)
        self._speed = 4                      # 暂停前记下的档位，继续时还原
        self.tooltip = draw.Tooltip()
        self._pressed = False
        self.runner = None
        self.times = []
        self.result = None
        self.stopped = False
        self.spawn()

    def spawn(self):
        from .engine import Bot
        self.runner = Runner(self.board, self.tests[self.test_no])
        self.runner.sprite = assets.robot_icon(self.level.robot)
        self.runner.bot.accepted = False
        self.times.append(0)

    def enter(self):
        audio.loop("run.wav", 0.35)      # 原版的机器运转声

    def _toggle_pause(self):
        """暂停/继续：不动界面，只把 timescale 归零/还原。"""
        if self.slider.scale > 0:
            self._speed = self.slider.scale
            self.slider.halt()
        else:
            self.slider.set_scale(self._speed)

    def handle(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.app.set_state(BuildState(self.app, self.index))
            elif e.key == pygame.K_SPACE:
                self._toggle_pause()
            elif e.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                # 原版没有这三档，是这里加的便利键；正路是拖滑块或 A/D
                self.slider.set_scale({pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 4}[e.key])
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if tape_panel_bar_press(5, 10, 88, 205, self.level.binary, self.app.mouse):
                return
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(BuildState(self.app, self.index))
            elif self.pause_rect.collidepoint(self.app.mouse):
                self._toggle_pause()
            else:
                self.slider.press(self.app.mouse)
        elif e.type == pygame.MOUSEMOTION:
            if tape_panel_bar_move(5, 10, 88, 205, self.app.mouse):
                return
            self.slider.drag_to(self.app.mouse)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            if tape_panel_bar_release(5, 10, 88, 205):
                return
            self.slider.release()
        elif e.type == pygame.MOUSEWHEEL:
            n = len(self.runner.bot.tape.data) if self.runner is not None else 0
            tape_panel_wheel(5, 10, 88, 205, self.level.binary, self.app.mouse, e.y, n)

    def update(self, dt):
        kb = pygame.key.get_pressed()
        self.slider.update(dt, left=keys.held("a") or kb[pygame.K_LEFT],
                           right=keys.held("d") or kb[pygame.K_RIGHT])
        # 原版 Tooltip：滑块与暂停按钮都要能悬浮出说明
        if self.slider.rect.collidepoint(self.app.mouse):
            self.tooltip.set(_Desc(self.slider.describe(False), self.slider.describe(True)))
        elif self.pause_rect.collidepoint(self.app.mouse):
            self.tooltip.set(_Desc("Pause!" if self.slider.scale > 0 else "Resume!",
                                   "Pause the machine, or set it going again! (Space!)"))
        elif self.back.rect.collidepoint(self.app.mouse):
            self.tooltip.set(_Desc("Back!", "Back to the machine! (ESC!)"))
        else:
            self.tooltip.set(None)
        self.tooltip.update(dt)

        if self.runner is None or self.stopped:
            return
        # 原版 FlxG.timeScale：0 = 暂停，0.25..50 倍速。dt 乘上去，机器与闪烁一起变速
        self.runner.step(dt * self.slider.scale)
        if not self.runner.bot.dead and self.runner.age > self.runner.time_limit:
            self.app.set_state(FailureState(self.app, self.index, self.tests[self.test_no],
                                            None, str(self.runner.bot.tape), timeout=True))
            return
        if self.runner.done:
            bot = self.runner.bot
            out = str(bot.tape)
            ok = self.level.verdict(self.tests[self.test_no], bot.accepted, out)
            if not ok:
                self.result = ("fail", self.tests[self.test_no], bot.accepted, out)
                self.app.set_state(FailureState(self.app, self.index, self.tests[self.test_no],
                                                bot.accepted, out))
                return
            self.test_no += 1
            if self.test_no >= len(self.tests):
                res = self.app.malevo or {}
                self.app.save.mark_beaten(self.index, res.get("time"), self.board.parts_used(),
                                          self.board.dump())
                # 原版 RunState：打通最后一关（Engineers!）先放着那封信，看完才回主菜单
                if self.index == FINAL_LEVEL and not scene_seen(self.app, SCENE_LETTER):
                    self.app.set_state(EndState(self.app))
                    return
                self.app.set_state(SuccessState(self.app, self.index))
                return
            self.board.source.opened = True
            self.spawn()

    def draw(self, surf):
        surf.fill(draw.BG)
        runner = self.runner
        draw_tape_panel(surf, 5, 10, runner.bot.tape.data if runner else [],
                        binary=self.level.binary, w=88)
        draw_board_paper(surf, self.board)
        draw_tiles(surf, self.board, self.app.frame)
        if runner:
            runner.draw(surf, self.app.frame)
        # 原版 RunState 底部：只有速度滑块和暂停按钮，没有别的字
        self.slider.draw(surf)
        surf.blit(assets.ui("pause.png" if self.slider.scale > 0 else "play.png"), (73, 215))
        self.back.draw(surf, self.app.mouse)
        self.tooltip.draw(surf, self.app.mouse)


# ------------------------------------------------------------ 自编输入（沙盒）

class InputState(State):
    """原版 States/InputState.as：自己往纸带上塞符号，拿机器试。

    进界面时滑块在最左（暂停），右侧四个色按钮（热键 1–4）往纸带尾部 push，
    灰色的那个把最后一个符号删掉；速度照样能拖。机器人跑到终点或撞死就自动停。

    左下第三个按钮是 Reset（不是 Run 界面那个暂停键）：把机器人送回入口重新跑，
    纸带上**没吃完的**符号原样留着，速度也不动。
    """

    SYMBOLS = [(BLUE, "blue_up.png"), (RED, "red_up.png"),
               (YELLOW, "yellow_up.png"), (GREEN, "green_up.png")]   # 第二个字段已不用

    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.board = app.board.clone()
        self.runner = Runner(self.board, "")
        self.runner.sprite = assets.robot_icon(self.level.robot)
        # 和 Run 界面同样的左下一串：返回 + 速度条 + 紧贴的按钮（这里是 Reset）
        self.slider = SliderBar(28, 215, 0)     # 原版 InputState 一开始停在最左
        self.back = draw.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Back to the machine! (ESC!)")
        self.reset_rect = pygame.Rect(73, 215, 20, 20)
        self.tooltip = draw.Tooltip()
        self._pressed = False
        self.buttons = []
        y = 32
        for i, (color, _png) in enumerate(self.SYMBOLS):
            self.buttons.append((pygame.Rect(304, y + i * 30, 16, 16), color,
                                 draw.symbol_disc(color, 16), i + 1))
        y_grey = 32 + len(self.SYMBOLS) * 30
        self.buttons.append((pygame.Rect(304, y_grey, 16, 16), None,
                             draw.symbol_disc(0, 16), 5))

    def _reset(self):
        """Reset：机器人回入口重跑，纸带上没吃完的符号留着，速度档位不动。"""
        self._restart()

    def _restart(self):
        """机器跑完了还接着按键：带着现在的纸带重新放一个机器人，接着跑。"""
        tape = list(self.runner.bot.tape.data)
        self.runner = Runner(self.board, "")
        self.runner.bot.tape.data = tape
        self.runner.sprite = assets.robot_icon(self.level.robot)

    def handle(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.app.set_state(BuildState(self.app, self.index))
                return
            if e.key == pygame.K_SPACE:
                self._reset()
                return
            if pygame.K_1 <= e.key <= pygame.K_5:
                self._feed(e.key - pygame.K_0)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if tape_panel_bar_press(5, 10, 88, 205, self.level.binary, self.app.mouse):
                return
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(BuildState(self.app, self.index))
                return
            if self.reset_rect.collidepoint(self.app.mouse):
                self._reset()
                return
            for rect, color, _png, hot in self.buttons:
                if rect.collidepoint(self.app.mouse):
                    self._feed(hot)
                    return
            self.slider.press(self.app.mouse)
        elif e.type == pygame.MOUSEMOTION:
            if tape_panel_bar_move(5, 10, 88, 205, self.app.mouse):
                return
            self.slider.drag_to(self.app.mouse)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            if tape_panel_bar_release(5, 10, 88, 205):
                return
            self.slider.release()
        elif e.type == pygame.MOUSEWHEEL:
            tape_panel_wheel(5, 10, 88, 205, self.level.binary, self.app.mouse, e.y,
                             len(self.runner.bot.tape.data))

    def _feed(self, hot):
        """点色按钮：原版 FastColorButton.onClick → queue.push(type, true) / queue.pull。"""
        if self.runner.done:
            self._restart()                  # 跑完了还能接着喂：机器人重新上线
        if hot >= 1 and hot <= len(self.SYMBOLS):
            self.runner.bot.tape.push(self.SYMBOLS[hot - 1][0])
        elif self.runner.bot.tape.data:
            self.runner.bot.tape.data.pop()      # 灰色：把尾巴上那个符号去掉

    def update(self, dt):
        kb = pygame.key.get_pressed()
        self.slider.update(dt, left=keys.held("a") or kb[pygame.K_LEFT],
                           right=keys.held("d") or kb[pygame.K_RIGHT])
        if not self.runner.done:
            self.runner.step(dt * self.slider.scale)

        target = None
        if self.slider.rect.collidepoint(self.app.mouse):
            target = _Desc(self.slider.describe(False), self.slider.describe(True))
        elif self.reset_rect.collidepoint(self.app.mouse):
            target = _Desc("Reset!", "Send the robot back to the entrance, "
                                     "keeping what's left of the string! (Space!)")
        elif self.back.rect.collidepoint(self.app.mouse):
            target = _Desc("Back!", "Back to the machine! (ESC!)")
        else:
            for rect, color, _png, hot in self.buttons:
                if rect.collidepoint(self.app.mouse):
                    if color is None:
                        target = _Desc("Delete!", "Remove the last symbol from the string!")
                    else:
                        names = {BLUE: "Blue", RED: "Red", YELLOW: "Yellow", GREEN: "Green"}
                        target = _Desc(names[color] + "!",
                                       "Add a %s symbol to the string!" % names[color])
                    break
        self.tooltip.set(target)
        self.tooltip.update(dt)

    def draw(self, surf):
        surf.fill(draw.BG)
        draw_tape_panel(surf, 5, 10, self.runner.bot.tape.data,
                        binary=self.level.binary, w=88)
        draw_board_paper(surf, self.board)
        draw_tiles(surf, self.board, self.app.frame)
        self.runner.draw(surf, self.app.frame)
        self.slider.draw(surf)
        surf.blit(assets.ui("rreset_button.png"), (73, 215))
        self.back.draw(surf, self.app.mouse)
        for rect, _color, disc, hot in self.buttons:
            surf.blit(disc, rect.topleft)
            cap = assets.ui("hotkey.png")
            cx = rect.x + (rect.w - cap.get_width()) / 2
            cy = rect.bottom
            surf.blit(cap, (cx, cy))
            n = str(hot)
            draw.text(surf, n, cx + (cap.get_width() - draw.text_w(n, 7)) / 2,
                      cy + (cap.get_height() - draw.line_h(7)) / 2, 7, (0x30, 0x30, 0x30))
        self.tooltip.draw(surf, self.app.mouse)


# ---------------------------------------------------------------- MALEVOLENCE

class MalevolenceState(State):
    """原版：跑机器前先用「恶意引擎」把长度 <= mal_len 的所有串全试一遍找反例。"""

    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.board = app.board.clone()
        self.gen = None
        self.timer = 0.0
        self.result = None
        self.trials_hint = 0
        self.back = draw.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Give up on this test! (ESC!)")

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(BuildState(self.app, self.index))
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.set_state(BuildState(self.app, self.index))

    def update(self, dt):
        self.timer += dt
        if self.gen is None:
            if self.timer < 0.5:          # 先让 "BROODS" 显示出来
                return
            self.gen = malevo_scan(self.level, self.board)
            return
        try:
            for _ in range(6):
                next(self.gen)
        except StopIteration as stop:
            self.result = stop.value
            self.app.malevo = self.result
            self.app.set_state(RunState(self.app, self.index))

    def draw(self, surf):
        surf.fill(draw.BG)
        if self.result is None:
            draw.centered(surf, "THE MALEVOLENCE ENGINE BROODS.", 160, 100, 14, (0x40, 0, 0))
        else:
            draw.centered(surf, "THE MALEVOLENCE ENGINE HAS FOUND NO FLAW!", 160, 100, 8,
                          (0x40, 0, 0))
        self.back.draw(surf, self.app.mouse)


# ---------------------------------------------------------------- 成功 / 失败

class SuccessState(State):
    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.res = app.malevo or {}
        self.remember = random.choice(["SEES ALL", "GUARDS YOU FROM ERROR", "IS ALWAYS WATCHING",
                                       "ABHORS FALSEHOOD", "HATES CHEATS & LIARS",
                                       "NEVER SLEEPS", "EXISTS TO SERVE"])
        self.tooltip = draw.Tooltip()

    def handle(self, e):
        if e.type == pygame.KEYDOWN or (e.type == pygame.MOUSEBUTTONDOWN):
            pos = self.app.mouse
            if e.type == pygame.MOUSEBUTTONDOWN and pygame.Rect(5, 215, 20, 20).collidepoint(pos):
                self.app.set_state(entry_state(self.app))
            elif e.type == pygame.MOUSEBUTTONDOWN and pygame.Rect(107, 214, 20, 20).collidepoint(pos):
                self.app.malevo = None
                if is_custom(self.index):            # 自定义关没有 MALEVOLENCE 扫描
                    self.app.set_state(RunState(self.app, self.index))
                else:
                    self.app.set_state(MalevolenceState(self.app, self.index))
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                self.app.set_state(entry_state(self.app))

    def draw(self, surf):
        surf.blit(assets.bg("success.png"), (0, 0))
        draw.centered(surf, "Success!", 160, 4, 16, draw.DARK_GREEN)
        res = self.res
        total = res.get("time") or 0
        trials = res.get("trials") or 1
        slow_raw = res.get("slowest_str") or ""
        # 原版：空串会被标成 (THE EMPTY STRING)
        slow = "'%s'" % slow_raw if slow_raw else "(THE EMPTY STRING)"
        if not is_custom(self.index):
            if res.get("timed_out"):
                body = ("YOUR MACHINE RAN FOR SO LONG THAT THE MALEVOLENCE ENGINE RAN OUT OF "
                        "PATIENCE, GIVING UP ENTIRELY ON THE STRING '%s'. YOU CAN DO BETTER THAN "
                        "THIS. YOUR VERY MOST DISAPPOINTING TEST WAS %s, AT %d TIME UNITS."
                        % (res.get("enigma") or "", slow, res.get("slowest") or 0))
            else:
                avg = "%.2f" % (total / trials)
                body = ("YOUR MACHINE TOOK %d TIME UNITS TO COMPLETE THE MALEVOLENCE ENGINE "
                        "TRIALS, OVER %d TESTS. YOU AVERAGED %s TIME UNITS PER TEST, THE SLOWEST "
                        "BEING %s, AT %d TIME UNITS."
                        % (total, trials, avg, slow, res.get("slowest") or 0))
            draw.text_block(surf, body, 8, 50, 140, 9, (0x10, 0x10, 0x10))
            draw.text_block(surf, "REMEMBER: IT " + self.remember + ".",
                            8, 176, 140, 9, (0x60, 0, 0))
        else:
            # 原版自定义关的成功页：左栏逐条列每个测试的用时，下面总计。
            # 这里没有逐测试计时，就把测试条数和盘面尺寸写清楚。
            lines = ["CUSTOM LEVEL: %s" % label(self.level.index),
                     "TESTS PASSED: %d" % len(self.level.tests),
                     "GRID: %d x %d" % (self.level.dim, self.level.dim),
                     "BINARY: %s" % ("YES" if self.level.binary else "NO")]
            y = 50
            for ln in lines:
                draw.text(surf, ln, 8, y, 9, (0x10, 0x10, 0x10))
                y += 18

        parts = {}
        for tile in self.app.board.cells.values():
            if isinstance(tile, (Source, Destination)):
                continue
            parts[tile.name] = parts.get(tile.name, 0) + 1
        py = 50
        for name, n in sorted(parts.items()):
            draw.text(surf, "%s: %d" % (name, n), 175, py, 9, (0x10, 0x10, 0x10))
            py += 20
        total_parts = sum(parts.values())
        draw.text(surf, "Total Parts: %d" % total_parts, 230, 210, 9, (0x10, 0x10, 0x10))
        if not is_custom(self.index):
            best = self.app.save.parts.get(self.level.name)
            draw.text(surf, "Fewest Parts: %s" % (best if best else total_parts),
                      230, 222, 9, (0x10, 0x10, 0x10))
        # 原版：图标即按钮，说明只在悬浮气泡里
        surf.blit(assets.ui("run.png"), (107, 214))
        surf.blit(assets.ui("back.png"), (5, 215))
        target = None
        if pygame.Rect(107, 214, 20, 20).collidepoint(self.app.mouse):
            target = _Desc("Re-run!", "Run the machine again! Marvel at your prowess!")
        elif pygame.Rect(5, 215, 20, 20).collidepoint(self.app.mouse):
            target = _Desc("Back!", "Choose another level!")
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)


class FailureState(State):
    def __init__(self, app, index, test, accepted, out, timeout=False):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        self.test = test
        self.accepted = accepted
        self.out = out
        self.timeout = timeout
        # 原版 FailureState 的 validOutput：'*'（该接受）/ 'x'（该拒绝）/ 目标串（输出关）。
        # 官方关整关只有一种；自定义关可以一条一条混着来，所以按测试串取。
        judge = self.level.judge
        if hasattr(judge, "mode_for"):
            self.mode = judge.mode_for(test) or "reject"
        else:
            self.mode = "output" if self.level.is_output else (
                "accept" if self.level.verdict(test, True, "") else "reject")
        self.is_output_test = self.mode == "output"
        self.expect_accept = self.mode == "accept"
        if self.is_output_test:
            self.expected = (judge.expected_for(test) if hasattr(judge, "expected_for")
                             else self.level.expected(test))
        else:
            self.expected = ""
        self.tooltip = draw.Tooltip()

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            if pygame.Rect(5, 215, 20, 20).collidepoint(pos):
                self.app.set_state(BuildState(self.app, self.index))
            elif self.app.save.is_beaten(1) and pygame.Rect(29, 215, 20, 20).collidepoint(pos):
                self.app.malevo = None
                self.app.set_state(MalevolenceState(self.app, self.index))
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.app.set_state(BuildState(self.app, self.index))
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.app.set_state(BuildState(self.app, self.index))   # Enter = Retry

    def right_label(self):
        """右栏那句「本该怎样」。原版 FailureState 里由 validOutput 决定：

        - 'x'（该接受）→ 左 ACCEPTED / 右 REJECT!（说明你接受错了）
        - '*'（该拒绝）→ 左 REJECTED / 右 ACCEPT!
        - 输出关 → 只画两条纸带，没有这句

        等价写法就是「这关对这个串的真实期望」。早先这里写成了动作的反面，
        于是「该拒绝」的串在页面上显示成 ACCEPT!，看起来像游戏要求接受、
        自己明明接受了却判失败。
        """
        if self.timeout:
            return "REJECT!"
        if self.is_output_test:
            return ""
        return "ACCEPT!" if self.expect_accept else "REJECT!"

    @staticmethod
    def label(surf, s, cx, y, size, color, max_w):
        """按栏宽缩字号、按中线居中；三栏共用，保证同一字号同一基线。"""
        size = draw.fit_size(s, size, max_w=max_w, min_size=5)
        draw.text(surf, s, cx - draw.text_w(s, size) / 2.0, y, size, color)

    def draw(self, surf):
        surf.blit(assets.bg("failure.png"), (0, 0))
        mini_tape(surf, 17, 13, self.test)
        light = (0xF0, 0xEC, 0xEC)
        pink = (0xFF, 0xCE, 0xCE)      # 原版 "ACCEPTED" 用的就是这个偏粉的颜色
        mint = (0xCE, 0xFF, 0xCE)      # 原版 "REJECT!" 用的淡绿
        cap = (0xE4, 0xE4, 0xE4)
        # 三栏共用一套中线/宽度/基线，别各画各的
        col_l, col_m, col_r = 54, 159, 264
        col_w = (95, 107, 97)
        head_y, head_size = 92, 15
        cap_y, cap_size = 193, 11
        # 中栏：机器人交出的结果   右栏：本该如此
        if self.timeout:
            self.label(surf, "TIMEOUT", col_m, head_y, head_size, pink, col_w[1])
            self.label(surf, self.right_label(), col_r, head_y, head_size, mint, col_w[2])
            why = "Looped forever on '%s'." % self.test
            for i, ln in enumerate(draw.wrap(why, col_w[1], 8)):
                self.label(surf, ln, col_m, 118 + i * 9, 8, light, col_w[1])
        elif self.is_output_test:
            # 原版 FailureState：输出关左栏是「你交出来的纸带」，右栏是「本该交出的」；
            # 被拒时左栏改写成 REJECTED 文字，没有额外标签
            if self.accepted:
                mini_tape(surf, 122, 13, self.out)
            else:
                self.label(surf, "REJECTED", col_m, head_y, head_size, pink, col_w[1])
            mini_tape(surf, 227, 13, self.expected)
        else:
            # 接受/拒绝关：左栏是「你做了什么」，右栏是「本该怎么做」
            self.label(surf, "ACCEPTED" if self.accepted else "REJECTED",
                       col_m, head_y, head_size, pink, col_w[1])
            self.label(surf, self.right_label(), col_r, head_y, head_size, mint, col_w[2])
        # 三栏标题：同一字号、同一基线（位图里已经不烘字了）
        self.label(surf, "INPUT ROBOT", col_l, cap_y, cap_size, cap, col_w[0])
        self.label(surf, "OUTPUT ROBOT", col_m, cap_y, cap_size, cap, col_w[1])
        self.label(surf, "VALID OUTPUT", col_r, cap_y, cap_size, cap, col_w[2])
        # 原版这儿是 Retry(107,219) + Re-run(191,219)。Retry 干的事和「返回上层」一样，
        # 所以只留左下角的返回键（回棋盘），Re-run 并排放在它右边、同样是左下角。
        surf.blit(assets.ui("back.png"), (5, 215))
        target = None
        if pygame.Rect(5, 215, 20, 20).collidepoint(self.app.mouse):
            target = _Desc("Back!", "Back to the machine! (ESC!)")
        if self.app.save.is_beaten(1):
            surf.blit(assets.ui("run.png"), (29, 215))
            if pygame.Rect(29, 215, 20, 20).collidepoint(self.app.mouse):
                target = _Desc("Re-run!", "Run the machine again! See what went wrong!")
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)


# ---------------------------------------------------------------- 存档 / 分享码

# 解析在 `share.py`（存档层也要用，不能反向依赖 states）

# 存档码输入框只收这些字符（机器码的 ident/坐标/朝向、分享串的 ?&=、自定义关的 ;|*_）
SHARE_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    "?&=;:,.|*_-+/")


def parse_share_string(text):
    """原版 SaveLoadState.load：从 '?lvl=3&code=c11:6f3;' 里解出关卡与机器码。

    关卡号是 1 起（原版 `lvl=(FlxG.level+1)`），返回的 level 是 0 起；没写 lvl 就是 None。
    没有 'code=' 时整串都当机器码，方便直接粘 'c11:6f3;'。
    """
    return share.parse(text)


class SaveLoadState(State):
    """原版 States/SaveLoadState.as：一个大输入框 + 剪贴板。

    原版的输入框里是 `?lvl=N&code=...`（浏览器地址栏用的分享串）。这里照样：
    - 框是真正能编辑的（`widgets.EditBox`）：点击定位光标、拖选、Ctrl+A/C/X/V、
      Backspace/Delete、Home/End、超出时右侧滚动条；只收合法字符；
    - Enter 或底部 Load 按钮把串解析出来载入；
    - 串里带 lvl=N 就切到那一关（只允许已解锁的关，和原版一致）。

    每关现在存一串历史（最新在前，只有最新那条可能还没通关），载入的机器就是这一关
    「当前那一版」，不再有覆盖与否的开关——会不会顶掉老串由「布局是否相同」决定。

    `index` 为 None 时（从主菜单进来）没有当前关卡，框是空的，专门用来粘别人的串。
    """

    def __init__(self, app, index=None):
        super().__init__(app)
        self.index = index
        self.copied_hint = 0.0
        self.tooltip = draw.Tooltip()
        # 输入框高度按用户要求翻倍（原版 60 → 120），字号缩小到 7 以便一行塞更多字；
        # 内容超出时框里出滚动条，框本身可以像记事本一样编辑。
        self.field = pygame.Rect(5, 5, 310, 120)
        self.box = widgets.EditBox(
            self.field, size=7, max_len=4000,
            allow=lambda ch: ch in SHARE_CHARS,
            placeholder="Paste a level code here, like ?lvl=3&code=c12:6f3;")
        self.back = pygame.Rect(5, 215, 20, 20)
        # 载入按钮挪到返回按钮右边，和它同高同 y（原来孤零零待在框里）
        self.load_btn = pygame.Rect(28, 215, 20, 20)
        self.hint_y = 130
        if index is not None:
            self.box.set_text(self.share_string(index))

    # 老代码/测试都直接读写 state.text，这里让它就是框里的文字
    @property
    def text(self):
        return self.box.text

    @text.setter
    def text(self, value):
        self.box.set_text(value)

    def share_string(self, index):
        ctm = None
        slot = custom.slot_of(index)
        if slot is not None:                 # 原版：自定义关把整关串一起带上
            ctm = self.app.save.custom_codes()[slot] or None
        return share.make(index, self.app.board.dump(), ctm)

    def enter(self):
        if self.index is not None:
            self.box.set_text(self.share_string(self.index))
        self.box.focused = True       # 进来就能直接敲，不用先点一下

    # ---- 载入 ----
    def load_from(self):
        app = self.app
        lvl, code = parse_share_string(self.text)
        start = self.index if self.index is not None else 0
        if lvl is not None:
            if not (0 <= lvl < CUSTOM_OFFSET + CUSTOM_MAX):
                self.text = "Malformed string!"
                return
            if lvl < len(LEVELS) and app.save.unlocked[lvl] == LOCKED:
                app.say("Level %d is not unlocked yet." % (lvl + 1), 2.5)
                return
            if lvl >= CUSTOM_OFFSET:
                # 自定义关：字符串里必须带整关定义，先装进槽里
                slot = lvl - CUSTOM_OFFSET
                spec = custom.parse(self.text)
                if spec is None:
                    self.text = "Malformed string!"
                    return
                app.save.set_custom(slot, custom.serialize(*spec))
                custom.refresh(app.save)
                app.level_entry = "select"
                app.editor_slot = slot
            start = lvl
        board = Board(get_level(start).dim)
        n = board.load(code)
        if not n:
            self.text = "Malformed string!"
            return
        app.board = board
        # 原版 load 末尾会 saveLevel()：机器落到目标关。现在它只是这一关「当前那一版」，
        # 跟老串比对、去重、把重复的老串提前，等退出这一关时再做（见 Save.settle）。
        # 存的串一律是 board.dump()（标准次序），粘进来的次序再乱也会被归正。
        app.save.save_solution(start, board.dump())
        app.say("Loaded %d parts into %s." % (n, get_level(start).name), 2.5)
        app.set_state(BuildState(app, start))

    def go_back(self):
        if self.index is None:
            self.app.set_state(MenuState(self.app))
        elif is_custom(self.index):
            self.app.set_state(LevelSelectState(self.app))
        else:
            self.app.set_state(BuildState(self.app, self.index))

    def copy_out(self):
        """把选区（没选区就是整串）复制到剪贴板。"""
        got = self.box.selected_text() or self.box.text
        if got and self.app.clipboard_set(got):
            self.copied_hint = 2.0
            return True
        self.app.say("No clipboard available.", 2.0)
        return False

    def paste_in(self):
        """在光标处粘贴（替换选区）。老入口保留着，playtest 还在用。"""
        got = self.app.clipboard_get()
        if not got:
            self.app.say("The clipboard is empty.", 2.0)
            return False
        self.box.insert(got, "paste")
        self.copied_hint = 0.0
        return True

    # ---- 事件 ----
    def handle(self, e):
        # Esc / Enter 是界面级的，先于输入框处理（否则会被框全吃掉）
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.go_back()
                return
            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.load_from()
                return
        if self.box.handle(e, self.app):
            return

        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            if self.back.collidepoint(pos):
                self.go_back()
            elif self.load_btn.collidepoint(pos):
                self.load_from()

    def update(self, dt):
        if self.copied_hint > 0:
            self.copied_hint = max(0.0, self.copied_hint - dt)
        mouse = self.app.mouse
        target = None
        if self.field.collidepoint(mouse):
            target = _Desc("Edit the code!",
                           "Click to put the cursor, drag or Shift+arrows to select. "
                           "Ctrl+A/C/X/V work like any text box, Ctrl+Z/Y undo/redo, "
                           "and Win+V picks an older one straight into the box. Enter loads it.")
        elif self.back.collidepoint(mouse):
            target = _Desc("Back!", "Back to the board!")
        elif self.load_btn.collidepoint(mouse):
            target = _Desc("Load!", "Load the code in the box! (Or just press Enter!)")
        self.tooltip.set(target)
        self.tooltip.update(dt)

    # ---- 绘制 ----
    def draw(self, surf):
        surf.fill(draw.BG)
        self.box.draw(surf)
        draw.text_block(surf,
                        "Copy this string and send it to others to share your machine! "
                        "Edit or paste a code into the box, then press Enter to load.",
                        5, self.hint_y, 310, 8, (0x20, 0x20, 0x20))
        # 每关存一条历史：最新在前，只有最新那条可能还没通关，所以这里不再需要
        # OVERWRITE 开关——布局跟老串一样就只是把它提到最新，不一样才多留一条。
        draw.text_block(surf,
                        "This machine becomes this level's newest version. Old versions "
                        "are kept: a layout equal to an earlier successful one is just "
                        "moved back to the top, never stored twice.",
                        5, 150, 310, 8, (0x20, 0x20, 0x20))
        surf.blit(assets.ui("run.png"), self.load_btn.topleft)
        surf.blit(assets.ui("back.png"), self.back.topleft)
        if self.copied_hint > 0:
            draw.centered(surf, "Copied to clipboard!", 160, 190, 10, draw.DARK_GREEN)
        self.tooltip.draw(surf, self.app.mouse)


# ---------------------------------------------------------------- 杂项界面

# 原版 IntroState 的六段过场（save.data.scenes 的六个槽）：
# 0 序章 / 1 分支 / 2 输出 / 3 颜色 / 4 二进制 / 5 结尾那封信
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
    return draw.Button((x, y, 20, 20), assets.ui("back.png"), "Main Menu!",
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
                self.tabs.append((i, draw.Button((i * 50 + 10, 2, img.get_width(),
                                                  img.get_height()), img)))
        self.back = _back_button(5, 215)
        self.tooltip = draw.Tooltip()

    def handle(self, e):
        pos = self.app.mouse
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(pos):
                self.app.set_state(MenuState(self.app))
                return
            for deck, btn in self.tabs:
                if btn.rect.collidepoint(pos):
                    if deck == SCENE_LETTER:          # 第 6 个书签是结尾那封信
                        self.app.set_state(EndState(self.app, from_tabs=True))
                    else:
                        self.app.set_state(IntroState(self.app, deck))
                    return
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.set_state(MenuState(self.app))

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
        self.back = draw.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Leave the slides! (ESC!)")

    def plate(self):
        name = self.slides[min(self.page, len(self.slides) - 1)]
        if name not in self._plates:
            self._plates[name] = projected_slide(name)
        return self._plates[name]

    def next(self):
        self.page += 1
        if self.page >= len(self.slides):
            self.exit()

    def exit(self):
        self.app.save.mark_scene(self.deck)
        if self.index is not None:
            self.app.open_level(self.index)
        else:
            self.app.set_state(TabState(self.app))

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
                self.page = max(0, self.page - 1)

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
        draw.centered(surf, DECK_TIP, 160, 226, 8, (0xFF, 0xFF, 0xFF))


class EndState(State):
    """原版结尾（打通 Engineers! 后那封信）：一张信纸，两页手写正文。"""

    def __init__(self, app, from_tabs=False):
        super().__init__(app)
        self.page = 0
        self.from_tabs = from_tabs
        self.back = draw.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Done reading! (ESC!)")

    def exit(self):
        self.app.save.mark_scene(SCENE_LETTER)
        # 原版：看完回哪儿取决于你是从书架翻出来的、还是刚打通最后一关
        self.app.set_state(TabState(self.app) if self.from_tabs else MenuState(self.app))

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(self.app.mouse):
                self.exit()
                return
            self.page += 1
            if self.page > 1:
                self.exit()
        elif e.type == pygame.KEYDOWN:
            ch = keys.letter(e)
            if e.key == pygame.K_ESCAPE:
                self.exit()
            elif e.key == pygame.K_RIGHT or ch == "d":
                self.page += 1
                if self.page > 1:
                    self.exit()
            elif e.key == pygame.K_LEFT or ch == "a":
                self.page = max(0, self.page - 1)

    def draw(self, surf):
        surf.blit(assets.image("Slides/letter_flat.png"), (0, 0))
        surf.blit(assets.image("Slides/lettertext%d.png" % self.page), (80, 20))
        self.back.draw(surf, self.app.mouse)
        draw.centered(surf, DECK_TIP, 160, 226, 8, (0xFF, 0xFF, 0xFF))


class HelpState(State):
    """原版 HelpState：就一整页——两块红底、三张小图加一张运行图，说明全是原话。

    坐标照抄 AS3：红块 (5,5,310,125) 与 (5,130,90,80)；三个说明栏 x=10/110/220、
    图 y=65；下半三栏 x=100/164/236、y=145。原版标题字号 8、正文默认白色。
    """

    WHITE = (0xF0, 0xF0, 0xF0)

    def __init__(self, app, back=None):
        super().__init__(app)
        self.back_state = back
        self.back = draw.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Go back to building your machine!")
        self.tooltip = draw.Tooltip()

    def leave(self):
        self.app.set_state(self.back_state if self.back_state is not None
                           else BuildState(self.app, 0))

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(self.app.mouse):
                self.leave()
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.leave()

    def draw(self, surf):
        surf.fill((0, 0, 0))                      # 原版 FlxState 底色是黑
        red = (0xD8, 0x30, 0x30)
        draw.rect(surf, red, (5, 5, 310, 125))
        draw.rect(surf, red, (5, 130, 90, 80))

        draw.centered(surf, "The Only Things You Need To Know!", 160, 8, 9, (0, 0, 0))

        w = self.WHITE
        draw.text_block_fit(surf, "Click on a component in the sidebar to pick it up!",
                            10, 20, 90, 62, 8, 5, w)
        draw.text_block_fit(surf, "Use WASD to set which way it points...",
                            110, 20, 100, 62, 8, 5, w)
        draw.text_block_fit(surf, "And click (or click and drag!) anywhere on the grid to place it!",
                            220, 20, 90, 62, 8, 5, w)
        surf.blit(assets.image("help_1.png"), (10, 65))
        surf.blit(assets.image("help_2.png"), (110, 65))
        surf.blit(assets.image("help_3.png"), (220, 65))

        draw.text_block_fit(surf, "Then press the 'run' button to see what your machine does!",
                            10, 130, 88, 172, 8, 5, w)
        surf.blit(assets.image("help_4b.png"), (10, 175))

        # 原版这个标题是黑色画在黑底上（照抄等于看不见），这里改成白色
        draw.centered(surf, "Other Useful Things!", 202, 130, 9, w)
        draw.text_block_fit(surf, "While using the 'select' tool (hotkey '2'!), Shift-C copies, "
                                  "Shift-V pastes, and 'Delete' deletes!",
                            100, 145, 62, 212, 8, 5, w)
        draw.text_block_fit(surf, "1 through 9 select components, and WASD, arrow-keys, mousewheel, "
                                  "and the numpad all rotate!",
                            164, 145, 68, 212, 8, 5, w)
        draw.text_block_fit(surf, "Remember: build to match the description, not the tests! If you "
                                  "build it right, your machine will pass for ANY test!",
                            236, 145, 82, 212, 8, 5, w)

        self.back.draw(surf, self.app.mouse)
        self.tooltip.set(self.back if self.back.hit(self.app.mouse) else None)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)


class CreditsState(State):
    """原版 CreditsState：credits.png 标题图 + 原文四段致谢 + 网站与版权。"""

    def __init__(self, app):
        super().__init__(app)
        self.back = _back_button(5, 215)
        self.tooltip = draw.Tooltip()

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(MenuState(self.app))
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.set_state(MenuState(self.app))

    def draw(self, surf):
        surf.fill((0, 0, 0))
        surf.blit(assets.bg("credits.png"), (10, 25))
        draw.text(surf, "THANKS TO:", 120, 77)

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
            draw.text_block_fit(surf, text, 15, y, 290, limit, 8, 5)

        draw.text_block_fit(surf, "Visit the website: pleasingfungus.com!", 150, 208, 140, 218,
                            8, 5, align="right")
        draw.text(surf, "(C) Nicholas Feinberg, 2010", 32, 220)

        self.back.draw(surf, self.app.mouse)
        self.tooltip.set(self.back if self.back.hit(self.app.mouse) else None)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)


class LevelSelectState(State):
    """原版 LevelSelectState：自定义关卡的 32 个槽、关卡串输入框、Play/Edit/Delete/New。

    原版靠 Kongregate 浏览别人上传的关卡，那套服务早就没了；编辑/测试/分享串全部本地可用。
    """

    def __init__(self, app):
        super().__init__(app)
        self.slot = max(0, min(CUSTOM_MAX - 1, getattr(app, "editor_slot", 0)))
        custom.refresh(app.save)
        self.field = widgets.TextField((10, 17, 135, 138), "", size=8, max_len=138,
                                       multiline=True,
                                       allow=lambda ch: ch.isprintable())
        self.field.on_enter = self.load_from_field
        self.list = widgets.SelectField((175, 17, 135, 138), rows=8)
        self.list.on_select = self.select_slot
        self.play = draw.Button((200, 185, 20, 20), assets.ui("run.png"), "Play!",
                                "Play the selected level!")
        self.edit = draw.Button((240, 185, 20, 20), assets.ui("edit.png"), "Edit!",
                                "Edit an existing level! Fill it with delights & splendors!")
        self.new = draw.Button((240, 185, 20, 20), assets.ui("new.png"), "New Level!",
                               "Make a new level! Fill that empty slot in your life!")
        self.delete = draw.Button((280, 185, 20, 20), assets.ui("clear.png"), "Delete!",
                                  "Delete the selected level!")
        self.back = _back_button(5, 215)
        self.tooltip = draw.Tooltip()
        self.refresh()

    # ---- 数据 ----
    def level(self):
        return get_level(CUSTOM_OFFSET + self.slot)

    def refresh(self):
        names = []
        for slot in range(CUSTOM_MAX):
            lv = get_level(CUSTOM_OFFSET + slot)
            names.append(lv.name if lv else "-")
        self.list.load(names)
        self.list.selection = self.slot
        self.list.page = self.slot // self.list.rows
        self.field.set_text(self.code_for(self.slot))

    def code_for(self, slot):
        code = self.app.save.custom_codes()[slot]
        return "?ctm=" + code if code else ""

    def select_slot(self, index):
        self.slot = index
        self.app.editor_slot = index
        self.field.set_text(self.code_for(index))

    # ---- 动作 ----
    def load_from_field(self):
        code = self.field.text
        if "ctm=" not in code:                    # 原版就是这么判的
            self.field.set_text("Invalid custom level code!")
            return
        spec = custom.parse(code)
        if spec is None:
            self.select_slot(self.slot)           # 原版：把文本恢复成选中槽的内容
            return
        self.app.save.set_custom(self.slot, custom.serialize(*spec))
        custom.refresh(self.app.save)
        self.refresh()

    def start_level(self):
        lv = self.level()
        if lv is None:
            return
        self.app.board = None                  # 让 open_level 按尺寸重建
        self.app.malevo = None
        self.app.level_entry = "select"
        self.app.editor_slot = self.slot
        self.app.open_level(CUSTOM_OFFSET + self.slot)

    def handle(self, e):
        if self.field.handle(e, self.app):
            return
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            if self.field.hit(pos):
                self.field.focus()
                return
            picked = self.list.click(pos)
            if picked == "bar" or isinstance(picked, int):
                return
            if self.play.hit(pos):
                self.start_level()
            elif self.level() is not None and self.edit.hit(pos):
                self.app.set_state(LevelEditState(self.app, self.slot))
            elif self.level() is None and self.new.hit(pos):
                self.app.set_state(LevelEditState(self.app, self.slot))
            elif self.level() is not None and self.delete.hit(pos):
                self.app.save.set_custom(self.slot, "")
                custom.refresh(self.app.save)
                self.refresh()
            elif self.back.hit(pos):
                self.app.set_state(MenuState(self.app))
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.set_state(MenuState(self.app))
        elif e.type == pygame.MOUSEMOTION:
            self.list.move(self.app.mouse)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self.list.release()
        elif e.type == pygame.MOUSEWHEEL and self.list.rect.collidepoint(self.app.mouse):
            self.list.wheel(e.y)

    def draw(self, surf):
        surf.blit(assets.bg("levelselect.png"), (0, 0))
        self.field.draw(surf)
        self.list.draw(surf)
        has = self.level() is not None
        desc = ("Copy this string and send it to others to share your level!" if has
                else "Paste level-strings into the box to load them!")
        draw.text_block_fit(surf, desc, 10, 160, 135, 208, 8, 6, (0x10, 0x10, 0x10))
        if has:
            for b in (self.play, self.edit, self.delete):
                b.draw(surf, self.app.mouse)
        else:
            self.new.draw(surf, self.app.mouse)
        self.back.draw(surf, self.app.mouse)

        target = None
        for b in (self.play, self.edit, self.new, self.delete, self.back):
            if b is self.play and not has or b is self.edit and not has \
                    or b is self.delete and not has or b is self.new and has:
                continue
            if b.hit(self.app.mouse):
                target = b
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)


class LevelEditState(State):
    """原版 LevelEditState：名字、描述、盘面大小、二进制开关、最多 8 条测试、纸带输入。

    版面（2026-12 重排）：名字框 (5,10,200,22) 与下面两个框的外边界同宽；描述框
    (5,38,97,90) 与测试列表 (108,38,97,90) 同 y、同高、同宽，四个框共用同一套 1px
    细边框；两个开关 Normal/Binary、Filter/Output 落在同一条横线 y=176 上，各在自己
    框的正下方，Reject/Accept 开关（只有 Output+Filter 时才出现，那时纸带不画）也放在
    y=176，三个开关的说明文字自然同高；两组 ± 都只留出「比两位数字略宽」的空当，
    标签行 y=129、± 行 y=141；纸带 (240,10) 76x213；五个符号按钮 (207, 20+30i) 是
    Writer 转盘的样子；Input!/Output! 页签 (240,215)/(296,215) 左右对称；左下
    Cancel/Test/Save 在 (5,215)/(30,215)/(55,215)。
    """

    IN, OUT = False, True
    FILTER, OUTPUT = False, True

    def __init__(self, app, slot):
        super().__init__(app)
        self.slot = slot
        self.index = CUSTOM_OFFSET + slot
        self.app.editor_slot = slot
        self.loading = True
        lv = get_level(self.index)
        self.name_field = widgets.TextField(
            (5, 10, 200, 22), lv.name if lv else "Level Name!", size=16, max_len=20,
            align="center")
        self.desc_field = widgets.TextField(
            (5, 38, 97, 90), lv.desc if lv else "Level description!", size=8, multiline=True)
        self.name_field.on_focus = self.desc_field.blur    # 两个框只有一个拿焦点
        self.desc_field.on_focus = self.name_field.blur
        self.dim = lv.dim if lv else 13
        self.binary = widgets.Dial(38, 176, "Normal", "Binary", on=bool(lv and lv.binary), lamps="bg")
        self.io = ([t.copy() for t in lv.io] if lv else custom.default_tests())
        self.mode_out = self.FILTER
        self.accept = True
        self.io_is_out = self.IN
        self.tape = ""
        self.out_memo = {}          # 测试序号 -> 拨回 Output 时要还原的那条输出圆点串
        self.output_dial = widgets.Dial(141, 176, "Filter", "Output",
                                        on=self.mode_out, lamps="bg")
        # Reject/Accept 塞进右列那个框里：水平跟另两个开关同一条线，竖直正对框的中线
        self.accept_dial = widgets.Dial(263, 176, "Reject", "Accept", on=self.accept)
        self.list = widgets.SelectField((108, 38, 97, 90), rows=8)
        self.list.load([t.name for t in self.io])
        self.list.selection = 0
        self.list.on_select = self.select_test

        # 两组 ± 用同一个空当：中间只比两位数字宽一点（13 是最宽的情况）
        gap = draw.text_w("13", 8) + 10
        span = 9 + gap + 9
        size_x, test_x = 53 - span // 2, 156 - span // 2
        self.buttons = {
            "size_minus": pygame.Rect(size_x, 141, 9, 9),
            "size_plus": pygame.Rect(size_x + 9 + gap, 141, 9, 9),
            "test_minus": pygame.Rect(test_x, 141, 9, 9),
            "test_plus": pygame.Rect(test_x + 9 + gap, 141, 9, 9),
            "cancel": pygame.Rect(5, 215, 20, 20),
            "test": pygame.Rect(30, 215, 20, 20),
            "save": pygame.Rect(55, 215, 20, 20),
            "in_tab": pygame.Rect(240, 215, 20, 20),
            "out_tab": pygame.Rect(296, 215, 20, 20),
        }
        # 五个按钮的次序跟 Input 界面一致：1 蓝 / 2 红 / 3 黄 / 4 绿 / 5 删一个，
        # 每个下面挂一个数字键帽；列距 33 是「16 的按钮 + 12 的键帽 + 一点缝」
        self.colors = [(222, 16 + 33 * i) for i in range(5)]
        # 别写成 "brgy"[i-1]——那个串的第 3 位是 g，黄绿会反过来。
        self.color_letters = ("b", "r", "y", "g", "")
        self.tooltip = draw.Tooltip()
        self.dirty_tape = True
        self.load_current()
        self.loading = False

    # ---- 测试串编辑 ----
    def current(self):
        return self.io[self.list.selection] if self.io else None

    def load_current(self):
        test = self.current()
        if test is None:
            return
        if test.mode == "output":
            self.mode_out = self.OUTPUT
        else:
            self.mode_out = self.FILTER
            self.accept = test.accepts == custom.ACCEPT
        if self.io_is_out == self.IN:
            self.tape = test.input
        else:
            self.tape = self.out_text() if self.mode_out == self.OUTPUT else ""

    def out_text(self):
        """这个测试记着的输出圆点串：Filter 态的测试靠 out_memo 记，Output 态看 accepts。"""
        test = self.current()
        if test is None:
            return ""
        if test.mode == "output":
            return test.accepts
        return self.out_memo.get(self.list.selection, "")

    def select_test(self, index):
        if not self.loading:
            self.commit_test()
        self.load_current()

    def commit_test(self, reset_output=False):
        """把当前编辑的东西写回选中的测试。

        原版 `updateTest(resetOutput)` 的关键点：`resetOutput` 不管当前在哪一页都生效
        （Filter → 'x'、Output → ''），否则站在 Input 页拨 Filter/Output 开关会像没反应。
        """
        test = self.current()
        if test is None:
            return
        text_in = self.tape if self.io_is_out == self.IN else test.input
        if reset_output:
            text_out = custom.REJECT if self.mode_out == self.FILTER else ""
        elif self.io_is_out == self.OUT:
            if self.mode_out == self.FILTER:
                text_out = custom.ACCEPT if self.accept else custom.REJECT
            else:
                text_out = self.tape
        elif self.mode_out == self.FILTER:
            text_out = custom.ACCEPT if self.accept else custom.REJECT
        else:
            # 站在 Input 页把拨盘拨到 Output：用记忆里的串，别把别处的输出清掉
            text_out = self.out_memo.get(self.list.selection,
                                         test.accepts if test.mode == "output" else "")
        if text_out not in (custom.ACCEPT, custom.REJECT):
            self.out_memo[self.list.selection] = text_out
        self.io[self.list.selection] = custom.TestString(
            text_in, text_out, "Test %d" % (self.list.selection + 1))
        self.list.load([t.name for t in self.io])
        self.list.selection = min(self.list.selection, len(self.io) - 1)

    def toggle_output_mode(self):
        """拨 Filter/Output：只在**离开 Output 页**时才把输出串收起来，来回拨不丢串。"""
        self.commit_test()                  # 先按当前模式把页面上的串记进测试
        self.mode_out = not self.mode_out
        if self.mode_out == self.FILTER:
            self.accept = False             # 跟原版 resetOutput 一致：拨回 Filter 默认 Reject
        if self.io_is_out == self.OUT:
            if self.mode_out == self.FILTER:
                self.out_memo[self.list.selection] = self.tape      # 收进记忆，页面清空
                self.tape = ""
            else:
                self.tape = self.out_text()                          # 拨回来：原串还原
        self.dirty_tape = True
        self.commit_test()                  # 再按新模式写回（Filter 就写 * 或 x）
        self.list.load([t.name for t in self.io])
        self.list.selection = min(self.list.selection, len(self.io) - 1)

    def toggle_to_input(self):
        if self.io_is_out == self.OUT:
            self.commit_test()
            self.io_is_out = self.IN
            self.tape = self.current().input

    def toggle_to_output(self):
        if self.io_is_out == self.IN:
            self.commit_test()
            self.io_is_out = self.OUT
            self.tape = self.out_text() if self.mode_out == self.OUTPUT else ""

    def push_symbol(self, letter):
        # 串可以任意长（原版限 50 个，框装不下就滚）
        self.tape += letter
        if self.io_is_out == self.IN:
            self.commit_test()

    def press_color(self, i):
        """第 i 个符号按钮：0-3 往纸带上塞一个色，4 是把尾巴上一个删掉。"""
        if i >= 4:
            self.pop_symbol()
        else:
            self.push_symbol(self.color_letters[i])

    def pop_symbol(self):
        self.tape = self.tape[:-1]
        if self.io_is_out == self.IN:
            self.commit_test()

    # ---- 关卡 ----
    def build_level(self):
        self.commit_test()
        io = [custom.TestString(t.input, t.accepts) for t in self.io]
        lv = custom.build(self.index, self.name_field.text, self.desc_field.text,
                          io, self.dim, self.binary.on)
        return lv, io

    def store(self):
        lv, io = self.build_level()
        code = custom.serialize(lv.name, lv.desc, io, self.dim, self.binary.on)
        self.app.save.set_custom(self.slot, code)
        custom.refresh(self.app.save)
        return lv

    def to_select(self):
        self.app.set_state(LevelSelectState(self.app))

    def test_level(self):
        lv = self.store()
        self.app.board = Board(lv.dim)
        self.app.malevo = None
        self.app.level_entry = "select"
        self.app.undo_keep.pop(self.index, None)   # 编辑器试玩 = 一块全新的空盘
        self.app.set_state(BuildState(self.app, self.index))

    # ---- 事件 ----
    def handle(self, e):
        fields = (self.name_field, self.desc_field)
        for field in fields:
            if field.handle(e, self.app):
                if field.focused:                 # 两个框只有一个能拿着焦点
                    for other in fields:
                        if other is not field:
                            other.blur()
                return
        if e.type == pygame.KEYDOWN and pygame.K_1 <= e.key <= pygame.K_5:
            self.press_color(e.key - pygame.K_1)      # 热键跟按钮上的数字一致，按住会连发
            return
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            if (self.io_is_out == self.IN or self.mode_out == self.OUTPUT):
                if tape_panel_bar_press(240, 10, 76, 205, self.binary.on, pos):
                    return
            for field in (self.name_field, self.desc_field):
                if field.hit(pos):
                    field.focus()          # handle() 里已经按点击处放好光标了
                    return
            picked = self.list.click(pos)
            if picked == "bar" or isinstance(picked, int):
                return
            if self.binary.hit(pos):
                self.binary.click()
                return
            if self.mode_dial_hit(pos):
                return
            for i, (x, y) in enumerate(self.colors):
                if pygame.Rect(x, y, 16, 16).collidepoint(pos):
                    self.press_color(i)
                    return
            r = self.buttons
            if r["size_minus"].collidepoint(pos):
                self.dim = max(5, self.dim - 2)
                return
            if r["size_plus"].collidepoint(pos):
                self.dim = min(13, self.dim + 2)
                return
            if r["test_minus"].collidepoint(pos):
                if len(self.io) > 1:
                    self.io.pop()
                    self.out_memo.clear()
                    self.list.load([t.name for t in self.io])
                    self.list.selection = min(self.list.selection, len(self.io) - 1)
                    self.load_current()
                return
            if r["test_plus"].collidepoint(pos):
                self.commit_test()                 # 条数不设上限，列表自己滚
                self.out_memo.clear()
                self.io.append(custom.TestString(
                    "", "" if self.mode_out == self.OUTPUT else custom.ACCEPT,
                    "Test %d" % (len(self.io) + 1)))
                self.list.load([t.name for t in self.io])
                self.list.selection = len(self.io) - 1
                self.list.scroll_to_selection()
                self.load_current()
                return
            if r["in_tab"].collidepoint(pos):
                self.toggle_to_input()
                return
            if r["out_tab"].collidepoint(pos):
                self.toggle_to_output()
                return
            if r["cancel"].collidepoint(pos):
                self.to_select()
                return
            if r["test"].collidepoint(pos):
                self.test_level()
                return
            if r["save"].collidepoint(pos):
                self.store()
                self.to_select()
                return
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.to_select()
        elif e.type == pygame.MOUSEMOTION:
            if not self.list.move(self.app.mouse):
                tape_panel_bar_move(240, 10, 76, 205, self.app.mouse)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self.list.release()
            tape_panel_bar_release(240, 10, 76, 205)
        elif e.type == pygame.MOUSEWHEEL and self.list.rect.collidepoint(self.app.mouse):
            self.list.wheel(e.y)
        elif e.type == pygame.MOUSEWHEEL:
            if self.io_is_out == self.IN or self.mode_out == self.OUTPUT:
                from .tiles import SYMBOL_OF
                tape_panel_wheel(240, 10, 76, 205, self.binary.on, self.app.mouse, e.y,
                                 len(self.tape))

    def mode_dial_hit(self, pos):
        """Filter/Output 与 Reject/Accept 两个开关（用矩形近似原版 Dial 的 30x25）。"""
        if self.output_dial.hit(pos):
            self.toggle_output_mode()
            return True
        if self.io_is_out == self.OUT and self.mode_out == self.FILTER:
            if self.accept_dial.hit(pos):
                self.accept = not self.accept
                self.commit_test()
                return True
        return False

    # ---- 绘制 ----
    def draw(self, surf):
        surf.blit(assets.bg("leveledit.png"), (0, 0))
        self.name_field.draw(surf)
        self.desc_field.draw(surf)

        draw.centered(surf, "LEVEL SIZE:", 53, 129, 8, draw.WHITE)
        digits = str(self.dim)
        r = self.buttons
        mid = (r["size_minus"].right + r["size_plus"].x) / 2.0
        draw.text(surf, digits, mid - draw.text_w(digits, 8) / 2, 141, 8, draw.WHITE)
        surf.blit(assets.ui("minus_up.png"), r["size_minus"].topleft)
        surf.blit(assets.ui("plus_up.png"), r["size_plus"].topleft)
        self.binary.draw(surf)

        draw.centered(surf, "TESTS:", 156, 129, 8, draw.WHITE)
        self.list.draw(surf)
        surf.blit(assets.ui("minus_up.png"), r["test_minus"].topleft)
        surf.blit(assets.ui("plus_up.png"), r["test_plus"].topleft)

        # 背景图右列自带一条旧的队列装饰（左侧阴影 + 右侧亮边），跟现在统一的 1px 细框不搭，先盖平
        draw.rect(surf, draw.BG, (234, 0, 86, 215), 0)

        # 右列那个框常驻（Output+Filter 页里放的是 Reject/Accept 开关），
        # 五个符号按钮就在框左边，编辑哪条纸带都得看得见、点得着
        show_tape = self.io_is_out == self.IN or self.mode_out == self.OUTPUT
        if show_tape:
            from .tiles import SYMBOL_OF
            draw_tape_panel(surf, 240, 10, [SYMBOL_OF[ch] for ch in self.tape],
                            binary=self.binary.on)
        else:
            draw.field(surf, pygame.Rect(240, 10, 76, 205))
        for i, (x, y) in enumerate(self.colors):
            surf.blit(draw.symbol_disc(disc_index(i), 16), (x, y))
            draw.keycap(surf, pygame.Rect(x, y, 16, 16), i + 1)

        self.output_dial.on = self.mode_out
        self.output_dial.draw(surf)
        if self.io_is_out == self.OUT and self.mode_out == self.FILTER:
            self.accept_dial.on = self.accept
            self.accept_dial.draw(surf)

        tabs = ("in_tab", "out_tab")
        for key, name in zip(tabs, ("input_tab.png", "output_tab.png")):
            img = assets.ui(name)
            if (key == "in_tab") == (self.io_is_out == self.IN):
                img = draw.tint(img, (0xFF, 0xFF, 0xFF))
            else:
                img = draw.tint(img, (0x80, 0x80, 0x80))
            surf.blit(img, self.buttons[key].topleft)

        surf.blit(draw.tint(assets.ui("back.png"), (0xFF, 0x80, 0x80)), (5, 215))
        surf.blit(assets.ui("run.png"), (30, 215))
        surf.blit(draw.tint(assets.ui("floppy.png"), (0x80, 0xFF, 0x80)), (55, 215))

        target = None
        mouse = self.app.mouse
        for key, short, long_ in (
                ("size_minus", "Smaller!", "Shrink the grid by two!"),
                ("size_plus", "Bigger!", "Grow the grid by two!"),
                ("test_minus", "Remove test!", "Delete the last test!"),
                ("test_plus", "Add test!", "Add another test!"),
                ("cancel", "Cancel!", "Return to the level-selection screen without saving!"),
                ("test", "Test!", "Test your new level!"),
                ("save", "Save and exit!", "Save your level, and return to the level-selection screen!"),
                ("in_tab", "Input!",
                 "Switch to viewing/modifying the input test string for this test!"),
                ("out_tab", "Output!",
                 "Switch to viewing/modifying the output value for this test!")):
            if self.buttons[key].collidepoint(mouse):
                target = _Desc(short, long_)
                break
        if target is None and self.binary.hit(mouse):
            target = _Desc("Binary!", "Binary levels only ever use blue and red!")
        if target is None:
            names = (("blue", 1), ("red", 2), ("yellow", 3), ("green", 4))
            for i, (x, y) in enumerate(self.colors):
                if pygame.Rect(x, y, 16, 16).collidepoint(mouse):
                    if i < 4:
                        target = _Desc("Add a %s symbol! (%d!)" % names[i],
                                       "Put a %s symbol on the end of the string! (Key %d!)"
                                       % (names[i][0], i + 1))
                    else:
                        target = _Desc("Delete! (5!)",
                                       "Remove the last symbol from the string! (Key 5!)")
                    break
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, mouse)


class ConfirmResetState(State):
    def __init__(self, app):
        super().__init__(app)
        self.back = draw.Button((5, 215, 20, 20), assets.ui("back.png"), "Back!",
                                "Keep my progress! (ESC!)")

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN:
            if self.back.rect.collidepoint(self.app.mouse):
                self.app.set_state(MenuState(self.app))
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
            else:
                self.app.set_state(MenuState(self.app))
        elif e.type == pygame.KEYDOWN:
            self.app.set_state(MenuState(self.app))

    def draw(self, surf):
        surf.fill(draw.BG)
        draw.centered(surf, "Reset all progress?", 160, 80, 16)
        draw.centered(surf, "This erases every beaten level and record. Permanent!", 160, 104)
        for rect, col, label in (((100, 120, 50, 20), (0xC0, 0x20, 0x20), "YES"),
                                 ((170, 120, 50, 20), (0x30, 0x30, 0x30), "NO")):
            draw.rect(surf, col, rect)
            draw.centered(surf, label, rect[0] + rect[2] / 2.0,
                          rect[1] + (rect[3] - draw.line_h(9)) / 2.0, 9,
                          (0xFF, 0xFF, 0xFF))
        self.back.draw(surf, self.app.mouse)
