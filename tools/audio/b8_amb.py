"""amb_map：世界地图界面的循环氛围（机械城堡远处的轰鸣）。12 秒无缝循环。

为什么要自己拼：循环模式（v2）出了两版，都是只有低频的轰鸣——第一版 63% 的能量在 20 Hz 以下，第二版 95% 在 40 Hz 以下，
300 Hz 以上比它低 30–40 dB，1.3 kHz 以上什么都没有。直接用的话小音箱上等于没声音。
所以：
1. 底：第二版（里面有几下很闷的大齿轮声）切掉 90 Hz 以下听不见的部分，剩下 80–640 Hz 的轰鸣；
2. 机器：游戏自己的引擎循环音放慢到三分之二（低 7 个半音，4 秒 → 6 秒，12 秒里正好两遍），只留 900 Hz 以下：远处的机器在转；
3. 汽：冷却的嘶嘶声（3 秒，12 秒里正好四遍）只留 1.5–6 kHz，音量很慢地起伏（12 秒里三个来回）：远处在漏汽，给一点空气。
三层的长度都能整除 12 秒，滤波按首尾相接来做，所以接缝是连续的。

用法：python b8_amb.py          生成 raw/audio/b2/sfx/amb_map.loop.wav（b2_proc.py 会原样使用）并打印量测
"""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy.signal import butter, resample, sosfiltfilt

import b2_proc
import el
import ff
import process as P

SR = 44100
SECONDS = 12.0
N = int(SECONDS * SR)
RAW = el.RAW / "b2" / "sfx"
W = P.WORK / "b2" / "sfx"
# 各层相对「底」的均方根（dB）
ENGINE_DB, HISS_DB = -8.0, -18.0
BED_HP, ENGINE_LP, HISS_BAND = 90.0, 900.0, (1500.0, 6000.0)


def circ(x: np.ndarray, sos) -> np.ndarray:
    """按首尾相接来滤波：前后各接一遍再滤，取中间那一遍，接缝处不会多出一个台阶。"""
    return sosfiltfilt(sos, np.concatenate([x, x, x]))[len(x): 2 * len(x)]


def rms(x: np.ndarray) -> float:
    return float(np.sqrt((x ** 2).mean()))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    tmp = W / "_amb_map.src.wav"
    ff.to_wav(RAW / "amb_map.mp3", tmp, channels=1)
    y, _ = ff.read(tmp)
    tmp.unlink(missing_ok=True)
    bed, cut = b2_proc.loop_cut(y, SECONDS)
    # 这一版首尾接不上，loop_cut 把尾巴交叉淡化进了开头，循环体短了 20 ms；按周期信号拉回整 12 秒（慢 0.17%，听不出来）
    bed = resample(bed[:, 0], N)
    bed = circ(bed, butter(4, BED_HP, "highpass", fs=SR, output="sos"))
    bed = bed / rms(bed)

    eng, _ = ff.read(W / "engine_loop.wav")  # 已经是处理好的 4 秒无缝循环
    eng = resample(eng[:, 0], N // 2)  # 按周期信号重采样：4 秒 → 6 秒，低 7 个半音，首尾仍然相接
    eng = np.tile(eng, 2)
    eng = circ(eng, butter(4, ENGINE_LP, "lowpass", fs=SR, output="sos"))
    eng = eng / rms(eng) * 10 ** (ENGINE_DB / 20)

    his, _ = ff.read(W / "cooldown.wav")  # 3 秒无缝循环
    his = resample(his[:, 0], N // 4)
    his = np.tile(his, 4)
    his = circ(his, butter(4, list(HISS_BAND), "bandpass", fs=SR, output="sos"))
    his = his * 10 ** ((1.5 * np.sin(2 * np.pi * 3 * np.arange(N) / N)) / 20)  # ±1.5 dB，12 秒三个来回
    his = his / rms(his) * 10 ** (HISS_DB / 20)

    mix = bed + eng + his
    mix = mix / np.abs(mix).max() * 10 ** (-1 / 20)
    out = RAW / "amb_map.loop.wav"
    ff.write(out, mix[:, None], SR)

    S = np.abs(np.fft.rfft(mix)) ** 2
    f = np.fft.rfftfreq(len(mix), 1 / SR)
    tot = S.sum()
    edges = [0, 40, 80, 160, 320, 640, 1280, 2560, 5120, 22050]
    shares = {f"{a}-{b}": round(float(S[(f >= a) & (f < b)].sum() / tot), 3) for a, b in zip(edges[:-1], edges[1:])}
    k = int(0.5 * SR)
    env = [round(float(20 * np.log10(rms(mix[i:i + k]) + 1e-9)), 1) for i in range(0, N, k)]
    typical = float(np.percentile(np.abs(np.diff(mix)), 99))
    info = {"seconds": SECONDS, "samples": N, "layers": {"bed": "amb_map.mp3（循环模式第二版）高通 %g Hz" % BED_HP,
                                                          "engine": "engine_loop 放慢到 2/3，低通 %g Hz，%g dB" % (ENGINE_LP, ENGINE_DB),
                                                          "hiss": "cooldown 带通 %g–%g Hz，%g dB" % (*HISS_BAND, HISS_DB)},
            "bed_loop_cut": cut, "octave_shares": shares, "rms_db_per_500ms": env,
            "rms_spread_db": round(max(env) - min(env), 1), "crest_db": round(float(20 * np.log10(np.abs(mix).max() / rms(mix))), 1),
            "wrap_jump": round(abs(float(mix[0] - mix[-1])), 5), "typical_step_p99": round(typical, 5)}
    (RAW / "amb_map.loop.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写", out)
    print("倍频程能量占比", shares)
    print("每 0.5 秒的均方根 dB", env, "起伏", info["rms_spread_db"], "dB；峰均比", info["crest_db"], "dB")
    print("接缝：首尾落差", info["wrap_jump"], "平时相邻采样的落差（99%）", info["typical_step_p99"])


if __name__ == "__main__":
    main()
