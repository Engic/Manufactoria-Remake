"""把主菜单三个原版位图图标（camera / credits / window_default）套进统一的圆角金属底板。

v2.0.9 起所有非关卡选择图标的外框统一为 `tools/hd_ui.py` 的 `plate()`（与 Level Editor
的 `cog.png` 完全同形同尺寸，20×20 逻辑 / HD 160×160）。本脚本：

1. 用 `hd_ui.plate()` 画出与 cog 逐像素一致的底板（160×160）；
2. 从 `hd/gen/menu_src/` 的原版 512 图里抠出内部图案（保留原画，不重画）：按亮度区间
   去掉浅灰底板背景（含三脚架腿之间被围住的底板与圆角透明），再腐蚀 2px 去掉抗锯齿灰边；
3. 把原画叠到底板上：
   - `camera_button`：原版摄像机整体缩到 72%（v2.0.8 的 80% 再收 10%），居中，不碰外框；
   - `credits_button` / `window_default`：原画按原比例（512→160 整幅对应 20×20 逻辑）居中复原。

输出写到 `hd/gen/ui/`（`tools/hd_build.py` 优先取这一档）。可重复运行，幂等。

    python tools/hd_menu_frames.py
"""

import os
import sys

from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import hd_ui  # noqa: E402

SRC_DIR = os.path.join(ROOT, "hd", "gen", "menu_src")
OUT_DIR = os.path.join(ROOT, "hd", "gen", "ui")
NAMES = ("camera_button", "credits_button", "window_default")
CAMERA_SCALE = 0.72          # 整幅 512→160 之后再乘：0.72 = v2.0.8 的 0.8 再收 10%
TILE = 160                   # 统一图标尺寸（20 逻辑 × 8）
BG_MIN = 170                 # 浅灰底板背景的亮度范围（摄像机机身 152、白眼球 254 都不在范围内）
BG_MAX = 235
BG_SAT = 12                  # 背景近中性灰


def base_plate():
    """与 tools/hd_ui.py 的 plate() 完全一致的 160×160 底板（不含任何图案）。"""
    c = hd_ui.C(20, 20)
    hd_ui.plate(c)
    return c.img.resize((TILE, TILE), Image.LANCZOS)


def extract_art(path):
    """抠出原图前景（保留原画颜色），去掉浅灰底板背景；返回整幅 512 的 RGBA。"""
    with Image.open(path) as im:
        src = im.convert("RGBA")
    w, h = src.size
    px = src.load()
    # 按亮度区间去掉浅灰底板（包括三脚架腿之间被围住的底板，不能只从边缘 flood fill）
    mask = Image.new("L", (w, h), 0)
    mp = mask.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 10:
                continue
            if BG_MIN <= min(r, g, b) and max(r, g, b) <= BG_MAX and max(r, g, b) - min(r, g, b) <= BG_SAT:
                continue
            mp[x, y] = a
    # 腐蚀 2px 去掉抠图边缘的浅灰抗锯齿
    mask = mask.filter(ImageFilter.MinFilter(5))
    out = src.copy()
    out.putalpha(mask)
    return out


def build(name):
    src = os.path.join(SRC_DIR, name + ".png")
    art = extract_art(src)
    base = base_plate()
    if name == "camera_button":
        side = int(round(TILE * CAMERA_SCALE))
        art = art.resize((side, side), Image.LANCZOS)
        base.alpha_composite(art, ((TILE - side) // 2, (TILE - side) // 2))
    else:
        art = art.resize((TILE, TILE), Image.LANCZOS)
        base.alpha_composite(art, (0, 0))
    return base


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for name in NAMES:
        im = build(name)
        dst = os.path.join(OUT_DIR, name + ".png")
        im.save(dst)
        print("wrote", os.path.relpath(dst, ROOT), im.size)


if __name__ == "__main__":
    main()