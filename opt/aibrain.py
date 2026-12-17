"""AI 局面分析 + 提案层：让「理解关卡」这件事交给模型，而不是写死的算子。

分工：

* **AI 负责想**——读关卡规则、样本、下界算式、现有最优盘面的字符图，提出结构性的
  新机器（写一段 Canvas 程序交给 `opt/sandbox.py` 执行），或者指出「这台机器的
  病根在 X」让搜索算子去改。
* **仿真器负责判**——提案出来的机器必须过 `core.simulate` 才可能进记录库，
  AI 说它更好不算数。AI 只提议，真伪全由引擎裁决。

通道（`opt/brain.json`，不存在就退化到下一个）：

    {"backend": "http", "base": "https://.../v1", "model": "...", "key_env": "OPT_LLM_KEY"}
        进程内直接问模型（OpenAI 兼容 /chat/completions），全自动。
    {"backend": "bridge"}
        文件信箱：进程把请求写进 `opt/brain/inbox/`，等外面（对话里的主 Agent / 人）
        把方案放进 `opt/brain/outbox/<req_id>.json`。零依赖、零费用，但一轮一个来回。

请求/应答格式见 `context()` 与 `submit()` 的文档。
"""

import datetime
import json
import os
import urllib.request

from . import core, lessons, prover, sandbox

BRAIN_DIR = os.path.join(core.OPT_DIR, "brain")
INBOX = os.path.join(BRAIN_DIR, "inbox")
OUTBOX = os.path.join(BRAIN_DIR, "outbox")
STATE = os.path.join(BRAIN_DIR, "state.json")
CONFIG = os.path.join(core.OPT_DIR, "brain.json")

# 工具档位 → 可用元件（原版 PROTO/BASIC/WRITING/COLOR/FULL = -1/0/1/2/3）
def allowed_tiles(tools):
    out = ["c", "i"]
    if tools >= 0:
        out.append("p")            # 红蓝分支
    if tools >= 1:
        out += ["b", "r"]          # 红蓝打点器
    if tools >= 2:
        out += ["g", "y"]          # 绿黄打点器
    if tools >= 3:
        out.append("q")            # 绿黄分支
    return out


# 分支器命中方向：flip=0 时相对 facing 的偏移。由引擎实跑核对，见 check_pull_table()。
# 曾手写过两版都错（先写「b/g 都 +0」，后写「b/g 都 +1」）；g 与 y 是反的，别凭直觉写。
PULL_DIR = {"p": {"b": 1, "r": 3}, "q": {"g": 3, "y": 1}}
_TURN = {1: "右转90°", 3: "左转90°"}


def _branch_line(code, pair, name):
    s = "   ".join(f"{c} → +{PULL_DIR[code][c]}（{_TURN[PULL_DIR[code][c]]}）" for c in pair)
    return f"      {code}（{name}）：{s}"


def check_pull_table():
    """拿真实引擎复算 PULL_DIR，返回 (是否一致, 实测表)。文档与引擎从此不会漂移。"""
    import sys as _sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    impl = os.path.join(root, "impl", "python")
    if impl not in _sys.path:
        _sys.path.insert(0, impl)
    from manufactoria.tiles import Puller
    from manufactoria.engine import Bot

    got = {}
    for code, kind in (("p", "rb"), ("q", "gy")):
        got[code] = {}
        for c in PULL_DIR[code]:
            p = Puller(facing=0, flip=False)
            p.kind = kind
            bot = Bot(c)
            p.direct(bot)
            got[code][c] = bot.facing % 4
    return got == PULL_DIR, got


def _engine_src(*wanted):
    """从引擎源码里活取关键行（不是复述、不是复制副本），取不到就跳过该行。

    wanted 每项是 (文件相对路径, 用于定位的子串)。这样模型看到的是引擎原话，
    而散文和源码一旦分叉，--check-doc 会立刻报出来。
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = []
    for rel, needle in wanted:
        path = os.path.join(root, "impl", "python", "manufactoria", rel)
        try:
            with open(path, encoding="utf-8") as f:
                for raw in f:
                    if needle in raw:
                        line = raw.strip()
                        if line.startswith('"""'):
                            line = line.strip('"')
                        out.append(f"    {rel}: {line}")
                        break
        except OSError:
            continue
    return "\n".join(out)


TILE_DOC = """\
每个元件在程序里都是**一个字符**：
c = Conveyor（传送带，4 向）：把机器人推向 facing，记 1 tick
i = Bridge（桥，8 向）：横竖两条带子叠着，机器人按自己来向直穿，记 1 tick
b/r/g/y = Writer（打点器，4 向）：把该颜色写到纸带尾部，并把机器人推向 facing
p = B/R Branch（分支器，8 向）：读纸带头；是 b 或 r 就吃掉它并从对应箭头走，否则走 facing 直行（不吃）
q = G/Y Branch（分支器，8 向）：同上，读 g/y
  ⚠ 分支器只有 'p' 和 'q' 两个字符，**没有 'br' / 'gy' 这种写法**；打点器也只写单个字母。
  命中时的出口（facing 为「没命中时直行」的方向，0=L 1=U 2=R 3=D），flip=0 时：
""" + _branch_line("p", "br", "B/R") + "\n" + _branch_line("q", "gy", "G/Y") + """
      ⚠ 一个分支器里的两个颜色必然一右一左；g 与 y 的方向和 b 与 r 相反，别按字母分组猜。
      flip=True 时 +1 与 +3 互换（等价于再 +2）
      空纸带或颜色不属本分支 → 按 facing 直行（不消耗符号）；命中一定吃掉该符号

  引擎原文关键行（运行时活取自源码，是唯一权威；与你上面的表必然一致）：
""" + _engine_src(
    ("tiles.py", "GREY, BLUE, RED, YELLOW, GREEN"),
    ("tiles.py", "symbols = (BLUE, RED)"),
    ("tiles.py", "if got == GREY:"),
    ("tiles.py", "bot.facing = (got * 2 - 1"),
    ("engine.py", "命中返回颜色并吃掉"),
) + """
方向编码：0=左 1=上 2=右 3=下；程序里可以直接写 'L'/'U'/'R'/'D'
"""

PROGRAM_DOC = """\
程序里可用（沙箱只给这些，没有 import / 文件 / 网络）：

    cv = Canvas()                  # 已自动限定本关盘面范围
    cv.place(x, y, tile, facing)   # 放一个元件，facing 可写 0-3 或 'L','U','R','D'
    cv.line(x, y, facing, n)       # 从 (x,y) 沿 facing 铺 n 格传送带（含起点）
    cv.push(x, y, color, facing)   # 打点器，color 是 'b'/'r'/'g'/'y'
    cv.branch(x, y, kind, facing, flip=False)
    cv.bridge(x, y, 5)             # 桥，5 是「横竖直穿」的常用组合
    cv.paint(x, y, rows, legend=None)   # 用字符画铺：每格 2 字符 <元件><方向>
    cv.erase(x, y)
    emit(cv)                       # 交一台候选机器；可以多台，按顺序试
    # 也可以 emit("裸机器码")   或   用 output.append(cv) 交多台

坐标就是游戏坐标（机器码里的 x:y）。摆错位置、超范围会当场报错并在下一轮反馈给你。

仿真语义（和原版一致，写机器前先在心里跑一遍）：
1. 机器人在入口 (12, y0) 朝下，第一步落到 (12, y0+1)；只有走到出口 Destination 才算接受，
   撞到空格或越界就是拒绝。
2. 每落一格记 1 tick（分支器/打点器/桥也算 1 tick），时间成绩 = 所有被测串的 tick 总和。
3. 分支器命中会**吃掉**纸带头那个符号，之后纸带头指向下一个符号；没命中不吃。
4. 打点器把颜色写到纸带**尾部**，不影响还没读的头部。
5. 非输出关的接受**不要求**纸带读完；输出关要看写出的整条纸带。
"""

RESPONSE_DOC = """\
把答案写成 JSON 放到 outbox，文件名就是 req_id：

{
 "req_id": "<请求里的 req_id>",
 "idea": "一句话：这台机器的原理是什么，为什么比现有的少元件或快",
 "why_better": "具体到元件数/走法，指出省在哪",
 "programs": ["python 代码 1", "python 代码 2"],
 "search": {                       // 可选：你只想「动哪里」而不想画整台机器时用它
   "seed": "base_14_5",            // 从哪台机器起步：记录 id，或 "parts"/"time" 取库里最优
   "box": [3, 2, 4, 3],            // 只允许动这个矩形 [x, y, 宽, 高]；null = 整个盘面
   "ops": ["rotate", "move"],      // 允许的改动，见下
   "accept_if": "time",            // parts / time / both（both = 两项都不变差且至少一项变好）
   "rounds": 200,                  // 最多试多少步（还会被本关评估预算截断）
   "drift": 0.3                    // 允许「不比现在差但不前进」的平移步的比例，用来走出平台
 },
 "give_up": false,        // 实在想不出就置 true 并在 why 里说明卡在哪
 "lesson": {              // 每次都必须填：这次尝试到底让你学到了什么（见下）
   "cause": "一句话根因/要点",
   "evidence": "引用 verdict 里哪个数支持这句（必填，不许写可能/大概）",
   "tip": "下次遇到同类情况能照着做的一条规则",
   "retry": "下一步只改哪一处",
   "scope": "level",      // level = 只对这关成立；global = 换个关卡也成立
   "applies_to": [14],    // scope=global 时写它能用在哪些关（关卡序号 1 起），或 "*"
   "conflict": null       // 若与 lessons/avoid 中某条冲突，写 {"id":"L0007","why":"..."}
 }
}

search.ops 六种，语义就是本地搜索器的六个动作：
  "delete" 删掉挑中的那一格元件（最容易把路径弄断）
  "clear"  在框内挑一小块（1–3 格见方）整片删掉 —— 你说「这块是冗余」时用它
  "move"   把一格搬到相邻空格（朝向不变）
  "swap"   和一格交换内容（占位不变，连通性通常还在，比 move 温和）
  "rotate" 换朝向（分支器/桥有 8 向，其余 4 向）
  "retype" 换成同类另一件（c↔i、b↔r↔g↔y、p↔q）

search 与 programs 可以只给一个、也可以都给（先判 programs，再拿最好的那台做搜索起点）。
搜索的每一步都由引擎真仿真判定，你只提供邻域，不下结论。
"""


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _ensure_dirs():
    os.makedirs(INBOX, exist_ok=True)
    os.makedirs(OUTBOX, exist_ok=True)


def load_state():
    try:
        with open(STATE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(st):
    _ensure_dirs()
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def config():
    try:
        with open(CONFIG, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        cfg = {"backend": "bridge"}
    if os.environ.get("OPT_AI_MODEL"):          # 临时换模型试效果，不动 brain.json
        cfg["model"] = os.environ["OPT_AI_MODEL"]
    if os.environ.get("OPT_AI_THINK"):          # 1/0：开不开思考链
        cfg["think"] = os.environ["OPT_AI_THINK"] not in ("0", "false", "no", "")
    return cfg


# ---------------------------------------------------------------- 造上下文

def marginal_cost(index, code, strings, budget_s=3.0):
    """现机的**边际**成本：串每长一个符号多花几 tick（最小二乘斜率）。

    平均 tick/符号 会被短串的固定开销稀释，看不出「重扫了几遍」。斜率直接给遍数：
    斜率 ≈ 2 是一趟读完就写回（pull+writer 两 tick），≈6 是两趟，≥20 是反复整串重扫
    （算法级重写才有救）。返回 (slope, intercept, n) 或 None。
    """
    import time
    from manufactoria.engine import run as engine_run
    if not code:
        return None
    try:
        board = core.decode_solution(index, code)
    except Exception:                                   # noqa: BLE001  坏码就不算
        return None
    step = max(1, len(strings) // 16)
    pts = []
    t0 = time.time()
    for s in strings[::step]:
        if time.time() - t0 > budget_s:
            break
        try:
            _res, ticks, _out = engine_run(board, s)
        except Exception:                               # noqa: BLE001
            return None
        pts.append((len(s), ticks))
    if len(pts) < 4 or len({p[0] for p in pts}) < 2:
        return None
    n = len(pts)
    sx = sum(p[0] for p in pts)
    sy = sum(p[1] for p in pts)
    sxx = sum(p[0] ** 2 for p in pts)
    sxy = sum(p[0] * p[1] for p in pts)
    den = n * sxx - sx * sx
    if not den:
        return None
    b = (n * sxy - sx * sy) / den
    a = (sy - b * sx) / n
    return round(b, 2), round(a, 1), n


def context(index, doc, samples=10):
    """给 AI 的完整题面：规则、样本、下界、现最优盘面、DSL 文档。"""
    lv = core.level_of(index)
    x0, y0, x1, y1 = core.bom(index)
    parts_lb, time_lb, info = prover.lower_bounds(lv)
    from manufactoria.levels.malevolence import malevo_strings

    strings = malevo_strings(lv)
    picks = strings[:samples]
    if len(strings) > samples:
        picks += strings[-max(1, samples // 3):]
    rows = []
    for s in picks:
        out = lv.expected(s) if lv.is_output else ""
        rows.append({"tape": s, "want": "accept" if lv.verdict(s, True, out) else "reject",
                     "want_out": out})

    lv_doc = doc["levels"].get(lv.name) or {"records": []}
    recs = [r for r in lv_doc.get("records", []) if r.get("ok")]
    best_parts = min(recs, key=lambda r: (r["parts"] if r["parts"] is not None else 10 ** 9,
                                          r["time"] if r["time"] is not None else 10 ** 9)) if recs else None
    best_time = min(recs, key=lambda r: (r["time"] if r["time"] is not None else 10 ** 9,
                                         r["parts"] if r["parts"] is not None else 10 ** 9)) if recs else None

    def brief(rec):
        if not rec:
            return None
        cells = core.decode_code(rec["code"]) if rec.get("code") else {}
        return {"record_id": rec.get("record_id"), "parts": rec.get("parts"),
                "time": rec.get("time"), "tags": rec.get("tags") or [],
                "ascii": sandbox.render_ascii(cells, x0, y0, x1, y1) if cells else ""}

    hist = []
    seen = set()
    for rec in recs:
        key = (rec["parts"], rec["time"])
        if key in seen or not rec.get("code"):
            continue
        seen.add(key)
        hist.append(brief(rec))
        if len(hist) >= 4:
            break

    st = load_state().get(lv.name) or {}

    # 「还有没有空间」的真实标尺：现机每个符号平均花几 tick。
    # bounds.time 是走廊下界（每串只算一趟入口到出口），对输出/栈类严重低估，
    # 拿它判断空间会得出「还差 20 倍」的假象；反过来 tick/符号 说明现机到底重读了几遍。
    n_sym = sum(len(s) for s in strings)
    cur_time = (best_time or {}).get("time")
    tp_sym = round(cur_time / n_sym, 2) if (cur_time and n_sym) else None
    mc = marginal_cost(index, (best_time or {}).get("code") or "", strings)
    slope, intercept, mc_n = mc if mc else (None, None, 0)
    return {
        "req_id": "%s_lvl%02d_%s" % (_now().replace("-", "").replace(":", ""),
                                     index + 1, core.slug(lv.name)[:16]),
        "created": _now(),
        "level_index": index,
        "level_name": lv.name,
        "dim": lv.dim,
        "board": {"x0": x0, "y0": y0, "x1": x1, "y1": y1,
                  "entrance": [12, y0], "exit": [12, y1],
                  "entrance_dir": "D（从入口格往下走）"},
        "rule": lv.desc,
        "is_output_level": lv.is_output,
        "tests_fixed": list(lv.tests)[:8],
        "malevolence": {"strings": len(strings), "max_len": lv.mal_len,
                        "mode": lv.malevo, "binary": lv.binary},
        "samples": rows,
        "tools": lv.tools,
        "allowed_tiles": allowed_tiles(lv.tools),
        "bounds": {"parts": parts_lb, "time": time_lb, "why": info,
                   "kind": "严格证明（floorproof）：穷举证明过的数会压过计数规则；"
                           "没被证明不代表还能更优，只代表证不出来"},
        "current": {"best_parts": brief(best_parts), "best_time": brief(best_time)},
        "history": hist,
        "last_attempt": st.get("last_attempt"),
        "lessons": lessons.pick(index),
        "carry_over": lessons.take_pending(index),
        "metrics": "parts = 元件个数（含打点器/分支器，不含出入口）；"
                   "time = MALEVOLENCE 全串总 tick，越小越快",
        "cost": {"symbols": n_sym, "tick_per_symbol": tp_sym,
                 "one_tick_floor": n_sym,
                 "marginal_tick_per_symbol": slope,
                 "fixed_overhead": intercept,
                 "marginal_samples": mc_n,
                 "read": "tick_per_symbol = 现机每符号平均 tick（time ÷ 全串符号总数，1 tick/格 口径）。"
                         "每个符号最少要被一个分支器吃一次 = 1 tick，所以 1 是真正的天花板。"
                         "≤3 说明每个符号只被碰一两次，已饱和；5-10 还有一趟量级可抢；"
                         "≥20 说明在一次判定里反复整串重扫，只有算法级重写才有收益。"
                         "marginal_tick_per_symbol 是斜率（串长每 +1 多花几 tick），比平均值尖："
                         "≈2 是一趟读完就写回；≈4-6 是两趟；≥15 必然是反复重扫整串。"
                         "fixed_overhead 是每串固定开销（回到串头/出串的过路费），斜率低、截距高时"
                         "该去压过路费而不是重写算法。"
                         "别用 bounds.time 判断空间：那是走廊下界，对输出/栈类低估一个数量级。"},
        "tile_doc": TILE_DOC,
        "program_doc": PROGRAM_DOC,
        "response_doc": RESPONSE_DOC,
    }


# ---------------------------------------------------------------- 信箱

def request_path(req_id):
    return os.path.join(INBOX, "%s.json" % req_id)


def offer(ctx, log=print):
    """把请求写进 inbox（同关只留最新一份）。"""
    _ensure_dirs()
    name = core.slug(ctx["level_name"])
    # 同一关只留最新一份，别让 AI 读到串行的旧请求。
    # 文件名是 <时间戳>_lvlNN_<slug>.json，所以按 "lvlNN_" 认关（NN 补零后不会串到别的关）。
    tag = "lvl%02d_" % (ctx["level_index"] + 1)
    for old in os.listdir(INBOX):
        if tag in old or ("_%s_" % name) in old:
            try:
                os.remove(os.path.join(INBOX, old))
            except OSError:
                pass
    path = request_path(ctx["req_id"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(ctx, f, ensure_ascii=False, indent=1)
    log("  [ai] 已写出提案请求：%s" % os.path.relpath(path, core.ROOT))
    return path


def pending(index=None):
    """outbox 里还没被消费的应答。"""
    _ensure_dirs()
    out = []
    for name in sorted(os.listdir(OUTBOX)):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(OUTBOX, name), "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        if index is not None and data.get("level_index") not in (None, index):
            continue
        data["_path"] = os.path.join(OUTBOX, name)
        out.append(data)
    return out


def submit(payload):
    """把 AI 的方案写进 outbox（供 search 消费）。"""
    _ensure_dirs()
    payload = dict(payload)
    rid = payload.get("req_id") or "reply_%s" % _now().replace(":", "")
    payload["req_id"] = rid
    payload["submitted"] = _now()
    path = request_path(rid).replace(os.sep + "inbox" + os.sep, os.sep + "outbox" + os.sep)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    return path


def consume(payload, note=""):
    """答应用完就挪走，留一份归档说明它被吃过。"""
    path = payload.get("_path")
    if not path or not os.path.exists(path):
        return
    arch = os.path.join(BRAIN_DIR, "archive")
    os.makedirs(arch, exist_ok=True)
    payload = {k: v for k, v in payload.items() if k != "_path"}
    payload["consumed"] = _now()
    payload["result"] = note
    with open(os.path.join(arch, os.path.basename(path)), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    try:
        os.remove(path)
    except OSError:
        pass


# ---------------------------------------------------------------- 后端：http

def _ollama_chat(messages, cfg, log=print, tag=""):
    """本地 Ollama（/api/chat 原生口）：能设 num_ctx / num_predict / format=json。

    OpenAI 兼容口设不了 num_ctx（默认 4096，题面会被截断），所以走原生口。
    """
    base = cfg.get("base", "http://127.0.0.1:11434").rstrip("/")
    body = {
        "model": cfg.get("model", ""),
        "messages": messages,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": cfg.get("temperature", 0.6),
            "top_p": cfg.get("top_p", 0.9),
            "num_ctx": int(cfg.get("num_ctx", 8192)),
            "num_predict": int(cfg.get("num_predict", 1200)),
        },
        "keep_alive": cfg.get("keep_alive", "30m"),
    }
    if cfg.get("think") is not None:
        body["think"] = bool(cfg["think"])
    req = urllib.request.Request(
        base + "/api/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=cfg.get("timeout", 900)) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    msg = data.get("message") or {}
    text = msg.get("content") or ""
    try:
        tps = data["eval_count"] / (data["eval_duration"] / 1e9)
        log("  [ai] %s%s：prompt %s tok / 出 %s tok @ %.1f tok/s（%.0fs，停因 %s）"
            % (cfg.get("model", "?"), tag, data.get("prompt_eval_count", "?"),
               data.get("eval_count", "?"), tps,
               (data.get("total_duration") or 0) / 1e9,
               data.get("done_reason", "?")))
    except (KeyError, TypeError, ZeroDivisionError):
        pass
    out = _parse_json(text)
    if out is None:                       # 解析不了就留原文，方便看它到底写了什么
        raw_dir = os.path.join(BRAIN_DIR, "raw")
        os.makedirs(raw_dir, exist_ok=True)
        path = os.path.join(raw_dir, "%s%s.txt" % (_now().replace(":", ""), tag))
        with open(path, "w", encoding="utf-8") as f:
            f.write(text or "")
        log("  [ai] 解析失败，原文存 %s（%d 字）"
            % (os.path.relpath(path, core.ROOT), len(text or "")))
    return out


def _ollama_ask(ctx, cfg, log=print):
    return _ollama_chat([{"role": "user", "content": _prompt(ctx)}], cfg, log=log)


def default_turns():
    """改良轮数：bridge 靠阻塞等回信，默认给 3 轮；ollama 慢，默认 1 轮。"""
    return 3 if config().get("backend") != "ollama" else 1


def refine_bridge(index, doc, prev, feedback, log=print, timeout=None):
    """bridge 模式的「立即回给 AI 改」：把判死原因再写一份请求，然后原地等回信。

    信箱本来是异步的（写完等下一轮），要「立即」只能阻塞轮询：写 inbox →
    等 outbox 出现同名 req_id。没人回就超时返回 None，请求留在 inbox 下轮还能答。
    连续几次没人回就不再白等（冷却 6 小时后重试一次），免得白占每轮的时间。
    """
    import time

    cfg = config()
    if timeout is None:
        timeout = float(cfg.get("bridge_refine_wait", 60))

    st = load_state()
    miss = st.get("_bridge_refine") or {}
    misses = int(miss.get("misses") or 0)
    if misses >= 2 and (time.time() - float(miss.get("last_ts") or 0)) < 6 * 3600:
        log("  [ai] 最近 %d 次改良请求都没人回信，本轮不再等待" % misses)
        return None
    if misses >= 2:
        misses = 0                              # 冷却够了，再试一次

    ctx = context(index, doc)
    turn = int(prev.get("turn") or 0) + 1
    ctx["refine"] = {
        "turn": turn,
        "note": "这不是新任务，是上一版被判死后的改良请求：只改必要的地方，programs 必须是完整程序",
        "your_previous": {k: prev.get(k) for k in
                          ("idea", "why_better", "programs", "search", "give_up")},
        "verdict": feedback,
        "reply_at": "opt/brain/outbox/<req_id>.json，req_id 就是本请求的 req_id",
    }
    ctx["response_doc"] = RESPONSE_DOC + (
        "\n这一封是**改良请求**：按 refine.verdict 里的逐条事实改（`gap` 是离纪录还差多少，"
        "`programs[].fail_kind` 是失败归类，`samples` 是抽检的失败串），turn 已经是 %d；"
        "lesson 必须回答「上一版为什么不行」，并在 retry 里写清这次只改哪一处；"
        "改不动就 give_up=true 并在 reason 里写卡点。\n" % turn)
    offer(ctx, log=log)
    rid = ctx["req_id"]
    reply = os.path.join(OUTBOX, "%s.json" % rid)
    log("  [ai] 改良请求已发出（turn %d），等回信最多 %.0fs：%s"
        % (turn, timeout, os.path.relpath(request_path(rid), core.ROOT)))

    deadline = time.time() + max(0.0, timeout)
    while time.time() < deadline:
        if os.path.exists(reply):
            try:
                with open(reply, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                data = None
            if data is not None:
                data["_path"] = reply
                data["backend"] = "bridge-refine"
                data["level_index"] = index
                data["turn"] = turn
                st["_bridge_refine"] = {"misses": 0, "last_ts": time.time(), "last": _now()}
                save_state(st)
                log("  [ai] 收到改良版（turn %d）：%s"
                    % (turn, (data.get("idea") or "")[:60]))
                return data
        time.sleep(2)

    st["_bridge_refine"] = {"misses": misses + 1, "last_ts": time.time(), "last": _now()}
    save_state(st)
    log("  [ai] %.0fs 没等到回信；请求留在 inbox，下轮可以接着答" % timeout)
    return None


def refine(index, doc, prev, feedback, num_predict=None, log=print, timeout=None):
    """带上一版被引擎判死的原话，让 AI 自己改——这才是「agent 迭代」而不是一锤子。

    feedback 是 `opt/search.py` 拼好的验证结论（哪台机器、几元件、卡在哪条串）。
    ollama 后端起一个多轮对话；bridge 模式写新请求并阻塞等回信（refine_bridge）。
    """
    cfg = config()
    if cfg.get("backend") != "ollama":
        return refine_bridge(index, doc, prev, feedback, log=log, timeout=timeout)
    if num_predict:
        cfg = dict(cfg, num_predict=num_predict)
    ctx = context(index, doc)
    keep = {k: prev.get(k) for k in ("idea", "why_better", "programs", "search", "give_up")}
    messages = [
        {"role": "user", "content": _prompt(ctx)},
        {"role": "assistant", "content": json.dumps(keep, ensure_ascii=False)},
        {"role": "user", "content": _feedback_prompt(feedback)},
    ]
    data = _ollama_chat(messages, cfg, log=log, tag="·修%02d" % (int(prev.get("turn") or 0) + 1))
    if data:
        data["level_index"] = index
        data["backend"] = "ollama-refine"
        data["turn"] = int(prev.get("turn") or 0) + 1
    return data


def _feedback_prompt(feedback):
    return (
        "上一版被仿真器判死了。引擎给的客观事实：\n"
        + json.dumps(feedback, ensure_ascii=False, indent=1) + "\n\n"
        "请针对失败原因改：\n"
        "1. 只改必要的地方，别把能走通的部分重写；programs 必须是**完整**程序（不是补丁）。\n"
        "2. 卡在某条固定测试/反例上，就把那条串的走法在脑子里跑一遍：从入口 (12, y0) 向下进，"
        "分支器读纸带头决定方向、打点器往纸带尾部写，被吃掉的符号决定了后面的走向。\n"
        "3. 不要重复同一台机器的同一处错（第一版已经证明那样不行）。\n"
        "4. lesson 必须填：cause 写根因、evidence 引用上面哪个数、tip 写成下次能照做的规则。\n"
        "5. 实在改不出来就 give_up=true，并在 idea 里写清卡点。\n\n"
        "输出格式同前：一个 JSON 对象（req_id / idea / why_better / programs / give_up / lesson），"
        "不要解释文字。"
    )


def _http_ask(ctx, cfg):
    key = os.environ.get(cfg.get("key_env", "OPT_LLM_KEY"), "")
    base = cfg.get("base", "").rstrip("/")
    if not base:
        return None
    prompt = _prompt(ctx)
    body = {
        "model": cfg.get("model", ""),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": cfg.get("temperature", 0.7),
    }
    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key},
    )
    with urllib.request.urlopen(req, timeout=cfg.get("timeout", 120)) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = data["choices"][0]["message"]["content"]
    return _parse_json(text)


def _prompt(ctx):
    return (
        "你是 Manufactoria 的解法设计师。下面是一关的完整题面（JSON）：规则 rule、"
        "样本 samples（tape 纸带 → want 该接受还是拒绝）、可用元件 allowed_tiles、"
        "当前最优机器的字符图 current/history、成绩指标 metrics、以及画盘面的 DSL 说明 "
        "program_doc 和元件说明 tile_doc。\n\n"
        "你的任务：想出一台**结构上不同**的新机器——元件更少（parts 更小），"
        "或者总 tick 更小（time 更小）。不要只是照抄 current 的字符图，要从规则重新推结构。\n\n"
        "硬性要求：\n"
        "1. 只输出一个 JSON 对象，不要解释文字，不要 markdown 代码块。字段严格按 response_doc："
        "req_id / idea / why_better / programs / search / give_up。\n"
        "2. programs 是 Python 源码字符串数组，每段用 Canvas() 铺盘面，最后必须 emit(cv)。"
        "禁止 import、禁止读写文件、禁止 for 循环以外的复杂语法（循环可以用，方便铺格子）。\n"
        "3. 坐标必须在 board 给的范围内；出入口格不能放元件；机器人从入口格 (12, y0) "
        "向下进入 (12, y0+1)。\n"
        "4. 每个候选都必须能把 samples 里所有样本判对（该接受接受、该拒绝拒绝）；"
        "输出关还要写对 want_out。\n"
        "5. 想不出就 give_up=true，并在 idea 里写明卡在哪——不要硬编一个跑不通的机器。\n"
        "6. 如果你画不出整台机器，但能看出「现有最优的哪一块多余/绕路」，就只填 search："
        "给出种子、要动的矩形、可做的改动和接受准则（此时 programs 留空，give_up=false）。"
        "这比硬编一台跑不通的机器有用得多。\n"
        "7. lessons / avoid 是前几轮实跑确认下来的经验，不是背景资料：动手前逐条核对，"
        "方案若踩到 avoid 里的某一条就是在重犯旧错；若你认为某条经验在本关不成立，"
        "在 lesson.conflict 里写它的 id 和理由，不要默默无视。\n"
        "8. 每次都必须填 lesson：成功就说清「省在哪、能不能推广到别的关」，"
        "失败就说清「根因属于哪一类、证据是 verdict 里哪个数、下次照做什么」。"
        "evidence 必须引用具体数字（哪条串、几 tick、差几个元件），写「可能/大概」等于没写。\n\n"
        "programs 里一段典型写法：\n"
        'cv = Canvas()\\n'
        'cv.line(12, 2, "D", 4)\\n'
        'cv.branch(12, 6, "p", "D")\\n'
        'cv.push(11, 6, "b", "L")\\n'
        'cv.line(12, 6, "D", 1)\\n'
        'emit(cv)\\n\n'
        "题面：\n" + json.dumps(ctx, ensure_ascii=False, indent=1)
    )


def _parse_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    i, j = text.find("{"), text.rfind("}")
    if i < 0 or j <= i:
        return None
    try:
        return json.loads(text[i:j + 1])
    except ValueError:
        return None


# ---------------------------------------------------------------- 后端：总入口

def ask(index, doc, log=print):
    """拿这一关的 AI 方案：先看 outbox，再看 http/ollama 后端，都没有就写请求等回信。"""
    cfg = config()
    for item in pending(index):
        item["backend"] = "bridge"
        return item
    backend = cfg.get("backend")
    if backend in ("http", "ollama"):
        use = ("ollama", _ollama_ask) if backend == "ollama" else ("http", _http_ask)
        tag, fn = use
        ctx = context(index, doc)
        try:
            data = fn(ctx, cfg, log=log) if tag == "ollama" else fn(ctx, cfg)
        except Exception as exc:                 # noqa: BLE001  后端挂了就退回信箱
            log("  [ai] %s 后端失败（%s），这一关先留请求" % (tag, exc))
            data = None
        if data:
            data["level_index"] = index
            data["backend"] = tag
            submit(data)
            for item in pending(index):
                item["backend"] = tag
                return item
        else:
            log("  [ai] %s 后端没给出可解析的 JSON" % tag)
    ctx = context(index, doc)
    offer(ctx, log=log)
    return None


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="看/写 AI 提案请求")
    ap.add_argument("--request", type=int, default=None, help="输出某关的题面（0 起）")
    ap.add_argument("--ask", type=int, default=None, help="直接问后端拿某关方案（0 起）")
    ap.add_argument("--all", action="store_true", help="给所有关卡写请求")
    ap.add_argument("--show", action="store_true", help="只打印，不写文件")
    ap.add_argument("--check-doc", action="store_true", help="用引擎复算分支器方向表，校验 TILE_DOC 未漂移")
    a = ap.parse_args()
    if a.check_doc:
        ok, got = check_pull_table()
        print(("一致" if ok else "**不一致**") + "：实测 " + json.dumps(got, ensure_ascii=False))
        raise SystemExit(0 if ok else 1)
    from . import records
    d = records.load()
    if a.ask is not None:
        plan = ask(a.ask, d, log=print)
        print(json.dumps(plan or {"plan": None}, ensure_ascii=False, indent=1))
        raise SystemExit(0)
    targets = [a.request] if a.request is not None else (
        [lv.index for lv in core.LEVELS] if a.all else [])
    for idx in targets:
        ctx = context(idx, d)
        if a.show:
            print(json.dumps(ctx, ensure_ascii=False, indent=1))
        else:
            offer(ctx, log=print)
