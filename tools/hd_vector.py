"""图标高清重绘：把马赛克图标按「颜色场」重构，得到边线连贯、圆圈是圆圈的高倍图。

做法（每张图）：
    1. 每个颜色一层掩膜，最近邻放大 S 倍；
    2. 每层各自高斯模糊，得到「这个像素属于我这个颜色的可信度」；
    3. 每个像素取可信度最高的那一层 —— 等价于让颜色边界沿着平滑等值线走，
       直线仍是直线，斜线和圆圈会变成顺滑曲线，且不会产生任何新颜色。

调试：python tools/hd_vector.py try Robots/minirobo.png 16 10
"""

import os
import sys

from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "core", "assets")
OUT = os.path.join(ROOT, "shots")


def layers(img, scale):
    """返回 [(color, float field image 'F')]，field 越大表示越属于这个颜色。"""
    w, h = img.size
    px = img.load()
    colors = [c for _, c in sorted(img.getcolors(1 << 16) or [],
                                  key=lambda kv: -kv[0])]
    out = []
    for c in colors:
        m = Image.new("L", (w, h), 0)
        mp = m.load()
        n = 0
        for y in range(h):
            for x in range(w):
                if px[x, y] == c:
                    mp[x, y] = 255
                    n += 1
        if n == 0:
            continue
        big = m.resize((w * scale, h * scale), Image.NEAREST)
        out.append((c, big))
    return out


def wta(img, scale=16, radius=None):
    """winner-take-all：每像素取可信度最高的颜色。"""
    radius = radius if radius is not None else scale * 0.55
    layers_ = layers(img, scale)
    a = [f.filter(ImageFilter.GaussianBlur(radius)) for _, f in layers_]
    w, h = a[0].size
    bufs = [im.tobytes() for im in a]
    out = Image.new("RGBA", (w, h))
    op = out.load()
    n = len(bufs)
    for i in range(w * h):
        best, bi = -1, 0
        for k in range(n):
            v = bufs[k][i]
            if v > best:
                best, bi = v, k
        op[i % w, i // w] = layers_[bi][0]
    return out


def try_one(rel, scale=16, radius=None, out_name="vec_one.png"):
    src = Image.open(os.path.join(ASSETS, rel.replace("/", os.sep))).convert("RGBA")
    plain = src.resize((src.width * scale, src.height * scale), Image.NEAREST)
    vec = wta(src, scale, radius)
    pad = 12
    out = Image.new("RGB", (plain.width * 2 + pad * 3, plain.height + pad * 2),
                    (26, 26, 26))
    out.paste(plain, (pad, pad), plain)
    out.paste(vec, (plain.width + pad * 2, pad), vec)
    path = os.path.join(OUT, out_name)
    out.save(path)
    print(path, out.size)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "try":
        rel = args[1]
        scale = int(args[2]) if len(args) > 2 else 16
        radius = float(args[3]) if len(args) > 3 else None
        try_one(rel, scale, radius)
