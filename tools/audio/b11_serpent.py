"""第十一批（2026-11-27）：第一关 BOSS「污泥巨蛇」SLUDGE SERPENT 的专属战斗曲，出两版给 Jacky 挑。

要求（主线转 Jacky）：低沉、黏稠、压迫感强的下水道蒸汽朋克战斗曲；工业打击乐推进，管道回声、滴水、蛇的嘶声质感的合成器，
偶尔铜管重音；要和现在的 music_boss（机械狂人：交响摇滚、铜管主旋律、失真吉他、D 小调）听得出不一样。循环接缝要顺。

定的东西（理由）：
- 和 music_boss 一样走分层引擎（MusicEngine）：所以也要 140 BPM、32 小节循环、鼓 / 贝斯 / 其余三条分轨，
  档位分层、过热只剩鼓这些照旧能用。压迫感靠「半拍感」（军鼓落在第 3 拍，听起来是 70 BPM 的沉）而不是真的放慢。
- 两版的差别要大，给 Jacky 真的有得挑：
  A「管道工业」：C 小调（带降 II 级的弗里吉亚色彩），铁管 / 铁砧 / 大鼓的工业打击推进，失谐的合成低音慢慢摇，
     嘶嘶的滤波噪声当蛇信，水滴回声，低音铜管偶尔重音。
  B「毒雾低吟」：E 弗里吉亚（主战斗曲是 E 小调，同一个主音、更暗的调式：从第一关的曲子进 BOSS 战是「同一个地方变了味」），
     巨大的低音太鼓、低音弦乐的跳弓固定音型、低音铜管长音，一条带滑音、像蛇一样扭动的合成器旋律，水滴回声。
- 两版都不要失真吉他、不要明亮的小号主旋律（那是 music_boss 的东西）。
- 结构照 music_boss：主题 A 16 小节 + 主题 B 16 小节 + 4 小节过门接回 A，切 32 小节。

用法：python b11_serpent.py gen        出两版（已有就跳过）
      python b11_serpent.py stems      两版都做六轨分离（已有就跳过）
      python b11_serpent.py loop       两版都切 32 小节循环 + 三条分轨，导出、量节拍和接缝
"""
from __future__ import annotations

import json
import sys

import b2_gen as G
import b2_proc as BP
import el

COMMON_POS = ["instrumental only", "140 BPM", "4/4 time", "steady tempo, tight to the grid"]
COMMON_NEG = ["vocals", "singing", "choir", "spoken word", "lyrics", "tempo changes", "rubato", "slow intro",
              "ambient intro", "pickup notes", "fade in", "fade out", "long breakdown", "silence",
              "distorted rhythm guitars", "heroic bright trumpet melody", "major key", "happy"]

# 第一稿 A（serpent_a）量下来不合格，没用：六轨分离里除了鼓（−4 dB）和贝斯（−3.4 dB）什么都没有（其余 −107 dB），
# 32 小节每一小节最强的音都是 C（一直是同一个持续音），要的铜管重音、蛇嘶合成器都没出来；68% 的能量在 150 Hz 以下，
# 而且峰值太尖，对到 −16 LUFS 前就顶到真峰值上限，只到 −18.6 LUFS。所以改了提示词重出（serpent_c），明确要中频的旋律层。
DROPPED = {"serpent_a": "A 第一稿：只有鼓和贝斯、一直停在 C 上"}

VERSIONS = {
    "serpent_c": {
        "prefix": "boss_serpent",
        "title": "A「管道工业」· C 小调（第二稿）",
        "pos": ["dark, heavy, oppressive industrial boss battle music in a flooded steampunk sewer",
                "a giant mutated serpent coiled in the dark, slow menace and dread",
                "massive half-time groove: the snare lands on beat three, crushing and sludgy",
                "industrial percussion: hammered iron pipes, anvils, huge low toms, clanking metal hits",
                "a menacing, memorable riff played by snarling detuned synths and low brass in the mid range",
                "a hissing, serpentine synth lead that slides between notes, clearly audible above the drums",
                "heavy brass stabs on accents every few bars",
                "echoing water drips and pipe reverberation as rhythmic texture",
                "the harmony moves through a dark chord progression, not a single drone",
                "C minor with a flat second (phrygian) for menace",
                "balanced mix, the melody clearly audible on small laptop speakers"] + COMMON_POS,
        "neg": COMMON_NEG + ["orchestral strings", "taiko", "monotonous drone", "only drums and bass"],
    },
    "serpent_b": {
        "prefix": "boss_serpent_b",
        "title": "B「毒雾低吟」· E 弗里吉亚",
        "pos": ["dark cinematic boss battle music, a monstrous serpent rising from toxic sewer sludge",
                "relentless and ominous, thick and suffocating",
                "massive half-time groove: the snare lands on beat three, heavy and slow-feeling",
                "huge low taiko and war drums driving the rhythm",
                "low strings playing a tense staccato ostinato",
                "low brass holding dark sustained notes with occasional heavy stabs",
                "a slithering, sliding synth lead with portamento that twists like a snake, eerie and memorable",
                "echoing water drips and distant pipe clangs",
                "E phrygian, dark and exotic",
                "punchy, loud, clearly audible drums"] + COMMON_POS,
        "neg": COMMON_NEG + ["synth wobble bass", "dubstep"],
    },
}


def plan(v: dict) -> dict:
    mk = lambda text, n: {"text": text, "duration_ms": G.bars(n), "positive_styles": v["pos"],  # noqa: E731
                          "negative_styles": v["neg"], "context_adherence": "high"}
    return {"chunks": [
        # 接口要求每段的 text 不超过 200 个字符（第一次 422 就是因为这个）
        mk("[Serpent Theme A] {full arrangement slams in on the first downbeat, no intro; crushing half-time drums "
           "from bar one; the menacing motif stated low and heavy}", 16),
        mk("[Serpent Theme B] {same tempo and groove, no break; the motif returns higher and more urgent, heavier "
           "hits, percussion fills, low brass stabs}", 16),
        mk("[Turnaround] {four bars at the same tempo leading straight back into Theme A; no ending, no "
           "ritardando, no fade}", 4),
    ]}


G.BATCH = {"batch": 11}  # 账本里记成第十一批（b2_gen 默认记第二批）


def gen() -> None:
    for name, v in VERSIONS.items():
        G.gen_music(name, plan(v))


def stems() -> None:
    for name in VERSIONS:
        G.gen_stems(name)


def loop() -> None:
    BP.beat.calibrate()
    cost = BP.ledger_cost()
    for name, v in VERSIONS.items():
        out = BP.make_loop(name, v["prefix"], 32, True)
        out["title"] = v["title"]
        out["credits"] = {"music": cost.get(f"b2_{name}", 0), "stems": cost.get(f"b2_stems_{name}", 0)}
        BP.save(f"loop_{v['prefix']}.json", out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    {"gen": gen, "stems": stems, "loop": loop}[cmd]()
    print("账本合计", el.ledger_total())
