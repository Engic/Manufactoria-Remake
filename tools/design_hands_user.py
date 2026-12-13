# -*- coding: utf-8 -*-
"""把用户自选的两张手套线稿（指示.png / 抓握.png）处理成高清光标图。

只做“清理 + 放大 + 透明化”，不重画线条：
  · 从外边界洪泛得到手套本体掩膜，白底变透明
  · 线稿灰度 4 倍 LANCZOS 放大 → 缩到 512 时依然锐利
  · 边缘轻微内缩去掉白晕
"""
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SRC = {"point_cursor": "C:/Users/engic/Downloads/指示.png",
       "fist_cursor": "C:/Users/engic/Downloads/抓握.png"}
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shots", "design")
S = 512
PAD = 0.94
EDGE = (0x18, 0x16, 0x1a)


def outside_mask(dark):
    w, h = dark.size
    px = dark.load()
    seen = bytearray(w * h)
    stack = []
    for x in range(w):
        for y in (0, h - 1):
            if not px[x, y] and not seen[y * w + x]:
                seen[y * w + x] = 1
                stack.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not px[x, y] and not seen[y * w + x]:
                seen[y * w + x] = 1
                stack.append((x, y))
    while stack:
        x, y = stack.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h:
                i = ny * w + nx
                if not seen[i] and not px[nx, ny]:
                    seen[i] = 1
                    stack.append((nx, ny))
    return seen


def run(path, k=4):
    g = Image.open(path).convert("L")
    big = g.resize((g.width * k, g.height * k), Image.LANCZOS)
    big = big.filter(ImageFilter.GaussianBlur(0.6))
    bw, bh = big.size

    dark = big.point(lambda v: 255 if v < 110 else 0)
    out = outside_mask(dark)
    body = Image.frombytes("L", (bw, bh), bytes(0 if v else 255 for v in out))
    body = body.filter(ImageFilter.GaussianBlur(1.6)).point(lambda v: 255 if v > 128 else 0)
    body = body.filter(ImageFilter.MinFilter(5))          # 内缩，掐掉白晕

    line = big.point(lambda v: 0 if v < 90 else 255)      # 线条纯黑，其余纯白
    art = Image.merge("RGBA", (line, line, line, body))
    art = art.crop(art.getbbox())

    aw, ah = art.size
    sc = (S * PAD) / max(aw, ah)
    art = art.resize((round(aw * sc), round(ah * sc)), Image.LANCZOS)
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    canvas.alpha_composite(art, ((S - art.width) // 2, (S - art.height) // 2))
    return canvas


if __name__ == "__main__":
    for name, path in SRC.items():
        art = run(path)
        art.save(os.path.join(OUT, name + "_512.png"))
        art.resize((128, 128), Image.LANCZOS).save(os.path.join(OUT, name + ".png"))
        print(name, art.size)
