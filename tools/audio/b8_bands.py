"""分频段看包络：全频、300 Hz 以下、300 Hz–2 kHz、2 kHz 以上，各自相对整条峰值的 dB。
用来看一条声音里「先是什么、后是什么」（先闷响后铁件、先呼啸后撞击），和某一层盖没盖住另一层。

用法：python b8_bands.py [--done] [--step 毫秒] [--len 秒] 名字...
      不带 --done 看 raw/audio/b2/sfx/<名字>.mp3，带 --done 看处理好的 <名字>.wav。默认每 10 ms 一格、看前 0.45 秒。
      python b8_bands.py --oct 名字...   另外打印各倍频程的能量占比（看低频到底堆在哪）
"""
from __future__ import annotations

import sys

import numpy as np
from scipy.signal import butter, sosfiltfilt

import el
import ff
import process as P

SR = 44100
RAW = el.RAW / "b2" / "sfx"
TMP = P.WORK / "b2" / "sfx"


def load(name: str, done: bool) -> np.ndarray:
    if done:
        y, _ = ff.read(TMP / f"{name}.wav")
        return y[:, 0]
    wav = TMP / f"_{name}.bands.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    ff.to_wav(RAW / f"{name}.mp3", wav, channels=1)
    y, _ = ff.read(wav)
    wav.unlink(missing_ok=True)
    return y[:, 0]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    done = "--done" in args
    octv = "--oct" in args
    step, length = 10.0, 0.45
    names = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--step":
            step = float(args[i + 1]); i += 1
        elif a == "--len":
            length = float(args[i + 1]); i += 1
        elif not a.startswith("--"):
            names.append(a)
        i += 1
    for n in names:
        m = load(n, done)
        pk = float(np.abs(m).max())
        st = int(np.argmax(np.abs(m) > pk * 10 ** (-30 / 20)))
        t = m[st: st + int(length * SR)]
        k = int(step / 1000 * SR)
        lo = sosfiltfilt(butter(4, 300, "lp", fs=SR, output="sos"), t)
        mid = sosfiltfilt(butter(4, [300, 2000], "bp", fs=SR, output="sos"), t)
        hi = sosfiltfilt(butter(4, 2000, "hp", fs=SR, output="sos"), t)
        print(f"{n}  起于 {round(st / SR * 1000)} ms，每格 {step:g} ms")
        for label, x in (("全", t), ("<300", lo), ("300-2k", mid), (">2k", hi)):
            e = [float(np.abs(x[j:j + k]).max()) for j in range(0, len(x), k)]
            print(f"  {label:7s}", " ".join(f"{max(-60, round(20 * np.log10(max(v, 1e-6) / pk))):4d}" for v in e[:48]))
        if octv:
            S = np.abs(np.fft.rfft(m)) ** 2
            f = np.fft.rfftfreq(len(m), 1 / SR)
            tot = S.sum() + 1e-20
            edges = [0, 20, 40, 80, 160, 320, 640, 1280, 2560, 5120, 10240, 22050]
            print("  倍频程", " ".join(f"{a}-{b}:{S[(f >= a) & (f < b)].sum() / tot:.0%}" for a, b in zip(edges[:-1], edges[1:])))


if __name__ == "__main__":
    main()
