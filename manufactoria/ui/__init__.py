"""绘制与控件：整套界面只跟这一包打交道。

| 模块 | 管什么 |
| --- | --- |
| `canvas.py` | 逻辑画布 320x240 → 屏幕像素；`SCALE` / `_pending` / `_measure` 三个可变量住在这里 |
| `colors.py` | 原版配色常量 |
| `shapes.py` | 矩形、线、贴图居中、着色 |
| `text.py` | 文字测量、绘制、折行、自适应字号 |
| `bars.py` | 滚动条与输入框底板 |
| `art.py` | 程序画的小图标（颜色圆盘、纸带圆点、打印头、键帽） |
| `controls.py` | 悬停气泡 `Tooltip`、按钮 `Button` |
| `fields.py` | 编辑器控件：`TextField` / `EditBox` / `SelectField` / `Dial` |

对外只导名字，不导状态：缩放比这类可变量一律走 `ui.canvas.SCALE`，
免得有人 `from ui import SCALE` 拿到一份改不动的旧值。
"""

from . import canvas
from .art import keycap, symbol_disc, symbol_dot, writehead, writer_disc
from .bars import (BAR_W, bar_draw, bar_hit, bar_offset, bar_thumb, bar_track,
                   field)
from .canvas import Canvas, flush, hd_size
from .colors import (BAR_MIN, BAR_THUMB, BAR_TRACK, BG, BLACK, DARK_GREEN,
                     DISC_COLORS, DISC_GREY, DISC_QUADRANT, FIELD_BG, FIELD_LINE,
                     PALE_RED, TOOLTIP_BG, WHITE)
from .controls import Button, Tooltip
from .fields import Dial, EditBox, SelectField, TextField
from .shapes import blit_center, line, rect, rect_dev, sprite, tint
from .text import (centered, fit_size, line_h, text, text_block, text_block_fit,
                   text_w, wrap)

__all__ = ["canvas",
           # 画布
           "Canvas", "flush", "hd_size",
           # 颜色
           "BG", "WHITE", "DARK_GREEN", "PALE_RED", "TOOLTIP_BG", "BLACK",
           "FIELD_BG", "FIELD_LINE", "BAR_TRACK", "BAR_THUMB", "BAR_MIN",
           "DISC_GREY", "DISC_COLORS", "DISC_QUADRANT",
           # 几何
           "blit_center", "rect", "rect_dev", "line", "sprite", "tint",
           # 文字
           "text", "text_w", "line_h", "wrap", "text_block", "text_block_fit",
           "fit_size", "centered",
           # 滚动条与底板
           "BAR_W", "bar_track", "bar_thumb", "bar_draw", "bar_hit", "bar_offset",
           "field",
           # 小图标
           "symbol_disc", "symbol_dot", "writer_disc", "writehead", "keycap",
           # 控件
           "Tooltip", "Button", "TextField", "EditBox", "SelectField", "Dial"]
