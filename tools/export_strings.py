"""把用户可见的英文字符串抽成语言无关的键值表。

    python tools/export_strings.py            # 写 core/data/strings/en.json
    python tools/export_strings.py --check    # 与源码不一致就退出码 1

两类来源：

1. `lvl.<n>.*`：关卡名 / 说明 / 俏皮话，来自关卡数据，编号用 **1 基**（和分享串一致）。
2. `ui.<模块>.<序号>`：源码里交给 ui.text / ui.centered / ui.text_block* 的字符串字面量，
   按出现顺序编号。这类键是**机械生成**的，可读性一般，但保证"没有漏网的界面文案"；
   第二步会按屏重命名成 `ui.board.parts` 这种可读键（见 PORTING.md §4.2）。

f-string / 拼接串抽不出静态字面量，只统计条数并在末尾报告，不写进表里。
"""

import argparse
import ast
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

from manufactoria.levels import LEVELS            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "impl", "python", "manufactoria")   # 包根（扫描界面文案）
OUT = os.path.join(ROOT, "core", "data", "strings", "en.json")
SPEC_VERSION = "0.1.0"

# 这些函数第二个及之后的参数是坐标/字号/颜色，只看字符串实参即可
TEXT_FUNCS = {"text", "centered", "text_block", "text_block_fit", "wrap", "text_w"}


def is_ui_attr(node):
    """ui.text(...) / D.text(...) 这种调用。"""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr in TEXT_FUNCS
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in ("ui", "D"))


def module_key(path):
    rel = os.path.relpath(path, PKG).replace(os.sep, "/")
    return rel[:-3].replace("/", ".")


def scan_ui():
    """-> (entries: {键: 文本}, dynamic: 动态串条数)"""
    entries, dynamic = {}, 0
    for dirpath, dirnames, filenames in os.walk(PKG):
        dirnames.sort()
        for name in sorted(filenames):
            if not name.endswith(".py"):
                continue
            path = os.path.join(dirpath, name)
            with open(path, "r", encoding="utf-8") as f:
                src = f.read()
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            hits = []
            for node in ast.walk(tree):
                if not is_ui_attr(node):
                    continue
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        hits.append((node.lineno, node.col_offset, arg.value))
                        break
                    if isinstance(arg, ast.JoinedStr):
                        dynamic += 1
                        break
            for i, (_line, _col, text) in enumerate(sorted(hits)):
                if not text:
                    continue
                entries["ui.%s.%d" % (module_key(path), i)] = text
    return entries, dynamic


def build():
    strings = {}
    for lv in LEVELS:
        n = lv.index + 1
        strings["lvl.%d.name" % n] = lv.name
        strings["lvl.%d.desc" % n] = lv.desc
        strings["lvl.%d.fluff" % n] = lv.fluff
    ui, dynamic = scan_ui()
    strings.update(ui)
    return {
        "format": 1,
        "spec_version": SPEC_VERSION,
        "generated_by": "tools/export_strings.py",
        "note": "ui.* 键是机械生成（模块.出现序号）；第二步改可读键",
        "count": len(strings),
        "strings": dict(sorted(strings.items())),
    }, dynamic


def dump(obj):
    return json.dumps(obj, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="导出用户可见字符串")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args(argv)

    data, dynamic = build()
    text = dump(data)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)

    if args.check:
        if not os.path.exists(OUT):
            print("缺 core/data/strings/en.json")
            return 1
        with open(OUT, "r", encoding="utf-8") as f:
            old = f.read().replace("\r\n", "\n")
        if old == text:
            print("字符串表一致：%d 条（其中动态串 %d 条未入表）" % (data["count"], dynamic))
            return 0
        try:
            prev = json.loads(old).get("strings", {})
        except ValueError:
            prev = {}
        cur = data["strings"]
        for k in sorted(set(prev) | set(cur)):
            if prev.get(k) != cur.get(k):
                print("  变化 %s: %r -> %r" % (k, prev.get(k), cur.get(k)))
        return 1

    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("写出 %s：%d 条（关卡 %d + 界面 %d；动态串跳过 %d）"
          % (os.path.relpath(OUT, ROOT), data["count"], len(LEVELS) * 3,
             data["count"] - len(LEVELS) * 3, dynamic))
    return 0


if __name__ == "__main__":
    sys.exit(main())
