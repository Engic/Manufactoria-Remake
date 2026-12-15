"""自定义关卡：照原版 Level.fromString / TestString / LevelEditState 的数据层。

原版的格式（Level.toString）：
    name;description;测试1|测试2|…;尺寸;工具档;二进制;
名字和描述里的空格写成下划线；每个测试写成 `输入:期望`：

    输入 = b/r/g/y 串（绿、黄只在二进制关之外才可能出现）
    期望 = '*'  必须接受（accept）
           'x'  必须拒绝（reject）
           串   必须把纸带改写成这个串（output）

一个关卡里可以混着三种测试，原版就是这样（`generateAcceptor` 逐条匹配输入串）。
原版 `Level.fromString` 只要求 `;` 分成 6 段、测试 1..8 条；这里不再封 8 条。
"""

from .levels import CUSTOM_MAX, CUSTOM_OFFSET, FULL, Level

# CUSTOM_MAX 在这里再导出一遍：tools/uitest.py 一直是按 custom.CUSTOM_MAX 用的
__all__ = ["LETTERS", "ACCEPT", "REJECT", "OUT_OF_PATIENCE", "Level",
           "CUSTOM_MAX", "CUSTOM_OFFSET", "parse", "build", "refresh"]

LETTERS = "brgy"
ACCEPT, REJECT = "*", "x"

OUT_OF_PATIENCE = "∞"


class TestString:
    """原版 TestString：一进一出，名字只在编辑器列表里显示。"""

    __slots__ = ("input", "accepts", "name")

    def __init__(self, input_="", accepts=ACCEPT, name=None):
        self.input = "".join(ch for ch in input_ if ch in LETTERS)
        self.accepts = accepts if accepts in (ACCEPT, REJECT) else \
            "".join(ch for ch in accepts if ch in LETTERS)
        self.name = name

    @property
    def mode(self):
        """accept / reject / output，对应原版里那三种 validOutput。"""
        if self.accepts == ACCEPT:
            return "accept"
        if self.accepts == REJECT:
            return "reject"
        return "output"

    def __str__(self):
        return "%s:%s" % (self.input, self.accepts)

    def copy(self):
        return TestString(self.input, self.accepts, self.name)

    @staticmethod
    def parse_many(chunks):
        """TestString.fromString：没有 ':' 的丢掉；条数不设上限（原版封了 8 条，
        现在列表能滚，多少条都装得下）。"""
        out = []
        for chunk in chunks:
            if ":" not in chunk:
                continue
            head, tail = chunk.split(":", 1)
            out.append(TestString(head, tail, "Test %d" % (len(out) + 1)))
        return out


def make_judge(io):
    """原版 Level.generateAcceptor + generateOutputGen，合成一个判定函数。

    同一个输入串只认第一条（原版 for 循环里 return 的就是第一条）。
    """
    table = {}
    for t in io:
        table.setdefault(t.input, t)

    def judge(test, accepted, out):
        t = table.get(test)
        if t is None:
            return False
        if t.accepts == ACCEPT:
            return bool(accepted)
        if t.accepts == REJECT:
            return not accepted
        return bool(accepted) and out == t.accepts

    judge.output = any(t.mode == "output" for t in io)
    judge.gen = lambda s: (table[s].accepts if s in table else "")
    judge.binary = False
    judge.io = io
    judge.mode_for = lambda s: (table[s].mode if s in table else None)
    judge.expected_for = lambda s: (table[s].accepts
                                    if s in table and table[s].mode == "output" else None)
    return judge


def build(index, name, desc, io, dim, binary=False):
    """拼出一个能直接喂给 BuildState/RunState 的 Level。"""
    lv = Level(index=index, name=name, desc=desc, fluff="Custom level!",
               parents=[], dim=dim, tools=FULL, tests=[t.input for t in io],
               judge=make_judge(io), robot="minirobo", binary=binary,
               malevo="default", mal_len=-1, fixed=[])
    lv.io = [t.copy() for t in io]
    lv.custom = True
    return lv


def serialize(name, desc, io, dim, binary=False):
    """原版 Level.toString：空格换成下划线，测试之间用 '|'。"""
    tests = "|".join(str(t) for t in io)
    return "%s;%s;%s;%d;%d;%d;" % (name.replace(" ", "_"), desc.replace(" ", "_"),
                                   tests, dim, FULL, 1 if binary else 0)


def parse(code):
    """原版 Level.fromString：成功返回 (name, desc, io, dim, binary)，失败返回 None。

    也认 `?ctm=<串>` 这种从分享串里抠出来的形状（原版 LevelSelectState.loadLevel）。
    """
    code = (code or "").strip()
    if not code:
        return None
    if "ctm=" in code:
        code = code.split("ctm=", 1)[1].split("&", 1)[0]
    parts = code.split(";")
    if len(parts) < 6:
        return None
    io = TestString.parse_many(parts[2].split("|"))
    if not io:
        return None
    name = parts[0].replace("_", " ")
    desc = parts[1].replace("_", " ")
    try:
        dim = int(parts[3])
    except ValueError:
        return None
    if dim < 5 or dim > 13:
        return None
    if dim % 2 == 0:                      # 原版盘面永远是奇数边长
        dim += 1
        if dim > 13:
            return None
    binary = parts[5].strip() == "1"
    return name, desc, io, dim, binary


def refresh(save):
    """把存档里的 32 段关卡串解成 Level，填进 levels.CUSTOM。"""
    from . import levels

    codes = save.custom_codes()
    for slot in range(levels.CUSTOM_MAX):
        lv = None
        if codes[slot]:
            spec = parse(codes[slot])
            if spec:
                lv = build(levels.CUSTOM_OFFSET + slot, *spec)
        levels.CUSTOM[slot] = lv
    return levels.CUSTOM


def default_tests():
    """原版 `tests = new Array(new TestString('', '*', "Test 1"))`。"""
    return [TestString("", ACCEPT, "Test 1")]


def slot_of(index):
    return index - CUSTOM_OFFSET if index is not None and index >= CUSTOM_OFFSET else None
