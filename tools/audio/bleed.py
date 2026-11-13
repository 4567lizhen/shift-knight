"""分轨串音的两个针对性指标（旁证，最后以人耳为准）。用法：python bleed.py

1. 旋律有没有漏进鼓轨：逐拍比较鼓轨和「原曲 − 鼓」的音高分布随时间的变化。
   鼓轨干净的话两者不相关（≈0）；对照组是吉他轨（应当很相关）和把鼓轨时间打乱后的结果（噪声底）。
2. 鼓有没有漏进游戏用的「其余」轨（= 原曲 − 鼓 − 贝斯）：在鼓轨最强的 80 个高频起音处，
   比较两条轨 6–16 kHz 的瞬时能量增量。其余轨里本来就踩在拍子上的乐器也会算进去，所以这是串音的上限。
"""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy.signal import butter, find_peaks, sosfiltfilt

import beat
import el
import ff
from process import LOOP_SRC, MP3_DELAY, SR


def main() -> None:
    import librosa

    # 不带参数 = 第一批的 B 曲；也可以给「原曲 wav」和「分轨目录」，比如第二批的 BOSS 曲
    if len(sys.argv) > 2:
        from pathlib import Path

        mix, _ = ff.read(Path(sys.argv[1]))
        sd = Path(sys.argv[2])
    else:
        mix, _ = ff.read(el.RAW / "music" / f"{LOOP_SRC}.wav")
        sd = el.RAW / "stems" / LOOP_SRC
    st = {}
    for n in ("drums", "bass", "guitar", "other"):
        y, _ = ff.read(sd / f"{n}.wav")
        st[n] = y[MP3_DELAY:]
    n = min([len(mix)] + [len(v) for v in st.values()])
    mix = beat.mono(mix[:n])
    st = {k: beat.mono(v[:n]) for k, v in st.items()}
    other3 = mix - st["drums"] - st["bass"]
    rest = mix - st["drums"]

    # ---- 1. 旋律漏进鼓轨？
    per = 60.0 / 140.0
    first = MP3_DELAY / SR

    def beat_chroma(y: np.ndarray) -> np.ndarray:
        y22 = librosa.resample(y.astype(np.float32), orig_sr=SR, target_sr=22050)
        C = librosa.feature.chroma_cqt(y=y22, sr=22050, hop_length=256, fmin=librosa.note_to_hz("C3"), n_octaves=4)
        cf = 22050 / 256
        rows = []
        k = 0
        while first + (k + 1) * per < len(y) / SR - 2.0:
            a = int((first + k * per + 0.06) * cf)  # 跳过拍头的鼓击
            b = int((first + (k + 1) * per - 0.02) * cf)
            rows.append(C[:, a:b].mean(axis=1))
            k += 1
        R = np.array(rows)
        return R - R.mean(axis=0, keepdims=True)

    def corr(a: np.ndarray, b: np.ndarray) -> float:
        a = a.ravel()
        b = b.ravel()
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))

    ref = beat_chroma(rest)
    dr = beat_chroma(st["drums"])
    gt = beat_chroma(st["guitar"])
    rng = np.random.default_rng(0)
    shuffled = [corr(ref, dr[rng.permutation(len(dr))]) for _ in range(200)]
    melodic = {
        "drums_vs_rest": round(corr(ref, dr), 3),
        "control_guitar_vs_rest": round(corr(ref, gt), 3),
        "noise_floor_shuffled_p95": round(float(np.percentile(np.abs(shuffled), 95)), 3),
    }

    # ---- 2. 鼓漏进其余轨？
    sos = butter(4, [6000, 16000], btype="bandpass", fs=SR, output="sos")
    dh = sosfiltfilt(sos, st["drums"])
    oh = sosfiltfilt(sos, other3)
    env, fps = beat.onset_env(st["drums"], SR, 5000, 16000)
    pk, prop = find_peaks(env, distance=int(0.1 * fps), height=np.percentile(env, 90))
    top = pk[np.argsort(prop["peak_heights"])[::-1][:80]]

    def e(x: np.ndarray, t0: float, t1: float) -> float:
        a, b = max(0, int(t0 * SR)), int(t1 * SR)
        return float(np.sum(x[a:b] ** 2))

    num = den = 0.0
    for p in top:
        t = p / fps
        d_exc = max(e(dh, t - 0.005, t + 0.040) - e(dh, t - 0.060, t - 0.015), 0)
        o_exc = max(e(oh, t - 0.005, t + 0.040) - e(oh, t - 0.060, t - 0.015), 0)
        num += o_exc
        den += d_exc
    hf = {"hits_checked": int(len(top)),
          "other_vs_drums_hf_transient_db": round(10 * np.log10(num / den + 1e-12), 1)}

    out = {"melody_in_drums": melodic, "drums_in_other": hf}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    (sd / "bleed.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
