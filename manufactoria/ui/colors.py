"""原版配色（bgColor、输入框灰底与白框、滚动条、颜色圆盘）。"""


BG = (0xA1, 0xA1, 0xA1)


WHITE = (0xFF, 0xFF, 0xFF)


DARK_GREEN = (0x21, 0x69, 0x21)


PALE_RED = (0xCE, 0xCE)  # 未用占位


TOOLTIP_BG = (0x80, 0x80, 0x80)


BLACK = (0, 0, 0)


FIELD_BG = (0x8C, 0x8C, 0x8C)


FIELD_LINE = (0xE8, 0xE8, 0xE8)


BAR_TRACK = (0x5A, 0x5A, 0x5A)


BAR_THUMB = (0xC8, 0xC8, 0xC8)


BAR_MIN = 8                            # 滑块最短多高


DISC_GREY = (75, 75, 67)


DISC_COLORS = {
    0: DISC_GREY,             # 灰：删除
    1: (76, 134, 226),        # 蓝：右上
    2: (208, 46, 46),         # 红：左上
    3: (242, 198, 46),        # 黄：左下
    4: (58, 198, 58),         # 绿：右下
}


DISC_QUADRANT = {1: 0, 2: 1, 3: 2, 4: 3}      # 0=右上 1=左上 2=左下 3=右下
