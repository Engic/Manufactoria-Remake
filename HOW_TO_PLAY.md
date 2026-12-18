# 游戏说明 · How to Play

**中文** | [English](#english)

***

## 中文

### 目标

每关搭一台串处理机，控制机器人沿流水线走完。

### 符号串

共四种符号：红、蓝、黄、绿。机器人只能读到“头部”符号，也就是串的第一个符号。

### 关卡要求

两类：接受满足某条件的输入串（如红蓝数量相同）；或要求输出串是输入串的某种变换（如把首符号移到末尾）。

### 零件

* **传送带**：直行，不改变串。

* **红蓝分支**：按头部颜色转向。红或蓝 → 转向并消耗该符号；黄、绿或结束符 → 直通，不消耗。

* **黄绿分支**：规则同上，只是对应黄、绿。

* **写入器（红 / 蓝 / 黄 / 绿）**：只能直通；每经过一次，在串尾追加一个该色符号。

### 运行与判定

点 Run，入口吐出一个机器人。走到出口 → 该串被接受；停在棋盘中间的空格 → 被拒绝。

### 变换关

机器人不能落在空格上，必须走到出口；到达出口时，剩余的串必须满足关卡要求的变换。

***

## English

### Goal

Build a tape machine each level and route the robot through your pipeline.

### The Tape

Four symbols: red, blue, yellow, green. The robot only reads the *head* — the first symbol of the tape.

### Level Goals

Two kinds: accept strings that meet a condition (e.g. equal numbers of red and blue), or output the input transformed in some way (e.g. move the first symbol to the end).

### Parts

* **Conveyor**: moves straight; leaves the tape untouched.

* **Red/Blue branch**: turns on the head color. Red or blue → turn and consume it; yellow, green or end-of-tape → pass straight, no consumption.

* **Yellow/Green branch**: same rule, keyed to yellow and green.

* **Writer (red / blue / yellow / green)**: straight only; each pass appends one symbol of its color to the tail of the tape.

### Run and Verdict

Press Run; a robot emerges from the entrance. Reaching the exit → the string is accepted; stopping on an empty cell → rejected.

### Transform Levels

The robot must never die mid-board — it has to reach the exit, and the remaining tape must match the required transformation.
