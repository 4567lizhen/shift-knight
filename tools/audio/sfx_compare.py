"""把几条处理好的音效放在一起量特征，用来回答「这条和那条会不会听混」。只是旁证，最后以人耳为准。

用法：python sfx_compare.py <要看的文件名...> --vs <对照的文件名...>
例：  python sfx_compare.py gear_clank_1 gear_clank_2 gear_clank_3 --vs overheat_boom_1 overheat_boom_2 mortar_land

量的东西：
- 前 250 ms 每 25 ms 的峰值（看重音是不是一上来就到）；
- 频谱重心、各频段能量占比；
- 「金属感」：200–6000 Hz 的频谱平坦度。金属撞击有几个突出的泛音，平坦度低；爆炸是噪声，平坦度高；
- 衰减：从峰值掉 20 dB 用了多久；
- 和每条对照音效的频谱差（1/3 倍频程，均方根，dB）。
"""
from __future__ import annotations

import json
import sys

import numpy as np

import el
import ff
import process as P

SR = 44100
W = P.WORK / "b2" / "sfx"


def feats(name: str) -> dict:
    y, _ = ff.read(W / f"{name}.wav")
    m = y[:, 0]
    pk = np.abs(m).max()
    k = int(0.025 * SR)
    head = [round(float(20 * np.log10(max(np.abs(m[i:i + k]).max(), 1e-6) / pk))) for i in range(0, min(k * 10, len(m)), k)]
    S = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / SR)
    tot = S.sum() + 1e-20
    band = lambda lo, hi: round(float(S[(f >= lo) & (f < hi)].sum() / tot), 3)  # noqa: E731
    # 平坦度：把频谱按 1/12 倍频程平滑后再算，免得被单个频点的毛刺左右
    edges = 200 * 2 ** (np.arange(0, 60) / 12)
    edges = edges[edges <= 6000]
    bands = np.array([S[(f >= a) & (f < b)].mean() for a, b in zip(edges[:-1], edges[1:])]) + 1e-20
    flat = float(np.exp(np.mean(np.log(bands))) / np.mean(bands))
    # 衰减
    e = np.sqrt(np.convolve(m ** 2, np.ones(int(0.02 * SR)) / int(0.02 * SR), mode="same"))
    ip = int(e.argmax())
    below = np.where(e[ip:] < e[ip] * 0.1)[0]
    t20 = float(below[0] / SR * 1000) if len(below) else float((len(e) - ip) / SR * 1000)  # 到结尾都没掉够 20 dB：记到结尾
    e3 = 100 * 2 ** (np.arange(0, 23) / 3)
    spec = np.array([10 * np.log10(S[(f >= a) & (f < b)].sum() / tot + 1e-12) for a, b in zip(e3[:-1], e3[1:])])
    return {"duration_s": round(len(m) / SR, 2), "head_25ms_db": head, "peak_at_ms": round(float(np.abs(m).argmax() / SR * 1000)),
            "centroid_hz": round(float((S * f).sum() / tot)),
            "below_150": band(20, 150), "150_1k": band(150, 1000), "1k_4k": band(1000, 4000), "above_4k": band(4000, 20000),
            "flatness_200_6k": round(flat, 3), "decay_20db_ms": round(t20), "lufs": ff.loudness(W / f"{name}.wav")["lufs"],
            "_spec": spec}


def main() -> None:
    args = sys.argv[1:]
    i = args.index("--vs") if "--vs" in args else len(args)
    mine, refs = args[:i], args[i + 1:]
    F = {n: feats(n) for n in mine + refs}
    out = {}
    for n in mine + refs:
        row = {k: v for k, v in F[n].items() if not k.startswith("_")}
        if n in mine:
            row["spec_dist_db"] = {r: round(float(np.sqrt(np.mean((F[n]["_spec"] - F[r]["_spec"]) ** 2))), 1) for r in refs}
        out[n] = row
        print(n, json.dumps(row, ensure_ascii=False))
    (el.REVIEW / "data2" / f"compare_{mine[0]}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
