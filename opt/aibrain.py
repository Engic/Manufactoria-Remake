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

from . import core, prover, sandbox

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


TILE_DOC = """\
每个元件在程序里都是**一个字符**：
c = Conveyor（传送带，4 向）：把机器人推向 facing，记 1 tick
i = Bridge（桥，8 向）：横竖两条带子叠着，机器人按自己来向直穿，记 1 tick
b/r/g/y = Writer（打点器，4 向）：把该颜色写到纸带尾部，并把机器人推向 facing
p = B/R Branch（分支器，8 向）：读纸带头；是 b 或 r 就吃掉它并从对应箭头走，否则走 facing 直行（不吃）
q = G/Y Branch（分支器，8 向）：同上，读 g/y
  ⚠ 分支器只有 'p' 和 'q' 两个字符，**没有 'br' / 'gy' 这种写法**；打点器也只写单个字母。
  命中时的出口（facing 为「没命中时直行」的方向，0=L 1=U 2=R 3=D）：
      b 或 g  → (facing + 1) % 4      即**右转 90°**
      r 或 y  → (facing + 3) % 4      即**左转 90°**
      flip=True 再额外 + 2           即掉头
      空纸带或颜色不属本分支 → 按 facing 直行（不消耗符号）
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
 "give_up": false        // 实在想不出就置 true 并在 why 里说明卡在哪
}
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
        "metrics": "parts = 元件个数（含打点器/分支器，不含出入口）；"
                   "time = MALEVOLENCE 全串总 tick，越小越快",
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
    for old in os.listdir(INBOX):                 # 同一关旧请求清掉，别让 AI 读串行
        if old.startswith("lvl%02d_" % (ctx["level_index"] + 1)) or ("_%s_" % name) in old:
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


def refine(index, doc, prev, feedback, num_predict=None, log=print):
    """带上一版被引擎判死的原话，让模型自己改——这才是「agent 迭代」而不是一锤子。

    feedback 是 `opt/search.py` 拼好的验证结论（哪台机器、几元件、卡在哪条串）。
    """
    cfg = config()
    if cfg.get("backend") != "ollama":
        return None
    if num_predict:
        cfg = dict(cfg, num_predict=num_predict)
    ctx = context(index, doc)
    keep = {k: prev.get(k) for k in ("idea", "why_better", "programs", "give_up")}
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
        "上一版被仿真器判死了。逐条验证结果：\n" + json.dumps(feedback, ensure_ascii=False, indent=1) + "\n\n"
        "请针对失败原因改：\n"
        "1. 只改必要的地方，别把能走通的部分重写；programs 必须是**完整**程序（不是补丁）。\n"
        "2. 卡在某条固定测试/反例上，就把那条串的走法在脑子里跑一遍：从入口 (12, y0) 向下进，"
        "分支器读纸带头决定方向、打点器往纸带尾部写，被吃掉的符号决定了后面的走向。\n"
        "3. 不要重复同一台机器的同一处错（第一版已经证明那样不行）。\n"
        "4. 实在改不出来就 give_up=true，并在 idea 里写清卡点。\n\n"
        "输出格式同前：一个 JSON 对象（req_id / idea / why_better / programs / give_up），不要解释文字。"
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
        "req_id / idea / why_better / programs / give_up。\n"
        "2. programs 是 Python 源码字符串数组，每段用 Canvas() 铺盘面，最后必须 emit(cv)。"
        "禁止 import、禁止读写文件、禁止 for 循环以外的复杂语法（循环可以用，方便铺格子）。\n"
        "3. 坐标必须在 board 给的范围内；出入口格不能放元件；机器人从入口格 (12, y0) "
        "向下进入 (12, y0+1)。\n"
        "4. 每个候选都必须能把 samples 里所有样本判对（该接受接受、该拒绝拒绝）；"
        "输出关还要写对 want_out。\n"
        "5. 想不出就 give_up=true，并在 idea 里写明卡在哪——不要硬编一个跑不通的机器。\n\n"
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
    a = ap.parse_args()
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
