"""引擎自检（不开图形界面）。

    python tools/selftest.py

三部分：
1. 关卡表与官方 Manufactoria.as 一致性（31 关、名字、尺寸、工具档、固定测试串）
2. 元件语义单元测试（传送带 / 桥 / 打点器 / 分支器 / 入口出口）
3. 端到端：造一台能过第 1 关的机器，跑 MALEVOLENCE 全枚举；再造一台错的，确认被抓
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "impl", "python"))  # 代码在 impl/python 下

from manufactoria.engine import ACCEPT, REJECT, scan_all, run  # noqa: E402
from manufactoria.levels import FULL, LEVELS, PROTO  # noqa: E402
from manufactoria.tiles import (LEFT, UP, RIGHT, DOWN, Belt, BluePusher,  # noqa: E402
                                BlueRedPuller, Board, Bridge, GreenYellowPuller)

FAILED = []


def check(name, cond, detail=""):
    print(("[OK  ] " if cond else "[FAIL] ") + name + (("  " + str(detail)) if detail else ""))
    if not cond:
        FAILED.append(name)


def level_table():
    print("== 1. 关卡表 ==")
    names = [lv.name for lv in LEVELS]
    check("31 关", len(LEVELS) == 31, len(LEVELS))
    check("第 1 关是 Robotoast!", names[0] == "Robotoast!", names[0])
    check("第 6 关是 Robocats!", names[5] == "Robocats!", names[5])
    check("第 12 关是 Soldiers!", names[11] == "Soldiers!", names[11])
    check("第 28 关是 Robomecha!", names[27] == "Robomecha!", names[27])
    check("隐藏关 Seraphim/Ophanim/Metatron",
          names[28:31] == ["Seraphim", "Ophanim", "Metatron"], names[28:31])
    check("第 1 关只有传送带", LEVELS[0].tools == PROTO)
    check("第 10 关全解锁", LEVELS[9].tools == FULL)
    check("盘面尺寸 5/7/9/11/13", {lv.dim for lv in LEVELS} <= {5, 7, 9, 11, 13},
          sorted({lv.dim for lv in LEVELS}))
    # 判定函数必须「有区分度」：accept 关在枚举串里既要接受也要拒绝（第 1 关除外，它全接受）
    from manufactoria.levels import malevo_strings
    bad = []
    for lv in LEVELS:
        if lv.is_output:
            continue
        probe = malevo_strings(lv)[:600]
        yes = sum(1 for s in probe if lv.verdict(s, True, ""))
        no = len(probe) - yes
        if lv.index == 0:
            if no:
                bad.append((lv.name, "第 1 关应当全接受"))
        elif not (yes and no):
            bad.append((lv.name, yes, no))
    check("accept 关判定有区分度", not bad, bad)

    # output 关：期望输出只能含四种颜色
    bad = [(lv.name, lv.expected(lv.tests[0])) for lv in LEVELS
           if lv.is_output and set(lv.expected(lv.tests[0])) - set("brgy")]
    check("output 关期望输出合法", not bad, bad)


def semantics():
    print("\n== 2. 元件语义 ==")
    b = Board(5)                       # 5x5，入口 (12,5)，出口 (12,9)
    check("入口在顶部中点", b.get(12, 5) is b.source)
    check("出口在底部中点", b.get(12, 9) is b.dest)
    check("盘面列范围 10..14", (b.x0, b.x0 + b.dim - 1) == (10, 14), b.x0)

    # 一路直下的传送带：接受
    for y in (6, 7, 8):
        b.put(12, y, Belt(DOWN))
    res, ticks, out = run(b, "brb")
    check("三根向下的传送带 → 接受", res == ACCEPT, (res, ticks))

    # 中间缺一格 → 落到空格，拒绝
    b2 = Board(5)
    b2.put(12, 6, Belt(DOWN))
    b2.put(12, 8, Belt(DOWN))
    check("中间断档 → 拒绝", run(b2, "")[0] == REJECT)

    # 横向带子把机器人推出盘面
    b3 = Board(5)
    b3.put(12, 6, Belt(LEFT))
    check("被送出轨 → 拒绝", run(b3, "")[0] == REJECT)

    # 打点器：向下的蓝笔，把蓝追加到尾部
    b4 = Board(5)
    b4.put(12, 6, BluePusher(DOWN))
    for y in (7, 8):
        b4.put(12, y, Belt(DOWN))
    res, _, out = run(b4, "rrr")
    check("打点器尾插：rrr → rrrb", out == "rrrb", out)

    # 分支器：读头部，红走一侧、蓝走另一侧并消耗；异色走灰箭头不消耗
    b5 = Board(5)
    # 分支朝下，灰箭头直行向下；红=右 蓝=左（facing+1 / facing-1）
    b5.put(12, 6, BlueRedPuller(DOWN, False))
    for y in (7, 8):
        b5.put(12, y, Belt(DOWN))
    res, _, out = run(b5, "r")            # 红 → 右 → 出界
    check("分支吃掉红并拐向", res == REJECT and out == "", out)
    res, _, out = run(b5, "g")            # 绿对不上 → 灰箭头直行出口
    check("异色走灰箭头且不消耗", out == "g", out)
    res, _, out = run(b5, "")             # 空纸带同样走灰箭头
    check("空纸带走灰箭头", res == ACCEPT and out == "", (res, out))

    # 翻转分支：红蓝左右互换
    b6 = Board(5)
    b6.put(12, 6, BlueRedPuller(DOWN, True))
    check("翻转后红蓝走向互换", run(b6, "r")[2] == "" and run(b6, "b")[2] == "")

    # 桥：横向带子与纵向带子叠在一起，两个方向都直行
    b7 = Board(5)
    b7.put(12, 6, Bridge(over=Belt(RIGHT), under=Belt(DOWN)))
    b7.put(12, 7, Belt(DOWN))
    b7.put(12, 8, Belt(DOWN))
    check("纵向穿过桥", run(b7, "")[0] == ACCEPT)
    check("桥的朝向编码可逆", Bridge(facing=Bridge(over=Belt(RIGHT), under=Belt(DOWN)).facing)
          .code() == "i")

    # 存档码往返
    check("存档码往返", (lambda: (lambda bb: (bb.load(b.dump()), bb.dump() == b.dump())[1])(Board(5)))())
    code = "c12:6f3;i13:7f2;p12:8f3;q14:6f7;g12:7f3;"
    bb = Board(5)
    bb.load(code)
    check("官方格式存档码可解析", len(bb.cells) == 7 and bb.dump().count(";") == 5, bb.dump())


def endtoend():
    print("\n== 3. 端到端 ==")
    # 第 1 关随便一条向下的链就能过；MALEVOLENCE 会把长度 0..12 的串全跑一遍
    lv = LEVELS[0]
    b = Board(lv.dim)
    for y in range(1, lv.dim - 1):
        b.put(12, b.y0 + y, Belt(DOWN))
    res = scan_all(lv, b)
    check("第 1 关全枚举无弊端", res["enigma"] is None, res)
    check("枚举了 8191 条串", res["trials"] == 8191, res["trials"])
    check("累计时间 > 0", res["time"] > 0, res["time"])

    # 一台坏机器：带子朝上，机器人直接顶出盘面
    bad = Board(lv.dim)
    bad.put(12, 6, Belt(UP))
    res2 = scan_all(lv, bad)
    check("坏机器被 MALEVOLENCE 抓到反例", res2["enigma"] is not None, res2["enigma"])

    # 第 11 关（Milidogs，接受奇数）：判定必须与官方固定串一致
    lv = LEVELS[10]
    check("Milidogs 接受 brrrrbrb", lv.verdict("brrrrbrb", True, ""))
    check("Milidogs 拒绝 brrrrbbr", not lv.verdict("brrrrbbr", True, ""))

    # 二进制关：Soldiers = ×8（尾部补三个 r）
    lv = LEVELS[11]
    # 原版 toBinary 把最后一个字符当 bit0；trimBinary 会吃掉前导 r（前导零）
    check("Soldiers ×8 = 尾部补三个 r（前导零被 trim）",
          lv.expected("rbrbbrbr") == "brbbrbrrrr", lv.expected("rbrbbrbr"))
    # Officers = +1
    lv = LEVELS[12]
    check("Officers bbb(=7) → brrr(=8)", lv.expected("bbb") == "brrr", lv.expected("bbb"))
    # Metatron: A + B，绿分隔
    lv = LEVELS[30]
    check("Metatron bbgbr = 3+2 = 5 → brb", lv.expected("bbgbr") == "brb", lv.expected("bbgbr"))


def all_strings_safe():
    """每一关的判定函数，碰上 MALEVOLENCE 会枚举的所有串（含空串！）都不许抛异常。

    这一条是补上来的：AS3 里 `s.charAt(0)` / `s.slice()` 越界只会返回空串，
    Python 的 `s[0]` 直接 IndexError。RC Cars 的「首字符搬到最后」和 Robomecha 的
    「末字符搬到最前」当初就没判空，MALEVOLENCE 扫到空串当场把游戏崩掉。
    """
    from manufactoria.levels import malevo_strings
    bad = []
    for lv in LEVELS:
        for s in malevo_strings(lv):
            for accepted in (True, False):
                try:
                    lv.verdict(s, accepted, "")
                    lv.verdict(s, accepted, s)
                except Exception as exc:                       # noqa: BLE001
                    bad.append((lv.name, s, "verdict", repr(exc)))
            try:
                lv.expected(s)
            except Exception as exc:                            # noqa: BLE001
                bad.append((lv.name, s, "expected", repr(exc)))
    check("所有关卡 × MALEVOLENCE 全部测试串（含空串）判定不崩", not bad, bad[:4])

    # 空盘面：31 关各跑一遍完整 MALEVOLENCE 扫描，也不能崩（真实崩溃路径）
    crash = []
    for lv in LEVELS:
        b = Board(lv.dim)
        try:
            scan_all(lv, b)
        except Exception as exc:                                # noqa: BLE001
            crash.append((lv.name, repr(exc)))
    check("31 关空盘面跑完 MALEVOLENCE 扫描不崩", not crash, crash[:4])


if __name__ == "__main__":
    level_table()
    semantics()
    endtoend()
    all_strings_safe()
    print()
    if FAILED:
        print("失败 %d 项：%s" % (len(FAILED), FAILED))
        raise SystemExit(1)
    print("全部通过")
