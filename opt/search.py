"""启发式搜索：删元件、转朝向、搬格子、换同类元件，按「更少元件 / 更快」两条线爬。

两个算子各有分工：
- `trim()`   逐格试着删元件，删了还全串通关就留下 —— 这是找「更少元件」的主力；
- `polish()` 逐个元件试所有朝向（和相邻空格），能缩短 MALEVOLENCE 总 tick 就换 ——
             这是找「更快」的主力（绕远路和多余回头路是时间的主要来源）；
- 剩下的随机变异用来跳出局部最优。

一次评估 = 一次真仿真（8181 条串全跑），所以每个关卡每轮有评估预算，超了就停手。
"""

import random

from . import aibrain, core, sandbox

# 元件名，写说明时用
TILE_NAME = {"c": "Conveyor", "i": "Bridge", "b": "Blue Writer", "r": "Red Writer",
             "g": "Green Writer", "y": "Yellow Writer", "p": "B/R Branch",
             "q": "G/Y Branch"}

FACINGS = {"c": 4, "i": 8, "b": 4, "r": 4, "g": 4, "y": 4, "p": 8, "q": 8}
SAME_KIND = {"c": "i", "i": "c", "b": "r", "r": "g", "g": "y", "y": "b", "p": "q", "q": "p"}


class OutOfBudget(Exception):
    """这一关的评估预算用完了。"""


class Evaluator:
    """带缓存的评估器：同一台机器只真跑一次。"""

    def __init__(self, index, budget):
        self.index = index
        self.level = core.level_of(index)
        self.budget = budget
        self.used = 0
        self.cache = {}
        x0, y0, x1, y1 = core.bom(index)
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.blocked = {(12, y0), (12, y1)}       # 出入口两格不能摆元件

    def left(self):
        return self.budget - self.used

    def evaluate(self, code):
        if not isinstance(code, str):
            code = core.dump_code(code)
        if code in self.cache:
            return code, self.cache[code]
        if self.used >= self.budget:
            raise OutOfBudget
        self.used += 1
        res = core.simulate(self.index, code)
        self.cache[code] = res
        return code, res

    def free(self, cells, x, y):
        if not (self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1):
            return False
        if (x, y) in self.blocked:
            return False
        return (x, y) not in cells

    def empty_neighbors(self, cells, pos):
        x, y = pos
        return [(x + dx, y + dy) for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0))
                if self.free(cells, x + dx, y + dy)]


# ---------------------------------------------------------------- 算子

def trim(ev, code, res):
    """逐格删：删完还能全串通关就留着，直到删不动或用完预算。

    删成功不重启扫描，就在同一趟里接着试后面的格子（删一格不会让别的格子变得不能删）。
    """
    if not res or not res["ok"]:
        return code, res
    cells = core.decode_code(code)
    improved = True
    while improved:
        improved = False
        for pos in sorted(cells, key=lambda p: (p[1], p[0])):
            if pos not in cells:
                continue
            trial = dict(cells)
            del trial[pos]
            if not trial:
                return code, res
            try:
                cand, rr = ev.evaluate(trial)
            except OutOfBudget:
                return code, res
            if rr["ok"]:
                cells, code, res = trial, cand, rr
                improved = True
    return code, res


def polish(ev, code, res, objective="time", passes=1, max_parts=30):
    """逐元件试朝向 / 相邻空格，按 objective（time 或 parts）严格改善才留。

    max_parts 限一次最多检查多少个元件：大机器（60+ 元件）全扫一遍太贵，
    随机挑一批试试就够，反正每轮都会再来一趟。
    """
    if not res or not res["ok"]:
        return code, res

    def score(r):
        if objective == "time":
            return (r["time"] if r["time"] is not None else 10 ** 9, r["parts"])
        return (r["parts"], r["time"] if r["time"] is not None else 10 ** 9)

    best_code, best_res, best = code, res, score(res)
    for _ in range(passes):
        cells = core.decode_code(best_code)
        order = sorted(cells, key=lambda p: (p[1], p[0]))
        if len(order) > max_parts:
            order = random.sample(order, max_parts)
        moved = False
        for pos in order:
            if pos not in cells:
                continue
            ident, facing = cells[pos]
            # 1) 换朝向
            for f in range(FACINGS.get(ident, 4)):
                if f == facing:
                    continue
                trial = dict(cells)
                trial[pos] = (ident, f)
                try:
                    cand, rr = ev.evaluate(trial)
                except OutOfBudget:
                    return best_code, best_res
                if rr["ok"] and score(rr) < best:
                    best_code, best_res, best = cand, rr, score(rr)
                    cells = trial
                    moved = True
                    break
            else:
                # 2) 朝向没救，试着搬到相邻空格（朝向不变）
                for nb in ev.empty_neighbors(cells, pos):
                    trial = dict(cells)
                    del trial[pos]
                    trial[nb] = (ident, facing)
                    try:
                        cand, rr = ev.evaluate(trial)
                    except OutOfBudget:
                        return best_code, best_res
                    if rr["ok"] and score(rr) < best:
                        best_code, best_res, best = cand, rr, score(rr)
                        cells = trial
                        moved = True
                        break
        if not moved:
            break
    return best_code, best_res


def mutate(ev, code, rng):
    """随机变一步：删 / 转 / 搬 / 换同类元件。"""
    cells = core.decode_code(code)
    if not cells:
        return None
    positions = list(cells)
    op = rng.choices(("delete", "rotate", "move", "retype"),
                     weights=(5, 3, 3, 2))[0]
    pos = rng.choice(positions)
    ident, facing = cells[pos]

    if op == "delete":
        del cells[pos]
        # 一次删两个：单独删一格常常把路径弄断，成对删反而能正好去掉一段冗余
        if len(positions) > 3 and rng.random() < 0.4:
            rest = [p for p in positions if p in cells]
            if rest:
                del cells[rng.choice(rest)]
    elif op == "rotate":
        cells[pos] = (ident, rng.randrange(FACINGS.get(ident, 4)))
    elif op == "move":
        nbs = ev.empty_neighbors(cells, pos)
        if not nbs:
            return None
        del cells[pos]
        cells[rng.choice(nbs)] = (ident, facing)
    else:
        alt = SAME_KIND.get(ident)
        if alt is None:
            return None
        cells[pos] = (alt, rng.randrange(FACINGS.get(alt, 4)))

    return core.dump_code(cells) if cells else None


# ---------------------------------------------------------------- 说明文字

def explain(old_code, new_code, old_res, new_res, level):
    """为什么这条比上一条好，写成人话（元件增减 + 时间账）。

    old_code 是这条解法的「上一代」机器（它是从哪台机器改出来的），old_res 是那台的实测成绩。
    """
    a = core.decode_code(old_code or "")
    b = core.decode_code(new_code or "")
    gone = sorted(set(a) - set(b), key=lambda p: (p[1], p[0]))
    added = sorted(set(b) - set(a), key=lambda p: (p[1], p[0]))
    turned = [p for p in set(a) & set(b) if a[p] != b[p]]

    trials = (new_res or {}).get("trials") or (old_res or {}).get("trials") or 0
    bits = []
    if gone:
        names = "、".join("%s@%d,%d" % (TILE_NAME.get(a[p][0], a[p][0]), p[0], p[1])
                          for p in gone)
        bits.append("删掉 %d 个元件（%s）：删后 %d 条被测串判定仍然全对"
                    "（该接受的接受、该拒绝的拒绝），它们在必经路径上是多余的" 
                    % (len(gone), names, trials))
    if added:
        names = "、".join("%s@%d,%d" % (TILE_NAME.get(b[p][0], b[p][0]), p[0], p[1])
                          for p in added)
        bits.append("补了 %d 个元件（%s）：为了把被删断的路径接上" % (len(added), names))
    if turned:
        names = "、".join("%d,%d" % p for p in turned)
        bits.append("改了 %d 处朝向（%s）：主路径少绕格子，单串少走 tick"
                    % (len(turned), names))

    if old_res and new_res and old_res.get("time") and new_res.get("time"):
        dt = old_res["time"] - new_res["time"]
        trials = new_res.get("trials") or 1
        if dt > 0:
            bits.append("总 tick %d → %d（省 %d，平均每串省 %.2f）"
                        % (old_res["time"], new_res["time"], dt, dt / trials))
        elif dt < 0:
            bits.append("总 tick %d → %d（涨 %d，纯粹为了省元件）"
                        % (old_res["time"], new_res["time"], -dt))
    if old_res and new_res and old_res.get("parts") is not None:
        bits.append("元件 %d → %d" % (old_res["parts"], new_res["parts"]))
    if not bits:
        bits.append("布局有改动，成绩按本引擎实测")
    return "；".join(bits) + "。"


# ---------------------------------------------------------------- AI 提案

def diagnose(index, code, limit=4):
    """给 AI 的「错在哪」：抽一批串真跑，报出应当接受/拒绝、实际怎样、走了几 tick。

    只抽几十条（不扫全量 8181 条），够让模型看出方向，且一次只要毫秒级。
    """
    lv = core.level_of(index)
    from manufactoria.levels.malevolence import malevo_strings
    try:
        board = core.decode_solution(index, code)
    except Exception:                       # noqa: BLE001  码坏了就没法诊断
        return []
    strings = malevo_strings(lv)
    if not strings:
        return []
    picks = strings[:24]
    if len(strings) > 32:
        picks += strings[len(strings) // 2: len(strings) // 2 + 4] + strings[-8:]
    bad = []
    for s in picks:
        try:
            r, ticks, out = core.engine_run(board, s)
        except Exception:                   # noqa: BLE001  单串炸了不影响别的
            continue
        want = bool(lv.verdict(s, True, lv.expected(s) if lv.is_output else ""))
        got = r == core.ACCEPT and (not lv.is_output or out == lv.expected(s))
        if bool(got) != want:
            bad.append({"tape": s[:40],
                        "应当": "接受" if want else "拒绝",
                        "实际": "接受" if got else "拒绝",
                        "tick": ticks})
        if len(bad) >= limit:
            break
    return bad


def ai_round(index, lv_doc, on_record, log=print, budget=150, max_programs=6, doc=None,
             turns=None):
    """让 AI 提一台**结构不同**的新机器，再交给引擎判定。

    这一步是「想」：AI 读关卡规则、样本、下界算式和现最优盘面的字符图，写一段
    Canvas 程序（`opt/sandbox.py` 里跑）生成候选；这里是「判」：真仿真过了才算数，
    过了再让 trim/polish 打磨掉最后一点冗余和绕路。

    本地的 Ollama 后端支持**带反馈重写**：第一版被引擎判死就把「哪台机器、几元件、
    卡在哪条串」回给模型，让它自己改（turns 次），不是一锤子买卖。

    AI 的方案与成绩（包括跑不通的原因）会回写到 `opt/brain/state.json`，
    下一轮请求里带着 `last_attempt`，避免它重复同一个错误。
    """
    lv = core.level_of(index)
    stats = {"level": lv.name, "index": index, "evals": 0, "records": 0,
             "best_parts": None, "best_time": None, "kinds": [], "source": "ai"}
    doc = doc if doc is not None else {"levels": {}}
    plan = aibrain.ask(index, doc, log=log)
    if not plan:
        stats["waiting"] = True
        return stats
    if plan.get("give_up"):
        log("  [ai] 这一关放弃：%s" % (plan.get("why") or plan.get("idea") or ""))
        aibrain.consume(plan, note="give_up")
        stats["give_up"] = True
        return stats

    recs = [r for r in lv_doc.get("records", []) if r.get("ok")]
    best_parts = min([r["parts"] for r in recs if r["parts"] is not None], default=None)
    best_time = min([r["time"] for r in recs if r["time"] is not None], default=None)
    ev = Evaluator(index, budget)
    tried = []
    max_turns = turns if turns is not None else int(aibrain.config().get("turns", 1))
    turn = 0
    last_bad_code = None
    while True:
        log("  [ai] 收到方案（%s）：%s" % (plan.get("backend", "?"),
                                        (plan.get("idea") or "")[:60]))
        passed = False
        rejected = []
        for i, prog in enumerate((plan.get("programs") or [])[:max_programs]):
            codes, notes, err = sandbox.run_program(prog, index)
            if err:
                tried.append({"kind": "bad_program", "why": err})
                rejected.append({"program": i + 1, "kind": "跑不起来", "why": err[:200]})
                log("  [ai] 程序跑不起来：%s" % err[:120])
                continue
            for code in codes[:8]:
                try:
                    code, res = ev.evaluate(code)
                except OutOfBudget:
                    break
                if not res["ok"]:
                    tried.append({"kind": "reject", "why": res.get("why", ""),
                                  "parts": res["parts"]})
                    rejected.append({"program": i + 1, "kind": "判错",
                                     "parts": res["parts"],
                                     "why": (res.get("why") or "")[:200]})
                    last_bad_code = code
                    log("  [ai] 候选不过：%s" % (res.get("why", "")[:100]))
                    continue
                passed = True
                raw_code, raw_res = code, res
                # 过了就更进一步：删冗余、再压时间（打磨不改变「想法来自 AI」这件事）
                code, res = trim(ev, code, res)
                code, res = polish(ev, code, res, objective="time", passes=1)
                kinds = []
                if res["parts"] < (best_parts if best_parts is not None else 10 ** 9):
                    kinds.append("parts")
                if res["time"] < (best_time if best_time is not None else 10 ** 9):
                    kinds.append("time")
                tried.append({"kind": "ok", "parts": res["parts"], "time": res["time"],
                              "kinds": kinds})
                log("  [ai] 候选通关：%d 元件 / %d tick（%s）"
                    % (res["parts"], res["time"], "+".join(kinds) or "没破纪录"))
                if kinds:
                    prev_parts, prev_time = best_parts, best_time
                    new_parts, new_time = on_record(code, res, kinds, prev_parts, prev_time,
                                                    raw_code, raw_res)
                    best_parts, best_time = new_parts, new_time
                    stats["records"] += 1
                    stats["kinds"].append(kinds)
                stats["best_parts"], stats["best_time"] = best_parts, best_time

        if passed or turn >= max_turns or ev.left() <= 0 or plan.get("give_up"):
            break
        feedback = {"level": lv.name, "tests_total": len(ev.level.tests),
                    "你的候选全部没过": rejected[-max_programs:]}
        if last_bad_code:
            sample = diagnose(index, last_bad_code)
            if sample:
                feedback["抽检的失败串（应当/实际）"] = sample
        nxt = aibrain.refine(index, doc, dict(plan, turn=turn), feedback, log=log)
        if not nxt:
            break
        aibrain.consume(plan, note="被修订版替代")     # 旧方案挪进 archive，别再被下一轮捡走
        turn += 1
        if nxt.get("give_up"):
            tried.append({"kind": "give_up", "why": (nxt.get("idea") or "")[:200]})
            log("  [ai] 修订%02d 放弃：%s" % (turn, (nxt.get("idea") or "")[:80]))
            break
        plan = nxt
    stats["turns"] = turn

    st = aibrain.load_state()
    st[lv.name] = {"last_attempt": {"when": aibrain._now(),
                                    "idea": plan.get("idea", ""),
                                    "tries": tried[-6:]}}
    aibrain.save_state(st)
    aibrain.consume(plan, note="ok=%d rec=%d" % (len([t for t in tried if t["kind"] == "ok"]),
                                                 stats["records"]))
    stats["evals"] = ev.used
    return stats


# ---------------------------------------------------------------- 主搜索

def search_level(index, seeds, on_record, budget=300, rng=None, log=None,
                 floor_parts=None, floor_time=None):
    """在一关里找破纪录的解法。

    seeds       已知能通关的机器码（当前纪录保持者的代码）
    floor_parts / floor_time
                记录库里已有的守擂成绩（可能是「只有成绩、机器已不在」的那种），
                新解法必须严格优于它才算破纪录；不给就等于没有这条线。
    on_record   回调 (code, res, kinds, prev_parts, prev_time) -> (new_parts, new_time)
                每次严格破一条纪录就调一次；它负责落记录、截图、提交

    循环：削元件 → 压时间 → 随机变异；每一趟都用上一趟的成果当起点，
    直到预算见底。返回统计 dict。
    """
    rng = rng or random.Random()
    ev = Evaluator(index, budget)
    lv = core.level_of(index)
    stats = {"level": lv.name, "index": index, "evals": 0, "records": 0,
             "best_parts": None, "best_time": None, "kinds": []}
    say = log or (lambda *a: None)

    # 起点：能跑通的种子
    pool = []
    for code in seeds:
        if not code:
            continue
        try:
            code, res = ev.evaluate(code)
        except OutOfBudget:
            break
        if res["ok"]:
            pool.append((code, res))
    if not pool:
        stats["evals"] = ev.used
        say("  跳过（没有可用的起点机器）")
        return stats

    inf = 10 ** 9
    best_parts = min([floor_parts if floor_parts is not None else inf] +
                     [r[1]["parts"] for r in pool])
    best_time = min([floor_time if floor_time is not None else inf] +
                    [r[1]["time"] for r in pool])
    stats["best_parts"], stats["best_time"] = best_parts, best_time

    parts_code, parts_res = min(pool, key=lambda cr: (cr[1]["parts"], cr[1]["time"]))
    time_code, time_res = min(pool, key=lambda cr: (cr[1]["time"], cr[1]["parts"]))

    def note(kinds, code, res, prev_parts, prev_time, origin_code, origin_res):
        nonlocal best_parts, best_time
        new_parts, new_time = on_record(code, res, list(kinds), prev_parts, prev_time,
                                        origin_code, origin_res)
        best_parts, best_time = new_parts, new_time
        stats["records"] += 1
        stats["kinds"].append(list(kinds))
        stats["best_parts"], stats["best_time"] = best_parts, best_time
        say("  %s：元件 %d / tick %d" % ("+".join(kinds), res["parts"], res["time"]))

    rounds = 0
    while ev.left() > 0 and rounds < 4:
        rounds += 1

        # ① 削元件
        try:
            cand, rr = trim(ev, parts_code, parts_res)
        except OutOfBudget:
            break
        if rr["ok"] and rr["parts"] < best_parts:
            prev_parts, prev_time = best_parts, best_time
            note(["parts"], cand, rr, prev_parts, prev_time, parts_code, parts_res)
        if rr["ok"]:
            parts_code, parts_res = cand, rr

        # ② 压时间（两条候选都试：最少元件那条往往也有绕路可砍）
        for src_code, src_res in ((time_code, time_res), (parts_code, parts_res)):
            if ev.left() <= 0 or not src_res["ok"]:
                continue
            try:
                cand, rr = polish(ev, src_code, src_res, objective="time", passes=1)
            except OutOfBudget:
                break
            if rr["ok"] and rr["time"] < best_time:
                prev_parts, prev_time = best_parts, best_time
                note(["time"], cand, rr, prev_parts, prev_time, src_code, src_res)
            if rr["ok"] and (rr["time"], rr["parts"]) < (time_res["time"], time_res["parts"]):
                time_code, time_res = cand, rr

        # ③ 随机变异爬山：在两条线上撞运气
        cur = [(parts_code, parts_res), (time_code, time_res)]
        for _ in range(min(40, ev.left())):
            seed_code, seed_res = rng.choice(cur)
            cand = mutate(ev, seed_code, rng)
            if not cand:
                continue
            try:
                cand, rr = ev.evaluate(cand)
            except OutOfBudget:
                break
            if not rr["ok"]:
                continue
            kinds = []
            if rr["parts"] < best_parts:
                kinds.append("parts")
            if rr["time"] < best_time:
                kinds.append("time")
            if kinds:
                prev_parts, prev_time = best_parts, best_time
                note(kinds, cand, rr, prev_parts, prev_time, seed_code, seed_res)
                cur.append((cand, rr))
                cur = cur[-4:]
            if rr["parts"] < parts_res["parts"]:
                parts_code, parts_res = cand, rr
            if rr["time"] < time_res["time"]:
                time_code, time_res = cand, rr

    stats["evals"] = ev.used
    return stats
