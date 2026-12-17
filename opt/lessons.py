"""经验库：把每次「AI 提案 → 引擎实跑」的结果变成下一轮能直接用的规则。

为什么要有它：原来 aibrain 只把「判死原因」一行字回给模型（state.json 里只留 6 条
tries），模型每次都在从零猜，同一类错（分支器多吃一个符号、机器在某串上超时）
会一轮一轮重犯。

三段式：

1. **verdict**——引擎给的客观事实：谁、几元件、几 tick、卡在哪条串、离纪录差多少、
   打磨后还剩几个。只给数字，不给形容词，模型没法含糊。
2. **lesson**——要求模型对着 verdict 回答固定几问（成功问「省在哪、能不能推广」，
   失败问「根因哪一类、证据是哪个数、下次照做什么」），落成 {cause, tip, retry}。
   evidence 必填，逼它引用 verdict 里的具体数字，挡掉「可能/大概」这类空话。
3. **注入**——下次写题面时按「本关 → 已验证可迁移 → 未验证可迁移」挑几条塞回去，
   同时记 used/helped/hurt，救不了场的经验自动降权淘汰。

引擎自己也会写经验（source="engine"）：bridge 模式没人回信时，零采纳的邻域、
删不动的 trim、反复出现的失败类型，这些事实照样沉淀，不依赖模型配合。
"""

import datetime
import json
import os
import re

from . import core

BRAIN_DIR = os.path.join(core.OPT_DIR, "brain")
LESSONS = os.path.join(BRAIN_DIR, "lessons.jsonl")
MD = os.path.join(BRAIN_DIR, "lessons.md")
PENDING = os.path.join(BRAIN_DIR, "reflect_pending.json")
MAX_KEEP = 400

FAIL_KIND_CN = {
    "compile": "程序在沙箱里跑不起来",
    "parse": "机器码本身解析失败",
    "timeout": "某条串上超时（走不完，多半是分支器没命中、原地打转）",
    "wrong_accept": "该接受的串被拒绝（路断了或判错）",
    "wrong_reject": "该拒绝的串被接受（缺判断/该拒的走了出口）",
    "wrong_both": "既误拒又误接（判断逻辑本身就不对）",
    "wrong_output": "输出关写错纸带",
    "over": "通关了但比现有纪录差",
    "unknown": "被判死（原因未分类）",
}

RESULT_CN = {"record": "破纪录", "passed_no_record": "通了但没破纪录", "failed": "全部被判死"}


# ---------------------------------------------------------------- 基础读写

def _now():
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _norm(s, n=40):
    return re.sub(r"\s+", "", str(s or ""))[:n]


def _ensure():
    os.makedirs(BRAIN_DIR, exist_ok=True)


def load():
    try:
        with open(LESSONS, "r", encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except (OSError, ValueError):
        return []


def _write_all(items):
    _ensure()
    keep = items
    if len(items) > MAX_KEEP:                      # 只留能打的，别让库无限长
        ranked = sorted(items, key=_score, reverse=True)[:MAX_KEEP - 40]
        keep = [e for e in items if e.get("helped", 0) > 0]
        for e in ranked:
            if len(keep) >= MAX_KEEP:
                break
            if e not in keep:
                keep.append(e)
    tmp = LESSONS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for e in keep:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    os.replace(tmp, LESSONS)


def _score(e):
    return (e.get("helped", 0) * 3 - e.get("hurt", 0) * 2
            + min(e.get("hits", 1), 3) * 0.5 - e.get("used", 0) * 0.15)


def add(level_index, level_name, outcome, cause="", tip="", evidence="", retry="",
        scope="level", applies_to=None, source="ai", fail_kind="", verdict=None):
    """落一条经验。同关同因同建议视为同一条（hits+1），不重复堆。"""
    items = load()
    key = (_norm(cause), _norm(tip, 60))
    for e in items:
        if (e.get("level_index") == level_index and e.get("outcome") == outcome
                and (_norm(e.get("cause")), _norm(e.get("tip"), 60)) == key):
            e["hits"] = int(e.get("hits", 1)) + 1
            e["ts"] = _now()
            if verdict:
                e["verdict"] = _digest(verdict)
            _write_all(items)
            return e
    entry = {
        "id": "L%04d" % (len(items) + 1),
        "ts": _now(),
        "level_index": level_index,
        "level_name": level_name,
        "outcome": outcome,
        "scope": "global" if scope == "global" else "level",
        "applies_to": list(applies_to or ([level_index] if scope != "global" else ["*"])),
        "cause": str(cause or "")[:200],
        "tip": str(tip or "")[:240],
        "evidence": str(evidence or "")[:240],
        "retry": str(retry or "")[:240],
        "fail_kind": fail_kind,
        "source": source,
        "verdict": _digest(verdict) if verdict else {},
        "hits": 1, "used": 0, "helped": 0, "hurt": 0,
    }
    items.append(entry)
    _write_all(items)
    return entry


def _digest(verdict):
    """存进库的 verdict 只留最关键的几个数，别把整份题面糊进去。"""
    if not verdict:
        return {}
    return {"result": verdict.get("result"), "turn": verdict.get("turn"),
            "target": verdict.get("target"), "you_best": verdict.get("you_best"),
            "gap": verdict.get("gap"),
            "fails": [{"n": p.get("n"), "kind": p.get("fail_kind"), "why": (p.get("why") or "")[:90]}
                      for p in verdict.get("programs") or [] if p.get("status") != "ok"][:4]}


# ---------------------------------------------------------------- 失败归类

def classify(res, level=None):
    """把 core.simulate 的一行 why 归到可统计的类型（判错分不清该接受/该拒绝时看 enigma）。"""
    why = (res or {}).get("why") or ""
    if "解析失败" in why:
        return "parse"
    if "超时" in why:
        return "timeout"
    if (res or {}).get("ok"):
        return "over"
    enigma = (res or {}).get("enigma")
    if level is not None and enigma:
        try:
            want = bool(level.verdict(enigma, True,
                                      level.expected(enigma) if level.is_output else ""))
        except Exception:                      # noqa: BLE001  判不出来就算了
            return "unknown"
        if want and level.is_output and why:
            return "wrong_accept"
        return "wrong_accept" if want else "wrong_reject"
    return "wrong_reject" if "反例" in why else "unknown"


# ---------------------------------------------------------------- 检索与注入

_LAST = {}                                     # index -> 本轮注入过的 id（用于记 used）

# 这些 fail_kind 的意思是「局部算子已经证明无效，只有换算法才有救」。
# priority 用它们决定这关还值不值得派 trim/compress/mutate/structural 的预算。
ALGO_KINDS = ("algo_rewrite_needed",)


def mode_of(index):
    """这一关下一步该走哪条路：('local', 原因) 正常搜索；('ai_only', 原因) 只等算法级提案。

    判据只看该关**最新**一条经验：结论会过时（写了更好的机器、或发现局部还有抓手），
    后来的经验自然覆盖前面的。全局经验（level_index=-1 / applies_to 含 '*'）不参与，
    那是给所有关看的通则，不该决定单关的命运。
    """
    mine = [e for e in load() if e.get("level_index") == index]
    if not mine:
        return "local", ""
    best = mine[0]                                  # 文件里旧→新；同秒写入时后者要能覆盖前者
    for e in mine[1:]:
        if str(e.get("ts") or "") >= str(best.get("ts") or ""):
            best = e
    if best.get("fail_kind") in ALGO_KINDS:
        return "ai_only", (best.get("tip") or best.get("cause") or "")[:120]
    return "local", ""


def pick(index, limit=6, avoid_limit=4):
    """给这一关挑经验：本关最多 4 条，可迁移的最多各 2 条，另附「别再犯」清单。"""
    items = load()
    items = [e for e in items if not (e.get("hurt", 0) >= 3 and e.get("helped", 0) == 0)]
    mine = sorted([e for e in items if e.get("level_index") == index],
                  key=lambda e: (_score(e), e.get("ts", "")), reverse=True)[:4]
    glob = [e for e in items
            if e.get("scope") == "global" and e.get("level_index") != index
            and (index in (e.get("applies_to") or []) or "*" in (e.get("applies_to") or []))]
    glob.sort(key=lambda e: (_score(e), e.get("ts", "")), reverse=True)
    transfer = [e for e in glob if e.get("helped", 0) > 0][:2]
    guess = [e for e in glob if e.get("helped", 0) == 0][:2 - len(transfer)] if len(transfer) < 2 else []
    chosen = (mine + transfer + guess)[:limit]

    def brief(e, tag):
        return {"id": e["id"], "来自": "%s lvl%d %s" % (tag, e["level_index"] + 1, e["level_name"]),
                "结论": (e.get("cause") or "")[:110],
                "建议": (e.get("tip") or "")[:130],
                "见过": e.get("hits", 1), "被用过": e.get("used", 0)}

    out = {
        "lessons": [brief(e, "本关" if e in mine else "迁移") for e in chosen],
        "avoid": [{"id": e["id"], "别再这样": (e.get("cause") or "")[:110],
                   "换成": (e.get("tip") or "")[:110]}
                  for e in sorted([x for x in items if x.get("level_index") == index
                                   and x.get("outcome") == "failed"],
                                  key=lambda e: e.get("ts", ""), reverse=True)[:avoid_limit]],
        "用法": "先逐条核对：你的方案是否踩到 avoid？若某条建议与你的想法冲突，"
                "就在 lesson.conflict 里写它的 id 和理由，别默默无视。",
    }
    _LAST[index] = [e["id"] for e in chosen]
    return out


def take_pending(index):
    """上一轮成功但还没来得及问「能不能推广」的那次，读出来随题面一起发。

    挂过 7 天还没人回答就扔掉，别让一个旧问题永远跟着题面跑。
    """
    try:
        with open(PENDING, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    item = (data.get(str(index)) or None)
    if not item:
        return None
    try:
        when = datetime.datetime.strptime(item.get("when", ""), "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return item
    if (datetime.datetime.now() - when).days > 7:
        clear_pending(index)
        return None
    return item


def set_pending(index, level_name, verdict, hint=""):
    try:
        with open(PENDING, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    data[str(index)] = {"level": level_name, "when": _now(), "hint": (hint or "")[:200],
                        "verdict": _digest(verdict)}
    _ensure()
    with open(PENDING, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def clear_pending(index):
    try:
        with open(PENDING, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    if data.pop(str(index), None) is not None:
        with open(PENDING, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)


def note_use(index):
    ids = _LAST.get(index) or []
    if not ids:
        return []
    items = load()
    for e in items:
        if e["id"] in ids:
            e["used"] = int(e.get("used", 0)) + 1
    _write_all(items)
    return ids


def note_result(ids, outcome):
    """破纪录算这些经验帮上了；全判死算它们没起作用（一条最多记一次，别刷分）。"""
    if not ids:
        return
    items = load()
    for e in items:
        if e["id"] in ids:
            if outcome == "record":
                e["helped"] = int(e.get("helped", 0)) + 1
            elif outcome == "failed":
                e["hurt"] = int(e.get("hurt", 0)) + 1
    _write_all(items)


def kind_from_samples(samples):
    """快筛阶段就判死时（还没跑全量串），用抽检结果把失败归类补准。"""
    acc = [s for s in (samples or []) if s.get("应当") == "接受" and s.get("实际") == "拒绝"]
    rej = [s for s in (samples or []) if s.get("应当") == "拒绝" and s.get("实际") == "接受"]
    if acc and rej:
        return "wrong_both"
    if acc:
        return "wrong_accept"
    if rej:
        return "wrong_reject"
    return ""


# ---------------------------------------------------------------- 反馈拼装

def reflect_questions(result):
    """固定几问，成功失败各一套。问的是「能落到下一轮的判断」，不是感想。"""
    base = [
        "你的方案与 lessons/avoid 里哪几条相关？踩到了哪条（写 id），或哪条在本关不成立（写进 lesson.conflict）？",
        "lesson.evidence 必须引用 verdict 里的具体数字（哪条串、几 tick、差几个元件/几个格），"
        "判断不了就写「无法判断」，不要写可能/大概。",
    ]
    if result == "failed":
        return [
            "根因属于哪一类：结构不成立 / 分支器出口或朝向错 / 吃符号时序错 / 有冗余但没删对 / 邻域猜错？"
            "对照 programs[].fail_kind 和 samples。",
            "这个失败是「这台机器特有」还是「这类关卡都会犯」？后者请 scope=global 并写 applies_to。",
            "retry 只写下一步改哪一处（一处，不要重画整台）。",
        ] + base
    return [
        "省在哪：是你的结构本身就更紧，还是 trim/polish 事后修的？看 you_best.after_trim / after_polish。",
        "这个套路能否推广到别的关卡或别的盘面尺寸？能就 scope=global 并写 applies_to（这会被拿去当别的关的提示）。",
        "这台机器下一步还能砍什么（retry）？",
    ] + base


def feedback(verdict):
    """给模型看的「本轮实跑结果」。只放事实 + 必须回答的问题，不放形容词。"""
    you = verdict.get("you_best") or {}
    out = {
        "level": verdict.get("level"), "turn": verdict.get("turn"),
        "结果": RESULT_CN.get(verdict.get("result"), verdict.get("result")),
        "目标（现纪录/下界）": verdict.get("target"),
        "你最好的一台": you,
        "差距": verdict.get("gap"),
        "逐台判定": [{"第几台": p.get("n"), "状态": p.get("status"),
                      "fail_kind": p.get("fail_kind"), "说明": FAIL_KIND_CN.get(p.get("fail_kind"), ""),
                      "why": p.get("why"), "parts": p.get("parts"), "time": p.get("time"),
                      "trim后": p.get("after_trim"), "polish后": p.get("after_polish"),
                      "失败串": p.get("samples")}
                     for p in (verdict.get("programs") or [])],
        "邻域搜索": verdict.get("search"),
        "剩余评估预算": verdict.get("budget_left"),
        "引擎观察": verdict.get("notes") or [],
        "必须回答": reflect_questions(verdict.get("result")),
    }
    return {k: v for k, v in out.items() if v not in (None, [], {})}


# ---------------------------------------------------------------- 引擎自动经验

def engine_notes(verdict):
    """不靠模型回信也能落的经验：全是能从 verdict 直接读出的事实。"""
    notes = []
    progs = verdict.get("programs") or []
    fails = [p for p in progs if p.get("status") != "ok"]
    if progs and not [p for p in progs if p.get("status") == "ok"]:
        kinds = [p.get("fail_kind") for p in fails if p.get("fail_kind")]
        if kinds and len(kinds) == len(set(kinds)) and len(kinds) >= 2:
            notes.append(dict(cause="同一版里所有候选都判死，且失败类型一致：%s"
                              % FAIL_KIND_CN.get(kinds[0], kinds[0]),
                              tip="这一版的整体结构不成立，别再微调同一台机器，换支撑结构重画",
                              fail_kind=kinds[0]))
        if all(p.get("fail_kind") == "timeout" for p in fails) and fails:
            notes.append(dict(cause="候选全部在超时上判死，不是走错路而是走不完",
                              tip="检查分支器有没有命中：没命中就直行不吃符号，会一直撞回同一格；"
                                  "每条串都必须能被读掉足够多的符号才可能走出去",
                              fail_kind="timeout"))
    gap = verdict.get("gap") or {}
    if gap.get("parts") is not None and gap["parts"] > 0 and verdict.get("result") == "record":
        notes.append(dict(cause="破纪录的那台即使打磨过仍比原最少元件多 %d 个" % gap["parts"],
                          tip="这次快是拿元件换的；下一轮沿这台机器的必经路径再找可省的格子",
                          fail_kind=""))
    gs = verdict.get("search") or {}
    if gs and gs.get("evals") and gs.get("accepted") == 0:
        notes.append(dict(cause="AI 指的邻域试了 %d 步、0 采纳" % gs["evals"],
                          tip="这个 box/ops 组合在这关上无效：别再指同一块，"
                              "要么换区域，要么给 clear 删整块",
                          fail_kind=""))
    after = (verdict.get("you_best") or {}).get("after_trim")
    if after is not None and verdict.get("result") in ("record", "passed_no_record"):
        notes.append(dict(cause="通关机器经过 trim 后元件数没再降（%s）" % after,
                          tip="这台机器对「删一格」已经饱和，下一轮别只试 delete，改用 move/rotate/retype",
                          fail_kind=""))
    return notes


def absorb(index, level_name, plan, verdict, log=print, count=True):
    """一次往返结束后的统一收尾：记经验 + 记命中 + 挂待问的成功反思。

    count=False 用于「同一份 verdict、第二封回信」（比如改到一半放弃）：只收它写的经验，
    不重复算这些经验被用过/没帮上。
    """
    outcome = verdict.get("result")
    ids = note_use(index) if count else []
    if count:
        note_result(ids, outcome)
    lesson = plan.get("lesson")
    if isinstance(lesson, str):
        lesson = {"cause": lesson}
    lesson = lesson if isinstance(lesson, dict) else {}
    added = []
    if lesson.get("cause") or lesson.get("tip"):
        applies = lesson.get("applies_to")
        if isinstance(applies, int):
            applies = [applies]
        elif isinstance(applies, str):
            applies = ["*"] if applies.strip() in ("*", "all", "全部") else [index]
        added.append(add(index, level_name, outcome,
                         cause=lesson.get("cause", ""), tip=lesson.get("tip", ""),
                         evidence=lesson.get("evidence", ""), retry=lesson.get("retry", ""),
                         scope="global" if lesson.get("scope") == "global" else "level",
                         applies_to=applies, source="ai", verdict=verdict))
    for note in engine_notes(verdict):
        added.append(add(index, level_name, outcome, source="engine", verdict=verdict,
                         cause=note["cause"], tip=note["tip"], fail_kind=note.get("fail_kind", ""),
                         scope="level"))
    answered = lesson.get("scope") == "global" or bool(lesson.get("applies_to"))
    if outcome == "record" and not answered:
        # 成功了但还没说「能不能推广」：挂起来，下次给这关写题面时补问一句
        set_pending(index, level_name, verdict, hint=lesson.get("retry", ""))
    elif answered:
        clear_pending(index)          # 推广问题已经有答案，不必再问
    # 其余情况（失败且没谈推广）保留 pending：那条成功经验还没被追问过
    if added:
        log("  [lesson] 记下 %d 条经验：%s"
            % (len(added), "；".join((e.get("cause") or "")[:40] for e in added)))
        render_md()
    return added


# ---------------------------------------------------------------- 给人看

def render_md():
    items = load()
    if not items:
        return
    _ensure()
    by = {}
    for e in items:
        by.setdefault(e["level_index"], []).append(e)
    lines = ["# 经验库（自动生成，别手改）", "",
             "每条都是「AI 提案 → 引擎实跑」后确认下来的；`帮上/用过` 是它被注入后"
             "真破纪录的比例，长期为 0 会被淘汰。", "",
             "| 关 | 关卡 | 结果 | 结论 | 建议 | 帮上/用过 | 来源 |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for idx in sorted(by):
        for e in sorted(by[idx], key=lambda x: x.get("ts", ""), reverse=True)[:8]:
            lines.append("| %d | %s | %s | %s | %s | %s/%s | %s |" % (
                idx + 1, e.get("level_name", ""), RESULT_CN.get(e.get("outcome"), e.get("outcome")),
                (e.get("cause") or "").replace("|", "/")[:70],
                (e.get("tip") or "").replace("|", "/")[:70],
                e.get("helped", 0), e.get("used", 0), e.get("source", "ai")))
    with open(MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="看经验库")
    ap.add_argument("--level", type=int, default=None, help="只看某关（0 起）")
    ap.add_argument("--md", action="store_true", help="重生成 opt/brain/lessons.md")
    ap.add_argument("--stats", action="store_true", help="统计")
    a = ap.parse_args()
    rows = load()
    if a.level is not None:
        rows = [e for e in rows if e["level_index"] == a.level]
    if a.stats:
        print("共 %d 条；来源 %s；帮上过 %d 条"
              % (len(rows),
                 {s: len([e for e in rows if e.get("source") == s])
                  for s in {e.get("source") for e in rows}},
                 len([e for e in rows if e.get("helped", 0) > 0])))
    else:
        for e in rows:
            print("%s [%s lvl%d %s] %s → %s" % (e["id"], e.get("source"), e["level_index"] + 1,
                                                e["level_name"], (e.get("cause") or "")[:70],
                                                (e.get("tip") or "")[:70]))
    if a.md:
        render_md()
        print("已写 %s" % os.path.relpath(MD, core.ROOT))
