"""第十七批（2026-11-30）：第二关锻造室自己的战斗曲 music_forge。先出三个方向的小样给 Jacky 挑。

要求（主线转，Jacky 原话）：「根据第二关的背景设定、美术风格、战斗场景，设计一下属于第二关的背景音乐。整体的技术的话，
就采用第一关的背景音乐那个技术就可以了。要记得要做出风格化。」三个方向 Jacky 2026-11-30 点头：「可以，三个都出」。

定的东西（理由）：
- 技术照第一关 music_main：140 BPM、4/4、32 小节循环、鼓 / 贝斯 / 其余三条分轨走档位分层。
- 风格化 = 每个方向一件招牌乐器（同类游戏的常见做法：每个区一套自己的主奏乐器，全游戏共用一个底子）。
  不用电吉他 riff、不用合成器琶音当主奏、不用电子鼓——那是第一关的。
- 和 MK II 接得上：F 小调（MK II 同调）；三版都有一点铁砧和低音铜管；鼓走正常的二四拍往前推，BOSS 一来掉到半拍感。
- 吸取 MK II 第一稿的教训：别堆「失真」「噪音」「蒸汽嘶嘶」，旋律要清楚、贝斯要音准清楚、写明和弦进行；先量平坦度和调性。
- 长度 40 小节：模型常常不听「不要前奏」（MK II 第二稿前 8 小节是小声前奏），多要 8 小节，循环从全力的地方起切 32 小节。
  最后 8 小节写成「主题 A 再来一遍」，好让循环结尾接回开头时像。

用法：python b17_forge.py gen [a|b|c]   出小样（已有就跳过）
      python b17_forge.py prof [a|b|c]  每 4 小节量电平、平坦度、调性、鼓型 + 整首的调
      python b17_forge.py pick [a|b|c]  挑循环起点（循环后接的那一小节和循环开头像不像），切 32 小节给试听页（不进 public）
      python b17_forge.py boss [a|b|c]  接 BOSS 曲的试听：关卡曲最后 8 小节 → 照代码 0.4 秒淡出、MK II 阶段一同时进
"""
from __future__ import annotations

import json
import sys

import numpy as np

import b2_gen as G
import b2_proc as BP
import beat
import el
import ff
import process as P

SR = BP.SR
COMMON_POS = ["instrumental only", "140 BPM", "4/4 time", "steady tempo, tight to the grid",
              "full-time driving groove with the snare on beats two and four",
              "clean, punchy mix with clear separation between instruments",
              "the melody clearly audible on small laptop speakers",
              "video game battle music, high energy, loopable"]
COMMON_NEG = ["vocals", "singing", "choir", "spoken word", "lyrics", "tempo changes", "rubato", "slow intro",
              "ambient intro", "pickup notes", "fade in", "fade out", "long breakdown", "silence",
              "electric guitar", "distorted guitar riff", "synth arpeggio lead", "electronic drums", "EDM", "dubstep",
              "half-time beat", "major key", "happy", "noise", "white noise", "harsh noise wall", "heavy distortion",
              "glitch", "steam hiss", "only drums and bass"]

DIRECTIONS = {
    "a": {
        "name": "forge_a", "title": "A 疯子的管风琴",
        "pos": ["dark gothic steampunk battle music in the forge of a mad medieval inventor",
                "a wild, virtuosic steam-powered pipe organ is the lead instrument: fast baroque toccata runs, rapid "
                "sixteenth-note minor arpeggios and a memorable main melody",
                "organ pedal bass doubled by a clean, punchy synth bass playing clear, defined notes",
                "heavy rock drum kit: hard kick, cracking snare, driving eighth-note hi-hats",
                "low brass stabs and ringing anvil hits as accents",
                "F minor; chord progression F minor, D flat major, B flat minor, C major",
                "frantic, chaotic, mad genius energy"],
        "neg": ["monotonous drone", "church hymn", "slow organ chords", "horror ambience"],
    },
    "b": {
        "name": "forge_b", "title": "B 手摇琴锻打",
        "pos": ["dark medieval folk battle music inside a blacksmiths' forge worked by machines",
                "a buzzing, gritty hurdy-gurdy is the lead instrument, playing a catchy, driving minor-key melody",
                "a rhythm built from blacksmith work: two hammers striking anvils in alternating eighth notes, "
                "bright pitched metallic clangs",
                "big kick drum and frame drums, snare on beats two and four",
                "low bowed cellos and double basses playing a clear, driving bass line with defined notes",
                "low brass swells as accents",
                "F minor; chord progression F minor, E flat major, D flat major, C major; the harmony moves, "
                "not a single drone",
                "relentless, hard-working, hot and chaotic"],
        "neg": ["bagpipes", "celtic", "tin whistle", "fiddle jig", "irish", "monotonous drone", "tavern"],
    },
    "c": {
        "name": "forge_c", "title": "C 铁人进行曲",
        "pos": ["dark mechanical military march battle music: an army of cast-iron soldiers marching out of a "
                "medieval forge",
                "a bold, menacing, memorable main melody on french horns and trumpets",
                "a marching snare drum with tight rolls and military cadences, bass drum on every beat",
                "tuba and low trombones playing a clear, punchy marching bass line with defined notes",
                "ringing anvil strikes on beats two and four",
                "staccato low strings ostinato under the brass",
                "F minor; chord progression F minor, C major, F minor, D flat major, C major",
                "relentless, mechanical, menacing"],
        "neg": ["oom-pah polka", "comedic", "circus", "happy march", "monotonous drone"],
    },
}

# 第一轮量下来（2026-11-30）：
#   A 过关：139.999 BPM 稳、没有前奏、低音在 F / C 之间走（F 和声小调，E 还原、降 A 都有；KK 轮廓把它认成 C 大调 0.70 / F 小调 0.65）、
#     平坦度 0.09–0.11（和 music_boss 一样）。
#   B 不合格：调性只有 0.14–0.18（最强音名 15%，MK II 的经验是 20% 以上才算有调性），低音在 B / A 上——离 F 小调一个三全音，
#     接 MK II 会打架；2–6 kHz 只占 2%，手摇琴主旋律埋在底下。
#   C 不合格：节拍检测不稳（抖动 95% 16 ms，别的都在 2 ms 左右），40 小节低音一直是 G（一个持续音）；电平 −20.7 dB，很空。
# 所以 B、C 各重出一版（b2、c2）：把调和每小节换和弦写死、主旋律要「响、亮、在前面」、C 要「像机器一样准」，持续音放进不要的里。
DROPPED = {"forge_b": "调性太弱、在 B 上、主旋律埋着", "forge_c": "节拍不稳、低音一直是 G"}
DIRECTIONS["b2"] = {
    "name": "forge_b2", "title": "B 手摇琴锻打",
    "pos": ["dark medieval folk-rock battle music inside a blacksmiths' forge worked by machines",
            "a buzzing hurdy-gurdy is the loud, bright lead instrument, upfront in the mix, playing a catchy, driving "
            "melody in the upper-middle register",
            "the hurdy-gurdy drone strings tuned to F and C",
            "a rhythm built from blacksmith work: two hammers striking anvils in alternating eighth notes, "
            "bright pitched metallic clangs",
            "big kick drum and frame drums, snare on beats two and four",
            "low bowed cellos and double basses playing a clear, driving bass line with defined notes that follows "
            "the chords",
            "low brass swells as accents",
            "key of F minor; the chords change every bar: F minor, E flat major, D flat major, C major",
            "relentless, hard-working, hot and chaotic"],
    "neg": DIRECTIONS["b"]["neg"] + ["muddy low end", "boomy", "atonal", "B major", "B minor"],
}
DIRECTIONS["c2"] = {
    "name": "forge_c2", "title": "C 铁人进行曲",
    "pos": ["dark mechanical military march battle music: an army of cast-iron soldiers marching out of a "
            "medieval forge",
            "machine-like precision, perfectly steady tempo locked to a click track",
            "a bold, menacing, memorable main melody on french horns and trumpets, loud and upfront",
            "a tight marching snare drum with crisp rolls and military cadences, a bass drum hit on every beat, "
            "crash cymbals",
            "tuba and low trombones playing a punchy marching bass line that changes notes every bar, following "
            "the chords",
            "ringing anvil strikes on beats two and four",
            "key of F minor; the chords change every bar: F minor, C major, D flat major, C major",
            "relentless, mechanical, menacing, loud and full"],
    "neg": DIRECTIONS["c"]["neg"] + ["pedal tone", "drone", "loose timing", "quiet", "sparse", "G major", "G minor"],
}
# 第二轮量下来：b2 过关（139.999 稳、D 小调 0.81、2–6 kHz 18%，手摇琴出来了；调不是 F 小调，低音在 A / 降 B 上，
#   D 小调到 F 小调差小三度，接 MK II 是「往上抬」不是打架）。c2 还是不合格：节拍抖动中位 14 ms、95% 36 ms（军乐队的松散），
#   低音 40 小节里 35 小节是 G。两版都是同一个毛病——模型理解的「军队进行曲」就是管弦乐的松拍子 + 一个持续音。
#   第三版改成「摇滚鼓组打进行曲鼓型 + 像鼓机一样准」，大号叠一条干净的合成器低音，节拍和低音都照 MK II 能用的写法。
DROPPED["forge_c2"] = "节拍还是不稳（军乐队松拍子）、低音还是 G"
DIRECTIONS["c3"] = {
    "name": "forge_c3", "title": "C 铁人进行曲",
    "pos": ["dark mechanical march battle music: an army of cast-iron soldiers marching out of a medieval forge",
            "programmed, quantized, machine-tight timing like a drum machine, perfectly steady",
            "a punchy rock drum kit playing a military march: kick on every beat, snare on beats two and four, "
            "tight snare rolls every fourth bar, crash cymbals",
            "a bold, menacing, memorable main melody on french horns and trumpets, loud and upfront",
            "tuba doubled by a clean, punchy synth bass playing clear, defined notes that change every bar",
            "ringing anvil strikes on beats two and four",
            "key of F minor; chord progression F minor, D flat major, E flat major, C major, one chord per bar",
            "relentless, mechanical, menacing, loud and full"],
    "neg": DIRECTIONS["c2"]["neg"] + ["rubato", "swing", "triplet feel", "6/8 time", "orchestral rubato"],
}

SECTIONS = [
    (16, "[Main Theme A] {the full band slams in at full energy exactly on the very first downbeat, no intro, no "
         "pickup notes; drums play from bar one; the lead states the main hook}"),
    (16, "[Main Theme B] {same tempo and groove continue without a break; the hook returns higher and bigger, "
         "answered by low brass, with extra percussion fills}"),
    (8, "[Main Theme A again] {the main hook returns exactly as at the start, same arrangement and level, as if "
        "looping back to bar one; no ending, no ritardando, no fade}"),
]

# 第二轮（2026-11-30，Jacky 听完 A / B / C：「我想要更激昂的音乐，加上一点现代EDM」）：
# A、B 各加一层现代 EDM 再出一版。招牌乐器还是主奏（管风琴 / 手摇琴），EDM 管鼓、贝斯、和弦：四拍底鼓、跟着底鼓一呼一吸
# （sidechain）的超锯齿和弦、粗的合成器贝斯（音准清楚，档位 1 要靠它）、每 8 小节一个上冲 + 重击。
# 和第一关分开：第一关是电子摇滚（吉他 riff + 锯齿波琶音主奏），这里不要吉他、主奏不是合成器。
# 整首写成「全力的那一段」（EDM 的 drop），不要铺垫、不要安静段——32 小节循环里不能有一段突然变小。
EDM_POS = ["modern EDM production layered under the lead: four-on-the-floor kick, sidechain-pumping supersaw chords, "
           "a big, punchy synth bass playing clear, defined notes, claps and snare on beats two and four",
           "risers and crash impacts every eight bars",
           "epic, soaring, heroic, adrenaline-pumping; the whole track at full drop energy"]
EDM_NEG = [x for x in COMMON_NEG if x not in ("electronic drums", "EDM")] + [
    "build-up", "breakdown", "quiet section", "dubstep wobble", "trap", "lo-fi"]
EDM_SECTIONS = [
    (16, "[Main Drop A] {full drop energy exactly on the very first downbeat, no intro, no build-up, no pickup notes; "
         "kick from bar one; the lead states the soaring main hook}"),
    (16, "[Main Drop B] {same tempo and energy continue without a break or breakdown; the hook returns higher and "
         "bigger over wider supersaws and low brass}"),
    (8, "[Main Drop A again] {the main hook returns exactly as at the start, same arrangement and level, as if "
        "looping back to bar one; no ending, no fade}"),
]
DIRECTIONS["a_edm"] = {
    "name": "forge_a_edm", "title": "A 管风琴 + EDM", "neg_base": EDM_NEG, "sections": EDM_SECTIONS,
    "pos": ["epic hybrid of gothic steampunk and modern EDM: battle music in the forge of a mad medieval inventor",
            "a wild, virtuosic steam-powered pipe organ is the lead instrument: fast baroque runs and a soaring, "
            "heroic main melody, loud and upfront",
            *EDM_POS,
            "low brass stabs and ringing anvil hits as accents",
            "F minor; chord progression F minor, D flat major, E flat major, C major"],
    "neg": DIRECTIONS["a"]["neg"],
}
DIRECTIONS["b_edm"] = {
    "name": "forge_b_edm", "title": "B 手摇琴 + EDM", "neg_base": EDM_NEG, "sections": EDM_SECTIONS,
    "pos": ["epic hybrid of dark medieval folk and modern EDM: battle music in a blacksmiths' forge worked by machines",
            "a buzzing hurdy-gurdy is the loud, bright lead instrument, upfront in the mix, playing a soaring, catchy, "
            "heroic melody in the upper-middle register",
            *EDM_POS,
            "two hammers striking anvils in alternating eighth notes on top of the beat, bright pitched metallic clangs",
            "low brass swells as accents",
            "key of F minor; the chords change every bar: F minor, D flat major, E flat major, C major"],
    "neg": DIRECTIONS["b2"]["neg"],
}

# 第三轮（2026-11-30）。Jacky：「我更喜欢游戏：『孤单车神维加斯』的 Original Soundtrack 那种感觉，有起伏，鼓点不会喧宾夺主，
# 有大量的特色转音和变音 EDM」；问他「转音和变音」是哪种，他选「合成器滑音和变声贝斯」（不要人声切片）。
# 那个游戏是 Gameloft 的《孤胆车神：维加斯》（Gangstar Vegas，2013）：主菜单原来是 Skrillex 的 Bangarang，后来换成
# Brett Engel 的 Get Dropped，电台里有 dubstep 台和电子舞曲台——2012 年前后的 dubstep / complextro 那一路。
# 只学它的「感觉」（起伏、鼓退后、滑音和会变声的贝斯当主角），不仿任何一首，提示词里不写游戏名、人名、曲名。
# 和前两轮反着来的三件事：
#   ① 有起伏：40 小节写成「铺垫 8 → 高潮 16 → 变奏 8 → 铺垫再来 8」，循环取前 32 小节，结尾的铺垫接回开头的铺垫；
#   ② 鼓退后：不再写「鼓要响、要冲」，写「鼓在后面托着，不抢合成器」；
#   ③ 招牌改成音色：主奏滑音、贝斯会变声（wobble / growl / 「哟」的共振峰扫），第二关的味道放进金属、机器吼的音色和铁砧里。
# 三版是三种 EDM：E1 dubstep（半拍，最凶）、E2 complextro / 电子浩室（四拍、贝斯每拍换音色、切碎）、E3 旋律 dubstep / future bass（最激昂）。
# 调照旧写 F 小调接 MK II。注意 E1、E3 的高潮是半拍，和 MK II 阶段一一样，BOSS 来时少了「掉到半拍」那一下对比。
SYN_POS = ["instrumental only", "140 BPM", "4/4 time", "steady tempo, tight to the grid",
           "lots of expressive synth pitch bends: the lead glides and slides between notes, dives down and swoops up",
           "a morphing, talking synth bass that keeps changing its tone as it plays: wobbles, growls and formant "
           "'yoy' sweeps, with clear pitches",
           "drums sit back in the mix and support the groove, never overpowering the synths",
           "metallic, machine-like sound design: forge clangs, anvil hits and mechanical growls woven into the sounds",
           "F minor",
           "clear dynamics: tension builds, a big drop, a lighter switch-up, then it rises again",
           "video game battle music, loopable", "the lead clearly audible on small laptop speakers"]
SYN_NEG = ["vocals", "singing", "choir", "spoken word", "lyrics", "vocal chops", "vocal samples", "tempo changes",
           "rubato", "fade in", "fade out", "silence", "ambient intro", "electric guitar", "distorted guitar riff",
           "orchestral", "piano ballad", "harsh noise wall", "white noise", "lo-fi", "major key", "happy"]
SYN_SECTIONS = [
    (8, "[Build] {starts straight on the downbeat at medium energy, no silence: the lead plays the hook with pitch "
        "slides over a light beat; a riser grows into the drop}"),
    (16, "[Drop] {big drop: the morphing, talking bass and the gliding lead take over, drums stay back in the mix; "
         "full energy for sixteen bars}"),
    (8, "[Switch-up] {a lighter variation: bass and lead trade pitch-bend fills, the energy dips but the groove keeps "
        "going, then rises again}"),
    (8, "[Build again] {the build returns exactly as at the start, as if looping back to bar one; a riser into the "
        "drop; no ending, no fade}"),
]
DIRECTIONS["e1"] = {
    "name": "forge_e1", "title": "E1 dubstep（半拍、最凶）", "neg_base": SYN_NEG, "sections": SYN_SECTIONS, "common": SYN_POS,
    "pos": ["heavy dubstep: a half-time drum groove with the snare on beat three",
            "aggressive growling and wobbling bass drops, like huge forge machines roaring",
            "a piercing lead synth that bends and glides between the bass phrases"],
    "neg": ["four-on-the-floor kick", "drum and bass"],
}
DIRECTIONS["e2"] = {
    "name": "forge_e2", "title": "E2 complextro（四拍、切碎）", "neg_base": SYN_NEG, "sections": SYN_SECTIONS, "common": SYN_POS,
    "pos": ["electro house and complextro: a light four-on-the-floor kick with claps on beats two and four",
            "choppy, constantly switching bass stabs that change their sound every beat, stuttered edits and "
            "pitch-bend fills",
            "a bright, bouncy lead synth with portamento glides"],
    "neg": ["half-time beat", "dubstep"],
}
DIRECTIONS["e3"] = {
    "name": "forge_e3", "title": "E3 旋律 dubstep / future bass（最激昂）", "neg_base": SYN_NEG, "sections": SYN_SECTIONS,
    "common": SYN_POS,
    "pos": ["melodic dubstep and future bass: soaring, heroic, emotional and epic",
            "huge pitch-bending supersaw chords that wobble and swell",
            "a soaring lead that slides up and down with portamento",
            "half-time drums in the drop, driving drums in the build"],
    "neg": ["aggressive brostep", "harsh"],
}

# 第三轮第一次（e1 / e2 / e3）量下来：节拍都很稳，但**没有起伏**——40 小节每个频段每小节的电平都差不到 3 dB，
# 「铺垫 / 高潮 / 变奏」没做出来（和 MK II 一样，段落说明写在 text 的花括号里模型不听）。e1、e2 的低音 40 小节一直是 F。
# e3 最接近：低音走 F – 降 A – 降 E – 降 B（每两小节换），鼓真的退后了（大鼓只在第 1 拍），2–6 kHz 13%。
# 原因：每段 context_adherence 都写了 high，文档说 high =「和前后的段保持一致」，模型就让每段都一样。
# 第二次（e1b / e2b / e3b）照文档的写法：段落的不同写进每段自己的 positive / negative styles，高潮、变奏、铺垫再来
# 三段 context_adherence 改成 medium；e1、e2 写死低音跟着和弦走（和 e3 自己走出来的那一组一样）。
# 代价：铺垫和变奏里贝斯会退出去，档位 1（鼓 + 贝斯）在这 16 小节里只剩很轻的鼓。
DROPPED.update({"forge_e1": "没起伏、低音一直是 F", "forge_e2": "没起伏、低音一直是 F", "forge_e3": "没起伏"})
CHORDS = "the bass follows the chords, two bars each: F minor, A flat major, E flat major, B flat major"
BUILD = (["building section: lighter arrangement, filtered drums, the lead hook with pitch slides on top, "
          "a rising riser and a snare roll toward the end"], ["full drop", "heavy bass"])
SYN2_SECTIONS = [
    (8, "[Build]", *BUILD, "high"),
    (16, "[Drop]", ["the drop: full energy, the morphing talking bass enters and leads, wide synths, a big impact on "
                    "the first beat"], ["sparse", "filtered", "build-up", "quiet"], "medium"),
    (8, "[Switch-up]", ["switch-up section: lighter, the bass mostly drops out, the lead and pitch-bend fills carry it, "
                        "filtered drums, then a riser"], ["full drop", "heavy bass", "silence"], "medium"),
    (8, "[Build again]", BUILD[0] + ["no ending, no fade"], BUILD[1], "medium"),
]
for k in ("e1", "e2", "e3"):
    d = DIRECTIONS[k]
    DIRECTIONS[k + "b"] = {**d, "name": d["name"] + "b", "sections": SYN2_SECTIONS,
                           "pos": d["pos"] + ([] if k == "e3" else [CHORDS])}

LOOP_BARS = 32
G.BATCH = {"batch": 17}
W = BP.RAW / "music"
DATA = BP.DATA


def plan(d: dict) -> dict:
    """段落可以是 (小节数, 说明) 或 (小节数, 说明, 这一段多加的风格, 这一段多加的不要, context_adherence)"""
    out = []
    for sec in d.get("sections", SECTIONS):
        n, text, pos, neg, adh = (*sec, [], [], "high") if len(sec) == 2 else sec
        out.append({"text": text, "duration_ms": G.bars(n),
                    "positive_styles": d["pos"] + d.get("common", COMMON_POS) + pos,
                    "negative_styles": d.get("neg_base", COMMON_NEG) + d["neg"] + neg, "context_adherence": adh})
    return {"chunks": out}


def keys(argv: list) -> list:
    return [k for k in (argv or sorted(k for k in DIRECTIONS if DIRECTIONS[k]["name"] not in DROPPED))]


def gen(ks: list) -> None:
    for k in ks:
        p = plan(DIRECTIONS[k])
        for c in p["chunks"]:
            assert len(c["text"]) <= 200, c["text"]
        G.gen_music(DIRECTIONS[k]["name"], p)


def wav(name: str):
    w = W / f"{name}.wav"
    if not w.exists():
        ff.to_wav(W / f"{name}.mp3", w)
    return w


# Krumhansl-Kessler 调性轮廓
KK_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NAMES = "C C# D D# E F F# G G# A A# B".split()


def chroma(seg: np.ndarray) -> np.ndarray:
    S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
    f = np.fft.rfftfreq(len(seg), 1 / SR)
    band = (f > 60) & (f < 5000)
    ch = np.zeros(12)
    np.add.at(ch, (np.round(12 * np.log2(f[band] / 440) + 9).astype(int)) % 12, S[band])
    return ch


def key_of(ch: np.ndarray) -> tuple[str, float]:
    best = ("", -2.0)
    for i in range(12):
        for prof, mode in ((KK_MAJ, "大调"), (KK_MIN, "小调")):
            r = float(np.corrcoef(np.roll(prof, i), ch)[0, 1])
            if r > best[1]:
                best = (f"{NAMES[i]} {mode}", r)
    return best


def flat_tonal(seg: np.ndarray) -> tuple[float, float, int]:
    S = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    f = np.fft.rfftfreq(len(seg), 1 / SR)
    band = (f > 60) & (f < 5000)
    fl = np.exp(np.mean(np.log(S[band] ** 2 + 1e-12))) / np.mean(S[band] ** 2)
    ch = chroma(seg)
    return float(fl), float(ch.max() / ch.sum()), int(np.argmax(ch))


def prof(ks: list) -> None:
    from scipy.signal import butter, sosfilt
    bar, s0 = BP.bar_len(), P.MP3_DELAY
    for k in ks:
        name = DIRECTIONS[k]["name"]
        w = wav(name)
        y = ff.read(w)[0].mean(axis=1)
        b = beat.analyze(w)
        nb = int((len(y) - s0) // bar)
        snare = sosfilt(butter(4, [180, 2500], "bandpass", fs=SR, output="sos"), y)
        hat = sosfilt(butter(4, 7000, "highpass", fs=SR, output="sos"), y)
        kick = sosfilt(butter(4, 100, "lowpass", fs=SR, output="sos"), y)

        def grid(x, a, c):
            n16 = bar // 16
            Q = np.zeros(16)
            for j in range(a, c):
                S = s0 + j * bar
                for i in range(16):
                    Q[i] += np.sqrt(np.mean(x[S + i * n16: S + (i + 1) * n16] ** 2))
            Q /= Q.max()
            return "".join(" " if v < 0.55 else ("+" if v < 0.8 else "#") for v in Q)

        body = y[s0: s0 + nb * bar]
        kname, kr = key_of(sum(chroma(body[t: t + 2 * SR]) for t in range(0, len(body) - 2 * SR, SR)))
        # 频段占比
        S = np.abs(np.fft.rfft(body)) ** 2
        f = np.fft.rfftfreq(len(body), 1 / SR)
        bands = [(0, 150), (150, 600), (600, 2000), (2000, 6000), (6000, 22050)]
        tot = S.sum()
        share = [round(100 * S[(f >= a) & (f < c)].sum() / tot) for a, c in bands]
        out = {"name": name, "len_s": round(len(y) / SR, 2), "bars": nb, "bpm": b["bpm"], "stable": b["stable"],
               "first_beat_ms": b["first_beat_ms"], "jitter_ms": b["jitter_ms"], "key": kname, "key_r": round(kr, 2),
               "bands_pct": share, "per4": []}
        print(f"{DIRECTIONS[k]['title']}  长 {out['len_s']} 秒 {nb} 小节 | {b['bpm']} BPM {'稳' if b['stable'] else '不稳'} "
              f"第一拍 {b['first_beat_ms']} | 调 {kname}（{kr:.2f}）| 频段 <150 / 150-600 / 600-2k / 2-6k / >6k = {share}%")
        for a in range(0, nb, 4):
            c = min(a + 4, nb)
            seg = y[s0 + a * bar: s0 + c * bar]
            r = [flat_tonal(seg[t: t + 2 * SR]) for t in range(0, max(len(seg) - 2 * SR, 1), SR)]
            fl = float(np.median([x[0] for x in r]))
            tp = float(np.median([x[1] for x in r]))
            ks_ = [x[2] for x in r]
            top = NAMES[max(set(ks_), key=ks_.count)]
            lv = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)
            g = (grid(kick, a, c), grid(snare, a, c), grid(hat, a, c))
            out["per4"].append({"bars": [a + 1, c], "level_db": round(lv, 1), "flatness": round(fl, 3),
                                "tonal": round(tp, 2), "top": top, "kick": g[0], "snare": g[1], "hat": g[2]})
            print(f"  小节 {a + 1:2d}-{c:2d} 电平 {lv:5.1f} 平坦度 {fl:.3f} 调性 {tp:.2f} 最强 {top:2s} | "
                  f"大鼓 [{g[0]}] 军鼓 [{g[1]}] 踩镲 [{g[2]}]")
        BP.save(f"prof_{name}.json", out)


def bar_feats(y: np.ndarray, j: int) -> tuple[np.ndarray, np.ndarray]:
    """第 j 小节（0 起）的节奏包络（64 格）和音名分布"""
    bar, s0 = BP.bar_len(), P.MP3_DELAY
    seg = y[s0 + j * bar: s0 + (j + 1) * bar]
    n = bar // 64
    env = np.array([np.sqrt(np.mean(seg[i * n:(i + 1) * n] ** 2)) for i in range(64)])
    env = np.diff(env, prepend=env[0]).clip(0)
    ch = chroma(seg)
    return env, ch / (np.linalg.norm(ch) + 1e-12)


def pick(ks: list) -> None:
    bar, s0 = BP.bar_len(), P.MP3_DELAY
    for k in ks:
        d = DIRECTIONS[k]
        name = d["name"]
        mix = ff.read(wav(name))[0]
        y = mix.mean(axis=1)
        nb = int((len(y) - s0) // bar)
        rms = np.array([np.sqrt(np.mean(y[s0 + j * bar: s0 + (j + 1) * bar] ** 2)) for j in range(nb)])
        ref = float(np.median(rms))
        rows = []
        for st in range(0, nb - LOOP_BARS):  # st = 循环第一小节（0 起），st + 32 = 循环后原曲接的那一小节
            e1, c1 = bar_feats(y, st)
            e2, c2 = bar_feats(y, st + LOOP_BARS)
            rr = float(np.corrcoef(e1, e2)[0, 1])
            hc = float(np.dot(c1, c2))
            full = float(rms[st: st + LOOP_BARS].min() / ref)
            rows.append({"first_bar": st + 1, "rhythm": round(rr, 2), "harmony": round(hc, 2),
                         "phrase": st % 4 == 0, "min_bar_level": round(full, 2)})
        # 循环里每一小节都要接近全力（A + EDM 最后 8 小节小了 3–4 dB，不能切进去）；没有的话放宽
        ok = [r for r in rows if r["min_bar_level"] > 0.8] or [r for r in rows if r["min_bar_level"] > 0.5] or rows
        best = max(ok, key=lambda r: r["rhythm"] + r["harmony"] + (0.15 if r["phrase"] else 0))
        print(d["title"], "各小节电平（相对中位）", [round(v / ref, 2) for v in rms])
        for r in rows:
            print("   ", r, "<= 选这个" if r is best else "")
        st = best["first_bar"] - 1
        L = LOOP_BARS * bar
        body = mix[s0 + st * bar: s0 + st * bar + L]
        nf = int(P.SEAM_FADE_MS / 1000 * SR)
        body = P.fade(body, 8, nf)
        tmp = P.WORK / "b2" / "music" / f"_{name}.wav"
        ff.write(tmp, body, SR)
        g, before = P.gain_to_lufs(tmp)
        tmp.unlink(missing_ok=True)
        body = P.apply_gain(body, g)
        info = P.export(body, f"{name}_loop", "b2/music")  # 只进试听页，不进 public
        bt = beat.analyze(P.WORK / "b2" / "music" / f"{name}_loop.wav")
        seam = P.seam_metrics(body)
        prev = np.concatenate([body[-4 * bar:], body[: 4 * bar]])
        prev = P.fade(prev, int(0.02 * SR), int(0.3 * SR))
        sp = P.export(prev, f"{name}_loop_seam_preview", "b2/music")
        sp["seam_at_s"] = round(4 * bar / SR, 3)
        out = {"name": name, "title": d["title"], "pick": best, "candidates": rows, "gain_db": round(g, 2),
               "loudness_before": before, "loudness": ff.loudness(P.WORK / "b2" / "music" / f"{name}_loop.wav"),
               "beat": bt, "seam": seam, "files": info, "seam_preview": sp,
               "credits": BP.ledger_cost().get("b2_" + name, 0)}
        BP.save(f"pick_{name}.json", out)
        print("  循环：第", best["first_bar"], "到", best["first_bar"] + LOOP_BARS - 1, "小节 | 增益", round(g, 2), "| 节拍",
              bt["bpm"], "第一拍", bt["first_beat_ms"], "稳" if bt["stable"] else "不稳", "| 接缝", json.dumps(seam, ensure_ascii=False))


def boss(ks: list) -> None:
    """照代码：BOSS 出场那一刻 music.stop(0.4) + music.start('music_boss_mk2')，同时 sfx_boss_intro（清单音量 × 0.9）。
    两首都按清单音量 0.7；BOSS 曲从头起。关卡曲放最后 8 小节，在第 8 小节结束时换。"""
    import b2_defs as D
    bar = BP.bar_len()
    Wm = P.WORK / "b2" / "music"
    mk2 = ff.read(Wm / "boss_mk2_loop.wav")[0]
    intro = None
    for f in sorted((P.WORK / "b2" / "sfx").glob("boss_intro*.wav")):
        intro = ff.read(f)[0]
        break
    for k in ks:
        name = DIRECTIONS[k]["name"]
        lv = ff.read(Wm / f"{name}_loop.wav")[0]
        fade_n = int(0.4 * SR)
        t = 8 * bar
        out = np.zeros((t + 8 * bar + SR, 2))
        a = np.concatenate([lv[-8 * bar:], lv[:fade_n]]) * 0.7
        a[t:] *= np.linspace(1, 0, fade_n)[:, None]
        out[: len(a)] += a
        out[t: t + 8 * bar + SR] += mk2[: 8 * bar + SR] * 0.7
        out[-SR:] *= np.linspace(1, 0, SR)[:, None]
        if intro is not None:
            v = D.SFX_VOLUME.get("sfx_boss_intro", 1.0) * 0.9
            seg = intro[: len(out) - t]
            out[t: t + len(seg)] += (seg if seg.shape[1] == 2 else np.repeat(seg, 2, axis=1)) * v
        pk = float(np.abs(out).max())
        if pk > 10 ** (-1 / 20):
            out *= 10 ** (-1 / 20) / pk
        info = P.export(out, f"{name}_to_boss_preview", "b2/music")
        print(DIRECTIONS[k]["title"], "接 BOSS 试听", info["duration_s"], "秒，换曲在", round(t / SR, 2), "秒",
              "（叠了 sfx_boss_intro）" if intro is not None else "（没找到 sfx_boss_intro）")


# ---------------------------------------------------------------- 定稿
# 2026-11-30 Jacky 听完第三轮挑了 E2（complextro / 电子浩室）。循环照 pick 挑的：原曲第 5–36 小节
# （循环后接的第 37 小节和第 5 小节：节奏 0.97 / 和声 0.99）。游戏里的文件名前缀 forge → 编号 music_forge。
FINAL = {"prefix": "forge", "src": "forge_e2", "first_bar": 5, "bars": LOOP_BARS}


def cut_final(_=None) -> None:
    """截出 forge_e2_cut.wav（要用的 32 小节前后各多一小节）和送去分轨的 _cut.mp3：分轨按时长收费"""
    import subprocess
    bar = BP.bar_len()
    src, first, n = FINAL["src"], FINAL["first_bar"], FINAL["bars"]
    y, _ = ff.read(wav(src))
    a = P.MP3_DELAY + (first - 2) * bar
    seg = y[a: a + (n + 2) * bar]
    assert len(seg) == (n + 2) * bar, src
    out = W / f"{src}_cut.wav"
    ff.write(out, seg, SR)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-c:a", "libmp3lame", "-b:a", "320k",
                    str(out.with_suffix(".mp3"))], check=True)
    print(src, "截了第", first - 1, "到", first + n, "小节，", round(len(seg) / SR, 2), "秒")


def stems_final(_=None) -> None:
    G.gen_stems(f"{FINAL['src']}_cut")


def loop_final(_=None) -> None:
    bar = BP.bar_len()
    out = BP.make_loop(f"{FINAL['src']}_cut", FINAL["prefix"], FINAL["bars"], True, start=bar)
    out["title"] = "第二关锻造室 · E2 complextro"
    out["section"] = {"source": FINAL["src"], "first_bar": FINAL["first_bar"], "bars": FINAL["bars"]}
    cost = BP.ledger_cost()
    out["credits"] = {"music": cost.get("b2_" + FINAL["src"], 0), "stems": cost.get(f"b2_stems_{FINAL['src']}_cut", 0)}
    BP.save(f"loop_{FINAL['prefix']}.json", out)


# ---------------------------------------------------------------- 用分轨排出起伏
# 2026-11-30 Jacky：「用分轨把起伏排出来」。生成时三种写法都没让模型做出铺垫 / 高潮 / 变奏（每小节电平只差 1–3 dB），
# 而且这首 32 小节其实是同一个 2 小节的型一直重复（「其余」每隔 2 / 4 / 8 / 16 小节的音名相似度都是 0.98–0.99），没有自己的乐句段落，
# 所以起伏按 8 小节的网格自己排，把排法直接烧进三条分轨（整曲 = 三条相加），游戏的档位分层照旧。
#   1–12  高潮 A：原样。
#   13–16 落下来：底鼓拿掉（鼓走 250 Hz 高通，只剩拍手和镲），贝斯只留 150 Hz 以下、小 6 dB，主奏照旧。
#   17–20 往回推：底鼓回来，贝斯还是只留低的那一点。
#   21–24 冲上去：三条一起高通从 30 Hz 扫到 700 Hz（越来越薄、越来越紧），电平往上抬 2 dB；第 24 小节最后一拍全静（憋一下）。
#   25–32 高潮 B：原样，第 25 小节第一拍贝斯整个砸回来。
#   循环接缝（32 → 1）在两段高潮中间，原样不动，所以接缝和排之前一样。
# 滤波都用零相位（sosfiltfilt），不同版本之间按小节线交叉淡化 25 ms，扫频用一组不同截止频率的版本按时间插值，不会咔哒。
# 不重新拉响度：高潮和排之前一样响，整首的平均响度会低一点（落下来那几段本来就该小）。
ARR = {"drop_a": (1, 12), "down": (13, 16), "push": (17, 20), "rise": (21, 24), "drop_b": (25, 32),
       "drums_hp_hz": 250, "bass_lp_hz": 150, "bass_down_db": -6, "sweep_hz": (30, 700), "rise_db": 2.0, "xfade_ms": 25}


def arrange(_=None) -> None:
    import shutil
    from scipy.signal import butter, sosfiltfilt
    bar, beatn = BP.bar_len(), BP.bar_len() // 4
    Wm = P.WORK / "b2" / "music"
    names = ("drums", "bass", "other")
    # 排之前的原样留一份（重跑时从它起，不会排两遍）；试听页对照用
    for k in names:
        flat = Wm / f"forge_{k}_flat_loop.wav"
        if not flat.exists():
            shutil.copyfile(Wm / f"forge_{k}_loop.wav", flat)
    st = {k: ff.read(Wm / f"forge_{k}_flat_loop.wav")[0] for k in names}
    L = len(st["drums"])
    assert L == LOOP_BARS * bar
    if not (Wm / "forge_flat_loop.wav").exists():
        P.export(sum(st.values()), "forge_flat_loop", "b2/music")
    t = np.arange(L)
    b0 = lambda n: (n - 1) * bar  # noqa: E731  第 n 小节开头的采样

    def hp(y, hz):
        return sosfiltfilt(butter(4, hz, "highpass", fs=SR, output="sos"), y, axis=0)

    def lp(y, hz):
        return sosfiltfilt(butter(4, hz, "lowpass", fs=SR, output="sos"), y, axis=0)

    xf = int(ARR["xfade_ms"] / 1000 * SR)

    def gate(a, b):
        """[a, b) 之间是 1、两头 25 ms 斜坡的包络"""
        g = np.zeros(L)
        g[a:b] = 1
        if a > 0:
            g[a - xf // 2: a + xf // 2] = np.linspace(0, 1, xf)
        if b < L:
            g[b - xf // 2: b + xf // 2] = np.linspace(1, 0, xf)
        return g[:, None]

    full_1 = gate(0, b0(13))
    down = gate(b0(13), b0(17))
    push = gate(b0(17), b0(21))
    rise = gate(b0(21), b0(25))
    full_2 = gate(b0(25), L)
    # 扫频：21–24 小节截止频率按指数从 30 走到 700，用 16 个版本插值；电平从 0 抬到 +2 dB
    f0, f1 = ARR["sweep_hz"]
    cut = np.full(L, float(f0))
    r = slice(b0(21), b0(25))
    u = (t[r] - b0(21)) / (4 * bar)
    cut[r] = f0 * (f1 / f0) ** u
    lift = np.ones(L)
    lift[r] = 10 ** (ARR["rise_db"] * u / 20)
    bank_hz = f0 * (f1 / f0) ** np.linspace(0, 1, 16)

    def swept(y):
        bank = [hp(y, hz) for hz in bank_hz]
        pos = np.clip(np.log(cut / f0) / np.log(f1 / f0) * 15, 0, 15)
        i = np.minimum(pos.astype(int), 14)
        w = (pos - i)[:, None]
        out = np.zeros_like(y)
        for j in range(15):
            m = i == j
            out[m] = bank[j][m] * (1 - w[m]) + bank[j + 1][m] * w[m]
        return out * lift[:, None]

    # 第 24 小节最后一拍全静：前面 10 ms 淡出，第 25 小节第一拍 1 ms 就回来（保住砸下去那一下）
    gap = np.ones(L)
    g0, g1 = b0(25) - beatn, b0(25)
    fo, fi = int(0.010 * SR), int(0.001 * SR)
    gap[g0 - fo: g0] = np.linspace(1, 0, fo)
    gap[g0: g1] = 0
    gap[g1: g1 + fi] = np.linspace(0, 1, fi)
    gap = gap[:, None]

    d, b, o = st["drums"], st["bass"], st["other"]
    bass_low = lp(b, ARR["bass_lp_hz"]) * 10 ** (ARR["bass_down_db"] / 20)
    out = {
        "drums": d * (full_1 + push + full_2) + hp(d, ARR["drums_hp_hz"]) * down + swept(d) * rise,
        "bass": b * (full_1 + full_2) + bass_low * (down + push) + swept(bass_low) * rise,
        "other": o * (full_1 + down + push + full_2) + swept(o) * rise,
    }
    out = {k: v * gap for k, v in out.items()}
    mix = out["drums"] + out["bass"] + out["other"]
    pk = float(np.abs(mix).max())
    assert pk < 10 ** (-1 / 20), f"峰值 {pk}"
    nf = int(P.SEAM_FADE_MS / 1000 * SR)
    parts = {"forge": mix, **{f"forge_{k}": v for k, v in out.items()}}
    parts = {k: P.fade(v, 8, nf) for k, v in parts.items()}
    info = {}
    for k, v in parts.items():
        info[k] = P.export(v, k + "_loop", "b2/music", to_public="music/" + k)
        info[k]["loudness"] = ff.loudness(Wm / f"{k}_loop.wav")
        for ext in ("ogg", "m4a"):
            info[k]["decoded_" + ext] = P.decoded_check(v, el.REVIEW / "b2" / "music" / f"{k}_loop.{ext}")
    # 量：每小节各频段电平、接缝、节拍
    bands = [(20, 100), (100, 400), (400, 2000), (2000, 8000)]
    m1 = parts["forge"].mean(axis=1)
    from scipy.signal import sosfilt
    per_bar = {}
    for lo_, hi_ in bands:
        x = sosfilt(butter(4, [lo_, hi_], "bandpass", fs=SR, output="sos"), m1)
        v = [20 * np.log10(np.sqrt(np.mean(x[j * bar:(j + 1) * bar] ** 2)) + 1e-12) for j in range(LOOP_BARS)]
        per_bar[f"{lo_}-{hi_}"] = [round(a - max(v), 1) for a in v]
    per_bar["all"] = [round(20 * np.log10(np.sqrt(np.mean(m1[j * bar:(j + 1) * bar] ** 2)) + 1e-12), 1)
                      for j in range(LOOP_BARS)]
    seam = P.seam_metrics(parts["forge"])
    bt = beat.analyze(Wm / "forge_loop.wav")
    prev = np.concatenate([parts["forge"][-4 * bar:], parts["forge"][: 4 * bar]])
    sp = P.export(P.fade(prev, int(0.02 * SR), int(0.3 * SR)), "forge_loop_seam_preview", "b2/music")
    sp["seam_at_s"] = round(4 * bar / SR, 3)
    # 落下来 → 冲上去 → 砸回来 那一段单独给试听页（第 9–28 小节）
    seg = parts["forge"][b0(9): b0(29)]
    P.export(P.fade(seg, int(0.02 * SR), int(0.3 * SR)), "forge_wave_preview", "b2/music")
    lp_json = json.loads((DATA / "loop_forge.json").read_text(encoding="utf-8"))
    lp_json.update({"arrangement": ARR, "arranged_files": info, "per_bar_db": per_bar, "seam": seam, "beat": bt,
                    "seam_preview": sp})
    for k in parts:  # 档位试听台、清单读的 files 也换成排过的
        lp_json["files"][k].update({kk: info[k][kk] for kk in ("loudness", "bytes", "decoded_ogg", "decoded_m4a")})
        lp_json["files"][k]["level_vs_mix_db"] = round(
            P.db(np.sqrt(np.mean(parts[k] ** 2))) - P.db(np.sqrt(np.mean(parts["forge"] ** 2))), 1)
    BP.save("loop_forge.json", lp_json)
    print("峰值", round(20 * np.log10(pk), 2), "dBFS | 整首响度", info["forge"]["loudness"])
    for k, v in per_bar.items():
        print(f"  {k:10s}", " ".join(f"{x:5.1f}" for x in v))
    print("接缝", json.dumps(seam, ensure_ascii=False))
    print("节拍", bt["bpm"], "稳" if bt["stable"] else "不稳", bt["first_beat_ms"], bt["jitter_ms"])
    print("各条", {k: (info[k]["loudness"]["lufs"], lp_json["files"][k]["level_vs_mix_db"]) for k in parts})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd, *rest = sys.argv[1:]
    {"gen": gen, "prof": prof, "pick": pick, "boss": boss,
     "cut": cut_final, "stems": stems_final, "loop": loop_final, "arrange": arrange}[cmd](keys(rest))
    print("账本合计", el.ledger_total())
