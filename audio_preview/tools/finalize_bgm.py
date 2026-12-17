"""BGM 定稿：解码 -> 去掉尾部多余静音 -> 统一响度到 -18 LUFS（bgm_menu 为 -21 LUFS）
-> AAC 192k 写成 audio_preview/bgm/bgm_*.m4a

用法：python audio_preview/tools/finalize_bgm.py [--target -18] [--only bgm_menu ...]
原始生成文件留在 audio_preview/bgm/_raw/ 里（改名前）。
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audio_proc as ap   # noqa: E402
import bgm_proc as bp     # noqa: E402

TARGET = -18.0
TARGETS = {"bgm_menu": -21.0}   # 主菜单曲整体压低 3 dB，相对其他 BGM 更轻
KEEP_TAIL = 0.30      # 尾部淡出之后保留的余音（秒）
SILENCE_DB = -45.0

NAMES = ["bgm_menu", "bgm_intro", "bgm_levels", "bgm_build", "bgm_run",
         "bgm_malevolence", "bgm_success", "bgm_failure"]


def last_active(samples, rate, thr_db=SILENCE_DB):
    thr = 10 ** (thr_db / 20.0)
    for i in range(len(samples) - 1, -1, -1):
        if abs(samples[i]) >= thr:
            return i / rate
    return 0.0


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--target", type=float, default=None)
    ap_.add_argument("--only", nargs="+", default=None)
    args = ap_.parse_args()
    names = args.only or NAMES
    for name in names:
        if name not in NAMES:
            raise SystemExit("unknown BGM: %s" % name)
        target = args.target if args.target is not None else TARGETS.get(name, TARGET)
        src = os.path.join(bp.BGM, "_raw_%s.m4a" % name)
        if not os.path.exists(src):
            raw_dir = os.path.join(bp.BGM, "_raw")
            cand = os.path.join(raw_dir, name[len("bgm_"):] + ".m4a")
            if os.path.exists(cand):
                src = cand
        wav = bp.decode(name)
        rate, ch, s, _ = ap.read_wav(wav)
        total = len(s) / rate
        last = last_active(s, rate)
        trim_end = min(total, last + KEEP_TAIL) if last + KEEP_TAIL < total else total
        l0, p0 = bp.lufs(wav)
        gain = min(target - l0, -1.0 - p0)   # 真峰值不超过 -1 dBFS
        out = os.path.join(bp.BGM, name + ".m4a")
        r = bp.run(["-y", "-i", wav, "-t", "%.3f" % trim_end, "-af", "volume=%.2fdB" % gain,
                    "-c:a", "aac", "-b:a", "192k", out])
        if r.returncode != 0:
            raise SystemExit(r.stderr[-2000:])
        l1, tp = bp.lufs(out)
        print("%-18s %5.1fs -> %5.1fs   LUFS %5.1f -> %5.1f (gain %+.1f dB)  TP %5.1f  %d bytes"
              % (name, total, trim_end, l0, l1, gain, tp, os.path.getsize(out)))


if __name__ == "__main__":
    main()