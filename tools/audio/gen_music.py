"""出战斗曲样张。用法：python gen_music.py a|b|c [--seed N]

三个方向都按 140 BPM、4/4 写；段落时长对齐小节：
16 小节 = 27429 ms，尾巴 2 小节 = 3429 ms（留给循环交叉淡化用）。
原始 MP3 和请求体存到 raw/audio/music/。
"""
from __future__ import annotations

import argparse
import json
import sys

import el

BPM = 140
BAR_MS = 4 * 60_000 / BPM  # 1714.2857
SEC_A = round(16 * BAR_MS)  # 27429
SEC_B = round(16 * BAR_MS)
TAIL = round(2 * BAR_MS)  # 3429

COMMON_POS = [
    "instrumental only",
    "140 BPM",
    "4/4 time",
    "steady tempo, tight to the grid",
    "punchy, loud, clearly audible drum kit",
    "catchy, hummable lead melody",
    "high energy action video game battle music",
    "medieval fantasy meets steam-and-gears machinery",
]
COMMON_NEG = [
    "vocals", "singing", "choir", "spoken word", "lyrics",
    "tempo changes", "rubato", "slow intro", "ambient intro", "fade in", "fade out",
    "long breakdown", "silence",
]

DIRECTIONS = {
    "a": {
        "name": "music_a_symphonic_rock",
        "title": "A 交响摇滚 + 铜管",
        "styles": [
            "heroic symphonic rock",
            "bold brass section fanfare carrying the main melody",
            "french horns and trumpets",
            "distorted rhythm guitars, palm-muted chugs",
            "staccato string ostinato",
            "driving rock drums, hard kick and cracking snare backbeat",
            "anvil hits and piston clanks as percussion accents",
            "D minor, Dorian flavor",
        ],
    },
    "b": {
        "name": "music_b_electro_industrial",
        "title": "B 电子摇滚 + 工业打击",
        "styles": [
            "electronic rock, industrial rock",
            "pounding electronic drums layered with industrial metal percussion",
            "clanging steel, pistons, steam hiss hits on the off-beats",
            "gritty distorted synth bass",
            "heavy guitar riff",
            "catchy arpeggiated saw synth lead playing a medieval modal melody",
            "harpsichord-like plucks doubling the lead",
            "E minor",
        ],
    },
    "c": {
        "name": "music_c_celtic_synth",
        "title": "C 凯尔特风笛与鼓 + 合成器",
        "styles": [
            "celtic folk rock battle anthem",
            "highland bagpipes carrying a catchy jig-like lead melody",
            "tin whistle and fiddle answering phrases",
            "thundering war drums and bodhran with a rock kick and snare backbeat",
            "pulsing analog synth bass and bright arpeggiator",
            "hurdy-gurdy drone",
            "clockwork ticks and gear ratchets as percussion accents",
            "D Mixolydian",
        ],
    },
}


def plan(key: str) -> dict:
    d = DIRECTIONS[key]
    pos = d["styles"] + COMMON_POS
    return {
        "chunks": [
            {
                "text": "[Main Theme A] {full band enters at full energy on the very first downbeat, no intro; drums play from bar one; lead states the main hook}",
                "duration_ms": SEC_A,
                "positive_styles": pos,
                "negative_styles": COMMON_NEG,
                "context_adherence": "high",
            },
            {
                "text": "[Main Theme B] {same tempo and groove continue without a break; the hook returns higher and bigger, extra percussion fills}",
                "duration_ms": SEC_B,
                "positive_styles": pos,
                "negative_styles": COMMON_NEG,
                "context_adherence": "high",
            },
            {
                "text": "[Turnaround] {two-bar drum-driven turnaround at the same tempo that leads straight back into Main Theme A; no ending, no ritardando, no fade}",
                "duration_ms": TAIL,
                "positive_styles": pos,
                "negative_styles": COMMON_NEG,
                "context_adherence": "high",
            },
        ]
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("key", choices=sorted(DIRECTIONS))
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--expect", type=int, default=6000, help="预计消耗，用于预算保护")
    ap.add_argument("--suffix", default="")
    a = ap.parse_args()

    d = DIRECTIONS[a.key]
    body = {"composition_plan": plan(a.key), "model_id": "music_v2_5"}
    if a.seed is not None:
        body["seed"] = a.seed
    name = d["name"] + a.suffix
    out = el.RAW / "music"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.request.json").write_text(
        json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")

    el.guard(a.expect)
    r = el.billed_post(
        name, "/v1/music",
        params={"output_format": "mp3_44100_192"},
        json_body=body, timeout=900,
        meta={"kind": "music", "model": "music_v2_5",
              "requested_ms": SEC_A + SEC_B + TAIL, "seed": a.seed},
        save_to=out / f"{name}.mp3",
    )
    if r.status_code != 200:
        sys.exit(1)
    print("已保存", out / f"{name}.mp3", len(r.content), "字节")


if __name__ == "__main__":
    main()
