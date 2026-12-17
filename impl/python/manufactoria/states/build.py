"""建造界面：工具面板、摆放、选区、撤销栈、跑之前的一切。"""


import pygame

from .. import assets, audio, keys, ui

from ..levels import BASIC, COLOR, FULL, PROTO, WRITING, get as get_level, is_custom, label
from ..tiles import (
    GRID, LEFT, DOWN, UP, RIGHT, BluePusher, BlueRedPuller, Board, Belt, Bridge,
    Destination, GreenPusher, GreenYellowPuller, RedPusher, Source, YellowPusher)

from .base import State, tool_available
from .constants import NO_TOOL
from .render import brush_icon, draw_board_paper, draw_selection_mask, draw_tiles


PALETTE = [
    # (x, y, 元件类, 快捷键数字, 需要的工具档)
    (2, 4, GreenPusher, 7, COLOR),
    (29, 4, YellowPusher, 8, COLOR),
    (55, 4, GreenYellowPuller, 9, FULL),
    (2, 40, BluePusher, 4, WRITING),
    (29, 40, RedPusher, 5, WRITING),
    (55, 40, BlueRedPuller, 6, BASIC),
    (2, 76, Belt, 1, PROTO),
]


class BuildState(State):
    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.level = get_level(index)
        if app.board is None or app.board.dim != self.level.dim:
            app.board = Board(self.level.dim)
        self.board = app.board
        # 进盘面的默认工具：见 idle_tool()。以前默认 tool=None 是"删除模式"，
        # 一进盘面随手点一下就把元件删了。
        self.tool = self.idle_tool()
        self.facing = LEFT
        self.flip = False
        self.selected = None        # (x, y) 选中的主格（多选时是第一个）
        self.sel = []               # 多选：选中的格子列表，顺序 = 拖放时的对应顺序
        self.sel_carry = None       # 整组刚体转 90° 后：[(格子, 元件)]，件已从盘上拿起
        self.sel_home = None        # 拿起前的原位，放不下时整组退回这里
        self.drag = None            # 选择手势：move（搬整组）/ pick（点选与框选）
        self.dragging = False
        self.last_cell = None
        self.tooltip = ui.Tooltip()
        self.buttons = []
        self.palette_hits = []
        self.autosave = 0.0
        # undo/redo：整盘存档码快照，底 = 第一次进这一关时的机器。
        # 进出运行/自编输入/帮助/存档这些下级界面不会重置它——只有从菜单重新进关才重来
        # （`Game.open_level()` 负责把这一关的栈清掉）。
        keep = app.undo_keep.get(index)
        if keep is None:
            self.undo_stack = [self.board.dump()]
            self.redo_stack = []
        else:
            self.undo_stack, self.redo_stack = keep
        app.undo_keep[index] = (self.undo_stack, self.redo_stack)

    def update(self, dt):
        # 原版 BuildState 每 15 秒自动存一次机器
        self.autosave += dt
        if self.autosave >= 15.0:
            self.autosave = 0.0
            self.app.save_board()
        self.poll_direction()

    def poll_direction(self):
        """兜底：原版是 FlxG.keys 查询物理键状态，不靠按键事件。

        中文输入法激活或窗口刚获得焦点时，KEYDOWN 可能根本进不来（WASD
        看起来完全失灵）。这里每帧直接读键盘状态补朝向：幂等（只赋值，
        不累积旋转），所以按住不放也不会转飞。选中元件时同样按这个规则给
        选区改朝向——和手里拿着件时的 WASD 完全一致。
        """
        if self.tool in (None, "garbage"):
            return
        for ch, face in (("a", LEFT), ("w", UP), ("s", DOWN), ("d", RIGHT)):
            if keys.held(ch):
                if self.sel_carry is not None or len(self.sel) > 1:
                    continue            # 多选/整组转过之后不跟着 WASD 各自转向
                if self.sel:
                    self.set_facing(face)
                elif self.tool != "select":
                    self.facing = face

    def enter(self):
        audio.bgm("bgm_build")
        # 原版 BuildState.create 里 MALEVOLENCE_TIME = 0：回到盘面就得重扫，
        # 否则改了机器还拿旧成绩、旧反例跑，等于白扫。
        self.app.malevo = None
        self.buttons = []
        # 动作按钮（原版 BuildState.create）
        self.run_btn = ui.Button((3, 112, 20, 20), assets.ui("run.png"), "Run!",
                                   "Run your machine! See if it works!")
        self.input_btn = ui.Button((28, 112, 20, 20), assets.ui("edit.png"), "Input!",
                                     "Create your own set of input! Experiment with your machine!")
        self.save_btn = ui.Button((53, 112, 20, 20), assets.ui("floppy.png"), "Save / Load!",
                                    "Copy this machine's code to the clipboard, or paste "
                                    "somebody else's code in!")
        self.help_btn = ui.Button((54, 215, 20, 20), assets.ui("huh.png"), "Help!",
                                    "Confused about controls? Want advanced techniques? Well...")
        self.clear_btn = ui.Button((29, 215, 20, 20), assets.ui("clear.png"), "Clear!",
                                     "Erase the current machine! Destroy all parts! Permament! Be careful!")
        self.menu_btn = ui.Button((5, 215, 20, 20), assets.ui("back.png"), "Main Menu!",
                                    "Return to Main Menu! (Choose another level?)")
        # undo/redo：和右侧旋转列同尺寸（16×16）、同款板子（黑边 + 内圈白边），
        # 排在 CCW(128) 正下方：组内节距 24 和上面那组一样，与上组之间留 16。
        self.undo_btn = ui.Button((79, 160, 16, 16), assets.ui("undo.png"), "Undo!",
                                    "Step back one change! Back to how the level started, if you keep going.")
        self.redo_btn = ui.Button((79, 184, 16, 16), assets.ui("redo.png"), "Redo!",
                                    "Put back the change you just undid!")
        self.buttons = [self.run_btn]
        # 原版：Input 按钮要 PROTO2（第 2 关）通关后才出现，而且自定义关没有
        if self.app.save.is_beaten(1) and not is_custom(self.index):
            self.buttons.append(self.input_btn)
        self.buttons += [self.save_btn, self.help_btn, self.clear_btn, self.menu_btn,
                         self.undo_btn, self.redo_btn]
        # 工具格：位置固定，先把命中区域建好（不用等第一次绘制）
        self.palette_hits = [(pygame.Rect(x, y, 19, 19), cls, need, hot)
                             for x, y, cls, hot, need in PALETTE]
        self.palette_hits.append((pygame.Rect(29, 76, 19, 19), "select", PROTO, 2))
        self.palette_hits.append((pygame.Rect(55, 76, 19, 19), "garbage", PROTO, 3))
        # 旋转/翻转（只在选中或拿着分支器时可用）。四格：上面两个转向、下面两个
        # 镜像；和下面的 undo/redo 用同一套节距 24（16 的图标 + 8 的缝），两组之间
        # 留 16 分出一组。多出来的那一格只能往上长（第一格从 80 提到 56），
        # 不然就把 undo/redo 挤下去了。
        self.cw_btn = ui.Button((79, 56, 16, 16), assets.ui("cw_button.png"), "Rotate CW!",
                                  "Rotate the current selection clockwise by 90 degrees! (E)")
        self.ccw_btn = ui.Button((79, 80, 16, 16), assets.ui("ccw_button.png"), "Rotate CCW!",
                                   "Rotate the current selection counterclockwise by 90 degrees! (Q)")
        self.flip_btn = ui.Button((79, 104, 16, 16), assets.ui("flip_button.png"), "Flip H!",
                                    "Flip the current selection horizontally! (H)")
        # 竖直翻转的图标没有现成的：把水平那张精确转 90°（Art.rotate 对 90 的整数倍
        # 是像素级精确旋转），比新画一张更不容易走样。
        self.flipv_btn = ui.Button((79, 128, 16, 16),
                                     assets.ui("flip_button.png").rotate(90), "Flip V!",
                                     "Flip the current selection vertically! (V)")
        self.side_buttons = (self.cw_btn, self.ccw_btn, self.flip_btn, self.flipv_btn)

    # ---- 输入 ----
    def idle_tool(self):
        """空手时手里的东西：选择模式（选择工具一直都有，不按通关解锁）。

        以前空手 = tool=None = 删除模式，点一下盘面就删件，太容易误删；
        真正的删除只走垃圾工具（tool=None 只由它显式设置）。
        """
        return "select"

    def cell_at(self, pos):
        x, y = pos[0] // GRID, pos[1] // GRID
        return (x, y) if self.board.in_bounds(x, y) else None

    def cursor_name(self):
        """照原版 BuildState.updateCursor + SelectTool 的优先级挑光标。

        - 正在框选 / 拖放整组 / 刚体转过的件还提在手上 → 抓握
        - 选择工具：格子外是指向手，压在自己选中的格子上是整组移动，其余是准星
        - 删格工具与拿着件：压在有元件的格子上（出入口除外）→ 不可放置
        - 拿着件压在空格上 → 抓握；其余 → 指向手
        """
        if self.drag or self.sel_carry is not None:
            return "clench"
        if self.tool == NO_TOOL:              # 空手态：只有普通箭头，点盘面没反应
            return "point"
        cell = self.cell_at(self.app.mouse)
        occ = self.board.get(*cell) if cell else None
        solid = occ is not None and not isinstance(occ, (Source, Destination))
        if self.tool == "select":
            if cell is None:
                return "point"
            if self.sel and cell in self.sel:
                return "move"
            return "select"
        if solid:
            return "x"
        if self.tool is None:                 # 删除模式，空格子上没什么可指
            return "point"
        return "clench" if cell else "point"

    def hint_text(self):
        """底部那行提示（原版 toolText）。"""
        if self.tool is None:
            return "Click or drag to delete components!"
        if self.tool == NO_TOOL:
            return "No tool in hand — click a tool on the left!"
        if self.tool == "select":
            if self.sel_carry is not None or len(self.sel) > 1:
                return "Q/E = turn the group; H/V = flip; drag moves; Del deletes!"
            if self.sel:
                return "Drag to move; W/A/S/D = face, H/V = flip, Del deletes!"
            return "Click a component, or drag a box over several! Ctrl = add/remove"
        if self.tool is Belt:
            return "Click or drag to place; shift-click to bridge!"
        if self.tool in (BlueRedPuller, GreenYellowPuller):
            return "Click to place; H/V to flip!"
        return "Click to place!"

    def select_tool(self, cls):
        if self.tool is cls and cls != "select":
            self.tool = self.idle_tool()      # 再点一次 = 放下手里的件，回选择模式
            self.settle_selection()
            return
        self.settle_selection()
        self.tool = cls

    def pick_tool(self, cls):
        """工具格点选。select 是选中工具，garbage 是「进删除模式」。

        选择工具是 toggle：默认就在选择态，再点一次回到空手态（NO_TOOL），
        盘面点不动、只剩悬停气泡；再点一次又回到选择态。
        """
        before = self.tool
        if cls == "select":
            self.settle_selection()
            self.tool = NO_TOOL if self.tool == "select" else "select"
        elif cls == "garbage":
            self.settle_selection()
            self.tool = None                  # 原版 GarbageButton
        else:
            self.select_tool(cls)
        if self.tool != before:
            audio.play("tool_select")

    # ---- 选区 ----
    def set_selection(self, cells):
        self.sel = [tuple(c) for c in cells]
        self.selected = self.sel[0] if self.sel else None

    def sel_items(self):
        """选区的 [(格子, 元件)]：没转过时件还在盘上，转过之后在 sel_carry 里。"""
        if self.sel_carry is not None:
            return list(self.sel_carry)
        out = []
        for c in self.sel:
            t = self.board.get(*c)
            if t is not None:
                out.append((tuple(c), t))
        return out

    def begin_carry(self):
        """把整组从盘上"拿起来"（进 sel_carry），并记住原位，好在放不下时整体退回。"""
        if self.sel_carry is not None:
            return
        items = self.sel_items()
        for c, _t in items:
            self.board.cells.pop(c, None)
        self.sel_carry = items
        # 原位快照连朝向（和分支器的 flip 位）一起记：刚体转向/镜像都是直接改
        # part.facing / part.flip 的，退回时必须一起还原，否则位置回来了、
        # 每个件还是转过（翻过）的样子。
        self.sel_home = [(c, t, [(getattr(p, "facing", None), getattr(p, "flip", None))
                                 for p in self._each_part(t)])
                         for c, t in items]
        self.set_selection([c for c, _t in items])

    def carry_ok_at(self, off=(0, 0)):
        """手上那一组整体再挪 off 格，放得回盘里吗：都在盘内、不互相压、也不压别的件。"""
        if self.sel_carry is None:
            return True
        cells = [(x + off[0], y + off[1]) for (x, y), _t in self.sel_carry]
        if len(set(cells)) != len(cells):        # 自己跟自己重叠
            return False
        for c in cells:
            if not self.board.in_bounds(*c) or self.board.get(*c) is not None:
                return False
        return True

    def carry_ok(self):
        """拿起来的这一组现在放得回盘里吗（原地判定）。"""
        return self.carry_ok_at((0, 0))

    def settle_selection(self):
        """放下拿起来的整组：放得下就落盘，放不下就整组退回转之前的位置。"""
        if self.sel_carry is None:
            self.set_selection([])
            return
        items, home = self.sel_carry, self.sel_home
        if self.carry_ok():
            for c, t in items:
                self.board.cells[c] = t
        else:
            for c, t, snap in home:
                for p, (f, fl) in zip(self._each_part(t), snap):
                    if f is not None and hasattr(p, "facing"):
                        p.facing = f
                    if fl is not None and hasattr(p, "flip"):
                        p.flip = fl
                self.board.cells[c] = t
            self.app.say("No room there!", 1.2)
            audio.play("error")
        self.sel_carry = None
        self.sel_home = None
        self.set_selection([])

    def cancel_selection(self):
        """Esc 的第一层：取消选区，但留在棋盘上。

        整组还提在手上 → 一律放回**原位并还原朝向**（不落盘、不留历史，等于没动过）；
        选区还在盘上 → 清空选区。
        返回 True 表示确实取消掉了一个选区；False 表示盘面上没有选区（这时候 Esc 才退关卡）。
        手里从工具格取出的件不算选区：那种状态下 Esc 照旧退关卡。
        """
        if self.sel_carry is None and not self.sel:
            return False
        self.drag = None                           # 正在拖也一起收掉
        self.dragging = False
        if self.sel_carry is not None:
            if self.sel_home:
                for c, t, snap in self.sel_home:
                    for p, (f, fl) in zip(self._each_part(t), snap):
                        if f is not None and hasattr(p, "facing"):
                            p.facing = f
                        if fl is not None and hasattr(p, "flip"):
                            p.flip = fl
                    self.board.cells[c] = t
            else:                                  # 没有 home 快照（不该出现）：按现位置放回
                for c, t in self.sel_carry:
                    self.board.cells[c] = t
            self.sel_carry = None
            self.sel_home = None
            self.set_selection([])
            return True
        if self.sel:
            self.set_selection([])
            return True
        return False

    def rotate_pivot(self):
        """整组转 90° 的旋转中心（逻辑像素坐标，一格 = GRID 见方）。

        原则上就是选区包围盒的正中心。中心落在**格子中心**或**格子线交叉点**上时，
        90° 转完每一格还是整格；只有正好落在某条格子边线的**中点**上（一边在格子
        中心、另一边在格线上）才会转出半格坐标，这时挪半个格子让它落到整格上：

        - 中心在水平线上 → 往左挪半格，落到格子线交叉点；
        - 中心在竖直线上 → 往右挪半格，落到格子中心。

        这么挪完，连续转两次就等于绕真正的中心转 1/2 圈（转四次回到原样），
        不需要记任何"上一次的轴"。
        """
        xs = [c[0] for c, _t in self.sel_items()]
        ys = [c[1] for c, _t in self.sel_items()]
        half = GRID // 2
        cx = (min(xs) + max(xs) + 1) * half          # 包围盒中心
        cy = (min(ys) + max(ys) + 1) * half
        if cy % GRID == 0 and cx % GRID == half:     # 在水平线上（边线中点）
            cx -= half
        elif cx % GRID == 0 and cy % GRID == half:   # 在竖直线上（边线中点）
            cx += half
        return cx, cy

    def rotate_selection(self, delta):
        """Q/E：把整个选区当刚体绕选区中心转 90°——位置和朝向一起转。

        转完可能自己重叠或压到别的件／出界：先允许，取消选择时再判定，
        还放不下就整组退回转之前的位置（见 settle_selection）。
        """
        if not self.sel:
            return
        self.begin_carry()
        cx, cy = self.rotate_pivot()
        half = GRID // 2
        out = []
        for (x, y), tile in self.sel_carry:
            # 按格子中心算偏移再转：屏幕坐标 y 朝下时，顺时针 90° 是 (u, v) -> (-v, u)。
            # 旋转中心是整格或交叉点时，结果必然还是整格（见 rotate_pivot）。
            u = (x * GRID + half) - cx
            v = (y * GRID + half) - cy
            if delta > 0:                                    # 顺时针（屏幕坐标 y 朝下）
                nu, nv = -v, u
            else:
                nu, nv = v, -u
            nx = (cx + nu - half) // GRID
            ny = (cy + nv - half) // GRID
            for p in self._each_part(tile):
                if hasattr(p, "facing"):
                    p.facing = (p.facing + (1 if delta > 0 else -1)) % 4
            out.append(((nx, ny), tile))
        self.sel_carry = out
        self.set_selection([c for c, _t in out])

    def selectable(self, x, y):
        tile = self.board.get(x, y)
        return tile is not None and not isinstance(tile, (Source, Destination))

    def box_cells(self, a, b):
        """一个矩形范围内能选的格子（出入口不算），按行优先排序。"""
        x0, x1 = sorted((a[0], b[0]))
        y0, y1 = sorted((a[1], b[1]))
        return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
                if self.selectable(x, y)]

    def toggle_selection_cells(self, cells):
        """Ctrl 多选：碰到已经选中的就反选，否则加进来。"""
        cur = list(self.sel)
        for c in cells:
            c = tuple(c)
            if c in cur:
                cur.remove(c)
            else:
                cur.append(c)
        self.set_selection(cur)

    def can_move_to(self, off):
        """选区整体平移 off 格是否放得下：每一格都得在盘内、且空格或本来就在选区里。"""
        dx, dy = off
        if self.sel_carry is not None:
            cells = [(x + dx, y + dy) for (x, y), _t in self.sel_carry]
            if len(set(cells)) != len(cells):
                return False
            return all(self.board.in_bounds(*c) and self.board.get(*c) is None for c in cells)
        mine = set(self.sel)
        for x, y in self.sel:
            t = (x + dx, y + dy)
            if not self.board.in_bounds(*t):
                return False
            if t in mine:
                continue
            if self.board.get(*t) is not None:
                return False
        return True

    def move_selection(self, off):
        """把整个选区平移 off 格。只有**全部**目标格都能放下才动手；
        任何一格放不下就整体不动（元件留在原位），返回 False。"""
        dx, dy = off
        if not self.sel or (dx, dy) == (0, 0):
            return True
        if self.sel_carry is not None:            # 拿起中的整组随便挪，落不落得下等松手再判
            self.sel_carry = [((x + dx, y + dy), t) for (x, y), t in self.sel_carry]
            self.set_selection([c for c, _t in self.sel_carry])
            return True
        if not self.can_move_to(off):
            return False
        targets = [(x + dx, y + dy) for x, y in self.sel]
        tiles = [self.board.cells.pop(c) for c in self.sel]
        for t, tile in zip(targets, tiles):
            self.board.cells[t] = tile
        self.set_selection(targets)
        return True

    def place(self, cell):
        x, y = cell
        cur = self.board.get(x, y)
        if self.tool is None:                      # 删除模式
            self.settle_selection()
            if self.board.remove(x, y):
                audio.play("remove_part")
            return
        if self.tool is Belt and cur is not None and isinstance(cur, Belt) \
                and (pygame.key.get_mods() & pygame.KMOD_SHIFT) \
                and cur.facing % 2 != self.facing % 2:
            self.board.cells[cell] = Bridge(facing=(self.facing << 1) + (cur.facing >> 1))
            audio.play("place_part")
            return
        if isinstance(cur, (Source, Destination)):
            return
        if self.tool is Belt:
            tile = Belt(self.facing)
        elif self.tool in (BlueRedPuller, GreenYellowPuller):
            tile = self.tool(self.facing, self.flip)
        else:
            tile = self.tool(self.facing)
        if self.board.put(x, y, tile):
            audio.play("place_part")

    def flip_tool(self, vertical=False):
        """手上的件翻转（原版 BuildButton.flip 的水平版 + 竖直版）。

        一条规则同时管两种镜像：水平翻只动**左右**朝向（偶数朝向 +2）、竖直翻只动
        **上下**朝向（奇数朝向 +2）；分支器另有一个镜像位，两种翻都要切它。
        竖直翻转因此在代数上就是「水平镜像再转 180°」，和 vmirror_parts 一致。
        """
        turn = (self.facing % 2 == 1) if vertical else (self.facing % 2 == 0)
        if self.tool in (BlueRedPuller, GreenYellowPuller):
            self.flip = not self.flip
        elif self.tool is None or self.tool in ("select", NO_TOOL):
            return False
        if turn:
            self.facing = (self.facing + 2) % 4
        return True

    # ---- 选中元件的旋转/翻转（对整个选区生效）----
    @staticmethod
    def _each_part(tile):
        if isinstance(tile, Bridge):
            return (tile.over, tile.under)
        return (tile,)

    def hmirror_parts(self, tile):
        """原版 hmirror：一件左右镜像。分支器换 png_flip 那一版，偶数朝向再 +2。"""
        for p in self._each_part(tile):
            if isinstance(p, (BlueRedPuller, GreenYellowPuller)):
                p.flip = not p.flip
                if p.facing % 2 == 0:
                    p.facing = (p.facing + 2) % 4
            elif hasattr(p, "facing") and p.facing % 2 == 0:
                p.facing = (p.facing + 2) % 4

    def vmirror_parts(self, tile):
        """一件上下镜像：左右镜像再转 180°（原版没有竖直翻转，这是它的等价分解）。

        分支器镜像位照切、朝向再 +2；带子朝上朝下互换、朝左朝右不变。
        """
        self.hmirror_parts(tile)
        for p in self._each_part(tile):
            if hasattr(p, "facing"):
                p.facing = (p.facing + 2) % 4

    def flip_selected(self, vertical=False):
        """选中已放的件翻转（原版 SelectTool.flip → 每个成员 hmirror）。"""
        for _cell, tile in self.sel_items():
            if vertical:
                self.vmirror_parts(tile)
            else:
                self.hmirror_parts(tile)

    def flip_selection(self, vertical=False):
        """H/V：把整个选区当刚体镜像——位置按包围盒对折，朝向跟着一起翻。

        多选时不能各件原地翻：那会把摆好的造型拆散（朝左的还朝左、朝右的翻成朝左，
        相对走向全乱）。整体镜像后每一件的左右关系和朝向同时反，跑起来才是镜像机。
        竖直翻转同理，只是对折线换成包围盒的中横线、朝向按 vmirror 走。
        """
        if not self.sel:
            return
        self.begin_carry()
        xs = [c[0] for c, _t in self.sel_carry]
        ys = [c[1] for c, _t in self.sel_carry]
        left, right = min(xs), max(xs)
        top, bottom = min(ys), max(ys)
        out = []
        for (x, y), tile in self.sel_carry:
            if vertical:
                self.vmirror_parts(tile)
                out.append(((x, top + (bottom - y)), tile))
            else:
                self.hmirror_parts(tile)
                out.append(((left + (right - x), y), tile))
        self.sel_carry = out
        self.set_selection([c for c, _t in out])

    def set_facing(self, face):
        """把选区里每个元件直接朝 face（UP/LEFT/DOWN/RIGHT）——和手里拿着件时按 WASD 一样。

        桥按两个半件的相对关系整体转（同一格里的十字不会塌成一条直线）。
        返回是否真的改动了朝向。
        """
        changed = False
        for cell in self.sel:
            tile = self.board.get(*cell)
            if tile is None:
                continue
            parts = self._each_part(tile)
            head = parts[0]
            if not hasattr(head, "facing"):
                continue
            delta = (face - head.facing) % 4
            if delta:
                changed = True
            for p in parts:
                if hasattr(p, "facing"):
                    p.facing = (p.facing + delta) % 4
        return changed

    def flip_current(self, vertical=False):
        """H/V 和右侧两个镜像按钮共用的入口：选区在翻整组，没选区就翻手里的件。"""
        if self.sel:
            if self.sel_carry is not None or len(self.sel) > 1:
                self.flip_selection(vertical=vertical)   # 多选：整组刚性镜像
            else:
                self.flip_selected(vertical=vertical)    # 原版 SelectTool：单件镜像
            audio.play("flip")
        elif self.flip_tool(vertical=vertical):
            audio.play("flip")

    def rotate(self, delta):
        if self.tool is not None and self.tool not in ("select", NO_TOOL):
            # 原版 BuildState.UIClick → selectedButton.rotateCW()/rotateCCW()：
            # 手里拿的件也能用右侧箭头按钮转
            self.facing = (self.facing + delta) % 4
            audio.play("rotate")
        elif self.sel:
            if len(self.sel) > 1 or self.sel_carry is not None:
                self.rotate_selection(delta)      # 多选 = 整组刚体转 90°
                audio.play("rotate")
                return
            rotated = False
            for cell in self.sel:
                tile = self.board.get(*cell)
                if tile is None:
                    continue
                for p in self._each_part(tile):
                    if hasattr(p, "facing"):
                        p.facing = (p.facing + delta) % 4
                        rotated = True
            if rotated:
                audio.play("rotate")

    def handle(self, e):
        self._on_event(e)
        self.maybe_commit()          # 每个动作结束后看一眼：盘面变了就记一步

    def _on_event(self, e):
        from .entry import entry_state
        pos = self.app.mouse
        if e.type == pygame.KEYDOWN:
            ch = keys.letter(e)          # 认物理键：大写、Caps Lock、Shift 都算
            if pygame.key.get_mods() & pygame.KMOD_CTRL:
                if ch == "z":
                    self.do_undo()
                    return
                if ch == "y":
                    self.do_redo()
                    return
            face = {"a": LEFT, "w": UP, "d": RIGHT, "s": DOWN}.get(ch)
            if face is not None:
                # 和手里拿着件时的 WASD 同一套：W 朝上、A 朝左、S 朝下、D 朝右（绝对朝向，
                # 不是转 90 度）。单选时改那件；多选/整组转过之后 WASD 不管用——那会让
                # 每个件各自转向、把摆好的造型打乱，整组要用 Q/E 刚体转。
                if self.sel_carry is not None or len(self.sel) > 1:
                    pass
                elif self.sel:
                    if self.set_facing(face):
                        audio.play("rotate")
                else:
                    if self.facing != face:
                        audio.play("rotate")
                    self.facing = face
            elif ch == "q":
                self.rotate(-1)
            elif ch == "e":
                self.rotate(1)
            elif ch == "r":
                self.start_run()
            elif e.key in (pygame.K_LEFT, pygame.K_UP, pygame.K_RIGHT, pygame.K_DOWN):
                face = {pygame.K_LEFT: LEFT, pygame.K_UP: UP,
                        pygame.K_RIGHT: RIGHT, pygame.K_DOWN: DOWN}[e.key]
                if self.sel_carry is not None or len(self.sel) > 1:
                    pass
                elif self.sel:
                    if self.set_facing(face):
                        audio.play("rotate")
                else:
                    if self.facing != face:
                        audio.play("rotate")
                    self.facing = face
            elif ch == "h":
                self.flip_current(False)          # 水平翻转（左右镜像）
            elif ch == "v":
                self.flip_current(True)           # 竖直翻转（上下镜像）
            elif e.key in (pygame.K_DELETE, pygame.K_BACKSPACE):
                self.delete_selection()           # 整组删掉（一步 undo 能收回）
            elif e.key == pygame.K_ESCAPE:
                # 有东西可选就先只退一层（取消选区/放下手里的件），空手才退关卡
                if not self.cancel_selection():
                    self.settle_selection()
                    self.app.set_state(entry_state(self.app))
                audio.play("ui_back")
            elif pygame.K_1 <= e.key <= pygame.K_9:
                n = e.key - pygame.K_0
                for x, y, cls, hot, need in PALETTE:
                    if hot == n and tool_available(self.level, need):
                        self.pick_tool(cls)
                # 数字 2/3 是选择工具和垃圾（第 2 关通关后才给）
                if n == 2:
                    self.pick_tool("select")
                elif n == 3:
                    self.pick_tool("garbage")
            return

        if e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 3:                     # 右键：取消/删除
                cell = self.cell_at(pos)
                if cell:
                    if self.board.remove(*cell):
                        audio.play("remove_part")
                    self.set_selection([c for c in self.sel if c != cell])
                else:
                    self.tool = self.idle_tool()      # 点空地 = 放下手里的件，回选择模式
                    self.settle_selection()
                return
            if e.button != 1:
                return
            # 按钮
            for b in self.buttons:
                if b.rect.collidepoint(pos):
                    self.on_button(b)
                    return
            for b in self.side_buttons:
                if b.rect.collidepoint(pos) and (self.tool or self.sel):
                    self.on_rotate(b)
                    return
            # 工具格（藏起来的那格子点了也没反应）
            for rect, cls, need, hot in self.palette_hits:
                if rect.collidepoint(pos):
                    if cls == "select":
                        self.pick_tool(cls)
                    elif cls == "garbage" or tool_available(self.level, need):
                        self.pick_tool(cls)
                    return
            cell = self.cell_at(pos)
            if self.tool == NO_TOOL:
                # 空手态：盘面不接任何动作（元件、选区都不碰），悬停气泡照常
                self.drag = None
                self.dragging = False
                return
            if cell is None:
                # 点到盘面外面：手里拿着件就放下（回选择模式），选着东西就取消选择
                if self.tool not in (None, "select", NO_TOOL):
                    self.tool = self.idle_tool()
                self.settle_selection()           # 整组转过还没落盘的，先收/退
                self.drag = None
                return
            if self.tool == "select" or self.sel_carry is not None:
                self._begin_gesture(cell, bool(pygame.key.get_mods() & pygame.KMOD_CTRL))
                return
            self.place(cell)
            self.dragging = True
            self.last_cell = cell
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            if self.drag:
                self._up_select()
            self.dragging = False
            self.last_cell = None
        elif e.type == pygame.MOUSEMOTION:
            if self.drag:
                self._move_select(pos)
            elif self.dragging:
                cell = self.cell_at(pos)
                if cell and cell != self.last_cell:
                    # 原版 dragClick：拿着带子沿途铺，空着手沿途删，别的件只认单击
                    if self.tool is Belt:
                        self.place(cell)
                    elif self.tool is None:
                        if self.board.remove(*cell):
                            audio.play("remove_part")
                    self.last_cell = cell

    # ---- 选择工具：点选 / 拖动 / 框选 ----
    def _begin_gesture(self, cell, add):
        """左键按在盘面上：起手只有两种手势 —— 「搬」和「改选区」。

        规则固定成一张表，Ctrl 只改一件事（加减而不是替换），其余全都一样：

        | 按下的位置 | 没按 Ctrl | 按着 Ctrl |
        |---|---|---|
        | 已选中的件 | 拖整组（选区不动） | 反选掉这一格；拖出去 = 反选一个框 |
        | 别的件 | 改成只选它，并拖它 | 加进选区；拖出去 = 加一个框 |
        | 空格 / 出入口 | 清空选区，开始拉框 | 选区不变；拖出去 = 加减一个框 |

        两条要点：

        1. **Ctrl 的手势从不搬东西**（Ctrl 是"改选区"，不是"搬东西"）。以前 Ctrl 起手
           也进了同一条拖动分支，单选时按着 Ctrl 想加点东西，稍微一抖就变成了搬件或者
           框掉一片，所以以前"只有已经多选时 Ctrl 加选才像样"。
        2. 选区在**按下时就地算好**（单选 = 一格大的框），拖动过程中只是把框撑大，
           松手不再翻账 —— 这样单击、拖框、Ctrl 加减走的是同一段代码，不会两处对不上。
        """
        on_selected = cell in self.sel
        if self.sel_carry is not None:
            if on_selected and not add:
                self.drag = {"mode": "move", "from": cell, "off": (0, 0)}
                return
            if add and not self.carry_ok():
                return                 # 手上那一组还压着别的件：Ctrl 一律不生效
            base = self._land()        # 落地（放不下就整组退回选择前的位置）
        else:
            base = list(self.sel)
        if add:
            self.drag = {"mode": "pick", "add": True, "a": cell, "b": cell,
                         "base": base}
            self._pick_preview()
            return
        if self.selectable(*cell):
            if not on_selected:
                self.set_selection([cell])
            self.drag = {"mode": "move", "from": cell, "off": (0, 0)}
            return
        self.drag = {"mode": "pick", "add": False, "a": cell, "b": cell, "base": []}
        self._pick_preview()

    def _land(self):
        """把手上那一组落地，返回它最终占的格子（放不下 = 已退回原位）。"""
        if self.sel_carry is None:
            return list(self.sel)
        cells = ([c for c, _t in self.sel_carry] if self.carry_ok()
                 else [c for c, _t, _snap in self.sel_home])
        self.settle_selection()
        return cells

    def _pick_preview(self):
        """按当前手势算选区：没 Ctrl = 框里的件；Ctrl = 在 base 上把框里的件反选一遍。"""
        d = self.drag
        cells = self.box_cells(d["a"], d["b"])
        if not d["add"]:
            self.set_selection(cells)
            return
        self.set_selection(list(d["base"]))
        self.toggle_selection_cells(cells)

    def _drag_offset(self, cell):
        """把位移夹在盘内：整组往外拖到越界之前就停住（松手也就落在那儿）。"""
        dx, dy = cell[0] - self.drag["from"][0], cell[1] - self.drag["from"][1]
        xs = [c[0] for c in self.sel]
        ys = [c[1] for c in self.sel]
        lo_x, hi_x = self.board.x0 - min(xs), self.board.x0 + self.board.dim - 1 - max(xs)
        lo_y, hi_y = self.board.y0 - min(ys), self.board.y0 + self.board.dim - 1 - max(ys)
        return max(lo_x, min(hi_x, dx)), max(lo_y, min(hi_y, dy))

    def _move_select(self, pos):
        cell = self.cell_at(pos)
        if cell is None:
            return
        if self.drag["mode"] == "pick":
            self.drag["b"] = cell
            self._pick_preview()
        else:
            self.drag["off"] = self._drag_offset(cell)

    def _up_select(self):
        d = self.drag
        if d is None:
            return
        if d["mode"] == "pick":
            # 选区在按下与拖动时就地算好了，松手不再翻账（单击/拖框/加减同一段代码）
            self.drag = None
            return
        self.drag = None
        off = d["off"]
        if off != (0, 0):
            if self.move_selection(off):
                audio.play("place_part")
            else:
                self.app.say("No room there!", 1.2)
                audio.play("error")


    # ---- undo / redo ----
    def selecting(self):
        """正在选/正在拖：这一段里不记中间步骤（undo/redo 会先替用户退出选区）。"""
        return bool(self.sel) or self.sel_carry is not None

    def maybe_commit(self):
        """把当前盘面记成一步。选择/拖放/框选过程中不记——整段只算一个原子操作。"""
        if self.selecting() or self.drag or self.dragging:
            return
        cur = self.board.dump()
        if cur != self.undo_stack[-1]:
            self.undo_stack.append(cur)
            self.redo_stack.clear()
            # 布局一变就是这一关的「最新一版」（尚未通过），立刻落盘；跟老串比对、去重
            # 留到退出这一关的时候（Save.settle），中途比会把挪来挪去弄脏历史。
            if getattr(self, "index", None) is not None:
                self.app.save.save_solution(self.index, cur)

    def _restore(self, code):
        for c in [c for c, t in self.board.cells.items()
                  if not isinstance(t, (Source, Destination))]:
            del self.board.cells[c]
        self.board.load(code)
        self.selected = None

    def delete_selection(self):
        """Delete / Backspace：把整个选区删掉。

        刚体转过、还提在手上的那一组（`sel_carry`）直接丢弃——它本来就不在盘上，
        "删掉"就是不再放回去，所以不会退回原位。
        """
        if self.sel_carry is not None:
            self.sel_carry = None
            self.sel_home = None
            self.set_selection([])
            audio.play("remove_part")
            return
        if not self.sel:
            return
        removed = False
        for c in list(self.sel):
            if self.board.remove(*c):
                removed = True
        self.set_selection([])
        if removed:
            audio.play("remove_part")

    def can_undo(self):
        return self.selecting() or len(self.undo_stack) > 1

    def can_redo(self):
        return self.selecting() or bool(self.redo_stack)

    def leave_selection_for_history(self):
        """undo/redo 前先替用户退出选区：放得下就落盘，放不下整组退回选择前的局面。"""
        if self.selecting():
            self.settle_selection()

    def do_undo(self):
        self.leave_selection_for_history()
        self.maybe_commit()
        if len(self.undo_stack) < 2:
            self.app.say("Nothing to undo!", 1.0)
            audio.play("error")
            return
        self.redo_stack.append(self.undo_stack.pop())
        self._restore(self.undo_stack[-1])
        self.app.malevo = None
        audio.play("undo")

    def do_redo(self):
        self.leave_selection_for_history()
        self.maybe_commit()
        if not self.redo_stack:
            self.app.say("Nothing to redo!", 1.0)
            audio.play("error")
            return
        code = self.redo_stack.pop()
        self.undo_stack.append(code)
        self._restore(code)
        self.app.malevo = None
        audio.play("redo")

    def on_rotate(self, b):
        if b is self.cw_btn:
            self.rotate(1)
        elif b is self.ccw_btn:
            self.rotate(-1)
        elif b is self.flipv_btn:
            self.flip_current(True)
        else:
            self.flip_current(False)

    def on_button(self, b):
        from .entry import entry_state
        from .help import HelpState
        from .input_state import InputState
        from .saveload import SaveLoadState
        if b is self.menu_btn:
            self.settle_selection()
            self.app.save_board()
            self.app.set_state(entry_state(self.app))
            audio.play("ui_back")
        elif b is self.help_btn:
            self.settle_selection()
            self.app.set_state(HelpState(self.app, self))
            audio.play("ui_click")
        elif b is self.run_btn:
            self.start_run()
        elif b is self.clear_btn:
            had = self.board.parts_used() > 0 or self.sel_carry is not None
            self.sel_carry = self.sel_home = None
            self.app.board = Board(self.level.dim)
            self.board = self.app.board
            self.set_selection([])
            if had:
                audio.play("remove_part")
        elif b is self.undo_btn:
            self.do_undo()
        elif b is self.redo_btn:
            self.do_redo()
        elif b is self.save_btn:
            # 原版 StateTransitionButton(53, 112, SaveLoadState)
            self.settle_selection()
            self.app.save_board()
            self.app.set_state(SaveLoadState(self.app, self.index))
            audio.play("ui_click")
        elif b is self.input_btn:
            # 原版 StateTransitionButton(28, 112, InputState)
            self.settle_selection()
            self.app.save_board()
            self.app.set_state(InputState(self.app, self.index))
            audio.play("ui_click")

    def start_run(self):
        from .run_state import RunState
        from .verdict import MalevolenceState
        self.settle_selection()
        if self.board.parts_used() == 0:
            self.app.say("Place a few parts first!", 2.0)
            audio.play("error")
            return
        self.app.save_board()
        # 原版自定义关没有 MALEVOLENCE 扫描（malevolenceLength = -1），直接跑
        if self.app.malevo is None and not is_custom(self.index):
            self.app.set_state(MalevolenceState(self.app, self.index))
        else:
            self.app.set_state(RunState(self.app, self.index))

    # ---- 绘制 ----
    def keycap(self, surf, x, y, hot, live=True):
        """快捷键：原版 Hotkey.as —— 12x12 小键盘帽 + 居中数字，不可用时压暗。"""
        cap = assets.ui("hotkey.png")
        cx, cy = x + 3, y + 21
        surf.blit(cap, (cx, cy))
        n = str(hot)
        # 按数字字形自身的高度居中（不能拿行高算，行高含上下留白，看起来会偏下）
        f = assets.font(ui.hd_size(7))
        gw, gh = f.size(n)
        ui.text(surf, n, cx + (cap.get_width() - gw / ui.canvas.SCALE) / 2,
                  cy + (cap.get_height() - gh / ui.canvas.SCALE) / 2 - 0.4, 7,
                  (0x30, 0x30, 0x30) if live else (0x78, 0x78, 0x78))

    @staticmethod
    def _key_down(key):
        """键帽变白用：按物理键轮询（原版 FlxG.keys），不吃大小写。"""
        try:
            return keys.held(key) if isinstance(key, str) else bool(
                pygame.key.get_pressed()[key])
        except Exception:                     # noqa: BLE001
            return False

    def draw_wasd_hint(self, surf, mouse):
        """原版 WASDHint：第 1/2 关手里拿着件时，鼠标周围浮出 A W D S 键帽。"""
        cap = assets.image("key.png")
        idle = ui.tint(cap, (0xB8, 0xB8, 0xB8))
        hot = ui.tint(cap, (0xFF, 0xFF, 0xFF))
        for ch, letter_, (dx, dy) in (("a", "A", (-20, 0)), ("w", "W", (0, -20)),
                                      ("d", "D", (20, 0)), ("s", "S", (0, 20))):
            cx, cy = mouse[0] + dx, mouse[1] + dy
            surf.blit(hot if self._key_down(ch) else idle, (cx - 9, cy - 9))
            ui.centered(surf, letter_, cx, cy - ui.line_h(7) / 2, 7, (0x20, 0x20, 0x20))
        # 原版这里浮的是一根空格键（空格 = Flip）。空格改成 H/V 以后换成两个键帽，
        # 只有需要翻镜像的件（两个 puller）才提示——带子按 90° 转就够，翻不出新东西。
        if self.tool in (BlueRedPuller, GreenYellowPuller):
            for ch, letter_, dx in (("h", "H", -14), ("v", "V", 14)):
                cx, cy = mouse[0] + dx, mouse[1] + 42
                surf.blit(hot if self._key_down(ch) else idle, (cx - 9, cy - 9))
                ui.centered(surf, letter_, cx, cy - ui.line_h(7) / 2, 7, (0x20, 0x20, 0x20))

    def draw(self, surf):
        from .menu import _Desc
        surf.fill(ui.BG)
        draw_board_paper(surf, self.board)
        mouse = self.app.mouse
        # 选区一律画在「格子 + 位移」上，只有一条规则：
        #   · 整组刚体转过 → 件已离盘，本体必须在这里补画一遍（画完再盖罩，见 BUG-68）；
        #   · 正在拖整组 → 原位不画（skip），本体画到落点上。
        # 以前这两件事分成两个分支各写一遍，其中"提着的那一组"那条完全没看位移，
        # 于是转过之后再拖，整组影子停在原地不动；两条分支的 skip 也不一致，
        # 于是有时候整组干脆什么都不画。
        moving = bool(self.drag) and self.drag.get("mode") == "move" \
            and self.drag["off"] != (0, 0)
        off = self.drag["off"] if moving else (0, 0)
        held = self.sel_carry is not None
        ghosts = [((c[0] + off[0], c[1] + off[1]), t) for c, t in self.sel_items()]
        ok = self.can_move_to(off) if (moving or held) else True
        bad_color = (0xC0, 0x30, 0x30, 0x70)
        draw_tiles(surf, self.board, self.app.frame,
                   skip=self.sel if (moving and not held) else ())
        if held or moving:
            for (gx, gy), tile in ghosts:
                tile.draw(surf, gx * GRID, gy * GRID, self.app.frame)
        if ghosts:
            draw_selection_mask(surf, [c for c, _t in ghosts],
                                None if ok else bad_color)
        # 框选：半透明灰罩 + 边框（和选中框同一个色号）
        if self.drag and self.drag.get("mode") == "pick" and self.drag["a"] != self.drag["b"]:
            (ax, ay), (bx, by) = self.drag["a"], self.drag["b"]
            r = pygame.Rect(min(ax, bx) * GRID, min(ay, by) * GRID,
                            (abs(ax - bx) + 1) * GRID, (abs(ay - by) + 1) * GRID)
            band = pygame.Surface(r.size, pygame.SRCALPHA)
            band.fill((0x80, 0x80, 0x80, 0x50))
            surf.blit(band, r.topleft)
            ui.rect(surf, (0xE0, 0xE0, 0xE0), r, 1)

        for rect, cls, need, hot in self.palette_hits:
            # 本关没有的元件整个藏起来（连数字键帽也不画）——原版就是这样，
            # 留一排灰格子加锁只会让新手莫名其妙
            if cls in ("select", "garbage") or not tool_available(self.level, need):
                continue
            x, y = rect.x, rect.y
            box = assets.ui("selection_box.png" if self.tool is cls else "nonselection_box.png")
            surf.blit(box, (x, y))
            icon = brush_icon(cls, self.facing, self.flip, self.app.frame // 3)
            surf.blit(icon, (x + 2, y + 2))
            self.keycap(surf, x, y, hot, True)

        # 选择工具（一直都有）/ 垃圾（垃圾就是删除模式，所以 tool=None 时它才是选中的那格）
        surf.blit(assets.ui("selection_box.png" if self.tool == "select" else "nonselection_box.png"),
                  (29, 76))
        # 16x16 的图标放进 19x19 的格子：按设备像素居中，别靠 +2 那种硬偏移
        ui.blit_center(surf, assets.ui("select_icon.png"), (29, 76, 19, 19))
        self.keycap(surf, 29, 76, 2, True)

        surf.blit(assets.ui("selection_box.png" if self.tool is None else "nonselection_box.png"),
                  (55, 76))
        surf.blit(assets.ui("garbage.png"), (57, 78))
        self.keycap(surf, 55, 76, 3, True)

        for b in self.buttons + list(self.side_buttons):
            b.draw(surf, mouse)

        # 关卡名 + 零件数（原版 nameAndParts）
        placed = self.board.parts_used() + (len(self.sel_carry) if self.sel_carry else 0)
        title = "%s Parts Placed: %d" % (label(self.level.index), placed)
        best = self.app.save.parts.get(self.level.name)
        if best:
            title += "; Best: %d" % best
        ui.centered(surf, title, 200, 2)

        # 侧栏说明
        ui.text_block_fit(surf, self.level.desc, 3, 136, 70, 212, 9, 6)

        # 底部提示（原版 toolText）
        ui.centered(surf, self.hint_text(), 200, 225)

        if self.app.toast:
            ui.centered(surf, self.app.toast, 200, 210, 8, (0x20, 0x40, 0x90))

        # 手里的件挂在鼠标上（原版 activateComponent：FlxG.mouse.cursor = component），
        # 这样按 W/A/S/D 能立刻看见朝向变了
        held = self.tool is not None and self.tool not in ("select", NO_TOOL)
        if held:
            hc = self.cell_at(mouse)
            if hc is not None and not isinstance(self.board.get(*hc), (Source, Destination)):
                ghost = brush_icon(self.tool, self.facing, self.flip,
                                   self.app.frame // 3).copy()
                ghost.set_alpha(150)
                surf.blit(ghost, (hc[0] * GRID + 1, hc[1] * GRID + 1))
            # 原版 WASDHint 只在前两关出现
            if self.level.index in (0, 1) and not (pygame.key.get_mods() & pygame.KMOD_SHIFT):
                self.draw_wasd_hint(surf, mouse)

        # 悬停说明：元件格 / 已放元件 / 动作按钮
        target = None
        for rect, cls, need, hot in self.palette_hits:
            if rect.collidepoint(mouse):
                if cls == "select":
                    target = _Desc("Select!", "Pick up components to rotate or flip them!")
                elif cls == "garbage":
                    target = _Desc("Garbage!", "Click to delete components!")
                elif tool_available(self.level, need):
                    target = _Desc(cls.name, cls.desc)
                break
        if target is None:
            cell = self.cell_at(mouse)
            if cell:
                tile = self.board.get(*cell)
                if tile is not None and not isinstance(tile, (Source, Destination)):
                    target = _Desc(tile.name, tile.desc)
                elif isinstance(tile, (Source, Destination)):
                    target = _Desc(tile.name, tile.desc)
        if target is None:
            target = next((b for b in self.buttons + list(self.side_buttons)
                           if b.hit(mouse)), None)
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, mouse)


# ---------------------------------------------------------------- 运行
