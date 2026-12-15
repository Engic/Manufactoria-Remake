"""选关之后该进哪个状态（新关卡 → 开场动画 / 直接进棋盘）。"""






def entry_state(app):
    """原版 Manufactoria.levelEntry：从关卡出去回哪儿（主菜单或编辑器关卡列表）。"""
    from .level_select import LevelSelectState
    from .menu import MenuState
    if getattr(app, "level_entry", "menu") == "select":
        return LevelSelectState(app)
    return MenuState(app)


# ---------------------------------------------------------------- 建造

# 空手态：选择工具再点一次就进入这个状态——盘面不接任何动作，只剩悬停气泡。
# 不能用 None（那是垃圾工具的删除模式），所以给它一个独立的字符串哨兵。
