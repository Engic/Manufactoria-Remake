"""把 AI 出的白底设计稿扣成透明底并归一化到 512 格（设计用，不接游戏）。"""
import sys
from PIL import Image, ImageDraw


def key_white(path, out, size=512, margin=0.0):
    im = Image.open(path).convert("RGBA")
    ImageDraw.floodfill(im, (0, 0), (0, 0, 0, 0), thresh=44)
    ImageDraw.floodfill(im, (im.width - 1, 0), (0, 0, 0, 0), thresh=44)
    ImageDraw.floodfill(im, (0, im.height - 1), (0, 0, 0, 0), thresh=44)
    ImageDraw.floodfill(im, (im.width - 1, im.height - 1), (0, 0, 0, 0), thresh=44)
    # 去掉仍残留的近白像素（抗锯齿halo），只在 alpha 边缘生效
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and r > 236 and g > 236 and b > 236:
                px[x, y] = (255, 255, 255, 0)
    bbox = im.getbbox()
    im = im.crop(bbox)
    w, h = im.size
    k = min(size, size) * (1 - margin) / max(w, h)
    im = im.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    canvas.save(out)
    print(out, canvas.size, "bbox", bbox)


if __name__ == "__main__":
    for src, dst in [("shots/design/g_writer.png", "shots/design/k_writer.png"),
                     ("shots/design/g_branch.png", "shots/design/k_branch.png"),
                     ("shots/design/g_hand_point.png", "shots/design/k_hand_point.png")]:
        key_white(src, dst)
