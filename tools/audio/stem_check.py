"""分轨质量的客观检查（只是旁证，最后以人耳为准）。

用法：python stem_check.py <原曲 wav> <分轨目录>

量四件事：
1. 各轨能量占比，哪些轨其实是空的；
2. 各轨加起来和原曲差多少（差得多说明分离丢了东西或加了东西）；
3. 串音的代理指标：非鼓轨里有多少「打击性」能量，鼓轨里有多少「持续音」能量
   （用中值滤波的谐波/打击分离 HPSS 估计）；
4. 贝斯轨的能量是不是集中在低频。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

import beat
import ff


def db(x: float) -> float:
    return float(20 * np.log10(max(x, 1e-9)))


def rms(y: np.ndarray) -> float:
    return float(np.sqrt(np.mean(y ** 2)))


def hpss_ratio(y: np.ndarray, sr: int) -> float:
    """打击性能量占比（0–1）。"""
    import librosa

    D = librosa.stft(y.astype(np.float32), n_fft=2048, hop_length=512)
    H, P = librosa.decompose.hpss(D, margin=2.0)
    eh = float(np.sum(np.abs(H) ** 2))
    ep = float(np.sum(np.abs(P) ** 2))
    return ep / (eh + ep + 1e-12)


def band_share(y: np.ndarray, sr: int, lo: float, hi: float) -> float:
    S = np.abs(np.fft.rfft(y)) ** 2
    f = np.fft.rfftfreq(len(y), 1 / sr)
    return float(S[(f >= lo) & (f < hi)].sum() / (S.sum() + 1e-12))


def beat_onset_share(y: np.ndarray, sr: int, first: float, bpm: float) -> float:
    """这一轨的起音包络里，有多少落在拍点（八分音符网格 ±20 ms）上。纯随机约 0.19。"""
    env, fps = beat.onset_env(y, sr)
    half = 30.0 / bpm
    t = np.arange(len(env)) / fps
    d = np.abs(((t - first + half / 2) % half) - half / 2)
    return float(env[d < 0.020].sum() / (env.sum() + 1e-12))


def main() -> None:
    mix_path = Path(sys.argv[1])
    stem_dir = Path(sys.argv[2])
    mix, sr = ff.read(mix_path)
    stems = {}
    for p in sorted(stem_dir.glob("*.wav")):
        y, sr2 = ff.read(p)
        assert sr2 == sr
        stems[p.stem] = y
    n = min([len(mix)] + [len(v) for v in stems.values()])
    # 分轨文件比原曲多一点点（MP3 再编码的填充），先用互相关对齐
    total = sum(v[:n] for v in stems.values())
    a = beat.mono(mix[:n])
    b = beat.mono(total)
    seg = slice(sr * 5, sr * 15)
    lags = range(-3000, 3001)
    best_lag = max(lags, key=lambda L: float(np.dot(a[seg], b[seg.start + L: seg.stop + L])))
    print("分轨相对原曲的延迟（采样）：", best_lag, f"= {best_lag / sr * 1000:.2f} ms")

    def shift(v: np.ndarray) -> np.ndarray:
        out = np.zeros_like(mix[:n])
        if best_lag >= 0:
            out[: n - best_lag] = v[best_lag:n]
        else:
            out[-best_lag:] = v[: n + best_lag]
        return out

    al = {k: shift(v) for k, v in stems.items()}
    total = sum(al.values())
    mm = mix[:n]
    resid = mm - total
    mix_rms = rms(mm)
    report = {
        "lag_ms": round(best_lag / sr * 1000, 2),
        "mix_rms_db": round(db(mix_rms), 2),
        "sum_of_stems_rms_db": round(db(rms(total)), 2),
        "residual_vs_mix_db": round(db(rms(resid)) - db(mix_rms), 2),
        "stems": {},
    }
    for k, v in al.items():
        m = beat.mono(v)
        e = rms(v)
        row = {"level_vs_mix_db": round(db(e) - db(mix_rms), 1)}
        if db(e) - db(mix_rms) > -45:
            row["percussive_share"] = round(hpss_ratio(m, sr), 3)
            row["below_250hz_share"] = round(band_share(m, sr, 20, 250), 3)
            row["above_4khz_share"] = round(band_share(m, sr, 4000, 20000), 3)
        else:
            row["note"] = "基本是空的"
        report["stems"][k] = row
    report["mix_percussive_share"] = round(hpss_ratio(beat.mono(mm), sr), 3)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    out = stem_dir / "stem_check.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
