"""项目里的目录位置，只在这里算一次。

两种运行方式，一套规则：

- **源码运行**：`impl/python/manufactoria/` 是包，仓库根要往上三层；
- **打包运行**：PyInstaller 单文件把东西解到 `sys._MEIPASS`，按同一个相对布局
  （`core/...`）放在那里，所以两种模式的差异只在「根在哪」。

为什么单独一个模块：搬迁（`assets/` → `core/assets/`、`hdpack/` → `core/pack/`）
时只需要改这一处，不用在 `assets.py`、`levels/__init__.py`、工具脚本里各改一遍。
"""

import os
import sys


def root():
    """仓库根（源码）或解包根（exe）。"""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    # 本文件在 impl/python/manufactoria/paths.py
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(os.path.dirname(os.path.dirname(here)))


def core(*parts):
    """`core/` 下的路径。"""
    return os.path.join(root(), "core", *parts)


def impl(*parts):
    """`impl/` 下的路径。"""
    return os.path.join(root(), "impl", *parts)


def assets_dir():
    """原版素材目录（只读）。"""
    return core("assets")


def pack_dir():
    """高清素材包目录（由 `tools/hd_build.py` 生成）。"""
    return core("pack")


def levels_dir():
    """关卡数据目录（事实来源）。"""
    return core("data", "levels")


def strings_file():
    """界面与关卡文案表。"""
    return core("data", "strings", "en.json")


def layout_file():
    """六屏骨架。"""
    return core("data", "layout.json")
