"""把解法切成「按功能分类的子结构」，并标注那些**有用的空格（放弃点）**。

三个概念
--------
段（seg）    从「源」或某个决策分支出发，沿唯一后继一直走到下一个决策点 / 出口 / 放弃点
             的一段元件链。段里只有传送带、桥、打点器：对纸带只写不读，也不分支。
决策点（br） 分支器（`p`/`q`）：读纸带头部，三个出口（灰 + 两色各一条）。
放弃点（dump）机器人被送进一个空格（或直接出界）而判错的那一格。**空格不等于空位**：
             dump 的目标格是这条支路的终端，改动布局时不能往上面摆元件（除非这条支路本就
             要拆掉）。同一格可以被多条支路共用，共用只影响「拆一处会同时毁几条」。

为什么按这个粒度切
------------------
单格算子（trim/polish/mutate）一次只动一格，段级的绕路和整条冗余支路它看不见：
删一段中间的一格就把路径弄断了，所以必须整段删/整段换。「功能相同」在段的粒度上也
正好可判：写了哪些符号 + 终点属于哪一类。于是「同一功能有哪些变体」= 同一个
function_key 下、几何不同的那些规范形（旋转/反射算同一个）。

用法
----
    python -m opt.motif --level 31              # 打印这一关最优解的分段图
    python -m opt.motif --catalog               # 汇总成 opt/motifs.json + opt/motifs.md
    python -m opt.motif --selftest              # 本模块自检（等价于 opt/tests.py 的一部分）
"""

import argparse
import json
import os
import time

from . import core                                     # 先把 impl/python 挂进 sys.path

from manufactoria.tiles import DELTA, DOWN             # noqa: E402

OPT_DIR = core.OPT_DIR
MOTIF_JSON = os.path.join(OPT_DIR, "motifs.json")
MOTIF_MD = os.path.join(OPT_DIR, "motifs.md")

# 段里允许出现的元件（只写不读、不分叉）
WIRE_IDENTS = ("c", "i", "b", "r", "g", "y")
BRANCH_IDENTS = ("p", "q")
WRITER_OF = {"b": "b", "r": "r", "g": "g", "y": "y"}
IDENT_NAME = {"c": "传送带", "i": "桥", "b": "蓝写", "r": "红写", "g": "绿写",
              "y": "黄写", "p": "B/R 分支", "q": "G/Y 分支"}
END_NAME = {"dest": "出口", "dump": "放弃点", "edge": "出界", "branch": "决策点",
            "loop": "回环", "source": "源"}
DIR_NAME = {0: "西", 1: "北", 2: "东", 3: "南"}


# ---------------------------------------------------------------- 单格语义

def is_branch(ident):
    return ident in BRANCH_IDENTS


def puller_routes(ident, facing):
    """分支器：符号 → 走哪个方向。`grey` = 纸带空/颜色不对时走的那个口（不消耗）。

    引擎里 (`Puller.direct`)：命中 → `got*2-1+facing`（`gy` 先减 2），`flip` 时再加 2。
    `rb` 对：RED→facing-1、BLUE→facing+1；`gy` 对：GREEN→facing-1、YELLOW→facing+1；
    `flip` 把这两条对调。翻转只对调「两个色口」，灰口不动。
    """
    f = facing % 4
    flip = facing >= 4
    low_sym, high_sym = ("r", "b") if ident == "p" else ("g", "y")
    if flip:
        low_dir, high_dir = (f + 1) % 4, (f - 1) % 4
    else:
        low_dir, high_dir = (f - 1) % 4, (f + 1) % 4
    return {low_sym: low_dir, high_sym: high_dir, "grey": f}


def bridge_axes(facing):
    """桥的两条轴（over, under），编码同 `Bridge.facing`。"""
    over = facing >> 1
    under = (1 - over % 2) + ((facing % 2) << 1)
    return over, under


def exits(ident, facing):
    """这一格可能把机器人推到哪些方向（物理出口，去重后保持稳定顺序）。"""
    if ident == "i":
        return bridge_axes(facing)
    if is_branch(ident):
        out = []
        for d in puller_routes(ident, facing).values():
            if d not in out:
                out.append(d)
        return tuple(out)
    return (facing % 4,)


def step_exit(ident, facing, dir_in):
    """带着 `dir_in` 走进这一格，唯一的下一个方向（分支器不在此列，它要读纸带）。"""
    if ident == "i":
        over, under = bridge_axes(facing)
        return under if dir_in % 2 == under % 2 else over
    return facing % 4


# ---------------------------------------------------------------- 放弃点

def dump_targets(cells, bounds, source=None, dest=None):
    """所有「把机器人送进空格/送出界」的出口。

    返回 [{from, dir, to, kind}]，`kind` 是 `hole`（进空格）或 `edge`（出界）。
    `to` 是绝对格坐标（出界时为 None）。同一个格子可能被多个 from 指着，可以共用。
    """
    x0, y0, x1, y1 = bounds
    source = (12, y0) if source is None else source
    dest = (12, y1) if dest is None else dest
    out = []
    for pos in sorted(cells, key=lambda p: (p[1], p[0])):
        ident, facing = cells[pos]
        if is_branch(ident):
            # 分支器三个口都要算：哪个口用不用取决于纸带，但「指着一格空」是事实
            dirs = [(sym, d) for sym, d in puller_routes(ident, facing).items()]
        else:
            dirs = [(None, d) for d in exits(ident, facing)]
        for sym, d in dirs:
            nx, ny = pos[0] + DELTA[d][0], pos[1] + DELTA[d][1]
            if (nx, ny) == dest or (nx, ny) == source:
                continue
            if (nx, ny) in cells:
                continue
            inb = x0 <= nx <= x1 and y0 <= ny <= y1
            out.append({"from": [pos[0], pos[1]], "dir": d, "sym": sym,
                        "to": [nx, ny] if inb else None,
                        "kind": "hole" if inb else "edge"})
    return out


def reserved(cells, bounds, source=None, dest=None):
    """不能当普通空格用的格子：放弃点的目标格。"""
    return {tuple(t["to"]) for t in dump_targets(cells, bounds, source, dest)
            if t["kind"] == "hole"}


def free_cells(cells, bounds, source=None, dest=None):
    """真正可以摆新元件的空格：在盘内、没元件、不是放弃点。"""
    x0, y0, x1, y1 = bounds
    source = (12, y0) if source is None else source
    dest = (12, y1) if dest is None else dest
    hold = reserved(cells, bounds, source, dest)
    out = set()
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            p = (x, y)
            if p in cells or p in hold or p == source or p == dest:
                continue
            out.add(p)
    return out


# ---------------------------------------------------------------- 段切分

def _walk(cells, bounds, head_pos, head_dir, head_kind, source, dest):
    """从 head 沿唯一后继走一段，返回段字典。"""
    x0, y0, x1, y1 = bounds
    path = []
    seen = set()
    x, y = head_pos[0] + DELTA[head_dir][0], head_pos[1] + DELTA[head_dir][1]
    dir_in = head_dir
    end = None
    while True:
        pos = (x, y)
        if pos == dest:
            end = {"kind": "dest", "pos": [x, y], "dir": dir_in}
            break
        if pos == source:
            end = {"kind": "source", "pos": [x, y], "dir": dir_in}
            break
        tile = cells.get(pos)
        if tile is None:
            if x0 <= x <= x1 and y0 <= y <= y1:
                end = {"kind": "dump", "pos": [x, y], "dir": dir_in}
            else:
                end = {"kind": "edge", "pos": [x, y], "dir": dir_in}
            break
        ident, facing = tile
        if is_branch(ident):
            end = {"kind": "branch", "pos": [x, y], "dir": dir_in}
            break
        if ident not in WIRE_IDENTS:
            end = {"kind": "odd", "pos": [x, y], "dir": dir_in}
            break
        if pos in seen:
            end = {"kind": "loop", "pos": [x, y], "dir": dir_in}
            break
        seen.add(pos)
        path.append([x, y, ident, facing])
        d = step_exit(ident, facing, dir_in)
        x, y = x + DELTA[d][0], y + DELTA[d][1]
        dir_in = d

    writes = "".join(WRITER_OF[c[2]] for c in path if c[2] in WRITER_OF)
    turns = []
    if path:
        prev = head_dir
        for cell in path:
            d = step_exit(cell[2], cell[3], prev)
            if d != prev:
                turns.append((d - prev) % 4)
            prev = d
        turns.append((end["dir"] - prev) % 4)
    clean = [t for t in turns if t]
    return {"head": [head_pos[0], head_pos[1]], "head_dir": head_dir,
            "head_kind": head_kind,
            "cells": path, "writes": writes,
            "start": [path[0][0], path[0][1]] if path else None,
            "end": end, "turns": clean, "len": len(path)}


def segments(cells, bounds, source=None, dest=None):
    """所有段：从源出发的一条 + 每个决策点每个出口各一条。"""
    x0, y0, x1, y1 = bounds
    source = (12, y0) if source is None else source
    dest = (12, y1) if dest is None else dest
    heads = [(source, DOWN, "source")]
    for pos in sorted(cells, key=lambda p: (p[1], p[0])):
        ident, facing = cells[pos]
        if not is_branch(ident):
            continue
        for sym, d in sorted(puller_routes(ident, facing).items()):
            heads.append((pos, d, "branch:" + sym))
    out = []
    for pos, d, kind in heads:
        seg = _walk(cells, bounds, pos, d, kind, source, dest)
        seg["entry"] = {"pos": [pos[0], pos[1]], "dir": d}
        out.append(seg)
    for i, seg in enumerate(out):
        seg["index"] = i
    return out


def covered_cells(segs):
    s = set()
    for seg in segs:
        for c in seg["cells"]:
            s.add((c[0], c[1]))
    return s


def orphans(cells, segs):
    """没被任何段走到的元件格（要么是死代码，要么在环里）——都是可以问一句「留着干嘛」的。"""
    used = covered_cells(segs)
    return sorted((p for p in cells if p not in used), key=lambda p: (p[1], p[0]))


def reachable(cells, bounds, source=None, dest=None):
    """从源出发、按物理出口能走到的格子集合（分支器三个口都算，故意取大）。

    取大是为了安全：这里算出来「走不到」的格子，真跑也一定走不到，删掉不会改变任何
    一条串的结果（`trim` 一格一格删，同样的事要花几十次评估）。
    """
    x0, y0, x1, y1 = bounds
    source = (12, y0) if source is None else source
    dest = (12, y1) if dest is None else dest
    seen = set()
    stack = [source]
    while stack:
        pos = stack.pop()
        ident_facing = cells.get(pos)
        if pos == source:
            dirs = (DOWN,)
        elif ident_facing is None:
            continue
        else:
            ident, facing = ident_facing
            dirs = exits(ident, facing)
            if pos not in seen:
                seen.add(pos)
        for d in dirs:
            nx, ny = pos[0] + DELTA[d][0], pos[1] + DELTA[d][1]
            if not (x0 <= nx <= x1 and y0 <= ny <= y1):
                continue
            nxt = (nx, ny)
            if nxt == dest:
                continue
            if nxt in cells and nxt not in seen:
                stack.append(nxt)
    return seen


# ---------------------------------------------------------------- 归一化 / 变体

def _td(d, mirrored, k):
    if mirrored:
        d = (2 - d) % 4
    return (d + k) % 4


def _tp(x, y, mirrored, k):
    if mirrored:
        x = -x
    for _ in range(k % 4):
        x, y = -y, x
    return x, y


def transform_part(ident, facing, mirrored, k):
    """旋转 k×90°（顺时针）再反射（先反射后旋转，见 `_tp`）之后的朝向编码。"""
    if ident == "i":
        over, under = bridge_axes(facing)
        o2, u2 = _td(over, mirrored, k), _td(under, mirrored, k)
        return (o2 << 1) + (u2 >> 1)
    if is_branch(ident):
        f, flip = facing % 4, facing >= 4
        f2 = _td(f, mirrored, k)
        flip2 = bool(flip) ^ bool(mirrored)
        return f2 + (4 if flip2 else 0)
    return _td(facing % 4, mirrored, k)


def transform_cells(cells, mirrored, k):
    out = {}
    for (x, y), (ident, facing) in cells.items():
        nx, ny = _tp(x, y, mirrored, k)
        out[(nx, ny)] = (ident, transform_part(ident, facing, mirrored, k))
    return out


def _canon_key(cells, entry, end, writes, mirrored, k):
    """一个变换下的规范形：本体、入口、出口、终点类别、写出的符号。

    坐标原点取「本体 ∪ 入口 ∪ 出口」的最小角。入口/出口必须进键，否则「0 格、
    出来就踩空」的空段会因为本体为空而在 8 个朝向上被当成同一个变体（它们装起来
    方向完全不同）。全体的变换是同一套，所以「旋转/反射算同一个」仍然成立。
    """
    tc = transform_cells(cells, mirrored, k)
    pts = list(tc)
    e0 = end["pos"]
    ent = entry["pos"]
    if ent:
        pts.append(tuple(_tp(ent[0], ent[1], mirrored, k)))
    if e0:
        pts.append(tuple(_tp(e0[0], e0[1], mirrored, k)))
    if pts:
        ux = min(p[0] for p in pts)
        uy = min(p[1] for p in pts)
    else:
        ux = uy = 0
    body = tuple(sorted(((x - ux, y - uy, ident, facing)
                         for (x, y), (ident, facing) in tc.items())))
    entry_t = ()
    if ent:
        nx, ny = _tp(ent[0], ent[1], mirrored, k)
        entry_t = (nx - ux, ny - uy, _td(entry["dir"], mirrored, k))
    exit_t = ()
    if e0:
        nx, ny = _tp(e0[0], e0[1], mirrored, k)
        exit_t = (nx - ux, ny - uy, _td(end["dir"], mirrored, k))
    return (body, entry_t, exit_t, end["kind"], writes)


def canonical_with_frame(seg):
    """同 `canonical()`，另外把「取到最小值的那个变换」一起交回来。"""
    cells = {(c[0], c[1]): (c[2], c[3]) for c in seg["cells"]}
    best = None
    bframe = None
    for mirrored in (False, True):
        for k in range(4):
            key = _canon_key(cells, seg["entry"], seg["end"], seg["writes"], mirrored, k)
            if best is None or key < best:
                best = key
                bframe = {"mirrored": mirrored, "k": k}
    return best, bframe


def canonical(seg):
    """段在「旋转 + 反射」下的规范形：8 个变换里取最小的那个。

    规范形包含段自身的格子、入口、出口和放弃点（都是相对坐标），因为「从哪进、从
    哪出、旁边那格是不是坑」都是这个结构功能的一部分——画法一样、坑位或口位不同
    的段不是同一个变体。
    """
    return canonical_with_frame(seg)[0]


def function_key(seg):
    """「功能」是什么：写出的符号序列 + 终点类别。几何不进这个键（那是变体的事）。"""
    return (seg["writes"], seg["end"]["kind"])


def ports(seg):
    """安装用的口：入口（从哪格、朝哪走）与出口（走哪格、往哪去）。绝对坐标版。"""
    return {"entry": seg["entry"], "exit": {"kind": seg["end"]["kind"],
                                            "pos": seg["end"]["pos"],
                                            "dir": seg["end"]["dir"]},
            "start": seg["start"]}


def canon_ports(key):
    """规范形里的口位（照着 `art()` 那张图数格子就能对上）。"""
    body, entry_t, exit_t, end_kind, _writes = key
    out = {"entry": {"pos": list(entry_t[:2]) or None, "dir": entry_t[2] if entry_t else None},
           "exit": {"kind": end_kind, "pos": list(exit_t[:2]) or None,
                    "dir": exit_t[2] if exit_t else None},
           "dumps": []}
    if end_kind in ("dump", "edge") and exit_t:
        out["dumps"] = [list(exit_t[:2])]
    return out


def bbox(seg):
    if not seg["cells"]:
        return [0, 0, 0, 0]
    xs = [c[0] for c in seg["cells"]]
    ys = [c[1] for c in seg["cells"]]
    return [min(xs), min(ys), max(xs), max(ys)]


def art(key):
    """变体的装配图：`#`传送带 `i`桥 `B/R/G/Y` 打点器 `P/Q` 分支器
    `A`机器人从这格进来（入口）`x`放弃点 `E`出口 `S`回到源 `o`出界。

    坐标就是规范形坐标（键里已经归一过），行按 y 增大（往下）打印，所以看着就是能在
    画布上照着摆的形状。
    """
    body, entry_t, exit_t, end_kind, _writes = key
    cells = {(x, y): ident for x, y, ident, _f in body}
    pts = set(cells)
    if entry_t:
        pts.add((entry_t[0], entry_t[1]))
    if exit_t:
        pts.add((exit_t[0], exit_t[1]))
    if not pts:
        return []
    x0 = min(p[0] for p in pts)
    x1 = max(p[0] for p in pts)
    y0 = min(p[1] for p in pts)
    y1 = max(p[1] for p in pts)
    grid = {(x, y): "." for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}
    for (x, y), ident in cells.items():
        grid[(x, y)] = CH_OF.get(ident, ident)
    if exit_t:
        mark = {"dest": "E", "source": "S", "edge": "o", "branch": "B",
                "dump": "x"}.get(end_kind, "x")
        grid[(exit_t[0], exit_t[1])] = mark
    if entry_t and grid.get((entry_t[0], entry_t[1])) in (".", None):
        grid[(entry_t[0], entry_t[1])] = "A"
    return ["".join(grid[(x, y)] for x in range(x0, x1 + 1))
            for y in range(y0, y1 + 1)]


def variant_of(seg, level_index=None, record_id=""):
    key = canonical(seg)
    body, _entry_t, _exit_t, end_kind, writes = key
    x0, y0, x1, y1 = bbox(seg)
    cp = canon_ports(key)
    return {"key": repr(key), "cells": len(seg["cells"]), "writes": writes,
            "end": end_kind, "turns": seg["turns"],
            "bbox": [x1 - x0 + 1, y1 - y0 + 1],
            "canon": {"body": body},
            "ports": ports(seg),
            "canon_ports": cp,
            "art": art(key),
            "dumps": cp["dumps"],
            "example": {"level_index": level_index, "record_id": record_id,
                        "start": seg["start"], "end": seg["end"]}}


# ---------------------------------------------------------------- 变体库

def catalog(doc=None, limit_levels=None):
    """扫记录库，把所有关卡的段归成「功能类 → 变体」。"""
    doc = doc if doc is not None else core_records_doc()
    funcs = {}
    n_seg = 0
    n_rec = 0
    levels = 0
    seen_codes = set()
    for name, lv_doc in doc["levels"].items():
        index = lv_doc["level_index"]
        if limit_levels is not None and index not in limit_levels:
            continue
        levels += 1
        bounds = core.bom(index)
        for rec in lv_doc["records"]:
            code = rec.get("code")
            if not code or not rec.get("ok"):
                continue
            sig = (index, code)
            if sig in seen_codes:
                continue
            seen_codes.add(sig)
            n_rec += 1
            cells = core.decode_code(code)
            segs = segments(cells, bounds)
            for seg in segs:
                if not seg["cells"] and seg["end"]["kind"] not in ("dump", "edge"):
                    continue                      # 空段又没指到坑：没信息
                n_seg += 1
                fk = function_key(seg)
                var = variant_of(seg, index, rec.get("record_id", ""))
                slot = funcs.setdefault(fk, {"function": fk, "count": 0, "variants": {}})
                slot["count"] += 1
                v = slot["variants"].get(var["key"])
                if v is None:
                    slot["variants"][var["key"]] = dict(var, seen=1)
                else:
                    v["seen"] += 1
                    if len(seg["cells"]) < v["cells"]:
                        v.update({k: var[k] for k in ("cells", "bbox", "ports", "example")})
    out = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "levels": levels, "records": n_rec, "segments": n_seg,
           "functions": []}
    for fk, slot in sorted(funcs.items(), key=lambda kv: (-kv[1]["count"], kv[0])):
        vs = sorted(slot["variants"].values(), key=lambda v: (v["cells"], v["bbox"]))
        out["functions"].append({"writes": fk[0], "end": fk[1],
                                 "count": slot["count"], "variants": vs})
    return out


def core_records_doc():
    from . import records
    return records.load()


# ---------------------------------------------------------------- 打印

CH_OF = {"c": "#", "i": "+", "b": "B", "r": "R", "g": "G", "y": "Y", "p": "P", "q": "Q"}


def ascii_map(cells, bounds, dumps=None, mark=None):
    """盘面字符图：元件用字母（`#` 传送带 / `+` 桥 / `P` `Q` 分支器），
    放弃点画成 `x`（这就是「不能当普通空格」的那批格子），普通空格是 `.`。"""
    x0, y0, x1, y1 = bounds
    hold = set()
    for t in (dumps or []):
        if isinstance(t, dict):
            if t.get("kind") == "hole" and t.get("to"):
                hold.add(tuple(t["to"]))
        elif t[2] == "hole":
            hold.add((t[0], t[1]))
    mark = mark or {}
    lines = []
    for y in range(y0, y1 + 1):
        row = []
        for x in range(x0, x1 + 1):
            if (x, y) in cells:
                ch = CH_OF.get(cells[(x, y)][0], "?")
                ch = mark.get((x, y), ch)
            elif (x, y) in hold:
                ch = "x"
            elif (x, y) == (12, y0):
                ch = "S"
            elif (x, y) == (12, y1):
                ch = "D"
            else:
                ch = "."
            row.append(ch)
        lines.append("".join(row))
    return "\n".join(lines)


def describe_level(index, code=None, top=12):
    """一关的分段摘要（给 CLI / 播报用）。"""
    lv = core.level_of(index)
    bounds = core.bom(index)
    if code is None:
        doc = core_records_doc()
        lv_doc = doc["levels"].get(lv.name) or {}
        best = None
        for rec in lv_doc.get("records", []):
            if rec.get("ok") and rec.get("code"):
                if best is None or (rec.get("parts") or 0) < (best.get("parts") or 0):
                    best = rec
        code = (best or {}).get("code")
    if not code:
        return "lvl %d %s：记录库里没有可用机器码" % (index + 1, lv.name)
    cells = core.decode_code(code)
    segs = segments(cells, bounds)
    dumps = dump_targets(cells, bounds)
    bits = ["lvl %d %s：%d 元件，切成 %d 段，放弃点 %d 个（空格 %d / 出界 %d）"
            % (index + 1, lv.name, len(cells), len(segs), len(dumps),
               sum(1 for d in dumps if d["kind"] == "hole"),
               sum(1 for d in dumps if d["kind"] == "edge"))]
    big = sorted(segs, key=lambda s: -s["len"])[:top]
    for seg in big:
        end = seg["end"]
        bits.append("  段 %-2d %2d 格  %-6s 写[%s] 终点 %s 口 (%s→%s)"
                    % (seg["index"], seg["len"], seg["head_kind"], seg["writes"] or "-",
                       END_NAME.get(end["kind"], end["kind"]),
                       "%s,%s" % tuple(seg["entry"]["pos"]),
                       "%s,%s" % tuple(end["pos"] or (0, 0))))
    orp = orphans(cells, segs)
    if orp:
        bits.append("  没被任何段走到、需要问一句的元件：%s"
                    % "、".join("%s@%d,%d" % (cells[p][0], p[0], p[1]) for p in orp))
    bits.append(ascii_map(cells, bounds, dumps))
    return "\n".join(bits)


def _pos_txt(pos):
    return "-" if not pos else "%d,%d" % (pos[0], pos[1])


def _exit_txt(cp):
    """出口那句话——不同终点类别说法不一样，别糊成同一串坐标。"""
    end = (cp.get("exit") or {})
    kind = end.get("kind")
    pos = _pos_txt(end.get("pos"))
    d = DIR_NAME.get(end.get("dir"), "?")
    if kind == "dest":
        return "出口 E(%s) 朝%s" % (pos, d)
    if kind == "branch":
        return "接到决策点 B(%s)，从这格往%s出去" % (pos, d)
    if kind == "dump":
        return "出口直接掉进放弃点 x(%s)——这格必须空着，不许摆元件" % pos
    if kind == "edge":
        return "出口走出界 o(%s)——这一侧边界不能围" % pos
    if kind == "source":
        return "出口绕回源 S(%s)" % pos
    return "出口 %s(%s) 朝%s" % (kind, pos, d)


def fmt_function(f, limit_variants=8):
    """一个功能类 -> 人话（md 里一行一块）。坐标全是规范形相对坐标，可直接照图装配。"""
    head = ("**%s** 终点 %s —— 出现 %d 次，%d 种变体"
            % ("写[" + f["writes"] + "]" if f["writes"] else "纯走线",
               END_NAME.get(f["end"], f["end"]), f["count"], len(f["variants"])))
    rows = ["- %s" % head]
    for i, v in enumerate(f["variants"][:limit_variants], 1):
        cp = v.get("canon_ports") or {}
        entry = cp.get("entry") or {}
        art_rows = v.get("art") or []
        rows.append("  - v%d：%d 格 %d×%d｜入口 A(%s) 朝%s｜%s｜见过 %d 次（如 lvl %d）"
                    % (i, v["cells"], v["bbox"][0], v["bbox"][1],
                       _pos_txt(entry.get("pos")), DIR_NAME.get(entry.get("dir"), "?"),
                       _exit_txt(cp), v["seen"],
                       (v["example"]["level_index"] or 0) + 1))
        if art_rows:
            rows.append("    `" + "` / `".join(art_rows) + "`")
    if len(f["variants"]) > limit_variants:
        rows.append("  - …另有 %d 种变体（见 opt/motifs.json）"
                    % (len(f["variants"]) - limit_variants))
    return "\n".join(rows)

def write_catalog(cat=None, path_md=MOTIF_MD, path_json=MOTIF_JSON):
    cat = cat if cat is not None else catalog()
    os.makedirs(os.path.dirname(path_md), exist_ok=True)
    slim = dict(cat)
    keep = ("key", "cells", "writes", "end", "turns", "bbox", "seen", "ports",
            "canon_ports", "art", "dumps", "example")
    slim["functions"] = [{"writes": f["writes"], "end": f["end"], "count": f["count"],
                          "variants": [{k: v[k] for k in keep} for v in f["variants"]]}
                         for f in cat["functions"]]
    with open(path_json, "w", encoding="utf-8") as f:
        json.dump(slim, f, ensure_ascii=False, indent=1)
    lines = ["# 子结构目录（自动生成，别手改）", "",
             "由 `python -m opt.motif --catalog` 从 `solutions/records.json` 里所有能复跑的"
             "最优机器切出来的。生成于 %s。" % cat["generated"], "",
             "口径：**段** = 从源或某个决策口出发、沿唯一后继走到下一个决策点/出口/放弃点的"
             "一段元件链（只含传送带、桥、打点器）。**功能相同** = 写出的符号序列相同 + 终点"
             "类别相同；几何不同的画法算**不同变体**，旋转/反射算同一个（8 个对称里取规范形）。",
             "",
             "`放弃点` 是「机器人被送进空格/出界而判错」的那一格：它不是普通空位，改动布局时"
             "不能往上摆元件；同一格可被多条支路共用。", "",
             "坐标一律是**规范形相对坐标**（原点取「本体 ∪ 放弃点 ∪ 入口 ∪ 出口」的最小角），"
             "所以同一个变体的 8 个旋转/反射画法给出的口位完全相同——照着这张图平移着摆就行，"
             "不需要再算旋向。", "",
             "图例：`#`传送带 `i`桥 `B/R/G/Y` 打点器（写灰/红/绿/黄）`P/Q` 分支器 "
             "`A` 机器人从这格进来 `x` 放弃点（必须留空）`E` 出口 `S` 回到源 "
             "`o` 走出界 `.` 图上的空位（可以不管，也可能是别处的放弃点，改之前先查 `motif.reserved`）。",
             "",
             "统计：%d 关 / %d 台机器 / %d 段 / %d 个功能类。"
             % (cat["levels"], cat["records"], cat["segments"], len(cat["functions"])), "",
             "## 功能类 → 变体", ""]
    for f in cat["functions"][:80]:
        lines.append(fmt_function(f))
        lines.append("")
    with open(path_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path_md, path_json


# ---------------------------------------------------------------- CLI

def selftest():
    """最小自检：造一台小机器，切段 / 找放弃点 / 归一化。详细用例在 opt/tests.py。"""
    bounds = (2, 0, 12, 10)
    cells = {(11, 1): ("c", 3), (11, 2): ("p", 3),
             (11, 3): ("c", 0), (10, 3): ("c", 1), (10, 2): ("b", 1),
             (12, 2): ("c", 3), (12, 3): ("c", 3)}
    segs = segments(cells, bounds)
    dumps = dump_targets(cells, bounds)
    assert any(s["end"]["kind"] == "dump" for s in segs), segs
    assert dumps, "应当找到放弃点"
    assert reserved(cells, bounds), "放弃点的目标格必须被保留"
    assert (11, 2) not in free_cells(cells, bounds), "有元件的格子不算空"
    a = variant_of({"cells": [[0, 0, "c", 2]], "end": {"kind": "dump", "pos": [1, 0],
                                                        "dir": 2}, "writes": "",
                    "turns": [], "entry": {"pos": [0, 0], "dir": 2},
                    "start": [0, 0], "len": 1, "head_kind": "source", "head_dir": 2})
    b = variant_of({"cells": [[0, 0, "c", 3]], "end": {"kind": "dump", "pos": [0, 1],
                                                        "dir": 3}, "writes": "",
                    "turns": [], "entry": {"pos": [0, 0], "dir": 3},
                    "start": [0, 0], "len": 1, "head_kind": "source", "head_dir": 3})
    assert a["key"] == b["key"], "旋转 90° 后应当是同一个变体"
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="把解法切成按功能分类的子结构")
    ap.add_argument("--level", type=int, default=None, help="看某一关（0 起）的分段图")
    ap.add_argument("--code", default=None, help="指定机器码（配 --level）")
    ap.add_argument("--catalog", action="store_true", help="汇总变体库，写 opt/motifs.md")
    ap.add_argument("--selftest", action="store_true", help="本模块自检")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        print("motif 自检通过。")
        return 0
    if a.catalog:
        md, js = write_catalog()
        cat = catalog()
        print("功能类 %d 个、段 %d 段；已写 %s / %s"
              % (len(cat["functions"]), cat["segments"], md, js))
        return 0
    if a.level is None:
        ap.error("要么 --level，要么 --catalog / --selftest")
    print(describe_level(a.level, a.code))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
