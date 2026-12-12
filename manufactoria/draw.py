"""320x240 内部分辨率下的绘图原语。

原版是 Flixel：FlxText（白色、默认 8 号 UglyQua）、FlxSprite 原尺寸贴图、
Tooltip（悬停 0.75s 出简短说明，2.5s 出长说明，灰底）。
这里按同样的行为实现，坐标一律是原版 320x240 空间。
"""

import pygame

from . import assets

# 原版 FlxState.bgColor = 0xffa1a1a1
BG = (0xA1, 0xA1, 0xA1)
WHITE = (0xFF, 0xFF, 0xFF)
DARK_GREEN = (0x21, 0x69, 0x21)
PALE_RED = (0xCE, 0xCE)  # 未用占位
TOOLTIP_BG = (0x80, 0x80, 0x80)
BLACK = (0, 0, 0)

# 文字不画在 320x240 的画布上再放大——那样 8-9 号字放大 3 倍只会糊成一团。
# 这里所有文字先记账，等整张画面放大到屏幕分辨率后，再用「屏幕尺寸」的字号
# 直接画在屏幕上：字号翻 3 倍、笔画不再互相吃，字形干净。
# SCALE 由 Game 每帧设置成 屏幕宽/320。
SCALE = 3.0
_pending = []
_measure = {}


def hd_size(size):
    """320 空间里的字号 -> 屏幕像素字号。"""
    return max(6, int(round(size * SCALE)))


def text_w(s, size=assets.DEFAULT_SIZE, italic=False):
    """按屏幕上的实际字宽折算回 320 空间，保证居中/折行与看到的完全一致。"""
    if not s:
        return 0
    key = (s, size, italic)
    w = _measure.get(key)
    if w is None:
        w = assets.font(hd_size(size), italic).size(s)[0] / SCALE
        _measure[key] = w
    return w


def text(surf, s, x, y, size=assets.DEFAULT_SIZE, color=WHITE, italic=False):
    """单行文字。SCALE>1 时延后到 flush()，在屏幕上以高分辨率绘制。"""
    if not s:
        return 0
    if SCALE <= 1.05:
        img = assets.font(hd_size(size), italic).render(s, True, color)
        surf.blit(img, (int(round(x)), int(round(y))))
        return img.get_width()
    _pending.append((s, x, y, size, color, italic))
    return text_w(s, size, italic)


def flush(surf):
    """把所有排队的文字画到已经放大好的屏幕表面上。"""
    for s, x, y, size, color, italic in _pending:
        img = assets.font(hd_size(size), italic).render(s, True, color)
        surf.blit(img, (int(round(x * SCALE)), int(round(y * SCALE))))
    del _pending[:]


def line_h(size=assets.DEFAULT_SIZE):
    return assets.font(hd_size(size)).get_linesize() / SCALE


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


def sprite(surf, img, x, y, angle=0, alpha=255):
    if angle % 360 == 0 and alpha >= 255:
        surf.blit(img, (int(x), int(y)))
        return
    rotated = pygame.transform.rotate(img, -angle)  # Flash 角度是顺时针，pygame 是逆时针
    if alpha < 255:
        rotated = rotated.copy()
        rotated.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(rotated, (int(x + img.get_width() / 2 - rotated.get_width() / 2),
                        int(y + img.get_height() / 2 - rotated.get_height() / 2)))


def tint(img, color, alpha=255):
    """给整张图染色（原版用 sprite.color 做死亡闪色）。"""
    out = img.copy()
    out.fill(color + (alpha,), special_flags=pygame.BLEND_RGBA_MULT)
    return out


class Tooltip:
    """原版 Tooltip.as：记录当前悬停按钮，0.75s 出简短说明，2.5s 换成详细说明。"""

    SHORT_TIME = 0.75
    LONG_TIME = 2.5

    def __init__(self):
        self.target = None
        self.hover = 0.0
        self.text = ""

    def set(self, target):
        if target is self.target:
            return
        # 每帧都会新建描述对象，用文本内容判断「还是同一个东西」
        if target is not None and self.target is not None:
            same = (target.describe(False) == self.target.describe(False)
                    and target.describe(True) == self.target.describe(True))
            if same:
                self.target = target
                return
        self.target = target
        self.hover = 0.0
        self.text = ""

    def update(self, dt):
        if self.target is None:
            self.text = ""
            return
        self.hover += dt
        if self.hover >= self.LONG_TIME:
            self.text = self.target.describe(True) or ""
        elif self.hover >= self.SHORT_TIME:
            self.text = self.target.describe(False) or ""

    def draw(self, surf, mouse):
        if not self.text:
            return
        size = 8
        lines = wrap(self.text, 118, size)
        w = max(text_w(ln, size) for ln in lines) + 4
        lh = line_h(size)
        h = len(lines) * lh + 2
        x, y = mouse[0] + 5, mouse[1] + 5
        if x + w > 320:
            x = 320 - w
        if y + h > 240:
            y = 239 - h
        pygame.draw.rect(surf, TOOLTIP_BG, (x, y + 1, w, h))
        for i, ln in enumerate(lines):
            text(surf, ln, x + 1, y + 2 + i * lh, size, WHITE)


class Button:
    """最小按钮：矩形 + 图标 + 描述，供悬停说明和点击检测使用。"""

    def __init__(self, rect, img=None, short="", long="", key=None, enabled=True):
        self.rect = pygame.Rect(rect)
        self.img = img
        self.short = short
        self.long = long
        self.key = key
        self.enabled = enabled
        self.hover = False

    def hit(self, pos):
        return self.enabled and self.rect.collidepoint(pos)

    def describe(self, verbose):
        return (self.long if verbose else self.short) if self.enabled else ""

    def draw(self, surf, pos, pressed=False):
        self.hover = self.hit(pos)
        if self.img is not None:
            surf.blit(self.img, (self.rect.x, self.rect.y))
        elif self.enabled:
            pygame.draw.rect(surf, (0xC0, 0xC0, 0xC0), self.rect)
        else:
            pygame.draw.rect(surf, (0x80, 0x80, 0x80), self.rect)
