"""三个天使关卡的希伯来字母图标（原版就是这三个词的首字母）。

    python tools/hd_letters.py

seraphim = שָׂרָף → ש
ophanim  = אוֹפָן → א
metatron = מטטרון → מ
金色渐变字身 + 深金描边 + 柔和黄光晕，和前面的 Q 版卡通图标同一套观感。
"""

import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "hd", "gen", "keyed3")
SIZE = 1024

LETTERS = {
    "seraphim": "\u05e9",   # ש
    "ophanim": "\u05d0",    # א
    "metatron": "\u05de",   # מ
}

FONT_PATH = "C:/Windows/Fonts/timesbd.ttf"     # Times New Roman Bold（带希伯来字形）
FONT_SIZE = 700


def gradient(size, top=(255, 236, 160), bottom=(196, 132, 24)):
    g = Image.new("RGB", (1, size[1]))
    d = ImageDraw.Draw(g)
    for y in range(size[1]):
        t = y / max(1, size[1] - 1)
        d.point((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return g.resize(size)


def build(ch):
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    # 先量一下字宽，保证居中
    box = font.getbbox(ch, stroke_width=16)
    tw, th = box[2] - box[0], box[3] - box[1]
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ox = (SIZE - tw) // 2 - box[0]
    oy = (SIZE - th) // 2 - box[1]

    # 1) 光晕：粗一圈的黄色字 + 大半径模糊
    glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(glow).text((ox, oy), ch, font=font, fill=(255, 214, 90, 210),
                              stroke_width=40, stroke_fill=(255, 214, 90, 190))
    glow = glow.filter(ImageFilter.GaussianBlur(46))
    canvas.alpha_composite(glow)

    # 2) 深色外描边（趁在渐变前面画，做出"描边包着字"的层次）
    edge = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(edge).text((ox, oy), ch, font=font, fill=(46, 32, 12, 255),
                              stroke_width=26, stroke_fill=(46, 32, 12, 255))
    edge = edge.filter(ImageFilter.GaussianBlur(1.2))
    canvas.alpha_composite(edge)

    # 3) 字身：金色渐变，去掉描边宽度内的部分
    body_mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(body_mask).text((ox, oy), ch, font=font, fill=255)
    body = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    body.paste(gradient((SIZE, SIZE)), (0, 0), body_mask)
    # 顶部一点高光
    hi = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(hi).text((ox, oy - 8), ch, font=font, fill=(255, 255, 230, 90))
    body.alpha_composite(hi.filter(ImageFilter.GaussianBlur(9)))
    canvas.alpha_composite(body)
    return canvas


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, ch in LETTERS.items():
        img = build(ch)
        img.save(os.path.join(OUT, name + ".png"))
        print(name, ch, img.size)


if __name__ == "__main__":
    main()
