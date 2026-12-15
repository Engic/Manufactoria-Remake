# 一致性测试（conformance）

这一层是**语言无关**的验收集。它不关心你怎么画、用什么语言、跑在什么平台上，
只问一件事：同样的输入，你是不是给出同样的输出。

## 三个文件

| 文件 | 内容 |
|---|---|
| `protocol.md` | runner 协议：stdin/stdout 的 JSONL 格式、四组向量字段、结果字段 |
| `gameplay.md` | 功能一致性场景清单（GM-01..GM-55），流程级的验收表 |
| `vectors/*.jsonl` | 黄金向量，参考实现算出来的期望值 |

## 向量怎么来的

**向量是产品资产，由参考实现生成，人不手改。**

```
tools/gen_vectors.py            # 重算并写入 core/conformance/vectors/
tools/gen_vectors.py --check    # 与参考实现比对：不一致说明行为漂了
tools/verify_vectors.py         # 用参考实现跑一遍向量（进程内）
tools/verify_vectors.py --via-runner   # 走 stdin/stdout 协议跑（模拟别的语言接入）
```

四组各管一摊：

| 组 | 管什么 | v0.1.0 条数 |
|---|---|---|
| `engine` | tick 循环、元件语义、判定与 ticks | 44 |
| `judges` | 31 关判定器 × 穷举短串 + 抽样长串 | 1923 |
| `codec` | 机器码 dump/load、分享串 make/parse | 22 |
| `save` | 存档读入（含坏值、老形状） | 4 |

条数是生成出来的，`manifest.json` 里也记着，别在别处复述硬编码。

## 三种流程，别搞混

1. **行为该变**：改代码 → `tools/gen_vectors.py --update` → **看 diff** → 写清为什么变 →
   必要时升 `spec_version` → 各端口重跑 → 更新 `COMPATIBILITY.md`。
2. **行为不该变**：改代码 → `tools/verify_vectors.py` 必须仍是「全部一致」；
   这里飘了就是回归，别用 `--update` 盖过去。
3. **加关卡**：改 `core/data/levels/*.json`（数据就是事实来源）→ `tools/check_levels.py`
   验结构与 AST → `tools/gen_vectors.py` 会为新关卡补 `judges` 向量 → 看 diff（应该只有新增）。

## 加一组新向量（比如以后要测 MALEVOLENCE）

- 在 `manufactoria/conformance.py` 里加一个 `do_<组>` 并登记进 `HANDLERS` 与 `GROUPS`。
- 在 `tools/gen_vectors.py` 里加一个生成函数，登记进 `GROUPS`。
- 在 `protocol.md` 里加字段表。三处必须同时改，缺一个就是未定义行为。

## 文件性质

- `vectors/*.jsonl`、`manifest.json`：**生成，勿手改**（见 `../README.md`）。
- `protocol.md`、`gameplay.md`、本文件：**手写**，review 后入库。
