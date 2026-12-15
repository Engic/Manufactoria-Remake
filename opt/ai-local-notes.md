# 本地大模型试跑记录（2026-12-16，已回退）

结论：**不适合当常驻提案主力，已停用**。`opt/brain.json` 已删，后端回到 `bridge`（文件信箱）。
想再试：写回 `opt/brain.json`（`backend: "ollama"`）即可，代码路径仍在。

## 机器与实测

- i7-1360P（4P+8E / 16 线程，无独显，纯 CPU 推理），64 GB 内存。
- `qwen4-35b-a3b`（37 GB，MoE 3B active）：生成 ~7.5 tok/s；prompt 2200-3000 tok 预填约 75-280 s；
  一次完整提案 2-6 分钟，加一次带反馈重写合计 5-20 分钟。
- `gemma4-26b-a4b`（18 GB）：13×13 关降到 3.8 tok/s；同一关直接 give_up。
- `minicpm5-15b-a2.5b`（9.1 GB）：生成 14.5 tok/s，最快，但能力最弱。
- 两个大模型同时驻留会抢内存，速度进一步掉到 4 tok/s 左右（`OLLAMA_MAX_LOADED_MODELS=2`）。

## 质量实测（qwen4-35b，关掉思考链）

| 关卡 | 结果 |
| --- | --- |
| lvl 1 Robotoast | JSON 正常，判断「已双证最优、无法更优」——正确但无产出 |
| lvl 2 Robocoffee | 写得出一台 3 元件机器，但固定测试 `br` 判错；带反馈重写仍错 |
| lvl 15 Robotanks | 第一版元件名写错（`br` 而非 `p`）；重写两次都在固定测试 `rrrrbbbbr` 判错，20 分钟 0 产出 |

开思考链反而更糟：1600 token 全花在 thinking 里，content 为空、JSON 解析失败。

## 期间修掉的真问题（保留在代码里）

1. **分支器语义文档是错的**（`opt/aibrain.py::TILE_DOC`）：原文写「命中时 facing + {b/g:0, r/y:3}」，
   实际引擎（`impl/python/manufactoria/tiles.py::Puller.direct`，`BLUE=1, RED=2`）是
   `facing = (got*2 - 1 + facing + flip*2) % 4`，即 **b/g 右转 90°、r/y 左转 90°**，命中才吃符号。
   这直接导致模型写的分支器走错方向。已改对。
2. **补了仿真语义说明**（`PROGRAM_DOC`）：入口 (12,y0) 朝下落 row1、每格 1 tick、
   分支器命中吃符号、打点器写纸带尾部、非输出关不要求吃完纸带。
3. **加了带反馈重写**（`aibrain.refine` + `search.ai_round(turns=)`）：第一版被引擎判死后，
   把「哪台机器、几元件、卡在哪条串」连同 `search.diagnose()` 抽检的
   「应当接受/拒绝 vs 实际」回给模型再改。
4. `aibrain.config()` 支持 `OPT_AI_MODEL` / `OPT_AI_THINK` 环境变量临时换模型，不必改文件；
   解析失败原文留在 `opt/brain/raw/`。

## 若要再上本地模型，先解决

- 速度：CPU 上 5-20 分钟/关，一轮 6 关要 1 小时以上，与「每小时一轮」冲突。需要 GPU，或只对 5×5 小关用。
- 能力：13×13 关卡基本无望；5×5 也需要多次反馈+更细的走法提示才可能过关。
