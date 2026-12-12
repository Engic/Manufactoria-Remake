"""把生成图抠掉洋红底、按目标宽高比裁边、缩到 512 存档。

与第二批的 square() 区别：这里按目标宽高比出图（机器人都是正方形，拨盘是 30:25），
避免把正圆压扁。

    python tools/hd_key2.py                 # hd/gen/raw/* -> hd/gen/keyed2/*
    python tools/hd_key2.py aspect:dial_on=30x25 lava
"""
import os
import sys

from PIL import Image

from hd_key import drop_magenta_everywhere, key_magenta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "hd", "gen", "raw")
OUT = os.path.join(ROOT, "hd", "gen", "keyed2")
SIZE = 512


def fit(img, aw, ah):
    """把主体按目标宽高比的画布居中摆放后缩到 512 高。"""
    box = img.getbbox()
    if not box:
        return img
    img = img.crop(box)
    pad = 0.06
    ratio = aw / float(ah)
    w, h = img.size
    if w / float(h) > ratio:            # 太宽 → 上下补
        nh = int(w / ratio)
        canvas = Image.new("RGBA", (w, nh), (0, 0, 0, 0))
        canvas.paste(img, (0, (nh - h) // 2))
        img = canvas
    else:                               # 太高 → 左右补
        nw = int(h * ratio)
        canvas = Image.new("RGBA", (nw, h), (0, 0, 0, 0))
        canvas.paste(img, ((nw - w) // 2, 0))
        img = canvas
    side_w = int(img.width * (1 + pad * 2))
    side_h = int(img.height * (1 + pad * 2))
    out = Image.new("RGBA", (side_w, side_h), (0, 0, 0, 0))
    out.paste(img, ((side_w - img.width) // 2, (side_h - img.height) // 2))
    target_h = SIZE
    target_w = max(1, int(round(target_h * side_w / float(side_h))))
    return out.resize((target_w, target_h), Image.LANCZOS)


def main():
    args = sys.argv[1:]
    aspects = {"dial_on": (30, 25), "dial_off": (30, 25)}
    names = []
    for a in args:
        if a.startswith("aspect:"):
            k, v = a[7:].split("=")
            aspects[k] = tuple(int(x) for x in v.lower().split("x"))
        else:
            names.append(a)
    if not names:
        names = [f[:-4] for f in sorted(os.listdir(RAW)) if f.endswith(".png")]
    os.makedirs(OUT, exist_ok=True)
    for n in names:
        src = os.path.join(RAW, n + ".png")
        img = drop_magenta_everywhere(key_magenta(Image.open(src)))
        aw, ah = aspects.get(n, (15, 15))
        # 机器人统一按正方形处理（目标是 15×15）
        if (aw, ah) == (15, 15):
            aw = ah = 1
        out = fit(img, aw, ah)
        out.save(os.path.join(OUT, n + ".png"))
        print("keyed", n, out.size)


if __name__ == "__main__":
    main()
