"""鼠标形象：原版 `BuildState.as` / `SelectTool.as` 那五个光标。

原版是 Flash 的 `FlxG.mouse.load(图, offX, offY)`；这里改成自己画：
系统光标藏掉，每帧把当前光标图按屏幕倍率贴到鼠标点上，热点按图里的指尖 /
中心算。素材走 assets.image()，所以 hdpack 里那张高清版自动生效。

五个状态与原版一一对应（`BuildState.cursors` + `SelectTool`）：

    point   指向（用户线稿「指示」）—— 原版是无图的系统箭头
    clench  抓握（用户线稿「抓握」）—— SUPER_CLENCHED，拿件 / 拖动中
    x       不可放置 x.png          —— 格子上已有元件
    select  选区准星 select_cursor  —— 选择工具
    move    整组移动 move_sprite    —— 鼠标落在已有选框上
"""

import pygame

from . import assets

# 名字 -> (素材相对 UI/ 的路径, 逻辑边长, 热点模式)
SHEET = {
    "point": ("open_hand.png", 12, "tip"),
    "clench": ("clenched_hand.png", 12, "tip"),
    "x": ("x.png", 11, "center"),
    "select": ("select_cursor.png", 16, "center"),
    "move": ("move_sprite.png", 16, "center"),
}

_cache = {}


def _tip(surf):
    """最上面那一排不透明像素的中心（指尖 / 指节），返回归一化坐标。"""
    w, h = surf.get_size()
    for y in range(h):
        xs = [x for x in range(w) if surf.get_at((x, y))[3] > 40]
        if xs:
            return ((sum(xs) / float(len(xs)) + 0.5) / w, (y + 0.5) / h)
    return (0.5, 0.5)


def _prep(name, k):
    key = (name, round(k, 4))
    if key in _cache:
        return _cache[key]
    rel, size, mode = SHEET[name]
    src = assets.image("UI/" + rel).surf
    rect = src.get_bounding_rect(min_alpha=8)      # 去掉留白，图才够大
    content = src.subsurface(rect).copy()
    box = max(1, int(round(size * k)))
    w, h = content.get_size()
    s = box / float(max(w, h))
    nw, nh = max(1, int(round(w * s))), max(1, int(round(h * s)))
    img = pygame.transform.smoothscale(content, (nw, nh))
    if mode == "tip":
        fx, fy = _tip(content)
        hx, hy = fx * nw, fy * nh
    else:
        hx, hy = nw / 2.0, nh / 2.0
    _cache[key] = (img, hx, hy)
    return _cache[key]


def forget():
    """换窗口倍率后清缓存（ui.canvas.SCALE 变了，图要重缩）。"""
    _cache.clear()


def draw(canvas, name, pos):
    if name not in SHEET:
        name = "point"
    img, hx, hy = _prep(name, canvas.k)
    canvas.surf.blit(img, (int(round(pos[0] * canvas.k - hx)),
                           int(round(pos[1] * canvas.k - hy))))


def hide_system():
    try:
        pygame.mouse.set_visible(False)
    except pygame.error:
        pass
