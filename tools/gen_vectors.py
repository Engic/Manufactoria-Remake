"""生成黄金向量：把参考实现的行为固化成 JSONL，供其它语言实现对照。

    python tools/gen_vectors.py             # 重新生成 core/conformance/vectors/*
    python tools/gen_vectors.py --check     # 与现有向量不一致就退出码 1
    python tools/gen_vectors.py --update    # 语义有意变更后更新，请一定看 diff

四组：

- engine：随机 + 手写盘面 × 纸带 → (判定, ticks, 输出串)
- judges：31 关 × 穷举短串 + 抽样长串 → (是否接受, 期望输出)
- codec ：机器码往返、分享串拼装与解析
- save  ：几种存档（含坏值）→ 读出来的解锁表 / 历史键序 / 设置上限

生成必须确定性：随机数固定种子，排序固定，别依赖 dict 迭代顺序。
"""

import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

from manufactoria import conformance as C          # noqa: E402
from manufactoria.levels import LEVELS             # noqa: E402
from manufactoria.share import make as share_make  # noqa: E402
from manufactoria.tiles import FACTORY, Board      # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "core", "conformance", "vectors")
SPEC_VERSION = "0.1.0"
SEED = 20261215

TAPES = ["", "b", "br", "brbrb", "bbbbr", "rgby", "bbbbbbbbbb"]


def cells_of(board):
    return [(x, y) for y in range(board.y0, board.y0 + board.dim)
            for x in range(board.x0, board.x0 + board.dim)]


def random_board(rng, dim, fill):
    """在盘面里随机摆 fill 个元件（不碰出入口，重复位置跳过）。"""
    board = Board(dim)
    idents = sorted(FACTORY)
    spots = cells_of(board)
    rng.shuffle(spots)
    placed = 0
    for x, y in spots:
        if placed >= fill:
            break
        if board.get(x, y) is not None:
            continue
        ident = rng.choice(idents)
        board.put(x, y, FACTORY[ident](rng.randint(0, 3)))
        placed += 1
    return board


def engine_vectors():
    rng = random.Random(SEED)
    out = []
    n = 0
    # ① 空盘面：一步就出界，判定与 ticks 都要能被别的实现复现
    for dim in (5, 7, 9, 11, 13):
        n += 1
        out.append({"id": "ENG-%04d" % n, "group": "engine", "board_dim": dim,
                    "board": "", "tape": "brb", "limit": 1000})
    # ② 随机盘面：覆盖率主要靠这一批
    for dim in (5, 7, 9):
        for k in range(6):
            board = random_board(rng, dim, fill=3 + 2 * k)
            code = board.dump()
            for tape in TAPES[:1 + k % 4]:
                n += 1
                out.append({"id": "ENG-%04d" % n, "group": "engine", "board_dim": dim,
                            "board": code, "tape": tape, "limit": 20000})
    return out


def level_alphabet(level):
    symbols = set("br")
    for s in level.tests:
        symbols |= set(s)
    return "".join(sorted(symbols))


def short_strings(alpha, max_len):
    acc = [""]
    out = []
    for _ in range(max_len):
        acc = [head + ch for head in acc for ch in alpha]
        out.extend(acc)
    return out


def judge_vectors():
    out = []
    n = 0
    for level in LEVELS:
        alpha = level_alphabet(level)
        rng = random.Random(SEED + level.index)
        strings = []
        # 关卡自己的固定测试串（原版就是这些）
        strings.extend(level.tests)
        # 穷举：字母表小就多走几层
        strings.extend(short_strings(alpha, 4 if len(alpha) <= 2 else 3))
        # 抽样长串（覆盖长度、成对/回文这类结构）
        for _ in range(24):
            ln = rng.randint(4, 12)
            strings.append("".join(rng.choice(alpha) for _ in range(ln)))
        # 结构化补充：全同、回文、前后半相同、带分隔符
        strings.extend(["b" * k for k in range(1, 7)])
        strings.extend(["r" * k for k in range(1, 7)])
        strings.extend(["b" * k + "r" * k for k in range(1, 5)])
        strings.extend(["br" * k for k in range(1, 5)])
        if "g" in alpha:
            strings.extend(["bgb", "bbgbb", "bbrgbr", "brgbr", "gb", "bg"])
        for s in dict.fromkeys(strings):          # 去重且保序
            n += 1
            out.append({"id": "JUDGE-%04d" % n, "group": "judges",
                        "level": level.index, "s": s})
    return out


def codec_vectors():
    rng = random.Random(SEED + 1)
    out = []
    n = 0
    for dim in (5, 7, 9, 11, 13):
        board = random_board(rng, dim, fill=8)
        code = board.dump()
        n += 1
        out.append({"id": "CODEC-%04d" % n, "group": "codec", "dim": dim, "code": code})
    # 越界 / 出入口 / 脏片段：解析器要跟原版一样丢弃，而不是报错
    for dim, code in ((5, "c0:0f0;"), (5, "c1:2f3;"), (9, "c99:99f1;"),
                      (9, "c12:6f3;c12:6f0;"), (7, "zz:1f1;"), (7, "c1:2;")):
        n += 1
        out.append({"id": "CODEC-%04d" % n, "group": "codec", "dim": dim, "code": code})
    # 分享串：解析（带 / 不带 lvl、缺分号、带空白、带 ctm）与拼装
    for share in ("?lvl=8&code=c12:6f3;", "code=c1:2f3;", "?lvl=1&code=",
                  "  ?lvl=31&code=c3:4f0;  ", "?lvl=2&code=c1:1f1;&ctm=name;desc;",
                  "c9:3f3", ""):
        n += 1
        out.append({"id": "CODEC-%04d" % n, "group": "codec", "share": share})
    for idx, code in ((0, "c1:1f2;"), (7, "c9:3f3;"), (30, "")):
        n += 1
        out.append({"id": "CODEC-%04d" % n, "group": "codec",
                    "make": {"level": idx, "code": code}})
    n += 1
    out.append({"id": "CODEC-%04d" % n, "group": "codec",
                "make": {"level": 3, "code": "c2:2f1;", "ctm": "My;Level;"}})
    return out


def save_vectors():
    base = {"unlocked": {"Robotoast!": 2, "Robocoffee!": 1},
            "times": {"Robotoast!": 120}, "parts": {"Robotoast!": 5},
            "solutions": {"Robotoast!": [{"code": "?lvl=1&code=c9:3f3;", "ok": True}],
                          "不存在的关": [{"code": "?lvl=99&code=c1:1f1;", "ok": True}]},
            "scenes": [True, False, False, False, False, False],
            "custom": [], "settings": {"max_history": 2}}
    cases = [
        {},
        base,
        dict(base, settings={"max_history": 0}),
        dict(base, settings={"max_history": "abc"}),
    ]
    return [{"id": "SAVE-%04d" % (i + 1), "group": "save", "json": case}
            for i, case in enumerate(cases)]


GROUPS = {"engine": engine_vectors, "judges": judge_vectors,
          "codec": codec_vectors, "save": save_vectors}


def fill_expect(vectors):
    """用参考实现算出 expect，并丢掉算不出来的（算不出来说明向量本身写错了）。"""
    kept = []
    for vec in vectors:
        try:
            vec["expect"] = C.compute(vec)
        except Exception as e:                     # noqa: BLE001
            print("跳过坏向量 %s：%s" % (vec.get("id"), e))
            continue
        kept.append(vec)
    return kept


def build():
    data = {}
    for name, fn in GROUPS.items():
        data[name] = fill_expect(fn())
    return data


def dump_group(vectors):
    return "".join(json.dumps(v, ensure_ascii=False, sort_keys=True) + "\n" for v in vectors)


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成黄金向量")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    ap.add_argument("--update", action="store_true", help="同写入（语义变更后更新），提示看 diff")
    args = ap.parse_args(argv)

    data = build()
    os.makedirs(OUT_DIR, exist_ok=True)
    bad = 0
    manifest = {"format": 1, "spec_version": SPEC_VERSION,
                "generated_by": "tools/gen_vectors.py", "seed": SEED, "groups": {}}

    for name in sorted(data):
        vectors = data[name]
        text = dump_group(vectors)
        path = os.path.join(OUT_DIR, "%s@%s.jsonl" % (name, SPEC_VERSION))
        manifest["groups"][name] = {"file": os.path.basename(path), "count": len(vectors)}

        if args.check:
            if not os.path.exists(path):
                print("缺 %s" % os.path.basename(path))
                bad += 1
                continue
            with open(path, "r", encoding="utf-8") as f:
                old = f.read().replace("\r\n", "\n")
            if old != text:
                print("%s 与参考实现不一致（行为变了？看 diff）" % os.path.basename(path))
                bad += 1
            else:
                print("%s 一致（%d 条）" % (os.path.basename(path), len(vectors)))
            continue

        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("写出 %s（%d 条）" % (os.path.basename(path), len(vectors)))

    mpath = os.path.join(OUT_DIR, "manifest.json")
    mtext = json.dumps(manifest, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    if args.check:
        if not os.path.exists(mpath):
            print("缺 manifest.json")
            return 1
        with open(mpath, "r", encoding="utf-8") as f:
            if f.read().replace("\r\n", "\n") != mtext:
                print("manifest.json 不一致")
                bad += 1
    else:
        with open(mpath, "w", encoding="utf-8", newline="\n") as f:
            f.write(mtext)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
