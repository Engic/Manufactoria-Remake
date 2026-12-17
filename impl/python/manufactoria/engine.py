"""无头（不画动画）运行引擎。

两件事：
1. run() —— 跑一条测试串，给出接受/拒绝/超时，以及纸带输出。
2. malevo_scan() —— MALEVOLENCE 引擎：把长度 <= mal_len 的所有 b/r 串全跑一遍，
   找出第一个反例（原版 MALEVOLENCE_ENIGMA）并累计总时间。

判定与 Timing 都照 Malevobot.as：每走一格算 1 tick，单串 100000 tick 上限。

**整体耐心上限我们故意比原版宽一倍**：原版 1,000,000 tick，这里用 2,000,000。
理由是寻优只要「能通关」就有意义，原版嫌太慢不肯收的解法（典型是存档里本来就能存的
长机器）照样值得当守擂目标和种子；代价是坏机器多扫一倍才判超时。
"""

from .tiles import DELTA, DOWN, GREY, SYMBOL_OF, LETTER_OF, Board

ACCEPT, REJECT, TIMEOUT = 1, 0, 2
TEST_TICKS = 100000
TIMEOUT_TICKS = 2000000


class Tape:
    """纸带：头部在左（原版 LinkedList，foremost = 头）。"""

    __slots__ = ("data",)

    def __init__(self, s=""):
        self.data = [SYMBOL_OF[c] for c in s if c in SYMBOL_OF]

    def push(self, color):
        self.data.append(color)

    def pull(self, allowed):
        """命中返回颜色并吃掉；空或不匹配返回 GREY（不消耗）。"""
        if not self.data:
            return GREY
        head = self.data[0]
        if head not in allowed:
            return GREY
        self.data.pop(0)
        return head

    def __str__(self):
        return "".join(LETTER_OF.get(c, "-") for c in self.data)


class Bot:
    """同时被无头引擎和动画引擎使用的最小机器人。"""

    __slots__ = ("facing", "accepted", "dead", "tape", "ticks")

    def __init__(self, test=""):
        self.facing = DOWN
        self.accepted = False
        self.dead = False
        self.tape = Tape(test)
        self.ticks = 0

    def walked(self):
        """保留接口，但不再记 tick —— 原版 Malevobot 每走一格只记 1 个 tick，
        计数由 `run_grid` 在「先走一格」那一步统一做。元件里再调它就变成 2 tick/格，
        和原版 SuccessState 的时间对不上（2026-12-16 修）。"""
        return None

    def die(self, accepted=False):
        self.dead = True
        self.accepted = accepted

    def pull(self, allowed):
        return self.tape.pull(allowed)


def local_grid(board: Board):
    """把绝对坐标的盘面压成原版 Malevobot 用的 dim*dim 数组。"""
    dim, x0, y0 = board.dim, board.x0, board.y0
    grid = [None] * (dim * dim)
    for (x, y), tile in board.cells.items():
        lx, ly = x - x0, y - y0
        if 0 <= lx < dim and 0 <= ly < dim:
            grid[ly * dim + lx] = tile
    return grid


def run_grid(grid, dim, test, limit=TEST_TICKS):
    """原版 Malevobot.runBot：先走一格再问脚下地块。"""
    bot = Bot(test)
    x, y = dim // 2, 0
    while bot.ticks <= limit:
        bot.ticks += 1
        dx, dy = DELTA[bot.facing]
        x += dx
        y += dy
        if not (0 <= x < dim and 0 <= y < dim):
            return REJECT, bot.ticks, str(bot.tape)
        tile = grid[y * dim + x]
        if tile is None:
            return REJECT, bot.ticks, str(bot.tape)
        tile.direct(bot)
        if bot.accepted:
            return ACCEPT, bot.ticks, str(bot.tape)
        if bot.dead:
            return REJECT, bot.ticks, str(bot.tape)
    return TIMEOUT, bot.ticks, str(bot.tape)


def run(board, test, limit=TEST_TICKS):
    return run_grid(local_grid(board), board.dim, test, limit)


def malevo_scan(level, board, chunk_ticks=60000):
    """生成器：分批推进 MALEVOLENCE 扫描，每批返回已完成 tick 数，结束时 return 结果字典。"""
    from .levels import malevo_strings

    grid = local_grid(board)
    dim = board.dim
    total = 0
    trials = 0
    slowest = 0
    slowest_str = ""
    result = {"time": 0, "trials": 0, "slowest": 0, "slowest_str": "",
              "enigma": None, "timed_out": False}
    budget = 0

    for test in malevo_strings(level):
        left = TIMEOUT_TICKS - total
        if left <= 0:
            result.update(time=TIMEOUT_TICKS, trials=trials, slowest=slowest,
                          slowest_str=slowest_str, enigma=None, timed_out=True)
            return result
        res, ticks, out = run_grid(grid, dim, test, min(TEST_TICKS, left))
        total += ticks
        trials += 1
        budget += ticks
        if res == TIMEOUT or not level.verdict(test, res == ACCEPT, out):
            result.update(time=TIMEOUT_TICKS if res == TIMEOUT else total,
                          trials=trials, slowest=slowest, slowest_str=slowest_str,
                          enigma=test, timed_out=res == TIMEOUT)
            return result
        if ticks > slowest:
            slowest, slowest_str = ticks, test
        if budget >= chunk_ticks:
            yield total
            budget = 0

    result.update(time=total, trials=trials, slowest=slowest, slowest_str=slowest_str,
                  enigma=None, timed_out=False)
    return result


def scan_all(level, board):
    """同步跑完（测试用）。"""
    gen = malevo_scan(level, board)
    while True:
        try:
            next(gen)
        except StopIteration as stop:
            return stop.value


def render_time(time_units):
    """原版 SuccessState.renderTime：把 tick 数当秒，m:ss。"""
    t = int(time_units)
    return "%d:%02d" % (t // 60, t % 60)
