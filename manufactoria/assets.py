"""原版素材加载。

素材全部来自官方仓库 https://github.com/PleasingFungus/Manufactoria （MIT 许可，
ActionScript 3 源码 + png/ttf/mp3），原样放在 assets/ 下，不做任何重绘。
"""

import os
import sys

import pygame


def _base():
    """素材根目录。

    源码运行时是项目根；PyInstaller 打成单文件 exe 后，素材被解包到临时目录，
    路径在 sys._MEIPASS（只读）。
    """
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


ROOT = _base()
ASSET_DIR = os.path.join(ROOT, "assets")


def save_path():
    """可写的存档位置：源码运行时在项目根；exe 优先放在 exe 旁边（绿色版），
    旁边写不了（比如装在 Program Files）就退回 %APPDATA%\\Manufactoria。"""
    if not getattr(sys, "frozen", False):
        return os.path.join(ROOT, "save.json")
    candidates = [os.path.dirname(sys.executable)]
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(os.path.join(appdata, "Manufactoria"))
    for d in candidates:
        try:
            os.makedirs(d, exist_ok=True)
            probe = os.path.join(d, ".write-test")
            with open(probe, "w") as f:
                f.write("1")
            os.remove(probe)
            return os.path.join(d, "save.json")
        except OSError:
            continue
    return os.path.join(os.path.expanduser("~"), "Manufactoria", "save.json")

_img_cache = {}
_font_cache = {}

# 定宽字体优先，直接按文件路径取——不走 pygame 的系统字体枚举
# （那条路 Windows 上要靠注册表，打包/受限环境里会直接抛异常）。
# Courier New 从 Win98 起就是系统自带，courbd.ttf 一定能找到。
_FONT_FILES = ("courbd.ttf", "cour.ttf", "consolab.ttf", "consola.ttf",
               "lucon.ttf", "DejaVuSansMono-Bold.ttf", "DejaVuSansMono.ttf")


def _mono_file():
    roots = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
             "/usr/share/fonts/truetype/dejavu",
             "/Library/Fonts", "/System/Library/Fonts"]
    for root in roots:
        for name in _FONT_FILES:
            p = os.path.join(root, name)
            if os.path.exists(p):
                return p
    return None


def _monospace(size, italic=False):
    """定宽字体 + 强制粗体。找不到系统等宽字体就用打包的 UglyQua 兜底。"""
    p = _mono_file()
    f = pygame.font.Font(p, size) if p else pygame.font.Font(
        os.path.join(ASSET_DIR, "UglyQua.ttf"), size)
    f.set_bold(True)
    f.set_italic(bool(italic))
    return f

# 原版 FlxText 默认字号 8，但 Flash 的字体光栅器比 pygame 细腻；8 号在 pygame 下
# 笔画会糊在一起（"Parts" 会看成 "Pans"），这里统一提到 9，标题仍用 16。
DEFAULT_SIZE = 9


def path(*parts):
    return os.path.join(ASSET_DIR, *parts)


def image(rel):
    """按相对 assets/ 的路径取图，自动 convert_alpha 并缓存。"""
    if rel in _img_cache:
        return _img_cache[rel]
    img = pygame.image.load(path(rel)).convert_alpha()
    _img_cache[rel] = img
    return img


def font(size=DEFAULT_SIZE, italic=False):
    key = (size, italic)
    if key not in _font_cache:
        _font_cache[key] = _monospace(size, italic)
    return _font_cache[key]


def tile_image(name):
    return image(os.path.join("Components", name))


def robot_image(index):
    """关卡 Robot.ROBOTS 顺序对应的 15x15 机器人图标。"""
    from .levels import LEVELS

    return image(os.path.join("Robots", LEVELS[index].robot + ".png"))


def ui(name):
    return image(os.path.join("UI", name))


def bg(name):
    return image(os.path.join("Backgrounds", name))


def robot_icon(robot):
    return image(os.path.join("Robots", robot + ".png"))
