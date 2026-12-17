# 视觉契约（render）

状态：`v0.1.0` · 参考实现：`manufactoria/ui/`、`manufactoria/states/*` 的 `draw`
· 数据：`core/data/layout.json`（六屏骨架） · 素材：`core/assets/`（见 `assets.policy.md`）

**这张契约是软的。** 目标不是像素级复刻，而是「玩家一眼看过去觉得是同一个游戏」：
同一套素材、同一套布局骨架、同一批信息，位置允许有肉眼无感的偏差。硬约束只有一条：
**信息不能少、不能错位到另一处、不能看不清**。

## RENDER-1 六条通用条款

### RENDER-1.1 屏幕清单

必须齐备的六屏（外加过场与判定画面）：

| 屏 | 说明 | 判定依据 |
|---|---|---|
| 主菜单 | 片头 I.R. 画面 + 菜单项 | `layout.json:screens.menu` |
| 关卡图 | 主线/隐藏关的节点与连线 | `screens.levels` |
| 棋盘 | 元件编辑 + 侧栏 + 顶部关卡名 | `screens.board` |
| 存档读写 | 分享串输入框与历史列表 | `screens.saveload` |
| 帮助 | 键位与规则说明 | `screens.help` |
| 自定义关编辑器 | 关卡参数编辑 | `screens.editor` |

- **RENDER-1.1.1** 六屏都在，且都能从主菜单或导航按钮到达。
- **RENDER-1.1.2** 缺任何一屏都算功能缺失（不是视觉问题），因为它是可见功能的入口。

### RENDER-1.2 信息要素

每屏的关键信息必须存在、可读、在用它的地方：

- **棋盘**：关卡名（含 `(lvl n)`）、纸带内容、元件数、可用工具格、运行/返回/旋转/翻转按钮。
- **关卡图**：每关名字（含编号）、解锁状态、当前所在关标记。
- **主菜单**：菜单项、悬停说明（含关卡名与 `(lvl n)`）、冒泡信息。
- **存档读写**：输入框、解析出的关卡名（含编号）、历史条目与「是否通过」。
- **帮助**：全部键位，至少覆盖 `interaction.md` INT-2 表。
- **编辑器**：尺寸、工具档、测试串、判定类型、MALEVOLENCE 参数。

### RENDER-1.3 布局容差

- **RENDER-1.3.1** 基准画布 **320×240** 逻辑像素，默认放大 3 倍（960×720）。
- **RENDER-1.3.2** 任一元件的落位误差 ≤ **±4 逻辑像素**；文字块的整体亮区包围盒
  与基线相比，每格亮像素占比差 ≤ **60‰**（`layout.json` 的 `text_grid`，8×6 格）。
- **RENDER-1.3.3** 盘面格坐标唯一确定像素：`px = 格子x × 16`、`py = 格子y × 16`；
  侧栏宽 **76**，盘面有效区从 `x = 5 + inv` 起（`inv = 7 - dim/2`）。
- **RENDER-1.3.4** 元件图是 15×15 贴在 16×16 格子左上角，朝向按顺时针 `facing×90°`
  旋转；锚点（打点器转盘、分支器枢纽）随图一起转。

### RENDER-1.4 素材与调色板

- **RENDER-1.4.1** 元件、机器人、纸带、图标必须用 `core/assets/` 的同一批图，
  不许自绘替代（颜色、形状都要是原版那套）。
- **RENDER-1.4.2** 每屏的主色板必须与基线前 6 色一致（顺序不限）：

| 屏 | 基线主色 |
|---|---|
| menu | `#a1a1a1 #dfdfdf #010101 #cfcfcf #b6b6b6 #7a7a7a` |
| levels | `#a1a1a1 #8c8c8c #888888 #999999 #c0c0c0 #e8e8e8` |
| board | `#a1a1a1 #c6c6c6 #808080 #1b1b1b #ffffff #151515` |
| saveload | `#ffffff #a1a1a1 #202020 #151515 #707070 #101010` |
| help | `#000000 #d83030 #a1a1a1 #c6c6c6 #f0f0f0 #808080` |
| editor | `#a1a1a1 #8c8c8c #e8e8e8 #c0c0c0 #ffffff #c2c2ba` |

- **RENDER-1.4.3** 高清素材（`hdpack/`）是可选项：可用可不用，但用了必须整屏一致，
  不许一半高清一半原始。

### RENDER-1.5 字号与字体

- **RENDER-1.5.1** 字体族统一 UglyQua；字号档位与基线一致（同档位误差 ≤ ±2 px）。
- **RENDER-1.5.2** 字形栅格化方式不限（位图、SDF、烘图集都行），但**同一档位的字宽**
  不能变到让文字挤在一起或换行位置改变。
- **RENDER-1.5.3** 字体图集是**可选**的优化，不是交付前提。

### RENDER-1.6 动态

- **RENDER-1.6.1** 帧率 ≥ 30fps；动画时长与信息量级一致（元件漂浮、纸带滚动、判定特效）。
- **RENDER-1.6.2** 动画不得改变语义（`engine.md` ENG-7.1）：一格一 tick，判定结果与无头一致。
- **RENDER-1.6.3** 光标/指针必须画在文字**之上**；任何 UI 元素不得被文字压住而看不清
  （历史 bug BUG-69：光标被关卡名白字盖住）。

## RENDER-2 每屏要素清单

### RENDER-2.1 主菜单

- 片头画面（I.R. 招牌）+ 菜单项（继续/关卡图/读写/帮助/编辑器/退出，按已解锁状态显示）。
- 顶部六个图标按钮里，`Load a level!` 用 `UI/load_button.png`（与 `cog.png`、`reset_button.png` 同款圆角金属底板，
  非原版的米色纸片；`input_tab.png` 只留给编辑器的 In/Out 标签）。
- 所有非关卡选择图标的外框统一成与 `cog.png`（Level Editor）完全相同的 `plate()` 圆角金属底板
  （v2.0.9 起）：顶部六个按钮 `camera_button.png` / `cog.png` / `load_button.png` / `reset_button.png` /
  `credits_button.png` / `window_default.png` 与左下 BGM/SFX 开关均为 20×20 逻辑尺寸（HD 160×160），
  底板盒 (0.6,0.6,19.4,19.4)、圆角 2.6、墨线 1.25 完全一致（齿轮 `i_cog()` 半径保持 80%）。
  `camera_button` / `credits_button` / `window_default` 的**内部图案保留原版原画**（不重画）：
  `tools/hd_menu_frames.py` 从 `hd/gen/menu_src/` 原图按亮度区间抠掉浅灰底板后叠到统一底板上，
  摄像机整体缩到 72%（v2.0.8 的 80% 再收 10%）居中不碰外框，笑脸与双头箭头按原比例复原（v2.0.10）。
- 主菜单整体布局（v2.0.15 起，320×240 逻辑）：四边留白 8；LOGO 继续用高清原图等比放大到 304×62，
  占 (8,8)-(312,70)（左 / 右 / 上留白都是 8，原版 LOGO 逻辑尺寸 271×55 只是放大前的基准）。
- 顶部六个图标按钮：y=50（50..70）、x 依次 82 / 124 / 166 / 208 / 250 / 292（20×20，间距 42 = 图标间 22px 空隙），
  整排仍处于 LOGO 方框内：右缘 312 贴 LOGO 右边界、下缘 70 贴 LOGO 下边界。
- 关卡选择区外框（v2.0.15 起）：占 (8,78)-(312,232)，左右外缘与 LOGO 的 8/312 对齐，
  底边到窗口底 8 = LOGO 上方留白；10 列节点最左外缘 8、最右外缘 312，6 行满列首行顶边 78、末行底边 232，
  隐藏关 28..30 仍与末行同高并占列 3..5（行内纵向仍按每列统一留白居中铺开，保持原版菱形分布）。
- 悬停说明：悬停关卡相关项时显示关卡名，且**必须带 `(lvl n)`**。
- 左下角声音控件（v2.0.15 移入关卡选择区内靠左靠下；逻辑坐标）：**BGM 按钮** (8,212,20×20) /
  **BGM 音量阶梯** (31,212,46×20) / **SFX 按钮** (80,212,20×20)，整排 20px 高，底缘 232 贴关卡选择区底边、
  左缘 8 贴左边；与顶部六个按钮同一套圆角金属底板。
  按钮图标 `UI/bgm_on.png` / `UI/bgm_off.png`（白色字符 `♪` U+266A 居中，Segoe UI Symbol 字形，
  白填充 + 墨线描边；字号 15、中心 y=9.0，160 画布上左右各留 46px、上下各留 26~28px 不碰外框，v2.0.10）、
  `UI/sfx_on.png` / `UI/sfx_off.png`（开=金属底板白音符/白喇叭，
  关=红底板同符号，无文字标签；悬停气泡 `Music: On!/Off!`、`Sound Effects: On!/Off!`）。
  音量阶梯底层 `UI/volume_steps.png`（空槽）+ 点亮层 `UI/volume_steps_on.png`（按档位从左侧裁剪叠加上去），
  10 根从左到右逐级升高的音量条；档位 0..10 = 0%..100%（每档 10%，点亮前 N 根），点击第 i 根设到第 i+1 档、
  最左空白处是 0 档，按住可拖动；悬停气泡 `Music Volume: N%!`。
  状态记存档 `settings.bgm` / `settings.sfx` / `settings.bgm_volume`；
  悬停关卡时的左下说明文案（v2.0.15 起：名字 y=78、成绩 y=103/123、世界观文案 x=8、y=165、宽 92，下沿收到 y=212，与声音控件右缘对齐并让开这排控件）；
  右下角只显示移植版版本号 `v<PORT_VERSION>`（v2.0.15 起字号 6、贴关卡选择区底边外侧 y=232，右对齐，右缘 x=312 与关卡选择区右边对齐；v2.0.11 起去掉原版版本行）。

### RENDER-2.2 关卡图

- 节点 = 关卡，位置固定；连线表示依赖。锁定关可以只显示轮廓，但名字与编号要能读到。

### RENDER-2.3 棋盘顶部

- 顶部左/中显示当前关卡名，格式 **`<名字> (lvl <n>)`**，`n` 为 1 基编号。
- 侧栏显示：纸带、元件数、工具格（按 `tools` 档位灰掉不可用的）、运行/返回/旋转/翻转按钮。

### RENDER-2.4 存档读写

- 输入框 + 解析结果预览（关卡名 + 编号）+ 历史列表（最新在上，标注是否通过）。

### RENDER-2.5 帮助

- 键位表与规则文字；滚动位置不得遮住标题。

### RENDER-2.6 自定义关编辑器

- 尺寸、工具档、测试串、判定类型、MALEVOLENCE 参数、保存/试玩/返回。

### RENDER-2.7 运行与判定画面

- 关卡跑完以后，无论成功还是失败（含 MALEVOLENCE 扫描页、运行页、成功页、失败页），
  都要显示当前关卡名与编号，格式 **`<名字> (lvl <n>)`**（`levels.label()`，与棋盘顶部同一格式）。
  位置随各页版面走：棋盘/运行页顶部居中、成功页左上、失败页顶条。

### RENDER-2.8 音频（移植版新增素材，v2.0.5）

- 音频素材统一放 `core/assets/sound/`：
  - 音效 22 条一次性 wav + 3 条循环底噪 wav（`machine_loop` / `projector_loop` / `malevolence_loop`），
    均为 22.05 kHz 单声道 16 bit；一次性：`ui_hover` `ui_click` `ui_back` `error` `tool_select`
    `place_part` `remove_part` `rotate` `flip` `undo` `redo` `stamp` `run_start` `run_stop` `tape_tick`
    `test_pass` `test_fail` `success` `failure` `slide_advance` `type_tick`。
  - BGM 8 首 `bgm_<场景>.ogg`（`menu` `intro` `levels` `build` `run` `malevolence` `success` `failure`），
    44.1 kHz 立体声 Vorbis，严格无缝循环版（源文件 `audio_preview/bgm/loop/*_loop.ogg` 去掉 `_loop` 后缀）；
    目标响度常规 -18 LUFS，`bgm_menu` 为 -21 LUFS（相对其他 BGM 低 3 dB）。
- 场景 → BGM：`MenuState` / `ConfirmResetState` / `CreditsState` / 从主菜单进的 `SaveLoadState` → `bgm_menu`；
  `TabState` / `IntroState` / `EndState` → `bgm_intro`（+ `projector_loop` 底噪）；`LevelSelectState` → `bgm_levels`；
  `BuildState` / `LevelEditState` / `HelpState` / 从棋盘进的 `SaveLoadState` → `bgm_build`；
  `RunState` / `InputState` → `bgm_run`（+ `machine_loop`）；`MalevolenceState` → `bgm_malevolence`（+ `malevolence_loop`）；
  `SuccessState` → `bgm_success`；`FailureState` → `bgm_failure`。
- 场景切换（`Game.set_state()` 开头 `audio.stop_all()`）立即掐断上一场景的所有音效、循环底噪与 BGM；
  `ui_click` / `ui_back` 在切换之后才放，不会被这一刀切掉。
- 播放不阻塞：15 条固定通道（3 条循环底噪 + 12 条一次性），BGM 走 `pygame.mixer.music` 流式循环，
  混音器 44100 Hz / 16 bit / 立体声 / 512 缓冲。不同音效可同时叠加；同一音效还没放完又被触发时，
  后一次在其通道上重新起头顶掉前一次；通道全占满时按 LRU 抢最久没响过的那条。
- BGM 实际音量 = `BGM_VOLUME[场景]` × 玩家音量阶梯倍率（`audio.set_bgm_volume()`，0..1；
  主菜单阶梯写 `settings.bgm_volume` 百分比 0..100，默认 20；`Game.__init__` 启动时读档恢复）。
- 原版自带的 5 个音频文件（`run.wav` 等）留在目录里，不再被代码引用。

## RENDER-3 怎么验

- **RENDER-3.1** 骨架比对：`tools/export_layout.py --check`（ink/bright/palette/text_grid 四项，
  容差见 RENDER-1.3）。
- **RENDER-3.2** 人工过目：六屏截图与 `dist` 里的参考图对照，重点看「信息有没有缺、
  字有没有压住东西、可点区域有没有错位」。
- **RENDER-3.3** 像素级逐字节比对**不是**验收条件，只作为回归时的辅助信号。
