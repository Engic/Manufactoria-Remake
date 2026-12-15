"""画盘面的 undo / redo 按钮图标（钩形箭头）。

和本项目自己重画的 CW / Flip / CCW（`hd/gen/ui/cw_button.png` 那套 128px 平滑风）
同款——不是原版 16px 像素画：

* 底板：黑色圆角描边（8/128），紧贴描边内侧一圈近白的高光边（4/128），
  再往里是上亮下暗的灰底（顶 201、底 170）
* 符号：纯黑、笔画 18/128、圆头，redo 取镜像

128px 是 8 倍图（和 cw_button.png 一致，manifest 里 f=8），另存 16px 的 1 倍兜底。

    python tools/hd_undo_redo.py && python tools/hd_build.py
"""

import os

from PIL import Image, ImageDraw, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIG = 128                    # 游戏里用的高清尺寸（8 倍）
SS = 4                       # 超采样倍数
PLATE_LIGHT = (210, 210, 208)
PLATE_DARK = (160, 160, 158)
RING = (243, 243, 241)
RING_HI = (255, 255, 253)
EDGE = (0x16, 0x16, 0x16)


def plate(size, ss):
    """底板：黑描边 + 紧贴内侧的白边 + 上亮下暗的灰底。"""
    S = size * ss
    u = S / 128.0                                # 一切尺寸都按 128 版的像素数走

    def q(v):
        return int(round(v * u))

    fill = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fp = fill.load()
    for y in range(S):
        t = y / float(S - 1)
        row = tuple(int(round(a + (b - a) * t)) for a, b in zip(PLATE_LIGHT, PLATE_DARK))
        for x in range(S):
            fp[x, y] = row + (255,)

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    inset, stroke, ring = q(4), max(1, q(8)), max(1, q(4))
    radius = q(22)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((inset, inset, S - 1 - inset, S - 1 - inset),
                                           radius=radius, fill=255)
    img.paste(fill, (0, 0), mask)

    d = ImageDraw.Draw(img)
    inner = inset + stroke
    d.rounded_rectangle((inner, inner, S - 1 - inner, S - 1 - inner),
                        radius=max(1, radius - stroke), outline=RING, width=ring)
    d.rounded_rectangle((inner, inner, S - 1 - inner, S - 1 - inner),
                        radius=max(1, radius - stroke), outline=RING_HI,
                        width=max(1, q(1)))
    d.rounded_rectangle((inset, inset, S - 1 - inset, S - 1 - inset),
                        radius=radius, outline=EDGE, width=stroke)
    return img


def glyph(size, ss, mirror=False):
    """钩形箭头：横杆 + 折角 + 竖杆，箭头朝左（undo）。坐标按 128 版的像素给。"""
    S = size * ss
    u = S / 128.0
    thick = max(2, int(round(18 * u)))
    r = thick // 2

    def p(v):
        return int(round(v * u))

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bar_y, bar_x0, bar_x1, end_y = 55, 58, 95, 95
    d.line([(p(bar_x0), p(bar_y)), (p(bar_x1), p(bar_y))], fill=EDGE, width=thick)
    d.line([(p(bar_x1), p(bar_y)), (p(bar_x1), p(end_y))], fill=EDGE, width=thick)
    for cx, cy in ((bar_x1, bar_y), (bar_x1, end_y), (bar_x0, bar_y)):
        d.ellipse((p(cx) - r, p(cy) - r, p(cx) + r, p(cy) + r), fill=EDGE)
    d.polygon([(p(22), p(bar_y)), (p(58), p(bar_y - 27)), (p(58), p(bar_y + 27))],
              fill=EDGE)
    return ImageOps.mirror(img) if mirror else img


def build(size, mirror=False):
    img = plate(size, SS)
    img.alpha_composite(glyph(size, SS, mirror))
    return img.resize((size, size), Image.LANCZOS)


def main():
    ui_dir = os.path.join(ROOT, "core", "assets", "UI")
    hd_dir = os.path.join(ROOT, "hd", "gen", "ui")
    os.makedirs(hd_dir, exist_ok=True)
    for name, mirror in (("undo", False), ("redo", True)):
        build(BIG, mirror).save(os.path.join(hd_dir, name + ".png"))
        build(16, mirror).save(os.path.join(ui_dir, name + ".png"))
        print("wrote hd/gen/ui/%s.png (%d) + assets/UI/%s.png (16)" % (name, BIG, name))


if __name__ == "__main__":
    main()
