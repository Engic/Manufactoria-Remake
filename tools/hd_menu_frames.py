"""给主菜单顶部三个浅灰按钮图标补上黑外框，并把摄像机图案缩到 80%。

【v2.0.9 起已停用】这三个图标改由 `tools/hd_ui.py` 的 `i_camera_button()` /
`i_credits_button()` / `i_window_default()` 用与 Level Editor (`cog.png`) 完全相同的
`plate()` 底板重画（输出到 `hd/gen/ui/`，`tools/hd_build.py` 优先取它），本脚本仅作历史参考。

顶部一排六个按钮里，`cog` / `load_button` / `reset_button` 走 `tools/hd_ui.py` 的矢量底板
（圆角金属底板 + 墨线外边），而 `camera_button` / `credits_button` / `window_default` 三张
是浅灰平板、没有黑框，混在一起风格不齐：

- 黑外框：沿各自圆角方形轮廓的**内侧**画 24px 宽的墨线（512 尺寸下，与 160 尺寸矢量底板
  的 1.25 逻辑像素墨线等比例），外廓大小不变，所以不用改 manifest / 低清兜底尺寸。
- 摄像机：原图图案顶满整格（眼睛都贴到边了），先把外廓填成同色浅灰底板，再把原图整体缩到
  80% 居中贴回去，最后加框——视觉上就是摄像机图案缩到 80%、底板与其它按钮同大。
  原图的浅灰底板轮廓本身不规则，直接沿它描墨线会有几个凸起，所以摄像机重画成干净的圆角方形
  轮廓（`CAM_BOX` / `CAM_RADIUS`，与 credits / window 的圆角底板同一种形状），黑框自然平滑。
- 齿轮（`cog`）不走本脚本：它在 `tools/hd_ui.py` 的 `i_cog()` 里把半径直接乘了 0.8。

可重复运行：第一次运行会把当前未加工的原图备份到 `hd/gen/menu_src/`，之后每次都从备份
重新加工，不会越缩越小、黑框也不会越描越粗。若用 `tools/menu_icons.py` 或
`tools/hd_window_icon.py` 重建了原图，删掉 `hd/gen/menu_src/` 再跑一次本脚本即可。

    python tools/hd_menu_frames.py
"""

import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "hd", "gen", "menu_src")
GEN_MENU = os.path.join(ROOT, "hd", "gen", "menu")
GEN_UI = os.path.join(ROOT, "hd", "gen", "ui")
# 逻辑名字 -> 最终输出路径（相对 ROOT）
OUT = {
    "camera_button": os.path.join("hd", "gen", "menu", "camera_button.png"),
    "credits_button": os.path.join("hd", "gen", "menu", "credits_button.png"),
    "window_default": os.path.join("hd", "gen", "ui", "window_default.png"),
}
# 原始未加工图从哪来（第一次运行备份到 SRC_DIR）
ORIGIN = {
    "camera_button": OUT["camera_button"],
    "credits_button": OUT["credits_button"],
    "window_default": OUT["window_default"],
}

INK = (22, 22, 22)
BORDER = 24            # 512 尺寸下墨线宽（≈160 尺寸的 7.5px，与矢量底板一致）
CAMERA_SCALE = 0.8
PLATE = (204, 204, 204)
# 摄像机底板重画成干净的圆角方形（原图轮廓略歪，沿它描边会带凸起）
CAM_BOX = (24, 24, 488, 488)
CAM_RADIUS = 108
SS = 4


def clean_mask(size, box, radius, ss=SS):
    """超采样画一个干净的圆角方形轮廓（做底板 alpha 用）。"""
    w, h = size
    big = Image.new("L", (w * ss, h * ss), 0)
    x0, y0, x1, y1 = [v * ss for v in box]
    ImageDraw.Draw(big).rounded_rectangle((x0, y0, x1 - 1, y1 - 1),
                                          radius=radius * ss, fill=255)
    return big.resize(size, Image.LANCZOS)


def add_frame(im, border=BORDER):
    """沿不透明轮廓内侧描一圈墨线：外廓 alpha 不变，只改 RGB。"""
    alpha = im.getchannel("A")
    w, h = im.size
    # 画布外当成全透明再腐蚀：window_default 的底板本来就顶满 512 画布，
    # 不补透明边的话 MinFilter 会在画布边缘夹紧成 255，直边就描不上墨线。
    pad = border + 2
    padded = Image.new("L", (w + 2 * pad, h + 2 * pad), 0)
    padded.paste(alpha, (pad, pad))
    inner = padded.filter(ImageFilter.MinFilter(2 * border + 1)).crop(
        (pad, pad, pad + w, pad + h))
    ring = ImageChops.subtract(alpha, inner).filter(ImageFilter.GaussianBlur(0.6))
    ink = Image.new("RGBA", im.size, INK + (255,))
    out = Image.composite(ink, im, ring)
    out.putalpha(alpha)
    return out


def shrink_camera(im, scale=CAMERA_SCALE):
    """摄像机图案整体缩到 80% 居中，放在干净的圆角方形底板上。

    底板外廓用 clean_mask 重画（不用原图那圈略歪的轮廓），之后 add_frame 描出的墨线
    就是均匀平滑的圆角方框；缩小的原图自带同色浅灰底板，叠上去没有接缝。
    """
    w, h = im.size
    mask = clean_mask(im.size, CAM_BOX, CAM_RADIUS)
    plate = Image.new("RGBA", im.size, PLATE + (255,))
    plate.putalpha(mask)
    nw, nh = int(round(w * scale)), int(round(h * scale))
    small = im.resize((nw, nh), Image.LANCZOS)
    plate.alpha_composite(small, ((w - nw) // 2, (h - nh) // 2))
    plate.putalpha(mask)                   # 外轮廓严格取干净圆角方形
    return plate


def source(name):
    """取原始未加工图：有备份用备份，没有就先把当前的现存成品备份下来。"""
    os.makedirs(SRC_DIR, exist_ok=True)
    bak = os.path.join(SRC_DIR, name + ".png")
    if not os.path.exists(bak):
        cur = os.path.join(ROOT, ORIGIN[name])
        with Image.open(cur) as im:
            im.convert("RGBA").save(bak)
        print("backup", name, "->", os.path.relpath(bak, ROOT))
    with Image.open(bak) as im:
        return im.convert("RGBA")


def main():
    for name in ("camera_button", "credits_button", "window_default"):
        im = source(name)
        if name == "camera_button":
            im = shrink_camera(im)
        im = add_frame(im)
        dst = os.path.join(ROOT, OUT[name])
        im.save(dst)
        print("wrote", OUT[name], im.size)


if __name__ == "__main__":
    main()