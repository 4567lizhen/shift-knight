"""amb_village：村庄练武场的环境声，60 秒立体声无缝循环。

查到的成熟做法（见 docs/记录/音频.md 第九批）：
- 三层：一直在的底（风吹草、树叶）+ 时有时无的细节（鸟）+ 很少的点缀（风车、牛铃、鸡鸣）；
- 点缀不能按固定间隔出现，循环里显眼的单个事件越少越好；循环越长越不容易听出来；
- 鸟要和场景的地区对得上（欧洲乡村：乌鸫、知更鸟、苍头燕雀、云雀、麻雀）。

怎么拼（素材都在 b2_defs.py 第九批里，batch 9、layer_only）：
1. 底 amb_village_bed（15 秒，立体声，左右几乎不相关）：先自己做成 12 秒无缝（尾巴 3 秒交叉淡化进开头），
   再五遍接成 60 秒，第 2、4 遍左右声道对调，交界处 2 秒等功率交叉淡化——同一段风，听起来是几段不同的风。
2. 高处的鸟 amb_village_birds_b（云雀 + 麻雀，一直有）：同样做成 12 秒无缝、五遍、隔一遍对调左右；比底低 2 dB。
   对调的那几遍再错开 5–6 秒：第一版没错开，素材里最响的那句云雀每 12 秒准时出现一次（每秒均方根在 11、23、35、47 秒
   各鼓一下），这种固定间隔最容易被听出是循环。
3. 乌鸫 / 知更鸟 amb_village_birds_a：只取它两段唱得最清楚的乐句，在 60 秒里出现 5 次，间隔 10.5–14 秒不等，
   左右位置每次不同。
4. 点缀（都转成单声道、高通 100 Hz 去掉低频的轰，再按位置摆左右）：
   - 风车（美术里在北边偏左）：60 秒里吱呀 4 次，间隔 14–16 秒，偏左；
   - 牛铃：两次（一次整段三下、一次只取后两下），一左一右，很远；
   - 鸡鸣：一次，偏右，很远。
所有东西都在 60 秒里放完，不跨循环点；底和鸟本身就是无缝的，所以接缝是连续的。
最后整体峰值 −1 dBFS。b2_proc.py 原样读 raw/audio/b2/sfx/amb_village.loop.wav（stereo: True，不并成单声道）。

用法：python b9_amb.py
"""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy.signal import butter, sosfiltfilt

import el
import ff
import process as P

SR = 44100
T = 60.0
N = int(T * SR)
RAW = el.RAW / "b2" / "sfx"
W = P.WORK / "b2" / "sfx"

# 各层相对「底」的均方根（dB）。点缀按它响着的那一段算。全是假设，没人听过
BIRDS_B_DB = -2.0
BLACKBIRD_DB = 0.0
# 第一版风车 −6、牛铃 −10、鸡鸣 −12：量下来风车和牛铃在自己的频段里只比底高 0–1 dB，被风声盖住了（等于没有）。
# 现在风车 +2、牛铃 −1、鸡鸣 −9：在自己的频段里高出 4–7 dB，听得见但不抢（乌鸫是 +10–14 dB，是这一层的主角）。
WINDMILL_DB = 2.0
COWBELL_DB = -1.0
ROOSTER_DB = -9.0

# (素材, 从第几秒开始取, 取多长, 放在循环的第几秒, 左右位置 −1 左 … +1 右, 左右对调)
BLACKBIRD = [(0.0, 2.2, 2.0, -0.2, False), (9.8, 2.2, 13.5, 0.4, False), (0.0, 2.2, 24.0, 0.5, True),
             (9.8, 2.2, 38.0, -0.5, True), (0.0, 2.2, 51.0, 0.1, False)]
WINDMILL = [(4.0, -0.35), (19.0, -0.3), (35.0, -0.4), (49.5, -0.3)]
COWBELL = [(0.8, 2.0, 9.0, 0.65), (1.3, 1.5, 41.0, -0.55)]
ROOSTER = [(27.0, 0.5)]


def load(name: str, stereo: bool = True) -> np.ndarray:
    tmp = W / f"_{name}.amb.wav"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    ff.to_wav(RAW / f"{name}.mp3", tmp, channels=2 if stereo else 1)
    y, _ = ff.read(tmp)
    tmp.unlink(missing_ok=True)
    return y


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x ** 2)) + 1e-12)


def seamless(y: np.ndarray, xf: float = 3.0) -> np.ndarray:
    """把一段做成无缝：最后 xf 秒等功率淡出，叠到开头的淡入上。15 秒的素材、xf = 3 → 正好 12 秒，5 遍 = 60 秒。"""
    n = int(xf * SR)
    body = y[: len(y) - n].copy()
    t = np.linspace(0, np.pi / 2, n)[:, None]
    body[:n] = y[:n] * np.sin(t) + y[len(y) - n:] * np.cos(t)
    return body


def alternate(loop: np.ndarray, xf: float = 2.0, shift_s: float = 0.0) -> np.ndarray:
    """把一段 12 秒的无缝循环铺满 60 秒（5 遍）：第 1、3、5 遍原样，第 2、4 遍左右对调，
    遍与遍的交界处 xf 秒等功率交叉淡化。第 5 遍接回第 1 遍时两边都是原样，循环本身又是无缝的，所以 60 秒的接缝也是连续的。"""
    M = len(loop)
    assert M * 5 == N, ("素材做成无缝以后要正好 12 秒", M / SR)
    a = np.tile(loop, (5, 1))
    # 对调左右的那几遍再错开 shift_s 秒（整段循环着挪，还是无缝的）：素材里最显眼的那一下不再每 12 秒准时出现一次
    b = np.roll(a[:, ::-1], int(shift_s * SR), axis=0)
    w = np.zeros(N)
    for k in range(5):
        w[k * M: (k + 1) * M] = 1.0 if k % 2 == 0 else 0.0
    n = int(xf * SR)
    for k in range(1, 5):  # 第 k 遍的开头：从上一遍的值渐变到这一遍的值
        c = k * M
        prev, on = w[c - 1], w[c]
        w[c - n // 2: c + n // 2] = prev + (on - prev) * np.linspace(0, 1, 2 * (n // 2))
    return a * np.sin(w * np.pi / 2)[:, None] + b * np.cos(w * np.pi / 2)[:, None]


def pan(mono: np.ndarray, p: float) -> np.ndarray:
    th = (p + 1) * np.pi / 4
    return np.stack([mono * np.cos(th), mono * np.sin(th)], axis=1) * np.sqrt(2)


def place(out: np.ndarray, x: np.ndarray, at_s: float) -> None:
    a = int(at_s * SR)
    assert a + len(x) <= N, ("超出循环", at_s, len(x) / SR)
    out[a: a + len(x)] += x


def hp(x: np.ndarray, hz: float) -> np.ndarray:
    return sosfiltfilt(butter(2, hz, "highpass", fs=SR, output="sos"), x, axis=0)


def faded(x: np.ndarray, ms_in: float = 120, ms_out: float = 250) -> np.ndarray:
    if x.ndim == 1:  # 单声道的点缀：P.fade 要二维
        return P.fade(x[:, None], int(ms_in / 1000 * SR), int(ms_out / 1000 * SR))[:, 0]
    return P.fade(x, int(ms_in / 1000 * SR), int(ms_out / 1000 * SR))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    bed = alternate(seamless(hp(load("amb_village_bed"), 60)), shift_s=5.0)
    ref = rms(bed)
    birds_b = alternate(seamless(hp(load("amb_village_birds_b"), 120)), shift_s=6.0)
    birds_b *= ref / rms(birds_b) * 10 ** (BIRDS_B_DB / 20)
    out = bed + birds_b
    log = {"bed_rms_db": round(20 * np.log10(ref), 1), "events": []}

    bb = hp(load("amb_village_birds_a"), 150)
    for src, ln, at, p, swap in BLACKBIRD:
        x = bb[int(src * SR): int((src + ln) * SR)]
        x = x[:, ::-1] if swap else x
        x = faded(x, 150, 300)
        # 再按位置偏一点（立体声素材用左右平衡，不并单声道）
        g = np.array([np.cos((p + 1) * np.pi / 4), np.sin((p + 1) * np.pi / 4)]) * np.sqrt(2)
        x = x * g[None, :]
        x *= ref / rms(x) * 10 ** (BLACKBIRD_DB / 20)
        place(out, x, at)
        log["events"].append({"what": "乌鸫 / 知更鸟", "at_s": at, "pan": p})

    def mono_event(name: str, segs: list, level_db: float, what: str, hz: float = 100, cut=None) -> None:
        m = hp(load(name, stereo=False)[:, 0], hz)
        for seg in segs:
            if cut:
                src, ln, at, p = seg
                x = m[int(src * SR): int((src + ln) * SR)]
            else:
                at, p = seg
                x = m
            x = faded(x, 30, 200)
            loud = np.abs(x) > np.abs(x).max() * 10 ** (-20 / 20)
            r = rms(x[loud]) if loud.any() else rms(x)
            x = x * (ref / r * 10 ** (level_db / 20))
            place(out, pan(x, p), at)
            log["events"].append({"what": what, "at_s": at, "pan": p})

    mono_event("amb_village_windmill", WINDMILL, WINDMILL_DB, "风车吱呀")
    mono_event("amb_village_cowbell", COWBELL, COWBELL_DB, "牛铃", cut=True)
    mono_event("amb_village_rooster", ROOSTER, ROOSTER_DB, "鸡鸣", hz=300)

    out = out / np.abs(out).max() * 10 ** (-1 / 20)
    ff.write(RAW / "amb_village.loop.wav", out, SR)

    # 量一量
    S = np.abs(np.fft.rfft(out.mean(axis=1))) ** 2
    f = np.fft.rfftfreq(N, 1 / SR)
    edges = [0, 80, 160, 320, 640, 1280, 2560, 5120, 10240, 22050]
    log["octave_shares"] = {f"{a}-{b}": round(float(S[(f >= a) & (f < b)].sum() / S.sum()), 3) for a, b in zip(edges[:-1], edges[1:])}
    k = SR
    m = out.mean(axis=1)
    env = [round(float(20 * np.log10(rms(m[i:i + k]))), 1) for i in range(0, N, k)]
    log["rms_db_per_1s"] = env
    log["rms_spread_db"] = round(max(env) - min(env), 1)
    L, R = out[:, 0], out[:, 1]
    log["lr_correlation"] = round(float(np.corrcoef(L, R)[0, 1]), 3)
    log["side_vs_mid_db"] = round(float(20 * np.log10(rms(L - R) / rms(L + R))), 1)
    two = np.concatenate([out, out])
    log["wrap_jump"] = round(float(np.abs(two[N] - two[N - 1]).max()), 5)
    log["typical_step_p99"] = round(float(np.percentile(np.abs(np.diff(out, axis=0)), 99)), 5)
    (RAW / "amb_village.loop.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写", RAW / "amb_village.loop.wav")
    print("倍频程", log["octave_shares"])
    print("每秒均方根 dB", env, "起伏", log["rms_spread_db"])
    print("左右相关", log["lr_correlation"], "侧 / 中", log["side_vs_mid_db"], "dB；接缝跳变", log["wrap_jump"], "平时 99%", log["typical_step_p99"])


if __name__ == "__main__":
    main()
