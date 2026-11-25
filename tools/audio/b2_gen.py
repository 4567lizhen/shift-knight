"""第二批生成。用法：python b2_gen.py vo | sfx | boss [后缀] | stems <名字> | menu [后缀] | stingers

原始文件放 raw/audio/b2/。已有的文件跳过，不会重复计费。
"""
from __future__ import annotations

import io
import json
import shutil
import sys
import zipfile

import b2_defs as D
import el

RAW = el.RAW / "b2"
BATCH = {"batch": 2}

BPM = 140
BAR_MS = 4 * 60_000 / BPM


def gen_vo() -> None:
    out = RAW / "vo"
    out.mkdir(parents=True, exist_ok=True)
    for ln in D.VO:
        dst = out / f"{ln['key']}.mp3"
        if dst.exists():
            continue
        if ln.get("round1"):
            shutil.copyfile(el.RAW / "vo" / D.VO_MODEL / f"{ln['round1']}.mp3", dst)
            print("  沿用第一批", ln["key"])
            continue
        el.guard(100)
        el.billed_post(
            f"b2_vo_{ln['key']}", f"/v1/text-to-speech/{D.VOICE['voice_id']}",
            params={"output_format": "mp3_44100_192"},
            json_body={"text": ln["text"], "model_id": D.VO_MODEL, "voice_settings": D.VO_SETTINGS,
                       "language_code": "en"},
            timeout=300, save_to=dst,
            meta={"kind": "vo", "model": D.VO_MODEL, "voice": D.VOICE["name"], "chars": len(ln["text"]), **BATCH},
        )


def gen_sfx() -> None:
    out = RAW / "sfx"
    out.mkdir(parents=True, exist_ok=True)
    for s in D.SFX:
        dst = out / f"{s['file']}.mp3"
        if dst.exists() or s.get("from") or s.get("built"):
            continue  # from：从别的原始文件里切出来的；built：用别的素材拼出来的（如 amb_village）。都不单独生成
        if s.get("round1"):
            shutil.copyfile(el.RAW / "sfx" / f"{s['file']}.mp3", dst)
            print("  沿用第一批", s["file"])
            continue
        loop = bool(s.get("loop"))
        model = D.LOOP_MODEL if loop else D.SFX_MODEL
        body = {"text": s["text"], "model_id": model, "duration_seconds": s["seconds"], "prompt_influence": 0.5}
        if loop:
            body["loop"] = True
        el.guard(int(s["seconds"] * 11) + 5)  # 按这一条的时长估（约 11 积分 / 秒），不再一律按 400 估
        b = s.get("batch", 2)  # 第二批之后零星新增的音效在清单里自带批次号
        el.billed_post(
            f"b{b}_sfx_{s['file']}", "/v1/sound-generation",
            params={"output_format": "mp3_44100_192"}, json_body=body, timeout=300, save_to=dst,
            meta={"kind": "sfx", "model": model, "seconds": s["seconds"], "loop": loop, "batch": b},
        )


def retake(kind: str, name: str) -> None:
    """把现有的那条改名留底（<名字>.takeN.mp3），按清单里现在的提示词重出一条。"""
    d = RAW / kind
    cur = d / f"{name}.mp3"
    if cur.exists():
        n = 1
        while (d / f"{name}.take{n}.mp3").exists():
            n += 1
        cur.rename(d / f"{name}.take{n}.mp3")
    if kind == "vo":
        ln = next(x for x in D.VO if x["key"] == name)
        el.guard(100)
        el.billed_post(
            f"b2_vo_{name}", f"/v1/text-to-speech/{D.VOICE['voice_id']}",
            params={"output_format": "mp3_44100_192"},
            json_body={"text": ln["text"], "model_id": D.VO_MODEL, "voice_settings": D.VO_SETTINGS,
                       "language_code": "en"},
            timeout=300, save_to=cur,
            meta={"kind": "vo", "model": D.VO_MODEL, "voice": D.VOICE["name"], "chars": len(ln["text"]),
                  "retake": True, **BATCH})
    else:
        s = next(x for x in D.SFX if x["file"] == name)
        el.guard(400)
        b = s.get("batch", 2)
        loop = bool(s.get("loop"))  # 循环音重出时也要用循环模型
        model = D.LOOP_MODEL if loop else D.SFX_MODEL
        body = {"text": s["text"], "model_id": model, "duration_seconds": s["seconds"], "prompt_influence": 0.5}
        if loop:
            body["loop"] = True
        el.billed_post(
            f"b{b}_sfx_{name}", "/v1/sound-generation", params={"output_format": "mp3_44100_192"},
            json_body=body, timeout=300, save_to=cur,
            meta={"kind": "sfx", "model": model, "seconds": s["seconds"], "loop": loop, "retake": True, "batch": b})


def transcribe(path) -> str:
    """语音识别（scribe_v1，每次 1 积分），用来核对旁白到底念了什么。"""
    import requests

    with open(path, "rb") as f:
        r = requests.post(el.API + "/v1/speech-to-text", headers=el.headers(),
                          files={"file": (path.name, f, "audio/mpeg")},
                          data={"model_id": "scribe_v1", "language_code": "en"}, timeout=120)
    cost = r.headers.get("character-cost", "0")
    el.log({"label": f"b2_stt_{path.stem}", "path": "/v1/speech-to-text", "status": r.status_code,
            "credits": max(1, int(cost)) if cost.isdigit() else 1, "kind": "stt", "model": "scribe_v1", **BATCH})  # 实测每次 1 积分，响应头有时不给
    return r.json().get("text", "") if r.status_code == 200 else f"<{r.status_code}>"


VO_WANT = {"combo_10": "ten combo", "combo_25": "twenty five combo", "combo_50": "fifty combo",
           "combo_100": "one hundred combo", "shift_up": "shift up", "top_gear": "top gear",
           "overheat": "overheat", "cooling": "cooling down", "level_up": "level up",
           "boss_incoming": "boss incoming", "victory": "victory", "knight_down": "knight down"}


def norm_words(t: str) -> list:
    import re

    t = re.sub(r"[^a-z0-9 ]", " ", t.lower().replace("-", " "))
    t = f" {t} ".replace(" night ", " knight ").replace(" 100 ", " one hundred ").replace(" 10 ", " ten ")
    t = t.replace(" 25 ", " twenty five ").replace(" 50 ", " fifty ").replace(" over heat ", " overheat ")
    return t.split()


def check_vo(only: str = "") -> bool:
    out = el.REVIEW / "data2"
    out.mkdir(parents=True, exist_ok=True)
    f = out / "vo_check.json"
    res = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    all_ok = True
    for ln in D.VO:
        if only and ln["key"] != only:
            continue
        heard = transcribe(RAW / "vo" / f"{ln['key']}.mp3")
        ok = norm_words(heard) == VO_WANT[ln["key"]].split()
        all_ok &= ok
        res[ln["key"]] = {"heard": heard, "ok": ok}
        print("OK " if ok else "不符", ln["key"], "→", repr(heard))
    f.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return all_ok


# ---------------------------------------------------------------- 音乐

COMMON_POS = [
    "instrumental only", "140 BPM", "4/4 time", "steady tempo, tight to the grid",
    "medieval fantasy meets steam-and-gears machinery",
]
COMMON_NEG = ["vocals", "singing", "choir", "spoken word", "lyrics", "tempo changes", "rubato",
              "slow intro", "ambient intro", "pickup notes", "fade in", "fade out", "long breakdown", "silence"]


def bars(n: float) -> int:
    return round(n * BAR_MS)


def boss_plan() -> dict:
    pos = [
        "heroic symphonic rock boss battle theme",
        "menacing, relentless, final showdown",
        "bold brass section carrying the main melody: low trombones and french horns answered by trumpets",
        "distorted rhythm guitars, palm-muted chugs",
        "staccato string ostinato",
        "driving rock drums, hard kick and cracking snare backbeat",
        "anvil hits and piston clanks as percussion accents",
        "punchy, loud, clearly audible drum kit",
        "catchy, hummable lead melody",
        "high energy action video game battle music",
        "D minor",
    ] + COMMON_POS
    mk = lambda text, n: {"text": text, "duration_ms": bars(n), "positive_styles": pos,  # noqa: E731
                          "negative_styles": COMMON_NEG, "context_adherence": "high"}
    return {"chunks": [
        mk("[Boss Theme A] {the full band slams in at full energy exactly on the very first downbeat, no intro, "
           "no pickup notes; drums play from bar one; low brass states a menacing main hook}", 16),
        mk("[Boss Theme B] {same tempo and groove continue without a break; the hook returns higher on trumpets, "
           "bigger and more urgent, with extra percussion fills}", 16),
        mk("[Turnaround] {four-bar drum-and-brass turnaround at the same tempo that leads straight back into "
           "Boss Theme A; no ending, no ritardando, no fade}", 4),
    ]}


def menu_plan(version: int = 2) -> dict:
    pos = [
        "heroic but restrained main menu theme for an action game",
        "anticipation before battle, confident, a little mysterious",
        "warm french horns and soft brass pads carrying a noble, memorable melody",
        "pulsing synth arpeggio and ticking clockwork percussion",
        "light half-time drums with a soft kick",
        "D minor",
    ] + COMMON_POS
    mk = lambda text, n: {"text": text, "duration_ms": bars(n), "positive_styles": pos,  # noqa: E731
                          "negative_styles": COMMON_NEG + ["heavy distorted guitars", "blast beats"],
                          "context_adherence": "high"}
    if version == 1:
        # 第一版：要求「没有引子」。实测模型还是给了 2 小节弱起，结尾又提前收，凑不出 16 小节稳定段。
        return {"chunks": [
            mk("[Menu Theme] {starts immediately on the very first downbeat with the pulse and the horn melody, "
               "no intro, no pickup notes; steady and loopable}", 16),
            mk("[Turnaround] {two-bar turnaround at the same tempo that leads straight back into the Menu Theme; "
               "no ending, no fade}", 2),
        ]}
    # 第二版：干脆给它 2 小节引子，循环取引子之后的 16 小节，后面再多要 4 小节垫着，防止提前收尾
    return {"chunks": [
        mk("[Intro] {two bars: the pulse and the clockwork ticking come in}", 2),
        mk("[Menu Theme] {the full arrangement plays from the first downbeat of this section: horns carry the melody "
           "over the pulse; steady level throughout, no drop-outs, no breakdown}", 16),
        mk("[Menu Theme continues] {the same arrangement and the same level carry on for four more bars, as if "
           "looping back to the start of the Menu Theme; no ending, no ritardando, no fade}", 4),
    ]}


STINGERS = {
    "victory": {
        "ms": 9000,
        "plan": {"chunks": [{
            "text": "[Victory Fanfare] {a triumphant brass fanfare with driving drums that resolves on a big "
                    "sustained major chord with a cymbal crash, then rings out to a clean ending}",
            "duration_ms": 9000,
            "positive_styles": ["triumphant symphonic rock victory fanfare", "bright trumpets and french horns",
                                "timpani roll into the final chord", "electric guitar power chord under the brass",
                                "D major", "instrumental only", "video game victory jingle"],
            "negative_styles": ["vocals", "singing", "choir", "spoken word", "lyrics", "sad", "slow intro"],
            "context_adherence": "high"}]},
    },
    "defeat": {
        "ms": 7000,
        "plan": {"chunks": [{
            "text": "[Defeat] {a heavy descending low-brass phrase as a great engine winds down and stops, "
                    "one last hollow anvil hit, steam hissing out, ending on a dark sustained note}",
            "duration_ms": 7000,
            "positive_styles": ["somber dramatic game over sting", "low brass and cellos", "slowing engine, dying machinery",
                                "D minor", "instrumental only", "video game defeat jingle"],
            "negative_styles": ["vocals", "singing", "choir", "spoken word", "lyrics", "upbeat", "happy"],
            "context_adherence": "high"}]},
    },
}


def gen_music(name: str, plan: dict) -> None:
    out = RAW / "music"
    out.mkdir(parents=True, exist_ok=True)
    dst = out / f"{name}.mp3"
    if dst.exists():
        print("  已有，跳过", name)
        return
    body = {"composition_plan": plan, "model_id": "music_v2_5"}
    (out / f"{name}.request.json").write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(c["duration_ms"] for c in plan["chunks"])
    el.guard(int(total / 1000 * 14) + 50)
    r = el.billed_post(
        f"b2_{name}", "/v1/music", params={"output_format": "mp3_44100_192"}, json_body=body,
        timeout=900, save_to=dst,
        meta={"kind": "music", "model": "music_v2_5", "requested_ms": total, **BATCH},
    )
    if r.status_code != 200:
        sys.exit(1)


def gen_stems(name: str) -> None:
    src = RAW / "music" / f"{name}.mp3"
    out = RAW / "stems" / name
    if (out / "drums.mp3").exists():
        print("  已有，跳过", name)
        return
    out.mkdir(parents=True, exist_ok=True)
    el.guard(2000)
    with src.open("rb") as f:
        r = el.billed_post(
            f"b2_stems_{name}", "/v1/music/stem-separation", params={"output_format": "mp3_44100_192"},
            files={"file": (src.name, f, "audio/mpeg")}, data={"stem_variation_id": "six_stems_v1"},
            timeout=1200, meta={"kind": "stems", "variation": "six_stems_v1", "source": src.name, **BATCH},
        )
    if r.status_code != 200:
        sys.exit(1)
    (out / "stems.zip").write_bytes(r.content)
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        for info in z.infolist():
            safe = info.filename.replace("\\", "/").split("/")[-1]
            if safe:
                (out / safe).write_bytes(z.read(info))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    if cmd == "vo":
        gen_vo()
    elif cmd == "sfx":
        gen_sfx()
    elif cmd == "boss":
        gen_music("boss" + arg, boss_plan())
    elif cmd == "menu":
        gen_music("menu" + arg, menu_plan(1 if arg == "" else 2))
    elif cmd == "stingers":
        for k, v in STINGERS.items():
            gen_music(k + arg, v["plan"])
    elif cmd == "stems":
        gen_stems(arg)
    elif cmd == "retake":
        retake(arg, sys.argv[3])
    elif cmd == "check_vo":
        sys.exit(0 if check_vo(arg) else 3)
    print("账本合计", el.ledger_total())
