"""棋盘与元件的画法、关卡图几何：只依赖 ui/assets，不碰状态机。"""


import pygame

from .. import assets, ui

from ..levels import BONUS_OFFSET, LEVELS, MAIN_COUNT
from ..tiles import (
    GRID, LEFT, DOWN, UP, RIGHT, BlueRedPuller, Belt, Destination, GreenYellowPuller,
    Source)

from .constants import GRID_LINE, SYMBOL_COLORS, TAPE_DOT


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


# 主菜单整体几何（320x240 逻辑坐标，v2.0.15 全屏对齐）：
# 四边留白 8；LOGO 等比放大到 304x62 放 (8,8)-(312,70)；关卡选择区占 (8,78)-(312,232)，
# 左右与 LOGO 同宽，底边到窗口底 8 = LOGO 上方留白。
MENU_MARGIN = 8
MENU_LOGO_RECT = (8, 8, 304, 62)
MENU_LEVEL_BOX = (8, 78, 312, 232)
# 关卡图纵向沿用原版「每列按统一留白居中铺开」的算法；虚拟带 [70,240) 高 170 时，
# 6 行满列的外缘正好落在 78..232，其他行数的列仍保持上下居中的菱形分布。
_MENU_GRAPH_BAND_TOP = 70
_MENU_GRAPH_BAND_H = 170


def graph_positions():
    icon = 19
    x0, y0, x1, y1 = MENU_LEVEL_BOX
    n = len(GRAPH)
    span = x1 - x0 - icon
    xs = [int(round(x0 + (i * span / (n - 1) if n > 1 else 0))) for i in range(n)]
    out = {}
    for i, col in enumerate(GRAPH):
        row_sep = (_MENU_GRAPH_BAND_H - len(col) * icon) / (len(col) + 1)
        for j, lv in enumerate(col):
            out[lv] = (xs[i], int(_MENU_GRAPH_BAND_TOP + j * icon + (j + 1) * row_sep))
    if n:
        bottom_y = max(out[lv][1] for lv in range(MAIN_COUNT))
        for j, k in enumerate(range(BONUS_OFFSET, MAIN_COUNT + 3)):
            out[k] = (xs[3 + j], bottom_y)
    return out


POSITIONS = graph_positions()


# ---------------------------------------------------------------- 公共绘制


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
    ui.rect(surf, GRID_LINE, (x - 1, y - 1, size + 1, size + 1), 1)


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


def draw_symbol(surf, x, y, color_index, alpha=255):
    """纸带上的一个圆点：高分辨率圆片（ui.symbol_dot），不再是 9x9 帧放大的马赛克。"""
    art = ui.symbol_dot(SYMBOL_COLORS[color_index], TAPE_DOT)
    if alpha >= 255:
        surf.blit(art, (x, y))
        return
    img = art.copy()
    img.surf.fill((255, 255, 255, alpha), None, pygame.BLEND_RGBA_MULT)
    surf.blit(img, (x, y))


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
