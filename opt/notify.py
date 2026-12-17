"""站内通知：不发飞书、不推送，只把「破纪录」这件事写成可以随时翻的记录。

两个文件：
    opt/notifications.jsonl   —— 追加式事件流，一条新纪录一行
    opt/notify_state.json     —— 已汇报到第几行（对话里汇报过的位置）

用法（对话里/定时任务里都行）：

    python -m opt.notify            # 打出还没汇报过的事件（极简中文）
    python -m opt.notify --ack      # 打完顺手把游标推到现在
"""

import json
import os

from . import core

NOTIFY_PATH = os.path.join(core.OPT_DIR, "notifications.jsonl")
STATE_PATH = os.path.join(core.OPT_DIR, "notify_state.json")


def log(event):
    os.makedirs(core.OPT_DIR, exist_ok=True)
    with open(NOTIFY_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def load_events():
    if not os.path.exists(NOTIFY_PATH):
        return []
    out = []
    with open(NOTIFY_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    return out


def _read_cursor():
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            return int(json.load(f).get("reported", 0))
    except (OSError, ValueError, TypeError):
        return 0


def _write_cursor(n):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump({"reported": int(n)}, f)


def pending():
    events = load_events()
    return events[_read_cursor():], len(events)


def ack():
    n = len(load_events())
    _write_cursor(n)
    return n


def kind_text(kinds):
    if set(kinds) == {"parts", "time"}:
        return "更少元件 + 更快"
    return "更少元件" if "parts" in kinds else "更快"


def line(event):
    """一条事件 -> 一行中文。"""
    if event.get("source") == "save_sync":
        return _line_save(event)
    if event.get("source") == "floorproof":
        return _line_proof(event)
    kinds = event.get("kinds") or []
    bits = ["[%s] %s（lvl %d）%s：%d 元件 / %d tick"
            % (event.get("ts", "")[5:16].replace("T", " "),
               event.get("level_name", "?"), event.get("level_index", 0) + 1,
               kind_text(kinds), event.get("parts") or 0, event.get("time") or 0)]
    if event.get("prev_parts") is not None and "parts" in kinds:
        bits.append("元件 %s → %s" % (event["prev_parts"], event["parts"]))
    if event.get("prev_time") is not None and "time" in kinds:
        bits.append("tick %s → %s" % (event["prev_time"], event["time"]))
    if event.get("tags"):
        bits.append("已证明最优：" + "/".join(event["tags"]))
    if event.get("comment"):
        bits.append(event["comment"])
    if event.get("shot"):
        bits.append("截图 " + event["shot"])
    return "；".join(bits)


def _line_save(event):
    """存档新解法合入的那一行（source=save_sync）。"""
    bits = ["[%s] %s（lvl %d）存档新解法已合入：%d 元件 / %d tick"
            % (event.get("ts", "")[5:16].replace("T", " "),
               event.get("level_name", "?"), event.get("level_index", 0) + 1,
               event.get("parts") or 0, event.get("time") or 0)]
    if event.get("tags"):
        bits.append("已证明最优：" + "/".join(event["tags"]))
    if event.get("comment"):
        bits.append(event["comment"])
    if event.get("shot"):
        bits.append("截图 " + event["shot"])
    return "；".join(bits)


def _line_proof(event):
    """下界被严格证明（source=floorproof）：不是新解法，没有截图。"""
    bits = ["[%s] %s（lvl %d）下界已严格证明：%s ≥ %s"
            % (event.get("ts", "")[5:16].replace("T", " "),
               event.get("level_name", "?"), event.get("level_index", 0) + 1,
               "元件" if event.get("field") == "parts" else "时间",
               event.get("value"))]
    if event.get("comment"):
        bits.append(event["comment"])
    return "；".join(bits)


def format_pending():
    events, total = pending()
    if not events:
        return "没有新纪录（累计 %d 条）。" % total
    return "新破纪录 %d 条（累计 %d 条）：\n%s" % (
        len(events), total, "\n".join("· " + line(e) for e in events))


# ---------------------------------------------------------------- 上轮明细

ROUNDS_PATH = os.path.join(core.OPT_DIR, "rounds.jsonl")


def last_pass_rows():
    """opt/rounds.jsonl 里最后那一轮的逐关明细（同一个 pass_started 为一组）。"""
    if not os.path.exists(ROUNDS_PATH):
        return [], ""
    rows = []
    try:
        with open(ROUNDS_PATH, "r", encoding="utf-8") as f:
            for text in f:
                text = text.strip()
                if not text:
                    continue
                try:
                    rows.append(json.loads(text))
                except ValueError:
                    continue
    except OSError:
        return [], ""
    if not rows:
        return [], ""
    started = rows[-1].get("pass_started") or ""
    return [r for r in rows if (r.get("pass_started") or "") == started], started


def _stage_text(sg):
    def one(key, label):
        t, o = (sg.get(key) or [0, 0])[:2]
        if not t:
            return None
        return "%s %d 试 %d 通过" % (label, t, o)
    bits = [x for x in (one("trim", "削元件"), one("polish", "压时间"),
                        one("mutate", "变异"), one("structure", "结构重组")) if x]
    return "、".join(bits) or "没进搜索"


def detail_line(row):
    """一关一行：试了什么、最好到多少、离下界还差多少。"""
    bits = ["· %s（lvl %d）%s 轮 / 评估 %s/%s：%s"
            % (row.get("level_name"), (row.get("level_index") or 0) + 1,
               row.get("rounds") or 0, row.get("evals"), row.get("budget"),
               _stage_text(row.get("stages") or {}))]
    best = "%s 元件 / %s tick" % (row.get("parts") if row.get("parts") is not None else "-",
                                  row.get("time") if row.get("time") is not None else "-")
    gaps = []
    if row.get("lb_parts") is not None and row.get("parts") is not None:
        try:
            gaps.append("元件差下界 %d" % (row["parts"] - int(row["lb_parts"])))
        except (TypeError, ValueError):
            pass
    if row.get("lb_time") is not None and row.get("time") is not None:
        try:
            gaps.append("tick 差下界 %d" % (row["time"] - int(row["lb_time"])))
        except (TypeError, ValueError):
            pass
    bits.append("本轮最好 %s%s" % (best, ("（%s）" % "、".join(gaps)) if gaps else ""))
    bits.append("破纪录 %d 条" % (row.get("records") or 0))
    return "；".join(bits)


def format_detail():
    rows, started = last_pass_rows()
    if not rows:
        return "还没有逐关明细（opt/rounds.jsonl 为空或不存在）。"
    head = "上轮明细（%s 开始，%d 关，共 %.0f 次评估，新纪录 %d 条）：" % (
        started[5:16].replace("T", " "), len(rows),
        sum((r.get("evals") or 0) for r in rows),
        sum((r.get("records") or 0) for r in rows))
    return "\n".join([head] + [detail_line(r) for r in rows])


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="看/清站内通知")
    ap.add_argument("--ack", action="store_true", help="标记为已汇报")
    ap.add_argument("--detail", action="store_true", help="附带上一轮每关的明细")
    a = ap.parse_args()
    print(format_pending())
    if a.detail:
        print(format_detail())
    if a.ack:
        print("已汇报到第 %d 条。" % ack())
