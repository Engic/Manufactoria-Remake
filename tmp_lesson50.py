import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from opt import lessons

e = lessons.add(
    level_index=18,
    level_name="Police!",
    outcome="fail",
    fail_kind="algo_rewrite_needed",
    source="bridge",
    cause=("实测现机是二次复杂度：用 engine_run 逐串量 tick 得 ticks≈3n²-7n+52"
           "（n=2/4/6/8/10/12 → 50/96/154/224/306/400），"
           "差分 46/58/70/82/94 每次步进 +12，即斜率自身每符号 +3。"
           "说明「黄标记每个整趟只前进一步」的 shuttle 在跑 n/2 趟，"
           "每趟还要绕整串约 6 格 → 常数 3 而不是理想的 0.5~1。"
           "cost.tick_per_symbol=30、marginal=29.93 正是这个二次项在大 n 处的截距表现，"
           "不是「三趟线性机」，之前按三趟估算是错的。"),
    tip=("省的是趟数不是布线：目标把常数从 3 压到 1 以下。"
         "可行方向二选一：①双标记对撞——前压一个蓝标记、后压一个绿标记，"
         "每趟只移动其中一个，靠「两标记相邻」判定中点，把每趟绕行从 6 格压到 2~3 格；"
         "②倍增复制——先把串复制一遍变成 S+S，中点就落在固定 2n 位置，"
         "再单趟线性扫描插入黄，总代价 O(n) 但需要 24 格纸带，13×13 盘面放不下 → 先排除。"
         "所以只剩 ① 值得试，且必须在 design.py 先算 tick 预算再上盘面。"),
    evidence=("records.json Police! 现纪录 50 件/382296 tick；"
              "tmp_police_cost.py 逐长度实测表见 evidence；"
              "bounds.parts=11 只说明元件地板，tisks 与它无关。"),
    retry=("下一轮先写 tmp_police_budget.py：给「双标记对撞」估每趟绕行格数，"
           "确认 n=12 时 total ≤ 200 才算赢（现 400）；确认后再上 Canvas 装配。"),
    scope="level",
)
print(e["id"], e["level_name"], e["fail_kind"])
