"""机器人运行时：一条纸带的推进、动画与计时。"""


import pygame

from .. import assets, draw
from ..tiles import GRID

from .constants import FLASH_COLORS, FLASH_TIME, ROBOT_SPEED, SPIN_TIME
from .render import spark_scale


class SliderBar:
    """原版 Buttons/SliderBar.as：拖滑块调速，A/D（或 ←/→）连续调速，最左 = 0 = 暂停。

    37 档 timeScale：0, 0.25, 0.5, 0.75, 1, 然后 1→8 均分 14 档，再 8→50 均分 18 档。
    """

    KEYSCROLLSPEED = 10.0

    def __init__(self, x, y, slider_pos=4):
        self.x, self.y = x, y
        self.bar = assets.ui("sliderbar.png")
        self.knob = assets.ui("slider.png")
        self.w, self.h = self.bar.get_size()
        self.rect = pygame.Rect(x, y, self.w, self.h)
        self.slider_x = float(x + slider_pos + 1)
        self.dragging = False
        self.grab = 0.0
        ts = [i / 4.0 for i in range(5)]                       # 0 .. 1
        ts += [(i - 5) * 7 / 13.0 + 1 for i in range(5, 19)]   # 1 .. 8
        ts += [(i - 19) * 42 / 17.0 + 8 for i in range(19, 37)]  # 8 .. 50
        self.timescales = ts

    @property
    def index(self):
        return max(0, min(len(self.timescales) - 1, int(self.slider_x) - self.x - 1))

    @property
    def scale(self):
        return self.timescales[self.index]

    def set_scale(self, want):
        """按倍率就近设滑块（给 1/2/3 这类额外快捷键用）。"""
        best = min(range(len(self.timescales)), key=lambda i: abs(self.timescales[i] - want))
        self.slider_x = self.x + best + 1

    def halt(self):
        self.slider_x = self.x + 1

    def _clamp(self):
        lo = self.x + 1
        hi = self.x + self.w - self.knob.get_width() - 1
        self.slider_x = max(lo, min(hi, self.slider_x))

    def press(self, mouse):
        """左键按下：点在条上就开始拖（原位按=/ 抓滑块）。"""
        if not self.rect.collidepoint(mouse):
            return False
        self.dragging = True
        knob = pygame.Rect(int(self.slider_x), self.y + 9, *self.knob.get_size())
        self.grab = (self.slider_x - mouse[0]) if knob.collidepoint(mouse) \
            else self.knob.get_width() / 2
        self.drag_to(mouse)
        return True

    def drag_to(self, mouse):
        if self.dragging:
            self.slider_x = mouse[0] + self.grab
            self._clamp()

    def release(self):
        self.dragging = False

    def update(self, dt, left=False, right=False):
        """键盘调速（原版：A/D，越慢挪得越细腻）。"""
        step = dt * self.KEYSCROLLSPEED / (self.scale if self.scale > 0 else 1.0)
        if left and not right:
            self.slider_x -= step
            self._clamp()
        elif right and not left:
            self.slider_x += step
            self._clamp()

    def draw(self, surf):
        surf.blit(self.bar, (self.x, self.y))
        surf.blit(self.knob, (int(self.slider_x), self.y + 9))

    def describe(self, verbose=False):
        if verbose:
            return "Change the speed at which the machine runs! Hotkey: A/D!"
        return "Speed: %dx!" % int(self.scale)


class Runner:
    """一个带纸带的机器人在盘面上跑（原版 Robot.as 的动画版）。"""

    # 走过一格要多久（游戏秒）：闪烁的持续时间就是它——机器人碰这个格子到离开这个格子
    CELL_TIME = GRID / ROBOT_SPEED

    def __init__(self, board, test):
        from ..engine import Bot
        self.board = board
        self.bot = Bot(test)
        self.cell = (12, board.inv)
        self.t = 0.0
        self.spin = SPIN_TIME
        self.flash = FLASH_TIME
        self.done = False
        self.sprite = assets.robot_icon("minirobo")
        # 吃/写符号的格子闪光：[(格子, 颜色, "eat"/"write", 出生的 age)]
        self.sparks = []
        board.source.opened = True
        board.source.direct(self.bot)     # 入口先把朝向设成向下
        board.source.opened = False
        # 先用无头引擎算一遍这条串要跑多久，免得把「跑得久」误判成「跑不到」：
        # 原版没有动画超时，这里只是为了别让人对着死循环干等到天荒地老。
        from ..engine import run as engine_run, TIMEOUT as _TIMEOUT
        res, ticks, _ = engine_run(board.clone(), test)
        self.age = 0.0
        # 动画比引擎慢（原版机器人 30px/s ≈ 每秒 1.9 格），所以按引擎 tick 数
        # 放一个很宽松的上限：只要动画没有跑飞，正常机器绝不会碰到它。
        cell_time = GRID / ROBOT_SPEED
        self.time_limit = 8.0 if res == _TIMEOUT else ticks * cell_time * 2.0 + 5.0

    def step(self, dt):
        self.age += dt
        self.sparks = [s for s in self.sparks if self.age - s[3] < self.CELL_TIME]
        if self.spin > 0:
            self.spin = max(0.0, self.spin - dt)
            return
        if self.bot.dead:
            rate = 2.0 if self.bot.accepted else 1.0
            self.flash = max(0.0, self.flash - dt * rate)
            if self.flash <= 0:
                self.done = True
            return
        self.t += dt * ROBOT_SPEED / GRID
        while self.t >= 1.0 and not self.bot.dead:
            self.t -= 1.0
            from ..tiles import DELTA
            dx, dy = DELTA[self.bot.facing]
            nx, ny = self.cell[0] + dx, self.cell[1] + dy
            if not self.board.in_bounds(nx, ny):
                self.bot.die(False)
                self.t = 0.0
                break
            self.cell = (nx, ny)
            tile = self.board.get(nx, ny)
            if tile is None:
                self.bot.die(False)
                self.t = 0.0
                break
            tape = self.bot.tape.data
            before, head = len(tape), (tape[0] if tape else None)
            tile.direct(self.bot)
            after = len(self.bot.tape.data)
            if after > before:                       # 打点器：尾部多了一个符号
                self.sparks.append(((nx, ny), self.bot.tape.data[-1], "write", self.age))
            elif after < before and head is not None:  # 分支器：吃掉了头上那个符号
                self.sparks.append(((nx, ny), head, "eat", self.age))
            if self.bot.dead:
                self.t = 0.0
                break

    def render_pos(self):
        from ..tiles import DELTA
        px = self.cell[0] * GRID
        py = self.cell[1] * GRID
        if not self.bot.dead:
            dx, dy = DELTA[self.bot.facing]
            px += dx * self.t * GRID
            py += dy * self.t * GRID
        return px, py

    def _draw_sparks(self, surf):
        """吃/写符号的格子闪光（画在机器人下面）。

        吃掉一个符号：满格的颜色光芒收缩到中心消失；
        写出一个符号：从中心一点扩到满格。时长 = 机器人从碰这格到离开这格。
        这是"过一下"的高亮提示：整格底光 + 纯色光斑 + 固定半径白热芯，
        要艳、要显眼，元件被盖住没关系（飞过去就没了）。
        """
        if not self.sparks:
            return
        k = surf.k if hasattr(surf, "k") else 1.0
        for (cx, cy), color, kind, born in self.sparks:
            u = (self.age - born) / self.CELL_TIME
            s = spark_scale(kind, u)
            u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
            if s <= 0.04:
                continue
            base = FLASH_COLORS[color]
            # 光斑（本体 + 白热芯）要对准元件图里那个小圆圈，不是格子中心
            tile = self.board.cells.get((cx, cy))
            ax, ay = (tile.spark_center() if tile is not None
                      else (GRID * 0.5 - 0.5, GRID * 0.5 - 0.5))
            ax = cx * GRID + ax
            ay = cy * GRID + ay
            # 整格底色：不管光斑收缩到多小，这一格始终整格发亮，一眼就能看见"这格动过"
            # （内缩 1 逻辑像素，别把格子的黑框一起糊掉；两头各留一点淡入淡出，免得硬闪硬灭）
            w = min(1.0, u / 0.10, (1.0 - u) / 0.18)
            a_wash = int(185 * max(0.0, w))
            if a_wash > 6:
                inset = 1.0
                wash = max(2, int(round((GRID - inset * 2) * k)))
                sheet = pygame.Surface((wash, wash), pygame.SRCALPHA)
                pygame.draw.rect(sheet, base + (a_wash,), pygame.Rect(0, 0, wash, wash))
                surf.blit_raw(sheet, (cx * GRID + inset, cy * GRID + inset))
            # 光斑本体：纯色，随 s 缩放；外面一层稍暗、里面一层接近纯色，整体是实打实的艳色
            for frac, a, mix in ((1.00, 242, 0.00), (0.72, 255, 0.05)):
                s2 = s * frac
                if s2 <= 0.04:
                    continue
                size = max(2, int(round(GRID * s2 * k)))
                rgb = tuple(int(c + (255 - c) * mix) for c in base)
                glow = pygame.Surface((size, size), pygame.SRCALPHA)
                pygame.draw.rect(glow, rgb + (a,),
                                 pygame.Rect(0, 0, size, size),
                                 border_radius=max(1, size // 5))
                # 光斑张开后可能比锚点偏出的余量大，夹在格子内，别糊到隔壁格
                span = GRID * s2
                gx = min(max(ax - span * 0.5, cx * GRID), cx * GRID + GRID - span)
                gy = min(max(ay - span * 0.5, cy * GRID), cy * GRID + GRID - span)
                surf.blit_raw(glow, (gx, gy))
            # 白热芯：固定小半径的亮点（不跟着 s 一起铺满整格，否则大片发白反而显得不艳）
            hs = min(0.42 * s, 4.5 / GRID)
            if hs > 0.12:
                size = max(2, int(round(GRID * hs * k)))
                rgb = tuple(int(c + (255 - c) * 0.85) for c in base)
                hot = pygame.Surface((size, size), pygame.SRCALPHA)
                pygame.draw.rect(hot, rgb + (255,), pygame.Rect(0, 0, size, size),
                                 border_radius=max(1, size // 3))
                surf.blit_raw(hot, (ax - GRID * hs * 0.5, ay - GRID * hs * 0.5))

    def draw(self, surf, frame):
        self._draw_sparks(surf)
        img = self.sprite
        px, py = self.render_pos()
        if self.spin > 0:
            frac = 1.0 - self.spin / SPIN_TIME
            frac = max(0.02, frac)
            size = max(1, int(15 * frac))
            # 先在屏幕像素上重采样到目标大小，再转——直接转高清原图会糊一圈
            k = surf.k if hasattr(surf, "k") else 1.0
            small = pygame.transform.smoothscale(
                img.surf, (max(1, int(round(size * k))), max(1, int(round(size * k)))))
            scaled = pygame.transform.rotate(small, 720 * (1 - frac))
            surf.blit_raw(scaled, (px + 7.5 - scaled.get_width() / k / 2,
                                   py + 7.5 - scaled.get_height() / k / 2))
            return
        if self.bot.dead and self.flash > 0:
            alpha = int(255 * self.flash / FLASH_TIME)
            color = (0x60, 0xFF, 0x60) if self.bot.accepted else (0xFF, 0x60, 0x60)
            img = draw.tint(img, color, alpha)
            surf.blit(img, (px + 0.5, py + 0.5))
            return
        surf.blit(img, (px + 0.5, py + 0.5))
