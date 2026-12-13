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


class Canvas:
    """把 320x240 的「逻辑画布」直接画到屏幕像素上。

    原来是把所有东西先画进 320x240 的小画布，最后整体放大 3 倍——那样再清晰的
    素材也只剩 3 倍马赛克。现在每次 blit 都按 SCALE 直接落到屏幕分辨率的
    像素上：高清素材从 4 倍（乃至 512 方形）重采样到目标大小，细节留得住；
    本来就只有 1 倍的图（临时拼出来的方块之类）用最近邻放大，保持像素感的锐利。

    对外接口刻意和 pygame.Surface 保持一致（blit/fill/set_clip/get_clip/
    get_width/get_height/get_size/get_at），这样 states.py / widgets.py 里
    那一堆 surf.blit(...) 一行都不用改。
    """

    MAX_CACHE = 3000

    def __init__(self, surf, k):
        self.surf = surf
        self.k = float(k)
        self.clip = None
        self._cache = {}

    # ---- 尺寸（逻辑坐标）----
    def get_width(self):
        return int(round(self.surf.get_width() / self.k))

    def get_height(self):
        return int(round(self.surf.get_height() / self.k))

    def get_size(self):
        return (self.get_width(), self.get_height())

    def get_rect(self):
        return pygame.Rect(0, 0, self.get_width(), self.get_height())

    # ---- 裁剪（记录的是逻辑矩形）----
    def set_clip(self, rect):
        if rect is None:
            self.clip = None
            self.surf.set_clip(None)
            return
        r = pygame.Rect(rect)
        self.clip = r
        self.surf.set_clip(pygame.Rect(int(round(r.x * self.k)), int(round(r.y * self.k)),
                                       max(1, int(round(r.w * self.k))),
                                       max(1, int(round(r.h * self.k)))))

    def get_clip(self):
        return self.clip if self.clip is not None else self.get_rect()

    # ---- 取色（测试脚本用；按屏幕像素取）----
    def get_at(self, pos):
        return self.surf.get_at((int(round(pos[0] * self.k)), int(round(pos[1] * self.k))))

    # ---- 绘制 ----
    def fill(self, color, rect=None, special_flags=0):
        if rect is None:
            self.surf.fill(color, None, special_flags)
            return
        r = pygame.Rect(rect)
        self.surf.fill(color, (int(round(r.x * self.k)), int(round(r.y * self.k)),
                               max(1, int(round(r.w * self.k))),
                               max(1, int(round(r.h * self.k)))), special_flags)

    def blit(self, src, dest, area=None, special_flags=0):
        if isinstance(dest, pygame.Rect):
            dx, dy = dest.x, dest.y
        else:
            dx, dy = dest[0], dest[1]
        raw, f, lw, lh = _unpack(src)
        if area is None:
            box = None
            sw, sh = lw, lh
        else:
            ar = pygame.Rect(area)
            box = (int(round(ar.x * f)), int(round(ar.y * f)),
                   max(1, int(round(ar.w * f))), max(1, int(round(ar.h * f))))
            sw, sh = ar.w, ar.h
        dw = max(1, int(round(sw * self.k)))
        dh = max(1, int(round(sh * self.k)))
        img = self._resample(src, raw, f, box, dw, dh)
        alpha = raw.get_alpha()
        if alpha is not None and alpha < 255:
            img = img.copy()
            img.set_alpha(alpha)
        return self.surf.blit(img, (int(round(dx * self.k)), int(round(dy * self.k))),
                              None, special_flags)

    def blit_raw(self, surface, dest):
        """原样贴（不缩放），dest 仍是逻辑坐标 —— 给「已经自己算好像素」的场合用。"""
        if isinstance(dest, pygame.Rect):
            dx, dy = dest.x, dest.y
        else:
            dx, dy = dest[0], dest[1]
        return self.surf.blit(surface, (int(round(dx * self.k)), int(round(dy * self.k))))

    def _resample(self, src, raw, f, box, dw, dh):
        key = (id(src), box, dw, dh)
        hit = self._cache.get(key)
        if hit is not None:
            return hit[1]
        if box is None:
            part = raw
        else:
            part = raw.subsurface(pygame.Rect(box))
        if (part.get_width(), part.get_height()) == (dw, dh):
            out = part
        elif f > 1.01:
            out = pygame.transform.smoothscale(part, (dw, dh))
        else:
            out = pygame.transform.scale(part, (dw, dh))   # 1 倍图：像素感放大
        if len(self._cache) > self.MAX_CACHE:
            self._cache.clear()
        self._cache[key] = (src, out)      # 顺手攥住 src，防止 id 被复用
        return out


def _unpack(src):
    """取出 (真实像素, 倍率, 逻辑宽, 逻辑高)。"""
    if hasattr(src, "f"):
        return src.surf, src.f, src.w, src.h
    w, h = src.get_size()
    return src, 1.0, w, h


def blit_center(surf, art, rect):
    """把图摆在 rect（逻辑矩形）正中。

    偏移量按设备像素取整，所以 19x19 的格子里放 16x16 的图时，3 倍下左右各
    留 4 像素、6 倍下各留 9 像素——不会因为 1.5 个逻辑像素的四舍五入偏到一边。
    """
    _raw, _f, lw, lh = _unpack(art)
    k = float(getattr(surf, "k", 1.0))
    dx = ((rect[2] - lw) * k) // 2 / k
    dy = ((rect[3] - lh) * k) // 2 / k
    return surf.blit(art, (rect[0] + dx, rect[1] + dy))


def rect(surf, color, r, width=0):
    """pygame.draw.rect 的逻辑坐标版。"""
    if not isinstance(surf, Canvas):
        return pygame.draw.rect(surf, color, r, width)
    rr = pygame.Rect(r)
    k = surf.k
    w = max(1, int(round(rr.w * k)))
    h = max(1, int(round(rr.h * k)))
    border = max(1, int(round(width * k))) if width else 0
    return pygame.draw.rect(surf.surf, color,
                            (int(round(rr.x * k)), int(round(rr.y * k)), w, h), border)


def rect_dev(surf, color, x, y, w, h):
    """按逻辑坐标给、但允许「半格」的高度：细到设备的 1–2 像素才画得出细线。"""
    k = float(getattr(surf, "k", 1.0))
    raw = surf.surf if isinstance(surf, Canvas) else surf
    return pygame.draw.rect(raw, color,
                            (int(round(x * k)), int(round(y * k)),
                             max(1, int(round(w * k))), max(1, int(round(h * k)))))


def line(surf, color, a, b, width=1):
    """pygame.draw.line 的逻辑坐标版。"""
    if not isinstance(surf, Canvas):
        return pygame.draw.line(surf, color, a, b, width)
    k = surf.k
    return pygame.draw.line(surf.surf, color,
                            (int(round(a[0] * k)), int(round(a[1] * k))),
                            (int(round(b[0] * k)), int(round(b[1] * k))),
                            max(1, int(round(width * k))))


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
    # 排队时把当时的裁剪矩形一起记下来：flush 是在整帧画完之后才跑的，
    # 那会儿 Canvas 上的 clip 早被还原了，不带上的话框里滚出去的字会画到框外。
    _pending.append((s, x, y, size, color, italic, getattr(surf, "clip", None)))
    return text_w(s, size, italic)


def flush(surf):
    """把所有排队的文字画到已经放大好的屏幕表面上。"""
    canvas = isinstance(surf, Canvas)
    for s, x, y, size, color, italic, clip in _pending:
        img = assets.font(hd_size(size), italic).render(s, True, color)
        if canvas:                             # 少见：直接喂画布，clip 本来就是逻辑坐标
            surf.set_clip(clip)
        elif clip is None:
            surf.set_clip(None)
        else:
            surf.set_clip(pygame.Rect(int(round(clip.x * SCALE)),
                                      int(round(clip.y * SCALE)),
                                      max(1, int(round(clip.w * SCALE))),
                                      max(1, int(round(clip.h * SCALE)))))
        surf.blit(img, (int(round(x * SCALE)), int(round(y * SCALE))))
    surf.set_clip(None)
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
    art = img if isinstance(img, assets.Art) else assets.Art(img)
    rot = art.rotate(-angle) if angle % 360 else art       # Flash 角度是顺时针
    if alpha < 255:
        rot = tint(rot, (255, 255, 255), alpha)
    surf.blit(rot, (int(x + img.get_width() / 2 - rot.get_width() / 2),
                    int(y + img.get_height() / 2 - rot.get_height() / 2)))


def tint(img, color, alpha=255):
    """给整张图染色（原版用 sprite.color 做死亡闪色）。"""
    art = img if isinstance(img, assets.Art) else assets.Art(img)
    out = art.copy()
    out.surf.fill(color + (alpha,), None, pygame.BLEND_RGBA_MULT)
    return out


# ---------------------------------------------------------------- 统一的框
# 名字框、描述框、测试列表、输入串纸带这四个框用同一套边框：1px 冷白细线 + 同一个灰底。
# 以前各画各的（0x88/白框、0x8C/0xB8、0x76/无框、纸带图自带的宽边），一眼四种风格。
FIELD_BG = (0x8C, 0x8C, 0x8C)
FIELD_LINE = (0xE8, 0xE8, 0xE8)


# ---------------------------------------------------------------- 滚动条
# 全游戏只有这一套竖向滚动条：纸带面板（编辑器的 in/out 栏）、测试列表、
# 存档码框都用它，外观和操作完全一样——深色轨道 + 浅色滑块，滚轮滚、
# 按住滑块拖、点轨道空白处直接跳。轨道贴框右侧 2px、上下各留 1px。
BAR_W = 6                              # 滚动条宽（逻辑像素，跟纸带面板一致）
BAR_TRACK = (0x5A, 0x5A, 0x5A)
BAR_THUMB = (0xC8, 0xC8, 0xC8)
BAR_MIN = 8                            # 滑块最短多高


def bar_track(box, top=None, bottom=None):
    """框里那条竖向滚动条的轨道：右侧留 2px、上下各留 1px。"""
    top = box.y + 1 if top is None else top
    bottom = box.bottom - 1 if bottom is None else bottom
    return pygame.Rect(box.right - BAR_W - 2, top, BAR_W,
                       max(BAR_W + 2, int(bottom - top)))


def bar_thumb(track, total, visible, top=0):
    """滑块该在哪、能走多远（span = 可滚行数）。"""
    h = max(BAR_MIN, int(round(track.h * visible / float(max(1, total)))))
    h = min(h, track.h)
    span = max(1, total - visible)
    y = track.y + int(round((track.h - h) * min(max(0.0, top), span) / float(span)))
    return pygame.Rect(track.x, y, track.w, h), span


def bar_draw(surf, track, total, visible, top=0):
    """内容装不下时画一条滚动条；top 是当前最上面那一行，滑块跟着它走。"""
    rect(surf, BAR_TRACK, track)
    thumb, span = bar_thumb(track, total, visible, top)
    rect(surf, BAR_THUMB, thumb)
    return thumb, span


def bar_hit(pos, track, thumb, total, visible, top=0):
    """按住滚动条时的落点：返回 (抓住的比例 grab, 要不要拖) ；没按到滑块返回 None。"""
    if not track.collidepoint(pos):
        return None
    if thumb.collidepoint(pos):
        return (pos[1] - thumb.y) / float(max(1, thumb.h))
    return 0.5


def bar_offset(y, track, thumb, grab=0.5):
    """轨道上的 y -> 0..1 的进度（0 = 最上面）。"""
    walk = max(1, track.h - thumb.h)
    t = (y - grab * thumb.h - track.y) / float(walk)
    return 0.0 if t < 0 else (1.0 if t > 1 else t)


def field(surf, box, bg=FIELD_BG, line=FIELD_LINE):
    """统一的输入框：填底色 + 1px 细边框（四个框共用，边框颜色与粗细一致）。"""
    box = pygame.Rect(box)
    rect(surf, bg, box)
    rect(surf, line, box, 1)


# ---------------------------------------------------------------- 符号色按钮
# 输入串的五个按钮不再用原版那套小圆片，改成照搬四种 Writer 元件中心的那个转盘：
# 黑圈 + 十字隔条分成四格，只有本元件自己那一格上色（蓝右上 / 红左上 / 黄左下 /
# 绿右下，色值直接从 hdpack 的 push_*_l.png 里取的），其余三格是同一个暗灰；
# 删除按钮是同一形状，四格全灰。
DISC_GREY = (75, 75, 67)
DISC_COLORS = {
    0: DISC_GREY,             # 灰：删除
    1: (76, 134, 226),        # 蓝：右上
    2: (208, 46, 46),         # 红：左上
    3: (242, 198, 46),        # 黄：左下
    4: (58, 198, 58),         # 绿：右下
}
DISC_QUADRANT = {1: 0, 2: 1, 3: 2, 4: 3}      # 0=右上 1=左上 2=左下 3=右下
_DISC_ART = {}


def _quadrant_points(cx, cy, r, quarter, steps=24):
    """返回某一格（0 右上 / 1 左上 / 2 左下 / 3 右下）的扇形多边形。"""
    import math
    a0 = [0, 90, 180, 270][quarter]
    pts = [(cx, cy)]
    for i in range(steps + 1):
        a = math.radians(a0 + 90.0 * i / steps)
        pts.append((cx + r * math.cos(a), cy - r * math.sin(a)))
    return pts


def symbol_disc(color_index, size=16):
    """一个 size×size 的转盘按钮（匹配 Writer 元件中心那个盘），返回 assets.Art。

    内部按 8 倍超采样画，交给 Canvas 重采样到屏幕像素，边缘才不毛。
    """
    key = (color_index, size)
    art = _DISC_ART.get(key)
    if art is not None:
        return art
    ss = 8
    n = max(8, int(size)) * ss
    surf = pygame.Surface((n, n), pygame.SRCALPHA)
    c = n / 2.0
    r_plate = c - 1
    r_disc = r_plate * 0.86                       # 黑圈的圆心半径
    ring = max(2, int(r_disc * 0.10))
    # 底板：浅灰圆片，像元件本体那样把黑圈托出来
    pygame.draw.circle(surf, (233, 233, 228), (int(c), int(c)), int(r_plate))
    # 四格：本体色 + 三个灰格
    lit = DISC_QUADRANT.get(color_index)
    for q in range(4):
        col = DISC_COLORS[color_index] if q == lit else DISC_GREY
        pygame.draw.polygon(surf, col, _quadrant_points(c, c, r_disc, q))
    # 十字隔条与黑圈
    for a, b in (((c - r_disc, c), (c + r_disc, c)), ((c, c - r_disc), (c, c + r_disc))):
        pygame.draw.line(surf, BLACK, a, b, ring)
    pygame.draw.circle(surf, BLACK, (int(c), int(c)), int(r_disc), ring)
    # 中心小孔：黑环 + 深色孔 + 一点高光弧（照抄元件盘的样子）
    r_hub = r_disc * 0.32
    pygame.draw.circle(surf, BLACK, (int(c), int(c)), int(r_hub))
    pygame.draw.circle(surf, (36, 36, 34), (int(c), int(c)), int(r_hub * 0.72))
    hub_rect = pygame.Rect(int(c - r_hub * 0.8), int(c - r_hub * 0.8),
                           int(r_hub * 1.6), int(r_hub * 1.6))
    pygame.draw.arc(surf, (238, 238, 232), hub_rect, 1.75, 2.95,
                    max(1, int(r_hub * 0.16)))
    art = assets.Art(surf, float(ss), (size, size))
    _DISC_ART[key] = art
    return art


def keycap(surf, rect, hot, live=True):
    """快捷键帽：12x12 小键盘帽 + 居中数字（原版 Hotkey.as），挂在 rect 下边中间。"""
    cap = assets.ui("hotkey.png")
    cx = rect.centerx - cap.get_width() // 2
    cy = rect.bottom + 2
    surf.blit(cap, (cx, cy))
    n = str(hot)
    f = assets.font(hd_size(7))
    gw, gh = f.size(n)
    text(surf, n, cx + (cap.get_width() - gw / SCALE) / 2,
         cy + (cap.get_height() - gh / SCALE) / 2 - 0.4, 7,
         (0x30, 0x30, 0x30) if live else (0x78, 0x78, 0x78))


_DOT_ART = {}


def symbol_dot(rgb, size=9):
    """纸带上的圆点：平涂色圆片，8 倍超采样后交给 Canvas 重采样。

    以前是拿 9x9 的 stacksymbol-s.png 帧最近邻放大，3 倍屏上一眼马赛克。
    """
    key = (tuple(rgb), int(size))
    art = _DOT_ART.get(key)
    if art is not None:
        return art
    ss = 8
    n = int(size) * ss
    surf = pygame.Surface((n, n), pygame.SRCALPHA)
    c = n / 2.0
    pygame.draw.circle(surf, tuple(rgb), (int(c), int(c)), int(c - ss * 0.35))
    art = assets.Art(surf, float(ss), (size, size))
    _DOT_ART[key] = art
    return art


_HEAD_ART = {}


def writer_disc(size=9):
    """打印臂头上的转盘：缩小版的符号按钮——四色齐、十字隔条、中心小孔，外面一圈细边。"""
    key = int(size)
    art = _HEAD_ART.get(key)
    if art is not None:
        return art
    ss = 8
    n = int(size) * ss
    surf = pygame.Surface((n, n), pygame.SRCALPHA)
    c = n / 2.0
    r = c - ss * 0.28                             # 外沿跟圆点差不多大
    ring = max(3, int(ss * 0.55))                 # 外面那圈薄边（整圈实心，9px 上才不掉）
    edge = (26, 26, 24)
    r_in = r - ring                               # 四瓣收在薄边里面
    pygame.draw.circle(surf, edge, (int(c), int(c)), int(r))        # 整块深色底盘
    for q in range(4):                            # 0 右上蓝 / 1 左上红 / 2 左下黄 / 3 右下绿
        pygame.draw.polygon(surf, DISC_COLORS[q + 1], _quadrant_points(c, c, r_in, q))
    for a, b in (((c - r_in, c), (c + r_in, c)), ((c, c - r_in), (c, c + r_in))):
        pygame.draw.line(surf, edge, a, b, max(1, int(ss * 0.34)))   # 十字分割线
    # 中心小圆洞：黑环 + 深孔 + 一点高光弧
    r_hub = r_in * 0.30
    pygame.draw.circle(surf, edge, (int(c), int(c)), int(r_hub + ring * 0.55))
    pygame.draw.circle(surf, (38, 38, 36), (int(c), int(c)), max(1, int(r_hub)))
    hub = pygame.Rect(int(c - r_hub), int(c - r_hub), int(r_hub * 2), int(r_hub * 2))
    pygame.draw.arc(surf, (236, 236, 230), hub, 1.75, 2.95, max(1, int(ss * 0.16)))
    art = assets.Art(surf, float(ss), (size, size))
    _HEAD_ART[key] = art
    return art


_HEAD_SHADOW = {}


def _head_shadow(width, dot):
    """打印臂的影子：跟头一个形状（圆 + 直臂）的淡黑块，画一次按宽度缓存。"""
    key = (int(width), int(dot))
    art = _HEAD_SHADOW.get(key)
    if art is None:
        ss = 4
        w = int(width + dot / 2.0 + 3)
        h = int(dot + 5)
        mask = pygame.Surface((int(round(w * ss)), int(round(h * ss))), pygame.SRCALPHA)
        cx_, cy_ = dot / 2.0 * ss, (dot / 2.0 + 1) * ss
        pygame.draw.rect(mask, (255, 255, 255, 255),
                         (int(round(cx_)), int(round(cy_ - 3.5 * ss)),
                          int(round(width * ss)), int(round(7 * ss))))
        pygame.draw.circle(mask, (255, 255, 255, 255), (int(cx_), int(cy_)),
                           int(round(dot / 2.0 * ss)))
        mask.fill((0, 0, 0, 255), None, pygame.BLEND_RGBA_MULT)        # 形状变黑
        mask.fill((255, 255, 255, 44), None, pygame.BLEND_RGBA_MULT)   # 整体压到 ~17%
        art = assets.Art(mask, float(ss), (w, h))
        _HEAD_SHADOW[key] = art
    return art


def writehead(surf, cx, cy, width, dot=9):
    """打印臂：四色转盘（盘心 = 圆点中心）+ 一条直臂，上沿一条高光亮线、下沿一条阴影暗线，
    底下压一条跟头同形状的淡影。
    """
    if width < 1:
        return
    width = max(1, int(round(width)))
    # 全对齐到整像素：圆点按钮本身就画在整格上，臂头也落在整格才不差半像素
    x0 = int(round(cx - dot / 2.0))
    y0 = int(round(cy - dot / 2.0))
    top = int(round(cy - 3.5))
    surf.blit(_head_shadow(width, dot), (x0, y0 + 1))
    # 直臂：本体平涂一色，上沿一条很细的高光、下沿一条一样细的近黑线，两头对称
    rect(surf, (0xC2, 0xC2, 0xBA), (cx, top, width, 7))
    rect_dev(surf, (0xF2, 0xF2, 0xEA), cx, top, width, 0.5)
    rect_dev(surf, (0x2A, 0x2A, 0x24), cx, top + 6.5, width, 0.5)
    surf.blit(writer_disc(dot), (x0, y0))


class Tooltip:
    """原版 Tooltip.as：记录当前悬停按钮，0.75s 出简短说明，2.5s 换成详细说明。"""

    SHORT_TIME = 0.75
    LONG_TIME = 2.5

    def __init__(self, size=8):
        self.target = None
        self.hover = 0.0
        self.text = ""
        self.size = size          # 全游戏统一 8；主菜单会把它压到和左下说明同一个字号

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
        size = self.size
        lines = wrap(self.text, 118, size)
        w = max(text_w(ln, size) for ln in lines) + 4
        lh = line_h(size)
        h = len(lines) * lh + 2
        x, y = mouse[0] + 5, mouse[1] + 5
        if x + w > 320:
            x = 320 - w
        if y + h > 240:
            y = 239 - h
        rect(surf, TOOLTIP_BG, (x, y + 1, w, h))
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
            rect(surf, (0xC0, 0xC0, 0xC0), self.rect)
        else:
            rect(surf, (0x80, 0x80, 0x80), self.rect)
