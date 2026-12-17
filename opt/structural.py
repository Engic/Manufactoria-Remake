"""结构级算子：动「一整段」而不是「一格」。

单格算子（`search.trim/polish/mutate`）的天花板是明确的：删掉段中间的一格，路径就断了，
所以它只能删「冗余挂件」、转朝向、把一格挪到隔壁；绕远路、整条多余支路它看不见。
这里三个算子都是整段动作，改完再交给同一套真仿真判：

S1 块删除 + 缝合（`reroute`）
    拿 `opt/motif.py` 切出来的一段，把整段删掉，再从这段的入口格到「终点前一格」重新铺一条
    最短的 L 形走线（直线或一个拐弯），最后一格朝向不变、仍指着原来的终点。
    段变短 ⇒ 元件少、tick 少，两头都赚。

S2 关键路径缝合（`hot`）
    同一个动作，但按「这条段是不是最慢那几条串常走的」排序（轨迹里的热格）。先缝最贵的。

S3 等价支路塌缩（`collapse`）
    一个分支器的两条出口最终都掉进放弃点（都判错）时，较长的那条支路整个删掉：机器人从
    这个口出来直接就掉坑，判错不变、tick 更少。单格算子永远找不到这一手——它删第一格就
    把「先走几格再掉坑」变成「立刻掉坑」，看起来像改坏了，其实等价且更快。

**放弃点（dump）**：机器人在空格里判错，所以那些空格是功能件。这里所有算子都不许往
放弃点上铺带子（`motif.reserved()`）；除非这段自己就是靠那个坑收尾（那格仍留空）。
"""

import argparse

from . import core, motif                        # noqa: E402  core 负责挂 sys.path
from manufactoria.tiles import DELTA, LEFT, RIGHT, UP, DOWN   # noqa: E402


# ---------------------------------------------------------------- 走线

def _run(a, b):
    """a→b 的闭区间序列（同一行或同一列）。"""
    if a == b:
        return [a]
    step = 1 if b > a else -1
    return list(range(a, b + step, step))


def l_paths(a, b):
    """a 到 b 的所有「最多一个拐弯」走法（含直线）。"""
    ax, ay = a
    bx, by = b
    if a == b:
        return [[a]]
    if ay == by or ax == bx:
        return [[(x, ay) for x in _run(ax, bx)]] if ay == by else \
               [[(ax, y) for y in _run(ay, by)]]
    p1 = [(x, ay) for x in _run(ax, bx)] + [(bx, y) for y in _run(ay, by)][1:]
    p2 = [(ax, y) for y in _run(ay, by)] + [(x, by) for x in _run(ax, bx)][1:]
    return [p1, p2]


def _dir_of(a, b):
    return {(-1, 0): LEFT, (0, -1): UP, (1, 0): RIGHT, (0, 1): DOWN}[(b[0] - a[0], b[1] - a[1])]


def _path_to_cells(path, end_dir):
    """一串格子 -> {(x,y): ("c", facing)}；最后一格朝 end_dir。"""
    out = {}
    for i in range(len(path) - 1):
        out[path[i]] = ("c", _dir_of(path[i], path[i + 1]))
    out[path[-1]] = ("c", end_dir)
    return out


# ---------------------------------------------------------------- 候选生成

def _usage(segs):
    """每格被几条段走过（用来判断「删这段会不会连累别的段」）。"""
    n = {}
    for seg in segs:
        for c in seg["cells"]:
            n[(c[0], c[1])] = n.get((c[0], c[1]), 0) + 1
    return n


def segment_candidates(cells, bounds, segs=None, hot=None, source=None, dest=None):
    """S1/S2：把某一段换成更短的 L 形走线。

    返回 [{op, cells, seg, saves, why}]，`saves` = 省下的元件数（一定 > 0）。
    """
    x0, y0, x1, y1 = bounds
    source = (12, y0) if source is None else source
    dest = (12, y1) if dest is None else dest
    segs = segs if segs is not None else motif.segments(cells, bounds, source, dest)
    hold = motif.reserved(cells, bounds, source, dest)
    hot = set(tuple(p) for p in (hot or ()))
    out = []
    for seg in segs:
        if not seg["cells"]:
            continue
        end = seg["end"]
        if end["kind"] not in ("dump", "dest", "branch"):
            continue
        d = end["dir"]
        last = (end["pos"][0] - DELTA[d][0], end["pos"][1] - DELTA[d][1])
        start = tuple(seg["start"])
        own = {(c[0], c[1]) for c in seg["cells"]}
        blocked = {p for p in cells if p not in own} | {source, dest} | hold
        for path in l_paths(start, last):
            if len(path) >= len(own):
                continue                     # 不短就白费预算
            if any(p in blocked for p in path):
                continue
            if any(not (x0 <= p[0] <= x1 and y0 <= p[1] <= y1) for p in path):
                continue
            for p in path:
                if p == end["pos"]:
                    break                    # 不许把终点格本身铺上
            else:
                new_cells = dict(cells)
                for p in own:
                    del new_cells[p]
                new_cells.update(_path_to_cells(path, d))
                seg_hot = sum(1 for c in own if c in hot)
                out.append({"op": "hot" if seg_hot else "reroute",
                            "cells": new_cells, "seg": seg["index"],
                            "saves": len(own) - len(path),
                            "hots": seg_hot,
                            "why": "段%d %d格→%d格（%s→%s）"
                                   % (seg["index"], len(own), len(path),
                                      "%d,%d" % start, "%d,%d" % last)})
    out.sort(key=lambda c: (-c["hots"], -c["saves"]))
    return out


def collapse_candidates(cells, bounds, segs=None, source=None, dest=None):
    """S3：同一决策点有两条口都通向放弃点 → 删掉较长那条整段。

    另一个口哪怕「立刻就踩空」（零格段）也算——两边本来就都判错，把长的一条删掉，机器人
    从这个口出来马上踩空：判错不变、元件更少、tick 更少。删完那格空着，正好还是放弃点。
    只在「这条段的格子没被别的段用」时才提，免得把别人的路也拆了。
    """
    x0, y0, x1, y1 = bounds
    source = (12, y0) if source is None else source
    dest = (12, y1) if dest is None else dest
    segs = segs if segs is not None else motif.segments(cells, bounds, source, dest)
    use = _usage(segs)
    by_head = {}
    for seg in segs:
        if seg["head_kind"].startswith("branch"):
            by_head.setdefault(tuple(seg["head"]), []).append(seg)
    out = []
    for head, group in by_head.items():
        dead = [s for s in group if s["end"]["kind"] in ("dump", "edge")]
        if len(dead) < 2:
            continue
        for seg in dead:
            if not seg["cells"]:
                continue
            own = {(c[0], c[1]) for c in seg["cells"]}
            if any(use[p] > 1 for p in own):
                continue                     # 有别的段共用这些格子，不能整段删
            new_cells = dict(cells)
            for p in own:
                del new_cells[p]
            out.append({"op": "collapse", "cells": new_cells, "seg": seg["index"],
                        "saves": len(own), "hots": 0,
                        "why": "决策点 %d,%d 的 %s 口与另一口同归放弃点，删掉 %d 格支路"
                               % (head[0], head[1], seg["head_kind"].split(":")[-1],
                                  len(own))})
    out.sort(key=lambda c: -c["saves"])
    return out


def fold_candidates(cells, bounds, segs=None, limit=12, source=None, dest=None):
    """S3b 判别树折叠：把决策点拆成传送带，顺带删掉因此永远走不到的整棵子树。

    折叠本身不省元件（分支器换传送带仍是 1 个），省的是「折完之后没人能再走到的那些」：
    这棵子树是通的、`trim` 一格一格删永远删不掉（删一格就把这条路弄断了），而折叠一改
    行为它们就整体变成死代码，可以一次删干净。所以只保留 `saves > 0` 的候选。
    """
    x0, y0, x1, y1 = bounds
    source = (12, y0) if source is None else source
    dest = (12, y1) if dest is None else dest
    dumps = motif.dump_targets(cells, bounds, source, dest)
    dead_from = {(t["from"][0], t["from"][1]) for t in dumps}
    out = []
    for pos in sorted(cells, key=lambda p: (p[1], p[0])):
        ident, facing = cells[pos]
        if not motif.is_branch(ident) or pos not in dead_from:
            continue
        for d in motif.exits(ident, facing):
            trial = dict(cells)
            trial[pos] = ("c", d)
            live = motif.reachable(trial, bounds, source, dest)
            dead = [p for p in trial if p not in live]
            if not dead:
                continue
            for p in dead:
                del trial[p]
            out.append({"op": "fold", "cells": trial, "seg": None, "saves": len(dead),
                        "hots": 0,
                        "why": "决策点 %d,%d（%s）拆成走 %s 口的传送带，连带删掉 %d 格"
                               "因此走不到的子树"
                               % (pos[0], pos[1], ident, "←↑→↓"[d], len(dead))})
            if len(out) >= limit:
                return out
    return out


def window_candidates(cells, bounds, segs=None, source=None, dest=None,
                      pad=2, limit=6, budget=4000):
    """S4 窗口重铺：在这一段附近的小窗口里搜一条**严格更短**的走线。

    S1 只试「直线/一个拐弯」；可有些段被别的段、桥位、放弃点挤得只能走阶梯——那类地方
    L 形全被挡住，但其实绕一圈更短的阶梯存在。这里就在 `段包围盒 + pad` 的窗口里做一次
    有界深度优先搜索：只走四向、不回头、长度必须 < 原段，撞到别的元件/放弃点/源/终点格
    就剪掉。`budget` 是每段的展开上限，防止在空盘上炸开。

    产出与 S1 同形（`op="window"`），所以 `restructure()` 不用改。默认 `segments` 全给。
    """
    x0, y0, x1, y1 = bounds
    source = (12, y0) if source is None else source
    dest = (12, y1) if dest is None else dest
    segs = segs if segs is not None else motif.segments(cells, bounds, source, dest)
    hold = motif.reserved(cells, bounds, source, dest)
    out = []
    for seg in segs:
        if len(seg["cells"]) < 3:
            continue                          # 两格以内没有更短的写法
        end = seg["end"]
        if end["kind"] not in ("dump", "dest", "branch"):
            continue
        own = {(c[0], c[1]) for c in seg["cells"]}
        d = end["dir"]
        last = (end["pos"][0] - DELTA[d][0], end["pos"][1] - DELTA[d][1])
        start = tuple(seg["start"])
        if start not in own or last not in own:
            continue
        cap = len(own)                          # 只接受严格更短
        blocked = ({p for p in cells if p not in own} | {source, dest}
                   | set(hold) | {tuple(end["pos"])})
        wx0 = max(x0, min(p[0] for p in own) - pad)
        wx1 = min(x1, max(p[0] for p in own) + pad)
        wy0 = max(y0, min(p[1] for p in own) - pad)
        wy1 = min(y1, max(p[1] for p in own) + pad)

        best = None
        steps = [0]

        def dfs(path, visited):
            nonlocal best
            if steps[0] >= budget or (best is not None and len(path) >= len(best)):
                return
            steps[0] += 1
            cur = path[-1]
            for dxy in DELTA.values():
                nxt = (cur[0] + dxy[0], cur[1] + dxy[1])
                if nxt in visited or nxt in blocked:
                    continue
                if not (wx0 <= nxt[0] <= wx1 and wy0 <= nxt[1] <= wy1):
                    continue
                if nxt == last:
                    if len(path) + 1 < cap:
                        cand = path + [nxt]
                        if best is None or len(cand) < len(best):
                            best = cand
                    continue
                if len(path) + 1 >= cap:
                    continue                   # 再走也超不过原段了
                dfs(path + [nxt], visited | {nxt})

        dfs([start], {start})
        if not best:
            continue
        path = best
        new_cells = dict(cells)
        for p in own:
            del new_cells[p]
        new_cells.update(_path_to_cells(path, d))
        out.append({"op": "window", "cells": new_cells, "seg": seg["index"],
                    "saves": len(own) - len(path), "hots": 0,
                    "why": "段%d 窗口重铺 %d格→%d格（%s→%s）"
                           % (seg["index"], len(own), len(path),
                              "%d,%d" % start, "%d,%d" % last)})
        if len(out) >= limit:
            break
    out.sort(key=lambda c: -c["saves"])
    return out


def candidates(cells, bounds, hot=None, source=None, dest=None, fold=False,
               window=False):
    """S3 优先（省元件最多、更少 tick），然后 S1/S2；`fold=True` 才提拆决策点。

    `fold` 默认关：2026-12-16 全 28 关实测 131 条折叠候选、0 条通关——拆掉一次读纸带会
    让后面所有读位错位，改对的概率极低，不值得每小时烧预算；要实验时显式打开。
    `window` 默认关（同上，都是实验开关）：S4 只在「L 形被挡、阶梯更短」的地方才出手。
    """
    segs = motif.segments(cells, bounds, source, dest)
    out = collapse_candidates(cells, bounds, segs, source, dest)
    out += segment_candidates(cells, bounds, segs, hot, source, dest)
    if window:
        out += window_candidates(cells, bounds, segs, source=source, dest=dest)
    if fold:
        out += fold_candidates(cells, bounds, segs, source=source, dest=dest)
    return out


# ---------------------------------------------------------------- 执行

def _better(nr, cr):
    """不劣化任何一项、至少一项严格更好。"""
    nt = nr["time"] if nr["time"] is not None else 10 ** 9
    ct = cr["time"] if cr["time"] is not None else 10 ** 9
    np, cp = nr["parts"], cr["parts"]
    if np > cp or nt > ct:
        return False
    return np < cp or nt < ct


def restructure(ev, code, res, max_evals=40, hot=None, log=None, rounds=2, fold=False,
                window=False):
    """整段动作爬山：每轮把当前最好的一台重新切段、生成候选、真仿真判。

    `ev` 是 `search.Evaluator`（只管 `evaluate`/`left`），预算见 `max_evals`。
    返回 (best_code, best_res, stats)；`stats` 会并进 `search_level` 的账里。
    """
    say = log or (lambda *a: None)
    stats = {"tries": 0, "ok": 0, "accepted": 0, "kinds": [], "ops": {},
             "best_parts": res.get("parts") if res else None,
             "best_time": res.get("time") if res else None}
    if not res or not res.get("ok"):
        return code, res, stats
    best_code, best_res = code, res
    for _ in range(max(1, rounds)):
        cells = core.decode_code(best_code)
        cands = candidates(cells, ev.bounds if hasattr(ev, "bounds")
                           else (ev.x0, ev.y0, ev.x1, ev.y1), hot=hot, fold=fold,
                           window=window)
        if not cands:
            break
        gained = False
        for cand in cands:
            if stats["tries"] >= max_evals or ev.left() <= 0:
                break
            stats["tries"] += 1
            stats["ops"][cand["op"]] = stats["ops"].get(cand["op"], 0) + 1
            try:
                ncode, nr = ev.evaluate(cand["cells"])
            except Exception:                       # noqa: BLE001  OutOfBudget 等
                break
            if not nr["ok"]:
                continue
            stats["ok"] += 1
            if not _better(nr, best_res):
                continue
            kinds = []
            if nr["parts"] < best_res["parts"]:
                kinds.append("parts")
            if nr["time"] is not None and (best_res["time"] is None or nr["time"] < best_res["time"]):
                kinds.append("time")
            best_code, best_res = ncode, nr
            stats["accepted"] += 1
            stats["kinds"].append(kinds)
            stats["best_parts"], stats["best_time"] = nr["parts"], nr["time"]
            gained = True
            say("  [st] %s：%s → %d 元件 / %s tick"
                % (cand["why"], "+".join(kinds) or "?", nr["parts"], nr["time"]))
        if not gained:
            break
    return best_code, best_res, stats


# ---------------------------------------------------------------- CLI

def plan(index, code=None, fold=False, window=False):
    """只看不动：这台机器有哪些结构级改动可做（给 AI/人看的提案，不花评估预算）。"""
    bounds = core.bom(index)
    if code is None:
        doc = motif.core_records_doc()
        lv = core.level_of(index)
        lv_doc = doc["levels"].get(lv.name) or {}
        best = None
        for rec in lv_doc.get("records", []):
            if rec.get("ok") and rec.get("code"):
                if best is None or (rec.get("parts") or 0) < (best.get("parts") or 0):
                    best = rec
        code = (best or {}).get("code")
    if not code:
        return ["lvl %d：记录库里没有可用机器码" % (index + 1)]
    cells = core.decode_code(code)
    segs = motif.segments(cells, bounds)
    dumps = motif.dump_targets(cells, bounds)
    lines = ["lvl %d：%d 元件 / %d 段 / 放弃点 %d"
             % (index + 1, len(cells), len(segs), len(dumps))]
    cands = candidates(cells, bounds, fold=fold, window=window)
    if not cands:
        lines.append("  没有结构级改动可提（段都已经是直连或同一格）")
    for cand in cands[:8]:
        lines.append("  %-9s 省 %d 元件：%s" % (cand["op"], cand["saves"], cand["why"]))
    if len(cands) > 8:
        lines.append("  …共 %d 条" % len(cands))
    return lines


def sweep(per_level=5, fold=False, window=False):
    """全关卡扫一遍：结构算子一共提了多少条、真跑通关几条、更好几条。

    这是判断「还有没有结构余量」的量化口径，结论会写进 opt/structural-search.md。
    """
    doc = motif.core_records_doc()
    rows = []
    for name, lv_doc in sorted(doc["levels"].items(), key=lambda kv: kv[1]["level_index"]):
        index = lv_doc["level_index"]
        best = None
        for rec in lv_doc.get("records", []):
            if rec.get("ok") and rec.get("code"):
                if best is None or (rec.get("parts") or 0) < (best.get("parts") or 0):
                    best = rec
        if not best:
            continue
        cells = core.decode_code(best["code"])
        cands = candidates(cells, core.bom(index), fold=fold, window=window)
        ok = better = 0
        for cand in cands[:per_level]:
            res = core.simulate(index, core.dump_code(cand["cells"]))
            if res["ok"]:
                ok += 1
                if res["parts"] < (best.get("parts") or 10 ** 9) or \
                        (res["time"] or 10 ** 9) < (best.get("time") or 10 ** 9):
                    better += 1
        rows.append({"level_index": index, "name": name, "cands": len(cands),
                     "tried": min(per_level, len(cands)), "ok": ok, "better": better})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="结构级算子：看某关能整段动哪里")
    ap.add_argument("--level", type=int, default=None, help="关卡索引（0 起）")
    ap.add_argument("--code", default=None)
    ap.add_argument("--fold", action="store_true", help="连「拆决策点」一起提（实测极难对）")
    ap.add_argument("--window", action="store_true", help="连「窗口重铺（S4）」一起提")
    ap.add_argument("--sweep", action="store_true", help="全关卡量化扫一遍")
    a = ap.parse_args(argv)
    if a.sweep:
        rows = sweep(fold=a.fold, window=a.window)
        for r in rows:
            print("lvl %2d %-16s 候选 %2d，评估 %d，通关 %d，更好 %d"
                  % (r["level_index"] + 1, r["name"], r["cands"], r["tried"],
                     r["ok"], r["better"]))
        print("合计 %d 关：候选 %d，评估 %d，通关 %d，更好 %d"
              % (len(rows), sum(r["cands"] for r in rows), sum(r["tried"] for r in rows),
                 sum(r["ok"] for r in rows), sum(r["better"] for r in rows)))
        return 0
    if a.level is None:
        ap.error("要么 --level，要么 --sweep")
    for line in plan(a.level, a.code, fold=a.fold, window=a.window):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
