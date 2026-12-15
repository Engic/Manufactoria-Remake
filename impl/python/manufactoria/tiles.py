"""元件模型，语义严格照官方 Components/*.as 与 TapeEngine/*.as。

方向编码和原版一致：0=左 1=上 2=右 3=下（Flixel 里 angle = facing*90，顺时针）。
存档码也与原版一致：`c9:3f3;` = 传送带在 (x=9,y=3,朝向3)；分支器朝向 +4 表示水平翻转。
"""

from . import assets

LEFT, UP, RIGHT, DOWN = 0, 1, 2, 3
DELTA = {LEFT: (-1, 0), UP: (0, -1), RIGHT: (1, 0), DOWN: (0, 1)}

# StackSymbol 的颜色编号
GREY, BLUE, RED, YELLOW, GREEN = 0, 1, 2, 3, 4
SYMBOL_OF = {"b": BLUE, "r": RED, "y": YELLOW, "g": GREEN}
LETTER_OF = {BLUE: "b", RED: "r", YELLOW: "y", GREEN: "g"}

GRID = 16          # 原版 GRID_SIZE
SIDEBAR = 76       # 左侧栏宽度
BOARD_X = 80       # 盘面最左像素（= (5+inv)*16，见 Board.bx）


def inv_offset(dim):
    """原版 inv_offset = 7 - GRID_DIM/2，用来把盘面居中在 320x240 里。"""
    return 7 - dim // 2


class Tile:
    ident = "?"
    name = ""
    desc = ""
    solid = True

    # 元件图里那个"小圆圈"的中心（15px 图坐标，左上角为原点）；默认取图心。
    # 运行时的符号闪光要对准它，不能对准格子中心——图是 15px 贴在 16px 格子左上角的，
    # 图心本来就在 (7.5, 7.5)，而打点器的转盘、分支器的枢纽还可能另有偏移。
    SPARK = (7.5, 7.5)

    def spark_center(self):
        """小圆圈在格子里的位置（逻辑像素，相对格子左上角）。

        元件图按顺时针 facing*90° 旋转，锚点跟着一起转，所以这里也按同样的顺序转。
        """
        x, y = self.SPARK
        for _ in range(getattr(self, "facing", 0) % 4):
            x, y = 15.0 - y, x
        return x, y

    def direct(self, bot):
        raise NotImplementedError

    def die(self):
        return True

    def save_facing(self):
        return getattr(self, "facing", 0)


class Belt(Tile):
    ident = "c"
    name = "Conveyor"
    desc = "Pushes the robot in the belt's direction!"

    def __init__(self, facing=LEFT):
        self.facing = facing % 4

    def direct(self, bot):
        bot.facing = self.facing
        bot.walked()

    def art(self):
        return {LEFT: "belt_l.png", UP: "belt_u.png",
                RIGHT: "belt_r.png", DOWN: "belt_d.png"}[self.facing]

    def draw(self, surf, px, py, frame=0):
        img = assets.tile_image(self.art())
        if self.facing in (LEFT, RIGHT):
            src = (0, (frame % 5) * 15, 15, 15)
        else:
            src = ((frame % 5) * 15, 0, 15, 15)
        surf.blit(img, (px, py), src)

    def code(self):
        return "c"


class Bridge(Tile):
    """Shift 点击传送带叠出来的桥：两条互相垂直的带子，机器人沿自己方向穿过。"""

    ident = "i"
    name = "Bridge"
    desc = "Pushes the robot along its axis of movement!"

    def __init__(self, over=None, under=None, facing=None):
        if facing is None:
            self.over = over or Belt(RIGHT)
            self.under = under or Belt(DOWN)
        else:
            # 原版编码 facing = (over.facing << 1) + (under.facing >> 1)
            self.over = Belt(facing >> 1)
            self.under = Belt((1 - self.over.facing % 2) + ((facing % 2) << 1))

    @property
    def facing(self):
        return (self.over.facing << 1) + (self.under.facing >> 1)

    def direct(self, bot):
        if bot.facing % 2 == self.under.facing % 2:
            bot.facing = self.under.facing
        else:
            bot.facing = self.over.facing
        bot.walked()

    def draw(self, surf, px, py, frame=0):
        self.under.draw(surf, px, py, frame)
        self.over.draw(surf, px, py, frame + 2)

    def code(self):
        return "i"


class Pusher(Tile):
    """打点器：沿自己朝向推，并把一个颜色追加到纸带尾部。"""

    ident = "b"
    name = "Writer"
    # 四色转盘（红左上/蓝右上/黄左下/绿右下）不在图心：`tools/design_build2.py` 里
    # W_CX,W_CY = 330,256（512 画布），换算到 15px 逻辑图就是 330*15/512 = 9.67、7.5。
    # 左边那个纯黑箭头让出了位置，所以转盘偏右。闪光要对准它中间那个小孔。
    SPARK = (9.67, 7.5)
    desc = "Writes a symbol onto the end of the tape!"
    color = BLUE

    def __init__(self, facing=LEFT):
        self.facing = facing % 4

    def direct(self, bot):
        bot.facing = self.facing
        bot.tape.push(self.color)
        bot.walked()

    def art(self):
        return {BLUE: "push_b_l.png", RED: "push_r_l.png",
                YELLOW: "push_y_l.png", GREEN: "push_g_l.png"}[self.color]

    def draw(self, surf, px, py, frame=0):
        img = assets.tile_image(self.art())
        if self.facing == LEFT:
            surf.blit(img, (px, py))
        else:
            rotated = _rotate(img, self.facing)
            surf.blit(rotated, (px, py))

    def code(self):
        return {BLUE: "b", RED: "r", YELLOW: "y", GREEN: "g"}[self.color]


class BluePusher(Pusher):
    ident, color = "b", BLUE
    name, desc = "Blue Writer", "Writes a blue symbol onto the end of the tape!"


class RedPusher(Pusher):
    ident, color = "r", RED
    name, desc = "Red Writer", "Writes a red symbol onto the end of the tape!"


class GreenPusher(Pusher):
    ident, color = "g", GREEN
    name, desc = "Green Writer", "Writes a green symbol onto the end of the tape!"


class YellowPusher(Pusher):
    ident, color = "y", YELLOW
    name, desc = "Yellow Writer", "Writes a yellow symbol onto the end of the tape!"


class Puller(Tile):
    """分支器：读纸带头。命中自己那对颜色就吃掉并从对应箭头走，否则走灰箭头（不消耗）。"""

    ident = "p"
    kind = "rb"         # rb 或 gy
    name = "B/R Branch"
    desc = "Reads the next symbol and pushes the robot in that direction!"
    # 中央枢纽的小圆在 (262,256)（512 画布）→ 15px 逻辑图 (7.68, 7.5)，略偏左：
    # 右边接了那根黑色输入筒。闪光对准枢纽里的小圆，不是格子中心。
    SPARK = (7.68, 7.5)

    def __init__(self, facing=DOWN, flip=False):
        self.facing = facing % 4
        self.flip = flip

    def direct(self, bot):
        symbols = (BLUE, RED) if self.kind == "rb" else (GREEN, YELLOW)
        got = bot.pull(symbols)
        if got == GREY:                     # 空纸带或颜色不对 → 灰色箭头，直行
            bot.facing = self.facing
        else:
            if self.kind == "gy":
                got -= 2
            bot.facing = (got * 2 - 1 + self.facing + (2 if self.flip else 0)) % 4
        bot.walked()

    def art(self):
        if self.kind == "rb":
            return "pull_rb_r.png" if self.flip else "pull_rb_l.png"
        return "pull_gy_r.png" if self.flip else "pull_gy_l.png"

    def draw(self, surf, px, py, frame=0):
        img = assets.tile_image(self.art())
        if self.facing == LEFT:
            surf.blit(img, (px, py))
        else:
            surf.blit(_rotate(img, self.facing), (px, py))

    def code(self):
        return self.ident

    def save_facing(self):
        return self.facing + (4 if self.flip else 0)


class BlueRedPuller(Puller):
    ident, kind = "p", "rb"
    name, desc = "B/R Branch", "Reads the next symbol and pushes the robot in that direction!"


class GreenYellowPuller(Puller):
    ident, kind = "q", "gy"
    name, desc = "G/Y Branch", "Reads the next symbol and pushes the robot in that direction!"


class Source(Tile):
    ident = "Source"
    name, desc = "Entrance", "Robots enter here. Handling is free!"
    solid = False

    def __init__(self):
        self.opened = False

    def direct(self, bot):
        if self.opened:
            bot.facing = DOWN
            bot.walked()
        else:
            bot.die(False)

    def draw(self, surf, px, py, frame=0):
        img = assets.tile_image("pipe.png")
        surf.blit(img, (px, py), (15 * (7 if self.opened else 0), 0, 15, 15))

    def code(self):
        return None


class Destination(Tile):
    ident = "Destination"
    name, desc = "Exit", "Robots that reach here are accepted!"
    solid = False

    def direct(self, bot):
        bot.die(True)

    def draw(self, surf, px, py, frame=0):
        img = assets.tile_image("shaft.png")
        surf.blit(img, (px, py), (0, 0, 15, 15))

    def code(self):
        return None


def _rotate(img, facing):
    """元件朝向（0=左 1=上 2=右 3=下，顺时针）→ 旋转后的 Art。"""
    return img.rotate(-90 * facing)


FACTORY = {"c": lambda f: Belt(f), "i": lambda f: Bridge(facing=f),
           "b": lambda f: BluePusher(f), "r": lambda f: RedPusher(f),
           "g": lambda f: GreenPusher(f), "y": lambda f: YellowPusher(f),
           "p": lambda f: BlueRedPuller(f % 4, f >= 4),
           "q": lambda f: GreenYellowPuller(f % 4, f >= 4)}

NAMES = ["Conveyor", "Bridge", "", "Blue Writer", "Red Writer", "B/R Branch",
         "Green Writer", "Yellow Writer", "G/Y Branch"]
DESCRIPTIONS = [
    "Pushes the robot in the belt's direction!",
    "Pushes the robot along its axis of movement!",
    "",
    "Writes a blue symbol onto the end of the tape!",
    "Writes a red symbol onto the end of the tape!",
    "Reads the next symbol and pushes the robot in that direction!",
    "Writes a green symbol onto the end of the tape!",
    "Writes a yellow symbol onto the end of the tape!",
    "Reads the next symbol and pushes the robot in that direction!"]


class Board:
    """一块盘面。坐标用原版的绝对格坐标：x∈[5+inv, 19-inv]，y∈[inv, 14-inv]。"""

    def __init__(self, dim):
        self.dim = dim
        self.inv = inv_offset(dim)
        self.cells = {}
        self.source = Source()
        self.dest = Destination()
        self.cells[(12, self.inv)] = self.source
        self.cells[(12, self.dim + self.inv - 1)] = self.dest

    # ---- 几何 ----
    @property
    def x0(self):
        return 5 + self.inv

    @property
    def y0(self):
        return self.inv

    @property
    def bx(self):
        """盘面左上角像素。"""
        return self.x0 * GRID

    @property
    def by(self):
        return self.y0 * GRID

    @property
    def size(self):
        return self.dim * GRID

    def in_bounds(self, x, y):
        return (self.x0 <= x < self.x0 + self.dim) and (self.y0 <= y < self.y0 + self.dim)

    def get(self, x, y):
        return self.cells.get((x, y))

    def put(self, x, y, tile):
        if not self.in_bounds(x, y):
            return False
        if isinstance(tile, (Source, Destination)):
            return False
        self.cells[(x, y)] = tile
        return True

    def remove(self, x, y):
        cur = self.get(x, y)
        if cur is None or not cur.solid:
            return False
        del self.cells[(x, y)]
        return True

    def clone(self):
        b = Board(self.dim)
        b.cells = dict(self.cells)
        b.source = Source()
        b.dest = Destination()
        b.cells[(12, self.inv)] = b.source
        b.cells[(12, self.dim + self.inv - 1)] = b.dest
        return b

    def parts_used(self):
        return sum(1 for x, y in self.cells
                   if not isinstance(self.cells[(x, y)], (Source, Destination)))

    # ---- 存档码 ----
    def dump(self):
        out = []
        for (x, y), t in sorted(self.cells.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            code = t.code()
            if code is None:
                continue
            out.append("%s%d:%df%d;" % (code, x, y, t.save_facing()))
        return "".join(out)

    def load(self, code):
        """解析原版存档码；越界或落在出入口上的元件会被丢弃（与 TileComponent.buildFromString 一致）。"""
        if not code:
            return 0
        n = 0
        for chunk in code.split(";"):
            chunk = chunk.strip()
            if len(chunk) < 5:
                continue
            ident = chunk[0]
            try:
                xy, f = chunk[1:].split("f")
                xs, ys = xy.split(":")
                x, y = int(xs), int(ys)
                facing = int(f)
            except ValueError:
                continue
            if ident not in FACTORY:
                continue
            if not self.in_bounds(x, y):
                continue
            if isinstance(self.cells.get((x, y)), (Source, Destination)):
                continue
            self.cells[(x, y)] = FACTORY[ident](facing)
            n += 1
        return n
