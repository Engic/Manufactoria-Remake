"""滚动条与输入框底板。纸带面板和编辑器里的长列表共用这一套。"""

import pygame

from .colors import BAR_MIN, BAR_THUMB, BAR_TRACK, FIELD_BG, FIELD_LINE
from .shapes import rect

BAR_W = 6                              # 滚动条宽（逻辑像素，跟纸带面板一致）


def bar_track(box, top=None, bottom=None):
    """框里那条竖向滚动条的轨道：右侧留 2px、上下各留 1px。"""
    top = box.y + 1 if top is None else top
    bottom = box.bottom - 1 if bottom is None else bottom
    return pygame.Rect(box.right - BAR_W - 2, top, BAR_W,
                       max(BAR_W + 2, int(bottom - top)))


def bar_thumb(track, total, visible, top=0):
    """滑块该在哪、能走多远（span = 可滚行数）。"""
    h = max(BAR_MIN, int(round(track.h * visible / float(max(1, total)))))
    h = min(h, track.h)
    span = max(1, total - visible)
    y = track.y + int(round((track.h - h) * min(max(0.0, top), span) / float(span)))
    return pygame.Rect(track.x, y, track.w, h), span


def bar_draw(surf, track, total, visible, top=0):
    """内容装不下时画一条滚动条；top 是当前最上面那一行，滑块跟着它走。"""
    rect(surf, BAR_TRACK, track)
    thumb, span = bar_thumb(track, total, visible, top)
    rect(surf, BAR_THUMB, thumb)
    return thumb, span


def bar_hit(pos, track, thumb, total, visible, top=0):
    """按住滚动条时的落点：返回 (抓住的比例 grab, 要不要拖) ；没按到滑块返回 None。"""
    if not track.collidepoint(pos):
        return None
    if thumb.collidepoint(pos):
        return (pos[1] - thumb.y) / float(max(1, thumb.h))
    return 0.5


def bar_offset(y, track, thumb, grab=0.5):
    """轨道上的 y -> 0..1 的进度（0 = 最上面）。"""
    walk = max(1, track.h - thumb.h)
    t = (y - grab * thumb.h - track.y) / float(walk)
    return 0.0 if t < 0 else (1.0 if t > 1 else t)


def field(surf, box, bg=FIELD_BG, line=FIELD_LINE):
    """统一的输入框：填底色 + 1px 细边框（四个框共用，边框颜色与粗细一致）。"""
    box = pygame.Rect(box)
    rect(surf, bg, box)
    rect(surf, line, box, 1)
