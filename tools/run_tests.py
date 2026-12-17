"""
一键跑全部自动测试：

    .\.venv\Scripts\python.exe tools\run_tests.py

五套：selftest（语义/关卡数据）、uitest（界面链路）、regress（历史 bug 回归）、
playtest（实操脚本 + 乱点）、winv（Win+V 粘贴，真窗口）。任何一套红了就整体算红。
第六套 opttest（寻优包子结构/结构算子）跟前面几套一样挂在这里。

前四套用无头驱动；winv 要真窗口，所以跑它时把 SDL_VIDEODRIVER 摘掉
（CI 之类没有显示的环境里它会自己 SKIP，不算红）。opttest 是寻优包（opt/）的
子结构分类与结构算子用例，同样 headless。
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SUITES = ["selftest.py", "uitest.py", "regress.py", "playtest.py", "opttest.py", "winv.py"]
NEEDS_WINDOW = {"winv.py"}          # 这几套要真窗口，不能塞 dummy 驱动


def main():
    env = dict(os.environ)
    env.setdefault("SDL_VIDEODRIVER", "dummy")
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    bad = []
    for name in SUITES:
        print("\n" + "=" * 60 + "\n" + name + "\n" + "=" * 60)
        use = dict(env)
        if name in NEEDS_WINDOW:
            use.pop("SDL_VIDEODRIVER", None)
        rc = subprocess.call([sys.executable, os.path.join(HERE, name)], env=use)
        if rc != 0:
            bad.append(name)
    print("\n" + "=" * 60)
    for name in SUITES:
        print(("  OK   " if name not in bad else "  FAIL ") + name)
    if bad:
        print("\n有 %d 套没过：%s" % (len(bad), ", ".join(bad)))
        return 1
    print("\n全绿。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
