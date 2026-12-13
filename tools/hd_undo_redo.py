"""画盘面的 undo / redo 按钮图标（钩形箭头）。

风格和主菜单那排一样：浅灰圆角底板 + 纯黑粗笔画；redo 就是 undo 的镜像。
底板、圆角、笔画粗细都照 tools/hd_window_icon.py 的比例来，保证一套。

    python tools/hd_undo_redo.py
"""

import os

from PIL import Image, ImageDraw, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLATE = (0xCB, 0xCB, 0xCB)
DARK = (0x00, 0x00, 0x00)
SIZE = 512
SS = 4


def rounded_mask(size, radius, ss=1):
    m = Image.new("L", (size * ss, size * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size * ss - 1, size * ss - 1),
                                        radius=radius * ss, fill=255)
    return m


def draw_glyph(d):
    """钩形箭头：横杆 + 折角 + 竖杆，箭头在左边（undo）。"""
    S = SS
    bar = 52
    bx, by = 330, 176          # 折角
    d.line([(bx * S, by * S), (bx * S, 352 * S)], fill=DARK, width=bar * S)   # 竖杆
    d.line([(bx * S, by * S), (238 * S, by * S)], fill=DARK, width=bar * S)   # 横杆
    r = bar * S // 2
    d.ellipse((bx * S - r, by * S - r, bx * S + r, by * S + r), fill=DARK)    # 圆角接头

    tip = (150 * S, by * S)
    back = (244 * S, by * S)
    half = 74 * S
    d.polygon([tip, (back[0], back[1] - half), (back[0], back[1] + half)], fill=DARK)


def build(name, mirror=False):
    big = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    grad = Image.new("RGBA", (SIZE * SS, SIZE * SS), PLATE + (255,))
    gd = ImageDraw.Draw(grad)
    for y in range(SIZE * SS):
        t = y / float(SIZE * SS)
        c = int(round(0xD2 - 12 * t))
        gd.line([(0, y), (SIZE * SS, y)], fill=(c, c, c, 255))
    big.paste(grad, (0, 0), rounded_mask(SIZE, 104, SS))

    lay = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    draw_glyph(ImageDraw.Draw(lay))
    if mirror:
        lay = ImageOps.mirror(lay)
    big.alpha_composite(lay)

    out = big.resize((SIZE, SIZE), Image.LANCZOS)
    hd_dir = os.path.join(ROOT, "hd", "gen", "ui")
    os.makedirs(hd_dir, exist_ok=True)
    out.save(os.path.join(hd_dir, name + ".png"))
    out.resize((20, 20), Image.LANCZOS).save(
        os.path.join(ROOT, "assets", "UI", name + ".png"))
    print("wrote hd/gen/ui/%s.png + assets/UI/%s.png" % (name, name))


def main():
    build("undo")
    build("redo", mirror=True)


if __name__ == "__main__":
    main()
