"""策略A 的提案入口：跑一段 Canvas 程序 → 引擎判定 → 可选写进 outbox。

用法：

    # 只评估，不入库（开发时最常用）
    python -m opt.propose --index 10 --src opt/proposals/lvl11_pingpong.py

    # 评估完，若真的通关且不劣于现纪录，写进 bridge 的 outbox 让常驻进程捡走
    python -m opt.propose --index 10 --src ... --submit <req_id>

`--index` 是 0 起的内部关卡序号，和 `opt/brain/inbox` 请求里的 `level_index` 同一口径
（显示用的「lvl N」是 index+1，两者差 1，早期版本就因为混用把 Milidogs 当成 Soldiers）。

设计原则（与仓库其它工具一致）：

* **引擎是唯一裁判**。这里不做任何"我觉得更快"的判断，只把 `core.simulate` 的
  结果原样摊开：通关与否、元件数、MALEVENENCE 总 tick、卡在哪。
* 提案失败也要留痕：`--lesson` 会把根因写进 `opt/lessons.json`，避免下一轮重犯。
* 不 import 游戏窗口；`opt.core` 自己会设 dummy 驱动。
"""

import argparse
import json
import os
import sys

from . import aibrain, core, lessons, records, sandbox  # noqa: E402


def evaluate(index, src, timeout=120, log=None):
    """跑一段 Canvas 程序，返回每台候选机器的成绩单。

    返回 `{"error": str|None, "notes": [...], "rows": [ {code, ok, parts, time, why, ascii} ]}`。
    """
    log = log or (lambda *a: None)
    codes, notes, err = sandbox.run_program(src, index, timeout=timeout)
    rows = []
    if err:
        log("  [propose] 程序本身没跑通：%s" % err)
        return {"error": err, "notes": notes, "rows": rows}
    for i, code in enumerate(codes):
        res = core.simulate(index, code, fast=True)
        cells = {}
        try:
            board = core.decode_solution(index, code)
            cells = {}
        except Exception:                                   # noqa: BLE001
            board = None
        row = {"idx": i, "code": code, "ok": bool(res.get("ok")),
               "parts": res.get("parts"), "time": res.get("time"),
               "why": res.get("why") or "", "ascii": ""}
        if board is not None:
            try:
                row["ascii"] = sandbox.render_ascii(
                    {c: (t.ident, t.save_facing() if hasattr(t, "save_facing") else 0)
                     for c, t in board.tiles.items()},
                    *core.bom(index))
            except Exception:                               # noqa: BLE001
                pass
        rows.append(row)
        log("  [propose] #%d %s 件 %s tick %s"
            % (i, res.get("parts"), res.get("time"),
               "通关" if res.get("ok") else ("不通关: " + (res.get("why") or "?"))))
    return {"error": None, "notes": notes, "rows": rows}


def best(rows):
    """通关候选里挑「先比元件、再比时间」最优的那台。"""
    ok = [r for r in rows if r.get("ok") and r.get("time") is not None]
    if not ok:
        return None
    return min(ok, key=lambda r: (r["parts"], r["time"]))


def record_best(index):
    """库里该关的最优（元件最少 / 时间最短各一台），用来判断提案值不值得交。"""
    lv = core.level_of(index)
    recs = [r for r in (records.load().get("levels", {}).get(lv.name, {}).get("records") or [])
            if r.get("ok")]
    if not recs:
        return {"parts": None, "time": None}
    return {"parts": min(r.get("parts") or 10 ** 9 for r in recs),
            "time": min(r.get("time") or 10 ** 12 for r in recs)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", type=int, required=True, help="关卡序号（0 起，和 opt/brain/inbox 的 level_index 一致）")
    ap.add_argument("--src", required=True, help="Canvas 程序文件（.py）")
    ap.add_argument("--submit", default="", help="写进 outbox 用的 req_id")
    ap.add_argument("--idea", default="")
    ap.add_argument("--why", default="")
    ap.add_argument("--lesson", default="", help="一句话根因，写进 lessons")
    args = ap.parse_args(argv)

    with open(args.src, "r", encoding="utf-8") as f:
        src = f.read()
    out = evaluate(args.index, src, log=print)
    if out["error"]:
        return 2
    b = best(out["rows"])
    cur = record_best(args.index)
    print("[propose] 最优候选：%s（现纪录 %s 件 / %s tick）" % (
        "%d 件 / %s tick" % (b["parts"], b["time"]) if b else "没有通关的",
        cur["parts"], cur["time"]))
    if b and b.get("ascii"):
        print(b["ascii"])

    if args.submit:
        if not b:
            print("[propose] 没有通关候选，不写 outbox")
            return 1
        payload = {"req_id": args.submit, "level_index": args.index,
                   "idea": args.idea, "why_better": args.why,
                   "programs": [src],
                   "verdict": {"parts": b["parts"], "time": b["time"]}}
        path = aibrain.submit(payload)
        print("[propose] 已写 outbox：%s" % os.path.relpath(path, core.ROOT))

    if args.lesson:
        lv = core.level_of(args.index)
        lessons.add(args.index, lv.name,
                    "ok" if b else "fail", cause=args.lesson,
                    evidence=("通关 %d 件 / %s tick" % (b["parts"], b["time"])) if b
                    else (out["rows"][-1].get("why") if out["rows"] else "程序没跑通"),
                    source="bridge")
        print("[propose] 已写 lessons")
    return 0 if b else 1


if __name__ == "__main__":
    sys.exit(main())
