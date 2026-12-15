"""把各批高清素材合成一个 core/assets/ 的镜像目录 core/pack/，并写 manifest.json。

优先级（后面的覆盖前面的）：
  1. hd/x4/            全量 194 张 4 倍硬放大（兜底，任何素材都有）
  2. hd/x4-text/       14 张擦掉像素字、改 Consolas Bold 重排
  3. hd/x8-logo/       主菜单字标 MANUFACTORIA（M/N/R 重画，8 倍）
  4. hd/x8-tab/        10 张书架签条（矢量重画轮廓 + 重排文字，8 倍）
  5. hd/gen/keyed/     AI 重绘的 10 个机器人 + dial_on（512 方形透明）
  6. hd/gen/menu/      主菜单五个按钮图标（512 方形透明，统一底板版式）
  7. hd/gen/bg/        失败判决页背景（三张等高圆角卡片，`tools/hd_failure_bg.py` 4 倍现画）

manifest.json 记每张图的倍率 f = 高清宽 / 原图宽，运行时 ui.Canvas 用它
把 320 空间坐标换算成高清像素。

    python tools/hd_build.py
"""

import json
import os
import shutil

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "core", "assets")
PACK = os.path.join(ROOT, "core", "pack")
HD = os.path.join(ROOT, "hd")

# 哪些来源是「真的多了解析度」：
#   hd/x4 是把原图最近邻放大 4 倍，像素信息一点没多，拿它当高清源再重采样只会
#   变成糊的块（比原来 3 倍最近邻还难看），所以这类仍然直接用原始 1 倍素材。
#   只有 AI 重绘、矢量重画、真 4 倍重排过的文字才有必要走重采样。
SOURCES = {
    "x4": (False, 0),
    "ui": (True, 6),
    "x4-text": (True, 1),
    "x8-logo": (True, 2),
    "x8-tab": (True, 3),
    "gen": (True, 4),
}

TABS = ["t0", "t1", "t2", "t3", "t4", "t5", "tab1", "tab2", "tab3", "tab4"]
TEXTED = [os.path.join("Backgrounds", n + ".png")
          for n in ("credits", "failure", "folders", "success")] + \
         [os.path.join("UI", t + ".png") for t in TABS]
MENU_ICONS = ["camera_button", "cog", "input_tab", "reset_button", "credits_button"]
GEN_ROBOTS = ["toaster", "coffee", "catbot", "rcbot", "tankbot", "metatron",
              "minirobo", "carbot", "android", "judge",
              "lava", "fishbot", "flybot", "bearbot", "realcarbot", "stiltsbot",
              "dogbot", "soldier", "officer", "general", "spybot", "and",
              "childbot", "police", "teacher", "academician", "engineer",
              "rocket", "plane", "rplane", "mech", "seraphim", "ophanim"]


def all_assets():
    out = []
    for dirpath, _dirs, files in os.walk(ASSETS):
        for f in files:
            if f.lower().endswith(".png"):
                out.append(os.path.relpath(os.path.join(dirpath, f), ASSETS))
    return sorted(out)


def source_for(rel):
    """返回高清源文件路径（按优先级挑最高的一档）。"""
    name = os.path.splitext(os.path.basename(rel))[0]
    kind = rel.split(os.sep)[0]
    cands = []
    if kind == "UI" and name in TABS:
        cands.append(os.path.join(HD, "x8-tab", "UI", name + ".png"))
    if rel == os.path.join("Backgrounds", "Manufactoria.png"):
        cands.append(os.path.join(HD, "x8-logo", "Manufactoria.png"))
    if rel == os.path.join("Backgrounds", "failure.png"):
        cands.append(os.path.join(HD, "gen", "bg", "failure.png"))   # 三张等高圆角卡片，4 倍现画
    if kind == "UI":
        cands.append(os.path.join(HD, "gen", "ui", name + ".png"))
    if kind == "Components":
        # 盘面元件（传送带 / 写入器 / 分支器 / 出入口）：tools/hd_merge_design.py 出的成品，
        # 帧排布已经按原版拼好（belt 竖条 512x2560、pipe 8 帧 4x2 …），这里直接整张照搬
        cands.append(os.path.join(HD, "gen", "comp", name + ".png"))
    if kind == "UI" and name in MENU_ICONS:
        cands.append(os.path.join(HD, "gen", "menu", name + ".png"))
    if rel in TEXTED:
        cands.append(os.path.join(HD, "x4-text", rel))
    if kind == "Robots" and name in GEN_ROBOTS:
        cands.append(os.path.join(HD, "gen", "keyed3", name + ".png"))   # Q 版卡通（最新）
        cands.append(os.path.join(HD, "gen", "keyed2", name + ".png"))
        cands.append(os.path.join(HD, "gen", "keyed", name + ".png"))
    cands.append(os.path.join(HD, "x4", rel))       # 兜底：全量 4 倍
    for c in cands:
        if os.path.exists(c):
            return c
    return None


def main():
    if os.path.isdir(PACK):
        shutil.rmtree(PACK)
    manifest = {}
    missing = []
    stats = {}
    for rel in all_assets():
        src = source_for(rel)
        if src is None:
            missing.append(rel)
            continue
        tag = os.path.relpath(os.path.dirname(src), HD).split(os.sep)[0]
        smooth = SOURCES.get(tag, (True, 9))[0]
        if not smooth:                     # 纯像素放大，不值得进包
            continue
        with Image.open(os.path.join(ASSETS, rel)) as a:
            aw, ah = a.size
        with Image.open(src) as h:
            hw, hh = h.size
        dst = os.path.join(PACK, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        f = hw / float(aw)
        manifest[rel.replace(os.sep, "/")] = [round(f, 5), aw, ah]
        stats[tag] = stats.get(tag, 0) + 1

    with open(os.path.join(PACK, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=0, sort_keys=True)
    print("core/pack: %d 张，缺 %d 张" % (len(manifest), len(missing)))
    for k, v in sorted(stats.items()):
        print("  %-10s %3d" % (k, v))
    if missing:
        print("缺:", missing)


if __name__ == "__main__":
    main()
