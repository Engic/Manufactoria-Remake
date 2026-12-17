"""关卡列表。"""


import pygame

from .. import assets, audio, custom, ui

from ..levels import CUSTOM_MAX, CUSTOM_OFFSET, get as get_level

from .base import State


class LevelSelectState(State):
    """原版 LevelSelectState：自定义关卡的 32 个槽、关卡串输入框、Play/Edit/Delete/New。

    原版靠 Kongregate 浏览别人上传的关卡，那套服务早就没了；编辑/测试/分享串全部本地可用。
    """

    def __init__(self, app):
        from .story import _back_button
        super().__init__(app)
        self.slot = max(0, min(CUSTOM_MAX - 1, getattr(app, "editor_slot", 0)))
        custom.refresh(app.save)
        self.field = ui.TextField((10, 17, 135, 138), "", size=8, max_len=138,
                                       multiline=True,
                                       allow=lambda ch: ch.isprintable())
        self.field.on_enter = self.load_from_field
        self.list = ui.SelectField((175, 17, 135, 138), rows=8)
        self.list.on_select = self.select_slot
        self.play = ui.Button((200, 185, 20, 20), assets.ui("run.png"), "Play!",
                                "Play the selected level!")
        self.edit = ui.Button((240, 185, 20, 20), assets.ui("edit.png"), "Edit!",
                                "Edit an existing level! Fill it with delights & splendors!")
        self.new = ui.Button((240, 185, 20, 20), assets.ui("new.png"), "New Level!",
                               "Make a new level! Fill that empty slot in your life!")
        self.delete = ui.Button((280, 185, 20, 20), assets.ui("clear.png"), "Delete!",
                                  "Delete the selected level!")
        self.back = _back_button(5, 215)
        self.tooltip = ui.Tooltip()
        self.refresh()

    def enter(self):
        audio.bgm("bgm_levels")

    # ---- 数据 ----
    def level(self):
        return get_level(CUSTOM_OFFSET + self.slot)

    def refresh(self):
        names = []
        for slot in range(CUSTOM_MAX):
            lv = get_level(CUSTOM_OFFSET + slot)
            names.append(lv.name if lv else "-")
        self.list.load(names)
        self.list.selection = self.slot
        self.list.page = self.slot // self.list.rows
        self.field.set_text(self.code_for(self.slot))

    def code_for(self, slot):
        code = self.app.save.custom_codes()[slot]
        return "?ctm=" + code if code else ""

    def select_slot(self, index):
        self.slot = index
        self.app.editor_slot = index
        self.field.set_text(self.code_for(index))

    # ---- 动作 ----
    def load_from_field(self):
        code = self.field.text
        if "ctm=" not in code:                    # 原版就是这么判的
            self.field.set_text("Invalid custom level code!")
            audio.play("error")
            return
        spec = custom.parse(code)
        if spec is None:
            self.select_slot(self.slot)           # 原版：把文本恢复成选中槽的内容
            audio.play("error")
            return
        self.app.save.set_custom(self.slot, custom.serialize(*spec))
        custom.refresh(self.app.save)
        self.refresh()
        audio.play("stamp")

    def start_level(self):
        lv = self.level()
        if lv is None:
            return
        self.app.board = None                  # 让 open_level 按尺寸重建
        self.app.malevo = None
        self.app.level_entry = "select"
        self.app.editor_slot = self.slot
        self.app.open_level(CUSTOM_OFFSET + self.slot)

    def handle(self, e):
        from .editor import LevelEditState
        from .menu import MenuState
        if self.field.handle(e, self.app):
            return
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = self.app.mouse
            if self.field.hit(pos):
                self.field.focus()
                return
            picked = self.list.click(pos)
            if picked == "bar" or isinstance(picked, int):
                return
            if self.play.hit(pos):
                if self.level() is not None:
                    self.start_level()
                    audio.play("ui_click")
            elif self.level() is not None and self.edit.hit(pos):
                self.app.set_state(LevelEditState(self.app, self.slot))
                audio.play("ui_click")
            elif self.level() is None and self.new.hit(pos):
                self.app.set_state(LevelEditState(self.app, self.slot))
                audio.play("ui_click")
            elif self.level() is not None and self.delete.hit(pos):
                self.app.save.set_custom(self.slot, "")
                custom.refresh(self.app.save)
                self.refresh()
                audio.play("ui_click")
            elif self.back.hit(pos):
                self.app.set_state(MenuState(self.app))
                audio.play("ui_back")
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.set_state(MenuState(self.app))
            audio.play("ui_back")
        elif e.type == pygame.MOUSEMOTION:
            self.list.move(self.app.mouse)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self.list.release()
        elif e.type == pygame.MOUSEWHEEL and self.list.rect.collidepoint(self.app.mouse):
            self.list.wheel(e.y)

    def draw(self, surf):
        surf.blit(assets.bg("levelselect.png"), (0, 0))
        self.field.draw(surf)
        self.list.draw(surf)
        has = self.level() is not None
        desc = ("Copy this string and send it to others to share your level!" if has
                else "Paste level-strings into the box to load them!")
        ui.text_block_fit(surf, desc, 10, 160, 135, 208, 8, 6, (0x10, 0x10, 0x10))
        if has:
            for b in (self.play, self.edit, self.delete):
                b.draw(surf, self.app.mouse)
        else:
            self.new.draw(surf, self.app.mouse)
        self.back.draw(surf, self.app.mouse)

        target = None
        for b in (self.play, self.edit, self.new, self.delete, self.back):
            if b is self.play and not has or b is self.edit and not has \
                    or b is self.delete and not has or b is self.new and has:
                continue
            if b.hit(self.app.mouse):
                target = b
        self.tooltip.set(target)
        self.tooltip.update(self.app.dt)
        self.tooltip.draw(surf, self.app.mouse)
