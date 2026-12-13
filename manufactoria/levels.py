"""31 个关卡，逐条照抄官方仓库 Manufactoria.as 的 loadLevels()。

字段一一对应 ActionScript 的 new Level(name, description, fluff, unlock,
dimensions, tools, malevolenceLength, fixedTests, acceptance, outGen,
malevoTest, binary)。

- dimensions : 盘面边长（5/7/9/11/13），原版盘面永远是正方形
- tools      : 解锁到第几档元件（PROTO/BASIC/WRITING/COLOR/FULL）
- tests      : 通关必须通过的固定测试串（b=蓝 r=红 g=绿 y=黄）
- judge      : 等价于 acceptanceTester / outputGenerator + 比较逻辑
- malevo     : MALEVOLENCE 引擎的枚举过滤器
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


LEVELS: List[Level] = []


def _add(name, desc, fluff, parents, dim, tools, mal_len, tests, judge,
         robot, binary=False, malevo="default"):
    LEVELS.append(Level(len(LEVELS), name, desc, fluff, parents, dim, tools,
                        tests, judge, robot, binary, malevo, mal_len))


_add("Robotoast!",
     "ACCEPT: Move robots from the entrance (top) to the exit (bottom)!",
     "You put bread in. With a click, heat begins to build. Then - a sound - motion "
     "- fresh toast! ROBO-TOAST. 49.99.",
     [], 5, PROTO, 12, ["brb"],
     accept(lambda s: True), "toaster")

_add("Robocoffee!",
     "If a robot's string starts with blue, accept. Otherwise, reject!",
     "Coffee - ambrosia - the 'water of life.' But - so hard to make! WORRY NO "
     "MORE. Robo Coffee: Never Sleep Again.",
     ["Robotoast!"], 5, BASIC, 12, ["br", "rb"],
     accept(lambda s: len(s) > 0 and s[0] == "b"), "coffee")

_add("Robolamp!",
     "ACCEPT: if there are three or more blues!",
     "Our hi-tech 'lavalamps' will sense your mood, glowing and moving as you think! "
     "'Creepy'? Try 'incredible!'",
     ["Robocoffee!"], 7, BASIC, 12, ["rrrrrrrbbb", "rrrrrrrrbb"],
     accept(lambda s: s.count("b") >= 3), "lava")

_add("Robofish!",
     "ACCEPT: if a robot contains NO red!",
     "Robot fish! Sold with ten amazing pre-programmed swim patterns, and almost "
     "always waterproofed!",
     ["Robolamp!"], 5, BASIC, 12, ["bbbbbbbbbb", "bbbbbbbbrb"],
     accept(lambda s: "r" not in s), "fishbot")

_add("Robobugs!",
     "ACCEPT: if the tape has only alternating colors!",
     "Robot flies! Ever thought, 'if I could be a fly on that wall?' Well, YOU can't "
     "- but these are the next best thing!",
     ["Robofish!"], 9, BASIC, 12, ["brbrbrbrbrbr", "brbrbrbrbbrr"],
     accept(lambda s: all(s[i] != s[i - 1] for i in range(1, len(s)))), "flybot")

_add("Robocats!",
     "ACCEPT: if the tape ends with two blues!",
     "Robot kitties! Their lustrous fur is 100% authentic - each strand taken from "
     "the back of a real kitten, just for you!",
     ["Robobugs!"], 9, BASIC, 12, ["brbrrbrrb", "brbrbrrbb"],
     accept(lambda s: len(s) >= 2 and s[-2:] == "bb"), "catbot")

_add("Robobears!",
     "ACCEPT: Strings that begin and end with the same color!",
     "Enormous metal polar bears! They like to catch fish, even though they can't eat "
     "any. It's disarming! Then they eat you.",
     ["Robocats!"], 9, BASIC, 12, ["brbrrrbrrrbrb", "brbrrrbrrrbbr"],
     accept(lambda s: len(s) < 2 or s[0] == s[-1]), "bearbot")

_add("RC Cars!",
     "OUTPUT: The input, but with the first symbol at the end!",
     "They go 'vroom'! They're remote controlled! The best and last robo-toy your "
     "child will ever want!",
     ["Robolamp!"], 5, WRITING, 12, ["brbrbbbrb"],
     produce(lambda s: s[1:] + s[0] if s else ""), "rcbot")

_add("Robocars!",
     "OUTPUT: Replace blue with green, and red with yellow!",
     "Robot-driven cars! Now, when you enjoy a glass or two of port on the way to "
     "work, you needn't feel guilty about it!",
     ["RC Cars!"], 7, COLOR, 12, ["rbrbrrrb"],
     produce(lambda s: "".join("g" if c == "b" else "y" for c in s)), "realcarbot")

_add("Robostilts!",
     "OUTPUT: Put a green at the beginning, and a yellow at the end!",
     "Want to tower above your fellow man? Of course you do! But you're probably "
     "afraid of falling. Well - FEAR NO LONGER!",
     ["Robocars!"], 9, FULL, 10, ["rrbrbrbbr"],
     produce(lambda s: "g" + s + "y"), "stiltsbot")

_add("Milidogs!",
     "ACCEPT: With blue as 1 and red as 0, accept odd binary strings!",
     "Our first defense contract: robot dogs! They sniff out the enemy with their "
     "mechani-noses, and then - well!",
     ["Robocats!"], 7, BASIC, 12, ["brrrrbrb", "brrrrbbr"],
     accept(lambda s: s.endswith("b")), "dogbot", True, "binary")

_add("Soldiers!",
     "OUTPUT: With blue as 1 and red as 0, multiply by 8!",
     "Robot soldiers! Plated with armor, bristling with weapons, and ready to send "
     "the Reds all the way back to Moscow!",
     ["Androids!", "Milidogs!"], 9, WRITING, 12, ["rbrbbrbr"],
     produce(lambda s: s + "rrr", True), "soldier", True, "binary")

_add("Officers!",
     "OUTPUT: With blue as 1 and red as 0, add 1 to the binary string!",
     "Robotic officers serve in the newly formed Metal Regiments, commanding by "
     "radio-wave with uncanny speed!",
     ["Soldiers!"], 13, FULL, 9, ["brrbrbbbb"],
     produce(lambda s: from_bin((to_bin(s) or 0) + 1), True), "officer", True, "binary")

_add("Generals!",
     "OUTPUT: Subtract 1 from the binary string! (Input >= 1)",
     "Robot generals analyze their goals and optimize, without human limits. They "
     "are literally unbeatable.",
     ["Officers!"], 13, FULL, 9, ["brrbrbbbb"],
     produce(lambda s: from_bin((to_bin(s) or 0) - 1), True), "general", True, "gt0")

_add("Robotanks!",
     "ACCEPT: With blue as 1 and red as 0, accept binary strings > 15!",
     "Robotic armor! Rated 30% cheaper than human-crewed equivalents, and nearly 60% "
     "better at crushing foes!",
     ["Milidogs!"], 11, BASIC, 9, ["rrrrrbbbb", "rrrrbbbbr"],
     accept(lambda s: (to_bin(s) or 0) > 15), "tankbot", True, "binary")

_add("Robospies!",
     "ACCEPT: With blue as 1 and red as 0, accept natural powers of four!",
     "Designation: HUM/ELINT primary infiltration/investigation asset. Further "
     "details: classified.",
     ["Androids!", "Robotanks!"], 9, FULL, 12, ["brrrrrrrr", "brrrrrbrr"],
     accept(lambda s: (lambda i: i >= 0 and set(s[i + 1:]) <= {"r"}
                       and (len(s) - i - 1) % 2 == 0)(s.find("b"))),
     "spybot", True, "binary")

_add("Androids!",
     "ACCEPT: Some number of blue, then the same number of red!",
     "Robots in the shape of men - and with minds to match! A breakthrough like "
     "none before!",
     ["Robocats!", "Robostilts!"], 9, FULL, 12, ["bbbbrrrr", "bbbbrrr"],
     accept(lambda s: len(s) % 2 == 0 and s == "b" * (len(s) // 2) + "r" * (len(s) // 2)),
     "and")

_add("Robo-children!",
     "ACCEPT: An equal number of blue and red, in any order!",
     "These robo-scamps are guaranteed to brighten your life, even without use of "
     "their vast, glowing eyes!",
     ["Androids!"], 11, FULL, 12, ["rrbbbrbr", "bbrrbrr"],
     accept(lambda s: s.count("b") == s.count("r")), "childbot")

_add("Police!",
     "OUTPUT: Put a yellow in the middle of the (even-length) string!",
     "Overwhelmed by rampant crime? Upgrade your police force! Robo Cops: They Only "
     "Shoot People Who Really Deserve It.",
     ["Androids!"], 13, FULL, 10, ["rbbbrrbr"],
     produce(lambda s: s[:len(s) // 2] + "y" + s[len(s) // 2:]), "police",
     False, "even")

_add("Judiciary!",
     "ACCEPT: (Even-length) strings that repeat midway through!",
     "Robotic judges! Completely incorruptible, and utterly infallible! You'll never "
     "need HUMAN justices again!",
     ["Police!"], 13, FULL, 10, ["bbbrbbbr", "rbbbrb"],
     accept(lambda s: s[:len(s) // 2] == s[len(s) // 2:] if len(s) % 2 == 0 else False),
     "judge", False, "even")

_add("Teachers!",
     "ACCEPT: X blue, then X red, then X more blue, for any X!",
     "Classes taught by robot teachers have, on average, 68% higher standardized "
     "test scores. They're simply superior!",
     ["Androids!"], 13, FULL, 12, ["bbrrbb", "bbbrrrbb"],
     accept(lambda s: (lambda x: len(s) % 3 == 0
                       and s == "b" * x + "r" * x + "b" * x)(len(s) // 3)),
     "teacher")

_add("Politicians!",
     "ACCEPT: If there are exactly twice as many blues as red!",
     "Robo-politicians: built so carefully, test models have replaced their targets "
     "with a detection rate below 1%!",
     ["Teachers!"], 13, FULL, 12, ["rbbrbr", "bbbrbrb"],
     accept(lambda s: 2 * s.count("r") == s.count("b")), "android")

_add("Academics!",
     "OUTPUT: Reverse the input string!",
     "Robot professors! The robot race can now debate Derrida, satire Socrates, and "
     "control the academic world!",
     ["Teachers!"], 13, FULL, 9, ["rrrrbbbb"],
     produce(lambda s: s[::-1]), "academician")

_add("Engineers!",
     "ACCEPT: Perfectly symmetrical strings!",
     "Robot engineers. Designed to build testing machines.\n\nHarmless.",
     ["Academics!"], 13, FULL, 9, ["brbrb", "rrbrbrbr"],
     accept(lambda s: s == s[::-1]), "engineer")

_add("Roborockets!",
     "OUTPUT: Swap blue for red, and red for blue!",
     "Guided by a clever robotic navigation capsule, these rockets can carry nearly "
     "thirty tons of cargo into low Earth orbit!",
     ["Robostilts!"], 7, FULL, 12, ["bbrbrr"],
     produce(lambda s: "".join("r" if c == "b" else "b" for c in s)), "rocket")

_add("Roboplanes!",
     "OUTPUT: All of the blue, but none of the red!",
     "Using new, advanced 'jet engines', our automated planes will take you from "
     "here to there in half the time!",
     ["Robostilts!"], 7, FULL, 9, ["rrbrrbbbr"],
     produce(lambda s: "b" * s.count("b")), "plane")

_add("Rocket Planes!",
     "OUTPUT: The input, but with all blues moved to the front!",
     "'The earth is the cradle of the mind - but one cannot live forever in a "
     "cradle.' Man's devices sojourn out to the stars.",
     ["Roborockets!", "Roboplanes!"], 9, FULL, 9, ["rbrbrbrrbr"],
     produce(lambda s: "b" * s.count("b") + "r" * s.count("r")), "rplane")

_add("Robomecha!",
     "OUTPUT: The input, but with the last symbol moved to the front!",
     "Stilts are fine. But what's better - robot STILTS, or a GIANT WALKING ROBOT "
     "SUIT? We think you already know!",
     ["Robostilts!"], 11, FULL, 12, ["rrrbbrb"],
     produce(lambda s: s[-1] + s[:-1] if s else ""), "mech")

# ---- 以上 28 关为主线，BONUS_OFFSET = 28，下面 3 关是隐藏关 ----
BONUS_OFFSET = 28

_add("Seraphim",
     "ACCEPT: Two identical strings, separated by a green!",
     " - ",
     ["Engineers!"], 11, FULL, 9, ["brrgrbr", "rbbgbrb"],
     accept(lambda s: (lambda i: i >= 0 and s[:i] == s[i + 1:])(s.find("g"))),
     "seraphim", False, "multi")

_add("Ophanim",
     "ACCEPT: Read the tape as two numbers, A and B, split by a green: accept if A>B!",
     " -- ",
     ["Seraphim"], 13, FULL, 6, ["bbrgbrb", "brrgbrb"],
     accept(lambda s: (lambda i: i >= 0 and (to_bin(s[:i]) or 0) > (to_bin(s[i + 1:]) or 0))
            (s.find("g"))),
     "ophanim", True, "multi")

_add("Metatron",
     "OUTPUT: Read the tape as two numbers, A and B, split by a green: output A + B!",
     " ---- ",
     ["Ophanim"], 13, FULL, 6, ["bbgbr"],
     produce(lambda s: (lambda i: from_bin((to_bin(s[:i]) or 0) + (to_bin(s[i + 1:]) or 0)))
             (s.find("g")), True),
     "metatron", True, "multi")

MAIN_COUNT = BONUS_OFFSET
FINAL_LEVEL = 23            # "Engineers!"，原版 FINAL_LEVEL
BY_NAME = {lv.name: lv for lv in LEVELS}

# 原版 Manufactoria.as：CUSTOM_OFFSET = levels.length，CUSTOM_MAX = 32。
# 自定义关卡挂在官方关后面，索引 31..62，运行时对象存在 CUSTOM 里。
CUSTOM_OFFSET = len(LEVELS)
CUSTOM_MAX = 32
CUSTOM: List = [None] * CUSTOM_MAX


def get(index):
    """按全局索引取关卡：0..30 是官方关，31..62 是自定义关的 32 个槽。"""
    if index is None:
        return None
    if index < CUSTOM_OFFSET:
        return LEVELS[index] if 0 <= index < len(LEVELS) else None
    slot = index - CUSTOM_OFFSET
    return CUSTOM[slot] if 0 <= slot < CUSTOM_MAX else None


def is_custom(index):
    return index is not None and index >= CUSTOM_OFFSET


def level(index):
    return get(index)


def tag(index):
    """显示用的关卡编号后缀：`(lvl 1)`。编号从 1 数，跟玩家嘴里的「第几关」对上，
    自定义关接着官方关往后排（官方 31 关 -> 自定义第 32 关起）。"""
    return "(lvl %d)" % (index + 1) if index is not None else ""


def label(index):
    """名字后面缀上编号：`Robocats! (lvl 5)`。取不到关卡就返回空串。"""
    lv = get(index)
    return "%s %s" % (lv.name, tag(index)) if lv is not None else ""


def malevo_strings(level_obj: Level):
    """按原版 MalevolenceState.engineerMalevolence 的顺序枚举测试串。

    长度 0..mal_len，字符串集是 b/r 的所有组合，顺序是逐层扩展
    （长串按父串顺序，先 b 后 r），并且先过 malevoTest 过滤器。
    """
    out = []
    prev = [""]
    for i in range(level_obj.mal_len + 1):
        cur = []
        if i == 0:
            for s in _mal_filter(level_obj, ""):
                out.append(s)
            cur = [""]
        else:
            for old in prev:
                for ch in ("b", "r"):
                    s = old + ch
                    out.extend(_mal_filter(level_obj, s))
                    cur.append(s)
        prev = cur
    return out


def _mal_filter(level_obj: Level, s):
    kind = level_obj.malevo
    if kind == "binary":
        return [s] if s else []
    if kind == "even":
        return [s] if len(s) % 2 == 0 else []
    if kind == "gt0":
        return [s] if "b" in s else []
    if kind == "multi":
        # 原版：在每个位置插入一个绿，逐一测试；长度 < 2 时什么都不测
        return [s[:i] + "g" + s[i:] for i in range(1, len(s))]
    return [s]
