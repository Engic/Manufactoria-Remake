"""画盘面的 undo / redo 按钮图标（钩形箭头）。

要和本项目自己重画的 CW / Flip / CCW（`hd/gen/ui/cw_button.png` 那套平滑风）
完全同款，不是照原版 16px 像素画：

* 底板：黑色圆角矩形描边（宽约 8/128）+ 左上亮、右下暗的浅灰渐变
* 符号：纯黑、笔画粗约 18/128、圆头，redo 取镜像

128px 就是 8 倍图（和 cw_button.png 一致，manifest 里 f=8），另外存一张 16px
的 1 倍兜底（hdpack 缺失时用）。

    python tools/hd_undo_redo.py && python tools/hd_build.py
"""

import os

from PIL import Image, ImageDraw, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIG = 128                    # 游戏里用的高清尺寸（8 倍）
SS = 4                       # 超采样倍数
PLATE_LIGHT = (203, 203, 200)
PLATE_DARK = (169, 169, 166)
EDGE = (0x16, 0x16, 0x16)


def plate(size, ss):
    """圆角矩形底板：渐变填充 + 黑色描边（左上亮、右下暗）。"""
    S = size * ss
    w = S / float(size)

    fill = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fp = fill.load()
    for y in range(S):
        for x in range(S):
            t = (x + y) / float(2 * S)
            fp[x, y] = tuple(int(round(a + (b - a) * t))
                             for a, b in zip(PLATE_LIGHT, PLATE_DARK)) + (255,)

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    inset = int(round(4 * w))
    radius = int(round(22 * w))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((inset, inset, S - 1 - inset, S - 1 - inset),
                                           radius=radius, fill=255)
    img.paste(fill, (0, 0), mask)

    ImageDraw.Draw(img).rounded_rectangle((inset, inset, S - 1 - inset, S - 1 - inset),
                                          radius=radius, outline=EDGE,
                                          width=int(round(8 * w)))
    return img


def glyph(size, ss, mirror=False):
    """钩形箭头：横杆 + 折角 + 竖杆，箭头朝左（undo）。"""
    S = size * ss
    w = S / float(size)
    thick = int(round(18 * w))
    r = thick // 2

    def px(v):                     # 逻辑坐标 -> 画布坐标
        return int(round(v * w))

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bar_y, bar_x0, bar_x1, end_y = 55, 58, 95, 95
    d.line([(px(bar_x0), px(bar_y)), (px(bar_x1), px(bar_y))], fill=EDGE, width=thick)
    d.line([(px(bar_x1), px(bar_y)), (px(bar_x1), px(end_y))], fill=EDGE, width=thick)
    for cx, cy in ((bar_x1, bar_y), (bar_x1, end_y), (bar_x0, bar_y)):
        d.ellipse((px(cx) - r, px(cy) - r, px(cx) + r, px(cy) + r), fill=EDGE)
    d.polygon([(px(22), px(bar_y)), (px(58), px(bar_y - 27)), (px(58), px(bar_y + 27))],
              fill=EDGE)
    return ImageOps.mirror(img) if mirror else img


def build(size, name, mirror=False):
    img = plate(size, SS)
    img.alpha_composite(glyph(size, SS, mirror))
    return img.resize((size, size), Image.LANCZOS)


def main():
    ui_dir = os.path.join(ROOT, "assets", "UI")
    hd_dir = os.path.join(ROOT, "hd", "gen", "ui")
    os.makedirs(hd_dir, exist_ok=True)
    for name, mirror in (("undo", False), ("redo", True)):
        build(BIG, name, mirror).save(os.path.join(hd_dir, name + ".png"))
        build(16, name, mirror).save(os.path.join(ui_dir, name + ".png"))
        print("wrote hd/gen/ui/%s.png (%d) + assets/UI/%s.png (16)" % (name, BIG, name))


if __name__ == "__main__":
    main()
