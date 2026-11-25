"""成片倒下时的样子：把倒地声按游戏里的放法叠起来量一量（不出声，只算数）。只是旁证，最后以人耳为准。

游戏里：同一帧倒下的攒成一声；同一编号 40 毫秒内不重复触发（SFX_LIMIT.retriggerMs），所以半秒里最多连响 12 声左右，
每声随机挑变体、随机 ±85 音分。这里就按这个最密的情况叠：12 声、间隔 40 ms。

用法：python b7_cascade.py                    成品的三条小怪 / 两条大怪，各叠一遍
      python b7_cascade.py fall_small_2 ...   只用这几条叠（拿备选来对比）
      python b7_cascade.py --id sfx_zero_shot --gap 125 --n 16   别的会连着放的编号：间隔和次数自己给
                                                                 （枪声每秒 8 发 = 间隔 125 ms）
量的东西：
- 叠起来以后的峰值（× 清单音量 × 设置里的音效音量 0.9；代码里按只数再乘的倍率不算）；
- 150 Hz 以下的能量占比（低频糊不糊）；
- 每 10 ms 的包络里，一声和下一声之间能落下去多少 dB（落得越深，一声一声越分得开；落不下去就是糊成一片）。
"""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy.signal import resample

import b2_defs as D
import el
import ff
import process as P

SR = 44100
W = P.WORK / "b2" / "sfx"
N, GAP_MS, SETTINGS_SFX, CENTS = 12, 40, 0.9, 85


def load(name: str) -> np.ndarray:
    y, _ = ff.read(W / f"{name}.wav")
    return y[:, 0]


def cascade(names: list, volume: float, seed: int = 1, n: int | None = None, gap_ms: float | None = None) -> dict:
    global N, GAP_MS
    N, GAP_MS = n or N, gap_ms or GAP_MS
    rng = np.random.default_rng(seed)
    clips = {n: load(n) for n in names}
    out = np.zeros(int(N * GAP_MS / 1000 * SR) + int(max(len(c) for c in clips.values()) * 1.1) + SR // 10)
    for i in range(N):
        c = clips[names[int(rng.integers(len(names)))]]
        rate = 2 ** (rng.uniform(-CENTS, CENTS) / 1200)  # 变调 = 变速
        c = resample(c, int(round(len(c) / rate)))
        a = int(i * GAP_MS / 1000 * SR)
        out[a:a + len(c)] += c * volume * SETTINGS_SFX
    k = int(0.010 * SR)
    span = out[: int(N * GAP_MS / 1000 * SR)]
    env = np.array([np.abs(span[i:i + k]).max() for i in range(0, len(span) - k + 1, k)])
    edb = 20 * np.log10(np.maximum(env, 1e-6))
    per = max(int(GAP_MS // 10), 2)
    dips = [float(edb[i:i + per].max() - edb[i:i + per].min()) for i in range(per, len(edb) - per + 1, per)]
    S = np.abs(np.fft.rfft(out)) ** 2
    f = np.fft.rfftfreq(len(out), 1 / SR)
    return {"files": names, "volume": volume, "peak_db": round(float(20 * np.log10(np.abs(out).max())), 1),
            "single_peak_db": round(float(20 * np.log10(max(np.abs(c).max() for c in clips.values()) * volume * SETTINGS_SFX)), 1),
            "below_150": round(float(S[(f >= 20) & (f < 150)].sum() / S.sum()), 3),
            "dip_db_median": round(float(np.median(dips)), 1), "dip_db_min": round(float(min(dips)), 1)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    opt = {}
    for flag in ("--id", "--gap", "--n"):
        if flag in args:
            i = args.index(flag)
            opt[flag] = args[i + 1]
            del args[i:i + 2]
    if "--gap" in opt:
        GAP_MS = float(opt["--gap"])
    if "--n" in opt:
        N = int(opt["--n"])
    if "--id" in opt:
        sets = {opt["--id"]: [s["file"] for s in D.SFX if s["id"] == opt["--id"] and not s.get("hold") and not s.get("layer_only")]}
    elif args:
        sets = {"+".join(args): args}
    else:
        sets = {}
        for sid in ("sfx_fall_small", "sfx_fall_big"):
            sets[sid] = [s["file"] for s in D.SFX if s["id"] == sid and not s.get("hold") and not s.get("layer_only")]
    out = {}
    for label, names in sets.items():
        vol = D.SFX_VOLUME.get(next(s["id"] for s in D.SFX if s["file"] == names[0]), 0.6)
        runs = [cascade(names, vol, seed) for seed in range(1, 6)]
        r = {"files": names, "volume": vol,
             "peak_db": max(x["peak_db"] for x in runs), "single_peak_db": runs[0]["single_peak_db"],
             "below_150": round(float(np.mean([x["below_150"] for x in runs])), 3),
             "dip_db_median": round(float(np.median([x["dip_db_median"] for x in runs])), 1),
             "dip_db_min": min(x["dip_db_min"] for x in runs)}
        out[label] = r
        r["n"], r["gap_ms"] = N, GAP_MS
        print(f"{label}: {N} 声、间隔 {GAP_MS:g} ms（5 次随机）  单声峰值 {r['single_peak_db']} dBFS → 叠起来最高 {r['peak_db']} dBFS"
              f" | 150 Hz 以下 {r['below_150']:.0%} | 两声之间落下去：中位 {r['dip_db_median']} dB，最浅 {r['dip_db_min']} dB")
    f_out = el.REVIEW / "data2" / "cascade_b7.json"
    old = json.loads(f_out.read_text(encoding="utf-8")) if f_out.exists() else {}
    old.update(out)
    f_out.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
