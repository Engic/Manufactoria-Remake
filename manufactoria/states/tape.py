"""纸带面板（圆点区 + 二进制数字区）的绘制、滚动与点击换算。"""


import pygame

from .. import assets, draw

from .constants import (
    NUM_LINES, NUM_LINE_H, TAPE_BAR_W, TAPE_COLS, TAPE_DOT, TAPE_GAP_X, TAPE_GAP_Y)
from .render import draw_symbol


def binary_display(data, max_len=11):
    """BinaryHelper.updateValue：把纸带上这一串读成二进制显示用的数字。

    g/y 是分隔符，把串切成几截；每截里 b=1、r=0，从**尾部**开始读（最后一个是低位），
    几截用 ":" 连起来。超过 32 位的截拆成高/低两半再接回去（原版 ASSUMPTION 那段）。
    整截里有非二进制符号才给 "(?)"，正常的分隔之后是遇不到的。
    """
    from ..tiles import LETTER_OF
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
    from ..tiles import SYMBOL_OF
    for i, ch in enumerate(s[:15]):
        line, pos = divmod(i, 5)
        draw_symbol(surf, x + 3 + pos * 15, y + 10 + line * 16, SYMBOL_OF[ch])


# ---------------------------------------------------------------- 状态基类
