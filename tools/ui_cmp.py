"""出界面图标的前后对照图：每个图标上排原版像素、下排高清重画，统一按 4 倍显示。

    python tools/ui_cmp.py shots/hd_cmp_ui.png
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = 4
TH = 20 * K                     # 统一显示高度（20 逻辑像素 × 4）
font = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 16)
hfont = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 21)

GROUPS = [
    ("运行 / 传输", ["run", "play", "stop", "pause", "clear", "back", "retry"]),
    ("工具", ["edit", "floppy", "new", "huh", "garbage", "cog", "x"]),
    ("旋转与开关", ["cw_button", "ccw_button", "flip_button", "dial_on", "dial_off"]),
    ("调色 / 计数", ["grey_up", "green_up", "red_up", "yellow_up", "blue_up",
                     "plus_up", "minus_up", "hotkey"]),
    ("滚动与滑杆", ["scroll_up", "scroll_down", "slider", "sliderbar", "select_icon"]),
    ("书架与纸片", ["levelbutton_border", "levelbutton_cover", "input_tab", "output_tab",
                    "reset_button"]),
]


def load(name, hd):
    d = "hd/gen/ui" if hd else os.path.join("core", "assets", "UI")
    p = os.path.join(ROOT, d, name + ".png")
    if not os.path.exists(p):
        return None
    im = Image.open(p).convert("RGBA")
    scale = TH / float(im.height) if not hd else TH / 20.0 / (im.height / 20.0)
    tw = max(1, int(round(im.width * (TH / float(im.height)))))
    return im.resize((tw, TH), Image.LANCZOS if hd else Image.NEAREST)


pad = 16
lab_w = 140
rows = [(t, [n for n in ns if load(n, False) and load(n, True)]) for t, ns in GROUPS]
row_h = TH + 12
width = max(lab_w + sum(load(n, True).width + pad for n in ns) for _t, ns in rows) + 30
height = 40 + sum(24 + row_h * 2 + 12 for _t, _ns in rows)
sheet = Image.new("RGB", (width, height), (32, 32, 32))
d = ImageDraw.Draw(sheet)
d.text((12, 8), "界面图标：上排原版像素 / 下排高清重画", font=hfont, fill=(235, 235, 235))
y = 40
for title, names in rows:
    d.text((12, y), title, font=font, fill=(140, 190, 250))
    y += 22
    for hd in (False, True):
        x = 12 + lab_w
        for n in names:
            im = load(n, hd)
            sheet.paste(im, (x, y), im)
            x += im.width + pad
        d.text((16, y + TH // 2 - 9), "高清" if hd else "像素", font=font,
               fill=(185, 185, 185))
        y += TH + 6
    y += 8
out = sys.argv[1]
sheet.save(out)
print(out, sheet.size)
