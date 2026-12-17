"""AI 写盘面程序的沙箱：只给 Canvas，不给 import / open / 文件系统。

AI 的提案不是手列坐标（十几格见方容易错），而是一小段 Python：用 Canvas 铺盘面，
`return` 或 `emit()` 出候选。这里负责在子进程里跑它、超时杀掉、把结果取回来。

    prog = '''
cv = Canvas()
cv.line(12, 2, 'D', 5)          # 从 (12,2) 往下铺 5 格传送带
cv.place(12, 6, 'p', 'D')       # B/R 分支，朝下
cv.push(11, 6, 'b', 'L')        # 蓝 writer 朝左
emit(cv)                        # 交一台候选机器
'''
codes = run_program(prog, index=6)

安全边界：AST 白名单（禁 import / open / 双下划线属性），子进程 + 超时，
输出必须能被 `core.decode_code` 解析、且落在这一关的盘面范围内。
"""

import ast
import json
import os
import subprocess
import sys

from . import core

# 方向：和游戏一致 0=左 1=上 2=右 3=下
DIRS = {"L": 0, "U": 1, "R": 2, "D": 3, "LEFT": 0, "UP": 1, "RIGHT": 2, "DOWN": 3}
ARROW = {0: "<", 1: "^", 2: ">", 3: "v"}

_BANNED_NODES = (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal,
                 ast.With, ast.AsyncWith, ast.Try, ast.Raise, ast.Delete)


class Canvas:
    """AI 的画笔。坐标就是游戏盘面坐标（和机器码里的 x:y 一致）。"""

    def __init__(self, index=None):
        self.cells = {}
        self.index = index
        if index is not None:
            self.x0, self.y0, self.x1, self.y1 = core.bom(index)
            lv = core.level_of(index)
            self.blocked = {(12, self.y0), (12, self.y1)}
        else:
            self.x0, self.y0, self.x1, self.y1 = -99, -99, 99, 99
            self.blocked = set()
        self.notes = []

    # ---------------- 基本放格
    def place(self, x, y, tile, facing=0):
        x, y = int(x), int(y)
        if isinstance(facing, str):
            facing = DIRS[facing]
        tile = str(tile)
        if tile not in "cirbgypq":
            raise ValueError("不认识的元件 %r（可用 c i r b g y p q）" % tile)
        if not (self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1):
            raise ValueError("(%d,%d) 出了盘面 (%d,%d)-(%d,%d)"
                             % (x, y, self.x0, self.y0, self.x1, self.y1))
        if (x, y) in self.blocked:
            raise ValueError("(%d,%d) 是出入口，不能摆元件" % (x, y))
        span = 8 if tile in "ipq" else 4
        facing = int(facing) % span
        self.cells[(x, y)] = (tile, facing)
        return self

    def erase(self, x, y):
        self.cells.pop((int(x), int(y)), None)
        return self

    # ---------------- 便捷铺法
    def line(self, x, y, facing, n, tile="c"):
        """从 (x,y) 出发沿 facing 铺 n 格（含起点）。"""
        f = DIRS[facing] if isinstance(facing, str) else int(facing) % 4
        dx, dy = {0: (-1, 0), 1: (0, -1), 2: (1, 0), 3: (0, 1)}[f]
        for k in range(int(n)):
            self.place(x + dx * k, y + dy * k, tile, f)
        return self

    def bend(self, x, y, come, go):
        """在 (x,y) 放一个把 come 方向改成 go 方向的传送带（只对传送带用）。"""
        return self.place(x, y, "c", go)

    def push(self, x, y, color, facing):
        """writer：把 color（b/r/g/y）写到纸带尾部，并把机器人推向 facing。"""
        return self.place(x, y, color, facing)

    def branch(self, x, y, kind, facing, flip=False):
        """分支器：kind 'p'=B/R, 'q'=G/Y；facing 是「没命中时直行」的方向。"""
        f = DIRS[facing] if isinstance(facing, str) else int(facing) % 4
        return self.place(x, y, kind, f + (4 if flip else 0))

    def bridge(self, x, y, facing=5):
        """桥：横竖两条带子叠在一起，机器人按自己来向直穿。facing 5 / 0 两种组合。"""
        return self.place(x, y, "i", facing)

    # ---------------- 用字符画铺一片
    def paint(self, x, y, rows, legend=None):
        """字符画铺盘面：每格 2 字符 <元件><方向>，如 'c>' 'p^' '  '。

        legend 可把单个字母映射成 (tile, facing)，图就更好写。
        """
        for j, row in enumerate(rows):
            for i in range(0, len(row), 2):
                ch = row[i:i + 2]
                if not ch.strip() or ch[0] == " ":
                    continue
                tile = ch[0]
                f = ch[1] if len(ch) > 1 else "L"
                if legend and tile in legend:
                    tile, f = legend[tile]
                self.place(x + i // 2, y + j, tile, f)
        return self

    def note(self, text):
        self.notes.append(str(text))
        return self

    def code(self):
        return core.dump_code(self.cells)

    def ascii(self):
        return render_ascii(self.cells, self.x0, self.y0, self.x1, self.y1)


def render_ascii(cells, x0, y0, x1, y1):
    """把盘面画成人能读的字符图（AI 读现最优机器时用同一个函数）。

    8 向元件（i/p/q）的 facing 是 0-7，**+4 表示翻转**（把命中后的左右出口互换）。
    早先这里一律 `facing % 4`，翻转位被抹平成原方向：AI 拿着这张图重建机器，
    分支的左右出口全反，引擎随后通关失败却看不出原因。现在翻转写成大写字母
    （`p> ` → `P>`），2 字符一格、纯 ASCII、可无损还原。
    """
    out = []
    for y in range(y0, y1 + 1):
        row = []
        for x in range(x0, x1 + 1):
            hit = cells.get((x, y))
            if not hit:
                row.append(".")
            else:
                tile, facing = hit
                ch = tile.upper() if facing >= 4 else tile      # 大写 = 翻转位
                row.append(ch + ARROW.get(facing % 4, "?"))
        out.append("".join("%-2s" % c for c in row))
    return "\n".join(out)


# ---------------------------------------------------------------- 安全检查

def check_program(src):
    """AST 白名单检查。返回错误字符串，没问题返回空串。"""
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return "语法错误：%s" % exc
    for node in ast.walk(tree):
        if isinstance(node, _BANNED_NODES):
            return "不允许的语法：%s" % type(node).__name__
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return "不允许访问双下划线属性：%s" % node.attr
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return "不允许使用双下划线名字：%s" % node.id
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return "不允许 import"
    return ""


# ---------------------------------------------------------------- 子进程执行

_RUNNER = r'''
import json, sys
from opt import core
from opt.sandbox import Canvas, DIRS

def main():
    req = json.load(open(sys.argv[1], "r", encoding="utf-8"))
    cv = Canvas(req["index"])
    out = []
    class Sink:
        def append(self, item):
            c = item if isinstance(item, str) else item.code()
            out.append(c)
    emit_list = Sink()
    def emit(c):
        out.append(c if isinstance(c, str) else c.code())
    g = {
        "Canvas": Canvas, "cv": cv, "emit": emit, "output": emit_list,
        "DIRS": DIRS, "L": 0, "U": 1, "R": 2, "D": 3,
        "LEFT": 0, "UP": 1, "RIGHT": 2, "DOWN": 3,
    }
    try:
        exec(compile(req["program"], "<ai>", "exec"), g)
    except Exception as exc:
        print(json.dumps({"error": "%s: %s" % (type(exc).__name__, exc)}, ensure_ascii=False))
        return
    if not out:
        out.append(g["cv"].code())
    print(json.dumps({"codes": out, "notes": g["cv"].notes}, ensure_ascii=False))

main()
'''


def run_program(program, index, timeout=20):
    """在子进程里跑 AI 的程序，返回 (codes, notes, error)。"""
    err = check_program(program)
    if err:
        return [], [], err
    req = {"program": program, "index": index}
    tmp = os.path.join(core.OPT_DIR, "_sandbox_req.json")
    os.makedirs(core.OPT_DIR, exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(req, f, ensure_ascii=False)
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
               PYTHONIOENCODING="utf-8")
    try:
        proc = subprocess.run([sys.executable, "-c", _RUNNER, tmp],
                              cwd=core.ROOT, capture_output=True, text=True,
                              timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return [], [], "程序超时（%d 秒）" % timeout
    raw = (proc.stdout or "").strip().splitlines()
    if not raw:
        return [], [], "程序没有任何输出：%s" % ((proc.stderr or "").strip()[-400:])
    try:
        data = json.loads(raw[-1])
    except ValueError:
        return [], [], "输出不是 JSON：%s" % raw[-1][:200]
    if data.get("error"):
        return [], [], data["error"]
    return data.get("codes") or [], data.get("notes") or [], ""
