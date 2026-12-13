"""调失败页两个面板的高度——直接改像素原图画 assets/Backgrounds/failure.png (320×240)。

    python tools/hd_failure_panels.py     # 只跑一次，改的是源头
    python tools/hd_text.py               # 之后照常换字（SPECS 框已按新位置写好）
    python tools/hd_build.py

要的效果：
  左栏 INPUT ROBOT 下边界抬到 y≈210，给左下角「返回」和「Re-run」两个按钮腾地方；
  中栏 OUTPUT ROBOT 下边界降到跟右栏 VALID OUTPUT 对齐。

面板内部是平涂色、和页面底色同值，边界只靠贴着下沿的一条 9 行暖色亮边，所以整块
上下平移、空白处抹平就行，圆角和亮边都还是原样：
  * 左栏——从中间空白处抽掉 29 行，下沿（含圆角）和标签一起上移到 204..210；
  * 中栏——从中间空白处插 22 行，下沿和标签一起下移，正好与右栏对齐。

重复执行会把改动再搬一次，只当一次性源头修改用。
"""

import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "assets", "Backgrounds", "failure.png")

FLAT = (114, 9, 10, 255)

LEFT_X = (0, 105)          # 左栏（含右侧那条竖向亮边）
LEFT_CUT_AT = 100          # 从这里切掉 29 行空白
LEFT_CUT_N = 29
MID_X = (103, 215)         # 中栏（含右侧那条竖向亮边）
MID_CUT_AT = 175           # 从这里整段下移
MID_SHIFT = 22


def main():
    im = Image.open(TARGET).convert("RGBA")

    # 1) 左栏：整体上移 29 行（下沿 233..239 -> 204..210，标签 225..231 -> 196..202）
    w = LEFT_X[1] - LEFT_X[0] + 1
    below = im.crop((LEFT_X[0], LEFT_CUT_AT + LEFT_CUT_N,
                     LEFT_X[1] + 1, im.height))
    im.paste(below, (LEFT_X[0], LEFT_CUT_AT))
    im.paste(Image.new("RGBA", (w, LEFT_CUT_N), FLAT),
             (LEFT_X[0], im.height - LEFT_CUT_N))

    # 2) 中栏：整体下移 22 行（下沿 208..216 -> 230..238，标签 198..216 -> 220..238）
    band = im.crop((MID_X[0], MID_CUT_AT, MID_X[1] + 1, im.height))
    im.paste(band, (MID_X[0], MID_CUT_AT + MID_SHIFT))

    im.save(TARGET)
    print("patched", TARGET)


if __name__ == "__main__":
    sys.exit(main())
