"""opt 包的自动测试：结构语义、子结构切分、结构算子。

跑法：

    .\.venv\Scripts\python.exe tools\opttest.py          # 或直接 -m opt.tests

只测 `opt/` 这套寻优代码，不碰界面；界面/引擎的用例在 `tools/selftest.py` 那四套里。
原则与 `TESTING.md` 一致：**发现 bug 就先写一条会红的用例钉住它**，修好再登记到
`TESTING.md` 第五节（编号 `OPT-nn`）。这里每条用例都断言一件与引擎语义有关的事，
不是在测「函数没崩」。

无头注意：`core` 会自己设 `SDL_VIDEODRIVER=dummy`，所以不需要外层再设。
"""

import os
import sys
import traceback

from . import core, motif, structural

from manufactoria.engine import Bot, run as engine_run        # noqa: E402
from manufactoria.tiles import Board, Bridge, Belt, Puller, DELTA  # noqa: E402

CASES = []


def case(fn):
    CASES.append(fn)
    return fn


# ---------------------------------------------------------------- 与引擎对拍

def _probe_board(dim=9):
    """一块空盘：源在 (12, inv)，出口在 (12, inv+dim-1)，机器人从源往下走。"""
    return Board(dim)


@case
def opt_01_puller_routes_match_engine():
    """OPT-01 分支器「哪个符号走哪个口」必须与引擎一致（2 对色 × 8 朝向 × 5 条串）。

    做法：把分支器放在源正下方，三个口全开着（相邻格都是空的），机器人踩进哪个空格就
    说明它从哪个口出来——直接和 `engine.run` 的终点比。
    """
    board = _probe_board()
    pos = (12, board.y0 + 1)
    tapes = ["", "b", "r", "g", "y"]
    for ident, cls in (("p", Puller), ("q", Puller)):
        for facing in range(8):
            tile = cls(facing % 4, facing >= 4)
            if ident == "q":
                from manufactoria.tiles import GreenYellowPuller
                tile = GreenYellowPuller(facing % 4, facing >= 4)
            board.cells[pos] = tile
            routes = motif.puller_routes(ident, facing)
            for tape in tapes:
                bucket = tape if tape in routes else "grey"
                want = (pos[0] + DELTA[routes[bucket]][0], pos[1] + DELTA[routes[bucket]][1])
                _r, _ticks, _out, route = _trace(board, tape)
                got = tuple(route["终点"])
                assert got == want, ("%s facing=%d tape=%r 期望走 %r 口到 %r，实际停在 %r"
                                     % (ident, facing, tape, bucket, want, got))
            del board.cells[pos]


@case
def opt_02_bridge_step_matches_engine():
    """OPT-02 桥的出入轴：`step_exit` 必须和 `Bridge.direct` 推出的朝向一致（8×4 组）。"""
    for facing in range(8):
        for din in range(4):
            bot = Bot("")
            bot.facing = din
            Bridge(facing=facing).direct(bot)
            want = bot.facing
            got = motif.step_exit("i", facing, din)
            assert got == want, "桥 facing=%d 进向=%d：算出 %d，引擎给 %d" % (
                facing, din, got, want)


def _trace(board, tape):
    from . import trace
    return trace.run(board, tape)


@case
def opt_03_dest_is_not_dump():
    """OPT-03 走进出口的段必须判成 `dest`，不能当成「掉进空格」（BUG：终格先查 cells 后查 dest）。"""
    board = _probe_board()
    y0 = board.y0
    dest_y = board.dim + y0 - 1
    for y in range(y0 + 1, dest_y):
        board.cells[(12, y)] = Belt(3)                  # 一路向下直通出口
    cells = {(12, y): ("c", 3) for y in range(y0 + 1, dest_y)}
    bounds = (board.x0, y0, board.x0 + board.dim - 1, dest_y)
    segs = motif.segments(cells, bounds)
    first = [s for s in segs if s["head_kind"] == "source"][0]
    assert first["end"]["kind"] == "dest", "应当一路走到出口，实际判成 %r" % (first["end"],)
    assert len(first["cells"]) == dest_y - y0 - 1


# ---------------------------------------------------------------- 放弃点

def _dump_board():
    """源→右→下→掉进 (11,4) 这个空格；另有分支器把另一条路也送进 (11,4)。"""
    bounds = (8, 3, 16, 11)
    cells = {(12, 4): ("c", 2), (13, 4): ("c", 3)}
    return cells, bounds


@case
def opt_04_dump_targets_and_reserved():
    """OPT-04 放弃点：掉进空格的那一格必须被算成「预留」，不能当普通空位。"""
    cells, bounds = _dump_board()
    dumps = motif.dump_targets(cells, bounds, source=(12, 3), dest=(12, 11))
    targets = {(d["to"][0], d["to"][1]) for d in dumps if d["kind"] == "hole"}
    assert (13, 5) in targets, "链尾应当掉进 (13,5)：%r" % (dumps,)
    hold = motif.reserved(cells, bounds, source=(12, 3), dest=(12, 11))
    assert (13, 5) in hold
    free = motif.free_cells(cells, bounds, source=(12, 3), dest=(12, 11))
    assert (13, 5) not in free, "放弃点被当成普通空格了"
    assert (10, 4) in free, "普通空格没被算成可用的"
    pic = motif.ascii_map(cells, bounds, dumps)
    assert "x" in pic, "字符图里放弃点要画成 x"


@case
def opt_05_ascii_map_accepts_both_dump_shapes():
    """OPT-05 字符图既能吃 dict 形式的放弃点也能吃元组（BUG：只认元组，dict 直接 KeyError）。"""
    cells = {(1, 1): ("c", 2)}
    bounds = (0, 0, 3, 3)
    a = motif.ascii_map(cells, bounds, [{"to": [2, 1], "kind": "hole", "from": [1, 1], "dir": 2}])
    b = motif.ascii_map(cells, bounds, [(2, 1, "hole", 2)])
    assert a == b


# ---------------------------------------------------------------- 切分 / 归一化

@case
def opt_06_segments_split_at_branch():
    """OPT-06 段在决策点处断开：源到分支器之间是一条段，分支器的每个口各起一条。"""
    bounds = (8, 3, 16, 11)
    cells = {(12, 4): ("c", 3), (12, 5): ("c", 3), (12, 6): ("p", 3)}
    segs = motif.segments(cells, bounds, source=(12, 3), dest=(12, 11))
    src = [s for s in segs if s["head_kind"] == "source"][0]
    assert [tuple(c[:2]) for c in src["cells"]] == [(12, 4), (12, 5)]
    assert src["end"]["kind"] == "branch" and tuple(src["end"]["pos"]) == (12, 6)
    outs = [s for s in segs if tuple(s["head"]) == (12, 6)]
    assert len(outs) == 3, "分支器三个口各一条段，实际 %d 条" % len(outs)
    assert all(s["len"] == 0 and s["end"]["kind"] == "dump" for s in outs)


@case
def opt_07_canonical_under_d4():
    """OPT-07 旋转/反射算同一个变体，长度不同算不同变体。"""
    # 注意：变换必须同时作用于「格子坐标」「入口」「放弃点」三处。只换朝向、或只换格子
    # 不换入口，造出来的就不是同一结构的像——这条用例先后栽过这两次（见 TESTING.md）。
    src = {(0, 0): ("c", 2), (1, 0): ("c", 2), (2, 0): ("c", 3)}   # 横着向右 2 格后拐下
    end_pos, end_dir = (2, 1), 3
    entry_pos, entry_dir = (-1, 0), 2                              # 机器人从左边进来

    def seg_of(cells, epos, edir, pos, d):
        return {"cells": [[p[0], p[1], v[0], v[1]] for p, v in cells.items()],
                "end": {"kind": "dump", "pos": [pos[0], pos[1]], "dir": d},
                "writes": "", "turns": [1], "start": [0, 0], "len": len(cells),
                "head_kind": "source", "head_dir": edir,
                "entry": {"pos": [epos[0], epos[1]], "dir": edir}}

    base = motif.canonical(seg_of(src, entry_pos, entry_dir, end_pos, end_dir))
    keys = set()
    for mirrored in (False, True):
        for k in range(4):
            tc = motif.transform_cells(src, mirrored, k)
            ox, oy = min(p[0] for p in tc), min(p[1] for p in tc)
            moved = {(x - ox, y - oy): v for (x, y), v in tc.items()}

            def rel(p):
                q = motif._tp(p[0], p[1], mirrored, k)
                return (q[0] - ox, q[1] - oy)

            keys.add(motif.canonical(seg_of(moved, rel(entry_pos),
                                            motif._td(entry_dir, mirrored, k),
                                            rel(end_pos),
                                            motif._td(end_dir, mirrored, k))))
    assert len(keys) == 1 and base in keys, \
        "8 个对称应当给出同一个规范形，实际 %d 个" % len(keys)
    longer = {(0, 0): ("c", 2), (1, 0): ("c", 2), (2, 0): ("c", 2), (3, 0): ("c", 3)}
    assert motif.canonical(seg_of(longer, entry_pos, entry_dir, (3, 1), 3)) != base, \
        "长一格的段不该算同一变体"
    # 格子一样、坑位不同的段也不是同一变体：功能里包含「从这格出去会踩空」
    assert motif.canonical(seg_of(src, entry_pos, entry_dir, (2, -1), 1)) != base, \
        "坑位不同的段不该算同一变体"
    # 格子一样、入口不同的段同样不是同一变体：装配时从哪一边接进来是要紧的
    assert motif.canonical(seg_of(src, (0, -1), 3, end_pos, end_dir)) != base, \
        "入口不同的段不该算同一变体"


@case
def opt_08_function_key_ignores_geometry():
    """OPT-08 功能=写出的符号+终点类别；几何不同的画法只是不同变体。"""
    a = {"writes": "b", "end": {"kind": "branch", "pos": [5, 5]}, "cells": [[0, 0, "b", 2]]}
    b = {"writes": "b", "end": {"kind": "branch", "pos": [9, 2]}, "cells": [[0, 0, "c", 2]]}
    assert motif.function_key(a) == motif.function_key(b)
    c = {"writes": "br", "end": {"kind": "branch", "pos": [5, 5]}, "cells": []}
    assert motif.function_key(a) != motif.function_key(c)


# ---------------------------------------------------------------- 结构算子

@case
def opt_09_reroute_shortens_detour():
    """OPT-09 S1：一段「凹」形绕远必须能提出更短的直线，且省下的元件数算对。"""
    bounds = (0, 0, 20, 15)
    # 源 (12,0) → 下 3 格 → 右 1 → 下 2 → 左 1 → 再往下掉进 (12,6) 空格：共 7 格绕远，
    # 直连只需要 (12,1)…(12,5) 五格向下，应省 2 格。
    cells = {(12, 1): ("c", 3), (12, 2): ("c", 3), (12, 3): ("c", 2),
             (13, 3): ("c", 3), (13, 4): ("c", 3), (13, 5): ("c", 0), (12, 5): ("c", 3)}
    cands = structural.candidates(cells, bounds, source=(12, 0), dest=(12, 14))
    rer = [c for c in cands if c["op"] in ("reroute", "hot")]
    assert rer, "应当提出重布线的候选"
    rer.sort(key=lambda c: -c["saves"])
    top = rer[0]
    assert top["saves"] == 2, "7 格绕远直连成 5 格，应省 2 格，实际 %d" % top["saves"]
    new = top["cells"]
    assert len(new) == 5 and set(new) == {(12, y) for y in range(1, 6)}, \
        "直连结果应当是 (12,1)…(12,5) 五格，实际 %r" % sorted(new)
    assert all(new[(12, y)][1] == 3 for y in range(1, 6)), "直连的朝向应全部向下"


@case
def opt_10_reroute_never_plugs_dump():
    """OPT-10 重布线不许把放弃点铺掉：走线要经过某个放弃点时，这条候选不能提出来。"""
    bounds = (0, 0, 20, 15)
    # 源 (12,0) → 下到 (12,2) → 右到 (14,2)；右边那条链掉进 (15,2)。
    # 另一条支路的放弃点是 (13,2)：如果重布线想从 (12,2) 直着往右走，就必须占用它。
    cells = {(12, 1): ("c", 3), (12, 2): ("c", 3), (12, 3): ("c", 2), (13, 3): ("c", 2),
             (14, 3): ("c", 1), (14, 2): ("c", 1), (14, 1): ("c", 1)}
    hold = motif.reserved(cells, bounds, source=(12, 0), dest=(12, 14))
    cands = structural.candidates(cells, bounds, source=(12, 0), dest=(12, 14))
    for cand in cands:
        newly = set(cand["cells"]) - set(cells)
        clash = newly & hold
        assert not clash, "候选 %s 把放弃点 %r 铺上了" % (cand["why"], clash)


@case
def opt_11_collapse_deletes_dead_branch():
    """OPT-11 S3：同一决策点两个口都掉坑 → 较长那条支路整段删掉（判错不变、走得更少）。"""
    bounds = (0, 0, 20, 15)
    # 分支器 (12,2) 朝下：灰口↓直接掉进 (12,3) 的空格；红口←走 3 格掉进 (8,2) 的空格
    cells = {(12, 1): ("c", 3), (12, 2): ("p", 3),
             (11, 2): ("c", 0), (10, 2): ("c", 0), (9, 2): ("c", 0)}
    cands = structural.collapse_candidates(cells, bounds, source=(12, 0), dest=(12, 14))
    assert cands, "两个口都掉坑，应当提出塌缩候选"
    top = cands[0]
    assert top["op"] == "collapse" and top["saves"] == 3
    assert set(top["cells"]) == {(12, 1), (12, 2)}


@case
def opt_12_collapse_keeps_shared_cells():
    """OPT-12 支路的格子被别的段共用时不许整段删（否则把别人的路也拆了）。"""
    bounds = (0, 0, 20, 15)
    # 分支器 (12,2) 朝下：灰口↓绕一大圈经 (11,4)(11,3) 到 (11,2)，红口←也先踩 (11,2)，
    # 两条口最后都掉进 (8,2)。(11,2)(10,2)(9,2) 被两条段共用 → 谁都不能整段删。
    cells = {(12, 1): ("c", 3), (12, 2): ("p", 3),
             (12, 3): ("c", 3), (12, 4): ("c", 0), (11, 4): ("c", 1), (11, 3): ("c", 1),
             (11, 2): ("c", 0), (10, 2): ("c", 0), (9, 2): ("c", 0)}
    segs = motif.segments(cells, bounds, (12, 0), (12, 14))
    use = structural._usage(segs)
    assert use[(11, 2)] >= 2 and use[(10, 2)] >= 2, "用例前提不成立：这段没被共用"
    cands = structural.collapse_candidates(cells, bounds, source=(12, 0), dest=(12, 14))
    for cand in cands:
        missing = set(cells) - set(cand["cells"])
        assert not (missing & {(11, 2), (10, 2), (9, 2)}), \
            "候选 %s 删掉了被共用的格子 %r" % (cand["why"], missing)
    assert not cands, "两条口都靠共用格子才走到放弃点，此时不该提塌缩候选"


@case
def opt_13_fold_deletes_unreachable_subtree():
    """OPT-13 S3b：拆掉决策点后走不到的子树要一起删，且删完真的没有走不到的格子。"""
    bounds = (0, 0, 20, 15)
    cells = {(12, 1): ("c", 3), (12, 2): ("p", 3),
             (11, 2): ("c", 0), (10, 2): ("c", 0), (10, 3): ("c", 3)}
    cands = structural.fold_candidates(cells, bounds, source=(12, 0), dest=(12, 14))
    assert cands, "折叠后应当有走不到的格子可删"
    for cand in cands:
        live = motif.reachable(cand["cells"], bounds, (12, 0), (12, 14))
        assert set(cand["cells"]) == live, "折叠候选里还留着走不到的格子"


@case
def opt_14_corpus_candidates_respect_reserved():
    """OPT-14 全库 28 关：任何结构候选都不许新增到放弃点上，且不能凭空多出元件。"""
    from . import records
    doc = records.load()
    total = 0
    for name, lv_doc in doc["levels"].items():
        index = lv_doc["level_index"]
        best = None
        for rec in lv_doc.get("records", []):
            if rec.get("ok") and rec.get("code"):
                if best is None or (rec.get("parts") or 0) < (best.get("parts") or 0):
                    best = rec
        if not best:
            continue
        bounds = core.bom(index)
        cells = core.decode_code(best["code"])
        hold = motif.reserved(cells, bounds)
        for cand in structural.candidates(cells, bounds):
            total += 1
            newly = set(cand["cells"]) - set(cells)
            assert not (newly & hold), "%s 候选踩了放弃点" % name
            assert len(cand["cells"]) <= len(cells), "%s 候选把机器做大了" % name
    assert total >= 0


@case
def opt_15_restructure_plumbing():
    """OPT-15 `restructure` 的账目与返回值：不改进时原样返回，统计字段齐全。"""
    from . import records

    class Ev:
        def __init__(self):
            self.x0, self.y0, self.x1, self.y1 = (0, 0, 20, 15)
            self.used = 0

        def left(self):
            return 40 - self.used

        def evaluate(self, cells):
            self.used += 1
            code = core.dump_code(cells)
            return code, {"ok": True, "parts": len(cells), "time": 1000}

    doc = records.load()
    lv = core.level_of(5)
    rec = [r for r in doc["levels"][lv.name]["records"] if r.get("ok") and r.get("code")][0]
    cells = core.decode_code(rec["code"])
    code, res, stats = structural.restructure(Ev(), rec["code"], {"ok": True,
                                                                 "parts": len(cells),
                                                                 "time": 10 ** 9})
    assert set(stats) >= {"tries", "ok", "accepted", "kinds", "ops"}
    assert stats["accepted"] == 0 or len(code) > 0


@case
def opt_16_variant_ports_are_relative_and_stable():
    """OPT-16 变体库里的口位是相对坐标：同一变体的不同画法给出同一张装配图。

    这条钉的是「变体表能不能直接照着装配」——绝对坐标（各关自己的画布位置）对装配毫无
    用处，而且会让同一个变体在不同关里看起来不一样。
    """
    from . import records
    doc = records.load()
    seen = {}
    pairs = 0
    for name, lv_doc in doc["levels"].items():
        index = lv_doc["level_index"]
        bounds = core.bom(index)
        best = None
        for rec in lv_doc.get("records", []):
            if rec.get("ok") and rec.get("code"):
                if best is None or (rec.get("parts") or 0) < (best.get("parts") or 0):
                    best = rec
        if not best:
            continue
        cells = core.decode_code(best["code"])
        for seg in motif.segments(cells, bounds):
            if not seg["cells"]:
                continue
            v = motif.variant_of(seg, index)
            first = seen.get(v["key"])
            if first is None:
                seen[v["key"]] = v
                continue
            pairs += 1
            assert first["art"] == v["art"], \
                "同一变体两种画法的装配图不一样：%r vs %r" % (first["art"], v["art"])
            assert first["canon_ports"] == v["canon_ports"], \
                "同一变体两种画法的口位不一样：%r vs %r" % (first["canon_ports"],
                                                            v["canon_ports"])
            for pos in ([v["canon_ports"]["entry"]["pos"]]
                        + ([v["canon_ports"]["exit"]["pos"]]
                           if v["canon_ports"]["exit"]["pos"] else [])):
                art = v["art"]
                assert 0 <= pos[1] < len(art) and 0 <= pos[0] <= len(art[0]), \
                    "口位 %r 掉到装配图外面了（图 %r）" % (pos, art)
    assert pairs > 100, "语料里重复出现的变体太少（%d 对），用例没验到什么" % pairs


@case
def opt_17_window_shortens_when_l_blocked():
    """OPT-17 S4：L 形全被别的元件堵死时，窗口搜索仍能找到更短的阶梯走线。

    这条钉的是 S1 的盲区：`l_paths` 只会直线和一个拐弯，被堵住就完全提不出候选；而现实
    里很多段正是被挤成阶梯的。
    """
    bounds = (6, 0, 20, 14)
    cells = {(12, 1): ("c", 3), (12, 2): ("c", 3), (12, 3): ("c", 2), (13, 3): ("c", 3),
             (13, 4): ("c", 3), (13, 5): ("c", 3), (13, 6): ("c", 2), (14, 6): ("c", 3),
             (14, 7): ("c", 0), (13, 7): ("c", 0), (12, 7): ("c", 3),
             (12, 4): ("c", 3)}          # 别的段的元件，正好堵死直下的那条竖线
    segs = motif.segments(cells, bounds, (12, 0), (12, 8))
    assert structural.segment_candidates(cells, bounds, segs) == [], \
        "用例前提不成立：这个形状的 L 形应当全被挡住"
    cands = structural.window_candidates(cells, bounds, segs)
    assert cands, "窗口搜索应当提出更短的阶梯走线"
    top = cands[0]
    assert top["op"] == "window" and top["saves"] == 2, \
        "11 格应当能压到 9 格（省 2），实际 %r" % (top["saves"],)
    new = top["cells"]
    assert len(new) == len(cells) - 2, "整机应当少 2 格，实际 %d → %d" % (len(cells), len(new))
    # 造出来的走线必须真的走得通：从起点顺着朝向一格一格走，走过 9 格后正好踩进出口
    pos = (12, 1)
    walked = []
    for _ in range(12):
        if pos not in new:
            break
        walked.append(pos)
        d = new[pos][1]
        pos = (pos[0] + DELTA[d][0], pos[1] + DELTA[d][1])
    assert len(walked) == 9 and pos == (12, 8), \
        "重铺后的走线断了：走了 %d 格，落点 %r" % (len(walked), pos)
    assert (12, 4) in new, "被别的段占着的格子不许被删掉"


# ---------------------------------------------------------------- 入口

@case
def opt_18_propose_uses_zero_based_index():
    """OPT-18 提案工具的口径：`--index` 是 0 起，判分只认引擎。

    踩过的坑：第一版用「显示关卡号」当参数，`--level 11` 实际打到了 Soldiers（9×9）
    而不是 Milidogs（7×7），于是同一条程序在「错误关卡」上被判死，白查了半天分支
    语义。这条同时钉住两件事：乒乓机在 index 10 通关并优于旧纪录，在 index 11 不通关。
    """
    from . import propose
    src = os.path.join(core.OPT_DIR, "proposals", "lvl11_pingpong.py")
    with open(src, "r", encoding="utf-8") as f:
        text = f.read()

    out = propose.evaluate(10, text)
    assert out["error"] is None, "程序没跑通：%s" % out["error"]
    top = propose.best(out["rows"])
    assert top and top["ok"], "乒乓机应当通关：%r" % (out["rows"],)
    assert top["parts"] == 8, "应当 8 件，实际 %r" % (top["parts"],)
    cur = propose.record_best(10)
    assert top["time"] <= cur["time"], "没比现纪录更快：%r vs %r" % (top["time"], cur["time"])

    wrong = propose.evaluate(11, text)              # Soldiers!（9×9），同一台机器不该通关
    assert not (propose.best(wrong["rows"]) or {}).get("ok"), \
        "同一台机器在 Soldiers 上也通关了，说明关卡序号口径又串了"


@case
def opt_19_tick_accounting_is_one_per_cell():
    """OPT-19 时间口径：每走一格记 1 tick（对齐原版 Malevobot）。

    原来 `run_grid` 记一次、元件 `walked()` 又记一次，等于 2 tick/格，n 格直道
    记 2n-1 tick。这让我们所有 time 纪录和原版 SuccessState 的时间差一倍，
    下界公式也被带偏成 2·dim-3。2026-12-16 修掉元件里的加记，改成 1 tick/格：
    n 格直道 = n tick（最后死在空格上那一步也算）。
    """
    code = core.decode_solution(0, "c12:6f3;c12:7f3;c12:8f3;")
    res, ticks, _out = engine_run(code, "b")
    dim = code.dim
    steps = 0
    for _ in range(dim * dim):
        steps += 1
        tile = code.cells.get((code.x0 + dim // 2, code.y0 + steps))
        if tile is None or tile.ident == "Destination":
            break
    assert ticks == steps, \
        "口径变了：走了 %d 格、记了 %d tick（应为 1 tick/格）" % (steps, ticks)


@case
def opt_20_forced_levels_go_first():
    """OPT-20 信箱里有回信的关卡必须插队到队首，而且不能被抽签挤出局。

    踩过的坑：提案器把方案写进 outbox 后，该关仍要等 `priority.plan` 随机轮转
    （低优先级关预算只有几十、可能几小时才轮到），期间请求还被下一轮 offer 覆盖。
    修法是 `plan(force=[...])`：这类关直接排最前、预算至少一份基准。
    """
    from . import priority, records
    import random
    doc = records.load()
    rows = priority.rank(doc)
    assert len([r for r in rows if not r["skip"]]) >= 3, "关卡太少，测不出插队"
    # 故意挑一个「不插队时基本进不了本轮」的关：weight 最低的那个
    low = min((r for r in rows if not r["skip"]), key=lambda r: r["weight"])["index"]
    got = priority.plan(doc, levels_per_pass=3, budget=60,
                        rng=random.Random(0), force=[low])
    assert got[0]["index"] == low, "插队关没排到第一位：%r" % ([r["index"] for r in got],)
    assert got[0].get("forced"), "插队关没打 forced 标记"
    assert got[0]["budget"] >= 60, "插队关预算被压到基准以下：%r" % (got[0]["budget"],)
    # 已经出局的关（双证最优/没种子）叫不醒，别白烧预算
    skip = [r["index"] for r in rows if r["skip"]]
    if skip:
        out = priority.plan(doc, levels_per_pass=3, budget=60,
                            rng=random.Random(0), force=skip)
        assert skip[0] not in [r["index"] for r in out], "出局的关被插队叫醒了"


@case
def opt_21_agent_sweeps_outbox_for_pending_levels():
    """OPT-21 每轮开头的信箱扫描：outbox 里待消费的关要被 `agent.pending_levels()` 认出来。

    这条钉的是「提案写进 outbox → 下一轮开头扫到 → 插队去消费」这条链路的第一环。
    `pending_levels()` 必须能容忍脏数据（缺 level_index、非数字），且不产生重复。
    """
    from . import agent, aibrain
    real = aibrain.pending
    fake = [
        {"req_id": "a", "level_index": 3},
        {"req_id": "b", "level_index": 3},          # 同一关两条：只能算一次
        {"req_id": "c", "level_index": 10},
        {"req_id": "d"},                            # 缺字段：跳过
        {"req_id": "e", "level_index": "oops"},      # 非数字：跳过
    ]
    aibrain.pending = lambda index=None: list(fake)
    try:
        assert agent.pending_levels() == [3, 10], \
            "扫描结果不对：%r" % (agent.pending_levels(),)
    finally:
        aibrain.pending = real


@case
def opt_22_cost_block_measures_tick_per_symbol():
    """OPT-22 请求里必须带「每符号 tick」这把尺子。

    踩过的坑：判「还有没有优化空间」时只看 `bounds.time`（走廊下界，每串只算一趟
    入口到出口），输出/栈类会显示差 20 倍，于是要么盲目乐观、要么被结构算子连续
    0 通关误导成「已饱和」——两头都错。真实标尺是 time ÷ 全串符号总数：
    ≤3 个符号只被碰一两次（饱和），≥8 说明在反复重读（有结构空间）。
    """
    from . import aibrain, records
    from manufactoria.levels.malevolence import malevo_strings
    for index in (5, 13, 19):
        d = aibrain.context(index, records.load(), samples=2)
        cost = d.get("cost") or {}
        lv = core.level_of(index)
        strings = malevo_strings(lv)
        assert cost.get("symbols") == sum(len(s) for s in strings), \
            "符号总数不对（lvl%d）：%r" % (index, cost.get("symbols"))
        assert cost.get("one_tick_floor") == cost["symbols"], "1 tick/符号 地板算错"
        best = d["current"].get("best_time") or {}
        if best.get("time"):
            want = round(best["time"] / cost["symbols"], 2)
            assert abs(cost["tick_per_symbol"] - want) < 1e-6, \
                "tick/符号 算错：%r != %r" % (cost["tick_per_symbol"], want)
            assert cost["tick_per_symbol"] > 1.0, \
                "现机每符号不到 1 tick，说明口径变了，全库 time 纪录要重算"


@case
def opt_23_ascii_keeps_branch_flip_bit():
    """OPT-23 交给提案者的盘面图必须保留分支/桥的翻转位。

    踩过的坑：`render_ascii` 用 `facing % 4`，把 p/q/i 的 +4（翻转）抹平成正方向。
    AI 照图重建机器，所有分支左右出口反转，引擎报「不通关」，看着像算法错，
    实际是信息在通道里丢了。现在翻转写成大写字母（p> → P>），2 字符一格不变。
    """
    from . import sandbox
    cells = {(12, 5): ("p", 2), (12, 6): ("p", 6),      # 同向、差一个翻转位
             (13, 5): ("q", 1), (13, 6): ("q", 5),
             (14, 5): ("i", 0), (14, 6): ("i", 4)}
    pic = sandbox.render_ascii(cells, 12, 5, 14, 6)
    rows = [r for r in pic.split("\n")]
    cut = lambda row: [row[i:i + 2].strip() for i in range(0, 3 * 2, 2)]   # noqa: E731
    assert cut(rows[0]) == ["p>", "q^", "i<"], "正方向画错：%r" % (rows[0],)
    assert cut(rows[1]) == ["P>", "Q^", "I<"], "翻转位丢了：%r" % (rows[1],)
    # 大写只用于 8 向元件的翻转；4 向元件 facing 恒 < 4，不会被误伤
    for t in "cbrgypq":
        for f in range(8):
            ch = sandbox.render_ascii({(0, 0): (t, f)}, 0, 0, 0, 0)[0]
            assert (ch.isupper() == (f >= 4)), "大小写映射错：%r f=%d -> %r" % (t, f, ch)


@case
def opt_24_topology_ports_match_engine():
    """OPT-24 机制指纹取端口时，色口映射必须和引擎一致（p/q × 8 朝向）。

    踩过的坑：按「BLUE=0,RED=1」拍脑袋写成 b→左转，实际常量是 BLUE=1/RED=2、
    引擎算式 `got*2-1+facing`，结果是 r→facing-1、b→facing+1。写反了会让
    「蓝红两个口各接哪边」整个反过来，两台行为完全不同的机器被判成同一机制。
    `motif.puller_routes` 是对过引擎的表，这里直接拿它对拍。
    """
    from . import motif, topology
    for ident in ("p", "q"):
        for facing in range(8):
            want = motif.puller_routes(ident, facing)
            f = facing % 4 + (2 if facing >= 4 else 0)
            got = topology._ports({(12, 5): _fake_tile(ident, facing)}, (12, 5))
            assert got[topology.FALL] == want["grey"], \
                "%s facing=%d 灰口：%r != %r" % (ident, facing, got[topology.FALL], want["grey"])
            for sym, d in want.items():
                if sym == "grey":
                    continue
                assert got[sym] == d, "%s facing=%d %s 口：%r != %r" % (ident, facing, sym, got[sym], d)


class _fake_tile(object):
    """只为 `topology._ports` 造一个最小瓦片（ident/facing/flip 三件套）。"""

    def __init__(self, ident, facing):
        self.ident = ident
        self.facing = facing % 4
        self.flip = facing >= 4


@case
def opt_25_topology_ignores_geometry_but_keeps_ports():
    """OPT-25 「机制相同」= 拓扑同构：线长/走法随意，端口语义不能换。

    四台机器（同一关 5×5 空盘，源在上中、出口在下中）：
      A: 源 → 一路直下 → 出口
      B: 源 → 绕两圈再下去 → 出口        （和 A 同机制：只是线长）
      C: 源 → 分支器 → 出口              （比 A 多一个分支节点：不同机制）
      M: C 的镜像（蓝红两个色口对调）    （默认同机制，mirror=False 时不同）
    """
    from . import topology
    index = 0                                   # Robotoast!：5×5，源(12,5) 出口(12,9)
    a = {(12, 6): ("c", 3), (12, 7): ("c", 3), (12, 8): ("c", 3)}
    b = {(12, 6): ("c", 0), (11, 6): ("c", 3), (11, 7): ("c", 3),
         (11, 8): ("c", 2), (12, 8): ("c", 3)}
    c = {(12, 6): ("p", 3), (13, 6): ("c", 3), (13, 7): ("c", 3),
         (13, 8): ("c", 0), (12, 8): ("c", 3)}   # r 口通向出口，b 口通往放弃
    m = {(12, 6): ("p", 7), (13, 6): ("c", 3), (13, 7): ("c", 3),
         (13, 8): ("c", 0), (12, 8): ("c", 3)}   # 翻转位 = 两个色口对调（b 通出口）
    ca, cb = core.dump_code(a), core.dump_code(b)
    cc, cm = core.dump_code(c), core.dump_code(m)
    assert topology.same_mechanism(index, ca, cb), "线长不同但机制一样的两台被判成不同机制"
    assert not topology.same_mechanism(index, ca, cc), "多了分支节点却判成同一机制"
    assert topology.signature(index, ca) != topology.signature(index, cc), \
        "指纹没区分出「有没有分支器」"
    assert topology.same_mechanism(index, cc, cm), "镜像机应算同一机制（默认 mirror=True）"
    assert not topology.same_mechanism(index, cc, cm, mirror=False), \
        "mirror=False 时镜像机应当不同（说明这个开关是有效的）"


@case
def opt_26_topology_writer_in_ports_are_equivalent():
    """OPT-26 打点器的三条入边必须等价：从哪边进来不影响机制。

    引擎里 Pusher.direct 只设 facing 再写点，跟来向无关；所以同一台机器把
    「进入打点器的那条线」换成从另一侧进入，仍是同一机制。
    """
    from . import topology
    index = 0
    # 源 → 蓝写器（写点后朝下）→ 出口；两台只差「进写器前那条线从左边还是右边来」
    left = {(12, 6): ("c", 0), (11, 6): ("c", 3), (11, 7): ("c", 2),
            (12, 7): ("b", 3), (12, 8): ("c", 3)}
    right = {(12, 6): ("c", 2), (13, 6): ("c", 3), (13, 7): ("c", 0),
             (12, 7): ("b", 3), (12, 8): ("c", 3)}
    assert topology.same_mechanism(index, core.dump_code(left), core.dump_code(right)), \
        "打点器换个入边就被判成不同机制（三条入边应当等价）"


@case
def opt_27_topology_seeds_skip_same_mechanism():
    """OPT-27 机制库 -> 搜索种子：同机制的代表不给种子，异机制的按元件少优先。"""
    import os
    import tempfile
    from . import topology
    index = 0
    a = {(12, 6): ("c", 3), (12, 7): ("c", 3), (12, 8): ("c", 3)}
    b = {(12, 6): ("c", 0), (11, 6): ("c", 3), (11, 7): ("c", 3),
         (11, 8): ("c", 2), (12, 8): ("c", 3)}       # 和 a 同机制（只是绕远）
    c = {(12, 6): ("p", 3), (13, 6): ("c", 3), (13, 7): ("c", 3),
         (13, 8): ("c", 0), (12, 8): ("c", 3)}
    ca, cb, cc = core.dump_code(a), core.dump_code(b), core.dump_code(c)
    orig = topology.MECH_JSON
    topology.MECH_JSON = os.path.join(tempfile.mkdtemp(prefix="mech_"), "mechanisms.json")
    try:
        doc = topology.load()
        r1 = topology.register(doc, index, cc, parts=9, time_units=99)
        r2 = topology.register(doc, index, ca, parts=3, time_units=50)
        r3 = topology.register(doc, index, cb, parts=4, time_units=60)   # 同机制不入库
        assert r1["novel"] and r1["count"] == 1, r1
        assert r2["novel"] and r2["count"] == 2, r2
        assert not r3["novel"] and r3["count"] == 2, r3
        topology.save(doc)
        assert topology.seeds(index) == [ca, cc], "种子没按元件少优先，或同机制没剔除"
        assert topology.seeds(index, limit=1) == [ca]
        assert topology.seeds(index, exclude=[ca]) == [cc], "排除现纪录机制后应只剩异机制那台"
        assert topology.seeds(index, prefer_worst=True) == [cc, ca]
    finally:
        topology.MECH_JSON = orig


@case
def opt_28_lessons_gate_priority_budget():
    """OPT-28 教训 -> 预算分诊：判成「算法级」的关权重打折、只留评估预算，有回信则恢复全预算。

    这条钉住的是「别再拿预算硬磨希望渺茫的关」：lessons.mode_of 只看该关**最新**一条经验，
    后来的经验要能把它翻回 local；priority 要把省下的评估转给还有抓手的关。
    """
    import tempfile
    from . import lessons, priority

    orig = lessons.LESSONS
    lessons.LESSONS = os.path.join(tempfile.mkdtemp(prefix="les_"), "lessons.jsonl")
    try:
        assert lessons.mode_of(5) == ("local", ""), "没有经验时默认走正常搜索"

        lessons.add(5, "Foo", "fail", cause="斜率 30 tick/符号，整串反复重扫",
                    tip="只有换算法", fail_kind="algo_rewrite_needed")
        mode, note = lessons.mode_of(5)
        assert mode == "ai_only" and "换算法" in note, (mode, note)

        # 后来的经验覆盖前面：局部又有抓手了，就该回 local
        lessons.add(5, "Foo", "fail", cause="角上还有一个空位可以省一格",
                    tip="先做局部 trim", fail_kind="over")
        assert lessons.mode_of(5)[0] == "local", "旧结论没被新经验覆盖"

        # 全局通则不参与单关判决
        lessons.add(-1, "*全程", "fail", cause="全局通则", tip="通则",
                    scope="global", fail_kind="algo_rewrite_needed")
        assert lessons.mode_of(5)[0] == "local", "全局经验不该决定单关走哪条路"

        picked = [{"index": 1, "name": "A", "mode": "ai_only", "weight": 9.0, "budget": 300},
                  {"index": 2, "name": "B", "mode": "local", "weight": 3.0, "budget": 120},
                  {"index": 3, "name": "C", "mode": "local", "weight": 2.0, "budget": 80}]
        priority._clamp_ai_only(picked)
        assert picked[0]["budget"] == priority.AI_BUDGET, picked[0]
        assert sum(p["budget"] for p in picked) == 500, "总预算不该在分诊时丢掉"

        rows = [{"index": 1, "name": "A", "mode": "ai_only", "skip": "", "budget": 40}]
        picked2 = [{"index": 1, "name": "A", "mode": "ai_only", "skip": "", "budget": 40},
                   {"index": 2, "name": "B", "mode": "local", "skip": "", "budget": 100}]
        front = priority._force_front(picked2, rows + [{"index": 2, "name": "B", "mode": "local",
                                                        "skip": "", "budget": 100}], [1], 250)
        forced = [r for r in front if r.get("forced")][0]
        assert forced["mode"] == "local" and forced["budget"] >= 250, \
            "有回信的关应该恢复成全预算并重新跑局部打磨"
    finally:
        lessons.LESSONS = orig


@case
def opt_29_op_caps_cold_deep():
    """OPT-29 策略 A/B/C：算子额度按命中率、冷宫关停、每轮只深挖一关。

    钉住三件事：
    A. `op_caps` 从 rounds.jsonl 读历史 —— 结构级在本项目历史几乎 0 命中，该被砍成 0，
       而随机变异有命中就该保住额度；试得少的算子不许因为一两轮就判死（靠全局先验兜）。
    B. 连续多轮零产出且斜率贴地板 → 判冷宫跳过；有回信（forced）时冷宫必须被叫醒。
    C. `_deep_target` 只标一关，且优先标「算法级」那关。
    """
    import json
    import tempfile
    from . import priority, search

    tmp = tempfile.mkdtemp(prefix="caps_")
    rounds = os.path.join(tmp, "rounds.jsonl")
    rows = []
    for i in range(20):                              # 变异有 4 次命中，结构级 0 次
        rows.append({"level_name": "Foo", "stages": {
            "rounds": 1, "trim": [1, 1], "polish": [1, 1],
            "mutate": [1, 1 if i % 5 == 0 else 0], "structure": [1, 0]}})
    with open(rounds, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(r) for r in rows) + "\n")
    hist = search.history_yield(rounds)
    assert hist["Foo"]["mutate"] == (20, 4), hist
    caps = search.op_caps("Foo", rounds_path=rounds)
    assert caps["structure"] == 0, "结构级历史 0 命中就该停掉额度：%s" % caps
    assert caps["mutate"] > 0 and caps["trim"] == 1, caps
    assert search.op_caps("没人搜过的关", rounds_path=rounds), "冷启动要能跑"

    # B：冷宫判定（把斜率算成 4.0，模拟已贴地板）
    orig_slope, orig_wake = priority._slope, priority._wake_list
    priority._slope = lambda index, lv_doc: 4.0
    priority._wake_list = lambda: set()
    try:
        row = {"index": 3, "name": "Bar", "score": 5.0, "skip": "", "mode": "local"}
        st = {"levels": {"3": {"streak": priority.COLD_ROUNDS, "last_hit": "2026-12-01"}}}
        doc = {"levels": {"Bar": {"level_index": 3,
                                  "records": [{"parts": 20, "time": 1000, "code": "x",
                                               "is_proven_optimal": False}]}},
               "meta": {}}
        # rank 需要真实关卡对象，这里只测冷宫判定的那段逻辑：直接调 _slope 分支写法
        cold = (not row["skip"] and st["levels"]["3"]["streak"] >= priority.COLD_ROUNDS
                and priority._slope(3, doc["levels"]["Bar"]) <= priority.COLD_SLOPE)
        assert cold, "连续 10 轮零产出 + 斜率贴地板应该判冷宫"

        # 冷宫关有回信时要被叫醒并恢复全预算
        rows_all = [{"index": 3, "name": "Bar", "mode": "local",
                     "skip": "冷宫：连续 12 轮零产出，斜率 4.0 tick/符号已贴地板", "budget": 0}]
        picked = [{"index": 3, "name": "Bar", "mode": "local", "skip": rows_all[0]["skip"]}]
        front = priority._force_front(picked, rows_all, [3], 250)
        assert front and front[0]["forced"] and front[0]["budget"] >= 250, front
    finally:
        priority._slope, priority._wake_list = orig_slope, orig_wake

    # C：只标一关，优先算法级
    picked = [{"index": 0, "name": "A", "score": 9.0, "mode": "local"},
              {"index": 1, "name": "B", "score": 3.0, "mode": "ai_only"},
              {"index": 2, "name": "C", "score": 7.0, "mode": "local"}]
    deep = priority._deep_target(picked)
    assert deep["index"] == 1, "算法级那关才是只有换算法才有救的，该优先深挖：%s" % deep
    assert sum(1 for p in picked if p.get("deep")) == 1, "一轮只能深挖一关"


def main(argv=None):
    bad = 0
    for fn in CASES:
        name = fn.__name__
        try:
            fn()
        except Exception as exc:                     # noqa: BLE001  一条红了继续跑后面的
            bad += 1
            print("[FAIL] %s: %s" % (name, exc))
            traceback.print_exc(limit=3)
        else:
            print("[ OK ] %s" % name)
    print("\nopt 用例 %d 条，红了 %d 条。" % (len(CASES), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
