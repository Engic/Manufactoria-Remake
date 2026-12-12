"""存档：解锁进度、最好成绩、每关的机器存档码（原版 FlxSave 里的 unlocked / time / components / levels）。"""

import json
import os

from .levels import BONUS_OFFSET, CUSTOM_MAX, LEVELS, MAIN_COUNT, get

LOCKED, UNLOCKED, BEATEN = 0, 1, 2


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
                self.solutions[lv.name] = solution
            return
        self.unlocked[index] = BEATEN
        name = lv.name
        if time_units and (name not in self.times or time_units < self.times[name]):
            self.times[name] = time_units
        if parts and (name not in self.parts or parts < self.parts[name]):
            self.parts[name] = parts
        if solution:
            self.solutions[name] = solution
        self.update_unlocks()
        self.write()

    def save_solution(self, index, solution):
        lv = get(index)
        if lv is None:
            return
        self.solutions[lv.name] = solution
        self.write()

    def solution(self, index):
        lv = get(index)
        return self.solutions.get(lv.name, "") if lv is not None else ""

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
