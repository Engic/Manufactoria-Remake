"""画盘面的 undo / redo 按钮图标（16×16 像素画，钩形箭头）。

和右侧旋转列的 cw_button / flip_button / ccw_button 完全同一套画法：直接借
cw_button.png 的黑色圆角边框和灰色渐变当底板（黑色像素里挑出与透明区连通的
那一圈就是边框，其余是画在里面的符号），只把中间的符号换成钩形箭头；redo 取镜像。
HD 版本就是把这张 16×16 原样放大 32 倍（NEAREST），和其它图标一致。

    python tools/hd_undo_redo.py && python tools/hd_build.py
"""

import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = 16
FRAME_SRC = os.path.join(ROOT, "assets", "UI", "cw_button.png")

UNDO_GLYPH = set()
for _x in range(6, 11):                 # 横杆
    UNDO_GLYPH.add((_x, 6))
    UNDO_GLYPH.add((_x, 7))
for _y in range(6, 12):                 # 右边往下折的竖杆
    UNDO_GLYPH.add((10, _y))
    UNDO_GLYPH.add((11, _y))
for _y, _xs in {4: [6], 5: [5, 6], 6: [4, 5, 6],      # 朝左的箭头
                7: [4, 5, 6], 8: [5, 6], 9: [6]}.items():
    for _x in _xs:
        UNDO_GLYPH.add((_x, _y))


def frame_mask(px):
    """黑像素里与透明区连通的那一圈 = 边框（中间的符号不算）。"""
    def dark(p):
        return p[3] >= 40 and p[0] < 60

    outside = [(x, y) for x in range(N) for y in range(N) if px[x, y][3] < 40]
    frame, stack = set(), []
    for x, y in outside:
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < N and 0 <= ny < N and dark(px[nx, ny]) and (nx, ny) not in frame:
                frame.add((nx, ny))
                stack.append((nx, ny))
    while stack:
        x, y = stack.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < N and 0 <= ny < N and dark(px[nx, ny]) and (nx, ny) not in frame:
                frame.add((nx, ny))
                stack.append((nx, ny))
    return frame


def plate_fill(x, y):
    """底板：照 cw_button 那道左上亮、右下暗的渐变重建（原件的符号带着阴影，
    直接沿用原像素会把阴影留在新符号旁边）。"""
    v = int(round(236 - (x + y) * 2.0))
    v = max(178, min(238, v))
    return (v, v, v, 255)


def build(name, mirror=False):
    src = Image.open(FRAME_SRC).convert("RGBA")
    sx = src.load()
    frame = frame_mask(sx)

    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    px = img.load()
    for y in range(N):
        for x in range(N):
            if (x, y) in frame:
                px[x, y] = sx[x, y]
            elif sx[x, y][3] < 40:
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = plate_fill(x, y)

    glyph = set(UNDO_GLYPH)
    if mirror:
        glyph = {(N - 1 - x, y) for x, y in glyph}
    for x, y in glyph:
        px[x, y] = (0, 0, 0, 255)

    img.save(os.path.join(ROOT, "assets", "UI", name + ".png"))
    hd_dir = os.path.join(ROOT, "hd", "gen", "ui")
    os.makedirs(hd_dir, exist_ok=True)
    img.resize((N * 32, N * 32), Image.NEAREST).save(
        os.path.join(hd_dir, name + ".png"))          # 512×512，和别的图标一致
    print("wrote assets/UI/%s.png (16) + hd/gen/ui/%s.png (512)" % (name, name))


def main():
    build("undo")
    build("redo", mirror=True)


if __name__ == "__main__":
    main()
