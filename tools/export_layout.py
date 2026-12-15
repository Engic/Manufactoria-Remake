"""把六个界面的"骨架"量出来，写成 core/data/layout.json（视觉契约的可测部分）。

    python tools/export_layout.py            # 重新测量并写文件
    python tools/export_layout.py --check    # 与现有文件不一致（超出容差）就退出码 1

量的是三样东西，都是**从参考实现真渲染出来的像素**算的，不是手填的：

- `ink`：非黑像素的包围盒 —— 这一屏的内容大致占了多大一块
- `bright`：亮像素（近似文字/高光）的包围盒 —— 文字大致堆在哪儿
- `palette`：出现最多的 6 个颜色

这三样合起来足够回答"看上去基本一样吗"：内容区域、文字区域、配色都不跑偏。
逐元素的精确坐标留给第二步的 `LAYOUT-2`（那时才会给每个控件起名字）。
"""

import argparse
import json
import os
import sys
import tempfile

import pygame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

from manufactoria.game import Game                       # noqa: E402
from manufactoria import ui                              # noqa: E402
from manufactoria.ui import canvas as canvas_mod         # noqa: E402
from manufactoria.save import Save                        # noqa: E402
from manufactoria.levels import LEVELS                    # noqa: E402
from manufactoria.states import (HelpState, LevelEditState, LevelSelectState,  # noqa: E402
                                 MenuState, SaveLoadState)

OUT = os.path.join(ROOT, "core", "data", "layout.json")
SPEC_VERSION = "0.1.0"
SCALE = 3
TOLERANCE_PX = 4          # 逻辑像素；RENDER-1.3
PALETTE_SIZE = 6
GRID_COLS, GRID_ROWS = 8, 6      # 文字分布指纹：8x6 格，每格亮像素占比（千分比）
GRID_TOLERANCE = 60             # 每格允许差 60‰（约 6% 格面积）


def screen_surface(game):
    """照 Game.shot() 的做法渲一帧到离屏 Surface（不落盘）。"""
    old = canvas_mod.SCALE
    canvas_mod.SCALE = game.scale
    out = pygame.Surface((320 * game.scale, 240 * game.scale)).convert()
    game.state.draw(ui.Canvas(out, game.scale))
    ui.flush(out)
    canvas_mod.SCALE = old
    return out


def measure(surf):
    """-> (ink 矩形, bright 矩形, palette 列表, 文字分布指纹)。

    ink/bright 用逻辑像素；指纹是 8x6 格每格亮像素占比（千分比），0..1000。
    """
    w, h = surf.get_size()
    k = SCALE
    cw, ch = w // GRID_COLS, h // GRID_ROWS
    cells = [[0] * GRID_COLS for _ in range(GRID_ROWS)]
    ink = [w, h, -1, -1]
    bright = [w, h, -1, -1]
    counts = {}
    for y in range(0, h):
        for x in range(0, w):
            r, g, b, _a = surf.get_at((x, y))
            if r or g or b:
                if x < ink[0]:
                    ink[0] = x
                if y < ink[1]:
                    ink[1] = y
                if x > ink[2]:
                    ink[2] = x
                if y > ink[3]:
                    ink[3] = y
                if r >= 180 and g >= 180 and b >= 180:
                    cells[y // ch][x // cw] += 1
                    if x < bright[0]:
                        bright[0] = x
                    if y < bright[1]:
                        bright[1] = y
                    if x > bright[2]:
                        bright[2] = x
                    if y > bright[3]:
                        bright[3] = y
            key = (r, g, b)
            counts[key] = counts.get(key, 0) + 1

    def rect(r):
        if r[2] < 0:
            return [0, 0, 0, 0]
        return [int(round(r[0] / k)), int(round(r[1] / k)),
                int(round((r[2] + 1) / k)), int(round((r[3] + 1) / k))]

    palette = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:PALETTE_SIZE]
    grid = [[int(round(cells[r][c] * 1000.0 / (cw * ch))) for c in range(GRID_COLS)]
            for r in range(GRID_ROWS)]
    return rect(ink), rect(bright), ["#%02x%02x%02x" % c for c, _n in palette], grid


def fixture_path():
    """固定存档：31 关全解锁、六段开场都看过 —— 任何人跑出来的六屏都该一样。

    绝不读本机真实存档：别人进度不同，量出来的骨架就不同，这份文件就废了。
    """
    path = os.path.join(tempfile.gettempdir(), "manufactoria_layout_fixture.json")
    if not os.path.exists(path):
        data = {
            "unlocked": {lv.name: 1 for lv in LEVELS},   # 1 = UNLOCKED
            "times": {}, "parts": {}, "solutions": {},
            "scenes": [True] * 6,
            "custom": [],
            "settings": {"max_history": 60},
        }
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    return path


def build_screens():
    g = Game(scale=SCALE, headless=True)
    g.save = Save(fixture_path())                  # 用固定存档，别用量的人自己的进度
    g.set_state(MenuState(g))
    g.advance(0.016)
    screens = {"menu": measure(screen_surface(g))}

    g.open_level(7)
    g.advance(0.016)
    screens["board"] = measure(screen_surface(g))

    g.set_state(LevelSelectState(g))
    g.advance(0.016)
    screens["levels"] = measure(screen_surface(g))

    g.set_state(SaveLoadState(g, 7))
    g.advance(0.016)
    screens["saveload"] = measure(screen_surface(g))

    g.set_state(HelpState(g))
    g.advance(0.016)
    screens["help"] = measure(screen_surface(g))

    g.set_state(LevelEditState(g, 0))
    g.advance(0.016)
    screens["editor"] = measure(screen_surface(g))

    return {name: {"ink": v[0], "bright": v[1], "palette": v[2], "text_grid": v[3]}
            for name, v in sorted(screens.items())}


def build():
    return {
        "format": 1,
        "spec_version": SPEC_VERSION,
        "generated_by": "tools/export_layout.py",
        "canvas": [320, 240],
        "scale": SCALE,
        "tolerance_px": TOLERANCE_PX,
        "grid": [GRID_COLS, GRID_ROWS],
        "grid_tolerance": GRID_TOLERANCE,
        "note": "ink/bright 是包围盒 [x0,y0,x1,y1]（逻辑像素）；text_grid 是每格亮像素占比（千分比）；palette 取前 6",
        "screens": build_screens(),
    }


def dump(obj):
    return json.dumps(obj, indent=1, ensure_ascii=False) + "\n"


def diff(old, new, tol):
    """-> 偏差列表（空表示在容差内）。"""
    bad = []
    for name, cur in new["screens"].items():
        prev = old.get("screens", {}).get(name)
        if not prev:
            bad.append("缺屏幕 %s" % name)
            continue
        for box in ("ink", "bright"):
            a, b = prev.get(box), cur.get(box)
            if not a or not b:
                bad.append("%s.%s 缺字段" % (name, box))
                continue
            for i in range(4):
                if abs(a[i] - b[i]) > tol:
                    bad.append("%s.%s 第 %d 个边差 %d（%s -> %s）"
                               % (name, box, i, abs(a[i] - b[i]), a, b))
                    break
        for r, row in enumerate(cur.get("text_grid") or []):
            old_row = (prev.get("text_grid") or [])
            old_row = old_row[r] if r < len(old_row) else []
            for c, val in enumerate(row):
                was = old_row[c] if c < len(old_row) else 0
                if abs(was - val) > new.get("grid_tolerance", GRID_TOLERANCE):
                    bad.append("%s.text_grid[%d][%d] 偏差 %d‰（%d -> %d）"
                               % (name, r, c, abs(was - val), was, val))
        if prev.get("palette") != cur.get("palette"):
            bad.append("%s.palette 变了：%s -> %s" % (name, prev.get("palette"), cur.get("palette")))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description="测量六屏骨架")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args(argv)

    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.init()

    data = build()
    text = dump(data)

    if args.check:
        if not os.path.exists(OUT):
            print("缺 core/data/layout.json")
            return 1
        with open(OUT, "r", encoding="utf-8") as f:
            old = json.load(f)
        tol = old.get("tolerance_px", TOLERANCE_PX)
        bad = diff(old, data, tol)
        if bad:
            for line in bad:
                print("  " + line)
            return 1
        print("六屏骨架在 ±%d 逻辑像素内一致" % tol)
        return 0

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("写出 %s：%d 屏" % (os.path.relpath(OUT, ROOT), len(data["screens"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
