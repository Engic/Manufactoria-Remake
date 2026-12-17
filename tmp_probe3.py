import json
from opt import core, sandbox
d = json.load(open("solutions/records.json", encoding="utf-8"))
best = min([r for r in d["levels"]["Ophanim"]["records"] if r.get("ok")], key=lambda r: r.get("parts") or 999)
b = core.decode_solution(29, best["code"])
k, t = next(iter(b.cells.items()))
print("sample cell", k, type(t), [a for a in dir(t) if not a.startswith("_")])
