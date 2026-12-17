"""基线导入：把 Manufactoria-Save.json 里的成功解法合进版本库。

存档只读，绝不写回；`Manufactoria-Save.json` 本身也不进 git（见 .gitignore）。

三件事：
1. 逐关把历史里的每条机器码用本引擎复跑一遍，取元件数 / MALEVOLENCE 总 tick；
2. 存档里的 `parts` / `times` 是「历史最好成绩」，历史可能已被截断，所以两边对不上时
   额外补一条 `source="save_metadata"` 的成绩记录（只有成绩、没有机器码）作为守擂目标；
3. 生成 `solutions/baseline_solutions.py` 快照 + 写入记录库 + 关键基线截图。
"""

import json
import os

from . import core, prover, records

SAVE_PATH = core.SAVE_PATH
SHOT_DIR = os.path.join(core.ROOT, "shots", "baseline")


def _slug(name):
    keep = [c.lower() if c.isalnum() else "_" for c in name]
    return "".join(keep).strip("_")


def load_save():
    with open(SAVE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def import_baseline(render=True, verbose=True, write=True):
    """-> (doc, stats)。stats 里有每关的导入情况与存档自相矛盾的地方。"""
    save = load_save()
    doc = {"version": 1, "levels": {}}
    stats = {"levels": 0, "entries": 0, "ok": 0, "bad": [], "mismatch": [],
             "invalid_meta": [], "shots": 0}
    os.makedirs(SHOT_DIR, exist_ok=True)

    for lv in sorted(core.LEVELS, key=lambda l: l.index):
        entries = save.get("solutions", {}).get(lv.name) or []
        if not entries:
            continue
        stats["levels"] += 1
        nodes = []
        for raw in entries:
            code = raw.get("code") if isinstance(raw, dict) else raw
            saved_ok = bool(raw.get("ok", True)) if isinstance(raw, dict) else True
            if not code:
                continue
            stats["entries"] += 1
            res = core.simulate(lv.index, code)
            if not res["ok"]:
                stats["bad"].append({
                    "level": lv.name, "level_index": lv.index,
                    "saved_ok": saved_ok, "why": res["why"],
                    "parts": res["parts"], "code": core.share.code_of(code),
                })
                continue
            stats["ok"] += 1
            nodes.append({
                "code": core.dump_code(core.decode_code(core.share.code_of(code))),
                "parts": res["parts"], "time": res["time"],
            })

        # 同布局去重（存档可能存着串化次序不同的同一台机器）
        uniq = {}
        for n in nodes:
            uniq.setdefault(n["code"], n)
        nodes = list(uniq.values())

        if nodes:
            bp = min(nodes, key=lambda n: (n["parts"], n["time"]))
            bt = min(nodes, key=lambda n: (n["time"], n["parts"]))
            for node in nodes:
                tags, proof = prover.check_proven_optimal(
                    lv, node["parts"], node["time"])
                records.add(doc, lv.index, lv.name, node["code"],
                            node["parts"], node["time"], True, "save_history",
                            tags=tags, proof=proof,
                            comment="存档历史里的成功解法（本引擎复跑通过）")
            # 只想给两位「封面纪录」出图，别把几十张图塞进仓库
            for who, node in (("parts", bp), ("time", bt)):
                path = os.path.join(SHOT_DIR, "lvl%02d_%s_%s.png"
                                    % (lv.index + 1, _slug(lv.name), who))
                rel = os.path.relpath(path, core.ROOT).replace("\\", "/")
                hit = next((r for r in doc["levels"][lv.name]["records"]
                            if r["code"] == node["code"]), None)
                if hit and not hit.get("shot"):
                    hit["shot"] = rel
                    if render:
                        core.render_solution(lv.index, node["code"], path)
                        stats["shots"] += 1

        # 存档成绩 vs 历史里的最好成绩
        # 存档的 parts/times 也可能不可信：低于理论下界的成绩根本做不到（历史遗留 / 计时口径
        # 变过），1,000,000 则是 MALEVOLENCE 的耐心上限标记。这类一律不当守擂目标。
        saved_parts = save.get("parts", {}).get(lv.name)
        saved_time = save.get("times", {}).get(lv.name)
        parts_lb, time_lb, _info = prover.lower_bounds(lv)
        got_parts = min((n["parts"] for n in nodes), default=None)
        got_time = min((n["time"] for n in nodes), default=None)

        if saved_parts is not None and saved_parts < parts_lb:
            stats["invalid_meta"].append((lv.name, "parts", saved_parts, parts_lb))
            saved_parts = None
        if saved_time is not None and (saved_time < time_lb or saved_time >= core.TIMEOUT_TICKS):
            stats["invalid_meta"].append((lv.name, "time", saved_time, time_lb))
            saved_time = None

        if saved_parts is not None and (got_parts is None or saved_parts < got_parts):
            records.add(doc, lv.index, lv.name, "", saved_parts, None, True,
                        "save_metadata", tags=[],
                        comment="存档里的最少元件成绩，对应机器已不在历史里，作为守擂目标")
            stats["mismatch"].append((lv.name, "parts", saved_parts, got_parts))
        if saved_time is not None and (got_time is None or saved_time < got_time):
            records.add(doc, lv.index, lv.name, "", None, saved_time, True,
                        "save_metadata", tags=[],
                        comment="存档里的最快成绩，对应机器已不在历史里，作为守擂目标")
            stats["mismatch"].append((lv.name, "time", saved_time, got_time))

    if write:
        records.save(doc)
        _write_baseline_py(doc, save)
    if verbose:
        print("[baseline] 关卡 %d，历史条目 %d，复跑通过 %d，截图 %d"
              % (stats["levels"], stats["entries"], stats["ok"], stats["shots"]))
        for bad in stats["bad"]:
            print("  ! %s (lvl %d) 存档标通过但本引擎跑不过：%s"
                  % (bad["level"], bad["level_index"] + 1, bad["why"]))
        for name, kind, saved, got in stats["mismatch"]:
            print("  ~ %s 存档%s成绩 %s，历史里最好 %s（补一条守擂记录）"
                  % (name, "元件" if kind == "parts" else "时间", saved, got))
        for name, kind, saved, lb in stats["invalid_meta"]:
            print("  x %s 存档%s成绩 %s 低于/触碰理论下界 %s —— 当作无效，不当守擂目标"
                  % (name, "元件" if kind == "parts" else "时间", saved, lb))
    return doc, stats


def _write_baseline_py(doc, save):
    """生成 solutions/baseline_solutions.py：存档基线 + 存档成绩原值，一个可读快照。"""
    rows = []
    for lv in sorted(doc["levels"].values(), key=lambda d: d["level_index"]):
        rows.append({
            "level_index": lv["level_index"],
            "level_name": lv["level_name"],
            "dim": lv["dim"],
            "save_parts": save.get("parts", {}).get(lv["level_name"]),
            "save_time": save.get("times", {}).get(lv["level_name"]),
            "solutions": [
                {"record_id": r["record_id"], "code": r["code"], "parts": r["parts"],
                 "time": r["time"], "source": r["source"], "tags": r["tags"],
                 "proof": r["proof"]}
                for r in lv["records"] if r["ok"]
            ],
        })
    os.makedirs(records.SOLUTIONS_DIR, exist_ok=True)
    with open(records.BASELINE_PY, "w", encoding="utf-8") as f:
        f.write('"""存档基线：从 Manufactoria-Save.json 导入的全部成功解法。\n\n'
                "生成物（opt/baseline.py），别手改。存档文件本身不进 git，\n"
                "这份快照就是它的版本化替身；`save_parts` / `save_time` 是存档里\n"
                "记的最好成绩，`solutions` 是历史里还能跑通的机器。\n"
                '"""\n\n')
        f.write("baseline_records = %s\n" % json.dumps(rows, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="从 Manufactoria-Save.json 导入基线")
    ap.add_argument("--no-render", action="store_true", help="不出截图")
    a = ap.parse_args()
    import_baseline(render=not a.no_render)
