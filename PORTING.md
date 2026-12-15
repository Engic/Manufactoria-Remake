# PORTING.md —— 多语言实现与一致性总纲

写给"同一个游戏，用 Python / C++ / Rust / Haskell 各写一份，共用素材、文案、关卡数据，
还要长期保证功能一致"这件事。

本文先用一节算清这笔账（哪些部分值得多语言），给出目标架构与目录命名法，
再给出**第一步**可以直接落地的清单（新增哪些文件、每个文件长什么样、怎么验收）。
最后附 31 关判定器的完整归纳 —— 那是"关卡数据能不能真正语言无关"的关键。

---

## 0. 结论

**不要维护"N 份等价实现"。** 那是这个项目里最贵、最容易烂的路线：真正的难点不是
引擎（157 行 + 每元件 20 行语义），而是 5600 多行像素级复刻的界面；把界面重写 N 遍，
收益为零、对齐成本无穷。

推荐的形态是四层：

```
  L0 规范与数据      core/            语言无关：素材、文案、关卡数据、行为规范
  L1 参考实现        impl/python/     现状这份，同时充当"判决标准"（oracle）
  L2 可移植核心      impl/rust-core/  引擎 + 判定 + 编解码 + 存档，出 C ABI
  L3 平台前端        impl/<plat>/     只负责画面、输入、音频、平台集成
  —— 横切 ——         core/conformance/ 向量 + 统一 runner 协议，所有实现都跑它
```

- 一致性靠**数据契约 + 黄金向量**保，不靠"两边都小心点"。
- C++ / Haskell 什么时候进？作为前端或"可执行规范"随时可以进；作为**完整端口**
  （含界面）只有在确实要交付时才值得，且必须先进能力矩阵、按 SKIP 记账。
- Haskell 的最佳岗位是**可执行规范**：把 `core/spec/judges.md` 写成 Haskell 里的
  纯函数 + QuickCheck 属性，失败时反查参考实现 —— 这比再写一个 GUI 有用得多。

---

## 1. 先算账：哪些部分值得多语言

| 模块 | 现状规模 | 迁移价值 | 结论 |
|---|---|---|---|
| `engine.py`（纸带/机器人/判定执行/MALEVOLENCE） | 157 行 | 高：纯逻辑、确定性、平台无关 | **必进核心层**，用向量锁死 |
| `tiles.py` 的语义（`direct/die/spark`） | 约 200 行 | 高：元件规则就是游戏规则 | **必进核心层** |
| `tiles.py` 的 `draw/art` | 约 150 行 | 无：纯绘制 | 留在各实现的前端 |
| `levels/`（31 关数据结构 + 判定器） | 500 行 | 极高：数据即产品 | **必须外置成语言无关数据**（见 §4.3） |
| `save.py` / `share.py`（存档、分享串） | 412 行 | 高：跨版本必须互认 | 进核心层 + 编解码向量 |
| `ui/`（9 模块）+ `states/`（19 模块） | 5668 行 | 低：像素级复刻，重写=重做一遍美术 | **不要跨语言重写**；靠截图哈希对齐 |
| `tools/`（五套测试） | 5297 行 | 中：只有语义部分可移植 | 语义部分 → 向量；UI 部分每实现自备 |
| `assets/` + `hdpack/` | 206 + 118 文件 | 极高：共同的"美术事实" | **单一副本 + 哈希锁**（见 §4.1） |

一句话：**把 10% 的硬逻辑做成严格共享的核心，把 90% 的软界面留成各平台自己的事。**

当前这份 Python 实现里的具体数字（用于后面的能力矩阵与成本估算）：

- 31 关 = 28 主线 + 3 隐藏；判定器 18 个 accept 关 + 13 个 output 关；固定测试串 48 条
- MALEVOLENCE 过滤器 5 种（default / binary / even / gt0 / multi）
- 盘面边长 5 / 7 / 9 / 11 / 13
- 存档 `Manufactoria-Save.json`；机器码 `c9:3f3;`；分享串 `?lvl=8&code=…`
- 版本号现状：`PORT_VERSION = "1.6.4"`

---

## 2. 目标架构：一个规范 + 一个参考实现 + 一个可移植核心 + 多前端

### 2.1 层职责

| 层 | 放什么 | 谁改 | 变更节奏 | 改错的后果 |
|---|---|---|---|---|
| **L0 规范数据** | 素材、文案、关卡 JSON、行为规范 md、向量 | 全体（走 review） | 慢，跟"游戏内容"绑定 | 所有实现一起错，且**错得一模一样**（最危险） |
| **L1 参考实现** | 现在这份 Python（pygame） | 你 | 快，边玩边改 | 单边漂移，被向量拦下 |
| **L2 可移植核心** | Rust：引擎/判定/编解码/存档 + C ABI | 你 | 中，跟 spec 版本走 | 前端全歪，被向量拦下 |
| **L3 前端** | 各平台渲染、输入、音频、窗口 | 你 | 快 | 单平台坏，不影响别人 |
| **横切** | 向量 + runner 协议 + CI 矩阵 | 你 | 跟 spec 版本走 | 一致性失去可测性 |

### 2.2 为什么不是 Haxe 那一套

Haxe/HaxeFlixel 能给多平台出同一份源码 —— 但前提是**用 Haxe 重写**，等于把现有
5600 行 pygame 界面重做一遍，且 Haskell 完全被排除在外。你的目标是"用不同语言各写一份
并保持一致"，那不是共享源码问题，是**契约问题**。所以这里选"共享数据与测试向量"，
不选"共享源码"。

### 2.3 唯一允许的"共享代码"形态

不同语言之间只剩两种合法的共享代码形态：

1. **C ABI 动态库**（Rust 出 `cdylib`/`staticlib`，C++/Haskell/ObjC/Swift 通过 FFI 调）。
2. **进程级 CLI 协议**（`conformance-runner` 读 stdin 写 stdout，只用于测试，不用于产品）。

除此之外，任何"两份代码要保持一致"的想法都要转成"一份数据 + 一组向量"。

---

## 3. 目录结构与命名法

### 3.1 目标树

```
Manufactoria/
├─ core/                              # 语言无关的一切（L0）
│  ├─ README.md                       # 什么能手改、什么是生成物
│  ├─ assets/                         # 素材单一副本（现状 assets/ 搬进来）
│  │  ├─ MANIFEST.sha256              # 逐文件 sha256 + 字节数（由脚本生成）
│  │  └─ …                            # Backgrounds/ Components/ sound/ UI/ 等原样
│  ├─ pack/                           # 高清包与其规范（现状 hdpack/ 搬进来）
│  │  ├─ pack-v1.json                 # 原 manifest.json，补 format 字段后改名
│  │  └─ …
│  ├─ data/
│  │  ├─ levels/
│  │  │  ├─ schema.json               # JSON Schema（导出时校验）
│  │  │  ├─ mainline.json             # 28 关（由 levels/mainline.py 导出）
│  │  │  ├─ bonus.json                # 3 关隐藏
│  │  │  └─ judges.json               # 判定器 AST（第二步才拆出来）
│  │  └─ strings/
│  │     ├─ en.json                   # 全部用户可见英文（含关卡名/desc/fluff）
│  │     └─ zh-Hans.json              # 以后要中文化就加这里
│  ├─ spec/                           # 行为规范，条款编号，语言无关
│  │  ├─ engine.md                    # 节拍/顺序/超时/终止条件
│  │  ├─ tiles.md                     # 8 种元件的语义表
│  │  ├─ judges.md                    # 判定谓词 DSL 的 op 表与语义
│  │  ├─ malevolence.md               # 反例扫描算法
│  │  ├─ codec.md                     # 机器码 / 分享串
│  │  ├─ save.md                      # 存档格式与迁移
│  │  └─ render.md                    # 逻辑坐标系、缩放、混色、字形图集
│  └─ conformance/
│     ├─ README.md                    # 向量格式与"怎么加一组新向量"
│     ├─ protocol.md                  # runner 的 stdin/stdout JSONL 协议
│     └─ vectors/
│        ├─ engine@1.0.0.jsonl        # 步进语义
│        ├─ judges@1.0.0.jsonl        # 31 关判定（穷举 + 边界）
│        ├─ codec@1.0.0.jsonl         # 机器码 / 分享串
│        ├─ save@1.0.0.jsonl          # 存档读写与迁移
│        └─ render@1.0.0.jsonl        # 六屏 × 3 倍 截图哈希（可选严格层）
├─ impl/
│  ├─ python/                         # L1 参考实现（现状整体搬进来，见 §6.5）
│  │  └─ conformance.toml             # 能力声明
│  ├─ rust-core/                      # L2 可移植核心 + C ABI
│  │  ├─ Cargo.toml
│  │  ├─ include/manufactoria_core.h  # 手写、与 spec 同步的 ABI
│  │  └─ conformance.toml
│  └─ <plat>/                         # L3 前端：desktop / android / ios / wasm
│     └─ conformance.toml
├─ tools/                             # 跨实现工具（导出、生成向量、哈希、差分模糊）
│  ├─ export_levels.py
│  ├─ export_strings.py
│  ├─ hash_assets.py
│  ├─ gen_vectors.py
│  ├─ verify_vectors.py
│  └─ fuzz_diff.py
├─ docs/
│  └─ decisions/                      # 架构决策记录 ADR-0001-*.md（一句话 + 后果）
├─ PORTING.md  COMPATIBILITY.md  README.md  TESTING.md  LEVELS.md  PLAYTEST.md
└─ .gitattributes                     # 保证 JSON/向量在 Windows/Linux 上字节一致
```

### 3.2 命名规则（照这个来，别自由发挥）

| 类别 | 规则 | 例子 |
|---|---|---|
| 目录 | 全小写，内容多者用复数 | `levels/`、`strings/`、`vectors/`、`tools/` |
| 数据文件 | kebab-case + 显式版本（格式有版本时） | `mainline.json`、`pack-v1.json`、`save-v1.json` |
| 规范文档 | `core/spec/<域>.md`，域名单数、小写 | `judges.md`、`codec.md` |
| 规范条款号 | `<域大写>-<节>.<条>` | `ENG-3.2`、`JUDGE-2.1`、`CODEC-1.4` |
| 向量文件 | `<域>@<spec 版本>.jsonl` | `engine@1.0.0.jsonl` |
| 能力标识 | 点分小写 | `core.engine`、`core.judge`、`codec.board`、`save.v1`、`render.logical@3x` |
| 各实现 | `impl/<lang>/`，语言名用官方小写 | `impl/python/`、`impl/rust-core/` |
| 生成物 | 文件名不带 `gen` 也能认，但必须在 `core/README.md` 列明"生成，勿手改" | `core/assets/MANIFEST.sha256` |
| 一次性脚本 | `tools/` 里带用途前缀，不放进 `impl/` | `tools/export_levels.py` |

### 3.3 手写物 vs 生成物（这条纪律最重要）

| 文件 | 性质 | 谁能改 | 漂移防护 |
|---|---|---|---|
| `core/data/levels/*.json` | 生成（从源码导出） | 只改导出源 | `tools/export_levels.py --check` |
| `core/data/strings/en.json` | 半生成：先导出、之后手改 | 手改 | `tools/export_strings.py --check` 只报"源码里有、JSON 里没有"的新串 |
| `core/assets/MANIFEST.sha256` | 生成 | 脚本 | `tools/hash_assets.py --check` |
| `core/conformance/vectors/*.jsonl` | 生成 + 人工 review | 脚本生成，review 后入库 | `tools/gen_vectors.py --check` |
| `core/spec/*.md` | 手写 | 手写 | review |
| `impl/*/` | 手写 | 手写 | 向量 + 测试 |

生成物一律入库（这样端口方不必先跑 Python 才能开发），但**必须能被 `--check` 复现**。
这是"数据不会悄悄漂移"的唯一可靠办法。

---

## 4. 四类共享物怎么共享

### 4.1 素材（图、音、字体）

- **单一副本**：只有 `core/assets/` 一份，任何实现都不许自带改过的图。
- **哈希锁**：`core/assets/MANIFEST.sha256` 逐文件 `sha256  size  path`，CI 每次校验。
  别人改了一个像素而没重新生成清单 → 立刻红。
- **高清包**：现在是 `hdpack/manifest.json`，内容是
  `{"Backgrounds/Manufactoria.png": [8.0, 271, 55]}` —— 即
  `[f, 原图宽, 原图高]`，`f = 高清宽 / 原图宽`（`tools/hd_build.py` 生成，保留 5 位小数），
  运行时 `ui.Canvas` 用它反推缩放。第一步只加两个字段：`"format": 1` 和
  `"source_assets_sha256": "…"`，改名 `core/pack/pack-v1.json`。
  以后所有实现按 pack 规范取图，不再各自扫目录。
- **字体必须"烘"成字形图集**（这条是像素一致性的生死线）：
  - 现在每个实现都会自己用某个 FreeType/HarfBuzz 版本栅格化 `UglyQua.ttf`；
    不同版本的字形边缘差 1 像素，你永远对不齐，因为差异不在你的代码里。
  - 做法：由参考实现（或一个小工具）**一次性**生成
    `core/assets/fonts/uglyqua@3x.pack`：一张灰度图集 + 每字形的
    `{codepoint, x, y, w, h, advance, bearing, baseline}` + 图集 sha256。
    所有实现只做 blit，不做栅格化。字号只有少数几档（6/7/9/12/16 等），图集很小。
  - 代价：失去"任意字号"能力。这个游戏不需要任意字号。
- **音频**：WAV/MP3 原样共享。需要规定的是**混音参数表**（音量、循环、衰减），
  写成 `core/data/audio.json`，避免每个实现"听着差不多"。

### 4.2 字符串

现在文案全部硬编码在 `levels/*.py`、`states/*.py`、`ui/*.py` 里。第一步抽成键值表：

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
- 代码里不再出现用户可见英文字面量；`tools/lint_strings.py` 扫源码里的
  `ui.text(... "..." ...)` 之类，报出未入表的字符串。
- 关卡名/desc/fluff 属于内容数据，放 `en.json` 而不是 `levels.json`，
  这样加一个 `zh-Hans.json` 就等于完成汉化。

### 4.3 关卡数据（关键：判定器怎么描述）

现状：31 关写在 `levels/mainline.py` / `bonus.py` 里，判定器是 **Python lambda**：

```python
spec("Robolamp!", "…", "…", ["Robocoffee!"], 7, BASIC, 12, ["rrrrrrrbbb", "rrrrrrrrbb"],
     accept(lambda s: s.count("b") >= 3), "lava")
```

lambda 不可移植，必须变成数据。但注意一件事：**游戏运行时要对玩家任意输入判对错，
所以判定器不能只是一张对照表** —— 必须有可执行的表示。方案是"声明式 AST + 向量验证"：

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
再用 `judges@1.0.0.jsonl` 证明它与参考实现完全等价 ——
向量里放着**穷举到长度 N 的全部串**（字母表按关卡不同，最大 4 个符号，
长度 ≤ 8 时是 4^8 = 65536 条，压成 jsonl 也就几 MB，可以只存哈希或按需抽样）。

**31 关需要多少个 op？** 我把现有判定器全部归纳过（见附录 §8），结论很收敛：

- 谓词 15 个 op：`always` / `prefix` / `suffix` / `contains`（现有 31 关未用到，保留）/
  `not_contains` / `count_cmp` / `count_ratio` / `adjacent_distinct` / `first_eq_last` /
  `palindrome` / `halves_eq` / `split_eq` / `bin_cmp` / `bin_pattern` / `bin_split_cmp`
- 生成器 11 个 op：`rotate` / `map_sym` / `wrap` / `append` / `insert_at_half` /
  `reverse` / `swap` / `only_sym` / `sorted_by_sym` / `bin_add` / `bin_split_add`

实际用到的是 14 + 11 = 25 个 op 覆盖全部 31 关（`contains` 空着）。
也就是说：**关卡数据的语言无关化是可控的工程量，不是无底洞。**
这一步放在第二步做（见 §7），第一步只做"导出 + schema + 人工可读的判定语义表"，
避免一次动太多。

### 4.4 测试用例（不要共享测试代码，共享测试数据）

这是整件事最容易做错的地方。三条铁律：

1. **不共享测试代码。** 每个语言的测试框架、断言风格、mock 手段都不同；
   强行"同一份测试跑遍所有语言"只会得到一个谁都不愿意维护的元框架。
2. **共享测试向量 + 统一 runner 协议。** 每个实现提供一个
   `impl/<lang>/conformance-runner`（可执行文件或脚本），读 stdin 的 JSONL，
   逐行写 stdout 的 JSONL 结果。协议固定，实现自由。
3. **向量由参考实现生成，人工 review 后入库。** 向量是**产品资产**，不是测试的副产品：
   它同时是"这个游戏到底是什么行为"的可执行档案。

分层（按成本从低到高，全部建议做）：

| 层 | 内容 | 规模 | 谁生成 |
|---|---|---|---|
| **A 语义向量** | `(机器码, 输入串, tick 上限) → (判定, 输出串, ticks)`；MALEVOLENCE 扫描结果 | 几千条 | `tools/gen_vectors.py` |
| **B 编解码向量** | 机器码 ↔ 盘面、分享串解析、存档读写与迁移 | 几百条 | 同上 |
| **C 渲染向量** | 六屏 × 3 倍分辨率 PNG 的 sha256（严格层，可开关） | 6 条 | 同上（`Game(scale=3, headless=True)`） |
| **D 差分模糊** | 随机盘面/随机串，同时喂参考实现和端口，比结果 | 无限 | `tools/fuzz_diff.py` |
| **E 人工验收** | `PLAYTEST.md` 的实操脚本 | — | 人 |

向量样例（`engine@1.0.0.jsonl` 一行）：

```json
{"id":"ENG-0001","board":"c9:3f3f...;","tape":"brb","limit":100000,"expect":{"verdict":1,"ticks":42,"tape_out":"brbb"}}
```

`verdict` 用数字（`0`=REJECT / `1`=ACCEPT / `2`=TIMEOUT），与 `engine.py` 的常量一致，
避免各语言对"枚举怎么序列化成字符串"各写一套。

runner 协议（`core/conformance/protocol.md` 全文很短）：

```
stdin  每行一个 JSON 向量（原样透传 .jsonl 的行）
stdout 每行一个 JSON 结果：{"id":"…","status":"pass|fail|skip","actual":{…},"detail":"…"}
exit   0 = 没有 fail（skip 不算 fail）；1 = 有 fail；2 = 协议/加载错误
```

配套要求：runner 必须接受 `--only <域>`，并且**在 stdout 里显式列出自己 skip 了什么**
（例如老版本端口还没实现 `core.malevo`）。CI 里 skip 不算红，但会打印"能力缺口"，
防止"看起来全绿其实没测"。

**差分模糊测试是性价比最高的一层**：便宜、覆盖广、能发现你没想到的边界
（比如空纸带、机器吃自己、超时边界 tick 数）。它要求参考实现能以进程方式被调用，
所以第一步就要给它加一个 `--jsonl-runner` 模式（见 §6.2 第 10 项）。

---

## 5. 一致性怎么管

### 5.1 三种版本号，别混用

| 版本 | 含义 | 形态 | 谁升 |
|---|---|---|---|
| `spec_version` | 规则 + 数据契约 | `1.0.0`（语义化） | 语义变更时 +1 |
| `format_version` | 机器码/存档/包的二进制或 JSON 格式 | 整数 `1` | 格式变更时 +1，并写迁移 |
| `impl_version` | 各语言自己的构建号 | `py-1.6.4`、`rs-0.3.0` | 各实现自己升 |

`Manufactoria-Save.json` 里加 `"format": 1`（现在没有）—— 这一步必须做，
否则第二个实现读老存档时无法判断"这是老格式还是字段缺失"。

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
```

规则：没实现的能力**必须写成 `skip`**，不能省略；省略等于"声称支持但没测"。

### 5.3 DoD：改一处语义要走完 5 步

1. 改 `core/spec/*.md`（先改规范，写清条款编号）
2. 改参考实现（Python），跑五套测试
3. `tools/gen_vectors.py --update` 重新生成向量，**看 diff**：
   - diff 为空 → 你改的只是实现细节，很好
   - diff 非空 → 这就是"行为变了"的证据，逐条确认是想要的
4. `spec_version` +1（语义变）/ 或只更新向量无版本变更（实现细节）
5. 所有端口重跑 conformance，更新 `COMPATIBILITY.md`

反过来，**纯重构**（不改语义）的第 3 步 diff 必须为空 —— 这条规矩让重构终于有了
机械化的验收标准，不再靠"截图看起来一样"。

### 5.4 CI

单仓库、多 job，按"需要图形环境与否"拆：

| job | 跑什么 | 环境 |
|---|---|---|
| `py-tests` | 五套测试 + 六屏哈希 | Windows（pygame 要真/模拟显示） |
| `py-vectors` | `verify_vectors.py` + `export_*.py --check` + `hash_assets.py --check` | Linux 够用（纯逻辑） |
| `rs-conformance` | rust-core 的 runner 跑 A/B 组向量 | Linux |
| `render-screenshot` | 各前端×六屏 sha256（严格层，可选） | 各平台 |
| `parity-report` | 汇总所有 runner 输出成 `conformance/report.md` 并提交 | Linux |

### 5.5 分支与提交

- **别用长期分支承载"另一种实现"**：本仓库已经有教训 —— `refactor/v2-architecture`
  挂着一堆提交不合并，越拖越难验。多语言一律用**目录**隔离（`impl/<lang>/`），
  主干永远是可运行、可测的状态。
- 提交粒度：`spec:` / `data:` / `vectors:` / `impl(py):` / `impl(rs):` / `refactor:`
  前缀分开写。语义变更与重构**不许混在一个提交里**（否则第 3 步 diff 无法解读）。

---

## 6. 第一步：眼前的项目怎么调整（可执行清单）

### 6.1 原则

1. **这一步不改一行游戏代码，不搬任何现有目录。** 只新增"契约层"文件。
   验收方式就是"什么都没变"：五套测试全绿 + 六屏截图 sha256 与现状逐字节一致。
2. 新增文件全部是**可复现的生成物 + 规范文档**，不引入新依赖（只标准库）。
3. 目标树里 `impl/python/` 的搬迁**先不做**（见 §6.5），因为 PyInstaller
   `--add-data assets;assets`、`run.cmd`、`.venv`、`tools/` 的相对路径会连锁变动，
   那是一次独立的、有明确验收的提交。

### 6.2 要新增的文件（12 项，逐项说明）

| # | 路径 | 内容 | 怎么来 | 验收 |
|---|---|---|---|---|
| 1 | `core/README.md` | 契约层说明：什么手改、什么是生成物、素材许可（MIT / PleasingFungus） | 手写 | 能照它判断每个文件性质 |
| 2 | `core/data/levels/schema.json` | 关卡 JSON Schema（字段、取值范围、枚举） | 手写 | `jsonschema` 可验（或自制 30 行校验） |
| 3 | `core/data/levels/mainline.json` | 28 关导出 | `tools/export_levels.py` | `--check` 与源码一致 |
| 4 | `core/data/levels/bonus.json` | 3 关导出 | 同上 | 同上 |
| 5 | `core/data/strings/en.json` | 关卡名/desc/fluff + 常用 UI 文案 | `tools/export_strings.py` | `--check` 无未入表新串 |
| 6 | `core/assets.lock.json` | 206 + 118 文件的 sha256、字节数、汇总 | `tools/hash_assets.py` | `--check` 幂等 |
| 7 | `core/assets.policy.md` | 只读规则、派生包允许范围、出处与许可 | 手写 | — |
| 8 | `core/spec/{engine,tiles,judges,malevolence,codec,save,share,render}.md` | 条款化规范骨架，已确定条款写死，未定标 `TODO(SPEC-n)` | 从 `LEVELS.md`、`README.md`、源码提炼 | 每条都能指到代码或测试 |
| 9 | `core/conformance/README.md` + `protocol.md` | 向量格式、runner 协议、命名法 | 手写 | 照它能写出第二个 runner |
| 10 | `core/conformance/vectors/{engine,judges,codec,save}@0.1.0.jsonl` | 首版向量（建议各 300–2000 条） | `tools/gen_vectors.py` | `tools/verify_vectors.py` 全过 |
| 11 | `tools/{export_levels,export_strings,hash_assets,gen_vectors,verify_vectors}.py` | 五个纯标准库脚本 | 手写 | 全部支持 `--check`（除 gen 用 `--update`） |
| 12 | `PORTING.md`（本文）+ `COMPATIBILITY.md` + `.gitattributes` | 总纲、能力矩阵、行尾归一 | 手写 | — |

外加一件小事但很关键：给 `main.py` 加一个隐藏模式

```
python main.py --conformance-runner            # 读 stdin JSONL，写 stdout JSONL
```

它就是"参考实现的 runner"，让差分模糊测试和第二个实现都能调它。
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

第一步的 `judge.ast` 允许先写成占位（`{"op":"ref","python":"lvl.5"}`），
同时把语义写进 `judges.md` 的条款里；第二步再换成真 AST 并用向量验证。
这样第一步零行为风险，第二步才动判定器。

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

（`summary` 里的数字是 2026-12-15 实测的当前值；`files` 里的两个条目只是格式示意。）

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

理由：向量与 JSON 一旦被 CRLF 污染，各语言读到的字节不同，
用"文件哈希当向量"的那类断言（§4.4 C 层）会在 Windows 上莫名其妙地红。

### 6.4 验收命令（五条，缺一不可）

```powershell
# 1. 行为没变：五套测试
.\.venv\Scripts\python.exe tools\run_tests.py

# 2. 六屏渲染与当前基线逐字节一致
.\.venv\Scripts\python.exe $env:TEMP\ui_shots.py $env:TEMP\shot_step1
#   逐文件比对 $env:TEMP\shot_old 的 sha256

# 3. 关卡/文案导出物与源码一致（防人手漂移）
.\.venv\Scripts\python.exe tools\export_levels.py --check
.\.venv\Scripts\python.exe tools\export_strings.py --check

# 4. 素材指纹稳定
.\.venv\Scripts\python.exe tools\hash_assets.py --check

# 5. 参考实现能跑通自己的向量
.\.venv\Scripts\python.exe tools\verify_vectors.py
```

### 6.5 明确不在第一步做的事

- 不搬 `manufactoria/` 到 `impl/python/`（等第二步判定器数据化之后再搬，一次到位）
- 不搬 `assets/`、`hdpack/` 到 `core/`（同上；先加 `assets.lock.json` 把指纹立起来）
- 不写判定器 AST 解释器（第二步）
- 不起 Rust 工程（第三步）
- 不合 `refactor/v2-architecture` 分支，不动 `dist/`
- 不改任何用户可见行为（连一个像素都不许变）

---

## 7. 后续步骤与成本（粗估，用于排期）

| 步骤 | 内容 | 风险 | 粗估 |
|---|---|---|---|
| 1（本文） | 契约层：导出、哈希、规范骨架、首版向量、runner 协议 | 零（不动代码） | 1–2 天 |
| 2 | 判定器 AST + 31 关数据化；Python 改为从 `core/data` 读关卡 | 中（行为可能漂移） | 3–5 天，靠向量兜底 |
| 3 | `impl/python/` 搬迁 + 素材进 `core/` + 改 PyInstaller/`run.cmd` | 中（路径连锁） | 1 天 |
| 4 | Rust core（无 GUI）：引擎/判定/编解码/存档 + C ABI + runner | 低（外壳而已） | 2–4 周 |
| 5 | 一个 Rust 前端（SDL2 或 wgpu）：六屏 + 输入 + 音频 | 高（像素对齐） | 3–6 周 |
| 6 | 手机前端（触摸 → 逻辑坐标、缩放策略、安全区） | 中 | 2–4 周 |

顺序上唯一必须守住的是：**1 → 2 → 3 之后再考虑 4**。没有向量就跑去做 Rust core，
等于用两套猜测互相验证。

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
