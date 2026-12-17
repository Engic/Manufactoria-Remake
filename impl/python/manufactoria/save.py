"""存档：解锁进度、最好成绩、每关的机器历史（原版 FlxSave 里的 unlocked / time / components / levels）。

每关存的是**一串历史**，最新的在最前：
`"solutions": {"关名": [{"code": "?lvl=3&code=...", "ok": true}, ...]}`。
存进去的串一律带 `?lvl=n&code=` 前缀（老记录没前缀的，读进来时补上正确关卡号）。
这个文件叫 `Manufactoria-Save.json`，**从不读别人的 `save.json`**：没有就新建一份。
老串都必须是通了关的，只有最新的那一条可能还是「尚未通过」的半成品。同一布局只留一条：机器码按标准次序（`Board.dump()` 的
格子排序）写，元件摆法相同的机器不会因为串化次序不同而重复存。
"""

import json
import os

from . import custom, share
from .levels import BONUS_OFFSET, CUSTOM_MAX, CUSTOM_OFFSET, LEVELS, MAIN_COUNT, get

LOCKED, UNLOCKED, BEATEN = 0, 1, 2

SAVE_NAME = "Manufactoria-Save.json"       # 只认这个名字：别人的 save.json 一律不碰
# 存档里可改的设置项：
#   max_history —— 一关留几条历史；0 = 不限，负数/写坏回落 60
#   bgm / sfx   —— 主菜单左下角两个开关（背景音乐 / 音效）；缺省或写坏都算开
#   bgm_volume  —— BGM 相对音量百分比（0..100，默认 100，写坏/越界按夹紧/默认算）
DEFAULT_SETTINGS = {"max_history": 60, "bgm": True, "sfx": True, "bgm_volume": 100}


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
        self.settings = dict(DEFAULT_SETTINGS)  # 存档里可改的设置项（见 README）
        self.load()

    # ---- 设置项 ----
    @property
    def max_history(self):
        """一关最多留几条历史。改存档里的 settings.max_history，重开生效。

        0 = 不设上限（想留多少留多少）；负数、写坏、写不下的值一律回落 60。
        """
        try:
            n = int(self.settings.get("max_history", 60))
        except (TypeError, ValueError, OverflowError):
            return 60
        return n if n >= 0 else 60

    @staticmethod
    def _flag(v):
        """设置项里的布尔值：缺省/写坏一律算开；认 0/false/off/no 为关。"""
        if v is None:
            return True
        if isinstance(v, str):
            return v.strip().lower() not in ("0", "false", "off", "no", "")
        return bool(v)

    @property
    def bgm_enabled(self):
        """settings.bgm：背景音乐开关（主菜单左下角）。"""
        return self._flag(self.settings.get("bgm", True))

    @property
    def sfx_enabled(self):
        """settings.sfx：音效开关（主菜单左下角，含循环底噪）。"""
        return self._flag(self.settings.get("sfx", True))

    @property
    def bgm_volume(self):
        """settings.bgm_volume：BGM 相对音量百分比（0..100，默认 100）。

        写坏/缺省回落 100；越界夹紧（负数当 0，超过 100 当 100）。主菜单音量阶梯
        每次滑到一档都会写盘，存的是 10 的倍数。
        """
        try:
            v = int(round(float(self.settings.get("bgm_volume", 100))))
        except (TypeError, ValueError, OverflowError):
            return 100
        return max(0, min(100, v))

    def set_setting(self, key, value):
        """改一项设置并立即写盘（主菜单两个声音开关和音量阶梯走这里）。"""
        self.settings[key] = value
        self.write()

    def _trim(self, entries):
        """按上限截断历史：0（或负，理论上不会）表示不设上限。"""
        n = self.max_history
        return entries if n <= 0 else entries[:n]

    def load(self):
        path = self.path
        if not os.path.exists(path):
            self.write()                       # 没有存档：就地新建一份，设置项就是默认值
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return
        self._reset()                          # 读之前先清干净，免得留着上一次的
        for name, state in d.get("unlocked", {}).items():
            idx = next((lv.index for lv in LEVELS if lv.name == name), None)
            if idx is not None:
                self.unlocked[idx] = int(state)
        self.times = {k: int(v) for k, v in d.get("times", {}).items()}
        self.parts = {k: int(v) for k, v in d.get("parts", {}).items()}
        self.solutions = dict(d.get("solutions", {}))
        self.scenes = list(d.get("scenes", []))
        self.custom = list(d.get("custom", []))
        st = d.get("settings")
        if isinstance(st, dict):
            self.settings.update({k: st[k] for k in DEFAULT_SETTINGS if k in st})
        self._upgrade_solutions()
        self._tidy()                           # 老存档里可能留着已删自定义关的残渣

    def _reset(self):
        """回到刚开局的状态（只动会在存档里出现的那几项）。"""
        self.unlocked = [LOCKED] * len(LEVELS)
        self.unlocked[0] = UNLOCKED
        self.times, self.parts, self.solutions = {}, {}, {}
        self.scenes, self.custom = [], []
        self.settings = dict(DEFAULT_SETTINGS)

    # ---- 关卡与 solutions 的对齐 ----
    def _index_of(self):
        """关名 → 关卡编号：官方关用 `LEVELS` 的顺序，自定义关用 `CUSTOM_OFFSET + 槽位`。"""
        idx_of = {lv.name: lv.index for lv in LEVELS}
        for slot, code in enumerate(self.custom_codes()):
            spec = custom.parse(code) if code else None
            if spec:
                idx_of.setdefault(spec[0].replace("_", " "), CUSTOM_OFFSET + slot)
        return idx_of

    def _tidy(self):
        """把 `solutions` 收拾干净：删掉已经不存在了的关（自定义关被删/被换掉时最容易留渣），
        再按关卡编号递增排序，存档里读起来就是 1、2、3… 一路往下。

        只认「官方关 + 现在还在的自定义关」这两个来源，别的名字一律算残渣。
        """
        idx_of = self._index_of()
        for name in [n for n in self.solutions if n not in idx_of]:
            self.solutions.pop(name, None)
            self.times.pop(name, None)
            self.parts.pop(name, None)
        order = sorted(self.solutions, key=lambda n: (idx_of[n], n))
        self.solutions = {n: self.solutions[n] for n in order}
        for attr in ("times", "parts"):         # 这两张表也跟着排，存档读起来一顺到底
            d = getattr(self, attr)
            known = sorted((n for n in d if n in idx_of), key=lambda n: (idx_of[n], n))
            rest = [n for n in d if n not in idx_of]
            setattr(self, attr, {n: d[n] for n in known + rest})

    def _upgrade_solutions(self):
        """老存档一关只存一条（裸机器码或分享串，没有 `?lvl=n&code=` 的也有）。
        读进来时一律改成一关一条历史、串一律补成 `?lvl=n&code=` 分享串（关卡号按关名
        查出来），顺便按标准次序重排机器码——串化次序不同、布局相同的两条以后就能
        认成同一条。"""
        idx_of = {lv.name: lv.index for lv in LEVELS}
        for slot, code in enumerate(self.custom_codes()):       # 自定义关也要认名字
            spec = custom.parse(code) if code else None
            if spec:
                idx_of.setdefault(spec[0].replace("_", " "), CUSTOM_OFFSET + slot)
        for name, val in list(self.solutions.items()):
            idx = idx_of.get(name)
            entries = []
            for raw, ok in self._old_entries(val):
                raw_lvl, code = share.parse(raw)
                if not code:
                    continue
                lvl = idx if idx is not None else raw_lvl
                if lvl is None:
                    entries.append({"code": raw, "ok": ok})     # 认不出的关：原样留着
                    continue
                entries.append({"code": share.make(lvl, self.canonical(lvl, code)),
                                "ok": ok})
            self.solutions[name] = self._trim(entries)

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

    @staticmethod
    def _machine(entry):
        """历史条目的机器码（条目里存的是 `?lvl=n&code=...` 分享串）。"""
        return share.code_of(entry.get("code", "")) if entry else ""

    def write(self):
        self._tidy()
        data = {
            "version": "1.30l",
            "settings": dict(DEFAULT_SETTINGS, **self.settings),
            "unlocked": {LEVELS[i].name: s for i, s in enumerate(self.unlocked) if s},
            "times": self.times,
            "parts": self.parts,
            "solutions": self.solutions,
            "scenes": self.scenes,
            "custom": self.custom_codes(),
        }
        d = os.path.dirname(self.path)
        if d:
            os.makedirs(d, exist_ok=True)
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
        """这一关的全部历史，最新在前。每条是 {"code": "?lvl=n&code=...", "ok": 是否通关}。

        存档是手改过、还是老版本的字符串，这里都容得下：一律补成带 `?lvl=n&code=`
        的分享串（关卡号按关名来），机器码按标准次序重排。
        """
        lv = get(index)
        if lv is None:
            return []
        out = []
        for raw, ok in self._old_entries(self.solutions.get(lv.name)):
            _lvl, code = share.parse(raw)
            if not code:
                continue
            out.append({"code": share.make(index, self.canonical(index, code)), "ok": ok})
        return out

    def _set_history(self, index, entries):
        lv = get(index)
        if lv is None:
            return
        self.solutions[lv.name] = self._trim(entries)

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
        text = share.make(index, code)
        entries = self.history(index)
        if entries and not entries[0]["ok"]:
            if self._machine(entries[0]) == code:
                return False
            entries[0] = {"code": text, "ok": False}
        elif entries and self._machine(entries[0]) == code:
            return False                       # 就是最新那条通了关的，没动
        else:
            entries.insert(0, {"code": text, "ok": False})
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
        entries = [e for e in self.history(index) if self._machine(e) != code]
        entries.insert(0, {"code": share.make(index, code), "ok": True})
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
        code = self._machine(entries[0])
        match = next((i for i in range(1, len(entries))
                      if self._machine(entries[i]) == code and entries[i]["ok"]), None)
        if match is None:
            return False                       # 没有相同的旧串：就留着当「尚未通过」
        entries.pop(match)
        entries[0] = {"code": share.make(index, code), "ok": True}
        self._set_history(index, entries)
        self.write()
        return True

    def solution(self, index):
        """这一关当前（最新那条）的分享串；没有历史就是空串。"""
        lv = get(index)
        if lv is None:
            return ""
        entries = self.history(index)
        return entries[0]["code"] if entries else ""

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
