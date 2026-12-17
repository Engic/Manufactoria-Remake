"""跨平台的窗口消息常量与纯 Python 辅助（不依赖任何操作系统 API）。

这些常量和判定/几何函数原先放在 `win32.py` 里，但它们本身只是整数和纯计算，
游戏逻辑（`game.py`、回归测试）随时都要引用。抽到这里以后，非 Windows 平台
不必导入任何 Win32 专属模块也能拿到同一套语义：

- `WM_*` / `VK_*` / `WMSZ`：窗口消息常量（只在 Windows 上真正收到，别处当普通数据用）
- `is_winv_paste_key()` / `WinVPasteTap`：Win+V 合成键判定与状态机（纯状态逻辑）
- `fit_aspect_rect()`：按拖动边把窗口矩形夹成 4:3 的几何计算
"""

WM_SIZING = 0x0214
WMSZ = {"left": 1, "right": 2, "top": 3, "topleft": 4, "topright": 5,
        "bottom": 6, "bottomleft": 7, "bottomright": 8}

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
VK_CONTROL = 0x11
VK_V = 0x56
WM_CHAR = 0x0102


def is_winv_paste_key(msg, wparam, lparam):
    """这条窗口消息是不是 Win+V 合成的那个 V 键（按下或抬起）。

    按下的 lParam 是 1；抬起的是 0xC0000001。两种都得认，不然 SDL 会拿这半个键
    自己去翻译出个 'v' 字符钉在框里。
    """
    if msg not in (WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP):
        return False
    if int(lparam) not in (1, 0xC0000001):     # 正常按键的 lParam 带扫描码
        return False
    return int(wparam) == VK_V


class WinVPasteTap:
    """窗口过程里认 Win+V 的那个小状态机。

    认出合成键：当场读剪贴板（系统随后就换回去了，晚一步就是旧内容），记进
    `pending` 等事件循环落地；同时把这一对键连同它翻译出来的那个 WM_CHAR 一起
    吞掉——SDL 认不出键码会丢掉 KEYDOWN，却照样把键翻译成 'v' 字符送进输入框。
    吞字符只吞紧跟的一枚，来下一个真按键就作废，免得误吞用户后来敲的字。
    """

    def __init__(self, read_clipboard):
        self.read_clipboard = read_clipboard
        self.pending = None
        self.eat_char = False

    def feed(self, msg, wparam, lparam):
        """喂一条窗口消息；返回 True 表示这条不用再给 SDL/DefWindowProc。"""
        if is_winv_paste_key(msg, wparam, lparam):
            if msg in (WM_KEYDOWN, WM_SYSKEYDOWN):
                try:
                    got = self.read_clipboard()
                except Exception:               # noqa: BLE001
                    got = ""
                if got:
                    self.pending = got
                    self.eat_char = True
            return True
        if msg == WM_CHAR and self.eat_char:
            self.eat_char = False               # 只吞这一枚
            return True
        if msg in (WM_KEYDOWN, WM_SYSKEYDOWN, WM_SYSKEYUP):
            self.eat_char = False               # 来了别的按键，作废
        return False

    def take(self):
        got, self.pending = self.pending, None
        return got


def fit_aspect_rect(edge, box, nonclient=(0, 0), logical=(320, 240)):
    """把候选窗口矩形（left, top, right, bottom）改成客户区 4:3。

    edge 用 WMSZ 的数值；nonclient 是窗口比客户区多出来的宽/高（边框+标题栏）；
    logical 是客户区的逻辑尺寸。返回改好的矩形；按拖哪条边决定固定哪条边，
    所以拖起来手感是连续的。
    """
    left, top, right, bottom = box
    bw, bh = nonclient
    w0, h0 = logical
    cw = max(8, (right - left) - bw)
    ch = max(8, (bottom - top) - bh)

    def ch_of(w):
        return max(8, int(round(w * h0 / float(w0))))

    def cw_of(h):
        return max(8, int(round(h * w0 / float(h0))))

    if edge in (WMSZ["left"], WMSZ["right"]):
        ch = ch_of(cw)
    elif edge in (WMSZ["top"], WMSZ["bottom"]):
        cw = cw_of(ch)
    else:                                   # 四个角：以宽度为准
        ch = ch_of(cw)

    if edge in (WMSZ["left"], WMSZ["topleft"], WMSZ["bottomleft"]):
        left = right - (cw + bw)            # 左边界在动，右边界不动
    else:
        right = left + cw + bw
    if edge in (WMSZ["top"], WMSZ["topleft"], WMSZ["topright"]):
        top = bottom - (ch + bh)            # 上边界在动，下边界不动
    else:
        bottom = top + ch + bh
    return (left, top, right, bottom)