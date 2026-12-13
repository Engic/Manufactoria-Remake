"""
一键跑全部自动测试：

    .\.venv\Scripts\python.exe tools\run_tests.py

四套：selftest（语义/关卡数据）、uitest（界面链路）、regress（历史 bug 回归）、
playtest（实操脚本 + 乱点）。任何一套红了就整体算红。
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SUITES = ["selftest.py", "uitest.py", "regress.py", "playtest.py"]


def main():
    env = dict(os.environ)
    env.setdefault("SDL_VIDEODRIVER", "dummy")
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    bad = []
    for name in SUITES:
        print("\n" + "=" * 60 + "\n" + name + "\n" + "=" * 60)
        rc = subprocess.call([sys.executable, os.path.join(HERE, name)], env=env)
        if rc != 0:
            bad.append(name)
    print("\n" + "=" * 60)
    for name in SUITES:
        print(("  OK   " if name not in bad else "  FAIL ") + name)
    if bad:
        print("\n有 %d 套没过：%s" % (len(bad), ", ".join(bad)))
        return 1
    print("\n四套全绿。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
