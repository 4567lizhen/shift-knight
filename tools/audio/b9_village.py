"""第九批（2026-11-25）：村庄新手教学关的音乐 music_village。

要求（主线转 Jacky）：温暖、轻快的中世纪乡村风，鲁特琴、木笛、手鼓，60–90 秒能无缝循环；不要和地牢主题撞，要有「出发前的宁静」感。
Jacky 原话：「多用多维度的提升一下这个质感，别随便做几个敷衍了事」。

定的东西（理由）：
- G 大调：主战斗曲是 E 小调，G 大调是它的关系大调（同一组音），从村庄走进城堡时调性是接得上的；
  零件拾取 G6、回血 B5、连击 E6 也都在这组音里。
- 112 BPM、4/4：比地牢的 140 慢一截（宁静），但还是轻快的步子；32 小节 = 68.6 秒，在 60–90 秒里。
- 小编制、留空：鲁特琴拨弦 + 木笛 / 锡口笛 + 框鼓（bodhrán）/ 手鼓 + 很轻的摇弦琴或提琴的持续音。
  查到的做法：乡村 / 城镇曲子编制要稀，给环境声留位置；中世纪风常用调式旋律。
- 结构照主菜单第二版的做法（那次实测要求「没有引子」模型照样给弱起）：先给 2 小节引子，循环取引子之后的 32 小节
  （A 段 16 + B 段 16），后面再多要 4 小节「A 段又回来」垫着，防止模型在循环体里收尾。

用法：python b9_village.py gen        生成（已有就跳过；超出预算保护会自己停）
      python b9_village.py loop [起始小节] [借尾巴的小节]
          切 32 小节的循环、对到 −16 LUFS、导出 OGG / M4A、量节拍和接缝。
          借尾巴的小节：把循环最后一小节的后半换成那一小节的后半（模型在最后一小节自己收尾、少了接回开头的弱起时用）。

实际这一条（2026-11-25）：模型自己多加了 2 小节引子（第 1–4 小节都偏轻），8 小节一句的句头在第 5、13、21、29 小节
（和声相似度 0.99 以上），所以循环取第 5–36 小节；但它在第 37 小节就收尾了，第 36 小节最后两个八分音符掉到 −30 dB、
少了接回句头的弱起。第 28 小节同样在句尾、前半和第 36 小节最像（音级相似 0.995），它的后半带着弱起接进第 29 小节（≈ 第 5 小节），
所以用它的后半换掉第 36 小节的后半：python b9_village.py loop 5 28
"""
from __future__ import annotations

import json
import sys

import numpy as np

import beat
import el
import ff
import process as P

SR = 44100
BPM = 112.0
BARS = 32
INTRO_BARS = 2
TAIL_BARS = 4
BAR_MS = 4 * 60_000 / BPM
RAW = el.RAW / "b2" / "music"
NAME = "village"
SUB = "b2"
DATA = el.REVIEW / "data2"

POS = [
    "warm, gentle medieval village folk tune",
    "a peaceful sunny morning in a small countryside village, the calm before setting out on a journey",
    "fingerpicked lute carrying a lilting, memorable melody",
    "wooden recorder and tin whistle answering the lute",
    "soft frame drum (bodhran) and a light tambourine keeping a steady, gentle groove",
    "a quiet hurdy-gurdy drone underneath",
    "acoustic, intimate small ensemble, sparse arrangement with room to breathe",
    "G major",
    "instrumental only",
    f"{int(BPM)} BPM",
    "4/4 time",
    "steady tempo, tight to the grid",
]
NEG = ["vocals", "singing", "choir", "spoken word", "lyrics", "tempo changes", "rubato", "slow intro", "ambient intro",
       "pickup notes", "fade in", "fade out", "long breakdown", "silence", "electric guitar", "distorted guitar",
       "synthesizer", "drum kit", "epic orchestra", "brass section", "dark", "minor key", "heavy percussion"]


def bars(n: float) -> int:
    return round(n * BAR_MS)


def plan() -> dict:
    mk = lambda text, n: {"text": text, "duration_ms": bars(n), "positive_styles": POS,  # noqa: E731
                          "negative_styles": NEG, "context_adherence": "high"}
    return {"chunks": [
        mk("[Intro] {two bars: the frame drum and the lute's fingerpicked pattern start}", INTRO_BARS),
        mk("[Village Theme A] {the full small ensemble plays from the first downbeat of this section: lute and recorder "
           "carry a warm, lilting, catchy melody over the frame drum; steady level throughout, no drop-outs}", 16),
        mk("[Village Theme B] {same tempo and groove continue without a break; the tin whistle and a fiddle play a "
           "contrasting answering phrase, a little brighter, then lead back toward Theme A; steady level, no breakdown}", 16),
        mk("[Theme A returns] {the same arrangement and level as Theme A carry on for four more bars, as if looping back "
           "to the start of Theme A; no ending, no ritardando, no fade}", TAIL_BARS),
    ]}


def gen() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    dst = RAW / f"{NAME}.mp3"
    if dst.exists():
        print("已有，跳过", dst.name)
        return
    p = plan()
    body = {"composition_plan": p, "model_id": "music_v2_5"}
    (RAW / f"{NAME}.request.json").write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(c["duration_ms"] for c in p["chunks"])
    el.guard(int(total / 1000 * 14) + 50)
    r = el.billed_post(f"b9_music_{NAME}", "/v1/music", params={"output_format": "mp3_44100_192"}, json_body=body,
                       timeout=900, save_to=dst, meta={"kind": "music", "model": "music_v2_5", "requested_ms": total, "batch": 9})
    if r.status_code != 200:
        sys.exit(1)


def bar_len() -> int:
    return int(round(BAR_MS / 1000 * SR))


def loop(start_bar: int | None = None, tail_bar: int | None = None) -> dict:
    src = RAW / f"{NAME}.wav"
    if not src.exists():
        ff.to_wav(RAW / f"{NAME}.mp3", src)
    mix, _ = ff.read(src)
    bar = bar_len()
    m = beat.mono(mix)
    rms = [float(np.sqrt(np.mean(m[P.MP3_DELAY + k * bar: P.MP3_DELAY + (k + 1) * bar] ** 2))) for k in range(len(m) // bar - 1)]
    ref = float(np.median(rms[INTRO_BARS:]))
    # 循环起点：默认是引子之后；给了起始小节（1 起算）就用它
    k0 = INTRO_BARS if start_bar is None else start_bar - 1
    S = P.MP3_DELAY + k0 * bar
    L = BARS * bar
    assert S + L + SR // 10 < len(mix), "原始文件不够长"
    body = mix[S: S + L].copy()
    if tail_bar:
        # 最后一小节的后半换成 tail_bar 的后半。拼接点放在第 3 拍前 20 ms（两边这里都是拍与拍之间的小声处），
        # ±12 ms 线性交叉淡化：第 3 拍的起音整个来自借来的那一小节。第一版把淡化放在起音正中、用等功率曲线，
        # 两个几乎一样的起音叠在一起高出 2.4 dB。节拍网格是锁死的（相位偏差 < 1 ms），节奏不会断。
        half = bar // 2
        pre = int(0.020 * SR)
        a = S + L - half - pre  # 拼接点在原始文件里的位置（循环里最后半小节之前 20 ms）
        b = P.MP3_DELAY + (tail_bar - 1) * bar + half - pre  # 借来的那一段的同一位置
        x = int(0.012 * SR)
        k = L - half - pre  # 在循环体里的位置
        w = np.linspace(0.0, 1.0, 2 * x)[:, None]
        body[k - x: k + x] = mix[a - x: a + x] * (1 - w) + mix[b - x: b + x] * w
        body[k + x:] = mix[b + x: b + half + pre]
    out = {"source": NAME, "bars": BARS, "bpm": BPM, "loop_samples": L, "loop_ms": round(L / SR * 1000, 3),
           "tail_from_bar": tail_bar,
           "start_sample_in_raw": S, "start_bar": k0 + 1, "bar_level_vs_median": [round(v / ref, 2) for v in rms],
           "seam_fade_ms": P.SEAM_FADE_MS}
    body = P.fade(body, 8, int(P.SEAM_FADE_MS / 1000 * SR))
    tmp = P.WORK / SUB / "music" / "_village_mix.wav"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    ff.write(tmp, body, SR)
    g, before = P.gain_to_lufs(tmp)
    tmp.unlink(missing_ok=True)
    body = P.apply_gain(body, g)
    out["gain_db"] = round(g, 2)
    out["loudness_before"] = before
    info = P.export(body, f"{NAME}_loop", f"{SUB}/music", to_public=f"music/{NAME}")
    info["loudness"] = ff.loudness(P.WORK / SUB / "music" / f"{NAME}_loop.wav")
    for ext in ("ogg", "m4a"):
        info["decoded_" + ext] = P.decoded_check(body, el.REVIEW / SUB / "music" / f"{NAME}_loop.{ext}")
    out["files"] = {NAME: info}
    out["beat"] = beat.analyze(P.WORK / SUB / "music" / f"{NAME}_loop.wav", target_bpm=BPM)
    old_bpm = P.BPM
    P.BPM = BPM  # seam_metrics 按模块里的 BPM 算小节线
    try:
        out["seam"] = P.seam_metrics(body)
    finally:
        P.BPM = old_bpm
    prev = np.concatenate([body[-4 * bar:], body[: 4 * bar]])
    prev = P.fade(prev, int(0.02 * SR), int(0.3 * SR))
    out["seam_preview"] = P.export(prev, f"{NAME}_loop_seam_preview", f"{SUB}/music")
    out["seam_preview"]["seam_at_s"] = round(4 * bar / SR, 3)
    cost = {}
    for line in el.LEDGER.read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = json.loads(line)
            cost[e["label"]] = cost.get(e["label"], 0) + int(e.get("credits", 0))
    out["credits"] = {"music": cost.get(f"b9_music_{NAME}", 0)}
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / f"loop_{NAME}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    b = out["beat"]
    print(NAME, "起点第", k0 + 1, "小节 | 各小节电平（相对中位数）", out["bar_level_vs_median"])
    print("  增益", out["gain_db"], "| 响度", info["loudness"], "| 节拍", b["bpm"], "librosa", b["bpm_librosa"],
          "第一拍", b["first_beat_ms"], "ms", "稳" if b["stable"] else "不稳", "| 抖动", b["jitter_ms"],
          "| 局部", b["local_bpm_range"], "相位最大偏", b["max_phase_dev_ms"])
    print("  接缝", json.dumps(out["seam"], ensure_ascii=False))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    if cmd == "gen":
        gen()
    elif cmd == "loop":
        beat.calibrate()
        loop(int(sys.argv[2]) if len(sys.argv) > 2 else None, int(sys.argv[3]) if len(sys.argv) > 3 else None)
    print("账本合计", el.ledger_total())
