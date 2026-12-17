"""原版素材加载。

素材全部来自官方仓库 https://github.com/PleasingFungus/Manufactoria （MIT 许可，
ActionScript 3 源码 + png/ttf/mp3），原样放在 assets/ 下，不做任何重绘。
"""

import os
import sys

import pygame

from . import paths


# 目录位置统一由 paths 算（源码 / 打包两种模式一套规则）
ROOT = paths.root()
ASSET_DIR = paths.assets_dir()                  # core/assets：原版素材，只读
HD_DIR = paths.pack_dir()                       # core/pack：tools/hd_build.py 生成
HD_MANIFEST = os.path.join(HD_DIR, "manifest.json")


SAVE_NAME = "Manufactoria-Save.json"      # 发布后别跟别的软件的 save.json 撞名


def save_path():
    """可写的存档位置：源码运行时在项目根；打包后 Windows 优先放在可执行文件旁边
    （绿色版），旁边写不了（比如装在 Program Files）就退回 `%APPDATA%\\Manufactoria`。
    macOS 打包后固定用 `~/Library/Application Support/Manufactoria`：`.app` 里的
    `Contents/MacOS` 虽然可写，但往代码签名过的地方写存档会把 .app 签坏，下次启动
    系统会报“已损坏”。最后兜底 `~/Manufactoria`。"""
    override = os.environ.get("MANUFACTORIA_SAVE_PATH")
    if override:
        return override
    if not getattr(sys, "frozen", False):
        return os.path.join(ROOT, SAVE_NAME)
    candidates = []
    if sys.platform == "darwin":
        candidates.append(os.path.join(os.path.expanduser("~"), "Library",
                                       "Application Support", "Manufactoria"))
    else:
        candidates.append(os.path.dirname(sys.executable))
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
            return os.path.join(d, SAVE_NAME)
        except OSError:
            continue
    return os.path.join(os.path.expanduser("~"), "Manufactoria", SAVE_NAME)

_img_cache = {}
_font_cache = {}

# 定宽字体优先，直接按文件路径取——不走 pygame 的系统字体枚举
# （那条路 Windows 上要靠注册表，打包/受限环境里会直接抛异常）。
# 首选 Consolas Bold：字形比 Courier New 干净，和 hdpack 里重画素材上的字一致。
_FONT_FILES = ("consolab.ttf", "consola.ttf", "courbd.ttf", "cour.ttf",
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


class Art:
    """一张图：高清像素 + 逻辑尺寸。

    原版游戏是 320x240，所有坐标/尺寸都按 1 倍算；高清素材是同一个画面的
    4 倍（或 8 倍、AI 重绘的别的倍数）。这里把两者绑在一起：
    `surf` 是真实的高清像素，`f` 是倍率，`w/h` 是 320 空间里的逻辑尺寸。
    布局代码继续用 get_width() 这类拿逻辑尺寸，真正缩放在 ui.Canvas 里做。
    """

    __slots__ = ("surf", "f", "w", "h")

    def __init__(self, surf, f=1.0, size=None):
        self.surf = surf
        self.f = float(f)
        self.w, self.h = size if size else surf.get_size()

    # ---- 逻辑尺寸接口（和 pygame.Surface 对齐，布局代码不用改）----
    def get_width(self):
        return self.w

    def get_height(self):
        return self.h

    def get_size(self):
        return (self.w, self.h)

    def get_rect(self, **kw):
        r = pygame.Rect(0, 0, self.w, self.h)
        for k, v in kw.items():
            setattr(r, k, v)
        return r

    # ---- 变换 ----
    def subsurface(self, rect):
        r = pygame.Rect(rect)
        box = (int(round(r.x * self.f)), int(round(r.y * self.f)),
               max(1, int(round(r.w * self.f))), max(1, int(round(r.h * self.f))))
        return Art(self.surf.subsurface(box), self.f, (r.w, r.h))

    def copy(self):
        return Art(self.surf.copy(), self.f, (self.w, self.h))

    def set_alpha(self, a, flags=0):
        self.surf.set_alpha(a, flags)

    def get_alpha(self):
        return self.surf.get_alpha()

    def fill(self, color, rect=None, special_flags=0):
        """只用来给整张图乘色（光晕衰减、染色），不动逻辑尺寸。"""
        self.surf.fill(color, None, special_flags)

    def rotate(self, deg):
        """按 pygame 的角度语义旋转（逆时针为正）；90 的整数倍是精确旋转。"""
        d = deg % 360
        if d == 0:
            return self
        s = pygame.transform.rotate(self.surf, d)
        size = (self.h, self.w) if d in (90, 270) else (self.w, self.h)
        return Art(s, self.f, size)

    def scaled(self, w, h, smooth=True):
        """按屏幕像素直接重采样一份（旋转动画那种一次性的用）。"""
        fn = pygame.transform.smoothscale if smooth else pygame.transform.scale
        return Art(fn(self.surf, (max(1, int(w)), max(1, int(h)))), 1.0, (w, h))


def _load_manifest():
    try:
        with open(HD_MANIFEST, "r", encoding="utf-8") as fh:
            import json
            return json.load(fh)
    except (OSError, ValueError):
        return {}


_hd = _load_manifest()


def hd_rel(rel):
    """素材相对路径 -> hdpack 里的相对路径（Windows 分隔符也认）。"""
    return rel.replace("\\", "/")


def image(rel):
    """按相对 assets/ 的路径取图，有高清版就用高清版，缓存 Art。"""
    if rel in _img_cache:
        return _img_cache[rel]
    key = hd_rel(rel)
    info = _hd.get(key)
    if info:
        f, w, h = info
        img = pygame.image.load(os.path.join(HD_DIR, rel)).convert_alpha()
        art = Art(img, f, (w, h))
    else:
        img = pygame.image.load(path(rel)).convert_alpha()
        art = Art(img, 1.0, img.get_size())
    _img_cache[rel] = art
    return art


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
