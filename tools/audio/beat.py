"""实测节拍：BPM、稳定度、第一拍偏移。

做法（不依赖现成的节拍跟踪器，librosa 的结果只当旁证）：
1. 谱通量起音包络（hop 64，约 1.45 ms 一帧）。
2. 在 100–190 BPM 里找「把起音折叠到一拍内最集中」的速度，先粗后细到 0.002 BPM。
3. 每一拍在预测位置 ±45 ms 内找实际起音峰，对「拍号 → 时间」做线性回归，
   得到拟合 BPM、偏移和残差（残差就是抖动）。
4. 每 8 小节单独回归一次，看局部速度有没有漂。
5. 用合成节拍器（已知 BPM 和偏移）校准起音检测的固有提前量。

用法：python beat.py <wav> [...]     或     python beat.py --selftest
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt, stft

HOP = 64
NFFT = 512
BIAS_MS = None  # 起音检测的固有偏差，由 calibrate() 填


def mono(y: np.ndarray) -> np.ndarray:
    return y.mean(axis=1) if y.ndim == 2 else y


def onset_env(y: np.ndarray, sr: int, lo: float | None = None, hi: float | None = None) -> tuple[np.ndarray, float]:
    """对数幅度谱通量。返回包络和帧率；第 i 帧的中心在 i*HOP 采样处。"""
    f, _, Z = stft(y, fs=sr, window="hann", nperseg=NFFT, noverlap=NFFT - HOP,
                   boundary="zeros", padded=False)
    S = np.abs(Z)
    if lo is not None or hi is not None:
        m = np.ones_like(f, dtype=bool)
        if lo is not None:
            m &= f >= lo
        if hi is not None:
            m &= f <= hi
        S = S[m]
    L = np.log1p(200.0 * S)
    flux = np.maximum(0.0, np.diff(L, axis=1)).sum(axis=0)
    flux = np.concatenate([[0.0], flux])
    fps = sr / HOP
    flux = np.maximum(0.0, flux - uniform_filter1d(flux, size=int(0.4 * fps)))
    return flux, fps


def fold_score(env: np.ndarray, fps: float, bpm: float) -> tuple[float, float]:
    """把包络按一拍的周期折叠。返回（集中度，拍相位秒）。"""
    period = 60.0 / bpm * fps
    nb = max(8, int(round(period / 2)))  # 每格约 2 帧（2.9 ms）
    t = np.arange(len(env))
    idx = np.floor((t % period) / period * nb).astype(int) % nb
    hist = np.bincount(idx, weights=env, minlength=nb) / np.maximum(1, np.bincount(idx, minlength=nb))
    hist3 = (np.roll(hist, 1) + hist + np.roll(hist, -1)) / 3
    k = int(hist3.argmax())
    score = float(hist3[k] / (hist.mean() + 1e-12))
    phase = (k + 0.5) / nb * period / fps
    return score, phase


def search_tempo(env: np.ndarray, fps: float, lo: float = 100, hi: float = 190) -> tuple[float, float, list]:
    best = (0.0, 0.0, 0.0)
    coarse = []
    for bpm in np.arange(lo, hi + 1e-9, 0.05):
        s, ph = fold_score(env, fps, bpm)
        coarse.append((round(float(bpm), 2), s))
        if s > best[0]:
            best = (s, float(bpm), ph)
    for step, span in ((0.01, 0.1), (0.002, 0.02)):
        c = best[1]
        for bpm in np.arange(c - span, c + span + 1e-9, step):
            s, ph = fold_score(env, fps, bpm)
            if s > best[0]:
                best = (s, float(bpm), ph)
    top = sorted(coarse, key=lambda x: -x[1])
    # 列出彼此相差 >3 BPM 的前几个候选，方便看有没有倍速、半速或别的速度在竞争
    alts = []
    for b, s in top:
        if all(abs(b - a[0]) > 3 for a in alts):
            alts.append((b, round(s, 2)))
        if len(alts) == 4:
            break
    return best[1], best[2], alts


def peak_near(env: np.ndarray, fps: float, t: float, win: float = 0.045) -> tuple[float, float]:
    """在 t±win 内找最高峰，抛物线插值。返回（时间秒，峰值）。"""
    a = int(np.floor((t - win) * fps))
    b = int(np.ceil((t + win) * fps)) + 1
    a = max(a, 1)
    b = min(b, len(env) - 1)
    if b - a < 3:
        return float("nan"), 0.0
    k = a + int(env[a:b].argmax())
    y0, y1, y2 = env[k - 1], env[k], env[k + 1]
    d = y0 - 2 * y1 + y2
    off = 0.5 * (y0 - y2) / d if d < 0 else 0.0
    return (k + off) / fps, float(y1)


def fit_grid(env: np.ndarray, fps: float, bpm: float, phase: float, dur: float) -> dict:
    period = 60.0 / bpm
    n = int((dur - phase) / period) + 1
    ks, ts, ws = [], [], []
    for k in range(n):
        tp = phase + k * period
        t, w = peak_near(env, fps, tp)
        if not np.isnan(t):
            ks.append(k)
            ts.append(t)
            ws.append(w)
    ks = np.array(ks, float)
    ts = np.array(ts)
    ws = np.array(ws)
    thr = 0.25 * np.median(ws[ws > 0]) if np.any(ws > 0) else 0.0
    good = ws > thr
    # 加权最小二乘，再剔一次离群点
    for _ in range(2):
        A = np.vstack([ks[good], np.ones(good.sum())]).T
        W = np.sqrt(ws[good])
        coef, *_ = np.linalg.lstsq(A * W[:, None], ts[good] * W, rcond=None)
        res = ts - (coef[0] * ks + coef[1])
        mad = np.median(np.abs(res[good])) + 1e-6
        good = (ws > thr) & (np.abs(res) < max(0.012, 4 * mad))
    per_fit, off_fit = float(coef[0]), float(coef[1])
    res_ms = res * 1000
    return {
        "bpm": 60.0 / per_fit, "offset": off_fit, "n_beats": int(n),
        "n_used": int(good.sum()), "ks": ks, "ts": ts, "ws": ws, "good": good, "res_ms": res_ms,
    }


def local_windows(fit: dict, bars: int = 8, step_bars: int = 4) -> list[dict]:
    ks, ts, ws, good = fit["ks"], fit["ts"], fit["ws"], fit["good"]
    per = 60.0 / fit["bpm"]
    out = []
    k0 = 0
    kmax = ks.max()
    while k0 + bars * 4 <= kmax + 1:
        m = good & (ks >= k0) & (ks < k0 + bars * 4)
        if m.sum() >= bars * 2:
            A = np.vstack([ks[m], np.ones(m.sum())]).T
            W = np.sqrt(ws[m])
            c, *_ = np.linalg.lstsq(A * W[:, None], ts[m] * W, rcond=None)
            # 窗口中点处，局部网格相对全局网格的偏差
            kmid = k0 + bars * 2
            dev = (c[0] * kmid + c[1]) - (per * kmid + fit["offset"])
            out.append({"from_bar": k0 // 4 + 1, "bars": bars, "bpm": 60.0 / c[0],
                        "phase_dev_ms": dev * 1000, "beats_used": int(m.sum())})
        k0 += step_bars * 4
    return out


def bar_position_profile(y: np.ndarray, sr: int, fit: dict) -> dict:
    """按拍在小节里的位置（以第一拍为 1）统计低频和中高频的起音强度，
    用来判断第一拍是不是落在重拍上。"""
    lo_env, fps = onset_env(y, sr, 30, 160)
    hi_env, _ = onset_env(y, sr, 1500, 8000)
    per = 60.0 / fit["bpm"]
    lo = np.zeros(4)
    hi = np.zeros(4)
    cnt = np.zeros(4)
    for k in range(fit["n_beats"]):
        t = fit["offset"] + k * per
        _, a = peak_near(lo_env, fps, t, 0.03)
        _, b = peak_near(hi_env, fps, t, 0.03)
        lo[k % 4] += a
        hi[k % 4] += b
        cnt[k % 4] += 1
    lo /= np.maximum(cnt, 1)
    hi /= np.maximum(cnt, 1)
    return {"low_band": (lo / (lo.max() + 1e-9)).round(2).tolist(),
            "mid_high_band": (hi / (hi.max() + 1e-9)).round(2).tolist()}


def synth_click_track(bpm: float, offset: float, dur: float, sr: int = 44100, seed: int = 1) -> np.ndarray:
    """合成节拍器：1、3 拍像底鼓（60 Hz 下滑正弦），2、4 拍像军鼓（噪声脉冲），加底噪和一条持续音。"""
    rng = np.random.default_rng(seed)
    n = int(dur * sr)
    y = 0.02 * rng.standard_normal(n)
    tt = np.arange(n) / sr
    y += 0.05 * np.sin(2 * np.pi * 220 * tt)
    per = 60.0 / bpm
    k = 0
    while offset + k * per < dur - 0.3:
        s = int(round((offset + k * per) * sr))
        m = int(0.18 * sr)
        t = np.arange(m) / sr
        if k % 2 == 0:
            f = 55 + 90 * np.exp(-t * 40)
            hit = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 22)
            hit[: int(0.002 * sr)] *= np.linspace(0, 1, int(0.002 * sr))
            hit += 0.3 * rng.standard_normal(m) * np.exp(-t * 300)
        else:
            hit = rng.standard_normal(m) * np.exp(-t * 28) * 0.7
            hit[: int(0.001 * sr)] *= np.linspace(0, 1, int(0.001 * sr))
        y[s:s + m] += 0.6 * hit[: max(0, min(m, n - s))]
        k += 1
    return y


def raw_measure(y: np.ndarray, sr: int) -> dict:
    env, fps = onset_env(y, sr)
    bpm0, phase0, alts = search_tempo(env, fps)
    fit = fit_grid(env, fps, bpm0, phase0, len(y) / sr)
    fit["alts"] = alts
    fit["bpm_fold"] = bpm0
    return fit


def calibrate() -> dict:
    """用已知答案的合成节拍器量出检测偏差，并顺带验证 BPM 精度。"""
    global BIAS_MS
    rows = []
    for bpm, off in ((140.0, 0.037), (139.2, 0.121), (141.37, 0.250), (128.0, 0.0105)):
        y = synth_click_track(bpm, off, 58.0)
        fit = raw_measure(y, 44100)
        per = 60.0 / fit["bpm"]
        # 把检测到的偏移折到和真值最近的那一拍上
        d = (fit["offset"] - off + per / 2) % per - per / 2
        rows.append({"true_bpm": bpm, "got_bpm": round(fit["bpm"], 4),
                     "true_offset_ms": off * 1000, "offset_err_ms": round(d * 1000, 2),
                     "res_p95_ms": round(float(np.percentile(np.abs(fit["res_ms"][fit["good"]]), 95)), 2)})
    BIAS_MS = float(np.mean([r["offset_err_ms"] for r in rows]))
    return {"rows": rows, "bias_ms": round(BIAS_MS, 2)}


def analyze(path: Path | str, target_bpm: float = 140.0) -> dict:
    import ff

    if BIAS_MS is None:
        calibrate()
    yy, sr = ff.read(path)
    y = mono(yy)
    dur = len(y) / sr
    fit = raw_measure(y, sr)
    bpm = fit["bpm"]
    per = 60.0 / bpm
    good = fit["good"]
    res = np.abs(fit["res_ms"][good])
    wins = local_windows(fit)

    # 第一拍：拟合网格上第一个不早于 -10 ms 的拍，扣掉检测偏差
    off = fit["offset"] - BIAS_MS / 1000.0
    first = off % per
    if per - first < 0.010:
        first -= per
    # 开头静音长度（幅度首次超过峰值的 2%）
    peak = np.abs(y).max()
    lead = int(np.argmax(np.abs(y) > 0.02 * peak)) / sr
    # 文件里第一个强起音
    env, fps = onset_env(y, sr)
    thr = 0.5 * np.median(fit["ws"][good])
    idx = np.where(env[: int(3 * fps)] > thr)[0]
    first_onset = (idx[0] / fps - BIAS_MS / 1000.0) if len(idx) else float("nan")

    # 旁证：librosa
    try:
        import librosa

        y22 = librosa.resample(y.astype(np.float32), orig_sr=sr, target_sr=22050)
        tempo_lr, _ = librosa.beat.beat_track(y=y22, sr=22050, start_bpm=target_bpm)
        tempo_lr = float(np.atleast_1d(tempo_lr)[0])
    except Exception as e:  # noqa: BLE001
        tempo_lr = None
        print("librosa 旁证失败：", type(e).__name__, e, file=sys.stderr)

    local_bpms = [w["bpm"] for w in wins]
    phase_devs = [w["phase_dev_ms"] for w in wins]
    drift_32bars_ms = (32 * 4) * (60.0 / bpm - 60.0 / target_bpm) * 1000
    stable = (
        len(wins) > 0
        and max(abs(b - bpm) for b in local_bpms) < 0.5
        and max(abs(p) for p in phase_devs) < 12
        and float(np.percentile(res, 95)) < 15
        and good.sum() / max(1, len(good)) > 0.7
    )
    return {
        "file": str(path), "duration_s": round(dur, 3),
        "bpm": round(bpm, 3), "bpm_fold": round(fit["bpm_fold"], 3),
        "bpm_librosa": None if tempo_lr is None else round(tempo_lr, 2),
        "tempo_candidates": fit["alts"],
        "beat_period_ms": round(per * 1000, 3),
        "first_beat_ms": round(first * 1000, 1),
        "first_strong_onset_ms": None if np.isnan(first_onset) else round(first_onset * 1000, 1),
        "leading_silence_ms": round(lead * 1000, 1),
        "beats_total": fit["n_beats"], "beats_with_clear_onset": int(good.sum()),
        "jitter_ms": {"median": round(float(np.median(res)), 2),
                      "p95": round(float(np.percentile(res, 95)), 2),
                      "max": round(float(res.max()), 2)},
        "local_8bar": [{"from_bar": w["from_bar"], "bpm": round(w["bpm"], 3),
                        "phase_dev_ms": round(w["phase_dev_ms"], 1)} for w in wins],
        "local_bpm_range": [round(min(local_bpms), 3), round(max(local_bpms), 3)] if wins else None,
        "max_phase_dev_ms": round(max(abs(p) for p in phase_devs), 1) if wins else None,
        "drift_vs_target_over_32bars_ms": round(drift_32bars_ms, 1),
        "bar_position_profile": bar_position_profile(y, sr, fit),
        "stable": bool(stable),
        "detector_bias_ms": round(BIAS_MS, 2),
    }


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--selftest" in sys.argv:
        print(json.dumps(calibrate(), ensure_ascii=False, indent=1))
        sys.exit(0)
    cal = calibrate()
    print("校准：", json.dumps(cal, ensure_ascii=False))
    for p in sys.argv[1:]:
        print(json.dumps(analyze(p), ensure_ascii=False, indent=1))
