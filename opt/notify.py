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


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="看/清站内通知")
    ap.add_argument("--ack", action="store_true", help="标记为已汇报")
    a = ap.parse_args()
    print(format_pending())
    if a.ack:
        print("已汇报到第 %d 条。" % ack())
