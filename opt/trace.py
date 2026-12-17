"""压缩轨迹：一条测试串跑下来，机器人实际怎么走、停在哪、为什么停。

`manufactoria.engine.run_grid` 是逐 tick 对齐原版的热循环（还有动画引擎共用 Bot），
不适合往里塞记录代码；这里另写一份逐 tick 等价的实现，只给 `search.diagnose()` 的
少数几条失败串用（每条几毫秒）。等价性由 `verify()` 对拍 `engine.run` 保证：
结果码 / ticks / 纸带必须完全一致，任何不一致都算 bug。

给 AI 的不是整条 tick 路径（单串上限 10 万 tick，超时的机器会绕圈几十万次，
既贵又全是重复信息），而是压缩过的 5 项事实：

    停因   接受 / 出界 / 踩空格 / 死格 / 超时
    终点   停下来的格子（盘面绝对坐标，和 TILE_DOC 里的坐标同一口径）
    末步   最后 6 步的移动方向
    热格   经过次数最多的 3 个格子（绕圈的重灾区）
    循环   超时/绕圈时给出循环周期与覆盖格子数（带带长 > 16 时为「疑似」）

命令行：
    python -m opt.trace --level 24 --recipe <存档码>   跑一条串看轨迹
    python -m opt.trace --verify                       全记录对拍 engine.run
"""

import argparse
import json

from . import core                          # 先让 core 把 impl/python 挂进 sys.path
from manufactoria.engine import ACCEPT, REJECT, TEST_TICKS, TIMEOUT, Bot, local_grid
from manufactoria.engine import run as engine_run
from manufactoria.tiles import DELTA

ARROW = {0: "←", 1: "↑", 2: "→", 3: "↓"}
TAIL_STEPS = 6          # 末步报几步
HOT_KEEP = 3            # 热格报几个
HOT_MIN = 6             # 少于这么多 tick 的格子不算热
EXACT_TAPE = 16         # 带长不超过这个时，循环判定是精确的


def _tile_tag(tile):
    """死格/接受那一格的简写，和存档码同一套字母（Branch:q / Conveyor:c）。"""
    if tile is None:
        return None
    try:
        code = tile.code()
    except Exception:                          # noqa: BLE001  个别元件没实现 code()
        code = None
    name = getattr(tile, "name", None) or "?"
    return "%s:%s" % (name, code) if code else name


def _route(steps, cycle, stop, bot, board, tile):
    """把整条路径压成给 AI 看的那几项，别把 tick 明细甩出去。"""
    x0, y0 = board.x0, board.y0
    route = {"停因": stop}
    if steps:
        lx, ly, _f = steps[-1]
        route["终点"] = [lx + x0, ly + y0]
    tail = steps[-TAIL_STEPS:]
    if tail:
        route["末步"] = "".join(ARROW.get(f, "?") for _x, _y, f in tail)
    counts = {}
    for lx, ly, _f in steps:
        key = (lx + x0, ly + y0)
        counts[key] = counts.get(key, 0) + 1
    hot = sorted(counts.items(), key=lambda kv: -kv[1])
    hot = [[k[0], k[1], n] for k, n in hot[:HOT_KEEP] if n >= HOT_MIN]
    if hot:
        route["热格"] = hot
    if cycle:
        first, now = cycle
        period = now - first
        cells = {(x, y) for x, y, _f in steps[first:now]}
        entry = {"周期": period, "格子": len(cells)}
        if len(bot.tape.data) > EXACT_TAPE:
            entry["精确"] = False
        if period > 0:
            route["循环"] = entry
    tag = _tile_tag(tile)
    if tag:
        route["停格"] = tag
    return route


def run(board, test, limit=TEST_TICKS):
    """跑一条串，返回 (result, ticks, tape, route)。

    result/ticks/tape 与 `engine.run(board, test, limit)` 完全一致；route 见模块文档。
    """
    dim = board.dim
    grid = local_grid(board)
    bot = Bot(test)
    x, y = dim // 2, 0
    steps = []
    seen = {}
    cycle = None
    tile = None
    while bot.ticks <= limit:
        data = bot.tape.data
        key = (x, y, bot.facing, len(data), tuple(data[:8]), tuple(data[-8:]))
        first = seen.get(key)
        if first is None:
            seen[key] = len(steps)
        elif cycle is None:
            cycle = (first, len(steps))       # 状态重现 → 之后只会原样重复
        bot.ticks += 1
        dx, dy = DELTA[bot.facing]
        x += dx
        y += dy
        steps.append((x, y, bot.facing))
        if not (0 <= x < dim and 0 <= y < dim):
            return (REJECT, bot.ticks, str(bot.tape),
                    _route(steps, cycle, "出界", bot, board, None))
        tile = grid[y * dim + x]
        if tile is None:
            return (REJECT, bot.ticks, str(bot.tape),
                    _route(steps, cycle, "踩空格", bot, board, None))
        tile.direct(bot)
        if bot.accepted:
            return (ACCEPT, bot.ticks, str(bot.tape),
                    _route(steps, cycle, "接受", bot, board, tile))
        if bot.dead:
            return (REJECT, bot.ticks, str(bot.tape),
                    _route(steps, cycle, "死格", bot, board, tile))
    return (TIMEOUT, bot.ticks, str(bot.tape),
            _route(steps, cycle, "超时", bot, board, None))


# ---------------------------------------------------------------- 自检

def verify(limit_records=40, strings_per_record=12, log=print):
    """对拍 engine.run：同一台机器、同一串，结果/ticks/纸带必须一模一样。"""
    from . import records
    from manufactoria.levels.malevolence import malevo_strings

    doc = records.load()
    bad = 0
    checked = 0
    for name, lv_doc in list(doc["levels"].items())[:limit_records]:
        index = lv_doc["level_index"]
        lv = core.level_of(index)
        tests = malevo_strings(lv)
        if not tests:
            continue
        picks = tests[:strings_per_record // 2]
        picks += tests[len(tests) // 2: len(tests) // 2 + strings_per_record // 4]
        picks += tests[-strings_per_record // 4:]
        for rec in lv_doc["records"]:
            code = rec.get("code")
            if not code:
                continue
            try:
                board = core.decode_solution(index, code)
                board2 = core.decode_solution(index, code)
            except Exception:                  # noqa: BLE001
                continue
            for s in picks:
                got = run(board, s)
                want = engine_run(board2, s)
                checked += 1
                if (got[0], got[1], got[2]) != want:
                    bad += 1
                    log("!! 不一致 %s %s %s：%r != %r" % (name, rec["record_id"], s, got[:3], want))
            break                              # 每关只对拍一条机器，够用
    log("对拍 %d 条串，不一致 %d 条" % (checked, bad))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description="看一台机器在一条串上的压缩轨迹")
    ap.add_argument("--level", type=int, required=False, help="关卡索引（0 起）")
    ap.add_argument("--recipe", help="存档码（--level 必填）")
    ap.add_argument("--tape", default="", help="测试串，如 brr；空则用关卡的第一条")
    ap.add_argument("--verify", action="store_true", help="全记录对拍 engine.run")
    a = ap.parse_args(argv)

    from . import core, records

    if a.verify:
        return 1 if verify() else 0
    if a.level is None:
        ap.error("要么 --verify，要么给 --level")
    index = a.level
    lv = core.level_of(index)
    code = a.recipe
    if not code:
        doc = records.load()
        lv_doc = records.level_doc(doc, index, lv.name)
        best = (records.best_time(lv_doc) or records.best_parts(lv_doc) or {})
        code = best.get("code")
    board = core.decode_solution(index, code)
    tape = a.tape
    if not tape:
        from manufactoria.levels.malevolence import malevo_strings
        tape = (malevo_strings(lv) or [""])[0]
    r, ticks, out, route = run(board, tape)
    print(json.dumps({"result": r, "ticks": ticks, "tape": out, "route": route},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
