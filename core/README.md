# `core/` —— 契约层

这里是「所有语言实现必须共享、必须一致」的东西。它不含游戏逻辑的**实现**，
只含逻辑的**约定**与**期望值**。任何端口（Python / C++ / Rust / Haskell …）都读同一份
`core/`，谁也不许各自抄一份。

## 目录

```
core/
├─ README.md                  # 本文件：什么手改、什么是生成物
├─ assets/                    # 只读素材：原版 206 + 移植版自绘 7 + 自备音频 32，共 245 个文件
├─ pack/                      # 高清素材包（tools/hd_build.py 生成，125 个文件）
├─ assets.lock.json           # 生成 · 素材哈希锁（路径 + 字节数 + sha256）
├─ assets.policy.md           # 手写 · 素材只读规则、派生包边界、出处许可
├─ data/                      # 共享数据（全部生成，勿手改）
│  ├─ levels/mainline.json    # 28 关主线（手写 · 事实来源）
│  ├─ levels/bonus.json       # 3 关隐藏关（手写 · 事实来源）
│  ├─ levels/schema.json      # 关卡数据 schema（手写）
│  ├─ strings/en.json         # 界面与关卡文案（按出处编号）
│  └─ layout.json             # 六屏骨架：ink/bright/palette/text_grid
├─ spec/                      # 手写 · 条款化规范（九份）
│  ├─ engine.md  tiles.md  judges.md  malevolence.md
│  ├─ codec.md   save.md   share.md   interaction.md  render.md
└─ conformance/               # 一致性验收
   ├─ README.md  protocol.md  gameplay.md      # 手写
   └─ vectors/*.jsonl + manifest.json          # 生成 · 黄金向量
```

## 手改 vs 生成（这条最重要）

| 路径 | 性质 | 改法 |
|---|---|---|
| `spec/*.md` | 手写 | 直接改，改完升条款号，review |
| `conformance/{README,protocol,gameplay}.md` | 手写 | 直接改 |
| `data/levels/schema.json` | 手写 | 加字段 / 加 op 才改 |
| `data/levels/*.json` | **手写 · 事实来源** | 直接改；改完跑 `tools/check_levels.py` + `gen_vectors.py --check` |
| `data/strings/en.json` | **生成** | `tools/export_strings.py`，源头是代码里的字面量 |
| `data/layout.json` | **生成** | `tools/export_layout.py`，源头是实际渲染的一帧 |
| `assets.lock.json` | **生成** | `tools/hash_assets.py` |
| `conformance/vectors/*` | **生成** | `tools/gen_vectors.py` |

生成物一律带 `generated_by` / `format` / `spec_version` 头，`--check` 模式能验证
「文件还是不是当前实现的样子」。**手改生成物 = 下次 `--check` 必红**。

## 素材位置

素材已经归位到 `core/` 下：`core/assets/`（原版原图 206 个 + 移植版自绘 7 个（`UI/load_button.png`，以及
v2.0.6 主菜单声音控件的 `UI/bgm_{on,off}.png`、`UI/sfx_{on,off}.png`、`UI/volume_steps{,_on}.png`）
+ 移植版自备音频 32 个（`sound/`：24 条 wav 音效 + 8 首循环 ogg BGM，v2.0.5），共 245 个文件）与 `core/pack/`
（高清包，125 个文件）。`core/assets.lock.json` 记的是它们的哈希
（合计 370 文件 / 23104693 字节），路径一律从仓库根算。规则见 `assets.policy.md`。

## 验证命令（全绿才算契约成立）

```bash
python tools/hash_assets.py --check
python tools/check_levels.py
python tools/export_strings.py --check
python tools/export_layout.py --check
python tools/gen_vectors.py --check
python tools/verify_vectors.py
python tools/verify_vectors.py --via-runner
```

## 出处与许可

- 源码与素材：<https://github.com/PleasingFungus/Manufactoria>（MIT，PleasingFungus / Jack Smack）
- `core/data/*` 是从本复刻项目的实现导出的**派生数据**，沿用同一许可。
- 派生的前提是「不改素材内容」：见 `assets.policy.md`。
