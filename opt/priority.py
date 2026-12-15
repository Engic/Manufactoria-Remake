"""关卡优先级：把算力压到“离最优远、盘面又复杂”的关卡上，简单关卡少分或不分。

分数 = 差距 × 复杂度 × 关序权重

    差距   元件数 / 元件下界（封顶 10 倍）记 2 分权重，
           总 tick / 时间下界（封顶 30 倍）记 1 分权重；没有计时纪录按 8 倍算。
    复杂度 (dim/5)^2 —— 13×13 的盘面是 5×5 的 6.76 倍。
    关序   1 + 0.6 × index/(n-1)，越靠后越重。

直接出局（一分算力都不给）：
    · 元件和速度都已经压到下界（双证最优）；
    · 记录里没有能跑通的机器码（没种子可搜）。

每关预算 = 总预算 × 分数占比，夹在 [0.25×, 2.5×] 基准预算之间；
连续 12 轮只搜不出纪录的关卡 ×0.6，超过 8 轮没被搜过的关卡 ×1.3（保留轮转）。

跑 `python -m opt.priority` 可以只看一张排名表，不搜任何东西。
"""

import random

from . import core, prover, records

PARTS_CAP = 10.0          # 元件差距封顶倍数
TIME_CAP = 30.0           # 时间差距封顶倍数
TIME_UNSOLVED = 8.0       # 没有计时纪录时按这个倍数算
PRIORITY_CAP = 0.6        # 关序权重上限增量
MIN_MULT = 0.25           # 单关预算相对基准的下限
MAX_MULT = 2.5            # 单关预算相对基准的上限
STALE_ROUNDS = 12         # 连续这么多轮没纪录就降权
STALE_FACTOR = 0.6
IDLE_ROUNDS = 8           # 这么久没被搜过就加权
IDLE_FACTOR = 1.3


def _ratio(cur, lb, cap):
    if not cur or not lb:
        return None
    return min(max(float(cur) / float(lb), 1.0), cap)


def score_level(index, level, lv_doc, n_levels):
    """-> dict(score, skip, why, parts, time, lb_parts, lb_time, dim)。"""
    bp, bt = records.best_parts(lv_doc), records.best_time(lv_doc)
    parts = bp["parts"] if bp else None
    tm = bt["time"] if bt else None
    try:
        lb_parts, lb_time, info = prover.lower_bounds(level)
    except Exception:                                # noqa: BLE001  下界算不出来就不当参考
        lb_parts, lb_time, info = None, None, {}

    out = {"index": index, "score": 0.0, "skip": "", "parts": parts, "time": tm,
           "lb_parts": lb_parts, "lb_time": lb_time, "dim": level.dim,
           "n_accept": info.get("n_accept"), "tests": info.get("tests")}

    tags_p = set((bp or {}).get("tags") or [])
    tags_t = set((bt or {}).get("tags") or [])
    if "min_component" in tags_p and "fastest" in tags_t:
        out["skip"] = "双证最优"
        return out

    if not [r for r in lv_doc["records"] if r["ok"] and r["code"]]:
        out["skip"] = "无可用种子"
        return out

    pr = _ratio(parts, lb_parts, PARTS_CAP)
    tr = _ratio(tm, lb_time, TIME_CAP)
    gap = 2.0 * (pr if pr is not None else 3.0) + (tr if tr is not None else TIME_UNSOLVED)

    complexity = (float(level.dim) ** 2) / 25.0
    order = 1.0 + PRIORITY_CAP * (float(index) / max(1, n_levels - 1))
    out["gap"], out["complexity"], out["order"] = gap, complexity, order
    out["score"] = gap * complexity * order
    out["why"] = ("元件 %s/%s，时间 %s/%s → 差距 %.2f × 盘面 %.2f × 关序 %.2f"
                  % (parts, lb_parts, tm, lb_time, gap, complexity, order))
    return out


def rank(doc, n_levels=None, state=None, log=None):
    """所有关卡的分数，降序。state 里带 searched/streak/idle 就一起打折。"""
    have = sorted((lv["level_index"], name) for name, lv in doc["levels"].items())
    n_levels = n_levels or len(have)
    lvl_state = (state or {}).get("lvl", {})
    rows = []
    for index, name in have:
        lv_doc = records.level_doc(doc, index, name)
        info = score_level(index, core.level_of(index), lv_doc, n_levels)
        info["name"] = name
        st = lvl_state.get(name) or {}
        weight = 1.0
        if st.get("streak", 0) >= STALE_ROUNDS:
            weight *= STALE_FACTOR
            info["decay"] = "连续 %d 轮无纪录" % st["streak"]
        if st.get("idle", 0) >= IDLE_ROUNDS:
            weight *= IDLE_FACTOR
            info["decay"] = "%d 轮没搜过" % st["idle"]
        info["weight"] = info["score"] * weight
        rows.append(info)
    rows.sort(key=lambda r: r["weight"], reverse=True)
    return rows


def _budgets(picked, total, base):
    """按权重把总预算切开，夹在 [MIN_MULT, MAX_MULT] × base 之间。"""
    w = [max(r["weight"], 1e-6) for r in picked]
    s = sum(w)
    lo, hi = int(round(base * MIN_MULT)), int(round(base * MAX_MULT))
    raw = [total * x / s for x in w]
    b = [min(max(int(round(x)), max(lo, 20)), hi) for x in raw]
    # 夹完总量可能走偏，按余量再调一轮（只调还有余地的）
    diff = total - sum(b)
    for _ in range(4):
        if not diff:
            break
        movable = [i for i in range(len(b))
                   if (diff > 0 and b[i] < hi) or (diff < 0 and b[i] > max(lo, 20))]
        if not movable:
            break
        step = diff // len(movable) or (1 if diff > 0 else -1)
        for i in movable:
            b[i] += step
        diff = total - sum(b)
    for r, x in zip(picked, b):
        r["budget"] = int(x)
    return picked


def plan(doc, levels_per_pass=6, budget=250, state=None, rng=None, log=None):
    """挑本轮要搜的关卡，并按优先级分预算。返回按预算降序的列表。"""
    rng = rng or random.Random()
    rows = rank(doc, state=state, log=log)
    alive = [r for r in rows if not r["skip"]]
    if log:
        skipped = [r for r in rows if r["skip"]]
        if skipped:
            log("  [priority] 出局 %d 关：%s" % (
                len(skipped), "、".join("lvl %d %s（%s）" % (r["index"] + 1, r["name"], r["skip"])
                                        for r in skipped)))
    if not alive:
        return []
    k = min(levels_per_pass, len(alive))

    # 最高分的必进（不然“最该打的关”可能被随机漏掉）；其余按权重不放回抽
    # （Efraimidis–Spirakis）：高分关大概率中签，但不至于永远霸榜。
    head = alive[0]
    rest = alive[1:]
    keyed = sorted(rest, key=lambda r: rng.random() ** (1.0 / max(r["weight"], 1e-6)),
                   reverse=True)
    picked = ([head] + keyed)[:k]
    picked = _budgets(picked, levels_per_pass * budget, budget)
    picked.sort(key=lambda r: r["budget"], reverse=True)
    if log:
        log("  [priority] 本轮 %d 关，预算合计 %d：%s" % (
            len(picked), sum(r["budget"] for r in picked),
            "、".join("lvl %d %s(%d)" % (r["index"] + 1, r["name"], r["budget"])
                      for r in picked)))
    return picked


def note_round(state, picked, improved):
    """一轮跑完更新状态：搜过的 streak+1 / idle 归零，没搜的 idle+1。"""
    lvl_state = state.setdefault("lvl", {})
    hit = {r["name"] for r in improved}
    for name, st in lvl_state.items():
        st["idle"] = st.get("idle", 0) + 1
    for r in picked:
        st = lvl_state.setdefault(r["name"], {"streak": 0, "idle": 0})
        st["idle"] = 0
        st["streak"] = 0 if r["name"] in hit else st.get("streak", 0) + 1
    return state


def table(doc, state=None):
    """给报告/命令行用的一张排名表（Markdown）。"""
    lines = ["| 关 | 关卡 | 盘面 | 元件/下界 | tick/下界 | 差距 | 权重 | 说明 |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rank(doc, state=state):
        lines.append("| %d | %s | %d×%d | %s/%s | %s/%s | %.2f | %.2f | %s |" % (
            r["index"] + 1, r["name"], r["dim"], r["dim"],
            r["parts"] if r["parts"] is not None else "-", r["lb_parts"],
            r["time"] if r["time"] is not None else "-", r["lb_time"],
            r.get("gap", 0.0), r.get("weight", 0.0),
            r["skip"] or r.get("decay") or ""))
    return lines


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="看一眼关卡优先级排名（不搜）")
    ap.add_argument("--levels", type=int, default=6)
    ap.add_argument("--budget", type=int, default=250)
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args(argv)
    doc = records.load()
    print("\n".join(table(doc)))
    rows = plan(doc, levels_per_pass=a.levels, budget=a.budget,
                rng=random.Random(a.seed), log=print)
    print()
    for r in rows:
        print("  lvl %d %s：预算 %d（分数 %.2f）—— %s"
              % (r["index"] + 1, r["name"], r["budget"], r["score"], r["why"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
