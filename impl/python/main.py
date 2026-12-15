"""Manufactoria 1.30l —— 官方 ActionScript 源码的 Python/pygame 高保真复刻。

用法：
    python main.py                 正常开局（先主菜单，选关卡）
    python main.py --level 6       直接进第 6 关（0 基，按官方关卡顺序）
    python main.py --scale 4       4 倍窗口（960x720 → 1280x960）
    python main.py --shot out.png  无头渲染一帧存图
    python main.py --code "c9:3f3;"  载入一段原版存档码
"""

import argparse
import os
import sys

# 契约层的 stdout 是纯 JSONL 协议，pygame 导入时那句欢迎语会污染管道
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


def _missing_pygame():
    print("没有找到 pygame（当前解释器：%s）" % sys.executable)
    print()
    print("本目录已经带了一个装好 pygame 的虚拟环境，用下面任一方式启动：")
    print("  1) 双击 run.cmd")
    print("  2) .venv\\Scripts\\python.exe main.py")
    print("  3) 自己装： python -m pip install pygame")
    raise SystemExit(1)


try:
    import pygame  # noqa: F401
except ModuleNotFoundError:
    _missing_pygame()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Manufactoria 1.30l Python port")
    ap.add_argument("--level", type=int, default=None, help="直接进入的关卡下标（0 基）")
    ap.add_argument("--scale", type=int, default=3, help="像素放大倍数，默认 3（960x720）")
    ap.add_argument("--code", default=None, help="载入原版存档码，如 c9:3f3;")
    ap.add_argument("--shot", default=None, help="渲染一帧到指定 png 后退出")
    ap.add_argument("--conformance-runner", action="store_true",
                    help="契约层运行器：读 stdin 的 JSONL 向量，写 stdout 的 JSONL 结果")
    args, unknown = ap.parse_known_args(argv)

    if args.conformance_runner:
        from manufactoria.conformance import main as runner_main
        return runner_main(unknown)

    if args.shot:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

    from manufactoria.game import Game

    game = Game(scale=args.scale, level=args.level, code=args.code)
    if args.shot:
        game.shot(args.shot)                 # 内部按屏幕分辨率补画文字层
        print("wrote", args.shot)
        return 0

    game.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
