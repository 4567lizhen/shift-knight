"""第十五批（BOSS MK II）里要按代码时间拼出来的几条。写成 raw/audio/b2/sfx/<名字>.built.wav（一次性）或 .loop.wav（循环），
b2_proc.py 再按普通音效处理（卡开头、收尾、峰值 −1 dBFS、OGG / M4A）。时间照 sk-forge 会话 worktree 里的 src/data/mk2.ts。

- 导弹落满（sfx_mk2_missile_rain）：代码是预警 2.5 秒后 1.0 秒里落 16 发。三条素材都不是「一秒里一串爆炸」
  （_1 是一声大爆炸慢慢落、_2 三四下、_3 全是 1 kHz 以上的噼啪），自己排：12 下单发爆炸（火箭落地的两条 + 导弹落满 _1 的开头），
  起点在 0–1.0 秒里随机散开（第一下在 0、两下之间至少 45 ms），每下随机变速 0.85–1.2、随机小 0–8 dB；两个变体用不同的随机种子。
  代码放一次就行（第一发落地时），不要每发放一次——16 发一秒里各放一声会糊成一片、还顶到音量上限。
- 跪下（sfx_mk2_kneel）：代码跪 2 秒后双腿炸开。前面是倒下跪地（kneel_drop_1：0–1.1 秒），0.25 秒起叠上过载的电流尖啸
  （overload_1，播放速度从 0.8 滑到 1.3 = 越来越尖，从 −18 dB 一路抬到 0），正好 2.0 秒、停在最尖的地方接爆腿。
- 内核脉冲（sfx_mk2_core_pulse）：代码预警 1.0 秒（内核一圈圈变亮）后冲击波扩散 0.35 秒。0–1.0 秒蓄能（越来越高、越来越响），
  正好第 1.0 秒「轰」地放出去（冲击波素材）。两个变体：中频的嗡嗡蓄能 + 带电的冲击波；低沉的蓄能 + 闷的冲击波。
- 激光持续（sfx_mk2_laser，循环）：laser_2 的 0.85–2.65 秒是一段稳的光束声（47% 在 1–4 kHz），叠低 10 dB 的 laser_1
  （93% 在 4 kHz 以上的嘶嘶）当灼烧的质感，首尾交叉淡化 120 ms 做成 1.8 秒的循环。代码转 5 秒时一直循环、停的时候淡出。
- 六足爬行（sfx_mk2_crawl，循环）：crawl_4（63% 在 150 Hz 以下的重脚步）+ 低 6 dB 的 crawl_5（中高频的金属嗒嗒），
  两条都是循环模型出的 2 秒，叠起来还是 2 秒的无缝循环。代码爬的时候放、冲刺时可以用 setLoop 的 rate 调快。

用法：python b15_build.py      写全部，打印每条的长度、关键时刻和频段
"""
from __future__ import annotations

import sys

import numpy as np

import b2_proc as BP
import el
import ff
import process as P

SR = 44100
RAW = el.RAW / "b2" / "sfx"
W = P.WORK / "b2" / "sfx"


def load(name: str, head_db: float = -30.0) -> np.ndarray:
    """单声道，从第一次高过峰值 head_db 的地方前 1 ms 开始"""
    tmp = W / f"_{name}.b15.wav"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    ff.to_wav(RAW / f"{name}.mp3", tmp, channels=1)
    y, _ = ff.read(tmp)
    tmp.unlink(missing_ok=True)
    m = y[:, 0]
    if head_db is None:
        return m
    a = int(np.argmax(np.abs(m) > np.abs(m).max() * 10 ** (head_db / 20)))
    return m[max(0, a - int(0.001 * SR)):]


def raw_loop(name: str, seconds: float) -> np.ndarray:
    """循环模型出的素材：按 b2_proc 的做法取标称长度"""
    tmp = W / f"_{name}.b15.wav"
    ff.to_wav(RAW / f"{name}.mp3", tmp, channels=1)
    y, _ = ff.read(tmp)
    tmp.unlink(missing_ok=True)
    body, _ = BP.loop_cut(y, seconds)
    return body[:, 0]


def speed(x: np.ndarray, r: float) -> np.ndarray:
    n = int(round(len(x) / r))
    return np.interp(np.arange(n) * r, np.arange(len(x)), x)


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x ** 2)) + 1e-12)


def env_db(n: int, db0: float, db1: float) -> np.ndarray:
    return 10 ** (np.linspace(db0, db1, n) / 20)


def fade(x: np.ndarray, fi_ms: float, fo_ms: float) -> np.ndarray:
    return P.fade(x[:, None], int(fi_ms / 1000 * SR), int(fo_ms / 1000 * SR))[:, 0]


def place(buf: np.ndarray, x: np.ndarray, at: float, gain: float = 1.0) -> None:
    a = int(round(at * SR))
    n = min(len(x), len(buf) - a)
    if n > 0:
        buf[a: a + n] += x[:n] * gain


def bands(x: np.ndarray) -> dict:
    S = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    t = S.sum()
    e = [0, 150, 1000, 4000, 22050]
    return {f"{a}-{b}": round(float(S[(f >= a) & (f < b)].sum() / t), 2) for a, b in zip(e[:-1], e[1:])}


def write(name: str, y: np.ndarray, loop: bool = False) -> None:
    y = y / max(float(np.abs(y).max()), 1e-9) * 10 ** (-1 / 20)
    ff.write(RAW / f"{name}.{'loop' if loop else 'built'}.wav", y[:, None], SR)
    env = np.abs(y)
    print(f"{name}: {len(y) / SR:.3f} 秒 | 最响在 {np.argmax(env) / SR * 1000:.0f} ms | 频段 {bands(y)}")


def rain() -> None:
    grains = [fade(load("mk2_rocket_hit_1")[: int(0.55 * SR)], 0, 120),
              fade(load("mk2_rocket_hit_2")[: int(0.55 * SR)], 0, 120),
              fade(load("mk2_missile_rain_1")[: int(0.60 * SR)], 0, 150)]
    for k, seed in ((1, 7), (2, 23)):
        rng = np.random.default_rng(seed)
        t = [0.0]
        while len(t) < 12:
            c = float(rng.uniform(0.03, 1.0))
            if all(abs(c - x) >= 0.045 for x in t):
                t.append(c)
        t.sort()
        buf = np.zeros(int(1.8 * SR))
        for i, at in enumerate(t):
            g = grains[int(rng.integers(len(grains)))] if i else grains[2]  # 第一下用最大的那条
            g = speed(g, float(rng.uniform(0.85, 1.2)))
            place(buf, g / max(np.abs(g).max(), 1e-9), at, 10 ** (-float(rng.uniform(0, 8)) / 20) if i else 1.0)
        n = int(np.nonzero(np.abs(buf) > np.abs(buf).max() * 10 ** (-50 / 20))[0][-1]) + int(0.02 * SR)
        write(f"mk2_rain_{k}", fade(buf[:n], 0, 200))
        print("   爆炸时刻（秒）", [round(x, 2) for x in t])


def kneel() -> None:
    n = int(2.0 * SR)
    buf = np.zeros(n)
    drop = fade(load("mk2_kneel_drop_1")[: int(1.1 * SR)], 0, 250)
    drop /= np.abs(drop).max()
    place(buf, drop, 0.0)
    ov = load("mk2_overload_1", head_db=-40)
    ov = BP.glide(ov[:, None], 0.8, 1.3)[:, 0]
    m = n - int(0.25 * SR)
    ov = np.pad(ov, (0, max(0, m - len(ov))))[:m]
    ov = fade(ov, 60, 0) * env_db(m, -18, 0)
    ov *= rms(drop[: int(0.6 * SR)]) / rms(ov[-int(0.3 * SR):]) * 10 ** (-2 / 20)  # 结尾的尖啸比跪地那一下小 2 dB
    place(buf, ov, 0.25)
    write("mk2_kneel_1", fade(buf, 0, 5))


def core_pulse() -> None:
    for k, ch_name, ch_glide, waves in ((1, "mk2_core_charge_2", (0.85, 1.25), [("mk2_core_wave_2", 0), ("mk2_core_wave_3", -3)]),
                                        (2, "mk2_core_charge_1", (0.9, 1.3), [("mk2_core_wave_1", 0), ("mk2_core_wave_2", -6)])):
        ch = load(ch_name, head_db=-40)
        ch = BP.glide(ch[:, None], *ch_glide)[:, 0]
        m = int(1.0 * SR)
        ch = np.pad(ch, (0, max(0, m - len(ch))))[:m]
        ch = fade(ch, 30, 8) * env_db(m, -14, 0)
        ch /= np.abs(ch).max()
        buf = np.zeros(int(2.0 * SR))
        place(buf, ch * 10 ** (-4 / 20), 0.0)  # 蓄能比冲击波小 4 dB：冲击波那一下要最响
        for w, g in waves:
            x = fade(load(w)[: int(0.9 * SR)], 0, 200)
            place(buf, x / np.abs(x).max(), 1.0, 10 ** (g / 20))
        n = int(np.nonzero(np.abs(buf) > np.abs(buf).max() * 10 ** (-50 / 20))[0][-1]) + int(0.02 * SR)
        write(f"mk2_core_pulse_{k}", fade(buf[:n], 0, 150))


def seamless(x: np.ndarray, L: int, xf: int) -> np.ndarray:
    """取 L + xf 长的一段，把多出来的尾巴等功率交叉淡化进开头：结果长 L，首尾接得上"""
    seg = x[: L + xf]
    out = seg[:L].copy()
    t = np.linspace(0, np.pi / 2, xf)
    out[:xf] = seg[:xf] * np.sin(t) + seg[L: L + xf] * np.cos(t)
    return out


def laser() -> None:
    a = load("mk2_laser_2", head_db=None)
    b = load("mk2_laser_1", head_db=None)
    L, xf = int(1.8 * SR), int(0.12 * SR)
    body = a[int(0.85 * SR): int(0.85 * SR) + L + xf]
    sizzle = b[int(0.5 * SR): int(0.5 * SR) + L + xf]
    mix = body / rms(body) + sizzle / rms(sizzle) * 10 ** (-10 / 20)
    y = seamless(mix, L, xf)
    write("mk2_laser_loop_1", y, loop=True)
    print("   接缝跳变", round(abs(float(y[0] - y[-1])), 4), "相邻样本 99% 分位", round(float(np.percentile(np.abs(np.diff(y)), 99)), 4))


def crawl() -> None:
    a = raw_loop("mk2_crawl_4", 2.0)
    b = raw_loop("mk2_crawl_5", 2.0)
    n = min(len(a), len(b))
    y = a[:n] / rms(a[:n]) + b[:n] / rms(b[:n]) * 10 ** (-6 / 20)
    write("mk2_crawl_loop_1", y, loop=True)
    print("   接缝跳变", round(abs(float(y[0] - y[-1])), 4), "相邻样本 99% 分位", round(float(np.percentile(np.abs(np.diff(y)), 99)), 4))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for f in (rain, kneel, core_pulse, laser, crawl):
        f()
