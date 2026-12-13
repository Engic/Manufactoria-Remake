"""四宫格生成图 → 单个高清图标的透明 PNG。

    python tools/quad_key.py

读 hd/gen/quad/*.png（工具会按 URLS 下载），按 2x2 切四块，
每块抠洋红、收一圈 alpha 去边缘泛紫、裁到内容、铺成 512 方形，
输出 hd/gen/keyed3/<机器人名>.png。
"""

import os
import sys
import urllib.request

from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hd_key import drop_magenta_everywhere, key_magenta  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "hd", "gen", "quad")
OUT = os.path.join(ROOT, "hd", "gen", "keyed3")
SIZE = 512

# 每张四宫格：文件名 -> (url, [左上, 右上, 左下, 右下])
SHEETS = {
    "q1": ("https://aka.doubaocdn.com/s/Q7kPS6oHWc", ["toaster", "coffee", "lava", "fishbot"]),
    "q2": ("https://aka.doubaocdn.com/s/pscRUwGE7p", ["flybot", "catbot", "bearbot", "rcbot"]),
    "q3": ("https://aka.doubaocdn.com/s/77OYpWhf8C", ["realcarbot", "stiltsbot", "dogbot", "soldier"]),
    "q4": ("https://aka.doubaocdn.com/s/rh8KUrgA8a", ["officer", "general", "tankbot", "spybot"]),
    "q5": ("https://aka.doubaocdn.com/s/3lx1WsSVAj", ["and", "childbot", "police", "judge"]),
    "q6": ("https://aka.doubaocdn.com/s/g0TKuer4fq", ["teacher", "android", "academician", "engineer"]),
    "q7": ("https://aka.doubaocdn.com/s/nAUrApbzKC", ["rocket", "plane", "rplane", "mech"]),
}


def fetch(url, path):
    if os.path.exists(path):
        return path
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as fh:
        fh.write(r.read())
    return path


def erode_alpha(img, times=1):
    """把不透明区收缩 1~2 px，顺手掐掉抠图残留的紫边。"""
    a = img.getchannel("A")
    for _ in range(times):
        a = a.filter(ImageFilter.MinFilter(3))
    out = img.copy()
    out.putalpha(a)
    return out


def despill(img):
    """残留的洋红边：g 明显低于 min(r,b) 的像素把 g 抬到 min(r,b)，去粉味。"""
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a and g < min(r, b) - 12:
                px[x, y] = (r, min(r, b), b, a)
    return img


def square(img, pad=0.06):
    box = img.getbbox()
    if box:
        img = img.crop(box)
    side = int(max(img.width, img.height) * (1 + pad * 2))
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2), img)
    return canvas.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    only = set(sys.argv[1:])
    for q, (url, names) in SHEETS.items():
        p = fetch(url, os.path.join(RAW, q + ".png"))
        sheet = Image.open(p).convert("RGBA")
        w, h = sheet.size
        half_w, half_h = w // 2, h // 2
        for i, name in enumerate(names):
            if only and name not in only:
                continue
            x = (i % 2) * half_w
            y = (i // 2) * half_h
            cell = sheet.crop((x, y, x + half_w, y + half_h))
            cell = key_magenta(cell)
            cell = drop_magenta_everywhere(cell)
            cell = despill(cell)
            cell = erode_alpha(cell, 1)
            cell = square(cell)
            cell.save(os.path.join(OUT, name + ".png"))
            print(name, cell.size)


if __name__ == "__main__":
    main()
