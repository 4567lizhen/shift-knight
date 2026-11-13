"""判断小节线落在哪一拍：按八分音符位置统计底鼓频段、军鼓频段的起音强度，
以及逐拍的和声变化（和弦通常在小节线上换）。

用法：python downbeat.py <wav> <第一拍毫秒> [bpm]
"""
from __future__ import annotations

import sys

import numpy as np

import beat
import ff


def profile(path: str, first_ms: float, bpm: float = 140.0) -> dict:
    yy, sr = ff.read(path)
    y = beat.mono(yy)
    per = 60.0 / bpm
    half = per / 2
    lo, fps = beat.onset_env(y, sr, 30, 150)
    sn, _ = beat.onset_env(y, sr, 180, 400)
    hi, _ = beat.onset_env(y, sr, 2000, 9000)
    n8 = int((len(y) / sr - first_ms / 1000) / half)
    tab = np.zeros((3, 8))
    cnt = np.zeros(8)
    for i in range(n8):
        t = first_ms / 1000 + i * half
        for r, env in enumerate((lo, sn, hi)):
            tab[r, i % 8] += beat.peak_near(env, fps, t, 0.025)[1]
        cnt[i % 8] += 1
    tab /= np.maximum(cnt, 1)
    tab = tab / tab.max(axis=1, keepdims=True)

    import librosa

    y22 = librosa.resample(y.astype(np.float32), orig_sr=sr, target_sr=22050)
    C = librosa.feature.chroma_cqt(y=y22, sr=22050, hop_length=256)
    cf = 22050 / 256
    nb = int((len(y) / sr - first_ms / 1000) / per) - 1
    cb = []
    for k in range(nb):
        a = int((first_ms / 1000 + k * per + 0.03) * cf)
        b = int((first_ms / 1000 + (k + 1) * per - 0.03) * cf)
        v = np.median(C[:, a:b], axis=1)
        cb.append(v / (np.linalg.norm(v) + 1e-9))
    cb = np.array(cb)
    change = 1 - np.sum(cb[1:] * cb[:-1], axis=1)  # change[k] = 进入第 k+1 拍时的变化
    ch4 = np.zeros(4)
    c4 = np.zeros(4)
    ch16 = np.zeros(16)
    c16 = np.zeros(16)
    for k, v in enumerate(change):
        pos = (k + 1)
        ch4[pos % 4] += v
        c4[pos % 4] += 1
        ch16[pos % 16] += v
        c16[pos % 16] += 1
    ch4 /= np.maximum(c4, 1)
    ch16 /= np.maximum(c16, 1)
    # 每拍的整体能量，看音乐从第几拍开始
    rms = [float(np.sqrt(np.mean(y[int((first_ms / 1000 + k * per) * sr): int((first_ms / 1000 + (k + 1) * per) * sr)] ** 2)))
           for k in range(8)]
    return {
        "eighth_positions(1 & 2 & 3 & 4 &)": {
            "kick_band_30_150": tab[0].round(2).tolist(),
            "snare_body_180_400": tab[1].round(2).tolist(),
            "high_2k_9k": tab[2].round(2).tolist(),
        },
        "chord_change_by_beat_in_bar": (ch4 / ch4.max()).round(2).tolist(),
        "chord_change_by_beat_in_4bars": (ch16 / ch16.max()).round(2).tolist(),
        "rms_first_8_beats": [round(v, 4) for v in rms],
    }


if __name__ == "__main__":
    import json

    sys.stdout.reconfigure(encoding="utf-8")
    p = sys.argv[1]
    first = float(sys.argv[2])
    bpm = float(sys.argv[3]) if len(sys.argv) > 3 else 140.0
    print(p, "第一拍", first)
    print(json.dumps(profile(p, first, bpm), ensure_ascii=False, indent=1))
