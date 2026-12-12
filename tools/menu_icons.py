"""把主菜单五个按钮图标做成统一版式的 512 透明 PNG。

原版五个 20×20 按钮图标里，Reset!/Credits! 是"浅灰圆角方块 + 黑色图案"，
Education!/Level Editor! 的摄像机、齿轮其实也压在同一块浅灰底板上。
AI 重绘时摄像机、齿轮没带底板，为了菜单里五个图标观感一致，这里拿
Reset! 那张的底板当模板：把底板内部的图案按行抹掉（保留竖向渐变），
再把摄像机 / 齿轮缩小居中贴上去。

    python tools/menu_icons.py
"""

import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.path.join(ROOT, "hd", "gen", "keyed")
OUT = os.path.join(ROOT, "hd", "gen", "menu")
SIZE = 512

PLATE_SIZE = 0.94      # 图案占底板内框的比例
PLATE_SRC = "menu_reset_button.png"


def blank_plate():
    """从 Reset! 图标里取一块干净底板（去掉回转箭头，保留边框和渐变）。"""
    im = Image.open(os.path.join(KEY, PLATE_SRC)).convert("RGBA")
    px = im.load()
    w, h = im.size
    box = im.getbbox()
    x0, y0, x1, y1 = box
    inset = int((x1 - x0) * 0.10)          # 边框宽度留够
    ix0, iy0, ix1, iy1 = x0 + inset, y0 + inset, x1 - inset, y1 - inset
    for y in range(iy0, iy1):
        # 取该行紧贴左边框内侧的像素当底色，逐行填充 => 保留竖向渐变
        base = px[ix0, y]
        for x in range(ix0, ix1):
            px[x, y] = base
    return im


def fit_on_plate(plate, src):
    """把 src 的图案缩到 PLATE_SIZE 以内，居中贴到底板上。"""
    out = plate.copy()
    glyph = Image.open(os.path.join(KEY, src)).convert("RGBA")
    box = glyph.getbbox()
    glyph = glyph.crop(box)
    side = int(plate.width * PLATE_SIZE)
    k = min(side / glyph.width, side / glyph.height)
    glyph = glyph.resize((max(1, round(glyph.width * k)),
                          max(1, round(glyph.height * k))), Image.LANCZOS)
    pos = ((plate.width - glyph.width) // 2, (plate.height - glyph.height) // 2)
    out.alpha_composite(glyph, pos)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    plate = blank_plate()
    for src, dst in (("menu_camera_button.png", "camera_button.png"),
                     ("menu_cog.png", "cog.png")):
        im = fit_on_plate(plate, src)
        im.save(os.path.join(OUT, dst))
        print("built", dst, im.size)
    for src in ("menu_input_tab.png", "menu_reset_button.png",
                "menu_credits_button.png"):
        im = Image.open(os.path.join(KEY, src)).convert("RGBA")
        im.save(os.path.join(OUT, src.replace("menu_", "")))
        print("copy", src, im.size)


if __name__ == "__main__":
    main()
