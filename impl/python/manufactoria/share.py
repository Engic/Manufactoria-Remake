"""分享串：`?lvl=3&code=c12:6f3;`（自定义关再带 `&ctm=名字;描述;…`）。

原版 SaveLoadState 的输入框里就是浏览器地址栏那种串，`lvl` 是 1 起的关卡号
（`lvl=(FlxG.level+1)`）。存档里每关也存同一形状的串——这样从菜单的
"Load a level!" 里粘回去才知道该进哪一关；只存裸机器码的话只能落在第 1 关。

本模块是叶子模块（只依赖 re），`states` / `save` / `game` 都可以引用，不会成环。
"""

import re

LEVEL_ARG = re.compile(r"[?&]lvl=(-?\d+)")
# 原版是 input.lastIndexOf("code") 起截，所以「code=...」前面不一定有 ? 或 &；
# 以前这里要求 [?&]，于是单单一句 code=c11:6f3; 会被当成裸机器码整串塞进盘面。
CODE_ARG = re.compile(r"(?:^|[?&])code=([^&\s]*)")
CTM_ARG = re.compile(r"[?&]ctm=([^&\s]*)")


def make(index, code, ctm=None):
    """拼分享串。index 是 0 起，写出时 +1（和原版一致）。"""
    text = "?lvl=%d&code=%s" % (index + 1, code or "")
    if ctm:
        text += "&ctm=" + ctm
    return text


def parse(text):
    """-> (level, code)。level 是 0 起，串里没写 `lvl=` 就是 None。

    没有 'code=' 时整串都当机器码，方便直接粘 'c11:6f3;'。
    """
    s = "".join((text or "").split())
    if not s:
        return None, ""
    lvl = None
    m = LEVEL_ARG.search(s)
    if m:
        try:
            lvl = int(m.group(1)) - 1
        except ValueError:
            lvl = None
    m = CODE_ARG.search(s)
    code = m.group(1) if m else s
    if not code.endswith(";"):
        code += ";"
    return lvl, code


def code_of(text):
    """只要机器码（存档里可能存着带 `?lvl=` 的整串，也可能是老存档的裸码）。"""
    return parse(text)[1]


def is_share(text):
    return "code=" in (text or "")
