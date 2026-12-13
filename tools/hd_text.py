"""素材高清化：所有 PNG ×4 最近邻放大；带像素字的再擦掉重画成 Consolas Bold。

只读 assets/，输出：
    hd/x4/        全部素材 ×4（忠实像素，不插值）
    hd/x4-text/   带字的那些，×4 + 字换成 Consolas Bold

    python tools/hd_text.py            # 全部
    python tools/hd_text.py t1 tab1     # 只做路径里含这些片段的

spec 字段：
    path   相对 assets/ 的路径
    parts  若干段文字，每段 text + box(x0,y0,x1,y1) 局部区域 + fg + mode + thr
    replace=True 时忽略原图内容，整张按 parts 重新画（给整张都是字的图用）
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
OUT_PLAIN = os.path.join(ROOT, "hd", "x4")
OUT_TEXT = os.path.join(ROOT, "hd", "x4-text")
OUT_SMOOTH = os.path.join(ROOT, "hd", "smooth")
FONT_PATH = r"C:\Windows\Fonts\consolab.ttf"
S = 4

SPECS = [
    # 书架上的文件夹签条（斜的像素字，重排成正体）
    dict(path="UI/t0.png", parts=[dict(shrink=0.88, text="Intro.", box=(8, 4, 44, 17))]),
    dict(path="UI/t1.png", parts=[dict(shrink=0.88, text="Branch", box=(4, 4, 46, 17))]),
    dict(path="UI/t2.png", parts=[dict(shrink=0.88, text="Writing", box=(4, 4, 46, 18))]),
    dict(path="UI/t3.png", parts=[dict(shrink=0.88, text="Colors", box=(6, 4, 44, 17))]),
    dict(path="UI/t4.png", parts=[dict(shrink=0.88, text="Binary", box=(6, 4, 44, 18))]),
    dict(path="UI/t5.png", parts=[dict(shrink=0.88, text="Epilog.", box=(8, 4, 46, 18))]),
    dict(path="UI/tab1.png", parts=[dict(shrink=0.88, text="Orientation", box=(10, 4, 76, 16))]),
    dict(path="UI/tab2.png", parts=[dict(shrink=0.88, text="Writing", box=(10, 4, 76, 16))]),
    dict(path="UI/tab3.png", parts=[dict(shrink=0.88, text="Colors", box=(10, 4, 76, 16))]),
    dict(path="UI/tab4.png", parts=[dict(shrink=0.88, text="Binary", box=(10, 4, 76, 16))]),
    # 背景里的小字
    dict(path="Backgrounds/folders.png",
         parts=[dict(text="MANUFACTORIA PROJECT", box=(24, 10, 96, 26))]),
    dict(path="Backgrounds/success.png",
         parts=[dict(text="Your machine passed all tests!", box=(80, 24, 240, 44))]),
    dict(path="Backgrounds/failure.png", parts=[
        # 左下角要放返回 + Re-run：左栏下边界抬高了，标签跟着上移（见 hd_failure_panels.py）
        dict(text="INPUT ROBOT", box=(10, 182, 98, 202), mode="bright",
             fg=(228, 228, 228)),
        dict(text="OUTPUT ROBOT", box=(112, 220, 214, 238), mode="bright",
             fg=(228, 228, 228)),
        dict(text="VALID OUTPUT", box=(216, 220, 316, 238), mode="bright",
             fg=(228, 228, 228)),
    ]),
    # 整张只有 CREDITS 一个词：直接重画（原字是白色描边镂空体）
    dict(path="Backgrounds/credits.png", replace=True, bg=(0, 0, 0, 0), parts=[
        dict(text="CREDITS", box=(4, 2, 296, 44), fg=(226, 226, 226),
             stroke=(0, 0, 0), stroke_width=3, spread=True),
    ]),
]


def luma(p):
    return (p[0] * 299 + p[1] * 587 + p[2] * 114) // 1000


def build_mask(img, box, mode="dark", thr=60):
    """在这一块区域里找字：dark 按「三通道最大值都小」判黑字；
    bright 按「比本行中位亮度亮 35 以上」判浅色字。"""
    px = img.load()
    x0, y0, x1, y1 = box
    mask = [[False] * img.width for _ in range(img.height)]
    for y in range(y0, min(y1, img.height - 1) + 1):
        row = [luma(px[x, y]) for x in range(x0, min(x1, img.width - 1) + 1)
               if px[x, y][3] > 40]
        base = sorted(row)[len(row) // 2] if row else 0
        for x in range(x0, min(x1, img.width - 1) + 1):
            p = px[x, y]
            if p[3] <= 40:
                continue
            if mode == "bright":
                mask[y][x] = luma(p) > base + 35
            else:
                mask[y][x] = max(p[0], p[1], p[2]) < thr
    return mask


def line_boxes(mask, box, gap=2):
    x0, y0, x1, y1 = box
    groups, start, blank = [], None, 0
    for y in range(y0, min(y1, mask.__len__() - 1) + 1):
        filled = any(mask[y][x0:x1 + 1])
        if filled:
            if start is None:
                start = y
            blank = 0
        elif start is not None:
            blank += 1
            if blank >= gap:
                groups.append((start, y - blank))
                start, blank = None, 0
    if start is not None:
        groups.append((start, min(y1, len(mask) - 1)))
    out = []
    for gy0, gy1 in groups:
        xs = [x for y in range(gy0, gy1 + 1) for x in range(x0, x1 + 1) if mask[y][x]]
        if xs:
            out.append((min(xs), gy0, max(xs), gy1))
    return out


def erase(img, mask, box, pad=1):
    """把这一行字所在的一条带子整条抹成背景。

    取框外左右各两个像素的颜色线性插值填进去——背景是平涂或纵向渐变时看不出接缝，
    比只填「判定为字的像素」干净（不会留抗锯齿残影）。
    """
    px = img.load()
    w, h = img.size
    x0, y0, x1, y1 = box
    for y in range(max(0, y0 - pad), min(h, y1 + pad + 1)):
        left = px[max(0, x0 - 2), y]
        right = px[min(w - 1, x1 + 2), y]
        span = max(1, x1 - x0 + 1 + 2 * pad)
        for i, x in enumerate(range(max(0, x0 - pad), min(w, x1 + pad + 1))):
            t = i / float(span)
            px[x, y] = (int(left[0] + (right[0] - left[0]) * t),
                        int(left[1] + (right[1] - left[1]) * t),
                        int(left[2] + (right[2] - left[2]) * t), 255)


def fit_font(text, box_w, box_h):
    best = ImageFont.truetype(FONT_PATH, 6)
    for size in range(6, 240):
        f = ImageFont.truetype(FONT_PATH, size)
        l, t, r, b = f.getbbox(text)
        if (r - l) > box_w or (b - t) > box_h * 1.5:
            break
        best = f
    return best


def draw_part(d, part, box):
    dy = part.get("dy", 0) * S          # 允许把整行字画到别的高度（框只用来找原字）
    X0, Y0 = box[0] * S, box[1] * S + dy
    X1, Y1 = (box[2] + 1) * S, (box[3] + 1) * S + dy
    shrink = part.get("shrink", 1.0)
    font = fit_font(part["text"], (X1 - X0) * shrink, (Y1 - Y0) * shrink)
    fg = part.get("fg", (0, 0, 0))
    stroke = part.get("stroke_width", 0)
    cy = (Y0 + Y1) / 2.0
    if part.get("spread"):
        # 逐字拉开到整条宽度（原版 CREDITS 是撑满横幅的字距）
        widths = [font.getlength(ch) for ch in part["text"]]
        total = sum(widths)
        gap = (X1 - X0 - total) / max(1, len(widths) - 1)
        x = X0
        for ch, w in zip(part["text"], widths):
            d.text((x, cy), ch, font=font, fill=fg, anchor="lm",
                   stroke_width=stroke, stroke_fill=part.get("stroke"))
            x += w + gap
        return
    d.text(((X0 + X1) / 2.0, cy), part["text"], font=font, fill=fg, anchor="mm",
           stroke_width=stroke, stroke_fill=part.get("stroke"))


def retouch(spec):
    src = Image.open(os.path.join(ASSETS, spec["path"].replace("/", os.sep))).convert("RGBA")
    if spec.get("replace"):
        img = Image.new("RGBA", src.size, spec.get("bg", (0, 0, 0, 0)))
    else:
        img = src.copy()
    jobs = []
    for part in spec["parts"]:
        if spec.get("replace"):
            jobs.append((part, part["box"]))
            continue
        mask = build_mask(img, part["box"], part.get("mode", "dark"),
                          part.get("thr", 60))
        found = line_boxes(mask, part["box"])
        if len(found) != 1:
            print("  !! %s 「%s」找到 %d 行，跳过这张" %
                  (spec["path"], part["text"], len(found)))
            return None
        erase(img, mask, found[0])
        jobs.append((part, found[0]))
    big = img.resize((img.width * S, img.height * S), Image.NEAREST)
    d = ImageDraw.Draw(big)
    for part, box in jobs:
        draw_part(d, part, box)
    out = os.path.join(OUT_TEXT, spec["path"].replace("/", os.sep))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    big.save(out)
    return out


def scale2x(img):
    """Scale2x（EPX）：像素画专用的 2 倍放大，斜边会变平滑但配色不变。"""
    px = img.load()
    w, h = img.size
    out = Image.new("RGBA", (w * 2, h * 2))
    op = out.load()

    def at(x, y):
        return px[min(max(x, 0), w - 1), min(max(y, 0), h - 1)]

    for y in range(h):
        for x in range(w):
            p = px[x, y]
            a, b = at(x, y - 1), at(x + 1, y)
            c, d = at(x - 1, y), at(x, y + 1)
            e0 = a if (c == a and c != d and a != b) else p
            e1 = b if (a == b and a != c and b != d) else p
            e2 = c if (d == c and d != b and c != a) else p
            e3 = d if (b == d and b != a and d != c) else p
            op[2 * x, 2 * y] = e0
            op[2 * x + 1, 2 * y] = e1
            op[2 * x, 2 * y + 1] = e2
            op[2 * x + 1, 2 * y + 1] = e3
    return out


def pack_smooth(limit=40):
    """小图（图标/元件/机器人/纸带件）走 Scale2x×2，边缘比硬放大好看。"""
    made = 0
    for base, _dirs, files in os.walk(ASSETS):
        for name in files:
            if not name.lower().endswith(".png"):
                continue
            src_path = os.path.join(base, name)
            img = Image.open(src_path).convert("RGBA")
            if min(img.size) > limit or max(img.size) > limit * 3:
                continue
            big = scale2x(scale2x(img))
            out = os.path.join(OUT_SMOOTH, os.path.relpath(src_path, ASSETS))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            big.save(out)
            made += 1
    return made


def pack_plain():
    made = 0
    for base, _dirs, files in os.walk(ASSETS):
        for name in files:
            if not name.lower().endswith(".png"):
                continue
            src_path = os.path.join(base, name)
            rel = os.path.relpath(src_path, ASSETS)
            img = Image.open(src_path).convert("RGBA")
            big = img.resize((img.width * S, img.height * S), Image.NEAREST)
            out = os.path.join(OUT_PLAIN, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            big.save(out)
            made += 1
    return made


def main():
    picks = sys.argv[1:]
    n = pack_plain()
    print("x4 全量：%d 张 -> %s" % (n, OUT_PLAIN))
    m = pack_smooth()
    print("smooth（≤40px）：%d 张 -> %s" % (m, OUT_SMOOTH))
    made = 0
    for spec in SPECS:
        if picks and not any(p.lower() in spec["path"].lower() for p in picks):
            continue
        if retouch(spec):
            made += 1
    print("换字：%d 张 -> %s" % (made, OUT_TEXT))


if __name__ == "__main__":
    main()
