"""把 8 首 BGM 做成严格无缝循环版（首尾交叉淡化）。

做法：解码 44k wav → 末尾淡出之后多余的静音裁掉（保留到最后一个 >= -45 dB 的点 + 0.12s）
→ 把尾部 XFADE 秒线性交叉叠到头部前 XFADE 秒 → 统一 -18 LUFS（真峰值 ≤ -1 dBFS；
bgm_menu 例外统一到 -21 LUFS，相对其他 BGM 低 3 dB，更安静耐听）
→ 输出 audio_preview/bgm/loop/<name>_loop.m4a（试听）与同名 .ogg（合入用，pygame 可读）。

用法：python audio_preview/tools/make_loops.py [bgm_menu ...]
"""
import array
import os
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audio_proc as ap   # noqa: E402
import bgm_proc as bp     # noqa: E402

OUT = os.path.join(bp.BGM, "loop")
TARGET = -18.0
TARGETS = {"bgm_menu": -21.0}   # 主菜单曲整体压低 3 dB，相对其他 BGM 更轻
TAIL_PAD = 0.12
SILENCE_DB = -45.0

# 每首的交叉淡化时长（秒）：按各自尾部的淡出长度选（淡出长的用长交叉）
XFADE = {
    "bgm_menu": 2.0,
    "bgm_intro": 2.0,
    "bgm_levels": 2.0,
    "bgm_build": 3.5,      # 尾部淡出 ~3s，开头还有 0.5s 空拍
    "bgm_run": 2.0,
    "bgm_malevolence": 3.0,  # 尾部缓慢淡出 ~3s
    "bgm_success": 2.0,
    "bgm_failure": 2.0,
}


def last_active(samples, rate, thr_db=SILENCE_DB):
    thr = 10 ** (thr_db / 20.0)
    for i in range(len(samples) - 1, -1, -1):
        if abs(samples[i]) >= thr:
            return i
    return 0


def make_loop(name, xfade, target=None):
    if target is None:
        target = TARGETS.get(name, TARGET)
    src = bp.decode(name)                     # TMP 里的 44k 立体声 wav
    rate, ch, s, _ = ap.read_wav(src)         # 单声道（只用来找末点）
    n_frames = len(s)
    last = last_active(s, rate)
    end_frame = min(n_frames, last + int(TAIL_PAD * rate))

    w = wave.open(src, "rb")
    a = array.array("h")
    a.frombytes(w.readframes(n_frames))       # 整首读入（立体声交错）
    w.close()
    a = a[:end_frame * ch]
    x = int(xfade * rate)
    total = end_frame - x
    out = array.array("h", [0]) * (total * ch)
    for c in range(ch):
        chd = a[c::ch]
        seg = array.array("h", chd[:total])
        for i in range(x):
            t = i / x
            seg[i] = int(round(chd[i] * t + chd[total + i] * (1 - t)))
        out[c::ch] = seg

    tmpwav = os.path.join(bp.TMP, "_%s_loopraw.wav" % name)
    ww = wave.open(tmpwav, "wb")
    ww.setnchannels(ch)
    ww.setsampwidth(2)
    ww.setframerate(rate)
    ww.writeframes(out.tobytes())
    ww.close()

    l0, p0 = bp.lufs(tmpwav)
    gain = min(target - l0, -1.0 - p0)
    os.makedirs(OUT, exist_ok=True)
    m4a = os.path.join(OUT, name + "_loop.m4a")
    ogg = os.path.join(OUT, name + "_loop.ogg")
    for outpath, codec in ((m4a, ["-c:a", "aac", "-b:a", "192k"]),
                           (ogg, ["-c:a", "libvorbis", "-q:a", "5"])):
        r = bp.run(["-y", "-i", tmpwav, "-af", "volume=%.2fdB" % gain] + codec +
                   ["-metadata", "title=%s (seamless loop)" % name,
                    "-metadata", "artist=Manufactoria (port)", outpath])
        if r.returncode != 0:
            raise SystemExit(r.stderr[-2000:])
    l1, p1 = bp.lufs(m4a)

    # 接缝检查：读回循环 wav（未编码前）看接缝两侧 20ms RMS 差、首尾采样跳变
    m = [out[i] / 32768.0 for i in range(0, len(out), ch)]
    k20 = int(0.02 * rate)
    seam_rms = abs(ap.rms_db(m[:k20]) - ap.rms_db(m[-k20:]))
    # 接缝处（循环末尾最后一个采样 -> 开头第一个采样）的跳变，和全曲最大相邻差比
    last_s = out[(total - 1) * ch]
    first_s = out[0]
    jump = abs(first_s - last_s)
    maxstep = 0
    for i in range(1, total):
        d = abs(out[i * ch] - out[(i - 1) * ch])
        if d > maxstep:
            maxstep = d
    print("%-16s %.1fs -> %.1fs (xfade %.1fs)  LUFS %.1f->%.1f TP %.1f  接缝: 20ms响度差 %.1f dB, 采样跳变 %d (全曲最大相邻差 %d)"
          % (name, n_frames / rate, total / rate, xfade, l0, l1, p1, seam_rms, jump, maxstep))


def main():
    names = sys.argv[1:] or list(XFADE)
    for name in names:
        if name not in XFADE:
            raise SystemExit("unknown BGM: %s" % name)
        make_loop(name, XFADE[name])


if __name__ == "__main__":
    main()