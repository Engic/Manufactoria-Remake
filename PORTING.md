# PORTING.md —— 多语言实现与一致性总纲

写给“同一个游戏，用 Python / C++ / Rust / Haskell 各写一份，共用素材、文案、关卡数据，
还要长期保证功能一致”这件事。目标已经定清：**功能必须完全一致，画面只要“看上去基本一样”**。

本文先算清这笔账（哪些部分值得多语言），给出目标架构与目录命名法，再给出**第一步**
可以直接落地的清单（新增哪些文件、每个文件长什么样、怎么验收）。
最后附 31 关判定器的完整归纳 —— 那是“关卡数据能不能真正语言无关”的关键。

---

## 0. 结论

**别追求 N 份等价实现，追求 N 份“对同一份契约成立”的实现。**

把“一致”拆成两条契约，一条都不能靠自觉，必须能机械验收：

| 契约 | 内容 | 验收手段 |
|---|---|---|
| **功能契约（硬）** | 元件语义、tick 时序、判定器、MALEVOLENCE、机器码/分享串、存档格式、关卡与文案内容、输入映射与界面状态机 | 黄金向量 + 功能一致性矩阵，逐条 PASS |
| **视觉契约（软）** | 屏幕清单、每屏的信息要素齐备、布局相对位置、同一套素材与调色板、字号档位、动画时长量级 | 布局锚点表（带容差）+ 调色板断言 + 人工看图 |

因为像素不再是硬指标，**“重写界面”从禁区变成了可选项**：只有确实要交付的平台才重写，
且重写后的验收标准是“功能一条不差、画面一眼认得出是同一个游戏”，不是逐字节相同。

推荐的形态仍是四层：

```
  L0 规范与数据      core/            语言无关：素材、文案、关卡数据、行为规范
  L1 参考实现        impl/python/     现状这份，同时充当“判决标准”（oracle）
  L2 可移植核心      impl/rust-core/  引擎 + 判定 + 编解码 + 存档，出 C ABI
  L3 平台前端        impl/<plat>/     画面、输入、音频、平台集成（允许各自风格）
  —— 横切 ——         core/conformance/ 向量 + 统一 runner 协议 + 一致性矩阵
```

- 一致性靠**数据契约 + 黄金向量**保，不靠“两边都小心点”。
- C++ / Haskell 什么时候进？作为前端或“可执行规范”随时可以进；作为完整端口
  （含界面）只在要交付时才值得，且必须先进能力矩阵、按 SKIP 记账。
- Haskell 的最佳岗位仍是**可执行规范**：把 `core/spec/judges.md` 写成纯函数 +
  QuickCheck 属性，失败时反查参考实现。它比再写一个 GUI 有用得多。

---

## 1. 先算账：哪些部分值得多语言

| 模块 | 现状规模 | 迁移价值 | 结论 |
|---|---|---|---|
| `engine.py`（纸带 / 机器人 / 判定执行 / MALEVOLENCE） | 157 行 | 高：纯逻辑、确定性、平台无关 | **必进核心层**，用向量锁死 |
| `tiles.py` 的语义（`direct/die/spark`） | 约 200 行 | 高：元件规则就是游戏规则 | **必进核心层** |
| `tiles.py` 的 `draw/art` | 约 150 行 | 无：纯绘制 | 留在各前端，允许换画法 |
| `levels/`（31 关数据结构 + 判定器） | 500 行 | 极高：数据即产品 | **必须外置成语言无关数据**（见 §4.3） |
| `save.py` / `share.py`（存档、分享串） | 412 行 | 高：跨版本必须互认 | 进核心层 + 编解码向量 |
| `ui/`（9 模块）+ `states/`（19 模块） | 5668 行 | 中：功能要一致，外观可近似 | **只在要交付的平台重写**；靠功能矩阵 + 布局锚点验收 |
| `tools/`（五套测试） | 5297 行 | 中：只有语义部分可移植 | 语义部分 → 向量；UI 部分每实现自备 |
| `assets/` + `hdpack/` | 206 + 118 文件 | 极高：共同的“美术事实” | **单一副本 + 哈希锁**（见 §4.1） |

一句话：**硬逻辑（约 800 行）严格共享；界面只要求功能等价、观感同源。**

当前这份 Python 实现里的具体数字（用于后面的能力矩阵与成本估算）：

- 31 关 = 28 主线 + 3 隐藏；判定器 18 个 accept 关 + 13 个 output 关；固定测试串 48 条
- MALEVOLENCE 过滤器 5 种：`default` / `binary` / `even` / `gt0` / `multi`
- 盘面边长 5 / 7 / 9 / 11 / 13
- 存档 `Manufactoria-Save.json`；机器码 `c9:3f3;`；分享串 `?lvl=8&code=…`
- 版本号现状：`PORT_VERSION = "1.6.4"`

---

## 2. 目标架构

### 2.1 层职责

| 层 | 放什么 | 谁改 | 变更节奏 | 改错的后果 |
|---|---|---|---|---|
| **L0 规范数据** | 素材、文案、关卡 JSON、行为规范 md、向量 | 全体（走 review） | 慢，跟“游戏内容”绑定 | 所有实现一起错，且**错得一模一样**（最危险） |
| **L1 参考实现** | 现在这份 Python（pygame） | 你 | 快，边玩边改 | 单边漂移，被向量拦下 |
| **L2 可移植核心** | Rust：引擎 / 判定 / 编解码 / 存档 + C ABI | 你 | 中，跟 spec 版本走 | 前端全歪，被向量拦下 |
| **L3 前端** | 各平台渲染、输入、音频、窗口 | 你 | 快 | 单平台坏，不影响别人 |
| **横切** | 向量 + runner 协议 + 一致性矩阵 + CI | 你 | 跟 spec 版本走 | 一致性失去可测性 |

### 2.2 为什么不是 Haxe 那一套

Haxe/HaxeFlixel 能给多平台出同一份源码 —— 但前提是**用 Haxe 重写**，且 Haskell 完全被
排除在外。你的目标是“用不同语言各写一份并保持一致”，那不是共享源码问题，是**契约问题**。
视觉要求放宽之后，重写界面的成本确实下降了，但“契约 + 向量 + 能力矩阵”这套东西
并不会因此消失：功能一致仍然要靠它，所以结论不变，共享数据与测试向量，不共享源码。

### 2.3 唯一允许的“共享代码”形态

1. **C ABI 动态库**：Rust 出 `cdylib`/`staticlib`，C++/Haskell/ObjC/Swift 通过 FFI 调。
2. **进程级 CLI 协议**：`conformance-runner` 读 stdin 写 stdout，只用于测试，不用于产品。

除此之外，任何“两份代码要保持一致”的想法都要转成“一份数据 + 一组向量”。

### 2.4 什么算“看上去基本一样”（视觉契约条款）

先把它写成可判定的条款，否则每次争论都靠感觉。建议定成 `RENDER-*` 系列：

- **RENDER-1.1 屏幕清单**：六个界面必须齐备 —— 主菜单、关卡选择、棋盘、纸带编辑、
  存档/读档、帮助；另加编辑器。缺一屏即不合格。
- **RENDER-1.2 信息要素**：每屏的关键信息必须存在且可读（棋盘：关卡名与编号、
  已用零件数、最好成绩、元件栏、盘面、提示文字；主菜单：标题图、进入/载入/帮助/
  退出、关卡图；诸如此类，见 `core/spec/render.md` 的清单）。
- **RENDER-1.3 布局容差**：以 320×240 逻辑画布为基准，任何锚点元素的位置与尺寸误差
  **不超过 ±4 逻辑像素**（≈ 画布宽的 1.25%）；信息层级（谁在左、谁在上）不得颠倒。
- **RENDER-1.4 素材与调色板**：元件、机器人、背景、图标必须用 `core/assets` 的同一批图
  （允许缩放插值不同）；调色板必须落在同一组主色内（格子灰、纸带底色、蓝/红/黄/绿符号色等）。
- **RENDER-1.5 字号与字体**：同一字体族（UglyQua），字号档位一致；栅格化方式不限，
  字形高度误差 ±2 像素以内。
- **RENDER-1.6 动态**：动画时长与信息量级一致（元件漂浮、纸带滚动、判定特效），
  帧率不低于 30 fps；不要求逐帧相同。

这六条就是“基本一样”的定义，也是验收清单。

---

## 3. 目录结构与命名法

### 3.1 目标树

```
Manufactoria/
├─ core/                              # 语言无关的一切（L0）
│  ├─ README.md                       # 什么能手改、什么是生成物
│  ├─ assets/                         # 素材单一副本（现状 assets/ 搬进来）
│  │  ├─ MANIFEST.sha256              # 逐文件 sha256 + 字节数（脚本生成）
│  │  └─ …                            # Backgrounds/ Components/ sound/ UI/ 等原样
│  ├─ pack/                           # 高清包与其规范（现状 hdpack/ 搬进来）
│  │  ├─ pack-v1.json                 # 原 manifest.json，补 format 字段后改名
│  │  └─ …
│  ├─ data/
│  │  ├─ levels/
│  │  │  ├─ schema.json               # JSON Schema（导出时校验）
│  │  │  ├─ mainline.json             # 28 关（手写，事实来源）
│  │  │  ├─ bonus.json                # 3 关隐藏
│  │  │  └─ judges.json               # 判定器 AST（第二步才拆出来）
│  │  └─ strings/
│  │     ├─ en.json                   # 全部用户可见英文（含关卡名/desc/fluff）
│  │     └─ zh-Hans.json              # 以后要中文化就加这里
│  ├─ spec/
│  │  ├─ engine.md                    # 节拍/顺序/超时/终止条件
│  │  ├─ tiles.md                     # 8 种元件的语义表
│  │  ├─ judges.md                    # 判定谓词 DSL 的 op 表与语义
│  │  ├─ malevolence.md               # 反例扫描算法
│  │  ├─ codec.md                     # 机器码 / 分享串
│  │  ├─ save.md                      # 存档格式与迁移
│  │  ├─ render.md                    # 视觉契约 RENDER-1.1..1.6 + 每屏要素与锚点表
│  │  └─ interaction.md               # 功能契约：键盘/鼠标映射、界面状态机
│  └─ conformance/
│     ├─ README.md                    # 向量格式与“怎么加一组新向量”
│     ├─ protocol.md                  # runner 的 stdin/stdout JSONL 协议
│     ├─ gameplay.md                  # 功能一致性矩阵（人手 + 半自动的场景清单）
│     └─ vectors/
│        ├─ engine@1.0.0.jsonl        # 步进语义
│        ├─ judges@1.0.0.jsonl        # 31 关判定（穷举 + 边界）
│        ├─ codec@1.0.0.jsonl         # 机器码 / 分享串
│        ├─ save@1.0.0.jsonl          # 存档读写与迁移
│        └─ render@1.0.0.json         # 六屏锚点表 + 调色板（带容差，非像素哈希）
├─ impl/
│  ├─ python/                         # L1 参考实现
│  │  └─ conformance.toml             # 能力声明
│  ├─ rust-core/                      # L2 可移植核心 + C ABI
│  │  ├─ Cargo.toml
│  │  ├─ include/manufactoria_core.h  # 手写、与 spec 同步的 ABI
│  │  └─ conformance.toml
│  └─ <plat>/                         # L3 前端：desktop / android / ios / wasm
│     └─ conformance.toml
├─ tools/                             # 跨实现工具（导出、生成向量、哈希、差分模糊）
│  ├─ check_levels.py
│  ├─ export_strings.py
│  ├─ hash_assets.py
│  ├─ gen_vectors.py
│  ├─ verify_vectors.py
│  ├─ export_layout.py                # 从参考实现导“每屏锚点矩形”，供前端对照
│  └─ fuzz_diff.py
├─ docs/decisions/                    # 架构决策记录 ADR-0001-*.md
├─ PORTING.md  COMPATIBILITY.md  README.md  TESTING.md  LEVELS.md  PLAYTEST.md
└─ .gitattributes                     # 保证 JSON/向量跨平台字节一致
```

### 3.2 命名规则（照这个来，别自由发挥）

| 类别 | 规则 | 例子 |
|---|---|---|
| 目录 | 全小写，内容多者用复数 | `levels/`、`strings/`、`vectors/`、`tools/` |
| 数据文件 | kebab-case + 显式版本（格式有版本时） | `mainline.json`、`pack-v1.json`、`save-v1.json` |
| 规范文档 | `core/spec/<域>.md`，域名单数、小写 | `judges.md`、`codec.md`、`render.md` |
| 规范条款号 | `<域大写>-<节>.<条>` | `ENG-3.2`、`JUDGE-2.1`、`RENDER-1.3` |
| 向量文件 | `<域>@<spec 版本>.jsonl`（结构化非逐条的用 `.json`） | `engine@1.0.0.jsonl`、`render@1.0.0.json` |
| 能力标识 | 点分小写 | `core.engine`、`core.judge`、`codec.board`、`save.v1`、`ui.layout` |
| 各实现 | `impl/<lang>/`，语言名用官方小写 | `impl/python/`、`impl/rust-core/` |
| 生成物 | 必须在 `core/README.md` 列明“生成，勿手改” | `core/assets/MANIFEST.sha256` |
| 一次性脚本 | `tools/` 里带用途前缀，不放进 `impl/` | `tools/check_levels.py` |

### 3.3 手写物 vs 生成物（这条纪律最重要）

| 文件 | 性质 | 谁能改 | 漂移防护 |
|---|---|---|---|
| `core/data/levels/*.json` | 手写（事实来源） | 直接改 | `tools/check_levels.py` |
| `core/data/strings/en.json` | 半生成：先导出、之后手改 | 手改 | `export_strings.py --check` 只报“源码有、JSON 没有”的新串 |
| `core/assets/MANIFEST.sha256` | 生成 | 脚本 | `tools/hash_assets.py --check` |
| `core/conformance/vectors/*` | 生成 + 人工 review | 脚本生成，review 后入库 | `tools/gen_vectors.py --check` |
| `core/data/layout.json` | 生成（从参考实现导锚点） | 脚本 | `tools/export_layout.py --check` |
| `core/spec/*.md` | 手写 | 手写 | review |
| `impl/*/` | 手写 | 手写 | 向量 + 功能矩阵 |

生成物一律入库（端口方不必先跑 Python 才能开发），但**必须能被 `--check` 复现**。
这是“数据不会悄悄漂移”的唯一可靠办法。

---

## 4. 四类共享物怎么共享

### 4.1 素材（图、音、字体）

- **单一副本**：只有 `core/assets/` 一份，任何实现都不许自带改过的图。
- **哈希锁**：`core/assets/MANIFEST.sha256` 逐文件 `sha256  size  path`，CI 每次校验。
- **高清包**：现在是 `hdpack/manifest.json`，内容是
  `{"Backgrounds/Manufactoria.png": [8.0, 271, 55]}` —— 即 `[f, 原图宽, 原图高]`，
  `f = 高清宽 / 原图宽`（`tools/hd_build.py` 生成，保留 5 位小数），运行时用它反推缩放。
  第一步只加两个字段：`"format": 1`、`"source_assets_sha256": "…"`，改名
  `core/pack/pack-v1.json`。以后所有实现按 pack 规范取图，不再各自扫目录。
- **字体**：视觉容差放宽后，**不再强制烘字形图集**。要求改成：同一字体文件
  （`UglyQua.ttf` / `UglyQua-Italic.ttf`）、同一字号档位、字形高度误差 ±2 像素。
  若某个平台渲染差异明显（例如移动端自带字体栈），再考虑给该实现单独烘一套图集 ——
  这属于实现细节，不是契约。
- **音频**：WAV/MP3 原样共享；需要统一的是事件表（哪个动作放哪个文件、音量与循环），
  写进 `core/data/audio.json`，避免每个实现“听着差不多”。

### 4.2 字符串

现在文案硬编码在 `levels/*.py`、`states/*.py`、`ui/*.py` 里。第一步抽成键值表：

```json
{
  "ui.menu.build": "Build a machine!",
  "ui.menu.load": "Load a level!",
  "ui.board.parts": "Parts Placed: {n}",
  "ui.board.best": "Best: {n}",
  "lvl.8.name": "RC Cars!",
  "lvl.8.desc": "OUTPUT: The input, but with the first symbol at the end!",
  "lvl.8.fluff": "They go 'vroom'! …",
  "tool.belt.tip": "Pushes the robot in the belt's direction!"
}
```

规则：

- 键名 `域.对象.字段`，全小写，层级不超过 4 段。
- 关卡编号用 **1 基**（和分享串 `?lvl=8` 一致，少一个 off-by-one 的坑）。
- 代码里不再出现用户可见英文字面量；`tools/lint_strings.py` 扫源码报未入表的字符串。
- 关卡名/desc/fluff 属于内容数据，放 `en.json` 而不是 `levels.json`，
  这样加一个 `zh-Hans.json` 就等于完成汉化。

文案属于**功能契约**：同一个键在任何实现里必须是同一句原文，不许各写各的（换行与
省略号可以按排版需要调整，但文字内容一致）。

### 4.3 关卡数据（关键：判定器怎么描述）

当时（第二步之前）的现状：31 关写在 `levels/mainline.py` / `bonus.py` 里，判定器是 **Python lambda**：

```python
spec("Robolamp!", "…", "…", ["Robocoffee!"], 7, BASIC, 12, ["rrrrrrrbbb", "rrrrrrrrbb"],
     accept(lambda s: s.count("b") >= 3), "lava")
```

lambda 不可移植，必须变成数据。但注意：**游戏运行时要对玩家任意输入判对错，
所以判定器不能只是一张对照表** —— 必须有可执行的表示。方案是“声明式 AST + 向量验证”：

```json
{
  "op": "judge.accept",
  "cond": {"op": "count_cmp", "sym": "b", "cmp": ">=", "n": 3}
}
```

```json
{
  "op": "judge.produce",
  "binary": false,
  "gen": {"op": "rotate", "dir": "left"}
}
```

每个实现写一个 100 行左右的小解释器（`APPLY(cond, s)` / `GEN(gen, s)`），
再用 `judges@1.0.0.jsonl` 证明它与参考实现完全等价 —— 向量里放穷举到长度 N 的全部串
（字母表最大 4 个符号，长度 ≤ 8 时 4^8 = 65536 条；按关卡抽样压进 jsonl 即可）。

**31 关需要多少个 op？** 我把现有判定器全部归纳过（见附录 §8），结论很收敛：

- 谓词 15 个 op：`always` / `prefix` / `suffix` / `contains`（现有 31 关未用到，保留）/
  `not_contains` / `count_cmp` / `count_ratio` / `adjacent_distinct` / `first_eq_last` /
  `palindrome` / `halves_eq` / `split_eq` / `bin_cmp` / `bin_pattern` / `bin_split_cmp`
- 生成器 11 个 op：`rotate` / `map_sym` / `wrap` / `append` / `insert_at_half` /
  `reverse` / `swap` / `only_sym` / `sorted_by_sym` / `bin_add` / `bin_split_add`

实际用到的是 14 + 11 = 25 个 op 覆盖全部 31 关（`contains` 空着）。
也就是说：**关卡数据的语言无关化是可控的工程量，不是无底洞。**

### 4.4 测试怎么共享

三条铁律：

1. **不共享测试代码。** 每种语言的测试框架、断言风格都不同，强行“同一份测试跑遍所有
   语言”只会得到一个谁都不愿维护的元框架。
2. **共享测试向量 + 统一 runner 协议。** 每个实现提供
   `impl/<lang>/conformance-runner`，读 stdin 的 JSONL，逐行写 stdout 的 JSONL。
3. **向量由参考实现生成，人工 review 后入库。** 向量是产品资产：它同时是
   “这个游戏到底是什么行为”的可执行档案。

四层，功能越往下越靠近“人”：

| 层 | 内容 | 规模 | 判据 |
|---|---|---|---|
| **A 语义向量** | `(机器码, 输入串, tick 上限) → (判定, 输出串, ticks)`；MALEVOLENCE 扫描结果 | 几千条 | 完全相等 |
| **B 编解码向量** | 机器码 ↔ 盘面、分享串解析、存档读写与迁移 | 几百条 | 完全相等 |
| **C 布局向量** | 每屏锚点矩形 + 调色板 + 字号档位 | 每屏 10–30 条 | 位置/尺寸误差 ≤ ±4 逻辑像素，颜色在色板内 |
| **D 功能一致性矩阵** | `gameplay.md` 里的场景清单（进关卡、摆放、运行、判对/判错、存档、读档、切关、编辑器、自定义关、复制粘贴、Win+V） | 约 40 条 | 逐条人工过，记录在本实现的 `PLAYTEST.md` |
| **E 差分模糊** | 随机盘面/随机串，同时喂参考实现和端口，比结果 | 无限 | 完全相等 |

A/B/E 是硬门槛；C 是“基本一样”的机械化部分；D 是唯一能证明“真的能玩”的一层，
每实现自备，但**清单同一份**（`core/conformance/gameplay.md`），这样版本之间可比。

向量样例（`engine@1.0.0.jsonl` 一行）：

```json
{"id":"ENG-0001","board":"c9:3f3f...;","tape":"brb","limit":100000,"expect":{"verdict":1,"ticks":42,"tape_out":"brbb"}}
```

`verdict` 用数字（`0`=REJECT / `1`=ACCEPT / `2`=TIMEOUT），与 `engine.py` 的常量一致。

布局向量样例（`render@1.0.0.json` 片段）：

```json
{
  "format": 1,
  "canvas": [320, 240],
  "tolerance_px": 4,
  "palette": {"board_cell": "#d0d0d0", "sidebar": "#8a8a8a"},
  "screens": {
    "board": {
      "title_line":      {"rect": [0, 2, 320, 10]},
      "parts_sidebar":   {"rect": [3, 136, 70, 100]},
      "grid":            {"rect": [80, 48, 176, 176]},
      "toolbar":         {"rect": [4, 40, 60, 120]}
    }
  }
}
```

runner 协议（`core/conformance/protocol.md` 全文很短）：

```
stdin  每行一个 JSON 向量（原样透传 .jsonl 的行）
stdout 每行一个 JSON 结果：{"id":"…","status":"pass|fail|skip","actual":{…},"detail":"…"}
exit   0 = 没有 fail（skip 不算 fail）；1 = 有 fail；2 = 协议/加载错误
```

配套要求：runner 接受 `--only <域>`，并且**在 stdout 里显式列出自己 skip 了什么**。
CI 里 skip 不算红，但会打印“能力缺口”，防止“看起来全绿其实没测”。

---

## 5. 一致性怎么管

### 5.1 三种版本号，别混用

| 版本 | 含义 | 形态 | 谁升 |
|---|---|---|---|
| `spec_version` | 规则 + 数据 + 视觉契约 | `1.0.0`（语义化） | 语义或契约变更时 +1 |
| `format_version` | 机器码/存档/包的格式 | 整数 `1` | 格式变更时 +1，并写迁移 |
| `impl_version` | 各语言自己的构建号 | `py-1.6.4`、`rs-0.3.0` | 各实现自己升 |

`Manufactoria-Save.json` 里加 `"format": 1`（现在没有）—— 必须做，否则第二个实现读老存档
时无法判断“这是老格式还是字段缺失”。

### 5.2 能力矩阵与 SKIP

`COMPATIBILITY.md` 是一张矩阵：行 = 实现，列 = 能力，格 = 已验证的 `spec_version`。

```toml
# impl/rust-core/conformance.toml
[impl]
name = "rust-core"
impl_version = "0.3.0"
spec_version = "1.0.0"

[capabilities]
core.engine = "1.0.0"
core.judge  = "1.0.0"
codec.board = "1.0.0"
codec.share = "1.0.0"
save.v1     = "1.0.0"
core.malevo = "skip"          # 还没实现，显式声明
ui.layout   = "skip"          # 无 GUI 的核心库，本来就没有界面
```

规则：没实现的能力**必须写成 `skip`**，不能省略；省略等于“声称支持但没测”。

### 5.3 DoD：改一处语义要走完 5 步

1. 改 `core/spec/*.md`（先改规范，写清条款编号）
2. 改参考实现（Python），跑五套测试
3. `tools/gen_vectors.py --update` 重新生成向量，**看 diff**：
   - diff 为空 → 你改的只是实现细节
   - diff 非空 → 这就是“行为变了”的证据，逐条确认为想要的
4. `spec_version` +1（语义变）或不动版本（实现细节）
5. 所有端口重跑 conformance，更新 `COMPATIBILITY.md`

纯重构的第 3 步 diff 必须为空 —— 这条规矩让重构有了机械化验收标准。

视觉变更单列一条：改外观**不触发**向量重生成，但要更新 `render@*.json` 的锚点表，
并在 `core/spec/render.md` 里记一句为什么改。

### 5.4 CI

| job | 跑什么 | 环境 |
|---|---|---|
| `py-tests` | 五套测试 | Windows（pygame 要显示） |
| `py-vectors` | `verify_vectors.py` + `export_*.py --check` + `hash_assets.py --check` | Linux 够用（纯逻辑） |
| `rs-conformance` | rust-core 的 runner 跑 A/B/E 组向量 | Linux |
| `layout-report` | 各前端导锚点表，与 `render@1.0.0.json` 比容差，出偏差清单 | 各平台 |
| `parity-report` | 汇总所有 runner 输出成 `conformance/report.md` 并提交 | Linux |

### 5.5 分支与提交

- **别用长期分支承载“另一种实现”**：本仓库已有教训 —— `refactor/v2-architecture`
  挂着一堆提交不合并，越拖越难验。多语言一律用**目录**隔离（`impl/<lang>/`），
  主干永远可运行、可测。
- 提交前缀分开：`spec:` / `data:` / `vectors:` / `impl(py):` / `impl(rs):` / `refactor:`。
  语义变更与重构**不许混在一个提交里**。

---

## 6. 第一步：眼前的项目怎么调整（可执行清单）

### 6.1 原则

1. **这一步不改一行游戏代码，不搬任何现有目录。** 只新增“契约层”文件。
   验收方式就是“什么都没变”：五套测试全绿 + 六屏截图与现状一致。
2. 新增文件全部是**可复现的生成物 + 规范文档**，不引入新依赖（只标准库）。
3. `impl/python/` 的搬迁**先不做**：PyInstaller `--add-data assets;assets`、`run.cmd`、
   `.venv`、`tools/` 的相对路径会连锁变动，那是一次独立的、有明确验收的提交。

### 6.2 要新增的文件（13 项）

| # | 路径 | 内容 | 怎么来 | 验收 |
|---|---|---|---|---|
| 1 | `core/README.md` | 契约层说明：什么手改、什么是生成物、素材许可（MIT / PleasingFungus） | 手写 | 能照它判断文件性质 |
| 2 | `core/data/levels/schema.json` | 关卡 JSON Schema（字段、取值、枚举） | 手写 | 导出时校验 |
| 3 | `core/data/levels/mainline.json` | 28 关导出（第二步起改为手写事实来源） | `tools/export_levels.py`（已退役） | `--check` 与源码一致 |
| 4 | `core/data/levels/bonus.json` | 3 关导出 | 同上 | 同上 |
| 5 | `core/data/strings/en.json` | 关卡名/desc/fluff + 常用 UI 文案 | `tools/export_strings.py` | `--check` 无未入表新串 |
| 6 | `core/assets.lock.json` | 206 + 118 文件的 sha256、字节数、汇总 | `tools/hash_assets.py` | `--check` 幂等 |
| 7 | `core/assets.policy.md` | 只读规则、派生包允许范围、出处与许可 | 手写 | — |
| 8 | `core/spec/{engine,tiles,judges,malevolence,codec,save,share,interaction,render}.md` | 条款化规范骨架，已确定条款写死，未定标 `TODO(SPEC-n)` | 从 `LEVELS.md`、`README.md`、源码提炼 | 每条都能指到代码或测试 |
| 9 | `core/conformance/README.md` + `protocol.md` + `gameplay.md` | 向量格式、runner 协议、功能一致性场景清单（约 40 条） | 手写 | 照它能写出第二个 runner |
| 10 | `core/conformance/vectors/{engine,judges,codec,save}@0.1.0.jsonl` | 首版向量（建议各 300–2000 条） | `tools/gen_vectors.py` | `verify_vectors.py` 全过 |
| 11 | `core/data/layout.json` | 六屏锚点矩形 + 调色板（视觉契约的可测部分） | `tools/export_layout.py` | `--check` 与参考实现一致 |
| 12 | `tools/{export_levels,export_strings,hash_assets,export_layout,gen_vectors,verify_vectors}.py` | 六个纯标准库脚本（`export_levels` 第二步已退役，换 `check_levels`） | 手写 | 支持 `--check`（gen 用 `--update`） |
| 13 | `PORTING.md`（本文）+ `COMPATIBILITY.md` + `.gitattributes` | 总纲、能力矩阵、行尾归一 | 手写 | — |

外加一件小事但很关键：给 `main.py` 加一个隐藏模式

```
python impl/python/main.py --conformance-runner  # 读 stdin JSONL，写 stdout JSONL
```

它就是“参考实现的 runner”，让差分模糊测试和第二个实现都能调它。
约 40 行，不碰游戏逻辑。

### 6.3 关键文件长什么样

**关卡 JSON（`core/data/levels/mainline.json` 片段）**

```json
{
  "format": 1,
  "spec_version": "0.1.0",
  "levels": [
    {
      "index": 4,
      "name": "Robobugs!",
      "desc": "ACCEPT: if the tape has only alternating colors!",
      "fluff": "Robot flies! Ever thought, 'if I could be a fly on that wall?' …",
      "parents": ["Robofish!"],
      "dim": 9,
      "tools": "BASIC",
      "mal_len": 12,
      "tests": ["brbrbrbrbrbr", "brbrbrbbrr"],
      "robot": "flybot",
      "binary": false,
      "malevo": "default",
      "judge": {
        "kind": "accept",
        "note": "all adjacent symbols differ",
        "spec_ref": "JUDGE-2.7",
        "ast": {"op": "adjacent_distinct"}
      }
    }
  ]
}
```

第一步的 `judge.ast` 允许先写成占位（`{"op":"ref","python":"lvl.5"}`），同时把语义写进
`judges.md` 的条款；第二步再换成真 AST 并用向量验证。这样第一步零行为风险。

**`core/assets.lock.json` 片段**

```json
{
  "format": 1,
  "generated_by": "tools/hash_assets.py",
  "summary": {
    "assets": {"files": 206, "bytes": 1982974},
    "hdpack": {"files": 118, "bytes": 10783549}
  },
  "files": {
    "assets/UglyQua.ttf": ["<sha256>", 45216],
    "assets/UI/Start.png": ["<sha256>", 1234]
  }
}
```

（`summary` 是 2026-12-15 实测值；`files` 两条只是格式示意。）

**`.gitattributes`**

```
* text=auto eol=lf
*.png binary
*.jpg binary
*.mp3 binary
*.wav binary
*.ttf binary
*.ico binary
core/data/**/*.json text eol=lf
core/conformance/vectors/*.jsonl text eol=lf
```

理由：向量与 JSON 被 CRLF 污染后，各语言读到的字节不同，哈希类断言会在 Windows 上
莫名其妙地红。

### 6.4 验收命令（五条，缺一不可）

```powershell
# 1. 行为没变：五套测试
.\.venv\Scripts\python.exe tools\run_tests.py

# 2. 六屏渲染与当前基线一致（视觉容差内）
.\.venv\Scripts\python.exe $env:TEMP\ui_shots.py $env:TEMP\shot_step1
#   与 $env:TEMP\shot_old 逐屏比对：本步不该有任何差异

# 3. 关卡/文案/布局导出物与源码一致（防人手漂移）
.\.venv\Scripts\python.exe tools\check_levels.py
.\.venv\Scripts\python.exe tools\export_strings.py --check
.\.venv\Scripts\python.exe tools\export_layout.py --check

# 4. 素材指纹稳定
.\.venv\Scripts\python.exe tools\hash_assets.py --check

# 5. 参考实现能跑通自己的向量
.\.venv\Scripts\python.exe tools\verify_vectors.py
```

### 6.5 明确不在第一步做的事

- 不搬 `manufactoria/` 到 `impl/python/`（等判定器数据化之后再搬，一次到位）
- 不搬 `assets/`、`hdpack/` 到 `core/`（先加 `assets.lock.json` 把指纹立起来）
- 不写判定器 AST 解释器（第二步）
- 不起 Rust 工程（第三步）
- 不合 `refactor/v2-architecture` 分支，不动 `dist/`
- 不改任何用户可见行为（连一个像素都不许变）

---

## 7. 后续步骤与成本（粗估，用于排期）

| 步骤 | 内容 | 风险 | 粗估 |
|---|---|---|---|
| 1（本文） | 契约层：导出、哈希、规范骨架、首版向量、runner 协议、布局锚点 | 零（不动代码） | 1–2 天 |
| 2 | 判定器 AST + 31 关数据化；Python 改为从 `core/data` 读关卡 | 中（行为可能漂移） | 3–5 天，靠向量兜底 |
| 3 | `impl/python/` 搬迁 + 素材进 `core/` + 改 PyInstaller/`run.cmd` | 中（路径连锁） | 1 天 |
| 4 | Rust core（无 GUI）：引擎/判定/编解码/存档 + C ABI + runner | 低（外壳而已） | 2–4 周 |
| 5 | 一个 Rust 前端（SDL2 或 wgpu）：六屏 + 输入 + 音频，观感对齐 | 中（视觉容差内） | 2–4 周 |
| 6 | 手机前端（触摸 → 逻辑坐标、缩放策略、安全区） | 中 | 2–3 周 |

顺序上唯一必须守住的是：**1 → 2 → 3 之后再考虑 4**。没有向量就跑去做 Rust core，
等于用两套猜测互相验证。

视觉要求放宽带来的直接收益：第 5 步从“逐像素对齐”（3–6 周、且常常卡在字体栅格化）
降到“按锚点表对齐 + 人工看图”（2–4 周，且不会被 1 像素的差异卡住）。

---

## 8. 附录：31 关判定器全表（第二步的输入清单）

`accept` 关（18，编号为游戏内 lvl 号）：

| lvl | 关卡 | 判定语义 | 需要的 op |
|---|---|---|---|
| 1 | Robotoast! | 恒真 | `always` |
| 2 | Robocoffee! | 首符号为 b | `prefix` |
| 3 | Robolamp! | b 的个数 ≥ 3 | `count_cmp` |
| 4 | Robofish! | 不含 r | `not_contains` |
| 5 | Robobugs! | 相邻符号两两不同 | `adjacent_distinct` |
| 6 | Robocats! | 末尾是 bb | `suffix` |
| 7 | Robobears! | 长度 < 2 或首尾相同 | `first_eq_last` |
| 11 | Milidogs! | 末尾为 b（二进制：奇数） | `suffix` |
| 15 | Robotanks! | 二进制值 > 15 | `bin_cmp` |
| 16 | Robospies! | 单个 b 后接偶数个 r（4 的幂） | `bin_pattern` |
| 17 | Androids! | b^x r^x | `bin_pattern` |
| 18 | Robo-children! | b 与 r 数量相等 | `count_ratio` |
| 20 | Judiciary! | 偶数长且前后半相同 | `halves_eq` |
| 21 | Teachers! | b^x r^x b^x | `bin_pattern` |
| 22 | Politicians! | b 的个数是 r 的两倍 | `count_ratio` |
| 24 | Engineers! | 回文 | `palindrome` |
| 29 | Seraphim | 以一个 g 分开的两半相同 | `split_eq` |
| 30 | Ophanim | 以 g 分开的两段二进制值 A > B | `bin_split_cmp` |

`output` 关（13）：

| lvl | 关卡 | 生成语义 | 需要的 op |
|---|---|---|---|
| 8 | RC Cars! | 左旋转一格 | `rotate` |
| 9 | Robocars! | b→g、r→y | `map_sym` |
| 10 | Robostilts! | 前置 g、后置 y | `wrap` |
| 12 | Soldiers! | 末尾加 rrr（二进制 ×8） | `append` |
| 13 | Officers! | 二进制 +1 | `bin_add` |
| 14 | Generals! | 二进制 −1 | `bin_add` |
| 19 | Police! | 中间插入 y | `insert_at_half` |
| 23 | Academics! | 反转 | `reverse` |
| 25 | Roborockets! | b↔r 互换 | `swap` |
| 26 | Roboplanes! | 只留全部 b | `only_sym` |
| 27 | Rocket Planes! | 先全部 b 再全部 r | `sorted_by_sym` |
| 28 | Robomecha! | 右旋转一格 | `rotate` |
| 31 | Metatron | 以 g 分开的两段二进制相加 | `bin_split_add` |

`judges.md` 的每条 op 都应对应本表至少一行；本表没出现的 op 不要加。


---

## 9. 第一步完成情况（2026-12-15）

13 项全部落地，代码路径零改动（除 `main.py` 多了入口、`tools/regress.py` 多了 4 条用例）。
实测数字（可复现，别凭记忆引用）：

| 项 | 结果 |
|---|---|
| `tools/hash_assets.py --check` | 324 文件 / 12766523 字节（assets 206 + hdpack 118）一致 |
| `tools/export_levels.py --check` | mainline 28 关 16752 B、bonus 3 关 1668 B 一致（该脚本第二步已退役） |
| `tools/export_strings.py --check` | 118 条（关卡 93 + 界面 25），动态串 0 条 |
| `tools/export_layout.py --check` | 六屏 ink/bright/palette/text_grid 在 ±4px / 60‰ 内一致 |
| `tools/gen_vectors.py --check` | 四组一致 |
| `tools/verify_vectors.py` | 1993 条全过（engine 44 / judges 1923 / codec 22 / save 4） |
| `tools/verify_vectors.py --via-runner` | 1993 条全过，stdout 纯 JSONL |
| 五套测试 | selftest / uitest / regress / playtest / winv 全绿（regress 新增 `contract_runner` 4 条） |
| `pyflakes impl/python/manufactoria` | 0 条 |

与计划的三处偏差，都是有意的：

1. **`judges` 条数超出建议区间（1923 vs 300–2000 上限）**：按关卡字母表穷举到 3–4 层，
   覆盖面比随机抽样稳；单组 197 KB，可接受。
2. **`codec` / `save` 少于建议的 300 条**：这两组的输入空间本来就小，靠精选
   （往返、越界、脏段、坏设置、老形状）比堆随机量有用；真要靠量，下一步加
   `mutation` 组，而不是把同类样本灌进这两组。
3. **`judge.ast` 仍是 `{"op":"ref"}` 占位**：真 AST 是第二步的活。现在 `judges` 向量
   已经把 31 关的语义固定下来了，第二步换 AST 时以「向量零 diff」为验收条件。

另外两件本步顺手做掉的事：

- `export_layout.py` 改为使用**固定存档**（`%TEMP%\manufactoria_layout_fixture.json`，
  31 关全解锁、六段过场都看过）。之前读的是量的人自己的存档，别人进度不同就会量出
  不同骨架，那份 `layout.json` 也就没意义了。
- `main.py` 顶部设 `PYGAME_HIDE_SUPPORT_PROMPT=1`：pygame 的启动欢迎语会写 stdout，
  正好污染 runner 的 JSONL 管道（写 `verify_vectors.py` 时踩到过）。


---

## 10. 第二步完成情况（2026-12-15）

判定器从「Python lambda」变成「数据里的表达式树」，关卡数据成为**唯一事实来源**。

### 10.1 结构变化

| 之前 | 之后 |
|---|---|
| `levels/mainline.py`、`levels/bonus.py` 各一条 `spec(...)` | 删除；28+3 关只在 `core/data/levels/*.json` |
| `judge = accept(lambda s: ...)` / `produce(lambda ...)` | `judge = {"kind": "...", "ast": {"op": ...}}`，由 `levels/astjudge.py` 解释 |
| `model.accept() / produce() / spec() / make_levels()` | 删除（不再有第二套真话） |
| `tools/export_levels.py`（代码 → JSON） | `tools/check_levels.py`（校验 JSON：结构、编号连续、父关存在、AST 可算） |

`levels/__init__.py` 现在读 JSON 建 `Level`：编号必须从 0 连续，父关名必须存在
（**允许往后指**——原版 Soldiers! 就依赖后面的 Androids!，那不是死锁）。

### 10.2 op 词汇表（24 个，见 `core/spec/judges.md` JUDGE-6）

布尔类：`const prefix suffix count_cmp count_ratio not_contains adjacent_distinct
first_eq_last palindrome halves_eq bin_cmp bin_pattern split_eq split_bin_cmp`

生成类：`rotate map_sym wrap append reverse only_sym sorted_by_sym insert_mid
bin_add split_bin_add`

§8 的规划名与实际落地的对应（写文档时别混用）：

| §8 规划名 | 实际 op |
|---|---|
| `always` | `const` |
| `prefix` / `suffix` / `not_contains` | 同名 |
| `count_cmp` / `count_ratio` | 同名（`bin_cmp` 另立） |
| `adjacent_distinct` / `first_eq_last` / `palindrome` / `halves_eq` | 同名 |
| `bin_cmp` | 同名 |
| `bin_pattern`（三种形态） | `bin_pattern` + `kind = pow4 / b_x_r_x / b_r_b` |
| `split_eq` | 同名 |
| `bin_split_cmp` | `split_bin_cmp` |
| `rotate` / `reverse` / `append` / `wrap` / `insert_at_half` | `rotate` / `reverse` / `append` / `wrap` / `insert_mid` |
| `map_sym` / `swap` | 都归 `map_sym`（`swap` 是 `{"b":"r"}` + `default:"b"`） |
| `only_sym` / `sorted_by_sym` | 同名 |
| `bin_add` | 同名（±1 用 `delta`） |
| `bin_split_add` | `split_bin_add` |
| `count_ratio`（Robo-children 的相等） | `count_ratio` + `factor: 1` |

### 10.3 验收证据（实测，可复现）

| 项 | 结果 |
|---|---|
| 逐关比对旧 Python lambda 与新 AST | 18423 条串（穷举 `br` 长 0–6、每个 `br` 串各处插 `g`/`y`、每关 300 条随机 `brgy`、关卡自带 `tests`）**0 条不符** |
| `tools/check_levels.py` | 31 关（28+3），accept 18 / output 13，通过 |
| `tools/gen_vectors.py --check` | 四组**零 diff**（engine 44 / judges 1923 / codec 22 / save 4） |
| `tools/verify_vectors.py`（含 `--via-runner`） | 1993 条全过 |
| 五套测试 | 全绿 |
| `tools/export_strings.py --check` | 118 条一致（关卡名/desc/fluff 从 JSON 读出来仍一致） |
| `tools/export_layout.py --check` | 六屏骨架在 ±4px / 60‰ 内一致 |
| `pyflakes impl/python/manufactoria` | 0 条 |

### 10.4 踩到的两个坑（有教训的两条）

1. **Roborockets!** 原版是 `"r" if c == "b" else "b"`——**任何非 `b`（含 `g`/`y`）都变 `b`**。
   第一版写成 `{"b":"r","r":"b"}` 的双向表，18423 条里立刻暴露 464 条不符。
   现在数据是 `{"table": {"b": "r"}, "default": "b"}`。教训：`map_sym` 的 `default`
   不是装饰，遇到 `g`/`y` 才看得出来。
2. **Metatron** 的 `split_bin_add` 没有「找不到 `g`」的保护，原版直接拿 `find()` 的 `-1`
   去切片。照抄了这个怪癖（JUDGE-6.4），没有「顺手修好」。

两处都是**先写 AST、再拿旧实现逐条对拍**发现的。对拍这一步不能省：向量只覆盖到
`tests` 与生成时的抽样，18423 条穷举才把 `g`/`y` 这类边角挖出来。

---

## 11. 第三步完成情况（2026-12-15）

### 11.1 搬了什么

| 原位置 | 现位置 | 说明 |
|---|---|---|
| `manufactoria/`（13 个子模块 / 包） | `impl/python/manufactoria/` | 参考实现，`conformance.toml` 一起放进 `impl/python/` |
| `main.py` | `impl/python/main.py` | 入口 |
| `assets/`（206 文件） | `core/assets/` | 原版素材，只读，单一副本 |
| `hdpack/`（118 文件） | `core/pack/` | 高清包，`tools/hd_build.py` 的产出目标 |

`tools/`、`ref/`、`hd/`、`shots/`、`packaging/`、`dist/` 位置不动。

### 11.2 路径收敛到一处

新增 `impl/python/manufactoria/paths.py`：`root()` 一个函数判「源码运行（往上三层）/
exe（`sys._MEIPASS`）」，其余 `core/assets`、`core/pack`、`core/data/levels`、
`core/data/strings/en.json` 都从它派生。`assets.py` 的 `ASSET_DIR` / `HD_DIR`、
`levels/__init__.py` 的 `data_dir()` 都改成调它 —— 下次再挪目录只改一个文件。

**没改的地方也重要**：`save_path()` 源码运行时仍然落在**仓库根**
（`Manufactoria-Save.json` 原地不动，老存档直接继续用）。

### 11.3 跟着改的机械点（这次的全部改动面）

- `tools/*.py`：13 个 import `manufactoria` 的脚本，在原有 `sys.path` 那行之后补一行
  `impl/python`；素材路径断言从 `assets/`、`hdpack/` 改成 `core/assets`、`core/pack`
- `tools/regress.py`、`tools/verify_vectors.py`：spawn runner 的入口改成
  `impl/python/main.py`（这两处不改，CR-2..4 与 `--via-runner` 会静默 0 行）
- `tools/export_strings.py`：AST 扫描根从 `ROOT/manufactoria` 改成 `ROOT/impl/python/manufactoria`
  （不改会漏掉全部 `ui.*` 条目，`--check` 只报两条差异，很容易看走眼）
- `tools/hash_assets.py`：`ROOTS = ("core/assets", "core/pack")`，重算 `core/assets.lock.json`
  （324 文件 / 12766523 字节，与搬迁前一致）
- `packaging/build_exe.ps1`：`--paths impl\python`、入口 `impl\python\main.py`、
  三条 `--add-data` 指向 `core\…`；exe 内部布局与源码一致，不再需要两套规则
- `run.cmd`：`impl\python\main.py`
- 文档：`README.md`（跑法与目录树）、`core/README.md`（素材位置那节）、`COMPATIBILITY.md`
  （行名）、`core/conformance/protocol.md`、`packaging/打包说明.md`（参数块 + 本次构建记录）

### 11.4 验收（全绿）

| 项 | 结果 |
|---|---|
| `pyflakes impl/python/manufactoria` | 0 条 |
| 五套测试 `tools/run_tests.py` | 全绿（selftest / uitest / regress / playtest / winv） |
| `tools/hash_assets.py --check` | 324 文件一致 |
| `tools/export_strings.py --check` | 118 条一致 |
| `tools/export_layout.py --check` | 六屏骨架在 ±4 逻辑像素内一致 |
| `tools/check_levels.py` | 31 关（主线 28 + 隐藏 3），accept 18 / output 13 |
| `tools/gen_vectors.py --check` | 四组零 diff（44 / 1923 / 22 / 4） |
| `tools/verify_vectors.py`（直接 + `--via-runner`） | 各 1993 条全过 |
| exe 干净目录冒烟（`PATH` 只留系统目录） | `--shot menu.png` 173703 B、`--level 7 --shot board.png` 64630 B、自动生成存档 414 B，sha256 `517859B0…37F7` |

**结论：搬迁前后对同一台机器是等价的**（所有 `--check` 零 diff、1993 条向量两种跑法都过、
exe 在干净目录里能出同一批画面），所以「第 3 步不该改变任何行为」这条守住了。

### 11.5 这次故意没做（留给后续，都是格式变更而非搬迁）

1. `core/pack/manifest.json` → `pack-v1.json` 并补 `format` / `source_assets_sha256`
2. `core/assets.lock.json` → 文本式 `core/assets/MANIFEST.sha256`
3. `impl/python/` 之外的空壳（`impl/rust-core/`、`impl/<plat>/`）与 `docs/decisions/` 目录

改这三样都要动 `--check` 的比对逻辑与打包参数，混在搬迁里会让「搬迁有没有改变行为」
这条判断变糊。要动就单独一步。

### 11.6 一条经验

搬目录真正的坑不是 `import`，而是**「按目录扫描源码」的工具**：`export_strings.py`
用 `os.walk` 找 `ui.text(...)` 字面量，路径错了不报错、只是少收条目，`--check` 只吐
两条差异（`ui.states.verdict.1/2`），非常容易被当成「本来就是动态串」放过。
搬完必须逐个跑 `--check`，并且**看差异内容**，不能只看退出码。
