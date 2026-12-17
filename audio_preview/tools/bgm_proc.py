"""BGM 后处理：m4a -> 无缝循环 ogg。

用法：
  python bgm_proc.py info                     # 每首的时长 / 响度(LUFS) / 首尾包络
  python bgm_proc.py loop <name> [--xfade 2.0] [--target -16]
        解码 m4a -> 交叉淡化首尾成无缝循环 -> 按目标响度归一并导出 ogg
        产物：audio_preview/bgm/<name>.ogg
临时文件写到 %TEMP%\\manuf_audio_tmp。
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PREVIEW = os.path.dirname(HERE)
BGM = os.path.join(PREVIEW, "bgm")
TMP = os.path.join(os.environ.get("TEMP", "/tmp"), "manuf_audio_tmp")
sys.path.insert(0, HERE)
import audio_proc as ap  # noqa: E402

FFMPEG = os.path.join(os.environ.get("TEMP", ""), "aepkg", "imageio_ffmpeg", "binaries",
                      "ffmpeg-win-x86_64-v9.0.2.exe")
if not os.path.exists(FFMPEG):
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def run(args, **kw):
    return subprocess.run([FFMPEG, "-hide_banner", "-nostats"] + args,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def decode(name, rate=44100):
    os.makedirs(TMP, exist_ok=True)
    short = name[4:] if name.startswith("bgm_") else name
    src = os.path.join(BGM, "_raw", short + ".m4a")
    if not os.path.exists(src):
        src = os.path.join(BGM, "_raw_%s.m4a" % name)
    wav = os.path.join(TMP, "_%s_44k.wav" % name)
    if not os.path.exists(wav):
        r = run(["-y", "-i", src, "-ar", str(rate), "-ac", "2", "-c:a", "pcm_s16le", wav])
        if r.returncode != 0:
            raise SystemExit(r.stderr[-2000:])
    return wav


def lufs(path):
    r = run(["-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"])
    txt = r.stderr
    m = re.search(r"Integrated loudness:\s*\n\s*I:\s*(-?[\d.]+)\s*LUFS", txt)
    i = float(m.group(1)) if m else None
    m2 = re.search(r"True peak:\s*\n\s*Peak:\s*(-?[\d.]+)\s*dBFS", txt)
    p = float(m2.group(1)) if m2 else None
    return i, p


def show(name):
    rate, ch, s, _ = ap.read_wav(decode(name))
    i, p = lufs(os.path.join(TMP, "_%s_44k.wav" % name))
    a, b, total = ap.first_last_active(s, rate, thr_db=-50)
    print("%-18s %6.1fs  LUFS %6.1f  TP %6.1f  active %.2f..%.2f" % (name, total, i, p, a, b))
    print("   head: " + ap.envelope(s[:int(2.0 * rate)], rate, step=0.05))
    print("   tail: " + ap.envelope(s[-int(2.0 * rate):], rate, step=0.05))


def encode_ogg(wav, ogg, label):
    r = run(["-y", "-i", wav, "-c:a", "libvorbis", "-q:a", "5",
             "-metadata", "title=" + label, "-metadata", "artist=Manufactoria (port)",
             ogg])
    if r.returncode != 0:
        raise SystemExit(r.stderr[-2000:])


def loop(name, xfade, target):
    """读 44k 立体声 wav -> 尾部 xfade 秒线性交叉叠到头部 -> 归一 -> 导出 ogg。"""
    import array
    import wave
    src = decode(name)
    w = wave.open(src, "rb")
    ch, rate, n = w.getnchannels(), w.getframerate(), w.getnframes()
    a = array.array("h")
    a.frombytes(w.readframes(n))
    w.close()
    frames = n // ch
    x = int(xfade * rate)
    total = frames - x
    # 逐声道做交叉淡化
    out = array.array("h", [0]) * (total * ch)
    for c in range(ch):
        chdata = a[c::ch]
        seg = array.array("h", chdata[:total])
        for i in range(x):
            t = i / x
            seg[i] = int(round(chdata[i] * t + chdata[total + i] * (1 - t)))
        out[c::ch] = seg
    wav = os.path.join(TMP, "_%s_loop.wav" % name)
    ww = wave.open(wav, "wb")
    ww.setnchannels(ch)
    ww.setsampwidth(2)
    ww.setframerate(rate)
    ww.writeframes(out.tobytes())
    ww.close()
    i0, _p = lufs(wav)
    gain = target - i0
    ogg = os.path.join(BGM, "%s.ogg" % name)
    r = run(["-y", "-i", wav, "-af", "volume=%.2fdB" % gain, "-c:a", "libvorbis", "-q:a", "5",
             "-metadata", "title=%s (loop)" % name, "-metadata", "artist=Manufactoria (port)", ogg])
    if r.returncode != 0:
        raise SystemExit(r.stderr[-2000:])
    i1, p1 = lufs(ogg)
    print("%-18s loop %.1fs (xfade %.1fs)  gain %+.1f dB -> %.1f LUFS, TP %.1f  %d bytes"
          % (name, total / rate, xfade, gain, i1, p1, os.path.getsize(ogg)))


def main():
    ap_ = argparse.ArgumentParser()
    sub = ap_.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info")
    p = sub.add_parser("loop")
    p.add_argument("name")
    p.add_argument("--xfade", type=float, default=2.0)
    p.add_argument("--target", type=float, default=-16.0)
    args = ap_.parse_args()
    if args.cmd == "info":
        raw = os.path.join(BGM, "_raw")
        for f in sorted(os.listdir(raw)):
            if f.endswith(".m4a"):
                show("bgm_" + f[:-4])
    elif args.cmd == "loop":
        loop(args.name, args.xfade, args.target)


if __name__ == "__main__":
    main()