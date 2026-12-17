"""启发式搜索：删元件、转朝向、搬格子、换同类元件，按「更少元件 / 更快」两条线爬。

两个算子各有分工：
- `trim()`   逐格试着删元件，删了还全串通关就留下 —— 这是找「更少元件」的主力；
- `polish()` 逐个元件试所有朝向（和相邻空格），能缩短 MALEVOLENCE 总 tick 就换 ——
             这是找「更快」的主力（绕远路和多余回头路是时间的主要来源）；
- 剩下的随机变异用来跳出局部最优。

一次评估 = 一次真仿真（8181 条串全跑），所以每个关卡每轮有评估预算，超了就停手。
"""

import random

from . import aibrain, core, lessons, prover, records, sandbox, structural, trace

# 元件名，写说明时用
TILE_NAME = {"c": "Conveyor", "i": "Bridge", "b": "Blue Writer", "r": "Red Writer",
             "g": "Green Writer", "y": "Yellow Writer", "p": "B/R Branch",
             "q": "G/Y Branch"}

FACINGS = {"c": 4, "i": 8, "b": 4, "r": 4, "g": 4, "y": 4, "p": 8, "q": 8}
SAME_KIND = {"c": "i", "i": "c", "b": "r", "r": "g", "g": "y", "y": "b", "p": "q", "q": "p"}

# AI 可以指定的邻域算子与接受准则（见 aibrain.RESPONSE_DOC）
SEARCH_OPS = ("delete", "move", "rotate", "retype", "swap", "clear")
ACCEPT_IF = ("parts", "time", "both")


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


# ---------------------------------------------------------------- AI 指邻域、机器爬山

def record_codes(index):
    """本关卡库里能复跑通的机器（带 code 的）。"""
    doc = records.load()
    lv = core.level_of(index)
    recs = (doc["levels"].get(lv.name) or {}).get("records") or []
    return [r for r in recs if r.get("ok") and r.get("code")]


def pick_seed(index, name):
    """把 AI 给的 seed 解析成机器码：记录 id / "parts" / "time" / 空（当作 parts）。"""
    recs = record_codes(index)
    if not recs:
        return None
    if name and name not in ("parts", "time"):
        for r in recs:
            if r.get("record_id") == name:
                return r["code"]
        return None                      # 点名了但库里没这台：不猜，交给调用方兜底
    if name == "time":
        r = min(recs, key=lambda x: (x.get("time") or 10 ** 9, x.get("parts") or 10 ** 9))
    else:
        r = min(recs, key=lambda x: (x.get("parts") or 10 ** 9, x.get("time") or 10 ** 9))
    return r["code"]


def _one_step(ev, cells, ops, box, rng):
    """在 box 内挑一格，做一个 op；做不成就返回 None。返回新的 cells 副本。"""
    x0, y0, x1, y1 = box
    inside = [p for p in cells if x0 <= p[0] <= x1 and y0 <= p[1] <= y1]
    if not inside:
        return None
    pos = rng.choice(inside)
    ident, facing = cells[pos]
    op = rng.choice(ops)
    trial = dict(cells)

    if op == "delete":
        if len(trial) <= 2:              # 至少留个入口和出口的通道
            return None
        del trial[pos]
    elif op == "rotate":
        n = FACINGS.get(ident, 4)
        if n <= 1:
            return None
        trial[pos] = (ident, (facing + rng.randrange(1, n)) % n)
    elif op == "move":
        nbs = [q for q in ev.empty_neighbors(cells, pos)
               if x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
        if not nbs:
            return None
        del trial[pos]
        trial[rng.choice(nbs)] = (ident, facing)
    elif op == "swap":
        # 和另一格交换内容：占位集合不变，连通性往往还在，比 move 温和得多
        others = [p for p in cells if p != pos]
        if not others:
            return None
        other = rng.choice(others)
        trial[pos], trial[other] = cells[other], (ident, facing)
    elif op == "clear":
        # 在框内挑一小块整片删掉：AI 说「这儿是冗余」时最有用的动作
        w, h = rng.randint(1, 3), rng.randint(1, 3)
        sx = rng.randint(x0, max(x0, x1 - w + 1))
        sy = rng.randint(y0, max(y0, y1 - h + 1))
        victims = [p for p in trial if sx <= p[0] < sx + w and sy <= p[1] < sy + h]
        if not victims or len(victims) >= len(trial):
            return None
        for v in victims:
            del trial[v]
    else:                                # retype
        alt = SAME_KIND.get(ident)
        if alt is None:
            return None
        trial[pos] = (alt, rng.randrange(FACINGS.get(alt, 4)))
    return trial


def guided_search(ev, code, res, spec, on_record, log=print,
                  best_parts=None, best_time=None, rng=None):
    """按 AI 给的邻域爬山：种子 → 只在 box 内动 → 只做指定 op → 引擎判 → 满足了才收。

    AI 只提供「动哪块、怎么动、什么算更好」，每步是否真的更好由真仿真说话。
    所以即使 AI 的邻域判断完全是瞎猜，也只会白烧预算，不会污染记录库。
    """
    rng = rng or random
    ops = [o for o in (spec.get("ops") or SEARCH_OPS) if o in SEARCH_OPS] or list(SEARCH_OPS)
    accept_if = spec.get("accept_if")
    if accept_if not in ACCEPT_IF:
        accept_if = "both"
    try:
        rounds = int(spec.get("rounds") or 60)
    except (TypeError, ValueError):
        rounds = 60
    rounds = max(1, min(rounds, 500))
    try:
        drift = float(spec.get("drift", 0.3))     # 允许「不比现在差」的平移步，用来走出平台
    except (TypeError, ValueError):
        drift = 0.3
    drift = max(0.0, min(drift, 1.0))

    full = (ev.x0, ev.y0, ev.x1, ev.y1)
    box = spec.get("box")
    if isinstance(box, (list, tuple)) and len(box) == 4:
        try:
            bx, by, bw, bh = (int(v) for v in box)
            box = (max(full[0], bx), max(full[1], by),
                   min(full[2], bx + bw - 1), min(full[3], by + bh - 1))
        except (TypeError, ValueError):
            box = full
        if box[2] < box[0] or box[3] < box[1]:
            log("  [gs] 给的 box 完全在盘面外，退回整盘")
            box = full
    else:
        box = full

    def key(r):
        t = r["time"] if r["time"] is not None else 10 ** 9
        return (r["parts"], t) if accept_if == "parts" else (t, r["parts"])

    def better(nr, cr):
        if accept_if == "both":
            nt = nr["time"] if nr["time"] is not None else 10 ** 9
            ct = cr["time"] if cr["time"] is not None else 10 ** 9
            strict = nr["parts"] < cr["parts"] or nt < ct
            return strict and nr["parts"] <= cr["parts"] and nt <= ct
        return key(nr) < key(cr)

    cells, cur_code, cur_res = core.decode_code(code), code, res
    stats = {"evals": 0, "accepted": 0, "improved": 0, "records": 0, "kinds": [],
             "box": list(box), "ops": ops, "accept_if": accept_if, "rounds": rounds,
             "drift": drift,
             "seed_parts": res.get("parts"), "seed_time": res.get("time"),
             "best_parts": best_parts, "best_time": best_time}
    log("  [gs] 邻域搜索：种子 %dp/%st，框 (x%d,y%d)-(x%d,y%d)，算子 %s，接受 %s，"
        "漂移 %.2f，最多 %d 步"
        % (res.get("parts"), res.get("time"), box[0], box[1], box[2], box[3],
           "/".join(ops), accept_if, drift, rounds))

    for _ in range(rounds):
        if ev.left() <= 0:
            break
        trial = _one_step(ev, cells, ops, box, rng)
        if trial is None:
            continue
        try:
            nxt_code, nr = ev.evaluate(trial)
        except OutOfBudget:
            break
        stats["evals"] += 1
        if not nr["ok"]:
            continue
        advance = better(nr, cur_res)
        if not advance:
            if not drift or rng.random() >= drift:
                continue              # 不变差也不前进：多数丢，少数当平移步收下
        cells, cur_code, cur_res = trial, nxt_code, nr
        stats["accepted"] += 1
        if not advance:
            continue
        stats["improved"] += 1
        kinds = []
        if nr["parts"] < (best_parts if best_parts is not None else 10 ** 9):
            kinds.append("parts")
        if nr["time"] is not None and nr["time"] < (best_time if best_time is not None else 10 ** 9):
            kinds.append("time")
        if kinds:
            prev_parts, prev_time = best_parts, best_time
            best_parts, best_time = on_record(cur_code, cur_res, kinds, prev_parts, prev_time,
                                              code, res)
            stats["records"] += 1
            stats["kinds"].append(kinds)
            log("  [gs] 破纪录：%dp/%st（%s）" % (cur_res["parts"], cur_res["time"],
                                             "+".join(kinds)))
    stats["best_parts"], stats["best_time"] = best_parts, best_time
    log("  [gs] 结束：试 %d 步、采纳 %d 步（其中前进 %d）、破纪录 %d 条（剩预算 %d）"
        % (stats["evals"], stats["accepted"], stats["improved"], stats["records"], ev.left()))
    return stats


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
    """给 AI 的「错在哪」：抽一批串真跑，报出应当接受/拒绝、实际怎样、走了几 tick、
    以及在盘面上实际怎么走（压缩轨迹：停因 / 终点 / 末步 / 热格 / 循环）。

    只抽几十条（不扫全量 8181 条），够让模型看出方向，且一次只要毫秒级；
    轨迹只对真正判错的那几条算（≤limit），不给整条 tick 路径——超时的机器会绕圈
    几万次，明细既贵又全是重复信息（见 opt/trace.py）。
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
            row = {"tape": s[:40],
                   "应当": "接受" if want else "拒绝",
                   "实际": "接受" if got else "拒绝",
                   "tick": ticks}
            try:                            # 同一台机器再跑一遍带轨迹的，只为拿路线
                row["路线"] = trace.run(board, s)[3]
            except Exception:               # noqa: BLE001  轨迹拿不到不影响结论
                pass
            bad.append(row)
        if len(bad) >= limit:
            break
    return bad


def _verdict(lv, index, turn, prog_rows, result, you_best, best_parts, best_time,
             floors, ev, gs=None):
    """一次往返的客观成绩单：谁、几元件、几 tick、差多少、卡哪条串、还剩多少预算。

    没通关的机器成绩不作数（元件再少也没意义），所以 gap 只在通过时给；
    没通过时 you_best 带一句说明，免得模型把「0 元件」当成好消息。
    """
    gap = {}
    if result != "failed":
        if you_best and you_best.get("parts") is not None and best_parts is not None:
            gap["parts"] = you_best["parts"] - best_parts
        if you_best and you_best.get("time") is not None and best_time is not None:
            gap["time"] = you_best["time"] - best_time
    v = {"level": lv.name, "index": index, "turn": turn, "dim": lv.dim,
         "result": result,
         "target": {"parts": best_parts, "time": best_time,
                    "parts_floor": floors[0], "time_floor": floors[1]},
         "you_best": you_best, "gap": gap or None,
         "programs": prog_rows, "budget_left": ev.left()}
    if gs:
        v["search"] = {"seed": gs.get("seed_parts"), "evals": gs.get("evals"),
                       "accepted": gs.get("accepted"), "improved": gs.get("improved"),
                       "records": gs.get("records"), "box": gs.get("box"),
                       "ops": gs.get("ops"), "accept_if": gs.get("accept_if")}
    v["notes"] = [n["cause"] for n in lessons.engine_notes(v)]
    return v


def ai_round(index, lv_doc, on_record, log=print, budget=150, max_programs=6, doc=None,
             turns=None):
    """让 AI 提一台**结构不同**的新机器，再交给引擎判定。

    这一步是「想」：AI 读关卡规则、样本、下界算式和现最优盘面的字符图，写一段
    Canvas 程序（`opt/sandbox.py` 里跑）生成候选；这里是「判」：真仿真过了才算数，
    过了再让 trim/polish 打磨掉最后一点冗余和绕路。

    本地的 Ollama 后端支持**带反馈重写**：第一版被引擎判死就把「哪台机器、几元件、
    卡在哪条串」回给模型，让它自己改（turns 次），不是一锤子买卖。
    bridge 模式同样会重写：把判死原因写成新请求，然后**阻塞等回信**（aibrain.refine_bridge），
    等不到就超时放手，不拖住后面的关卡。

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
    lb = prover.lower_bounds(lv)
    floors = (lb[0], lb[1])
    tried = []
    prog_rows = []
    max_turns = turns if turns is not None else int(
        aibrain.config().get("turns", aibrain.default_turns()))
    turn = 0
    last_bad_code = None
    turn_best = None
    gs_stats = None
    verdict = None
    while True:
        log("  [ai] 收到方案（%s）：%s" % (plan.get("backend", "?"),
                                        (plan.get("idea") or "")[:60]))
        passed = False
        prog_rows = []
        turn_kinds = []
        you_best = None
        for i, prog in enumerate((plan.get("programs") or [])[:max_programs]):
            codes, notes, err = sandbox.run_program(prog, index)
            if err:
                tried.append({"kind": "bad_program", "why": err})
                prog_rows.append({"n": i + 1, "status": "bad_program",
                                  "fail_kind": "compile", "why": err[:200]})
                log("  [ai] 程序跑不起来：%s" % err[:120])
                continue
            for code in codes[:8]:
                try:
                    code, res = ev.evaluate(code)
                except OutOfBudget:
                    break
                if not res["ok"]:
                    kind = lessons.classify(res, lv)
                    tried.append({"kind": "reject", "why": res.get("why", ""),
                                  "parts": res["parts"], "fail_kind": kind})
                    prog_rows.append({"n": i + 1, "status": "reject", "fail_kind": kind,
                                      "parts": res["parts"],
                                      "why": (res.get("why") or "")[:200]})
                    last_bad_code = code
                    log("  [ai] 候选不过（%s）：%s" % (kind, res.get("why", "")[:100]))
                    continue
                passed = True
                raw_code, raw_res = code, res
                # 过了就更进一步：删冗余、再压时间（打磨不改变「想法来自 AI」这件事）
                code, res = trim(ev, code, res)
                trim_note = "%dp / %st" % (res["parts"], res["time"])
                code, res = polish(ev, code, res, objective="time", passes=1)
                turn_best = (code, res)
                you_best = {"parts": res["parts"], "time": res["time"],
                            "after_trim": trim_note,
                            "after_polish": "%dp / %st" % (res["parts"], res["time"])}
                kinds = []
                if res["parts"] < (best_parts if best_parts is not None else 10 ** 9):
                    kinds.append("parts")
                if res["time"] < (best_time if best_time is not None else 10 ** 9):
                    kinds.append("time")
                tried.append({"kind": "ok", "parts": res["parts"], "time": res["time"],
                              "kinds": kinds})
                prog_rows.append({"n": i + 1, "status": "ok", "parts": res["parts"],
                                  "time": res["time"], "after_trim": trim_note,
                                  "after_polish": you_best["after_polish"]})
                turn_kinds.extend(kinds)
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

        # AI 还可以只给「怎么搜」：种子 + 邻域 + 接受准则，由本地真仿真执行。
        # 与 programs 互不影响：画不出成品时，指个方向也比硬编一台跑不通的机器有用。
        spec = plan.get("search")
        gs_stats = None
        if isinstance(spec, dict) and spec.get("rounds") and ev.left() > 0:
            seed_code, seed_res = None, None
            wanted = spec.get("seed")
            if wanted:
                seed_code = pick_seed(index, wanted)
                if seed_code is None:
                    log("  [gs] 点名的种子 %s 在库里找不到，退回本轮/库内最优" % wanted)
            if seed_code is None and turn_best is not None:
                seed_code, seed_res = turn_best
            if seed_code is None:
                seed_code = pick_seed(index, None)
            if seed_code is not None:
                try:
                    if seed_res is None:
                        seed_code, seed_res = ev.evaluate(seed_code)
                except OutOfBudget:
                    seed_res = None
                if seed_res and seed_res["ok"]:
                    gs = guided_search(ev, seed_code, seed_res, spec, on_record, log=log,
                                       best_parts=best_parts, best_time=best_time)
                    stats["search"] = gs
                    gs_stats = gs
                    stats["records"] += gs["records"]
                    stats["kinds"].extend(gs["kinds"])
                    turn_kinds.extend(gs["kinds"])
                    best_parts, best_time = gs["best_parts"], gs["best_time"]
                    stats["best_parts"], stats["best_time"] = best_parts, best_time
                    if gs["accepted"]:
                        passed = True
                else:
                    log("  [gs] 种子机器本次没能复跑通过，跳过邻域搜索")

        # 这一趟的成绩单：客观数字先立住，再让模型对着它归因（lessons.absorb）
        if you_best is None and turn_best is not None:
            you_best = {"parts": turn_best[1]["parts"], "time": turn_best[1]["time"]}
        if you_best is None and prog_rows:
            # 一台都没通关时也要给个可比的量：元件最少的那台离纪录差多远
            parts = [r["parts"] for r in prog_rows if r.get("parts") is not None]
            if parts:
                you_best = {"parts": min(parts), "time": None,
                            "note": "没有一台通关；这是元件最少的一台"}
        result = "record" if turn_kinds else ("passed_no_record" if passed else "failed")
        verdict = _verdict(lv, index, turn, prog_rows, result, you_best,
                           best_parts, best_time, floors, ev, gs=gs_stats)
        if result == "failed" and last_bad_code:
            sample = diagnose(index, last_bad_code)
            if sample:
                for row in reversed(prog_rows):
                    if row.get("status") == "reject":
                        row["samples"] = sample
                        row["fail_kind"] = (lessons.kind_from_samples(sample)
                                            or row.get("fail_kind"))
                        break
                verdict["programs"] = prog_rows
                verdict["notes"] = [n["cause"] for n in lessons.engine_notes(verdict)]
        stats["lessons"] = stats.get("lessons", 0) + len(
            lessons.absorb(index, lv.name, plan, verdict, log=log))

        if passed or turn >= max_turns or ev.left() <= 0 or plan.get("give_up"):
            break
        feedback = lessons.feedback(verdict)
        nxt = aibrain.refine(index, doc, dict(plan, turn=turn), feedback, log=log)
        if not nxt:
            break
        aibrain.consume(plan, note="被修订版替代")     # 旧方案挪进 archive，别再被下一轮捡走
        turn += 1
        if nxt.get("give_up"):
            tried.append({"kind": "give_up", "why": (nxt.get("idea") or "")[:200]})
            stats["give_up"] = True
            # 放弃信里那句「卡在哪」往往最有价值：按同一份成绩单再收一次经验
            stats["lessons"] = stats.get("lessons", 0) + len(
                lessons.absorb(index, lv.name, nxt, verdict, log=log, count=False))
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

def history_yield(rounds_path=None):
    """从 `opt/rounds.jsonl` 汇总每关每种算子「试了几轮、几轮通关」。

    返回 {level_name: {"trim": (trials, ok), "polish": ..., "mutate": ..., "structure": ...}}。
    读不到就当空库（冷启动按均匀配额跑，和以前一样）。
    """
    import json
    path = rounds_path or core.ROUNDS_PATH
    out = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    except (OSError, ValueError):
        return out
    for row in rows:
        st = row.get("stages") or {}
        name = row.get("level_name")
        if not name:
            continue
        per = out.setdefault(name, {})
        for op in ("trim", "polish", "mutate", "structure"):
            v = st.get(op)
            if not (isinstance(v, list) and len(v) == 2):
                continue
            t, k = per.get(op, (0, 0))
            per[op] = (t + int(v[0]), k + int(v[1]))
    return out


def op_caps(name, mutate_max=40, structure_max=30, keep=0.35, rounds_path=None,
            dead_rate=0.03, meaningful=0.05):
    """按历史命中率决定这一关四种算子各给多少额度（策略 A）。

    命中率用拉普拉斯平滑 `(ok+1)/(tries+2)`：试得少的时候不敢下结论，靠全局先验兜。
    相对全局均值 ≤ `keep` 的算子直接砍掉额度（结构级在本项目历史上几乎是 0 命中，
    每轮白花 30 次评估）；高于均值的加成，最多 2 倍。
    返回 {"trim": 1|0, "polish": 1|0, "mutate": n, "structure": n}。
    """
    hist = history_yield(rounds_path)
    MEANINGFUL = meaningful                     # 全局命中率低于这个数，就别想靠“相对倍数”加倍
    mine = hist.get(name) or {}
    glob = {}
    for per in hist.values():
        for op, (t, k) in per.items():
            gt, gk = glob.get(op, (0, 0))
            glob[op] = (gt + t, gk + k)

    def rate(op):
        """本关命中率；本关样本 <12 时并上全局样本，别让一两轮就定生死。"""
        t, k = mine.get(op, (0, 0))
        if t >= 12:
            return (k + 1.0) / (t + 2.0), t
        gt, gk = glob.get(op, (0, 0))
        return (k + gt + 1.0) / (t + gk + 2.0), t + gt

    rate_all = {}
    for op in ("trim", "polish", "mutate", "structure"):
        gt, gk = glob.get(op, (0, 0))
        rate_all[op] = (gk + 1.0) / (gt + 2.0)

    def useless(op):
        """本关这条路的命中率 ≈ 0（样本够多）→ 停掉。

        两道判据：①本关试够 20 次而命中率不到 3%（历史事实，别拿平滑后的数骗自己）；
        ②本关命中率明显低于全局均值（同一条路在别的关能通、在这一关通不了）。
        """
        t, k = mine.get(op, (0, 0))
        if t >= 20 and (k / float(t)) <= dead_rate:
            return True
        r, n = rate(op)
        gr = rate_all.get(op) or 0.0
        return n >= 20 and gr > 0 and r <= gr * keep

    def scaled(op, base):
        r, _n = rate(op)
        gr = rate_all.get(op) or 0.0
        if useless(op):
            return 0
        if gr < MEANINGFUL:
            # 全局都几乎不成过的路（典型：结构重组）。本关比全局略高不许当理由加倍——
            # 0.02 → 0.05 的“两倍”什么也不说明，只会把 30 次评估倒进下水道。
            return max(2, base // 2) if base > 4 else base
        return int(round(base * min(2.0, max(0.0, r / gr))))

    caps = {"trim": 0 if useless("trim") else 1,
            "polish": 0 if useless("polish") else 1,
            "mutate": scaled("mutate", mutate_max),
            "structure": scaled("structure", structure_max)}
    return caps


def search_level(index, seeds, on_record, budget=300, rng=None, log=None,
                 floor_parts=None, floor_time=None, caps=None):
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

    # 每个算子的账：试了几次、几次仍然通关（通关但没变好 = 走到头了，没通关 = 改坏了）
    st = stats["stages"] = {"rounds": 0,
                            "trim": [0, 0], "polish": [0, 0], "mutate": [0, 0],
                            "structure": [0, 0]}
    # 策略 A：这一关的算子额度按历史命中率给（结构级历史上几乎 0 命中就直接不给钱）
    caps = caps if caps is not None else op_caps(lv.name)
    stats["caps"] = dict(caps)
    say("  算子额度：trim=%d polish=%d mutate=%d structure=%d（按历史命中率）"
        % (caps["trim"], caps["polish"], caps["mutate"], caps["structure"]))
    rounds = 0
    while ev.left() > 0 and rounds < 4:
        rounds += 1
        st["rounds"] = rounds

        # ① 削元件
        if caps["trim"]:
            try:
                st["trim"][0] += 1
                cand, rr = trim(ev, parts_code, parts_res)
            except OutOfBudget:
                break
            if rr["ok"]:
                st["trim"][1] += 1
            if rr["ok"] and rr["parts"] < best_parts:
                prev_parts, prev_time = best_parts, best_time
                note(["parts"], cand, rr, prev_parts, prev_time, parts_code, parts_res)
            if rr["ok"]:
                parts_code, parts_res = cand, rr

        # ② 压时间（两条候选都试：最少元件那条往往也有绕路可砍）
        for src_code, src_res in (((time_code, time_res), (parts_code, parts_res))
                                  if caps["polish"] else ()):
            if ev.left() <= 0 or not src_res["ok"]:
                continue
            try:
                st["polish"][0] += 1
                cand, rr = polish(ev, src_code, src_res, objective="time", passes=1)
            except OutOfBudget:
                break
            if rr["ok"]:
                st["polish"][1] += 1
            if rr["ok"] and rr["time"] < best_time:
                prev_parts, prev_time = best_parts, best_time
                note(["time"], cand, rr, prev_parts, prev_time, src_code, src_res)
            if rr["ok"] and (rr["time"], rr["parts"]) < (time_res["time"], time_res["parts"]):
                time_code, time_res = cand, rr

        # ③ 随机变异爬山：在两条线上撞运气（额度按命中率，历史不灵就少撞）
        cur = [(parts_code, parts_res), (time_code, time_res)]
        for _ in range(min(caps["mutate"], ev.left())):
            seed_code, seed_res = rng.choice(cur)
            cand = mutate(ev, seed_code, rng)
            if not cand:
                continue
            try:
                st["mutate"][0] += 1
                cand, rr = ev.evaluate(cand)
            except OutOfBudget:
                break
            if not rr["ok"]:
                continue
            st["mutate"][1] += 1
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

        # ④ 结构级：整段删 / 整段缝合（`opt/structural.py`）。单格算子永远碰不到的那类改动：
        #    一段绕路换成直连、一条与另一口同归放弃点的多余支路整段删掉。
        #    现有纪录实测已无这类余量（`python -m opt.structural --sweep`：28 关 1 条候选、
        #    0 条通关），真正有货的是「刚生出来还很毛」的候选机器，所以放在最后、且有自己的
        #    上限，不抢 trim/polish 的预算。
        if ev.left() > 0 and caps["structure"]:
            st["structure"][0] += 1
            try:
                cand, rr, sst = structural.restructure(
                    ev, time_code, time_res, max_evals=min(caps["structure"], ev.left()), log=say)
            except Exception as exc:                # noqa: BLE001  结构算子出问题不拖累整轮
                cand, rr, sst = time_code, time_res, None
                say("  [st] 结构算子出错：%s" % exc)
            if sst and sst.get("accepted"):
                st["structure"][1] += 1
                kinds = []
                if rr["parts"] < best_parts:
                    kinds.append("parts")
                if rr["time"] is not None and rr["time"] < best_time:
                    kinds.append("time")
                if kinds:
                    note(kinds, cand, rr, best_parts, best_time, time_code, time_res)
                if rr["parts"] < parts_res["parts"]:
                    parts_code, parts_res = cand, rr
                if rr["time"] < time_res["time"]:
                    time_code, time_res = cand, rr
            stats["structure"] = sst

    stats["evals"] = ev.used
    return stats
