import json
d = json.load(open("solutions/records.json", encoding="utf-8"))
print(list(d["levels"].keys()))
lv = d["levels"][list(d["levels"].keys())[0]]
print("level keys:", list(lv.keys()))
r = (lv.get("records") or [{}])[0]
print("record keys:", list(r.keys()))
