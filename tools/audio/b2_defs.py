"""第二批（量产）的清单：旁白、音效、音乐。编号以 src/data/audio.ts 和 GameScene 里实际调用的为准。

Jacky 2026-11-10 定的方向：
- 旁白 eleven_v4 + Adam；
- 挥砍 / 受击 / 小怪击杀：第一批的两个取向都留着，新变体沿用这两种取向；
- 升档：取向 1（引擎拉转速 + 入挡）；过热爆炸：取向 2（脆裂 + 火焰 + 泄压，不要炸药感）；
- 音乐：B = 主战斗，A = BOSS；分轨分层。
"""
from __future__ import annotations

VOICE = {"key": "adam", "voice_id": "pNInz6obpgDQGcFmaJgB", "name": "Adam"}
VO_MODEL = "eleven_v4"
VO_SETTINGS = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.6, "use_speaker_boost": True}

# round1 = 第一批已经出过、Jacky 听过的（直接沿用原始文件）
VO = [
    {"key": "combo_10", "id": "vo_combo_10", "show": "10 Combo!",
     "text": "[hyped arena sports announcer, shouting] TEN COMBO!"},
    {"key": "combo_25", "id": "vo_combo_25", "show": "25 Combo!",
     "text": "[hyped arena sports announcer, shouting] TWENTY-FIVE COMBO!"},
    {"key": "combo_50", "id": "vo_combo_50", "show": "50 Combo!", "round1": "adam_combo_50",
     "text": "[hyped arena sports announcer, shouting] FIFTY COMBO!"},
    {"key": "combo_100", "id": "vo_combo_100", "show": "100 Combo!",
     "text": "[hyped arena sports announcer, screaming with excitement] ONE HUNDRED COMBO!"},
    {"key": "shift_up", "id": "vo_shift_up", "show": "Shift Up!",
     "text": "[hyped arena sports announcer, shouting] SHIFT UP!"},
    {"key": "top_gear", "id": "vo_top_gear", "show": "Top Gear!", "round1": "adam_top_gear",
     "text": "[hyped arena sports announcer, shouting] TOP GEAR!"},
    {"key": "overheat", "id": "vo_overheat", "show": "Overheat!", "round1": "adam_overheat",
     "text": "[hyped arena sports announcer, shouting in alarm] OVERHEAT!"},
    {"key": "cooling", "id": "vo_cooling", "show": "Cooling Down…",
     "text": "[arena sports announcer, relieved, easing off] Cooling down..."},
    {"key": "level_up", "id": "vo_level_up", "show": "Level Up!",
     "text": "[hyped arena sports announcer, shouting] LEVEL UP!"},
    {"key": "boss_incoming", "id": "vo_boss_incoming", "show": "Boss Incoming!",
     "text": "[arena sports announcer, dramatic warning, shouting] BOSS INCOMING!"},
    {"key": "victory", "id": "vo_victory", "show": "Victory!",
     "text": "[arena sports announcer, triumphant, shouting] VICTORY!"},
    {"key": "knight_down", "id": "vo_knight_down", "show": "Knight Down…",
     # 第一版写成 "[... shocked and somber] Knight down..."，语音识别听出来念了两遍（"Night down night down"），重出；
     # 换了几种写法，下面这句是语音识别确认只念一遍的
     "text": "[arena sports announcer, grave, falling tone] Knight down!"},
]

SFX_MODEL = "eleven_text_to_sound_v3"
LOOP_MODEL = "eleven_text_to_sound_v2"  # 规范：v3 不支持循环

ONE = "Close, dry, one-shot game sound effect, no reverb tail, no voice."

# group 只用于试听页分组；round1 = 沿用第一批的原始文件
SFX = [
    # ---- 挥砍：1 单斩 / 2 横扫 / 3 连斩 / 4 突刺，每种两个取向（利落钢刃 / 动力装甲重剑）
    {"file": "slash_1_1", "id": "sfx_slash_1", "group": "挥砍", "what": "单斩 · 利落钢刃", "seconds": 0.6,
     "text": "A single quick diagonal sword cut: a short, sharp steel blade whoosh through the air with a faint metallic shing at the end. " + ONE},
    {"file": "slash_1_2", "id": "sfx_slash_1", "group": "挥砍", "what": "单斩 · 动力装甲重剑", "seconds": 0.6,
     "text": "A single heavy power-armor sword chop: a short thick whoosh with a tiny burst of steam behind it, weighty, ending abruptly. " + ONE},
    {"file": "slash_2_1", "id": "sfx_slash_2", "group": "挥砍", "what": "横扫 · 利落钢刃", "round1": True},
    {"file": "slash_2_2", "id": "sfx_slash_2", "group": "挥砍", "what": "横扫 · 动力装甲重剑", "round1": True},
    {"file": "slash_3_1", "id": "sfx_slash_3", "group": "挥砍", "what": "连斩 · 利落钢刃", "seconds": 0.5,
     "text": "A very fast light sword slash, one swing of a rapid combo: a short high-pitched blade whip through the air, crisp and airy. " + ONE},
    {"file": "slash_3_2", "id": "sfx_slash_3", "group": "挥砍", "what": "连斩 · 动力装甲重剑", "seconds": 0.5,
     "text": "A fast backhand power-armor sword slash from a rapid combo: a short snappy thick whoosh with a quick puff of steam, tight. " + ONE},
    {"file": "slash_4_1", "id": "sfx_slash_4", "group": "挥砍", "what": "突刺 · 利落钢刃", "seconds": 0.7,
     "text": "A powerful forward sword thrust: a sudden sharp piercing whoosh, like a lance stabbing through the air at high speed, with a hard metallic ring. " + ONE},
    {"file": "slash_4_2", "id": "sfx_slash_4", "group": "挥砍", "what": "突刺 · 动力装甲重剑", "seconds": 0.8,
     "text": "A piston-driven power-armor lunge: a mechanical piston snap launching a blade forward with a piercing air-ripping whoosh and a brief jet of steam. " + ONE},

    # ---- 受击：4 个变体
    {"file": "hit_1", "id": "sfx_hit", "group": "受击", "what": "又脆又亮的一声", "round1": True},
    {"file": "hit_2", "id": "sfx_hit", "group": "受击", "what": "砍在空心铁壳上", "round1": True},
    {"file": "hit_3", "id": "sfx_hit", "group": "受击", "what": "薄钢板，更尖", "seconds": 0.7,
     "text": "A crisp, bright sword hit on a thin steel plate: one very short high-pitched tink-clank with a tiny ringing spark, tight and dry. One-shot game impact sound, no reverb, no voice."},
    {"file": "hit_4", "id": "sfx_hit", "group": "受击", "what": "空心黄铜壳，带一点回响", "seconds": 0.7,
     "text": "A sword striking a small hollow brass robot casing: one short punchy clonk with a metallic ring and a tiny rattle, tight and dry. One-shot game impact sound, no reverb, no voice."},

    # ---- 击杀
    {"file": "kill_small_1", "id": "sfx_kill_small", "group": "击杀", "what": "小怪 · 发条老鼠被砸碎", "round1": True},
    {"file": "kill_small_2", "id": "sfx_kill_small", "group": "击杀", "what": "小怪 · 压扁 + 蒸汽 + 小齿轮", "round1": True},
    {"file": "kill_small_3", "id": "sfx_kill_small", "group": "击杀", "what": "小怪 · 机械蝙蝠被劈开", "seconds": 1.2,
     # 第一版开头有 100 ms 弱音，重音来得晚；重出时要求一上来就是最响的那一下（下面两条同理）
     "text": "A tiny mechanical bat being smashed: it starts instantly with a loud sharp metal snap, then thin wing plates crumpling and a spring twanging loose. Crisp, dry, satisfying one-shot game sound, no lead-in, no voice."},
    {"file": "kill_big_1", "id": "sfx_kill_big", "group": "击杀", "what": "大怪 · 装甲兽散架", "seconds": 2.0,
     "text": "A large armored mechanical beast breaking apart: a heavy metal crunch, thick plates buckling, big gears grinding to a halt and collapsing with a deep thud and a burst of steam. Weighty, satisfying, dry, one-shot game sound, no voice."},
    {"file": "kill_big_2", "id": "sfx_kill_big", "group": "击杀", "what": "大怪 · 锅炉爆开、重件砸地", "seconds": 2.0,
     "text": "A big iron war machine collapsing: a deep boomy metal impact, a boiler bursting with a rush of steam, heavy parts crashing onto stone. Weighty and satisfying one-shot game sound, no voice."},

    # ---- 能量、升级
    {"file": "orb", "id": "sfx_orb", "group": "能量与升级", "what": "能量拾取（一个音，代码逐次升调）", "seconds": 0.5,
     # 第一版在主音前面多了一个弱的装饰音（主音在 75 ms 处），连续拾取时听起来是两个音；重出时强调只有一个音、立刻起
     "text": "A video game collect sound made of exactly one note: a single clean, bright, glassy synth chime that starts instantly at full volume and decays quickly. No grace note, no lead-in, no second note, dry, no voice."},
    {"file": "levelup", "id": "sfx_levelup", "group": "能量与升级", "what": "能量满、升级弹出", "seconds": 1.8,
     "text": "A triumphant power-up sting: a quick rising mechanical charge-up whir into a bright brass-and-bell chord burst with sparkling energy. Short, uplifting video game level-up sound, no voice."},

    # ---- 换挡
    {"file": "upshift_1", "id": "sfx_upshift", "group": "换挡与热量", "what": "升档 · 引擎拉转速，硬朗入挡", "round1": True},
    {"file": "upshift_2", "id": "sfx_upshift", "group": "换挡与热量", "what": "升档 · 同一取向的第二个变体", "seconds": 1.6,
     "text": "An engine revving up hard and then a gear slamming into place: a rising engine rev for about one second followed by a heavy metallic clunk as the gear engages. Punchy and powerful, dry, one-shot game sound effect, no voice."},
    {"file": "downshift_1", "id": "sfx_downshift", "group": "换挡与热量", "what": "降档 · 泄压 + 咔哒", "seconds": 1.0,
     "text": "A power-armor engine shifting down a gear: a quick pressure release hiss as the engine pitch drops, ending in a solid metallic click. Tight, dry, one-shot game sound effect, no voice."},
    {"file": "downshift_2", "id": "sfx_downshift", "group": "换挡与热量", "what": "降档 · 阀门喷汽 + 棘轮", "seconds": 1.0,
     "text": "A short burst of steam venting from a valve followed by a gear ratchet click, engine tone dropping lower. Tight, dry, one-shot game sound effect, no voice."},
    {"file": "heat_warning", "id": "sfx_heat_warning", "group": "换挡与热量", "what": "过热警报（一次性，代码在热量到 85% 时放一下）", "seconds": 1.4,
     "text": "An urgent overheating alarm: three fast harsh two-tone warning beeps from a steam-powered machine with a pressure gauge rattling, alarming and clear. Short one-shot game warning sound, no voice."},
    {"file": "overheat_boom_1", "id": "sfx_overheat_boom", "group": "换挡与热量", "what": "过热爆炸 · 同一取向的新变体（装甲开裂、喷火、泄压）", "seconds": 3.0,
     "text": "An overheated steam-powered armor bursting open: it starts instantly with a loud sharp metallic crack as plating splits, then a roaring whoosh of flame and a long blast of scalding steam venting out with hot metal pinging. Fiery and hissing, not a bomb blast. Big, satisfying one-shot game sound, no lead-in, no voice."},
    {"file": "overheat_boom_2", "id": "sfx_overheat_boom", "group": "换挡与热量", "what": "过热爆炸 · Jacky 选的那个", "round1": True},

    # ---- 循环音（v2 + loop）
    {"file": "engine_loop", "id": "sfx_engine_loop", "group": "循环音", "what": "引擎持续声（代码按档位调音高）", "seconds": 4.0, "loop": True,
     "text": "A steady steam-powered armor engine running at constant speed: a smooth mechanical hum with rhythmic piston chugging and a faint turbine whine, constant pitch and intensity, no changes."},
    {"file": "cooldown", "id": "sfx_cooldown", "group": "循环音", "what": "锁档冷却的嘶嘶声", "seconds": 3.0, "loop": True,
     "text": "Hot metal cooling down: a steady hiss of steam venting from pipes with faint ticking and crackling of cooling metal, constant intensity."},

    # 2026-11-24 主线新增：骑士站在绿色腐蚀液里的循环音。不能像上面的冷却声（蒸汽嘶嘶），玩家要能分辨。
    # 循环模式（v2）出的 2 秒候选包络不稳，最后用 v3 出 4 秒连续声、截最平稳的 1.8 秒自己做交叉淡化循环，
    # 成品是 raw/audio/b2/sfx/acid_sizzle.loop.wav；过程和对比数据见 tools/audio/acid_takes.py。
    {"file": "acid_sizzle", "id": "sfx_acid_sizzle", "group": "循环音", "what": "站在腐蚀液里：冒泡 + 滋滋 + 细碎的噼啪",
     "seconds": 1.8, "loop": True, "model": "eleven_text_to_sound_v3",
     "text": "Close-up of strong acid eating into metal, heard continuously with no pauses: thick wet bubbling and "
             "gurgling, dense fizzing foam and rapid tiny crackling pops, like a pot at a rolling boil mixed with soda "
             "fizz. Steady and even from start to finish, no build-up, no fade, no steam or air hiss, no voice."},

    # ---- 骑士受伤
    {"file": "player_hurt_1", "id": "sfx_player_hurt", "group": "骑士受伤", "what": "厚甲被砸 + 警示啾声", "seconds": 0.8,
     "text": "A heavily armored knight getting hit: a dull heavy thud on thick armor plating with a short rattling clank and a brief electrical warning chirp. Short, dry, one-shot game damage sound, no voice."},
    {"file": "player_hurt_2", "id": "sfx_player_hurt", "group": "骑士受伤", "what": "钢板凹陷 + 漏气", "seconds": 0.8,
     "text": "A blunt impact denting heavy plate armor: it starts instantly with a loud low metallic bonk, followed by a creak of bending steel and a quick hiss of escaping pressure. Short, dry, one-shot game damage sound, no lead-in, no voice."},

    # ---- 界面
    {"file": "ui_move", "id": "sfx_ui_move", "group": "界面", "what": "移动选项", "seconds": 0.5,
     "text": "A tiny mechanical user interface tick: one soft short metal click like a small ratchet tooth, quiet and clean. Menu navigation sound, no voice."},
    {"file": "ui_confirm", "id": "sfx_ui_confirm", "group": "界面", "what": "确认", "seconds": 0.6,
     "text": "A satisfying mechanical user interface confirm: a firm metal latch click with a small bright chime, short and clean. Menu select sound, no voice."},

    # ---- 敌人技能
    {"file": "boar_charge", "id": "sfx_boar_charge", "group": "敌人技能", "what": "铁甲野猪冲锋", "seconds": 1.5,
     "text": "A huge armored mechanical boar starting a charge: a metallic snort and stomp, then a rapidly rising engine roar and pounding iron hooves rushing forward. Aggressive one-shot game sound, no voice."},
    {"file": "mortar_fire", "id": "sfx_mortar_fire", "group": "敌人技能", "what": "迫击甲虫开炮", "seconds": 1.0,
     "text": "A steam-powered mortar firing a shell upward: a hollow metallic thump with a burst of compressed steam and a whistling shell launch. Punchy one-shot game sound, no voice."},
    {"file": "mortar_land", "id": "sfx_mortar_land", "group": "敌人技能", "what": "炮弹落地", "seconds": 1.2,
     "text": "A mortar shell exploding on stone ground: a compact punchy blast right at the start, with dirt and metal fragments scattering. Short tail, one-shot game sound, no voice."},

    # ---- 地牢场景（2026-11-24 主线新增）：墙上的巨大齿轮咬合时响一声，环境音，不能像过热爆炸和炮弹落地
    {"file": "gear_clank_1", "id": "sfx_gear_clank", "group": "地牢场景", "what": "墙上巨齿轮咬合 · 沉重的一撞 + 短促的刮擦和余响",
     "seconds": 1.8, "batch": 4, "head_db": -36,
     "gain_db": -3.6,  # 峰值归一后比变体 3 响 3.6 dB（−21.9 对 −25.5 LUFS），压下来让同一编号的变体一样响
     "text": "A huge iron gear tooth slamming into mesh on a dungeon wall: it starts instantly with one deep, heavy metal "
             "bang with a low resonant body, followed by a short grinding scrape and a dull iron ring that dies away. "
             "Slow, massive machinery, a little stone-room echo. One-shot, no lead-in, no voice."},
    {"file": "gear_clank_2", "id": "sfx_gear_clank", "group": "地牢场景", "what": "备选，没进游戏 · 偏亮的一声铛 + 研磨，不够沉",
     "seconds": 1.6, "batch": 4, "head_db": -36,
     # hold：只放在试听页，不拷进 public、不登记。重出后起音对了，但 150 Hz 以下几乎没有能量（0.2%），
     # 不符合「低沉的一撞」；Jacky 听了想要的话，去掉这一行再跑 b2_proc 和 b2_manifest 即可。
     "hold": True,
     # 第一版（"Two massive cast-iron cogwheels locking teeth: a deep heavy clunk right at the very start…"）
     # 出来是一串研磨声：没有低沉的那一撞，最响处在 1.1 秒。照变体 1 的写法重出。
     "text": "A massive iron cog tooth dropping into mesh on a dungeon wall: it starts instantly with one deep, heavy iron "
             "clank with a resonant metallic body, then a short gritty grind and a low iron ring dying away. Slow, heavy "
             "machinery, a little stone-room echo. One-shot, no lead-in, no rattling, no voice."},
    {"file": "gear_clank_3", "id": "sfx_gear_clank", "group": "地牢场景", "what": "墙上巨齿轮咬合 · 和变体 1 同一写法的另一条",
     "seconds": 1.8, "batch": 4, "head_db": -36,
     # 前两版（"A giant rusty gear advancing one notch…" 和 "A giant rusty iron gear locking into the next tooth…"）
     # 都偏闷爆：重音晚 0.1 秒，75% 以上的能量在 150 Hz 以下，和炮弹落地、大怪击杀太近。
     # 变体 1 的写法是唯一稳定出对味道的，这里用同一段提示词再出一条。
     "text": "A huge iron gear tooth slamming into mesh on a dungeon wall: it starts instantly with one deep, heavy metal "
             "bang with a low resonant body, followed by a short grinding scrape and a dull iron ring that dies away. "
             "Slow, massive machinery, a little stone-room echo. One-shot, no lead-in, no voice."},

    # ---- 2026-11-25 主线新增（Jacky 试玩后的新要求）：掉落物改成机械零件、场景物件可以打碎、左下角的档位热量表。
    # 同屏很密，所以都要干、短。接口最短只能要 0.5 秒，成品长度靠 max_ms 截：到 hold_ms 为止原样，之后按 dB 线性压到 −40 dB。
    # 处理时用到的字段：max_ms 成品最长多少；hold_ms 前多少毫秒不动；hp_hz 高通（小而密的声音不占低频）；
    #                 tune_hz 整体变调，让最强的谱峰落在这个频率（拾取音的几个变体必须一样高，见 pitch.py）。
    # 拾取音：代码像 sfx_orb 一样连捡逐个升调（每颗 +60 音分，最多 24 颗 = 2.3 倍频率），所以：
    #   - 原始音不能太高：旧的 sfx_orb 实测是 G7（3136 Hz），升到顶是 7.5 kHz；零件声定在低一个八度的 G6（1568 Hz），
    #     升到顶 3.8 kHz。G 同时在主战斗曲（E 小调）和 BOSS 曲（D 小调）的音阶里；
    #   - 同一编号的几个变体必须一样高，不然随机挑变体会把上行的音打乱：三条都把最强的谱峰对到 1568.0 Hz
    #     （原始就在 1558–1576 Hz，各挪不到 12 音分）。
    # 一共试了 9 种写法。结论：
    #   - 让模型出「零件」本身（螺母、螺栓、垫圈、铁砧），音高不是太高就是不清楚：
    #     part_1 钢螺母 5021 Hz（干净，但升到顶 12 kHz）；part_4 小锤敲铁砧 6463 Hz；part_3 厚钢垫圈最强的峰在 270 Hz；
    #     part_6 黄铜螺母是两个一样强的峰；第一版的 part_2、part_3 是两下 / 前面带碎响。
    #   - 说成有固定音高的金属发声体（钟琴片、钢音条、铁皮小琴）就稳定落在 G6，而且一上来就是这个音。
    #   - 但模型不听「exactly one note」：5 条有音高的里 5 条都在 45 ms 以后接了别的音（G6 → C7，或 C–E–G–C 的琶音；
    #     part_2 八音盒、part_7 钟琴第二条是整串琶音，弃用）。用的这三条前 40 ms 都只有第一个音，
    #     所以成品收到 75 ms（20 ms 以后按 dB 线性压到 −40 dB）：45 ms 处已经 −18 dB，60 ms 处 −29 dB，后面的音听不到。
    # 弃用的原始文件都留在 raw/audio/b2/sfx/。
    {"file": "part_5", "id": "sfx_part", "group": "零件拾取", "what": "小零件 · 钟琴片敲一下马上按住，纯的一个音",
     # head_db −12：原始文件到最响要 8 ms，把开头卡紧，一触发就是最响的。
     "seconds": 0.5, "batch": 5, "head_db": -12, "max_ms": 75, "hold_ms": 20, "hp_hz": 300,
     "tune_hz": 1568.0, "tune_from": [1450, 1700],
     # lp_hz：敲击那一下带 5–8 kHz 的成分，频谱重心 4.0 kHz，是另外两条（1.8 / 2.0 kHz）的两倍，
     # 升到顶以后 40% 的能量在 8 kHz 以上（比旧的能量球还多）。用 4.5 kHz 低通收一下，三条的音色靠近些。
     "lp_hz": 4500,
     "text": "A video game pickup sound made of exactly one note: a single glockenspiel bar struck once with a hard "
             "mallet and muted immediately, one clean metallic note in the middle register with a clear pitch, "
             "starting instantly at full volume. Very short and dry. No ringing tail, no reverb, no melody, no second "
             "note, no voice."},
    {"file": "part_8", "id": "sfx_part", "group": "零件拾取", "what": "小零件 · 小钢音条被铜槌点一下",
     "seconds": 0.5, "batch": 5, "gain_db": -3.0, "head_db": -30, "max_ms": 75, "hold_ms": 20, "hp_hz": 300,
     "tune_hz": 1568.0, "tune_from": [1450, 1700],
     "text": "A video game pickup sound made of exactly one note: a single small steel chime bar tapped once with a "
             "brass beater and muted immediately, one clean metallic note in the middle register with a clear pitch, "
             "starting instantly at full volume. Very short and dry. No ringing tail, no reverb, no melody, no "
             "arpeggio, no second note, no voice."},
    {"file": "part_9", "id": "sfx_part", "group": "零件拾取", "what": "小零件 · 铁皮小琴的一个键被螺母敲一下",
     # head_db −12：同上，开头卡紧。
     "seconds": 0.5, "batch": 5, "gain_db": -0.8, "head_db": -12, "max_ms": 75, "hold_ms": 20, "hp_hz": 300,
     "tune_hz": 1568.0, "tune_from": [1450, 1700],
     "text": "A video game pickup sound made of exactly one note: one key of a toy metal xylophone struck once with a "
             "steel nut and muted immediately, one clean, bright metallic note in the middle register with a clear "
             "pitch, starting instantly at full volume. Very short and dry. No ringing tail, no reverb, no melody, no "
             "arpeggio, no second note, no voice."},
    # 大零件：比小零件低一个纯四度（最强的谱峰对到 G6 = 1568 Hz，小零件是 C7），又长又厚，一听就是「大的」。
    # 试了 4 条：part_big_1（铁齿轮进铁手套）是 G7 + G6 的两下，1 kHz 以下只有 3%，不厚；part_big_4（扳手敲铁管）在 6.9 kHz，太尖。
    {"file": "part_big_2", "id": "sfx_part_big", "group": "零件拾取", "what": "大零件 · 大号六角螺母的一声叮，下面垫一声铁皮的哐",
     # head_db −5：原始文件前 20 ms 是一段 −10 dB 的预响，重音在 21 ms；卡到重音上。
     "seconds": 0.5, "batch": 5, "gain_db": -1.9, "head_db": -5, "max_ms": 240, "hold_ms": 120, "hp_hz": 150,
     # 原始的这一条是 C7 + G6，干净但 1 kHz 以下只有 3%：只有「叮」没有「哐」。
     # 所以垫一层铁皮桶的闷响（prop_hit_2 的原始文件）当「哐」，再整体降 493 音分，把最强的峰对到 G6。
     # 垫层 −5 dB 时 71% 的能量在 1 kHz 以下，「哐」把「叮」盖住了；降到 −9 dB。
     "layers": [{"raw": "prop_hit_2", "head_db": -30, "gain_db": -9, "hp_hz": 150}],
     "tune_hz": 1568.0, "tune_from": [1900, 2300],
     "text": "A video game pickup sound for a big prize: a large heavy steel hex nut struck once with a hammer, one "
             "thick metallic clunk and a bright clear-pitched ring together, starting instantly at full volume and "
             "damped quickly. Short and dry. No lead-in, no rattle, no second hit, no reverb, no voice."},
    {"file": "part_big_3", "id": "sfx_part_big", "group": "零件拾取", "what": "大零件 · 铸铁齿轮落进铁盘，厚的一声哐 + 叮",
     "seconds": 0.5, "batch": 5, "head_db": -10, "max_ms": 240, "hold_ms": 170, "hp_hz": 150,
     # head_db −10：原始文件前 100 ms 是小声的碎响（−16 dB），卡到最响的那一下上。自带 20% 的中低频，不用垫层。
     # 它自己衰减得快（降调以后 160 ms 掉 20 dB），所以 hold_ms 放到 170，只收最后一点尾巴。
     "tune_hz": 1568.0, "tune_from": [2000, 2500],
     "text": "A video game pickup sound for a big prize: a heavy cast-iron gear wheel caught in a metal tray, one thick, "
             "chunky clank with a solid low-mid body and a clear bright ding ringing on top, starting instantly at "
             "full volume and damped quickly. Short and dry. No lead-in, no rattle, no bounce, no second hit, no "
             "reverb, no voice."},

    # 可以打碎的场景物件：木箱、油桶、齿轮箱、铁罐
    {"file": "prop_hit_1", "id": "sfx_prop_hit", "group": "可破坏物件", "what": "砍到没碎的物件 · 厚木箱，闷的一声",
     "seconds": 0.5, "batch": 5, "gain_db": -1.2, "head_db": -30, "max_ms": 120, "hold_ms": 40, "hp_hz": 110,
     "text": "A sword blade hitting a thick wooden crate that does not break: one short, dull, solid wooden thunk, "
             "starting instantly at full volume. Tight, dry, very short one-shot game impact. No splintering, no "
             "ringing, no lead-in, no reverb, no voice."},
    {"file": "prop_hit_2", "id": "sfx_prop_hit", "group": "可破坏物件", "what": "砍到没碎的物件 · 铁皮桶，闷的一声",
     "seconds": 0.5, "batch": 5, "head_db": -30, "max_ms": 120, "hold_ms": 40, "hp_hz": 110,
     "text": "A sword blade hitting a full sheet-metal oil drum that does not break: one short, dull, damped metallic "
             "thud, hollow but not ringing, starting instantly at full volume. Tight, dry, very short one-shot game "
             "impact. No ringing, no lead-in, no reverb, no voice."},
    {"file": "crate_break_1", "id": "sfx_crate_break", "group": "可破坏物件", "what": "木箱碎开 · 木板劈裂 + 铁角落地",
     "seconds": 0.6, "batch": 5, "gain_db": -1.5, "head_db": -30, "max_ms": 440, "hold_ms": 200, "hp_hz": 90,
     "text": "A wooden crate smashed apart by one sword blow: it starts instantly with a loud sharp crack of planks "
             "splitting, splinters flying, then one small iron corner bracket clinking on stone. Light and snappy, not "
             "deep. Short, dry, one-shot game sound, no lead-in, no reverb, no voice."},
    {"file": "crate_break_2", "id": "sfx_crate_break", "group": "可破坏物件", "what": "木箱碎开 · 干脆的一声裂 + 碎板散落",
     # head_db −12：原始文件前 12 ms 是 −20 dB 以下的预响；卡到那一声裂上。
     "seconds": 0.6, "batch": 5, "head_db": -12, "max_ms": 440, "hold_ms": 200, "hp_hz": 90,
     "text": "A small wooden supply box bursting into pieces under one hit: it starts instantly with a loud dry wood "
             "snap and crunch, a few broken boards clattering briefly, and a tiny metal clink at the end. Light and "
             "snappy, not deep. Short, dry, one-shot game sound, no lead-in, no reverb, no voice."},
    {"file": "gearbox_break_1", "id": "sfx_gearbox_break", "group": "可破坏物件", "what": "齿轮箱裂开 · 铸铁壳崩开 + 零件洒一地",
     "seconds": 0.8, "batch": 5, "head_db": -30, "max_ms": 600, "hold_ms": 420, "hp_hz": 90,
     # 这一版：一上来就是壳子崩开（59% 在 150 Hz–1 kHz），但后面零件洒落的声音比那一下低 24 dB，会听不见，
     # 所以 150 ms 以后整体抬 10 dB（tail_lift）。
     "tail_lift": {"from_ms": 150, "db": 10, "ramp_ms": 40},
     # 第一版（"A small iron gearbox casing cracked open … bright jingling clatter"）87% 的能量在 4 kHz 以上，
     # 只有细碎的叮当、没有壳子崩开的那一下，300 ms 就没了。重出时要中频的分量。
     "text": "A small cast-iron gearbox smashed open by one sword blow: it starts instantly with a loud, solid metallic "
             "crack and crunch as the casing splits, weighty in the mid-range, then small gears, nuts and bolts spill "
             "out and scatter on a stone floor, jingling and rattling for a moment. Short, dry, one-shot game sound, "
             "no lead-in, no reverb, no voice."},
    {"file": "gearbox_break_2", "id": "sfx_gearbox_break", "group": "可破坏物件", "what": "齿轮箱裂开 · 铁盖弹开 + 哗啦一把零件",
     "seconds": 0.8, "batch": 5, "gain_db": -2.6, "head_db": -10, "max_ms": 600, "hold_ms": 420, "hp_hz": 90,
     # head_db −10：原始文件开头有 50 ms 的小声（−21 dB），重音在 100 ms；把开头卡到铁盖那一下上。
     "text": "A metal box full of machine parts breaking open: it starts instantly with a hard clang as the iron lid "
             "bursts off, followed at once by a quick cascade of loose cogs and screws pouring out and rattling on "
             "stone. Bright and busy, short, dry, one-shot game sound, no lead-in, no reverb, no voice."},
    # 油桶 / 铁罐爆炸：会和 sfx_overheat_boom 同场出现，要比它小一号、分得开，低频不能糊
    {"file": "barrel_explode_1", "id": "sfx_barrel_explode", "group": "可破坏物件", "what": "油桶 / 铁罐爆炸 · 脆的一声炸 + 铁皮桶身的闷响",
     "seconds": 0.9, "batch": 5, "head_db": -30, "max_ms": 680, "hold_ms": 300, "hp_hz": 55,
     # 第一版（"A small steel oil drum bursting in a compact explosion: tight, punchy bang …"）73% 的能量在 150 Hz 以下，
     # 1 kHz 以上只有 2%：一声闷的低频，没有铁皮的脆响。「explosion / bang / blast」会把结果推成低频闷响
     # （和齿轮咬合声那次一样），换成「铁皮桶里的大爆竹」这种本身就脆的说法：一上来就是最响的，重心 2.3 kHz，
     # 但 150 Hz 以下只有 7%，单听太轻。所以下面叠一层有身体的（成熟做法：破坏音 = 撞击那一下 + 身体 + 碎屑）。
     "layers": [{"raw": "barrel_explode_2", "head_db": -7, "gain_db": -3, "hp_hz": 70}],
     "text": "A large firecracker going off inside a sheet-metal oil drum: it starts instantly with a loud sharp crack "
             "and a hard punchy thump, the thin metal shell ringing and rattling briefly, with a quick puff of flame. "
             "Bright, crisp and compact, over within half a second. Dry one-shot game sound, no lead-in, no rumble, no "
             "reverb, no voice."},
    {"file": "barrel_explode_2", "id": "sfx_barrel_explode", "group": "可破坏物件", "what": "（只当垫层用）铁罐崩裂的身体",
     "seconds": 0.9, "batch": 5, "layer_only": True,
     # layer_only：不单独出成品，只给上面和下面两条当「身体」垫层。
     # 第一版（"A sealed tin fuel canister popping and exploding: short hard blast …"）是闷的：55% 在 150 Hz 以下，1 kHz 以上 3%。
     # 这一版 60% 在 150 Hz–1 kHz、21% 在 150 Hz 以下，身体正好，但起音要 75 ms 才到顶、4 kHz 以上是 0，单用不行。
     "text": "A tin fuel can bursting apart: it starts instantly with a loud bright metallic bang, thin sheet metal "
             "tearing with a crisp crackle, and a short fiery whoosh. Crunchy mid and high frequencies with only a "
             "little bass, compact, over within half a second. Dry one-shot game sound, no lead-in, no rumble, no "
             "reverb, no voice."},
    {"file": "barrel_explode_3", "id": "sfx_barrel_explode", "group": "可破坏物件", "what": "油桶 / 铁罐爆炸 · 第二个变体：铁罐里的爆竹 + 另一层身体",
     # head_db −8：原始文件前 12 ms 在 −12 dB 上下，然后才到顶；卡到顶上。
     "seconds": 0.9, "batch": 5, "head_db": -8, "max_ms": 680, "hold_ms": 300, "hp_hz": 55,
     # 垫层 −6 dB、70 Hz 高通时，27% 的能量在 150 Hz 以下，和 overheat_boom_1 的频谱差只有 3.5 dB，太近；压到 −10 dB、90 Hz。
     "layers": [{"raw": "barrel_explode_2.take1", "head_db": -7, "gain_db": -10, "hp_hz": 90}],
     "text": "A big firecracker bursting a sealed tin canister: it starts instantly with a loud sharp crack and a hard "
             "punchy pop, the thin metal lid clanging off and the tin shell rattling briefly, with a quick puff of "
             "flame. Bright, crisp and compact, over within half a second. Dry one-shot game sound, no lead-in, no "
             "rumble, no reverb, no voice."},

    # 档位热量表上的卡扣：过热时扣死，冷却完弹开。不能像界面音（ui_move 是很轻的棘轮一格，ui_confirm 带一个小钟音）
    {"file": "gauge_lock", "id": "sfx_gauge_lock", "group": "档位热量表", "what": "过热 · 卡扣扣死，结实的一声咔哒",
     "seconds": 0.5, "batch": 5, "head_db": -10, "max_ms": 190, "hold_ms": 125, "hp_hz": 120,
     # 这一版（第三版）40% 的能量在 150 Hz–1 kHz，重心 2.5 kHz，有分量了。主音前 75 ms 有两下很轻的预响（−20 dB），
     # head_db −10 把开头卡到主音上。但它单独只是 50 ms 的一声「哒」，不到要求的 120–200 ms，也不是「咔哒」。
     # 所以前面放第一版那一声又薄又亮的「咔」（−8 dB，先响 60 ms），后面接这一声有分量的「哒」：触发了马上有声，60 ms 后扣死。
     "layers": [{"raw": "gauge_lock.take1", "head_db": -12, "gain_db": -8, "delay_ms": -60}],
     # 第一版（"A heavy steel latch on a pressure gauge snapping shut: one crisp, firm mechanical clack"）只有 70 ms，
     # 一半能量在 4 kHz 以上，是很薄的一声「嗒」。第二版（"heavy spring-loaded steel latch locking shut … two-part ka-chunk …
     # sturdy low-mid body"）更亮：78% 在 4 kHz 以上。「latch」在模型那里就是个小东西，换成大的机构。
     "text": "A heavy iron deadbolt slammed home: one loud, chunky metallic ka-chunk with the solid thud of thick "
             "steel, weighty, like a vault lock or a large breaker lever being thrown. It starts instantly at full "
             "volume. Short and dry, one-shot. No chime, no ringing, no lead-in, no reverb, no voice."},
    {"file": "gauge_unlock", "id": "sfx_gauge_unlock", "group": "档位热量表", "what": "冷却完 · 卡扣弹开，轻一点的一声",
     "seconds": 0.5, "batch": 5, "head_db": -10, "max_ms": 170, "hold_ms": 60, "hp_hz": 200,
     # 这一版（第三版）重心 4.3 kHz、12% 在 150 Hz–1 kHz：和扣死是同一类声音，但更轻更亮。主音前有一下预响，同样卡掉。
     # 前两版（"small steel latch … springing open … tiny spring ping" / "heavy spring-loaded steel latch … springing open"）
     # 都是 85% 以上的能量在 4 kHz 以上，重心 7 kHz 上下，和界面的 ui_move 太近。
     "text": "A heavy iron deadbolt sliding back open: one quick, solid metallic clack as the bolt retracts and a "
             "spring releases, medium weight, a little lighter than the lock closing. It starts instantly at full "
             "volume. Short and dry, one-shot. No chime, no ringing, no lead-in, no reverb, no voice."},

    # ---- 2026-11-25 主线追加：档位表后面的齿轮每跳一格「嘎哒」一声（1 档每秒 3 次、2 档每秒 5 次，一直当背景响），
    # 和升到 3 档时表顶的火点着的一小声。
    # 嘎哒声要耐听：同一个机构、每一下又真的不一样（光靠随机音高和音量，听久了还是假）。所以不是一条条单出，
    # 而是让模型出一段慢速的连续咔哒（*_src_*，layer_only = 只当素材），再用 from 从里面切出几下当变体。
    # from：{"raw": 素材名, "at_ms": 这一下在素材里的位置, "len_ms": 往后取多长}。位置用 tick_find.py 找。
    {"file": "gauge_tick_src_a", "id": "sfx_gauge_tick", "group": "档位热量表", "what": "（素材）慢速的大铁棘轮",
     "seconds": 3.0, "batch": 6, "layer_only": True,
     "text": "A slow, heavy iron ratchet turning one tooth at a time, recorded close: evenly spaced, clearly separate, "
             "dull low-pitched metallic clacks about half a second apart, each one short, soft and damped. Dry, no "
             "reverb, no squeak, no winding whirr, no ringing, no voice."},
    {"file": "gauge_tick_src_b", "id": "sfx_gauge_tick", "group": "档位热量表", "what": "（素材）巨大的铸铁擒纵机构，慢的滴答",
     "seconds": 3.0, "batch": 6, "layer_only": True,
     "text": "The slow tick-tock of a huge cast-iron clockwork escapement, recorded close: evenly spaced, clearly "
             "separate, dull low-pitched clacks about half a second apart, heavy but soft, muffled metal on metal, "
             "each one short and damped. Dry, no reverb, no chime, no bell, no ringing, no voice."},
    # 素材 a 出来是 8 下分得很开的棘轮声（间隔约 390 ms），每下 10–20 ms 就掉 20 dB，但是又小又亮：
    # 重心 5–6 kHz，最强的谱峰在 8.3 kHz 上下，1 kHz 以下几乎没有，不是要的「偏低、不亮」。
    # 小棘轮放慢就是大棘轮：整体放慢到三分之一（speed 0.33：低 1900 音分，2.7–3.0 kHz 那组谱峰落到 0.9–1.0 kHz，
    # 长度拉到 30–60 ms），再用 1.8 kHz 的四阶低通把放慢后落在 2.8 kHz 的那个尖峰收掉。
    # 试过四个变体用两种速度（0.36 / 0.30）做出「嘎」和「哒」：主峰散到 526–1120 Hz，随机挑起来像乱敲木鱼，放弃；
    # 现在四下用同一个速度，是同一只棘轮的四下，差别是它本来就有的。
    # 素材 b 只有一下响的、后面是低频嗡声，没用上。
    # 拉平响度：对齐到最轻的第 3 条（b5_levels.py 的声级）。
    {"file": "gauge_tick_1", "id": "sfx_gauge_tick", "group": "档位热量表", "what": "齿轮跳一格的嘎哒 · 素材第 3 下",
     "from": {"raw": "gauge_tick_src_a", "at_ms": 718, "len_ms": 70}, "speed": 0.33,
     "batch": 6, "gain_db": -0.7, "head_db": -10, "max_ms": 60, "hold_ms": 25, "hp_hz": 150, "lp_hz": 1800, "lp_order": 4,},
    {"file": "gauge_tick_2", "id": "sfx_gauge_tick", "group": "档位热量表", "what": "齿轮跳一格的嘎哒 · 素材第 6 下",
     "from": {"raw": "gauge_tick_src_a", "at_ms": 1856, "len_ms": 70}, "speed": 0.33,
     "batch": 6, "gain_db": -1.4, "head_db": -10, "max_ms": 60, "hold_ms": 25, "hp_hz": 150, "lp_hz": 1800, "lp_order": 4,},
    {"file": "gauge_tick_3", "id": "sfx_gauge_tick", "group": "档位热量表", "what": "齿轮跳一格的嘎哒 · 素材第 1 下",
     "from": {"raw": "gauge_tick_src_a", "at_ms": 12, "len_ms": 70}, "speed": 0.33,
     "batch": 6, "head_db": -10, "max_ms": 60, "hold_ms": 25, "hp_hz": 150, "lp_hz": 1800, "lp_order": 4,},
    {"file": "gauge_tick_4", "id": "sfx_gauge_tick", "group": "档位热量表", "what": "齿轮跳一格的嘎哒 · 素材第 7 下（主峰低一些，573 Hz）",
     "from": {"raw": "gauge_tick_src_a", "at_ms": 2256, "len_ms": 70}, "speed": 0.33,
     "batch": 6, "gain_db": -4.9, "head_db": -10, "max_ms": 60, "hold_ms": 25, "hp_hz": 150, "lp_hz": 1800, "lp_order": 4,},
    {"file": "gauge_ignite_1", "id": "sfx_gauge_ignite", "group": "档位热量表", "what": "（只当垫层用）点火的嘶嘶气声",
     "seconds": 0.6, "batch": 6, "layer_only": True,
     # 出来是「啪」的一下（50 ms，很响）加一段气声，不低调，没用上（留着备查）。
     "text": "A small gas flame igniting with a soft fwoomp: a quick, gentle puff of fire catching, like a small "
             "torch or a pilot light lighting up, short and subdued, starting at once. Dry, one-shot, no click, no "
             "crackling tail, no explosion, no rumble, no reverb, no voice."},
    {"file": "gauge_ignite_2", "id": "sfx_gauge_ignite", "group": "档位热量表", "what": "3 档 · 表顶的火点着，「呼」的一小声",
     "seconds": 0.6, "batch": 6, "head_db": -30, "max_ms": 340, "hold_ms": 200, "hp_hz": 120,
     # 这一条是软软的一声「呼」：80% 的能量在 150 Hz–1 kHz，慢慢鼓起来（约 80 ms 到一半响度），低调，正合适；
     # 但 1 kHz 以上只有 9%，单听像一阵风，不像火。上面垫一层 gauge_ignite_3 的气声（只留 1.5 kHz 以上，
     # 跳过它开头 20 ms 的尖头、淡入接上）：开头 75 ms 多一点「嘶」，之后还是那声「呼」。
     # gauge_ignite_1 的气声试过，去掉开头那一下以后其实也是低频，垫了没用。
     "layers": [{"raw": "gauge_ignite_3", "head_db": -30, "skip_ms": 20, "hp_hz": 1500, "gain_db": 2}],
     "text": "A little steam-engine burner lighting: a brief soft whoosh of flame bursting up from a nozzle and "
             "settling at once, airy and warm, small and understated. Dry, one-shot, no click, no crackling tail, no "
             "explosion, no rumble, no reverb, no voice."},

    {"file": "gauge_ignite_3", "id": "sfx_gauge_ignite", "group": "档位热量表", "what": "（只当垫层用）喷灯窜一下的气声",
     "seconds": 0.5, "batch": 6, "layer_only": True,
     "text": "A small blowtorch flaring up for a moment: a short, airy, breathy whoosh of gas flame, soft and hissy "
             "with no low rumble, starting at once and fading quickly. Dry, one-shot, no click, no pop, no crackle, no "
             "reverb, no voice."},

    # ---- 2026-11-25 主线追加：敌人倒地声（美术在画每种怪倒地的动画，代码在倒地那一帧放；同一帧倒下的攒成一声）。
    # 成片倒下时半秒里会连着响好几声，所以每条都要一上来就到顶、很快收干净，70–110 Hz 以下切掉（好几声叠起来低频会糊）。
    # 它垫在击杀声后面：击杀声是「碎 / 爆」，亮、长（0.9–1.9 秒）；倒地声是「闷的一下 + 一点铁件」，短、偏中低。
    # 成熟做法：倒地声 = 身体砸地的闷响 + 身上材质的细节（盔甲、零件）；提示词里写具体的东西，不写「低沉 / 巨大」。
    {"file": "fall_small_1", "id": "sfx_fall_small", "group": "敌人倒地", "what": "（只当垫层用）铁皮壳里一串零件的叮当",
     # 出来不是闷响，是一串亮的叮当：74% 的能量在 4 kHz 以上，300 ms 里连响 5 下。单用不行，
     # 只取 2 kHz 以上，小声垫在 fall_small_4 的闷响上当「零件磕了两下」。
     "seconds": 0.5, "batch": 7, "layer_only": True,
     "text": "A small clockwork rat made of tin and brass, the size of a fist, dropping dead onto a stone floor: one "
             "short dull thump with a quick rattle of loose cogs inside its tin shell, starting instantly at full "
             "volume and over at once. Tight, dry, very short one-shot game sound. No bounce, no ringing, no lead-in, "
             "no reverb, no voice."},
    {"file": "fall_small_2", "id": "sfx_fall_small", "group": "敌人倒地", "what": "备选，没进游戏 · 披破铁甲的哥布林软软倒下（偏长）",
     # 身体 + 甲片的声音都有，但前 110 ms 一直是满的、最响处在 53 ms：成片倒下时连着响会糊成一片，不够干脆。留作备选。
     "seconds": 0.5, "batch": 7, "hold": True, "head_db": -30, "max_ms": 180, "hold_ms": 80, "hp_hz": 110,
     "text": "A small goblin in scrap-metal armor collapsing onto a stone floor: one short, soft, dull body thud with a "
             "brief clack of thin armor plates, starting instantly at full volume and over at once. Tight, dry, very "
             "short one-shot game sound. No grunt, no groan, no bounce, no ringing, no lead-in, no reverb, no voice."},
    {"file": "fall_small_3", "id": "sfx_fall_small", "group": "敌人倒地", "what": "备选，没进游戏 · 机械蝙蝠掉在地上（偏亮的一声「嗒」）",
     # 77% 的能量在 1–4 kHz，是一声硬的「嗒」，不是闷响。留作备选。
     "seconds": 0.5, "batch": 7, "hold": True, "head_db": -30, "max_ms": 180, "hold_ms": 80, "hp_hz": 110,
     "text": "A small mechanical bat with thin sheet-metal wings dropping onto a stone floor: one short light thump "
             "with a quick flat clatter of thin metal, starting instantly at full volume and over at once. Tight, dry, "
             "very short one-shot game sound. No flapping, no squeak, no bounce, no ringing, no lead-in, no reverb, "
             "no voice."},
    {"file": "fall_small_4", "id": "sfx_fall_small", "group": "敌人倒地", "what": "小怪倒地 · 一小袋零件掉在地上，闷响 + 零件磕两下",
     # 闷响本身很好（72% 在 150 Hz–1 kHz，约 50 ms 掉 20 dB），但 1 kHz 以上只有 20%，听不出金属零件。
     # 垫一层 fall_small_1 的叮当（只留 2 kHz 以上，比闷响低 13 dB；−10 dB 时那一下只比闷响低 11 dB，太抢）：落地的同时和 70 ms 后各磕一下。
     # head_db −10：原始文件开头有 10 ms 的小声（−13 dB），卡到最响的那一下上。
     "layers": [{"raw": "fall_small_1", "head_db": -30, "gain_db": -13, "hp_hz": 2000}],
     "seconds": 0.5, "batch": 7, "gain_db": -3.0, "head_db": -10, "max_ms": 180, "hold_ms": 80, "hp_hz": 110,
     "text": "A small cloth sack of nuts and bolts dropped onto a stone floor: one short dull thud with a brief "
             "muffled metallic crunch, starting instantly at full volume and over at once. Tight, dry, very short "
             "one-shot game sound. No bounce, no jingle, no ringing, no lead-in, no reverb, no voice."},
    {"file": "fall_big_1", "id": "sfx_fall_big", "group": "敌人倒地", "what": "大怪倒地 · 铁甲野猪重重砸地，铁壳哐的一声",
     # 砸地的分量和铁壳的声音都有（处理后 27% 在 150 Hz 以下、50% 在 1–4 kHz），约 150 ms 掉 20 dB。
     # head_db −12：原始文件开头有 10 ms 的小声（−22 dB），卡掉。
     # 最响的是开头 10 ms 的一个尖，身体比它低 7 dB 以上：同样的峰值下比另一个变体轻 4.5 dB。
     # 10 ms 以后整体抬 4 dB（等于把尖压 4 dB），差距缩到 2.3 dB，剩下的由另一条的 gain_db 拉平（声级都是 −20.4 dB），
     # 也不用把清单音量开到 1 以上。
     "tail_lift": {"from_ms": 8, "db": 4, "ramp_ms": 6},
     "seconds": 0.6, "batch": 7, "head_db": -12, "max_ms": 380, "hold_ms": 200, "hp_hz": 80,
     "text": "A heavy beast covered in thick iron plates crashing down dead onto a stone floor: one loud, heavy body "
             "slam with the iron shell clanging once, weighty in the low-mids, starting instantly at full volume and "
             "damped quickly. Short, dry one-shot game sound. No animal sound, no squeal, no bounce, no ringing tail, "
             "no lead-in, no reverb, no voice."},
    {"file": "fall_big_2", "id": "sfx_fall_big", "group": "敌人倒地", "what": "备选，没进游戏 · 铸铁壳子拍在石板上（像敲锅，没分量）",
     # 73% 在 1–4 kHz、150 Hz 以下只有 3%，有明显的音高（2.4 kHz）：像敲了一下铁锅，没有砸地的分量。留作备选。
     "seconds": 0.6, "batch": 7, "hold": True, "head_db": -30, "max_ms": 380, "hold_ms": 200, "hp_hz": 80,
     "text": "A heavy cast-iron stove tipped over flat onto a stone slab: one loud, solid, hollow metallic clang and "
             "thud with a short rattle of one loose plate, starting instantly at full volume and damped within a third "
             "of a second. Short, dry one-shot game sound. No bounce, no ringing tail, no lead-in, no reverb, no voice."},
    {"file": "fall_big_3", "id": "sfx_fall_big", "group": "敌人倒地", "what": "备选，没进游戏 · 全身板甲哗啦倒下（偏亮偏长）",
     # 前 90 ms 一直是满的，28% 在 4 kHz 以上，200 ms 才掉 20 dB，频谱和 kill_small_2 只差 3.9 dB：
     # 会和击杀声混在一起，连着响也太吵。留作备选。
     "seconds": 0.6, "batch": 7, "hold": True, "head_db": -30, "max_ms": 380, "hold_ms": 200, "hp_hz": 80,
     "text": "A knight in full plate armor falling flat onto a stone floor: one heavy thud with a loud clank of steel "
             "plates crashing together, starting instantly at full volume and damped quickly. Short, dry one-shot game "
             "sound. No grunt, no groan, no bounce, no ringing tail, no lead-in, no reverb, no voice."},
    # 第一轮 7 条量下来：「sack … dropped … dull thud … muffled」出来的是闷响（fall_small_4）；
    # 「tin and brass … rattle of loose cogs」出来的是一串亮的叮当（fall_small_1，74% 在 4 kHz 以上，连响 5 下）。
    # 所以补的两条小怪沿用「一袋 / 一团东西掉在地上 + 闷」的写法；大怪里 fall_big_1 的写法对，照原样再出一条，另换一个说法出一条。
    {"file": "fall_small_5", "id": "sfx_fall_small", "group": "敌人倒地", "what": "小怪倒地 · 一小皮袋铁屑掉在地上，闷响里带一声铁件",
     # 闷响和铁件的「咯」是同一下（60% 在 150 Hz–1 kHz，21% 在 1 kHz 以上），最紧的一条。
     # head_db −10：原始文件开头有 10 ms 的小声（−18 dB），卡掉。
     # 最响的只是开头 10 ms 的一个尖，后面马上掉 8 dB，听起来会像「嗒」而不是「咚」：10 ms 以后整体抬 4 dB，
     # 等于把那个尖压 4 dB，闷响的身体就出来了（掉 20 dB 的时间从 36 ms 变成 40 ms；声级只高了 0.2 dB，它还是三条里最轻的，
     # 另外两条往下对齐到它：b5_levels.py 的声级都是 −25.7 dB）。
     # 高通 150 Hz：110 Hz 时它 28% 的能量在 150 Hz 以下，照最密的放法叠 12 声（b7_cascade.py）有 35% 在 150 Hz 以下，会糊。
     "tail_lift": {"from_ms": 8, "db": 4, "ramp_ms": 6},
     "seconds": 0.5, "batch": 7, "head_db": -10, "max_ms": 180, "hold_ms": 80, "hp_hz": 150,
     "text": "A small leather pouch of iron scrap and gears dropped onto a stone floor: one short dull thud with a "
             "muffled clunk of metal pieces knocking together inside, starting instantly at full volume and over at "
             "once. Tight, dry, very short one-shot game sound. No bounce, no jingle, no ringing, no lead-in, no "
             "reverb, no voice."},
    {"file": "fall_small_6", "id": "sfx_fall_small", "group": "敌人倒地", "what": "小怪倒地 · 软软摔下的一声闷响，随后铁片磕一下",
     # 最闷的一条：原始文件 51% 的能量在 150 Hz 以下，所以高通提到 140 Hz（好几声叠起来低频才不糊）。
     # 落地 70 ms 后有一下铁片磕石头的声音，但比闷响低 18 dB 以上，会听不见；闷响自己也只有开头 10 ms 是满的。
     # 所以从 8 ms 起慢慢往上抬，到 60 ms 抬满 8 dB：闷响的身体多一点，后面那一下铁片也听得见。
     "tail_lift": {"from_ms": 8, "db": 8, "ramp_ms": 52},
     "seconds": 0.5, "batch": 7, "gain_db": -0.8, "head_db": -10, "max_ms": 180, "hold_ms": 80, "hp_hz": 140,
     "text": "A small dead creature wearing a few iron plates dropped limp onto a stone floor: one short dull body "
             "thud and a single muffled clank of iron on stone, starting instantly at full volume and over at once. "
             "Tight, dry, very short one-shot game sound. No bounce, no jingle, no ringing, no lead-in, no reverb, "
             "no voice."},
    {"file": "fall_big_4", "id": "sfx_fall_big", "group": "敌人倒地", "what": "大怪倒地 · 铁甲野猪砸地，更厚更闷的一条",
     # 一上来就到顶，45% 在 150 Hz–1 kHz、37% 在 1–4 kHz，约 180 ms 掉 20 dB，比上面那条厚一点。
     "seconds": 0.6, "batch": 7, "gain_db": -2.3, "head_db": -30, "max_ms": 380, "hold_ms": 200, "hp_hz": 80,
     "text": "A heavy beast covered in thick iron plates crashing down dead onto a stone floor: one loud, heavy body "
             "slam with the iron shell clanging once, weighty in the low-mids, starting instantly at full volume and "
             "damped quickly. Short, dry one-shot game sound. No animal sound, no squeal, no bounce, no ringing tail, "
             "no lead-in, no reverb, no voice."},
    {"file": "fall_big_5", "id": "sfx_fall_big", "group": "敌人倒地", "what": "备选，没进游戏 · 铁壳机器翻倒（哐的一声很清楚，但没分量）",
     # 62% 在 1–4 kHz、150 Hz 以下只有 4%，带音高（1.35 kHz）：铁壳的「哐」有了，砸地的分量没有。留作备选。
     "seconds": 0.6, "batch": 7, "hold": True, "head_db": -30, "max_ms": 380, "hold_ms": 200, "hp_hz": 80,
     "text": "An iron-clad war machine the size of an ox toppling over dead onto a stone floor: one loud, heavy slam, "
             "the thick iron hull clanging once against the stone, weighty in the low-mids, starting instantly at full "
             "volume and damped quickly. Short, dry one-shot game sound. No engine, no steam, no bounce, no ringing "
             "tail, no lead-in, no reverb, no voice."},

    # ---- BOSS
    {"file": "boss_intro", "id": "sfx_boss_intro", "group": "BOSS", "what": "登场", "seconds": 3.5,
     "text": "A giant war machine powering up and stepping into an arena: a massive boiler igniting, a deep metallic groan, a heavy footstep slam and a menacing blast from a steam horn. Epic, ominous, cinematic game boss entrance sound, no voice."},
    {"file": "boss_flame", "id": "sfx_boss_flame", "group": "BOSS", "what": "喷火", "seconds": 2.5,
     "text": "A huge flamethrower blast: a pressurized ignition click followed by a roaring wide jet of fire lasting about two seconds, fierce and hot. Game boss attack sound, no voice."},
    {"file": "boss_summon", "id": "sfx_boss_summon", "group": "BOSS", "what": "召唤齿轮鼠", "seconds": 2.0,
     "text": "A mechanical summoning signal: a harsh brass steam whistle call with clattering gears as hatches open and small clockwork creatures skitter out. Game boss ability sound, no voice."},
    {"file": "boss_down", "id": "sfx_boss_down", "group": "BOSS", "what": "倒下", "seconds": 4.5,
     "text": "A colossal war machine breaking down and collapsing: grinding gears seizing, a series of bursting pipes, a groaning metal fall and a final heavy crash with a long steam release. Epic game boss defeat sound, no voice."},
]

# manifest 里的音量：都是假设，没在游戏里和音乐一起听过
SFX_VOLUME = {
    "sfx_slash_1": 0.5, "sfx_slash_2": 0.5, "sfx_slash_3": 0.45, "sfx_slash_4": 0.55,
    "sfx_hit": 0.6, "sfx_kill_small": 0.6, "sfx_kill_big": 0.8, "sfx_orb": 0.5, "sfx_levelup": 0.8,
    "sfx_upshift": 0.7, "sfx_downshift": 0.6, "sfx_heat_warning": 0.7, "sfx_overheat_boom": 0.9,
    "sfx_engine_loop": 0.25, "sfx_cooldown": 0.4, "sfx_player_hurt": 0.8,
    # 2026-11-25 这一批：按 b5_levels.py 的声级（A 计权快档最大值）找的起点，全是假设。
    # 小零件 75 ms 太短，同样的峰值下比旧的能量球（228 ms）轻 6 dB；0.7 时比能量球低约 2.5 dB，再大会频繁顶到音效压缩器。
    "sfx_part": 0.7, "sfx_part_big": 0.75,
    "sfx_prop_hit": 0.5,  # 比 sfx_hit 低约 2 dB
    "sfx_crate_break": 0.6, "sfx_gearbox_break": 0.7,  # 和小怪击杀差不多
    "sfx_barrel_explode": 0.75,  # 和炮弹落地差不多，比过热爆炸（变体 1）低约 2.5 dB，而且只有它四分之一长
    # 嘎哒声：主线要「比 sfx_part 再低 6 dB 左右」。按声级：零件 −18.6 dB × 0.7 = −21.7；嘎哒 −22.9 dB × 0.6 = −27.3，低 5.6 dB。
    # 代码里还要再乘 0.5（1 档）/ 0.32（2 档），零件是乘 0.6。
    "sfx_gauge_tick": 0.6,
    "sfx_gauge_ignite": 0.45,  # 比升档声低约 4–7 dB（两个升档变体不一样响），会和它叠在一起
    "sfx_gauge_lock": 0.9, "sfx_gauge_unlock": 0.65,  # 扣死和过热爆炸同时响，要给足；弹开比扣死低约 3.5 dB
    # 倒地声垫在击杀声后面：按 b5_levels.py 的声级，小怪 −25.7 dB × 0.7 = −28.8（击杀声三个变体是 −27.5 / −23.4 / −23.7），
    # 大怪 −20.4 dB × 0.8 = −22.3（击杀声 −18.7 / −17.3）：都比击杀声的平均低 4 dB 上下。代码按只数另乘的倍率不算在内。
    "sfx_fall_small": 0.7, "sfx_fall_big": 0.8,
    "sfx_gear_clank": 0.6,  # 贴脸时峰值和横扫挥砍相当、整体响度低约 6 dB，比 1 档引擎声高约 1 dB；代码还会按距离乘 0.2–1
    "sfx_acid_sizzle": 0.5,  # 按响度算：成品 −18.2 LUFS，冷却声 −11.5 LUFS；0.5 时在游戏里比冷却声（0.4）低约 5 dB
    "sfx_ui_move": 0.4, "sfx_ui_confirm": 0.5,
    "sfx_boar_charge": 0.7, "sfx_mortar_fire": 0.7, "sfx_mortar_land": 0.8,
    "sfx_boss_intro": 0.9, "sfx_boss_flame": 0.8, "sfx_boss_summon": 0.7, "sfx_boss_down": 1.0,
}
