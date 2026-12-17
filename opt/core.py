"""寻优 agent 的接入层：机器码 ↔ 盘面 ↔ 引擎／截图。

对外四个函数（搜索、记录、agent 只认这几个）：

    decode_solution(index, code)          -> Board
    simulate(index, code)                 -> dict(ok, parts, time, ...)
    render_solution(index, code, png)      -> 写一张截图
    decode_code(code) / dump_code(cells)   -> 机器码 ↔ {(x,y): (ident, facing)}

指标口径和游戏内完全一致，所以 agent 找到的成绩可以直接跟存档里的纪录比：

    parts = Board.parts_used()      —— 成功页的 Total Parts，也就是存档 parts 表
    time  = scan_all()["time"]      —— 成功页的 TIME UNITS，也就是存档 times 表

`ok` 要求两关都过：关卡自带的 tests 全对（快筛），以及 MALEVOLENCE 全部串无反例、不超时。
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 游戏代码可能放在根目录，也可能被归到 impl/python（2026-12-15 的那次重构），两个都兜住
for _p in reversed((ROOT, os.path.join(ROOT, "impl", "python"))):
    if os.path.isdir(os.path.join(_p, "manufactoria")) and _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from manufactoria import share                                    # noqa: E402
from manufactoria.engine import ACCEPT, TIMEOUT, TIMEOUT_TICKS, run as engine_run, scan_all  # noqa: E402
from manufactoria.levels import LEVELS, get                       # noqa: E402
from manufactoria.tiles import Board                             # noqa: E402

SAVE_PATH = os.path.join(ROOT, "Manufactoria-Save.json")
OPT_DIR = os.path.join(ROOT, "opt")
ROUNDS_PATH = os.path.join(OPT_DIR, "rounds.jsonl")     # 逐关逐轮明细（算子是死是活都记在这）

# ---------------------------------------------------------------- 关卡

def level_of(index):
    lv = get(index)
    if lv is None:
        raise KeyError("没有第 %r 关" % (index,))
    return lv


def level_by_name(name):
    return next((lv for lv in LEVELS if lv.name == name), None)


# ---------------------------------------------------------------- 机器码

def decode_code(code):
    """机器码 -> {(x, y): (ident, facing)}。坏块直接跳过（和 Board.load 一致）。"""
    cells = {}
    for chunk in (code or "").split(";"):
        chunk = chunk.strip()
        if len(chunk) < 5:
            continue
        ident = chunk[0]
        try:
            xy, f = chunk[1:].split("f")
            xs, ys = xy.split(":")
            x, y, facing = int(xs), int(ys), int(f)
        except ValueError:
            continue
        cells[(x, y)] = (ident, facing)
    return cells


def dump_code(cells):
    """{(x, y): (ident, facing)} -> 机器码，次序和 Board.dump() 一致（先 y 后 x）。"""
    out = []
    for (x, y), (ident, facing) in sorted(cells.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        out.append("%s%d:%df%d;" % (ident, x, y, facing))
    return "".join(out)


def decode_solution(index, code):
    lv = level_of(index)
    board = Board(lv.dim)
    board.load(share.code_of(code))
    return board


def bom(level_index):
    """盘面可用范围的格坐标：(x0, y0, x1, y1)，出入口所占两格也在这里面。"""
    lv = level_of(level_index)
    inv = 7 - lv.dim // 2
    x0, y0 = 5 + inv, inv
    return x0, y0, x0 + lv.dim - 1, y0 + lv.dim - 1


# ---------------------------------------------------------------- 仿真

def simulate(index, code, fast=True):
    """跑一台机器，返回通关与否 + 两个成绩。

    fast=True 时先用关卡自带的 tests 快筛一遍：绝大部分废解在几个 tick 内就露馅，
    省掉一次 100 万 tick 上限的 MALEVOLENCE 扫描。
    """
    lv = level_of(index)
    try:
        board = decode_solution(index, code)
    except Exception as exc:                        # noqa: BLE001  码坏了就是废解
        return {"ok": False, "parts": 0, "time": None, "trials": 0,
                "enigma": None, "timed_out": False, "why": "机器码解析失败: %s" % exc}

    parts = board.parts_used()
    res = {"ok": False, "parts": parts, "time": None, "trials": 0,
           "enigma": None, "timed_out": False, "why": ""}

    if fast:
        for test in lv.tests:
            r, _ticks, out = engine_run(board, test)
            if r == TIMEOUT:
                res.update(why="固定测试 '%s' 超时" % test)
                return res
            if not lv.verdict(test, r == ACCEPT, out):
                res.update(why="固定测试 '%s' 判错" % test)
                return res

    try:
        scan = scan_all(lv, board)
    except Exception as exc:                        # noqa: BLE001
        res.update(why="MALEVOLENCE 扫描异常: %s" % exc)
        return res

    ok = scan["enigma"] is None and not scan["timed_out"]
    res.update(ok=ok, time=scan["time"], trials=scan["trials"],
               enigma=scan["enigma"], timed_out=scan["timed_out"])
    if not ok:
        res["why"] = ("MALEVOLENCE 超时（%s）" % (scan.get("enigma") or "")) if scan["timed_out"] \
            else ("反例 '%s' 判错" % (scan.get("enigma") or ""))
    return res


# ---------------------------------------------------------------- 截图

_SHOT = {}


def _shotter(scale=4):
    """一个复用的无头 Game 实例。

    存档路径换成 opt/_shotsave.json：BuildState 离开盘面时会自动存档，
    绝不能让它写到玩家真正的 Manufactoria-Save.json 上。
    """
    if "game" not in _SHOT:
        from manufactoria.game import Game
        from manufactoria.save import Save

        game = Game(scale=scale, headless=True)
        tmp = os.path.join(OPT_DIR, "_shotsave.json")
        game.save = Save(tmp)
        game.save.write()
        _SHOT["game"] = game
    return _SHOT["game"]


def render_solution(index, code, png_path, scale=4):
    """把盘面画成一张截图（4 倍，1280x960），返回路径。"""
    game = _shotter(scale)
    game.open_level(index, code=share.code_of(code))
    game.mouse = (-999, -999)               # 别让悬浮说明气泡进场
    os.makedirs(os.path.dirname(os.path.abspath(png_path)), exist_ok=True)
    game.shot(png_path)
    return png_path


def slug(name):
    return "".join(c.lower() if c.isalnum() else "_" for c in str(name)).strip("_")


def shot_path(index, level_name, parts, time_units, record_id=""):
    """一条纪录的截图路径：文件名带成绩和 record_id，天然唯一。

    只带成绩不够——两台的机器级解法可能成绩完全相同（并列），文件名就会撞在一起。
    """
    rel = "shots/optimized/lvl%02d_%s_%s_%dp_%dt.png" % (
        index + 1, slug(level_name), slug(record_id or "x"),
        parts or 0, time_units or 0)
    return os.path.join(ROOT, rel.replace("/", os.sep)), rel.replace(os.sep, "/")


def check_render():
    """自检：截图用的 Game 能起来。"""
    _shotter(1)
    return True
