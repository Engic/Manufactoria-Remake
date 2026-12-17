# 生成 lvl18 Robo-children!（等量蓝红）第一台可跑机器：给搜索器喂种子，不追求最少元件。
#
# 算法（每轮配对消一对）：
#   NR  push g（本轮标记，追加队尾）
#   H   p：弹出 a；a=b→A1 找 r；a=r→B1 找 b；灰/g（磁带空）→ 通关
#   A1  q：命中 g = 走满一圈仍没 r → 死；否则 p：b 原样写回留在 A1，r 删掉进 Z
#   B1  q：命中 g = 走满一圈仍没 b → 死；否则 p：r 原样写回留在 B1，b 删掉进 Z
#   Z   q：命中 g = 本轮走完（吃掉标记）→ 回 NR 开新一轮；否则 p：b/r 原样写回留在 Z
# 死法：走到空格/盘外即判 REJECT（engine.run_grid 里 tile is None 或越界就 REJECT），
#       所以"放弃"只需一条指向 x=7 或 x=17 空列的传送带。
# 盘面 bom(17)=(7,2,17,12)：入口 (12,2) 朝下，出口 (12,12)。

import sys

sys.path.insert(0, ".")

DIRS = {"L": (-1, 0), "U": (0, -1), "R": (1, 0), "D": (0, 1)}
CODE = {"L": 0, "U": 1, "R": 2, "D": 3}
NAME = {v: k for k, v in CODE.items()}
ARROW = {"L": "<", "U": "^", "R": ">", "D": "v"}

T = {  # name: (x, y, kind, tile, facing, flip)
    "NR":  (12, 8, "push", "g", "D", False),
    "H":   (12, 9, "p", "p", "D", False),
    "A1":  (9, 9, "q", "q", "D", False),
    "A1p": (9, 10, "p", "p", "D", False),
    "wbA": (8, 10, "push", "b", "U", False),
    "B1":  (15, 9, "q", "q", "D", True),
    "B1p": (15, 10, "p", "p", "D", True),
    "wrB": (16, 10, "push", "r", "U", False),
    "Z":   (9, 4, "q", "q", "D", False),
    "Zp":  (9, 5, "p", "p", "D", False),
    "wbZ": (8, 5, "push", "b", "U", False),
    "wrZ": (10, 5, "push", "r", "L", False),
}
# 手摆的固定通路：入口脊线 + H→出口
MANUAL = {
    (12, 3): "D", (12, 4): "D", (12, 5): "D", (12, 7): "D",
    (12, 10): "D", (12, 11): "D",
    (8, 9): "R",      # wbA -> A1
    (16, 9): "L",     # wrB -> B1
    (8, 4): "R",      # wbZ -> Z
}
BRIDGES = {(12, 6): "L"}   # cv.bridge(12,6,1)：竖向（脊线下行）与横向（向左）正交通过
DEST = (12, 12)
MAX_X = 16                 # x=17 整列留空，朝右的传送带指进去即判死
MIN_X = 8                  # x=7 整列留空，朝左的传送带指进去即判死
EMPTY_MUST = {(12, 2)} | {(17, y) for y in range(2, 13)} | {(7, y) for y in range(2, 13)}

WIRES = [
    ("Z", "g", "NR"),
    ("A1p", "r", "Z"),
    ("B1p", "r", "Z"),
    ("H", "b", "A1"),
    ("H", "r", "B1"),
    ("Zp", "r", "wrZ"),
    ("A1", "g", "DEAD"),
    ("A1p", "fall", "DEAD"),
    ("B1", "g", "DEAD"),
    ("B1p", "fall", "DEAD"),
    ("Zp", "fall", "DEAD"),
]


def exits(spec):
    _, _, kind, _, facing, flip = spec
    f = CODE[facing]
    if kind == "push":
        return {"push": facing}
    if kind == "p":
        return {"b" if not flip else "r": NAME[(f + 1) % 4],
                "r" if not flip else "b": NAME[(f + 3) % 4], "fall": facing}
    if kind == "q":
        return {"g" if not flip else "y": NAME[(f + 3) % 4],
                "y" if not flip else "g": NAME[(f + 1) % 4], "fall": facing}
    raise ValueError(kind)


def step(pos, d):
    dx, dy = DIRS[d]
    return (pos[0] + dx, pos[1] + dy)


def dir_of(a, b):
    for k, v in DIRS.items():
        if v == (b[0] - a[0], b[1] - a[1]):
            return k
    raise ValueError((a, b))


def build():
    from collections import deque

    cells = {n: (s[0], s[1]) for n, s in T.items()}
    occ = set(cells.values()) | set(MANUAL) | set(BRIDGES) | EMPTY_MUST
    conv = dict(MANUAL)

    def free(c):
        return c not in occ and c not in conv

    def inboard(c):
        return MIN_X <= c[0] <= MAX_X and 2 <= c[1] <= 12

    def dfs_wall():
        return {(MAX_X, y): "R" for y in range(2, 13)}, {(MIN_X, y): "L" for y in range(2, 13)}

    def bfs(start, goal_cells):
        def unwind(end):
            path, hops = [end], []
            while prev[path[-1]]:
                p = prev[path[-1]]
                if len(p) == 3:
                    hops.append(p[2])
                    path.append(p[2])
                path.append(p[0])
            return path[::-1], hops
        if start in goal_cells:
            return [start], [], set()
        q = deque([start])
        prev = {start: None}
        merged = set()
        while q:
            cur = q.popleft()
            for d in "LURD":
                nb = step(cur, d)
                if nb in prev or not inboard(nb):
                    continue
                if nb in BRIDGES:
                    if BRIDGES[nb] != d:
                        continue
                    out = step(nb, d)
                    if out in prev or not inboard(out):
                        continue
                    prev[out] = (cur, d, nb)
                    if out in goal_cells:
                        p, h = unwind(out)
                        return p, h, merged
                    q.append(out)
                    continue
                if nb in goal_cells:
                    prev[nb] = (cur, d)
                    p, h = unwind(nb)
                    return p, h, merged
                if not free(nb):
                    if nb in conv and conv[nb] == d:   # 已铺的带子正好朝这个方向 → 直接并线
                        prev[nb] = (cur, d)
                        merged.add(nb)
                        p, h = unwind(nb)
                        return p, h, merged
                    continue
                prev[nb] = (cur, d)
                q.append(nb)
        return None, None, merged

    wall_r, wall_l = dfs_wall()
    for src, ex, dst in WIRES:
        d = exits(T[src])[ex]
        start = step(cells[src], d)
        if dst == "DEST":
            target, goal, fac = DEST, {step(DEST, dd) for dd in "LURD"}, None
        elif dst == "DEAD":
            target, goal, fac = None, set(wall_r) | set(wall_l), None
        else:
            target = cells[dst]
            goal = {step(target, dd) for dd in "LURD"}
            fac = "target"
        if dst != "DEAD":
            goal = {g for g in goal if (free(g) or g in BRIDGES or g == start
                                        or (g in conv and conv[g] == dir_of(g, target)))}
        if start == target:
            print("  [--] %-5s.%-4s 与目标直接相邻，无需布线" % (src, ex))
            continue
        if start in occ and start not in BRIDGES:
            print("  [w] %s.%s 起点 %s 已被占，跳过" % (src, ex, start))
            continue
        path, hops, merged = bfs(start, goal)
        if not path:
            print("  [x] 布线失败：%s.%s %s -> %s" % (src, ex, start, dst))
            dump(cells, conv)
            return None
        for i, c in enumerate(path):
            if c in BRIDGES or c in MANUAL or c in merged:
                continue
            if i + 1 < len(path):
                nxt = path[i + 1]
                if nxt in BRIDGES:
                    conv[c] = BRIDGES[nxt]
                else:
                    conv[c] = dir_of(c, nxt)
            elif dst == "DEAD":
                conv[c] = wall_r.get(c, wall_l.get(c))
            elif dst == "DEST":
                conv[c] = dir_of(c, target)
            else:
                conv[c] = dir_of(c, target)
        print("  [ok] %-5s.%-4s %2d 格%s%s" % (src, ex, len(path),
                                              "（穿桥）" if hops else "", "（并线）" if merged else ""))
    return cells, conv


def dump(cells, conv):
    mark = {}
    for n, (x, y, kind, tile, facing, flip) in T.items():
        mark[(x, y)] = tile.upper() if flip else tile
    print("      " + " ".join("%-2d" % x for x in range(7, 18)))
    for y in range(2, 13):
        row = []
        for x in range(7, 18):
            c = (x, y)
            if c in mark:
                row.append("%-2s" % mark[c])
            elif c in BRIDGES:
                row.append("%-2s" % "+")
            elif c in conv:
                row.append("·" + ARROW[conv[c]])
            elif c in EMPTY_MUST:
                row.append("__")
            else:
                row.append(" .")
        print("  y%-2d " % y + "".join(row))


def emit_src(cells, conv):
    lines = []
    for n, s in sorted(T.items(), key=lambda kv: (kv[1][1], kv[1][0])):
        x, y, kind, tile, facing, flip = s
        lines.append("cv.place(%d, %d, '%s', %d)" % (x, y, tile, CODE[facing] + (4 if flip else 0)))
    for (x, y) in sorted(BRIDGES, key=lambda c: c[1] * 100 + c[0]):
        lines.append("cv.bridge(%d, %d, 1)" % (x, y))
    for (x, y), d in sorted(conv.items(), key=lambda kv: kv[0][1] * 100 + kv[0][0]):
        lines.append("cv.place(%d, %d, 'c', %d)" % (x, y, CODE[d]))
    lines.append("emit(cv)")
    return "\n".join(lines) + "\n"


def main():
    out = build()
    if not out:
        print("!! 布线失败")
        return 1
    cells, conv = out
    src = emit_src(cells, conv)
    dump(cells, conv)
    path = "opt/proposals/lvl18_robokids.py"
    with open(path, "w", encoding="utf-8") as f:
        f.write("# 自动生成（opt/proposals/gen_lvl18.py）：Robo-children 等量蓝红种子机\n")
        f.write(src)
    print("元件数 =", len(T) + len(conv) + len(BRIDGES))
    from opt import propose
    r = propose.evaluate(17, src)
    for row in r.get("rows", []):
        print("[eval] parts=%s time=%s ok=%s why=%s" % (row["parts"], row["time"], row["ok"], row["why"]))
    if r.get("error"):
        print("error:", r["error"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
