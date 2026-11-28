"""短音效的响度。LUFS 量不了 0.4 秒以下的声音，这里用声级计的办法：A 计权 + 快档（125 ms 时间常数）的最大值。
只是旁证：用来把同一编号的变体拉平、给清单里的音量找个起点，最后以人耳为准。

用法：python b5_levels.py            打印 batch = 5 的各条，和几条对照（按清单音量折算成游戏里的相对声级）
      python b5_levels.py <文件名...>  只看这几条
"""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy.signal import bilinear_zpk, lfilter, sosfilt, zpk2sos

import b2_defs as D
import el
import ff
import process as P

SR = 44100
W = P.WORK / "b2" / "sfx"
REFS = ["orb", "hit_1", "hit_2", "hit_3", "hit_4", "slash_2_1", "kill_small_1", "kill_small_2", "kill_big_1", "kill_big_2",
        "mortar_land", "overheat_boom_1", "overheat_boom_2", "upshift_1", "downshift_1", "ui_move", "ui_confirm",
        "player_hurt_1", "gear_clank_1"]


def a_weight(x: np.ndarray) -> np.ndarray:
    f1, f2, f3, f4 = 20.598997, 107.65265, 737.86223, 12194.217
    z = [0, 0, 0, 0]
    p = [-2 * np.pi * f1] * 2 + [-2 * np.pi * f4] * 2 + [-2 * np.pi * f2, -2 * np.pi * f3]
    k = (2 * np.pi * f4) ** 2 * 10 ** (1.9997 / 20)
    zd, pd, kd = bilinear_zpk(z, p, k, SR)
    return sosfilt(zpk2sos(zd, pd, kd), x)


def la_fast_max(m: np.ndarray) -> float:
    """A 计权、快档（τ = 125 ms）的最大声级，dB（相对满刻度）。"""
    a = a_weight(np.concatenate([m, np.zeros(int(0.3 * SR))]))
    al = 1 - np.exp(-1 / (0.125 * SR))
    e = lfilter([al], [1, -(1 - al)], a ** 2)
    return float(10 * np.log10(e.max() + 1e-20))


def level(name: str) -> dict:
    y, _ = ff.read(W / f"{name}.wav")
    m = y[:, 0]
    return {"ms": round(len(m) / SR * 1000), "peak_db": round(P.db(np.abs(m).max()), 1), "laf_max_db": round(la_fast_max(m), 1)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    names = sys.argv[1:]
    vol_of = {s["file"]: D.SFX_VOLUME.get(s["id"], 0.6) for s in D.SFX}
    id_of = {s["file"]: s["id"] for s in D.SFX}
    if not names:
        names = [s["file"] for s in D.SFX if s.get("batch") in (5, 6, 7, 8, 9, 12, 13, 14, 15) and not s.get("loop") and not s.get("layer_only")] + REFS
    out = {}
    for n in names:
        r = level(n)
        v = vol_of.get(n, 0.6)
        r["volume"] = v
        r["in_game_db"] = round(r["laf_max_db"] + 20 * np.log10(v), 1)  # 清单音量折进去；代码里另乘的倍率不算
        out[n] = r
        print(f"{n:18s} {id_of.get(n, ''):20s} {r['ms']:5d} ms  峰值 {r['peak_db']:6.1f}  快档最大 {r['laf_max_db']:6.1f}  × 音量 {v:<4} → {r['in_game_db']:6.1f}")
    (el.REVIEW / "data2" / "levels_b5.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
