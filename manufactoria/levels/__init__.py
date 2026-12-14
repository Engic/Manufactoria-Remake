"""关卡表：数据、编号、查找都从这里出去。

结构：
- `model.py`       —— 一关长什么样（`Level`）、工具档位、判定器构造器
- `malevolence.py` —— MALEVOLENCE 的串枚举与过滤器表
- `mainline.py`    —— 主线 28 关，一条 `spec(...)` 一关
- `bonus.py`       —— 隐藏 3 关
- 本文件           —— 把上面拼起来编号、给全局查询接口

对外仍然只有 `manufactoria.levels` 一个入口，`states/`、`tools/` 里那些
`from ..levels import LEVELS, get, label, ...` 一句都不用改。

**加一关**：在 `mainline.py` / `bonus.py` 里加一条 `spec(...)`（位置就是关卡号，
记得把后面关卡的 `parents` 改过去）。要新的判定方式就在 `model.py` 里加构造器，
要新的 MALEVOLENCE 策略就 `malevolence.register_filter(...)`——都不用动引擎。
"""

from typing import List

from .bonus import BONUS
from .mainline import MAIN
from .malevolence import FILTERS, filter_strings, malevo_strings, register_filter
from .model import (BASIC, COLOR, FULL, PROTO, TOOL_TIPS, WRITING, Level, accept,
                    from_bin, make_levels, produce, spec, to_bin, trim)

#: 官方 31 关：主线在前（0..27），隐藏关在后（28..30）
LEVELS: List[Level] = make_levels(MAIN + BONUS)

MAIN_COUNT = len(MAIN)          # 28：主线条数
BONUS_OFFSET = MAIN_COUNT       # 28：第一个隐藏关的编号
FINAL_LEVEL = 23                # "Engineers!"，原版 FINAL_LEVEL
BY_NAME = {lv.name: lv for lv in LEVELS}

# 原版 Manufactoria.as：CUSTOM_OFFSET = levels.length，CUSTOM_MAX = 32。
# 自定义关卡挂在官方关后面，索引 31..62，运行时对象存在 CUSTOM 里。
CUSTOM_OFFSET = len(LEVELS)
CUSTOM_MAX = 32
CUSTOM: List = [None] * CUSTOM_MAX


def get(index):
    """按全局索引取关卡：0..30 是官方关，31..62 是自定义关的 32 个槽。"""
    if index is None:
        return None
    if index < CUSTOM_OFFSET:
        return LEVELS[index] if 0 <= index < len(LEVELS) else None
    slot = index - CUSTOM_OFFSET
    return CUSTOM[slot] if 0 <= slot < CUSTOM_MAX else None


def is_custom(index):
    return index is not None and index >= CUSTOM_OFFSET


def level(index):
    return get(index)


def tag(index):
    """显示用的关卡编号后缀：`(lvl 1)`。编号从 1 数，跟玩家嘴里的「第几关」对上，
    自定义关接着官方关往后排（官方 31 关 -> 自定义第 32 关起）。"""
    return "(lvl %d)" % (index + 1) if index is not None else ""


def label(index):
    """名字后面缀上编号：`Robocats! (lvl 5)`。取不到关卡就返回空串。"""
    lv = get(index)
    return "%s %s" % (lv.name, tag(index)) if lv is not None else ""


__all__ = ["Level", "LEVELS", "MAIN", "BONUS", "MAIN_COUNT", "BONUS_OFFSET",
           "FINAL_LEVEL", "BY_NAME", "CUSTOM", "CUSTOM_MAX", "CUSTOM_OFFSET",
           "PROTO", "BASIC", "WRITING", "COLOR", "FULL", "TOOL_TIPS",
           "accept", "produce", "spec", "make_levels", "trim", "to_bin", "from_bin",
           "malevo_strings", "filter_strings", "FILTERS", "register_filter",
           "get", "level", "is_custom", "tag", "label"]
