"""工具盘底板 + 选择工具图标的高清重画（8 倍）。

要解决的问题（用户反馈）：
  1. 激活态的底板 selection_box 原图只有 1 像素黑框、非激活的 nonselection_box 是
     2 像素黑框，所以「选中的那一格」边框明显比别的格子细。这里两种底板统一成
     2 逻辑像素黑框，只靠底色区分（白 = 该工具选中，灰 = 未选中）。
  2. select_icon 原图 16x16 里的小方框偏左上、外框线也细，放在 19x19 的格子里
     看着是歪的。这里按格内居中重画：黑轮廓 2 逻辑像素 + 浅色斜面 + 灰色窗口，
     线宽与垃圾桶等图标同一套语汇。

输出（都进 hd/gen/ui/，再跑 tools/hd_build.py 进 hdpack）：
  selection_box.png     152x152  f=8  -> 逻辑 19x19（白底）
  nonselection_box.png  152x152  f=8  -> 逻辑 19x19（灰底）
  select_icon.png       128x128  f=8  -> 逻辑 16x16

    python tools/hd_palette.py
"""

import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "hd", "gen", "ui")

K = 8                      # 每逻辑像素 8 像素
BOX = 19 * K               # 底板 152
ICON = 16 * K              # 图标 128

BLACK = (0x1c, 0x1c, 0x1c, 255)
GREY_FACE = (0x7e, 0x7e, 0x7e, 255)      # 原版 nonselection_box 的底色
WHITE_FACE = (0xff, 0xff, 0xff, 255)
BEVEL = (0xd8, 0xd8, 0xd8, 255)
WINDOW = (0x8c, 0x8c, 0x8c, 255)


def box(fill):
    """原版底板是直角方框，这里保持直角——元件图自己也是直角，圆角会显得不搭。"""
    im = Image.new("RGBA", (BOX, BOX), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, BOX - 1, BOX - 1], fill=BLACK)
    d.rectangle([2 * K, 2 * K, BOX - 1 - 2 * K, BOX - 1 - 2 * K], fill=fill)
    return im


def select_icon():
    """选中框图标：黑轮廓 + 浅斜面 + 灰窗口。

    在原版里它是 16x16 画布上一个约 14x10 的小方框、四周留白；这里按同样的比例
    重画，并且严格摆在画布正中（原图偏左上）。四周留白是必须的——贴边的话轮廓线
    会和格子的黑边粘成一个大黑框，「小方框」的意思就没了。
    """
    im = Image.new("RGBA", (ICON, ICON), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    R = 1.25 * K                              # 轮廓与斜面各自 1.25 逻辑像素
    outer = [1.5 * K, 3.5 * K, ICON - 1 - 1.5 * K, ICON - 1 - 3.5 * K]   # 13x9 逻辑
    d.rounded_rectangle(outer, radius=1.5 * K, fill=BLACK)
    mid = [outer[0] + R, outer[1] + R, outer[2] - R, outer[3] - R]
    d.rounded_rectangle(mid, radius=K, fill=BEVEL)
    inner = [mid[0] + R, mid[1] + R, mid[2] - R, mid[3] - R]
    d.rounded_rectangle(inner, radius=K // 2, fill=WINDOW)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, im in (("selection_box", box(WHITE_FACE)),
                     ("nonselection_box", box(GREY_FACE)),
                     ("select_icon", select_icon())):
        p = os.path.join(OUT, name + ".png")
        im.save(p)
        print("%-20s %s" % (name + ".png", im.size))


if __name__ == "__main__":
    main()
