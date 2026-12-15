"""跑一遍黄金向量，确认参考实现与向量一致。

    python tools/verify_vectors.py              # 进程内比（快，覆盖四组）
    python tools/verify_vectors.py --via-runner # 走 main.py --conformance-runner 的
                                                # stdin/stdout 协议（模拟别的语言接入）

向量是产品资产：`gen_vectors.py --check` 管"向量没漂"，本脚本管"实现没漂"。
两者都要绿，契约才成立。
"""

import argparse
import glob
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

from manufactoria import conformance as C      # noqa: E402

VEC_DIR = os.path.join(ROOT, "core", "conformance", "vectors")


def load():
    """-> [(文件名, [向量])]，按文件名排序。"""
    groups = []
    for path in sorted(glob.glob(os.path.join(VEC_DIR, "*.jsonl"))):
        with open(path, "r", encoding="utf-8") as f:
            vecs = [json.loads(line) for line in f if line.strip()]
        groups.append((os.path.basename(path), vecs))
    return groups


def run_in_process(groups):
    total = fails = 0
    for name, vecs in groups:
        bad = []
        for vec in vecs:
            status, actual, detail = C.judge_one(vec)
            total += 1
            if status == "fail":
                fails += 1
                if len(bad) < 5:
                    bad.append("%s: %s（实际 %s）" % (vec.get("id"), detail, actual))
        print("%-28s %5d 条  %s" % (name, len(vecs), "OK" if not bad else "FAIL"))
        for line in bad:
            print("    " + line)
    return total, fails


def run_via_runner(groups):
    lines = []
    for _name, vecs in groups:
        lines.extend(json.dumps(v, ensure_ascii=False, sort_keys=True) for v in vecs)
    proc = subprocess.run([sys.executable, os.path.join(ROOT, "impl", "python", "main.py"),
                           "--conformance-runner"],
                          input="\n".join(lines) + "\n", capture_output=True, text=True,
                          cwd=ROOT, env=dict(os.environ, SDL_VIDEODRIVER="dummy"))
    results = [json.loads(x) for x in proc.stdout.splitlines() if x.strip()]
    fails = 0
    counts = {}
    for res in results:
        counts[res.get("group", "?")] = counts.get(res.get("group", "?"), 0) + 1
        if res.get("status") != "pass":
            fails += 1
            if fails <= 5:
                print("    %s: %s %s" % (res.get("id"), res.get("status"), res.get("detail", "")))
    for group in sorted(counts):
        print("%-12s %5d 条" % (group, counts[group]))
    big = results and len(results) > 0
    if not big:
        print("runner 没输出，stderr：\n" + proc.stderr[-800:])
        return len(lines), len(lines)
    return len(lines), fails


def main(argv=None):
    ap = argparse.ArgumentParser(description="校验黄金向量")
    ap.add_argument("--via-runner", action="store_true", help="走 stdin/stdout 协议")
    args = ap.parse_args(argv)

    groups = load()
    if not groups:
        print("core/conformance/vectors 里没有 .jsonl，先跑 tools/gen_vectors.py")
        return 1

    if args.via_runner:
        total, fails = run_via_runner(groups)
    else:
        total, fails = run_in_process(groups)

    print("")
    if fails:
        print("有 %d / %d 条向量不一致" % (fails, total))
        return 1
    print("全部一致：%d 条向量" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
