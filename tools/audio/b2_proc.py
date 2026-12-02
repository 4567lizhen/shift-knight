"""第二批处理。用法：python b2_proc.py vo | sfx | boss <原始名> | menu <原始名> | stingers | main

输出：review/音频样张/b2/…（试听用）、public/assets/audio/…（给游戏）、review/音频样张/data2/*.json（测量结果）。
做法和第一批一致：线性增益到 −16 LUFS（音乐、旁白），音效峰值 −1 dBFS，OGG + M4A。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample, sosfilt

import b2_defs as D
import beat
import el
import ff
import pitch
import process as P

SR = P.SR
RAW = el.RAW / "b2"
DATA = el.REVIEW / "data2"
SUB = "b2"


def save(name: str, obj) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def ledger_cost() -> dict:
    cost: dict[str, int] = {}
    for line in el.LEDGER.read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = json.loads(line)
            cost[e["label"]] = cost.get(e["label"], 0) + int(e.get("credits", 0))
    return cost


# ---------------------------------------------------------------- 旁白

def proc_vo() -> None:
    cost = ledger_cost()
    rows = []
    for ln in D.VO:
        mp3 = RAW / "vo" / f"{ln['key']}.mp3"
        if not mp3.exists():
            print("缺", mp3.name)
            continue
        wav = P.WORK / SUB / "vo" / f"{ln['key']}.src.wav"
        wav.parent.mkdir(parents=True, exist_ok=True)
        ff.to_wav(mp3, wav, channels=1)
        y, _ = ff.read(wav)
        raw_len = len(y) / SR
        y, a, b = P.trim(y, head_db=-40, tail_db=-45, pre_ms=5, post_ms=40)
        y = P.fade(y, int(0.003 * SR), min(int(0.03 * SR), len(y) // 4))
        tmp = P.WORK / SUB / "vo" / f"{ln['key']}.trim.wav"
        ff.write(tmp, y, SR)
        g, before = P.gain_to_lufs(tmp)
        tmp.unlink(missing_ok=True)
        y = P.apply_gain(y, g)
        info = P.export(y, ln["key"], f"{SUB}/vo", mono=True, to_public="vo/" + ln["key"], vorbis_q=5, aac_kbps=128)
        after = ff.loudness(P.WORK / SUB / "vo" / f"{ln['key']}.wav")
        wav.unlink(missing_ok=True)
        rows.append({**{k: ln[k] for k in ("key", "id", "show", "text")}, "round1": bool(ln.get("round1")),
                     "voice": D.VOICE["name"], "model": D.VO_MODEL, "settings": D.VO_SETTINGS,
                     "raw_duration_s": round(raw_len, 3), "gain_db": round(g, 2),
                     "loudness_before": before, "loudness_after": after,
                     "credits": cost.get("b2_vo_" + ln["key"], 0), **info})
        print(ln["key"], info["duration_s"], "s", after, "受峰值限制" if before.get("limited_by_peak") else "")
    save("vo.json", rows)


# ---------------------------------------------------------------- 音效

def loop_cut(y: np.ndarray, seconds: float, xfade_ms: float = 20.0) -> tuple[np.ndarray, dict]:
    """循环音：取出标称长度。实测音效接口的 MP3 解码出来正好是标称长度、没有开头延迟（和音乐接口不同），
    首尾波形本身就是连续的；只有接不上的时候才把尾巴交叉淡化进开头。"""
    n = int(round(seconds * SR))
    delay = P.MP3_DELAY if len(y) >= n + P.MP3_DELAY else 0
    body = y[delay: delay + n]
    m = body[:, 0]
    typical = float(np.percentile(np.abs(np.diff(m)), 99))
    jump = abs(float(m[0] - m[-1]))
    info = {"nominal_samples": n, "decoded_samples": int(len(y)), "delay_removed": delay,
            "wrap_jump": round(jump, 5), "typical_step_p99": round(typical, 5), "xfade_ms": 0.0}
    if len(body) < n or jump > typical:
        x = int(xfade_ms / 1000 * SR)
        t = np.linspace(0, np.pi / 2, x)[:, None]
        out = body[: len(body) - x].copy()
        out[:x] = body[:x] * np.sin(t) + body[len(body) - x:] * np.cos(t)
        info["xfade_ms"] = xfade_ms
        body = out
    return body, info


def mix_layers(y: np.ndarray, layers: list) -> tuple[np.ndarray, list]:
    """破坏音、厚一点的拾取音：在主体下面垫别的原始文件（撞击那一下 + 身体 + 碎屑的做法）。
    主体和每一层都先各自卡紧开头、峰值归一，再按 gain_db 叠上去。"""
    out = y / max(float(np.abs(y).max()), 1e-9)
    info = []
    for L in layers:
        wav = P.WORK / SUB / "sfx" / f"_{L['raw']}.layer.wav"
        ff.to_wav(RAW / "sfx" / f"{L['raw']}.mp3", wav, channels=1)
        z, _ = ff.read(wav)
        wav.unlink(missing_ok=True)
        z, _, _ = P.trim(z, head_db=L.get("head_db", -30), tail_db=-48, pre_ms=2, post_ms=15)
        if L.get("skip_ms"):
            # 只要这一层后面的部分：跳过开头，再用 30 ms 淡入接上
            z = P.fade(z[int(float(L["skip_ms"]) / 1000 * SR):], int(0.03 * SR), 0)
        if L.get("take_ms"):
            z = z[: int(float(L["take_ms"]) / 1000 * SR)]  # 这一层只用开头这么长
        if L.get("glide"):
            z = glide(z, float(L["glide"]["from"]), float(L["glide"]["to"]))  # 这一层自己做滑音
        if L.get("speed"):
            z = resample(z, int(round(len(z) / float(L["speed"]))), axis=0)  # 这一层整体变速变调
        z = z / max(float(np.abs(z).max()), 1e-9)
        if L.get("hp_hz"):
            z = sosfilt(butter(2, float(L["hp_hz"]), "highpass", fs=SR, output="sos"), z, axis=0)
        z = z * 10 ** (float(L.get("gain_db", 0.0)) / 20)
        d = int(float(L.get("delay_ms", 0.0)) / 1000 * SR)
        lead = max(-d, 0)  # delay_ms 为负：这一层先响，主体往后挪
        d = max(d, 0)
        buf = np.zeros((max(lead + len(out), d + len(z)), out.shape[1]))
        buf[lead: lead + len(out)] += out
        buf[d: d + len(z)] += z
        out = buf
        info.append({k: L[k] for k in L})
    return out, info


def glide(y: np.ndarray, r0: float, r1: float, start_ms: float = 0.0) -> np.ndarray:
    """滑音：播放速度从 r0 按指数滑到 r1（速度 = 音高，2 = 高一个八度）。模型不太听「越来越高 / 降下来」，
    蓄力要一路升、挂零档后引擎要一路降，就自己做。start_ms 之前原样（要求 r0 = 1），之后一直滑到结尾。"""
    a = int(start_ms / 1000 * SR)
    head, src = y[:a], y[a:]
    L = len(src)
    if L < 2:
        return y
    top = max(r0, r1)
    if top > 1.0:  # 加速的部分会把高频折回来，先把折得到的那一段滤掉
        src = sosfilt(butter(6, min(0.45 * SR / top, 0.49 * SR), "lowpass", fs=SR, output="sos"), src, axis=0)
    k = float(np.log(r1 / r0))
    n_out = int(round(L * k / (r1 - r0))) if abs(r1 - r0) > 1e-9 else int(round(L / r0))
    rate = r0 * np.exp(k * np.arange(n_out) / n_out)
    pos = np.clip(np.concatenate([[0.0], np.cumsum(rate)[:-1]]), 0, L - 1.001)
    i = pos.astype(int)
    f = (pos - i)[:, None]
    return np.concatenate([head, src[i] * (1 - f) + src[i + 1] * f])


def limit(y: np.ndarray, db: float, look_ms: float = 2.0, release_ms: float = 60.0) -> tuple[np.ndarray, dict]:
    """简单的峰值限制：阈值 = 峰值 − db。预读 look_ms（增益先降下来再碰到尖峰），之后按 release_ms 慢慢回到 1。"""
    from scipy.ndimage import maximum_filter1d
    a = np.abs(y).max(axis=1)
    thr = float(a.max()) * 10 ** (-db / 20)
    n = max(int(look_ms / 1000 * SR), 1)
    env = maximum_filter1d(a, size=2 * n + 1)
    want = np.minimum(1.0, thr / np.maximum(env, 1e-12))
    rel = np.exp(-1.0 / (release_ms / 1000 * SR))
    g = np.empty_like(want)
    cur = 1.0
    for i, w in enumerate(want):
        cur = w if w < cur else w + (cur - w) * rel
        g[i] = cur
    out = y * g[:, None]
    return out, {"limit_db": db, "min_gain_db": round(20 * np.log10(float(g.min())), 2),
                 "samples_below_-1db": int((g < 10 ** (-1 / 20)).sum())}


def shape(y: np.ndarray, max_ms: float, hold_ms: float | None) -> tuple[np.ndarray, dict]:
    """接口最短只能要 0.5 秒，要更短就自己收：hold_ms 之前原样，之后按 dB 线性压到 −40 dB，像被手按住一样。"""
    n = int(max_ms / 1000 * SR)
    if len(y) <= n:
        return y, {}
    h = min(int((max_ms / 3 if hold_ms is None else hold_ms) / 1000 * SR), n - 1)
    y = y[:n].copy()
    y[h:] *= (10 ** (np.linspace(0, -40, n - h) / 20))[:, None]
    return y, {"max_ms": max_ms, "hold_ms": round(h / SR * 1000)}


def wanted(file: str, only: str) -> bool:
    """only 可以是一个文件名、带 * 的前缀，或用逗号隔开的几个。"""
    return any(file == o or (o.endswith("*") and file.startswith(o[:-1])) for o in only.split(","))


def proc_sfx(only: str = "") -> None:
    """only：只处理这些文件，其余沿用 data2/sfx.json 里已有的结果（不重新编码，免得已提交的文件无故变样）。"""
    cost = ledger_cost()
    old = {}
    f_old = DATA / "sfx.json"
    if only and f_old.exists():
        old = {r["file"]: r for r in json.loads(f_old.read_text(encoding="utf-8"))}
    rows = []
    for s in D.SFX:
        if s.get("layer_only"):
            continue  # 只给别的条目当垫层，不单独出成品
        if only and not wanted(s["file"], only):
            if s["file"] in old:
                rows.append(old[s["file"]])
            continue
        src = s.get("from")  # 从别的原始文件里切一段出来用
        mp3 = RAW / "sfx" / f"{src['raw'] if src else s['file']}.mp3"
        wav = P.WORK / SUB / "sfx" / f"{s['file']}.src.wav"
        wav.parent.mkdir(parents=True, exist_ok=True)
        if s.get("built"):
            # 拼出来的成品：没有自己的原始 MP3。循环音（如 amb_village）用拼好的 <名字>.loop.wav，
            # 一次性的（如 impact_low_*，b14_impact.py 合成的）用 <名字>.built.wav
            src_wav = RAW / "sfx" / f"{s['file']}.{'loop' if s.get('loop') else 'built'}.wav"
            if not src_wav.exists():
                print("缺", src_wav.name)
                continue
            ff.write(wav, ff.read(src_wav)[0], SR)
        elif not mp3.exists():
            print("缺", mp3.name)
            continue
        else:
            ff.to_wav(mp3, wav, channels=1)
        y, _ = ff.read(wav)
        raw_len = len(y) / SR
        extra = {}
        if src:
            a0 = max(int((src["at_ms"] - src.get("pre_ms", 4)) / 1000 * SR), 0)
            y = y[a0: int((src["at_ms"] + src.get("len_ms", 200)) / 1000 * SR)]
            extra["from"] = dict(src)
        prebuilt = RAW / "sfx" / f"{s['file']}.loop.wav"
        if s.get("loop") and prebuilt.exists():
            # 自己截取并交叉淡化好的循环，原样使用
            y, _ = ff.read(prebuilt)
            m0 = y[:, 0]
            extra["loop"] = {"prebuilt": True, "nominal_samples": int(len(y)), "decoded_samples": int(len(y)),
                             "delay_removed": 0, "wrap_jump": round(abs(float(m0[0] - m0[-1])), 5),
                             "typical_step_p99": round(float(np.percentile(np.abs(np.diff(m0)), 99)), 5), "xfade_ms": 150.0}
        elif s.get("loop"):
            y, extra["loop"] = loop_cut(y, s["seconds"])
        else:
            # 短促的打击类音效卡紧开头；长的铺垫型音效（登场、倒下等）开头的小声部分要留着
            long_build = (not s.get("round1")) and s.get("seconds", 0) >= 1.4
            head_db = s.get("head_db", -50 if long_build else -36)  # 清单里可以单独指定开头卡多紧
            y, a, b = P.trim(y, head_db=head_db, tail_db=float(s.get("tail_db", -48)), pre_ms=2, post_ms=15)
            if s.get("reverse"):
                # 倒放：爆炸倒过来就是「吸回去」，最后收在原来起音的那一下上
                y = y[::-1].copy()
                extra["reverse"] = True
            if s.get("speed"):
                # 整体变速变调：speed 0.33 = 放慢到三分之一，低 1900 音分、长 3 倍。小棘轮放慢就是大棘轮
                y = resample(np.concatenate([y, np.zeros((int(0.01 * SR), y.shape[1]))]),
                             int(round((len(y) + int(0.01 * SR)) / float(s["speed"]))), axis=0)
                extra["speed"] = s["speed"]
            if s.get("glide"):
                G = s["glide"]
                y = glide(y, float(G["from"]), float(G["to"]), float(G.get("start_ms", 0.0)))
                extra["glide"] = dict(G)
            if s.get("layers"):
                y, extra["layers"] = mix_layers(y, s["layers"])
            if s.get("tune_hz"):
                # 拾取音：整体变调，把 tune_from 这个范围里最强的谱峰对到指定音高
                # （同一编号的变体必须一样高，代码要逐个升调）
                lo, hi = s.get("tune_from", (250.0, 9000.0))
                probe = shape(y, s["max_ms"], s.get("hold_ms"))[0] if s.get("max_ms") else None
                y, extra["tune"] = pitch.retune(y, float(s["tune_hz"]), float(lo), float(hi), probe=probe)
            if s.get("tail_lift"):
                # 撞击那一下之后的碎屑声太小时，把后半段整体抬起来
                T = s["tail_lift"]
                a0 = int(T["from_ms"] / 1000 * SR)
                r0 = int(T.get("ramp_ms", 40) / 1000 * SR)
                g = np.zeros(len(y))
                g[a0: a0 + r0] = np.linspace(0, T["db"], min(r0, max(len(y) - a0, 0)))[: max(len(y) - a0, 0)]
                g[a0 + r0:] = T["db"]
                y = y * (10 ** (g / 20))[:, None]
                extra["tail_lift"] = T
            if s.get("limit_db"):
                # 峰值太尖、拉不到同编号别的变体那么响时：把最尖的几下压掉 limit_db（2 ms 预读、60 ms 释放），
                # 再按峰值归一，整条就能响上去（2026-12-02 狗嚎 hound_b_1）
                y, extra["limit"] = limit(y, float(s["limit_db"]))
            if s.get("hp_hz"):
                # 小而密的声音不占低频。用因果滤波，不会在起音前面多出预振铃
                y = sosfilt(butter(2, float(s["hp_hz"]), "highpass", fs=SR, output="sos"), y, axis=0)
            if s.get("lp_hz"):
                # 比同编号别的变体亮太多时，把高频收一点（同样用因果滤波）
                y = sosfilt(butter(int(s.get("lp_order", 2)), float(s["lp_hz"]), "lowpass", fs=SR, output="sos"), y, axis=0)
            if s.get("swell_db"):
                # 越来越响：开头压 swell_db（负数），按 dB 线性升到结尾的 0
                y = y * (10 ** (np.linspace(float(s["swell_db"]), 0.0, len(y)) / 20))[:, None]
                extra["swell_db"] = s["swell_db"]
            if s.get("max_ms"):
                y, sh = shape(y, s["max_ms"], s.get("hold_ms"))
                if sh:
                    extra["shaped"] = sh
            if s.get("exact_ms"):
                # 要和游戏里的时长对齐的声音（蓄力 2.5 秒）：不够补静音，多了截掉
                n = int(round(float(s["exact_ms"]) / 1000 * SR))
                y = y[:n] if len(y) >= n else np.concatenate([y, np.zeros((n - len(y), y.shape[1]))])
                extra["exact_ms"] = s["exact_ms"]
            y = P.fade(y, int(float(s.get("fade_in_ms", 1)) / 1000 * SR),
                       min(int(float(s.get("fade_out_ms", 12)) / 1000 * SR), len(y) // 4))
        g = -1.0 - P.db(np.abs(y).max()) + float(s.get("gain_db", 0.0))  # gain_db：同一编号的变体之间拉平响度用
        y = P.apply_gain(y, g)
        info = P.export(y, s["file"], f"{SUB}/sfx", mono=not s.get("stereo"),  # stereo：环境声的循环保留立体声
                        to_public=None if s.get("hold") else "sfx/" + s["file"], vorbis_q=5, aac_kbps=128)
        env = np.abs(y[:, 0])
        attack_ms = float(np.argmax(env > 0.5 * env.max())) / SR * 1000
        peak_at_ms = float(np.argmax(env)) / SR * 1000
        wav.unlink(missing_ok=True)
        row = {**{k: s[k] for k in ("file", "id", "group", "what")}, "round1": bool(s.get("round1")),
               "hold": bool(s.get("hold")),
               "loop": bool(s.get("loop")), "seconds": s.get("seconds"), "text": s.get("text"),
               "model": s.get("model") or (D.LOOP_MODEL if s.get("loop") else D.SFX_MODEL),
               "raw_duration_s": round(raw_len, 3), "gain_db": round(g, 2),
               "attack_to_half_peak_ms": round(attack_ms, 1), "peak_at_ms": round(peak_at_ms, 1),
               "credits": sum(v for k, v in cost.items() if re.fullmatch(r"b\d+_sfx_" + re.escape(s["file"]) + r"(_.*)?", k)),
               **extra, **info}
        row["loudness"] = ff.loudness(P.WORK / SUB / "sfx" / f"{s['file']}.wav")
        if s.get("loop"):
            for ext in ("ogg", "m4a"):
                row["decoded_" + ext] = P.decoded_check(y, el.REVIEW / SUB / "sfx" / f"{s['file']}.{ext}")
        rows.append(row)
        print(s["file"], info["duration_s"], "s 起音", row["attack_to_half_peak_ms"], "ms", extra.get("loop", ""))
    save("sfx.json", rows)


# ---------------------------------------------------------------- 音乐

def bar_len() -> int:
    return int(round(4 * 60 / P.BPM * SR))


def find_start(mix: np.ndarray) -> tuple[int, list]:
    """模型的小节网格从 MP3 延迟处起算。找第一个「全力」的小节作为循环起点。"""
    bar = bar_len()
    m = beat.mono(mix)
    rms = [float(np.sqrt(np.mean(m[P.MP3_DELAY + k * bar: P.MP3_DELAY + (k + 1) * bar] ** 2))) for k in range(12)]
    ref = float(np.median(rms[4:]))
    k0 = next(k for k in range(8) if rms[k] > 0.6 * ref)
    return P.MP3_DELAY + k0 * bar, [round(v / ref, 2) for v in rms[:6]]


def stem_lag(mix: np.ndarray, stems: list[np.ndarray]) -> int:
    a = beat.mono(mix)
    b = beat.mono(sum(s[: min(len(x) for x in stems)] for s in stems))
    seg = slice(SR * 5, SR * 15)
    return max(range(-3000, 3001), key=lambda L: float(np.dot(a[seg], b[seg.start + L: seg.stop + L])))


def make_loop(raw_name: str, prefix: str, bars: int, with_stems: bool, start: int | None = None) -> dict:
    """prefix = 游戏里的文件名前缀（boss / menu）。输出 <prefix>、<prefix>_drums、_bass、_other。"""
    src = RAW / "music" / f"{raw_name}.wav"
    if not src.exists():
        ff.to_wav(RAW / "music" / f"{raw_name}.mp3", src)
    mix, _ = ff.read(src)
    auto_start, bar_rms = find_start(mix)
    S = auto_start if start is None else start
    L = bars * bar_len()
    assert S + L + SR // 10 < len(mix), "原始文件不够长"
    body = mix[S: S + L]
    parts = {prefix: body}
    out = {"source": raw_name, "bars": bars, "bpm": P.BPM, "loop_samples": L, "loop_ms": round(L / SR * 1000, 3),
           "start_sample_in_raw": S, "first_bars_level": bar_rms, "seam_fade_ms": P.SEAM_FADE_MS}
    if with_stems:
        sd = RAW / "stems" / raw_name
        st = {}
        for n in ("drums", "bass", "guitar", "other", "piano", "vocals"):
            w = sd / f"{n}.wav"
            if not w.exists():
                ff.to_wav(sd / f"{n}.mp3", w)
            st[n], _ = ff.read(w)
        lag = stem_lag(mix, list(st.values()))
        out["stem_lag_samples"] = lag
        d = st["drums"][S + lag: S + lag + L]
        b = st["bass"][S + lag: S + lag + L]
        parts[prefix + "_drums"] = d
        parts[prefix + "_bass"] = b
        parts[prefix + "_other"] = body - d - b
        # 六轨的客观情况
        n = min(len(mix) - lag, *(len(v) - lag for v in st.values()))
        total = sum(v[lag: lag + n] for v in st.values())
        mm = mix[:n]
        mr = float(np.sqrt(np.mean(mm ** 2)))
        out["six_stems"] = {k: round(P.db(np.sqrt(np.mean(v[lag: lag + n] ** 2))) - P.db(mr), 1) for k, v in st.items()}
        out["six_stems_residual_db"] = round(P.db(np.sqrt(np.mean((mm - total) ** 2))) - P.db(mr), 1)

    nf = int(P.SEAM_FADE_MS / 1000 * SR)
    parts = {k: P.fade(v, 8, nf) for k, v in parts.items()}
    tmp = P.WORK / SUB / "music" / "_mix.wav"
    ff.write(tmp, parts[prefix], SR)
    g, before = P.gain_to_lufs(tmp)
    tmp.unlink(missing_ok=True)
    parts = {k: P.apply_gain(v, g) for k, v in parts.items()}
    out["gain_db"] = round(g, 2)
    out["loudness_before"] = before
    out["files"] = {}
    for k, v in parts.items():
        info = P.export(v, k + "_loop", f"{SUB}/music", to_public="music/" + k)
        info["loudness"] = ff.loudness(P.WORK / SUB / "music" / f"{k}_loop.wav")
        info["level_vs_mix_db"] = round(P.db(np.sqrt(np.mean(v ** 2))) - P.db(np.sqrt(np.mean(parts[prefix] ** 2))), 1)
        for ext in ("ogg", "m4a"):
            info["decoded_" + ext] = P.decoded_check(v, el.REVIEW / SUB / "music" / f"{k}_loop.{ext}")
        out["files"][k] = info
    if with_stems:
        s3 = parts[prefix + "_drums"] + parts[prefix + "_bass"] + parts[prefix + "_other"]
        out["stems_sum_error_db"] = round(P.db(np.sqrt(np.mean((s3 - parts[prefix]) ** 2))) -
                                          P.db(np.sqrt(np.mean(parts[prefix] ** 2))), 1)
    out["beat"] = beat.analyze(P.WORK / SUB / "music" / f"{prefix}_loop.wav")
    out["seam"] = P.seam_metrics(parts[prefix])
    bar = bar_len()
    prev = np.concatenate([parts[prefix][-4 * bar:], parts[prefix][: 4 * bar]])
    prev = P.fade(prev, int(0.02 * SR), int(0.3 * SR))
    out["seam_preview"] = P.export(prev, f"{prefix}_loop_seam_preview", f"{SUB}/music")
    out["seam_preview"]["seam_at_s"] = round(4 * bar / SR, 3)
    cost = ledger_cost()
    out["credits"] = {"music": cost.get("b2_" + raw_name, 0), "stems": cost.get("b2_stems_" + raw_name, 0)}
    save(f"loop_{prefix}.json", out)
    print(prefix, "起点", S, "前几小节电平", bar_rms, "| 增益", out["gain_db"], "| 节拍", out["beat"]["bpm"],
          "第一拍", out["beat"]["first_beat_ms"], "稳" if out["beat"]["stable"] else "不稳")
    print("  接缝", json.dumps(out["seam"], ensure_ascii=False))
    if with_stems:
        print("  分轨延迟", out["stem_lag_samples"], "六轨相对整曲", out["six_stems"], "残差", out["six_stems_residual_db"],
              "| 三轨相加误差", out["stems_sum_error_db"])
    return out


def proc_full(raw_name: str, out_name: str, to_public: str | None, analyze_beat: bool) -> dict:
    """整段（不切循环）：削首尾静音，线性增益到 −16 LUFS。"""
    src = RAW / "music" / f"{raw_name}.wav"
    if not src.exists():
        ff.to_wav(RAW / "music" / f"{raw_name}.mp3", src)
    y, _ = ff.read(src)
    raw_beat = beat.analyze(src) if analyze_beat else None
    y, a, b = P.trim(y, head_db=-60, tail_db=-60, pre_ms=5, post_ms=80)
    y = P.fade(y, 0, int(0.03 * SR))
    tmp = P.WORK / SUB / "music" / f"{out_name}.trim.wav"
    ff.write(tmp, y, SR)
    g, before = P.gain_to_lufs(tmp)
    tmp.unlink(missing_ok=True)
    y = P.apply_gain(y, g)
    info = P.export(y, out_name, f"{SUB}/music", to_public=to_public)
    after = ff.loudness(P.WORK / SUB / "music" / f"{out_name}.wav")
    # 结尾是不是自然收住：最后 0.5 秒相对全曲的电平
    m = beat.mono(y)
    tail_db = P.db(np.sqrt(np.mean(m[-SR // 2:] ** 2))) - P.db(np.sqrt(np.mean(m ** 2)))
    cost = ledger_cost()
    row = {"raw": raw_name, "name": out_name, "gain_db": round(g, 2), "loudness_before": before,
           "loudness_after": after, "cut_head_ms": round(a / SR * 1000, 1), "tail_level_db": round(tail_db, 1),
           "raw_beat": raw_beat, "credits": cost.get("b2_" + raw_name, 0), **info}
    print(out_name, info["duration_s"], "s", after, "结尾电平", row["tail_level_db"], "dB")
    return row


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    beat.calibrate()
    cmd = sys.argv[1]
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    if cmd == "vo":
        proc_vo()
    elif cmd == "sfx":
        proc_sfx(arg)
    elif cmd == "boss":
        full = proc_full(arg, "boss_full", None, True)
        save("boss_full.json", full)
        make_loop(arg, "boss", 32, True)
    elif cmd == "menu":
        # 第三个参数：从第几小节起（1 起算）。不给就自动找第一个「全力」的小节。
        sb = int(sys.argv[3]) if len(sys.argv) > 3 else None
        make_loop(arg, "menu", 16, False, start=None if sb is None else P.MP3_DELAY + (sb - 1) * bar_len())
    elif cmd == "stingers":
        rows = [proc_full("victory" + arg, "victory", "music/victory", False),
                proc_full("defeat" + arg, "defeat", "music/defeat", False)]
        save("stingers.json", rows)
