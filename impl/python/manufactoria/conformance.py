"""契约层运行器：把“一条测试向量”算成“一条实际结果”。

这是参考实现（Python）对 `core/conformance/protocol.md` 的实现，也是别的语言写
自己 runner 时的参照物。它不认识 UI，只碰数据：

- `engine`：给机器码 + 纸带输入，报“判定 / ticks / 输出纸带”
- `judges`：给关卡号 + 字符串，报“这一关是否接受 / 期望输出”
- `codec` ：给机器码，报规范化 dump；给分享串，报解析出的关卡号与机器码
- `save`  ：给一段存档 JSON，报读出来的解锁表 / 历史键序 / 设置上限

    python main.py --conformance-runner < vectors.jsonl
"""

import json
import os
import shutil
import sys
import tempfile

from .engine import run
from .levels import LEVELS
from .save import Save
from .share import make as share_make, parse as share_parse
from .tiles import Board

GROUPS = ("engine", "judges", "codec", "save")


# ---- 各组：向量 -> 实际结果 -------------------------------------------------

def do_engine(vec):
    board = Board(int(vec["board_dim"]))
    board.load(vec.get("board") or "")
    verdict, ticks, tape_out = run(board, vec.get("tape") or "", int(vec.get("limit", 100000)))
    return {"verdict": verdict, "ticks": ticks, "tape_out": tape_out}


def do_judges(vec):
    level = LEVELS[int(vec["level"])]
    s = vec.get("s") or ""
    if level.is_output:
        return {"accept": bool(level.verdict(s, True, "")), "out": level.expected(s)}
    return {"accept": bool(level.verdict(s, True, ""))}


def do_codec(vec):
    if "share" in vec:
        idx, code = share_parse(vec["share"])
        return {"level": idx, "code": code}
    if "make" in vec:
        return {"share": share_make(int(vec["make"]["level"]), vec["make"]["code"],
                                    vec["make"].get("ctm"))}
    board = Board(int(vec.get("dim", 9)))
    board.load(vec.get("code") or "")
    return {"dump": board.dump()}


def do_save(vec):
    tmp = tempfile.mkdtemp(prefix="manuf-savevec-")
    try:
        path = os.path.join(tmp, "Manufactoria-Save.json")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(vec.get("json") or {}, f, ensure_ascii=False)
        save = Save(path)
        return {
            "unlocked": list(save.unlocked),
            "solutions": list(save.solutions.keys()),
            "max_history": save.max_history,
            "scenes": list(save.scenes),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


HANDLERS = {"engine": do_engine, "judges": do_judges, "codec": do_codec, "save": do_save}


def compute(vec):
    """一条向量 -> 实际结果 dict。组名不认识就抛 KeyError。"""
    return HANDLERS[vec["group"]](vec)


def judge_one(vec):
    """-> (status, actual, detail)。status ∈ pass / fail / skip。"""
    try:
        actual = compute(vec)
    except KeyError as e:
        return "skip", {}, "本实现不支持这组或这个字段：%s" % e
    expect = vec.get("expect")
    if expect is None:
        return "pass", actual, ""
    if actual == expect:
        return "pass", actual, ""
    return "fail", actual, "期望 %s" % json.dumps(expect, ensure_ascii=False, sort_keys=True)


# ---- 协议外壳 --------------------------------------------------------------

def run_stream(stdin, stdout, only=None):
    """按 protocol.md 跑一遍：一行向量进，一行结果出。返回 fail 条数。"""
    fails = 0
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            vec = json.loads(line)
        except ValueError as e:
            stdout.write(json.dumps({"id": "?", "status": "fail", "detail": "解析失败：%s" % e},
                                    ensure_ascii=False) + "\n")
            fails += 1
            continue
        if only and vec.get("group") != only:
            continue
        status, actual, detail = judge_one(vec)
        out = {"id": vec.get("id", "?"), "group": vec.get("group", "?"),
               "status": status, "actual": actual}
        if detail:
            out["detail"] = detail
        if status == "fail":
            fails += 1
        stdout.write(json.dumps(out, ensure_ascii=False, sort_keys=True) + "\n")
        stdout.flush()
    return fails


def main(argv=None):
    """`main.py --conformance-runner [--only <组>]` 的入口。"""
    argv = list(sys.argv[1:] if argv is None else argv)
    only = None
    if "--only" in argv:
        only = argv[argv.index("--only") + 1]
    fails = run_stream(sys.stdin, sys.stdout, only)
    return 1 if fails else 0
