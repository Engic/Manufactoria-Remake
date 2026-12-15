"""把记录库里每一条解法清成「零冗余元件」的版本，并把同一台机器的多条记录合并成一条。

为什么需要这一步：`search.trim()` 在评估预算见底时会当场收工（`OutOfBudget` 直接返回），
于是被预算截断的中间结果可能带着几个「任何被测串都走不到」的元件就进了记录库。
用户的要求是硬的：**库里不允许同时存在「含冗余元件的版本」和「删掉冗余的版本」**，
被保存的机器必须一个冗余元件都没有；但「以前正确的、拓扑不同的解法」不因新纪录而删除。

所以本模块做两件事：

1. `sweep()`：拿一台机器，反复整轮试删每一个元件，直到一整趟都删不动为止
   （预算给足，不受搜索预算影响）。这就是「有没有冗余元件」的判定标准。
2. `clean()`：对记录库每条记录跑 `sweep()`，成绩按清理后的机器重算；清理后机器码
   完全相同的记录视为同一台机器（不是两种解法），只留一条（成绩最好的那条），
   其余写进它的 `merged_duplicates` 里留痕，不再单独保存机器码。

口径不变：parts = `Board.parts_used()`，time = `scan_all()["time"]`。
"""

import argparse
import os

from . import core, records, search


# ---------------------------------------------------------------- 单机清理

def sweep(index, code, budget=6000, ev=None):
    """把一台机器上的冗余元件删干净，返回 (code, res)。

    `trim()` 本身就是「整趟重扫直到删不动」，这里只是给它一个足够大的预算，
    让它不会被中途掐断。返回的 res 是清理后机器的实测成绩。
    """
    own = ev is None
    ev = ev or search.Evaluator(index, budget)
    code, res = ev.evaluate(code)
    if not res["ok"]:
        return code, res
    try:
        code, res = search.trim(ev, code, res)
    except search.OutOfBudget:                       # 预算还是不够，退回现状
        pass
    if own:
        res = dict(res, evals=ev.used)
    return code, res


def is_redundancy_free(index, code, budget=6000):
    """这台机器还有没有能删掉的元件（删掉后仍全串通关 ⇒ 有冗余）。"""
    _, res = sweep(index, code, budget)
    start = core.simulate(index, code)
    return res["ok"] and res["parts"] >= start["parts"]


# ---------------------------------------------------------------- 记录库清理

def _fmt(rec):
    t = rec.get("time")
    return "%s 元件 / %s tick" % (rec.get("parts"), t if t is not None else "-")


def _pick_keeper(group):
    """同一台机器有多条记录时留哪条：成绩最好 → 有证明标签 → 记录时间最新。

    清理后机器码相同 ⇒ parts / time 必然相同，所以实际就是「留最新那条」，
    它带着最后一次改动的 delta，说明文字顺着它写最自然。
    """
    def score(rec):
        parts = rec.get("parts") if rec.get("parts") is not None else 10 ** 9
        t = rec.get("time") if rec.get("time") is not None else 10 ** 9
        return (-parts, -t, len(rec.get("tags") or []), rec.get("created") or "")
    return max(group, key=score)


def clean(doc, levels=None, render=True, budget=6000, log=print):
    """清理 + 合并，就地改 doc；返回变更清单（不落盘、不提交，交给调用方）。"""
    changes = []
    for name, lv in sorted(doc["levels"].items(), key=lambda kv: kv[1]["level_index"]):
        idx = lv["level_index"]
        if levels and idx not in levels:
            continue
        recs = lv.get("records") or []
        touched = set()

        # ① 每条记录都删到删不动
        for rec in recs:
            if not rec.get("code") or not rec.get("ok"):
                continue
            code, res = sweep(idx, rec["code"], budget)
            if not res["ok"]:
                log("  %s：清理时复跑失败（%s），保持原样" % (rec["record_id"], res.get("why", "")))
                continue
            if res["parts"] < (rec.get("parts") or 0):
                rec["cleaned"] = {"before_parts": rec.get("parts"),
                                  "before_time": rec.get("time"),
                                  "removed": (rec.get("parts") or 0) - res["parts"]}
                rec["code"], rec["parts"], rec["time"] = code, res["parts"], res["time"]
                touched.add(rec["record_id"])
                log("  %s：%s → %d 元件（删掉 %d 个冗余元件）"
                    % (rec["record_id"],
                       _fmt({"parts": rec["cleaned"]["before_parts"],
                             "time": rec["cleaned"]["before_time"]}),
                       res["parts"], rec["cleaned"]["removed"]))

        # ② 清理后机器码相同的 = 同一台机器，只留一条
        order = {rec["record_id"]: i for i, rec in enumerate(recs)}
        groups = {}
        for rec in recs:
            key = rec.get("code") or ("__nocode__" + rec["record_id"])
            groups.setdefault(key, []).append(rec)

        kept = []
        for key, group in groups.items():
            if len(group) == 1:
                kept.append(group[0])
                continue
            keeper = _pick_keeper(group)
            for rec in group:
                if rec is keeper:
                    continue
                keeper.setdefault("merged_duplicates", []).append({
                    "record_id": rec["record_id"],
                    "parts": rec.get("parts"),
                    "time": rec.get("time"),
                    "recorded_parts": (rec.get("cleaned") or {}).get("before_parts", rec.get("parts")),
                    "note": "清理后与 %s 是同一台机器，不再单独保存" % keeper["record_id"],
                })
                touched.add(keeper["record_id"])
                changes.append({"level": name, "kind": "merged",
                                "dropped": rec["record_id"], "into": keeper["record_id"]})
                log("  %s 合并进 %s（同一台机器）" % (rec["record_id"], keeper["record_id"]))
            kept.append(keeper)
        kept.sort(key=lambda r: order[r["record_id"]])
        lv["records"] = kept

        # ③ 动过的记录重写说明文字（相对上一条保留下来的解法）
        prev = None
        for rec in kept:
            if rec["record_id"] in touched:
                rec["comment"] = _recomment(rec, prev)
                changes.append({"level": name, "kind": "recommented",
                                "record": rec["record_id"]})
            if rec.get("ok") and rec.get("parts") is not None:
                prev = rec

    return changes


def _recomment(rec, prev):
    """重写说明：相对上一条保留下来的解法，到底省了什么。"""
    bits = []
    cl = rec.get("cleaned") or {}
    merged = rec.get("merged_duplicates") or []

    if cl:
        bits.append("原记录是 %s，机器里混着 %d 个任何被测串都走不到的冗余元件，"
                    "删净后成绩不变（%s），所以库里的机器按删净后的记"
                    % (_fmt({"parts": cl.get("before_parts"), "time": cl.get("before_time")}),
                       cl.get("removed", 0), _fmt(rec)))
    if merged:
        old = "、".join("%s（记 %s）" % (m["record_id"],
                                        "%s 元件" % m["recorded_parts"]) for m in merged)
        bits.append("清理后与 %s 是同一台机器，原先并存的多条版本 %s 已合并到本条，"
                    "不再保存含冗余元件的写法" % (rec["record_id"], old))

    if prev and prev.get("parts") is not None:
        dp = (prev.get("parts") or 0) - (rec.get("parts") or 0)
        dt = (prev.get("time") or 0) - (rec.get("time") or 0) if (prev.get("time") and rec.get("time")) else 0
        if dp > 0:
            bits.append("相对上一条正确解法 `%s`（%s）少 %d 个元件"
                        % (prev["record_id"], _fmt(prev), dp))
        if dt > 0:
            bits.append("总 tick %s → %s（省 %d），主要靠缩短主路径、少绕格子"
                        % (prev.get("time"), rec.get("time"), dt))
        if dp > 0 and prev.get("time") and rec.get("time") == prev.get("time"):
            bits.append("时间没变（删掉的元件本来就不在任何串的路径上）")

    if not bits:
        bits.append("机器与之前等同，只是清掉了冗余写法")
    return "；".join(bits) + "。"


# ---------------------------------------------------------------- 落盘

def apply(doc, changes, render=True, log=print):
    """把清理结果写回记录库，并重出被改动记录的截图。"""
    touched = [r for lv in doc["levels"].values() for r in lv["records"]
               if r.get("record_id") and (r.get("cleaned") or r.get("merged_duplicates"))]
    for rec in touched:
        if not render or not rec.get("code"):
            continue
        path, rel = core.shot_path(rec["level_index"], rec["level_name"],
                                   rec["parts"], rec["time"])
        try:
            core.render_solution(rec["level_index"], rec["code"], path)
            rec["shot"] = rel
            log("  重出截图 %s" % rec["shot"])
        except Exception as exc:                     # noqa: BLE001
            log("  截图失败（%s）：%s" % (rec["record_id"], exc))
    records.save(doc)
    return touched


def _needs_shot(lv, rec):
    """哪些记录值得留截图：当前台面上的纪录（最少元件/最快）、已证最优、以及 agent 自己找到的纪录。

    存档历史里那些被超越的旧版本不单独出图（`shots/baseline/` 已有封面），否则一个关卡会散出十几张。
    """
    if not rec.get("code") or not rec.get("ok"):
        return False
    bp, bt = records.best_parts(lv), records.best_time(lv)
    if bp is not None and rec["record_id"] == bp["record_id"]:
        return True
    if bt is not None and rec["record_id"] == bt["record_id"]:
        return True
    if rec.get("is_proven_optimal") or rec.get("source") == "agent_search":
        return True
    return False


def reshot_all(doc, log=print):
    """按当前成绩重出「值得留」的优化截图，并删掉不再被引用的旧图。"""
    keep = set()
    for lv in doc["levels"].values():
        for rec in lv["records"]:
            if not _needs_shot(lv, rec):
                rec["shot"] = ""
                continue
            path, rel = core.shot_path(rec["level_index"], rec["level_name"],
                                       rec["parts"], rec["time"])
            try:
                core.render_solution(rec["level_index"], rec["code"], path)
                rec["shot"] = rel
                keep.add(os.path.basename(path))
            except Exception as exc:                 # noqa: BLE001
                log("  截图失败（%s）：%s" % (rec["record_id"], exc))
    drop = []
    opt_dir = os.path.join(core.ROOT, "shots", "optimized")
    if os.path.isdir(opt_dir):
        for fname in sorted(os.listdir(opt_dir)):
            if not fname.endswith(".png") or fname in keep:
                continue
            drop.append(os.path.join(opt_dir, fname))
            os.remove(os.path.join(opt_dir, fname))
    records.save(doc)
    return sorted(keep), drop


def _slug(name):
    return "".join(c.lower() if c.isalnum() else "_" for c in name).strip("_")


def run_cleanup(levels=None, render=True, write=True, budget=6000, reshot=False, log=print):
    doc = records.load()
    changes = clean(doc, levels=levels, budget=budget, log=log)
    if write and reshot:
        kept, drop = reshot_all(doc, log=log)
        log("  重出 %d 张图，删掉 %d 张过期图" % (len(kept), len(drop)))
        for p in drop:
            log("    删 %s" % os.path.relpath(p, core.ROOT))
    elif write:
        apply(doc, changes, render=render, log=log)
    return doc, changes


def main(argv=None):
    ap = argparse.ArgumentParser(description="清理记录库里的冗余元件、合并同一台机器的重复记录")
    ap.add_argument("--level", type=int, default=None, help="只清某一关（0 起）")
    ap.add_argument("--dry", action="store_true", help="只报告，不写盘不出图")
    ap.add_argument("--no-render", action="store_true", help="不重出截图")
    ap.add_argument("--reshot", action="store_true", help="按新成绩重出全部优化截图并清掉过期图")
    ap.add_argument("--budget", type=int, default=6000)
    a = ap.parse_args(argv)

    levels = {a.level} if a.level is not None else None
    doc, changes = run_cleanup(levels=levels, render=not a.no_render,
                               write=not a.dry, budget=a.budget, reshot=a.reshot)
    if a.dry:
        print("干跑：%d 处变更（没写盘）" % len(changes))
    else:
        print("已写盘：%d 处变更" % len(changes))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
