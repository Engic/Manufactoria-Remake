import json
from opt import core, sandbox
d = json.load(open("solutions/records.json", encoding="utf-8"))
best = min([r for r in d["levels"]["Ophanim"]["records"] if r.get("ok")], key=lambda r: r.get("parts") or 999)
b = core.decode_solution(29, best["code"])
cells = {}
for c, t in b.cells.items():
    try:
        f = t.save_facing()
    except Exception:
        f = 0
    cells[c] = (t.ident, f)
print(sandbox.render_ascii(cells, *core.bom(29)))
print("parts", best["parts"], "time", best["time"])
