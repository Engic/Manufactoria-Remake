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
```

常驻进程用 `opt\start_agent.cmd` 拉起（隐藏窗口，输出进 `opt\agent.log`），
supervisord 配置见 `opt\agent.ini`。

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
4. 成绩与失败原因回写 `opt/brain/state.json`，下一轮请求里带着它，避免重复踩同一个坑。

通道（`opt/brain.json`，没有就退化到信箱）：

```json
{"backend": "http", "base": "https://api.example.com/v1", "model": "...", "key_env": "OPT_LLM_KEY"}
{"backend": "bridge"}
```

`bridge` 是文件信箱：每轮把请求写进 `opt/brain/inbox/`，把方案（JSON，含 `programs`）
放进 `opt/brain/outbox/<req_id>.json`，下一轮自动被消费，用过归档到 `opt/brain/archive/`。
不管哪条通道，**AI 只负责提议，真伪全由引擎裁决**——它说更好不算数。

第一次真实互动（2026-12-15）：Robofish! 提「3 元件直列」（读 b 直行吃掉、读 r 转向撞空死），
引擎判定固定测试 `bbbbbbbbbb` 判错 —— 出口要求纸带为空，而直列只吃得掉 3 个 b。
再算回环与主路占位，这一关的**结构性下界是 4 元件**（数学下界 `dim-2=3` 不可达），
当前 4 元件 / 57337 tick 就卡在这儿，时间上每串 7 tick 也正好压到主路长度。

## 最优判定（prover.py）能证明什么

1. **元件下界 `dim-2`**：入口 (12,y0) 到出口 (12,y0+dim-1) 曼哈顿距离 dim-1，
   机器人每 tick 走一格，路上 dim-2 个中间格必须摆元件 ⇒ 元件数 ≥ dim-2。
   当某关有「必须被接受」的串时成立。
2. **元件下界 `0`**：所有被测串都必须被拒绝的关卡，空盘面就合规，下界是 0。
3. **时间下界** = 必接受串数 ×(2·dim-3) + 必拒绝串数 ×1
   （引擎 tick 账：走一格记 1，落在元件上元件再 `walked()` 记 1；被拒的串撞空即死记 1）。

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
