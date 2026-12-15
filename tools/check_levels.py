"""校验关卡数据（`core/data/levels/*.json`）。

第二步之后**数据是事实来源**，代码只是读者；所以这里不再「导出」，只做检查：
结构对不对、编号连不连、父关在不在、判定器 AST 认不认识、能不能真的算出结果。

    python tools/check_levels.py

退出码 0 = 数据可用；1 = 有问题（逐条打印）。
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

from manufactoria.levels import LEVELS, MAIN_COUNT, TOOLS, astjudge  # noqa: E402
from manufactoria.levels.malevolence import FILTERS                 # noqa: E402

DATA = os.path.join(ROOT, "core", "data", "levels")
DIMS = (5, 7, 9, 11, 13)
REQUIRED = ("index", "name", "parents", "dim", "tools", "mal_len", "robot",
            "binary", "malevo", "tests", "desc", "fluff", "judge")
PROBE = ["", "b", "r", "br", "brb", "bbrr", "bgb", "rrrrb", "bbbbbrrrrr"]


def problems():
    out = []
    recs = []
    for name in ("mainline.json", "bonus.json"):
        path = os.path.join(DATA, name)
        if not os.path.exists(path):
            out.append("缺文件 %s" % name)
            continue
        try:
            data = json.load(open(path, encoding="utf-8"))
        except ValueError as e:
            out.append("%s 不是合法 JSON：%s" % (name, e))
            continue
        for rec in data.get("levels", []):
            recs.append((name, rec))

    recs.sort(key=lambda kv: kv[1].get("index", -1))
    names = {}
    for pos, (fname, rec) in enumerate(recs):
        where = "%s 第 %d 条" % (fname, pos + 1)
        for key in REQUIRED:
            if key not in rec:
                out.append("%s 缺字段 %s" % (where, key))
        if rec.get("index") != pos:
            out.append("%s 的 index 是 %r，应为 %d（编号必须从 0 连续）"
                       % (where, rec.get("index"), pos))
        if fname == "mainline.json" and pos >= MAIN_COUNT:
            out.append("%s 主线里不该有第 %d 关（MAIN_COUNT=%d）"
                       % (where, pos + 1, MAIN_COUNT))
        if fname == "bonus.json" and pos < MAIN_COUNT:
            out.append("%s 隐藏关不该出现在第 %d 位" % (where, pos + 1))

        name = rec.get("name") or ""
        if not name:
            out.append("%s 名字为空" % where)
        elif name in names:
            out.append("%s 名字重复：%r" % (where, name))
        names[name] = pos

        if rec.get("dim") not in DIMS:
            out.append("%s 的 dim=%r 不在 %s 里" % (where, rec.get("dim"), list(DIMS)))
        if rec.get("tools") not in TOOLS:
            out.append("%s 的 tools=%r 不认识" % (where, rec.get("tools")))
        if rec.get("malevo") not in FILTERS:
            out.append("%s 的 malevo=%r 不认识" % (where, rec.get("malevo")))
        if not isinstance(rec.get("mal_len"), int) or rec.get("mal_len", 0) < 1:
            out.append("%s 的 mal_len 必须是 >=1 的整数" % where)
        if not isinstance(rec.get("binary"), bool):
            out.append("%s 的 binary 必须是布尔" % where)
        for t in rec.get("tests") or []:
            if any(c not in "brgy" for c in t):
                out.append("%s 的测试串 %r 含非法字符" % (where, t))

        judge = rec.get("judge") or {}
        kind = judge.get("kind")
        if kind not in ("accept", "output"):
            out.append("%s 的 judge.kind=%r 只能是 accept / output" % (where, kind))
        ast = judge.get("ast") or {}
        try:
            op = astjudge.validate(ast)
        except (ValueError, KeyError, TypeError) as e:
            out.append("%s 的 judge.ast 有问题：%s" % (where, e))
            continue
        family = "output" if op in astjudge.GEN_OPS else "accept"
        if kind in ("accept", "output") and kind != family:
            out.append("%s 的 judge.kind=%s 与 ast.op=%s 不匹配（op 属于 %s 类）"
                       % (where, kind, op, family))
        # 真跑一遍：不许抛异常，结果类型要对
        try:
            if family == "output":
                for s in PROBE:
                    if not isinstance(astjudge.generate(ast, s), str):
                        out.append("%s 的 ast 在 %r 上没返回字符串" % (where, s))
                        break
            else:
                for s in PROBE:
                    astjudge.condition(ast, s)
        except Exception as e:                      # noqa: BLE001
            out.append("%s 的 ast 跑不动：%r" % (where, e))

    # 父关必须存在。注意：**允许往后指**（原版就有：Soldiers! 依赖后面的 Androids!），
    # 那不是死锁，只是这一关要等后面某一关通关才解锁。
    for fname, rec in recs:
        for p in rec.get("parents") or []:
            if p not in names:
                out.append("第 %d 关 %r 的父关 %r 不存在" % (rec.get("index", -1) + 1,
                                                       rec.get("name"), p))

    # 再对一遍运行时读出来的东西
    if len(LEVELS) != len(recs):
        out.append("运行时读到 %d 关，数据里有 %d 条" % (len(LEVELS), len(recs)))
    for lv, (fname, rec) in zip(LEVELS, recs):
        if lv.name != rec.get("name"):
            out.append("第 %d 关名字对不上：%r vs %r"
                       % (lv.index + 1, lv.name, rec.get("name")))
        if lv.is_output != (rec.get("judge", {}).get("kind") == "output"):
            out.append("第 %d 关的判定类型对不上" % (lv.index + 1))
    return out


def main():
    bad = problems()
    for line in bad:
        print("  ✗ " + line)
    n_out = sum(1 for lv in LEVELS if lv.is_output)
    print("关卡 %d（主线 %d + 隐藏 %d），accept %d / output %d"
          % (len(LEVELS), MAIN_COUNT, len(LEVELS) - MAIN_COUNT,
             len(LEVELS) - n_out, n_out))
    if bad:
        print("有 %d 个问题" % len(bad))
        return 1
    print("数据检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
