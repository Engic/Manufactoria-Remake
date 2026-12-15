"""判定器 AST：把「一关怎么算对」写成语言无关的表达式树，并在这里解释它。

关卡数据（`core/data/levels/*.json`）里每关的 `judge.ast` 就是一棵这样的树，
形如 `{"op": "count_cmp", "sym": "b", "cmp": ">=", "value": 3}`。树里只有
`op` 名和字面量参数，没有函数、没有闭包、没有对 Python 的引用——所以任何语言
都能拿同一份数据实现同一个判定，不需要读这里的代码（读它只是偷懒的抄近路）。

两类树：

- `kind = "accept"`：树算出**布尔**——「这条串该不该被接受」；
- `kind = "output"`：树算出**字符串**——「这条串应该变成什么」。

`build()` 把它们包成游戏要的判定器签名 `(s, accepted, out) -> bool`，
与原来的 `accept(...)` / `produce(...)` 行为逐条相同（有向量兜着）。

加一种新判法：在 `COND_OPS` 或 `GEN_OPS` 里加一个函数，在
`core/data/levels/schema.json` 的 `op` 枚举里加名字，然后在 `spec/judges.md`
补一条，并补向量。**不要**在这里对某一关写特例。
"""

import operator

from .model import from_bin, to_bin, trim

CMP = {"<": operator.lt, "<=": operator.le, ">": operator.gt,
       ">=": operator.ge, "==": operator.eq, "!=": operator.ne}


# ---- accept 类：s -> bool ------------------------------------------------

def _const(ast, s):
    return bool(ast.get("value"))


def _prefix(ast, s):
    sym = ast["sym"]
    return len(s) > 0 and s[0] == sym


def _suffix(ast, s):
    return s.endswith(ast["text"])


def _count_cmp(ast, s):
    return CMP[ast["cmp"]](s.count(ast["sym"]), ast["value"])


def _count_ratio(ast, s):
    return s.count(ast["sym"]) == ast["factor"] * s.count(ast["vs"])


def _not_contains(ast, s):
    return ast["sym"] not in s


def _adjacent_distinct(ast, s):
    return all(s[i] != s[i - 1] for i in range(1, len(s)))


def _first_eq_last(ast, s):
    return len(s) < 2 or s[0] == s[-1]


def _palindrome(ast, s):
    return s == s[::-1]


def _halves_eq(ast, s):
    return len(s) % 2 == 0 and s[:len(s) // 2] == s[len(s) // 2:]


def _bin_cmp(ast, s):
    return CMP[ast["cmp"]](to_bin(s) or 0, ast["value"])


def _bin_pattern(ast, s):
    kind = ast["kind"]
    if kind == "pow4":
        # 恰好一个 b，后面跟偶数个 r（4 的幂：1, 100, 10000 …）
        i = s.find("b")
        return i >= 0 and set(s[i + 1:]) <= {"r"} and (len(s) - i - 1) % 2 == 0
    if kind == "b_x_r_x":
        x = len(s) // 2
        return len(s) % 2 == 0 and s == "b" * x + "r" * x
    if kind == "b_r_b":
        x = len(s) // 3
        return len(s) % 3 == 0 and s == "b" * x + "r" * x + "b" * x
    raise KeyError("未知的 bin_pattern 形态 %r" % kind)


def _split_eq(ast, s):
    i = s.find(ast["sep"])
    return i >= 0 and s[:i] == s[i + 1:]


def _split_bin_cmp(ast, s):
    i = s.find(ast["sep"])
    if i < 0:
        return False
    return CMP[ast["cmp"]](to_bin(s[:i]) or 0, to_bin(s[i + 1:]) or 0)


COND_OPS = {
    "const": _const,
    "prefix": _prefix,
    "suffix": _suffix,
    "count_cmp": _count_cmp,
    "count_ratio": _count_ratio,
    "not_contains": _not_contains,
    "adjacent_distinct": _adjacent_distinct,
    "first_eq_last": _first_eq_last,
    "palindrome": _palindrome,
    "halves_eq": _halves_eq,
    "bin_cmp": _bin_cmp,
    "bin_pattern": _bin_pattern,
    "split_eq": _split_eq,
    "split_bin_cmp": _split_bin_cmp,
}


# ---- output 类：s -> 新串 ------------------------------------------------

def _rotate(ast, s):
    n = len(s)
    if n == 0:
        return ""
    k = ast["by"] % n
    return s[k:] + s[:k]


def _map_sym(ast, s):
    table = ast.get("table") or {}
    default = ast.get("default")
    return "".join(table.get(c, c if default is None else default) for c in s)


def _wrap(ast, s):
    return ast.get("prefix", "") + s + ast.get("suffix", "")


def _append(ast, s):
    return s + ast.get("text", "")


def _reverse(ast, s):
    return s[::-1]


def _only_sym(ast, s):
    return ast["sym"] * s.count(ast["sym"])


def _sorted_by_sym(ast, s):
    return "".join(sym * s.count(sym) for sym in ast["order"])


def _insert_mid(ast, s):
    h = len(s) // 2
    return s[:h] + ast.get("text", "") + s[h:]


def _bin_add(ast, s):
    return from_bin((to_bin(s) or 0) + ast["delta"])


def _split_bin_add(ast, s):
    # 故意不判 i < 0：原版这一关就是拿 s.find("g") 直接切片，没有 g 时按 -1 切
    # （左边少最后一个字符、右边是整串）。怪，但必须一致。
    i = s.find(ast["sep"])
    return from_bin((to_bin(s[:i]) or 0) + (to_bin(s[i + 1:]) or 0))


GEN_OPS = {
    "rotate": _rotate,
    "map_sym": _map_sym,
    "wrap": _wrap,
    "append": _append,
    "reverse": _reverse,
    "only_sym": _only_sym,
    "sorted_by_sym": _sorted_by_sym,
    "insert_mid": _insert_mid,
    "bin_add": _bin_add,
    "split_bin_add": _split_bin_add,
}


# ---- 对外 ----------------------------------------------------------------

def condition(ast, s):
    """accept 关：这条串该不该被接受。"""
    return bool(COND_OPS[ast["op"]](ast, s))


def generate(ast, s):
    """output 关：这条串应该变成什么（未归一，归一在判定时做）。"""
    return GEN_OPS[ast["op"]](ast, s)


def expected(ast, s, binary=False):
    """该关期望的输出串，已按 binary 去掉前导 r。"""
    v = generate(ast, s)
    return trim(v) if binary else v


def build(ast, kind, binary=False):
    """把树包成 `(s, accepted, out) -> bool` 的判定器；`gen` 只对 output 关有意义。"""
    if kind == "output":
        def gen(s):
            return generate(ast, s)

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

    def judge(s, accepted, out):
        return condition(ast, s) == bool(accepted)

    judge.output = False
    judge.gen = None
    judge.binary = binary
    return judge


def validate(ast):
    """结构检查：op 认识、参数够、kind 对应的表里有它。给数据校验用。"""
    if not isinstance(ast, dict) or "op" not in ast:
        raise ValueError("ast 必须是含 op 的对象：%r" % (ast,))
    op = ast["op"]
    if op not in COND_OPS and op not in GEN_OPS:
        raise ValueError("未知的 op %r" % op)
    try:
        if op in COND_OPS:
            condition(ast, "br")
        else:
            generate(ast, "br")
    except KeyError as e:
        raise ValueError("op %r 缺参数：%s" % (op, e))
    return op
