"""MALEVOLENCE 的枚举过滤器：决定拿哪些串去试玩家的机器。

原版 `MalevolenceState.engineerMalevolence()` 不是"分析布局找弱点"，而是穷举 +
逐串实跑：长度 0..malevolenceLength 逐层扩展 b/r，每串先过这里的一个过滤器，
再交给 `engine` 真跑一遍；超时或输出不符就记成一个 ENIGMA。

一关只在这三个旋钮上调策略：`mal_len`（测多长）、`malevo`（用哪个过滤器）、
`judge`（acceptanceTester / outputGenerator）。所以策略是可数据化的：
数据里写过滤器名，这里只留通用试跑器和一张名字表。
"""

from .model import Level


def _default(lv, s):
    return [s]


def _binary(lv, s):
    return [s] if s else []


def _even(lv, s):
    return [s] if len(s) % 2 == 0 else []


def _gt0(lv, s):
    return [s] if "b" in s else []


def _multi(lv, s):
    # 原版：在每个位置插入一个绿，逐一测试；长度 < 2 时什么都不测
    return [s[:i] + "g" + s[i:] for i in range(1, len(s))]


# 关卡数据里 `malevo=` 能写的就是这几个名字（原版 defaultMalevoTest 等四加一）
FILTERS = {
    "default": _default,
    "binary": _binary,
    "even": _even,
    "gt0": _gt0,
    "multi": _multi,
}


def register_filter(name, fn):
    """登记一个新过滤器：`fn(level, s) -> 要测的串列表`。给新关卡用，不动引擎。"""
    FILTERS[name] = fn


def filter_strings(level_obj: Level, s):
    """把一条候选串按关卡策略摊成要测的串。"""
    fn = FILTERS.get(level_obj.malevo)
    if fn is None:
        raise KeyError("未知的 MALEVOLENCE 过滤器 %r（关卡 %s）"
                       % (level_obj.malevo, level_obj.name))
    return fn(level_obj, s)


def malevo_strings(level_obj: Level):
    """按原版顺序枚举测试串。

    长度 0..mal_len，字符串集是 b/r 的所有组合，顺序是逐层扩展
    （长串按父串顺序，先 b 后 r），并且先过过滤器。
    """
    out = []
    prev = [""]
    for i in range(level_obj.mal_len + 1):
        cur = []
        if i == 0:
            out.extend(filter_strings(level_obj, ""))
            cur = [""]
        else:
            for old in prev:
                for ch in ("b", "r"):
                    s = old + ch
                    out.extend(filter_strings(level_obj, s))
                    cur.append(s)
        prev = cur
    return out
