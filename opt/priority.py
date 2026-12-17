"""关卡优先级：把算力压到“离最优远、盘面又复杂、还有抓手”的关卡上。

分数 = 差距 × 复杂度 × 关序权重

    差距   元件数 / 元件下界（封顶 10 倍）记 2 分权重，
           总 tick / 时间下界（封顶 30 倍）记 1 分权重；没有计时纪录按 8 倍算。
    复杂度 (dim/5)^2 —— 13×13 的盘面是 5×5 的 6.76 倍。
    关序   1 + 0.6 × index/(n-1)，越靠后越重。

**教训也参与分诊**（`opt/lessons.py` 的 `mode_of`）：某关最新一条经验若判成
`algo_rewrite_needed`（局部算子已被证明改不动，只有换算法有救），这一关转成
`ai_only` —— 权重 ×0.25，本轮只给一份「够评估提案」的小预算（`AI_BUDGET`），
省下的算力按权重分给还有抓手的关。它仍然每轮会被抽到，因为提案请求要从这里写出去，
彻底不选就永远等不到算法级方案。等提案器真写了回信（pending），`_force_front` 会把它
叫回队首并恢复成全预算——那时它已经有方向，局部打磨才值得花钱。

直接出局（一分算力都不给）：
    · 元件和速度都已经压到下界（双证最优）；
    · 记录里没有能跑通的机器码（没种子可搜）。

每关预算 = 总预算 × 分数占比，夹在 [0.25×, 2.5×] 基准预算之间；
连续 12 轮只搜不出纪录的关卡 ×0.6，超过 8 轮没被搜过的关卡 ×1.3（保留轮转）。

跑 `python -m opt.priority` 可以只看一张排名表，不搜任何东西。
"""

import json
import os
import random

from . import core, lessons, prover, records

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
ALGO_FACTOR = 0.25        # 教训判定「算法级」的关，权重打这个折
AI_BUDGET = 40            # 「算法级」关这一轮的上限：够评估一份提案，不够跑局部搜索
COLD_ROUNDS = 15          # 连续这么多轮零产出才可能进冷宫（用户要求调严：10→15）
COLD_SLOPE = 4.0          # 且边际斜率已贴这个数（每符号 4 tick ≈ 真两趟地板；用户要求调严：6→4）
WAKE_PATH = os.path.join(core.OPT_DIR, "wake.json")   # 手动叫醒：{"levels": [idx, ...]}
NO_COLD = (27,)           # 明确拉出冷宫：Robomecha（用户在对话里点名加回）
LAST_ROWS = []            # 上一次 rank() 的全量判决（write_report 拿它写出局/冷宫原因）


def _wake_list():
    """手动叫醒名单（对话里说一句「把 lvl N 加回去」就写这里）。"""
    try:
        with open(WAKE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {int(x) for x in (data.get("levels") or [])}
    except (OSError, ValueError, TypeError):
        return set()


def _slope(index, lv_doc):
    """现纪录机器的边际斜率（串长 +1 多花几 tick）；拿不到就 None。"""
    from . import aibrain
    bt = records.best_time(lv_doc)
    code = (bt or {}).get("code") or ""
    if not code:
        return None
    try:
        from manufactoria.levels.malevolence import malevo_strings
        mc = aibrain.marginal_cost(index, code, malevo_strings(core.level_of(index)))
    except Exception:                                # noqa: BLE001 测不出斜率就别判冷宫
        return None
    return mc[0] if mc else None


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
        mode, note = lessons.mode_of(index)
        info["mode"], info["note"] = mode, note
        if mode == "ai_only":
            weight *= ALGO_FACTOR
            info["decay"] = "教训：算法级（局部算子无效）"
        # 冷宫：长期零产出 + 斜率已贴地板 = 这台机器榨干了。不是永久放弃，
        # 只是不再每轮烧预算；有新提案 / 手动叫醒时会被叫回来（见 _force_front、wake.json）。
        if (not info["skip"] and st.get("streak", 0) >= COLD_ROUNDS
                and index not in _wake_list() and index not in NO_COLD):
            slope = _slope(index, lv_doc)
            if slope is not None and slope <= COLD_SLOPE:
                info["skip"] = ("冷宫：连续 %d 轮零产出，斜率 %.1f tick/符号已贴地板"
                                % (st["streak"], slope))
                info["cold"] = {"rounds": st["streak"], "slope": slope}
        info["weight"] = info["score"] * weight
        rows.append(info)
    rows.sort(key=lambda r: r["weight"], reverse=True)
    global LAST_ROWS
    LAST_ROWS = rows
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


def _clamp_ai_only(picked, log=None):
    """「算法级」的关这一轮只留一份评估预算，省下的按人头补给还有抓手的关。

    它们仍然留在本轮里：提案请求得从这一关写出去（`search.ai_round`），
    不选就永远等不到算法级方案。但局部算子已经证明改不动，钱不该花在那儿。
    """
    spare, n = 0, 0
    for r in picked:
        if r.get("mode") == "ai_only" and int(r.get("budget") or 0) > AI_BUDGET:
            spare += int(r["budget"]) - AI_BUDGET
            r["budget"] = AI_BUDGET
            n += 1
    if spare and n:
        hosts = [r for r in picked if r.get("mode") != "ai_only"]
        if hosts:
            per = spare // len(hosts)
            for r in hosts:
                r["budget"] += per
            hosts[0]["budget"] += spare - per * len(hosts)
        if log:
            log("  [priority] 教训判定 %d 关是算法级：只留 %d 次评估等提案，"
                "%d 次转给还有抓手的关" % (n, AI_BUDGET, spare))
    return picked


def _force_front(picked, rows, force, budget, log=None):
    """把「信箱里已有回信」的关卡插到队首。

    优先级是给**没有方向**的算力分配用的；一旦提案器把方案写好了，等随机轮转
    就是纯浪费（低优先级关可能几小时才轮到，期间请求还会被新一轮覆盖掉）。
    所以这类关不抽签、不吃别人的配额，直接排最前面，预算至少给一份基准。
    双证最优 / 没种子的关仍叫不醒（白烧预算），但**冷宫关会被叫醒**——
    有了新提案就等于有了新方向，那正是当初把它打入冷宫的前提变了。
    """
    if not force:
        return picked
    by_index = {r["index"]: r for r in rows}
    want = list(dict.fromkeys(force))
    front, moved = [], []
    for idx in want:
        row = by_index.get(idx)
        if row is None:
            continue
        skip = row.get("skip") or ""
        if skip and not skip.startswith("冷宫"):
            if log:
                log("  [force] lvl %d %s 有回信，但已出局（%s），不叫醒"
                    % (idx + 1, row["name"], skip))
            continue
        if skip:
            if log:
                log("  [force] lvl %d %s 冷宫被提案叫醒（%s）"
                    % (idx + 1, row["name"], skip))
        moved.append(idx)
        item = dict(row)
        item["budget"] = max(int(item.get("budget") or 0), int(budget))
        item["forced"] = True
        item["mode"] = "local"          # 有回信=有方向，局部打磨重新值得花钱
        front.append(item)
    if not moved:
        return picked
    rest = [r for r in picked if r["index"] not in set(moved)]
    if log:
        log("  [force] 插队 %d 关：%s（每关预算 ≥%d）"
            % (len(front), "、".join("lvl %d %s" % (r["index"] + 1, r["name"])
                                    for r in front), budget))
    return front + rest


def _deep_target(picked, rows=None):
    """策略 C：本轮挑**一关**做深度提案，而不是每关都写一份题面。

    理由：提案通道真正会被认真读完并写出 Canvas 的通常只有一份，六份里五份是噪音，
    还会互相覆盖 `last_attempt`。优先挑「算法级」里分最高的（那正是只有换算法才有救的关），
    没有算法级就从本轮分最高的里挑。

    **冷宫关不排除在外**：冷宫只停局部算子，不停思考。一个「连续 10 轮零产出 + 斜率贴地板」
    又判成算法级的关，恰恰是最该让 AI 重写拓扑的那种；把它从提案队列里也踢掉等于彻底放弃。
    """
    if not picked:
        return None
    have = {p["index"] for p in picked}
    cold_algo = [r for r in (rows or [])
                 if r.get("cold") and r.get("mode") == "ai_only" and r["index"] not in have]
    pool = [r for r in picked if r.get("mode") == "ai_only"] or list(picked)
    if cold_algo:
        best_cold = max(cold_algo, key=lambda r: r.get("score") or 0.0)
        if not pool or (best_cold.get("score") or 0.0) >= max(r.get("score") or 0.0 for r in pool):
            item = dict(best_cold)
            item["budget"] = AI_BUDGET          # 只够评估一份提案
            item["cold_deep"] = True
            picked.append(item)
            pool = [item]
    best = max(pool, key=lambda r: (r.get("score") or 0.0))
    best["deep"] = True
    return best


def plan(doc, levels_per_pass=4, budget=375, state=None, rng=None, log=None,
         force=None):
    """挑本轮要搜的关卡，并按优先级分预算。返回按预算降序的列表。

    force 是「必须插队」的关卡序号（0 起）：提案器已写好回信的那些，见 `_force_front`。
    """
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
    picked = _clamp_ai_only(picked, log=log)
    picked = _force_front(picked, rows, force, budget, log=log)
    deep = _deep_target(picked, rows)
    if log and deep:
        log("  [deep] 本轮深度提案只给一关：lvl %d %s（分数 %.1f，%s）"
            % (deep["index"] + 1, deep["name"], deep.get("score") or 0.0,
               deep.get("mode") or "local"))
    if log:
        log("  [priority] 本轮 %d 关，预算合计 %d：%s" % (
            len(picked), sum(r["budget"] for r in picked),
            "、".join("lvl %d %s(%d)" % (r["index"] + 1, r["name"], r["budget"])
                      for r in picked)))
    return picked


def note_round(state, picked, improved):
    """一轮跑完更新状态：搜过的 streak+1 / idle 归零，没搜的 idle+1。"""
    lvl_state = state.setdefault("lvl", {})
    # improved 可能是关卡名字符串列表（agent.run_pass），也可能是 stats 字典
    hit = {r["name"] if isinstance(r, dict) else r for r in improved}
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
