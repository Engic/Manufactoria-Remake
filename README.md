# Manufactoria 1.30l —— Python / pygame 高保真复刻

照着官方 ActionScript 源码逐条移植的原版《Manufactoria》，不是"看图仿制"。
版本串与原版一致：`1.30l`（GitHub 仓库里 `Manufactoria.as` 的 `VERSION`，末位是小写字母 L，
网上常被写成 1.301）。

- 关卡：**31 关全量**（28 主线 + Seraphim / Ophanim / Metatron 三隐藏关），名字、描述、
  世界观文案、工具档、固定测试串、判定规则全部从 `Manufactoria.as` 的 31 个 `new Level(...)` 抄来。
- 素材：**194 张 PNG + UglyQua 字体 2 个 + 4 段 MP3**，从官方仓库原样复制（含元件、
  机器人图标、UI 按钮、纸带符号、背景、帮助幻灯片），一张都没有重画。
- 引擎语义：pusher / puller / 桥 / 源 / 终点、二进制读写、MALEVOLENCE 恶意引擎，
  按 `TapeEngine/*.as` 与 `Components/*.as` 逐行对齐。
- 界面：主菜单（关卡图）、建造、运行、恶意引擎、成功、失败、帮助 5 页、开场、制作名单。

## 跑起来

```
run.cmd                              # 双击也行，内部优先用 .venv
.venv\Scripts\python.exe main.py     # 等价写法
python main.py                       # 自己环境里装了 pygame 也可以
```

`main.py` 的参数：

| 参数 | 作用 |
| --- | --- |
| `--level N` | 直接进第 N 关（0 基，官方顺序） |
| `--code "c12:6f3;"` | 载入一段原版存档码 |
| `--scale N` | 窗口放大倍数，默认 3（320×240 → 960×720） |
| `--shot out.png` | 无头渲染一帧存图，不开窗口 |

布局和坐标仍然按原版的 320×240 计算，但绘制不再"整屏放大"：`draw.Canvas` 让每张图
按 3 倍直接落到屏幕像素上，所以 `hdpack/` 里的高清素材能出细节，其余素材仍是原样最近邻放大
（观感与像素版一致）。细节见 `hd/README.md` 第六批。

不想装 Python 的话，直接发 `dist\Manufactoria.exe` 给人（24.85 MB 单文件，素材、`hdpack`
和解释器都在里面，对方双击就能玩）；存档会生成在 exe 旁边。打包细节见 `packaging\打包说明.md`。
这个 exe 是 `v1.5.5` 重打的，**已经带上高清素材包**（传送带 / 写入器 / 分支器 / 出入口 / 光标都在里面）
和 `v1.5.1`~`v1.5.5` 的全部修（工具盘黑框、选择工具 toggle、撤销栈跨界面、闪光高亮与对准小圆、黄绿分支箭头配色）。

## 操作

| 操作 | 键 |
| --- | --- |
| 换朝向（手持件） | **W 上 / A 左 / S 下 / D 右**（方向键同义）。这不是"旋转"，是四个方向直给。朝向每帧还按物理键状态轮询一次，所以中文输入法抢键、窗口刚获得焦点时也不会失灵 |
| 手持件转向 | 点右侧 **CW / CCW** 按钮（±90°），**Flip** 按钮反向（第 1、2 关鼠标四周会浮出 A/W/D/S 键帽，鼠标格里还有半透明预览） |
| 选元件 | 1–9（工具格上标着数字） |
| 放元件 | 左键点格子；按住拖 = 沿路连放 |
| 叠桥 | Shift + 点在已有传送带上 |
| 删除 | 右键点元件；右键点空白 = 放下手里的东西；空手按住拖 = 沿途删 |
| 选中已放的元件 | 先按 2（或点工具格第三行中间的选择工具，**第 2 关通关后才有**），再点元件；点空白取消 |
| 旋转选中件 | A / W / ← 顺时针，D / S / → 逆时针，也可以点右侧 CW / CCW 按钮（Q / E 同样可用） |
| 翻转选中件 | 空格，或点右侧 Flip 按钮（原版 `hmirror`：只翻左右朝向，分支器切镜像） |
| 运行 | R |
| 运行中调速 | 拖底部滑块，或 **A/D**（←/→ 同义）。滑块共 37 档：最左 = **0×（暂停）**，然后 0.25/0.5/0.75/1 慢放，再一路到 50× |
| 运行中停下回盘面 | 红方块（Halt）按钮，或 Esc |
| 自己编输入 | 盘面按 `Input`（**第 2 关通关后才有**）进原版 `InputState`：进去时机器停着，右侧 5 个按钮（热键 1–4 塞蓝/红/黄/绿，5 是灰色 = 删掉尾部一个），拉滑块开始跑 |
| 存档 / 分享码 | 盘面按 `Save`（软盘图标）进原版 `SaveLoadState`：框里是 `?lvl=N&code=...` 分享串。**点一下框 = 全选并复制**，Ctrl+C / Ctrl+V 也行，Enter 或中间那个 Load 按钮载入。串里带 `lvl=` 就切到那一关（只认已解锁的） |
| 主菜单载入别人的关卡 | 主菜单顶部第三个按钮（"in" 图标）→ 同一个界面，框是空的，专门用来粘朋友的串，粘完 Load 直接进那一关 |
| 自建关卡 | 主菜单顶部第二个按钮（齿轮）→ 原版关卡列表。空槽点 `New Level!` 进编辑器；名字/描述点一下就能改，`LEVEL SIZE` 用 ±、`Normal/Binary` 与 `Filter/Output`、`Reject/Accept` 点开关切换，测试条数用 `Test −/＋`，五个颜色按钮往纸带里加符号（灰的删一个），`Input! / Output!` 切输入/输出，`Test!` 直接试玩，`Save and exit` 存回槽里 |
| 分享自建关卡 | 列表里选中槽 → 输入框里就是 `?ctm=…` 整关串，Ctrl+C 抄走；别人粘进他的框、回车即可重建到当前槽 |
| 失败界面 | `Retry`（107,219 那个回旋箭头）回盘面改机器；`Re-run`（191,219）原样重跑；Enter = Retry，Esc 同样回盘面 |
| 回上一层 | Esc |
| 帮助页翻页 | ← → / 空格 / 回车 |

鼠标悬停 **0.75 秒**出简短说明，**2.5 秒**出详细说明——工具格、动作按钮、盘面上的元件
都有，气泡靠右边缘时会自动翻到左边（照 `Tooltip.as`）。

失败不再弹模态框：直接进失败界面，看清哪条纸带错了，`Retry` 或 Esc 回到盘面，
机器原样留着，改完再按 R。

## 元件语义（与源码一致的部分）

| 元件 | 行为 |
| --- | --- |
| 传送带 Belt | 朝箭头方向推一格 |
| 桥 Bridge | 按机器人当前朝向的奇偶对应"上/下层"，两色带子交叉不打架 |
| 打点器 Pusher（蓝/红/黄/绿） | 设朝向 + 把颜色**加到纸带尾部** |
| 拉取器 Puller（蓝红 / 黄绿） | 读纸带头部颜色：对上就**吃掉头部**并按分支转向，对不上（含空带）走灰箭头**不消耗** |
| 源 Source | 机器人从盘面上方入口落下来 |
| 终点 Destination | 机器人在此判定"到达" |

几个容易做错、这版按源码做对的点：

- 拉取器命中后 `facing = (fork*2-1 + facing + (flip?2:0)) % 4`：**蓝黄顺时针、红绿逆时针**，
  不是"一律左转"。
- 分支计数用掉 2：黄 3→1、绿 4→2。
- 二进制是"最后一位是 bit0"（`toBinary` 从尾部取），`trimBinary` 吃掉前导 `r`。

## MALEVOLENCE（恶意引擎）

按 R 之后原版会让你的机器先过一遍"恶意引擎"：枚举长度 0..`malevolenceLength` 的所有
蓝/红串（BFS 逐层，先 b 后 r），按关卡过滤器（偶数长 / 只测含蓝的 / 每个位置插绿的）筛，
每条无头跑一遍，单串上限 10 万 tick、总量上限 100 万 tick。抓到反例就把那条串插到正式
测试的最前面——你会亲眼看到自己的机器在那条串上死掉；全过则把累计 tick 记成成绩。

第 1 关 Robotoast! 是 8191 条串（长度 ≤ 12），三格传送带的原版成绩是
`57337 ticks / 8191 trials / slowest 7`，这版算出来一模一样。

## 存档

`save.json`：按关卡名存解锁状态、最好 tick、最少零件数、最近的机器存档码。

机器本身用**原版存档码**，两边可以互抄：`c12:6f3;` = 列 12 行 6、传送带(`c`)、朝向 3(`f3`)。
字母 `c/i/b/r/g/y/p/q` 分别对应传送带、源、桥、四种打点器、两种拉取器，`x:y` 是格子，
`f` 后面是朝向（+4 表示水平翻转）。

## 目录

```
main.py                 入口
run.cmd                 双击启动（纯 ASCII 批处理）
manufactoria/
  assets.py             素材与字体加载（所有贴图/字体走这里）
  audio.py              音效（跑机器的 run.wav；无音频设备时静默）
  draw.py               320×240 绘图原语、Tooltip 气泡、按钮
  levels.py             31 关数据 + 判定规则 + 二进制/恶意串生成
  tiles.py              元件模型、盘面、存档码
  engine.py             无头引擎：跑机器、恶意引擎分块扫描
  save.py               存档
  states.py             全部界面状态机
  cursors.py            鼠标形象（指向 / 抓握 / 不可放置 / 准星 / 整组移动）
  game.py               窗口、缩放、主循环、剪贴板、--shot
hdpack/                 高清素材包（tools/hd_build.py 从 hd/ 生成，manifest.json 记倍率）
assets/                 原版素材（Components / Robots / UI / Queue / Backgrounds / Slides / sound）
ref/                    官方源码副本（对照用，不参与运行）
tools/selftest.py       语义与关卡自检
tools/uitest.py         界面联动自检（合成鼠标/键盘事件）
tools/regress.py        历史 bug 回归（每个出过的 bug 一条，编号见 TESTING.md）
tools/run_tests.py      四套一键跑
tools/hd_build.py       把 hd/ 各批高清素材镜像成 hdpack/
tools/hd_merge_design.py 把 shots/design/ 的设计稿拼成原版帧排布送进 hd/gen/
tools/hd_palette.py     工具盘底板与选中框图标（8 倍重画，等粗黑框 + 居中图标）
tools/shots.py          生成流程截图
shots/                  截图（design/ 是元件与光标的设计稿）
```

## 自检

```
.\.venv\Scripts\python.exe tools\run_tests.py   # 四套全跑（改完代码必须跑这个）
.\.venv\Scripts\python.exe tools\selftest.py    # 31 关表 / 元件语义 14 项 / 8191 条串端到端
.\.venv\Scripts\python.exe tools\uitest.py      # 48 项界面联动（菜单→建造→放件→跑→成败→帮助→编辑器）
.\.venv\Scripts\python.exe tools\regress.py     # 47 组历史 bug 回归（BUG-01…BUG-48）
.\.venv\Scripts\python.exe tools\shots.py       # 重新出 7 张流程截图
```

四套当前全绿。测试策略与「bug → 用例」登记表见 [TESTING.md](TESTING.md)：
任何出过的 bug 都要有用例钉住，改完代码四套全跑，改到哪个功能就同步改用例。

## 与原版的已知差异

1. **没有背景音乐**。原版的音乐是 `music/TRUNC.mp3`，没有随仓库发布（只有代码里的 embed 引用）；
   机器运转声 `run.wav` 已经接上了，跑机器时能听见。音频设备不存在时自动静默。
2. **没有评分与排行榜**。原版靠 Kongregate API 传分，这条链路已经死了。
3. **没有自定义关卡编辑器**。原版编辑器依赖 Kongregate 分享码，这里只留了说明页。
4. **文字改在屏幕分辨率上画**。原版是 8 号像素字，pygame/SDL_ttf 在 8-9 号上笔画会糊成一团
   （"Parts" 看成 "Pans"）。这里的做法是：布局坐标仍然按 320×240 算，但文字先记账、等整张
   画面放大到 960×720 之后再用 27px 直接画到屏幕上——同一个位置、同一个大小，字形是干净的。
   折行和居中用的是屏幕上的真实字宽，所以看到的效果和排版一致。
5. **界面文案全英文**，和原版一致（UglyQua 也没有中文字形）。
6. 失败页按钮已按原版坐标 (107,219)/(191,219) 对齐；成功页少两个按钮，见第 10 条。
7. 没有鼠标滚轮缩放之类原版本来就没有的手感改造。
8. **加了一个动画上限**。原版机器死循环时动画会一直跑，只能点 Halt 手动停下；这里的做法是
   先在无头引擎里把这条串预跑一遍：引擎自己判 `TIMEOUT`（跑满 100 万 tick）的，动画最多演示
   8 秒就判失败、失败页显示 `TIMEOUT`；正常机器按引擎 tick 数给一个很宽松的上限，绝不会误伤。
9. **选中工具只做了单格选择**。原版 `SelectTool` 还能框选、整组拖动、`Delete` 删除、`Shift+V`
   粘贴；这里只实现到「点一个元件 → 旋转/翻转」这一步。
10. **成功页少了两个按钮**：原版的 `Overwrite`（149,214，把这次的机器覆盖成关卡存档）和分享按钮
   没有做，只剩 Re-run 与 Back。
11. **没有静音按钮**。原版每个界面右下角有 `AudioButton`，这里只在启动时初始化音频。
12. **补了自动存档**。原版盘面每 15 秒 `saveLevel()` 一次，这里照做，并且离开盘面（包括按 Esc
   回主菜单）时也会先把当前机器落盘，免得改到一半手滑丢机器。
13. **手持件挂了光标预览**：原版 `activateComponent()` 把元件挂到 `FlxG.mouse.cursor`，
    这里是在鼠标所在格画一个 alpha 150 的半透明件；`WASDHint`（第 1、2 关、手持件时鼠标四周
    浮出 A/W/D/S 键帽，拿拉取器时多一个 spacebar）也照 `WASDHint.as` 补上了。
14. **运行/自编输入界面的速度滑块是原版那根**：37 档 `timeScale`（0、0.25、0.5、0.75、1，然后
    1→8 均分 14 档、8→50 均分 18 档），可拖、可按 A/D，最左就是 0× 暂停。`1/2/3` 这三档快捷键
    是这里额外加的，原版没有。
15. **`Save` 已经是原版的 `SaveLoadState`**：分享串、剪贴板、OVERWRITE 拨盘都在。
    差的是原版那个开关背后的 Kongregate「Browse / Share levels」按钮（`kongbrowse.png`
    / `kongsave.png`），Kongregate 服务早死了，这两个按钮不出现。剪贴板走的是 Win32
    剪贴板 API（`manufactoria/clipboard.py`），不再依赖时灵时不灵的 `pygame.scrap`。
16. **键盘输入比原版多两道保险**：① 启动时 `pygame.key.stop_text_input()`，只有分享码
    输入框才开——SDL 默认开着文本输入时，中文输入法会把字母键收进 IME，`KEYDOWN` 根本不
    到游戏，表现就是「WASD 坏了」；② 手持件的朝向每帧按物理键状态再轮询一次（原版
    `FlxG.keys` 本来就是轮询），所以丢事件也不会失灵。另外选中元件时 **W/S 也当 A/D 用**
    （原版 `SelectTool` 只认 A/D/←/→），纯粹是免得 WASD 在选中态像没反应。
17. **字体换成等宽粗体**（按你的要求，不用原版 UglyQua）：直接读系统字体文件
    `%WINDIR%\Fonts\consolab.ttf`（Consolas Bold，首选；和 `hdpack` 里重画素材上的字同一套），
    依次退 Consolas / Courier New / Lucida Console / DejaVu Sans Mono，都没有才退回
    仓库里带的 UglyQua。不走
    `pygame.font.SysFont` 的系统字体枚举——那条路在受限/打包环境里会直接抛异常。
    等宽字体比 UglyQua 宽，所以补了两条排版兜底：居中文案超宽自动逐级缩字号
    （`draw.fit_size`），说明文字块给底部硬边界 `max_y`、排不下就缩字号或不再往下画，
    免得压到按钮或者掉出屏幕。

18. **文档类界面（这轮）按源码重做了一遍**，不再是编造内容：
    - 主菜单第一个按钮照原版改成 `camera_button.png`，tooltip “Education! / Re-watch
      educational presentations! Don't go blind!”，点进去是原版的书架 `TabState`
      （`folders.png` + 看过的过场书签 `UI/t0..t5.png`，第 6 个书签是结尾那封信）。
    - `IntroState` 是幻灯机：`Backgrounds/intro.png` 墙面上投 160x200 的片子，片子放在
      `(80,10)`，RIGHT/D/点一下下一张，LEFT/A 上一张，ESC 跳过，底部那句 “Press RIGHT to
      advance, LEFT to go back, or ESCAPE to skip.” 也是原话。六段过场（序章 7 张、分支 3
      张、输出 5 张、颜色 4 张、二进制 2 张）全部用原版 PNG，字都烤在图里。
    - 关卡首次进入会先播对应过场（分支/输出/颜色/二进制，按 `tools` 和 `binary` 判断），
      看过的记在存档 `scenes` 里，之后不再播；和原版一样。
    - `HelpState` 还原成原版那一整页（两块红底 + 三张 `help_1..3.png` + `help_4b.png`），
      文案是 AS3 里的原句，包括 “Remember: build to match the description, not the tests!”。
    - `CreditsState` 用 `credits.png` 标题图 + 四段原文致谢 + “Visit the website” +
      “(C) Nicholas Feinberg, 2010”。
    - 打通最后一关（Engineers!）先放结尾那封信 `EndState`（`letter_flat.png` +
      `lettertext0/1.png`），看完才回主菜单；从书架也能翻到它。
    - 新档第一次启动先播序章，看完直接进第 1 关（原版 `Manufactoria.as` 的启动分支）。

19. **文档复刻里两处必要偏差**（都在观感层面，文案一分不改）：
    - 帮助页 “Other Useful Things!” 那个标题，原版是 `setFormat(null, 8, 0x0)` —— 黑字画在
      黑底上，照抄等于看不见（原版自己就看不见）。这里改成白色。
    - 投影混色是近似：原版是 `plate.blend="multiply", alpha=.6` 再 screen 合成，还要按帧抖
      `alpha = .7 + rand*.1`。pygame 没有 numpy 的 surfarray，所以用 `BLEND_RGB_MULT` 乘
      `light.png` 暗角 + 一层 `BLEND_RGB_ADD` 淡光晕来等效，抖动也做了。观感一致，像素级
      不一样。
    - 顺带一提：`lettertext0.png` 这张素材本身右边就切掉了几个字母（原版 160 宽、字排出界），
      不是这里画错，保持原样没动。

顺带一句关于按钮：原版的按钮**只有图标**，说明只出现在悬浮气泡里（`StateTransitionButton.modify`
只改 tooltip 文案，不画文字），所以这里也没给按钮加文字标签——把鼠标停上去 0.75 秒就能看到
"Retry the level!"、"Re-run!" 这类说明。

## 关卡编辑器（照 `LevelSelectState.as` / `LevelEditState.as` 复刻）

主菜单第二个按钮 `Level Editor!` 进的是原版的自定义关界面，不是说明页：

- **关卡列表**（`levelselect.png`）：左边灰底输入框、右边 32 个槽的列表（每页 8 个，右侧
  `scroll_up/down` 翻页 + 页码）。选中一个槽，输入框里显示它的整关串
  `?ctm=名字;描述;测试…;尺寸;工具档;二进制;`，复制出去别人粘进他的输入框就能重建；
  `Enter` 或点框外把框里的串装进当前槽。有内容的槽给 `Play! / Edit! / Delete!` 三个按钮，
  空槽只给 `New Level!`。
- **编辑器**（`leveledit.png`）：名字框（16 号居中）、描述框（70x75 多行）、
  `LEVEL SIZE: −/＋`（5..13，每次 ±2）、`Normal / Binary` 开关、最多 8 条测试的列表
  （`Test −/＋`）、`Filter / Output` 开关、`Reject / Accept` 开关、右侧整条纸带
  （`Queue(240,10)`，5 个颜色按钮往尾巴上塞符号、灰的删一个，Symbol 上限 50 个）、
  `Input! / Output!` 页签切换编辑输入还是输出、左下 `Cancel / Test / Save and exit`。
- **一条测试的三种形态**（原版 `TestString`）：`*` 必须接受、`x` 必须拒绝、一串字母必须把
  纸带改写成这个串。一关里可以混着写，判定是逐条精确匹配输入串
  （`generateAcceptor`），没列出来的输入一律算失败。
- **`Filter / Output` 拨盘管的是「这一条测试怎么判」**，不是画界面：
  - `Filter`（写着 `x`）：这条测试只问机器**收不收**——配合 `Input!` 页填输入串，
    要用 `Reject / Accept` 拨盘选它该收还是该拒。此时右侧纸带隐藏（没东西要输出）。
  - `Output`（写着字母串）：这条测试要求机器**吐出指定的串**——切到 `Output!` 页，
    纸带就是期望输出，用颜色按钮改它；`Reject / Accept` 拨盘隐藏。
  - 拨过去的瞬间会按原版 `updateTest(resetOutput=true)` 把这条测试的输出位重置
    （Filter → `x`、Output → 空串），所以拨完要接着把该填的输入或输出补上。
  - 停在 `Input!` 页拨它也有效（只改判定方式，纸带上的输入串不会被冲掉）。
- **测试**（编辑器里的 `Test!`）：直接进 `BuildState`，元件栏全开、跳过 MALEVOLENCE
  （自定义关 `malevolenceLength = -1`），跑完回成功/失败页，`Back` 回关卡列表。
- **存档**：32 段关卡串存在存档 JSON 的 `custom` 字段里，跟原版 `save.data.custom` 一一对应；
  自定义关的成绩不进官方进度（不动 `unlocked`），机器存档按关卡名存 `solutions`。
- **和原版的偏差**：
  - 原版 `LevelEditState` 里那行 `add(new FlxSprite(0,0,leveledit))` 是**注释掉**的（画面
    应该是纯黑）。这里启用了仓库自带的 `leveledit.png` 当底，因为它是专门为这页画的、和
    关卡列表一套风格；想还原纯黑把 `LevelEditState.draw` 第一行的 `blit` 删掉即可。
  - 文本输入是自己写的（`widgets.TextField`）：有光标、全选、Ctrl+A/C/V、Home/End，但没有
    Flash 那个鼠标拖选和 IME 组字；名字框限 20 字（原版框 200 宽，超了也显示不全）。
  - 原版自定义关的成功页会逐条列每个测试的用时、还跟纪录比 `Fewest Parts`；这里没做逐测试
    计时，改成列名字/测试条数/盘面尺寸/是否二进制，零件总数照旧。
  - Kongregate 的 `Browse levels! / Share level!` 两个按钮没做——那套服务 2016 年就关了，
    分享改用上面那串 `ctm=`。

另外：**原版 SWF 现在没地方正当下载**。官网 `pleasingfungus.com/Manufactoria` 已经不再挂
游戏本体，只让你去 Blue Maxima 的 Flashpoint 存档里找；GitHub 仓库里也只有 `.as` 源码，
没有 `.swf` / `.fla`。要从源码编译出 SWF 需要 Flash Builder / Flex SDK + flixel + Kongregate
API，而且原版是 Flash Player 时代的 AS3，这条路比读源码更不可靠。所以这版的做法是：
**直接读 1.30l 的源码，素材一比一复用**——比拿模拟器跑起来截图再照着描要准得多。

## 出处与许可

- 源码与素材：<https://github.com/PleasingFungus/Manufactoria>（MIT，PleasingFungus / Jack Smack）
- 原作页面：<http://pleasingfungus.com/Manufactoria/>（作者本人说明这页只讲 2010 原版）
- 2010 年 5 月 17 日首发，Kongregate 上 1.30 更新加了 MALEVOLENCE、评分和自定义关卡
- `ref/src/Manufactoria-master/` 是官方仓库的本地副本，仅作对照，发行时可以不带上

## 版本管理

当前版本：**`v1.5.8-qcartoon` 存档界面：IMPORTANT 下压、OVERWRITE 开关挪到它右边**

- IMPORTANT 那段从 y=156 压到 172（离底下两颗按钮只剩 10 像素），底下不再空一大片。
- OVERWRITE 开关（`dial` + No/Yes 两颗灯）从右下角挪到 (252,176)，和 IMPORTANT 摆成
  同一横带、紧贴它的右侧——那两样本来讲的就是同一件事（码会覆盖你的解）。
- 老测试里「IMPORTANT 在按钮上方」继续留着，另加三条锁住新关系：开关在文字右侧、
  两者同一横带、文字底边到按钮顶边不超过 14 像素。

上一节点 `v1.5.7-qcartoon` 存档框的撤销/重做、剪贴板历史、滚动不再漏字

- **Ctrl+Z / Ctrl+Y 撤销重做**：每次改动前存一份（文本、光标、选区）快照；连着敲的
  字、连着退格按 800ms 窗口合成一步，粘贴/剪切各算一步；Ctrl+Shift+Z 也当重做；
  重新灌一份内容（进界面、载入别人的串）时旧步数作废，免得撤到上一关的码里去。
- **剪贴板历史**：以前框里只能粘「刚拷的那一份」。系统 Win+V 面板是 Windows 自己的，
  开关在系统设置里、程序既弹不出也读不到，所以自己记一份——程序里复制的、粘进来的、
  以及系统剪贴板每次变化时的内容都留一笔（`GetClipboardSequenceNumber` 每帧比一下，
  用户从 Win+V 里挑的那条也会被抓到），最多留 12 条。框里按 **Ctrl+Shift+V** 打开
  列表：上下键选、Enter 或鼠标点一条就粘进去，Esc 只收列表（不会顺手退出界面）。
- **滚动不再漏字**：缩放 >1 时文字是排队到 `flush()` 才画的，排队那会儿没带裁剪矩形，
  真画的时候裁剪早被还原了，于是框里上滚的行会跑到框外压在提示文字上。现在排队时把
  `Canvas.clip` 一起记下，`flush` 逐条还原；历史列表铺底之前也先把已排队的字落下来，
  免得提示文字从列表底下透出来。

上一节点 `v1.5.6-qcartoon` 存档串带上关卡号 + 存档框变成真输入框

- **每关存档改存完整分享串**（`?lvl=N&code=...`）：以前 save.json 里只有裸机器码，
  从主菜单的 "Load a level!" 粘回去不知道该进哪关，只能落在第 1 关。现在串里自带
  `lvl=`，粘回来自动进对应关卡；老存档的裸码读进来时补成新形状（机器码不丢）。
  解析/拼接统一到新模块 `manufactoria/share.py`（叶子模块，存档层也能用，不成环）。
- **存档码框换成真输入框**（`widgets.EditBox`）：高度翻倍 60→120、字号 8→7、
  超出时右侧出滚动条（可拖可滚轮）；点击定位光标、拖选、Shift+方向键扩选、
  Ctrl+A/C/X/V、Backspace/Delete、Home/End/上下；只收合法字符
  （`SHARE_CHARS` 白名单）；进界面即可直接敲。点框**不再**自动全选复制。
- **底部按钮重排**：Load 挪到返回按钮右边、与它同高同 y；IMPORTANT 那段文字上提
  （184 → 156），给底部两颗按钮让位。

更早的 `v1.5.5-qcartoon` 把黄绿分支的两颗箭头颜色摆正。

- 现象：黄符号从绿箭头出去、绿符号从黄箭头出去，等于两个彩色箭头对调了。
- 原因：`Puller.direct` 是逐字照抄原版 `Puller.as` 的（`gy` 分支 `fork -= 2`），
  「颜色 ↔ 箭头」的对应关系完全由美术的上下摆位决定。原版 `pull_gy_l.png` 是
  **黄上、绿下**（`pull_rb_l.png` 是蓝上、红下），我们生成时却写成了绿上黄下。
- 改法：`tools/design_build2.py` 里 `gy` 的那对颜色改成 `("y", "g")`，重出
  `shots/design/pull_gy_l.png` / `_r.png`，再走 `hd_merge_design.py` → `hd_build.py`
  进 `hdpack`（只动了这两张图，`_r` 版仍是上下互换）。蓝红分支本来就对，没动。
- 留意：以后改分支器美术，颜色摆放是**语义**，不只是配色——`regress::bug_43` 会从
  素材上采样箭头墨色，再要求引擎把该颜色送到那根箭头。

上一节点 `v1.5.4-qcartoon` 把闪光锚点对到元件图里的小圆圈。

- 元件图是 **15px 贴在 16px 格子左上角**的，图心本来就在 (7.5, 7.5)，而 16px 格子的中心是 (8, 8)；
  两个打点器/分支器的圆还各自另有偏移：打点器的四色转盘在 `tools/design_build2.py` 里是
  `W_CX,W_CY = 330,256`（512 画布）→ 逻辑图 (9.67, 7.5)，分支器的枢纽是 `262,256` → (7.68, 7.5)。
- 锚点写在 `Tile.SPARK`（默认 (7.5, 7.5)），`Tile.spark_center()` 按元件朝向把锚点绕图心
  **顺时针转 facing×90°**，跟图的旋转一致；`Runner._draw_sparks` 让光斑本体和白热芯都以此为中心，
  整格底光仍按格子铺（内缩 1 像素）。
- 光斑张开后可能超出锚点余量，画之前按格子夹一下（`span` 夹取），不会糊到隔壁格。

上一节点 `v1.5.3-qcartoon` 把闪光提到高亮（纯色 + 整格底光 + 白热芯），这一版只调中心点。

三处观感改动（`v1.5.3`）：

- **整格底光**：不管光斑收缩到多小，这一格从头到尾都是整格发亮（内缩 1 逻辑像素，不糊格子黑框），
  一眼就能看出"这格动过"；两头各留 10% / 18% 淡入淡出，不会硬闪硬灭。
- **纯色光斑**：新常量 `FLASH_COLORS`（蓝 `#1E4BFF`、红 `#FF1414`、黄 `#FFC800`、绿 `#00D818`、
  灰白 `#F5F5F5`），比纸带上那套浅色符号色饱和得多；本体接近不透明（外层 242、内层 255），
  元件被盖住没关系——飞过去就没了。
- **固定半径白热芯**：约 4.5 逻辑像素的高亮小方块，不随光斑一起铺满整格（否则大片发白反而显得不艳）。
- 形状逻辑抽成 `states.spark_scale(kind, u)`：吃掉 1→0、写出 0→1，绘制与测试共用。

前两个节点：

- **撤销栈跨界面保留**（BUG-40）：以前 `BuildState.__init__` 每次都重建
  `undo_stack = [board.dump()]`，而运行 / 输入 / 帮助 / 存档 / 失败 / 成功 / 结局页返回盘面
  都是新造一个 `BuildState`，于是刚摆的元件一进运行界面再回来就撤不回去了。现在
  `Game.undo_keep` 按关卡号暂存 `(undo_stack, redo_stack)`，`BuildState` 存在这对 list 就直接复用
  同一个对象；`Game.open_level()` 与编辑器试玩 `EditorState.test_level()` 开头清掉该项。
  语义：**从菜单／过场／载入进关 = 撤销的新起点**；盘面 ↔ 任何下级界面往返，里程碑不变，
  可以一路撤回到"从上层进关"那一刻。
- **运行中符号闪光**（BUG-41）：`Runner` 在机器人进入新格时比对纸带长度——变长说明这一格写出了符号
  （取纸带尾部颜色），变短且有吃头说明这一格吃掉了符号（取吃头颜色）。光斑画在机器人下面，
  从碰到该格持续到离开该格（`CELL_TIME = 16 / 30 ≈ 0.53` 游戏秒，随速度滑块缩放）：
  **吃掉 = 满格收缩到格心消失**，**写出 = 格心扩张到满格**（观感在 `v1.5.3` 里调到高亮）。

上一节点 `v1.5.1-qcartoon` 是工具盘收尾：选择格与别的格统一，选择工具可切空手态。

两处改动：

- **工具盘「选择」格统一**：激活态底板 `selection_box` 原图只有 1 像素黑框，别的格
  (`nonselection_box`) 是 2 像素，所以默认那一格看着"边框更窄"。现在两张底板都由
  `tools/hd_palette.py` 按 8 倍重画，黑框都是 2 逻辑像素，只靠底色区分（白 = 该工具选中）。
  16x16 的选中框图标也重画了（原图偏左上），位置改用 `draw.blit_center()` 按设备像素居中，
  3 倍下左右各留 4 像素、6 倍下各留 9 像素，不会再偏到一边。
- **选择工具可 toggle 成空手态**：默认仍在选择态，再点一次（或再按 `2`）进入空手态
  `NO_TOOL`——盘面左键完全不接（不选、不放、不删），只剩悬停气泡；再点一次回到选择态。
  垃圾工具（`tool=None`）仍是唯一的删除模式。底部提示、光标（普通箭头）都跟着换。

上一节点 `v1.5.0-qcartoon` 是元素材节点：盘面上那批定稿的元件与鼠标形象正式并入。

本节点美化了这些图标（全部 512px，`f = 512/15 ≈ 34.13333`，与原版 15px 格同倍率）：

- **传送带** 4 朝向外加 5 帧动画：45° 人字纹，一格内 4 个人字周期（128px 严格等距），
  履带面按 1/5 节距循环滚动，格与格、帧与帧之间都接得上；
- **写入器** 蓝 / 红 / 绿 / 黄四色：蛋形底板 + 带中心孔的四格色盘（红左上、蓝右上、黄左下、绿右下），
  左端一个纯黑钝角等腰三角形箭头，没有多余箭杆；
- **分支器** 蓝红 / 绿黄 × 左右两种：三根等长箭头（直行灰、上下分色）+ 中央枢纽，
  右侧黑色输入圆筒直通中心（以前断在盘外）；
- **机器人入口**（8 帧光圈收拢：第 0 帧关闭、第 7 帧全开）与 **出口**（6 帧）；
- **5 个鼠标形象**：指向（用户线稿「指示」）、抓握（用户线稿「抓握」，抓握的手背那张）、
  不可放置 X、选区准星、整组移动；

其中光标是新代码：系统箭头藏起来，`manufactoria/cursors.py` 每帧把当前图按屏幕倍率贴到鼠标点上，
热点落在指尖（手型）或图形中心（X / 准星 / 移动），状态切换照原版 `BuildState.updateCursor` +
`SelectTool` 的时机。元件图靠 `tools/hd_merge_design.py` 拼回原版帧排布，`tools/hd_build.py`
镜像进 `hdpack/`，游戏侧一行没改（`f` 与逻辑尺寸都由 manifest 算）。

上一节点 `v1.4.1-qcartoon` 立起了自动测试规矩（`TESTING.md`：出过的 bug 都要有用例钉住、
改完四套全跑、改到功能就同步改用例），新增 `tools/regress.py` 与 `tools/run_tests.py`。
再往前 `v1.4.0-qcartoon` 是 `v1.3` 系列的封版：31 个关卡图标、界面图标、旋钮与双色指示灯、
失败判决页三栏重排、盘面交互与 undo / redo。

> **发布流程**：每个补丁都要提交、升 patch 号（`1.3.21` → `1.3.22` …）、打标签；
> **但不重打包 `exe`**——`dist\Manufactoria.exe` 只在升次版本（`1.3` → `1.4`）时重出一次
> （例外：`v1.5.5` 时你要求单独打过一个，内容是当时的 HEAD）。

| 标签 | 含义 |
| --- | --- |
| `v1.0.0-original` | 美化前的原版复刻基线（提交 `db1a2bc`）：引擎 + 31 关 + `assets/` 原始 194 张像素素材 + 脚本 + 文档 + 存档 |
| `v1.1.0-hd` | 第一批美化（提交 `5b23a35`）：31 张真高清素材 + 渲染管线改造，细节见 `hd/README.md` |
| `v1.2.0-hd-ui` | 全图标美化：40 个界面图标矢量重画 + 31 个关卡机器人重绘，`hdpack` 91 张 |
| `v1.3.0-qcartoon` | Q 版卡通：31 个关卡图标全部推倒重画（参考原版像素，四宫格批量生成，风格统一）、界面图标第二次统一重做、开关改"旋钮 + 左红右绿指示灯"、快捷键数字单框居中、棋盘右边线修正 |
| `v1.3.1-qcartoon` | 开关修正：旋钮改真圆、两颗灯固定左红右绿（只有亮暗之分）；三个希伯来字母放大到占满边长 90%，四周只留薄边 |
| `v1.3.2-qcartoon` | 指示灯分两套配色：Normal/Binary、Filter/Output 左蓝右绿，Reject/Accept、No/Yes 左红右绿；Save/Load 的 OVERWRITE 开关常驻标 No/Yes |
| `v1.3.3-qcartoon` | 所有界面的返回/取消统一到左下角 (5,215)；棋盘左下角改为「返回 / Clear / Help」 |
| `v1.3.4-qcartoon` | 开关文案颜色跟着指示灯走：点亮那一侧用淡色（左蓝那套 #B8D2FF，红绿那套 #FFB0B0） |
| `v1.3.5-qcartoon` | edit/input 图标先试矢量开口扳手（用户否决："像挂钩的胖 C 圈"） |
| `v1.3.6-qcartoon` | edit/input 图标改用用户给的扳手线稿：阈值取线 + 洪水填充求外部 + 最大封闭区当本体填金属白 + 柄尾孔 |
| `v1.3.7-qcartoon` | 左下角返回键补齐到所有界面（运行/自编输入/过场/结尾信/恶意引擎/重置确认）；速度条右移到 x=30 并补回原版 0/1/8/50 刻度；停机键改「暂停/继续」（Space）；自编输入跑完还能继续喂串；扳手描边加粗到 run 三角量级 |
| `v1.3.8-qcartoon` | 结果判决页返回键修好：成功页 (5,215) 真能点（顺手删掉 (191,214) 那个看不见的旧热区）、失败页补上同一位置的返回键；失败页 `INPUT ROBOT` 标签上移一行，把左下角让出来 |
| `v1.3.9-qcartoon` | 失败页取消 Retry 按钮（它和返回上层重复，返回键只回棋盘、成功页返回键才回关卡选择）；盘面四条外边线统一成 1px（右/下原来是两条线叠成 2px） |
| `v1.3.10-qcartoon` | 失败页 Re-run 挪到左下角与返回键并排；左栏 INPUT ROBOT 下边界抬到 y≈210 给它俩腾位置，中栏 OUTPUT ROBOT 下边界降到与右栏 VALID OUTPUT 齐平（改的是像素原图，见 `tools/hd_failure_panels.py`） |
| `v1.3.11-qcartoon` | 失败页三栏彻底拉齐：上沿统一到 y=8、下沿统一到 y=210（同一道暗渐变 + 同一条亮边）；三栏标题、TIMEOUT/REJECTED/REJECT! 改由 `FailureState` 用同一字号同一基线画（位图里不再烘字），原因句按栏宽自动换行；输出关里栏纸带从 y=-7 挪到 y=13 与左右栏对齐 |
| `v1.3.12-qcartoon` | 失败页背景改为 4 倍现画（`tools/hd_failure_bg.py` → `hd/gen/bg/failure.png`）：上/左内阴影、下/右暖光、圆角半径 5px 全部按原图采样值解析绘制，三栏尺寸完全一致、圆角干净无台阶；旧的"裁段拼卡"工具删除 |
| `v1.3.13-qcartoon` | 盘面交互对齐原版：① 主菜单三个希伯来字母隐藏关不再与 Engineers! 连线（原版没这条线，`levels.py` 里 Seraphim 的 parents 仍写着它）；② 进盘面默认拿**选择工具**（第 2 关通关后；没这工具的关卡退化为传送带，绝不默认成删除模式——以前一进盘面顺手点一下就把元件删了）；③ 选择工具支持拖放（只能落到空格，落不下就整件回原位并提示 "No room there!"）、拖框多选、整组平移（任何一格放不下就整体不动）；④ 选中件的 W/A/S/D 改成和手持件一致的**绝对朝向**（以前是 A/D 顺逆时针、W/S 当别名），Q/E 仍相对旋转，←→↑↓ 同 WASD |
| `v1.3.14-qcartoon` | 工具切换不再掉进删除模式：点当前工具的格子/再按一次同一个元件键只是**放下手里的件、回到选择模式**（原来会变成 tool=None 的删除模式，垃圾格亮起、点盘面就删件）；没选择工具的关卡退成传送带。真正删除只走垃圾工具（点它或按 3）。同时本关用不上的元件格连同数字键帽整格藏起来（原先是灰格子 + 暗键帽 + “Locked!” 悬浮说明，新手看不懂），选择工具格也是第 2 关通关后才出现 |
| `v1.3.15-qcartoon` | 选多个元件时不再各自转向：WASD 完全不动它们，Q/E 把整组当**刚体绕中心转 90°**（位置 + 朝向一起转）；转完允许暂时重叠/压件，取消选择时才判定，放不下就整组退回转之前的位置（提示 No room there!）。窗口可拉伸：画面永远保持 4:3 整体等比缩放，多出来的地方留黑边，鼠标按视口换算，主菜单新增第 6 个按钮恢复默认窗口尺寸 960x720（图标 `tools/hd_window_icon.py` 现画 → `hd/gen/ui/window_default.png`） |
| `v1.3.16-qcartoon` | 隐藏关三个图标之间恢复原版的**横向直线**（Seraphim→Ophanim→Metatron），但仍不与主网络相连（只保留同一侧父子间的连线）。窗口拉伸改成**长宽比锁死**：拉宽带动高度、拉高带动宽度（`fit_size`），画面永远铺满窗口，不再留黑边；主菜单那个按钮照旧恢复 960x720 |
| `v1.3.17-qcartoon` | 主菜单连线的父关中心原来写成 `+10`、子关是 `+9`，同一行看着全歪 1px，统一成 `+9` 后水平线真的水平了。多选刚体转完放不下退回时，不只位置回原位，每个件的**朝向也一起还原**（`sel_home` 连 facing 快照一起存） |
| `v1.3.18-qcartoon` | 主菜单左下说明与悬停气泡字号**全菜单统一**（`menu_text_sizes()`：名字取最长关名放得下的，正文取最长那段说明整块放得下的，按缩放缓存；气泡不再固定 8 而是跟着正文走）。窗口缩放改成按**本次变化的那个方向**联动：往里收也生效（900 宽→900x675、600 高→800x600），不再只在放大时联动 |
| `v1.3.19-qcartoon` | 选择状态下 **Ctrl+左键** 加减单个元件（已选中的反选、没选中的加进来），Ctrl+左键拉框可整片加减；从空格起手也能拉框。整组刚体转过还悬空、且落地会压件（carry_ok 假）时，Ctrl 选完全不生效，先把冲突解决。窗口缩放的联动方向改成和**上一次原始尺寸**比，不再被 Windows 拖动时还原另一边的行为带偏，纵向拖动宽度也能一直跟着走 |
| `v1.3.20-qcartoon` | 窗口长宽比改成在 **Windows 的 WM_SIZING 里当场改矩形**（`fit_aspect_rect` + `install_aspect_hook`，按客户区算、扣掉边框标题栏）：拖哪条边就固定对面那条边，另一边实时联动，拖动过程不再和系统的尺寸回环打架；事件循环里只在钩子没装上时才退回 set_mode 纠正 |
| `v1.3.21-qcartoon` | 盘面加 **undo / redo**：`BuildState` 里一个 `dump()` 栈当基线（底就是进关时的机器），每个动作结束由 `maybe_commit()` 比一次盘面、变了才记一步，所以一笔拖放只算一步；多选（选择→拖放/整组转→取消选择）整段是**一个原子操作**，中间态不入栈；选择状态下 undo/redo 拒绝执行并提示 `Finish selecting first!`；快捷键 Ctrl+Z / Ctrl+Y。选择工具不再需要通关第 2 关，进关默认就是它 |
| `v1.3.22-qcartoon` | 隐藏关按原版 `MenuState.deployButtons` 的 `add secret levels?` 条件显示：`unlocked[BONUS_OFFSET]`（即主线最后一关 Engineers! 被打通）之前，Seraphim / Ophanim / Metatron 那一排**根本不建按钮**；打通后三个一起出现，再按 Seraphim→Ophanim→Metatron 连锁解锁 |
| `v1.3.23-qcartoon` | 修整组刚体旋转：`rotate_selection` 原来绕**包围盒中心**转，宽高奇偶不一致时中心落在半格上，四舍五入后各件相对位置被拉扯、会挤成一团（Ctrl 追加选出来的怪形状最容易撞上）。改成绕包围盒左上角（整数格）转 90° 再整格平移回原位 |
| `v1.3.24-qcartoon` | undo / redo 按钮挪到右侧旋转列正下方，不再压住第 4 关以后才出现的调色板元件格 |
| `v1.3.25-qcartoon` | undo / redo 图标先做成 16px 像素画（借 `cw_button.png` 的边框）——方向不对，下一版推翻 |
| `v1.3.26-qcartoon` | undo / redo 图标改成和**本项目自己重画的** CW / Flip / CCW 同款 128px（8 倍）平滑风：黑描边 + 浅灰渐变上亮下暗 + 纯黑粗笔画钩形箭头，16px 兜底一份 |
| `v1.3.27-qcartoon` | 量出 CW / Flip / CCW 在内侧还有一圈近白的高光边（128 版里约 4px），补进 undo / redo 底板；同时把这一对的组内间距收紧到 4（组间 12） |
| `v1.3.28-qcartoon` | 两组按钮节距统一成 24（16 图标 + 8 缝）：CW 80 / Flip 104 / CCW 128、Undo 160 / Redo 184，组间留 32；playtest 里的点击坐标同步更新 |
| `v1.4.0-qcartoon` | **次版本节点（封版，代码与 `v1.3.28` 一致）**：`v1.3` 这条 Q 版卡通风的连续美化到此结束，之后开 `1.4` 系列专做**盘面元件与鼠标光标**的高清化。此版不含新素材，只为给下一批资源一个干净的对照基线；按发布流程，`exe` 在 `1.4` 系列里重新打一次 |
| `v1.4.1-qcartoon` | **自动测试策略落地**：新增 `TESTING.md`（三条硬规则 + bug→用例登记表 + 例外清单）、`tools/regress.py`（33 组历史 bug 回归）、`tools/run_tests.py`（一键四套）；修 `parse_share_string` 不认不带 `?`/`&` 的 `code=` 串（BUG-32） |
| `v1.5.0-qcartoon` | **次版本节点（元素材并入）**：传送带 4 向×5 帧、写入器 4 色、分支器 4 张、出入口（8/6 帧）、5 个鼠标形象全部 512px 并入 `hdpack`；新增 `manufactoria/cursors.py`（系统箭头藏掉、自己画、热点在指尖）与 `tools/hd_merge_design.py`；`regress` 加 BUG-35/36/37 |
| `v1.5.1-qcartoon` | **工具盘收尾**：两张底板统一 2 像素黑框（`tools/hd_palette.py`，8 倍重画），选中框图标重画并改用 `draw.blit_center()` 真居中（BUG-39）；选择工具可 toggle 成空手态 `NO_TOOL`——盘面左键不接、只剩悬停气泡，再点回来（BUG-38） |
| `v1.5.2-qcartoon` | **撤销栈跨界面保留**（BUG-40）：`Game.undo_keep` 按关卡暂存撤销/重做两栈，`BuildState` 复用同一对 list，`open_level()` / 编辑器试玩清项——盘面↔下级界面往返可一路撤回进关时；**运行中符号闪光**（BUG-41）：`Runner` 比对纸带长度，吃掉＝满格收缩到格心、写出＝格心扩张到满格，颜色取符号色，时长 `CELL_TIME = 16/30` |
| `v1.5.3-qcartoon` | **闪光提到高亮**：整格底光（内缩 1 像素、两头淡入淡出）+ `FLASH_COLORS` 纯色调色板（本体接近不透明）+ 固定 4.5 像素白热芯；形状逻辑抽成 `states.spark_scale()`；`regress` 加"闪光色饱和度高于符号色""中途整格都亮"断言 |
| `v1.5.4-qcartoon` | **闪光对准元件里的小圆圈**（BUG-42）：锚点改成 `Tile.SPARK` + `spark_center()`（按朝向绕图心旋转）——打点器 (9.67,7.5) 对转盘中心孔、分支器 (7.68,7.5) 对枢纽小圆，不再用格子中心 (8,8)；光斑按格子夹取不糊隔壁格 |
| `v1.5.5-qcartoon` | **黄绿分支箭头颜色摆正**（BUG-43）：`design_build2.py` 的 `gy` 那对改成黄上绿下（对齐原版 `pull_gy_l.png`），重出两张图并入 `hdpack`；引擎不动（仍照抄 `Puller.as`）；`regress` 加"从素材采样箭头墨色 ↔ 引擎走向必须一致"（两对×翻转×四朝向） |
| `v1.5.6-qcartoon` | **存档串带关卡号 + 存档框变真输入框**（BUG-44/BUG-45）：`save.json` 每关改存 `?lvl=N&code=...`，从主菜单 Load a level! 粘回来直接进对应关，老档裸码读入时自动补齐；解析统一到 `manufactoria/share.py`；存档框换成 `widgets.EditBox`（高 120、字号 7、滚动条、点击定位光标、拖选/Shift+方向键、Ctrl+A/C/X/V、合法字符白名单、不再点一下全选复制）；Load 按钮挪到返回键右边同高，IMPORTANT 上提 |
| `v1.5.7-qcartoon` | **撤销/重做 + 剪贴板历史 + 滚动裁剪**（BUG-46/BUG-47/BUG-48）：`EditBox` 加快照式 undo/redo（连打/连删合一步，Ctrl+Z/Y、Ctrl+Shift+Z，换内容即清空）；`clipboard.py` 自记 12 条历史并用 `GetClipboardSequenceNumber` 每帧抓系统剪贴板变化，框里 Ctrl+Shift+V 开列表挑一条（上下/Enter/点击/Esc）；`draw.text` 排队时带上 `Canvas.clip`，`flush` 逐条还原裁剪，历史列表铺底前先落地已排队文字 |
| `v1.5.8-qcartoon` | **存档界面排版**：IMPORTANT 156→172（压到按钮上方 10px），OVERWRITE 开关 262,200 → 252,176，与 IMPORTANT 同横带、紧贴其右；`bug_45` 补三条「开关在文字右侧 / 同一横带 / 文字到按钮不留大片空」 |

- 仓库在 2026-12-13 初始化，`v1.0.0-original` 是"美化前"的完整基线。
- `v1.1.0-hd` 换掉的东西：主菜单 5 个按钮图标、10 个 AI 重绘机器人、10 张书架签条、
  字标 MANUFACTORIA、credits/folders/success/failure 四张的文字；`assets/` 里的像素文件
  本身**一个字节都没改**，高清图走 `hdpack/` 覆盖层。
  `git show v1.1.0-hd` 能看到完整清单。
- `v1.2.0-hd-ui` 在此之上补齐：建造/运行界面与关卡编辑器的全部工具栏图标（run/back/retry/
  cw/ccw/调色盘/滑杆/拨盘/书架按钮等 40 个，全部矢量重画）+ 剩余 21 个关卡机器人，
  `hdpack` 91 张。对照图：`shots/cmp_ui_icons.png`、`shots/cmp_robots.png`、`shots/cmp_menu_ba.png`。
- 未纳入版本库：`.venv/`、`build/`、`dist/`（打包产物，可由 `packaging/build_exe.ps1` 重出）、
  `hd/`（高清素材生成工作区，几十 MB 中间图，可用 `tools/` 里的脚本重跑）。
  `hdpack/` **在库内**，否则新克隆下来的仓库会静默退回像素素材。
- 回退到美化前：`git checkout v1.0.0-original -- assets manufactoria`，
  再删掉 `hdpack/` 即可彻底变回像素版；查看改了什么：`git diff v1.0.0-original --stat`。
- 美化前后对照图：`shots/hd_cmp_menu.png`、`shots/hd_cmp_tabs.png`、`shots/hd_cmp_credits.png`
  （上半 BEFORE 像素版、下半 AFTER 高清版）。
