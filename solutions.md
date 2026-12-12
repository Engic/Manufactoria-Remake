# 关卡解法存档

记录已核对可通的关卡答案。每条都标了验证数据（引擎实测，不是猜的）。

---

## 20 Judiciary!

- 规则：接受偶数长度、且**前半段与后半段完全相同**的串（即 `w w` 形式）。空串接受。
- 盘面：13×13，68 个元件。
- 出处：原版社区解法，Joel Dettweiler 设计（Nayuki 的 Manufactoria 解法页收录为第 20 关）。
  思路是「Police!（用黄色在中点插分隔）+ Seraphim（两段交替剥首字符比对）」两套机制的拼接。
- 元件构成（成功页统计，可自检）：B/R Branch 11、Blue Writer 8、Conveyor 24、
  G/Y Branch 10、Green Writer 1、Red Writer 8、Yellow Writer 6。

### 验证（本引擎实测）

| 项目 | 结果 |
| --- | --- |
| MALEVOLENCE（长度 0–10 的全部偶数串，1365 条） | 全对，无反例 |
| 总 tick | 820695（< 1000000 耐心上限，不会弹「OUT OF PATIENCE」） |
| 平均 / 最慢 | 601.24 / 747 tick（最慢串 `bbbbbbbbbb`） |
| 固定测试 `bbbrbbbr` / `rbbbrb` | 前者接受、后者拒绝，判定正确 |
| 真流程跑到底 | 到达 Success!，Total Parts 68，Best 68 |

### 分享串（主菜单 → Load a level → 粘贴 → Enter）

```
?lvl=20&code=r13:1f3;r15:4f0;r12:9f1;r14:9f1;r9:10f3;r7:10f3;r9:8f1;r12:6f0;y12:2f2;y14:2f3;y13:6f2;y11:6f3;y13:10f2;y8:9f3;b13:3f1;b13:4f2;b12:4f0;b12:7f3;b9:6f3;b7:12f1;b9:12f1;c9:13f2;c10:13f2;c11:13f2;c10:10f1;c8:10f3;c6:10f1;c7:9f2;c9:9f0;c11:8f2;c12:8f2;c11:5f3;c11:4f3;c15:3f0;c16:3f0;c16:4f1;c16:5f1;c16:6f1;c16:7f1;c16:8f1;c14:5f0;c14:6f3;c14:10f1;q8:13f7;q10:11f0;q6:11f6;q8:7f6;q11:7f3;q13:7f0;q13:9f4;b14:7f3;p13:8f6;p14:8f6;p14:4f3;p13:2f2;p7:11f4;p9:11f2;p8:11f7;p6:9f5;p10:9f5;c10:7f0;c8:8f3;q15:8f3;q13:5f3;p12:5f0;g14:3f3;q8:12f2;p9:7f0;
```

（原版存档码语法：`元件+列:行+f朝向`，朝向 0 左 / 1 上 / 2 右 / 3 下，+4 表示镜像。
本机用到的字母：`c` Conveyor、`p` B/R Branch（读下一个符号、按红/蓝分岔）、`q` G/Y Branch
（按绿/黄分岔）、`b` Blue Writer、`r` Red Writer、`y` Yellow Writer、`g` Green Writer。）

### 画面

- 盘面成品：`shots/20_judiciary.png`（4 倍渲染）
- 通关画面：`shots/21_judiciary_success.png`
