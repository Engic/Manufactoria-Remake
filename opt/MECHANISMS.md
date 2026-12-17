# 机制等价（拓扑同构）判定

**为什么要它**：元件数与 tick 只是「这个机制打磨得多好」的分数。换一套拓扑的机器即使

现在更笨，优化上限也可能低得多。所以机制不同就该留在库里当种子，不能因为没破纪录就丢。

## 判据（用户定义，实现照此）



* **节点**：入口（Source）、出口（Destination）、分支器（Puller）、打点器（Pusher）、放弃点。

* **边**：传送带只当连线；**桥不建节点**（它只是两条互不干扰的线，原地穿过去）。

* **端口语义**（决定边能不能互换）：



| 节点  | 端口                                                                        |
| --- | ------------------------------------------------------------------------- |
| 分支器 | 四条边**全不等价**：`r` / `b` / `g` / `y` 四个色口 + 直落口（直落口对 r/x 与 g/y 是同一侧，合并记 `-`） |
| 打点器 | 一条出边（朝自己 facing），三条入边**等价**（复刻引擎里 `Pusher.direct` 与来向无关）                  |
| 入口  | 一条出边                                                                      |
| 出口  | 三条入边**等价**                                                                |
| 放弃点 | 四条入边**等价**（所有「指向空格 / 盘外」的线并成同一个汇点）                                        |



* **色口方向**（与 `opt/motif.py:puller_routes` 对拍过，facing 0 = 左 1 = 上 2 = 右 3 = 下）：

  不翻转 `r→facing+3`、`b→facing+1`、`g→facing+3`、`y→facing+1`，灰口直落 `facing`；

  翻转位（facing≥4）只把两个色口对调，灰口不动。

* **镜像**：默认等价（整机 r↔b、g↔y 对调后算同一机制），`mirror=False` 时按不同算。

几何形状、线长、走线绕法**一律不算差异**—— 只看这张带端口标签的图是否同构。

## 实现

`opt/topology.py`



1. `graph(index, code)`：解码机器 → `types`（节点类型）+ `out`（端口 → 目标节点）。

   沿线走，遇分支器 / 打点器 / 出口 / 空格就停当前段。

2. `signature(index, code)`：1-WL 颜色细化，得到**机制指纹**。指纹不同 ⇒ 一定不同机制；

   指纹相同再走 `_iso()` 回溯精确同构（端口标签参与匹配）。

3. `register/save/load`：机制库 `solutions/mechanisms.json`，每关每机制留一台代表。

4. `seeds(index, limit, exclude, prefer_worst)`：给搜索当额外种子；`exclude` 传现纪录，

   同机制的代表会被剔掉，只留「另一套拓扑」。

5. `diversify(index, budget)` / CLI `--diversify`：从现纪录出发走一步变体，通关且机制新的收进库。

## 接入点



* `opt/agent.py` 每关取种子时：`topology.seeds(index, limit=3, exclude=seeds)`，日志打 `+ N 台异机制种子`。

* 新纪录落库后自动 `topology.register(...)`，日志打 `+ 新机制（这关第 K 种）`。

* 库坏了只打日志，不影响搜索。

## 命令



```
.\.venv\Scripts\python.exe -m opt.topology --scan                  # 全库扫描，重写机制库
.\.venv\Scripts\python.exe -m opt.topology --index 10              # 看某关每台机器的指纹
.\.venv\Scripts\python.exe -m opt.topology --index 10 --diversify --budget 200
.\.venv\Scripts\python.exe -m opt.tests                            # OPT-24/25/26/27
```

## 现状（2026-12-17 修正端口方向后重扫）

110 台机器 → 85 种机制（旧版把方向表写错，虚报成 29 种）。机制多的关：

Police! 25 台 / 19 种、Teachers! 9/8、Seraphim 10/6、Robotanks! 6/5、Robolamp! 7/5、Robobugs! 5/5。

**一条实测结论**：一步变体（trimmer / 改线）几乎不产生新机制 ——Milidogs 跑 40 次评估、

8 台通关、新机制 0 种。真正的新机制只能来自结构重组或提案器给的全新机器，所以

`diversify` 的价值在于「确认邻域没漏」，不是主力。

## 已知坑



* 引擎 `DELTA` 顺序是 **0 = 左 1 = 上 2 = 右 3 = 下**（不是上下右左），写成后者会让所有线直接判成放弃。

* 翻转位只对调两个色口，灰口不跟着转。

* `decode_solution` 会把 bbox 顶行中点强设成 Source，测试摆瓦片时要避开顶行。