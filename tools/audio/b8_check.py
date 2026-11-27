"""第八批（2026-11-25：玩家死亡、开场、连击、三种改造技能、世界地图）原始文件和成品的体检。
这一批长短差得多（50 ms 的界面音到 12 秒的循环），所以和 b5_check.py 分开：多了「随时间怎么变」。

用法：python b8_check.py [文件名前缀...]           看原始文件（不给前缀 = 这一批全部）
      python b8_check.py --done [文件名前缀...]     看处理好的成品（raw/audio/processed/b2/sfx/*.wav）
量的东西：
- 从哪里开始响、最响处在哪、从最响处掉 20 dB 用多久、最后一次高过 −30 dB 在哪（实际有多长）；
- 包络（短的每 25 ms、长的每 100 ms 一格，相对峰值的 dB）和再起音的位置；
- 分四段的频谱重心和最强谱峰（蓄力要一路升、进子弹时间要一路降，看这个）；
- 各频段能量占比；音高和音高清晰度（要升调的声音用）。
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
BATCH = 8  # 默认看第八批；别的批次用 --batch


def load(name: str, done: bool) -> np.ndarray:
    if done:
        y, _ = ff.read(TMP / f"{name}.wav")
        return y[:, 0]
    wav = TMP / f"_{name}.chk.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    ff.to_wav(RAW / f"{name}.mp3", wav, channels=1)
    y, _ = ff.read(wav)
    wav.unlink(missing_ok=True)
    return y[:, 0]


def seg_spec(x: np.ndarray) -> tuple[int, int]:
    """这一段的频谱重心和最强谱峰（Hz）。"""
    if len(x) < 256:
        return 0, 0
    S = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    k = f >= 60
    return int(round(float((S[k] * f[k]).sum() / (S[k].sum() + 1e-20)))), int(round(float(f[k][S[k].argmax()])))


def check(name: str, done: bool = False) -> dict:
    m = load(name, done)
    pk = float(np.abs(m).max())
    start = int(np.argmax(np.abs(m) > pk * 10 ** (-30 / 20)))
    t = m[start:]
    step = 0.025 if len(t) / SR < 0.7 else 0.1
    k = int(step * SR)
    env = [round(float(20 * np.log10(max(np.abs(t[i:i + k]).max(), 1e-6) / pk))) for i in range(0, len(t), k)][:32]
    e = np.sqrt(np.convolve(t ** 2, np.ones(int(0.01 * SR)) / int(0.01 * SR), mode="same"))
    ip = int(e.argmax())
    below = np.where(e[ip:] < e[ip] * 0.1)[0]
    t20 = int(round((below[0] if len(below) else len(e) - ip) / SR * 1000))
    loud = np.where(np.abs(t) > pk * 10 ** (-30 / 20))[0]
    last30 = int(round(loud[-1] / SR * 1000)) if len(loud) else 0
    bumps = [int(i * step * 1000) for i in range(2, len(env)) if env[i] - env[i - 1] >= 6 and env[i] > -24]
    body = t[: max(int(last30 / 1000 * SR), 1024)]
    q = len(body) // 4
    quarters = [seg_spec(body[i * q:(i + 1) * q]) for i in range(4)]
    d = len(body) // 10
    tenths = [seg_spec(body[i * d:(i + 1) * d]) for i in range(10)]
    S = np.abs(np.fft.rfft(t)) ** 2
    f = np.fft.rfftfreq(len(t), 1 / SR)
    tot = S.sum() + 1e-20
    band = lambda lo, hi: round(float(S[(f >= lo) & (f < hi)].sum() / tot), 2)  # noqa: E731
    p = pitch.analyze(t)
    return {"len_ms": int(round(len(m) / SR * 1000)), "starts_ms": int(round(start / SR * 1000)),
            "peak_ms": int(round(int(np.abs(t).argmax()) / SR * 1000)), "t20_ms": t20, "last30_ms": last30,
            "step_ms": int(step * 1000), "env": env, "re_attacks_ms": bumps,
            "centroid_q": [c for c, _ in quarters], "peak_q": [pkf for _, pkf in quarters],
            "centroid_10": [c for c, _ in tenths], "peak_10": [pkf for _, pkf in tenths],
            "bands": [band(20, 150), band(150, 1000), band(1000, 4000), band(4000, 20000)],
            "f0": p["f0_hz"], "note": p["note"], "clarity": p["clarity"]}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if "--batch" in args:  # 看别的批次：--batch 9
        i = args.index("--batch")
        BATCH = int(args[i + 1])
        del args[i:i + 2]
    done = "--done" in args
    track = "--track" in args  # 多打印一行：分十段的重心和主峰（看是不是一路升 / 一路降）
    pre = [a for a in args if not a.startswith("--")]
    for s in D.SFX:
        if s.get("batch") != BATCH or (pre and not any(s["file"].startswith(x) for x in pre)):
            continue
        if s.get("from") and not done:
            continue
        if done and (s.get("layer_only") or not (TMP / f"{s['file']}.wav").exists()):
            continue
        if not done and not (RAW / f"{s['file']}.mp3").exists():
            print(f"{s['file']:22s} 还没有原始文件")
            continue
        r = check(s["file"], done)
        print(f"{s['file']:22s} {r['len_ms']:5d} ms 起于 {r['starts_ms']:4d} 最响 {r['peak_ms']:4d} 掉20dB {r['t20_ms']:4d} 末次过−30dB {r['last30_ms']:5d}"
              f" | 频段 {r['bands']} | {r['note']} {r['f0']}Hz 清晰度 {r['clarity']}")
        print(f"{'':22s} 包络/{r['step_ms']}ms {r['env']} 再起音 {r['re_attacks_ms']}")
        print(f"{'':22s} 四段重心 {r['centroid_q']} 四段主峰 {r['peak_q']}")
        if track:
            print(f"{'':22s} 十段重心 {r['centroid_10']} 十段主峰 {r['peak_10']}")
