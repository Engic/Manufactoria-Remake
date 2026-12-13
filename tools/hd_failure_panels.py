"""把失败页三条栏目改成一样高（上沿不动，下沿统一到 y≈210）。

    python tools/hd_failure_panels.py     # 只跑一次，改的是源头
    python tools/hd_text.py
    python tools/hd_build.py

原版三栏是烘在位图里的，高度各不同（左 232 / 中 216 / 右 227），下边界只靠贴着
下沿的一条暖色亮边区分，内部平涂色跟页面底色同值。这里：

1. 把 196~210 整段按第 190 行逐列填平（抹掉原来三段 `... ROBOT` 标签和旧下沿，
   竖着的暗边、亮缝保持不变）；
2. 211 行往下全部涂成页面色；
3. 用左栏原来那条亮边（7~102 列，含两端的圆角与亮缝）横向缩放，贴到三栏各自的
   宽度上，统一落在 204~210。

标签文字改成由 `FailureState` 用同一字号、同一高度画（见 states.py），位图里不再留字。
重复执行会把改动再搬一次，只当一次性源头修改用。
"""

import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "assets", "Backgrounds", "failure.png")

FLAT = (114, 9, 10, 255)

RIM_SRC = (7, 102, 233, 239)     # 左栏原来那条下沿亮边（含两端圆角/亮缝）
RIM_AT = 204                     # 三栏统一的新下沿：204..210
TOP_SRC = (7, 102, 8, 17)        # 左栏上沿那道暗渐变（含两端圆角）
TOP_AT = 8                       # 三栏统一的新上沿：8..17
ROW_REF = 190                    # 逐列取色的参考行（空白、无字）
KEEP_UNTIL = 195                 # 这行以上不动
FLAT_FROM = 211                  # 这行往下涂平

PANELS = [
    (7, 102),      # 左栏
    (106, 213),    # 中栏
    (216, 313),    # 右栏
]


def main():
    im = Image.open(TARGET).convert("RGBA")
    px = im.load()
    w, h = im.size

    rim = im.crop((RIM_SRC[0], RIM_SRC[2], RIM_SRC[1] + 1, RIM_SRC[3] + 1))
    top = im.crop((TOP_SRC[0], TOP_SRC[2], TOP_SRC[1] + 1, TOP_SRC[3] + 1))

    # 1) 196..210 按第 190 行逐列填平
    ref = [px[x, ROW_REF] for x in range(w)]
    for y in range(KEEP_UNTIL + 1, FLAT_FROM):
        for x in range(w):
            px[x, y] = ref[x]
    # 2) 211 以下涂平
    for y in range(FLAT_FROM, h):
        for x in range(w):
            px[x, y] = FLAT

    # 3) 三栏统一：上沿都用左栏那道暗渐变，下沿都用左栏那条亮边
    for x0, x1 in PANELS:
        w = x1 - x0 + 1
        for y in range(0, TOP_AT + top.height):
            for x in range(x0, x1 + 1):
                px[x, y] = FLAT
        im.paste(top.resize((w, top.height), Image.LANCZOS), (x0, TOP_AT))
        im.paste(rim.resize((w, rim.height), Image.LANCZOS), (x0, RIM_AT))

    im.save(TARGET)
    print("patched", TARGET)


if __name__ == "__main__":
    sys.exit(main())
