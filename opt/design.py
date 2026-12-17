"""拓扑先行设计器（策略 D′）：先证功能，再谈布局，最后装配。

用户 2026-12-17 的指正：判断能不能更快/更省，不该只看差距倍数和历史命中率，
应该在**尺寸无限制的虚拟盘面**上先想子结构的功能，甚至脱离盘面只考虑拓扑；
找到功能等价的拓扑变体后，再考虑布局（同一拓扑有很多布局，格子数与 tick 不同），
最后才塞进关卡的实际 dim×dim。

本文件按这三层实现，层与层之间只通过数据交接，任何一层都可以单独用：

    第一层 语义（Topo）   —— 抽象 DFA。纯 Python，不碰引擎：`accepts(串)`。
                             `check_language(index)` 用这一关的 MALEVOLENCE 串集
                             逐个比对关卡判据，先证明「这个拓扑到底算不算对」。
    第二层 布局（Router） —— 在无尺寸限制的虚拟网格上把 DFA 摆成机器：
                             每个状态 = 一个 B/R 分支器（蓝走左、红走右、空纸带走直行），
                             三条出口用传送带接到目标状态的顶格，交叉一律不许（不用桥）。
    第三层 装配（assemble）—— 把虚拟盘面裁进关卡实际范围，落进 Board，再交给引擎复核。

为什么值得做：现纪录 748030 tick 的 Robo-children 是「两趟 + 标记」结构（斜率 8.4）。
「净计数阶梯」这个拓扑只要一趟、每个符号 1–2 tick，理论上能砍到 1/4 时间——
但它需要 2M+1 个状态，能不能塞进 11×11 是**布局层**的问题，不是算法的问题。
分成三层之后，这种问题第一次变得可回答：第一层说「算法对」，第二层说「塞不下/塞得下」。

命令行：

    python -m opt.design --level 17 --dfa counter        # 语义检查 + 布局尝试 + 引擎复核
    python -m opt.design --level 17 --dfa counter --layers 3
"""

import argparse
import heapq
import sys

from . import core

# 方向：0=左 1=上 2=右 3=下（和游戏一致）
LEFT, UP, RIGHT, DOWN = 0, 1, 2, 3
DELTA = {LEFT: (-1, 0), UP: (0, -1), RIGHT: (1, 0), DOWN: (0, 1)}


# ---------------------------------------------------------------- 第一层：语义

class Topo:
    """抽象 DFA：读串，走状态，串尽（空纸带）时落在接受态才算接受。

    对应到游戏里就是「每个状态一个 B/R 分支器」：蓝 → 左出口，红 → 右出口，
    空纸带（或遇到不属于 {b,r} 的符号）→ 直行出口。所以一台单趟机器能表达的
    正好是 DFA，不多不少——这条对应关系是本模块全部结论的基础。
    """

    def __init__(self, name, start, trans, accept):
        self.name = name
        self.start = start
        self.trans = dict(trans)          # {(state, 'b'|'r'): state}
        self.accept = set(accept)
        self.dead = "REJECT"

    def step(self, state, sym):
        if state == "ACCEPT" or state == "REJECT":
            return state
        return self.trans.get((state, sym), "REJECT")

    def accepts(self, s):
        st = self.start
        for ch in s:
            st = self.step(st, ch)
            if st == "REJECT":
                return False
        return st in self.accept

    def states(self):
        out = {self.start}
        for (_s, _c), t in self.trans.items():
            out.add(t)
        return sorted(x for x in out if x not in ("ACCEPT", "REJECT"))

    def __repr__(self):
        return "<Topo %s: %d 状态, 接受态 %s>" % (self.name, len(self.states()), sorted(self.accept))


def counter(name="counter", limit=12, accept_net=(0,), syms=("b", "r")):
    """净计数阶梯：一个符号 +1、另一个 -1，净计数落在 accept_net 才算接受。

    limit 是能记到的最大净偏差；超出就进 REJECT（对应「串太长，这台机器认不出」）。
    """
    step = {syms[0]: 1, syms[1]: -1}
    states = list(range(-limit, limit + 1))
    trans = {}
    for st in states:
        for sym, d in step.items():
            nxt = st + d
            trans[(st, sym)] = nxt if -limit <= nxt <= limit else "REJECT"
    accept = {st for st in states if st in accept_net}
    return Topo(name, 0, trans, accept)


def weighted_counter(name="balance", limit=512, weights=(1, -2),
                     accept_net=(0,), syms=("b", "r")):
    """带符号加权余额计数：蓝 +w_b、红 +w_r，读完余额落在 accept_net 才接受。

    Politicians(lvl22) 是「蓝数恰为红数 2 倍」，即 B == 2R ⇔ B-2R == 0，
    取 weights=(1,-2)。注意别写成 (2,-1)——那是「红是蓝的两倍」。
    注意：这是**语义层**的有限状态近似（状态数随串长线性增长），不是可直接铺的
    紧凑机器——真实实现要用纸带本身当计数器（栈/增减器），否则每档一个分支器，
    元件数 O(串长)，反而比现机差。limit 取足够大，仅为枚举有限状态。
    """
    step = {syms[0]: weights[0], syms[1]: weights[1]}
    states = list(range(-limit, limit + 1))
    trans = {}
    for st in states:
        for sym, d in step.items():
            nxt = st + d
            trans[(st, sym)] = nxt if -limit <= nxt <= limit else "REJECT"
    accept = {st for st in states if st in accept_net}
    return Topo(name, 0, trans, accept)


def saturate(n=3, sym="b"):
    """饱和计数：跑到 n 就停在那儿。对应「至少 n 个蓝」（lvl 3 Robolamp）。
    n+1 个状态，是「少状态 DFA 能表达什么」的最小样本，用来验布局/装配链路。"""
    trans = {}
    for i in range(n + 1):
        trans[(i, sym)] = min(i + 1, n)
        trans[(i, "r" if sym == "b" else "b")] = i
    return Topo("sat%d" % n, 0, trans, {n})


def lastbit():
    """记住「最后一个符号」：两状态。这正是 lvl 11 Milidogs 的判据——
    b=1/r=0 读成二进制，末位为蓝 ⇒ 奇数。机器人从头往尾读，一遍就够，
    所以两状态足够，不需要数蓝的个数（数个数只能判奇偶个数，判不了数值奇偶）。"""
    trans = {(0, "b"): 1, (0, "r"): 0, (1, "b"): 1, (1, "r"): 0}
    return Topo("lastbit", 0, trans, {1})


def parity():
    """奇偶性：只记「蓝色个数是奇数还是偶数」。两状态，用来验布局/装配这条链路
    （对应 lvl 11 Milidogs 的判据；它已是 2 tick/符号量级，所以主要不是拿它破纪录）。"""
    trans = {(0, "b"): 1, (0, "r"): 0, (1, "b"): 0, (1, "r"): 1}
    return Topo("parity", 0, trans, {1})


# ---------------------------------------------------------------- 第二层：布局

class Router:
    """在虚拟网格上摆 DFA。一格一个方向，先排状态，再一条条接出口。

    坐标直接用游戏盘面的绝对坐标（x0..x1, y0..y1），入口固定在 (12, y0)，
    出口在 (12, y1)。这样「布局」和「装配」是同一个坐标系，不用再平移，
    也顺手把「塞不塞得下」变成一眼可见的几何事实。
    """

    PITCH_X, PITCH_Y = 3, 2        # 状态间距（3 列留左右出口，2 行留下行出口）

    def __init__(self, topo, bounds, log=print):
        self.t = topo
        self.x0, self.y0, self.x1, self.y1 = bounds
        self.log = log or (lambda *a: None)

    # ---- 坐标
    def _slots(self, order):
        """按给定顺序把状态摆成蛇形；返回 {state: (x, y)}。"""
        pos = {}
        xs = list(range(self.x0 + 1, self.x1, self.PITCH_X))
        ys = list(range(self.y0 + 2, self.y1 - 1, self.PITCH_Y))
        per_row = max(1, len(xs))
        for i, st in enumerate(order):
            r, c = divmod(i, per_row)
            if r % 2:
                c = per_row - 1 - c
            if r >= len(ys):
                return None
            pos[st] = (xs[c], ys[r])
        return pos

    def _in(self, x, y):
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1

    # ---- 走线
    def _dijkstra(self, cells, start, start_dir, goal, goal_dir, blocked, forbid):
        def step(x, y, d):
            dx, dy = DELTA[d]
            return x + dx, y + dy

        sx, sy = step(start[0], start[1], start_dir)
        # 目标是「从 goal_dir 方向走进 goal」，所以最后一格在 goal 的反向邻居上
        goal_top = step(goal[0], goal[1], (goal_dir + 2) % 4)
        if not self._in(*goal_top) or not self._in(sx, sy):
            return None

        def bad(x, y, d):
            """这一格能不能按 d 方向走出去：空格可以；已画的同向传送带可以（共用总线）；
            其余（别的朝向的带子、分支、保留格）都不行。"""
            if (x, y) in blocked or (x, y, d) in forbid:
                return True
            t = cells.get((x, y))
            return t is not None and t != ("c", d)

        # 第一格朝向自由：机器人从 start 沿 start_dir 走进来，落点那格摆什么朝向都行。
        heap = [(0, sx, sy, f) for f in range(4)]
        best, prev = {}, {}
        while heap:
            cost, x, y, d = heapq.heappop(heap)
            key = (x, y, d)
            if best.get(key, 1e9) <= cost:
                continue
            best[key] = cost
            if (x, y) == goal_top and d == goal_dir:
                path = [(x, y, d)]
                k = key
                while k in prev:
                    k = prev[k]
                    path.append(k)
                path.reverse()
                return [(start[0], start[1], start_dir)] + path
            if bad(x, y, d):
                continue
            # 传送带的朝向是钉死在这一格上的：只能沿 d 走出去，不能在本格「拐弯」。
            # 拐弯体现在下一格的朝向 f 与 d 不同。
            nx, ny = step(x, y, d)
            if not self._in(nx, ny):
                continue
            for f in range(4):
                if bad(nx, ny, f):
                    continue
                nc = cost + 1 + (0 if f == d else 2)
                nkey = (nx, ny, f)
                if nc < best.get(nkey, 1e9):
                    prev[nkey] = key
                    heapq.heappush(heap, (nc, nx, ny, f))
        return None

    def _route(self, cells, start, start_dir, goal, goal_dir, blocked):
        """一条连线。返回 [(x,y,dir), ...]（含 start 与目标来向格），失败 None。

        Dijkstra 只保证「每格朝向自洽」，可能同一个格子被用两次（一次朝左一次朝下），
        物理上做不到。所以找到路后查重，冲突就把先前那次朝向拉黑重算。
        """
        forbid = set()
        for _ in range(24):
            path = self._dijkstra(cells, start, start_dir, goal, goal_dir, blocked, forbid)
            if path is None:
                return None
            seen, clash = {}, None
            for (x, y, d) in path:
                if (x, y) in seen and seen[(x, y)] != d:
                    clash = (x, y, seen[(x, y)])
                    break
                seen[(x, y)] = d
            if clash is None:
                return path
            forbid.add(clash)
        return None

    def build(self, tries=40, rng=None):
        """返回 (cells, 失败原因)。cells = {(x,y): (tile, facing)}。

        单次布线很容易被先画的线堵死，所以换连接顺序重试若干次（随机顺序），
        这就是几何上的「同一个拓扑，多种布局」。
        """
        import random
        rng = rng or random.Random(7)
        states = self.t.states()
        order = self._bfs_order(states)
        pos = self._slots(order)
        if pos is None:
            return None, "盘面只放得下 %d 个状态位，这个拓扑要 %d 个" % (
                len(range(self.x0 + 1, self.x1, self.PITCH_X)) *
                len(range(self.y0 + 2, self.y1 - 1, self.PITCH_Y)), len(states))
        conns = [("ENTRY", self.t.start)]
        for st in order:
            for sym in ("b", "r", None):
                conns.append((st, sym))
        why = ""
        for _ in range(tries):
            seq = conns[1:]
            rng.shuffle(seq)
            # 一半次数把入口放最前（省料），一半随机
            seq = ([conns[0]] + seq) if rng.random() < 0.5 else seq + [conns[0]]
            cells, why = self._attempt(pos, seq)
            if cells is not None:
                return cells, ""
        return None, why

    def _accept_targets(self):
        """能一步迈进出口的格子（出口在 (12,y1)）：上、左、右三个方向都行。"""
        return [((12, self.y1 - 1), DOWN), ((11, self.y1), RIGHT),
                ((13, self.y1), LEFT)]

    def _reject_targets(self):
        """「走出盘面」的格子：靠边的格子朝外走就算放弃。优先右下角那一格。"""
        t = [((self.x1, self.y1 - 1), RIGHT)]
        for y in range(self.y1 - 2, self.y0, -2):
            t.append(((self.x1, y), RIGHT))
        for x in range(self.x0 + 1, self.x1, 3):
            t.append(((x, self.y1), DOWN))
        for y in range(self.y1 - 1, self.y0 + 1, -2):
            t.append(((self.x0, y), LEFT))
        return t

    def _attempt(self, pos, seq):
        cells = {}
        self.accept_targets = self._accept_targets()
        self.reject_targets = self._reject_targets()
        accept_belt = self.accept_targets[0][0]
        reject_belt = self.reject_targets[0][0]
        protected = {c for c, _ in self.accept_targets} | {c for c, _ in self.reject_targets}
        for st, (x, y) in pos.items():
            if (x, y) in protected:
                return None, "状态 %r 摆到 %r 撞车" % (st, (x, y))
            cells[(x, y)] = ("p", DOWN)
        self.accept_belt, self.reject_belt = accept_belt, reject_belt

        ent = (12, self.y0)      # 入口格本身是 Source，不摆元件
        for (st, sym) in seq:
            if st == "ENTRY":
                path = self._route(cells, ent, DOWN, pos[self.t.start], DOWN, set())
                if path is None:
                    return None, "入口接不到起手状态 %r" % (self.t.start,)
                self._paint(cells, path[1:])
                continue
            x, y = pos[st]
            d = LEFT if sym == "b" else RIGHT if sym == "r" else DOWN
            tgt = self.t.step(st, sym) if sym else (
                "ACCEPT" if st in self.t.accept else "REJECT")
            if tgt in ("ACCEPT", "REJECT"):
                cands = self.accept_targets if tgt == "ACCEPT" else self.reject_targets
                got = None
                for (cell, face) in cands:
                    if cell in cells and cells[cell] != ("c", face):
                        continue
                    got = self._route(cells, (x, y), d, cell, face, set())
                    if got is not None:
                        break
                if got is None:
                    return None, "状态 %r 的 %s 出口接不到 %s" % (st, sym or "空纸带", tgt)
                self._paint(cells, got[1:])
                continue
            path = self._route(cells, (x, y), d, pos[tgt], DOWN, set())
            if path is None:
                return None, "状态 %r 的 %s 出口接不到 %r" % (st, sym or "空纸带", tgt)
            self._paint(cells, path[1:])
        return cells, ""

    def _bfs_order(self, states):
        """从起手状态做 BFS，让相邻状态在网格上也相邻（少绕路）。"""
        seen, order, queue = {self.t.start}, [self.t.start], [self.t.start]
        while queue:
            cur = queue.pop(0)
            for sym in ("b", "r"):
                nxt = self.t.step(cur, sym)
                if nxt in states and nxt not in seen:
                    seen.add(nxt)
                    order.append(nxt)
                    queue.append(nxt)
        for st in states:                      # 不可达的兜底
            if st not in seen:
                order.append(st)
        return order

    def _bfs_order(self, states):
        """从起手状态做 BFS，让相邻状态在网格上也相邻（少绕路）。"""
        seen, order, queue = {self.t.start}, [self.t.start], [self.t.start]
        while queue:
            cur = queue.pop(0)
            for sym in ("b", "r"):
                nxt = self.t.step(cur, sym)
                if nxt in states and nxt not in seen:
                    seen.add(nxt)
                    order.append(nxt)
                    queue.append(nxt)
        for st in states:                      # 不可达的兜底
            if st not in seen:
                order.append(st)
        return order

    def _paint(self, cells, path):
        for (x, y, d) in path:
            if (x, y) in cells:
                if cells[(x, y)] == ("c", d):
                    continue                     # 共用总线：同向，直接复用
                continue                         # 不该发生（_route 已挡）
            cells[(x, y)] = ("c", d)


# ---------------------------------------------------------------- 第三层：装配

def assemble(cells, index):
    """检查布局是否落在关卡实际范围内（现在是同坐标系，只需校验）。"""
    lv = core.level_of(index)
    x0, y0, x1, y1 = core.bom(index)
    src, dst = (12, y0), (12, y1)
    bad = [(x, y) for (x, y) in cells
           if not (x0 <= x <= x1 and y0 <= y <= y1) or (x, y) in (src, dst)]
    if bad:
        return "", "有 %d 格越界/压在出入口上（例如 %s）" % (len(bad), bad[:3])
    return core.dump_code(cells), "%d 元件" % len(cells)


def verify(code, index):
    """引擎复核：固定测试 + MALEVOLENCE。"""
    if not code:
        return {"ok": False, "why": "没有机器码"}
    return core.simulate(index, code)


# ---------------------------------------------------------------- 语义检查

def check_language(topo, index, log=print):
    """拿这一关的 MALEVOLENCE 串集，逐串比对这个拓扑的判定。"""
    from manufactoria.levels import malevo_strings
    lv = core.level_of(index)
    bad, n = [], 0
    for s in malevo_strings(lv):
        n += 1
        want = lv.verdict(s, True, s)     # 该串按关卡规则「该不该接受」
        got = topo.accepts(s)
        if want != got:
            bad.append((s, want, got))
            if len(bad) >= 5:
                break
    ok = not bad
    (log or (lambda *a: None))("  [语义] %s vs %s：%d 串，%s"
                               % (topo.name, lv.name, n, "一致" if ok else "不一致 %s" % (bad[:3],)))
    return ok, bad, n


# ---------------------------------------------------------------- 入口

def main(argv=None):
    ap = argparse.ArgumentParser(description="拓扑先行：先证功能，再试布局，最后引擎复核")
    ap.add_argument("--level", type=int, required=True, help="关卡序号（0 起，=日志里 lvl-1）")
    ap.add_argument("--dfa", default="counter",
                    help="counter（净计数）/ balance（加权余额，如蓝=2红）/ parity（蓝的奇偶）")
    ap.add_argument("--limit", type=int, default=12, help="counter 能记到的最大净偏差")
    ap.add_argument("--layers", type=int, default=3, help="跑到哪一层（1 语义 / 2 布局 / 3 装配）")
    ap.add_argument("--no-engine", action="store_true", help="只证语义与布局，不跑 MALEVOLENCE")
    a = ap.parse_args(argv)

    topo = (lastbit() if a.dfa == "last"
            else parity() if a.dfa == "parity"
            else saturate(a.limit) if a.dfa == "sat"
            else weighted_counter(limit=a.limit) if a.dfa == "balance"
            else counter(limit=a.limit))
    print("[拓扑]", topo)

    ok, bad, n = check_language(topo, a.level)
    if not ok:
        print("  ✗ 语义就对不上，后面的层没有意义。前几个反例：%s" % (bad[:3],))
        return 1
    if a.layers < 2:
        return 0

    r = Router(topo, core.bom(a.level))
    cells, err = r.build()
    if not cells:
        print("  ✗ 布局失败：%s" % err)
        return 2
    print("  [布局] %d 格（状态 %d 个）" % (len(cells), len(topo.states())))
    if a.layers < 3:
        return 0

    code, note = assemble(cells, a.level)
    if not code:
        print("  ✗ 装配失败：%s" % note)
        return 3
    res = verify(code, a.level) if not a.no_engine else {"ok": None}
    tag = ("通关 %s 元件 / %s tick" % (res.get("parts"), res.get("time")) if res.get("ok")
           else ("未跑" if res.get("ok") is None else res.get("why")))
    print("  [装配] %s；引擎：%s" % (note, tag))
    if res.get("ok"):
        print("CODE", code)
    return 0


if __name__ == "__main__":
    sys.exit(main())
