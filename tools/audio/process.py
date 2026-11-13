"""把 raw/audio/ 里的原始文件处理成样张。

用法：python process.py music | loop | sfx | vo | all

- 解码、量响度、编码用 ffmpeg；削静音、淡入淡出、线性增益、循环切割用 numpy（样本级可控）。
- 音乐 / 旁白：线性增益到 −16 LUFS（真峰值不超过 −1 dBTP）。不用 loudnorm 的动态模式，
  因为它会改瞬态，而且分轨必须和整曲用同一个增益才能加回原曲。
- 音效：单声道，采样峰值 −1 dBFS。
- 每类都导出 OGG Vorbis + M4A(AAC)，44.1 kHz。
- 测量结果写进 review/音频样张/data/*.json，试听页和记录都从这里取数。
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np

import beat
import el
import ff

SR = 44100
REVIEW = el.REVIEW
PUBLIC = el.ROOT / "public" / "assets" / "audio"
WORK = el.RAW / "processed"
DATA = REVIEW / "data"

BPM = 140.0
MP3_DELAY = 1105  # 接口返回的 MP3 解码后开头多出的采样数（实测：分轨相对原曲正好晚这么多）


def db(x: float) -> float:
    return float(20 * np.log10(max(float(x), 1e-12)))


def save_json(name: str, obj) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def fade(y: np.ndarray, n_in: int, n_out: int) -> np.ndarray:
    y = y.copy()
    if n_in > 0:
        y[:n_in] *= (0.5 - 0.5 * np.cos(np.pi * np.arange(n_in) / n_in))[:, None]
    if n_out > 0:
        y[-n_out:] *= (0.5 + 0.5 * np.cos(np.pi * np.arange(n_out) / n_out))[:, None]
    return y


def trim(y: np.ndarray, head_db: float, tail_db: float, pre_ms: float, post_ms: float) -> tuple[np.ndarray, int, int]:
    """按相对峰值的门限削首尾静音。返回（结果，起点采样，终点采样）。"""
    m = np.abs(y).max(axis=1)
    pk = m.max()
    a = int(np.argmax(m > pk * 10 ** (head_db / 20)))
    b = len(m) - int(np.argmax(m[::-1] > pk * 10 ** (tail_db / 20)))
    a = max(0, a - int(pre_ms / 1000 * SR))
    b = min(len(m), b + int(post_ms / 1000 * SR))
    return y[a:b], a, b


def gain_to_lufs(wav_in: Path, target: float = -16.0, ceiling_tp: float = -1.0) -> tuple[float, dict]:
    """返回要加的线性增益（dB）和处理前的测量值。"""
    m = ff.loudness(wav_in)
    if not np.isfinite(m["lufs"]) or m["lufs"] < -60:
        g = ceiling_tp - m["true_peak_db"]  # 太短量不出响度，退回按峰值
        m["fallback"] = "peak"
    else:
        g = min(target - m["lufs"], ceiling_tp - m["true_peak_db"])
        if g < target - m["lufs"] - 0.05:
            m["limited_by_peak"] = True
    return g, m


def apply_gain(y: np.ndarray, g_db: float) -> np.ndarray:
    return y * 10 ** (g_db / 20)


def export(y: np.ndarray, name: str, sub: str, mono: bool = False, to_public: str | None = None,
           vorbis_q: float = 6, aac_kbps: int = 192) -> dict:
    """写母带 WAV，再编码到 review（以及 public）。返回路径和编码后的实测值。"""
    WORK.mkdir(parents=True, exist_ok=True)
    wav = WORK / sub / f"{name}.wav"
    if mono and y.shape[1] > 1:
        y = y.mean(axis=1, keepdims=True)
    ff.write(wav, y, SR)
    out = REVIEW / sub / name
    files = ff.encode_pair(wav, out, mono=mono, vorbis_q=vorbis_q, aac_kbps=aac_kbps)
    info = {"review": [f"{sub}/{name}.ogg", f"{sub}/{name}.m4a"],
            "duration_s": round(len(y) / SR, 4), "samples": int(len(y)),
            "bytes": {f.suffix[1:]: f.stat().st_size for f in files}}
    if to_public:
        dst = PUBLIC / to_public
        dst.parent.mkdir(parents=True, exist_ok=True)
        for f in files:
            shutil.copyfile(f, dst.with_name(dst.name + f.suffix))
        info["public"] = "audio/" + to_public
    return info


def decoded_check(master: np.ndarray, path: Path) -> dict:
    """把编码后的文件用 ffmpeg 解回来，看长度和相对母带的偏移。"""
    tmp = WORK / "_check.wav"
    ff.to_wav(path, tmp)
    y, _ = ff.read(tmp)
    a = beat.mono(master)
    b = beat.mono(y)
    n = min(len(a), len(b), SR * 8)
    seg = a[SR // 2: n - SR // 2] if n > SR * 2 else a[: n]
    off0 = SR // 2 if n > SR * 2 else 0
    best, best_l = -1e18, 0
    for L in range(-2500, 2501):
        s = off0 + L
        if s < 0 or s + len(seg) > len(b):
            continue
        c = float(np.dot(seg, b[s: s + len(seg)]))
        if c > best:
            best, best_l = c, L
    tmp.unlink(missing_ok=True)
    return {"decoded_samples": int(len(y)), "length_diff_samples": int(len(y) - len(master)),
            "offset_samples": best_l, "offset_ms": round(best_l / SR * 1000, 2)}


# ---------------------------------------------------------------- 音乐整曲

MUSIC = [
    ("music_a_symphonic_rock", "a"),
    ("music_b_electro_industrial", "b"),
    ("music_c_celtic_synth", "c"),
]


def do_music() -> None:
    import gen_music

    rows = []
    for name, key in MUSIC:
        src = el.RAW / "music" / f"{name}.wav"
        if not src.exists():
            ff.to_wav(el.RAW / "music" / f"{name}.mp3", src)
        raw_beat = beat.analyze(src)
        y, sr = ff.read(src)
        assert sr == SR
        y, a, b = trim(y, head_db=-60, tail_db=-60, pre_ms=5, post_ms=50)
        y = fade(y, 0, int(0.02 * SR))
        tmp = WORK / "music" / f"{name}.trim.wav"
        ff.write(tmp, y, SR)
        g, before = gain_to_lufs(tmp)
        y = apply_gain(y, g)
        info = export(y, name, "music")
        master = WORK / "music" / f"{name}.wav"
        after = ff.loudness(master)
        final_beat = beat.analyze(master)
        tmp.unlink(missing_ok=True)
        d = gen_music.DIRECTIONS[key]
        rows.append({
            "name": name, "key": key, "title": d["title"],
            "styles": d["styles"], "common_styles": gen_music.COMMON_POS,
            "negative_styles": gen_music.COMMON_NEG,
            "sections": [c["text"] for c in gen_music.plan(key)["chunks"]],
            "section_ms": [c["duration_ms"] for c in gen_music.plan(key)["chunks"]],
            "model": "music_v2_5",
            "trim": {"cut_head_ms": round(a / SR * 1000, 1), "cut_tail_ms": round((len(ff.read(src)[0]) - b) / SR * 1000, 1)},
            "gain_db": round(g, 2), "loudness_before": before, "loudness_after": after,
            "raw_beat": raw_beat, "beat": final_beat, **info,
        })
        print(name, "增益", round(g, 2), "dB →", after, "| BPM", final_beat["bpm"],
              "第一拍", final_beat["first_beat_ms"], "ms")
    save_json("music.json", rows)


# ---------------------------------------------------------------- B 曲循环 + 分轨

LOOP_SRC = "music_b_electro_industrial"
LOOP_BARS = 32
SEAM_FADE_MS = 8.0


def seam_metrics(body: np.ndarray) -> dict:
    """把循环体首尾相接，量接缝处和曲子内部各小节线处的差别。"""
    bar = int(round(4 * 60 / BPM * SR))
    two = np.concatenate([body, body])
    m = beat.mono(two)
    env, fps = beat.onset_env(m, SR)
    n_bars = len(body) // bar

    def at(t: float) -> float:
        return beat.peak_near(env, fps, t, 0.02)[1]

    inner = [at(k * bar / SR) for k in range(1, n_bars)]
    seam = at(len(body) / SR)

    def pre_rms(s: int) -> float:  # 小节线前 30 ms 的电平
        return db(np.sqrt(np.mean(m[s - int(0.03 * SR): s] ** 2)))

    inner_pre = [pre_rms(k * bar) for k in range(1, n_bars)]
    seam_pre = pre_rms(len(body))
    jump = abs(float(m[len(body)] - m[len(body) - 1]))
    inner_jump = float(np.percentile(np.abs(np.diff(m[: len(body)])), 99.9))
    return {
        "onset_at_seam": round(seam, 1),
        "onset_at_inner_barlines": {"min": round(min(inner), 1), "median": round(float(np.median(inner)), 1),
                                    "max": round(max(inner), 1)},
        "level_30ms_before_seam_db": round(seam_pre, 1),
        "level_30ms_before_inner_barlines_db": {"min": round(min(inner_pre), 1),
                                                "median": round(float(np.median(inner_pre)), 1),
                                                "max": round(max(inner_pre), 1)},
        "sample_jump_at_seam": round(jump, 4),
        "sample_jump_p99.9_inside": round(inner_jump, 4),
    }


def do_loop() -> None:
    mix, sr = ff.read(el.RAW / "music" / f"{LOOP_SRC}.wav")
    assert sr == SR
    sd = el.RAW / "stems" / LOOP_SRC
    stems = {}
    for n in ("drums", "bass"):
        w = sd / f"{n}.wav"
        if not w.exists():
            ff.to_wav(sd / f"{n}.mp3", w)
        stems[n], _ = ff.read(w)

    L = int(round(LOOP_BARS * 4 * 60 / BPM * SR))  # 32 小节 = 2,419,200 采样，整数
    S = MP3_DELAY  # 模型输出的 0 时刻；第一拍重音就从这里起
    body = mix[S: S + L]
    assert len(body) == L
    # 分轨比原曲晚 MP3_DELAY 个采样
    d = stems["drums"][S + MP3_DELAY: S + MP3_DELAY + L]
    b = stems["bass"][S + MP3_DELAY: S + MP3_DELAY + L]
    other = body - d - b  # 其余 = 原曲 − 鼓 − 贝斯，保证三轨加起来就是原曲

    nf = int(SEAM_FADE_MS / 1000 * SR)
    parts = {"main": body, "main_drums": d, "main_bass": b, "main_other": other}
    parts = {k: fade(v, 8, nf) for k, v in parts.items()}  # 尾部 8 ms 淡出；开头 8 个采样防咔哒

    tmp = WORK / "loop" / "_mix.wav"
    ff.write(tmp, parts["main"], SR)
    g, before = gain_to_lufs(tmp)
    tmp.unlink(missing_ok=True)
    parts = {k: apply_gain(v, g) for k, v in parts.items()}

    out = {"source": LOOP_SRC, "bars": LOOP_BARS, "bpm": BPM, "loop_samples": L,
           "loop_ms": round(L / SR * 1000, 3), "start_sample_in_raw": S,
           "seam_fade_ms": SEAM_FADE_MS, "gain_db": round(g, 2), "loudness_before": before,
           "files": {}}
    for k, v in parts.items():
        info = export(v, k + "_b_loop", "music/loop", to_public="music/" + k)
        master = WORK / "music/loop" / f"{k}_b_loop.wav"
        info["loudness"] = ff.loudness(master)
        info["level_vs_mix_db"] = round(db(np.sqrt(np.mean(v ** 2))) - db(np.sqrt(np.mean(parts["main"] ** 2))), 1)
        for ext in ("ogg", "m4a"):
            info["decoded_" + ext] = decoded_check(v, REVIEW / "music/loop" / f"{k}_b_loop.{ext}")
        out["files"][k] = info
        print(k, info["loudness"], info["decoded_ogg"], info["decoded_m4a"])

    # 三轨相加是否等于整曲（母带层面）
    s3 = parts["main_drums"] + parts["main_bass"] + parts["main_other"]
    out["stems_sum_error_db"] = round(db(np.sqrt(np.mean((s3 - parts["main"]) ** 2))) -
                                      db(np.sqrt(np.mean(parts["main"] ** 2))), 1)

    master = WORK / "music/loop" / "main_b_loop.wav"
    out["beat"] = beat.analyze(master)
    out["seam"] = seam_metrics(parts["main"])

    # 接缝试听：最后 4 小节 + 开头 4 小节
    bar = L // LOOP_BARS
    prev = np.concatenate([parts["main"][-4 * bar:], parts["main"][: 4 * bar]])
    prev = fade(prev, int(0.02 * SR), int(0.3 * SR))
    out["seam_preview"] = export(prev, "main_b_loop_seam_preview", "music/loop")
    out["seam_preview"]["seam_at_s"] = round(4 * bar / SR, 3)
    # 连播两遍，给不想看说明的人直接听
    twice = np.concatenate([parts["main"], parts["main"]])
    out["twice"] = export(twice, "main_b_loop_x2", "music/loop", vorbis_q=5, aac_kbps=160)
    save_json("loop.json", out)
    print("循环：", json.dumps({k: out[k] for k in ("loop_ms", "gain_db", "stems_sum_error_db", "seam")},
                             ensure_ascii=False))
    print("节拍：BPM", out["beat"]["bpm"], "第一拍", out["beat"]["first_beat_ms"], "ms 稳定", out["beat"]["stable"])


# ---------------------------------------------------------------- 音效

def do_sfx() -> None:
    import gen_sfx

    rows = []
    for s in gen_sfx.SFX:
        mp3 = el.RAW / "sfx" / f"{s['file']}.mp3"
        if not mp3.exists():
            print("缺", mp3.name)
            continue
        wav = WORK / "sfx" / f"{s['file']}.src.wav"
        wav.parent.mkdir(parents=True, exist_ok=True)
        ff.to_wav(mp3, wav, channels=1)
        y, _ = ff.read(wav)
        raw_len = len(y) / SR
        y, a, b = trim(y, head_db=-36, tail_db=-48, pre_ms=2, post_ms=15)
        y = fade(y, int(0.001 * SR), min(int(0.012 * SR), len(y) // 4))
        pk = np.abs(y).max()
        g = -1.0 - db(pk)
        y = apply_gain(y, g)
        info = export(y, s["file"], "sfx", mono=True, to_public="sfx/" + s["file"], vorbis_q=5, aac_kbps=128)
        master = WORK / "sfx" / f"{s['file']}.wav"
        loud = ff.loudness(master)
        # 起音快慢：从开头到达峰值 50% 用了多久
        env = np.abs(y[:, 0])
        attack_ms = float(np.argmax(env > 0.5 * env.max())) / SR * 1000
        rows.append({**{k: s[k] for k in ("file", "id", "what", "seconds", "influence", "text")},
                     "model": gen_sfx.MODEL, "raw_duration_s": round(raw_len, 3),
                     "cut_head_ms": round(a / SR * 1000, 1), "gain_db": round(g, 2),
                     "peak_dbfs": round(db(np.abs(y).max()), 2), "attack_to_half_peak_ms": round(attack_ms, 1),
                     "loudness": loud, **info})
        wav.unlink(missing_ok=True)
        print(s["file"], info["duration_s"], "s 峰值", rows[-1]["peak_dbfs"], "起音", rows[-1]["attack_to_half_peak_ms"], "ms")
    save_json("sfx.json", rows)


# ---------------------------------------------------------------- 旁白

def do_vo() -> None:
    import gen_vo

    rows = []
    for model_dir in sorted((el.RAW / "vo").glob("eleven_*")):
        model = model_dir.name
        for v in gen_vo.VOICES:
            for ln in gen_vo.LINES:
                mp3 = model_dir / f"{v['key']}_{ln['key']}.mp3"
                if not mp3.exists():
                    print("缺", model, mp3.name)
                    continue
                name = f"{v['key']}_{ln['key']}"
                sub = f"vo/{model}"
                wav = WORK / sub / f"{name}.src.wav"
                wav.parent.mkdir(parents=True, exist_ok=True)
                ff.to_wav(mp3, wav, channels=1)
                y, _ = ff.read(wav)
                raw_len = len(y) / SR
                y, a, b = trim(y, head_db=-40, tail_db=-45, pre_ms=5, post_ms=40)
                y = fade(y, int(0.003 * SR), min(int(0.03 * SR), len(y) // 4))
                tmp = WORK / sub / f"{name}.trim.wav"
                ff.write(tmp, y, SR)
                g, before = gain_to_lufs(tmp)
                tmp.unlink(missing_ok=True)
                y = apply_gain(y, g)
                info = export(y, name, sub, mono=True, vorbis_q=5, aac_kbps=128)
                after = ff.loudness(WORK / sub / f"{name}.wav")
                rows.append({"model": model, "voice": v["name"], "voice_key": v["key"], "voice_what": v["what"],
                             "voice_id": v["voice_id"], "line": ln["show"], "line_key": ln["key"], "id": ln["id"],
                             "text": ln["text"], "settings": gen_vo.SETTINGS,
                             "raw_duration_s": round(raw_len, 3), "gain_db": round(g, 2),
                             "loudness_before": before, "loudness_after": after, **info})
                wav.unlink(missing_ok=True)
                print(model, name, info["duration_s"], "s", after)
    save_json("vo.json", rows)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    beat.calibrate()
    if what in ("music", "all"):
        do_music()
    if what in ("loop", "all"):
        do_loop()
    if what in ("sfx", "all"):
        do_sfx()
    if what in ("vo", "all"):
        do_vo()
