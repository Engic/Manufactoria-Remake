"""记录库自检：库里每条带机器码的解法都必须「零冗余元件」，成绩要和记录一致。

    python -m opt.selfcheck          # 全跑（慢，每条都要做一轮整盘试删）
    python -m opt.selfcheck --level 6

任何一条不满足都算失败，退出码 1。可以随时跑，不写盘。
"""

import argparse

from . import cleanup, core, records


def check(levels=None, log=print):
    doc = records.load()
    bad = []
    total = 0
    for name, lv in doc["levels"].items():
        idx = lv["level_index"]
        if levels and idx not in levels:
            continue
        for rec in lv["records"]:
            if not rec.get("code") or not rec.get("ok"):
                continue
            total += 1
            res = core.simulate(idx, rec["code"])
            free = res["ok"] and cleanup.is_redundancy_free(idx, rec["code"])
            why = ""
            if not res["ok"]:
                why = "复跑不通关：%s" % res.get("why", "")
            elif res["parts"] != rec["parts"] or res["time"] != rec["time"]:
                why = "成绩不符：实测 %s/%s，记录写 %s/%s" % (
                    res["parts"], res["time"], rec["parts"], rec["time"])
            elif not free:
                why = "还有能删掉的冗余元件"
            if why:
                bad.append((rec["record_id"], rec["level_name"], why))
                log("  !! %-12s %-20s %s" % (rec["record_id"], rec["level_name"], why))
    log("检查 %d 条记录，异常 %d 条" % (total, len(bad)))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description="记录库零冗余 / 成绩一致性自检")
    ap.add_argument("--level", type=int, default=None, help="只查某一关（0 起）")
    a = ap.parse_args(argv)
    bad = check({a.level} if a.level is not None else None)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
