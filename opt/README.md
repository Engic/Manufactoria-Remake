# opt/ —— 关卡解法寻优 agent

把 `Manufactoria-Save.json` 里的成功解法合进版本库，然后在每条关卡上持续找
「更少元件」或「更快」的解法，破了纪录就落记录、出截图、自动提交。

## 指标口径（和游戏内一致，可直接对比）

| 指标 | 取法 | 游戏里对应 |
| --- | --- | --- |
| 元件数 `parts` | `Board.parts_used()` | 成功页 Total Parts；存档 `parts` 表 |
| 时间 `time` | `engine.scan_all()["time"]` | 成功页 TIME UNITS；存档 `times` 表 |

一条解法算「通关」要求：关卡自带 `tests` 全对 **且** MALEVOLENCE 扫完全部串无反例、不超时。

## 目录与产物

```
opt/core.py        接入层：机器码 ↔ 盘面 ↔ 引擎/无头截图（复用一个无头 Game 出 4 倍图）
opt/prover.py      最优判定：只出能证明的结论（见下）
opt/search.py      搜索算子：trim（删元件）、polish（转朝向/搬格）、mutate（随机变异）
opt/cleanup.py     冗余清理：把机器删到删不动、合并「同一台机器的多个版本」
opt/selfcheck.py   自检：库里每条机器都零冗余、成绩与记录一致
opt/records.py     记录库读写 + 纪录保持者判定（元件线与时间线各自独立）
opt/baseline.py    从存档导入基线
opt/savesync.py    存档增量同步：每轮把玩家新存进存档的解法合进来
opt/aibrain.py     AI 提案层：把题面整理给模型，收它写的新机器
opt/lessons.py     经验库：把每次实跑结果变成 verdict + 经验，下一轮注回题面
opt/trace.py       失败串的压缩轨迹：停因/终点/末步/热格/循环（对拍 engine.run）
opt/sandbox.py     AI 写盘面程序的沙箱（Canvas + AST 白名单 + 子进程超时）
opt/notify.py      站内通知事件流（不发飞书）
opt/agent.py       一轮/常驻循环，破纪录就提交

solutions/records.json          唯一事实来源（记录库）
solutions/baseline_solutions.py 存档基线快照（生成物）
solutions/record_solutions.py   记录库的 Python 镜像（生成物）
shots/baseline/                 存档基线的封面截图（每关两位纪录保持者）
shots/optimized/                agent 找到的新纪录截图，命名 lvlNN_<关>_<record_id>_<元件>p_<tick>t.png
opt/REPORT.md                   进度报告（每轮重写）
opt/notifications.jsonl         破纪录事件流（一条一行）
opt/brain/lessons.jsonl         经验库（每条一行，gitignore；可读版 lessons.md）
opt/agent.log                   常驻运行日志
```

## 零冗余规则（硬约束）

**记录库里保存的每一台机器都必须一个冗余元件都没有**——所谓冗余，是指
「删掉它以后全部被测串判定仍然全对」。`search.trim()` 在评估预算见底时会当场收工，
被截断的中间结果可能带着几个永远走不到的元件，所以：

1. 每条记录进库前，`agent.make_recorder()` 先跑一遍 `cleanup.sweep()`（预算 6000，
   整趟重扫到删不动为止），按删净后的机器算成绩；
2. 清理后机器码完全相同的记录 = 同一台机器，只留成绩最好/最新那一条，
   其余写进它的 `merged_duplicates` 里留痕，**不再单独保存含冗余的写法**；
3. 拓扑不同的旧解法（比如存档 29 元件与后来 15 元件那台是两台不同的机器）
   **不因新纪录而删除**，都留在库里；
4. 任何时刻跑 `python -m opt.selfcheck` 都能复验这两条，异常退出码 1。

`sweep()` 是目前唯一的「冗余」判定口径：只认「删了还全对」这种可验证的冗余，
不猜、不靠人工判断。

存档 `Manufactoria-Save.json` **只读、不进 git**（`.gitignore` 里已忽略）；
`baseline_solutions.py` 就是它的版本化替身。

## 每轮自动合入存档里新存的解法（savesync.py）

`run_pass()` 开跑前会先调一次 `savesync.sync()`：把玩家自己在游戏里新存进
`Manufactoria-Save.json` 的解法合进记录库，然后照旧「删净冗余 → 出图 → 提交」。
所以玩家在游戏里通关存盘，最多一小时内就会出现在版本库里。

- **判重按机器码**：规范化（先 y 后 x 排序、丢坏块）后跟本关已有记录的 code 比。
  存档的历史条数是滚动截断的，用条数差判断会误判，所以只认机器码。
- **删净后的机器**与库里某台相同 ⇒ 视为同一台，只记一行日志、不重复入库
  （冗余版与删净版绝不并存）。
- 只是「多一台正确解法」而没破纪录的，`surpassed_record_id` 留空、说明里写明
  「成绩没超过现有纪录，作为另一台正确解法保留」，不进通知流（免得吵）。
- 真破了纪录的，照常写 `notifications.jsonl`（`source="save_sync"`）并出截图。
- 本引擎跑不过的存档条目进 `opt/savesync_seen.json` 黑名单，不再每轮重跑；
  引擎修了以后用 `--reset-rejected` 重试。
- 存档 `parts` / `times` 表若刷新了、但对应机器已不在历史里，补一条 `save_metadata`
  守擂记录（低于理论下界或 ≥1,000,000 的照旧当无效）。
- `Manufactoria-Save.json` 全程只读，同步过程不会写回存档（截图用 `opt/_shotsave.json`）。

## 记录字段

```
record_id             base_<关号>_<序号> / opt_<关号>_<序号>
code                  机器码（空 = 只有成绩，机器已不在存档历史里）
parts / time          元件数 / MALEVOLENCE 总 tick
ok                    本引擎复跑是否通关
source                save_history | save_metadata | agent_search
tags / is_proven_optimal / proof
                      只在下界被证明时打：min_component / fastest（可并列）
surpassed_record_id   这条超越了哪些旧纪录（元件线、时间线各一条，可两条都有）
shot / comment        截图路径 / 为什么更快或更少元件
```

## 命令

```powershell
cd D:\!Engic!\Manufactoria
$env:SDL_VIDEODRIVER='dummy'; $env:SDL_AUDIODRIVER='dummy'

.\.venv\Scripts\python.exe -m opt.baseline            # ① 导入存档基线（只做一次/存档更新后再跑）
.\.venv\Scripts\python.exe -m opt.savesync            # ①' 只把存档里新加的解法合进来（--dry 只看不动）
.\.venv\Scripts\python.exe -m opt.agent --pass        # ② 跑一轮（默认 6 关；每轮自动先跑 savesync）
.\.venv\Scripts\python.exe -m opt.agent --pass --levels 31 --budget 200   # 全线跑一轮
.\.venv\Scripts\python.exe -m opt.agent --loop        # ③ 常驻：一轮跑完睡 3600 秒
.\.venv\Scripts\python.exe -m opt.priority            # 只看优先级排名和本轮预算怎么分（不搜）
.\.venv\Scripts\python.exe -m opt.notify              # 看还没汇报过的破纪录事件
.\.venv\Scripts\python.exe -m opt.notify --ack        # 汇报后把游标推到现在
.\.venv\Scripts\python.exe -m opt.cleanup --dry       # 体检：库里哪些机器还带冗余元件（不写盘）
.\.venv\Scripts\python.exe -m opt.cleanup --reshot    # 清理 + 合并同机版本 + 重出截图
.\.venv\Scripts\python.exe -m opt.selfcheck           # 自检：零冗余 + 成绩一致（异常退出码 1）
.\.venv\Scripts\python.exe -m opt.lessons             # 看经验库（--level 14 只看某关，--stats 统计）
.\.venv\Scripts\python.exe -m opt.aibrain --check-doc # 核对元件说明与引擎源码是否仍然一致
.\.venv\Scripts\python.exe -m opt.motif --level 30    # 看某关被切成哪些段、放弃点在哪、ASCII 图
.\.venv\Scripts\python.exe -m opt.motif --catalog     # 重生成子结构目录 opt/motifs.md / .json
.\.venv\Scripts\python.exe -m opt.structural --level 30 --code "..."  # 只列某台机器的结构候选，不跑
.\.venv\Scripts\python.exe -m opt.structural --sweep  # 全库扫一遍结构算子命中率（--fold 全开）
.\.venv\Scripts\python.exe tools\opttest.py           # 单跑寻优包用例（OPT-01…19）
.\.venv\Scripts\python.exe -m opt.propose --index 10 --src opt\proposals\lvl11_pingpong.py  # 评估一台手写候选
.\.venv\Scripts\python.exe -m opt.propose --index 10 --src ... --submit <req_id>           # 过关就写进 outbox
```

`--index` 是 **0 起**的内部序号（与 `opt/brain/inbox/*.json` 的 `level_index` 同口径，
显示用的「lvl N」= index+1）。混用会把 Milidogs 打成 Soldiers，`OPT-18` 钉住了这一点。

常驻进程用 `opt\start_agent.cmd` 拉起（隐藏窗口，输出进 `opt\agent.log`），
supervisord 配置见 `opt\agent.ini`。

改了 `opt/` 里的代码要重启常驻进程才生效；重启用分离进程，别用 `cmd start_agent.cmd`
（工具会话结束会被连带杀掉），也别依赖对话里的重启提示：

```powershell
Start-Process -FilePath "D:\!Engic!\Manufactoria\.venv\Scripts\pythonw.exe" `
  -ArgumentList '-m','opt.agent','--loop' -WorkingDirectory "D:\!Engic!\Manufactoria" -WindowStyle Hidden
```

## 子结构与结构算子（motif.py / structural.py）

单格算子在现有纪录上已经饱和（连续多轮 0 突破、再抬 1 格就超穷举上限），所以另起一层：
**一次改动的单位从「1 格」提到「1 段」**。

- `motif.py`：把机器切成**段**（源或决策口出发，走到下一个决策点/出口/放弃点的一段链），
  标出**放弃点**（机器人走进空格或出界的那格，功能性空格，不能摆件、可共用），按
  `(写出符号, 终点类别)` 归成功能类，旋转/反射归成同一**变体**。
- `structural.py`：S1 重布线、S2 提升、S3 塌缩（两个口都掉坑就删长的那条）、S3b 折叠
  （拆决策点 + 删走不到的死代码）、S4 窗口重铺（L 形被挡住时在小窗口里搜更短的阶梯走线）。
  `search.py` 的变异阶段之后接了一轮 `restructure()`。
- `opt/motifs.md`：**子结构目录**，功能类 → 变体 → 入口/出口/放弃点的相对坐标 + 字符装配图，
  照着就能摆。

实测（28 关、全部最优纪录）：

| 配置 | 候选 | 评估 | 通关 |
| --- | --- | --- | --- |
| 默认 S1+S3 | 1 | 1 | 0 |
| 加 S4 `--window` | 1 | 1 | 0 |
| 加 S3b `--fold` | 132 | 89 | 0 |

即：每段都已是 L 形最短直连（S1 无机可乘），死支路全局只有 1 条、删了也不改判（S3 只清理），
折叠的 131 条提案全把该判对的串判错。**要破纪录得换提案来源（生成式重装配），不是加算子。**
细节与下一步优先级见 `opt/structural-search.md`。

## 提案通道（aibrain.py / propose.py）：策略A

`aibrain` 的后端默认是 `bridge`——**文件信箱**：进程把请求写进 `opt/brain/inbox/`，
等外面有人把方案写进 `opt/brain/outbox/<req_id>.json`。这个「外面的人」由对话里的主
Agent 充当（策略A）：cron 唤醒它，读请求 → 写 Canvas 程序 → 用 `opt/propose.py` 让引擎判
→ 过关才写 outbox，无论成败都把根因 `lessons.add()` 落盘。

**节拍由主 Agent 定，不写死**（2026-12-16）：每轮收工前，主 Agent 把 cron 的分钟位改到
「下一轮常驻进程收工时刻 + 2~3 分钟」——默认就是一小时一轮；手上有确定要试的关卡或
inbox 还有没处理完的请求，就把分钟位调近，当场做完再休息，不等下一轮排期。

- 提案**只提议，不裁决**：`core.simulate` 通不过就什么都不是。
- 手写候选放 `opt/proposals/`，每个文件顶上写清「规则怎么被编码成站位」。
- 现成的第一个产物：`opt/proposals/lvl11_pingpong.py`（Milidogs，8 件；1 tick/格 口径下
  167931 tick，旧纪录 base_10_3 是 9 件 / 171931 tick）。

时间口径要记住（`OPT-19`）：**每走一格记 1 tick**，和原版 Malevobot 一致 —— `run_grid`
在「先走一格」那步统一记，元件不再加记（2026-12-16 修掉了 `walked()` 的第二笔）。
所以 n 格直道 = n tick，接受串的几何时间下界 = dim-1。历史上按 2 tick/格 记的 time
已用引擎整库重算过一遍（`solutions/records.json` 110 条全部重跑）。

**异步消费的时序坑（2026-12-16 实测，已修）**：`search.ai_round` 在**每关开头**调
`aibrain.ask()` 读 outbox，评估完在结尾 `consume()`。若提案在该关搜索已经开始后才写进
outbox（cron 在进程收工后 2 分钟才触发，而请求是收工前写的），这一轮读不到；要靠该关
下次被 `priority.plan` 选中，而低优先级关（如 lvl 11，预算仅 63）可能隔几小时才轮转。

修法（`agent.pending_levels()` + `priority.plan(force=...)`）：**每轮开头先把 outbox 扫
一遍**，有回信的关不参与抽签、直接排到队首，预算至少一份基准（已出局的关仍叫不醒）。
所以提案的有效节拍是「写完 → 下一轮就跑」，不用等轮转。

## 下界怎么证（floorproof.py）：只认机器能复核的证明

`prover.py` 原来的“元件 ≥ dim-2、时间 ≥ 串数×(2dim-3)”就是两条计数规则，松得很。
现在下界走 `floorproof.py` 的 kernel：**AI 只能提“主张”，成不成立由 kernel 算**，
`bounds.json` 里不会出现任何没被复核过的数。

两档证明：

1. **计数档（全关卡可用，松）**：几何 + tick 账，就是原来那两条，留着兜底。
   两条“看着对”的规则被实测否掉，别再往回加：
   - `tick ≥ (dim-1)+符号数`：接受关不要求吃完纸带（Robotoast 直接走到底，7 tick/串）；
   - `tick ≥ (dim-1)+输出长度`：输出也可以靠纸带上没吃掉的部分交（RC Cars 实测 90097
     < 这条算出的 122889）。
2. **穷举档（强，但只在元件数小的时候算得完）**：把 0..K-1 个元件的**全部**盘面枚举一遍，
   逐个跑全部被测串；一个都过不了 ⇒ 元件 ≥ K。完备搜索，所以是严格证明。
   代价 Σ C(格数,n)·|目录|^n，超过 4000 万盘面就拒绝（返回“证不出来”，不猜）。
   5×5 的关卡勉强能到 K=4：Robofish 剪枝前 1427 万盘面，靠“入口下第一格必须占”
   剪到 185 万，实测 772 秒。9×9 以上、或 K=7 这种量级算不完——这是算力事实，不是没努力。
   算不完的会把进度写进 `opt/proof_progress.json`（枚举顺序确定，续算不破坏完备性），
   常驻进程每轮接着往下啃，跨几轮也能证完。

```powershell
.\.venv\Scripts\python.exe -m opt.proof --verify        # 把 bounds.json 里的证明全部复算
.\.venv\Scripts\python.exe -m opt.proof --try 3         # 给 Robofish 试着把下界抬 1
.\.venv\Scripts\python.exe -m opt.proof --claim 3 --parts-floor 4   # 复核一条具体主张
```

常驻进程每轮会拿 `--proof-budget`（默认 240 秒）挑**本轮最算得起的一关**试抬 1；
抬动了就写 `solutions/bounds.json` + 通知（source=floorproof）+ 自动提交。
`--verify` 还会做反例自检：库里已跑通的解法如果低于证明出来的下界，直接报错。

## 算力怎么分（priority.py）：后面的复杂关卡吃大头

每轮不再平均轮转，而是先给每关打分再按分数切预算：

    分数 = 差距 × 复杂度 × 关序
    差距   元件/元件下界（封顶 10 倍，权重 2）+ tick/时间下界（封顶 30 倍，权重 1）
    复杂度 (dim/5)^2      —— 13×13 是 5×5 的 6.76 倍
    关序   1 + 0.6 × index/(n-1)   —— 越靠后越重

- **直接出局**：元件和速度都压到下界（双证最优）、或记录里没有能跑通的机器码。
- **预算**：本关预算 = 本轮总预算（关数 × `--budget`）按分数占比切，夹在
  `0.25×~2.5×` 基准之间；最高分那关必进，其余按权重随机不放回抽，
  免得同几关永远霸榜。
- **轮转**：连续 12 轮没出纪录 ×0.6，超过 8 轮没被搜过 ×1.3。

看排名不搜：`python -m opt.priority`。当前典型结果（22:07 那轮）：
Judiciary 380、Ophanim 356、Teachers 326、Police 293 吃大头，
Robofish、RC Cars 这类 5×5 早期关卡分数只有个位到十位。

## 破纪录怎么通知到人（不发飞书）

用户明确不要飞书，改为「在本任务的对话里播报」：建了一个每小时 :40 触发的
本地定时任务（运行环境选本地电脑 ENGIC-NUC，因为要读本仓库文件）。它每次做三件事：

1. 跑 `python -m opt.notify` 取 pending 事件；
2. 有新纪录就在对话里按关卡分组报「破了哪项指标、旧→新、是否已证最优、为什么更快/更少」，
   并用 `shots/optimized/` 里的截图作为 <RichMediaCard> 附上；
3. 报完跑 `python -m opt.notify --ack` 推进游标，避免重复播报；
   另外顺带看 `opt/agent.log` 尾部，超过 2 小时没动静就提示常驻进程疑似停了。

所以「谁在优化」和「谁在汇报」是两套东西：`opt.agent --loop` 只负责找解法和提交，
定时任务只负责把 `opt/notifications.jsonl` 里未汇报的事件搬到对话里。
想临时手看：`python -m opt.notify`。

## AI 提案层（aibrain.py + sandbox.py）

`trim/polish/mutate` 只能在现有机器的骨架上做增量，**看不懂这一关在干什么**。
所以每关开跑前先问 AI 要一台结构不同的新机器：

1. `aibrain.context()` 把题面整理成可读的一坨：关卡规则原文、固定测试、样本串与
   期望判定、工具档位允许的元件、理论下界算式、当前最优机器的字符图、
   上一轮失败的 `last_attempt`，以及元件语义与编程接口说明；
2. AI 交的不是坐标而是**一段程序**：`Canvas` 提供 `place/line/push/branch/bridge/paint`，
   `opt/sandbox.py` 用 AST 白名单 + 子进程 + 超时执行（禁 import、禁双下划线、禁文件）；
3. `search.ai_round()` 拿候选逐个 `core.simulate` 真判定；通过的再 `trim/polish`
   打磨，只有严格破纪录才落库，`source="ai_proposal"`，提交信息带「AI 提案」；
4. 成绩与失败原因回写 `opt/brain/state.json`，下一轮请求里带着它，避免重复踩同一个坑；
   更细的「这一版到底输在哪、下次该照做什么」沉进 `opt/brain/lessons.jsonl`（见下一节）。

通道（`opt/brain.json`，没有就退化到信箱）：

```json
{"backend": "http", "base": "https://api.example.com/v1", "model": "...", "key_env": "OPT_LLM_KEY"}
{"backend": "bridge", "turns": 3, "bridge_refine_wait": 60}
```

`bridge` 是文件信箱：每轮把请求写进 `opt/brain/inbox/`，把方案（JSON，含 `programs`）
放进 `opt/brain/outbox/<req_id>.json`，下一轮自动被消费，用过归档到 `opt/brain/archive/`。
不管哪条通道，**AI 只负责提议，真伪全由引擎裁决**——它说更好不算数。

### 判死后立即回改（bridge 也能，不等下一轮）

`aibrain.refine()` 在两条通道上都生效：

- **ollama**：同一个对话里把 `verdict`（哪台机器、几元件、卡在哪条串）回给模型，最多 `turns` 轮；
- **bridge**：`refine_bridge()` 把判死原因写成**新的 inbox 请求**（带 `refine.verdict`、
  上一版 `your_previous`、`turn`），然后**阻塞轮询** `outbox/<req_id>.json`，拿到就当场继续，
  最多 `turns` 轮（默认 3）。

超时（默认 60 秒，`bridge_refine_wait`）没人回就放手，请求留在 inbox 下轮还能答。
**连续 2 次没人回就本轮不再等**（冷却 6 小时后重试一次），免得常驻进程每小时白耗几分钟。
同关旧请求会被新请求清掉——只留最新一封，不让 AI 读到串行的旧题。

实测（2026-12-16）：空方案判死 → 发改良请求 → 线程 1.5 秒后回信 → 采纳为「修订01」；
无人回信时两次各耗 4 秒，第三次 0 秒直接跳过。

第一次真实互动（2026-12-15）：Robofish! 提「3 元件直列」（读 b 直行吃掉、读 r 转向撞空死），
引擎判定固定测试 `bbbbbbbbbb` 判错 —— 出口要求纸带为空，而直列只吃得掉 3 个 b。
再算回环与主路占位，这一关的**结构性下界是 4 元件**（数学下界 `dim-2=3` 不可达），
当前 4 元件 / 57337 tick 就卡在这儿，时间上每串 7 tick 也正好压到主路长度。

### AI 只给「怎么搜」：`search` 邻域通道（2026-12-16）

画不出一台完整机器的模型（实测 5×5 都过不了），往往仍能看出「现有最优的哪一块多余」
——那就别逼它交成品。应答里的 `search` 字段让它只指定邻域，由 `search.guided_search()`
执行、由引擎逐步判定：

```json
"search": {"seed": "base_14_5", "box": [3, 2, 4, 3], "ops": ["clear", "swap"],
           "accept_if": "time", "rounds": 200, "drift": 0.3}
```

- `seed`：记录 id，或 `"parts"` / `"time"` 取库里最优；为空则用本轮 AI 自己刚画通的那台
- `box`：`[x, y, 宽, 高]`，只在这块矩形里选格子；`null` = 整盘
- `ops`：`delete` / `clear`（框内 1–3 格见方整片删）/ `move` / `swap`（换内容，占位不变）/
  `rotate` / `retype`（c↔i、b↔r↔g↔y、p↔q）
- `accept_if`：`parts` / `time` / `both`（both = 两项都不变差且至少一项变好）
- `drift`：允许接受「不比现在差但不前进」的平移步的比例，用来走出平台；破纪录判定不受影响

`search` 与 `programs` 可以只给一个，也可以都给（先判 programs，再拿最好的那台当种子）。
**AI 只提供邻域，判定权 100% 在引擎**：邻域判断全错也只会白烧预算，不会污染记录库。

实测（2026-12-16，budget 40）：

| 关卡 | 种子 | 算子 | 结果 |
| --- | --- | --- | --- |
| Robotanks! 9×9 | 49p/36004t | rotate+move | 44 步 0 采纳（任何单步都判错，机器太紧） |
| Robotanks! 9×9 | 49p/36004t | clear+swap+delete | 45 步 0 采纳 |
| Milidogs! 7×7 | 9p/335862t | swap+clear+delete | 25 步 2 采纳、0 前进（有平移，没前进） |

结论：通道本身安全可用（`drift` 能走、`ok` 能真通过），但**在已调优的紧机器上随机单步
几乎全军覆没**，收益取决于 AI 是否真指到了冗余块。它替代不了 `trim/polish`，只是多一种
把 AI 的判断力换成算力的方式。

## 结果怎么回给 AI（lessons.py）：不让它每次从零摸索

一次往返只回一句「判死了」是浪费：模型没有可比对的数字，只能靠猜，同一个错会一轮轮重犯。
所以反馈拆成三段，落到 `opt/brain/lessons.jsonl`：

**① verdict——只给客观数字**（`search._verdict()`）：`result`（破纪录 / 通了没破 / 全判死）、
`target`（现纪录与下界）、`you_best`（你这台打磨前后各几元件几 tick）、`gap`（正数 = 比纪录差）、
`programs[].fail_kind`（compile / timeout / wrong_accept / wrong_reject / wrong_both / over /
parse）、`samples`（抽检的失败串：应当接受还是拒绝、实际怎样、走了几 tick、以及 `路线` 压缩轨迹，
见下一节）、`budget_left`。

颗粒度是按「能据它改结构」定的，不是按「好写」定的：

- 只说「判错」没用 → 分成该接受被拒 / 该拒被接 / 两种都有，指向完全不同的改法；
- 只说「超时」没用 → 超时是「走不完」，多半是分支器没命中、直行不吃符号原地打转；
- `after_trim` 和 `after_polish` 分开报 → 元件是模型结构省下来的，还是 trim 事后删的，
  决定下一轮该让它继续画还是让它指邻域。

**② lesson——固定几问，逼它归因**（`lessons.reflect_questions()`，成功失败各一套）：
成功问「省在哪一步、这个套路能不能推广到别的关（`scope=global` + `applies_to`）、
下一步还能砍什么」；失败问「根因属哪一类、证据是 verdict 里哪个数、retry 只改哪一处」。
`evidence` 必填且必须引用具体数字（哪条串、几 tick、差几个元件），写「可能/大概」等于没写。
每次还要先核对注入的 `lessons` / `avoid`：踩到旧错要写 id，认为某条在本关不成立就写
`lesson.conflict`，不许默默无视。

**③ 注入——下一轮带着用**（`lessons.pick()`）：本关最多 4 条 + 已验证可迁移 2 条 +
未验证可迁移 2 条，每条只留结论与一句建议。命中率靠 `used/helped/hurt` 记：
破纪录 → 本轮注入的经验各记一次 helped；全判死 → 记一次 hurt；`hurt ≥ 3 且 helped = 0` 直接淘汰。
成功但没谈推广时挂进 `opt/brain/reflect_pending.json`，下次给这关写题面时补问（7 天没人答就丢）。

**引擎自己也会写经验**（`source="engine"`，不依赖模型回信）：全部候选同一类判死、
清一色超时、`trim` 后元件数不降（说明 delete 已饱和）、邻域 40 步 0 采纳、破纪录却比
最少元件多 N 个——这些都能从 verdict 直接读出，bridge 没人应答时照样沉淀。

成本控制：归因**并入已有的改良请求**，不额外多一次往返；同关连续 2 次无人回信后，
本轮不再等也不再多问。人工查：`python -m opt.lessons --level 14`，
可读版自动生成到 `opt/brain/lessons.md`。

## 失败串为什么带轨迹（trace.py）：只给压过的那五项

`diagnose()` 原来只给 `应当接受/实际拒绝`、`tick`。问题有两层：`engine.run_grid` 对
出界、踩空格、死格、超时**一律返回 REJECT**，模型只能猜「为什么没过」；也看不到它到底走到哪。
`opt/trace.py` 另写一份逐 tick 等价的 `run_grid`，只对真正判错的那几条串（≤4 条）再跑一遍，
给压缩轨迹：

| 项 | 内容 | 为什么值得给 |
| --- | --- | --- |
| `停因` | 接受 / 出界 / 踩空格 / 死格 / 超时 | 出界和踩空格是掉进空白区，死格是分支器判死，超时是原地绕圈，改法完全不同 |
| `终点` | 停下来的格子（盘面绝对坐标） | 和 `TILE_DOC` 同口径，模型能直接指「(12,8) 这里断了」 |
| `末步` | 最后 6 步的移动方向 | 看出是直冲出去还是刚拐弯就撞墙 |
| `热格` | 经过次数最多的 3 个格子（次数 ≥6 才报） | 绕圈的重灾区一眼可见，多半就是该改的分支 |
| `循环` | 周期（tick）与覆盖格子数 | 超时的机器给「2 个格子来回 24928 次」比「超时」有用得多 |

不给整条 tick 路径：单串上限 10 万 tick，超时的机器同一段绕几万圈，明细既费 token 又全是重复。
轨迹只多跑 4 条串，毫秒级。

等价性是硬要求，`python -m opt.trace --verify` 拿全部记录逐串对拍 `engine.run`：
结果码、ticks、纸带必须完全一致（实测 336 条串 0 不一致）。单看某台机器：
`python -m opt.trace --level 24 --tape brb`。

实测（2026-12-16）：把 lvl 24/31/25 的记录机器随机删掉六分之一元件造坏机，
`diagnose` 直接给出「踩空格，终点 (12,8)，末步 ↓↓↓↓↓↓」；拿 lvl 30 的机器跑 `bbb`
给出「超时，循环周期 2、(13,12)/(13,13) 各经过 24928 次」——两句话就够定位了。

实测（2026-12-16）：故意画一台 2 格传送带 → verdict 报 `fail_kind=wrong_accept` +
4 条抽检串（应接受、实际拒绝、1 tick）→ 改良请求带这份成绩单 → 回一封 give_up + 经验
→ 经验入库并在下一次本关题面里出现，同时作为「迁移经验」出现在 lvl 11 的题面里；
成功后挂起的推广问题也按预期被下一轮题面带出。

## 最优判定（prover.py）能证明什么

1. **元件下界 `dim-2`**：入口 (12,y0) 到出口 (12,y0+dim-1) 曼哈顿距离 dim-1，
   机器人每 tick 走一格，路上 dim-2 个中间格必须摆元件 ⇒ 元件数 ≥ dim-2。
   当某关有「必须被接受」的串时成立。
2. **元件下界 `0`**：所有被测串都必须被拒绝的关卡，空盘面就合规，下界是 0。
3. **时间下界** = 必接受串数 ×(dim-1) + 必拒绝串数 ×1
   （引擎 tick 账：走一格记 1 tick；被拒的串撞空即死，至少 1 tick）。

候选成绩正好压到下界 ⇒ 打 `min_component` / `fastest` 标签，并列最优全保留；
压不到 ⇒ 不下结论，只写「超越了哪条纪录」。**prover 证不出「没有更快的解」，
只能证「已经到理论下界」**——所以没打标不代表还有更优解，只代表没被证明。

## 已发现的存档自相矛盾（基线导入时报出来的）

- `Robotoast!`、`Robobears!`：存档 `times` 记的是 3 tick，低于理论下界（57337 / 65549），
  不可能成立 → 当无效成绩，不当守擂目标。
- `Robo-children!`、`Politicians!`、`Robomecha!`：存档 `times` = 1,000,000（MALEVOLENCE 耐心上限），
  且这三关历史里的机器在本引擎跑不过（扫描超时）→ 这三关目前没有可用起点，agent 跳过。
- 另有 7 条历史条目存档标 `ok` 但本引擎判错（空串反例 / 固定测试判错）。
  这批条目按「跑不过就不算基线」处理，不进记录库。
