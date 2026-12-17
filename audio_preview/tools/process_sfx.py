"""把 audio_preview/sfx/_raw/<name>.wav 处理成成品音效 audio_preview/sfx/<name>.wav。

处理：按表裁剪掉生成器前后多余的静音 → 短淡入/淡出防爆音 → 按类别的 RMS 目标调电平
（封顶 -1 dBFS）→ 写回 44.1kHz 立体声 16bit WAV。
循环类不裁剪，用首尾交叉淡化接成无缝循环。

用法：python audio_preview/tools/process_sfx.py            # 处理并打印每条的测量值
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PREVIEW = os.path.dirname(HERE)
SFX = os.path.join(PREVIEW, "sfx")
RAW = os.path.join(SFX, "_raw")
sys.path.insert(0, HERE)
import audio_proc as ap  # noqa: E402

# name: (start_s, end_s, fade_in_s, fade_out_s, mmax_target_dBFS)
# start/end 是裁剪窗口（秒）：由 raw 的包络测量定出来，把前后的死空气去掉；
# 第 5 项是「响度」目标：最响的 50ms 窗的 RMS（dBFS，负数），比整体 RMS 更接近耳朵听感；
# 瞬态太尖、顶到 -1 dBFS 峰值天花板的就以天花板为准（打印里会标「封顶」）。
ONESHOT = {
    # --- UI ---
    "ui_hover":     (0.015, 0.44, 0.004, 0.060, -30.0),
    "ui_click":     (0.000, 0.30, 0.002, 0.030, -17.0),
    "ui_back":      (0.000, 0.56, 0.002, 0.060, -15.0),
    "error":        (0.000, 0.36, 0.003, 0.040, -13.0),
    # --- 棋盘 ---
    "tool_select":  (0.000, 0.59, 0.002, 0.040, -16.0),
    "place_part":   (0.000, 0.24, 0.002, 0.040, -13.5),
    "remove_part":  (0.000, 0.63, 0.002, 0.060, -13.0),
    "rotate":       (0.000, 0.11, 0.002, 0.025, -20.0),
    "flip":         (0.000, 0.25, 0.002, 0.035, -14.0),
    "undo":         (0.000, 0.50, 0.002, 0.050, -19.0),
    "redo":         (0.000, 0.18, 0.002, 0.030, -19.0),
    "stamp":        (0.000, 0.70, 0.002, 0.050, -14.0),
    # --- 运行 ---
    "run_start":    (0.020, 1.00, 0.004, 0.060, -12.0),
    "run_stop":     (0.000, 0.88, 0.003, 0.060, -15.0),
    "tape_tick":    (0.000, 0.27, 0.002, 0.040, -25.0),
    "test_pass":    (0.000, 0.68, 0.002, 0.080, -15.0),
    "test_fail":    (0.000, 0.34, 0.002, 0.050, -13.0),
    # --- 判定 ---
    "success":      (0.000, 2.46, 0.003, 0.120, -11.0),
    "failure":      (0.000, 1.76, 0.003, 0.100, -12.0),
    # --- 过场 / 幻灯片 ---
    "slide_advance": (0.000, 0.37, 0.002, 0.040, -15.0),
    "type_tick":    (0.000, 0.42, 0.002, 0.050, -27.0),
}

# 循环类：(xfade_s, rms_target_dBFS, peak_cap_dBFS)
LOOP = {
    "machine_loop":     (0.50, -22.0, -1.0),
    "malevolence_loop": (0.60, -20.0, -1.0),
    "projector_loop":   (0.50, -26.0, -1.0),
}


def read_stereo(path):
    import array
    import wave
    w = wave.open(path, "rb")
    ch, rate, n = w.getnchannels(), w.getframerate(), w.getnframes()
    a = array.array("h")
    a.frombytes(w.readframes(n))
    w.close()
    return a, ch, rate


def write_stereo(path, a, ch, rate):
    import wave
    w = wave.open(path, "wb")
    w.setnchannels(ch)
    w.setsampwidth(2)
    w.setframerate(rate)
    w.writeframes(a.tobytes())
    w.close()


def mono_of(a, ch):
    return [a[i] / 32768.0 for i in range(0, len(a), ch)]


def gain_to(a, g):
    import array
    out = array.array("h", [0]) * len(a)
    for i, v in enumerate(a):
        x = v * g
        if x > 32767: x = 32767
        elif x < -32768: x = -32768
        out[i] = int(round(x))
    return out


def mmax_db(samples, rate, win=0.05):
    """最响的 win 秒窗的 RMS（粗步进足够用）。"""
    k = int(win * rate)
    step = max(1, k // 10)
    best = -120.0
    n = len(samples)
    if n <= k:
        return ap.rms_db(samples)
    for i in range(0, n - k + 1, step):
        v = ap.rms_db(samples[i:i + k])
        if v > best:
            best = v
    return best


def do_oneshot(name, spec):
    a, ch, rate = read_stereo(os.path.join(RAW, name + ".wav"))
    s, e, fi, fo, target = spec
    i0 = max(0, int(s * rate)) * ch
    i1 = min(len(a), int(e * rate)) * ch
    a = a[i0:i1]
    n = len(a) // ch
    nfi, nfo = int(fi * rate), min(int(fo * rate), n // 3)
    # 淡入淡出（逐采样，线性）
    for k in range(nfi):
        g = k / nfi
        for c in range(ch):
            a[k * ch + c] = int(a[k * ch + c] * g)
    for k in range(nfo):
        g = k / nfo
        idx = (n - 1 - k) * ch
        for c in range(ch):
            a[idx + c] = int(a[idx + c] * g)
    mono = mono_of(a, ch)
    mom = mmax_db(mono, rate)
    pk = ap.peak_db(mono)
    g = 10 ** ((target - mom) / 20.0)
    if pk + 20 * math.log10(g) > -1.0:
        g = 10 ** ((-1.0 - pk) / 20.0)
        note = " (封顶 -1 dBFS)"
    else:
        note = ""
    out = gain_to(a, g)
    write_stereo(os.path.join(SFX, name + ".wav"), out, ch, rate)
    m2 = mono_of(out, ch)
    print("%-16s %5.2fs  mmax %6.1f -> %6.1f dB  rms %6.1f  peak %5.1f dB%s"
          % (name, n / rate, mom, mmax_db(m2, rate), ap.rms_db(m2), ap.peak_db(m2), note))


def do_loop(name, spec):
    import array
    xf, target, cap = spec
    a, ch, rate = read_stereo(os.path.join(RAW, name + ".wav"))
    frames = len(a) // ch
    x = int(xf * rate)
    total = frames - x
    out = array.array("h", [0]) * (total * ch)
    for c in range(ch):
        chd = a[c::ch]
        seg = array.array("h", chd[:total])
        for i in range(x):
            t = i / x
            seg[i] = int(round(chd[i] * t + chd[total + i] * (1 - t)))
        out[c::ch] = seg
    mono = mono_of(out, ch)
    rms = ap.rms_db(mono)
    pk = ap.peak_db(mono)
    import math
    g = 10 ** ((target - rms) / 20.0)
    if pk + 20 * math.log10(g) > cap:
        g = 10 ** ((cap - pk) / 20.0)
        note = " (封顶 %.1f dBFS)" % cap
    else:
        note = ""
    out = gain_to(out, g)
    write_stereo(os.path.join(SFX, name + ".wav"), out, ch, rate)
    m2 = mono_of(out, ch)
    # 接缝连续性：末尾 20ms RMS 与开头 20ms RMS 的差
    k = int(0.02 * rate)
    seam = abs(ap.rms_db(m2[-k:]) - ap.rms_db(m2[:k]))
    print("%-16s %5.2fs  rms %6.1f -> %6.1f dB  peak %5.1f dB%s  接缝差 %.1f dB"
          % (name, total / rate, rms, ap.rms_db(m2), ap.peak_db(m2), note, seam))


def main():
    os.makedirs(RAW, exist_ok=True)
    for name, spec in ONESHOT.items():
        do_oneshot(name, spec)
    for name, spec in LOOP.items():
        do_loop(name, spec)


if __name__ == "__main__":
    main()