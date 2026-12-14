"""主线 28 关：逐条照抄官方仓库 Manufactoria.as 的 loadLevels()。

顺序 = 关卡顺序（编号从 0），`parents` 写父关的名字，解锁图靠它。
加一关就在这张表里加一条 `spec(...)`（放哪一行就是第几关，`parents` 跟着改）。

- dim 盘面边长（原版盘面永远是正方形 5/7/9/11/13）
- tools 元件档位（PROTO/BASIC/WRITING/COLOR/FULL）
- tests 通关必须通过的固定测试串（b=蓝 r=红 g=绿 y=黄）
- judge 用 accept(...) 或 produce(...) 造
- malevo MALEVOLENCE 过滤器名（见 malevolence.FILTERS）
"""

from .model import spec, BASIC, COLOR, FULL, PROTO, WRITING, accept, from_bin, produce, to_bin

MAIN = [
    spec("Robotoast!",
         "ACCEPT: Move robots from the entrance (top) to the exit (bottom)!",
         "You put bread in. With a click, heat begins to build. Then - a sound - motion "
         "- fresh toast! ROBO-TOAST. 49.99.",
         [], 5, PROTO, 12, ["brb"],
         accept(lambda s: True), "toaster"),
    spec("Robocoffee!",
         "If a robot's string starts with blue, accept. Otherwise, reject!",
         "Coffee - ambrosia - the 'water of life.' But - so hard to make! WORRY NO "
         "MORE. Robo Coffee: Never Sleep Again.",
         ["Robotoast!"], 5, BASIC, 12, ["br", "rb"],
         accept(lambda s: len(s) > 0 and s[0] == "b"), "coffee"),
    spec("Robolamp!",
         "ACCEPT: if there are three or more blues!",
         "Our hi-tech 'lavalamps' will sense your mood, glowing and moving as you think! "
         "'Creepy'? Try 'incredible!'",
         ["Robocoffee!"], 7, BASIC, 12, ["rrrrrrrbbb", "rrrrrrrrbb"],
         accept(lambda s: s.count("b") >= 3), "lava"),
    spec("Robofish!",
         "ACCEPT: if a robot contains NO red!",
         "Robot fish! Sold with ten amazing pre-programmed swim patterns, and almost "
         "always waterproofed!",
         ["Robolamp!"], 5, BASIC, 12, ["bbbbbbbbbb", "bbbbbbbbrb"],
         accept(lambda s: "r" not in s), "fishbot"),
    spec("Robobugs!",
         "ACCEPT: if the tape has only alternating colors!",
         "Robot flies! Ever thought, 'if I could be a fly on that wall?' Well, YOU can't "
         "- but these are the next best thing!",
         ["Robofish!"], 9, BASIC, 12, ["brbrbrbrbrbr", "brbrbrbrbbrr"],
         accept(lambda s: all(s[i] != s[i - 1] for i in range(1, len(s)))), "flybot"),
    spec("Robocats!",
         "ACCEPT: if the tape ends with two blues!",
         "Robot kitties! Their lustrous fur is 100% authentic - each strand taken from "
         "the back of a real kitten, just for you!",
         ["Robobugs!"], 9, BASIC, 12, ["brbrrbrrb", "brbrbrrbb"],
         accept(lambda s: len(s) >= 2 and s[-2:] == "bb"), "catbot"),
    spec("Robobears!",
         "ACCEPT: Strings that begin and end with the same color!",
         "Enormous metal polar bears! They like to catch fish, even though they can't eat "
         "any. It's disarming! Then they eat you.",
         ["Robocats!"], 9, BASIC, 12, ["brbrrrbrrrbrb", "brbrrrbrrrbbr"],
         accept(lambda s: len(s) < 2 or s[0] == s[-1]), "bearbot"),
    spec("RC Cars!",
         "OUTPUT: The input, but with the first symbol at the end!",
         "They go 'vroom'! They're remote controlled! The best and last robo-toy your "
         "child will ever want!",
         ["Robolamp!"], 5, WRITING, 12, ["brbrbbbrb"],
         produce(lambda s: s[1:] + s[0] if s else ""), "rcbot"),
    spec("Robocars!",
         "OUTPUT: Replace blue with green, and red with yellow!",
         "Robot-driven cars! Now, when you enjoy a glass or two of port on the way to "
         "work, you needn't feel guilty about it!",
         ["RC Cars!"], 7, COLOR, 12, ["rbrbrrrb"],
         produce(lambda s: "".join("g" if c == "b" else "y" for c in s)), "realcarbot"),
    spec("Robostilts!",
         "OUTPUT: Put a green at the beginning, and a yellow at the end!",
         "Want to tower above your fellow man? Of course you do! But you're probably "
         "afraid of falling. Well - FEAR NO LONGER!",
         ["Robocars!"], 9, FULL, 10, ["rrbrbrbbr"],
         produce(lambda s: "g" + s + "y"), "stiltsbot"),
    spec("Milidogs!",
         "ACCEPT: With blue as 1 and red as 0, accept odd binary strings!",
         "Our first defense contract: robot dogs! They sniff out the enemy with their "
         "mechani-noses, and then - well!",
         ["Robocats!"], 7, BASIC, 12, ["brrrrbrb", "brrrrbbr"],
         accept(lambda s: s.endswith("b")), "dogbot", True, "binary"),
    spec("Soldiers!",
         "OUTPUT: With blue as 1 and red as 0, multiply by 8!",
         "Robot soldiers! Plated with armor, bristling with weapons, and ready to send "
         "the Reds all the way back to Moscow!",
         ["Androids!", "Milidogs!"], 9, WRITING, 12, ["rbrbbrbr"],
         produce(lambda s: s + "rrr", True), "soldier", True, "binary"),
    spec("Officers!",
         "OUTPUT: With blue as 1 and red as 0, add 1 to the binary string!",
         "Robotic officers serve in the newly formed Metal Regiments, commanding by "
         "radio-wave with uncanny speed!",
         ["Soldiers!"], 13, FULL, 9, ["brrbrbbbb"],
         produce(lambda s: from_bin((to_bin(s) or 0) + 1), True), "officer", True, "binary"),
    spec("Generals!",
         "OUTPUT: Subtract 1 from the binary string! (Input >= 1)",
         "Robot generals analyze their goals and optimize, without human limits. They "
         "are literally unbeatable.",
         ["Officers!"], 13, FULL, 9, ["brrbrbbbb"],
         produce(lambda s: from_bin((to_bin(s) or 0) - 1), True), "general", True, "gt0"),
    spec("Robotanks!",
         "ACCEPT: With blue as 1 and red as 0, accept binary strings > 15!",
         "Robotic armor! Rated 30% cheaper than human-crewed equivalents, and nearly 60% "
         "better at crushing foes!",
         ["Milidogs!"], 11, BASIC, 9, ["rrrrrbbbb", "rrrrbbbbr"],
         accept(lambda s: (to_bin(s) or 0) > 15), "tankbot", True, "binary"),
    spec("Robospies!",
         "ACCEPT: With blue as 1 and red as 0, accept natural powers of four!",
         "Designation: HUM/ELINT primary infiltration/investigation asset. Further "
         "details: classified.",
         ["Androids!", "Robotanks!"], 9, FULL, 12, ["brrrrrrrr", "brrrrrbrr"],
         accept(lambda s: (lambda i: i >= 0 and set(s[i + 1:]) <= {"r"}
                           and (len(s) - i - 1) % 2 == 0)(s.find("b"))),
         "spybot", True, "binary"),
    spec("Androids!",
         "ACCEPT: Some number of blue, then the same number of red!",
         "Robots in the shape of men - and with minds to match! A breakthrough like "
         "none before!",
         ["Robocats!", "Robostilts!"], 9, FULL, 12, ["bbbbrrrr", "bbbbrrr"],
         accept(lambda s: len(s) % 2 == 0 and s == "b" * (len(s) // 2) + "r" * (len(s) // 2)),
         "and"),
    spec("Robo-children!",
         "ACCEPT: An equal number of blue and red, in any order!",
         "These robo-scamps are guaranteed to brighten your life, even without use of "
         "their vast, glowing eyes!",
         ["Androids!"], 11, FULL, 12, ["rrbbbrbr", "bbrrbrr"],
         accept(lambda s: s.count("b") == s.count("r")), "childbot"),
    spec("Police!",
         "OUTPUT: Put a yellow in the middle of the (even-length) string!",
         "Overwhelmed by rampant crime? Upgrade your police force! Robo Cops: They Only "
         "Shoot People Who Really Deserve It.",
         ["Androids!"], 13, FULL, 10, ["rbbbrrbr"],
         produce(lambda s: s[:len(s) // 2] + "y" + s[len(s) // 2:]), "police",
         False, "even"),
    spec("Judiciary!",
         "ACCEPT: (Even-length) strings that repeat midway through!",
         "Robotic judges! Completely incorruptible, and utterly infallible! You'll never "
         "need HUMAN justices again!",
         ["Police!"], 13, FULL, 10, ["bbbrbbbr", "rbbbrb"],
         accept(lambda s: s[:len(s) // 2] == s[len(s) // 2:] if len(s) % 2 == 0 else False),
         "judge", False, "even"),
    spec("Teachers!",
         "ACCEPT: X blue, then X red, then X more blue, for any X!",
         "Classes taught by robot teachers have, on average, 68% higher standardized "
         "test scores. They're simply superior!",
         ["Androids!"], 13, FULL, 12, ["bbrrbb", "bbbrrrbb"],
         accept(lambda s: (lambda x: len(s) % 3 == 0
                           and s == "b" * x + "r" * x + "b" * x)(len(s) // 3)),
         "teacher"),
    spec("Politicians!",
         "ACCEPT: If there are exactly twice as many blues as red!",
         "Robo-politicians: built so carefully, test models have replaced their targets "
         "with a detection rate below 1%!",
         ["Teachers!"], 13, FULL, 12, ["rbbrbr", "bbbrbrb"],
         accept(lambda s: 2 * s.count("r") == s.count("b")), "android"),
    spec("Academics!",
         "OUTPUT: Reverse the input string!",
         "Robot professors! The robot race can now debate Derrida, satire Socrates, and "
         "control the academic world!",
         ["Teachers!"], 13, FULL, 9, ["rrrrbbbb"],
         produce(lambda s: s[::-1]), "academician"),
    spec("Engineers!",
         "ACCEPT: Perfectly symmetrical strings!",
         "Robot engineers. Designed to build testing machines.\n\nHarmless.",
         ["Academics!"], 13, FULL, 9, ["brbrb", "rrbrbrbr"],
         accept(lambda s: s == s[::-1]), "engineer"),
    spec("Roborockets!",
         "OUTPUT: Swap blue for red, and red for blue!",
         "Guided by a clever robotic navigation capsule, these rockets can carry nearly "
         "thirty tons of cargo into low Earth orbit!",
         ["Robostilts!"], 7, FULL, 12, ["bbrbrr"],
         produce(lambda s: "".join("r" if c == "b" else "b" for c in s)), "rocket"),
    spec("Roboplanes!",
         "OUTPUT: All of the blue, but none of the red!",
         "Using new, advanced 'jet engines', our automated planes will take you from "
         "here to there in half the time!",
         ["Robostilts!"], 7, FULL, 9, ["rrbrrbbbr"],
         produce(lambda s: "b" * s.count("b")), "plane"),
    spec("Rocket Planes!",
         "OUTPUT: The input, but with all blues moved to the front!",
         "'The earth is the cradle of the mind - but one cannot live forever in a "
         "cradle.' Man's devices sojourn out to the stars.",
         ["Roborockets!", "Roboplanes!"], 9, FULL, 9, ["rbrbrbrrbr"],
         produce(lambda s: "b" * s.count("b") + "r" * s.count("r")), "rplane"),
    spec("Robomecha!",
         "OUTPUT: The input, but with the last symbol moved to the front!",
         "Stilts are fine. But what's better - robot STILTS, or a GIANT WALKING ROBOT "
         "SUIT? We think you already know!",
         ["Robostilts!"], 11, FULL, 12, ["rrrbbrb"],
         produce(lambda s: s[-1] + s[:-1] if s else ""), "mech")

]
