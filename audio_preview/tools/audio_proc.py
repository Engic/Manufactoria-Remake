"""音效预览集的后处理小工具（纯标准库，无 numpy）。

子命令：
  stat <wav...>                     打印时长 / 峰值 / RMS / 首尾静音 / 粗包络
  trim <in> <out> [--head N] [--tail N] [--fade N] [--norm dBFS]
  loop <in> <out> [--xfade SEC]     把一段声音做成首尾交叉淡化的无缝循环
  to22k <in> <out>                  重采样成 22050Hz 单声道 16bit（游戏 mixer 的口径）
"""
import argparse
import array
import math
import os
import struct
import sys
import wave


def read_wav(path):
    """-> (rate, channels, samples[float -1..1], width)"""
    w = wave.open(path, "rb")
    ch, rate, sw, n = w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()
    raw = w.readframes(n)
    w.close()
    if sw == 2:
        a = array.array("h")
        a.frombytes(raw)
        peak = 32768.0
    elif sw == 1:
        a = array.array("h", [(b - 128) * 256 for b in raw])
        peak = 32768.0
    elif sw == 4:
        a = array.array("i")
        a.frombytes(raw)
        peak = 2147483648.0
    else:
        raise ValueError("unsupported sample width %d" % sw)
    if ch > 1:
        mono = []
        for i in range(0, len(a), ch):
            mono.append(sum(a[i:i + ch]) / ch / peak)
        a = mono
    else:
        a = [v / peak for v in a]
    return rate, ch, a, sw


def write_wav(path, samples, rate=44100, channels=1):
    a = array.array("h")
    for v in samples:
        if v > 1.0:
            v = 1.0
        elif v < -1.0:
            v = -1.0
        a.append(int(round(v * 32767)))
    if channels == 2:
        out = array.array("h")
        for v in a:
            out.append(v)
            out.append(v)
        a = out
    w = wave.open(path, "wb")
    w.setnchannels(channels)
    w.setsampwidth(2)
    w.setframerate(rate)
    w.writeframes(a.tobytes())
    w.close()


def rms_db(seg):
    if not seg:
        return -120.0
    s = sum(v * v for v in seg) / len(seg)
    return 10 * math.log10(max(s, 1e-12))


def peak_db(seg):
    p = max((abs(v) for v in seg), default=0.0)
    return 20 * math.log10(max(p, 1e-9))


def envelope(samples, rate, step=0.01, mark=" .:-=+*#%@"):
    """粗包络字符串（每格 step 秒）"""
    k = max(1, int(rate * step))
    chars = []
    for i in range(0, len(samples), k):
        seg = samples[i:i + k]
        if not seg:
            break
        p = max(abs(v) for v in seg)
        idx = min(len(mark) - 1, int(p * (len(mark) - 1) + 0.5)) if p > 0.004 else 0
        chars.append(mark[idx])
    return "".join(chars)


def first_last_active(samples, rate, thr_db=-45.0):
    thr = 10 ** (thr_db / 20.0)
    n = len(samples)
    a = 0
    while a < n and abs(samples[a]) < thr:
        a += 1
    b = n - 1
    while b > a and abs(samples[b]) < thr:
        b -= 1
    return a / rate, b / rate, n / rate


def cmd_stat(paths):
    for p in paths:
        rate, ch, s, sw = read_wav(p)
        a, b, total = first_last_active(s, rate)
        print("%-34s %5.2fs ch=%d rate=%d  peak %.1f dB  rms %.1f dB  active %.2f..%.2f"
              % (os.path.basename(p), total, ch, rate, peak_db(s), rms_db(s), a, b))
        print("   env: " + envelope(s, rate))


def fade(s, n):
    n = max(1, min(n, len(s) // 2))
    for i in range(n):
        s[i] *= i / n
        s[-1 - i] *= i / n


def cmd_trim(args):
    rate, ch, s, sw = read_wav(args.inp)
    a, b, _ = first_last_active(s, rate)
    head = max(0.0, a - args.head) if args.head is not None else max(0.0, a - 0.003)
    tail = (b + args.tail) if args.tail is not None else (b + 0.01)
    s2 = s[int(head * rate):min(len(s), int(tail * rate))]
    if args.fade:
        fade(s2, int(args.fade * rate))
    if args.norm:
        cur = peak_db(s2)
        g = 10 ** ((args.norm - cur) / 20.0)
        s2 = [v * g for v in s2]
    write_wav(args.out, s2, rate, 1)
    print("trim %s -> %s  %.2fs  peak %.1f dB" % (os.path.basename(args.inp), os.path.basename(args.out),
                                                 len(s2) / rate, peak_db(s2)))


def cmd_loop(args):
    rate, ch, s, sw = read_wav(args.inp)
    x = int(args.xfade * rate)
    x = min(x, len(s) // 3)
    n = len(s)
    # 取尾部 x 个采样做线性交叉：结果长度 = n - x
    out = s[:n - x]
    for i in range(x):
        t = i / x
        out[i] = s[i] * t + s[n - x + i] * (1 - t)
    write_wav(args.out, out, rate, 1)
    print("loop %s -> %s  %.2fs (xfade %.2fs)" % (os.path.basename(args.inp), os.path.basename(args.out),
                                                  len(out) / rate, args.xfade))


def resample(s, rate, new_rate):
    if rate == new_rate:
        return s
    ratio = new_rate / rate
    n = int(len(s) * ratio)
    out = []
    for i in range(n):
        p = i / ratio
        i0 = int(p)
        i1 = min(len(s) - 1, i0 + 1)
        t = p - i0
        out.append(s[i0] * (1 - t) + s[i1] * t)
    return out


def cmd_to22k(args):
    rate, ch, s, sw = read_wav(args.inp)
    s2 = resample(s, rate, 22050)
    write_wav(args.out, s2, 22050, 1)
    print("to22k %s -> %s  %.2fs" % (os.path.basename(args.inp), os.path.basename(args.out), len(s2) / 22050))


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("stat")
    p.add_argument("paths", nargs="+")
    p = sub.add_parser("trim")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--head", type=float, default=None)
    p.add_argument("--tail", type=float, default=None)
    p.add_argument("--fade", type=float, default=0.008)
    p.add_argument("--norm", type=float, default=-1.0)
    p = sub.add_parser("loop")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--xfade", type=float, default=0.25)
    p = sub.add_parser("to22k")
    p.add_argument("inp")
    p.add_argument("out")
    args = ap.parse_args(argv)
    if args.cmd == "stat":
        cmd_stat(args.paths)
    elif args.cmd == "trim":
        cmd_trim(args)
    elif args.cmd == "loop":
        cmd_loop(args)
    elif args.cmd == "to22k":
        cmd_to22k(args)


if __name__ == "__main__":
    main()