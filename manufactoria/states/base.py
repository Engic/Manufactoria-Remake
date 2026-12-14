"""所有界面状态的基类，以及几个跨状态的判定小工具。"""



from .. import draw
from ..levels import BASIC, COLOR, FULL, PROTO, WRITING



class State:
    def __init__(self, app):
        self.app = app

    def enter(self):
        pass

    def handle(self, e):
        pass

    def update(self, dt):
        pass

    def draw(self, surf):
        pass

    def cursor_name(self):
        """要画哪个鼠标形象（见 cursors.SHEET）。默认是指向手。"""
        return "point"

    # 便捷：把按钮列表画出来并返回被点的按钮
    def draw_buttons(self, surf, mouse):
        hit = None
        for b in getattr(self, "buttons", []):
            b.draw(surf, mouse)
            if b.hit(mouse):
                hit = b
        return hit


# ---------------------------------------------------------------- 主菜单

# 左下说明区（x=5、y=165、宽 95、下沿 232）与悬停气泡共用的字号。
# 原版每关各自缩字号，同一关里名字大、正文小、气泡又是另一个尺寸，看着乱；
# 这里干脆全菜单统一：取"最长那段也整块放得下"的最大字号。


def _block_fits(s, x, y, width, max_y, size):
    """text_block_fit 的判定条件（抄一遍，好在不画的时候先试字号）。"""
    longest = max((draw.text_w(w, size) for para in s.split("\n") for w in para.split(" ")),
                  default=0)
    if longest > width:
        return False
    lines = draw.wrap(s, width, size)
    return y + len(lines) * (draw.line_h(size) + 1) <= max_y + 0.5


def tool_available(level, need):
    t = level.tools
    if need == PROTO:
        return True
    if need == BASIC:
        return t >= BASIC
    if need == WRITING:
        return t in (WRITING, FULL)
    if need == COLOR:
        return t in (COLOR, FULL)
    return t == FULL
