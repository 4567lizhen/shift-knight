"""sfx_impact_low：大事件的低频冲击（打击感第二轮，2026-11-28）。三个变体，拼好写成 raw/audio/b2/sfx/impact_low_<n>.built.wav，
b2_proc.py 再按普通音效处理（卡开头、收尾、峰值 −1 dBFS、OGG / M4A）。

调研（docs/调研/打击感改版/05_震屏以外的打击感手段.md 第 5 节）的做法：低频层是 30–60 Hz 的正弦、200–400 ms 内往下滑，保持干声；
笔记本喇叭放不出 60 Hz 以下，所以再叠一层 100–200 Hz 的泛音（「胸腔感」）。

两层：
- 次低频「咚」：正弦，频率按指数从 f0 滑到 f1（40–60 Hz），3 ms 起音、按指数衰减，再轻轻过一下 tanh 饱和：
  饱和会长出 3 倍、5 倍的泛音（落在 120–300 Hz），小喇叭上也能「听出」这一下。模型给不了这么干净、这么准的次低频，所以合成。
- 胸腔层：生成的闷锤 impact_body_3（46% 在 80–160 Hz、21% 在 160–320 Hz，正是要的那一段），带通 90–260 Hz 留真实的质感。
  第 3 个变体另外混一点 impact_body_1（81% 在 40–80 Hz 的真实闷响）当次低频的质感。
三个变体的滑音起止、两层比例都不一样，轮着放不像复读。

用法：python b14_impact.py      写三个 .built.wav，打印每个的频段占比和「过一遍笔记本喇叭」以后还剩多少
"""
from __future__ import annotations

import sys

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

import el
import ff
import process as P

SR = 44100
RAW = el.RAW / "b2" / "sfx"
W = P.WORK / "b2" / "sfx"
LEN = 0.40

# (变体, 滑音起点 Hz, 终点 Hz, 衰减时间常数 秒, 饱和力度, 胸腔层相对次低频的 dB, 胸腔层变速, 真实闷响垫层 dB 或 None)
# 第一版胸腔层低 2–3 dB：100–200 Hz 只占 23–36%，过一遍「笔记本喇叭」要掉 7.5–8.7 dB（现有的过热爆炸只掉 1.9）。
# 抬到 +2 到 +4 dB：100–200 Hz 占四成以上，次低频（30–60 Hz）还保留三成。
VARIANTS = [
    (1, 62.0, 42.0, 0.11, 1.8, 2.0, 1.00, None),
    (2, 56.0, 38.0, 0.13, 2.2, 3.0, 0.90, None),
    (3, 50.0, 40.0, 0.10, 1.6, 4.0, 1.08, -8.0),
]


def load(name: str) -> np.ndarray:
    tmp = W / f"_{name}.imp.wav"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    ff.to_wav(RAW / f"{name}.mp3", tmp, channels=1)
    y, _ = ff.read(tmp)
    tmp.unlink(missing_ok=True)
    m = y[:, 0]
    pk = np.abs(m).max()
    a = int(np.argmax(np.abs(m) > pk * 10 ** (-30 / 20)))
    return m[max(0, a - int(0.001 * SR)):]


def resample_speed(x: np.ndarray, speed: float) -> np.ndarray:
    if abs(speed - 1) < 1e-6:
        return x
    n = int(round(len(x) / speed))
    return np.interp(np.arange(n) * speed, np.arange(len(x)), x)


def sub(f0: float, f1: float, tau: float, drive: float) -> np.ndarray:
    n = int(LEN * SR)
    t = np.arange(n) / SR
    f = f0 * (f1 / f0) ** (t / LEN)
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.minimum(t / 0.003, 1.0) * np.exp(-t / tau)
    y = np.sin(ph) * env
    y = np.tanh(drive * y) / np.tanh(drive)
    return y


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x ** 2)) + 1e-12)


def shares(x: np.ndarray) -> dict:
    S = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    t = S.sum()
    edges = [0, 30, 60, 100, 200, 400, 1000, 22050]
    return {f"{a}-{b}": round(float(S[(f >= a) & (f < b)].sum() / t), 2) for a, b in zip(edges[:-1], edges[1:])}


def laptop(x: np.ndarray) -> np.ndarray:
    """粗略模拟笔记本喇叭：150 Hz 以下按 12 dB / 倍频程掉（四阶高通在 150 Hz 的一半斜率），8 kHz 以上也掉一点。"""
    return sosfilt(butter(2, 150, "highpass", fs=SR, output="sos"), x)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    chest_src = load("impact_body_3")
    organic = load("impact_body_1")
    bp = butter(4, [90, 260], "bandpass", fs=SR, output="sos")
    n = int(LEN * SR)
    for k, f0, f1, tau, drive, chest_db, chest_speed, org_db in VARIANTS:
        s1 = sub(f0, f1, tau, drive)
        c = sosfiltfilt(bp, resample_speed(chest_src, chest_speed))[:n]
        c = np.pad(c, (0, n - len(c)))
        c = c * (10 ** (-1 / 20) / max(np.abs(c).max(), 1e-9))
        c *= (rms(s1) / rms(c)) * 10 ** (chest_db / 20)
        y = s1 + c
        if org_db is not None:
            o = sosfiltfilt(butter(4, [35, 120], "bandpass", fs=SR, output="sos"), organic)[:n]
            o = np.pad(o, (0, n - len(o)))
            o *= (rms(s1) / rms(o)) * 10 ** (org_db / 20)
            y = y + o
        y = P.fade(y[:, None], int(0.001 * SR), int(0.04 * SR))[:, 0]
        y = y / np.abs(y).max() * 10 ** (-1 / 20)
        ff.write(RAW / f"impact_low_{k}.built.wav", y[:, None], SR)
        lap = laptop(y)
        print(f"impact_low_{k}: 滑音 {f0:g}→{f1:g} Hz | 频段 {shares(y)} | 过一遍「笔记本喇叭」还剩 "
              f"{20 * np.log10(rms(lap) / rms(y)):.1f} dB")
    # 对照：同样过一遍「笔记本喇叭」，现有的几个大事件声还剩多少
    for name in ("overheat_boom_1", "kill_big_1", "serpent_emerge_1"):
        y, _ = ff.read(W / f"{name}.wav")
        m = y[:, 0]
        print(f"对照 {name}: 频段 {shares(m)} | 过一遍「笔记本喇叭」还剩 {20 * np.log10(rms(laptop(m)) / rms(m)):.1f} dB")


if __name__ == "__main__":
    main()
