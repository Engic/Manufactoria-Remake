# 关卡数据：怎么描述一关，以及 MALEVOLENCE 的策略到底是什么

> **状态（2026-12-15）**：本文是设计记录，落地形态已经和当时不同——
> 关卡数据现在外置在 `core/data/levels/*.json`，判定器是 `judge.ast` 表达式树
> （解释器 `manufactoria/levels/astjudge.py`），`mainline.py` / `bonus.py` 已删除。
> 读到 `spec(...)`、`MAIN`、`BONUS` 之类的东西，都按历史记录看；现行说明见 `README.md`
> 的「关卡数据」一节与 `core/spec/judges.md`。
>
> 这份笔记是为「关卡数据外置成可增删模块」那步做的设计记录。
> 事实来源：`ref/src/Manufactoria-master/Malevolence/MalevolenceState.as`、
> `Level.as`、`Manufactoria.as`（原版 AS3）＋ 现有 `manufactoria/levels.py`、`engine.py`。

## 一、MALEVOLENCE 不是「分析玩家布局」，是「穷举 + 逐串实跑」

原版 `MalevolenceState.engineerMalevolence()`（AS3 第 55 行起）的做法：

1. 对所有长度 `0 .. stringTestLength` 的 `b/r` 串做**逐层扩展枚举**（先 `b` 后 `r`，长串按父串顺序）；
2. 每个候选串先过这一关的 `malevoTest` 过滤器，决定要不要真跑；
3. 真跑的：把串装进纸带，用 `Malevobot` 在玩家机器上**跑一遍**（每格 1 tick，单串有 tick 上限）；
4. 一旦超时、或输出不符合这一关的 `acceptanceTester`，就把该串记成 `MALEVOLENCE_ENIGMA` 并中止
   —— 这就是玩家看到的「找到弱点」；
5. 全部跑完没抓到反例 → "THE MALEVOLENCE ENGINE HAS FOUND NO FLAW!"。

所以它是**黑盒试跑**，不读布局、不做静态分析。所谓「针对布局找弱点」是实现效果：你机器哪里考虑不周，
总有一个短串能把它撞出来。代价是枚举规模随长度指数涨，所以每关才需要「测多长 + 怎么筛」。

## 二、一关的 MALEVOLENCE 策略只有三个旋钮

| 旋钮 | 现字段 | 含义 |
| --- | --- | --- |
| 测多长 | `mal_len`（原版 `malevolenceLength`） | 枚举的最大串长，决定穷举规模 |
| 怎么筛 | `malevo`（原版 `malevoTest` 函数指针） | 命名过滤器，见下表 |
| 判对错 | `judge`（原版 `acceptanceTester` / `outputGenerator`） | 逐串判「这串本应被接受/拒绝、该输出什么」 |

原版一共就 5 个过滤器（`Level.as` 57–81 行），全部是「要不要测这一串」的谓词：

| 名字 | 规则 | 用在哪 |
| --- | --- | --- |
| `default` | 全测（含空串） | 第 0–9、16–17、20–27 关 |
| `binary` | 非空串才测 | Milidogs!…Robospies! 等二进制关 |
| `even` | 只测偶数长度 | Police!、Judiciary! |
| `gt0` | 只测含 `b` 的串（即数值 > 0） | Generals! |
| `multi` | 每个串在每个位置插一个 `g`，插出来的都测 | Seraphim / Ophanim / Metatron |

现关卡的取值分布可以直接跑出来核对：

```
python -c "from manufactoria.levels import LEVELS; [print(i, lv.name, lv.mal_len, lv.malevo) for i, lv in enumerate(LEVELS)]"
```

## 三、原版唯一一处「写死」的特例

`MalevolenceState.as` 第 104–116 行：若当前关是 **Robo-children!** 或 **Androids!**，枚举跑完后再额外
跑两条 120 长串（60 个 `b` + 60 个 `r`；61 个 `b` + 59 个 `r`），用来抓「只对长度 ≤ 12 正确」的机器。

这不是策略，是补丁；而且这两个关卡名是硬编码的 `levelsByName[...]` 查表。
**当前 Python 端口尚未复刻这两条长串**（属已知差异，接入时记进 README 的差异表）。

## 四、现在的形态（v2.0.0 重构第二步，已实现）

原则：**只把「参数和名字」放进数据，把「怎么跑」留在引擎里**。落地后是这样：

```
manufactoria/levels/
  model.py        Level 数据类、PROTO..FULL 工具档位、TOOL_TIPS、
                  accept() / produce() 判定构造器、trim/to_bin/from_bin、spec()
  malevolence.py  FILTERS 表（default/binary/even/gt0/multi）+ malevo_strings()
                  + register_filter()  ← 加新筛法只加一个谓词
  mainline.py     MAIN = [spec(...), ...]   主线 28 关，一行一关
  bonus.py        BONUS = [spec(...), ...]  隐藏 3 关
  __init__.py     拼起来编号、BY_NAME、CUSTOM 槽位、get/label/tag/is_custom
  engine.py       malevo_scan()：通用试跑器（不在 levels 里）
```

一关就是一条 `spec(...)`，判定用构造器（不是裸 lambda 字符串，也不是"一行代码"）：

```python
spec("Robobears!",
     "ACCEPT: Strings that begin and end with the same color!",
     "Enormous metal polar bears! ...",
     ["Robocats!"], 9, BASIC, 12, ["brbrrrbrrrbrb", "brbrrrbrrrbbr"],
     accept(lambda s: len(s) < 2 or s[0] == s[-1]), "bearbot")
```

参数依次是 `name, desc, fluff, parents, dim, tools, mal_len, tests, judge, robot`，
后面两个可选 `binary=` / `malevo=`。**加一关**＝在表里加一条（列表位置就是关卡号，
记得改后面关卡的 `parents`）；不加 META、不动引擎、不动界面。

- `malevo` 存**名字**，由 `levels/malevolence.FILTERS` 提供注册表；要加新筛法就
  `register_filter("odd", fn)`，数据里写 `malevo="odd"` —— 手机端/其他语言移植时
  只需照抄这 5 个谓词。
- `judge` 存「判定构造器」而不是 lambda 源码：判定本身是语言级逻辑，硬塞进数据会变成
  字符串代码，既不能静态检查也没法移植。
- 若将来要复刻第三节那两条长串，给 `spec` 加一个可选字段
  `extra=["b"*60+"r"*60, "b"*61+"r"*59]`，只在这两关填 —— 特例退回数据，
  代码里不再有 `if name ==`。
- 自定义关（编辑器）本来就不走枚举：`malevolenceLength = -1`，直接跑玩家自己列的 `tests`。

一句话：MALEVOLENCE 的「策略」已经完全数据化（长度 + 过滤器名 + 判定构造），
代码里只剩一个**通用试跑器** `engine.malevo_scan()` 和几个**命名谓词**。
