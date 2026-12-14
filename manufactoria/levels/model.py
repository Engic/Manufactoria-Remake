"""关卡模型：`Level` 数据类、工具档位、判定器的构造器。

这里只有"一关长什么样"，没有具体哪一关——具体关卡在 `mainline.py` / `bonus.py`
里按数据逐条列出，`__init__.py` 把两批拼起来编号。加关卡只改那两个数据文件。
"""

from dataclasses import dataclass, field
from typing import Callable, List

# 工具档位（原版 Manufactoria.PROTO_TOOLS .. FULL_TOOLS）
PROTO, BASIC, WRITING, COLOR, FULL = -1, 0, 1, 2, 3

TOOL_TIPS = {
    PROTO: "只有传送带",
    BASIC: "+ 红蓝分支",
    WRITING: "+ 红/蓝打点器",
    COLOR: "+ 绿/黄打点器",
    FULL: "+ 绿黄分支",
}


def trim(s):
    """BinaryHelper.trimBinary：去掉前导 r（前导零）。"""
    i = 0
    while i < len(s) and s[i] == "r":
        i += 1
    return s[i:]


def to_bin(s):
    """BinaryHelper.toBinary 的低位部分：b=1 r=0，从尾部开始读；非二进制返回 None。"""
    v = 0
    for i, ch in enumerate(reversed(s[:31])):
        if ch == "b":
            v |= 1 << i
        elif ch != "r":
            return None
    return v


def from_bin(v):
    """BinaryHelper.fromBinary 的等价物：无前导零的二进制串（0 → 空串）。"""
    if v <= 0:
        return ""
    out = []
    while v:
        out.append("b" if v & 1 else "r")
        v >>= 1
    return "".join(reversed(out))


def accept(cond: Callable[[str], bool]):
    """accept/reject 关：判定「机器是否接受」与 cond 一致。"""
    return lambda s, accepted, out: bool(cond(s)) == bool(accepted)


def produce(gen: Callable[[str], str], binary=False):
    """output 关：必须接受，且输出等于 gen(input)（二进制关先 trim 前导零）。"""
    def judge(s, accepted, out):
        if not accepted:
            return False
        a = trim(out) if binary else out
        b = trim(gen(s)) if binary else gen(s)
        return a == b
    judge.output = True
    judge.gen = gen
    judge.binary = binary
    return judge


@dataclass
class Level:
    index: int
    name: str
    desc: str
    fluff: str
    parents: List[str]
    dim: int
    tools: int
    tests: List[str]
    judge: Callable[[str, bool, str], bool]
    robot: str
    binary: bool = False
    malevo: str = "default"     # default | binary | even | gt0 | multi
    mal_len: int = 9            # 原版 malevolenceLength
    fixed: List[str] = field(default_factory=list)

    # 原版 Level.unlocked()：所有父关都通关才解锁；无父关则直接解锁
    def unlocked_by(self, beaten):
        return all(p in beaten for p in self.parents)

    def verdict(self, test, accepted, out):
        return self.judge(test, accepted, out)

    @property
    def is_output(self):
        """output 关（要交正确输出）还是 accept/reject 关。"""
        return bool(getattr(self.judge, "output", False))

    def expected(self, s):
        gen = getattr(self.judge, "gen", None)
        if gen is None:
            return ""
        v = gen(s)
        return trim(v) if getattr(self.judge, "binary", False) else v


def spec(name, desc, fluff, parents, dim, tools, mal_len, tests, judge, robot,
         binary=False, malevo="default"):
    """一条关卡数据（字段同上，少了 `index`：索引由它在列表里的位置决定）。

    写一关就是写一条 `spec(...)`：
    `judge` 用 `accept(...)` 或 `produce(...)`，`malevo` 挑 `malevolence.FILTERS`
    里的过滤器名。
    """
    return dict(name=name, desc=desc, fluff=fluff, parents=parents, dim=dim,
                tools=tools, mal_len=mal_len, tests=tests, judge=judge,
                robot=robot, binary=binary, malevo=malevo)


def make_levels(specs, start=0):
    """把一串 spec 编成 Level 并顺序编号（顺序 = 关卡顺序 = 解锁图上的位置）。"""
    return [Level(start + i, **s) for i, s in enumerate(specs)]
