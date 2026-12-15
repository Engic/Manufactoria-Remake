"""画主菜单第 6 个按钮图标：恢复默认窗口尺寸（对角双箭头 = resize）。

风格照着 hd/gen/menu/ 那五张：浅灰圆角底板 + 纯黑粗笔画，
笔画粗细、底板圆角半径都按 reset_button.png 量出来的比例。

    python tools/hd_window_icon.py
"""

import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "window_default"
PLATE = (0xCB, 0xCB, 0xCB)
DARK = (0x00, 0x00, 0x00)
SIZE = 512
SS = 4                       # 超采样倍数，最后缩回去让边缘平滑


def rounded_mask(size, radius, ss=1):
    m = Image.new("L", (size * ss, size * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size * ss - 1, size * ss - 1),
                                        radius=radius * ss, fill=255)
    return m


def draw_glyph(d):
    """对角双箭头：一根粗杆 + 两个三角头，指向左下 / 右上。"""
    S = SS
    bar = 46 * S
    d.line([(196 * S, 316 * S), (316 * S, 196 * S)], fill=DARK, width=bar)
    for cx, cy in ((196 * S, 316 * S), (316 * S, 196 * S)):
        r = bar // 2
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=DARK)

    def head(tip, direction, length, width):
        dx, dy = direction
        n = (dx * dx + dy * dy) ** 0.5
        dx, dy = dx / n, dy / n
        bx, by = tip[0] - dx * length, tip[1] - dy * length
        px, py = -dy, dx
        d.polygon([tip, (bx + px * width / 2, by + py * width / 2),
                   (bx - px * width / 2, by - py * width / 2)], fill=DARK)

    head((104 * S, 408 * S), (-0.7071, 0.7071), 124 * S, 132 * S)
    head((408 * S, 104 * S), (0.7071, -0.7071), 124 * S, 132 * S)


def main():
    # 底板：竖向极浅的渐变 + 圆角
    big = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    grad = Image.new("RGBA", (SIZE * SS, SIZE * SS), PLATE + (255,))
    gd = ImageDraw.Draw(grad)
    for y in range(SIZE * SS):
        t = y / float(SIZE * SS)
        c = int(round(0xD2 - 12 * t))           # 顶部略亮、底部略暗，和另外五张一致
        gd.line([(0, y), (SIZE * SS, y)], fill=(c, c, c, 255))
    big.paste(grad, (0, 0), rounded_mask(SIZE, 104, SS))

    lay = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    draw_glyph(ImageDraw.Draw(lay))
    big.alpha_composite(lay)

    out = big.resize((SIZE, SIZE), Image.LANCZOS)
    hd_dir = os.path.join(ROOT, "hd", "gen", "ui")
    os.makedirs(hd_dir, exist_ok=True)
    out.save(os.path.join(hd_dir, NAME + ".png"))

    # 1 倍兜底（没有 hdpack 时直接用）
    ui_dir = os.path.join(ROOT, "core", "assets", "UI")
    out.resize((20, 20), Image.LANCZOS).save(os.path.join(ui_dir, NAME + ".png"))
    print("wrote hd/gen/ui/%s.png + assets/UI/%s.png" % (NAME, NAME))


if __name__ == "__main__":
    main()
