"""sfx_acid_sizzle：骑士站在绿色腐蚀液里时的循环音（主线 2026-11-24 提的）。

要求：腐蚀液在金属靴子上滋滋作响，1–2 秒无缝循环，不要太响，而且**不能像 sfx_cooldown**
（过热冷却的蒸汽嘶嘶声），玩家要能分辨。

做法：三种写法各出一条 2 秒的循环候选，量几项特征，和 sfx_cooldown、sfx_engine_loop 对比，
挑离冷却声最远、又没有明显空档的一条。用法：
    python acid_takes.py gen        生成（已有的跳过）
    python acid_takes.py analyze    量特征、打印对比
    python acid_takes.py pick A     把选中的那条定为 raw/audio/b2/sfx/acid_sizzle.mp3
"""
from __future__ import annotations

import json
import shutil
import sys

import numpy as np

import el
import ff

RAW = el.RAW / "b2" / "sfx"
SECONDS = 2.0
MODEL = "eleven_text_to_sound_v2"
SR = 44100

TAKES = {
    "A": "Strong acid corroding a steel plate: a wet, bubbling chemical fizz with fast tiny crackles and pops, "
         "like liquid eating into metal. Close, bright, bubbly and gritty, constant intensity, no voice.",
    "B": "Acid sizzling on hot metal boots: a frying-pan sizzle with dense bubbling, fizzing foam and little "
         "sputtering pops, wet and aggressive, constant intensity, no voice.",
    "C": "Corrosive slime dissolving metal: thick gurgling bubbles and an effervescent fizz with sharp crackling "
         "ticks, like a big fizzing tablet in a metal cup, close and wet, constant intensity, no voice.",
}


# 第二轮：循环模式（v2）在 2 秒这么短的时长下包络不稳——A、B 开头有 0.6 秒几乎没声，C 是平稳的高频嘶声、
# 和冷却声太像。改用 v3 出一段更长的连续声，自己截最平稳的一段做交叉淡化循环（见 loopify）。
TAKES_V3 = {
    "D": (4.0, "Close-up of strong acid eating into metal, heard continuously with no pauses: thick wet bubbling and "
               "gurgling, dense fizzing foam and rapid tiny crackling pops, like a pot at a rolling boil mixed with soda "
               "fizz. Steady and even from start to finish, no build-up, no fade, no steam or air hiss, no voice."),
    "E": (3.5, "Thick slime bubbling and blooping continuously on a metal surface: low-pitched gloopy bubbles popping "
               "one after another with a gritty wet fizz and little sizzling crackles. Steady and even from start to "
               "finish, no pauses, no build-up, no air hiss, no voice."),
}


def spent_b3() -> int:
    return sum(int(json.loads(x).get("credits", 0)) for x in el.LEDGER.read_text(encoding="utf-8").splitlines()
               if x.strip() and json.loads(x).get("batch") == 3)


def gen_v3(k: str) -> None:
    sec, text = TAKES_V3[k]
    dst = RAW / f"acid_sizzle.take{k}.mp3"
    if dst.exists():
        print("  已有，跳过", dst.name)
        return
    if spent_b3() + int(sec * 11) + 2 > 150:
        raise SystemExit(f"这条音效的上限是 150 积分，已花 {spent_b3()}")
    el.billed_post(
        f"b3_sfx_acid_sizzle_{k}", "/v1/sound-generation", params={"output_format": "mp3_44100_192"},
        json_body={"text": text, "model_id": "eleven_text_to_sound_v3", "duration_seconds": sec, "prompt_influence": 0.5},
        timeout=300, save_to=dst,
        meta={"kind": "sfx", "model": "eleven_text_to_sound_v3", "seconds": sec, "loop": False, "batch": 3},
    )


def level_profile(m: np.ndarray, win: float = 0.075) -> np.ndarray:
    k = int(win * SR)
    n = len(m) // k
    return 20 * np.log10(np.sqrt(np.mean(m[: n * k].reshape(n, k) ** 2, axis=1)) + 1e-9)


def loopify(k: str, length: float = 2.0, xfade: float = 0.15) -> dict:
    """从一段连续的声音里截最平稳的 length 秒，把紧接其后的 xfade 秒交叉淡化进开头，得到首尾相接的循环。"""
    m = decode(RAW / f"acid_sizzle.take{k}.mp3")
    W, X = int(length * SR), int(xfade * SR)
    best = None
    lead = int(0.15 * SR)  # 开头留 0.15 秒，避开起音
    for s0 in range(lead, len(m) - W - X - int(0.1 * SR), int(0.025 * SR)):
        prof = level_profile(m[s0: s0 + W + X])
        score = float(np.std(prof)) + 0.5 * float(np.median(prof) - prof.min())
        if best is None or score < best[0]:
            best = (score, s0, float(np.std(prof)), float(prof.min() - np.median(prof)))
    _, s0, swing, dip = best
    body = m[s0: s0 + W + X].copy()
    out = body[:W].copy()
    t = np.linspace(0, np.pi / 2, X)
    out[:X] = body[:X] * np.sin(t) + body[W: W + X] * np.cos(t)
    wav = RAW / "acid_sizzle.loop.wav"
    ff.write(wav, out[:, None], SR)
    info = {"take": k, "start_s": round(s0 / SR, 3), "length_s": length, "xfade_s": xfade,
            "window_level_swing_db": round(swing, 2), "window_deepest_dip_db": round(dip, 1),
            "wrap_jump": round(abs(float(out[0] - out[-1])), 4),
            "step_p99": round(float(np.percentile(np.abs(np.diff(out)), 99)), 4)}
    (RAW / "acid_sizzle.loop.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print("循环已做好：", json.dumps(info, ensure_ascii=False))
    return info


def gen() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for k, text in TAKES.items():
        dst = RAW / f"acid_sizzle.take{k}.mp3"
        if dst.exists():
            print("  已有，跳过", dst.name)
            continue
        spent = sum(int(json.loads(x).get("credits", 0)) for x in el.LEDGER.read_text(encoding="utf-8").splitlines()
                    if x.strip() and json.loads(x).get("batch") == 3)
        if spent + 30 > 150:
            raise SystemExit(f"这条音效的上限是 150 积分，已花 {spent}")
        el.billed_post(
            f"b3_sfx_acid_sizzle_{k}", "/v1/sound-generation", params={"output_format": "mp3_44100_192"},
            json_body={"text": text, "model_id": MODEL, "duration_seconds": SECONDS, "prompt_influence": 0.5, "loop": True},
            timeout=300, save_to=dst,
            meta={"kind": "sfx", "model": MODEL, "seconds": SECONDS, "loop": True, "batch": 3},
        )


def decode(path) -> np.ndarray:
    tmp = path.with_suffix(".tmp.wav")
    ff.to_wav(path, tmp, channels=1)
    y, _ = ff.read(tmp)
    tmp.unlink()
    return y[:, 0]


def features(m: np.ndarray) -> dict:
    """几项能把「蒸汽嘶嘶」和「冒泡滋滋」分开的特征。"""
    m = m / (np.abs(m).max() + 1e-12)
    S = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / SR)
    tot = S.sum() + 1e-20
    centroid = float((S * f).sum() / tot)
    band = lambda lo, hi: float(S[(f >= lo) & (f < hi)].sum() / tot)  # noqa: E731
    # 短时电平的起伏：蒸汽声平稳，冒泡声一跳一跳
    k = int(0.010 * SR)
    rms = np.sqrt(np.mean(m[: len(m) // k * k].reshape(-1, k) ** 2, axis=1))
    rms_db = 20 * np.log10(rms + 1e-9)
    # 突起的个数：10 ms 电平比前后 50 ms 的中位高 6 dB 以上算一次「啪」
    from scipy.ndimage import median_filter

    base = median_filter(rms_db, size=11, mode="wrap")
    pops = int(np.sum((rms_db - base) > 6.0))
    # 每 1/3 倍频程的能量（dB），用来算两条声音的频谱距离
    edges = 100 * 2 ** (np.arange(0, 23) / 3)
    spec = np.array([10 * np.log10(S[(f >= a) & (f < b)].sum() / tot + 1e-12) for a, b in zip(edges[:-1], edges[1:])])
    step = np.abs(np.diff(m))
    return {
        "centroid_hz": round(centroid), "below_500": round(band(20, 500), 3), "500_4k": round(band(500, 4000), 3),
        "above_4k": round(band(4000, 20000), 3),
        "level_swing_db": round(float(np.std(rms_db)), 2), "pops_per_s": round(pops / (len(m) / SR), 1),
        "quietest_10ms_db": round(float(rms_db.min() - np.median(rms_db)), 1),
        "crest_db": round(float(20 * np.log10(1 / (np.sqrt(np.mean(m ** 2)) + 1e-12))), 1),
        "wrap_jump": round(abs(float(m[0] - m[-1])), 4), "step_p99": round(float(np.percentile(step, 99)), 4),
        "decoded_samples": int(len(m)), "_spec": spec,
    }


def analyze() -> dict:
    refs = {"sfx_cooldown": RAW / "cooldown.mp3", "sfx_engine_loop": RAW / "engine_loop.mp3"}
    feats = {k: features(decode(p)) for k, p in refs.items()}
    for k in list(TAKES) + list(TAKES_V3):
        p = RAW / f"acid_sizzle.take{k}.mp3"
        if p.exists():
            feats["take " + k] = features(decode(p))
    lp = RAW / "acid_sizzle.loop.wav"
    if lp.exists():
        feats["最终循环"] = features(ff.read(lp)[0][:, 0])
    cool = feats["sfx_cooldown"]
    eng = feats["sfx_engine_loop"]
    out = {}
    for k, v in feats.items():
        row = {a: b for a, b in v.items() if not a.startswith("_")}
        row["spec_dist_to_cooldown_db"] = round(float(np.sqrt(np.mean((v["_spec"] - cool["_spec"]) ** 2))), 1)
        row["spec_dist_to_engine_db"] = round(float(np.sqrt(np.mean((v["_spec"] - eng["_spec"]) ** 2))), 1)
        out[k] = row
        print(k, json.dumps(row, ensure_ascii=False))
    (el.REVIEW / "data2").mkdir(parents=True, exist_ok=True)
    (el.REVIEW / "data2" / "acid_takes.json").write_text(
        json.dumps({"prompts": {**TAKES, **{k: v[1] for k, v in TAKES_V3.items()}}, "features": out},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def pick(k: str) -> None:
    shutil.copyfile(RAW / f"acid_sizzle.take{k}.mp3", RAW / "acid_sizzle.mp3")
    print("已选", k, "→", RAW / "acid_sizzle.mp3")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    if cmd == "gen":
        gen()
    elif cmd == "analyze":
        analyze()
    elif cmd == "pick":
        pick(sys.argv[2])
    elif cmd == "gen_v3":
        gen_v3(sys.argv[2])
    elif cmd == "loopify":
        loopify(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 2.0)
    elif cmd == "profile":
        for k in sys.argv[2:]:
            m = decode(RAW / f"acid_sizzle.take{k}.mp3")
            m = m / np.abs(m).max()
            print(k, " ".join(f"{v:.0f}" for v in level_profile(m)))
