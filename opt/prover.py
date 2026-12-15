"""最优判定辅助：能证明的下界就证，证不了就说不知道。

只出三种结论，都带可复核的算式：

1. **元件数下界 = dim - 2**（当这一关至少有一个串必须被接受时）
   入口在 (12, y0)、出口在 (12, y0+dim-1)，曼哈顿距离 dim-1；机器人每 tick 只走
   一格，路上那 dim-2 个中间格必须都摆着元件（空格 = 当场死），所以元件数 ≥ dim-2。
2. **元件数下界 = 0**（当所有被测串都必须被拒绝时）
   空盘面就能全部拒绝。元件数不可能小于 0，所以 0 就是这个指标的下界。
3. **时间下界 = 必须接受的串数 ×(2·dim-3) + 必须拒绝的串数 ×1**
   引擎的 tick 账：每走一格由 `run_grid` 记 1，落到元件上元件自己再 `walked()` 记 1，
   所以从入口到出口（dim-1 步，其中 dim-2 步落在中间格）至少 2·dim-3 tick；
   拒绝的串只要迈一步撞空就死，至少 1 tick。两者相加就是整场 MALEVOLENCE 扫描的下限。

候选成绩正好压到下界 ⇒ 该指标已被证明最优（并列也很好）；压不到 ⇒ 不下结论，
agent 只能声称「破了之前那条纪录」。
"""


def _must_accept(level, s):
    """这个串按关卡规则是否必须被接受。"""
    out = level.expected(s) if level.is_output else ""
    return bool(level.verdict(s, True, out))


def lower_bounds(level):
    """-> (parts_lb, time_lb, 说明 dict)。"""
    from manufactoria.levels.malevolence import malevo_strings

    tests = malevo_strings(level)
    n_accept = sum(1 for s in tests if _must_accept(level, s))
    n_reject = len(tests) - n_accept

    dim = level.dim
    if n_accept:
        parts_lb = dim - 2
        parts_why = ("入口到出口曼哈顿距离 %d，每 tick 走一格，路上 %d 个中间格必须摆元件"
                     % (dim - 1, dim - 2))
    else:
        parts_lb = 0
        parts_why = "全部被测串都必须拒绝，空盘面即可，元件数不可能小于 0"

    time_lb = n_accept * (2 * dim - 3) + n_reject
    time_why = ("%d 个必接受串 × %d tick + %d 个必拒绝串 × 1 tick"
                % (n_accept, 2 * dim - 3, n_reject))

    return parts_lb, time_lb, {
        "tests": len(tests), "n_accept": n_accept, "n_reject": n_reject,
        "parts_lb": parts_lb, "parts_why": parts_why,
        "time_lb": time_lb, "time_why": time_why,
    }


def check_proven_optimal(level, parts, time_units):
    """-> (tags, basis)  ；证不出来就是 ([], '')。

    tags 里可能有 "min_component" / "fastest"，两个可以同时成立。
    """
    parts_lb, time_lb, info = lower_bounds(level)
    tags, basis = [], []

    if parts is not None and parts_lb is not None and parts <= parts_lb:
        tags.append("min_component")
        basis.append("元件已到下界 %d：%s" % (parts_lb, info["parts_why"]))

    if time_units is not None and time_lb is not None and time_units <= time_lb:
        tags.append("fastest")
        basis.append("时间已到下界 %d：%s" % (time_lb, info["time_why"]))

    return tags, "；".join(basis)
