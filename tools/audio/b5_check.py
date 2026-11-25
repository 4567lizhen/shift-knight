"""第五批（2026-11-25：零件拾取、可破坏物件、档位表卡扣）原始文件的体检：处理之前先看每条是不是可用。

用法：python b5_check.py [文件名前缀...]      不给前缀就看清单里 batch = 5 的全部
量的东西（都在削掉开头静音之后）：
- 原始文件里声音从哪里开始、最响处在哪（起音晚的要重出）；
- 每 25 ms 的峰值包络（看是一声还是好几声、自然衰减多快）；
- 音高和音高清晰度（拾取音要用）；
- 频谱重心、各频段能量占比。
"""
from __future__ import annotations

import sys

import numpy as np

import b2_defs as D
import el
import ff
import pitch
import process as P

SR = 44100
RAW = el.RAW / "b2" / "sfx"
TMP = P.WORK / "b2" / "sfx"
BATCHES = (7,)  # 现在在做的这一批；回头看旧的就改这里


def check(name: str, mp3=None) -> dict:
    mp3 = mp3 or RAW / f"{name}.mp3"
    wav = TMP / f"_{name}.chk.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    ff.to_wav(mp3, wav, channels=1)
    y, _ = ff.read(wav)
    wav.unlink(missing_ok=True)
    m = y[:, 0]
    pk = float(np.abs(m).max())
    start = int(np.argmax(np.abs(m) > pk * 10 ** (-30 / 20)))
    t = m[start:]
    k = int(0.025 * SR)
    env = [round(float(20 * np.log10(max(np.abs(t[i:i + k]).max(), 1e-6) / pk))) for i in range(0, min(len(t), k * 28), k)]
    S = np.abs(np.fft.rfft(t)) ** 2
    f = np.fft.rfftfreq(len(t), 1 / SR)
    tot = S.sum() + 1e-20
    band = lambda lo, hi: round(float(S[(f >= lo) & (f < hi)].sum() / tot), 2)  # noqa: E731
    # 第二个起音：峰值之后 60 ms 起，包络比前一格回升 6 dB 以上的位置
    bumps = [i * 25 for i in range(3, len(env)) if env[i] - env[i - 1] >= 6 and env[i] > -24]
    p = pitch.analyze(t)
    return {"raw_s": round(len(m) / SR, 2), "starts_ms": round(start / SR * 1000), "peak_ms": round((int(np.abs(t).argmax())) / SR * 1000),
            "env_db_per_25ms": env, "re_attacks_ms": bumps,
            "f0": p["f0_hz"], "note": p["note"], "clarity": p["clarity"], "second": [p["second_peak_hz"], p["second_peak_db"]],
            "centroid": round(float((S * f).sum() / tot)),
            "bands_<150/150-1k/1k-4k/>4k": [band(20, 150), band(150, 1000), band(1000, 4000), band(4000, 20000)]}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    pre = sys.argv[1:]
    for s in D.SFX:
        if s.get("batch") not in BATCHES or (pre and not any(s["file"].startswith(x) for x in pre)):
            continue
        r = check(s["file"])
        print(f"{s['file']:18s} 原始 {r['raw_s']}s 起于 {r['starts_ms']}ms 最响 {r['peak_ms']}ms | {r['note']} {r['f0']}Hz 清晰度 {r['clarity']} 次峰 {r['second']}"
              f" | 重心 {r['centroid']}Hz 频段 {r['bands_<150/150-1k/1k-4k/>4k']}")
        print(f"{'':18s} 包络 {r['env_db_per_25ms']} 再起音 {r['re_attacks_ms']}")
