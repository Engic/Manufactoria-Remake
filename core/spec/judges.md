# 判定器规范（judges）

状态：`v0.1.0` · 参考实现：`manufactoria/levels/model.py`、`manufactoria/levels/{mainline,bonus}.py`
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
  `bonus.json`（3 关隐藏关）。各实现读同一份数据，不得各自写死。
- **JUDGE-2.2** 每条关卡记录的字段：`index`、`name`、`parents`、`dim`、`tools`、`malevo`、
  `mal_len`、`robot`、`binary`、`tests`、`desc`、`fluff`、`judge`。
- **JUDGE-2.3 `tests`** 是原版的固定测试串，也是 MALEVOLENCE 之外的最小验收集：
  任何实现在这些串上都必须与该关判定器一致。
- **JUDGE-2.4 `judge.ast`** 是判定条件的语言无关表达式树；`judge.spec_ref` 指向本文件中
  对应的条款。v0.1.0 期间 `ast` 为 `{"op":"ref","impl":"python","id":"lvl.N"}` 形式的
  **占位引用**，语义由参考实现按 `lvl.N`（1 基）给出；第二步把这些引用换成真 AST
  （`op` 取 `len / count / eq / and / or / palindrome / sorted / binary / shift ...`），
  换完之后 `ref` 全部消失，判定器才算真正语言无关。
- **JUDGE-2.5** 换 AST 期间，任何一关的 `judge.ast` 改动必须同时更新 `judges` 向量，
  并保证 1923 条现有向量**零 diff**（语义不变的证据）。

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
