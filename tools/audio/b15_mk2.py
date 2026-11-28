"""第十五批（2026-11-28）：第二关 BOSS「MK II」的战斗曲，跟着三个阶段变。

要求（主线转，方案 docs/调研/锻造室-MKII.md，Jacky 已点头）：工业、重打击、带铁砧声，阶段三更急；最好换阶段时曲子跟着变。

定的东西（理由）：
- 做法是「分段」（横向重排）：一次生成一整首，里面按阶段分三段，切成三条各自能循环的曲子，换阶段时换下一条。
  一次生成而不是分三次出：同一首里配器、音色、调性、混音都一致，换段听起来是「同一首曲子变凶了」而不是换了一首歌。
  调研（Winifred Phillips《A Composer's Guide to Game Music》的横向重排；黑暗之魂 3 的 BOSS 换阶段在下一个乐句边界换曲）：
  BOSS 换阶段换一段更激烈的音乐是常规做法。这里换阶段的那一刻正好有大爆炸（爆腿、护甲碎完），爆炸盖住接缝，不用等乐句边界。
- 三段同一个速度（140 BPM）、同一个调（F 小调）、都分鼓 / 贝斯 / 其余三轨：现有的 MusicEngine 不用改，档位分层、过热只剩鼓照旧能用；
  换阶段就是 music.stop(淡出) 再 music.start(下一段)，和巨蛇进场换曲一样。
- 「越来越急」不靠变速（变速会让三段对不上、档位分层的节拍也乱），靠律动密度：
  阶段一 半拍感（军鼓落在第 3 拍，像巨人一步一步踩）→ 阶段二 正常的二四拍 + 十六分的金属打击（六足快爬）→
  阶段三 双倍速感（十六分踩镲、双踩大鼓、警报一样的合成器短音）。
- 长度：阶段一 32 小节（最长的阶段）、阶段二和三各 16 小节，后面多出 4 小节让阶段三不收尾。
  三段加起来的下载量和两首巨蛇曲差不多；比 32 + 32 + 32 省三分之一。
- 吸取巨蛇第一稿的教训（只出了鼓和贝斯）：明确要一条中频的旋律、要和弦进行、要贝斯（档位 1 只有鼓 + 贝斯，贝斯不能空）。

用法：python b15_mk2.py gen        出曲子（已有就跳过）
      python b15_mk2.py cut        把三段要用的小节截出来（前后各多一小节）
      python b15_mk2.py stems      截出来的三段做六轨分离（已有就跳过）
      python b15_mk2.py loop       三段各切成循环 + 三条分轨，导出、量节拍和接缝
"""
from __future__ import annotations

import sys

import b2_gen as G
import b2_proc as BP
import el
import ff

COMMON_POS = ["instrumental only", "140 BPM", "4/4 time", "steady tempo, tight to the grid"]
COMMON_NEG = ["vocals", "singing", "choir", "spoken word", "lyrics", "tempo changes", "rubato", "slow intro",
              "ambient intro", "pickup notes", "fade in", "fade out", "long breakdown", "silence",
              "distorted rhythm guitars", "heroic bright trumpet melody", "major key", "happy",
              "orchestral strings", "monotonous drone", "only drums and bass", "dubstep wobble"]

# 第一稿（mk2_a，没用）的提示词，留着对照
A_POS = ["heavy industrial boss battle music inside a roaring molten-metal forge",
              "a colossal steampunk war machine of riveted iron and brass",
              "industrial percussion: anvil strikes, hammered steel plates, pistons, huge low toms, hissing steam bursts",
              "a heavy, gritty distorted synth bass riff locked to the kick drum",
              "a menacing, memorable lead motif in the mid range on a gritty brass-like synth and low brass, "
              "clearly audible above the drums",
              "the harmony moves through a dark chord progression, not a single drone",
              "F minor, dark and heavy",
              "balanced mix, the melody clearly audible on small laptop speakers"] + COMMON_POS

# 第一稿的三段：(段名, 小节数, 这一段的提示, 这一段的风格)。接口要求每段 text 不超过 200 个字符。
A_SECTIONS = [
    ("p1", 32, "[Phase 1: The Walker] {full arrangement slams in on the first downbeat, no intro; crushing half-time "
               "drums from bar one; the menacing motif stated low and heavy}",
     ["massive half-time stomping groove: the snare lands on beat three like the footsteps of a giant",
      "slow, crushing, inevitable", "anvil strikes ringing on the off-beats"]),
    ("p2", 16, "[Phase 2: The Sprint] {no break, same tempo; the groove switches to a driving straight beat with "
               "faster metal percussion; the motif returns higher and more urgent}",
     ["driving straight groove: snare on beats two and four, rattling sixteenth-note metal percussion",
      "skittering, galloping, more urgent", "the motif an octave higher with a faster rhythm"]),
    ("p3", 16, "[Phase 3: Core Overload] {no break, same tempo; double-time drums, alarm-like synth stabs, "
               "everything at maximum intensity; the motif at its highest}",
     ["double-time feel: relentless sixteenth-note hi-hats and double-kick drums",
      "alarm-like pulsing synth stabs, rising tension", "the motif at its highest, furious and desperate"]),
    ("tail", 4, "[Overload Continues] {the same double-time groove keeps going for four more bars at full "
                "intensity; no ending, no ritardando, no fade}",
     ["double-time feel: relentless sixteenth-note hi-hats and double-kick drums", "no ending"]),
]

# 第一稿 mk2_a 量下来不合格，没用：频谱平坦度 0.29（巨蛇曲 0.13、主战斗曲 0.11，越大越像噪音），最强音名只占 12%（12 个音平均是 8%，
# 等于没有调性）；六轨分离把 99% 都分进了鼓（贝斯 −104 dB、其余 −39 dB）；三段每个频段的电平和鼓的十六分格分布都一样，听不出换段。
# 原因多半是提示词里「失真」「粗糙」「蒸汽嘶嘶当节奏」太多，模型出了一堵工业噪音墙。花了 1,603 + 分轨 3,207 积分。
# 第二稿 mk2_b：旋律交给铜管 + 合成器主音、贝斯要「干净、音准清楚」、写明和弦进行；三段的鼓型写成具体的「几拍打什么」；
# 噪音、失真、蒸汽嘶嘶全放进不要的里。先量平坦度和调性，合格了再分轨。
DROPPED = {"mk2_a": "第一稿：工业噪音墙，没有调性、分轨全是鼓、三段一样"}

B_POS = ["epic steampunk industrial boss battle music in a molten-metal forge",
         "a colossal walking war machine of riveted iron and brass",
         "a bold, memorable main melody on a low brass section of trombones and tubas, doubled by a bright analog "
         "synth lead, clearly audible",
         "a clean, punchy synth bass line playing clear, defined notes",
         "a clear minor chord progression: F minor, D flat major, E flat major, C major",
         "big punchy drum kit with toms; ringing anvil hits as accents",
         "clean, punchy, uncluttered mix with clear separation between instruments",
         "the melody clearly audible on small laptop speakers"] + COMMON_POS
B_NEG = [x for x in COMMON_NEG if x != "orchestral strings"] + [
    "noise", "white noise", "harsh noise wall", "industrial noise", "glitch", "heavy distortion", "steam hiss"]
B_SECTIONS = [
    ("p1", 32, "[Phase 1: The Walker] {the full band slams in on the first downbeat, no intro; a slow, stomping "
               "half-time beat; the main melody stated low and heavy on brass}",
     ["slow heavy half-time beat: kick on beat one, a huge snare only on beat three, an anvil clang on beat four",
      "stomping, crushing, inevitable", "the melody low on tubas and trombones"]),
    ("p2", 16, "[Phase 2: The Sprint] {no break, same tempo; the drums switch to a driving rock beat with snare on "
               "two and four; the melody returns an octave higher, more urgent}",
     ["driving rock beat: snare on beats two and four, steady eighth-note hi-hats, galloping toms",
      "faster-feeling and more urgent", "the melody an octave higher on horns and synth lead"]),
    ("p3", 16, "[Phase 3: Core Overload] {no break, same tempo; fast double-time drums with sixteenth-note hi-hats, "
               "alarm-like synth arpeggios; the melody at its highest}",
     ["fast double-time beat: constant sixteenth-note hi-hats and double kick drum, crash cymbal every bar",
      "frantic alarm-like synth arpeggios", "the melody at its highest, furious and desperate"]),
    ("tail", 4, "[Overload Continues] {the same fast double-time groove keeps going for four more bars at full "
                "intensity; no ending, no ritardando, no fade}",
     ["fast double-time beat: constant sixteenth-note hi-hats and double kick drum", "no ending"]),
]

# 第二稿 mk2_b 量下来：有调性了（平坦度 0.04–0.08、最强音名占 19–45%，比 music_boss 的 0.11 / 28% 还干净），140 BPM 很稳。
# 但是 ① 前 8 小节是小声的前奏（−27.5 dB，后面 −18），没听「不要前奏」；② 9–64 小节的鼓型完全一样（大鼓只在第 1 拍、
# 半拍感），第 33 小节起旋律变强了一点，但「换成二四拍」「双倍速」都没出来——一次生成里按段换鼓型，模型不听。
# 所以阶段一用 mk2_b 的 9–40 小节（正好 32 小节、半拍感、要的样子）；阶段二、三各单独出一首（mk2_p2、mk2_p3），
# 鼓型写进整首的风格里（整首的风格模型听得进去），配器、调、和弦进行、速度和 mk2_b 一字不差，听起来是同一套乐器、同一个调。
DROPPED["mk2_b_sections"] = "第二稿的 33–64 小节：鼓型和阶段一一样，没有变急"

P2_POS = ["driving rock beat: kick on beats one and three, snare on beats two and four, steady eighth-note hi-hats, "
          "galloping toms", "urgent, relentless chase", "skittering metal percussion like six mechanical legs running"]
P3_POS = ["fast double-time beat: constant sixteenth-note hi-hats, double kick drum, snare on beats two and four, crash "
          "cymbal every bar", "frantic alarm-like synth arpeggios in sixteenth notes", "maximum intensity, desperate, overloading"]
TAIL = ("[Continues] {the same groove keeps going at full intensity for four more bars; no ending, no ritardando, no fade}")


def single(text: str, local: list, bars: int = 24) -> list:
    """整首一个风格：正文 bars 小节 + 4 小节不收尾"""
    return [("body", bars, text, local), ("tail", 4, TAIL, local)]


VERSIONS = {
    "mk2_b": {"prefix": "boss_mk2", "title": "MK II 阶段一「行进」· F 小调 · 半拍感",
              "pos": B_POS, "neg": B_NEG, "sections": B_SECTIONS},
    "mk2_p2": {"prefix": "boss_mk2_p2", "title": "MK II 阶段二「冲刺」· F 小调 · 二四拍",
               "pos": B_POS + P2_POS, "neg": B_NEG + ["half-time beat", "slow beat"],
               "sections": single("[Phase 2: The Sprint] {the full band at full energy from the very first downbeat, no "
                                  "intro, no build-up; driving rock beat with snare on two and four; urgent brass melody}", P2_POS)},
    "mk2_p3": {"prefix": "boss_mk2_p3", "title": "MK II 阶段三「过载」· F 小调 · 双倍速",
               "pos": B_POS + P3_POS, "neg": B_NEG + ["half-time beat", "slow beat"],
               "sections": single("[Phase 3: Core Overload] {full energy from the very first downbeat, no intro; fast "
                                  "double-time drums with sixteenth-note hi-hats; alarm synth arpeggios; the brass melody "
                                  "at its highest}", P3_POS)},
}
# 三段从哪里切（按「循环结束后原曲接的那一小节」和「循环开头那一小节」像不像挑：节奏包络相关 / 和声相似）：
#   阶段一 mk2_b 第 9–40 小节（0.85 / 0.94；跳过 8 小节前奏）；阶段二 mk2_p2 第 9–24 小节（0.91 / 0.94，前 8 小节鼓型还在变）；
#   阶段三 mk2_p3 第 5–20 小节（0.95 / 0.98）。都从 4 小节乐句的开头起。
# 分轨按时长收费（整首 116 秒的第一稿分了 3,207），所以只把要用的小节前后各多留一小节截出来再送去分轨。
LOOPS = [
    # (游戏里的文件名前缀, 原始曲子, 从第几小节起, 几小节, 说明)
    ("boss_mk2", "mk2_b", 9, 32, "阶段一「行进」半拍感"),
    ("boss_mk2_p2", "mk2_p2", 9, 16, "阶段二「冲刺」二四拍"),
    ("boss_mk2_p3", "mk2_p3", 5, 16, "阶段三「过载」双倍速"),
]


def plan(v: dict) -> dict:
    return {"chunks": [
        {"text": text, "duration_ms": G.bars(n), "positive_styles": v["pos"] + local,
         "negative_styles": v["neg"], "context_adherence": "high"}
        for _, n, text, local in v["sections"]
    ]}


G.BATCH = {"batch": 15}  # 账本里记成第十五批


def gen() -> None:
    for name, v in VERSIONS.items():
        for t in plan(v)["chunks"]:
            assert len(t["text"]) <= 200, t["text"]
        G.gen_music(name, plan(v))


def cut() -> None:
    """截出 <原始>_cut.wav（前后各多一小节）和送去分轨的 _cut.mp3"""
    import subprocess
    bar = BP.bar_len()
    for _, src, first, n, _ in LOOPS:
        w = BP.RAW / "music" / f"{src}.wav"
        if not w.exists():
            ff.to_wav(BP.RAW / "music" / f"{src}.mp3", w)
        y, _ = ff.read(w)
        a = BP.P.MP3_DELAY + (first - 2) * bar
        seg = y[a: a + (n + 2) * bar]
        assert len(seg) == (n + 2) * bar, src
        out = BP.RAW / "music" / f"{src}_cut.wav"
        ff.write(out, seg, BP.SR)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-c:a", "libmp3lame", "-b:a", "320k",
                        str(out.with_suffix(".mp3"))], check=True)
        print(src, "截了第", first - 1, "到", first + n, "小节，", round(len(seg) / BP.SR, 2), "秒")


def stems() -> None:
    for _, src, _, _, _ in LOOPS:
        G.gen_stems(f"{src}_cut")


def loop() -> None:
    BP.beat.calibrate()
    cost = BP.ledger_cost()
    bar = BP.bar_len()
    for prefix, src, first, n, title in LOOPS:
        out = BP.make_loop(f"{src}_cut", prefix, n, True, start=bar)
        out["title"] = f"MK II · {title}"
        out["section"] = {"source": src, "first_bar": first, "bars": n}
        out["credits"] = {"music": cost.get(f"b2_{src}", 0), "stems": cost.get(f"b2_stems_{src}_cut", 0)}
        BP.save(f"loop_{prefix}.json", out)


def preview() -> None:
    """试听页用：照代码的换法连起来——阶段一最后 8 小节，爆腿那一刻旧的一段 0.4 秒淡出、阶段二从头起，
    阶段二 8 小节后最后一片护甲碎、换阶段三 8 小节。音乐按清单音量 0.7，音效按清单音量 × 设置里的 0.9，
    两次换段都叠 sfx_impact_low（代码里大事件会 musicDuck → 低频冲击）。"""
    import numpy as np
    import b2_defs as D
    SR, bar = BP.SR, BP.bar_len()
    Wm = BP.P.WORK / "b2" / "music"
    Ws = BP.P.WORK / "b2" / "sfx"
    p1, p2, p3 = (ff.read(Wm / f"{pre}_loop.wav")[0] for pre, *_ in LOOPS)
    fade_n, lead = int(0.4 * SR), int(0.06 * SR)
    t1 = 8 * bar
    t2 = t1 + lead + 8 * bar
    end = t2 + lead + 8 * bar
    out = np.zeros((end + 2 * SR, 2))

    def music(seg, at, fade_out_from=None):
        seg = seg.copy() * 0.7
        if fade_out_from is not None:
            seg = seg[: fade_out_from + fade_n]
            seg[fade_out_from:] *= np.linspace(1, 0, fade_n)[:, None]
        out[at: at + len(seg)] += seg

    music(np.concatenate([p1[-8 * bar:], p1[:fade_n]]), 0, fade_out_from=8 * bar)
    music(np.concatenate([p2[: 8 * bar], p2[8 * bar: 8 * bar + fade_n]]), t1 + lead, fade_out_from=8 * bar)
    music(np.concatenate([p3[: 8 * bar], p3[8 * bar: 8 * bar + 2 * SR]]), t2 + lead)
    out[end:] *= np.linspace(1, 0, len(out) - end)[:, None]

    def sfx(file, sid, at):
        y, _ = ff.read(Ws / f"{file}.wav")
        v = D.SFX_VOLUME.get(sid, 1.0) * 0.9
        out[at: at + len(y)] += y[:, :1] * v

    sfx("mk2_legs_explode_3", "sfx_mk2_legs_explode", t1)
    sfx("impact_low_1", "sfx_impact_low", t1)
    sfx("mk2_armor_break_1", "sfx_mk2_armor_break", t2)
    sfx("impact_low_2", "sfx_impact_low", t2)
    pk = float(np.abs(out).max())
    if pk > 10 ** (-1 / 20):
        out *= 10 ** (-1 / 20) / pk
    info = BP.P.export(out, "boss_mk2_phases_preview", "b2/music")
    print("换阶段试听", info["duration_s"], "秒；换段在", round(t1 / SR, 2), "秒和", round(t2 / SR, 2), "秒；峰值压了",
          round(20 * np.log10(max(pk, 1e-9) / 10 ** (-1 / 20)), 1) if pk > 10 ** (-1 / 20) else 0, "dB")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    {"gen": gen, "cut": cut, "stems": stems, "loop": loop, "preview": preview}[cmd]()
    print("账本合计", el.ledger_total())
