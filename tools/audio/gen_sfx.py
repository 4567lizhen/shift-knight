"""出音效样张（eleven_text_to_sound_v3）。用法：python gen_sfx.py [编号前缀...]

每个音效 2 个变体，两个变体故意写成不同的取向，方便挑方向。
原始 MP3 存到 raw/audio/sfx/，文件名和 manifest 里的路径一致。
"""
from __future__ import annotations

import json
import sys

import el

MODEL = "eleven_text_to_sound_v3"

# 名字 = public/assets/audio/sfx/ 下的文件名（不带后缀）
SFX = [
    {"file": "slash_2_1", "id": "sfx_slash_2", "what": "横扫挥砍 · 取向 1：利落的钢刃破风",
     "seconds": 0.8, "influence": 0.5,
     "text": "A single wide horizontal sword sweep: a fast, sharp steel blade whoosh slicing through the air, "
             "with a faint bright metallic ring at the very end. Close, dry and punchy, arcade action game one-shot, "
             "no reverb tail, no voice."},
    {"file": "slash_2_2", "id": "sfx_slash_2", "what": "横扫挥砍 · 取向 2：动力装甲的重剑，带蒸汽",
     "seconds": 0.8, "influence": 0.5,
     "text": "A heavy power-armor greatsword swing: a thick, air-tearing low whoosh with a short steam-piston hiss "
             "pushing it, weighty and fast, stopping abruptly. Close and dry, one-shot game sound effect, no voice."},

    {"file": "hit_1", "id": "sfx_hit", "what": "金属受击 · 取向 1：又脆又亮的一声",
     "seconds": 0.7, "influence": 0.5,
     "text": "A crisp, bright metal-on-metal sword hit: one very short high-pitched clank with a tiny spark ping, "
             "tight and dry. One-shot game impact sound, no reverb, no voice."},
    {"file": "hit_2", "id": "sfx_hit", "what": "金属受击 · 取向 2：砍在空心铁壳上，更有分量",
     "seconds": 0.7, "influence": 0.5,
     "text": "A sword striking the hollow iron shell of a small robot: one short punchy clang with some body "
             "and a quick ringing tick, tight and dry. One-shot game impact sound, no reverb, no voice."},

    {"file": "kill_small_1", "id": "sfx_kill_small", "what": "小怪击杀 · 取向 1：发条老鼠被砸碎，齿轮弹飞",
     "seconds": 1.2, "influence": 0.5,
     "text": "A small clockwork robot rat smashed apart in one blow: a quick metal crunch, tiny gears and springs "
             "bursting out and scattering, a short bright ping. Crisp, dry and satisfying, one-shot game sound, no voice."},
    {"file": "kill_small_2", "id": "sfx_kill_small", "what": "小怪击杀 · 取向 2：压扁 + 一口蒸汽 + 小齿轮落地",
     "seconds": 1.2, "influence": 0.5,
     "text": "A small mechanical creature popping: a short crunchy metal crush, then a little puff of steam "
             "and a couple of tiny cogs clattering on stone. Quick and dry, one-shot game sound, no voice."},

    {"file": "upshift_1", "id": "sfx_upshift", "what": "升档 · 取向 1：引擎拉转速，硬朗地咔哒入挡",
     "seconds": 1.6, "influence": 0.5,
     "text": "An engine revving up fast and then a gear engaging: a rising turbine-like rev for about one second, "
             "then a hard metallic clack as the gear locks in. Punchy and powerful, dry, one-shot game sound effect, no voice."},
    {"file": "upshift_2", "id": "sfx_upshift", "what": "升档 · 取向 2：蒸汽增压的电机啸叫，棘轮锁止",
     "seconds": 1.6, "influence": 0.5,
     "text": "A steam-powered armor shifting up a gear: a quick rising motor whine with pressure building, "
             "ending in a chunky ratchet ka-chunk lock. Tight and energetic, dry, one-shot game sound effect, no voice."},

    {"file": "overheat_boom_1", "id": "sfx_overheat_boom", "what": "过热爆炸 · 取向 1：啸叫被打断，低频重锤 + 蒸汽和碎片",
     "seconds": 3.0, "influence": 0.5,
     "text": "An overheated engine core exploding: a very brief rising whine cut off by a huge punchy explosion "
             "with a deep bass thump, then a blast of steam and metal debris flying. Short tail. "
             "Powerful game explosion one-shot, no voice."},
    {"file": "overheat_boom_2", "id": "sfx_overheat_boom", "what": "过热爆炸 · 取向 2：先一声脆裂，再是火焰轰鸣和泄压",
     "seconds": 3.0, "influence": 0.5,
     "text": "A fiery mechanical blast: a sharp crack, a booming low-end explosion, a roaring burst of flame "
             "and hissing steam being released, shrapnel rattling away. Big and satisfying game explosion one-shot, no voice."},
]


def main() -> None:
    only = sys.argv[1:]
    out = el.RAW / "sfx"
    out.mkdir(parents=True, exist_ok=True)
    (out / "sfx_requests.json").write_text(
        json.dumps({"model": MODEL, "items": SFX}, ensure_ascii=False, indent=2), encoding="utf-8")
    for s in SFX:
        if only and not any(s["file"].startswith(p) for p in only):
            continue
        dst = out / f"{s['file']}.mp3"
        if dst.exists():
            print("  已有，跳过", s["file"])
            continue
        el.guard(600)
        body = {"text": s["text"], "model_id": MODEL, "duration_seconds": s["seconds"],
                "prompt_influence": s["influence"]}
        r = el.billed_post(
            "sfx_" + s["file"], "/v1/sound-generation",
            params={"output_format": "mp3_44100_192"}, json_body=body, timeout=300,
            meta={"kind": "sfx", "model": MODEL, "seconds": s["seconds"],
                  "prompt_influence": s["influence"]},
            save_to=dst,
        )
        if r.status_code != 200:
            print("  失败", s["file"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
