import json
from opt import core

d = json.load(open("solutions/records.json", encoding="utf-8"))
best = min([r for r in d["levels"]["Ophanim"]["records"] if r.get("ok")],
           key=lambda r: (r.get("parts") or 999, r.get("time") or 10**12))
b = core.decode_solution(29, best["code"])
lines = ["cv = Canvas()"]
kept = 0
for c, t in sorted(b.cells.items()):
    ident = t.ident
    if ident not in "cirbgypq":
        continue
    try:
        f = t.save_facing()
    except Exception:
        f = 0
    lines.append("cv.place(%d, %d, %r, %d)" % (c[0], c[1], ident, f))
    kept += 1
lines.append("emit(cv)")
open("opt/proposals/lvl30_ophanim_rebuild.py", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("写出 %d 个元件" % kept, "原纪录", best["parts"], best["time"])
