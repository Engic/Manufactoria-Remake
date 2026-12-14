"""文字：测量、绘制、折行、自适应字号。按 320x240 逻辑坐标给，按屏幕分辨率画。

缩放比和字宽缓存都住在 `canvas` 里，这里每次现读——Game 每帧都会改它。
"""

from .. import assets

from . import canvas
from .canvas import hd_size
from .colors import WHITE

def text_w(s, size=assets.DEFAULT_SIZE, italic=False):
    """按屏幕上的实际字宽折算回 320 空间，保证居中/折行与看到的完全一致。"""
    if not s:
        return 0
    key = (s, size, italic)
    w = canvas._measure.get(key)
    if w is None:
        w = assets.font(hd_size(size), italic).size(s)[0] / canvas.SCALE
        canvas._measure[key] = w
    return w


def text(surf, s, x, y, size=assets.DEFAULT_SIZE, color=WHITE, italic=False):
    """单行文字。canvas.SCALE>1 时延后到 flush()，在屏幕上以高分辨率绘制。"""
    if not s:
        return 0
    if canvas.SCALE <= 1.05:
        img = assets.font(hd_size(size), italic).render(s, True, color)
        surf.blit(img, (int(round(x)), int(round(y))))
        return img.get_width()
    # 排队时把当时的裁剪矩形一起记下来：flush 是在整帧画完之后才跑的，
    # 那会儿 Canvas 上的 clip 早被还原了，不带上的话框里滚出去的字会画到框外。
    canvas._pending.append((s, x, y, size, color, italic, getattr(surf, "clip", None)))
    return text_w(s, size, italic)


def line_h(size=assets.DEFAULT_SIZE):
    return assets.font(hd_size(size)).get_linesize() / canvas.SCALE


def wrap(s, width, size=assets.DEFAULT_SIZE, italic=False):
    """按 320 空间宽度折行（换行符保留），宽度取自屏幕上的真实字宽。"""
    out = []
    for para in s.split("\n"):
        if para == "":
            out.append("")
            continue
        words = para.split(" ")
        cur = ""
        for w in words:
            cand = w if not cur else cur + " " + w
            if text_w(cand, size, italic) <= width:
                cur = cand
            else:
                if cur:
                    out.append(cur)
                # 超长单词硬切
                while text_w(w, size, italic) > width and len(w) > 1:
                    cut = len(w)
                    while cut > 1 and text_w(w[:cut], size, italic) > width:
                        cut -= 1
                    out.append(w[:cut])
                    w = w[cut:]
                cur = w
        out.append(cur)
    return out


def text_block(surf, s, x, y, width, size=assets.DEFAULT_SIZE, color=WHITE,
               align="left", line_gap=1, max_y=None):
    """多行文字块，等效 FlxText(width=...) 的自动折行。

    max_y 是底部硬边界（320 空间）：等宽字体比原版 UglyQua 宽，同样一串文案
    会多出几行，超出画布的部分直接不画，免得压到按钮或掉出屏幕。
    """
    lines = wrap(s, width, size)
    lh = line_h(size) + line_gap
    drawn = 0
    for i, ln in enumerate(lines):
        top = y + i * lh
        if max_y is not None and top + lh > max_y + 0.5:
            break
        if align == "center":
            tx = x + (width - text_w(ln, size)) / 2
        elif align == "right":
            tx = x + width - text_w(ln, size)
        else:
            tx = x
        text(surf, ln, tx, top, size, color)
        drawn += 1
    return drawn * lh


def text_block_fit(surf, s, x, y, width, max_y, size=assets.DEFAULT_SIZE,
                   min_size=6, color=WHITE, align="left", line_gap=1):
    """尽量用 size 排；排不下就逐级缩字号，直到塞进 max_y 之内。

    换成等宽粗体后同样一段文案比原版占地方，靠这个保证不裁字、不压到别的东西。
    """
    for sz in range(size, min_size - 1, -1):
        # 单个长词（比如 "(Even-length)"）比栏宽还宽时，宁可整体缩字号也别从词中间切断
        longest = max((text_w(w, sz) for para in s.split("\n") for w in para.split(" ")),
                      default=0)
        if longest > width and sz > min_size:
            continue
        lines = wrap(s, width, sz)
        if y + len(lines) * (line_h(sz) + line_gap) <= max_y + 0.5:
            break
    return text_block(surf, s, x, y, width, sz, color, align, line_gap, max_y)


def fit_size(s, size=assets.DEFAULT_SIZE, max_w=316, min_size=6):
    """等宽粗体比原版 UglyQua 宽，长句子会顶出画面：逐级缩字号直到塞得下。"""
    while size > min_size and text_w(s, size) > max_w:
        size -= 1
    return size


def centered(surf, s, cx, y, size=assets.DEFAULT_SIZE, color=WHITE):
    # 以 cx 为中线，左右能用的余量取小的那一边（cx=200 时右边只剩 120）
    max_w = 2 * min(cx, 320 - cx) - 4
    size = fit_size(s, size, max_w=max_w)
    text(surf, s, cx - text_w(s, size) / 2, y, size, color)
