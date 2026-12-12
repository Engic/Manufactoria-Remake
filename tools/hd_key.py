"""把生成的高清图标去背（品红）并裁成方形透明 PNG。

    python tools/hd_key.py            # 处理 hd/gen/*.png -> hd/gen/keyed/*.png
"""

import os
import sys
from collections import deque

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "hd", "gen")
OUT = os.path.join(ROOT, "hd", "gen", "keyed")
SIZE = 512


def key_magenta(img, tol=110):
    """从四边往里泛洪，把背景色（取左上角那个颜色）抠掉。

    生成图给的品红不一定是 #FF00FF（有时偏暗），所以按边角实际颜色做阈值。
    """
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()
    br, bg_, bb, _ = px[0, 0]
    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            q.append((x, y))
    while q:
        x, y = q.popleft()
        if not (0 <= x < w and 0 <= y < h):
            continue
        i = y * w + x
        if seen[i]:
            continue
        seen[i] = 1
        r, g, b, a = px[x, y]
        if a == 0:
            pass
        elif (abs(r - br) <= tol and abs(g - bg_) <= tol
              and abs(b - bb) <= tol):
            px[x, y] = (0, 0, 0, 0)
        else:
            continue
        q.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    return img


def drop_magenta_everywhere(img, margin=40):
    """再把整幅图里所有"品红味"的像素清掉。

    泛洪只能吃掉跟画布边缘连通的背景，齿轮中心孔、摄像机两眼之间这种
    被主体围住的背景会留下来，变成一坨死粉色。品红的特征是 g 明显低于
    r、b 的较小值，用这个判据全图扫一遍即可，灰色/米色/黑色都不会被误伤。
    """
    img = img.convert("RGBA")
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            if g < min(r, b) - margin:
                px[x, y] = (0, 0, 0, 0)
    return img


def square(img):
    box = img.getbbox()
    if not box:
        return img
    img = img.crop(box)
    side = max(img.size)
    pad = int(side * 0.06)
    side += pad * 2
    out = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    out.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    return out.resize((SIZE, SIZE), Image.LANCZOS)


def key(img, tol=110):
    return drop_magenta_everywhere(key_magenta(img, tol))


def main():
    os.makedirs(OUT, exist_ok=True)
    src = sys.argv[1:] or [f for f in os.listdir(GEN) if f.endswith(".png")]
    for name in src:
        path = os.path.join(GEN, name)
        img = square(key(Image.open(path)))
        dst = os.path.join(OUT, name)
        img.save(dst)
        print("keyed", name, img.size)


if __name__ == "__main__":
    main()
