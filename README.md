# Manufactoria — Python / pygame Fan Remake

**中文** | [English](#english)

> 非官方粉丝复刻项目，与原作者及原版贡献者没有隶属关系，也不代表他们认可或背书。
> An unofficial fan remake. Not affiliated with, sponsored by, or endorsed by the original author or contributors.



***

## 中文

### 致谢与敬意

首先，向原版《Manufactoria》的作者 **Nicholas Feinberg（PleasingFungus）**，以及所有为原版游戏提供过代码、素材、音乐、测试、反馈和社区贡献的人们，致以最诚挚的感谢和敬意。

原版游戏是 2010 年发布的一款极其出色的解谜游戏。它的设计、幽默感、关卡文案和机器逻辑至今依然让人着迷。没有原作者公开的源码与素材，就没有这个 Python 复刻版。



* 原作 GitHub 仓库：[https://github.com/PleasingFungus/Manufactoria](https://github.com/PleasingFungus/Manufactoria)

* 原版游戏页面：[http://pleasingfungus.com/Manufactoria/](http://pleasingfungus.com/Manufactoria/)

### 为什么做这个复刻版

我当年非常喜欢原版游戏。多年以后，Flash 被整个业界抛弃了，连模拟器都越来越难找，前阵子我想重温一下，结果发现已经没办法顺利玩到了。

我一度想过自己手工复刻，但估算了一下工作量实在太大，只能作罢。最近 AI 编程变得相当靠谱，于是我借助免费的豆包（Doubao），把原版游戏复刻成了 Python 版本（最初的 v1.0.0）。做出能跑的版本之后，我又觉得原版的像素风如今看起来有些简陋，于是让豆包生成了一整套高清图标、音乐和音效，同时也对操作、功能、编辑器和界面做了不少改进，一直迭代到现在。

### 如何运行

* **Python 源码运行**：安装 Python 3 和 pygame，然后在项目根目录执行：

  ```bash
  python -m pip install pygame
  python impl/python/main.py
  ```

* **Windows 快速启动**：直接双击项目根目录的 `run.cmd`（会自动优先使用 `.venv` 中的 Python）。

* **Windows 独立可执行文件（RAR 压缩包）**：直接从 [Releases](https://github.com/Engic/Manufactoria-Remake/releases) 下载：

  * [v1.0.0 — 原版复刻（不完整）](https://github.com/Engic/Manufactoria-Remake/releases/download/v1.0.0/Manufactoria-v1.0.0-Windows.rar)
  * [v2.0.15 — 最新版](https://github.com/Engic/Manufactoria-Remake/releases/download/v2.0.15/Manufactoria-v2.0.15-Windows.rar)

  本地构建文件位于 `dist/Manufactoria.exe`。

* **macOS 独立版（RAR 压缩包）**：直接从 [Releases](https://github.com/Engic/Manufactoria-Remake/releases) 下载：

  * [v1.0.0 — 原版复刻（不完整）](https://github.com/Engic/Manufactoria-Remake/releases/download/v1.0.0/Manufactoria-v1.0.0-macOS.rar)
  * [v2.0.15 — 最新版](https://github.com/Engic/Manufactoria-Remake/releases/download/v2.0.15/Manufactoria-v2.0.15-macOS.rar)

  解压后按芯片选择对应架构的 DMG（文件名含 `arm64` 的用于 Apple Silicon，含 `x64` 的用于 Intel），打开 DMG 将 `Manufactoria.app` 拖入 Applications。应用为 ad-hoc 签名、未经 Apple 公证，首次打开若提示“已损坏”或无法验证开发者，请在终端执行 `xattr -cr /Applications/Manufactoria.app` 后再打开（或右键选择“打开”）。

详细的开发、移植与素材说明见 [DEVELOPMENT.md](DEVELOPMENT.md)（中文）。

玩法与元件规则速查见 [HOW_TO_PLAY.md](HOW_TO_PLAY.md)（中文 / 英文双语）。

### 这个版本有什么



* 完整移植原版 **31 个关卡**（28 个主线关卡 + 3 个隐藏关卡），并保留原版的判定规则、世界观文案和自定义关卡功能。

* 逐条对照官方 ActionScript 源码实现引擎：pusher、puller、桥、源、终点、二进制读写、MALEVOLENCE 恶意引擎等。

* 重绘了整套高清界面图标、机器人图标和元件素材，画面比原版更精细。

* 全新制作了 **24 条音效** 和 **8 首严格无缝循环的 BGM**；主界面提供 BGM / 音效开关和 10 档 BGM 音量阶梯。

* 改进了游戏操作与编辑器：撤销 / 重做、多选、整组旋转与翻转、拖动删除、批量移动等。

* Windows 独立可执行文件与 macOS 版（arm64 / x64）均可从 [Releases](https://github.com/Engic/Manufactoria-Remake/releases) 下载；源码也做了跨平台适配，可在 macOS / Linux 上运行 Python 版本。

* 当前版本：**v2.0.15**。

### 素材与音效来源



* **原版代码、关卡数据、原始字体与原始素材**：来自原作者公开的 GitHub 仓库 [https://github.com/PleasingFungus/Manufactoria](https://github.com/PleasingFungus/Manufactoria)，遵循 MIT 许可证。原版版权归 Nicholas Feinberg 所有，详见 [LICENSE](LICENSE)。

* **重绘的高清素材，以及全新的音乐和音效**：并非原版素材，也不是原作者制作。它们由我提出需求、风格方向和筛选标准，豆包（Doubao）生成候选，最后再由我逐一试听、预览并拍板选定。

* **本项目的 Python 代码、改进内容和重新生成的素材**：同样以 MIT 许可证发布。

### 免责声明

本项目是个人出于对原版游戏的喜爱而制作的**非官方粉丝复刻**，不代表原作者 Nicholas Feinberg（PleasingFungus）的认可或背书。原版游戏及其相关名称、设定与原始素材的权利归原作者所有。请不要将本项目与原作者的商业续作 **Manufactoria 2022** 混淆，也不要利用本项目暗示原作者对它的认可。

### 许可证

MIT License。原版版权声明为 `Copyright 2010 Nicholas Feinberg`，完整条款见 [LICENSE](LICENSE)。



***

## English

### Thanks and Respect

First, my deepest thanks and respect go to **Nicholas Feinberg (PleasingFungus)**, the creator of the original *Manufactoria*, and to everyone who contributed code, art, music, testing, feedback, and community support to the original game.

The original game, released in 2010, is a brilliant puzzle game. Its design, humor, level writing, and machine logic are still fascinating today. This Python remake would not exist without the source code and assets the original author made publicly available.



* Original source repository: [https://github.com/PleasingFungus/Manufactoria](https://github.com/PleasingFungus/Manufactoria)

* Original game page: [http://pleasingfungus.com/Manufactoria/](http://pleasingfungus.com/Manufactoria/)

### Why This Remake Exists

I loved the original game back in the day. Years later, Flash was abandoned by the industry, and even emulators became hard to find. When I recently wanted to revisit the game, I found that I could no longer play it easily.

I once considered remaking it by hand, but the workload was far too large, so I gave up on that idea. Recently, AI-assisted programming became reliable enough that I was able to use the free Doubao AI to recreate the original game in Python (the initial v1.0.0). After getting a playable version, I felt the original pixel-art style looked a bit plain by today's standards, so I had Doubao generate a full set of HD icons, music, and sound effects. I also made many improvements to controls, features, editor, and interface, and kept iterating to the version you see today.

### How to Run

* **Run from Python source**: install Python 3 and pygame, then run from the project root:

  ```bash
  python -m pip install pygame
  python impl/python/main.py
  ```

* **Windows quick start**: double-click `run.cmd` in the project root (it automatically prefers the Python in `.venv` when available).

* **Windows standalone executable (RAR archive)**: download directly from [Releases](https://github.com/Engic/Manufactoria-Remake/releases):

  * [v1.0.0 — original remake (incomplete)](https://github.com/Engic/Manufactoria-Remake/releases/download/v1.0.0/Manufactoria-v1.0.0-Windows.rar)
  * [v2.0.15 — latest version](https://github.com/Engic/Manufactoria-Remake/releases/download/v2.0.15/Manufactoria-v2.0.15-Windows.rar)

  The local build is located at `dist/Manufactoria.exe`.

* **macOS standalone version (RAR archive)**: download directly from [Releases](https://github.com/Engic/Manufactoria-Remake/releases):

  * [v1.0.0 — original remake (incomplete)](https://github.com/Engic/Manufactoria-Remake/releases/download/v1.0.0/Manufactoria-v1.0.0-macOS.rar)
  * [v2.0.15 — latest version](https://github.com/Engic/Manufactoria-Remake/releases/download/v2.0.15/Manufactoria-v2.0.15-macOS.rar)

  Extract the archive and choose the DMG for your chip (`arm64` for Apple Silicon, `x64` for Intel), open the DMG, and drag `Manufactoria.app` into Applications. The app is ad-hoc signed and not notarized by Apple; if macOS says it is damaged or cannot verify the developer on first launch, run `xattr -cr /Applications/Manufactoria.app` in Terminal and open it again (or right-click and choose “Open”).

For detailed development, porting, and asset notes, see [DEVELOPMENT.md](DEVELOPMENT.md) (in Chinese).

For a quick reference on the rules and components, see [HOW_TO_PLAY.md](HOW_TO_PLAY.md) (Chinese / English).

### What This Version Includes



* All **31 original levels** (28 main levels + 3 secret levels), preserving the original rules, story text, and custom level support.

* An engine implemented line by line against the official ActionScript source: pushers, pullers, bridges, sources, exits, binary reading/writing, the MALEVOLENCE engine, and more.

* A redrawn set of HD interface icons, robot icons, and component assets, giving the game a cleaner look than the original.

* **24 new sound effects** and **8 strictly seamless looping BGM tracks**; the main menu includes BGM / SFX toggles and a 10-step BGM volume control.

* Improved controls and editor: undo/redo, multi-selection, group rotate/flip, drag deletion, batch movement, and more.

* Standalone Windows and macOS (arm64 / x64) builds are available from [Releases](https://github.com/Engic/Manufactoria-Remake/releases); the source code is also cross-platform-ready and can run as a Python version on macOS / Linux.

* Current version: **v2.0.15**.

### Asset and Audio Credits



* **Original code, level data, original fonts, and original assets**: from the author's public GitHub repository [https://github.com/PleasingFungus/Manufactoria](https://github.com/PleasingFungus/Manufactoria), under the MIT License. Original copyright belongs to Nicholas Feinberg; see [LICENSE](LICENSE).

* **Redrawn HD assets and all new music and sound effects**: these are not original game assets and were not made by the original author. I defined the requirements, style direction, and selection criteria; Doubao generated candidates; and I personally reviewed, listened to, and made the final selections.

* **This project's Python code, improvements, and newly generated assets**: also released under the MIT License.

### Disclaimer

This is an **unofficial fan remake** made out of love for the original game. It is not affiliated with, sponsored by, or endorsed by Nicholas Feinberg (PleasingFungus). The original game, its name, setting, and original assets remain the property of their respective owner. Please do not confuse this project with the author's commercial sequel **Manufactoria 2022**, and do not use this project to imply that the original author endorses it.

### License

MIT License. The original copyright notice is `Copyright 2010 Nicholas Feinberg`; see [LICENSE](LICENSE) for the full text.