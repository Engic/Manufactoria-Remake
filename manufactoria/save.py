"""存档：解锁进度、最好成绩、每关的机器历史（原版 FlxSave 里的 unlocked / time / components / levels）。

每关存的是**一串历史**，最新的在最前（`solutions[name] = [{"code": 机器码, "ok": 是否通过}]`）：
老串都必须是通了关的，只有最新的那一条可能还是「尚未通过」的半成品。同一布局只留一条，
串按标准次序（`Board.dump()` 的格子排序）写，所以元件摆法相同的机器不会因为串化次序
不同而重复存。
"""

import json
import os

from . import custom, share
from .levels import BONUS_OFFSET, CUSTOM_MAX, CUSTOM_OFFSET, LEVELS, MAIN_COUNT, get

LOCKED, UNLOCKED, BEATEN = 0, 1, 2

MAX_HISTORY = 60                           # 一关最多留这么多条历史，超出丢最老的


class Save:
    def __init__(self, path):
        self.path = path
        self.unlocked = [LOCKED] * len(LEVELS)
        self.unlocked[0] = UNLOCKED            # 原版 PROTO1 一开始就解锁
        self.times = {}
        self.parts = {}
        self.solutions = {}
        self.scenes = []
        self.custom = []                       # 原版 save.data.custom：32 段关卡串
        self.load()

    def load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return
        for name, state in d.get("unlocked", {}).items():
            idx = next((lv.index for lv in LEVELS if lv.name == name), None)
            if idx is not None:
                self.unlocked[idx] = int(state)
        self.times = {k: int(v) for k, v in d.get("times", {}).items()}
        self.parts = {k: int(v) for k, v in d.get("parts", {}).items()}
        self.solutions = dict(d.get("solutions", {}))
        self.scenes = list(d.get("scenes", []))
        self.custom = list(d.get("custom", []))
        self._upgrade_solutions()

    def _upgrade_solutions(self):
        """老存档一关只存一条（裸机器码或分享串，没有 `?lvl=n&code=` 的也有）。
        读进来时一律改成一关一条历史，顺便按标准次序重排机器码——串化次序不同、
        布局相同的两条以后就能认成同一条。"""
        idx_of = {lv.name: lv.index for lv in LEVELS}
        for slot, code in enumerate(self.custom_codes()):       # 自定义关也要认名字
            spec = custom.parse(code) if code else None
            if spec:
                idx_of.setdefault(spec[0].replace("_", " "), CUSTOM_OFFSET + slot)
        for name, val in list(self.solutions.items()):
            idx = idx_of.get(name)
            entries = []
            for raw, ok in self._old_entries(val):
                code = share.code_of(raw)
                if code:
                    entries.append({"code": self.canonical(idx, code), "ok": ok})
            self.solutions[name] = entries[:MAX_HISTORY]

    @staticmethod
    def _old_entries(val):
        """把老形状摊成 (串, 是否通过) 列表；新形状原样过一遍。"""
        if isinstance(val, str):
            return [(val, True)] if val else []
        out = []
        if isinstance(val, list):
            for e in val:
                if isinstance(e, dict) and e.get("code"):
                    out.append((e["code"], bool(e.get("ok", True))))
                elif isinstance(e, str) and e:
                    out.append((e, True))
        return out

    def canonical(self, index, code):
        """把机器码按标准次序重排（`Board.dump()` 先按 y 再按 x，遇到同格覆盖也有定数）。

        同一布局可以有好几种串化次序（元件先写哪个格子都合法），不归一到标准次序，
        同一台机器就会被当成好几条不同的历史。
        """
        if not code:
            return ""
        lv = get(index) if index is not None else None
        if lv is None:
            return code
        try:
            from .tiles import Board
            board = Board(lv.dim)
            n = board.load(code)
            return board.dump() if n else code
        except Exception:                      # noqa: BLE001  码坏了就原样留着，别吞掉
            return code

    def write(self):
        data = {
            "version": "1.30l",
            "unlocked": {LEVELS[i].name: s for i, s in enumerate(self.unlocked) if s},
            "times": self.times,
            "parts": self.parts,
            "solutions": self.solutions,
            "scenes": self.scenes,
            "custom": self.custom_codes(),
        }
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    # ---- 状态 ----
    def beaten(self):
        return {LEVELS[i].name for i, s in enumerate(self.unlocked) if s == BEATEN}

    def is_beaten(self, index):
        return self.unlocked[index] == BEATEN

    def update_unlocks(self):
        beaten = self.beaten()
        for lv in LEVELS:
            if self.unlocked[lv.index] == LOCKED and lv.unlocked_by(beaten):
                self.unlocked[lv.index] = UNLOCKED
        # 隐藏关：前一个隐藏关通关才解锁（原版 BONUS_OFFSET 连锁）
        for i in range(BONUS_OFFSET + 1, BONUS_OFFSET + 3):
            if self.unlocked[i - 1] == BEATEN and self.unlocked[i] == LOCKED:
                self.unlocked[i] = UNLOCKED

    def mark_beaten(self, index, time_units=None, parts=None, solution=None):
        lv = get(index)
        if lv is None or index >= len(self.unlocked):     # 自定义关不进官方进度
            if solution and lv is not None:
                self.record_success(index, solution, write=False)
                self.write()
            return
        self.unlocked[index] = BEATEN
        name = lv.name
        if time_units and (name not in self.times or time_units < self.times[name]):
            self.times[name] = time_units
        if parts and (name not in self.parts or parts < self.parts[name]):
            self.parts[name] = parts
        if solution:
            self.record_success(index, solution, write=False)
        self.update_unlocks()
        self.write()

    # ---- 每关的机器历史（最新在前，只有最前那条可能还没通关）----
    def history(self, index):
        """这一关的全部历史，最新在前。每条是 {"code": 机器码, "ok": 是否通关}。

        存档是手改过、还是老版本的字符串，这里都容得下（当成一条通过的）。
        """
        lv = get(index)
        if lv is None:
            return []
        val = self.solutions.get(lv.name)
        if isinstance(val, str):
            return [{"code": share.code_of(val), "ok": True}] if val else []
        if not isinstance(val, list):
            return []
        return [dict(e) for e in val if isinstance(e, dict) and "code" in e]

    def _set_history(self, index, entries):
        lv = get(index)
        if lv is None:
            return
        self.solutions[lv.name] = entries[:MAX_HISTORY]

    def save_solution(self, index, solution):
        """盘上现在的这台机器（**还没通关**）。

        有变化就在最前面插一条「尚未通过」；原来最前面那条也是没通过的就地替换，
        所以全关最多只有一条没通过的串，老的一条条都是通了关的。
        """
        lv = get(index)
        if lv is None:
            return False
        code = self.canonical(index, solution or "")
        if not code:
            return False                       # 空盘面不算一台机器，不留历史
        entries = self.history(index)
        if entries and not entries[0]["ok"]:
            if entries[0]["code"] == code:
                return False
            entries[0] = {"code": code, "ok": False}
        elif entries and entries[0]["code"] == code:
            return False                       # 就是最新那条通了关的，没动
        else:
            entries.insert(0, {"code": code, "ok": False})
        self._set_history(index, entries)
        self.write()
        return True

    def record_success(self, index, solution, write=True):
        """腿跑通了：把这条提到最前并标成通过。

        「同一布局只存一条」就落在这里——跟全部历史比，有过一模一样的就把老的那条
        提上来（删掉老位置的副本），没有才插新的。
        """
        lv = get(index)
        if lv is None:
            return False
        code = self.canonical(index, solution or "")
        if not code:
            return False
        entries = [e for e in self.history(index) if e["code"] != code]
        entries.insert(0, {"code": code, "ok": True})
        self._set_history(index, entries)
        if write:
            self.write()
        return True

    def settle(self, index):
        """离开这一关时收尾：最新那条要是没通过、又跟某条老的成功串是同一布局，
        就把老串提上来标成通过，不重复存。返回是否真的动了历史。"""
        lv = get(index)
        if lv is None:
            return False
        entries = self.history(index)
        if not entries or entries[0]["ok"]:
            return False
        code = entries[0]["code"]
        match = next((i for i in range(1, len(entries))
                      if entries[i]["code"] == code and entries[i]["ok"]), None)
        if match is None:
            return False                       # 没有相同的旧串：就留着当「尚未通过」
        entries.pop(match)
        entries[0] = {"code": code, "ok": True}
        self._set_history(index, entries)
        self.write()
        return True

    def solution(self, index):
        """这一关当前（最新那条）的分享串；没有历史就是空串。"""
        lv = get(index)
        if lv is None:
            return ""
        entries = self.solutions.get(lv.name) or []
        return share.make(index, entries[0]["code"]) if entries else ""

    # ---- 自定义关卡（原版 save.data.custom：CUSTOM_MAX 段关卡串）
    def custom_codes(self):
        codes = list(self.custom[:CUSTOM_MAX])
        codes += [""] * (CUSTOM_MAX - len(codes))
        return codes

    def set_custom(self, slot, code):
        codes = self.custom_codes()
        codes[slot] = code or ""
        self.custom = codes
        self.write()

    # ---- 已看过的过场（原版 save.data.scenes：6 项）
    # 0=序章 1=分支 2=输出 3=颜色 4=二进制 5=结尾那封信
    def scene_seen(self, i):
        return bool(self.scenes[i]) if 0 <= i < len(self.scenes) else False

    def mark_scene(self, i):
        while len(self.scenes) <= i:
            self.scenes.append(False)
        if not self.scenes[i]:
            self.scenes[i] = True
            self.write()

    def total_beaten(self):
        return sum(1 for s in self.unlocked[:MAIN_COUNT] if s == BEATEN)
