"""关卡模型：`Level` 数据类、工具档位、二进制小工具。

这里只有「一关长什么样」和几个与关卡无关的二进制工具；**具体哪一关不在这里**——
关卡在 `core/data/levels/*.json` 里，`__init__.py` 读进来、`astjudge.py` 把
`judge.ast` 变成可调用的判定器。所以加一关不用碰 Python。

判定器接口固定为 `(s, accepted, out) -> bool`，另带三个属性给上层看：
`output`（是不是输出关）、`gen`（期望输出函数，仅输出关有）、`binary`（是否二进制关）。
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
    """BinaryHelper.toBinary 的低位部分：b=1 r=0，从尾部开始读；非二进制返回 None。

    只读**前 31 个字符**（原版就这个上限，别看错成后 31 个）。
    """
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
