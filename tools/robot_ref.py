"""把 15×15 的像素机器人铺成洋红底参考图，交给 image_edit 重绘。

    python tools/robot_ref.py            # 缺的 23 个全出
    python tools/robot_ref.py lava fishbot
"""
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "core", "assets", "Robots")
OUT = os.path.join(ROOT, "hd", "ref")
K = 24                      # 放大倍数：15 → 360
PAD = 40
BG = (255, 0, 255, 255)

DONE = {"toaster", "coffee", "catbot", "rcbot", "tankbot", "metatron",
        "minirobo", "carbot", "android", "judge"}

ALL = ["academician", "admiral", "and", "android", "bearbot", "bird", "carbot",
       "catbot", "childbot", "coffee", "dogbot", "engineer", "fishbot", "flybot",
       "general", "gynoid", "hoverbot", "judge", "lava", "mech", "metatron",
       "minirobo", "officer", "ophanim", "pilot", "plane", "police", "rcbot",
       "realcarbot", "rocket", "rplane", "sailor", "seraphim", "shadesbot",
       "soldier", "spybot", "stiltsbot", "tankbot", "teacher", "teacher_m",
       "toaster"]


def build(name):
    im = Image.open(os.path.join(SRC, name + ".png")).convert("RGBA")
    big = im.resize((im.width * K, im.height * K), Image.NEAREST)
    canvas = Image.new("RGBA", (big.width + PAD * 2, big.height + PAD * 2), BG)
    canvas.paste(big, (PAD, PAD), big)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "robot_" + name + ".png")
    canvas.save(path)
    return path


def main():
    names = sys.argv[1:] or [n for n in ALL if n not in DONE]
    for n in names:
        print(build(n))


if __name__ == "__main__":
    main()
