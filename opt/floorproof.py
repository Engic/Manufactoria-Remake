"""下界的形式化证明（kernel）：AI 只能“提claims”，能不能成立由这里机器复核。

现在能严格证明的东西分两档，都不接受任何“AI 说它对”的断言：

1. **计数规则（对 31 关全适用，但通常很松）**
   - `geom`：入口 (dim//2,0) 到出口 (dim//2,dim-1) 净下移 dim-1 格，每走一格记 1 tick
     （2026-12-16 起对齐原版 Malevobot：元件不再加记）⇒ 接受串至少 dim-1 tick；
     路上 dim-2 个中间格必须摆元件 ⇒ 元件 ≥ dim-2。
   - **不能用**的“看着像”的规则（都留作反例记录，别再加）：
     · `tick ≥ (dim-1)+符号数`——接受关不要求吃完纸带（Robotoast 直接走到底）；
     · `tick ≥ (dim-1)+输出长度`——输出关也不一定靠打点器写，纸带上没吃掉的符号
       本身就可能是期望输出（RC Cars 实测 90097 < 这条算出来的 122889）。

2. **穷举证明（`exhaustive`，强但只在元件数很小的时候算得完）**
   在关卡允许的元件目录里，把“用 n = 0..K-1 个元件的所有盘面”**全部**枚举一遍，
   逐个拿全部被测串真跑；一个都过不了 ⇒ 元件数 ≥ K。这是完备搜索，因此是严格证明。
   代价 = Σ C(格数, n) × |目录|^n，超出预算就返回“证不出来”，绝不猜。
   穷举证明会把 checked 计数一起存盘，`python -m opt.proof --verify` 能原样复算。

时间下界目前只有计数档（穷举 time 需要枚举所有盘面的 tick 分布，算不完）；
这不代表时间已到极限，只代表“没被证明”——和以前的口径一致。

存盘：`solutions/bounds.json`，每关一条 {parts_floor, time_floor, proof, verified_at}。
"""

import datetime
import itertools
import json
import math
import os
import time

from . import core, records

STORE_PATH = os.path.join(core.ROOT, "solutions", "bounds.json")
PROGRESS_PATH = os.path.join(core.OPT_DIR, "proof_progress.json")
KERNEL_VERSION = "1"
MAX_BOARDS = 40_000_000          # 穷举上限，超过就拒绝（不猜）
DEFAULT_BUDGET = 300             # 单次穷举的墙钟预算（秒）
_COUNT_CACHE = {}


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


# ------------------------------------------------------------------ 计数档

def counting_bounds(level):
    """-> (parts_floor, time_floor, basis list)。只依赖几何 + tick 账，全部可手算复核。

    结果按（关名/尺寸/工具档/测试策略）缓存，避免每轮重算 8191 条串的判定。
    """
    key = (level.name, level.dim, level.tools, level.mal_len, level.malevo)
    hit = _COUNT_CACHE.get(key)
    if hit:
        return hit[:3]

    from manufactoria.levels.malevolence import malevo_strings

    tests = malevo_strings(level)
    dim = level.dim
    n_acc = sum(1 for s in tests if _must_accept(level, s))
    n_rej = len(tests) - n_acc

    parts_floor = dim - 2 if n_acc else 0
    if n_acc:
        basis = [{"field": "parts",
                  "text": "geom: 元件 ≥ dim-2 = %d（入口到出口 %d 个中间格必须摆元件）"
                          % (parts_floor, dim - 2)}]
    else:
        basis = [{"field": "parts", "text": "geom: 全部串可拒绝，元件 ≥ 0"}]

    t = 0
    for s in tests:
        t += (dim - 1) if _must_accept(level, s) else 1
    basis.append({"field": "time",
                  "text": "geom: 时间 ≥ %d tick（%d 个必接受串 ×(dim-1) + %d 个必拒绝串 ×1）"
                          % (t, n_acc, n_rej)})
    out = (parts_floor, t, basis, {"n_accept": n_acc, "tests": len(tests),
                                   "n_reject": n_rej})
    _COUNT_CACHE[key] = out
    return out[:3]


def _must_accept(level, s):
    out = level.expected(s) if level.is_output else ""
    return bool(level.verdict(s, True, out))


# ------------------------------------------------------------------ 穷举档

def catalog(level):
    """这一关允许摆的元件变体（ident, facing）。和存档码的目录一致。"""
    out = [("c", f) for f in range(4)]
    if level.tools >= 0:
        out += [("i", f) for f in range(16)]
    if level.tools >= 1:
        out += [("b", f) for f in range(4)] + [("r", f) for f in range(4)]
    if level.tools >= 2:
        out += [("g", f) for f in range(4)] + [("y", f) for f in range(4)]
    if level.tools >= 3:
        out += [("p", f) for f in range(8)] + [("q", f) for f in range(8)]
    return out


def free_cells(dim):
    return [(x, y) for y in range(dim) for x in range(dim)
            if not (x == dim // 2 and y in (0, dim - 1))]


def board_count(dim, n_var, k):
    """枚举 0..k-1 个元件要看的盘面总数（估算，给“算不算得起”用）。"""
    cells = len(free_cells(dim))
    return sum(math.comb(cells, n) * (n_var ** n) for n in range(k))


def _requirements(level, tests):
    """非输出关：把“该接受还是该拒绝”预先算好，省掉每个盘面 8191 次判定调用。

    判定不自洽（同一串既该接受又该拒绝）就返回 None，退回逐串调 verdict。
    """
    if level.is_output:
        return None
    reqs = []
    for s in tests:
        want = bool(level.verdict(s, True, ""))
        if bool(level.verdict(s, False, "")) == want:
            return None
        reqs.append((s, want))
    return reqs


def exhaustive_parts_floor(level, k, budget=DEFAULT_BUDGET, log=None, resume=None):
    """证明“元件数 ≥ k”：把 0..k-1 个元件的所有盘面全部跑一遍，一个都不能过。

    -> dict(state='proven'|'refuted'|'unknown', checked={n: 盘面数}, witness=..., secs=...)
    refuted 表示找到了反例（下界是假的）；unknown 表示预算不够，什么都没证明
    （unknown 会带 progress，下一轮接着算，见 PROGRESS_PATH）。

    为了跑得动：元件实例复用（元件本身无状态，状态都在 Bot 上），grid 原地改，
    非输出关预先把“该接受/该拒绝”算成表；另外有一条**可靠**剪枝：
    只要这一关有必接受串，入口下方第一格 (dim//2, 1) 就必须摆元件
    （空的当场 REJECT，任何必接受串都过不了）。
    """
    from manufactoria.tiles import FACTORY, Source, Destination
    from manufactoria.engine import run_grid, ACCEPT
    from manufactoria.levels.malevolence import malevo_strings

    tests = malevo_strings(level)
    dim = level.dim
    cats = catalog(level)
    cells = free_cells(dim)
    total = board_count(dim, len(cats), k)
    if total > MAX_BOARDS:
        return {"state": "unknown", "why": "盘面数 %d 超过上限 %d" % (total, MAX_BOARDS),
                "checked": {}, "secs": 0.0}

    tile_objs = [FACTORY[ident](f) for ident, f in cats]
    reqs = _requirements(level, tests)
    meta = counts(level)
    must_accept = bool(meta.get("n_accept"))
    gate = 1 * dim + dim // 2                     # (dim//2, 1) 的线性下标
    grid = [None] * (dim * dim)
    # 出入口必须一起放进去：漏了出口就永远 ACCEPT 不了，会把“谁都过不了”误当成证明。
    grid[0 * dim + dim // 2] = Source()
    grid[(dim - 1) * dim + dim // 2] = Destination()

    def passes():
        if reqs is not None:
            for s, want in reqs:
                res, _t, _out = run_grid(grid, dim, s)
                if (res == ACCEPT) != want:
                    return False
            return True
        for s in tests:
            res, _t, out = run_grid(grid, dim, s)
            if not level.verdict(s, res == ACCEPT, out):
                return False
        return True

    def witness(combo, vs):
        from manufactoria.tiles import Board
        b = Board(dim)
        for (x, y), vi in zip(combo, vs):
            b.put(x + b.x0, y + b.y0, FACTORY[cats[vi][0]](cats[vi][1]))
        return b.dump()

    t0 = time.time()
    checked = {}
    # 断点续算：resume = {"n": 已啃完的元件数, "done": 当前 n 已看过的盘面数}
    start_n = int((resume or {}).get("n") or 0)
    done = int((resume or {}).get("done") or 0)
    for n in range(k):
        if n < start_n:
            continue
        cnt = 0
        skip = done if n == start_n else 0
        for combo in itertools.combinations(cells, n):
            idxs = [y * dim + x for (x, y) in combo]
            if must_accept and n and gate not in idxs:
                continue                              # 可靠剪枝：入口下第一格必须占
            for vs in itertools.product(range(len(cats)), repeat=n):
                cnt += 1
                if cnt <= skip:
                    continue                          # 上一轮已经查过
                for pos, vi in zip(idxs, vs):
                    grid[pos] = tile_objs[vi]
                if passes():
                    w = witness(combo, vs)
                    for pos in idxs:
                        grid[pos] = None
                    return {"state": "refuted", "checked": checked, "witness": w,
                            "n": n, "secs": round(time.time() - t0, 1)}
                for pos in idxs:
                    grid[pos] = None
            if time.time() - t0 > budget:
                if log:
                    log("    [proof] 穷举 %d 个元件时超预算（本轮看了 %d 个盘面，累计到 %d）"
                        % (n, max(0, cnt - skip), cnt))
                return {"state": "unknown", "why": "超预算", "checked": checked,
                        "progress": {"n": n, "done": cnt},
                        "secs": round(time.time() - t0, 1)}
        checked[str(n)] = cnt
        if log:
            log("    [proof] 元件 ≤ %d：%d 个盘面全部不合格" % (n, cnt))
    return {"state": "proven", "checked": checked, "secs": round(time.time() - t0, 1)}


# ------------------------------------------------------------------ 存盘

def load_store():
    try:
        with open(STORE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"levels": {}}


def save_store(store):
    os.makedirs(os.path.dirname(STORE_PATH), exist_ok=True)
    with open(STORE_PATH, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False, indent=1)


def bounds(level, store=None):
    """-> (parts_floor, time_floor, basis)。存盘的严格证明优先，计数档兜底后取大。

    basis 是 [{"field": "parts"|"time", "text": 可复核的依据}]。
    """
    store = store if store is not None else load_store()
    cp, ct, cbasis = counting_bounds(level)
    ent = store.get("levels", {}).get(level.name) or {}
    pp = ent.get("parts_floor")
    tt = ent.get("time_floor")
    basis = list(cbasis)
    parts_floor = cp
    if isinstance(pp, int) and pp > parts_floor:
        parts_floor = pp
        basis.insert(0, {"field": "parts",
                         "text": "exhaustive: 元件 ≥ %d（穷举 0..%d 个元件的全部盘面，无一通过）"
                                 % (pp, pp - 1)})
    time_floor = ct
    if isinstance(tt, int) and tt > time_floor:
        time_floor = tt
        basis.insert(0, {"field": "time", "text": "exhaustive: 时间 ≥ %d（严格证明）" % tt})
    return parts_floor, time_floor, basis


def counts(level):
    """-> {n_accept, n_reject, tests}（给报告/上下文用）。"""
    counting_bounds(level)
    key = (level.name, level.dim, level.tools, level.mal_len, level.malevo)
    return _COUNT_CACHE.get(key, (0, 0, [], {}))[3]


def record_claim(level, parts_floor=None, time_floor=None, proof=None, store=None):
    """把一条已经过了 kernel 的下界写进 bounds.json（不写未验证的数）。

    写之前先自检：库里已有跑通的解法如果低于这条下界，说明证明或枚举有洞，拒写。
    """
    doc = records.load()
    lv = None
    for name, item in doc["levels"].items():
        if item["level_index"] == level.index:
            lv = item
            break
    if parts_floor is not None and lv:
        bp = records.best_parts(lv)
        if bp and bp["parts"] is not None and bp["parts"] < parts_floor:
            return False
    store = store if store is not None else load_store()
    ent = store.setdefault("levels", {}).setdefault(level.name, {})
    changed = False
    if parts_floor is not None and parts_floor > (ent.get("parts_floor") or 0):
        ent["parts_floor"] = parts_floor
        ent["parts_proof"] = proof or {}
        ent["parts_verified_at"] = _now()
        changed = True
    if time_floor is not None and time_floor > (ent.get("time_floor") or 0):
        ent["time_floor"] = time_floor
        ent["time_proof"] = proof or {}
        ent["time_verified_at"] = _now()
        changed = True
    ent["kernel"] = KERNEL_VERSION
    if changed:
        save_store(store)
    return changed


# ------------------------------------------------------------------ 每轮尝试

def _load_progress():
    try:
        with open(PROGRESS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_progress(d):
    os.makedirs(os.path.dirname(PROGRESS_PATH), exist_ok=True)
    with open(PROGRESS_PATH, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def try_tighten(index, budget=DEFAULT_BUDGET, log=None):
    """给这一关试着把元件下界再抬 1；抬不动（盘面太多/超预算）就返回 None。

    算不完的把进度存进 opt/proof_progress.json，下一轮接着往下啃——穷举顺序是确定的，
    所以“续算”不破坏完备性。
    """
    level = core.level_of(index)
    store = load_store()
    cur_parts, cur_time, _ = bounds(level, store)
    target = cur_parts + 1
    need = board_count(level.dim, len(catalog(level)), target)
    if need > MAX_BOARDS:
        if log:
            log("    [proof] lvl %d %s：要证元件 ≥ %d 需要 %d 个盘面，超上限，本轮不试"
                % (index + 1, level.name, target, need))
        return None
    prog = _load_progress()
    key = "%s|%d" % (level.name, target)
    resume = prog.get(key)
    if log:
        log("    [proof] lvl %d %s：证明元件 ≥ %d（%d 个盘面%s）"
            % (index + 1, level.name, target, need,
               "，从 n=%s 的第 %s 个接着算" % (resume.get("n"), resume.get("done"))
               if resume else ""))
    res = exhaustive_parts_floor(level, target, budget=budget, log=log, resume=resume)
    if res["state"] == "proven":
        prog.pop(key, None)
        _save_progress(prog)
        record_claim(level, parts_floor=target,
                     proof={"rule": "exhaustive", "target": target,
                            "checked": res["checked"], "secs": res["secs"],
                            "kernel": KERNEL_VERSION})
        if log:
            log("    [proof] ✓ 元件 ≥ %d 已严格证明（穷举 %s 个盘面）"
                % (target, res["checked"]))
        return {"level_index": index, "level_name": level.name, "field": "parts",
                "value": target, "secs": res["secs"]}
    if res["state"] == "refuted":
        prog.pop(key, None)
        _save_progress(prog)
        n_found = res.get("n")
        if isinstance(n_found, int) and n_found < cur_parts:
            if log:
                log("    [proof] ⚠ 严重：找到 %d 个元件的反例 %s，低于已存下界 %d —— "
                    "库里的证明有洞，需要复查" % (n_found, res["witness"], cur_parts))
        elif log:
            log("    [proof] 元件 ≥ %d 不成立（存在 %d 个元件的解 %s），这一关元件下界抬不动"
                % (target, n_found, res["witness"]))
        return None
    prog_res = res.get("progress")
    if prog_res:
        prog[key] = prog_res
        _save_progress(prog)
    if log:
        log("    [proof] 元件 ≥ %d 没算完：%s%s"
            % (target, res.get("why", ""),
               "（进度已存，下轮接着算）" if prog_res else ""))
    return None


# ------------------------------------------------------------------ CLI

def verify(store=None, budget=DEFAULT_BUDGET, log=print):
    """把 bounds.json 里所有穷举证明原样重算一遍；对不上就是 kernel bug。"""
    store = store if store is not None else load_store()
    bad = []
    for name, ent in sorted((store.get("levels") or {}).items()):
        try:
            level = core.level_by_name(name)
        except Exception:                             # noqa: BLE001
            bad.append((name, "关卡不存在"))
            continue
        pf = ent.get("parts_floor")
        proof = ent.get("parts_proof") or {}
        if not pf:
            continue
        if proof.get("rule") != "exhaustive":
            log("  %s：元件 ≥ %d（%s，不重算）" % (name, pf, proof.get("rule", "?")))
            continue
        res = exhaustive_parts_floor(level, pf, budget=budget, log=None)
        if res["state"] != "proven":
            bad.append((name, "复算没通过：%s" % res["state"]))
            log("  %s：元件 ≥ %d 复算 %s ✗" % (name, pf, res["state"]))
        else:
            log("  %s：元件 ≥ %d 复算通过（%s 个盘面）" % (name, pf, res["checked"]))
    # 反例自检：库里已有的成绩不能低于证明的下界
    doc = records.load()
    for name, lv in doc["levels"].items():
        ent = (store.get("levels") or {}).get(name) or {}
        bp, bt = records.best_parts(lv), records.best_time(lv)
        if ent.get("parts_floor") and bp and bp["parts"] < ent["parts_floor"]:
            bad.append((name, "已有解法 %d 元件 < 证明下界 %d" % (bp["parts"], ent["parts_floor"])))
        if ent.get("time_floor") and bt and bt["time"] < ent["time_floor"]:
            bad.append((name, "已有解法 %d tick < 证明下界 %d" % (bt["time"], ent["time_floor"])))
    return bad


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="下界的形式化证明：验证 / 尝试抬高")
    ap.add_argument("--verify", action="store_true", help="把 bounds.json 的证明全部复算")
    ap.add_argument("--try", dest="try_level", type=int, default=None,
                    help="给这一关试着抬 1（0 起）")
    ap.add_argument("--claim", type=int, default=None,
                    help="复核一条具体主张：--claim <关号> --parts-floor K")
    ap.add_argument("--parts-floor", type=int, default=None)
    ap.add_argument("--record", action="store_true",
                    help="--claim 复核通过就写进 solutions/bounds.json")
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    a = ap.parse_args(argv)
    if a.claim is not None and a.parts_floor:
        level = core.level_of(a.claim)
        res = exhaustive_parts_floor(level, a.parts_floor, budget=a.budget, log=print)
        print("主张：%s 元件 ≥ %d → %s（%s，%s 秒）"
              % (level.name, a.parts_floor, res["state"], res.get("checked"),
                 res.get("secs")))
        if a.record and res["state"] == "proven":
            record_claim(level, parts_floor=a.parts_floor,
                         proof={"rule": "exhaustive", "target": a.parts_floor,
                                "checked": res["checked"], "secs": res["secs"],
                                "kernel": KERNEL_VERSION})
            print("已写入 %s" % STORE_PATH)
        return 0 if res["state"] in ("proven", "refuted") else 2
    if a.try_level is not None:
        ev = try_tighten(a.try_level, budget=a.budget)
        print("结果：%s" % (ev or "没抬动"))
        return 0
    bad = verify(budget=a.budget)
    if bad:
        print("复算有问题：")
        for name, why in bad:
            print("  - %s：%s" % (name, why))
        return 1
    print("全部通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
