# MALEVOLENCE 规范（malevolence）

状态：`v0.1.0` · 参考实现：`manufactoria/levels/malevolence.py`、`manufactoria/engine.py:malevo_scan`

这一节回答一个常见误解：**原版不分析你的布局**。它不认识「你这台机器大概想干嘛」，
没有布局启发式，也没有搜索你的弱点。它只做一件事：按固定顺序穷举一串测试串，
一条一条真跑，谁跑不对就把它当反面教材。

## MALEV-1 策略

- **MALEV-1.1** 测试串集合 = 所有长度 `0..mal_len` 的 `b`/`r` 串，按固定顺序枚举，
  每条经关卡指定的**过滤器**摊成一个或多个实际要跑的串。
- **MALEV-1.2** 每串交给引擎真跑，用该关判定器判对错。**第一条**判错（或超时）的串
  记为 ENIGMA，扫描立即结束。
- **MALEV-1.3** 全部通过则 `enigma = null`，并报总 tick 数、试了多少串、最慢那串。
- **MALEV-1.4** 因此「策略」完全落在三个数据旋钮上：`mal_len`（测到多长）、
  `malevo`（过滤器名）、`judge`（判定器）。加关卡不需要动扫描器。

## MALEV-2 枚举顺序（必须逐条一致）

- **MALEV-2.1** 从空串开始，逐层扩展：第 `i` 层的串 = 第 `i-1` 层每个串后面依次接
  `b`、`r`。等价于长度优先、同长度内按父串顺序、先 `b` 后 `r`。
- **MALEV-2.2** 空串只出现一次（`i=0` 时）。
- **MALEV-2.3** 顺序会改变 ENIGMA 是哪一个、以及总 tick 数，所以顺序是契约的一部分。

## MALEV-3 过滤器（v0.1.0 共五种）

| 名 | 摊成什么 | 原始用途 |
|---|---|---|
| `default` | `[s]` | 逐串都测 |
| `binary` | `[s]`，空串不测 | 二进制关 |
| `even` | `[s]`，仅偶数长度 | 成对结构 |
| `gt0` | `[s]`，仅含至少一个 `b` | 排除前导零那一串 |
| `multi` | `[s[:i] + "g" + s[i:] for i in 1..len(s)-1]` | 绿符号插入关；长度 < 2 时不测 |

- **MALEV-3.1** 过滤器签名 `(level, s) -> [待测串]`，返回空列表表示这条跳过。
- **MALEV-3.2** 过滤器只做「串变换」，不得跑引擎、不得看盘面。
- **MALEV-3.3** 新增过滤器必须在 `core/data/levels/schema.json` 的 `malevo` 枚举里登记，
  并在本表补一行 + 补向量；否则数据校验会挡下来。

## MALEV-4 预算

- **MALEV-4.1** 单串上限 `TEST_TICKS = 100000`；整体预算 `TIMEOUT_TICKS = 1000000`。
- **MALEV-4.2** 预算按 tick 累计扣减，**不是墙钟**。剩余预算小于单串上限时，以剩余为准。
- **MALEV-4.3** 预算耗尽 → `timed_out = true`、`time = 1000000`、`enigma = null`
  （与「被判错」区分开：预算耗尽是超时，不是反例）。
- **MALEV-4.4** 某串跑出 TIMEOUT → 也按 ENIGMA 处理，且 `timed_out = true`。

## MALEV-5 结果字段

`{"time", "trials", "slowest", "slowest_str", "enigma", "timed_out"}`

- **MALEV-5.1** `time` 是累计 tick（超时时强制等于 `TIMEOUT_TICKS`）。
- **MALEV-5.2** `slowest` / `slowest_str` 是**已跑完且判对**的串里 tick 最多的那一个。
- **MALEV-5.3** `trials` 是实际跑过的串数（含判错那一条）。
- **MALEV-5.4** 成绩展示把 tick 当秒，格式 `m:ss`（`time // 60` 与 `time % 60`）。

## MALEV-6 可交互性

- **MALEV-6.1** 扫描必须能分批推进（每批约 60000 tick 回报一次进度），UI 才能画进度条；
  分批不得影响最终结果。
- **MALEV-6.2** 扫描是纯函数式的：同样的（盘面, 关卡数据）→ 同样的结果字典。
