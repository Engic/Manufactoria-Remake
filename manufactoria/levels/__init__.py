"""关卡表：**事实来源是 `core/data/levels/*.json`**，代码只负责读它。

为什么反过来了：关卡数据要能被 Rust/C++/Haskell 共用，就不能再藏在 Python 的
`spec(...)` 调用里。现在加一关 = 在那个 JSON 里加一条记录（判定器写成 `judge.ast`
表达式树，见 `astjudge.py` 与 `core/spec/judges.md`），代码一行不用改。

结构：
- `model.py`       —— 一关长什么样（`Level`）、工具档位、二进制小工具
- `astjudge.py`    —— 判定器 AST 的解释器（语言无关词汇表在这里落地）
- `malevolence.py` —— MALEVOLENCE 的串枚举与过滤器表
- 本文件           —— 读数据、编号、给全局查询接口

对外只有 `manufactoria.levels` 一个入口，`states/`、`tools/` 里的
`from ..levels import LEVELS, get, label, ...` 一句都不用改。
"""

import json
import os
import sys
from typing import List

from .astjudge import build as build_judge
from .malevolence import FILTERS, filter_strings, malevo_strings, register_filter
from .model import (BASIC, COLOR, FULL, PROTO, TOOL_TIPS, WRITING, Level,
                    from_bin, to_bin, trim)

#: 数据里的工具档位名 -> 代码里的档位数
TOOLS = {"PROTO": PROTO, "BASIC": BASIC, "WRITING": WRITING,
         "COLOR": COLOR, "FULL": FULL}


def data_dir():
    """关卡数据目录。源码运行时在项目根；PyInstaller 打包后在 `sys._MEIPASS`。"""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    else:
        # 本文件在 manufactoria/levels/__init__.py，项目根要往上三层
        base = os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))))
    return os.path.join(base, "core", "data", "levels")


def _read(name):
    with open(os.path.join(data_dir(), name), "r", encoding="utf-8") as f:
        return json.load(f)


def _record_to_level(rec):
    judge = rec["judge"]
    return Level(index=rec["index"], name=rec["name"], desc=rec["desc"],
                 fluff=rec["fluff"], parents=list(rec["parents"]), dim=rec["dim"],
                 tools=TOOLS[rec["tools"]], tests=list(rec["tests"]),
                 judge=build_judge(judge["ast"], judge["kind"], rec["binary"]),
                 robot=rec["robot"], binary=rec["binary"], malevo=rec["malevo"],
                 mal_len=rec["mal_len"])


def _load():
    """主线 + 隐藏关，按 `index` 排好；编号必须从 0 连续，否则就是数据错了。"""
    main = _read("mainline.json")
    bonus = _read("bonus.json")
    recs = sorted(list(main["levels"]) + list(bonus["levels"]),
                  key=lambda r: r["index"])
    levels = []
    for pos, rec in enumerate(recs):
        if rec["index"] != pos:
            raise ValueError("关卡编号不连续：第 %d 条的 index 是 %d"
                             % (pos, rec["index"]))
        levels.append(_record_to_level(rec))
    return levels, len(main["levels"])


LEVELS, _MAIN = _load()

MAIN_COUNT = _MAIN              # 28：主线条数（隐藏关接在后面）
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


__all__ = ["Level", "LEVELS", "MAIN_COUNT", "BONUS_OFFSET",
           "FINAL_LEVEL", "BY_NAME", "CUSTOM", "CUSTOM_MAX", "CUSTOM_OFFSET",
           "PROTO", "BASIC", "WRITING", "COLOR", "FULL", "TOOL_TIPS", "TOOLS",
           "trim", "to_bin", "from_bin", "data_dir",
           "malevo_strings", "filter_strings", "FILTERS", "register_filter",
           "get", "level", "is_custom", "tag", "label"]
