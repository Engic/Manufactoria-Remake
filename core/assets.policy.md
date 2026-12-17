# 素材策略（assets.policy）

状态：`v0.1.0` · 哈希锁：`core/assets.lock.json`（`tools/hash_assets.py`）

素材是**资产**，不是代码。所有语言实现共用同一批图、同一批音频；谁都不许自己描一份、
自己改个像素。这条守不住，多语言版本就会各自漂成一堆「差不多像」的游戏。

## A-1 只读

- **A-1.1** `assets/`（原始）与 `hdpack/`（高清）**只读**：不修改、不重命名、不删除、
  不压缩、不改色板。
- **A-1.2** 任何改动都会让 `core/assets.lock.json` 的 `--check` 变红。这是有意的：
  红的时候必须解释「为什么动了素材」，而不是把锁文件重算一遍了事。
- **A-1.3** 新增素材（比如以后真要加元件）必须同时：放进对应目录、重算锁文件、
  在 `spec/render.md` 加一条、在 `COMPATIBILITY.md` 记一行。三者缺一不算完成。

## A-2 派生包

- **A-2.1** 允许派生：打包格式转换（PNG→压缩纹理、WAV→OGG）、图集拼接、尺寸缩放
  （**只允许整数倍或原尺寸**）、透明通道补齐。
- **A-2.2** 不允许派生：重绘、换色、加描边、AI 放大后再当原图用、把 15×15 原件重画成
  别的像素网格。
- **A-2.3** 派生包放各自实现的目录（如 `impl/rust/assets/`），**不进 `core/`**；
  `core/` 只认原始素材与其哈希。
- **A-2.4** 派生过程必须可复现：脚本入 `tools/`，并在该实现的 README 里写一行命令。

## A-3 目录与命名

- **A-3.1** 原始素材文件名保持原版命名（`belt_l.png`、`push_b_l.png`、`pipe.png` …），
  因为 `spec/tiles.md` 与各实现按名字取图。
- **A-3.2** 高清包按同结构镜像 `assets/`，同名不同目录（`hdpack/` 前缀区分）。
- **A-3.3** 一个元件图 = 一张 15×15 的图，四向靠旋转得到，**不提供四张预旋转图**。

## A-4 音频与字体

- **A-4.1** 音频文件按原版名字与格式随包，任何实现不得重新合成「近似音效」。
- **A-4.2** 字体族 UglyQua 的字体文件随包；字体图集属于派生（A-2.1），可各自生成。
- **A-4.3** 移植版自备音频（v2.0.5 起）：`core/assets/sound/` 里的 `bgm_*.ogg`（8 首循环 BGM）与 22 条新增
  一次性 `*.wav` + 3 条循环底噪 `*_loop.wav` 是移植版自己制作的一套音频资产（生成式模型出素材，
  `audio_preview/tools/` 做响度分档 / 裁剪淡入 / 无缝循环后处理；源文件 `audio_preview/` 不进发行包）。
  它们**不是**对原版音频的复刻，各语言实现**共用同一批文件**、不得各自重做或重采样后替换锁文件里的原件；
  原版 5 个音频文件（`run.wav` 等）保留原样但不再被代码引用。来源与差异在 `COMPATIBILITY.md` 留痕。

- **A-4.4** 移植版自绘界面素材（v2.0.4 起）：`core/assets/UI/load_button.png`（主菜单 `Load a level!`）与
  v2.0.6 声音控件 `UI/bgm_{on,off}.png`、`UI/sfx_{on,off}.png`、`UI/volume_steps{,_on}.png` 由 `tools/hd_ui.py`
  几何重画（同 `cog.png` 等顶部按钮的圆角金属底板），像素兜底与 `core/pack/` 高清版同步提交，不得替换回
  原版 `input_tab.png` / `audion.png` / `audioff.png`。主菜单顶部六按钮统一黑外框见 `tools/hd_menu_frames.py`
  （v2.0.7 起；`camera_button` / `credits_button` / `window_default` 补 24px 墨线，摄像机图案缩到 80%）。

## A-5 出处与许可

- **A-5.1** 源：<https://github.com/PleasingFungus/Manufactoria>，MIT，
  作者 PleasingFungus / Jack Smack。分发时必须保留该许可与署名。
- **A-5.2** 原版 SWF 已无正当下载渠道，本项目不复刻 SWF 本体，只用其公开源码与素材。
- **A-5.3** 任何新增第三方素材（音效、字体、图标）必须写明来源与许可，
  并在 `COMPATIBILITY.md` 的「素材差异」一栏留痕。

## A-6 检查

```bash
python tools/hash_assets.py           # 重算并写入锁文件（仅当你真要改素材）
python tools/hash_assets.py --check   # 逐文件比对，打印新增 / 删除 / 改动
```

- **A-6.1** CI 与提交前都跑 `--check`，红了必须先解释。
- **A-6.2** 锁文件格式：`format` / `roots` / `summary` / `files[{path,bytes,sha256}]`，
  按路径排序，行尾 LF。
