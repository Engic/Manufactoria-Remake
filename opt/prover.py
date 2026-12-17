"""最优判定辅助：能证明的下界就证，证不了就说不知道。

只出三种结论，都带可复核的算式：

1. **元件数下界 = dim - 2**（当这一关至少有一个串必须被接受时）
   入口在 (12, y0)、出口在 (12, y0+dim-1)，曼哈顿距离 dim-1；机器人每 tick 只走
   一格，路上那 dim-2 个中间格必须都摆着元件（空格 = 当场死），所以元件数 ≥ dim-2。
2. **元件数下界 = 0**（当所有被测串都必须被拒绝时）
   空盘面就能全部拒绝。元件数不可能小于 0，所以 0 就是这个指标的下界。
3. **时间下界 = 必须接受的串数 ×(dim-2) + 必须拒绝的串数 ×1**
   引擎的 tick 账：每走一格记 1 tick（`run_grid` 在「先走一格」那步统一记，元件不再加记，
   和原版 Malevobot 一致），所以从入口到出口 dim-1 步至少 dim-1 tick —— 严格说入口格
   本身不算元件，这条用的是保守的 dim-2；拒绝的串只要迈一步撞空就死，至少 1 tick。
   两者相加就是整场 MALEVOLENCE 扫描的下限。

候选成绩正好压到下界 ⇒ 该指标已被证明最优（并列也很好）；压不到 ⇒ 不下结论，
agent 只能声称「破了之前那条纪录」。
"""


def _must_accept(level, s):
    """这个串按关卡规则是否必须被接受。"""
    out = level.expected(s) if level.is_output else ""
    return bool(level.verdict(s, True, out))


def lower_bounds(level):
    """-> (parts_lb, time_lb, 说明 dict)。

    严格证明优先：`opt/floorproof.py` 的 bounds.json 里如果有穷举证明过的下界，
    就压过计数规则（计数规则只是兜底）。
    """
    from . import floorproof

    parts_lb, time_lb, basis = floorproof.bounds(level)
    meta = floorproof.counts(level)
    parts_why = "；".join(b["text"] for b in basis if b["field"] == "parts")
    time_why = "；".join(b["text"] for b in basis if b["field"] == "time")
    info = {"parts_lb": parts_lb, "time_lb": time_lb,
            "parts_why": parts_why, "time_why": time_why,
            "basis": basis}
    info.update(meta)
    return parts_lb, time_lb, info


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


def retag(doc=None, log=print):
    """下界抬高以后，把已有纪录的 tags/proof 重算一遍（只补不删）。

    以前只是“超越前一条纪录”的解法，压到新的严格下界就该补上 min_component / fastest。
    """
    from . import core, records

    doc = doc if doc is not None else records.load()
    changed = []
    for name, lv in doc["levels"].items():
        level = core.level_of(lv["level_index"])
        for field in ("parts", "time"):
            best = records.best_parts(lv) if field == "parts" else records.best_time(lv)
            if not best or best.get(field) is None:
                continue
            tags, basis = check_proven_optimal(level, best.get("parts"), best.get("time"))
            want = set(tags) & set(["min_component", "fastest"])
            got = set(best.get("tags") or [])
            if want - got:
                best["tags"] = sorted(got | want)
                best["is_proven_optimal"] = "min_component" in best["tags"]
                best["proof"] = basis
                changed.append((name, best["record_id"], sorted(want - got)))
                log("  %s（lvl %d）：%s 补上标签 %s"
                    % (name, lv["level_index"] + 1, best["record_id"],
                       "/".join(sorted(want - got))))
    if changed:
        records.save(doc)
    return changed


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="下界辅助：给已有纪录补最优标签")
    ap.add_argument("--retag", action="store_true", help="按当前下界重算 tags/proof")
    a = ap.parse_args(argv)
    if a.retag:
        ch = retag()
        print("补标签 %d 条。" % len(ch))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
