"""2026-11-25 追加的两个编号（档位表的嘎哒声、点火声）的量测：python b6_measure.py [文件名...]

嘎哒声的标准（一直当背景响，要耐听、不抢戏）：
- 30–60 ms；一上来就响；
- 不亮不尖：2–5 kHz（耳朵最敏感、最容易烦的一段）的能量要少，4 kHz 以上几乎没有；偏低：大部分能量在 150 Hz–1 kHz；
- 不像一个「音」（音高清晰度低）：一个有音高的滴答每秒响 3–5 次，会和音乐打架；
- 同一编号的变体一样响。
"""
from __future__ import annotations

import json
import sys

import numpy as np

import b2_defs as D
import b5_levels as L
import el
import ff
import pitch
import process as P

SR = 44100


def measure(n: str) -> dict:
    y, _ = ff.read(P.WORK / "b2" / "sfx" / f"{n}.wav")
    m = y[:, 0]
    pk = float(np.abs(m).max())
    S = np.abs(np.fft.rfft(m, 1 << 15)) ** 2
    f = np.fft.rfftfreq(1 << 15, 1 / SR)
    tot = S.sum() + 1e-20
    band = lambda lo, hi: round(float(S[(f >= lo) & (f < hi)].sum() / tot), 3)  # noqa: E731
    k = int(0.005 * SR)
    env = [round(float(20 * np.log10(max(np.abs(m[i:i + k]).max(), 1e-6) / pk))) for i in range(0, min(len(m), k * 16), k)]
    e = np.sqrt(np.convolve(m ** 2, np.ones(int(0.004 * SR)) / int(0.004 * SR), mode="same"))
    ip = int(e.argmax())
    below = np.where(e[ip:] < e[ip] * 0.1)[0]
    pz = pitch.analyze(m, 150.0, 6000.0, 80.0)
    lv = L.level(n)
    half = int(np.argmax(np.abs(m) > 0.5 * pk))
    return {"ms": round(len(m) / SR * 1000), "attack_ms": round(half / SR * 1000, 1), "peak_at_ms": round(int(np.abs(m).argmax()) / SR * 1000, 1),
            "decay20_ms": round(float(below[0] / SR * 1000)) if len(below) else None,
            "centroid_hz": round(float((S * f).sum() / tot)),
            "below_150": band(20, 150), "150_1k": band(150, 1000), "1k_2k": band(1000, 2000), "2k_5k": band(2000, 5000), "above_5k": band(5000, 20000),
            "f0_hz": pz["f0_hz"], "clarity": pz["clarity"], "peak_db": lv["peak_db"], "laf_max_db": lv["laf_max_db"], "env_5ms": env}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    names = sys.argv[1:] or [s["file"] for s in D.SFX if s.get("batch") == 6 and not s.get("layer_only")]
    out = {}
    for n in names:
        r = measure(n)
        out[n] = r
        print(f"{n:15s} {r['ms']:4d} ms 起音 {r['attack_ms']:5.1f} 掉20dB {r['decay20_ms']} ms | 重心 {r['centroid_hz']:5d} | <150 {r['below_150']:.2f} 150-1k {r['150_1k']:.2f} "
              f"1-2k {r['1k_2k']:.2f} 2-5k {r['2k_5k']:.2f} >5k {r['above_5k']:.2f} | 主峰 {r['f0_hz']:6.0f} 清晰度 {r['clarity']:.2f} | 峰值 {r['peak_db']} 快档最大 {r['laf_max_db']}")
        print(f"{'':15s} 每 5 ms：{r['env_5ms']}")
    if not sys.argv[1:]:
        (el.REVIEW / "data2" / "measure_b6.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
