"""Manufactoria 解法寻优包。

    core.py     接入层：机器码 ↔ 盘面 ↔ 引擎／无头截图（指标和游戏内一致）
    prover.py   最优判定：能证的元件/时间下界，证不出来就说不知道
    search.py   启发式搜索：删元件、转朝向、搬格子、换同类元件 + 说明文字
    records.py  记录库：谁是最少元件/最快纪录的保持者、谁被谁超越
    baseline.py 把 Manufactoria-Save.json 里的成功解法导入版本库
    notify.py   站内通知：破纪录事件流，对话里随时可查（不发飞书）
    agent.py    常驻循环：一轮跑完睡一小时，破了纪录就提交
"""
