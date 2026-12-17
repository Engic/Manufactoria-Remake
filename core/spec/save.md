# 存档规范（save）

状态：`v0.1.0` · 参考实现：`manufactoria/save.py`、`manufactoria/assets.py:save_path`
· 对应向量：`vectors/save@0.1.0.jsonl`

存档是唯一跨会话的状态：解锁到哪、每关最好成绩、每关的机器历史、看过哪些过场、
自定义关槽位、设置项。别的实现必须能读同一份文件、写回形状也不许走样。

## SAVE-1 位置与文件名

- **SAVE-1.1** 文件名固定 `Manufactoria-Save.json`。**绝不**读写别人的 `save.json`。
- **SAVE-1.2** 源码运行：放项目根。打包运行：优先 exe 同目录（绿色版），
  该目录不可写则退到 `%APPDATA%\Manufactoria\`，再不行退到 `~/Manufactoria/`。
- **SAVE-1.3** 首次启动**没有存档文件时就地新建**一份（含默认设置），不是只在内存里凑合。
- **SAVE-1.4** 写入必须原子：先写 `<路径>.tmp`，再 `replace` 覆盖。断电不许留半个文件。

## SAVE-2 文件形状

```json
{
  "version": "1.30l",
  "settings": {"max_history": 60, "bgm": true, "sfx": true},
  "unlocked": {"关卡名": 1},
  "times": {"关卡名": 1234},
  "parts": {"关卡名": 17},
  "solutions": {"关卡名": [{"code": "?lvl=3&code=c9:3f3;", "ok": true}]},
  "scenes": [true, false, false, false, false, false],
  "custom": ["?lvl=32&code=c1:1f1;&ctm=名字_;描述;"]
}
```

- **SAVE-2.1** 只写非 0 的解锁项（`unlocked` 里值为 0 的键不落盘）。
- **SAVE-2.2** `times` / `parts` 只记**最好**成绩（更小才覆盖），单位分别是 tick 与元件数。
- **SAVE-2.3** `scenes` 固定 6 项，含义依次：0 序章、1 分支、2 输出、3 颜色、4 二进制、
  5 结尾那封信。
- **SAVE-2.4** `custom` 固定 `CUSTOM_MAX = 32` 个槽位，空槽是 `""`。
- **SAVE-2.5** 键名就是关卡名（原版如此）；官方关按 `LEVELS` 顺序认，
  自定义关按「槽位 + 名字」认。
- **SAVE-2.6** `settings.bgm` / `settings.sfx` 是主菜单右下角两个声音开关（背景音乐 / 音效，
  v2.0.5 起）；缺省或写坏一律算开（`true`），认 `false`/`0`/`off`/`no` 为关；缺字段的老存档照读。

## SAVE-3 关卡状态

- **SAVE-3.1** `0 = LOCKED`、`1 = UNLOCKED`、`2 = BEATEN`。
- **SAVE-3.2** 首关（index 0）初始为 `UNLOCKED`。
- **SAVE-3.3** 解锁传播：某关所有 `parents` 都 `BEATEN` → 该关从 `LOCKED` 变 `UNLOCKED`。
- **SAVE-3.4** 三关隐藏关按链式解锁：前一个隐藏关 `BEATEN` 才放下一关。
- **SAVE-3.5** 已 `UNLOCKED` / `BEATEN` 的关卡不会因为父关变化退回 `LOCKED`（进度只进不退）。

## SAVE-4 机器历史

- **SAVE-4.1** 每关一份历史列表，**最新在最前**。
- **SAVE-4.2** 只有最前一条允许 `ok = false`（当前这台还没通关的机器）；其余全 `true`。
- **SAVE-4.3** 同一布局只留一条：按「规范化机器码」比较（`codec.md` CODEC-4），
  命中就把老那条提到最前、标成 `ok = true`，不新增。
- **SAVE-4.4** 空白盘面不算一台机器，不留历史。
- **SAVE-4.5** 上限由 `settings.max_history` 决定：`0` = 不限，负数或非法值回落 `60`，
  截断只从头往后留。
- **SAVE-4.6** 离开关卡时若「最前那条没通过」又与某条老的成功串同布局，就把老的提上来，
  避免同一台机器留两条。
- **SAVE-4.7** 历史条目里的 `code` 一律是完整分享串；读的时候按关名补齐关卡号。

## SAVE-5 迁移与清理

- **SAVE-5.1** 老存档形状（`solutions` 值是字符串，或直接是裸码）必须能读：
  统一升成「一关一条历史 + 分享串」。
- **SAVE-5.2** 读盘前先 `_reset`，避免残留上一次的脏状态。
- **SAVE-5.3** `_tidy`：删掉已不存在的关（自定义关被删/被换掉最容易留渣），
  并把 `solutions` / `times` / `parts` 按关卡编号排序，存档读起来是一路往下。
- **SAVE-5.4** 认不出关卡号的串**原样保留**，不许静默丢弃。
- **SAVE-5.5** 迁移必须是幂等的：同一份老存档读两次、写两次，结果一致。

## SAVE-6 读写边界

- **SAVE-6.1** 存档模块不认识 UI、不认识 pygame；路径由上层传入。
- **SAVE-6.2** 读取失败（文件坏、编码错）按「空存档 + 默认设置」继续跑，不崩、不覆盖。
- **SAVE-6.3** 写盘时机：新建、通关、记录成绩、换历史、看过场、改设置、增删自定义关。
- **SAVE-6.4** 任何写盘都必须先过 `_tidy`，避免把残渣写回去。
