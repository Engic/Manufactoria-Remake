# 判定器规范（judges）

状态：`v0.1.0` · 参考实现：`manufactoria/levels/astjudge.py`、`core/data/levels/*.json`
· 对应向量：`vectors/judges@0.1.0.jsonl`

「这台机器对不对」由每关一个判定器回答。判定器只看三样东西：**输入串、是否被接受、
机器留下的纸带**。它不看盘面布局，因此判定器是纯函数，可以逐条做成向量。

## JUDGE-1 两种形态

- **JUDGE-1.1 accept/reject 关**：`judge(s, accepted, out) = (cond(s) == accepted)`。
  `out` 不参与判定。即「该接受的接受了、该拒绝的拒绝了」就算对。
- **JUDGE-1.2 output 关**：必须先接受，再比输出：
  `accepted && norm(out) == norm(gen(s))`。`binary` 关的 `norm` 是「去掉前导 `r`」，
  非 binary 关 `norm` 是恒等。
- **JUDGE-1.3** 一关属于哪种形态是**关卡数据**决定的（`judge.kind`），不是代码分支。

## JUDGE-2 关卡数据

- **JUDGE-2.1** 关卡清单的唯一事实来源是 `core/data/levels/mainline.json`（28 关）与
  `bonus.json`（3 关隐藏关）。各实现（包括本仓库的 Python）都读同一份数据，不得各自写死。
- **JUDGE-2.2** 每条关卡记录的字段：`index`、`name`、`parents`、`dim`、`tools`、`malevo`、
  `mal_len`、`robot`、`binary`、`tests`、`desc`、`fluff`、`judge`。
- **JUDGE-2.3 `tests`** 是原版的固定测试串，也是 MALEVOLENCE 之外的最小验收集：
  任何实现在这些串上都必须与该关判定器一致。
- **JUDGE-2.4 `judge.ast`** 是判定条件的语言无关表达式树，`judge.kind` 说明它算布尔
  （`accept`）还是算新串（`output`）。树里只有 `op` 名与字面量参数，**没有任何对某种
  语言的引用**；`ref` 占位已在 2026-12-15 全部清除。op 全表见 JUDGE-6。
- **JUDGE-2.5** 任何一关的 `judge.ast` 改动必须同时更新 `judges` 向量；只换写法、
  不改语义的重构（如 `ref` → 真 AST）以「1923 条向量零 diff」为验收条件。

## JUDGE-3 二进制工具函数（三处一致）

- **JUDGE-3.1 `trim(s)`**：去掉所有前导 `r`。空串、全 `r` 串都归为空串。
- **JUDGE-3.2 `to_bin(s)`**：只看**前 31 位**，从尾部往前读，`b` 记 1、`r` 记 0；
  出现其它字符返回「非二进制」。空串视为 0。
- **JUDGE-3.3 `from_bin(v)`**：`v <= 0` 返回空串；否则大写序的二进制（`b` 为 1），
  **无前导零**。
- **JUDGE-3.4** 这三条是所有二进制关共用的地基，任何实现的 `trim/to_bin/from_bin`
  必须逐条对齐 `judges` 向量里带 `b`/`r` 的样例，不许自作聪明改成「补零到定长」。

## JUDGE-4 边界

- **JUDGE-4.1** 空输入串是合法输入，必须能判定（很多关的空串结论是「接受」）。
- **JUDGE-4.2** 含 `y`/`g` 的串在二进制关里不是二进制：`to_bin` 返回「非二进制」，
  判定器按关卡语义处理（通常是拒绝）。
- **JUDGE-4.3** 判定器不得抛异常；输入再怪也要给出布尔结果。
- **JUDGE-4.4** 判定器不得读盘面、存档、时间。

## JUDGE-5 调用约定

- **JUDGE-5.1** 判定器签名固定为 `(s, accepted, out) -> bool`；`out` 是引擎报的
  `tape_out`（字母串）。
- **JUDGE-5.2** `expected(s)`（仅 output 关有意义）返回「该关期望的输出串」，
  已按 `binary` 归一；accept/reject 关返回空串。
- **JUDGE-5.3** 自定义关不进官方进度，也不进 `judges` 向量；它们的判定由关卡串自带
  的规则决定（见 `share.md`）。

## JUDGE-6 op 全表（v0.1.0 共 24 个）

树里只有 `op` 名和**字面量参数**（字符串 / 整数 / 布尔 / 字符串数组 / 字符串映射），
没有嵌套表达式、没有函数引用。哪一关用哪个 op 看 `core/data/levels/*.json`（数据是真相）。

### 布尔类（`kind = "accept"`）

| op | 参数 | 语义 |
|---|---|---|
| `const` | `value` | 恒为 `value` |
| `prefix` | `sym` | 串非空且首字符是 `sym` |
| `suffix` | `text` | 串以 `text` 结尾（不够长即假） |
| `count_cmp` | `sym` `cmp` `value` | `count(sym)` 与 `value` 比较 |
| `count_ratio` | `sym` `vs` `factor` | `count(sym) == factor × count(vs)` |
| `not_contains` | `sym` | `sym` 不在串里 |
| `adjacent_distinct` | — | 相邻两字符都不同（空串、单字符为真） |
| `first_eq_last` | — | 长度 < 2，或首尾字符相同 |
| `palindrome` | — | 正读反读相同 |
| `halves_eq` | — | 偶数长，且前一半 == 后一半 |
| `bin_cmp` | `cmp` `value` | `(to_bin(s) or 0)` 与 `value` 比较 |
| `bin_pattern` | `kind` | `pow4`：恰好一个 `b` 后跟偶数个 `r`；`b_x_r_x`：x 个 `b` 接 x 个 `r`；`b_r_b`：x 个 `b`、x 个 `r`、x 个 `b` |
| `split_eq` | `sep` | 首个 `sep` 左右两段相同；没有 `sep` → 假 |
| `split_bin_cmp` | `sep` `cmp` | 首个 `sep` 左右两段当二进制比较；没有 `sep` → 假 |

### 生成类（`kind = "output"`）

| op | 参数 | 语义 |
|---|---|---|
| `rotate` | `by` | 左移 `by` 位（负数即右移，等价 `by mod len`；空串 → 空串） |
| `map_sym` | `table` `default?` | 逐字符查表；表里没有的用 `default`，`default` 也缺就保持原字符 |
| `wrap` | `prefix` `suffix` | 前后各接一段 |
| `append` | `text` | 末尾接一段 |
| `reverse` | — | 反转 |
| `only_sym` | `sym` | 只保留 `sym`，重复 `count(sym)` 次 |
| `sorted_by_sym` | `order` | 按 `order` 依次输出 `sym × count(sym)`，**不在 `order` 里的字符丢弃** |
| `insert_mid` | `text` | 插在 `len // 2` 处 |
| `bin_add` | `delta` | `from_bin((to_bin(s) or 0) + delta)` |
| `split_bin_add` | `sep` | 首个 `sep` 左右两段当二进制相加 |

- **JUDGE-6.1** `cmp` 只允许 `< <= > >= == !=` 六种。
- **JUDGE-6.2** 未登记的 op 一律按数据错误处理（`tools/check_levels.py` 会挡下来），不许
  「猜个近似语义」。
- **JUDGE-6.3** 空串必须能算出结果，不许抛异常（多数 `accept` op 在空串上是真，
  需要非空的会显式写出条件）。
- **JUDGE-6.4 `split_bin_add` 在「没有 `sep`」时故意保留原版怪癖**：原版拿
  `s.find("g")` 直接切片，取不到时是 `-1`——左段少最后一个字符、右段是整串。
  这条看着像 bug，但改了就和原版不一致，**不要"修"**。
