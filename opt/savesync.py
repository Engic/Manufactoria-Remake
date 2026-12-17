"""存档增量同步：玩家在游戏里新存进存档的解法，每轮寻优前自动合入版本管理。

存档 `Manufactoria-Save.json` 本身只读、也不进 git（见 .gitignore）；这里只把它里面
**新出现**的成功解法搬进 `solutions/records.json`，之后照旧：删净冗余 → 出图 →
写站内通知 → 路径限定地 git 提交。

    python -m opt.savesync              # 合入 + 出图 + 通知 + 提交
    python -m opt.savesync --dry        # 只报告有哪些新的，不动任何文件
    python -m opt.savesync --no-commit
    python -m opt.savesync --reset-rejected   # 忘掉「跑不过」的黑名单重试一遍

判重口径：机器码先规范化（先 y 后 x 排序、丢坏块），再跟本关已有记录的 code 比。
存档的历史条数是滚动截断的，所以「新加入」严格按机器码判定，绝不用条数差。

三条硬规矩（和库里其它入口一致）：

* 进库的机器必须零冗余 —— 先 `cleanup.sweep` 删到删不动，再落库；
* 删净后如果和库里某台已经是同一台，就不再存一份（不允许冗余版和删净版并存）；
* 只是「额外多一台正确解法」不算破纪录，`surpassed_record_id` 留空，说明里写清楚。
"""

import argparse
import datetime
import json
import os

from . import baseline, cleanup, core, notify, prover, records

SEEN_PATH = os.path.join(core.OPT_DIR, "savesync_seen.json")
SAVE_TIME_CLIP = 1000000     # 原版游戏的时间上限：存档里这个值意味着「更慢，被截断」


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def norm(code):
    """机器码 -> 规范化字符串（排序、去坏块）。用于判「是不是同一台机器」。"""
    try:
        return core.dump_code(core.decode_code(core.share.code_of(code or "")))
    except Exception:                                # noqa: BLE001  坏码不算已知机器
        return ""


def _load_seen():
    try:
        with open(SEEN_PATH, "r", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        doc = {}
    doc.setdefault("rejected", {})
    return doc


def _save_seen(doc):
    os.makedirs(core.OPT_DIR, exist_ok=True)
    with open(SEEN_PATH, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)


def _known_codes(lv_doc):
    return {norm(r["code"]) for r in lv_doc.get("records", []) if r.get("code")}


def _comment(lv_name, res0, res, bp, bt, kinds):
    bits = ["你在游戏里新存进存档的解法（本引擎复跑通过）"]
    removed = (res0["parts"] or 0) - (res["parts"] or 0)
    if removed > 0:
        bits.append("已删净 %d 个冗余元件（%d→%d 元件）"
                    % (removed, res0["parts"], res["parts"]))
    else:
        bits.append("本身没有冗余元件")
    if "parts" in kinds and bp is not None:
        bits.append("元件 %s→%s，破了 %s" % (bp.get("parts"), res["parts"], bp["record_id"]))
    if "time" in kinds and bt is not None:
        bits.append("tick %s→%s，破了 %s" % (bt.get("time") or "无成绩", res["time"], bt["record_id"]))
    if not kinds:
        bits.append("成绩没超过现有纪录（最少元件 %s / 最快 %s），作为另一台正确解法保留"
                    % (bp.get("parts") if bp else "-", bt.get("time") if bt else "-"))
    return "；".join(bits) + "。"


def sync(doc, render=True, commit=True, dry=False, log=print, reset_rejected=False):
    """把存档里新出现的成功解法合入 doc（就地修改）。返回统计 dict。"""
    save = baseline.load_save()
    seen = _load_seen()
    rejected = {} if reset_rejected else seen["rejected"]

    stats = {"added": [], "dups": [], "bad": [], "meta": [], "known": 0, "paths": []}

    for lv in sorted(core.LEVELS, key=lambda l: l.index):
        entries = save.get("solutions", {}).get(lv.name) or []
        if not entries:
            continue
        lv_doc = records.level_doc(doc, lv.index)
        known = _known_codes(lv_doc)
        stats["known"] += len(known)

        for raw in entries:
            code = raw.get("code") if isinstance(raw, dict) else raw
            if not code:
                continue
            key = norm(code)
            if key and key in known:
                continue
            if key and key in rejected:
                continue
            res0 = core.simulate(lv.index, code)
            if not res0["ok"]:
                rejected[key] = {"level": lv.name, "why": res0["why"],
                                 "parts": res0["parts"], "seen": _now()}
                stats["bad"].append((lv.name, res0["why"]))
                log("  · %s 存档解法本引擎跑不过，跳过：%s" % (lv.name, res0["why"]))
                continue

            code2, res = cleanup.sweep(lv.index, code)   # 零冗余硬要求
            if not res["ok"]:
                code2, res = code, res0
            key2 = norm(code2)
            if key2 in known:
                stats["dups"].append((lv.name, res["parts"], res["time"]))
                log("  · %s 这台存档解法删净后与库里已有机器同机（%s 元件 / %s tick），不重复入库"
                    % (lv.name, res["parts"], res["time"]))
                known.add(key)
                continue

            bp, bt = records.incumbents(doc, lv.index)
            kinds = []
            # 守擂记录可能只有成绩没有机器码（time/parts 为 None），比较前先兜住
            if bp is None or bp.get("parts") is None or res["parts"] < bp["parts"]:
                kinds.append("parts")
            if bt is None or bt.get("time") is None or res["time"] < bt["time"]:
                kinds.append("time")
            surpassed = []
            if "parts" in kinds and bp is not None:
                surpassed.append(bp["record_id"])
            if "time" in kinds and bt is not None and bt["record_id"] not in surpassed:
                surpassed.append(bt["record_id"])

            tags, proof = prover.check_proven_optimal(lv, res["parts"], res["time"])
            comment = _comment(lv.name, res0, res, bp, bt, kinds)
            extra = None
            if kinds:
                extra = {"delta": {"prev_parts": bp.get("parts") if bp else None,
                                   "prev_time": bt.get("time") if bt else None,
                                   "kinds": kinds}}
            log("  + %s（lvl %d）存档新解法：%d 元件 / %d tick%s"
                % (lv.name, lv.index + 1, res["parts"], res["time"],
                   "（破了 " + "+".join(kinds) + "）" if kinds else "（不破纪录）"))
            if dry:
                stats["added"].append((lv.name, res["parts"], res["time"], kinds))
                known.update(k for k in (key, key2) if k)
                continue

            rec = records.add(doc, lv.index, lv.name, code2, res["parts"], res["time"],
                              True, "save_history", tags=tags, proof=proof,
                              surpassed=surpassed, comment=comment, shot="",
                              extra=extra)
            if render:
                path, rel = core.shot_path(lv.index, lv.name, rec["parts"], rec["time"],
                                           rec["record_id"])
                try:
                    core.render_solution(lv.index, code2, path)
                    rec["shot"] = rel
                except Exception as exc:             # noqa: BLE001  出图失败不影响记录
                    log("  截图失败：%s" % exc)
                if rec.get("shot"):
                    stats["paths"].append(os.path.join(core.ROOT, rec["shot"]))
            stats["added"].append((lv.name, rec["parts"], rec["time"], kinds))

            if kinds:        # 只有真破了纪录才进通知流，额外解法只留日志/报告
                notify.log({
                    "ts": rec["created"], "record_id": rec["record_id"],
                    "level_index": lv.index, "level_name": lv.name,
                    "kinds": list(kinds), "parts": rec["parts"], "time": rec["time"],
                    "prev_parts": bp.get("parts") if bp else None,
                    "prev_time": bt.get("time") if bt else None,
                    "tags": rec["tags"], "proof": rec["proof"],
                    "comment": comment, "shot": rec["shot"],
                    "surpassed": surpassed, "source": "save_sync",
                })
            known.update(k for k in (key, key2) if k)

        # 存档成绩表（parts / times）也要跟：玩家可能刷了成绩而机器被滚动历史挤掉了
        if not dry:
            stats["meta"] += _sync_metadata(doc, lv, save, log)

    seen["rejected"] = rejected
    if not dry:
        seen["last"] = _now()
        _save_seen(seen)
        if stats["added"] or stats["meta"]:
            records.save(doc)
            from .agent import write_report
            write_report(doc)
            if commit:
                _commit(doc, stats, log)
    return stats


def _sync_metadata(doc, lv, save, log):
    """存档的「历史最好成绩」比库里现有纪录还狠、但机器已不在 ⇒ 补一条守擂记录。"""
    out = []
    parts_lb, time_lb, _info = prover.lower_bounds(lv)
    bp, bt = records.incumbents(doc, lv.index)
    saved_parts = save.get("parts", {}).get(lv.name)
    saved_time = save.get("times", {}).get(lv.name)

    if saved_parts is not None and saved_parts >= parts_lb and \
            (bp is None or bp.get("parts") is None or saved_parts < bp["parts"]):
        rec = records.add(doc, lv.index, lv.name, "", saved_parts, None, True,
                          "save_metadata", tags=[],
                          comment="存档里的最少元件成绩刷新了（%s→%s），但对应机器已不在存档历史里"
                                  % (bp["parts"] if bp else "-", saved_parts))
        out.append((lv.name, "parts", saved_parts))
        log("  + %s 存档元件成绩 %s（机器已不在历史），补一条守擂记录 %s"
            % (lv.name, saved_parts, rec["record_id"]))

    if saved_time == SAVE_TIME_CLIP:
        # 原版游戏的成绩上限就是 1e6：存档里写 1000000 = 「当时比这更慢，被截断了」，
        # 不是真实成绩。用它当守擂线会永远打不破（新的真实成绩 1.6e6 反而输给它），
        # 所以我们宁愿当「未知」，让历史里的机器去提供真实 tick。
        log("  · %s 存档时间 1000000 是被原版上限截断的值，按未知处理" % lv.name)
        saved_time = None
    if saved_time is not None and time_lb <= saved_time < core.TIMEOUT_TICKS and \
            (bt is None or bt.get("time") is None or saved_time < bt["time"]):
        rec = records.add(doc, lv.index, lv.name, "", None, saved_time, True,
                          "save_metadata", tags=[],
                          comment="存档里的最快成绩刷新了（%s→%s tick），但对应机器已不在存档历史里"
                                  % (bt["time"] if bt else "-", saved_time))
        out.append((lv.name, "time", saved_time))
        log("  + %s 存档时间成绩 %s tick（机器已不在历史），补一条守擂记录 %s"
            % (lv.name, saved_time, rec["record_id"]))
    return out


def _commit(doc, stats, log):
    from .agent import REPORT_PATH, git_commit

    paths = [records.RECORDS_JSON, records.RECORD_PY, REPORT_PATH] + stats["paths"]
    head = "，".join("%s %sp/%st" % (n, p, t) for n, p, t, _k in stats["added"]) or "守擂记录"
    ok, msg = git_commit(sorted(set(paths)),
                         "opt: 合入存档新解法（%d 条：%s）" % (len(stats["added"]), head))
    if not ok:
        log("  提交失败：%s" % (msg.splitlines() or [""])[-1])


def main(argv=None):
    ap = argparse.ArgumentParser(description="把存档里新出现的解法合入记录库")
    ap.add_argument("--dry", action="store_true", help="只报告，不动文件")
    ap.add_argument("--no-render", action="store_true", help="不出截图")
    ap.add_argument("--no-commit", action="store_true", help="不自动 git 提交")
    ap.add_argument("--reset-rejected", action="store_true", help="忘掉跑不过的黑名单")
    a = ap.parse_args(argv)

    doc = records.load()
    if not doc["levels"]:
        print("[save] 记录库是空的，先导入基线")
        doc, _ = baseline.import_baseline(render=not a.no_render)
    st = sync(doc, render=not a.no_render, commit=not a.no_commit, dry=a.dry,
              reset_rejected=a.reset_rejected)
    print("[save] 新增 %d 条，同机跳过 %d 条，跑不过 %d 条，守擂记录 %d 条"
          % (len(st["added"]), len(st["dups"]), len(st["bad"]), len(st["meta"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
