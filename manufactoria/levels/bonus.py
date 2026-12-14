"""3 个隐藏关（原版 BONUS，接在主线后面编号 28..30）。

解锁是链式的：Seraphim 要 Engineers! 通关，Ophanim 要 Seraphim，Metatron 要 Ophanim。
"""

from .model import spec, FULL, accept, from_bin, produce, to_bin

BONUS = [
    spec("Seraphim",
         "ACCEPT: Two identical strings, separated by a green!",
         " - ",
         ["Engineers!"], 11, FULL, 9, ["brrgrbr", "rbbgbrb"],
         accept(lambda s: (lambda i: i >= 0 and s[:i] == s[i + 1:])(s.find("g"))),
         "seraphim", False, "multi"),
    spec("Ophanim",
         "ACCEPT: Read the tape as two numbers, A and B, split by a green: accept if A>B!",
         " -- ",
         ["Seraphim"], 13, FULL, 6, ["bbrgbrb", "brrgbrb"],
         accept(lambda s: (lambda i: i >= 0 and (to_bin(s[:i]) or 0) > (to_bin(s[i + 1:]) or 0))
                (s.find("g"))),
         "ophanim", True, "multi"),
    spec("Metatron",
         "OUTPUT: Read the tape as two numbers, A and B, split by a green: output A + B!",
         " ---- ",
         ["Ophanim"], 13, FULL, 6, ["bbgbr"],
         produce(lambda s: (lambda i: from_bin((to_bin(s[:i]) or 0) + (to_bin(s[i + 1:]) or 0)))
                 (s.find("g")), True),
         "metatron", True, "multi")

]
