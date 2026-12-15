"""界面状态机（按职责分成若干模块）。

对外仍然只暴露 `manufactoria.states` 这一个入口：`game.py`、`tools/` 里都
`from manufactoria.states import BuildState, MenuState, ...`，拆包对它们透明。
"""

from .base import State, tool_available
from .build import BuildState, PALETTE
from .confirm import ConfirmResetState
from .constants import (
    FLASH_COLORS, FLASH_TIME, GRID_LINE, NO_TOOL, NUM_LINES, NUM_LINE_H, ROBOT_SPEED,
    SPIN_TIME, SYMBOL_COLORS, TAPE_BAR_W, TAPE_COLS, TAPE_DOT, TAPE_GAP_X, TAPE_GAP_Y)
from .editor import LevelEditState
from .end_state import EndState
from .entry import entry_state
from .help import CreditsState, HelpState
from .input_state import InputState
from .level_select import LevelSelectState
from .menu import MenuState, menu_text_sizes
from .render import (
    GRAPH, POSITIONS, brush_icon, draw_board_paper, draw_selection_mask, draw_symbol,
    draw_tiles, graph_positions, level_graph, spark_scale)
from .run_state import RunState
from .runner import Runner, SliderBar
from .saveload import SHARE_CHARS, SaveLoadState, parse_share_string
from .story import (
    DECKS, DECK_TIP, IntroState, SCENE_BINARY, SCENE_BRANCH, SCENE_COLOR, SCENE_INTRO,
    SCENE_LETTER, SCENE_OUTPUT, SLIDE_POS, TabState, intro_deck_for, projected_slide,
    scene_seen)
from .tape import (
    binary_display, disc_index, draw_tape_panel, mini_tape, tape_panel_bar_move,
    tape_panel_bar_press, tape_panel_bar_release, tape_panel_boxes, tape_panel_wheel)
from .verdict import FailureState, MalevolenceState, SuccessState

from .constants import W, H
from ..tiles import GRID  # 老路径沿用：tools/ 从 states 取棋盘几何
from .tape import _bar_tracks, _tape_view  # 同上（回归用例要拿它算纸带滚动）

__all__ = [
    "BuildState", "ConfirmResetState", "CreditsState", "DECKS", "DECK_TIP", "EndState",
    "FLASH_COLORS", "FLASH_TIME", "FailureState", "GRAPH", "GRID", "GRID_LINE", "H",
    "HelpState", "InputState", "IntroState", "LevelEditState", "LevelSelectState",
    "MalevolenceState", "MenuState", "NO_TOOL", "NUM_LINES", "NUM_LINE_H", "PALETTE",
    "POSITIONS", "ROBOT_SPEED", "RunState", "Runner", "SCENE_BINARY", "SCENE_BRANCH",
    "SCENE_COLOR", "SCENE_INTRO", "SCENE_LETTER", "SCENE_OUTPUT", "SHARE_CHARS",
    "SLIDE_POS", "SPIN_TIME", "SYMBOL_COLORS", "SaveLoadState", "SliderBar", "State",
    "SuccessState", "TAPE_BAR_W", "TAPE_COLS", "TAPE_DOT", "TAPE_GAP_X", "TAPE_GAP_Y",
    "TabState", "W", "_bar_tracks", "_tape_view", "binary_display", "brush_icon",
    "disc_index", "draw_board_paper", "draw_selection_mask", "draw_symbol",
    "draw_tape_panel", "draw_tiles", "entry_state", "graph_positions", "intro_deck_for",
    "level_graph", "menu_text_sizes", "mini_tape", "parse_share_string",
    "projected_slide", "scene_seen", "spark_scale", "tape_panel_bar_move",
    "tape_panel_bar_press", "tape_panel_bar_release", "tape_panel_boxes",
    "tape_panel_wheel", "tool_available",
]
