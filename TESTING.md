# 自动测试策略

本文件是项目长期的测试约束 + 「出过的 bug → 钉住它的用例」登记表。
改代码前先看第二、三节，加完用例回这里登记。

## 一、三条硬规则

1. **任何 bug 都要有用例钉住。** 无论从什么途径、在什么时候发现（自测、实操、乱点、用户报告、
   对着原版 AS3 看出来的），除「非真人用户实际使用否则无法自动判定」的那一类以外，都必须构造
   合适的用例去覆盖它——单元测试、界面联动测试、端到端跑机器，按 bug 性质挑一种。
2. **改完代码，六套全跑。** 每一次改动之后都要跑一遍全套，确保没有把以前修掉的 bug 再放回来。
   一键入口：

   ```
   .\.venv\Scripts\python.exe tools\run_tests.py
   ```

   想单跑某一套就是 `tools/selftest.py` / `uitest.py` / `regress.py` / `playtest.py` /
   `opttest.py` / `winv.py`。
3. **改动要连带检查用例。** 任何改动先问一句「这牵扯到哪条现有用例」：
   - 牵扯到 → **同步改那条用例**，保证原本会被它咬住的 bug 不会因为这次改动而逃过测试；
   - 某功能被改掉或取消，导致用例在测一个**根本不存在的功能** → 删掉这条用例（版本管理里能回溯）。
     注意：只有「测不存在的东西」才算多余；某次运行没报错、或者用例一时没咬住，都不算多余。

## 二、六套测试与分工

| 套件 | 文件 | 跑什么 | 适合放什么 |
| --- | --- | --- | --- |
| 语义/数据 | `tools/selftest.py` | 31 关表、元件语义 14 项、8191 条串端到端、MALEVOLENCE 空串安全 | 不碰界面的纯逻辑、关卡数据 |
| 界面联动 | `tools/uitest.py` | 48 项：菜单→建造→放件→跑→成败→帮助→序章→书架→编辑器→判定表→序列化 | 合成鼠标/键盘事件能走完的界面链路 |
| 历史 bug 回归 | `tools/regress.py` | 68 组 `BUG-nn`，每组一个 `check`，编号与第五节登记表一一对应 | **出过的每一个 bug**，默认落这里 |
| 实操 | `tools/playtest.py` | 13 个真人脚本场景 + 3000 次乱点 | 只有「像人一样连着点」才会暴露的崩法 |
| 寻优包 | `tools/opttest.py` | 17 条 `OPT-nn`：子结构切分、放弃点保留、D4 变体归一、结构算子 S1/S2/S3/S3b/S4 | `opt/` 里的段/变体/算子逻辑，不碰界面 |
| 真窗口 | `tools/winv.py` | Win+V 合成的 Ctrl+V 走完「窗口过程 → 读剪贴板 → 落进框」 | 只有真窗口才有窗口过程的那类事（Win32 消息、系统剪贴板时序） |

约定：新 bug 的用例一律先写进 `tools/regress.py`（编号顺延，函数名 `bug_nn_英文短语`），
只有当它本质上是关卡数据或纯引擎语义时才写进 `selftest.py`；界面链路的顺带覆盖留在 `uitest.py`。
`playtest.py` 只加"脚本场景"，不用来钉具体 bug（乱点撞到的崩溃会先缩成 regress 的用例）。
`opt/` 里的 bug 写进 `opt/tests.py`（`opt_nn_*`），跟界面无关，不进 regress。

无头注意：前四套都在 `SDL_VIDEODRIVER=dummy` 下跑；`winv.py` 反过来要真窗口，`run_tests.py`
跑它时会把 `SDL_VIDEODRIVER` 摘掉，没有显示环境时它自己 SKIP（不算红）。本机没有 numpy，别在用例里引。
Windows 下 `Bash` 工具不可用，多行 Python 用 `-c @'...'@` here-string。

## 三、发现 bug 之后的标准动作

1. 先复现，写一条**会红的**用例（红了才证明它真能咬住这个 bug）。
2. 修到用例变绿。
3. 在 `tools/regress.py` 里给这条用例编号（`BUG-nn`），在第五节登记：症状、根因、用例名。
4. 五套全跑一遍（`run_tests.py`）。
5. 提交时 commit message 里带上 `BUG-nn`，方便日后 `git log` 反查。

## 四、「自动测不出来」的例外（要登记，不许默认豁免）

只有下面这些才允许不写用例，且必须在本节列出来，说明为什么：

| # | 内容 | 为什么测不了 |
| --- | --- | --- |
| E1 | 中文输入法抢占 WASD（原 bug #21，`SaveLoadState` 之外关掉 `start_text_input()`） | 取决于用户机器上装了什么 IME、什么时候激活；pygame 的 dummy 驱动下没有 IME 事件可造。已用「事件级兜底」的方式缓解（`keys.held` 每帧轮询），只能真人验。 |
| E2 | 手感类：拖滑块的速度曲线、连续拖放跟手程度、光标大小与热点是否"顺手" | 属于主观手感，没有可断言的量。能自动化的部分（档位数、0=暂停、比例表、热点坐标）已经进 BUG-16 与 `uitest`。 |
| E3 | 纯视觉审美：`hd/gen/ui/minus.png` 以前把竖线也画了、图标风格是否"好看" | 出图对不对是生成脚本的事（`tools/design_*.py` 有确定性输出）；「好不好看」只能人看。要防回归就固定脚本参数 + 保留 `shots/design/` 对照图，而不是断言像素。 |

其余一切——包括热区错位、按钮画的位置和点的地方不一致、颜色对调、朝向语义、
窗口长宽比、存档码解析、判定表写反——都属于**可自动判定**，必须有用例。

## 五、bug → 用例登记表

`BUG-nn` 是 `tools/regress.py` 里的编号（函数名 `bug_nn_*`）。
`SEL-*` / `UT-*` / `PT-*` 表示这条 bug 由 selftest / uitest / playtest 覆盖。
`OPT-nn` 是寻优包（`opt/`）的编号，用例在 `opt/tests.py`（函数名 `opt_nn_*`），
跟 `tools/regress.py` 的 `BUG-nn` 一个规矩：先红后绿、编号顺延、在这里登记。

### 5.1 交互与状态机（`PLAYTEST.md` 的 23 条 + README 版本表里的修复项）

| 编号 | 症状 / 根因 | 钉住它的用例 |
| --- | --- | --- |
| BUG-01 | 改完机器按 R，MALEVOLENCE 还用上一轮的恶意结果（`BuildState.enter` 没清 `app.malevo`） | `regress::bug_01_malevo_reset` |
| BUG-02 | 空盘按 R 的提示永不消失（只赋 `app.toast`、没给 `toast_timer`） | `regress::bug_02_empty_toast` |
| BUG-03 | 动画硬编码 300 tick 上限：长机器被误判"到不了"、死循环反而能一直等 | `regress::bug_03_timeout` |
| BUG-04 | 点垃圾桶再点格子崩 `TypeError: 'str' object is not callable`（`"garbage"` 当元件类调） | `regress::bug_04_garbage_tool` |
| BUG-05 | 空着手拖鼠标删不掉沿途元件（`MOUSEMOTION` 只处理了手持件） | `regress::bug_05_drag_delete` |
| BUG-06 | 盘面改到一半按 Esc 丢机器（只有点 Main Menu 才 `save_solution`） | `regress::bug_06_autosave` |
| BUG-07 | 成功页 (231,214) 一块看不见的死热区 | `regress::bug_07_success_dead_zone` |
| BUG-08 | 选中元件后空格翻不动 | `regress::bug_08_space_flip` |
| BUG-09 | 选中元件后 A/D 没反应（改的是手里待放件的朝向） | `regress::bug_09_wasd_abs` |
| BUG-10 | `hmirror` 语义错：朝上/朝下的带子也被翻；分支器该翻 `flip` 而不是转朝向 | `regress::bug_10_hmirror` |
| BUG-11 | 选中框误用 `selection_box.png`，元件被实心白盖住（改半透明灰罩） | `regress::bug_11_select_highlight`（像素断言） |
| BUG-12 | 手持件时 CW/CCW/Flip 三个按钮按不动（`rotate()` 只认 puller） | `regress::bug_12_held_buttons` |
| BUG-13 | 缺原版 WASDHint：第 1/2 关手持件时鼠标四周该浮出 A/W/D/S 键帽 | `regress::bug_13_wasd_hint`（像素比对） |
| BUG-14 | 键位吃大小写：Caps Lock / Shift 下 WASD 全废 | `regress::bug_14_uppercase` |
| BUG-15 | 失败页按钮画在 y=184、热区在 y=219，点哪儿都没用 | `regress::bug_15_failure_hotzone` |
| BUG-16 | 速度条做成 3 档、不能暂停（原版 37 档、最左 = 0 = 暂停） | `regress::bug_16_slider` |
| BUG-17 | Input 按钮做成了"粘机器码"，原版是自编输入沙盒 | `regress::bug_17_input_state` |
| BUG-18 | Save/Load 没界面、粘不了别人分享串、只认裸机器码 | `regress::bug_18_saveload` |
| BUG-19 | 主菜单没有"载入别人的串"入口 | `regress::bug_19_menu_load_entry` |
| BUG-20 | 隐藏关在打通 Engineers! 之前就出现在菜单上 | `regress::bug_20_bonus_visible` |
| BUG-21 | 主菜单关卡名与气泡字号各画各的（`menu_text_sizes()`） | `regress::bug_21_menu_text_size` |
| BUG-22 | 拉窗口留黑边、长宽比不锁（`fit_size` / `WM_SIZING`） | `regress::bug_22_window_aspect` |
| BUG-23 | 整组刚体旋转绕包围盒中心取整，奇偶不一致时各件挤成一团 | `regress::bug_23_rigid_rotate` |
| BUG-24 | 整组转完放不下时，位置退回去了、朝向没回去 | `regress::bug_24_rotate_revert` |
| BUG-25 | 整组拖放落不下时出现半截落盘 | `regress::bug_25_move_blocked` |
| BUG-26 | Ctrl 加减选（含拉框）完全没有 | `regress::bug_26_ctrl_select` |
| BUG-27 | 一笔拖放被记成好几步，undo 一次只退一格 | `regress::bug_27_undo_atomic` |
| BUG-28 | 失败页右栏"本该怎样"写反（`ACCEPT!`/`REJECT!` 颠倒） | `regress::bug_28_failure_right_label` |
| BUG-29 | 失败页留了个和返回键重复的 Retry，热区还错位 | `regress::bug_29_no_retry` |
| BUG-30 | 分支器 `_r` 版本只换色不换向、翻转没真的对调两条走向 | `regress::bug_30_puller_swap`（含端到端 ACCEPT/REJECT） |
| BUG-31 | `Androids!` 判定式对不上官方 AS3 | `regress::bug_31_android_judge`（0–10 长度全枚举对拍） |
| BUG-32 | 分享串 `code=c11:6f3;`（前面没有 `?`/`&`）被整串当机器码 | `regress::bug_32_share_string` |
| BUG-33 | 结尾信不管从书架还是刚通关进来都回主菜单 | `regress::bug_33_end_state` |

### 5.2 MALEVOLENCE 与引擎

| 编号 | 症状 / 根因 | 钉住它的用例 |
| --- | --- | --- |
| SEL-03 | 恶意引擎扫到空串崩：RC Cars `s[1:]+s[0]`、Milidogs `s[-1]`、Robomecha `s[-1]+s[:-1]` | `selftest::所有关卡 × MALEVOLENCE 全部测试串（含空串）判定不崩`、`selftest::31 关空盘面跑完 MALEVOLENCE 扫描不崩` |
| SEL-01 | 分支器翻转后红蓝走向必须对调（老断言过弱：两边都 REJECT 就当成通过） | `regress::bug_30_puller_swap` 为准；`selftest` 里那条保留作粗筛 |
| SEL-02 | 元件语义 14 项：传送带三格、断档、出轨、打点尾插、分支吃色/异色不消耗/空带直行、桥纵向/朝向编码 | `selftest`（`三根向下的传送带 → 接受` … `桥的朝向编码可逆`） |

### 5.3 界面与素材（`hd/README.md` 第八批 + 版本表里的修复型条目）

| 编号 | 症状 / 根因 | 钉住它的用例 |
| --- | --- | --- |
| UT-01 | 编辑器 Filter/Output 拨盘点了没反应（`commit_test()` 把 `updateTest(resetOutput)` 写在了别的分支、`tape=""` 不看当前页） | `uitest::拨盘能拨到 Output`、`拨盘不冲掉输入串`、`拨回 Filter 写成 x` |
| UT-02 | 编辑器黄/绿按钮对调（`"brgy"[i-1]` 顺序错） | `uitest::黄/绿按钮没对调` |
| UT-03 | 成功页热区错位、失败页缺返回键（v1.3.8） | `uitest::过关进入成功界面` + `regress::bug_07`、`bug_15` |
| UT-04 | 菜单连线父中心 `+10` → 连到格子边缘外 | `uitest::菜单进关卡列表` / 菜单渲染；连线几何无独立断言（可后续加强） |
| UT-05 | 存档码往返、官方格式解析、序列化 | `selftest::存档码往返`、`官方格式存档码可解析`、`uitest::序列化往返` |
| BUG-35 | 定稿元件停在 `shots/design/` 没进过 `hdpack`（游戏里仍是 1 倍放大） | `regress::bug_35_hdpack_components`（14 张的 f / 帧条尺寸 / 逻辑尺寸） |
| BUG-36 | 五个鼠标形象的切换时机（原版 `updateCursor` + `SelectTool`） | `regress::bug_36_cursor_states`（含 `game.draw()` 真把光标贴到鼠标点上） |
| BUG-37 | 光标热点必须落在实体像素上，手型热点在指尖 | `regress::bug_37_cursor_hotspots` |
| BUG-38 | 选择工具点不掉：默认就在选择态、再点还是它，盘面永远可点（原版 `SelectTool` 是可 deselect 的） | `regress::bug_38_select_toggle`（toggle 进出空手态、空手态点盘面不选不改、光标与提示、数字 2、悬停气泡仍在）+ `playtest::play_tool_toggle` |
| BUG-39 | 工具盘选择格跟别的格不是一个样子：激活态底板只有 1 像素黑框（别的格 2 像素），16x16 选中框图标用 `+2` 硬偏移、原图本身还偏左上 | `regress::bug_39_palette_boxes`（两张底板 8 倍进包、黑框等粗、图标居中且不贴边、两种状态下左右/上下边距相等） |
| BUG-40 | 从运行/输入/帮助/存档界面回到盘面，撤销栈被重置（`BuildState.__init__` 每次重建 `[board.dump()]`），刚摆的元件退不回去 | `regress::bug_40_undo_roundtrip`（放件后 2 步可撤；进出 `RunState`/`InputState` 栈深不变、能撤能重做；`game.open_level()` 之后重置成 1 条） |
| BUG-41 | 运行中吃掉/写出符号没有任何视觉反馈，玩家看不出这格动过；且初版光斑太淡、色不纯，看不见 | `regress::bug_41_symbol_sparks`（写入器出 `write`、分支器出 `eat`、颜色取符号色、`CELL_TIME` 后消失；`spark_scale` 断言「吃」1→0、「写」0→1；闪光色饱和度必须高于纸带符号色；像素计数断言中途整格都亮（≥190），收缩到无、扩张到满格） |
| BUG-42 | 闪光中心对着格子中心，没对准元件图里那个小圆圈——图是 15px 贴 16px 格子左上角（图心 7.5,7.5），且打点器转盘（330,256）、分支器枢纽（262,256）都不在图心 | `regress::bug_42_spark_anchor`（两类的锚点换算、四个朝向的旋转、白热芯质心落在锚点、撑满时不糊到隔壁格） |
| BUG-43 | 黄绿分支的两颗彩色箭头摆反了：黄符号从绿箭头出去、绿符号从黄箭头出去（引擎照抄原版 `Puller.as` 的 `fork -= 2`，颜色↔箭头全靠美术摆位；原版 `pull_gy_l.png` 是黄上绿下，我们做成了绿上黄下） | `regress::bug_43_puller_arrow_colors`（从 `hdpack` 素材上采样上下两箭头的墨色 → 断言 `pull_gy_l` 黄上绿下、`pull_rb_l` 蓝上红下；再对两对×翻转×四朝向共 16 组，要求机器人带着该颜色就从画着这颜色的箭头出去；反向确认非本对颜色走灰箭头） |
| BUG-44 | 存档里每关只存裸机器码，没有 `?lvl=n&code=`，从主菜单的 Load a level! 粘回去不知道该进哪关（只能落在第 1 关） | `regress::bug_44_save_share_strings`（存档值是分享串、落到磁盘也是、自定义关的裸码认得槽位、老档裸码读入后补齐、菜单粘串进对关并重建机器） |
| BUG-45 | 存档码框不像输入框：只有 60 高、字大、点一下就全选复制、只能在末尾加减字、超出框外看不见；Load 按钮位置孤立 | `regress::bug_45_edit_box`（高 120/字号 7/Load 与返回同高居右；点框只定位光标、任意位置插删、合法字符白名单、Ctrl+A/C/X/V、Shift 扩选、Home/End、溢出出滚动条且光标始终在框内、滚动条真的画出来）+ `playtest::play_save_load`（点框不全选、Ctrl+A+C、全选后粘贴替换、Load 按钮可点）；旧排版三条（开关位置/同横带/文字到按钮）随 OVERWRITE 拆除改写为一条「旧控件不许长回来」 |
| BUG-46 | 存档框里选不了剪贴板里更早的一条：Win+V 挑完什么也没进来（系统挑条目时发的是合成 Ctrl+V，lParam 只剩 1、扫描码位全 0，SDL 2.28 认不出就把这对键丢掉；SDL 2.30.3 才修，`libsdl-org/SDL#9613`） | `regress::bug_46_winv_paste`（合成键判定；`wm_paste` → 事件循环 → 落进焦点框；落地后清空不重复粘；框没焦点就丢；非存档界面静默丢弃；旧的内置历史接口不许长回来）+ `winv::真窗口`（PostMessage 复现整条链路）。v1.5.7 那套自记 12 条历史（`Ctrl+Shift+V`）已按用户要求拆除，旧用例随之删除 |
| BUG-47 | 编辑框没有 Ctrl+Z / Ctrl+Y，改错了只能手打回去 | `regress::bug_47_undo_redo`（连打三字合一步、撤销后能重做；粘贴单独一步、两步撤销回空、两次重做复原；连按三次 Backspace 合一步；界面里 Ctrl+Z/Y 与 Ctrl+Shift+Z 都管用；`set_text` 换内容后旧步数作废） |
| BUG-48 | 框里内容一滚，上边的行跑到框外、压在下面的提示文字上（缩放 >1 时文字排队到 `flush` 才画，排队没带裁剪矩形） | `regress::bug_48_text_clip`（单元级：同批排队文字里，压在裁剪区上方的像素不许出现、区内的照画；界面级：滚到半行时框上方那条边框外全是底色、框里仍有字） |
| BUG-49 | 接住 Win+V 之后框里还多一个字母 `v`（SDL 认不出那个键码却照样替它翻译出一枚 `WM_CHAR`，`v` 落在粘贴内容前面） | `regress::bug_49_winv_stray_char`（合成键接住后只吞紧跟的一枚字符、第二枚放行；来别的按键就作废；剪贴板空时不记内容；带扫描码的普通 V 键与普通字符都不归它管）+ `winv::真窗口`（框里内容与剪贴板整串逐字相等） |
| BUG-50 | 每关只存一条 solution：载入别人的码就把自己通了关的解顶掉，想留两台机器对比只能各自拷出去；同一台机器换个元件书写次序又是一条新串 | `regress::bug_50_solution_history`（新关无历史；跑通即存 ok；动盘面立刻多一条未通过、老的成功串下移；再改只替换那一条；布局没变不重复写；重复跑通老布局只提前不去重；串化次序不同算同一条且一律按标准次序存；退出时与老串相同则提前标成功、无相同则留着未通过；界面里改一格→回主菜单→再进关装的是这一版；空盘面不入历史；老存档一条串迁移成一条通过历史）+ `uitest::过关的这一版立刻存成最新并标成功` + `playtest::载入的码是最新一版、老解留在历史里` |
| BUG-52 | 存档叫 `save.json` 容易跟别的软件撞名、误读别人的进度；每关留几条历史写死在代码里（60）改不了，也不能说不限 | `regress::bug_52_save_file_only`（存档名 `Manufactoria-Save.json`、边上摆一份别人的 `save.json` 绝不读它且原文件不动、没有自己的存档就新建并写默认 60、`settings.max_history` 写 2 只留 2 条、写 0 不设上限（120 条全留）、写 100000 照用、负数/字符串回落 60） |
| BUG-53 | 关卡编辑器版面散（两个开关一高一低、描述框与测试列表不等高不同宽、名字框对不齐）；输入串五个按钮还是原版小圆片 | `regress::bug_53_editor_layout`（描述框与列表同 y/同高/同宽、两框不重叠、名字框宽 = 两框外边界、两开关同横线且各在自己框下方、五个转盘各自的彩色格位置与色值（蓝右上/红左上/黄左下/绿右下）、删除四格全灰、编辑器与 Input 界面共用同一套） |
| BUG-54 | 编辑器四个框四种边框、纸带写字头（85px 宽）压住边框、两组 `-`/`+` 隔 72px、拨盘贴着上面的框且说明文字离指示灯太远还互相压住、左下三键戳进 13×13 盘面的纸边、Input 界面挂着原版根本没有的暂停键 | `regress::bug_54_editor_polish`（四框边框/底色都是 `draw.field` 的色值、满 50 符号时写字头不压右边框与上边框、± 空当一致且在框下居中、三拨盘同横线且离开上面的框、`Binary` 与 `Filter` 文字不重叠且都在屏内、Accept 拨盘在纸带列里、Reset 紧贴速度条且三键不超过 95、Reset 回入口/不动速度/留剩余串、Run 仍是暂停）+ `playtest::InputState 的 Reset` + `uitest::编辑器按钮点击` |
| BUG-55 | 二进制关的 `binaryBox` 永远是空的（数字从没画）；编辑器的 Output+Filter 页右列框整个消失、Reject/Accept 开关悬在灰底上；开关两段说明文字隔了半个屏幕；五个符号按钮离框太远；Run/Input 的纸带框贴死窗口左上角、宽度跟下面三键对不齐 | `regress::bug_55_tape_panel_binary`（`binary_display` 空串 0 / `bbr`=6 / 符号表 10 / `bgyr`=`1:0:0` / 33 位接回高位得 `20` / 40 位收成 11 字带 `...`；Filter 页框的三条边仍在、开关中心正对框中线；三个开关的 `label_positions()` 间隙 = 一个空格、整串居中；五个按钮与框缝隙 ≤5px；Input 的框 (5,10) 宽 88、与 `back.x`/`reset.right` 对齐；(0,0) 是底色；binary 关底部 4 行数字框里有墨、非 binary 关没有；纸带圆点 9px/列距 10/行距 14/每行 5 个、编辑器五按钮顺序同 Input 且带 1–5 键帽、与框缝隙 ≤5px）+ `uitest::编辑器按钮点击（新坐标 230 + 1–5 键帽）` |
| BUG-56 | 数字框嵌在圆点框里、两框右边白留一大块、输入串只让 50 个、圆点行距太大、打印臂是 85x13 的马赛克图标还跟圆点对不齐、棋盘格子线是纯黑 | `regress::bug_56_tape_boxes`（数字框在下方同宽、中间只有一条分隔线且不是又套一层框；76 宽排 7 列且最后一列不挤滚动条；`push_symbol` 连塞 120 个不截断；四色转盘的四格包围盒中心与红点中心同一行、正好差一列；转盘蓝红黄绿四色都在；臂有本色与深底边两道、底下有淡影；`Board(5)` 的外框与格线都是 `GRID_LINE`、整条边线上没有一个纯黑像素） |
| BUG-57 | 相邻圆点左右还留着一大截缝、两个滚动条画出来了但滚不动、拨 Filter/Output 一拨就把 out 圆点串清掉、打印臂头还是马赛克转盘、底下压着一条傻直条阴影 | `regress::bug_57_tape_polish`（相邻红点中心距就是 `TAPE_GAP_X`=9；长串时两框都有可滚范围，滚轮在圆点区滚圆点、在数字区滚数字、滚到顶不越界；`MOUSEWHEEL` 事件真能滚到编辑器的纸带上；拨到 Filter 再拨回 Output 圆点串原样还在、离开 Output 页再回来也在、离开时是 Filter 态才清空并写 `x`；臂头中心是深色小孔、四瓣是彩的、上下沿都有一圈暗薄边；影子在圆的正下方也有，不是一条直条） |
| BUG-58 | 打印臂下方的暗线不够黑，跟底下的影子糊成一片；上下两条线都太粗；滚动条只认滚轮，鼠标拖着不走 | `regress::bug_58_arm_lines_and_drag`（臂上沿有高光、下沿有近黑线；两条在 3 倍屏上都只有 2px 高；暗线比影子至少黑 60；按住纸带滚动条往下拖偏移归 0（看最新的行）、往上拖 = 可滚行数（看最早的行）、松手后鼠标再动也不跟着走；点数字框滚动条轨道顶上直接跳到最早的行、再往下拖回 0） |
| BUG-59 | 关卡编辑器的名字框/描述框几乎没法编辑：点中间插不进字、只能往末尾加，名字框连光标都画在文字末尾；输入还能把字顶出框外 | `regress::bug_59_editor_fields`（点名框点哪光标落在哪（居中也准）、中间插字插在光标处、光标 x 按字宽算在光标处、按住拖出一段选区且 Backspace 只删那段；描述框容量 = 每行字数 × 能看的行数再压到 max_len，写满就不再收新字；装满一整框也一个白像素不出边框；描述框回车 = 换行、名字框回车 = 交卷并失焦） |
| BUG-60 | 编辑器的测试列表明明有滚动条和上下箭头却完全不能滚；测试最多 8 条（加不上、存出来的关卡串也解析不了第 9 条） | `regress::bug_60_test_list_scroll`（连加 11 次得到 12 条、列表自动滚到最后；老的 `scroll_rects` 上下箭头已拆；滚轮上下都滚得动；点轨道顶回第一条、按住滑块拖到底 = 滚到最后、松手后鼠标再动也不跟着走；画出来是深轨道 + 浅滑块，滚到底时最后一条在框里第一条在框外；12 条能序列化再解析回来） |
| BUG-61 | 三个地方三套滚动条：纸带面板一套、测试列表一套（宽度颜色都不同）、存档码框又是一套（4px 灰条 + 白框），风格和操作都对不上 | `regress::bug_61_scrollbar_style`（三处同宽 = `draw.BAR_W`；都贴框右 2px；画出来都是 `draw.BAR_TRACK` 深轨 + `draw.BAR_THUMB` 浅滑块；测试列表与存档码框都能按住滑块拖到底） |
| BUG-62 | 文字输入框滚动的时候文字不跑出去、光标却会跑出去：把光标那一行滚到框外，那根黑竖线还画在原地，压在框下面的说明文字上 | `regress::bug_62_caret_clip`（存档码框：光标在最后一行、却把视图滚回开头时，框外一个像素都不许变（底色 `0x306630`，跟黑光标分得开）；滚回光标处那根黑竖线照常画在框里；描述框超出一框内容的光标同样裁在框里） |
| BUG-63 | 存档 `solutions` 里各关次序乱（自定义关排最前、官方关倒着来）；自定义关删掉/同槽换关后，旧名字还留在 `solutions` 里，关卡列表里根本没这一关 | `regress::bug_63_save_level_order`（乱插一通后落盘，键的关卡编号严格递增且自定义关排在官方关之后；残渣 `Ghost Level` 被清掉；删掉槽 0 后它的 solution 内存与文件里都没了、槽 3 的历史不受影响；同槽换成另一关，旧关名也清掉；读一份带残渣的老存档，`load` 完就已经是干净且递增的） |
| BUG-64 | 界面上只显示关卡名，看不出是第几关（对着存档、编辑器核对时全靠猜） | `regress::bug_64_level_numbers`（`tag(0)` = `(lvl 1)`；`label` = 名字 + 编号；悬停气泡标题带 `(lvl 18)`；带编号的名字按 150px 量字号仍塞得进左栏；棋盘顶部标题带 `(lvl 2)`；自定义关编号接在官方关之后、成功页 `CUSTOM LEVEL:` 那行带 `(lvl 32)`） |
| BUG-65 | 多选后按 Q/E 整体刚性旋转，常常有些元件看着转的方向跟整组不一样：朝向按顺时针 +1，位置却按逆时针矩阵挪（`(u,v)→(v,-u)`），转完像被扭过一把（长条、方阵这种左右对称的形状看不出，L 形、歪形状立刻露馅） | `regress::bug_65_rotate_handedness`（摆一条 A→B→C 的链，顺时针转完 A 自己指向的下一格必须还是 B、B 指的必须是 C；三个件的朝向都 +1）。`playtest` 里「3x2 的 L / 5 件歪形状 / 两件斜对角」的刚体位移断言也跟着改成顺时针矩阵 |
| BUG-66 | 选区状态下按 undo/redo（按钮或 Ctrl+Z/Y）要先手动退出选择，弹「Finish selecting first!」；两个按钮在选区里还是灰的 | `regress::bug_66_undo_leaves_selection`（选区里 `can_undo()` 为真；`do_undo()` 不再提示、顺手清掉选区、盘面回到选区之前；redo 把整组转过的局面还回来；整组转完放不下时 undo 照样能退）。`playtest::play_undo_redo` 同步改写 |
| BUG-67 | 多选时按空格是每个元件各自原地翻转（`flip_selected` 逐个 hmirror），摆好的造型被拆散：朝左的还朝左、朝右的翻成朝左，相对走向全乱 | `regress::bug_67_flip_rigid`（带子+分支器三件整组镜像：位置按包围盒对折、y 不动；带子左↔右；分支器 `flip` 取反且朝左翻成朝右；镜像后 A 仍指向 B；放得下就落盘；镜像压到别的件时整组退回、`flip` 一起还原） |
| BUG-68 | 多选整组刚性转过之后，被选中的履带看着像没被选中：身上没有灰罩、只有 1px 边沿发灰（`draw_tiles` 的罩子画在它自己那批件之后，而离盘的整组是返回后才补画的，本体压住了罩子） | `regress::bug_68_carry_highlight_on_top`（同一格：没选中 vs 选中，画面必须不同；选中后转一整圈（朝向位置都回到原样、件仍在 `sel_carry` 里），那一格的像素必须和「选中但没转过」时逐字节相同） |
| BUG-69 | 卡通鼠标光标被界面文字压住：光标是每帧最后 `blit` 的，但部分文字在 `draw_tiles` 之后才排队落地，压在上面 | `regress::bug_69_cursor_over_text`（把光标停在文字矩形上，光标区域的像素必须等于「同位置无文字时的光标」） |
| BUG-70 | 多选拖动时整组影子时而跟手、时而完全不画（放手落点却是对的）：`draw()` 里「普通拖动」与「刚转过提在手上（`sel_carry`）」是两条分支，后者根本没看位移 `off`，两条的 `skip` 也不一致 | `regress::bug_70_drag_ghost`（① 普通多选拖到 (12,6)：落点画出整组、原位让位给影子；② Q/E 转过提在手上再拖：每个落点都画、原处不再画一份。像素参照取**同一格**的裸盘面，底板有色差不能跨格比） |
| BUG-71 | Ctrl 加减选只有「已经多选」之后才管用，单选 1 个时 Ctrl+单击/框选加不进去；`_down_select` 与 `_ctrl_select` 两套并行逻辑各算各的账 | `regress::bug_71_ctrl_gesture`（单选起手 Ctrl 单击加选 → 两选；Ctrl 单击已选反选掉；Ctrl 起手拖动/拉框只加减、从不搬件；Ctrl 点空格不改选区。`pygame.key.get_mods` 用 monkeypatch，finally 还原） |
| BUG-72 | 只能一个个右键删，选中整组没有统一的删除键 | `regress::bug_72_delete_selection`（Delete 一次删整组、undo 一步全回、空选区 Delete 不动盘面、整组转过提在手上且落地压件时 Delete = 直接丢弃不退回、undo 把那组还回来。用例开空盘必须 `open_level(g, 9, code="")`，否则会读上一步 `save_solution` 存下的解） |
| BUG-73 | 多选 Q/E 的旋转轴是包围盒左上角（再整体平移回去），看着像绕角转；包围盒宽高奇偶不同时还会把形状拉扯。改成绕**选区边框中心**转，中心落在格子边线中点上时挪半格（水平线 → 左移、竖直线 → 右移），保证结果仍是整格 | `regress::bug_73_rotate_pivot`（2x2 绕交叉点、3x3 绕中间格心、2x1 的半格落点钉死、连转两次 = 1/2 圈、四次全回、3 件 L 刚体换向） |
| BUG-74 | 翻转只有一把键（空格）、且只有水平一种；右侧也只有 CW/Flip/CCW 三个按钮。改成 H 水平 / V 竖直两把键，右侧四格一列（上两格转向、下两格镜像），竖直翻转图标 = 水平那张转 90° | `regress::bug_74_vertical_flip`（空格不再翻转、H 只动左右 / V 只动上下、手持件同样分轴、整组竖直镜像的位置与朝向、四格布局 56/80/104/128 且 undo/redo 未动、图标像素 = 水平图转 90°、点 V 按钮 = 整组镜像）。`playtest` 的键位与按钮坐标同步改写 |
| BUG-75 | 盘面上选好元件（或整组转过还提在手上）时按 Esc 直接退回关卡图，选区没了还得重新进关。改成 Esc 分两层：有选区只取消选区、留在棋盘，空手再按才退关卡 | `regress::esc_cancels_selection`（单选 Esc 留在棋盘且清空选区；提着手按 Esc 退回原位、朝向还原、不多记一步；无选区时 Esc 退到 MenuState）。`playtest` 原有 Esc 场景（无选区）不变 |
| E-ICON | `minus.png` 连竖线一起画、图标"好不好看" | 归入 E3（纯视觉审美，靠 `tools/design_*.py` 的参数与 `shots/design/` 对照图守） |

### 5.4 寻优包 `opt/`（`OPT-nn`，用例在 `opt/tests.py`）

这 17 条不是「历史 bug 登记」，是寻优包的设计不变量；其中 OPT-03/05/11/07 编号下记的是
开发中真踩到的坑，一并留在这里备查。

| 编号 | 钉的是什么 | 用例 |
| --- | --- | --- |
| OPT-01 | 段里「某个符号会往哪走」的推演必须跟引擎逐字一致（否则整张段图都是错的） | `opt_01_puller_routes_match_engine`（2 对色 × 8 朝向 × 5 种串，与 `engine` 对拍） |
| OPT-02 | 桥的上/下两层出口编码 | `opt_02_bridge_step_matches_engine`（8 朝向 × 4 种编码） |
| OPT-03 | 走到出口被误判成「踩空」：`_walk` 原先先查 `cells` 后查 dest | `opt_03_dest_is_not_dump` |
| OPT-04 | 放弃点（空格/出界）必须被 `reserved()` 保留、且不算可用空位 | `opt_04_dump_targets_and_reserved` |
| OPT-05 | `ascii_map()` 原先只吃元组形式的 dump，传 dict 直接 `KeyError: 2` | `opt_05_ascii_map_accepts_both_dump_shapes` |
| OPT-06 | 段必须在决策点/出口/放弃点处断开（三个口各起一条） | `opt_06_segments_split_at_branch` |
| OPT-07 | 旋转/反射算同一变体、长度或坑位或入口不同算不同变体；这条用例自己两次构造错（只换朝向不换坐标、忘了换入口）才暴露真问题 | `opt_07_canonical_under_d4` |
| OPT-08 | 「功能」只由写出的符号序列 + 终点类别决定，几何不进功能键 | `opt_08_function_key_ignores_geometry` |
| OPT-09 | S1 重布线能把绕远段直连，省下的格数要对 | `opt_09_reroute_shortens_detour`（7 格绕远 → 5 格直连，省 2） |
| OPT-10 | S1 重布线不许把别的支路的放弃点铺掉 | `opt_10_reroute_never_plugs_dump` |
| OPT-11 | S3 塌缩原先要求「两个口都是非空段」，几乎永不触发；改成零格踩空也算 | `opt_11_collapse_deletes_dead_branch` |
| OPT-12 | 支路格子被别的段共用时不许整段删 | `opt_12_collapse_keeps_shared_cells`（先断言前提 `_usage>=2`，再断言不提候选） |
| OPT-13 | S3b 折叠后走不到的死代码要一起删干净 | `opt_13_fold_deletes_unreachable_subtree` |
| OPT-14 | 全库 28 关：任何结构候选都不新增到放弃点上、不变大 | `opt_14_corpus_candidates_respect_reserved` |
| OPT-15 | `restructure()` 的账目与返回值（不改进时原样返回、统计字段齐全） | `opt_15_restructure_plumbing` |
| OPT-16 | 变体库里的口位必须是**相对**坐标：同一变体不同画法的装配图与口位逐字相同，且口位落在图内 | `opt_16_variant_ports_are_relative_and_stable` |
| OPT-17 | S1 只认 L 形，段被挤成阶梯且 L 全被挡时提不出候选；S4 窗口搜索要能补上，且重铺出的走线必须真走得通 | `opt_17_window_shortens_when_l_blocked`（先断言 L 候选为空，再断言窗口给出 11→9 格，最后顺着朝向走一遍验连通） |
| OPT-18 | 提案工具 `opt.propose` 的关卡序号必须是 0 起（与 inbox 的 `level_index` 同口径），判分只认引擎 | `opt_18_propose_uses_zero_based_index`（第一版把 lvl 11 当 Milidogs、实际打到 Soldiers，白查半天分支语义；现在同时钉「index 10 通关 8 件」与「index 11 不通关」） |
| OPT-19 | 时间口径：每走一格记 1 tick（对齐原版 Malevobot：`run_grid` 统一记、元件不再加记），n 格直道 = n tick | `opt_19_tick_accounting_is_one_per_cell`（原来按 2 tick/格 记，所有 time 纪录比原版大一倍、下界公式也歪成 2·dim-3；2026-12-16 修，`solutions/records.json` 110 条已用引擎重算） |
| OPT-20 | 信箱里有回信的关卡必须插队到队首（`priority.plan(force=[...])`），预算不低于一份基准；已出局（双证最优/没种子）的关仍叫不醒 | `opt_20_forced_levels_go_first`（此前提案要等随机轮转，低优先级关可能几小时才轮到，期间请求还被新一轮 offer 覆盖） |
| OPT-21 | 每轮开头的信箱扫描（`agent.pending_levels()`）能认出 outbox 里待消费的关，容忍缺字段/非数字脏数据且不重复 | `opt_21_agent_sweeps_outbox_for_pending_levels`（这条钉「写 outbox → 下轮扫到 → 插队消费」链路的第一环） |
| OPT-22 | 请求里必须带 `cost`：符号总数、现机 tick/符号、1 tick/符号 地板。tick/符号 ≤3 才算饱和，≥8 说明在反复重读 | `opt_22_cost_block_measures_tick_per_symbol`（只看 `bounds.time` 走廊下界会两头误判：输出/栈类显示差 20 倍的假乐观，结构算子 0 通关又被读成假饱和） |
| OPT-23 | 交给提案者的盘面图（`sandbox.render_ascii`）必须保留 8 向元件的翻转位：翻转写成大写（`p>` → `P>`） | `opt_23_ascii_keeps_branch_flip_bit`（原来一律 `facing % 4`，翻转全被抹平；AI 照图重建，分支左右出口反向，引擎报不通关却看着像算法错） |
| OPT-24 | 机制指纹里的端口方向必须和引擎一致：p 的 r→facing+3 / b→facing+1，q 的 g→facing+3 / y→facing+1，翻转位只对调两个色口 | `opt_24_topology_ports_match_engine`（方向表曾按「上右下左」写，引擎其实是 0=左 1=上 2=右 3=下，所有边走成放弃，全库机制数虚报成 29） |
| OPT-25 | 「机制相同」= 带端口语义的拓扑同构：线长/绕法不算差异，多一个分支节点算；镜像默认同机制，`mirror=False` 时算不同 | `opt_25_topology_ignores_geometry_but_keeps_ports`（判太细会把同一套逻辑的打磨版全当新机制，判太粗则把换过端口的机器当成同机制，上限完全不同） |
| OPT-26 | 打点器三条入边等价：同一条线从左侧或右侧进入写器，仍是同一机制 | `opt_26_topology_writer_in_ports_are_equivalent`（引擎 `Pusher.direct` 与来向无关，照几何建图会把入边当端口，误会成新机制） |
| OPT-27 | 机制库当种子：同机制代表剔除（`exclude` 传现纪录），异机制的按元件少优先；`register` 幂等且能补历史缺失的成绩 | `opt_27_topology_seeds_skip_same_mechanism`（这是「异机制解法即使不破纪录也保留」的落地环节，接在 `agent.py` 取种子处） |
| OPT-28 | 教训能改预算：某关最新经验判成 `algo_rewrite_needed` 时转 `ai_only`（权重 ×0.25、本轮只留 40 次评估），省下的评估转给还有抓手的关；有回信后恢复全预算；新经验能覆盖旧结论，全局通则不决定单关 | `opt_28_lessons_gate_priority_budget`（原来 `lessons` 只喂给 inbox 题面，搜索算子完全不读，教训对算力分配零影响） |
| OPT-29 | 策略 A/B/C：`op_caps` 按 `rounds.jsonl` 的历史命中率给算子额度（本关 20 试 0 成 → 结构重组直接 0 额度；冷启动照常跑）；冷宫判据（连续 10 轮零产出 + 斜率 ≤6）只停局部算子，有回信必被唤醒并恢复全预算；`_deep_target` 一轮只标一关且优先算法级 | `opt_29_op_caps_cold_deep`（原来四段流水写死 1/1/40/30，结构重组在 13×13 大关历史 0 命中仍每轮白烧 30 次评估；六关各写一份提案题面互相覆盖 `last_attempt`） |

### 5.4 已知的薄弱点（下一步补）

- `UT-04` 菜单连线只有"能渲染"，没有"父中心落在格子边上"的几何断言。
- `selftest` 里 `存档码往返` 用的还是 3 根带子的盘面，可以加一个含分支器/桥/打点器的往返。
- `bug_13_wasd_hint` 用的是"画与不画差异像素数"，够咬住"没画"，但不检查键帽位置是否贴对。

## 六、跑测试的典型输出

```
$ .\.venv\Scripts\python.exe tools\run_tests.py
...
  OK   selftest.py
  OK   uitest.py
  OK   regress.py
  OK   playtest.py
  OK   winv.py

全绿。
```

红了就单跑那一套看 `[FAIL]` 行；`regress.py` 的每行都带 `BUG-nn`，直接对第五节的表。
