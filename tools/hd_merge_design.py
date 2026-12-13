"""把 shots/design/ 定稿的图标并进高清素材链：hd/gen/comp 与 hd/gen/ui。

跑完再跑 tools/hd_build.py 生成 hdpack/（游戏只看 hdpack/manifest.json）。

    .\.venv\Scripts\python.exe tools\hd_merge_design.py
    .\.venv\Scripts\python.exe tools\hd_build.py

做什么：
- 传送带：5 帧单图拼回原版的帧条（belt_l/r 竖条 512x2560，belt_u/d 横条 2560x512）；
- 写入器 / 分支器：2048 方形降到 512；
- 入口 pipe.png：8 帧 4x2，用「光圈收拢」补出关闭帧（原版只用第 0 帧关闭 / 第 7 帧开启）；
- 出口 shaft.png：6 帧 3x2，代码只用 (0,0)，六个格都放同一张；
- 光标：按原版槽位的纵横比留白装进 hd/gen/ui/（x 11x11、clenched_hand/open_hand 9x14、
  select_cursor/move_sprite 16x16），这样 manifest 里 f = 高清宽/原版宽 自动成立。
"""

import math
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESIGN = os.path.join(ROOT, "shots", "design")
GEN_COMP = os.path.join(ROOT, "hd", "gen", "comp")
GEN_UI = os.path.join(ROOT, "hd", "gen", "ui")

CELL = 512


def load(name):
    return Image.open(os.path.join(DESIGN, name)).convert("RGBA")


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    print("  -> %-52s %s" % (os.path.relpath(path, ROOT), img.size))


# ---------------------------------------------------------------- 传送带

def belt_strip(prefix, vertical):
    frames = [load("%s_%d.png" % (prefix, i)) for i in range(5)]
    if vertical:                          # 竖条：src (0, (frame%5)*15, 15, 15)
        out = Image.new("RGBA", (CELL, CELL * 5), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            out.paste(f, (0, i * CELL))
    else:                                 # 横条：src ((frame%5)*15, 0, 15, 15)
        out = Image.new("RGBA", (CELL * 5, CELL), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            out.paste(f, (i * CELL, 0))
    return out


def do_belts():
    print("传送带")
    for prefix, vertical in (("belt_l", True), ("belt_r", True),
                             ("belt_u", False), ("belt_d", False)):
        save(belt_strip(prefix, vertical), os.path.join(GEN_COMP, prefix + ".png"))


# ---------------------------------------------------------------- 单帧元件

def do_single():
    print("写入器 / 分支器（2048 -> 512）")
    for name in ("push_b_l", "push_r_l", "push_g_l", "push_y_l",
                 "pull_rb_l", "pull_rb_r", "pull_gy_l", "pull_gy_r"):
        img = load(name + ".png")
        if img.size != (CELL, CELL):
            img = img.resize((CELL, CELL), Image.LANCZOS)
        save(img, os.path.join(GEN_COMP, name + ".png"))


# ---------------------------------------------------------------- 入口 / 出口

def hole_mask(img):
    """入口中间那个黑洞：中心附近、亮度很低的一片。"""
    px = img.load()
    w, h = img.size
    cx, cy = w / 2.0, h / 2.0
    dark = []
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 200:
                continue
            if (x - cx) ** 2 + (y - cy) ** 2 > (0.30 * w) ** 2:
                continue
            if 0.299 * r + 0.587 * g + 0.114 * b < 46:
                dark.append((x, y))
    return dark


def closed_lid(img, radius):
    """把洞补上：用洞口外一圈的金属色径向填，越靠里越暗，做出凹面感。"""
    px = img.load()
    w, h = img.size
    cx, cy = w / 2.0, h / 2.0
    ring = radius * 1.16                    # 从这一圈取色（内圈亮边）
    out = img.copy()
    op = out.load()
    for y in range(int(cy - radius) - 2, int(cy + radius) + 2):
        for x in range(int(cx - radius) - 2, int(cx + radius) + 2):
            if not (0 <= x < w and 0 <= y < h):
                continue
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy)
            if d > radius:
                continue
            k = ring / d if d > 1e-3 else 0.0
            sx = int(round(cx + dx * k))
            sy = int(round(cy + dy * k))
            sx = min(w - 1, max(0, sx))
            sy = min(h - 1, max(0, sy))
            r, g, b, a = px[sx, sy]
            t = 0.80 + 0.20 * (d / radius)   # 中间压暗一点 = 凹面
            op[x, y] = (int(r * t), int(g * t), int(b * t), a)
    return out


def do_pipe():
    print("入口 pipe.png（8 帧 4x2，光圈收拢）")
    img = load("source.png")
    dark = hole_mask(img)
    if not dark:
        raise SystemExit("没找到入口的洞，检查 source.png")
    cx, cy = img.size[0] / 2.0, img.size[1] / 2.0
    radius = max(math.hypot(x - cx, y - cy) for x, y in dark)
    print("  洞口半径 %.1f px（%d 个暗像素）" % (radius, len(dark)))
    lid = closed_lid(img, radius)

    frames = []
    for i in range(8):
        r = radius * (1.0 - i / 7.0)        # 第 0 帧全闭、第 7 帧全开
        frame = img.copy()
        if r > 1:
            mask = Image.new("L", img.size, 0)
            ImageDraw.Draw(mask).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
            frame.paste(lid, (0, 0), mask)
            d = ImageDraw.Draw(frame)
            d.ellipse((cx - r, cy - r, cx + r, cy + r),
                      outline=(22, 22, 22, 120), width=3)     # 叶片边
            if i == 0:                                       # 全闭时留一道缝
                d.line((cx, cy - r * 0.92, cx, cy + r * 0.92), fill=(22, 22, 22, 130), width=2)
        frames.append(frame)

    w, h = img.size
    out = Image.new("RGBA", (w * 4, h * 2), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        out.paste(f, ((i % 4) * w, (i // 4) * h))
    save(out, os.path.join(GEN_COMP, "pipe.png"))


def do_shaft():
    print("出口 shaft.png（6 帧 3x2）")
    img = load("dest.png")
    w, h = img.size
    out = Image.new("RGBA", (w * 3, h * 2), (0, 0, 0, 0))
    for i in range(6):
        out.paste(img, ((i % 3) * w, (i // 3) * h))
    save(out, os.path.join(GEN_COMP, "shaft.png"))


# ---------------------------------------------------------------- 光标

# 槽位 = 原版素材尺寸（assets/UI/*.png），决定 manifest 里的 f 与逻辑尺寸
CURSOR_SLOTS = {
    "clenched_hand": ((9, 14), "fist_cursor_512.png"),      # 抓握（拿件 / 拖动）
    "open_hand": ((9, 14), "point_cursor_512.png"),         # 指向（默认指针）
    "x": ((11, 11), "x_cursor.png"),
    "select_cursor": ((16, 16), "select_cursor.png"),
    "move_sprite": ((16, 16), "move_cursor.png"),
}


def fit_box(art, box):
    """等比缩进 box（留 4% 边），返回 (缩放后图, 左上角偏移)。"""
    bw, bh = box
    pad = 0.04
    aw, ah = art.size
    s = min(bw * (1 - 2 * pad) / aw, bh * (1 - 2 * pad) / ah)
    nw, nh = max(1, int(round(aw * s))), max(1, int(round(ah * s)))
    img = art.resize((nw, nh), Image.LANCZOS)
    return img, ((bw - nw) // 2, (bh - nh) // 2)


def tip_of(art):
    """手型的「作用点」：最上面那一排不透明像素的中心（指尖 / 指节）。"""
    px = art.load()
    w, h = art.size
    for y in range(h):
        xs = [x for x in range(w) if px[x, y][3] > 40]
        if xs:
            return (sum(xs) / len(xs), y)
    return (w / 2.0, h / 2.0)


def do_cursors():
    print("光标（按原版槽位留白）")
    tips = {}
    for slot, (box, src) in CURSOR_SLOTS.items():
        art = load(src)
        bw, bh = box[0] * 512 // max(box), box[1] * 512 // max(box)   # 短边 512
        bw, bh = int(bw), int(bh)
        fitted, off = fit_box(art, (bw, bh))
        canvas = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        canvas.paste(fitted, off)
        if slot in ("clenched_hand", "open_hand"):
            tx, ty = tip_of(art)
            ax = off[0] + tx * fitted.size[0] / float(art.size[0])
            ay = off[1] + ty * fitted.size[1] / float(art.size[1])
            tips[slot] = (ax / bw * box[0], ay / bh * box[1])         # 换成逻辑单位
        save(canvas, os.path.join(GEN_UI, slot + ".png"))
    for k, v in tips.items():
        print("  热点 %-14s %s" % (k, tuple(round(c, 2) for c in v)))
    return tips


def main():
    do_belts()
    do_single()
    do_pipe()
    do_shaft()
    do_cursors()
    print("\n下一步： .\\.venv\\Scripts\\python.exe tools\\hd_build.py")


if __name__ == "__main__":
    main()
