"""出三张设计对照图：元件（原版 vs 高清）、光标、45px 盘面预演。"""
import os
from PIL import Image, ImageDraw, ImageFont

D = "shots/design"
FONT = "C:/Windows/Fonts/msyh.ttc"


def f(size, bold=False):
    return ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc" if bold else FONT, size)


COMP = [
    ("belt_l_0", "传送带 朝左", "Components/belt_l.png", (0, 0, 15, 15)),
    ("belt_r_0", "传送带 朝右", "Components/belt_r.png", (0, 0, 15, 15)),
    ("belt_u_0", "传送带 朝上", "Components/belt_u.png", (0, 0, 15, 15)),
    ("belt_d_0", "传送带 朝下", "Components/belt_d.png", (0, 0, 15, 15)),
    ("push_b_l", "写入器 蓝", "Components/push_b_l.png", None),
    ("push_r_l", "写入器 红", "Components/push_r_l.png", None),
    ("push_g_l", "写入器 绿", "Components/push_g_l.png", None),
    ("push_y_l", "写入器 黄", "Components/push_y_l.png", None),
    ("pull_rb_l", "分支器 蓝红 左", "Components/pull_rb_l.png", None),
    ("pull_rb_r", "分支器 蓝红 右", "Components/pull_rb_r.png", None),
    ("pull_gy_l", "分支器 绿黄 左", "Components/pull_gy_l.png", None),
    ("pull_gy_r", "分支器 绿黄 右", "Components/pull_gy_r.png", None),
    ("source", "机器人入口（8 帧）", "Components/pipe.png", (0, 0, 15, 15)),
    ("dest", "机器人出口（6 帧）", "Components/shaft.png", (0, 0, 15, 15)),
]


def mirror(src, dst):
    Image.open(src).convert("RGBA").transpose(Image.FLIP_LEFT_RIGHT).save(dst)


def sheet_components():
    cell_w, cell_h = 210, 230
    cols, rows = 4, 3
    pad = 16
    W = cols * cell_w + pad
    H = rows * cell_h + pad + 40
    im = Image.new("RGBA", (W, H), (0xef, 0xee, 0xea, 255))
    d = ImageDraw.Draw(im)
    d.text((pad, 10), "元件图标：左＝原版 15px 放大　右＝高清设计（512→112）　pull_01 仅见于原版注释，已弃用",
           font=f(16, True), fill=(20, 20, 20))
    for i, (name, label, orig, box) in enumerate(COMP):
        cx = pad + (i % cols) * cell_w
        cy = 44 + (i // cols) * cell_h
        if (i // cols) % 2 == 0:
            d.rounded_rectangle((cx + 2, cy + 2, cx + cell_w - 8, cy + cell_h - 8),
                                radius=10, fill=(0xdd, 0xdc, 0xd6))
        art = Image.open(os.path.join(D, name + ".png")).convert("RGBA")
        im.alpha_composite(art.resize((116, 116), Image.BOX), (cx + 8, cy + 12))
        o = Image.open(os.path.join("core", "assets", orig)).convert("RGBA")
        if box:
            o = o.crop(box)
        im.alpha_composite(o.resize((58, 58), Image.NEAREST), (cx + 134, cy + 62))
        d.text((cx + 8, cy + 140), label, font=f(15), fill=(20, 20, 20))
        d.text((cx + 8, cy + 162), name, font=f(13), fill=(90, 90, 86))
        d.text((cx + 8, cy + 184), "45px 实战 →", font=f(13), fill=(90, 90, 86))
        im.alpha_composite(art.resize((45, 45), Image.BOX), (cx + 96, cy + 172))
    im.save(os.path.join(D, "sheet_components.png"))
    print("sheet_components", im.size)


CURS = [
    ("select_cursor", "选区准星", "select_cursor.png", "SELECT_CURSOR · 热点(8,8)"),
    ("move_cursor", "整组移动", "move_sprite.png", "MOVE_CURSOR · 热点(8,8)"),
    ("fist_cursor", "抓取（看手背）", "clenched_hand.png", "SUPER_CLENCHED · 热点(2,4)"),
    ("point_cursor", "指向（看手背）", "open_hand.png", "原版未使用 · 热点(0,0)"),
    ("x_cursor", "不可放置", "x.png", "X_CURSOR · 热点(5,5)"),
]


def sheet_cursors():
    cell = 210
    W, H = cell * 3 + 20, cell * 2 + 70
    im = Image.new("RGBA", (W, H), (0x2e, 0x2e, 0x2a, 255))
    d = ImageDraw.Draw(im)
    d.text((16, 12), "鼠标形象：每格 = 高清 Q 版设计（右下小图 = 原版放大）", font=f(17, True),
           fill=(240, 240, 236))
    for i, (name, label, orig, note) in enumerate(CURS):
        cx = 10 + (i % 3) * cell
        cy = 46 + (i // 3) * cell
        art = Image.open(os.path.join(D, name + ".png")).convert("RGBA")
        im.alpha_composite(art.resize((124, 124), Image.BOX), (cx + 10, cy + 2))
        o = Image.open(os.path.join("core", "assets", "UI", orig)).convert("RGBA")
        im.alpha_composite(o.resize((40, 40), Image.NEAREST), (cx + 132, cy + 84))
        d.rectangle((cx + 130, cy + 82, cx + 174, cy + 126), outline=(90, 90, 84))
        d.text((cx + 12, cy + 132), label, font=f(15, True), fill=(240, 240, 236))
        d.text((cx + 12, cy + 154), note, font=f(12), fill=(150, 150, 140))
    im.save(os.path.join(D, "sheet_cursors.png"))
    print("sheet_cursors", im.size)


def mock_board():
    T = 45
    cols, rows = 9, 6
    im = Image.new("RGBA", (cols * T + 30, rows * T + 30), (0xa1, 0xa1, 0xa1, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((15, 15, 15 + cols * T, 15 + rows * T), fill=(0xcc, 0xcc, 0xc8))
    for i in range(cols + 1):
        d.line([(15 + i * T, 15), (15 + i * T, 15 + rows * T)], fill=(0x9a, 0x9a, 0x96))
    for j in range(rows + 1):
        d.line([(15, 15 + j * T), (15 + cols * T, 15 + j * T)], fill=(0x9a, 0x9a, 0x96))
    lay = [(0, 1, "source"),
           (1, 1, "belt_r_0"), (2, 1, "belt_r_1"), (3, 1, "push_b_l"), (4, 1, "belt_r_2"),
           (5, 1, "pull_rb_l"), (6, 1, "belt_r_3"), (7, 1, "belt_r_0"),
           (7, 2, "belt_d_0"), (7, 3, "belt_d_1"), (7, 4, "dest"),
           (3, 2, "belt_d_2"),
           (3, 3, "belt_u_0"), (3, 4, "push_y_l"),
           (1, 4, "push_r_l"), (2, 4, "belt_u_1"), (4, 4, "pull_rb_l"),
           (5, 4, "belt_u_2"), (6, 4, "pull_gy_l")]
    for cx, cy, n in lay:
        p = os.path.join(D, n + ".png")
        if not os.path.exists(p):
            continue
        im.alpha_composite(Image.open(p).convert("RGBA").resize((T, T), Image.BOX),
                           (15 + cx * T, 15 + cy * T))
    # 光标示例
    cur = Image.open(os.path.join(D, "select_cursor.png")).convert("RGBA")
    im.alpha_composite(cur.resize((40, 40), Image.LANCZOS), (15 + 5 * T + 4, 15 + 2 * T + 6))
    im.save(os.path.join(D, "mock_board.png"))
    print("mock_board", im.size)


if __name__ == "__main__":
    sheet_components()
    sheet_cursors()
    mock_board()
