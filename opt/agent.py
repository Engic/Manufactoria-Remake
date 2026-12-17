"""常驻寻优 agent：一轮挑几关找破纪录的解，落记录 + 出截图 + 提交，然后睡一小时。

用法：

    python -m opt.agent --pass              # 只跑一轮
    python -m opt.agent --loop              # 常驻：一轮跑完睡 3600 秒再来
    python -m opt.agent --level 2           # 只搜某一关（0 起）
    python -m opt.agent --levels 4 --budget 375 --loop

破纪录的判定（每条都用真仿真复核，跑不过直接丢）：

    元件数  < 当前最少元件纪录   ⇒ 新纪录（tags 加 min_component，前提是压到了下界）
    MALEVOLENCE 总 tick < 当前最快纪录 ⇒ 新纪录（tags 加 fastest，同上）

两个指标各自独立：一条新解法可以只破一个，也可以同时破两个，同时破就写两条 surpassed。

算力按优先级分配（`opt/priority.py`）：分数 = 离下界多远 × 盘面大小 × 关序，
已双证最优或没有可用机器码的关卡直接出局，后面的复杂关卡吃大头预算。
"""

import argparse
import datetime
import json
import os
import random
import subprocess
import time

from . import (aibrain, baseline, cleanup, core, floorproof, notify, priority, prover,
               records, savesync, search, topology)

STATE_PATH = os.path.join(core.OPT_DIR, "state.json")
REPORT_PATH = os.path.join(core.OPT_DIR, "REPORT.md")
ROUNDS_PATH = os.path.join(core.OPT_DIR, "rounds.jsonl")
SHOT_DIR = os.path.join(core.ROOT, "shots", "optimized")


# ---------------------------------------------------------------- 状态 / git

def _state():
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"cursor": 0, "passes": 0}


def _save_state(st):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def git_commit(paths, message):
    """只提交列出来的文件（路径限定），不碰仓库里别的未提交改动。"""
    rel = [os.path.relpath(p, core.ROOT).replace("\\", "/") for p in paths
           if os.path.exists(p)]
    if not rel:
        return False, "no files"
    subprocess.run(["git", "add", "--"] + rel, cwd=core.ROOT, check=False)
    r = subprocess.run(["git", "commit", "-m", message, "--"] + rel,
                       cwd=core.ROOT, capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


# ---------------------------------------------------------------- 记录回调

def make_recorder(doc, index, level_name, lv, render=True, commit=True, log=print,
                  source="agent_search"):
    """造一个 on_record：落记录、出截图、写通知、提交，返回新的 (最少元件, 最快 tick)。

    source 只影响记录里的来源标记和提交信息（`ai_proposal` 表示这台机器的想法来自
    AI，不是写死的搜索算子碰出来的）。
    """

    def on_record(code, res, kinds, prev_parts, prev_time, origin_code="", origin_res=None):
        # 进库前先删到删不动：库里不允许出现「带冗余元件」的机器
        code, res = cleanup.sweep(index, code)
        bp, bt = records.incumbents(doc, index)
        tags, proof = prover.check_proven_optimal(lv, res["parts"], res["time"])
        rec_parts, rec_time = res["parts"], res["time"]

        surpassed = []
        if "parts" in kinds and bp:
            surpassed.append(bp["record_id"])
        if "time" in kinds and bt and bt["record_id"] not in surpassed:
            surpassed.append(bt["record_id"])

        comment = search.explain(origin_code, code, origin_res or {}, res, lv)
        if source == "ai_proposal":
            idea = (origin_res or {}).get("_idea") or ""
            comment = ("AI 提案：" + (idea + "。" if idea else "") + comment)
        if res["parts"] == 0:
            comment += "空盘面：这一关所有被测串都该拒绝，0 元件就是能做到的极致。"

        rec = records.add(doc, index, level_name, code, rec_parts, rec_time, True,
                          source, tags=tags, proof=proof, surpassed=surpassed,
                          comment=comment, shot="",
                          extra={"delta": {"prev_parts": prev_parts,
                                           "prev_time": prev_time,
                                           "kinds": list(kinds)}})

        if render:
            path, rel = core.shot_path(index, level_name, rec["parts"], rec["time"],
                                       rec["record_id"])
            try:
                core.render_solution(index, code, path)
                rec["shot"] = rel
            except Exception as exc:                # noqa: BLE001  出图失败不影响记录
                log("  截图失败：%s" % exc)
        records.save(doc)

        # 新机器顺手登记机制；机制是没见过的，日志里点出来（异机制可能上限更低）
        try:
            mdoc = topology.load()
            info = topology.register(mdoc, index, code, parts=rec["parts"],
                                     time_units=rec["time"], record_id=rec["record_id"],
                                     source=source, name=level_name)
            topology.save(mdoc)
            if info["novel"]:
                log("  + 新机制（这关第 %d 种，指纹 %s）"
                    % (info["count"], info["sig"].split("\n")[0][:24]))
        except Exception as exc:                    # noqa: BLE001  机制库失败不影响纪录
            log("  !! 登记机制失败：%s" % exc)

        notify.log({
            "ts": rec["created"], "record_id": rec["record_id"],
            "level_index": index, "level_name": level_name,
            "kinds": list(kinds), "parts": rec["parts"], "time": rec["time"],
            "prev_parts": prev_parts, "prev_time": prev_time,
            "tags": rec["tags"], "proof": rec["proof"],
            "comment": rec["comment"], "shot": rec["shot"],
            "surpassed": surpassed,
        })

        if commit:
            if set(kinds) == {"parts", "time"}:
                head = "更少元件 %s→%s 且更快 %s→%s" % (prev_parts, rec["parts"],
                                                        prev_time, rec["time"])
            elif "parts" in kinds:
                head = "更少元件 %s→%s" % (prev_parts, rec["parts"])
            else:
                head = "更快 %s→%s" % (prev_time, rec["time"])
            ok, msg = git_commit(
                [records.RECORDS_JSON, records.RECORD_PY,
                 os.path.join(core.ROOT, rec["shot"]) if rec.get("shot") else ""],
                "opt(lvl %d %s): %s%s（%s 元件 / %s tick）"
                % (index + 1, level_name, "AI 提案 " if source == "ai_proposal" else "",
                   head, rec["parts"], rec["time"]))
            if not ok:
                log("  提交失败：%s" % msg.splitlines()[-1:])

        return rec["parts"], rec["time"]

    return on_record


def search_kinds_text(kinds):
    if set(kinds) == {"parts", "time"}:
        return "更少元件+更快"
    return "更少元件" if "parts" in kinds else "更快"


def _proof_round(picked, budget_s, commit=True, log=print):
    """挑本轮里最“算得起”的一关，试着用穷举把元件下界抬 1。

    穷举是完备搜索，所以过了就是严格证明；算不完就明说没证出来，不当结论。
    """
    cand = []
    for item in picked:
        index = item["index"]
        level = core.level_of(index)
        cur, _, _ = floorproof.bounds(level)
        target = cur + 1
        need = floorproof.board_count(level.dim, len(floorproof.catalog(level)), target)
        if need <= floorproof.MAX_BOARDS:
            cand.append((need, index, level, target))
    if not cand:
        log("  [proof] 本轮这些关卡要再抬 1 都超出穷举上限，跳过")
        return None
    need, index, level, target = min(cand)
    log("  [proof] 选 lvl %d %s：证「元件 ≥ %d」需要 %d 个盘面（预算 %ds）"
        % (index + 1, level.name, target, need, budget_s))
    try:
        ev = floorproof.try_tighten(index, budget=budget_s, log=log)
    except Exception as exc:                          # noqa: BLE001
        log("  !! 下界证明这一步出错：%s" % exc)
        return None
    if not ev:
        return None
    event = {"ts": _now(), "level_index": index, "level_name": level.name,
             "source": "floorproof", "field": ev["field"], "value": ev["value"],
             "parts": None, "time": None, "kinds": [],
             "comment": "穷举 %d 个元件以内的全部盘面（%s 秒），无一通过"
                        % (ev["value"] - 1, ev["secs"])}
    notify.log(event)
    if commit:
        git_commit([floorproof.STORE_PATH],
                   "opt: %s 元件下界抬到 %d（严格证明）" % (level.name, ev["value"]))
    log("  [proof] ✓ %s（lvl %d）：元件 ≥ %d 已写入 solutions/bounds.json"
        % (level.name, index + 1, ev["value"]))
    return event


# ---------------------------------------------------------------- 一轮

def _detail_line(name, index, stats, lv_budget):
    """一关的明细：试了什么、为什么没破。"""
    sg = stats.get("stages") or {}
    if not sg:
        return "  ↳ %s（lvl %d）：无明细（这一关没进搜索）" % (name, index + 1)

    def cell(key):
        t, o = (sg.get(key) or [0, 0])[:2]
        return "%d 试 %d 通关" % (t, o)

    bits = ["  ↳ %s（lvl %d）明细：%d 轮、评估 %d/%d 次（%s）"
            % (name, index + 1, sg.get("rounds", 0), stats.get("evals", 0), lv_budget,
               "预算用尽" if stats.get("evals", 0) >= lv_budget else "提前收敛")]
    bits.append("削元件 " + cell("trim"))
    bits.append("压时间 " + cell("polish"))
    bits.append("随机变异 " + cell("mutate"))
    bits.append("结构重组 " + cell("structure"))
    bp, bt = stats.get("best_parts"), stats.get("best_time")
    bits.append("本轮最好 %s 元件 / %s tick" % (bp if bp is not None else "-",
                                          bt if bt is not None else "-"))
    if stats.get("records"):
        bits.append("破纪录 %d 条" % stats["records"])
    else:
        bits.append("没破纪录")
    return "；".join(bits)


def _append_round(started, name, index, stats, item, floor_parts, floor_time):
    """把一关的明细追加到 opt/rounds.jsonl，供播报时回溯「上轮到底试了什么」。"""
    sg = stats.get("stages") or {}
    row = {"ts": _now(), "pass_started": started, "level_index": index, "level_name": name,
           "budget": item.get("budget"), "evals": stats.get("evals"),
           "rounds": sg.get("rounds"), "stages": sg,
           "parts": stats.get("best_parts"), "time": stats.get("best_time"),
           "floor_parts": floor_parts, "floor_time": floor_time,
           "lb_parts": item.get("lb_parts"), "lb_time": item.get("lb_time"),
           "records": stats.get("records", 0), "kinds": stats.get("kinds", [])}
    try:
        with open(ROUNDS_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return row


def pending_levels():
    """信箱里已经有回信、但还没被消费的关卡（0 起序号）。

    每轮开头扫一次，用来给 `priority.plan` 递「插队名单」：提案器写好方案后，
    若该关要等随机轮转（低优先级关可能几小时才轮到），请求还会被下一轮的 offer
    覆盖掉，方案就白写了。这类关直接排到队首。
    """
    out = set()
    for item in aibrain.pending():
        idx = item.get("level_index")
        if idx is None:
            continue
        try:
            out.add(int(idx))
        except (TypeError, ValueError):
            continue
    return sorted(out)


def run_pass(levels_per_pass=4, budget=375, level=None, render=True, commit=True,
             seed=None, log=print, save_sync=True, ai=True, proof_budget=0):
    doc = records.load()
    if not doc["levels"]:
        log("[init] 记录库是空的，先从存档导入基线")
        doc, _ = baseline.import_baseline(render=render, verbose=True)

    # 每轮先把玩家自己新存进存档的解法合进来（零冗余 → 出图 → 通知 → 提交）
    if save_sync:
        try:
            st = savesync.sync(doc, render=render, commit=commit, log=log)
            if st["added"] or st["meta"] or st["bad"] or st["dups"]:
                log("[save] 存档同步：新增 %d 条，同机跳过 %d 条，跑不过 %d 条，守擂记录 %d 条"
                    % (len(st["added"]), len(st["dups"]), len(st["bad"]), len(st["meta"])))
            else:
                log("[save] 存档同步：没有新解法")
        except Exception as exc:                     # noqa: BLE001  同步挂了不拖累搜索
            log("[save] 存档同步失败（本轮继续搜索）：%s" % exc)

    have = sorted((lv["level_index"], name) for name, lv in doc["levels"].items())
    st = _state()
    rng = random.Random(seed if seed is not None else int(time.time()))
    if level is not None:
        picked = [(i, n) for i, n in have if i == level]
        picked = [{"index": i, "name": n, "budget": budget} for i, n in picked]
    else:
        # 按“离下界多远 × 盘面多大 × 关序”分预算：后面的复杂关卡吃大头，
        # 已双证最优 / 没有种子的关卡直接出局（详见 opt/priority.py）。
        # 信箱里有回信的关不参与抽签，直接插队到队首（见 pending_levels）。
        force = pending_levels() if ai else []
        if force:
            log("  [ai] 信箱里有 %d 份待消费提案，插队：%s"
                % (len(force), "、".join("lvl %d" % (i + 1) for i in force)))
        picked = priority.plan(doc, levels_per_pass=levels_per_pass, budget=budget,
                              state=st, rng=rng, log=log, force=force)
        st["passes"] = st.get("passes", 0) + 1
        st["last"] = _now()
        _save_state(st)

    started = _now()
    log("[pass] %s 开始，目标 %d 关，预算合计 %d 次评估"
        % (started, len(picked), sum(p.get("budget", budget) for p in picked)))

    pass_rows = []
    improved = []
    for item in picked:
        index, name = item["index"], item["name"]
        lv_budget = int(item.get("budget", budget))
        lv = core.level_of(index)
        lv_doc = records.level_doc(doc, index, name)
        bp, bt = records.best_parts(lv_doc), records.best_time(lv_doc)
        seeds = [r["code"] for r in (bp, bt) if r and r["code"]]
        seeds += [r["code"] for r in lv_doc["records"] if r["ok"] and r["code"]][-3:]
        # 机制不同的旧机器也当种子：另一套拓扑的优化上限可能比现纪录低得多，
        # 哪怕它自己元件更多/更慢（opt/topology.py 里按端口语义判同构）
        try:
            extra = topology.seeds(index, limit=3, exclude=seeds)
            if extra:
                seeds += extra
                log("  + %d 台异机制种子" % len(extra))
        except Exception as exc:                    # noqa: BLE001  机制库坏了不该拖累搜索
            log("  !! 读机制库失败：%s" % exc)
        if not seeds:
            log("  lvl %d %s：只有成绩、没有机器码，跳过" % (index + 1, name))
            continue

        log("  lvl %d %s（%d×%d，起点 %s / %s，预算 %d）"
            % (index + 1, name, lv.dim, lv.dim,
               bp["parts"] if bp else "-", bt["time"] if bt else "-", lv_budget))

        # ①先让 AI 想：读规则+盘面，提结构不同的新机器（没回信就留请求，本轮跳过）
        # 策略 C：每轮只对「本轮深挖那一关」或「已有回信被迫插队的关」写题面，
        # 六关全发只会让六份题面互相盖掉 last_attempt，真正被认真读的永远只有一份。
        if ai and (item.get("deep") or item.get("forced")):
            ai_rec = make_recorder(doc, index, name, lv, render=render, commit=commit,
                                   log=log, source="ai_proposal")
            try:
                ai_stats = search.ai_round(index, lv_doc, ai_rec, log=log, doc=doc)
                if ai_stats.get("waiting"):
                    log("    等 AI 回信（请求已写进 opt/brain/inbox/）")
                else:
                    pass_rows.append(ai_stats)
            except Exception as exc:                 # noqa: BLE001
                log("  !! AI 提案这一步出错：%s" % exc)

        # ②再让搜索算子打磨：从当前最佳出发找增量改进
        # 但经验库若判这关「算法级」（局部算子已被证明改不动），就别拿预算硬磨：
        # 这一轮只把提案请求发出去 / 收提案，钱让给还有抓手的关（见 priority._clamp_ai_only）。
        if item.get("mode") == "ai_only" and not item.get("forced"):
            log("  [skip] lvl %d %s 教训判定算法级，本轮不跑局部算子（%s）"
                % (index + 1, name, (item.get("note") or "algo_rewrite_needed")[:60]))
            continue
        rec = make_recorder(doc, index, name, lv, render=render, commit=commit, log=log)
        try:
            stats = search.search_level(
                index, seeds, rec, budget=lv_budget, rng=rng, log=log,
                floor_parts=bp["parts"] if bp else None,
                floor_time=bt["time"] if bt else None)
        except Exception as exc:                     # noqa: BLE001  一关崩了不拖累整轮
            log("  !! 搜索异常：%s" % exc)
            continue
        pass_rows.append(stats)
        log(_detail_line(name, index, stats, lv_budget))
        _append_round(started, name, index, stats, item,
                      bp["parts"] if bp else None, bt["time"] if bt else None)
        if stats.get("records"):
            improved.append(name)

    if level is None:
        priority.note_round(st, picked, improved)
        _save_state(st)

    # ③ 形式化下界：挑一关试着把“元件 ≥ K”再抬 1（穷举全盘面，算不完就不算）
    if proof_budget:
        proof_event = _proof_round(picked, proof_budget, commit=commit, log=log)
        if proof_event:
            pass_rows.append({"records": 0, "proof": proof_event})

    write_report(doc, pass_rows, started, plan=picked)
    if commit:
        git_commit([REPORT_PATH], "opt: 本轮寻优报告（%d 关，%d 条新纪录）"
                   % (len(pass_rows), sum(r["records"] for r in pass_rows)))
    log("[pass] 结束，新纪录 %d 条。详情见 opt/REPORT.md"
        % sum(r["records"] for r in pass_rows))
    return pass_rows


# ---------------------------------------------------------------- 报告

def write_report(doc, pass_rows=(), started="", plan=None):
    lines = ["# 寻优进度（自动生成，别手改）", "",
             "口径：元件 = `Board.parts_used()`（和成功页 Total Parts、存档 parts 表一致）；"
             "时间 = MALEVOLENCE 总 tick（和成功页 TIME UNITS、存档 times 表一致）。",
             "✅ = 该指标已证明最优（压到了 `opt/prover.py` 推出的下界），其余只是超过前一条纪录。",
             ""]
    if started:
        lines += ["本轮开始：%s，跑了 %d 关，新纪录 %d 条。"
                  % (started, len(pass_rows), sum(r["records"] for r in pass_rows)), ""]

    lines += ["| 关 | 关卡 | 盘面 | 最少元件 | 最快 tick | 记录数 | 最新一条 |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for name, lv in sorted(doc["levels"].items(), key=lambda kv: kv[1]["level_index"]):
        bp, bt = records.best_parts(lv), records.best_time(lv)
        last = lv["records"][-1] if lv["records"] else None
        lines.append("| %d | %s | %d×%d | %s%s | %s%s | %d | %s |" % (
            lv["level_index"] + 1, name, lv["dim"], lv["dim"],
            bp["parts"] if bp else "-", " ✅" if bp and bp["is_proven_optimal"] else "",
            bt["time"] if bt else "-", " ✅" if bt and bt["is_proven_optimal"] else "",
            len(lv["records"]),
            (last["record_id"] + ("（" + search_kinds_text(last["delta"]["kinds"]) + "）"
                                  if last.get("delta") else "")) if last else "-"))

    if plan:
        lines += ["", "## 本轮算力分配（分数 = 差距 × 盘面 × 关序）", "",
                  "| 关 | 关卡 | 预算 | 元件/下界 | tick/下界 | 状态 |", "| --- | --- | --- | --- | --- | --- |"]
        for p in plan:
            tag = []
            if p.get("deep"):
                tag.append("深挖（只此一关提算法）")
            if p.get("forced"):
                tag.append("插队（信箱有回信）")
            if p.get("mode") == "ai_only":
                tag.append("算法级（局部算子不跑）")
            lines.append("| %d | %s | %d | %s/%s | %s/%s | %s |" % (
                p["index"] + 1, p["name"], p.get("budget", 0),
                p.get("parts") if p.get("parts") is not None else "-", p.get("lb_parts"),
                p.get("time") if p.get("time") is not None else "-", p.get("lb_time"),
                "、".join(tag) or "-"))

    cold = [r for r in (priority.LAST_ROWS or []) if r.get("skip")]
    if cold:
        lines += ["", "## 本轮不参与的关（含冷宫）", "",
                  "冷宫只是「暂时别烧预算」：有新提案或对话里说一句「把 lvl N 加回去」"
                  "（写进 `opt/wake.json` 的 `levels`）就会自动叫醒。", "",
                  "| 关 | 关卡 | 原因 |", "| --- | --- | --- |"]
        for r in cold:
            lines.append("| %d | %s | %s |" % (r["index"] + 1, r["name"], r["skip"]))

    store = floorproof.load_store()
    if store.get("levels"):
        lines += ["", "## 下界的形式化证明（`opt/floorproof.py`，`python -m opt.floorproof --verify` 可复算）", "",
                  "| 关 | 关卡 | 元件下界 | 时间下界 | 依据 |", "| --- | --- | --- | --- | --- |"]
        for name, ent in sorted((store.get("levels") or {}).items()):
            lv = doc["levels"].get(name) or {}
            lines.append("| %s | %s | %s | %s | %s |" % (
                (lv.get("level_index", 0) + 1) if lv else "-", name,
                ent.get("parts_floor", "-"), ent.get("time_floor", "-"),
                (ent.get("parts_proof") or {}).get("rule", "?")))

    proven = records.proven(doc)
    lines += ["", "## 已证明最优的记录（%d 条）" % len(proven), ""]
    if proven:
        for rec in proven:
            lines.append("- **%s（lvl %d）** %d 元件 / %d tick —— %s"
                         % (rec["level_name"], rec["level_index"] + 1, rec["parts"] or 0,
                            rec["time"] or 0, rec["proof"]))
    else:
        lines.append("- 还没有（下界还没被压到）。")

    lines += ["", "## 每一关的最优记录是怎么来的", ""]
    for name, lv in sorted(doc["levels"].items(), key=lambda kv: kv[1]["level_index"]):
        recs = [r for r in lv["records"] if r["source"] == "agent_search"]
        if not recs:
            continue
        lines.append("### %s（lvl %d）" % (name, lv["level_index"] + 1))
        for rec in recs:
            delta = rec.get("delta") or {}
            lines.append("- `%s` %s：%d 元件 / %d tick —— %s%s" % (
                rec["record_id"], search_kinds_text(delta.get("kinds") or []),
                rec["parts"] or 0, rec["time"] or 0, rec["comment"],
                ("（截图 %s）" % rec["shot"]) if rec["shot"] else ""))
        lines.append("")

    os.makedirs(core.OPT_DIR, exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return REPORT_PATH


# ---------------------------------------------------------------- 入口

LOG_PATH = os.path.join(core.OPT_DIR, "agent.log")


def _make_log():
    """打印同时追加到 opt/agent.log（后台跑的时候没有控制台可看）。"""
    def log(*args):
        text = " ".join(str(a) for a in args)
        print(text, flush=True)
        try:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError:
            pass
    return log


def main(argv=None):
    ap = argparse.ArgumentParser(description="Manufactoria 解法寻优 agent")
    ap.add_argument("--pass", dest="one", action="store_true", help="只跑一轮")
    ap.add_argument("--loop", action="store_true", help="常驻，一轮跑完睡 --sleep 秒")
    ap.add_argument("--sleep", type=int, default=3600, help="每轮之间睡多久（秒）")
    ap.add_argument("--levels", type=int, default=4, help="一轮搜几关")
    ap.add_argument("--level", type=int, default=None, help="只搜这一关（0 起）")
    ap.add_argument("--budget", type=int, default=375,
                    help="每关基准评估预算，实际按优先级在 0.25~2.5 倍之间浮动")
    ap.add_argument("--seed", type=int, default=None, help="随机种子")
    ap.add_argument("--no-render", action="store_true", help="不出截图")
    ap.add_argument("--no-commit", action="store_true", help="不自动 git 提交")
    ap.add_argument("--no-savesync", action="store_true",
                    help="本轮不检查存档里的新解法")
    ap.add_argument("--no-ai", action="store_true", help="本轮不问 AI 要方案")
    ap.add_argument("--proof-budget", type=int, default=240,
                    help="每轮用来做形式化下界穷举的秒数（0 = 不做）")
    a = ap.parse_args(argv)
    log = _make_log()

    def run():
        return run_pass(levels_per_pass=a.levels, budget=a.budget, level=a.level,
                        render=not a.no_render, commit=not a.no_commit, seed=a.seed,
                        log=log, save_sync=not a.no_savesync, ai=not a.no_ai,
                        proof_budget=a.proof_budget)

    if not a.loop:
        run()
        return 0

    log("[loop] 启动：每轮 %d 关 × %d 次评估，跑完睡 %d 秒"
        % (a.levels, a.budget, a.sleep))
    while True:
        try:
            run()
        except Exception as exc:                     # noqa: BLE001  常驻别被一次异常打死
            log("[loop] 本轮异常：%s" % exc)
        log("[loop] 睡 %d 秒（%s）" % (a.sleep, datetime.datetime.now().strftime("%H:%M:%S")))
        time.sleep(a.sleep)


if __name__ == "__main__":
    raise SystemExit(main())

