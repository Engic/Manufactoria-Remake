"""机制指纹：只看拓扑，不看几何。

用途：一句话——「结构上不等价」的解法要留着，哪怕元件数/时间都不创纪录，因为
另一套机制可能有更低的上限（现纪录可能已经把那套机制的潜力吃干了）。

怎么定「机制」：把机器画成图
    节点  = 入口(Source)、出口(Destination)、分支器(p/q)、打点器(b/r/g/y)、放弃点
    连线  = 传送带（含桥：桥是两条正交的带子互不干扰，纯粹是线，不建节点）
节点端口按语义分类（几何方向全部丢掉，所以旋转/平移/镜像同指纹）：
    入口      —— 1 个出口，朝下（引擎里机器人从入口格起步、朝 DOWN 走）
    出口      —— 只有入边，四条边等价
    放弃点    —— 走空格/走盘外即 REJECT，四条边等价，全部并成同一个汇点
    打点器    —— 1 条出边（朝向），3 条入边彼此等价
    分支器    —— 3 条出边互不等价：灰(直行) / 命中色1 / 命中色2
                  p：蓝、红；q：绿、黄。flip 等价于把两个命中色对调

「镜像等价」：整机镜像会把每个分支器的两个命中色对调（蓝↔红、绿↔黄），
行为完全一样，所以指纹默认对镜像不变（signature(mirror=True)）。

指纹 = 颜色细化（1-WL）到不动点后的规范串：
    - 不同指纹 ⇒ 一定不同构（细化是图的同构不变量）
    - 同指纹 ⟹ 仍要用 same_mechanism() 做一次精确回溯同构判定才算同一机制

存盘：solutions/mechanisms.json —— 每关保留每个机制的第一个代表（含机器码，可直接当种子）

命令行：
    python -m opt.topology --scan                 扫全部记录，报每关机制数
    python -m opt.topology --index 10             看某关每台机器的指纹/是否新机制
    python -m opt.topology --index 10 --diversify --budget 200
                                                  对某关做「一步变体」多样性挖掘，
                                                  把通关且机制新的机器收进库
"""

import json
import os
import sys

from . import core

MECH_JSON = os.path.join(core.ROOT, "solutions", "mechanisms.json")

SRC, DST, ABANDON, LOOP = "s", "d", "x", "L"
WRITER_IDS = {"b": "Wb", "r": "Wr", "g": "Wg", "y": "Wy"}
# 每个分支器的两个色口：第一个走 facing+3（左转），第二个走 facing+1（右转）。
# 依据引擎 Puller.direct：facing = got*2-1+facing（gy 先减 2），而 BLUE=1/RED=2/GREEN=4/YELLOW=3，
# 所以 p 是 r→+3、b→+1；q 是 g→+3、y→+1。与 motif.puller_routes 一致。
BRANCH_PORTS = {"p": ("r", "b"), "q": ("g", "y")}
MIRROR_SWAP = {"b": "r", "r": "b", "g": "y", "y": "g"}
FALL = "-"


# ---------------------------------------------------------------- 建图

def _delta(d):
    # 与引擎 DELTA 同序：0=左 1=上 2=右 3=下
    return ((-1, 0), (0, -1), (1, 0), (0, 1))[d % 4]


def _ports(cells, pos):
    """这个功能件的出口：{端口名: 方向}。"""
    t = cells[pos]
    ident = getattr(t, "ident", "?")
    if ident == "Source":
        return {"o": 3}                       # 引擎固定朝下出
    if ident == "Destination":
        return {}
    if ident in WRITER_IDS:
        return {"o": int(getattr(t, "facing", 0)) % 4}
    if ident in BRANCH_PORTS:
        f = int(getattr(t, "facing", 0)) % 4
        flip = bool(getattr(t, "flip", False))
        # 翻转只对调两个色口，灰口（直行）不动——引擎里灰色分支是 bot.facing = self.facing
        eff = (f + 2) % 4 if flip else f
        a, b = BRANCH_PORTS[ident]            # a：facing+3 那一口，b：facing+1 那一口
        return {FALL: f, a: (eff + 3) % 4, b: (eff + 1) % 4}
    return {}


def _node_type(cells, pos):
    t = cells[pos]
    ident = getattr(t, "ident", "?")
    if ident == "Source":
        return SRC
    if ident == "Destination":
        return DST
    if ident in WRITER_IDS:
        return WRITER_IDS[ident]
    if ident in BRANCH_PORTS:
        return "P" if ident == "p" else "Q"
    return "?" + ident


def _walk(cells, pos, d):
    """从 pos 沿 d 走出，穿过传送带/桥，落到的功能件位置（或放弃/死循环汇点）。"""
    seen = set()
    guard = len(cells) + 8
    while guard > 0:
        guard -= 1
        dx, dy = _delta(d)
        nxt = (pos[0] + dx, pos[1] + dy)
        if nxt not in cells:
            return ABANDON                    # 空格/盘外 → REJECT
        t = cells[nxt]
        ident = getattr(t, "ident", "?")
        if ident == "c":
            d = int(t.facing) % 4
        elif ident == "i":
            under = int(t.under.facing) % 4
            over = int(t.over.facing) % 4
            d = under if d % 2 == under % 2 else over
        else:
            return nxt
        if (nxt, d) in seen:
            return LOOP
        seen.add((nxt, d))
        pos = nxt
    return LOOP


def graph(index, code):
    """机器码 → 图：{'types': {键: 类型}, 'out': {键: [(端口, 目标)]}}。

    只保留从入口可达的部分（摆着不用的元件不影响行为，也不该影响机制判定）。
    """
    board = core.decode_solution(index, code)
    cells = board.cells
    src = None
    for pos, t in cells.items():
        if getattr(t, "ident", "") == "Source":
            src = pos
            break
    if src is None:
        raise ValueError("这台机器没有入口格")
    types, out = {}, {}

    def add(pos):
        key = pos
        if key in types:
            return key
        types[key] = _node_type(cells, pos)
        out[key] = []
        for port, d in sorted(_ports(cells, pos).items()):
            target = _walk(cells, pos, d)
            out[key].append((port, target))
            if target not in types and target not in (ABANDON, LOOP):
                add(target)
            elif target in (ABANDON, LOOP):
                types.setdefault(target, target)
                out.setdefault(target, [])
        return key

    add(src)
    inn = {k: [] for k in types}
    for k, edges in out.items():
        for port, tgt in edges:
            inn[tgt].append((port, k))
    return {"types": types, "out": out, "in": inn, "source": src}


# ---------------------------------------------------------------- 指纹

def _relabel(g, mirror):
    """镜像等价：把每个分支器的两个命中色对调。"""
    if not mirror:
        return g
    out = {k: [(MIRROR_SWAP.get(p, p), t) for p, t in v] for k, v in g["out"].items()}
    inn = {k: [(MIRROR_SWAP.get(p, p), t) for p, t in v] for k, v in g["in"].items()}
    return {"types": g["types"], "out": out, "in": inn, "source": g["source"]}


def _key_order(k):
    return (str(type(k)), str(k))


def _refine(g):
    types, out, inn = g["types"], g["out"], g["in"]
    keys = sorted(types, key=_key_order)
    color = {k: types[k] for k in keys}
    sig = {}
    part = None
    for _ in range(len(keys) + 2):
        sig = {}
        for k in keys:
            sig[k] = (color[k],
                      tuple(sorted((p, color[t]) for p, t in out.get(k, ()))),
                      tuple(sorted((p, color[t]) for p, t in inn.get(k, ()))))
        labels, newcolor = {}, {}
        for k in keys:
            s = sig[k]
            labels.setdefault(s, "c%d" % len(labels))
            newcolor[k] = labels[s]
        newpart = frozenset(frozenset(k for k in keys if newcolor[k] == c)
                            for c in set(newcolor.values()))
        if newpart == part:
            return [repr(sig[k]) for k in keys], sig
        part, color = newpart, newcolor
    return [repr(sig[k]) for k in keys], sig


def signature(index, code, mirror=True):
    """机制指纹（字符串）。不同指纹 ⇒ 一定不同机制。"""
    g = graph(index, code)
    a = "\n".join(sorted(_refine(g)[0]))
    if not mirror:
        return a
    b = "\n".join(sorted(_refine(_relabel(g, True))[0]))
    return min(a, b)


def same_mechanism(index, code_a, code_b, mirror=True):
    """精确判定：两台机器是不是同一机制（回溯同构，端口带语义）。"""
    ga, gb = graph(index, code_a), graph(index, code_b)
    if _iso(ga, gb):
        return True
    return bool(mirror) and _iso(ga, _relabel(gb, True))


def _iso(ga, gb, mirror=False):
    if len(ga["types"]) != len(gb["types"]):
        return False
    ca = sorted(_refine(ga)[0])
    cb = sorted(_refine(gb)[0])
    if ca != cb:
        return False
    # 按细化颜色分组建候选，再回溯
    sa, _ = _refine(ga)
    sb, _ = _refine(gb)
    ka = sorted(ga["types"], key=_key_order)
    kb = sorted(gb["types"], key=_key_order)
    col_a = {k: v for k, v in zip(ka, sa)}
    col_b = {k: v for k, v in zip(kb, sb)}
    cand = {k: [n for n in kb if col_b[n] == col_a[k]] for k in ka}
    if any(not v for v in cand.values()):
        return False

    def edges_of(g, k):
        return (sorted((p, t) for p, t in g["out"].get(k, ())),
                sorted((p, t) for p, t in g["in"].get(k, ())))

    order = sorted(ka, key=lambda k: (len(cand[k]), str(ga["types"][k])))
    mapping, used = {}, set()

    def consistent(k, n):
        na = [p for p, _ in ga["out"].get(k, ())]
        nb = [p for p, _ in gb["out"].get(n, ())]
        if sorted(na) != sorted(nb):
            return False
        na = [p for p, _ in ga["in"].get(k, ())]
        nb = [p for p, _ in gb["in"].get(n, ())]
        if sorted(na) != sorted(nb):
            return False
        for p, t in ga["out"].get(k, ()):
            if t in mapping and gb["out"].get(n, ()) and \
                    (p, mapping[t]) not in gb["out"][n]:
                return False
        for p, t in ga["in"].get(k, ()):
            if t in mapping and gb["in"].get(n, ()) and \
                    (p, mapping[t]) not in gb["in"][n]:
                return False
        return True

    def bt(i):
        if i == len(order):
            return True
        k = order[i]
        for n in cand[k]:
            if n in used:
                continue
            if ga["types"][k] != gb["types"][n]:
                continue
            if not consistent(k, n):
                continue
            mapping[k], used_ok = n, True
            used.add(n)
            if bt(i + 1):
                return True
            used.discard(n)
            del mapping[k]
        return False

    return bt(0)


# ---------------------------------------------------------------- 库

def load():
    if not os.path.exists(MECH_JSON):
        return {"version": 1, "levels": {}}
    with open(MECH_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def save(doc):
    os.makedirs(os.path.dirname(MECH_JSON), exist_ok=True)
    with open(MECH_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return doc


def _level(doc, index, name=None):
    name = name or core.level_of(index).name
    if name not in doc["levels"]:
        doc["levels"][name] = {"level_index": index, "mechanisms": []}
    return doc["levels"][name]


def register(doc, index, code, parts=None, time_units=None, record_id="", source="", name=None, note=""):
    """登记一台机器；机制是新的才写进去。返回 {'novel': bool, 'sig': str, 'matched': id}。"""
    sig = signature(index, code)
    lv = _level(doc, index, name)
    for m in lv["mechanisms"]:
        if m["sig"] == sig and same_mechanism(index, m["code"], code):
            if parts is not None and m.get("parts") is None:      # 老条目缺成绩，补上
                m["parts"] = parts
            if time_units is not None and m.get("time") is None:
                m["time"] = time_units
            return {"novel": False, "sig": sig, "matched": m.get("record_id") or m.get("label") or "",
                    "count": len(lv["mechanisms"])}
    import datetime

    lv["mechanisms"].append({
        "label": "mech_%d_%d" % (index, len(lv["mechanisms"]) + 1),
        "sig": sig,
        "record_id": record_id,
        "parts": parts,
        "time": time_units,
        "code": code,
        "source": source,
        "note": note,
        "created": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
    })
    return {"novel": True, "sig": sig, "matched": "",
            "count": len(lv["mechanisms"])}


def seeds(index, limit=3, exclude=(), prefer_worst=False):
    """这关登记过的机制代表（机器码），给搜索当额外种子。

    exclude 里的机器（比如现纪录）机制相同的跳掉 —— 要的是「另一套拓扑」；
    默认元件少的优先，prefer_worst=True 反过来先啃差的。
    """
    doc = load()
    lv = doc["levels"].get(core.level_of(index).name) or {}
    ms = [m for m in lv.get("mechanisms", []) if m.get("code")]
    ms.sort(key=lambda m: (m.get("parts") or 999, m.get("time") or 10 ** 9))
    if prefer_worst:
        ms.reverse()
    out = []
    for m in ms:
        if len(out) >= max(0, int(limit)):
            break
        try:
            if any(same_mechanism(index, m["code"], c) for c in exclude if c):
                continue
        except Exception:                           # noqa: BLE001
            continue
        out.append(m["code"])
    return out


def scan(doc=None, verbose=True):
    """扫全部记录：每关有几种机制。"""
    from . import records

    doc = doc or load()
    rec = records.load()
    out = {}
    for name, lv in rec["levels"].items():
        codes = [r for r in lv.get("records", []) if r.get("ok") and r.get("code")]
        if not codes:
            continue
        index = lv["level_index"]
        seen = []
        for r in codes:
            try:
                sig = signature(index, r["code"])
            except Exception as exc:              # noqa: BLE001
                if verbose:
                    print("  !! %s %s 建图失败：%s" % (name, r.get("record_id"), exc))
                continue
            dup = None
            for s in seen:
                if s["sig"] == sig and same_mechanism(index, s["code"], r["code"]):
                    dup = s
                    break
            if dup is None:
                seen.append({"sig": sig, "code": r["code"], "record_id": r.get("record_id")})
        out[name] = {"index": index, "machines": len(codes), "mechanisms": len(seen)}
        # 顺手把每个机制的第一个代表收进库
        for s in seen:
            r = next(x for x in codes if x.get("record_id") == s["record_id"])
            register(doc, index, s["code"], parts=r.get("parts"), time_units=r.get("time"),
                     record_id=s["record_id"] or "", source="scan", name=name)
    save(doc)
    return out


def diversify(index, budget=200, log=print):
    """对一关做机制多样性挖掘：从现纪录出发走「一步变体」，通关且机制新的收进库。"""
    from . import records, search

    rec = records.load()
    lv = records.level_doc(rec, index)
    bases = [r for r in lv["records"] if r.get("ok") and r.get("code")]
    if not bases:
        log("  这关没有可用机器，跳过")
        return {"tried": 0, "passed": 0, "novel": 0}
    doc = load()
    ev = search.Evaluator(index, budget)
    tries = passed = novel = 0
    for base in bases:
        cells0 = core.decode_code(base["code"])
        positions = sorted(cells0)
        facings = search.FACINGS
        kinds = search.SAME_KIND
        for pos in positions:
            ident, facing = cells0[pos]
            variants = []
            for f in range(facings.get(ident, 4)):
                if f != facing:
                    c = dict(cells0)
                    c[pos] = (ident, f)
                    variants.append(c)
            alt = kinds.get(ident)
            if alt:
                for f in range(facings.get(alt, 4)):
                    c = dict(cells0)
                    c[pos] = (alt, f)
                    variants.append(c)
            c = dict(cells0)
            del c[pos]
            if c:
                variants.append(c)
            for nbp in ((pos[0], pos[1] - 1), (pos[0] + 1, pos[1]),
                        (pos[0], pos[1] + 1), (pos[0] - 1, pos[1])):
                if nbp in cells0:
                    continue
                c = dict(cells0)
                del c[pos]
                c[nbp] = (ident, facing)
                variants.append(c)
            for c in variants:
                if ev.left() <= 0:
                    break
                code = core.dump_code(c)
                try:
                    _, res = ev.evaluate(code)
                except search.OutOfBudget:
                    break
                tries += 1
                if not res.get("ok"):
                    continue
                passed += 1
                r = register(doc, index, code, parts=res.get("parts"), time_units=res.get("time"),
                             source="diversify", note="一步变体（基准 %s）" % base.get("record_id", ""))
                if r["novel"]:
                    novel += 1
                    log("  [新机制] %s 件 %s tick  %s" % (res.get("parts"), res.get("time"), code[:48]))
            if ev.left() <= 0:
                break
        if ev.left() <= 0:
            break
    save(doc)
    return {"tried": tries, "passed": passed, "novel": novel, "left": ev.left()}


def main(argv):
    index = None
    do_scan = "--scan" in argv
    do_div = "--diversify" in argv
    budget = 200
    if "--budget" in argv:
        budget = int(argv[argv.index("--budget") + 1])
    if "--index" in argv:
        index = int(argv[argv.index("--index") + 1])
    if do_scan or index is None:
        out = scan()
        print("%-22s %5s %5s" % ("关卡", "机器", "机制"))
        for name, row in sorted(out.items(), key=lambda kv: kv[1]["index"]):
            print("%-22s %5d %5d" % (name, row["machines"], row["mechanisms"]))
        tot_m = sum(r["machines"] for r in out.values())
        tot_k = sum(r["mechanisms"] for r in out.values())
        print("合计：%d 台机器 → %d 种机制（省下 %d 台重复机制）" % (tot_m, tot_k, tot_m - tot_k))
    if index is not None:
        from . import records

        rec = records.load()
        lv = records.level_doc(rec, index)
        print("\n== %s（index %d）" % (lv["level_name"], index))
        for r in lv["records"]:
            if not (r.get("ok") and r.get("code")):
                print("  %-14s 只有成绩，无机器码" % r.get("record_id"))
                continue
            print("  %-14s %3s 件 %9s tick  指纹 %s" % (
                r.get("record_id"), r.get("parts"), r.get("time"),
                signature(index, r["code"])[:16].replace("\n", " ")))
        if do_div:
            print("\n-- 多样性挖掘（预算 %d 次评估）" % budget)
            print(diversify(index, budget=budget))
        doc = load()
        ms = _level(doc, index)["mechanisms"]
        print("库里机制 %d 种" % len(ms))
        for m in ms:
            print("  %-12s %3s 件 %9s tick  %s" % (m.get("label"), m.get("parts"),
                                                   m.get("time"), (m.get("code") or "")[:52]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
