"""把关卡数据从 Python 源码导成语言无关的 JSON。

     python tools/export_levels.py            # 写 core/data/levels/*.json
     python tools/export_levels.py --check    # 生成物与源码不一致就退出码 1

导出物是生成物：改关卡请改 manufactoria/levels/mainline.py 或 bonus.py，再重跑本脚本。
第一步只把"数据"搬出来；判定器还是 Python lambda，这里先记成占位引用
（`{"op": "ref", "impl": "python", "id": "lvl.N"}`），并把人读的语义留在 desc 里。
第二步把它们换成真 AST（见 PORTING.md §4.3），届时不改本脚本的导出结构，只改 ast 字段。
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from manufactoria.levels import LEVELS, MAIN_COUNT, CUSTOM_OFFSET      # noqa: E402
from manufactoria.levels.model import BASIC, COLOR, FULL, PROTO, WRITING  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "core", "data", "levels")
SPEC_VERSION = "0.1.0"

TOOL_NAME = {PROTO: "PROTO", BASIC: "BASIC", WRITING: "WRITING", COLOR: "COLOR", FULL: "FULL"}


def one(level):
    """一关 -> 语言无关的 dict。字段顺序固定，方便 diff。"""
    kind = "produce" if level.is_output else "accept"
    return {
        "index": level.index,
        "name": level.name,
        "parents": list(level.parents),
        "dim": level.dim,
        "tools": TOOL_NAME[level.tools],
        "mal_len": level.mal_len,
        "robot": level.robot,
        "binary": bool(level.binary),
        "malevo": level.malevo,
        "tests": list(level.tests),
        "desc": level.desc,
        "fluff": level.fluff,
        "judge": {
            "kind": kind,
            # 语义靠这张表的条款约束（core/spec/judges.md），这里先只标来源。
            "spec_ref": "JUDGE-REF",
            "ast": {"op": "ref", "impl": "python", "id": "lvl.%d" % (level.index + 1)},
        },
    }


def build():
    mainline = [one(lv) for lv in LEVELS if lv.index < MAIN_COUNT]
    bonus = [one(lv) for lv in LEVELS if lv.index >= MAIN_COUNT and lv.index < CUSTOM_OFFSET]
    head = {"format": 1, "spec_version": SPEC_VERSION,
            "source": "manufactoria/levels/{mainline,bonus}.py",
            "generated_by": "tools/export_levels.py"}
    return (dict(head, count=len(mainline), levels=mainline),
            dict(head, count=len(bonus), levels=bonus))


def dump(obj):
    return json.dumps(obj, indent=1, ensure_ascii=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="导出关卡数据")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args(argv)

    mainline, bonus = build()
    targets = [("mainline.json", dump(mainline)), ("bonus.json", dump(bonus))]
    os.makedirs(OUT_DIR, exist_ok=True)

    bad = 0
    for name, text in targets:
        path = os.path.join(OUT_DIR, name)
        if args.check:
            if not os.path.exists(path):
                print("缺 %s" % os.path.relpath(path, ROOT))
                bad += 1
                continue
            with open(path, "r", encoding="utf-8") as f:
                old = f.read().replace("\r\n", "\n")
            if old != text:
                print("%s 与源码不一致（改过关卡吗？重跑不带 --check 的版本）" % name)
                bad += 1
            else:
                print("%s 一致" % name)
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            print("写出 %s（%d 关，%d 字节）" % (os.path.relpath(path, ROOT),
                                            len(json.loads(text)["levels"]), len(text)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
