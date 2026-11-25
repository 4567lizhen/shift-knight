"""量一条短音效「听起来是哪个音」：最强的谱峰当作音高。

拾取音在代码里是连捡逐个升调的（每颗 +60 音分，最多 24 颗），所以：
- 音高要清楚（一个突出的谱峰，而不是一团噪声）；
- 同一编号的几个变体必须一样高，不然随机挑变体会把上行的音阶打乱；
- 升到顶（+1440 音分 ≈ 2.3 倍频率）以后不能刺耳，所以原始的音不能太高太亮。

用法：python pitch.py <处理好的文件名...>     读 raw/audio/processed/b2/sfx/<名字>.wav
"""
from __future__ import annotations

import json
import sys

import numpy as np

SR = 44100
NOTE = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_of(f: float) -> tuple[str, float]:
    """频率 → （音名，偏离多少音分）。A4 = 440。"""
    n = 69 + 12 * np.log2(f / 440.0)
    k = int(round(n))
    return f"{NOTE[k % 12]}{k // 12 - 1}", float((n - k) * 100)


def analyze(m: np.ndarray, lo: float = 250.0, hi: float = 9000.0, win_ms: float = 120.0) -> dict:
    """m：单声道。从最响处起取 win_ms 的一段来量。"""
    ip = int(np.abs(m).argmax())
    start = max(0, ip - int(0.002 * SR))
    seg = m[start: start + int(win_ms / 1000 * SR)]
    N = 1 << 17
    S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), N)) ** 2
    f = np.fft.rfftfreq(N, 1 / SR)
    sel = (f >= lo) & (f <= hi)
    k = int(np.argmax(np.where(sel, S, 0)))
    a, b, c = (np.log(S[i] + 1e-30) for i in (k - 1, k, k + 1))
    f0 = float((k + 0.5 * (a - c) / (a - 2 * b + c)) * SR / N)
    half = max(f0 * (2 ** (50 / 1200) - 1), 25.0)
    tot = float(S[(f >= 100) & (f <= 16000)].sum()) + 1e-30
    near = (f >= f0 - half) & (f <= f0 + half)
    far = sel & ~((f >= f0 * 2 ** (-150 / 1200)) & (f <= f0 * 2 ** (150 / 1200)))
    k2 = int(np.argmax(np.where(far, S, 0)))
    name, off = note_of(f0)
    cen = float((S * f).sum() / (S.sum() + 1e-30))
    # 升到顶以后（+1440 音分再加随机 +85）落到 8 kHz 以上的能量 = 现在 8000 / 2.41 Hz 以上的能量
    top = 2 ** ((1440 + 85) / 1200)
    return {
        "f0_hz": round(f0, 1), "note": name, "cents_off": round(off, 1),
        "clarity": round(float(S[near].sum()) / tot, 3),  # 主峰 ±50 音分里的能量占比，越高音高越清楚
        "second_peak_hz": round(float(f[k2]), 1), "second_peak_db": round(float(10 * np.log10(S[k2] / S[k] + 1e-30)), 1),
        "centroid_hz": round(cen), "f0_at_top_hz": round(f0 * top), "centroid_at_top_hz": round(cen * top),
        "share_above_8k_at_top": round(float(S[f >= 8000 / top].sum() / (S.sum() + 1e-30)), 3),
    }


def retune(y: np.ndarray, target_hz: float, lo: float = 250.0, hi: float = 9000.0,
           probe: np.ndarray | None = None) -> tuple[np.ndarray, dict]:
    """整体变速变调，让 lo–hi 里最强的谱峰落在 target_hz（升调会变短，降调会变长）。
    probe：量音高用的那一段。成品要收短的话，传收短以后的样子进来——原始文件后半段常常接了别的音，
    拿整段去量会被后面的音带偏。"""
    from scipy.signal import resample

    before = analyze((y if probe is None else probe)[:, 0], lo, hi)
    r = target_hz / before["f0_hz"]
    pad = int(0.02 * SR)
    z = np.concatenate([y, np.zeros((pad, y.shape[1]))])
    out = resample(z, int(round(len(z) / r)), axis=0)
    out = out[: int(round(len(y) / r))]
    after = analyze(out[:, 0], lo, hi)
    return out, {"target_hz": target_hz, "ratio": round(r, 4), "shift_cents": round(float(1200 * np.log2(r))),
                 "before": before, "after": after}


if __name__ == "__main__":
    import ff
    import process as P

    sys.stdout.reconfigure(encoding="utf-8")
    for n in sys.argv[1:]:
        y, _ = ff.read(P.WORK / "b2" / "sfx" / f"{n}.wav")
        print(n, round(len(y) / SR * 1000), "ms", json.dumps(analyze(y[:, 0]), ensure_ascii=False))
