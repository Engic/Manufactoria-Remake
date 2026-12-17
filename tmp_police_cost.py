"""量 Police! 现纪录机的 tick 斜率：不同串长各跑一次，看每符号究竟几趟。"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from opt import core
from opt.core import engine_run, ACCEPT, TIMEOUT

IDX = 18  # Police! lvl19

recs = json.load(open(os.path.join("solutions", "records.json"), encoding="utf-8"))
lv = recs["levels"]["Police!"]
best = None
for r in lv["records"]:
    if r.get("ok") and (best is None or (r["parts"], r["time"]) < (best["parts"], best["time"])):
        best = r
print("纪录:", best["parts"], "件", best["time"], "tick", best.get("comment"))
board = core.decode_solution(IDX, best["code"])

print("len ticks  tick/len  ok")
row = {}
for n in (2, 4, 6, 8, 10, 12):
    tape = ("br" * 6)[:n]
    r, ticks, out = engine_run(board, tape)
    ok = "ACCEPT" if r == ACCEPT else ("TIMEOUT" if r == TIMEOUT else "reject")
    print("%3d %6d  %7.2f  %s  out=%s" % (n, ticks, ticks / n, ok, "".join(out)))
    row[n] = ticks
ks = sorted(row)
for a, b in zip(ks, ks[1:]):
    if row[b] > row[a]:
        print("斜率 %d->%d: %.2f tick/符号" % (a, b, (row[b] - row[a]) / (b - a)))
