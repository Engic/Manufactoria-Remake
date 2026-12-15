"""记录库：一关的记录都在这儿，谁是当前纪录保持者、谁被谁超越。

存三份，各管一件事：
    solutions/records.json        —— 唯一的事实来源（agent 只读写这个）
    solutions/baseline_solutions.py —— 开始时从存档导入的基线（生成物，留个可读快照）
    solutions/record_solutions.py   —— 记录库的 Python 镜像（生成物，方便 import）

一条记录长这样：

    record_id      唯一 id；基线 base_<关号>_<序号>，agent 找到的 opt_<关号>_<序号>
    level_index    关卡编号（0 起，跟 LEVELS 一致）
    level_name     关名
    code           机器码（裸码；为空表示只有成绩、机器已不在存档里）
    parts          元件数（Board.parts_used，和成功页 Total Parts 一致）
    time           MALEVOLENCE 总 tick（和成功页 TIME UNITS 一致）
    ok             本引擎复跑是否通关
    source         save_history | save_metadata | agent_search
    tags           ["min_component"] / ["fastest"] / 两者都有 —— 只在下界被证明时打
    is_proven_optimal  tags 非空
    proof          下界算式（人话）
    surpassed_record_id  这条超越了哪些旧记录（可以是多条：分别破元件和破时间）
    shot           截图相对项目根的路径
    comment        人话说明：为什么更快 / 更少元件
    created        ISO 时间
"""

import json
import os

from . import core

SOLUTIONS_DIR = os.path.join(core.ROOT, "solutions")
RECORDS_JSON = os.path.join(SOLUTIONS_DIR, "records.json")
BASELINE_PY = os.path.join(SOLUTIONS_DIR, "baseline_solutions.py")
RECORD_PY = os.path.join(SOLUTIONS_DIR, "record_solutions.py")


def load():
    if not os.path.exists(RECORDS_JSON):
        return {"version": 1, "levels": {}}
    with open(RECORDS_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def save(doc):
    os.makedirs(SOLUTIONS_DIR, exist_ok=True)
    doc["saved"] = _now()
    with open(RECORDS_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    _export_py(doc)
    return doc


def _now():
    import datetime

    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _export_py(doc):
    """记录库的 Python 镜像（只读视图，别手改）。"""
    rows = []
    for name, lv in doc["levels"].items():
        for rec in lv.get("records", []):
            rows.append(dict(rec))
    with open(RECORD_PY, "w", encoding="utf-8") as f:
        f.write("# 生成物：由 solutions/records.json 导出，别手改（agent 每次写入都会重写）\n")
        f.write("all_records = %s\n" % json.dumps(rows, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- 读写一条记录

def level_doc(doc, index, name=None):
    """取（没有就建）某一关的容器。"""
    name = name or core.level_of(index).name
    key = name
    if key not in doc["levels"]:
        doc["levels"][key] = {
            "level_index": index,
            "level_name": name,
            "dim": core.level_of(index).dim,
            "records": [],
        }
    return doc["levels"][key]


def _next_id(lv, prefix, index):
    """下一个 id 序号 = 现有最大序号 + 1。

    不能用 len(records)+1：清理/合并会删掉中间几条记录，按长度推进会撞 id。
    """
    top = 0
    for rec in lv["records"]:
        rid = rec.get("record_id") or ""
        parts = rid.rsplit("_", 1)
        if len(parts) == 2 and parts[0] == "%s_%d" % (prefix, index) and parts[1].isdigit():
            top = max(top, int(parts[1]))
    return "%s_%d_%d" % (prefix, index, top + 1)


def add(doc, index, name, code, parts, time_units, ok, source, tags=(),
        proof="", surpassed=(), comment="", shot="", extra=None):
    lv = level_doc(doc, index, name)
    rec = {
        "record_id": _next_id(lv, "base" if source.startswith("save") else "opt", index),
        "level_index": index,
        "level_name": name,
        "code": code or "",
        "parts": parts,
        "time": time_units,
        "ok": bool(ok),
        "source": source,
        "tags": list(tags),
        "is_proven_optimal": bool(tags),
        "proof": proof,
        "surpassed_record_id": list(surpassed),
        "comment": comment,
        "shot": shot,
        "created": _now(),
    }
    if extra:
        rec.update(extra)
    lv["records"].append(rec)
    return rec


# ---------------------------------------------------------------- 谁是纪录保持者

def _score_parts(rec):
    return (rec["parts"] if rec["parts"] is not None else 10 ** 9,
            rec["time"] if rec["time"] is not None else 10 ** 9)


def _score_time(rec):
    return (rec["time"] if rec["time"] is not None else 10 ** 9,
            rec["parts"] if rec["parts"] is not None else 10 ** 9)


def ok_records(lv):
    return [r for r in lv.get("records", []) if r.get("ok")]


def best_parts(lv):
    recs = ok_records(lv)
    return min(recs, key=_score_parts) if recs else None


def best_time(lv):
    recs = ok_records(lv)
    return min(recs, key=_score_time) if recs else None


def incumbents(doc, index):
    """当前两个纪录保持者：(最少元件那条, 最快那条)。"""
    lv = level_doc(doc, index)
    return best_parts(lv), best_time(lv)


def record_count(doc):
    return sum(len(lv.get("records", [])) for lv in doc["levels"].values())


def proven(doc):
    out = []
    for name, lv in doc["levels"].items():
        for rec in lv.get("records", []):
            if rec.get("is_proven_optimal"):
                out.append(rec)
    return out
