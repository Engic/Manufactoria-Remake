# 契约层运行器协议（protocol）

版本：`spec_version = 0.1.0` · 参考实现：`impl/python/manufactoria/conformance.py`（`impl/python/main.py --conformance-runner`）

这是在**任意语言**里实现「能跑向量」的最小接口。实现它，就等于让这个语言的端口
接进了同一套一致性流水线；不需要实现 UI，也不需要能开窗口。

## P-1 传输

- **P-1.1** 进程从 **stdin** 读 JSONL：一行一条向量，UTF-8，LF 换行。
- **P-1.2** 往 **stdout** 写 JSONL：一行一条结果，`ensure_ascii=false` 风格的 UTF-8 原文。
- **P-1.3** stdout 必须**纯净**：只有结果行。启动横幅、日志、进度都写 stderr
  （参考实现为此显式关掉了 pygame 的欢迎语）。
- **P-1.4** 一条向量对应一行结果，顺序与输入一致（`--only <组>` 过滤掉的除外）。
- **P-1.5** 空行忽略；读完 stdin 就退出。
- **P-1.6** 退出码：没有 `fail` 为 `0`，有 `fail` 为 `1`。`skip` 不算失败。

## P-2 向量

必需字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 全局唯一，形如 `ENG-0001`、`JUDGE-0421` |
| `group` | string | `engine` / `judges` / `codec` / `save` |
| `expect` | object | 期望结果；缺失表示「只算不判」（用于观察另一实现的输出） |

各组附加字段：

**(a) engine**

| 字段 | 说明 |
|---|---|
| `board_dim` | 盘面尺寸，5/7/9/11/13 |
| `board` | 机器码（`codec.md`），可为空串 |
| `tape` | 初始纸带字母串 |
| `limit` | 单串 tick 上限，缺省 100000 |

`expect` = `{"verdict": 0|1|2, "ticks": int, "tape_out": "..."}`

**(b) judges**

| 字段 | 说明 |
|---|---|
| `level` | 0 基关卡号 |
| `s` | 输入串 |

`expect` = `{"accept": bool}`；output 关额外带 `"out": "..."`。

**(c) codec**

三选一：

- `{"dim": n, "code": "..."}` → `expect = {"dump": "..."}`
- `{"share": "?lvl=8&code=..."}` → `expect = {"level": 7|None, "code": "..."}`
- `{"make": {"level": 7, "code": "...", "ctm": "可选"}}` → `expect = {"share": "..."}`

**(d) save**

- `{"json": {...}}` → 写进临时目录的 `Manufactoria-Save.json`，用该实现读回来，
  `expect = {"unlocked": [...], "solutions": [...], "max_history": n, "scenes": [...]}`。
- `unlocked` 是全关卡数组（长度 = 关卡数），`solutions` 是**键序数组**（顺序也要对）。

## P-3 结果

```json
{"id":"ENG-0001","group":"engine","status":"pass","actual":{"verdict":1,"ticks":42,"tape_out":"brbb"}}
{"id":"JUDGE-0007","group":"judges","status":"fail","actual":{"accept":true},"detail":"期望 {\"accept\": false}"}
{"id":"CODEC-0003","group":"codec","status":"skip","actual":{},"detail":"本实现不支持 ctm"}
```

- **P-3.1** `status` 只允许 `pass` / `fail` / `skip`。
- **P-3.2** `actual` 是实际算出的结果，字段与 `expect` 同构（比较就是**字典相等**）。
- **P-3.3** `fail` 时 `detail` 建议给出期望值；`skip` 必须说明为什么跳过（缺字段、
  这版还没实现该组）。
- **P-3.4** 实现**不许**为了让向量通过而改向量；向量由参考实现生成（见 `README.md`）。

## P-4 运行

```bash
# 参考实现（Python）
python impl/python/main.py --conformance-runner < core/conformance/vectors/engine@0.1.0.jsonl
python tools/verify_vectors.py --via-runner      # 走协议自查

# 其它语言（示例）
./rust-core --conformance-runner < .../judges@0.1.0.jsonl
```

- **P-4.1** runner 必须能在无显示器、无音频设备的环境里跑。
- **P-4.2** runner 不得写用户存档目录：`save` 组一律用临时目录。
- **P-4.3** 单进程吞吐要求：`judges` 全量（约 1900 条）应在数十秒量级跑完；
  慢可以，但别做「每条重启进程」这种实现。
