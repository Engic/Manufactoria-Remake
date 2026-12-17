# 能力矩阵（COMPATIBILITY）

行 = 一个实现；列 = 一项能力；格 = 该项能力**已验证到**的 `spec_version`。
空格表示没实现或没验。此表是多语言并行的唯一进度真相：谁落后一眼看得出。

## 能力口径

| 能力 | 含义 | 验证手段 |
|---|---|---|
| `engine` | 无头引擎：tick 循环、元件语义、判定与 ticks | `vectors/engine@*` 全过 |
| `judges` | 31 关判定器与期望输出 | `vectors/judges@*` 全过 |
| `codec` | 机器码 dump/load、分享串 make/parse | `vectors/codec@*` 全过 |
| `save` | `Manufactoria-Save.json` 读入（含坏值/老形状） | `vectors/save@*` 全过 |
| `levels` | 读 `core/data/levels/*` 并能列出 31 关 | 关卡数与名字、依赖与被测一致 |
| `strings` | 文案取自 `core/data/strings/en.json`，不硬编码 | 抽查 + 与数据逐条比对 |
| `render` | 六屏齐备、信息要素齐备、骨架在容差内 | `layout.json` 四指标 + 人工过目 |
| `interaction` | 按键与流程符合 `spec/interaction.md` | `gameplay.md` GM-19..GM-39 手测 |
| `malevolence` | 枚举 + 实跑 + 预算，结果字段一致 | GM-16..GM-18 手测 + 抽查 tick |
| `packaging` | 能产出可分发产物（exe/二进制/包） | 干净目录冒烟通过 |

## 当前矩阵

| 实现 | engine | judges | codec | save | levels | strings | render | interaction | malevolence | packaging |
|---|---|---|---|---|---|---|---|---|---|---|
| `impl/python`（参考实现，本仓库 `impl/python/manufactoria/`） | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 |

### 关于「参考实现全绿」的诚实说明

`core/conformance/vectors/*` 是**参考实现自己算出来的**。因此上表 Python 列全绿，
本质上只证明「向量与当前实现一致」，**不构成独立验证**。真正的验证来自两处：

1. **人工 review 向量**：每条 `expect` 是否说得通（尤其 `judges` 的边界串、
   `engine` 的 ticks 数）。
2. **第二个实现**：只有当 Rust/C++/Haskell 之一也全绿，这张表才有交叉验证的意义。
   届时两列都绿，才说明契约写得够清楚、没有藏着 Python 特有的假设。

## 怎么加一行

1. 在 `impl/<lang>/` 下建实现，读 `core/data/*` 与 `core/spec/*`。
2. 实现 runner：`./<binary> --conformance-runner < vectors/<组>@0.1.0.jsonl`，
   输出格式见 `core/conformance/protocol.md`。
3. 全组 `fail = 0` 才在本表填 `0.1.0`；有 `skip` 就在下面「已知差异」里写清楚。
4. `render` / `interaction` / `malevolence` / `packaging` 按 `gameplay.md` 手测后填。

## 已知差异（留痕）

| 实现 | 项 | 说明 |
|---|---|---|
| — | — | 暂无第二个实现，尚无差异记录 |
| `impl/python` | 新增素材 | `UI/load_button.png`：主菜单 `Load a level!` 图标（移植版自绘圆角金属底板，同 `cog.png`/`reset_button.png` 风格；原版此处复用编辑器的 `input_tab.png`）。已进 `core/assets` + `core/pack`、重算 `assets.lock.json`、在 `render.md` RENDER-2.1 登记 |
| `impl/python` | 图标风格统一 | v2.0.7：主菜单顶部六按钮统一墨线黑外框——`UI/camera_button.png` / `UI/credits_button.png` / `UI/window_default.png` 在 512 高清源上沿轮廓内侧补 24px 墨线（`tools/hd_menu_frames.py`），摄像机图案缩到 80%、`UI/cog.png` 齿轮半径缩到 80%（`tools/hd_ui.py`）；只改 `core/pack` 里的高清成品（低清像素兜底与 manifest 尺寸不变），重算 `assets.lock.json`、重测 `layout.json` 并在 `render.md` RENDER-2.1 登记 |
| `impl/python` | 界面布局 | v2.0.15：主界面整体重排——LOGO 等比放大到 304×62 占 (8,8)-(312,70)（左右留白 8 相等）；顶部六按钮 y=50、x=82/124/166/208/250/292；关卡选择区 (8,78)-(312,232) 左右对齐 LOGO、底边距窗口底 8；BGM/音量阶梯/SFX 移入选择区左下 (8,212)/(31,212)/(80,212)；版本号字号 6 贴选择区底边外侧 y=232 右对齐 x=312；测试坐标同步，`layout.json` 重导出 |\n| `impl/python` | 界面布局 | v2.0.14：主菜单顶部六个按钮重排为 y=39、x=79/115/151/187/223/259（20×20，间距 36 / 空隙 16px），全部收进 `Manufactoria.png` LOGO 方框逻辑区域 (8,4,271×55)，右缘贴 Logo 右边界 x=279、下缘贴下边界 y=59；`playtest` 点击坐标同步并新增对齐断言 |\n| `impl/python` | 音频替换 | v2.0.13：主菜单 BGM `core/assets/sound/bgm_menu.ogg` 重制为约 60 BPM 的暗黑神秘/阴谋感慢曲（替换旧版轻爵士）；主菜单曲目标响度 **-21 LUFS**（其他 BGM 仍 -18 LUFS，相对低 3 dB），循环长 155.3 s、交叉 2.0 s、接缝 20 ms 响度差 0.1 dB；重算 `assets.lock.json`（23,740,742 字节） |\n| `impl/python` | 平台解耦 | v2.0.12：`platform/` 拆为跨平台纯逻辑 `messages.py`（消息常量、Win+V 判定、4:3 夹取几何）、Windows 专属 `win32.py`（仅 `win32` 平台导入）与非 Windows 空钩子 `portable.py`；`game.py` 只从 `platform` 包导入，非 Windows 跳过 Win32 钩子、窗口缩放走 pygame `VIDEORESIZE` + `Window.fit_size()` 兜底；`clipboard.py` 新增 macOS `pbcopy`/`pbpaste` 分支；`assets.save_path()` 为 macOS 打包版增加 `~/Library/Application Support/Manufactoria` 存档候选；Windows 行为不变（六套测试全绿） |
| `impl/python` | 图标精修 | v2.0.11：主菜单右下角版本号只显示移植版 `v<PORT_VERSION>`（单行 y=225）；窗口标题改为 `Manufactoria Python port v<PORT_VERSION> (original v1.30l)`；重测 `core/data/layout.json` |
| `impl/python` | 图标精修 | v2.0.10：`camera_button` / `credits_button` / `window_default` 的外框保持与 `cog.png` 同款 `plate()`，但内部图案恢复为原版原画（`tools/hd_menu_frames.py` 重写：按亮度区间抠掉 `hd/gen/menu_src/` 原图浅灰底板再叠到统一底板；摄像机缩到 72% 居中、笑脸/双头箭头按原比例）；BGM 的 `♪` 缩到字号 15 并上移居中（不碰外框）；重算 `assets.lock.json` 并重测 `core/data/layout.json` |
| `impl/python` | 图标精修 | v2.0.9：所有非关卡选择图标的外框统一为 `tools/hd_ui.py` 的 `plate()`（与 Level Editor 的 `cog.png` 同形状同尺寸 20×20 / HD 160×160）——`i_camera_button()` / `i_credits_button()` / `i_window_default()` 重画，BGM 图标改用白色 `♪`（U+266A）字符居中（`i_bgm_button()`）；主菜单右下角版本号改两行 `v<PORT_VERSION>` + `(Original - v1.30l)`，窗口标题改为 `Manufactoria v<PORT_VERSION> (Original v1.30l)`；`settings.bgm_volume` 默认 100→20；重算 `assets.lock.json`、`core/data/layout.json` 重测 |
| `impl/python` | 图标精修 | v2.0.8：摄像机底板重画为干净圆角方形轮廓（`tools/hd_menu_frames.py` 的 `CAM_BOX`/`CAM_RADIUS`），黑外框不再有原图轮廓带来的凸起；`UI/bgm_on.png` / `UI/bgm_off.png` 双八分音符换成细符干新版（`tools/hd_ui.py` 的 `i_bgm_button()`，墨线 2.1 / 白芯 0.95，低清兜底 20×20 一并重出）。重算 `assets.lock.json`，`layout.json` 仍在容差内 |
| `impl/python` | 新增音效控件素材 | 主菜单声音控件（v2.0.6）：`UI/bgm_on.png` / `UI/bgm_off.png` / `UI/sfx_on.png` / `UI/sfx_off.png` / `UI/volume_steps.png` / `UI/volume_steps_on.png`（`tools/hd_ui.py` 重画，圆角金属底板同顶部按钮风格；像素兜底 20×20 / 46×20 + HD 160×160 / 368×160）。原版每个界面用的 `UI/audion.png` / `UI/audioff.png` 保留在目录但不再被引用；开关位置从右下角移到左下角，BGM 相对音量新增 `settings.bgm_volume`。已重算 `assets.lock.json`（358→370 文件）、在 `render.md` RENDER-2.1 / RENDER-2.8 与 `save.md` SAVE-2.6 / 2.7 登记 |
| `impl/python` | 新增音频素材 | `core/assets/sound/` 新增 24 条 wav 音效（22.05 kHz 单声道 16 bit，含 3 条循环底噪）与 8 首严格无缝循环 ogg BGM（`bgm_<场景>.ogg`，44.1 kHz 立体声）。移植版自备资产（生成式模型制作 + `audio_preview/tools/` 后处理，MIT 随项目分发；不是原版音频，原版只有未发布的 `music/TRUNC.mp3` 与 5 个旧文件），各语言实现共用同一批文件。已重算 `assets.lock.json`（326→358 文件）、在 `render.md` RENDER-2.1 / RENDER-2.8 登记 |

## 版本对齐

- 本表只认 `core/spec/*` 的 `spec_version`，不认各实现的内部版本号。
- 升 `spec_version` 的条件：**语义有变**（条款改了、向量 `--update` 了）。
  纯重构、纯性能优化、纯修 bug 但不改语义 → 不升。
- 升版流程：改 `spec/*.md` → `gen_vectors.py --update` → 看 diff → 本表所有行
  逐个重跑、逐格更新。没重跑的格子**清零**，不许留着旧绿。
