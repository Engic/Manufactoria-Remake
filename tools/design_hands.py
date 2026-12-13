# -*- coding: utf-8 -*-
"""从用户给的米奇手套参考图里提取两只手型，重绘为干净的高清光标图。

做法：灰度二值 -> 从边框洪泛得到“外部” -> 取最大连通块为手套本体 ->
保留内部褶皱线 -> 重上色（纯白填充 + 深炭灰描边）-> 旋转/镜像 -> 输出 512/128。
"""
import os
from PIL import Image, ImageDraw, ImageFilter

P = ("D:/Weixin/xwechat_files/Fantadox_b2c3/temp/RWTemp/2026-12/"
     "9e20f478899dc29eb19741386f9343c8/")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shots", "design")
EDGE = (0x24, 0x21, 0x28)          # 深炭灰描边，跟参考图一致
WHITE = (255, 255, 255)


def outside_mask(dark):
    """从边框洪泛，返回“手套外部”掩膜（1=外部）。"""
    w, h = dark.size
    px = dark.load()
    seen = bytearray(w * h)
    stack = []
    for x in range(w):
        for y in (0, h - 1):
            if not px[x, y] and not seen[y * w + x]:
                seen[y * w + x] = 1
                stack.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not px[x, y] and not seen[y * w + x]:
                seen[y * w + x] = 1
                stack.append((x, y))
    while stack:
        x, y = stack.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h:
                i = ny * w + nx
                if not seen[i] and not px[nx, ny]:
                    seen[i] = 1
                    stack.append((nx, ny))
    return seen


def biggest_component(glove):
    """返回手套本体的外接框（按面积过滤掉参考图里的速度线等杂散笔画）。"""
    w, h = glove.size
    seen = glove.load()
    lab = bytearray(w * h)
    best, best_area, boxes = 0, 0, []
    for y in range(h):
        for x in range(w):
            i = y * w + x
            if seen[x, y] and not lab[i]:
                stack = [(x, y)]
                lab[i] = 1
                cnt = 0
                x0 = x1 = x
                y0 = y1 = y
                while stack:
                    cx, cy = stack.pop()
                    cnt += 1
                    x0, x1 = min(x0, cx), max(x1, cx)
                    y0, y1 = min(y0, cy), max(y1, cy)
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h:
                            j = ny * w + nx
                            if seen[nx, ny] and not lab[j]:
                                lab[j] = 1
                                stack.append((nx, ny))
                if cnt > best_area:
                    best_area, best = cnt, (x0, y0, x1, y1)
    return best


def extract(path, box=None, thr=120):
    im = Image.open(path).convert("L")
    if box:
        im = im.crop(box)
    w, h = im.size
    dark = im.point(lambda v: 255 if v < thr else 0)
    out = outside_mask(dark)
    glove = Image.frombytes("L", (w, h), bytes(255 if not v else 0 for v in out))
    bx = biggest_component(glove)            # 只留最大块 -> 本体 + 内部褶皱
    return im.crop(bx), bx


def render(src_gray, size=512, rotate=0.0, flip=False, pad=0.94):
    """把灰度原图重绘为 白填充 + 炭灰描边 的平涂图。"""
    w, h = src_gray.size
    s = 1024
    k = s / max(w, h) * 2
    big = src_gray.resize((int(w * k), int(h * k)), Image.LANCZOS)
    bw, bh = big.size
    big = big.filter(ImageFilter.GaussianBlur(1.1))
    dark = big.point(lambda v: 255 if v < 140 else 0)
    out = outside_mask(dark)
    body = Image.frombytes("L", (bw, bh), bytes(0 if v else 255 for v in out))
    body = body.filter(ImageFilter.MedianFilter(3))
    g = big.filter(ImageFilter.MedianFilter(3))
    lines = g.point(lambda v: 255 if v < 145 else 0).filter(ImageFilter.MedianFilter(3))

    art = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    art.paste(Image.new("RGBA", (bw, bh), WHITE + (255,)), mask=body)
    art.paste(Image.new("RGBA", (bw, bh), EDGE + (255,)), mask=lines)
    # 描边只保留落在本体附近的，避免外部杂线
    art.putalpha(Image.composite(art.getchannel("A"), Image.new("L", (bw, bh), 0), body))

    bb = art.getbbox()
    art = art.crop(bb)
    aw, ah = art.size
    scale = (s * pad) / max(aw, ah)
    art = art.resize((int(aw * scale), int(ah * scale)), Image.LANCZOS)
    if flip:
        art = art.transpose(Image.FLIP_LEFT_RIGHT)
    if rotate:
        art = art.rotate(rotate, resample=Image.BICUBIC, expand=True)
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    canvas.alpha_composite(art, ((s - art.width) // 2, (s - art.height) // 2))
    return canvas


def save(art, name):
    art.save(os.path.join(OUT, name + "_512.png"))
    art.resize((128, 128), Image.LANCZOS).save(os.path.join(OUT, name + ".png"))


if __name__ == "__main__":
    # 抓手：淡紫参考图第 4 行第 1 个（手背朝观众、腕口在左、指节有褶皱）
    fist_src, _ = extract(P + "9dfea625e7bcbe1effcacbe779b57a70.jpg", (40, 770, 350, 1018))
    save(render(fist_src, rotate=90), "fist_cursor")

    # 指向：单只大图（食指朝上、手背有褶皱、腕口在右下），水平镜像让拇指在右
    point_src, _ = extract(P + "e1db179362c25545b2ddb22d4d335e1f.jpg")
    save(render(point_src, rotate=0, flip=True), "point_cursor")
    print("saved fist/point")
