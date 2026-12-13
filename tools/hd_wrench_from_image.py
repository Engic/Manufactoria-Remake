"""用用户给的那张扳手线稿，做成游戏里 20x20 的 edit/input 图标（8 倍 = 160x160）。

    python tools/hd_wrench_from_image.py

源图是一张黑线稿（JPEG，背景是烘焙进画面的棋盘格），处理流程：
  1. 阈值取线条 -> 从边界洪水填充求「外部」，剩下的封闭区就是扳手本体内部；
  2. 最大的封闭区当本体，小封闭区（柄尾那个小孔）单独记下来，最后画成实心深色孔；
  3. 本体填金属白、线条描成 INK，按 bbox 裁切后缩到 158/240 贴到现有底板中央；
  4. 用 LANCZOS 缩放灰度蒙版直接当 alpha，边缘是柔的，不会出现锯齿。
"""

import os
import sys
from collections import deque

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from hd_ui import C, plate  # noqa: E402

SRC = os.path.join(ROOT, "hd", "ref", "wrench_user.jpg")
INK = (22, 22, 22)
METAL = (241, 241, 236)
THRESH = 118          # 低于这个亮度算线条
SS = 12               # 与 hd_ui.C 的超采样一致
TARGET = 13.6         # 扳手在 20px 画布上占的边长（逻辑像素）


def masks(path):
    im = Image.open(path).convert("L")
    w, h = im.size
    px = im.load()
    stroke = bytearray(w * h)
    for y in range(h):
        row = y * w
        for x in range(w):
            stroke[row + x] = 1 if px[x, y] < THRESH else 0

    # 从边界洪水填充「外部」
    outside = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            i = y * w + x
            if not stroke[i] and not outside[i]:
                outside[i] = 1
                q.append(i)
    for y in range(h):
        for x in (0, w - 1):
            i = y * w + x
            if not stroke[i] and not outside[i]:
                outside[i] = 1
                q.append(i)
    while q:
        i = q.popleft()
        x, y = i % w, i // w
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h:
                j = ny * w + nx
                if not stroke[j] and not outside[j]:
                    outside[j] = 1
                    q.append(j)

    # 封闭区连通分量
    seen = bytearray(w * h)
    comps = []
    for i in range(w * h):
        if stroke[i] or outside[i] or seen[i]:
            continue
        comp = []
        q = deque([i])
        seen[i] = 1
        while q:
            j = q.popleft()
            comp.append(j)
            x, y = j % w, j // w
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h:
                    k = ny * w + nx
                    if not stroke[k] and not outside[k] and not seen[k]:
                        seen[k] = 1
                        q.append(k)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    body = comps[0] if comps else []
    holes = [c for c in comps[1:] if len(c) > 0.004 * w * h]

    body_mask = Image.new("L", (w, h), 0)
    bd = body_mask.load()
    for i in body:
        bd[i % w, i // w] = 255
    stroke_mask = Image.new("L", (w, h), 0)
    sd = stroke_mask.load()
    for i in range(w * h):
        if stroke[i]:
            sd[i % w, i // w] = 255
    hole_boxes = []
    for c in holes:
        xs = [i % w for i in c]
        ys = [i // w for i in c]
        hole_boxes.append((min(xs), min(ys), max(xs), max(ys)))
    return body_mask, stroke_mask, hole_boxes


def build():
    body, stroke, holes = masks(SRC)
    # 本体 + 线条合成一张 alpha（线条也是实体）
    solid = Image.new("L", body.size, 0)
    solid.paste(255, (0, 0), body)
    solid.paste(255, (0, 0), stroke)
    bbox = solid.getbbox()
    body_c = body.crop(bbox)
    stroke_c = stroke.crop(bbox)
    holes_c = [(a - bbox[0], b - bbox[1], c - bbox[0], d - bbox[1]) for a, b, c, d in holes]

    side = int(round(TARGET * SS))
    scale = side / max(body_c.size)
    tw = max(1, int(round(body_c.width * scale)))
    th = max(1, int(round(body_c.height * scale)))
    body_s = body_c.resize((tw, th), Image.LANCZOS)
    stroke_s = stroke_c.resize((tw, th), Image.LANCZOS)

    layer = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    fill = Image.new("RGBA", (tw, th), METAL + (255,))
    layer.paste(fill, (0, 0), body_s)
    ink = Image.new("RGBA", (tw, th), INK + (255,))
    layer.paste(ink, (0, 0), stroke_s)
    for a, b, c, d in holes_c:                      # 柄尾小孔：画成深色实心
        box = (int(a * scale), int(b * scale), int(c * scale) + 1, int(d * scale) + 1)
        ImageDraw.Draw(layer).ellipse(box, fill=INK + (255,))

    c = C(20, 20)
    plate(c)
    canvas = c.img
    canvas.alpha_composite(layer, ((canvas.width - tw) // 2, (canvas.height - th) // 2))
    return c


def main():
    os.makedirs(os.path.join(ROOT, "hd", "gen", "ui"), exist_ok=True)
    print(build().save("edit"))


if __name__ == "__main__":
    main()
