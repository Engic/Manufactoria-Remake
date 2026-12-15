# 寻优进度（自动生成，别手改）

口径：元件 = `Board.parts_used()`（和成功页 Total Parts、存档 parts 表一致）；时间 = MALEVOLENCE 总 tick（和成功页 TIME UNITS、存档 times 表一致）。
✅ = 该指标已证明最优（压到了 `opt/prover.py` 推出的下界），其余只是超过前一条纪录。

本轮开始：2026-12-15T17:32:25，跑了 28 关，新纪录 10 条。

| 关 | 关卡 | 盘面 | 最少元件 | 最快 tick | 记录数 | 最新一条 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Robotoast! | 5×5 | 3 ✅ | 57337 ✅ | 1 | base_0_1 |
| 2 | Robocoffee! | 5×5 | 3 ✅ | 40953 ✅ | 2 | base_1_2 |
| 3 | Robolamp! | 7×7 | 8 | 216763 | 7 | base_2_7 |
| 4 | Robofish! | 5×5 | 4 | 57337 | 1 | base_3_1 |
| 5 | Robobugs! | 9×9 | 11 | 57609 | 7 | opt_4_7（更少元件） |
| 6 | Robocats! | 9×9 | 11 | 356353 | 5 | base_5_5 |
| 7 | Robobears! | 9×9 | 17 | 344081 | 9 | opt_6_9（更少元件） |
| 8 | RC Cars! | 5×5 | 7 | 90097 | 1 | base_7_1 |
| 9 | Robocars! | 7×7 | 7 | 450557 | 1 | base_8_1 |
| 10 | Robostilts! | 9×9 | 9 | 104441 | 1 | base_9_1 |
| 11 | Milidogs! | 7×7 | 8 | 335862 | 5 | base_10_5 |
| 12 | Soldiers! | 9×9 | 7 ✅ | 122850 ✅ | 1 | base_11_1 |
| 13 | Officers! | 13×13 | 25 | 162534 | 4 | opt_12_4（更少元件） |
| 14 | Generals! | 13×13 | 25 | 151883 | 2 | opt_13_2（更少元件） |
| 15 | Robotanks! | 11×11 | 64 | 69258 | 2 | opt_14_2（更快） |
| 16 | Robospies! | 9×9 | 8 | 106554 | 1 | base_15_1 |
| 17 | Androids! | 9×9 | 14 | 118619 | 1 | base_16_1 |
| 18 | Robo-children! | 11×11 | 25 | None | 1 | base_17_1 |
| 19 | Police! | 13×13 | 54 | 839691 | 22 | base_18_22 |
| 20 | Judiciary! | 13×13 | 68 | 820695 | 1 | base_19_1 |
| 21 | Teachers! | 13×13 | 58 | 697815 | 1 | base_20_1 |
| 22 | Politicians! | 13×13 | 30 | None | 1 | base_21_1 |
| 23 | Academics! | 13×13 | 37 | 490497 | 1 | base_22_1 |
| 24 | Engineers! | 13×13 | 39 | 100445 | 1 | base_23_1 |
| 25 | Roborockets! | 7×7 | 7 | 450557 | 1 | base_24_1 |
| 26 | Roboplanes! | 7×7 | 7 | 44029 | 1 | base_25_1 |
| 27 | Rocket Planes! | 9×9 | 24 | 427989 | 1 | base_26_1 |
| 28 | Robomecha! | 11×11 | 23 | None | 1 | base_27_1 |
| 29 | Seraphim | 11×11 | 33 | 469644 | 7 | base_28_7 |
| 30 | Ophanim | 13×13 | 68 | 127116 | 1 | base_29_1 |
| 31 | Metatron | 13×13 | 82 | 151068 | 2 | opt_30_2（更快） |

## 已证明最优的记录（3 条）

- **Robotoast!（lvl 1）** 3 元件 / 57337 tick —— 元件已到下界 3：入口到出口曼哈顿距离 4，每 tick 走一格，路上 3 个中间格必须摆元件；时间已到下界 57337：8191 个必接受串 × 7 tick + 0 个必拒绝串 × 1 tick
- **Robocoffee!（lvl 2）** 3 元件 / 40953 tick —— 元件已到下界 3：入口到出口曼哈顿距离 4，每 tick 走一格，路上 3 个中间格必须摆元件
- **Soldiers!（lvl 12）** 7 元件 / 122850 tick —— 元件已到下界 7：入口到出口曼哈顿距离 8，每 tick 走一格，路上 7 个中间格必须摆元件；时间已到下界 122850：8190 个必接受串 × 15 tick + 0 个必拒绝串 × 1 tick

## 每一关的最优记录是怎么来的

### Robobugs!（lvl 5）
- `opt_4_5` 更快：21 元件 / 57609 tick —— 改了 4 处朝向（11,5、13,5、11,4、13,4）：主路径少绕格子，单串少走 tick；总 tick 57705 → 57609（省 96，平均每串省 0.01）；元件 21 → 21。（截图 shots/optimized/lvl05_robobugs_time.png）
- `opt_4_6` 更少元件：20 元件 / 57609 tick —— 删掉 1 个元件（Conveyor@10,6）：删后 8191 条被测串判定仍然全对（该接受的接受、该拒绝的拒绝），它们在必经路径上是多余的；元件 21 → 20。（截图 shots/optimized/lvl05_robobugs_parts.png）
- `opt_4_7` 更少元件：11 元件 / 57609 tick —— 删掉 9 个元件（Conveyor@10,4、Conveyor@14,4、Conveyor@10,5、Conveyor@14,5、Conveyor@14,6、Conveyor@10,7、Conveyor@11,7、Conveyor@13,7、Conveyor@14,7）：删后 8191 条被测串判定仍然全对（该接受的接受、该拒绝的拒绝），它们在必经路径上是多余的；元件 20 → 11。（截图 shots/optimized/lvl05_robobugs_parts.png）

### Robobears!（lvl 7）
- `opt_6_7` 更快：29 元件 / 344081 tick —— 改了 2 处朝向（11,4、13,4）：主路径少绕格子，单串少走 tick；总 tick 376849 → 344081（省 32768，平均每串省 4.00）；元件 29 → 29。（截图 shots/optimized/lvl07_robobears_time.png）
- `opt_6_8` 更少元件：27 元件 / 344081 tick —— 删掉 2 个元件（Conveyor@9,5、Conveyor@10,7）：删后 8191 条被测串判定仍然全对（该接受的接受、该拒绝的拒绝），它们在必经路径上是多余的；元件 29 → 27。（截图 shots/optimized/lvl07_robobears_parts.png）
- `opt_6_9` 更少元件：17 元件 / 344081 tick —— 删掉 10 个元件（Conveyor@9,4、Conveyor@10,4、Conveyor@14,4、Conveyor@15,4、Conveyor@15,5、Conveyor@9,6、Conveyor@15,6、Conveyor@9,7、Conveyor@11,7、Conveyor@13,7）：删后 8191 条被测串判定仍然全对（该接受的接受、该拒绝的拒绝），它们在必经路径上是多余的；元件 27 → 17。（截图 shots/optimized/lvl07_robobears_parts.png）

### Officers!（lvl 13）
- `opt_12_4` 更少元件：25 元件 / 162534 tick —— 删掉 1 个元件（Blue Writer@9,4）：删后 1022 条被测串判定仍然全对（该接受的接受、该拒绝的拒绝），它们在必经路径上是多余的；元件 26 → 25。（截图 shots/optimized/lvl13_officers_parts.png）

### Generals!（lvl 14）
- `opt_13_2` 更少元件：25 元件 / 151883 tick —— 删掉 1 个元件（Red Writer@8,1）：删后 1013 条被测串判定仍然全对（该接受的接受、该拒绝的拒绝），它们在必经路径上是多余的；元件 26 → 25。（截图 shots/optimized/lvl14_generals_parts.png）

### Robotanks!（lvl 15）
- `opt_14_2` 更快：64 元件 / 69258 tick —— 改了 1 处朝向（14,11）：主路径少绕格子，单串少走 tick；总 tick 71082 → 69258（省 1824，平均每串省 1.78）；元件 64 → 64。（截图 shots/optimized/lvl15_robotanks_time.png）

### Metatron（lvl 31）
- `opt_30_2` 更快：82 元件 / 151068 tick —— 改了 2 处朝向（8,6、8,5）：主路径少绕格子，单串少走 tick；总 tick 151220 → 151068（省 152，平均每串省 0.29）；元件 82 → 82。（截图 shots/optimized/lvl31_metatron_time.png）

