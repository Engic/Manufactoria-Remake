# 自己先玩一遍：这一轮找出的 bug

2026-12-12。做法不是加功能，是**当玩家玩**：用 `tools/playtest.py` 合成鼠标 / 键盘事件，

按正常人的顺序点（选关 → 摆件 → 按 R → 看结果 → 回盘面改 → 换关 → 存档 → 乱点），

再对着 `ref/src/Manufactoria-master/` 的原版 AS3 逐条核对行为。

跑法：



```
.\.venv\Scripts\python.exe tools\playtest.py     # 13 个场景 + 3000 次乱点
.\.venv\Scripts\python.exe tools\selftest.py     # 31 关 + 元件语义 + 8191 串
.\.venv\Scripts\python.exe tools\uitest.py       # 界面 18 项
```

当前三套全绿（playtest 输出「没发现问题」）。

## 真 bug（都已修）



| # | 现象                                                                    | 原因                                                                                   | 修法                                                                              |
| - | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------- |
| 1 | 改完机器再按 R，**跳过恶意引擎**、直接开跑，成功页还显示上一次的旧成绩                                | `BuildState.enter()` 没清 `app.malevo`；原版 `BuildState.create` 里 `MALEVOLENCE_TIME = 0` | `enter()` 里清 `app.malevo`，改完必重扫                                                 |
| 2 | 空盘面按 R，提示 `Place a few parts first!` **永远不消失**                        | 只赋了 `app.toast`，没设 `toast_timer`                                                     | 改走 `app.say(..., 2.0)`                                                          |
| 3 | 跑得久但合法的机器被判成「机器人永远到不了」；反过来死循环机器能一直等下去                                 | 动画硬编码 `MAX_RUN_TICKS = 300` 格上限                                                      | 先在无头引擎里预跑这条串：引擎判 `TIMEOUT` → 动画只演示 8 秒；否则按 tick 数给宽松上限（`Runner.time_limit`）     |
| 4 | **点一下垃圾桶图标（或按 3）再点格子，直接崩**（`TypeError: 'str' object is not callable`） | 工具格把 `"garbage"` 当元件类塞进了 `self.tool`，`place()` 又去调用它                                 | 新增 `pick_tool()`：`garbage` = 放下手里的件、进删除模式（对齐原版 `GarbageButton.select`）          |
| 5 | 空着手拖鼠标**删不掉**沿途元件，可底部提示写着 "Click or drag to delete components!"       | `MOUSEMOTION` 只处理「拿着带子」，没处理「空手」                                                      | 拖动时 `tool is None` 沿途删，`tool is Belt` 沿途铺（对齐原版 `dragClick`/`dragDelete`）        |
| 6 | 盘面改到一半按 **Esc 回主菜单，机器丢了**；也没有自动存档                                     | 只有点 Main Menu 按钮才 `save_board()`                                                     | `Game.set_state` 离开盘面前落盘；`BuildState.update` 每 15 秒自动存（原版 `saveLevel()` 是 15 秒） |
| 7 | 成功页 (231,214) 那块**看不见的地方点一下就跳回盘面**                                    | `handle()` 里留了个没画出来的死分支                                                              | 删掉                                                                              |

### 事后补测「选中元件后旋转 / 翻转」，又挖出 3 个



| #  | 现象                                  | 原因                                      | 修法                                        |
| -- | ----------------------------------- | --------------------------------------- | ----------------------------------------- |
| 8  | 选中元件后按**空格没反应**，翻不动                 | 空格只处理「手里拿着分支器」                          | 选中件走 `flip_selected()`，手持件走 `flip_tool()` |
| 9  | 选中元件后按 **A / D 没反应**（改的其实是手上待放件的朝向） | 没照原版 `SelectTool` 的键位                   | 有选中件时 A / ← = 顺时针、D / → = 逆时针；没选中时仍是设方向   |
| 10 | 空格 / 翻转按钮对选中件的效果和原版不一样（朝上朝下的件被翻了个头） | 原版是 `hmirror()`：只有左右朝向才翻，分支器切 `flip` 开关 | 照原版实现（朝上的传送带按空格不变；分支器切镜像）                 |

选择工具本身**第 2 关（Robocoffee!）通关后才出现在工具格里**（原版 `BuildState.as`：

`if (unlocked[PROTO2] == BEATEN)` 才 `new SelectTool(29, 76)`），所以刚开新档时是拿不到它的 ——

这不是 bug，是关卡进度。

### 11. 选中框用错了素材：元件被一块实心白方块盖住



* 现象：选中元件后看不出朝向，按 A / D 也 “像没反应”—— 因为元件根本被盖住了。

* 原因：盘面高亮直接 blit 了 `selection_box.png`（那是**工具格**的白色底框图标），

  于是选中格变成一块纯白。原版 `SelectTool` 的框是 `createGraphic(w, h, 0x80808080)`，

  半透明灰罩，元件仍然看得见。

* 修法：`draw_tiles()` 的 highlight 改成画半透明灰罩 `(0x80,0x80,0x80,0x80)`；

  底部提示也按状态分两句（未选中：「Click a component to select it! A\&D rotate, space flips!」，

  已选中：「A /left = turn CW, D /right = turn CCW, space = flip!」）。

* 验证：真实窗口 + `pygame.event.post` 走完整 `handle_events()` 路径，按 A 后

  facing `0 → 1`、D `1 → 0`、←`→2`、空格 `2 → 0`，截图里选中格由横向带子变竖向；

  另加断言「选中格 256 个像素里纯白 ≤ 128」（改前约 240，改后 0）。

### 12. 手持件时，右侧 CW / CCW / Flip 按钮完全按不动



* 现象：选了个传送带拿在手里，点右侧三个圆形按钮（顺时针、翻转、逆时针）毫无反应，

  只有空格能翻左右。想把它摆成竖直方向，除了按 W/S 没别的路。

* 原因：`BuildState.rotate()` 第一个分支只处理 `puller`（拉取器的翻转要连朝向一起翻），

  其余情况一律 `return`，压根没碰 `self.facing`。可选工具是 `None` 时按钮就成了死键。

* 修法：`rotate()` 改成手持任意件（`self.tool` 非空且不是 `"select"`）都改 `self.facing`，

  顺带加上 `flip_tool()` 走原版 `BuildButton.flip()` 的语义（拉取器换镜像，其他 `+2 mod 4`）。

* 验证：`play_held_controls` 场景 —— 手持带子点 CW 按钮 `0 → 1`，点 CCW `1 → 0`，

  点 Flip `0 → 2`，再点一次 Flip `2 → 0`。

### 13. 缺了原版的两套「你能自己看出来怎么操作」的设计

这一条不是崩溃，但比崩溃更劝退，也正是你「连一关都过不了」的直接原因。



* 缺 `WASDHint`（`WASDHint.as`）：原版在第 1、2 关、手里拿着件、且没按 Shift 时，

  **在鼠标四周半径 20 像素浮出 A/W/D/S 四个键帽**（按下对应键时那个键帽变白），

  拿拉取器时还多一个 `spacebar` 键帽。也就是说 —— 原版根本不靠文档告诉你键位，

  它直接画在你鼠标旁边。

* 缺「手持件挂在鼠标上」（`BuildState.activateComponent` 的 `FlxG.mouse.cursor = component`）：

  原版你按下数字键的一瞬间，那个元件的半透明图像就跟着鼠标走了，按 W/A/S/D 能看见它转向。

* 修法：`draw_wasd_hint()` 按 `WASDHint.as` 的偏移表画键帽（`key.png` 18×18、

  `spacebar.png` 64×18，按下态换白色调），只在 `level in (0, 1)` 且手持件时显示；

  手持件的半透明预览画在鼠标所在格 `(cell*16+1)`，alpha 150。

* 验证：`play_wasd_hint` 场景对渲染像素做差分断言 —— 手持件时键帽区域 303 个像素发生变化，

  第 3 关同一位置 0 变化；`play_held_controls` 断言预览让鼠标格像素与空手时不同。

### 关于「你到底是怎么测试的」—— 这里确实有我该认的

前面几轮的 playtest 是这么写的：`state.handle(event)`，坐标直接用 320×240 空间。

函数确实被调到了，`facing` 也确实变了，所以测试全绿 —— 但它绕过了 `Game.handle_events()`

里的 `int(v/scale)` 换算，也绕过了渲染，于是 \*\*「函数能跑」被当成了「玩家能用」\*\*。

第 13 条这种纯粹的可发现性缺陷，靠调函数永远测不出来。

现在的做法：



* 起**真窗口**（`scale=3`），事件用 `pygame.event.post`，鼠标用 `pygame.mouse.set_pos(x*scale, y*scale)`，

  走完整的 `handle_events()`；

* 断言落在**像素**上（键帽区域差分、选中格纯白像素数、手持预览前后差分），不是断言「函数被调用」；

* 另加一条**照人类路径从主菜单打到通关**的端到端：点关卡图标 → 按 1 → 按 S →

  在入口下面连点三格 → 按 R，结果 `SuccessState`、`time=57337`、第 2 关解锁。

  这条要是过不了，第 1 关就没通关，其余全部免谈。

### 14. 键位吃大小写：开 Caps Lock 或者手按着 Shift，WASD 全废



* 现象：小写 w/a/s/d 好使，大写（Shift+W、或 Caps Lock 亮着）一点反应都没有。

* 原因：SDL 的 `KEYDOWN.keysym.sym` 是**经过修饰键翻译**的键值 —— 小写 a 是 `SDLK_a`(97)，

  大写 A 是 `SDLK_A`(65)，两个是不同的值。原版是 Flixel 的 `FlxG.keys.A`，每帧轮询**物理键**，

  从来不看翻译结果，所以原版没有这回事；这里逐字比 `pygame.K_a`，大写就漏了。

* 修法：新增 `manufactoria/keys.py`，一律先认 `event.scancode`（物理位置，跟布局、Shift、

  Caps Lock 都无关），认不出再退回 `key`，最后拿 `unicode.lower()` 兜底。键帽高亮

  （`WASDHint`）也改成轮询物理键，不再用 `get_pressed()[K_a]`（那是拿 keycode 当 scancode 查，

  本来就查错了）。

* 验证：合成 `key=65(='A'), scancode=KSCAN_A, unicode="A", mod=SHIFT` 的事件 →

  facing 正确变成 `UP`；Caps Lock 状态同理；真实窗口里也复测过一遍。

### 15. 失败界面两个按钮：画在上面、热区在下面，点哪儿都没用



* 现象：失败页的 Retry / Re-run 图标显示在 `y=184`，鼠标点上去毫无反应，只有 Esc 能走。

* 原因：`draw()` 按 184 画图标，`handle()` 按 219 判命中 ——**差了 35 像素**，两个热区都在

  图标下方的空白处。原版 `FailureState` 是 `StateTransitionButton(107, 219)` /

  `(191, 219)`，也就是说 219 才是对的，是绘制位置错了。

* 修法：绘制挪到 219；悬浮气泡也按 219 判；`Re-run` 照原版只在 PROTO2 通关后出现

  （之前无条件显示，等于给了一个原版没有的按钮）；Enter 明确等于 Retry。

* 验证：`play_fail_buttons` 场景对像素做断言（(107,219) 那 20×20 里 400 个像素与背景不同），

  再用真实窗口点 (117,229) 确认回到 `BuildState`。

### 16. 运行界面根本不是原版那根速度条，也没有暂停



* 现象：底部只有一个自造的「1/2/3 = 1×/2×/4×」提示文字，点滑块只是 1×2×4× 轮换，

  拉不动、停不下；跑长机器只能干等或者按 Esc。

* 原因：原版 `RunState` 挂的是 `Buttons/SliderBar.as`—— 一根可拖的滑块，37 档 `timeScale`

  （0、0.25、0.5、0.75、1，然后 1→8 均分 14 档、8→50 均分 18 档），**最左 = 0 = 暂停**，

  键盘 A/D（或 ←/→）连续调速。`FlxG.timeScale` 一改，机器人、旋转、闪烁一起变速。

  这里把整套换成了自造的 3 档整数倍率，暂停和慢放都没有。

* 修法：按 `SliderBar.as` 重写 `SliderBar`（拖拽 + A/D + `halt()`），`Runner.step(dt)` 改成

  `step(dt * scale)`，0 就真的不动；顺带把 `1/2/3` 降级成额外便利键（原版没有）。

* 验证：真实窗口拖到最右 `scale=50`，拖到最左 `scale=0` 且 30 帧后 `runner.age` 一动没动，

  再拖回中间 `scale=8`；`play_run_ui` 也断言这两端。

### 17. Input 按钮做成了「从剪贴板粘贴机器码」，原版是自编输入沙盒



* 现象：盘面的 `Input` 按钮点了只会说「剪贴板里没有机器码」，跟输入毫无关系。

* 原因：原版 `StateTransitionButton(28, 112, InputState)` 打开的是 `States/InputState.as`：

  一个沙盒界面 —— 机器先停着（`SliderBar(3,215,0)`），右侧 5 个 `FastColorButton`

  （热键 1–4 塞蓝 / 红 / 黄 / 绿，第 5 个灰色把尾部符号删掉），你自己往纸带上喂符号看机器怎么走。

  这里当初图省事，把 `Input` 和 `Save` 都接到了剪贴板。

* 修法：新增 `InputState`（盘面 + 机器人 + 色按钮 + 热键帽 + 速度滑块 + Halt），

  `Input` 按钮改回原版行为，并且照原版只在 PROTO2 通关后才出现在工具栏。

  `Save` 仍然是剪贴板（原版那个是 `SaveLoadState`，还没做，已列在 README 差异里）。

* 验证：`play_save_load` 场景进 `InputState`，按 1 两次纸带得两个蓝、按 5 删掉一个、

  点红色按钮塞红、把滑块拉起来机器会动、点 Halt 回盘面。

### 18. Save/Load 根本没有界面，而且剪贴板本身就不稳



* 现象：盘面那个软盘按钮点了只弹一条「Copied the machine code…」，没有存档 / 读档界面，

  别人给的串无处可粘；有时连这条提示都是「No clipboard available.」。

* 原因有两层：

1. 原版 `StateTransitionButton(53, 112, SaveLoadState)` 打开的是 `States/SaveLoadState.as`

   —— 一个大输入框（内容是 `?lvl=N&code=...` 分享串）+ 剪贴板 + OVERWRITE 拨盘，

   `load()` 能解析串里的 `lvl=`/`code=` 并直接切关卡重建机器。这里当初偷懒，只

   `clipboard_set(dump())` 了事。

2. 剪贴板用的是 `pygame.scrap`，SDL2 下要求窗口有焦点、写进去还得 NUL 结尾，

   在 Windows 上经常 put 完自己 get 回来还是空的 —— 所以「Save 不可用」是真的。

* 修法：


  * 新增 `SaveLoadState`：分享串显示、点框全选 + 复制、Ctrl+C/V、打字 / BACKSPACE、

    Enter 或 Load 按钮载入、OVERWRITE 拨盘、Back 回盘面；`parse_share_string()` 同时接受

    `?lvl=3&code=...`、`code=...` 和裸 `c11:6f3;` 三种写法；只允许跳已解锁的关

    （原版 `if (Manufactoria.unlocked[level])`）；载入后按 OVERWRITE 决定要不要覆盖旧 solution。

  * 新增 `manufactoria/clipboard.py`：Windows 上用 `ctypes` 调 `OpenClipboard` /

    `SetClipboardData(CF_UNICODETEXT)` / `GetClipboardData`，其他平台退回 `pygame.scrap`。

* 验证：真窗口里点框 → 用 PowerShell 的 `Get-Clipboard` **跨进程**读到了同一串；

  再用 `clipboard_set` 换成 `?lvl=2&code=...`，游戏里 Ctrl+V → Enter，直接进了第 2 关、

  盘面 2 个件。

### 19. 主菜单没有「载入别人的串」的入口



* 现象：主菜单只有 Intro / Editor / Reset / Credits 四个按钮，关卡图又只有通关的才点得进去，

  拿到朋友给的 `?lvl=N&code=...` 完全没地方使。

* 原因：原版主菜单 (190,40) 放的是 `CustomButton(browse_png, browse, ...)`——Kongregate 的

  「浏览别人关卡」，非 KONG 版本这块就是空的。这里既没 KONG 也没给替代入口。

* 修法：这个位置补一个 `input_tab.png` 的「Load a level!」按钮，打开

  `SaveLoadState(index=None)`：框是空的，粘串 → Load → 直接进对应关卡并重建机器。

* 验证：`play_menu` 里点 (194,47) 进 `SaveLoadState`；再粘 `?lvl=3&code=...` 点 Load，

  断言落到第 3 关且 3 个件都在。

### 20. MALEVOLENCE 扫到空串直接崩（IndexError: string index out of range）



* 现象：盘面布置好，按 Run（或 R），窗口直接 traceback 退出：

  `states.py → engine.py malevo_scan → levels.py judge → IndexError`。

* 原因：RC Cars! 的期望输出是「把首字符搬到末尾」，写成了 `lambda s: s[1:] + s[0]`。

  MALEVOLENCE 枚举长度 0..`mal_len` 的所有 b/r 组合，**第一个测试串就是空串**，

  `""[0]` 在 Python 抛 `IndexError`。原版 AS3 是 `s.slice(1) + s.charAt(0)`—— 越界只返回

  空字符串，所以原版永远不会崩，这是移植带进来的差异。

  同类隐患还有两处：Milidogs 的 `s[-1] == "b"`、Robomecha 的 `s[-1] + s[:-1]`。

  这两关的 malevo 过滤器（binary /multi）把空串挡在扫描之外，所以没先炸；但失败页

  `expected()` 一样会调 `gen()`，换个入口照样炸。

* 修法：三处都改成空串安全 —— 空串进、空串出（Milidogs 是 `s.endswith("b")`，空串为 False），

  和 AS3 的越界行为对齐。

* 验证：


  * `selftest.py` 新增「所有关卡 × MALEVOLENCE 全部测试串（含空串）判定不崩」，

    31 关逐串跑 `verdict` 与 `expected`；**临时把 RC Cars 改回旧写法，这条立刻报**

    `('RC Cars!', '', 'verdict', "IndexError('string index out of range')")`，改回即绿 ——

    证明这条回归测试真咬得住，不是摆设。

  * `playtest.py` 新增「31 关摆好机器按 R，MALEVOLENCE 不许炸」，逐关进

    `MalevolenceState` 推进 3 秒。

  * 真窗口复现原始路径：第 8 关 RC Cars! 摆三节带子 → R → `MalevolenceState` 扫到空串

    （`enigma: ''`）→ `RunState`，不崩。

### 21. 中文输入法能吃掉 WASD（不是键位代码写错了）



* 现象：同一个版本，有时 WASD 完全没反应、有时正常；大写 / 小写 / CapsLock 也时灵时不灵。

* 原因：SDL 默认开着**文本输入**（`SDL_StartTextInput`）。中文输入法激活时，字母键先被

  IME 截走，游戏侧 `KEYDOWN` 根本收不到 —— 代码里的 `keys.letter()` 再怎么写都没用，因为

  事件不存在。换窗口焦点、切输入法，表现就随机。

* 修法：

1. `Game.__init__` 里 `pygame.key.stop_text_input()`，整个游戏默认关文本输入；只有

   `SaveLoadState`（分享码输入框）进状态时 `start_text_input()`，离开就关回去。

2. 手持件的朝向每帧再按**物理键状态**轮询一次（`keys.held`，即原版 `FlxG.keys` 的做法）。

   轮询读的是键盘状态，不走事件队列，IME 抢不走；朝向是赋值不是累加，按住不放也不会转飞。

* 验证：`playtest.py` 新增「WASD 轮询兜底」—— 一个 `KEYDOWN` 都不发，只把 `keys.held`

  伪造为按住 W/D/S/A，一帧内朝向就跟着变；再假装按住 A 半秒，朝向稳定在左不累积。

### 22. 选中元件时按 W/S 像「没反应」



* 现象：选中一个元件后按 WASD，只有 A/D 会转，W/S 什么都不发生 —— 因为原版

  `SelectTool.as` 只绑了 A/D/←/→ 和空格（残码里就写着 `A&D rotate, space flips!`）。

* 取舍：这不算 bug，但 WASD 是这游戏教玩家的第一套手势，选中态里两个键完全哑掉很容易

  被判成「热键坏了」。所以补成 **W = A（顺时针）、S = D（逆时针）**，底部提示同步改成

  `A / W = turn CW, D / S = turn CCW, space = flip!`。已记进 README 差异第 16 条。

### 23. 失败页右栏「本该怎样」写反了（Androids! 看起来「要求接受却判失败」）



* 现象：接受 / 拒绝关（比如 Androids!）跑出失败页时，中间写着自己 ACCEPTED，

  右栏却写着 ACCEPT!—— 看起来像「游戏要求接受，我也接受了，凭什么判我失败」。

* 原因：右栏那句在代码里写成了 `"REJECT!" if expect_accept else "ACCEPT!"`，正好反了。

  官方 `FailureState.as` 里右栏是「本该怎么做」：该接受 → 右栏 `REJECT!`（你错在接受了），

  该拒绝 → 右栏 `ACCEPT!`。

* 顺带对齐一处：输出关（RC Cars! 这种）原版左栏是被拒时写 `REJECTED`、被接受时直接画

  你交出的纸带，右栏只画正确纸带，**没有** REJECT!/ACCEPT! 那句文字；之前多画了一句。

* 验证：`playtest.py` 新增「失败页右栏不能写反」——Androids! 的 `rb`（该拒绝）右栏必须是

  `REJECT!`、`br`（该接受）必须是 `ACCEPT!`、输出关必须为空；并把 Androids! 的判定和

  `FailureState.as` 里那段 AS3 逻辑逐串对拍（长度 0–10 全枚举，2^11 个串）。

**Androids! 本身没判错**：`br`（先蓝后红）接受，`rb`、`bbr`、`bbbbrrr` 一律拒绝；

空串接受（0 个蓝正好配 0 个红，和 AS3 一致）。所以「一蓝一红」要能过，**顺序必须是蓝在前**。

## 不是 bug 的「疑似」



* **RC Cars! 的盘面只有 5×5，不是我给你调小了**。官方 `Manufactoria.as:196` 就是

  `5, WRITING_TOOLS`（dim=5、只给带子 + 红蓝打点器 + 红蓝分支），固定测试

  `['brbrbbbrb']`、`malevolenceLength=12` 也都对得上。9 个件就能过：入口下面一个朝下的

  红蓝分支把首字符吃掉并分流，两条路各自经过对应颜色的打点器（打点器是**尾插**，正好把

  吃掉的符号补到末尾），再汇到出口；空串走分支的灰色直行，原样进出口。存档码：

  `p12:6f3;c11:6f3;b11:7f3;c11:8f2;c12:7f3;c12:8f3;c13:6f3;r13:7f3;c13:8f0;`

  （整串贴进 Save/Load 就行）。引擎侧验过：8191 条 MALEVOLENCE 全过、固定测试过，11 tick。

* **同一个数字键按第二次会取消选择**（原版 `BuildButton` 也是这个行为，靠它退出放置模式）。

  第一版 playtest 每次都按数字键选工具，于是从第二件起工具被取消、只摆上一个件，误报成

  「第 1 关过不了」「第 2 关进不去」。已把测试改成「工具不同才按键」。

* 带子的贴图在 3 倍近邻放大后看着有锯齿 / 两排花纹 —— 那是原版 15×15 的抖动图案本身，

  副帧按 `frame % 5` 切，和 AS3 的 `loadGraphic(..., 15, 15)` 切法一致，不是切错。

## 已知没做的（要不要补，等你定）



1. **框选**：原版 `SelectTool` 能框选、整组拖动、`Delete` 删除、`Shift+V` 粘贴；现在只能点单格。

2. **成功页的 Overwrite 按钮**（149,214，把这次机器覆盖成关卡存档）与分享按钮。

3. **静音按钮**（原版各界面右下角的 `AudioButton`）。

4. 剪贴板在**真实窗口**里实测可用（`clipboard_set/get` 走 `pygame.scrap`，set→get 正常）；

   无头环境没有剪贴板，Save/Input 只用 toast 提示兜底，这是环境限制不是 bug。

## 顺带确认过的行为



* 右键删不掉入口 / 出口，能删普通件；Clear 清空；运行中 Esc 回盘面且机器保留；速度 1/2/3 与点速度条都生效。

* 锁着的关卡点不进去；主菜单顶部五个按钮分别进 Education!（书架）/ Editor / Load a level / ConfirmReset / Credits，Esc 能回。

* 帮助页一页到底，点空处不动、点 back 回盘面（原版就是单页）；21 个元件格与按钮的悬浮气泡全都有字（0.75 秒出短说明、2.5 秒出详细）。

* 成功页 Re-run → 重跑、Back → 主菜单；失败页 Retry → 回盘面、Re-run → 重跑。

* 第 2 关 Robocoffee! 的 6 件解法（存档码 `c11:6f3;p12:6f3;c13:6f2;c11:7f3;c11:8f3;c11:9f2;`）真能过。

* 3000 次随机点击 / 按键 / 移动不崩（含乱入 MalevolenceState 与运行界面）。

## 文档复刻这一轮（照 AS3 重做 Intro / Tabs / Help / Credits / End）

用合成事件驱动重测（`tools/uitest.py` 新增 12 项、`tools/playtest.py` 改了 3 处老断言）：



* 新档第一次启动 → `IntroState(序章)`，按 7 次 RIGHT → 直接进第 1 关，存档 `scenes[0]` 记成 true；

  再启动就直接进主菜单，不再放序章。

* 主菜单第一个按钮现在是 `camera_button.png` → `TabState`（原版书架），Esc 回主菜单。

* 书架只贴**看过**的书签：`scenes = [T,F,F,F,F,T]` 时正好 2 个；点第 6 个书签 → `EndState`。

* 颜色关（Robocars!）在 `scenes[COLOR]=false` 时点进去先播颜色过场（`deck == SCENE_COLOR`），

  播过的关直接开盘面。

* 帮助页：原版就一页，点空白处不动，点左下 back 回盘面（旧版是 5 页翻图，已删）。

* 结尾信 `EndState` 两页翻完（或 Esc）→ 回主菜单；从书架进来的回书架。

* 截图逐张看过：`shots/12_intro_slide1.png`、`13_intro_slide5.png`、`14_intro_branch.png`、

  `15_tabs.png`、`16_end_letter.png`、`17_credits.png`、`07_help.png`、`06_menu_solved.png`。

  本轮改掉的问题：Credits 的 “Visit the website” 用等宽字体后冲出右边界（改成右对齐 + 自适应

  字号）；`EndState.exit()` 原来不管从哪进来都回主菜单（照原版补了 `FlxG.level < 0 → TabState`）。

**还没做的（原版有、这里没有，仍是已知差异）**：成功页 Overwrite / 分享按钮、静音按钮、

Kongregate 排行榜与上传 / 浏览

## 关卡编辑器这一轮（照 LevelSelectState / LevelEditState 复刻）

用合成事件把整条链路走了一遍（`tools/uitest.py` 新增 18 项）：



* 主菜单齿轮 → `LevelSelectState`，列表 32 个槽（4 页 × 8），空槽显示 `-`，只给 `New Level!`。

* `New Level!` → `LevelEditState`：点名字框打字能进（得到 "Test Level"）；`Test +` 加到 2 条；

  点蓝色按钮 3 次 → Test 2 的输入变成 `bbb`，点灰色按钮 → `bb`；点 `Output!` 页签切到输出；

  点 Accept 开关 → 变 Reject（存成 `x`）；`Save and exit` 回列表，槽 0 出现 `Robofriends!`，

  输入框里是完整的 `?ctm=Robofriends!;…;:*|…;13;3;0;`。

* 列表里 `Play!` → `BuildState`（13×13），按 R 直接进 `RunState`（自定义关不跑 MALEVOLENCE）。

* 判定表实测：`*` 只认接受、`x` 只认拒绝、目标串必须逐字符相等，没列出的输入一律失败；

  `serialize → parse` 往返不丢东西。

* 分享串实测：`?lvl=35&code=…&ctm=…` 粘进 Save/Load 框按 Enter，槽 3 被装成 `Zed`、机器

  3 个零件、退出回关卡列表（`level_entry == "select"`）。

* 自定义关跑通一关：5×5、测试只有 `("", *)`，机器 `c12:6f3;c12:7f3;c12:8f3;` → `SuccessState`。

* 截图：`shots/18_levelselect.png`、`19_leveledit.png`、`20_leveledit_new.png`（由

  `tools/editshots.py` 生成，用临时存档，不碰真实进度）。

**已知没做 / 偏差**：原版这页的底图那行是注释掉的（纯黑），这里启用了 `leveledit.png`；

名字框限 20 字；没有鼠标拖选与 IME 组字；自定义关成功页没有逐测试计时与纪录比较；

Kongregate 的 Browse/Share 按钮不做。

**修掉的 bug**：`Filter/Output` 拨盘以前点了完全没反应。原因是 `commit_test()` 把原版

`updateTest(resetOutput=true)` 的重置逻辑只写在了「编辑输出」那条分支里，站在默认的

`Input!` 页拨开关时，它把旧的 `accepts` 原样抄回去，等于拨了也白拨（顺带还会把输入串清空，

因为 `tape = ""` 也没看当前页）。现在重置逻辑不再看当前页，清纸带只在真编辑输出时才做。

`uitest` 加了三条断言：拨到 Output 后 `accepts == ''`、输入串没被冲掉、拨回 Filter 写成 `x`。

两种状态对照图：`shots/22_editor_filter.png`（无纸带 + Reject/Accept 拨盘）、

`shots/23_editor_output.png`（纸带写着期望输出 + 颜色按钮，无 Reject/Accept）。

**修掉的 bug**：编辑器右边五个颜色按钮里，黄和绿曾经点出来是反的 —— 之前用

`"brgy"[i-1]` 查字母，那个串第 3 位是 g、第 4 位是 y。原版 `ColorButton` 的顺序是

1 蓝 / 2 红 / 3 黄 / 4 绿，现在改成显式表 `("", "b", "r", "y", "g")`，并在 `uitest` 里加了

“黄 / 绿按钮没对调”（点黄塞 `y`、点绿塞 `g`，得到 `bbyg`）。对照图：

`shots/21_editor_colors.png`（纸带 `brgy` 与按钮列一一对应）。

## 高清素材：已接进游戏（不是试做了）

31 张真高清素材已经从 `hdpack/` 覆盖层接进游戏，渲染管线也改成 3 倍直画屏幕

（以前是 320×240 整屏放大，高清图进去也是马赛克）。详见 `hd/README.md` 第六批。



* 换掉的：主菜单 5 个按钮图标、10 个 AI 重绘机器人、10 张书架签条、字标 MANUFACTORIA、

  credits /folders/success /failure 四张的文字。

* **没换的**：其余～163 张仍是原像素素材。原因不是漏做 ——`hd/x4` 那套是最近邻硬放大，

  像素信息零增加，拿它当高清源重采样反而更糊（就是被否掉的傻瓜平滑）。要再高清只能逐个重绘。

* 想看前后差别：`shots/hd_cmp_menu.png`、`hd_cmp_tabs.png`、`hd_cmp_credits.png`。

* 回退：`git checkout v1.0.0-original -- assets manufactoria`，并删掉 `hdpack/`。

## 高清素材包（历史记录：第一～五批的生成过程）

需求：所有图标和低分辨率图做一版高清，图里的像素字改 Consolas Bold。`assets/`**&#x20;始终未改**，

候选版本都在 `hd/` 下，生成过程见 `hd/README.md`。



* `hd/x4/`：194 张 ×4 最近邻（像素忠实，不改色）。

* `hd/smooth/`：147 张小图 Scale2x×2，斜边圆角更顺。

* `hd/x4-text/`：14 张带字的，擦掉原字用 Consolas Bold 重画（t0..t5、tab1..tab4、

  credits、folders、success、failure 三个标签）。

* 生成脚本 `tools/hd_text.py`（换字清单在 SPECS，行数对不上会 `!!` 跳过），

  对照图 `tools/hdpreview.py`。

* 没动：`Manufactoria.png` 手绘 logo（换了就不是那个标识了）、`Slides/*` 整页正文

  （逐字重打有编造风险，只做 ×4）、help\_1..4b 里 6px 的示意小字。