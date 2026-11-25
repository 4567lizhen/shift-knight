"""在一段「连续咔哒」的素材里把每一下找出来，量一量，方便挑哪几下当变体。

用法：python tick_find.py <原始文件名...>      读 raw/audio/b2/sfx/<名字>.mp3
每一下给出：位置（ms）、相对整段最响处的电平、掉 20 dB / 30 dB 用时、之后有没有别的声音跟着（下一下离多远）、
频谱重心、各频段能量占比、音高清晰度（越低越不像一个「音」，背景滴答要低）。
"""
from __future__ import annotations

import json
import sys

import numpy as np

import el
import ff
import pitch
import process as P

SR = 44100
RAW = el.RAW / "b2" / "sfx"


def find(name: str, min_gap_ms: float = 110.0, floor_db: float = -22.0) -> list[dict]:
    wav = P.WORK / "b2" / "sfx" / f"_{name}.find.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    ff.to_wav(RAW / f"{name}.mp3", wav, channels=1)
    y, _ = ff.read(wav)
    wav.unlink(missing_ok=True)
    m = y[:, 0]
    k = int(0.002 * SR)
    env = np.array([np.abs(m[i:i + k]).max() for i in range(0, len(m) - k, k)])  # 每 2 ms 一格的峰值
    g = env.max()
    out = []
    i = 0
    gap = int(min_gap_ms / 2)
    while i < len(env):
        if env[i] > g * 10 ** (floor_db / 20):
            j = i + int(np.argmax(env[i:i + 30]))  # 这一下的最响处（60 ms 内）
            pk = env[j]
            st = j
            while st > 0 and env[st - 1] > pk * 10 ** (-20 / 20) and j - st < 15:
                st -= 1  # 往前找起音（最多 30 ms）
            after = env[j:j + 150]
            d20 = int(np.argmax(after < pk * 0.1)) if (after < pk * 0.1).any() else len(after)
            d30 = int(np.argmax(after < pk * 0.0316)) if (after < pk * 0.0316).any() else len(after)
            a0, a1 = st * k, min(len(m), (st + 40) * k)  # 取 80 ms 量频谱
            seg = m[a0:a1]
            S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 14)) ** 2
            f = np.fft.rfftfreq(1 << 14, 1 / SR)
            tot = S.sum() + 1e-20
            band = lambda lo, hi: round(float(S[(f >= lo) & (f < hi)].sum() / tot), 2)  # noqa: E731
            pz = pitch.analyze(seg, 150.0, 6000.0, 80.0)
            out.append({"at_ms": round(st * 2), "peak_ms": round(j * 2), "level_db": round(float(20 * np.log10(pk / g)), 1),
                        "decay20_ms": d20 * 2, "decay30_ms": d30 * 2,
                        "centroid": round(float((S * f).sum() / tot)),
                        "bands": [band(20, 150), band(150, 1000), band(1000, 4000), band(4000, 20000)],
                        "f0": pz["f0_hz"], "clarity": pz["clarity"]})
            i = j + gap
        else:
            i += 1
    for a, b in zip(out, out[1:]):
        a["next_in_ms"] = b["at_ms"] - a["at_ms"]
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for n in sys.argv[1:]:
        rows = find(n)
        print(n, "找到", len(rows), "下")
        for r in rows:
            print(f"  {r['at_ms']:5d} ms  电平 {r['level_db']:6.1f}  掉20dB {r['decay20_ms']:3d} ms  掉30dB {r['decay30_ms']:3d} ms  下一下 {r.get('next_in_ms', '—')!s:>4} ms"
                  f"  重心 {r['centroid']:5d} Hz  <150/150-1k/1-4k/>4k {r['bands']}  主峰 {r['f0']:7.1f} Hz 清晰度 {r['clarity']}")
        (el.REVIEW / "data2" / f"ticks_{n}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
