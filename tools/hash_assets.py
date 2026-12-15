"""素材指纹：给 core/assets/ 与 core/pack/ 里每个文件算 sha256，写 core/assets.lock.json。

用途：任何实现（Python / C++ / Rust / Haskell）都该吃同一批图、同一批音、
同一批字体。这个文件是"美术事实"的唯一凭据 —— 谁偷偷换了一张图，`--check` 立刻红。

    python tools/hash_assets.py            # 重新生成 core/assets.lock.json
    python tools/hash_assets.py --check    # 只校验，与现有文件不一致就退出码 1

锁定文件本身是生成物，不手改。素材增删要连着跑一遍生成，并把 diff 一起提交。
"""

import argparse
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = os.path.join(ROOT, "core", "assets.lock.json")
ROOTS = ("core/assets", "core/pack")
SKIP_NAMES = {".DS_Store", "Thumbs.db"}


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect():
    """-> {"files": {相对路径: [sha256, 字节数]}, "summary": {根: {...}}}"""
    files, summary = {}, {}
    for root in ROOTS:
        base = os.path.join(ROOT, root)
        n = total = 0
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames.sort()
            for name in sorted(filenames):
                if name in SKIP_NAMES:
                    continue
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
                size = os.path.getsize(full)
                files[rel] = [sha256_of(full), size]
                n += 1
                total += size
        summary[root] = {"files": n, "bytes": total}
    return files, summary


def build():
    files, summary = collect()
    return {
        "format": 1,
        "generated_by": "tools/hash_assets.py",
        "roots": list(ROOTS),
        "summary": summary,
        "files": dict(sorted(files.items())),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="素材指纹生成 / 校验")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args(argv)

    data = build()
    text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"

    if args.check:
        if not os.path.exists(LOCK):
            print("缺 core/assets.lock.json，先跑一次不带 --check 的版本")
            return 1
        with open(LOCK, "r", encoding="utf-8") as f:
            old = f.read()
        if old.replace("\r\n", "\n") != text:
            print("素材指纹与 core/assets.lock.json 不一致：")
            try:
                prev = json.loads(old)
            except ValueError:
                prev = {}
            a = prev.get("files", {})
            b = data["files"]
            for k in sorted(set(a) | set(b)):
                if a.get(k) != b.get(k):
                    state = "新增" if k not in a else ("删除" if k not in b else "改动")
                    print("  %s %s" % (state, k))
            return 1
        print("素材指纹一致：%d 个文件（core/assets %d + core/pack %d）"
              % (len(data["files"]),
                 data["summary"]["core/assets"]["files"],
                 data["summary"]["core/pack"]["files"]))
        return 0

    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    with open(LOCK, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("写出 %s：%d 个文件，%d 字节"
          % (os.path.relpath(LOCK, ROOT), len(data["files"]),
             sum(v["bytes"] for v in data["summary"].values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
