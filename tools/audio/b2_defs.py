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

    # ---- 2026-11-25 主线第八批：玩家死亡、开场站起、连击升档、三种机械改造技能、世界地图（21 个编号）。
    # 代码里这些编号还没接（主线在写），按主线的描述做。第一轮全部先标 hold（只进试听页），量过、挑好再放进游戏。
    # -- 玩家死亡：扑倒 → 打几个滚 → 咽气
    {"file": "player_down_1", "id": "sfx_player_down", "group": "玩家死亡", "what": "骑士扑倒 · 一身钢甲砸在石地上：重的一下 + 甲片哗啦散开",
     # 这一条：一上来就到顶，42% 的能量在 150 Hz 以下（砸地的分量）、30% 在 1–4 kHz（甲片），约 190 ms 掉 20 dB。
     # 它比大怪倒地（0.38 秒）只长一点，玩家自己倒下应该更大、更长：上面叠 player_down_2 的甲片声
     # （只留 800 Hz 以上，低 6 dB），它前 160 ms 是一片钢板的哗啦，320 ms 处还有一下甲片落定。
     "seconds": 0.8, "batch": 8, "head_db": -12, "max_ms": 650, "hold_ms": 420, "hp_hz": 55,
     "layers": [{"raw": "player_down_2", "head_db": -30, "gain_db": -6, "hp_hz": 800}],
     "text": "A knight in heavy steel plate armor slamming face-down onto a stone floor: one loud, heavy body slam with "
             "a thick crash of armor plates, weighty in the low-mids, starting instantly at full volume, then a brief "
             "settle of metal. Dry one-shot game sound. No grunt, no groan, no voice, no bounce, no reverb."},
    {"file": "player_down_2", "id": "sfx_player_down", "group": "玩家死亡", "what": "（只当垫层用）整副铁甲的哗啦声",
     # 85% 的能量在 1 kHz 以上、150 Hz 以下是 0：只有甲片的哗啦，没有砸地的分量。给上面那条当甲片层。
     "seconds": 0.8, "batch": 8, "layer_only": True,
     "text": "A heavy suit of iron armor dropped from waist height onto flagstones: one loud deep thud and a hard clank "
             "of thick plates crashing together, starting instantly at full volume and damped within half a second. "
             "Dry one-shot game sound. No voice, no bounce, no ringing tail, no reverb."},
    {"file": "player_roll_1", "id": "sfx_player_roll", "group": "玩家死亡", "what": "打滚 · 甲片短促的一串磕碰 + 身体的闷响",
     # 三个变体都是「甲片的磕碰 + 身体的闷响」两样叠起来，只是比例不一样（连着滚 2–3 圈时每圈不一样）。
     # 这一条的原始文件前 50 ms 是小声（−23 dB），head_db −10 卡到磕碰上；86% 的能量在 1 kHz 以上，没有身体，
     # 下面垫 player_roll_3 的闷响（低 7 dB，晚 30 ms）。
     "seconds": 0.5, "batch": 8, "gain_db": -1.4, "head_db": -10, "max_ms": 320, "hold_ms": 210, "hp_hz": 90,
     "layers": [{"raw": "player_roll_3", "head_db": -30, "gain_db": -7, "delay_ms": 30}],
     "text": "A knight in steel plate armor tumbling over once on a stone floor: a quick rolling clatter and scrape of "
             "armor plates, two or three dull metallic knocks in a row, about a third of a second long, starting "
             "instantly. Dry, short one-shot game sound. No voice, no grunt, no ringing, no reverb."},
    {"file": "player_roll_2", "id": "sfx_player_roll", "group": "玩家死亡", "what": "打滚 · 一长串甲片滚过去 + 身体的闷响",
     # 前 230 ms 是连着的六七下磕碰（一圈滚过去），90% 的能量在 1 kHz 以上；下面同样垫 player_roll_3 的闷响。
     "seconds": 0.5, "batch": 8, "gain_db": -5.3, "head_db": -30, "max_ms": 320, "hold_ms": 210, "hp_hz": 90,
     "layers": [{"raw": "player_roll_3", "head_db": -30, "gain_db": -5}],
     "text": "An empty suit of plate armor rolling over once on flagstones: a short tumbling rattle of heavy steel "
             "plates with a scrape, ending in a dull thud, about a third of a second long, starting instantly. Dry, "
             "short one-shot game sound. No voice, no ringing, no reverb."},
    {"file": "player_roll_3", "id": "sfx_player_roll", "group": "玩家死亡", "what": "打滚 · 闷的三下（身体为主）+ 一点甲片",
     # 79% 的能量在 150 Hz–1 kHz：三下闷的磕碰，是身体。上面叠一点 player_roll_1 的甲片（只留 1.5 kHz 以上，低 9 dB）。
     "seconds": 0.5, "batch": 8, "head_db": -30, "max_ms": 320, "hold_ms": 210, "hp_hz": 90,
     "layers": [{"raw": "player_roll_1", "head_db": -10, "gain_db": -9, "hp_hz": 1500}],
     "text": "A heavy iron helmet and shoulder plates rolling over once on a stone floor: a brief clunky tumble of "
             "thick metal, a few quick dull knocks and a short scrape, about a third of a second long, starting "
             "instantly. Dry, short one-shot game sound. No voice, no ringing, no reverb."},
    {"file": "player_last_breath_1", "id": "sfx_player_last_breath", "group": "玩家死亡", "what": "咽气 · 盔甲里的小蒸汽机熄火，叹出最后一口汽",
     # 主峰从 492 Hz 一路掉到 192 Hz（引擎转速掉下去），中间一段重心升到 3.7 kHz（那一声汽），约 1.5 秒收完。
     # 「呼气」我做成了蒸汽泄出来的一声叹，不是人声：机械骑士，而且模型出人声不稳。
     "seconds": 2.0, "batch": 8, "head_db": -40, "hp_hz": 70, "fade_out_ms": 120,
     "text": "A small steam engine inside a suit of armor dying: the engine sputters twice, winds down in pitch and "
             "stops, followed by one long, soft, tired sigh of steam escaping and fading out. Sad and final. Dry, "
             "close, no voice, no music, no reverb."},
    {"file": "player_last_breath_2", "id": "sfx_player_last_breath", "group": "玩家死亡", "what": "备选，没进游戏 · 发条心脏停下（有一个 8.3 kHz 的尖音）",
     # 87% 的能量在 4 kHz 以上，是一个 8.3 kHz 的清楚尖音（清晰度 0.45）响了 1.5 秒：刺耳。留作备选。
     "seconds": 2.0, "batch": 8, "hold": True, "hp_hz": 60,
     "text": "A clockwork heart stopping: a slowing mechanical tick and a low motor hum winding down to silence, then a "
             "single gentle hiss of pressure releasing like a last exhale. Quiet, sad, final. Dry, close, no voice, "
             "no music, no reverb."},
    # -- 开场站起
    {"file": "knight_standup_1", "id": "sfx_knight_standup", "group": "开场站起", "what": "备选，没进游戏 · 吱呀一声，0.37 秒处一脚踏实（只有 0.75 秒）",
     # 结构对（吱呀 → 站定的一脚 + 甲片），但只有 0.75 秒，而且「撑起来」那一段几乎是空的（比那一脚低 17–26 dB）。
     # 它的那一脚拿去给成品 knight_standup 用了；自己留作备选。
     "seconds": 1.2, "batch": 8, "hold": True, "head_db": -40, "hp_hz": 60,
     "text": "A knight in heavy plate armor pushing himself up from the ground and standing: creaking metal joints and "
             "a strained hydraulic piston hiss as he rises, then one firm metallic stomp as he stands upright. About "
             "one second. Dry, close, no voice, no grunt, no music, no reverb."},
    {"file": "knight_standup_2", "id": "sfx_knight_standup", "group": "开场站起", "what": "（只当素材用）伺服一路转上去",
     # 前 600 ms 是伺服和钢板一路升上去的声音（撑起来），很好；但最后「站定」那一下是 0.95 秒处一声又尖又亮的咔
     # （300 Hz 以下比它低 40 dB），不是一脚踏实。所以只取它前 660 ms，站定换成 knight_standup_1 的那一脚。
     "seconds": 1.2, "batch": 8, "layer_only": True,
     "text": "A heavy armored machine getting up from the floor: a short servo whirr and groaning steel plates "
             "straightening, ending with a solid boot stomp and a small latch click. About one second. Dry, close, no "
             "voice, no music, no reverb."},
    # 成品：knight_standup_2 的「撑起来」（前 660 ms）+ knight_standup_1 的「站定」的那一脚。
    # 第一版那一脚落在 0.70 秒（代码还没接时我自己定的）。接进去以后对了代码：骑士站起来用 1.1 秒（MAP.intro.riseSec），
    # 1.3 秒冲出去——那一脚早了 0.4 秒，人还没站直就「咚」了。所以把「撑起来」放慢到 0.66 倍（拉到 1 秒，音高低 7 个半音，
    # 伺服听起来更重），那一脚挪到 1.05 秒：快站直的时候落地，甲片的余响在 1.3 秒起跑前收完。
    {"file": "knight_standup", "id": "sfx_knight_standup", "group": "开场站起", "what": "站起 · 伺服一路转上去撑起身，1.05 秒处一脚踏实",
     "from": {"raw": "knight_standup_2", "at_ms": 32, "len_ms": 660, "pre_ms": 0}, "speed": 0.66,
     "seconds": 0.66, "batch": 8, "head_db": -70, "tail_db": -70, "hp_hz": 60, "fade_in_ms": 15, "max_ms": 1400, "hold_ms": 1260,
     "layers": [{"raw": "knight_standup_1", "head_db": -30, "skip_ms": 330, "delay_ms": 930, "gain_db": 4}],
     "text": "（不是单独生成的：knight_standup_2 的前 660 ms + knight_standup_1 从 330 ms 起的那一脚）"},
    {"file": "knight_dash_off_1", "id": "sfx_knight_dash_off", "group": "开场站起", "what": "起跑 · 一脚蹬地，脚跟的小火箭「呼」地喷出去",
     # 蹬地那一下好（前 140 ms，51% 的能量在 150 Hz 以下），但后面喷火的呼啸比它低 14–27 dB，等于没有。
     # 所以叠两层：knight_dash_off_jet（单出的一声喷射，250 ms，低 3 dB，晚 40 ms）和 gauge_ignite_3 的气声
     # （只留 1.5 kHz 以上，低 7 dB；低 11 dB 时 4 kHz 以上只有 3%，听不出火）：蹬地之后紧跟一声往外喷的「呼」。
     "seconds": 0.8, "batch": 8, "head_db": -30, "max_ms": 600, "hold_ms": 380, "hp_hz": 60,
     "layers": [{"raw": "knight_dash_off_jet", "head_db": -20, "gain_db": -3, "delay_ms": 40, "hp_hz": 120},
                {"raw": "gauge_ignite_3", "head_db": -30, "gain_db": -7, "delay_ms": 40, "hp_hz": 1500}],
     "text": "An armored boot stomping hard on stone and a small rocket thruster in the heel igniting: a solid stomp "
             "immediately followed by a sharp fiery whoosh bursting out and trailing off fast. Punchy, energetic, "
             "starts instantly. Dry one-shot game sound, no voice, no rumble, no reverb."},
    {"file": "knight_dash_off_2", "id": "sfx_knight_dash_off", "group": "开场站起", "what": "备选，没进游戏 · 只有一脚蹬地，没有喷火",
     # 蹬地之后是很轻的低频尾巴（重心 290 Hz），没有喷火的声音。留作备选。
     "seconds": 0.8, "batch": 8, "hold": True, "head_db": -30, "max_ms": 750, "hold_ms": 500, "hp_hz": 70,
     "text": "A jet boot kick-off: a hard metal foot scrape and stomp on flagstones, then a quick burst of flame like a "
             "blowtorch flaring into a whoosh that speeds away. Punchy, starts instantly. Dry one-shot game sound, no "
             "voice, no rumble, no reverb."},
    # knight_dash_off_1 的蹬地好，但后面喷火的呼啸很弱（比蹬地低 14–27 dB）；knight_dash_off_2 干脆没有。
    # 模型一条里往往只做好一件事，所以喷火单出一条当垫层。
    {"file": "knight_dash_off_jet", "id": "sfx_knight_dash_off", "group": "开场站起", "what": "（只当垫层用）脚跟小火箭喷一下",
     "seconds": 0.6, "batch": 8, "layer_only": True,
     "text": "A small rocket thruster firing one short burst: a sharp, fierce fiery whoosh that starts instantly at "
             "full force and trails away within half a second, like a blowtorch flare with a jet roar. Dry, no pop, "
             "no rumble, no voice, no reverb."},
    # -- 连击升档：连击到 25 / 50 / 100 / 200 / 500 各响一次，代码按档位升调，所以要一个音、音高清楚
    {"file": "combo_tier_1", "id": "sfx_combo_tier", "group": "连击升档", "what": "备选，没进游戏 · 小铜钟（音高在 5 kHz，太尖）",
     "seconds": 0.8, "batch": 8, "hold": True, "head_db": -30, "max_ms": 600, "hold_ms": 300, "hp_hz": 200,
     "text": "A bright, triumphant single strike on a small brass bell with a blacksmith's hammer: one clear ringing "
             "ding with a sparkling metallic shimmer, starting instantly and fading in half a second. One note only. "
             "Dry, no melody, no voice, no reverb."},
    {"file": "combo_tier_2", "id": "sfx_combo_tier", "group": "连击升档", "what": "备选，没进游戏 · 咔一下接一声铮（音高不清楚）",
     "seconds": 0.8, "batch": 8, "hold": True, "head_db": -30, "max_ms": 600, "hold_ms": 300, "hp_hz": 200,
     "text": "A video game combo milestone sound: a quick bright metallic cha-ching, a ratchet click followed at once "
             "by a clear ringing steel chime, one note, exciting and rewarding, half a second. Dry, no melody, no "
             "voice, no reverb."},
    # 第一轮两条都不能直接用：combo_tier_1 的音高在 5 kHz（D#8），太尖，放慢两个八度又只剩 4.5 kHz 以下、不亮了；
    # combo_tier_2 是咔一下 + 铮，音高不清楚（清晰度 0.19）。零件拾取那次的经验：写有固定音高的金属乐器（钟琴的音条、
    # 钢的音条）出来稳定落在 G6 附近，离要对的 E6 只差几个半音。照这个重出两条。
    {"file": "combo_tier_3", "id": "sfx_combo_tier", "group": "连击升档", "what": "连击升档 · 钟琴大钢条的一声「叮」，对到 E6",
     # 出来是 D7（2362 Hz），音高很清楚（清晰度 0.75），约 380 ms 掉 20 dB。
     # 对到 E6（1318.5 Hz，主战斗曲是 E 小调；零件拾取是 G6，回血是 B5，凑起来是 E 小三和弦）：整体放慢到 0.56 倍。
     # 放慢以后钟变大、变厚，但亮的部分也跟着掉下来，所以先叠一层自己高八度的（speed 2.0，低 9 dB）再一起放慢：
     # 成品是 E6 + E7 两个八度，下面厚、上面亮。代码往上升调时从 E6 起，升一个八度也才 2.6 kHz，不刺耳。
     "seconds": 0.8, "batch": 8, "head_db": -30, "max_ms": 700, "hold_ms": 350, "hp_hz": 200,
     "layers": [{"raw": "combo_tier_3", "head_db": -30, "speed": 2.0, "gain_db": -9}],
     "tune_hz": 1318.51, "tune_from": [2200.0, 2500.0],
     "text": "A bright, triumphant single note struck on a large steel glockenspiel bar with a hard mallet: one clear "
             "ringing ding with sparkle, starting instantly at full volume and ringing for half a second. One note "
             "only. Dry, no melody, no second note, no voice, no reverb."},
    {"file": "combo_tier_4", "id": "sfx_combo_tier", "group": "连击升档", "what": "备选，没进游戏 · 只有 50 ms 的一声尖的嗒",
     "seconds": 0.8, "batch": 8, "hold": True, "head_db": -30, "max_ms": 600, "hold_ms": 300, "hp_hz": 200,
     "text": "A blacksmith's small hammer striking a steel chime bar: one bright, clear, ringing note with a tiny "
             "ratchet click right at the start, rewarding and exciting, ringing for half a second. One note only. "
             "Dry, no melody, no second note, no voice, no reverb."},
    # -- 火箭冲刺改造
    {"file": "magnet_pull_1", "id": "sfx_magnet_pull", "group": "火箭冲刺改造", "what": "（只当素材用）一把零件哗啦的三簇声",
     # 出来是三簇零件的哗啦声，一簇比一簇小（最响的在最前面）：是「撒出去」，不是「吸回来」。
     # 倒过来放正好：小的一簇 → 大的一簇，越来越响、越来越密，就是往回吸。见下面的成品 magnet_pull。
     "seconds": 0.8, "batch": 8, "layer_only": True,
     "text": "A big handful of small metal parts, nuts, bolts and gears, being sucked through the air by a strong "
             "magnet and snapping onto a steel plate: a fast rising suction whoosh full of tiny metallic rattles and "
             "clicks rushing closer, ending in a quick cluster of clacks. About half a second. Dry one-shot game "
             "sound, no voice, no reverb."},
    {"file": "magnet_pull_2", "id": "sfx_magnet_pull", "group": "火箭冲刺改造", "what": "（只当垫层用）电磁铁的嗡声",
     # 整条是一个 179 Hz 的稳定嗡声，没有零件声。小声垫在成品下面当「磁铁通电」的底。
     "seconds": 0.8, "batch": 8, "layer_only": True,
     "text": "A powerful electromagnet switching on and pulling in a shower of loose scrap metal: a short rising hum "
             "and inward whoosh with dozens of small clinks converging, ending with a tight clatter as they stick. "
             "About half a second. Dry one-shot game sound, no voice, no reverb."},
    # 成品：magnet_pull_1 的前 420 ms 倒放（零件越吸越密、越来越响，前 150 ms 淡入），吸到头的那一刻接上它正着放的
    # 第一簇（一把零件啪地贴到身上，约 140 ms），下面垫电磁铁的嗡声（低 7 dB；低 14 dB 时 1 kHz 以下只占 1%，等于没垫）。总长约 0.6 秒。
    {"file": "magnet_pull", "id": "sfx_magnet_pull", "group": "火箭冲刺改造", "what": "吸零件 · 一把零件越吸越近，啪地贴回身上",
     "from": {"raw": "magnet_pull_1", "at_ms": 21, "len_ms": 420, "pre_ms": 0}, "reverse": True,
     "seconds": 0.42, "batch": 8, "head_db": -70, "tail_db": -70, "fade_in_ms": 150, "max_ms": 620, "hold_ms": 540, "hp_hz": 150,
     "layers": [{"raw": "magnet_pull_1", "head_db": -12, "gain_db": -1, "delay_ms": 415},
                {"raw": "magnet_pull_2", "head_db": -30, "gain_db": -7}],
     "text": "（不是单独生成的：magnet_pull_1 的前 420 ms 倒放 + 它正放的第一簇 + magnet_pull_2 的嗡声）"},
    # 回血：会密集重复，要很短、很轻、起音软、有清楚的音高（和零件拾取的 G6 凑成一个和弦，见处理时的 tune_hz）
    {"file": "heal_tick_1", "id": "sfx_heal_tick", "group": "火箭冲刺改造", "what": "回血 · 拇指琴轻轻一拨，对到 B5",
     # 出来是 D4（294 Hz），音高非常清楚（清晰度 0.96），但太低、太长（275 ms 才掉 20 dB）。
     # 整体加快到 3.36 倍对到 B5（987.8 Hz）：长度缩到 140 ms 以内，是又短又圆的一声「叮」。
     # B5 是有意选的：零件拾取是 G6、连击升档是 E6，和回血的 B5 凑成 E 小三和弦（主战斗曲的调），几种声音密集叠在一起不打架。
     "seconds": 0.5, "batch": 8, "gain_db": -2.7, "head_db": -30, "max_ms": 90, "hold_ms": 45, "hp_hz": 250, "fade_in_ms": 3, "lp_hz": 4000,
     "tune_hz": 987.77, "tune_from": [250.0, 340.0],
     "text": "One soft, warm note on a small wooden kalimba, gentle and round, a single short pluck, quiet. Dry, one "
             "note only, no melody, no reverb, no voice."},
    {"file": "heal_tick_2", "id": "sfx_heal_tick", "group": "火箭冲刺改造", "what": "回血 · 一滴水「啵」的一声，尾音落在 B5",
     # 60 ms 的一声「啵」，音高从 658 Hz 滑到 932 Hz（往上翘，听起来是「加」），99% 的能量在 150 Hz–1 kHz，很软。
     # 整体加快到 1.127 倍，让尾音落在 B5（988 Hz）上，和上面那条同一个音（加快 6% 时尾音只到 929 Hz）。
     "seconds": 0.5, "batch": 8, "head_db": -30, "max_ms": 90, "hold_ms": 45, "hp_hz": 200, "fade_in_ms": 3,
     "speed": 1.127,
     "text": "A single soft water-drop bloop with a gentle musical pitch, warm and round, very short and quiet. Dry, "
             "one drop only, no splash, no reverb, no voice."},
    {"file": "heal_tick_3", "id": "sfx_heal_tick", "group": "火箭冲刺改造", "what": "备选，没进游戏 · 小玻璃钟（2.5 kHz，偏高偏亮，前面有杂音）",
     # 音高在 2543 Hz，比另外两条高一个多八度，而且起音前有 75 ms 的杂音。留作备选。
     "seconds": 0.5, "batch": 8, "hold": True, "head_db": -8, "max_ms": 90, "hold_ms": 45, "hp_hz": 250,
     "text": "One gentle, soft tap on a small glass bell with a felt mallet: a quiet, warm, rounded ding, very short. "
             "Dry, one note only, no melody, no reverb, no voice."},
    # 冲击波倒吸：成熟做法是把爆炸倒放，正好收在撞击那一下上。这里倒放的就是游戏里过热爆炸自己的原始文件
    # （overheat_boom_1 开头最响的一段），所以「吸回来」和「炸出去」是同一个声音的正反两面；不花积分。
    # 倒放以后淡入（越吸越响），末尾停在原来起音的地方，紧接着垫一声砸在身上的闷响（大怪倒地那条的原始文件）。
    {"file": "shockwave_return", "id": "sfx_shockwave_return", "group": "火箭冲刺改造", "what": "冲击波倒吸 · 过热爆炸倒放，收在身上一声闷响",
     # 第一版吸了 0.64 秒才落到身上（代码还没接时我自己定的）。接进去以后对了代码：声音在环开始往回缩的那一刻放，
     # 环缩到骑士身上只用 0.3 秒（MODS.rocket.recall.returnSec）——闷响晚了 0.34 秒，环都到了声音还在吸。
     # 所以改成只倒放 300 ms，前 220 ms 淡入，闷响落在 0.30 秒。
     # 取的是原始文件 400–700 ms 这一段（爆炸最响、最平的地方）：取最开头 300 ms 的话，倒过来是先响后弱（−6 → −12 dB）再接闷响，
     # 不是越吸越响；这一段倒过来一路升到最响，直接撞上闷响。
     "from": {"raw": "overheat_boom_1", "at_ms": 400, "len_ms": 300, "pre_ms": 0}, "reverse": True,
     "batch": 8, "head_db": -70, "tail_db": -70, "fade_in_ms": 220,
     # 闷响 +4 dB：−1 dB 时它比吸回来那段最响处低 8 dB，成了尾巴；它应该是重音。
     "layers": [{"raw": "fall_big_4", "head_db": -30, "gain_db": 4, "delay_ms": 295}],
     "max_ms": 700, "hold_ms": 580, "hp_hz": 50, "seconds": 0.3,
     "text": "（不是生成的：overheat_boom_1 的原始文件倒放 + fall_big_4 的原始文件）"},
    {"file": "shockwave_return_gen", "id": "sfx_shockwave_return", "group": "火箭冲刺改造", "what": "备选，没进游戏 · 模型直接出的倒吸（只有一团低频，前 0.8 秒是空的）",
     # 原始文件前 0.8 秒几乎没声，76% 的能量在 150 Hz 以下：一团低频在最后鼓起来，听不出「吸回来」。留作备选。
     "seconds": 1.2, "batch": 8, "hold": True, "head_db": -50, "hp_hz": 50,
     "text": "A shockwave being sucked back in: a fast reversed explosion swelling from quiet to loud with rushing air "
             "pulled inward, ending abruptly in one heavy dull thump on metal armor. One second. Dry, no voice, no "
             "music, no reverb tail after the thump."},
    # -- 零档射击改造
    {"file": "gear_zero_1", "id": "sfx_gear_zero", "group": "零档射击改造", "what": "（只当垫层用）换挡杆落进空挡的一声「哐」",
     # 那一声「哐」有分量（300 Hz 以下和中频都足），但后面引擎降下来的部分只有 0.3 秒、很轻。给下面那条当「哐」。
     "seconds": 1.0, "batch": 8, "layer_only": True,
     "text": "A heavy gear lever being thrown into neutral: one solid mechanical clunk, then an engine quickly winding "
             "down, its whirring pitch dropping to a low idle hum and fading. About one second. Dry, close, no voice, "
             "no music, no reverb."},
    {"file": "gear_zero_2", "id": "sfx_gear_zero", "group": "零档射击改造", "what": "挂零档 · 哐地落进空挡，引擎转速一路掉下去",
     # 原始文件：前 120 ms 是小声，然后一声咔，后面是 700 ms 的引擎声。但那段引擎声的音高是平的（主峰一直在 240 Hz 上下），
     # 没有「降下来」。所以自己做滑音：咔之后 60 ms 起播放速度从 1 滑到 0.42（音高掉一个八度多，这一段也拉长到约 1 秒），
     # 再从 600 ms 起收音量。head_db −8 卡到那一声咔上；咔偏亮，下面垫 gear_zero_1 的「哐」（低 3 dB）加分量。
     "seconds": 1.0, "batch": 8, "head_db": -8, "max_ms": 1100, "hold_ms": 600, "hp_hz": 60,
     "glide": {"from": 1.0, "to": 0.42, "start_ms": 60},
     "layers": [{"raw": "gear_zero_1", "head_db": -8, "gain_db": -3}],
     "text": "A big machine disengaging its gears: a chunky metallic clack as the clutch releases, followed by a "
             "turbine spinning down, pitch falling smoothly to a quiet purr. About one second. Dry, close, no voice, "
             "no music, no reverb."},
    {"file": "zero_charge_1", "id": "sfx_zero_charge", "group": "零档射击改造", "what": "（只当素材用）一段平稳的机械嗡鸣",
     # 要的是「越来越高」，出来的是 2.2 秒音高和音量都不变的机械嗡鸣（十段的重心都在 1.5 kHz 上下）。
     # 模型不怎么听「steadily rising」。好在它平稳、频带宽（40 Hz–10 kHz 都有），正好当素材自己做滑音，见下面的成品。
     "seconds": 2.5, "batch": 8, "layer_only": True,
     "text": "An energy weapon charging up for two and a half seconds: a mechanical whine and electric hum that starts "
             "low and quiet and rises steadily in pitch and intensity the whole time, building tension, getting "
             "brighter and louder until the very end, then cutting off abruptly at its peak. No release, no shot, no "
             "explosion at the end. Dry, no voice, no music."},
    {"file": "zero_charge_2", "id": "sfx_zero_charge", "group": "零档射击改造", "what": "备选，没进游戏 · 只响了 0.3 秒就没了",
     # 要 2.5 秒一路升上去，出来是 0.3 秒的一声然后一路变小。留作备选。
     "seconds": 2.5, "batch": 8, "hold": True, "hp_hz": 60,
     "text": "A steam-powered cannon building pressure: a turbine spooling up from a low rumble to a high scream over "
             "two and a half seconds, steadily rising in pitch, with crackling electricity growing, ending at the "
             "highest point with no shot. Dry, no voice, no music, no explosion."},
    # 成品：zero_charge_1 的平稳段（1.94 秒，再往后它自己变小了）做滑音，播放速度从 0.42 按指数滑到 1.28（音高升 1.6 个八度），
    # 正好拉成 2.5 秒；同时音量从 −12 dB 升到满。结尾停在最高、最响的地方，不带发射（发射是 sfx_zero_shot）。
    # 2026-11-27：代码里蓄力从 2.5 秒改成 2 秒（MODS.zero.chargeSec），一进零档就开始蓄。声音也改成正好 2 秒：
    # 音高的起点和终点不变，只把素材取短（1.94 → 1.545 秒，滑音拉出来正好 2 秒）、引擎那层取短（3.25 → 2.6 秒）。
    # 2.5 秒那一版会在开火以后还多响半秒（代码只在离开零档时才停它）。
    {"file": "zero_charge", "id": "sfx_zero_charge", "group": "零档射击改造", "what": "蓄力 2 秒 · 机械嗡鸣一路升高、越来越响，停在最高处",
     "from": {"raw": "zero_charge_1", "at_ms": 60, "len_ms": 1545, "pre_ms": 0},
     "glide": {"from": 0.42, "to": 1.28}, "swell_db": -12, "exact_ms": 2000,
     # 这段嗡鸣最强的音在 62 Hz，升上去也才 80 Hz，小音箱上听不出「在升」。所以叠一层游戏自己的引擎循环音
     # （engine_loop 的前 3.25 秒，播放速度从 0.6 滑到 2.4，升两个八度，正好也是 2.5 秒）：是引擎被越拉越高的声音，
     # 它的泛音在几百到几千赫兹，升调听得清楚。
     "layers": [{"raw": "engine_loop", "head_db": -70, "take_ms": 2597, "glide": {"from": 0.6, "to": 2.4}, "gain_db": -2}],
     "seconds": 2.0, "batch": 8, "head_db": -70, "tail_db": -70, "hp_hz": 50, "fade_in_ms": 80, "fade_out_ms": 6,
     "text": "（不是单独生成的：zero_charge_1 的 60–2200 ms 做滑音）"},
    # 枪声：每秒 8 发连着放（间隔 125 ms），所以每发要收在 120 ms 以内、起音干脆、低频不堆
    {"file": "zero_shot_1", "id": "sfx_zero_shot", "group": "零档射击改造", "what": "单发 · 蒸汽铆钉枪，脆的一声",
     "seconds": 0.5, "batch": 8, "gain_db": -1.4, "head_db": -30, "max_ms": 120, "hold_ms": 55, "hp_hz": 120,
     "text": "A single shot from a heavy steam-powered rivet gun: one sharp, snappy crack with a tight punchy thump and "
             "a tiny mechanical click, starting instantly at full volume and over in a tenth of a second. Very short, "
             "dry, crisp. One shot only. No echo, no tail, no ricochet, no reverb, no voice."},
    {"file": "zero_shot_2", "id": "sfx_zero_shot", "group": "零档射击改造", "what": "备选，没进游戏 · 气动弩炮（只有 26 ms 的一声啪，太薄）",
     "seconds": 0.5, "batch": 8, "hold": True, "head_db": -30, "max_ms": 120, "hold_ms": 55, "hp_hz": 120,
     "text": "One shot from a compact pneumatic bolt rifle: a hard, crisp pop with a quick metallic snap of the action, "
             "starting instantly at full volume and over in a tenth of a second. Very short, dry, punchy. One shot "
             "only. No echo, no tail, no ricochet, no reverb, no voice."},
    {"file": "zero_shot_3", "id": "sfx_zero_shot", "group": "零档射击改造", "what": "单发 · 带机械套筒的线圈手枪",
     "seconds": 0.5, "batch": 8, "gain_db": -0.9, "head_db": -30, "max_ms": 120, "hold_ms": 55, "hp_hz": 120,
     "text": "A single round fired from a coil pistol with a mechanical slide: a tight, bright crack with a short "
             "punch, starting instantly at full volume and over in a tenth of a second. Very short, dry, crisp. One "
             "shot only. No echo, no tail, no ricochet, no reverb, no voice."},
    {"file": "zero_shot_4", "id": "sfx_zero_shot", "group": "零档射击改造", "what": "单发 · 蒸汽铆钉枪（同一写法的另一条）",
     "seconds": 0.5, "batch": 8, "head_db": -12, "max_ms": 120, "hold_ms": 55, "hp_hz": 120,
     "text": "A single shot from a heavy steam-powered rivet gun: one sharp, snappy crack with a tight punchy thump and "
             "a tiny mechanical click, starting instantly at full volume and over in a tenth of a second. Very short, "
             "dry, crisp. One shot only. No echo, no tail, no ricochet, no reverb, no voice."},
    {"file": "bullet_time_in_1", "id": "sfx_bullet_time_in", "group": "零档射击改造", "what": "进子弹时间 · 像磁带机慢下来，音高一路往下掉",
     # 主峰从 568 Hz 一路掉到 290 Hz（十段里几乎每段都比前一段低），0.85 秒：就是「时间慢下来」。
     # 93% 的能量在 150 Hz–1 kHz，小音箱也听得见；下面垫 bullet_time_in_2 的低频（低 8 dB）给大音箱一点分量。
     "seconds": 1.0, "batch": 8, "head_db": -40, "hp_hz": 45, "fade_out_ms": 80,
     "layers": [{"raw": "bullet_time_in_2", "head_db": -30, "gain_db": -8}],
     "text": "Time slowing down: a deep whoosh sweeping downward in pitch like a tape machine slowing to a crawl, air "
             "being sucked away, ending in a low muffled hum. About one second. Smooth, dramatic, no impact, no "
             "voice, no music."},
    {"file": "bullet_time_in_2", "id": "sfx_bullet_time_in", "group": "零档射击改造", "what": "（只当垫层用）往下掉的低频",
     # 86% 的能量在 150 Hz 以下，单用的话小音箱上几乎没声。给上面那条垫底。
     "seconds": 1.0, "batch": 8, "layer_only": True,
     "text": "A slow-motion activation sound: a quick inward suck followed by a heavy pitch drop, the sound bending "
             "down and becoming muffled as if underwater. About one second. Smooth, dramatic, no impact, no voice, "
             "no music."},
    {"file": "bullet_time_out_1", "id": "sfx_bullet_time_out", "group": "零档射击改造", "what": "备选，没进游戏 · 模型直接出的退出声（音高没有往上，也没有末尾那一下）",
     # 要的是「拉回来」，出来是 0.9 秒平的低频（76% 在 150 Hz 以下，四段重心 141 / 175 / 98 / 68 Hz，还在往下走）。留作备选。
     "seconds": 1.0, "batch": 8, "hold": True, "head_db": -50, "hp_hz": 40,
     "text": "Time snapping back to normal speed: a muffled low hum quickly rising in pitch like a tape machine "
             "speeding back up, a fast upward whoosh that ends with a crisp, bright snap. Under one second. No voice, "
             "no music, no reverb tail."},
    # 成品：把「进」的那条倒过来放，再加快 1.3 倍：音高从 290 Hz 一路升回去（加快后约 380 → 740 Hz）、越来越响，
    # 0.5 秒，末尾干脆地停住。进和出是同一个声音的正反两面，一听就知道是一对。不花积分。
    # 只取原始文件 190 ms 以后的部分：它前 200 ms 是鼓起来的，整条倒放的话末尾会先掉 14 dB 再停，不干脆；
    # 从最响处切，倒放以后正好停在最响的地方。
    {"file": "bullet_time_out", "id": "sfx_bullet_time_out", "group": "零档射击改造", "what": "出子弹时间 · 「进」的那条倒放加快，音高一路拉回来",
     "from": {"raw": "bullet_time_in_1", "at_ms": 190, "len_ms": 650, "pre_ms": 0}, "reverse": True, "speed": 1.3,
     "seconds": 0.84, "batch": 8, "head_db": -70, "tail_db": -70, "hp_hz": 45, "fade_in_ms": 120, "fade_out_ms": 10,
     "text": "（不是单独生成的：bullet_time_in_1 倒放、加快到 1.3 倍）"},
    # -- 过热斩击改造
    {"file": "dash_slash_1", "id": "sfx_dash_slash", "group": "过热斩击改造", "what": "冲刺斩 · 火箭一喷，长长的一刀带一声铮",
     # 前 250 ms 是满的呼啸，重心从 0.7 kHz 一路升到 3.5 kHz，收在 4.2 kHz 的一声「铮」上。head_db −10 卡掉开头 25 ms 的小声。
     "seconds": 0.6, "batch": 8, "gain_db": -2.1, "head_db": -10, "max_ms": 480, "hold_ms": 300, "hp_hz": 120,
     "text": "A rocket-powered sword dash: a short fierce jet burst and a long, fast blade whoosh slicing through the "
             "air with a sharp metallic shing at the end. Fast, aggressive, starts instantly, under half a second. "
             "Dry one-shot game sound, no impact, no voice, no reverb."},
    {"file": "dash_slash_2", "id": "sfx_dash_slash", "group": "过热斩击改造", "what": "冲刺斩 · 大剑高速突进，厚的呼啸 + 钢的亮音",
     # 厚的呼啸（44% 在 150 Hz–1 kHz）上面一直带着钢的亮音（41% 在 4 kHz 以上，主峰 5.6 kHz）。
     "seconds": 0.6, "batch": 8, "head_db": -10, "max_ms": 480, "hold_ms": 300, "hp_hz": 120,
     "text": "A knight lunging forward at high speed with a greatsword: a heavy rushing whoosh with a bright steel ring "
             "as the blade cuts. Fast, aggressive, starts instantly, under half a second. Dry one-shot game sound, no "
             "impact, no voice, no reverb."},
    # 连锁斩的每一跳：会连放，和枪声一样要短、起音干脆
    {"file": "chain_slash_1", "id": "sfx_chain_slash", "group": "过热斩击改造", "what": "备选，没进游戏 · 薄刃的一划（81% 在 4 kHz 以上，太薄）",
     "seconds": 0.5, "batch": 8, "hold": True, "head_db": -30, "max_ms": 160, "hold_ms": 70, "hp_hz": 200,
     "text": "One very fast sword slash: a tight, sharp shwip of a thin blade cutting through the air with a bright "
             "metallic edge, starting instantly and over in a tenth of a second. Very short, crisp, dry. One slash "
             "only. No impact, no echo, no reverb, no voice."},
    {"file": "chain_slash_2", "id": "sfx_chain_slash", "group": "过热斩击改造", "what": "连锁斩的一跳 · 闪电般的一刀，有身体也有刃的亮",
     "seconds": 0.5, "batch": 8, "gain_db": -1.1, "head_db": -4, "max_ms": 160, "hold_ms": 75, "hp_hz": 200,
     "text": "A single lightning-quick katana cut: a thin, high, razor-sharp slicing whoosh with a short steel ring, "
             "starting instantly and over in a tenth of a second. Very short, crisp, dry. One slash only. No impact, "
             "no echo, no reverb, no voice."},
    {"file": "chain_slash_3", "id": "sfx_chain_slash", "group": "过热斩击改造", "what": "备选，没进游戏 · 「呲」的一下（92% 在 4 kHz 以上，重心 8 kHz）",
     "seconds": 0.5, "batch": 8, "hold": True, "head_db": -30, "max_ms": 160, "hold_ms": 70, "hp_hz": 200,
     "text": "One quick blade strike slicing clean through thin metal: a short sharp slash with a crisp tsing as the "
             "edge passes through, starting instantly and over in a tenth of a second. Very short, crisp, dry. One "
             "slash only. No echo, no reverb, no voice."},
    {"file": "chain_slash_4", "id": "sfx_chain_slash", "group": "过热斩击改造", "what": "备选，没进游戏 · 一个 4.7 kHz 的清楚音高，连放像敲铃",
     "seconds": 0.5, "batch": 8, "hold": True, "head_db": -30, "max_ms": 160, "hold_ms": 70, "hp_hz": 200,
     "text": "One very fast sword slash: a tight, sharp shwip of a thin blade cutting through the air with a bright "
             "metallic edge, starting instantly and over in a tenth of a second. Very short, crisp, dry. One slash "
             "only. No impact, no echo, no reverb, no voice."},
    # 第一轮四条里只有 chain_slash_2 又有身体又有刃的亮（40% 在 150 Hz–1 kHz、45% 在 4 kHz 以上）；
    # 1、3 两条 80–90% 的能量在 4 kHz 以上，连着放会嘶嘶的；4 是一个 4.7 kHz 的清楚音高，连放像敲铃。照第 2 条的写法再出两条。
    {"file": "chain_slash_5", "id": "sfx_chain_slash", "group": "过热斩击改造", "what": "连锁斩的一跳 · 同一写法的第二条",
     "seconds": 0.5, "batch": 8, "head_db": -8, "max_ms": 160, "hold_ms": 75, "hp_hz": 200,
     "text": "A single lightning-quick katana cut: a thin, high, razor-sharp slicing whoosh with a short steel ring, "
             "starting instantly and over in a tenth of a second. Very short, crisp, dry. One slash only. No impact, "
             "no echo, no reverb, no voice."},
    {"file": "chain_slash_6", "id": "sfx_chain_slash", "group": "过热斩击改造", "what": "连锁斩的一跳 · 同一写法的第三条",
     # 原始文件的呼啸是鼓起来的（100 ms 才到顶），head_db −5 卡到快到顶的地方，不然连放时每一刀都慢半拍。
     "seconds": 0.5, "batch": 8, "gain_db": -1.0, "head_db": -5, "max_ms": 160, "hold_ms": 75, "hp_hz": 200,
     "text": "A single lightning-quick katana cut: a thin, high, razor-sharp slicing whoosh with a short steel ring, "
             "starting instantly and over in a tenth of a second. Very short, crisp, dry. One slash only. No impact, "
             "no echo, no reverb, no voice."},
    {"file": "chain_finisher_1", "id": "sfx_chain_finisher", "group": "过热斩击改造", "what": "收尾 · 钢的呼啸扫一整圈，紧跟一记重的冲击",
     # 这一条是一大团又厚又重的声音（100–400 ms 低频一直是满的），是那一记冲击；但刀扫一圈的呼啸不明显。
     # chain_finisher_2 正相反：全是 2 kHz 以上的钢的呼啸、没有分量。所以让它先响 120 ms（低 5 dB），再接上这一条：
     # 先是刀扫过来，然后重的一下。
     # 接进游戏以后对了代码：声音在大斩那一刻放，同时卡帧 7 帧（约 0.12 秒）。前面那 0.12 秒的呼啸正好盖住卡帧；
     # 但第一版重的那一下是慢慢鼓起来的（到 0.35 秒才最响），卡帧放开、冲击环炸出去的时候声音还没到。
     # head_db 从 −22 改成 −10（卡到快到顶的地方），低频那层从 230 ms 提前到 130 ms：重的一下从 0.12 秒起就是满的。
     "seconds": 1.2, "batch": 8, "head_db": -10, "max_ms": 950, "hold_ms": 650, "hp_hz": 45,
     # 第二层：过热爆炸变体 2 的原始文件（66% 的能量在 150 Hz 以下），低 7 dB，落在冲击那一下上：150 Hz 以下原来只有 11%，
     # 技能的最后一击不够沉。用的是玩家自己过热爆炸的低频，和「过热斩击」是一家的。
     "layers": [{"raw": "chain_finisher_2", "head_db": -22, "gain_db": -5, "delay_ms": -120},
                {"raw": "overheat_boom_2", "head_db": -20, "gain_db": -7, "delay_ms": 130}],
     "text": "A huge 360-degree spinning sword slash: a wide, heavy blade whoosh sweeping all the way around, "
             "immediately followed by a massive metallic impact and a shockwave burst. Powerful and final. About one "
             "second. Dry, no voice, no music, no long rumble."},
    {"file": "chain_finisher_2", "id": "sfx_chain_finisher", "group": "过热斩击改造", "what": "（只当垫层用）大剑旋斩的钢的呼啸",
     # 64% 的能量在 4 kHz 以上、1 kHz 以下是 0：只有刃的呼啸，没有冲击。给上面那条当前面的「扫一圈」。
     "seconds": 1.2, "batch": 8, "layer_only": True,
     "text": "A finishing spin attack with a greatsword: a rising circular swoosh of steel, then one enormous clanging "
             "hit with a burst of energy blasting outward. Powerful and final. About one second. Dry, no voice, no "
             "music, no long rumble."},
    # -- 世界地图
    {"file": "map_hover_1", "id": "sfx_map_hover", "group": "世界地图", "what": "地图悬停 · 小铜开关轻轻一拨",
     # 50 ms 的一声小「嗒」。开头很亮（重心 6.5 kHz），加 6 kHz 低通收一点：界面里的 sfx_ui_move 重心在 10 kHz，
     # 地图悬停比它低一点、软一点，两个不撞。
     "seconds": 0.5, "batch": 8, "head_db": -20, "max_ms": 50, "hold_ms": 22, "hp_hz": 200, "lp_hz": 6000,
     "text": "One tiny, soft click of a small brass switch: a single quiet, dull mechanical tick, very short. Dry. One "
             "click only, no ringing, no reverb, no voice."},
    {"file": "map_hover_2", "id": "sfx_map_hover", "group": "世界地图", "what": "备选，没进游戏 · 不是一声嗒（0.3 秒的低频）",
     "seconds": 0.5, "batch": 8, "hold": True, "head_db": -20, "max_ms": 50, "hold_ms": 20, "hp_hz": 200,
     "text": "A small brass compass needle snapping to a notch: one tiny soft tock, muted and quiet, very short. Dry. "
             "One click only, no ringing, no reverb, no voice."},
    {"file": "map_select_1", "id": "sfx_map_select", "group": "世界地图", "what": "地图选定 · 铜拉杆锁进位，结实的一声 + 一点铜的亮音",
     # 一上来就到顶的一声「咔哒」，71% 的能量在 1–4 kHz，约 70 ms 掉 20 dB。比悬停长三倍、厚得多：悬停是「碰到了」，这个是「定了」。
     "seconds": 0.5, "batch": 8, "head_db": -8, "max_ms": 180, "hold_ms": 100, "hp_hz": 120,
     "text": "A brass lever locking into place on an old map table: one firm, satisfying clunk with a small bright ping "
             "of brass, short, starting instantly. Dry one-shot interface sound, no voice, no reverb."},
    {"file": "map_select_2", "id": "sfx_map_select", "group": "世界地图", "what": "备选，没进游戏 · 铁印章（起音前有 75 ms 的杂音，又薄又亮）",
     "seconds": 0.5, "batch": 8, "hold": True, "head_db": -30, "max_ms": 200, "hold_ms": 110, "hp_hz": 120,
     "text": "A heavy metal stamp pressed onto a parchment map: a solid thunk with a quick latch click and a faint "
             "ring, short, starting instantly. Dry one-shot interface sound, no voice, no reverb."},
    {"file": "stage_clear_1", "id": "sfx_stage_clear", "group": "世界地图", "what": "备选，没进游戏 · 只有一声和弦（没有上行的乐句）",
     "seconds": 2.5, "batch": 8, "hold": True, "head_db": -40, "hp_hz": 40,
     "text": "A short triumphant victory sting for clearing a stage: a bold brass fanfare of three quick rising notes "
             "ending on a bright sustained major chord with an anvil strike and a cymbal, heroic rock-orchestra "
             "style, two seconds long with a clean ending. No vocals, no drum intro."},
    {"file": "stage_clear_2", "id": "sfx_stage_clear", "group": "世界地图", "what": "过关 · 铜管上行的短句，收在大和弦上（D 大调）",
     # 出来是 C 大调的一句上行：G4 → C5 → G5，收在 C5 上（十段的主峰 394 / 522 / 783 / 522 Hz），音准对（偏 −3 音分）。
     # 整体升两个半音到 D 大调（C5 → D5 = 587.3 Hz，加快到 1.12 倍）：通关的尾声 music_victory 就是 D 大调，
     # 主菜单是 D 小调，主战斗曲 E 小调接 D 大调也是摇滚里常见的走法。升两个半音对铜管的音色影响很小。
     "seconds": 2.5, "batch": 8, "head_db": -40, "hp_hz": 60, "fade_out_ms": 200,
     "tune_hz": 587.33, "tune_from": [480.0, 560.0],
     "text": "Stage clear jingle: heroic French horns and trumpets play a short rising phrase that resolves on a big "
             "major chord with a steam whistle toot and a hammer-on-anvil hit, two seconds, clean ending. No vocals."},
    # 地图界面的循环氛围：按查到的做法，循环里不放显眼的单个事件（一循环就听出来），只要稳定的底
    {"file": "amb_map", "id": "amb_map", "group": "世界地图", "what": "地图氛围（循环）· 远处机械城堡的轰鸣",
     # 成品不是这条原始文件本身，是 raw/audio/b2/sfx/amb_map.loop.wav：三层拼的 12 秒无缝循环，做法和量测见 tools/audio/b8_amb.py。
     "seconds": 12.0, "loop": True, "batch": 8,
     # 第一版（"Distant ambience of a gigantic mechanical castle heard from far away: a deep, steady, slow engine drone,
     # faint muffled rhythmic piston thuds far off, soft wind and a very quiet hiss of steam …"）63% 的能量在 20 Hz 以下、
     # 92% 在 80 Hz 以下，300 Hz 以上比它低 40 dB：小音箱上等于没声音。「deep / drone / gigantic / far away」把它推成了次低频。
     # 这一版不写这些词，写中频里听得见的东西（齿轮慢转的闷响、活塞的喘气、汽、风）。
     "text": "Ambience inside the courtyard of a huge clockwork fortress: a steady mid-range mechanical hum, slow "
             "muffled clanking of big gears turning, soft rhythmic chuffing of steam pistons, a faint hiss of steam "
             "and gentle wind. Even and continuous, calm and mysterious, clearly audible on small speakers, not a "
             "bass rumble. No sudden loud events, no voices, no music. Seamless loop."},

    # ---- 2026-11-25 第九批：村庄新手教学关（白天、晴天、温馨的中世纪小村练武场，和地牢反差大）。
    # Jacky：「多用多维度的提升一下这个质感，别随便做几个敷衍了事」。所以每个声音都按「撞击那一下 + 材质 + 余韵」分层做，
    # 带音高的统一到村庄音乐的 G 大调里（G 大调是主战斗曲 E 小调的关系大调）。第一轮全部先 hold，量过再定。
    # -- 木头人：草袋身子 + 铁桶头。分开出，自己叠（成熟做法：打击 = 身体 + 材质）
    {"file": "dummy_hit_1", "id": "sfx_dummy_hit", "group": "村庄教学", "what": "打木头人 · 刀砍上去的脆响 + 草袋闷响 + 铁桶头「当」",
     # 这条原始文件 61% 的能量在 1–4 kHz，是刀碰上去的那一下，不闷。下面垫 dummy_thump_1 的闷响（59% 在 150 Hz 以下），
     # 上面叠 dummy_bucket_1 的「当」（低 6 dB、晚 4 ms）。
     "seconds": 0.5, "batch": 9, "gain_db": -2.4, "head_db": -30, "max_ms": 220, "hold_ms": 100, "hp_hz": 60,
     "layers": [{"raw": "dummy_thump_1", "head_db": -30, "gain_db": 0},
                {"raw": "dummy_bucket_1", "head_db": -30, "gain_db": -6, "delay_ms": 4}],
     "text": "A wooden sword striking a tightly packed burlap sack of straw on a training dummy: one dull, soft, dense "
             "thump with a faint dry rustle of straw, starting instantly at full volume and over at once. Short, tight. "
             "No metal, no ringing, no lead-in. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "dummy_hit_2", "id": "sfx_dummy_hit", "group": "村庄教学", "what": "打木头人 · 草的沙沙 + 草捆闷响 + 铁皮桶「咚」",
     # 这条原始文件 53% 在 4 kHz 以上，是草的沙沙。下面垫 dummy_thump_2 的闷响（43% 在 150 Hz–1 kHz），
     # 上面叠 dummy_bucket_2 的铁皮桶「咚」（音高正好落在 D5，村庄音乐 G 大调里的音）。
     # 只垫 dummy_thump_2 时 150 Hz 以下只有 6%，比另外两个变体薄太多，再垫一点 dummy_thump_1（低 6 dB）。
     "seconds": 0.5, "batch": 9, "gain_db": -5.3, "head_db": -30, "max_ms": 220, "hold_ms": 100, "hp_hz": 60,
     "layers": [{"raw": "dummy_thump_2", "head_db": -12, "gain_db": 0},
                {"raw": "dummy_thump_1", "head_db": -30, "gain_db": -6},
                {"raw": "dummy_bucket_2", "head_db": -30, "gain_db": -4, "delay_ms": 3}],
     "text": "A sword hitting a straw-stuffed sackcloth training dummy: one heavy, muffled, padded whump with a short "
             "crunch of dry straw inside, starting instantly at full volume and over at once. Short, tight. No metal, "
             "no ringing, no lead-in. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "dummy_hit_3", "id": "sfx_dummy_hit", "group": "村庄教学", "what": "打木头人 · 主要是草袋（砍在身子上，铁桶只轻轻一响）",
     # 第三个变体：砍在草袋身子上，没碰到桶。主体是 dummy_thump_1 的闷响，叠一点草的沙沙（只留 1 kHz 以上），铁桶低 15 dB。
     "from": {"raw": "dummy_thump_1", "at_ms": 0, "len_ms": 400, "pre_ms": 0},
     "seconds": 0.5, "batch": 9, "head_db": -30, "max_ms": 220, "hold_ms": 100, "hp_hz": 60,
     "layers": [{"raw": "dummy_hit_2", "head_db": -30, "gain_db": -6, "hp_hz": 1000},
                {"raw": "dummy_bucket_1", "head_db": -30, "gain_db": -15, "delay_ms": 4}],
     "text": "（不是单独生成的：dummy_thump_1 + dummy_hit_2 的沙沙 + dummy_bucket_1）"},
    # 上面两条量下来都不是「闷」：第 1 条 61% 的能量在 1–4 kHz（是刀碰上去那一下），第 2 条 53% 在 4 kHz 以上（是草的沙沙）。
    # 草袋身子的闷响补两条，写「沙袋 / 草捆」这种本身就闷的东西。
    {"file": "dummy_thump_1", "id": "sfx_dummy_hit", "group": "村庄教学", "what": "（只当垫层用）一拳打进草填的沙袋",
     "seconds": 0.5, "batch": 9, "layer_only": True,
     "text": "A heavy punch into a hanging burlap sandbag stuffed with straw: one deep, soft, muffled whump, padded and "
             "dull, with a faint dry straw crunch, starting instantly and over within a quarter second. No metal, no "
             "ringing, no lead-in. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "dummy_thump_2", "id": "sfx_dummy_hit", "group": "村庄教学", "what": "（只当垫层用）木剑砸在草捆上",
     "seconds": 0.5, "batch": 9, "layer_only": True,
     "text": "A wooden practice sword thumping into a tightly bound hay bale: one soft, low, padded thud and a short "
             "rustle of hay, starting instantly and over within a quarter second. No metal, no ringing, no lead-in. "
             "Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "dummy_bucket_1", "id": "sfx_dummy_hit", "group": "村庄教学", "what": "（只当垫层用）铁桶头「当」的一声 1",
     "seconds": 0.5, "batch": 9, "layer_only": True,
     "text": "A sword glancing off an old dented iron bucket worn as a training dummy's helmet: one short, hollow, "
             "bright metallic clang, quickly damped, starting instantly at full volume. One hit only. No lead-in. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "dummy_bucket_2", "id": "sfx_dummy_hit", "group": "村庄教学", "what": "（只当垫层用）铁桶头「当」的一声 2",
     "seconds": 0.5, "batch": 9, "layer_only": True,
     "text": "A stick knocking an empty tin pail hanging on a post: one quick hollow tonk with a short tinny ring, "
             "damped within a quarter of a second, starting instantly at full volume. One hit only. No lead-in. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "dummy_break_1", "id": "sfx_dummy_break", "group": "村庄教学", "what": "木头人碎了 · 木桩断 + 草散开 + 铁桶落地",
     # 木桩「咔」地断那一下很好，但后面草散开、铁桶落地比它低 25 dB，等于没有：60 ms 以后整体抬 10 dB，
     # 再在 180 ms 处叠 dummy_bucket_roll（铁桶落地「哐」+ 滚一下）。这一层先压 13 dB：后面整体抬 10 dB 以后，
     # 落地那一下比断裂那一下低 3 dB（第一版只压 3 dB，抬完反而比断裂响 7 dB，成了主角）。
     "seconds": 1.0, "batch": 9, "head_db": -30, "max_ms": 950, "hold_ms": 650, "hp_hz": 70,
     "tail_lift": {"from_ms": 60, "db": 10, "ramp_ms": 30},
     "layers": [{"raw": "dummy_bucket_roll", "head_db": -30, "gain_db": -13, "delay_ms": 180}],
     "text": "A straw-stuffed wooden training dummy smashed apart by a sword: a sharp crack of the wooden post "
             "snapping, a soft burst of dry straw scattering, then an iron bucket dropping onto packed dirt and rolling "
             "briefly. Starts instantly, all within one second. Light and satisfying, not heavy. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "dummy_break_2", "id": "sfx_dummy_break", "group": "村庄教学", "what": "木头人碎了 · 第二条",
     # 一上来就是断裂 + 草 + 铁皮桶，前 400 ms 都很满（43% 在 1–4 kHz、30% 在 4 kHz 以上），约 0.5 秒收完，没动。
     "seconds": 1.0, "batch": 9, "gain_db": -2.6, "head_db": -30, "max_ms": 950, "hold_ms": 650, "hp_hz": 70,
     "text": "A practice dummy made of a wooden pole and a straw sack breaking under one hit: a crisp wooden snap and "
             "splinter, straw puffing out with a rustle, and a tin pail clattering to the ground and wobbling to a "
             "stop. Starts instantly, under one second. Light and satisfying, not heavy. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "dummy_bucket_roll", "id": "sfx_dummy_break", "group": "村庄教学", "what": "（只当垫层用）铁桶落地滚一下",
     "seconds": 1.0, "batch": 9, "layer_only": True,
     "text": "An old iron bucket dropping onto packed dirt and rolling a short way: one hollow clunk, a brief rattling "
             "roll and a final wobble, within one second. No lead-in. Dry one-shot game sound, no voice, no music, no reverb."},
    # -- 教学提示音：完成一步（盖章感）、穿过小旗、全部完成。查到的做法：完成用协和、往上走的音程（大三度、纯五度），
    # 同一套提示音要成一家（小的、中的、大的分得出），日常的不能太隆重。
    {"file": "tut_bell_1", "id": "sfx_tut_step", "group": "村庄教学", "what": "（没用上）小铜铃，太尖",
     # 99% 的能量在 4 kHz 以上，音高在 5.5–5.9 kHz，还有两次回响：太尖，没用上。
     "seconds": 0.5, "batch": 9, "hold": True, "layer_only": True,
     "text": "One clear, bright strike on a small brass hand bell: a single pure ding with a gentle sparkle, ringing "
             "briefly. One note only, starting instantly. No second note, no melody. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "tut_bell_2", "id": "sfx_tut_step", "group": "村庄教学", "what": "（只当素材用）钟琴音条叮的一声（G6，很干净）",
     # 出来是 G6（1578 Hz，比标准高 11 音分），音高清晰度 0.97，约 0.3 秒掉 20 dB：很干净。用它做「完成一步」的两个音。
     "seconds": 0.5, "batch": 9, "layer_only": True,
     "text": "One soft, clear note struck on a small glockenspiel bar with a wooden mallet: a single pure ringing ding, "
             "starting instantly. One note only. No second note, no melody. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "tut_stamp", "id": "sfx_tut_step", "group": "村庄教学", "what": "（只当垫层用）木头印章盖下去",
     "seconds": 0.5, "batch": 9, "layer_only": True,
     "text": "A wooden seal stamp pressed firmly onto thick parchment on a wooden table: one short, solid, satisfying "
             "thunk, starting instantly at full volume. One hit only. Dry one-shot game sound, no voice, no music, no reverb."},
    # 成品：盖章的「咚」（只取前 150 ms，它 200 ms 处还有第二下）先响，15 ms 后钟琴 D6，再 110 ms 后一声 G6。
    # 第一版盖章低 3 dB、和铃声同时：300 Hz 以下比铃声低 9–15 dB，听不出「盖章」。现在高 2 dB、先 15 ms。
    # 两个音都是同一条钟琴变速做的，音准是算出来的（原始 1578.4 Hz：× 0.7442 = D6 1174.7 Hz，× 0.9934 = G6 1568.0 Hz）。
    # D → G 是属音到主音，和「教学完成」那声号角的 D → G 是同一个动机：小的是「这一步好了」，大的是「全都好了」。
    {"file": "tut_step", "id": "sfx_tut_step", "group": "村庄教学", "what": "完成一步 · 盖章「咚」+ 钟琴两个音 D6 → G6",
     "from": {"raw": "tut_bell_2", "at_ms": 0, "len_ms": 480, "pre_ms": 0}, "speed": 0.74421,
     "seconds": 0.5, "batch": 9, "head_db": -30, "max_ms": 650, "hold_ms": 380, "hp_hz": 60, "fade_out_ms": 40,
     "layers": [{"raw": "tut_bell_2", "head_db": -30, "speed": 0.99340, "delay_ms": 110, "gain_db": 0},
                {"raw": "tut_stamp", "head_db": -30, "take_ms": 150, "gain_db": 2, "delay_ms": -15}],
     "text": "（不是单独生成的：tut_bell_2 变速成 D6 和 G6 + tut_stamp 的前 150 ms）"},
    {"file": "tut_flap_1", "id": "sfx_tut_flag", "group": "村庄教学", "what": "（只当素材用）小三角旗被风扯一下 1",
     "seconds": 0.6, "batch": 9, "layer_only": True,
     "text": "A small cloth pennant flag on a stick snapping once as someone runs past it: one quick, crisp flap and "
             "flutter of fabric, starting instantly, over in half a second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "tut_flap_2", "id": "sfx_tut_flag", "group": "村庄教学", "what": "（只当素材用）小三角旗被风扯一下 2",
     "seconds": 0.6, "batch": 9, "layer_only": True,
     "text": "A light linen banner whipping in a sudden gust: a short fluttery whoosh and snap of cloth, starting "
             "instantly, over in half a second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "tut_pluck", "id": "sfx_tut_flag", "group": "村庄教学", "what": "（只当素材用）鲁特琴轻拨一个音（E4，很干净）",
     # 出来是 E4（330.6 Hz），音高清晰度 0.98，约 0.36 秒掉 20 dB。加快到 1.4939 倍成 B4（493.9 Hz）用在穿过小旗上。
     "seconds": 0.5, "batch": 9, "layer_only": True,
     "text": "One soft, warm, clear plucked note on a medieval lute, gentle and round, ringing briefly. One note only, "
             "starting instantly. No chord, no melody. Dry one-shot game sound, no voice, no music, no reverb."},
    # 成品两个变体（三面旗挨着穿，两个变体轮着不像复读）：旗子「哗」一下 + 40–50 ms 后鲁特琴轻拨 B4。
    # 拨弦低 9 dB：低 5 dB 时第一个变体里拨弦比旗子响 10 dB，主角成了琴。
    # B 是 G 大三和弦的三音，比「完成一步」的 G 轻、不落地：「过了一面」，不是「这一步完了」。
    {"file": "tut_flag_1", "id": "sfx_tut_flag", "group": "村庄教学", "what": "穿过小旗 · 三角旗「哗」+ 鲁特琴轻拨 B4",
     "from": {"raw": "tut_flap_1", "at_ms": 0, "len_ms": 600, "pre_ms": 0},
     "seconds": 0.6, "batch": 9, "head_db": -12, "max_ms": 550, "hold_ms": 300, "hp_hz": 90, "fade_out_ms": 40,
     "layers": [{"raw": "tut_pluck", "head_db": -30, "speed": 1.4939, "delay_ms": 50, "gain_db": -9}],
     "text": "（不是单独生成的：tut_flap_1 + tut_pluck 变速成 B4）"},
    {"file": "tut_flag_2", "id": "sfx_tut_flag", "group": "村庄教学", "what": "穿过小旗 · 亚麻旗「呼」地一甩 + 鲁特琴轻拨 B4",
     # tut_flap_2 57% 的能量在 150 Hz 以下（布甩出去的「呼」），高通提到 120 Hz，免得比第一个变体闷太多。
     "from": {"raw": "tut_flap_2", "at_ms": 0, "len_ms": 600, "pre_ms": 0},
     "seconds": 0.6, "batch": 9, "gain_db": -1.7, "head_db": -12, "max_ms": 550, "hold_ms": 300, "hp_hz": 120, "fade_out_ms": 40,
     "layers": [{"raw": "tut_pluck", "head_db": -30, "speed": 1.4939, "delay_ms": 40, "gain_db": -9}],
     "text": "（不是单独生成的：tut_flap_2 + tut_pluck 变速成 B4）"},
    {"file": "tut_done_1", "id": "sfx_tut_done", "group": "村庄教学", "what": "教学完成 · 号角从 D 上扬到 G 长音 + 大鼓两下",
     # 出来是号角从 B 上扬一个纯四度到 E5，长音 1 秒，下面有两下大鼓（26% 的能量在 150 Hz 以下）。
     # 整体加快 1.2112 倍（升 3 个多半音）：变成 D → G，落在村庄音乐的主音上，和「完成一步」的 D6 → G6 是同一个动机。
     # 号角的长音是往下飘的（升完以后从 G5 −15 音分飘到 −45 音分），所以不按最强的谱峰对音，按长音（0.6–1.45 秒）的
     # 中位音高对到 G5：第一版按谱峰对，加快了 1.1733 倍，长音落在 759.5 Hz；再乘 1.0323 = 1.2112。
     "seconds": 3.0, "batch": 9, "head_db": -40, "hp_hz": 40, "max_ms": 2300, "hold_ms": 1700, "fade_out_ms": 250,
     "speed": 1.2112,
     "text": "A short, rousing medieval call to set out on a journey: a bright hunting horn plays a bold rising call "
             "over two strong hits of a big frame drum, ending on one held bright note, about two and a half seconds "
             "with a clean ending. Heroic but warm, not epic. No vocals, no choir, no modern instruments."},
    {"file": "tut_done_2", "id": "sfx_tut_done", "group": "村庄教学", "what": "备选，没进游戏 · 号角和鼓的短句（D 大调，落在属音上，没有收住）",
     # 是 D 大调的一句，最后停在 A（属音）上，没有「出发」那种落地感；要对到 G 得降 7 个半音（慢一半）。留作备选。
     "seconds": 3.0, "batch": 9, "hold": True, "head_db": -40, "hp_hz": 40, "fade_out_ms": 250,
     "text": "A medieval village send-off fanfare: two natural horns play a short upward phrase together with a "
             "tabor drum roll and one final drum hit, resolving on a bright major chord, two and a half seconds, "
             "clean ending. Warm and hopeful. No vocals, no choir, no modern instruments."},
    # -- 村庄环境（amb_village）：查到的做法是三层——一直在的底（风吹草和树叶）+ 时有时无的细节（鸟）+ 很少的点缀（牛铃、
    # 鸡鸣、风车）。点缀不能按固定间隔出现（一循环就听出来）。鸟要选和场景地区对得上的（欧洲乡村：乌鸫、知更鸟、苍头燕雀、云雀）。
    # 这几条只当素材，成品是 tools/audio/b9_amb.py 拼的循环。
    {"file": "amb_village_bed", "id": "amb_village", "group": "村庄教学", "what": "（只当素材用）风吹草地和橡树叶",
     "seconds": 15.0, "batch": 9, "layer_only": True,
     "text": "A gentle summer breeze moving through tall meadow grass and the leaves of a big oak tree in open "
             "countryside at midday: soft, airy, continuous rustling with slow gentle swells, and a faint trickle of a "
             "small creek nearby. Calm and even. No birds, no voices, no music, no sudden sounds."},
    {"file": "amb_village_birds_a", "id": "amb_village", "group": "村庄教学", "what": "（只当素材用）草地上的鸟 · 乌鸫、知更鸟、燕雀",
     "seconds": 15.0, "batch": 9, "layer_only": True,
     "text": "Songbirds in a European countryside meadow on a sunny morning: a blackbird singing in a nearby tree, a "
             "robin and a few chaffinches calling from different distances, sparse and natural with short pauses "
             "between calls, open outdoor space. No wind noise, no voices, no music."},
    {"file": "amb_village_birds_b", "id": "amb_village", "group": "村庄教学", "what": "（只当素材用）高处的云雀 + 篱笆里的麻雀",
     "seconds": 15.0, "batch": 9, "layer_only": True,
     "text": "A skylark singing high above a field and a few house sparrows chirping softly in a hedge, sunny "
             "countryside, sparse, gentle and distant, with pauses. No wind noise, no voices, no music."},
    {"file": "amb_village_cowbell", "id": "amb_village", "group": "村庄教学", "what": "（只当素材用）远处的牛铃",
     "seconds": 3.0, "batch": 9, "layer_only": True,
     "text": "A single cowbell clanking a few times far away across a pasture as a cow grazes, soft and distant, open "
             "air. No moo, no voices, no music."},
    {"file": "amb_village_rooster", "id": "amb_village", "group": "村庄教学", "what": "（只当素材用）远处一声鸡鸣",
     "seconds": 3.0, "batch": 9, "layer_only": True,
     "text": "A rooster crowing once far away in a small village, soft and distant, open air. No other animals, no "
             "voices, no music."},
    {"file": "amb_village_windmill", "id": "amb_village", "group": "村庄教学", "what": "（只当素材用）风车慢慢转的木头吱呀",
     "seconds": 5.0, "batch": 9, "layer_only": True,
     "text": "The wooden sails of an old windmill turning slowly, heard from a short distance: a slow, heavy wooden "
             "creak and groan of the turning shaft and the soft whoosh of a sail passing by. Calm. No voices, no music."},
    # 成品：60 秒的立体声循环，b9_amb.py 用上面六条拼的（做法和量测见那个脚本）。不是单独生成的，b2_gen.py 不会去出它。
    {"file": "amb_village", "id": "amb_village", "group": "村庄教学", "what": "村庄环境（循环）· 风吹草 + 鸟 + 远处的风车、牛铃、鸡鸣",
     "seconds": 60.0, "loop": True, "built": True, "stereo": True, "batch": 9,
     "text": "（不是单独生成的：tools/audio/b9_amb.py 拼的 60 秒立体声循环）"},

    # ---- 2026-11-27 第十批：零档冷却、关卡选择卷轴、图鉴、漫画、最高分（9 个编号）。先做零档三个，主线最先接。
    # 零档：一切进 0 档，代码同时放 sfx_gear_zero（哐地落进空挡 + 引擎音高往下掉，中低频）、sfx_downshift（泄压 + 咔哒）
    # 和 sfx_zero_charge（蓄力，一路升）。冷却声要和它们分开频段：主体放在高频的「呲」+ 金属收缩的细小「叮 / 吱」，不要中低频的轰。
    # 查到的做法：「不行」的提示要短、软、往下走、偏中低频（200–500 Hz），告诉玩家不能用，但不能像在骂人；
    # 「好了」和「不行」是同一家的声音，靠走向分开（好了：清脆、往上；不行：闷、往下）。
    {"file": "zero_cool_1", "id": "sfx_zero_cool", "group": "零档冷却", "what": "备选，没进游戏 · 淬冷（0.2 秒就没了，主峰 3.2 kHz 偏尖）",
     "seconds": 1.2, "batch": 10, "hold": True, "head_db": -30, "hp_hz": 150,
     "text": "A red-hot iron boiler being rapidly quenched: a forceful burst of steam hissing out under pressure, "
             "quickly settling into a fading sizzle, with the iron plates ticking and creaking as they cool and "
             "contract. Powerful but smooth, not shrill. Starts instantly, about one second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_cool_2", "id": "sfx_zero_cool", "group": "零档冷却", "what": "备选，没进游戏 · 冷却阀（0.26 秒就掉下去，中低频太多，会和挂零档的声音挤）",
     "seconds": 1.2, "batch": 10, "hold": True, "head_db": -30, "hp_hz": 150,
     "text": "A big cooling valve thrown fully open on a hot steam engine: a strong, rushing whoosh of escaping steam "
             "that dies away within a second, and a few small metallic pings and groans of hot metal shrinking. "
             "Forceful, airy, not harsh. Starts instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_cool_3", "id": "sfx_zero_cool", "group": "零档冷却", "what": "备选，没进游戏 · 铁块浸水（0.16 秒就没了，82% 在 4 kHz 以上）",
     "seconds": 1.2, "batch": 10, "hold": True, "head_db": -30, "hp_hz": 150,
     "text": "A blacksmith plunging a glowing hot iron bar into a bucket of cold water: one loud, sharp hiss of steam "
             "that quickly fades into a soft bubbling sizzle, with a faint metallic tick. Starts instantly, about "
             "one second. Dry one-shot game sound, no voice, no music, no reverb."},
    # 上面三条都是 0.2 秒左右的一冲就没了（掉 20 dB 只要 160–260 ms），不是要的 0.8–1.2 秒「呲——」。
    # 补两条强调「持续一整秒、然后断掉」的，再单出一条金属收缩的细小声音当垫层。
    {"file": "zero_cool_4", "id": "sfx_zero_cool", "group": "零档冷却", "what": "（只当垫层用）泄压阀的长「呲」",
     # 88% 在 4 kHz 以上，冲一下以后在 −20 dB 上下一直嘶到 0.8 秒。单用太亮太薄，给主体当拉长尾巴的那一层。
     "seconds": 1.2, "batch": 10, "layer_only": True,
     "text": "Steam blasting out of a big pressure-relief valve on a hot boiler: an instant, strong hiss that keeps "
             "rushing steadily for a full second and then cuts off as the valve snaps shut. Powerful, smooth, airy, "
             "not shrill. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_cool_5", "id": "sfx_zero_cool", "group": "零档冷却", "what": "切进零档 · 冷水浇在烧热的铁壳上「呲——」+ 铁件收缩的细小咔",
     # 主体：前 450 ms 都是满的，150 Hz–1 kHz 有 23%（有分量），约 0.5 秒掉 20 dB。
     # 叠 zero_cool_4 的高频长「呲」（只留 3 kHz 以上，低 8 dB），把尾巴拉到 0.8 秒；
     # 再在 0.15 秒处叠 zero_cool_ticks 的金属收缩声（只留 800 Hz 以上，低 15 dB）：「呲」底下铁件冷下来咔、叮几下。
     # 第一版放在 0.25 秒、低 9 dB：最响那一下落在「呲」已经掉下去的 0.75 秒，单独冒出来像另一声；现在提前、压低。
     # 9 kHz 低通把最毛的那一点收掉（要「有力，不刺耳」）。
     "seconds": 1.2, "batch": 10, "head_db": -30, "hp_hz": 150, "lp_hz": 9000, "max_ms": 1150, "hold_ms": 820,
     "layers": [{"raw": "zero_cool_4", "head_db": -30, "gain_db": -8, "hp_hz": 3000},
                {"raw": "zero_cool_ticks", "head_db": -30, "gain_db": -15, "hp_hz": 800, "delay_ms": 150}],
     "text": "A bucket of cold water thrown over a red-hot iron engine casing: a big, sustained hiss and sizzle of "
             "steam lasting about one second, slowly thinning out at the end. Forceful but not shrill, starts "
             "instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_cool_ticks", "id": "sfx_zero_cool", "group": "零档冷却", "what": "（只当垫层用）烧热的铁件冷下来时的细小咔、叮",
     "seconds": 1.0, "batch": 10, "layer_only": True,
     "text": "Hot iron pipes and plates contracting as they cool down quickly: a scattered series of small, dry "
             "metallic ticks, pings and tiny creaks over one second, close up. No hiss, no steam. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_denied_1", "id": "sfx_zero_denied", "group": "零档冷却", "what": "备选，没进游戏 · 换挡杆撞挡块（180 ms 里乱响四下，像卡住在抖）",
     "seconds": 0.5, "batch": 10, "hold": True, "head_db": -30, "max_ms": 330, "hold_ms": 180, "hp_hz": 90,
     "text": "A heavy gear lever slammed against a locked stop and refusing to move: two quick, dull, low metallic "
             "clunks, the second one slightly lower, short and blunt, starting instantly. No ringing, no chime. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_denied_2", "id": "sfx_zero_denied", "group": "零档冷却", "what": "备选，没进游戏 · 棘轮一顿（只有 27 ms 的一下，太薄）",
     "seconds": 0.5, "batch": 10, "hold": True, "head_db": -30, "max_ms": 330, "hold_ms": 180, "hp_hz": 90,
     "text": "A jammed iron ratchet catching and stopping dead: one short, muffled mechanical clack-thunk, dull and "
             "heavy, as if blocked. Starts instantly, under a third of a second. No ringing, no chime. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_denied_3", "id": "sfx_zero_denied", "group": "零档冷却", "what": "零档还在冷却 · 闷的两下「咚、咚」，第二下低三个半音",
     # 原始文件是一下很闷的「咚」（56% 在 150 Hz–1 kHz，主峰 160–190 Hz），只有一下。
     # 105 ms 后再叠同一下、放慢到 0.84 倍（低 3 个半音）、轻 2 dB：往下走的两下，是「不行」最常见的说法。
     # 4 kHz 低通让它更闷。0.3 秒以内。
     "seconds": 0.5, "batch": 10, "head_db": -30, "max_ms": 300, "hold_ms": 190, "hp_hz": 90, "lp_hz": 4000,
     "layers": [{"raw": "zero_denied_3", "head_db": -30, "speed": 0.84, "delay_ms": 105, "gain_db": -2}],
     "text": "Someone yanking on a locked iron latch that will not open: a short, dull double knock of metal against "
             "metal, low and muted. Starts instantly, under a third of a second. No ringing, no chime. Dry one-shot game sound, no voice, no music, no reverb."},
    # 上面三条都很亮很薄（80% 以上的能量在 4 kHz 以上，150 Hz–1 kHz 只有 1%），没有「上膛」那一下的分量。补一条有分量的。
    {"file": "zero_ready_4", "id": "sfx_zero_ready", "group": "零档冷却", "what": "零档冷却完 · 棘轮一拉、枪栓「咔—嚓」推到位",
     # 原始文件是很干脆的两下「咔、嚓」（相隔 45 ms），61% 在 1–4 kHz、14% 在 150 Hz–1 kHz，比另外三条有分量。
     # 前面垫 zero_ready_2 的前 60 ms（棘轮往后拉的那一下，只留 2 kHz 以上，低 8 dB，先响 60 ms）：
     # 第一版取了 95 ms、先响 90 ms，把它自己那声「咔」也带进来了，100 ms 里连响三下，主音晚到 0.13 秒；现在只留棘轮。
     # 先拉、再推上去卡住，是一个往上走、收得很干脆的动作。
     "seconds": 0.5, "batch": 10, "head_db": -30, "max_ms": 320, "hold_ms": 180, "hp_hz": 120,
     "layers": [{"raw": "zero_ready_2", "head_db": -30, "gain_db": -8, "hp_hz": 2000, "take_ms": 60, "delay_ms": -60}],
     "text": "A heavy bolt-action rifle bolt being worked: a quick pull back and a solid push forward that locks with "
             "a weighty, chunky metallic ka-chunk, crisp on top with a firm low-mid body. Starts instantly, under a "
             "third of a second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_ready_1", "id": "sfx_zero_ready", "group": "零档冷却", "what": "备选，没进游戏 · 弹仓推进去（只有 25 ms 的一下，太薄）",
     "seconds": 0.5, "batch": 10, "hold": True, "head_db": -30, "max_ms": 330, "hold_ms": 200, "hp_hz": 150,
     "text": "A magazine snapping into a heavy steam rifle and the bolt slamming forward into place: one quick, crisp, "
             "bright metallic ka-chunk, clean and satisfying, starting instantly. Under a third of a second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_ready_2", "id": "sfx_zero_ready", "group": "零档冷却", "what": "（只当垫层用）机械弩上弦：棘轮一拉 + 咔",
     "seconds": 0.5, "batch": 10, "layer_only": True,
     "text": "A mechanical crossbow being cocked: a short ratcheting pull ending in a crisp, bright click as the string "
             "locks into the trigger. Clean and satisfying, starting instantly, under a third of a second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "zero_ready_3", "id": "sfx_zero_ready", "group": "零档冷却", "what": "备选，没进游戏 · 左轮（两下隔了 0.2 秒，84% 在 4 kHz 以上）",
     "seconds": 0.5, "batch": 10, "hold": True, "head_db": -30, "max_ms": 330, "hold_ms": 200, "hp_hz": 150,
     "text": "A revolver cylinder being snapped shut and the hammer cocked: a quick, crisp, bright two-step metallic "
             "click-clack, clean and precise, starting instantly. Under a third of a second. Dry one-shot game sound, no voice, no music, no reverb."},

    # -- 第十批其余六个：关卡选择的卷轴、图鉴、漫画、最高分。界面音要比游戏里的声音轻、短（查到的做法：界面音会被点几百次）。
    {"file": "scroll_open_1", "id": "sfx_scroll_open", "group": "关卡选择与界面", "what": "备选，没进游戏 · 卷轴展开（前 200 ms 是很轻的沙沙，主声晚到）",
     "seconds": 0.8, "batch": 10, "hold": True, "head_db": -30, "max_ms": 600, "hold_ms": 380, "hp_hz": 120,
     "text": "An old parchment scroll being unrolled quickly on a wooden table: a crisp, papery swish as the parchment opens, with a soft wooden knock and roll of the scroll's wooden rod, about half a second, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "scroll_open_2", "id": "sfx_scroll_open", "group": "关卡选择与界面", "what": "（只当素材用）地图卷轴一抖：两三声干脆的纸响",
     # 76% 在 1–4 kHz，两三声很干脆的纸响，0.38 秒就完了。给展开当开头那一声，倒过来放就是收起。
     "seconds": 0.8, "batch": 10, "layer_only": True,
     "text": "A rolled map scroll flicked open with one quick motion: a dry rustling whoosh of thick paper spreading out and a light crackle as it flattens, about half a second, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    # 收起：「同上反过来，短一点」。把展开用的那条干脆纸响倒过来放、加快 1.1 倍：纸声越来越紧，最后停在最响的那一下上，
    # 像卷好时「啪」地一收。和展开是同一个声音的正反两面。不花积分。
    {"file": "scroll_close", "id": "sfx_scroll_close", "group": "关卡选择与界面", "what": "卷轴收起 · 展开那声倒过来，越卷越紧、最后一收",
     "from": {"raw": "scroll_open_2", "at_ms": 255, "len_ms": 360, "pre_ms": 0}, "reverse": True, "speed": 1.1,
     "seconds": 0.36, "batch": 10, "head_db": -70, "tail_db": -70, "hp_hz": 150, "fade_in_ms": 60, "fade_out_ms": 4,
     "text": "（不是单独生成的：scroll_open_2 的 255–615 ms 倒放、加快 1.1 倍）"},
    {"file": "scroll_open_3", "id": "sfx_scroll_open", "group": "关卡选择与界面", "what": "卷轴展开 · 一路「唰——」展开，木轴磕一下，开头一声干脆的纸响",
     # 这条是 0.6 秒顺滑、一直很满的展开声（−8 到 0 dB），0.3 秒处木轴磕一下，最像「展开」。
     # 原始文件 45% 的能量在 150 Hz 以下（桌面的轰），高通 150 Hz 去掉。
     # 开头叠第 2 条最干脆的那一声纸响（低 4 dB）：一点开马上有声，不用等它慢慢起来。
     # 8 kHz 低通：它最强的谱峰在 10.5 kHz，太毛（界面会反复点）。
     "seconds": 0.8, "batch": 10, "head_db": -30, "max_ms": 620, "hold_ms": 440, "hp_hz": 150, "lp_hz": 8000,
     "layers": [{"raw": "scroll_open_2", "head_db": -12, "gain_db": -4}],
     "text": "Untying and unrolling a heavy vellum scroll: a short leather cord slip followed by a smooth, crinkly unrolling swish of thick parchment and a soft wooden tap, about half a second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "scroll_close_1", "id": "sfx_scroll_close", "group": "关卡选择与界面", "what": "备选，没进游戏 · 卷轴卷起来（单出的一条，0.3 秒里沙沙四下）",
     "seconds": 0.6, "batch": 10, "hold": True, "head_db": -30, "max_ms": 420, "hold_ms": 260, "hp_hz": 120,
     "text": "A parchment scroll being quickly rolled back up: a short papery rustle that tightens and ends with a soft wooden tap of the rod, about a third of a second, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "ui_tile_1", "id": "sfx_ui_tile", "group": "关卡选择与界面", "what": "备选，没进游戏 · 铜按钮（24 ms 的一下，60% 在 4 kHz 以上，太薄）",
     "seconds": 0.5, "batch": 10, "hold": True, "head_db": -30, "max_ms": 110, "hold_ms": 45, "hp_hz": 300,
     "text": "A small brass push-button on an old machine being pressed: one light, clean metallic click with a tiny soft ring, very short. One click only, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "ui_tile_2", "id": "sfx_ui_tile", "group": "关卡选择与界面", "what": "图鉴小方块 · 黄铜小开关「嗒」，带一点很短的音",
     # 一上来就到顶，约 44 ms 掉 20 dB；三个频段各三分之一，带一点 D5（601 Hz）的音：比 sfx_ui_move（重心 10 kHz）、
     # sfx_map_hover（83% 在 1–4 kHz）圆一点，是「按下一个小金属按钮」。
     "seconds": 0.5, "batch": 10, "head_db": -30, "max_ms": 110, "hold_ms": 45, "hp_hz": 300,
     "text": "A tiny brass toggle on a clockwork panel flicked once: a delicate, crisp metallic tick with a hint of a high pitch, very short. One click only, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "ui_tile_3", "id": "sfx_ui_tile", "group": "关卡选择与界面", "what": "备选，没进游戏 · 打字机键（74% 在 4 kHz 以上，150 ms 处还有一下）",
     "seconds": 0.5, "batch": 10, "hold": True, "head_db": -30, "max_ms": 110, "hold_ms": 45, "hp_hz": 300,
     "text": "A single key pressed on an antique metal typewriter: one short, light, satisfying metallic clack, very short. One press only, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "ui_locked_1", "id": "sfx_ui_locked", "group": "关卡选择与界面", "what": "备选，没进游戏 · 挂锁（90% 在 4 kHz 以上，有个 9 kHz 的尖音）",
     "seconds": 0.5, "batch": 10, "hold": True, "head_db": -30, "max_ms": 260, "hold_ms": 140, "hp_hz": 100,
     "text": "Tugging on a small locked iron padlock: one short, dull, muffled clack of the shackle catching and not opening, low and blunt, starting instantly. No ringing. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "ui_locked_2", "id": "sfx_ui_locked", "group": "关卡选择与界面", "what": "没解锁 · 锁住的箱扣一卡，闷的「咔咚」",
     # 很闷的一下（24% 在 150 Hz 以下、33% 在 150 Hz–1 kHz），约 40 ms 掉 20 dB。和零档「不行」（往下走的两下）是一家，
     # 但只有一下、更短：点到上锁的东西是「这里锁着」，不是「你现在不能用」。5 kHz 低通让它更闷。
     "seconds": 0.5, "batch": 10, "head_db": -30, "max_ms": 220, "hold_ms": 110, "hp_hz": 100, "lp_hz": 5000,
     "text": "Trying to open a locked iron clasp on a wooden chest: a quick, dull, low knock-clunk of the clasp jamming, short and muted, starting instantly. No ringing. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "comic_page_1", "id": "sfx_comic_page", "group": "关卡选择与界面", "what": "漫画翻页 · 厚纸翻过去（第二个变体）",
     # 同样卡到翻过去那一下上。厚一点（11% 在 150 Hz 以下）。两个变体轮着，连着翻不像复读。
     "seconds": 0.5, "batch": 10, "gain_db": -1.4, "head_db": -6, "max_ms": 300, "hold_ms": 160, "hp_hz": 150,
     "text": "Turning one page of a thick illustrated book: a quick, crisp, papery flip and swish, about a third of a second, starting instantly. One page only. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "comic_page_2", "id": "sfx_comic_page", "group": "关卡选择与界面", "what": "漫画翻页 · 一页刷过去「唰、啪」",
     # 三条都是先有 150–250 ms 很轻的掀起声，然后才是翻过去的那一下：点下一格要马上有声，所以卡到翻过去那一下上
     # （head_db −8）。这一条翻过去是两下（掀、落，相隔 75 ms），20% 在 4 kHz 以上，最脆。
     "seconds": 0.5, "batch": 10, "head_db": -8, "max_ms": 300, "hold_ms": 160, "hp_hz": 150,
     "text": "Flipping a single page of a comic book: a light, snappy paper flick with a soft whoosh, about a third of a second, starting instantly. One page only. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "comic_page_3", "id": "sfx_comic_page", "group": "关卡选择与界面", "what": "备选，没进游戏 · 羊皮纸页（慢慢起来，300 ms 才到最响）",
     "seconds": 0.5, "batch": 10, "hold": True, "head_db": -30, "max_ms": 380, "hold_ms": 220, "hp_hz": 150,
     "text": "Turning a heavy parchment page in an old storybook: a smooth, dry page turn with a gentle crackle, about a third of a second, starting instantly. One page only. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "score_new_1", "id": "sfx_score_new", "group": "关卡选择与界面", "what": "备选，没进游戏 · 小号 + 铃（C 大三和弦一直响，没有上行，和别的调也不合）",
     "seconds": 1.5, "batch": 10, "hold": True, "hp_hz": 60, "fade_out_ms": 200,
     "text": "A short, bright achievement fanfare for a new high score: a trumpet plays two quick rising notes ending on a held note, with a sparkling bell chime on top, about one second, clean ending. Triumphant but brief. No vocals, no drums."},
    {"file": "score_new_2", "id": "sfx_score_new", "group": "关卡选择与界面", "what": "（只当垫层用）铜管 + 钟琴的 D 大三和弦",
     # 是一个一直响着的 D 大三和弦（D、F♯、A），没有上行的走向，单用不像「刷新纪录」。给第 3 条当亮的那一层。
     "seconds": 1.5, "batch": 10, "layer_only": True,
     "text": "New record jingle: a bright brass trio plays a quick three-note rising arpeggio that lands on a ringing major chord, with a glockenspiel sparkle, about one second, clean ending. Short and rewarding. No vocals, no drums."},
    {"file": "score_new_3", "id": "sfx_score_new", "group": "关卡选择与界面", "what": "刷新最高分 · 号角 A → D 上扬、长音，上面一层铜管和钟琴的亮音",
     # 号角从 D4 落到 A3、再上扬一个纯四度到 D4 长音（0.3 秒起），93% 在 150 Hz–1 kHz，很纯。D 大调：和通关尾声、
     # 过关声同一个调；A → D 的上扬和村庄「教学完成」的 D → G 是同一种走法。
     # 单用太闷，上面叠第 2 条（D 大三和弦的铜管 + 钟琴，D5 正好 587.4 Hz）的 1.2 kHz 以上，低 5 dB：亮、有「叮」
     # （低 9 dB 时 1 kHz 以上只有 12%，还是闷）。
     "seconds": 1.5, "batch": 10, "head_db": -30, "max_ms": 1300, "hold_ms": 950, "hp_hz": 80, "fade_out_ms": 200,
     "layers": [{"raw": "score_new_2", "head_db": -30, "gain_db": -5, "hp_hz": 1200}],
     "text": "A medieval herald's horn plays a short rising call that ends on a bright held note, while a few small bells ring upward on top, about one second, clean ending. Proud and rewarding, not epic. No vocals, no drums."},

    # ---- 2026-11-27 第十一批：第一关 BOSS「污泥巨蛇」SLUDGE SERPENT（下水道里被辐射泡变异的巨蛇，身体是一节节长在腐肉上的
    # 锈铁管环，缝里透出毒绿光；10 分钟到了从地底钻出来，一吼震死全场小怪；骑士一节节打爆身体，最后打蛇头）。
    # 查到的成熟做法：怪物的声音靠「分层 + 降调」——单一动物降调还是那个动物，叠几层才藏得住来源；大的吼叫可以叠十几层；
    # 动物叫声和机械声叠在一起是「机械生物」的常用做法；蛇的危险感常用蛇嘶声垫在别的叫声下面；同一个声音反复触发一定要有变体。
    # 这条蛇的三样材质：锈铁管环（金属）、腐肉（湿、黏）、毒液（滋滋）。每个声音都从这三样里取。
    {"file": "serpent_rumble_1", "id": "sfx_serpent_rumble", "group": "BOSS 污泥巨蛇", "what": "备选，没进游戏 · 地底轰隆（74% 在 1–4 kHz，不是轰隆，像碎玻璃）",
     "seconds": 2.2, "batch": 11, "hold": True, "head_db": -30, "hp_hz": 35,
     "text": "Something enormous moving deep under a stone sewer floor: a deep, growing underground rumble that builds for two seconds, the ground shaking, gravel and small stones rattling and trickling down, old pipes creaking. Menacing build-up, no explosion at the end. No voice, no music, no reverb tail."},
    {"file": "serpent_rumble_2", "id": "sfx_serpent_rumble", "group": "BOSS 污泥巨蛇", "what": "进场前 · 地底轰隆越来越响，碎石和铁管哗哗响，2 秒",
     # 这条是对的材质（49% 在 150 Hz 以下的轰、44% 在 150 Hz–1 kHz 的碎石和铁管），但它是一上来最响、2 秒里往下掉 27 dB。
     # 进场前要的是越来越近：0.4 秒以后整体按 dB 一路抬到 +28 dB，再整体从 −12 dB 鼓到 0，变成从小到大一路涨上去，
     # 最响的地方正好是 2 秒末、接蛇头破土。150 Hz–1 kHz 的碎石让小音箱上也听得见。
     "seconds": 2.2, "batch": 11, "head_db": -30, "hp_hz": 35, "max_ms": 2000, "hold_ms": 1900, "fade_out_ms": 60,
     "tail_lift": {"from_ms": 400, "db": 28, "ramp_ms": 1600}, "swell_db": -12,
     "text": "An earthquake-like tremor rising under a flooded underground tunnel: a heavy low rumble swelling over two seconds, loose bricks and rubble shaking and falling, iron pipes rattling and groaning. Builds steadily, ends at its loudest, no explosion. No voice, no music, no reverb tail."},
    {"file": "serpent_emerge_1", "id": "sfx_serpent_emerge", "group": "BOSS 污泥巨蛇", "what": "破土而出 · 地面炸开 + 石头铁管砸下来 + 带金属尖啸的嘶吼",
     # 三层（成熟做法：大的吼叫靠叠，单一素材藏不住来源）：
     # ① 主体 serpent_emerge_1：0–0.8 秒是很重的一下破土和碎石（39% 在 150 Hz 以下），0.8 秒处一声高频的尖啸；
     # ② serpent_burst：地面炸开那一下的中频「咔」（83% 在 150 Hz–1 kHz），低 4 dB，和主体同时——补主体缺的那一下脆的裂；
     # ③ serpent_roar_2：嘶吼（低、中、高三段都有，0.4–1 秒最响），0.3 秒后进来、低 3 dB：先炸开，紧跟着吼。
     "seconds": 3.0, "batch": 11, "head_db": -30, "hp_hz": 35, "max_ms": 2800, "hold_ms": 2100, "fade_out_ms": 300,
     "layers": [{"raw": "serpent_burst", "head_db": -30, "gain_db": -4},
                {"raw": "serpent_roar_2", "head_db": -30, "gain_db": -3, "delay_ms": 300}],
     "text": "A gigantic mutated serpent bursting up through a stone sewer floor: a violent crack and explosion of shattering stone and dirt, chunks of rock and broken iron pipes crashing down, immediately followed by a monstrous roaring hiss with a grinding, screeching metallic edge, like steam forced through rusted iron. Huge and terrifying. No voice, no music, no reverb tail."},
    {"file": "serpent_emerge_2", "id": "sfx_serpent_emerge", "group": "BOSS 污泥巨蛇", "what": "备选，没进游戏 · 破土 + 吼（吼一直很满，但破土那一下不够重：150 Hz 以下只有 13%）",
     "seconds": 3.0, "batch": 11, "hold": True, "head_db": -30, "hp_hz": 35,
     "text": "A colossal armored snake monster erupting out of the ground: the floor bursts apart with a deep boom and flying debris, then the beast lets out a huge, guttural, rattling roar layered with a metallic screech and a blast of hissing steam. Massive, aggressive, cinematic. No voice, no music, no reverb tail."},
    {"file": "serpent_roar_1", "id": "sfx_serpent_emerge", "group": "BOSS 污泥巨蛇", "what": "（没用上）巨蛇的吼：低沉的喉音（87% 在 150 Hz–1 kHz，偏闷）",
     "seconds": 2.5, "batch": 11, "hold": True, "layer_only": True,
     "text": "A huge monster serpent's roar: a deep, guttural, wet growl that rises into a rattling, hissing scream with a screeching metallic edge like grinding iron, lasting about two seconds. Terrifying, enormous. No voice, no music, no reverb tail."},
    {"file": "serpent_roar_2", "id": "sfx_serpent_emerge", "group": "BOSS 污泥巨蛇", "what": "（只当垫层用）巨蛇的嘶吼，低中高都有",
     "seconds": 2.5, "batch": 11, "layer_only": True,
     "text": "A gigantic mutated snake rearing up and roaring: a long, powerful hissing roar mixed with a low reptile growl and steam blasting from cracked pipes, metallic and wet, about two seconds. No voice, no music, no reverb tail."},
    {"file": "serpent_burst", "id": "sfx_serpent_emerge", "group": "BOSS 污泥巨蛇", "what": "（只当垫层用）石头地面炸开那一下的裂",
     "seconds": 2.0, "batch": 11, "layer_only": True,
     "text": "A thick stone floor violently bursting upward from below: a sharp crack, a deep boom, and a shower of rubble, broken bricks and iron pipe pieces crashing down, about one and a half seconds. No voice, no music, no reverb tail."},
    {"file": "serpent_hiss_1", "id": "sfx_serpent_hiss", "group": "BOSS 污泥巨蛇", "what": "扑咬预警 · 带蒸汽的嘶（第二个变体）",
     # 更亮（63% 在 4 kHz 以上）、更平，0.5 秒一直满。两个变体轮着，每次扑咬前不像复读。
     "seconds": 0.8, "batch": 11, "gain_db": -1.9, "head_db": -30, "max_ms": 650, "hold_ms": 480, "hp_hz": 150,
     "text": "A giant snake rearing back to strike: one sharp, menacing hiss, wet and rattling, with a hint of steam escaping from metal, about half a second, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_hiss_2", "id": "sfx_serpent_hiss", "group": "BOSS 污泥巨蛇", "what": "备选，没进游戏 · 带铁皮抖的嘶（一冲就掉，后半段在 10 kHz，太细）",
     "seconds": 0.8, "batch": 11, "hold": True, "head_db": -30, "max_ms": 650, "hold_ms": 450, "hp_hz": 150,
     "text": "A huge armored serpent coiling to attack: a short, threatening hiss with a metallic rattle of loose iron plates, about half a second, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_hiss_3", "id": "sfx_serpent_hiss", "group": "BOSS 污泥巨蛇", "what": "扑咬预警 · 喉咙里的嘶，往上扬",
     # 38% 在 1–4 kHz、19% 在 150 Hz–1 kHz：有喉音的分量，0.25 秒最响、往上扬，约 0.37 秒掉 20 dB。
     "seconds": 0.8, "batch": 11, "head_db": -30, "max_ms": 650, "hold_ms": 480, "hp_hz": 150,
     "text": "A monstrous snake drawing back its head: a deep, throaty hiss that rises sharply, sinister and wet, about half a second, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_lunge_1", "id": "sfx_serpent_lunge", "group": "BOSS 污泥巨蛇", "what": "猛冲 · 带一点呜鸣的破风 + 铁管刮擦（第二个变体）",
     # 88% 在 150 Hz–1 kHz、带 380 Hz 的呜鸣，像一大截东西擦过去。同样叠刮擦。
     "seconds": 0.8, "batch": 11, "gain_db": -3.0, "head_db": -30, "max_ms": 650, "hold_ms": 420, "hp_hz": 60,
     "layers": [{"raw": "serpent_lunge_3", "head_db": -30, "skip_ms": 150, "gain_db": -6, "hp_hz": 2000}],
     "text": "A huge armored serpent lunging forward at high speed: a heavy, fast rushing whoosh with the grinding scrape of iron plates against each other, under a second, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_lunge_2", "id": "sfx_serpent_lunge", "group": "BOSS 污泥巨蛇", "what": "猛冲 · 呼地冲出去 + 铁管刮擦的尖声",
     # 主体很重的一下破风（34% 在 150 Hz 以下，150–250 ms 最响），约 0.36 秒掉 20 dB。
     # 上面叠 serpent_lunge_3 的金属刮擦（只留 2 kHz 以上，低 6 dB，跳过它开头 150 ms 的小声，让它最尖的那一下和破风最响处对齐）。
     # 第一版是让刮擦那层提前 150 ms，结果整条往后挪了 150 ms，一半响度要等 0.29 秒才到——冲出去的声音不能晚。
     "seconds": 0.8, "batch": 11, "head_db": -30, "max_ms": 650, "hold_ms": 420, "hp_hz": 60,
     "layers": [{"raw": "serpent_lunge_3", "head_db": -30, "skip_ms": 150, "gain_db": -6, "hp_hz": 2000}],
     "text": "A giant snake striking: a sudden powerful swoosh of a massive body cutting the air, with a screeching metal scrape and clatter of rusted pipe segments, under a second, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_lunge_3", "id": "sfx_serpent_lunge", "group": "BOSS 污泥巨蛇", "what": "（只当垫层用）铁链一样甩出去的金属刮擦",
     "seconds": 0.8, "batch": 11, "layer_only": True,
     "text": "A heavy iron chain-like creature whipping forward: a deep, fast whoosh and a long grinding metallic rasp, under a second, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_spit_1", "id": "sfx_serpent_spit", "group": "BOSS 污泥巨蛇", "what": "吐酸 · 湿黏的一口「噗」",
     # 四个频段差不多一样多，一上来就到顶，约 0.16 秒掉 20 dB。
     "seconds": 0.5, "batch": 11, "gain_db": -3.4, "head_db": -30, "max_ms": 400, "hold_ms": 220, "hp_hz": 90,
     "text": "A giant creature spitting a big gob of thick acid: one wet, slimy, forceful spit, a gooey splutter, short, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_spit_2", "id": "sfx_serpent_spit", "group": "BOSS 污泥巨蛇", "what": "吐酸 · 咕噜一下吐出来（第二个变体）",
     # 前 25 ms 是小声，head_db −12 卡掉；50 ms 处还有一下，是「咕噜—噗」。
     "seconds": 0.5, "batch": 11, "head_db": -12, "max_ms": 400, "hold_ms": 220, "hp_hz": 90,
     "text": "A monster hocking up and spitting a ball of slime: a short, gurgly, wet ptoo with a sticky splatter at the end, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_spit_3", "id": "sfx_serpent_spit", "group": "BOSS 污泥巨蛇", "what": "备选，没进游戏 · 吐毒液（41% 在 4 kHz 以上，太亮，不像黏的）",
     "seconds": 0.5, "batch": 11, "hold": True, "head_db": -30, "max_ms": 400, "hold_ms": 220, "hp_hz": 90,
     "text": "A large snake spitting venom: a quick, thick, wet splurt forced out under pressure, short and juicy, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_splat_1", "id": "sfx_serpent_splat", "group": "BOSS 污泥巨蛇", "what": "酸团落地 · 啪地溅开 + 滋滋",
     # 主体一声湿的「啪」（51% 在 150 Hz–1 kHz），后面有一点滋滋但比「啪」低 24 dB 以上：80 ms 后抬 6 dB，
     # 再叠 serpent_splat_3 的噼啪滋滋（只留 2.5 kHz 以上，低 8 dB）。
     "seconds": 1.0, "batch": 11, "head_db": -30, "max_ms": 800, "hold_ms": 450, "hp_hz": 90,
     "tail_lift": {"from_ms": 80, "db": 6, "ramp_ms": 60},
     "layers": [{"raw": "serpent_splat_3", "head_db": -30, "gain_db": -8, "hp_hz": 2500, "delay_ms": 40}],
     "text": "A glob of thick green acid splattering on a stone floor: a wet splash and splatter, then a short angry sizzle and fizz as it eats into the stone, under a second, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_splat_2", "id": "sfx_serpent_splat", "group": "BOSS 污泥巨蛇", "what": "酸团落地 · 重的一团砸开 + 滋滋（第二个变体）",
     # 更重（49% 在 150 Hz 以下），自己没有滋滋，同样叠 serpent_splat_3 的滋滋。
     "seconds": 1.0, "batch": 11, "gain_db": -2.1, "head_db": -30, "max_ms": 800, "hold_ms": 450, "hp_hz": 90,
     "layers": [{"raw": "serpent_splat_3", "head_db": -30, "gain_db": -8, "hp_hz": 2500, "delay_ms": 40}],
     "text": "A ball of toxic sludge hitting the ground: a heavy, gooey splat that bursts outward, followed by bubbling and hissing corrosion, under a second, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_splat_3", "id": "sfx_serpent_splat", "group": "BOSS 污泥巨蛇", "what": "（只当垫层用）酸液溅在铁和石头上的噼啪滋滋",
     "seconds": 1.0, "batch": 11, "layer_only": True,
     "text": "Corrosive acid splashing onto metal and stone: a sharp wet slap and spray, then crackling, fizzing sizzle fading quickly, under a second, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_seg_1", "id": "sfx_serpent_seg_break", "group": "BOSS 污泥巨蛇", "what": "打爆一节 · 铁环「铮」地崩开 + 湿的爆（第三个变体）",
     # 主体是铁环崩开的亮音（70% 在 1–4 kHz，3.7 kHz 的余响），没有肉：叠一声湿的爆（低 2 dB）和小怪倒地那条的闷响当身子（低 4 dB）。
     "seconds": 0.8, "batch": 11, "gain_db": -1.9, "head_db": -30, "max_ms": 550, "hold_ms": 300, "hp_hz": 70,
     "layers": [{"raw": "serpent_wetpop_2", "head_db": -30, "gain_db": -2, "hp_hz": 200},
                {"raw": "fall_small_6", "head_db": -30, "gain_db": -4}],
     "text": "A rusted iron pipe ring bursting apart on a living monster's body: a sharp metallic crack and clang of breaking iron combined with a wet, meaty, squelching pop. Short and satisfying, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_seg_2", "id": "sfx_serpent_seg_break", "group": "BOSS 污泥巨蛇", "what": "打爆一节 · 肉团爆开 + 铁环崩开的余响",
     # 主体偏肉（53% 在 150 Hz–1 kHz），叠 serpent_pipecrack_2 的铁环崩开（只留 800 Hz 以上，低 5 dB）。
     "seconds": 0.8, "batch": 11, "gain_db": -3.2, "head_db": -30, "max_ms": 550, "hold_ms": 300, "hp_hz": 70,
     "layers": [{"raw": "serpent_pipecrack_2", "head_db": -30, "gain_db": -5, "hp_hz": 800}],
     "text": "A segment of a giant armored worm exploding: iron plates snapping and clattering apart and a juicy, gooey burst of flesh and slime. Short, punchy and satisfying, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_seg_3", "id": "sfx_serpent_seg_break", "group": "BOSS 污泥巨蛇", "what": "打爆一节 · 很重的一下 + 铁管咔地断 + 湿的啵（第二个变体）",
     # 主体很重（32% 在 150 Hz 以下）但只有 0.11 秒，叠一声铁管断（低 3 dB）和一声湿的啵（低 6 dB）。
     "seconds": 0.8, "batch": 11, "head_db": -30, "max_ms": 550, "hold_ms": 300, "hp_hz": 70,
     "layers": [{"raw": "serpent_pipecrack_1", "head_db": -30, "gain_db": -3},
                {"raw": "serpent_wetpop_1", "head_db": -30, "gain_db": -6}],
     "text": "A thick metal band around a fleshy creature cracking open: a hard metallic snap and ring, then a wet splat and a short hiss of escaping gas. Short and satisfying, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_wetpop_1", "id": "sfx_serpent_seg_break", "group": "BOSS 污泥巨蛇", "what": "（只当垫层用）湿的爆开 1",
     "seconds": 0.5, "batch": 11, "layer_only": True,
     "text": "A big wet, juicy, fleshy pop and squelch, like a swollen sack of slime bursting, short, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_wetpop_2", "id": "sfx_serpent_seg_break", "group": "BOSS 污泥巨蛇", "what": "（只当垫层用）湿的爆开 2",
     "seconds": 0.5, "batch": 11, "layer_only": True,
     "text": "A thick, gooey splurt and squish of something soft and wet bursting, short and meaty, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_pipecrack_1", "id": "sfx_serpent_seg_break", "group": "BOSS 污泥巨蛇", "what": "（只当垫层用）锈铁管崩开 1",
     "seconds": 0.5, "batch": 11, "layer_only": True,
     "text": "A thick rusted iron pipe cracking and bursting apart under a heavy blow: a sharp metallic crack and a short ringing clang, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_pipecrack_2", "id": "sfx_serpent_seg_break", "group": "BOSS 污泥巨蛇", "what": "（只当垫层用）锈铁管崩开 2",
     "seconds": 0.5, "batch": 11, "layer_only": True,
     "text": "A heavy cast-iron ring snapping in two: a hard, crunchy metal break with a brief clatter of pieces, starting instantly. No voice, no music, no reverb tail."},
    {"file": "serpent_clang_1", "id": "sfx_serpent_clang", "group": "BOSS 污泥巨蛇", "what": "刀枪不入 · 硬的一声「当」+ 弹开（第二个变体）",
     # 很硬很亮（72% 在 4 kHz 以上），下面垫第 2 条（低 6 dB），两个变体是同一块铁。
     "seconds": 0.5, "batch": 11, "head_db": -30, "max_ms": 400, "hold_ms": 200, "hp_hz": 120,
     "layers": [{"raw": "serpent_clang_2", "head_db": -30, "gain_db": -6}],
     "text": "A sword striking a thick armored iron helmet with no effect: one hard, ringing metallic clang and a short glancing ricochet, starting instantly. One hit only. No voice, no music, no reverb tail."},
    {"file": "serpent_clang_2", "id": "sfx_serpent_clang", "group": "BOSS 污泥巨蛇", "what": "刀枪不入 · 先闷后响的「当」",
     # 78% 在 1–4 kHz，先是闷的一下、再带一点铁的余响，约 0.2 秒掉 20 dB：是「砍上去被弹开」，不是「砍中了」。
     "seconds": 0.5, "batch": 11, "gain_db": -0.9, "head_db": -30, "max_ms": 400, "hold_ms": 200, "hp_hz": 120,
     "text": "A blade bouncing off a massive iron plate: a solid, dull-then-ringing metal clank, deflected and useless, starting instantly. One hit only. No voice, no music, no reverb tail."},
    {"file": "serpent_clang_3", "id": "sfx_serpent_clang", "group": "BOSS 污泥巨蛇", "what": "备选，没进游戏 · 铁钟一样的「叮」（4.4 kHz 的纯音，清晰度 0.89，反复砍会很刺耳）",
     "seconds": 0.5, "batch": 11, "hold": True, "head_db": -30, "max_ms": 420, "hold_ms": 200, "hp_hz": 120,
     "text": "A hammer hitting a huge iron bell-shaped helmet: one heavy, hard metallic tang with a short ring, starting instantly. One hit only. No voice, no music, no reverb tail."},
    {"file": "serpent_pustule_1", "id": "sfx_serpent_pustule", "group": "BOSS 污泥巨蛇", "what": "鼓包 · 咕噜咕噜鼓起来，第 0.88 秒啪地爆开",
     # 主体 0.1–0.9 秒一直在咕噜、越来越满，0.9 秒左右最响，1.1 秒就收了（83% 在 150 Hz–1 kHz）。
     # 但爆开那一下不够脆（2 kHz 以上比它低 22 dB），在 0.88 秒处叠一声湿的啵（低 2 dB）。
     "seconds": 1.5, "batch": 11, "head_db": -30, "hp_hz": 60, "max_ms": 1300, "hold_ms": 1150, "fade_out_ms": 80,
     "layers": [{"raw": "serpent_wetpop_1", "head_db": -30, "gain_db": -2, "delay_ms": 880}],
     "text": "A swollen glowing boil on a monster's body bubbling and swelling with a thick gurgling, growing tighter, then bursting with a loud wet pop and a spray of slime, about one and a half seconds. No voice, no music, no reverb tail."},
    {"file": "serpent_pustule_2", "id": "sfx_serpent_pustule", "group": "BOSS 污泥巨蛇", "what": "备选，没进游戏 · 鼓包（一上来最响，没有「鼓起来」）",
     "seconds": 1.5, "batch": 11, "hold": True, "head_db": -30, "hp_hz": 60,
     "text": "A pulsing blister of toxic sludge inflating with bubbling, squelching sounds, then popping violently with a gooey splatter and fizz, about one and a half seconds. No voice, no music, no reverb tail."},
    {"file": "serpent_pustule_3", "id": "sfx_serpent_pustule", "group": "BOSS 污泥巨蛇", "what": "备选，没进游戏 · 鼓包（一上来最响，0.5 秒以后才往下）",
     "seconds": 1.5, "batch": 11, "hold": True, "head_db": -30, "hp_hz": 60,
     "text": "Thick sludge bubbling and swelling inside a fleshy sack that stretches and creaks, then bursts with a sharp wet crack and a splash, about one and a half seconds. No voice, no music, no reverb tail."},
    {"file": "serpent_death_1", "id": "sfx_serpent_death", "group": "BOSS 污泥巨蛇", "what": "死了 · 长的哀嚎，0.8 秒起身体砸下来、铁管哗啦、漏气",
     # 主体是 3.5 秒长的哀嚎（71% 在 150 Hz–1 kHz，有音高、慢慢弱下去），但 300 Hz 以下比它低 27 dB，没有「塌下来」的分量。
     # 0.8 秒后叠第 2 条（低 2 dB）：它前 1.6 秒是重的砸地（300 Hz 以下 −3 到 −11 dB），后面是铁管哗啦和漏气，
     # 自己也带一声吼，两声叠起来更大。哀嚎先起，叫到一半身体砸下来。
     "seconds": 5.0, "batch": 11, "head_db": -40, "hp_hz": 35, "max_ms": 5400, "hold_ms": 4500, "fade_out_ms": 400,
     "layers": [{"raw": "serpent_death_2", "head_db": -40, "gain_db": -2, "delay_ms": 800}],
     "text": "A colossal mutated serpent dying: a long, agonized, wailing screech with a grinding metallic edge that slowly weakens into a wet, choking gurgle, while its huge iron-plated body collapses and crashes onto stone, rusted pipes clattering and steam hissing out. Tragic and enormous, about five seconds. No voice, no music, no reverb tail."},
    {"file": "serpent_death_2", "id": "sfx_serpent_death", "group": "BOSS 污泥巨蛇", "what": "（只当垫层用）哀嚎 + 几下砸地 + 漏气",
     "seconds": 5.0, "batch": 11, "layer_only": True,
     "text": "A giant snake monster's death: a huge, mournful roaring wail that cracks and fades, a heavy body slamming down in several crashes of metal and stone, and a long final hiss of escaping gas. About five seconds. No voice, no music, no reverb tail."},

    # ---- 2026-11-28 第十二批：第二关锻造室的机关（冷钢工厂，四周重型机器一直在干活）。时间照 sk-forge 会话的 src/data/forge.ts：
    # 锻造锤：预警 warnSec 1.0 → 砸下 0.12 → 停 0.45 → 升回 1.1；蒸汽炉：嘶 hissSec 1.0 → 喷 0.5 → 满着 4 → 散 1.5；
    # 升降地板：预警 warnSec 3 → 沉 8 → 升回 2；满地低雾：嘶 1.5 → 涨 2.5 → 满 8 → 散 3。
    # 代码放声的时刻：锤预警开始、锤砸到底、蒸汽开始嘶、蒸汽开始喷、撞到拉杆、地板开始预警、地板沉下去那一刻、低雾开始嘶。
    # 冷钢工厂的声音材料：铁链、绞盘、液压、大锤、铁砧、蒸汽阀、警报汽笛。和地牢那些声音分开：锤 ≠ 炮弹落地、
    # 蒸汽 ≠ 零档冷却（那个是 1–4 kHz 的「呲」，这里的是天花板上的大喷口，要更宽、更低的「轰」）。
    {"file": "forge_chain_1", "id": "sfx_forge_hammer_warn", "group": "锻造室机关", "what": "（只当垫层用）铁链和绞盘的中频",
     "seconds": 1.2, "batch": 12, "layer_only": True,
     "text": "A giant steam forge hammer held high on heavy iron chains: the chains rattle and clank, a winch ratchet strains and creaks under the load, building tension for about one second. Industrial, metallic, close. No impact. No voice, no music."},
    {"file": "forge_chain_2", "id": "sfx_forge_hammer_warn", "group": "锻造室机关", "what": "锤预警 · 铁链绷紧哗啦越来越响，第 1.0 秒卡扣「咔」地松开",
     # 代码：预警 1.0 秒，然后锤落下 0.12 秒砸到底（砸到底那一声是 sfx_forge_hammer_slam）。
     # 主体 forge_chain_2：0.1–0.7 秒一直很满的铁链哗啦和滑轮尖声（91% 在 4 kHz 以上，偏薄），
     # 下面垫 forge_chain_1 的铁链（41% 在 1–4 kHz，有中频，低 5 dB）。整体从 −8 dB 鼓到 0：越来越紧。
     # 最后叠 forge_release 的卡扣「咔」，落在第 1.0 秒（它自己的「咔」在开头 0.12 秒处，所以晚 0.88 秒放）：锤子就是这一下松开的。
     "seconds": 1.2, "batch": 12, "head_db": -30, "hp_hz": 80, "max_ms": 1120, "hold_ms": 1060, "fade_out_ms": 30, "swell_db": -8,
     "layers": [{"raw": "forge_chain_1", "head_db": -30, "gain_db": -5},
                {"raw": "forge_release", "head_db": -30, "gain_db": 0, "delay_ms": 880}],
     "text": "Heavy iron chains jangling and a big pulley squealing as a massive weight is hoisted and held, a tense mechanical rattle lasting about one second. No impact. No voice, no music."},
    {"file": "forge_release", "id": "sfx_forge_hammer_warn", "group": "锻造室机关", "what": "（只当垫层用）卡扣松开的「咔」",
     "seconds": 0.5, "batch": 12, "layer_only": True,
     "text": "A heavy iron catch releasing with a sharp, loud metallic clack, then a short rushing whoosh of something huge starting to fall. Starts instantly. No voice, no music."},
    {"file": "forge_slam_1", "id": "sfx_forge_hammer_slam", "group": "锻造室机关", "what": "锤砸到底 · 很沉的一下「轰」+ 铁的「哐」，0.45 秒后绞盘把锤拉回去",
     # 主体很沉（68% 在 150 Hz 以下），叠 forge_slam_2 的「哐」（50% 在 150 Hz–1 kHz、33% 在 1–4 kHz，低 3 dB）。
     # 代码里锤停 0.45 秒后升回 1.1 秒：0.45 秒处叠绞盘拉锤的棘轮和铁链（低 12 dB），声音跟着画面走完。
     "seconds": 1.5, "batch": 12, "gain_db": -3.0, "head_db": -30, "hp_hz": 35, "max_ms": 1800, "hold_ms": 1500, "fade_out_ms": 200,
     "layers": [{"raw": "forge_slam_2", "head_db": -30, "gain_db": -3},
                {"raw": "forge_hoist", "head_db": -30, "gain_db": -12, "delay_ms": 450}],
     "text": "A colossal steam-powered forge hammer slamming down onto a steel anvil: one enormous, crushing metallic impact with a deep thud and a loud ringing clang, sparks crackling, a short hiss of steam. Huge and heavy, starts instantly. No voice, no music."},
    {"file": "forge_slam_2", "id": "sfx_forge_hammer_slam", "group": "锻造室机关", "what": "（只当垫层用）铁的「哐」",
     "seconds": 1.5, "batch": 12, "layer_only": True,
     "text": "A giant industrial drop hammer striking a steel plate: a massive, punchy metal slam that shakes the floor, a bright ringing clang and rattling metal debris, starts instantly. No voice, no music."},
    {"file": "forge_slam_3", "id": "sfx_forge_hammer_slam", "group": "锻造室机关", "what": "锤砸到底 · 中频的「咚哐」+ 低的轰，绞盘拉回去（第二个变体）",
     # 主体在 150 Hz–1 kHz（80%），下面垫第 1 条的低频（低 6 dB），同样叠绞盘。五台锤轮流砸，两个变体轮着。
     "seconds": 1.5, "batch": 12, "head_db": -30, "hp_hz": 35, "max_ms": 1800, "hold_ms": 1500, "fade_out_ms": 200,
     "layers": [{"raw": "forge_slam_1", "head_db": -30, "gain_db": -6},
                {"raw": "forge_hoist", "head_db": -30, "gain_db": -12, "delay_ms": 450}],
     "text": "A huge forging press hammer coming down on red-hot iron: a heavy, deep metallic boom-clang, a burst of crackling sparks and a quick puff of steam, starts instantly. No voice, no music."},
    {"file": "forge_hoist", "id": "sfx_forge_hammer_slam", "group": "锻造室机关", "what": "（只当垫层用）绞盘把锤拉回去",
     "seconds": 1.5, "batch": 12, "layer_only": True,
     "text": "A heavy winch hauling a massive hammer back up on iron chains: a steady clanking ratchet and chain rattle with a low motor grind, about one second. No impact. No voice, no music."},
    {"file": "forge_vent_hiss_1", "id": "sfx_forge_steam_hiss", "group": "锻造室机关", "what": "蒸汽炉要喷 · 天花板喷口嘶嘶、噗噗冒小股汽，越来越响",
     # 1 秒一直很满的嘶（59% 在 4 kHz 以上，还有 20% 在 150 Hz–1 kHz 的噗噗），整体从 −6 dB 鼓上去，正好 1.0 秒接喷。
     "seconds": 1.2, "batch": 12, "head_db": -30, "hp_hz": 100, "max_ms": 1000, "hold_ms": 950, "fade_out_ms": 20, "swell_db": -6,
     "text": "A big steam vent in a factory ceiling about to blow: a rising, pressurized hiss with small sputtering puffs of steam and a rattling valve, getting stronger for one second. No big burst. No voice, no music."},
    {"file": "forge_vent_hiss_2", "id": "sfx_forge_steam_hiss", "group": "锻造室机关", "what": "备选，没进游戏 · 漏气的管子（92% 在 4 kHz 以上，只有细细一条嘶）",
     "seconds": 1.2, "batch": 12, "hold": True, "head_db": -30, "hp_hz": 100,
     "text": "A leaking overhead steam pipe building pressure: a thin hiss swelling louder, a valve chattering and small spurts of steam, about one second. No big burst. No voice, no music."},
    {"file": "forge_vent_hiss_3", "id": "sfx_forge_steam_hiss", "group": "锻造室机关", "what": "蒸汽炉要喷 · 嘶嘶、咕噜着往外冒（第二个变体）",
     # 更细（89% 在 4 kHz 以上），同样鼓上去、正好 1.0 秒。
     "seconds": 1.2, "batch": 12, "gain_db": -0.3, "head_db": -30, "hp_hz": 100, "max_ms": 1000, "hold_ms": 950, "fade_out_ms": 20, "swell_db": -6,
     "text": "A ceiling steam outlet sputtering: uneven bursts of hissing steam and gurgling condensation, nervous and rising, about one second. No big burst. No voice, no music."},
    {"file": "forge_vent_burst_1", "id": "sfx_forge_steam_burst", "group": "锻造室机关", "what": "备选，没进游戏 · 蒸汽炉喷（84% 在 4 kHz 以上，像一股尖的气，不像一大团汽）",
     "seconds": 2.5, "batch": 12, "hold": True, "head_db": -30, "hp_hz": 50,
     "text": "A huge steam vent in a factory ceiling bursting open: a sudden powerful roaring blast of steam rushing downward, broad and deep like a jet, then a long hissing release fading over two seconds. Forceful, not shrill. No voice, no music."},
    {"file": "forge_vent_burst_2", "id": "sfx_forge_steam_burst", "group": "锻造室机关", "what": "蒸汽炉喷 · 一大团汽「轰」地喷下来，再呲一阵",
     # 主体是很宽的一声「轰」（61% 在 150 Hz 以下、24% 在 150 Hz–1 kHz），之后嘶 2 秒；叠第 3 条一直很满的汽（低 5 dB）当「呲」。
     # 8 kHz 低通，不刺耳。和零档冷却（1–4 kHz 的「呲」）分得开：这一声的重心在低频。
     "seconds": 2.5, "batch": 12, "head_db": -30, "hp_hz": 50, "lp_hz": 8000, "max_ms": 2300, "hold_ms": 1700, "fade_out_ms": 300,
     "layers": [{"raw": "forge_vent_burst_3", "head_db": -30, "gain_db": -5}],
     "text": "A pressure valve blowing out on a giant steam furnace: an explosive whoosh of steam with a deep rumbling roar, settling into a steady fading hiss, about two seconds. Forceful, not shrill. No voice, no music."},
    {"file": "forge_vent_burst_3", "id": "sfx_forge_steam_burst", "group": "锻造室机关", "what": "蒸汽炉喷 · 一团汽「呲——」地涌出来，底下一声轰（第二个变体）",
     # 主体 2 秒一直很满的汽（73% 在 4 kHz 以上），下面垫第 2 条的「轰」（低 4 dB）。五个喷口轮流喷，两个变体轮着。
     "seconds": 2.5, "batch": 12, "gain_db": -4.9, "head_db": -30, "hp_hz": 50, "lp_hz": 8000, "max_ms": 2300, "hold_ms": 1700, "fade_out_ms": 300,
     "layers": [{"raw": "forge_vent_burst_2", "head_db": -30, "gain_db": -4}],
     "text": "A massive cloud of steam venting from an industrial ceiling pipe: a thick, booming rush of air and vapor, then a softer billowing hiss dying away, about two seconds. Forceful, not shrill. No voice, no music."},
    {"file": "forge_lever_1", "id": "sfx_forge_lever", "group": "锻造室机关", "what": "拉杆 · 铁拉杆哐地扳到底，机构咬上",
     # 41% 在 150 Hz–1 kHz、44% 在 1–4 kHz，一上来就到顶，约 0.2 秒掉 20 dB。
     "seconds": 0.8, "batch": 12, "head_db": -30, "max_ms": 600, "hold_ms": 400, "hp_hz": 70,
     "text": "A big iron lever on a factory control panel being thrown hard: a heavy metallic clunk as it slams into place, a quick ratchet and a deep mechanical latch engaging. Under a second, starts instantly. No voice, no music."},
    {"file": "forge_lever_2", "id": "sfx_forge_lever", "group": "锻造室机关", "what": "备选，没进游戏 · 钢拉杆（只有 0.1 秒的一下，太薄）",
     "seconds": 0.8, "batch": 12, "hold": True, "head_db": -30, "max_ms": 750, "hold_ms": 500, "hp_hz": 70,
     "text": "Pulling a heavy steel switch lever in a steam factory: a grinding scrape, then a loud chunky clack as it locks, with a hiss of a released valve. Under a second, starts instantly. No voice, no music."},
    {"file": "forge_lever_3", "id": "sfx_forge_lever", "group": "锻造室机关", "what": "拉杆 · 道岔拉杆一扳、齿轮咔地咬上（第二个变体）",
     # 和第 1 条差不多厚，多一点铁的余响。
     "seconds": 0.8, "batch": 12, "gain_db": -1.4, "head_db": -30, "max_ms": 600, "hold_ms": 400, "hp_hz": 70,
     "text": "A large railway-style switch lever thrown in an iron foundry: a solid metal thunk and a ringing clank, gears catching. Under a second, starts instantly. No voice, no music."},
    {"file": "forge_alarm_1", "id": "sfx_forge_floor_warn", "group": "锻造室机关", "what": "（只当垫层用）蒸汽汽笛警报",
     "seconds": 3.0, "batch": 12, "layer_only": True,
     "text": "A factory floor section about to drop into a furnace: a loud steam whistle alarm sounds in two long blasts while heavy steel floor plates shake and rattle and hydraulic pistons groan, about three seconds, building urgency. No voice, no music."},
    {"file": "forge_alarm_2", "id": "sfx_forge_floor_warn", "group": "锻造室机关", "what": "备选，没进游戏 · 警铃连响（2.7 kHz 的铃一直响 3 秒，太尖）",
     "seconds": 3.0, "batch": 12, "hold": True, "head_db": -30, "hp_hz": 50,
     "text": "An industrial warning: a pulsing mechanical alarm bell clanging rapidly over grinding gears and trembling, rattling metal floor grates, about three seconds, getting more intense. No voice, no music."},
    {"file": "forge_floorshake", "id": "sfx_forge_floor_warn", "group": "锻造室机关", "what": "地板要沉 · 钢板越抖越厉害、液压呻吟，上面一声长的汽笛，正好 3 秒",
     # 代码：预警 3 秒（地板抖、边上发洋红），然后沉下去（沉那一声是 sfx_forge_floor_sink）。
     # 主体是钢板抖和液压呻吟（44% 在 150 Hz–1 kHz、51% 在 1–4 kHz），但它 2.2 秒以后就弱下去了：整体放慢到 0.8 倍
     # （低 4 个半音，钢板更沉；满着的那一段拉到 2.75 秒），再整体从 −8 dB 鼓上去，截在正好 3.0 秒。
     # 上面叠第 1 条的蒸汽汽笛（E4，清晰度 0.77，0.5–2.6 秒一直响，低 5 dB）：一听就是「快跑」。
     "seconds": 3.0, "batch": 12, "head_db": -30, "hp_hz": 50, "speed": 0.8, "swell_db": -8, "exact_ms": 3000, "fade_out_ms": 40,
     "layers": [{"raw": "forge_alarm_1", "head_db": -30, "gain_db": -5}],
     "text": "Heavy steel floor plates trembling and rattling violently over a furnace, hydraulic supports groaning and creaking under strain, building for three seconds. No alarm, no impact. No voice, no music."},
    {"file": "forge_sink_1", "id": "sfx_forge_floor_sink", "group": "锻造室机关", "what": "（只当垫层用）液压泄气 + 铁板哗啦",
     "seconds": 2.5, "batch": 12, "layer_only": True,
     "text": "A huge section of steel factory floor dropping into a furnace pit: hydraulics release with a loud hiss, the massive plate falls with a booming metallic crash, and a roaring blast of fire and heat rushes up from below. Starts instantly, about two seconds. No voice, no music."},
    {"file": "forge_sink_2", "id": "sfx_forge_floor_sink", "group": "锻造室机关", "what": "备选，没进游戏 · 铁台砸进铁水（1.3 秒处又响一下，像两件事）",
     "seconds": 2.5, "batch": 12, "hold": True, "head_db": -30, "hp_hz": 35,
     "text": "A heavy iron floor lift slamming down into a pit of molten metal: a deep crashing clang, grinding gears, and a fierce whoosh of flames and sizzling heat. Starts instantly, about two seconds. No voice, no music."},
    {"file": "forge_sink_3", "id": "sfx_forge_floor_sink", "group": "锻造室机关", "what": "地板沉下去 · 整块钢板轰地落下、刮擦，下面的火窜上来",
     # 主体是很低的一声轰、之后 1.5 秒的低频（67% 在 150 Hz 以下），像钢板落进炉膛、火窜上来；
     # 开头叠第 1 条的液压泄气 + 铁板哗啦（54% 在 1–4 kHz，低 4 dB）：一下就知道是「铁的地板」掉下去了。
     "seconds": 2.5, "batch": 12, "head_db": -30, "hp_hz": 35, "max_ms": 2300, "hold_ms": 1600, "fade_out_ms": 300,
     "layers": [{"raw": "forge_sink_1", "head_db": -30, "gain_db": -4}],
     "text": "A gigantic steel platform collapsing downward: a massive low boom and metal scraping, then a roaring furnace fire flaring up with crackling. Starts instantly, about two seconds. No voice, no music."},
    {"file": "forge_flood_1", "id": "sfx_forge_flood", "group": "锻造室机关", "what": "（只当垫层用）一大片汽一直很满地涌",
     "seconds": 5.0, "batch": 12, "layer_only": True,
     "text": "Steam flooding a huge factory floor: many valves start hissing at once all around, the hiss builds over a second and a half into a wide, low rushing roar of vapor spreading across the ground, then slowly settles. Atmospheric, enveloping, about four seconds. No voice, no music."},
    {"file": "forge_flood_2", "id": "sfx_forge_flood", "group": "锻造室机关", "what": "满地低雾 · 四面八方的管子嘶起来，1.5 秒后一大片汽轰地铺开",
     # 代码：嘶 1.5 秒 → 涨 2.5 秒 → 满 8 秒 → 散 3 秒，声音在开始嘶时放一次。
     # 主体 forge_flood_2 是从小到大的一片嘶（1.7 秒到最响，72% 在 1–4 kHz），正好对上「嘶 1.5 秒」；
     # 1.5 秒处叠第 1 条一直很满的汽（低 6 dB，有 150 Hz–1 kHz 的身子）：雾涨起来那一段。5.6 秒收完，满着的后几秒交给画面。
     "seconds": 5.0, "batch": 12, "head_db": -50, "hp_hz": 40, "max_ms": 5600, "hold_ms": 4200, "fade_out_ms": 600,
     "layers": [{"raw": "forge_flood_1", "head_db": -50, "gain_db": -6, "delay_ms": 1500}],
     "text": "A massive steam leak filling an industrial hall: a growing chorus of hissing pipes swelling into a deep, rolling whoosh of fog creeping over the floor, about four seconds, fading gently. No voice, no music."},
    {"file": "forge_flood_3", "id": "sfx_forge_flood", "group": "锻造室机关", "what": "备选，没进游戏 · 泄压阀（开头冲一下，后面 4 秒都在 −25 dB，像没了）",
     "seconds": 5.0, "batch": 12, "hold": True, "head_db": -50, "hp_hz": 40,
     "text": "Pressure release valves opening across a steam factory: hissing rising from everywhere, a low rumbling rush of steam pouring out and rolling across the ground, about four seconds, settling at the end. No voice, no music."},

    # ---- 2026-11-28 第十三批：第二关锻造室的 6 种机械敌人（Jacky 同意的方案在 sk-forge 会话的 docs/调研/锻造室-机械敌人.md）。
    # 时间照那边 src/data/forge.ts 的 FORGE.enemies：焊工贴近先瞄 aimSec 0.5 秒（焊枪变亮）→ 喷火 fireSec 0.25 → 收 0.6；
    # 锅炉炸弹离骑士 120 以内开始升压 fuseSec 1.0 秒后炸；冲车撞墙愣 wallStunSec 1.0 秒。
    # 那边实测 20 秒里：焊工喷火 12 次、炸弹炸 8 次 + 泄压 40 次（会连锁）、无人机抓零件 48 次、冲车撞墙 4 次——
    # 抓零件和泄压是最密的两个，要短、要轻、要有变体。
    {"file": "welder_arc_1", "id": "sfx_forge_welder", "group": "锻造室敌人", "what": "焊工 · 焊枪起弧，嗞嗞声越来越响（素材 1）",
     "seconds": 0.6, "batch": 13, "layer_only": True,
     "text": "A welding torch arc striking up and charging: a crackling electric buzz and hiss growing louder for half a second. No flame burst. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "welder_arc_2", "id": "sfx_forge_welder", "group": "锻造室敌人", "what": "焊工 · 焊枪起弧（素材 2）",
     "seconds": 0.6, "batch": 13, "layer_only": True,
     "text": "An electric welder's arc sputtering to life: sizzling, snapping sparks and a rising electric hum, half a second. No flame burst. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "welder_flame_1", "id": "sfx_forge_welder", "group": "锻造室敌人", "what": "焊工 · 往前喷一小股火（素材 1）",
     "seconds": 0.5, "batch": 13, "layer_only": True,
     "text": "A welding torch shooting a short, fierce jet of flame forward: a sharp whoosh of fire with a gassy roar, a quarter of a second, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "welder_flame_2", "id": "sfx_forge_welder", "group": "锻造室敌人", "what": "焊工 · 喷火（素材 2）",
     "seconds": 0.5, "batch": 13, "layer_only": True,
     "text": "A small blowtorch flaring out in one quick burst: a hot, hissing puff of flame, short and punchy, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "welder_full_1", "id": "sfx_forge_welder", "group": "锻造室敌人", "what": "备选，没进游戏 · 起弧 + 喷火一条出（一上来最响，没有「先停半秒变亮」）",
     "seconds": 1.0, "batch": 13, "hold": True, "head_db": -30, "hp_hz": 120,
     "text": "A welding robot: its torch crackles and buzzes brighter for half a second, then shoots a short fierce burst of flame forward. Dry one-shot game sound, no voice, no music, no reverb."},
    # 成品两个变体：起弧（0–0.5 秒，从 −8 dB 鼓上去）+ 0.5 秒处喷火（welder_flame_1 的「呼」+ welder_flame_2 低 6 dB 的「轰」当身子）。
    # 代码：贴近先停 aimSec 0.5 秒、焊枪变亮，再喷 fireSec 0.25 秒——声音就在开始瞄的那一刻放一次。
    {"file": "welder_1", "id": "sfx_forge_welder", "group": "锻造室敌人", "what": "焊工 · 焊枪嗞嗞起弧越来越响，第 0.5 秒呼地喷一股火",
     "from": {"raw": "welder_arc_2", "at_ms": 10, "len_ms": 500, "pre_ms": 0},
     "seconds": 0.5, "batch": 13, "gain_db": -3.6, "head_db": -70, "tail_db": -70, "swell_db": -8, "max_ms": 950, "hold_ms": 760, "hp_hz": 120, "fade_in_ms": 20,
     "layers": [{"raw": "welder_flame_1", "head_db": -30, "gain_db": 0, "delay_ms": 500},
                {"raw": "welder_flame_2", "head_db": -30, "gain_db": -6, "delay_ms": 500}],
     "text": "（不是单独生成的：welder_arc_2 的前 0.5 秒 + welder_flame_1 + welder_flame_2）"},
    {"file": "welder_2", "id": "sfx_forge_welder", "group": "锻造室敌人", "what": "焊工 · 火花噼啪起弧，第 0.5 秒喷火（第二个变体）",
     "from": {"raw": "welder_arc_1", "at_ms": 0, "len_ms": 500, "pre_ms": 0},
     "seconds": 0.5, "batch": 13, "head_db": -70, "tail_db": -70, "swell_db": -8, "max_ms": 950, "hold_ms": 760, "hp_hz": 120, "fade_in_ms": 20,
     "layers": [{"raw": "welder_flame_1", "head_db": -30, "gain_db": 0, "delay_ms": 500},
                {"raw": "welder_flame_2", "head_db": -30, "gain_db": -6, "delay_ms": 500}],
     "text": "（不是单独生成的：welder_arc_1 的前 0.5 秒 + welder_flame_1 + welder_flame_2）"},
    {"file": "drone_grab_1", "id": "sfx_forge_drone_grab", "group": "锻造室敌人", "what": "无人机抓零件 · 伺服一转、钢爪咔地合上",
     # 三条都是先有 0.15–0.25 秒越来越响的伺服声、最后才是爪子合上那一下；抓零件是一瞬间的事，卡到快合上的地方，0.22 秒以内。
     "seconds": 0.5, "batch": 13, "gain_db": -6.4, "head_db": -6, "max_ms": 220, "hold_ms": 120, "hp_hz": 200,
     "text": "A small flying drone's steel hook claw snapping shut on a metal part: a quick, crisp clack of claws and a tiny metallic clink, with a short servo whir. Very short, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "drone_grab_2", "id": "sfx_forge_drone_grab", "group": "锻造室敌人", "what": "无人机抓零件 · 钢爪啪地一夹（第二个变体）",
     "seconds": 0.5, "batch": 13, "head_db": -8, "max_ms": 220, "hold_ms": 120, "hp_hz": 200,
     "text": "A mechanical grabber arm pinching a small gear: a short servo zip and a sharp metal snap, very short, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "drone_grab_3", "id": "sfx_forge_drone_grab", "group": "锻造室敌人", "what": "无人机抓零件 · 小爪子嗒地夹起螺栓（第三个变体）",
     "seconds": 0.5, "batch": 13, "gain_db": -2.1, "head_db": -8, "max_ms": 220, "hold_ms": 120, "hp_hz": 200,
     "text": "A tiny robotic claw grabbing a bolt off the floor: a light metallic tick-clack and a quick whir as it lifts, very short, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "bomb_fuse_1", "id": "sfx_forge_bomb_fuse", "group": "锻造室敌人", "what": "备选，没进游戏 · 升压（一上来最响、往下掉，像泄气不像升压）",
     "seconds": 1.3, "batch": 13, "hold": True, "head_db": -30, "hp_hz": 120,
     "text": "A small walking boiler about to explode: pressure building fast, a steam whistle shrieking higher and higher, the metal tank creaking and rattling, for one second, ending at its peak with no explosion. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "bomb_fuse_2", "id": "sfx_forge_bomb_fuse", "group": "锻造室敌人", "what": "锅炉炸弹升压 · 汽笛越叫越高、越来越响，正好 1 秒，停在最高处",
     # 代码：离骑士 120 以内开始升压，fuseSec 1.0 秒后炸（炸那一声是 sfx_forge_bomb_boom）。
     # 这条是一声一直响着的汽笛（D5，清晰度 0.46，0.1–0.85 秒一直满，79% 在 150 Hz–1 kHz），但音高是平的。
     # 模型不怎么听「越来越高」，自己做滑音：播放速度从 0.7 滑到 1.2（从低 6 个半音升到高 3 个半音），再从 −6 dB 鼓上去，截在正好 1.0 秒。
     "seconds": 1.3, "batch": 13, "head_db": -30, "hp_hz": 120, "glide": {"from": 0.7, "to": 1.2}, "swell_db": -6, "exact_ms": 1000, "fade_out_ms": 4,
     "text": "An overheating pressure tank: a rising, urgent steam whistle and a hissing safety valve, the iron shell groaning and ticking, building for one second, cut off at the top with no explosion. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "bomb_fuse_3", "id": "sfx_forge_bomb_fuse", "group": "锻造室敌人", "what": "备选，没进游戏 · 升压（0.2 秒就掉下去）",
     "seconds": 1.3, "batch": 13, "hold": True, "head_db": -30, "hp_hz": 120,
     "text": "A kettle-like steam bomb about to burst: a whistle climbing in pitch over one second, bubbling and rattling inside, getting frantic, no explosion. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "bomb_boom_1", "id": "sfx_forge_bomb_boom", "group": "锻造室敌人", "what": "锅炉炸弹炸开 · 铁罐「嘭」地崩开 + 一大股汽喷出来",
     # 主体是铁罐崩开那一下（29% 在 150 Hz 以下、53% 在 150 Hz–1 kHz），叠第 3 条的蒸汽爆喷（60% 在 1–4 kHz，低 5 dB）。
     # 和油桶爆炸（sfx_barrel_explode，更脆、更像爆竹）分开：这一个是「罐子 + 汽」。
     "seconds": 1.0, "batch": 13, "gain_db": -2.4, "head_db": -30, "max_ms": 750, "hold_ms": 420, "hp_hz": 60,
     "layers": [{"raw": "bomb_boom_3", "head_db": -30, "gain_db": -5}],
     "text": "A small steam boiler bursting apart: a sharp, punchy bang of a metal tank rupturing, a violent blast of hissing steam and metal shards rattling, under one second, starting instantly. Compact. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "bomb_boom_2", "id": "sfx_forge_bomb_boom", "group": "锻造室敌人", "what": "锅炉炸弹炸开 · 第二个变体（更紧的一下）",
     # 主体更紧（64% 在 150 Hz–1 kHz，0.14 秒掉 20 dB），同样叠蒸汽。
     "seconds": 1.0, "batch": 13, "head_db": -30, "max_ms": 750, "hold_ms": 420, "hp_hz": 60,
     "layers": [{"raw": "bomb_boom_3", "head_db": -30, "gain_db": -5}],
     "text": "A pressure tank exploding: a crisp metallic boom with a burst of scalding steam and a short clatter of iron pieces, under one second, starting instantly. Compact. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "bomb_boom_3", "id": "sfx_forge_bomb_boom", "group": "锻造室敌人", "what": "（只当垫层用）蒸汽爆喷 + 铁片叮当",
     "seconds": 1.0, "batch": 13, "layer_only": True,
     "text": "A riveted boiler blowing its top: a loud cracking blast of steam and iron, a whistle cut off mid-shriek, debris pinging, under one second, starting instantly. Compact. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "bomb_pop_1", "id": "sfx_forge_bomb_pop", "group": "锻造室敌人", "what": "锅炉炸弹泄压 · 闷的「噗」+ 一小股「嘶」",
     # 主体是一声有音高的闷「噗」（230 Hz，74% 在 150 Hz–1 kHz，约 70 ms 掉 20 dB），叠第 2 条的「嘶」（只留 3 kHz 以上、前 0.2 秒，低 10 dB）。
     "seconds": 0.5, "batch": 13, "gain_db": -1.4, "head_db": -30, "max_ms": 260, "hold_ms": 120, "hp_hz": 100,
     "layers": [{"raw": "bomb_pop_2", "head_db": -30, "gain_db": -10, "hp_hz": 3000, "take_ms": 200}],
     "text": "A small pressure tank venting and popping when punctured: one short, dull pop and a quick puff of hissing steam, small and light, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "bomb_pop_2", "id": "sfx_forge_bomb_pop", "group": "锻造室敌人", "what": "（只当垫层用）泄压的「嘶」",
     "seconds": 0.5, "batch": 13, "layer_only": True,
     "text": "A dented steam canister bursting a seam: a soft, hollow metal pop with a brief pssht of escaping steam, short and light, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "bomb_pop_3", "id": "sfx_forge_bomb_pop", "group": "锻造室敌人", "what": "锅炉炸弹泄压 · 更短的「噗」+ 嘶（第二个变体）",
     # 主体是 16 ms 就掉下去的一下闷响，同样叠「嘶」。连锁时一串噗噗噗，两个变体轮着。
     "seconds": 0.5, "batch": 13, "head_db": -30, "max_ms": 260, "hold_ms": 120, "hp_hz": 100,
     "layers": [{"raw": "bomb_pop_2", "head_db": -30, "gain_db": -10, "hp_hz": 3000, "take_ms": 200}],
     "text": "A tiny boiler releasing its pressure in one go: a quick thump-pop and a short hiss, small, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "ram_crash_1", "id": "sfx_forge_ram_crash", "group": "锻造室敌人", "what": "冲车撞墙 · 更脆的一下撞击，愣住（第二个变体）",
     # 主体更短更脆（0.28 秒掉 20 dB），同样叠愣住的那一段。
     "seconds": 1.3, "batch": 13, "head_db": -30, "max_ms": 1150, "hold_ms": 750, "hp_hz": 40,
     "layers": [{"raw": "ram_crash_3", "head_db": -30, "gain_db": -6}],
     "text": "An armored iron battering-ram cart slamming into a stone wall at full speed: a heavy, crunching metal crash, rattling plates and a ringing, groaning creak of bent metal as it sits stunned. About one second, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "ram_crash_2", "id": "sfx_forge_ram_crash", "group": "锻造室敌人", "what": "冲车撞墙 · 「哐」地撞上、螺栓铁片哗啦掉，铁皮嗡嗡响着愣住",
     # 主体撞击 + 哗啦（四个频段都有），叠第 3 条（低 6 dB）：它撞完以后 0.4 秒一直满着，是发动机冒汽、愣住的那一段，正好对上代码里愣 1 秒。
     "seconds": 1.3, "batch": 13, "gain_db": -2.3, "head_db": -30, "max_ms": 1150, "hold_ms": 750, "hp_hz": 40,
     "layers": [{"raw": "ram_crash_3", "head_db": -30, "gain_db": -6}],
     "text": "A heavy iron mine cart crashing head-on into a brick wall: a massive clang and crunch, loose bolts and plates clattering down, a wobbling metal ring dying out. About one second, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "ram_crash_3", "id": "sfx_forge_ram_crash", "group": "锻造室敌人", "what": "（只当垫层用）撞完冒汽、愣住",
     "seconds": 1.3, "batch": 13, "layer_only": True,
     "text": "A steam-powered battering ram smashing into a steel wall: a deep, thudding metal impact, a burst of steam from its engine and a dazed, sputtering hiss. About one second, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},

    # ---- 2026-11-28 第十四批：打击感第二轮的两个音效（依据 docs/调研/打击感改版/05_震屏以外的打击感手段.md 第 5 节）。
    # sfx_kill_confirm：一刀砍死了怪才响，叠在 sfx_hit 上（代码 GameScene：音量 0.8 + 每多杀一只 0.05，最多 1.2）。
    #   要短、脆、明亮，60–120 ms，像骨头或铁皮被一刀砍断的「咔」；不要低频、不要拖尾；要和 sfx_hit、击杀声一起响也分得开。
    #   现有的命中声 hit_1–3 主要在 4 kHz 以上（重心 4.3–5.7 kHz），所以确认音放在 1–4 kHz 的「咔」上：900 Hz 高通、7 kHz 低通，
    #   和命中声的「呲」错开一个频段；长度靠我自己收到 110 ms。
    # sfx_impact_low：大事件的低频冲击（过热爆炸、打死精英、BOSS 死、巨蛇破土、自己受伤；同时音乐压低一下）。
    #   调研建议两层：40–60 Hz 往下滑的「咚」+ 100–200 Hz 的胸腔感（笔记本喇叭放不出 60 Hz 以下）。250–400 ms，起音要快。
    #   40–60 Hz 那层用正弦自己合成（滑音、起音、包络都要准，模型给不了这么干净的次低频）；100–200 Hz 那层用生成的闷响
    #   滤出来，有真实的质感。合成在 tools/audio/b14_impact.py。
    {"file": "kill_confirm_1", "id": "sfx_kill_confirm", "group": "打击感第二轮", "what": "击杀确认 · 干骨头咔地折断",
     # 52% 在 1–4 kHz、39% 在 4 kHz 以上，约 66 ms 掉 20 dB；275 ms 处还有一下，收到 110 ms 就没了。
     "seconds": 0.5, "batch": 14, "gain_db": -1.8, "head_db": -30, "max_ms": 110, "hold_ms": 35, "hp_hz": 900, "lp_hz": 7000,
     "text": "A single sharp, dry crack of a bone snapping in half, very short and bright, starting instantly. Dry, one hit only, no reverb, no voice, no music."},
    {"file": "kill_confirm_2", "id": "sfx_kill_confirm", "group": "打击感第二轮", "what": "击杀确认 · 一刀切开薄铁皮，带一点铁的音（第二个变体）",
     # 前 100 ms 是小声的预响，head_db −3 卡到最响那一下上；带一点 843 Hz 的铁皮音（清晰度 0.33），比另外两条「铮」一点。
     "seconds": 0.5, "batch": 14, "gain_db": -7.2, "head_db": -3, "max_ms": 110, "hold_ms": 35, "hp_hz": 900, "lp_hz": 7000,
     "text": "A blade slicing clean through a thin sheet of tin: one crisp, bright metallic snap, very short, starting instantly. Dry, one hit only, no reverb, no voice, no music."},
    {"file": "kill_confirm_3", "id": "sfx_kill_confirm", "group": "打击感第二轮", "what": "备选，没进游戏 · 木棍断（8 ms 的一下，64% 在 4 kHz 以上，太细，和命中声挤在一个频段）",
     "seconds": 0.5, "batch": 14, "hold": True, "head_db": -30, "max_ms": 110, "hold_ms": 35, "hp_hz": 900, "lp_hz": 7000,
     "text": "A dry wooden stick breaking with one sharp, clean, bright crack, very short, starting instantly. Dry, one hit only, no reverb, no voice, no music."},
    {"file": "kill_confirm_4", "id": "sfx_kill_confirm", "group": "打击感第二轮", "what": "备选，没进游戏 · 铁链斩断（99% 在 4 kHz 以上，就是命中声那一段）",
     "seconds": 0.5, "batch": 14, "hold": True, "head_db": -30, "max_ms": 110, "hold_ms": 35, "hp_hz": 900, "lp_hz": 7000,
     "text": "A steel chain link cut through by an axe: one tight, bright, cracking metal snap, very short, starting instantly. Dry, one hit only, no reverb, no voice, no music."},
    {"file": "kill_confirm_5", "id": "sfx_kill_confirm", "group": "打击感第二轮", "what": "击杀确认 · 甲壳一下劈开（第三个变体）",
     # 16 ms 就掉 20 dB 的一下脆响，53% 在 1–4 kHz。
     "seconds": 0.5, "batch": 14, "head_db": -30, "max_ms": 110, "hold_ms": 35, "hp_hz": 900, "lp_hz": 7000,
     "text": "A hard beetle shell or armor plate cracked open by one strike: a quick, crunchy, bright crack, very short, starting instantly. Dry, one hit only, no reverb, no voice, no music."},
    {"file": "impact_body_1", "id": "sfx_impact_low", "group": "打击感第二轮", "what": "（只当垫层用）很沉的一下闷锤 1",
     "seconds": 0.5, "batch": 14, "layer_only": True,
     "text": "One deep, heavy, punchy thud, like a giant bass drum or a sledgehammer hitting packed earth, very short, no ringing, starting instantly. Dry, one hit only, no reverb, no voice, no music."},
    {"file": "impact_body_2", "id": "sfx_impact_low", "group": "打击感第二轮", "what": "（只当垫层用）很沉的一下闷锤 2",
     "seconds": 0.5, "batch": 14, "layer_only": True,
     "text": "A massive low punch of a heavy impact into a thick padded wall: one solid, deep, chesty thump, very short, starting instantly. Dry, one hit only, no reverb, no voice, no music."},
    {"file": "impact_body_3", "id": "sfx_impact_low", "group": "打击感第二轮", "what": "（只当垫层用）很沉的一下闷锤 3",
     "seconds": 0.5, "batch": 14, "layer_only": True,
     "text": "A huge cinematic impact hit: one fast, deep, dull boom with weight in the low mids, very short, no tail, starting instantly. Dry, one hit only, no reverb, no voice, no music."},
    # 成品三个变体：tools/audio/b14_impact.py 合成（次低频正弦滑音 + impact_body_3 的 90–260 Hz 胸腔层；第 3 个再垫一点 impact_body_1）。
    {"file": "impact_low_1", "id": "sfx_impact_low", "group": "打击感第二轮", "what": "低频冲击 · 62→42 Hz 往下滑的「咚」+ 胸腔层",
     "seconds": 0.4, "built": True, "batch": 14, "gain_db": -2.1, "head_db": -60, "hp_hz": 25, "max_ms": 400, "hold_ms": 300, "fade_out_ms": 30,
     "text": "（不是单独生成的：tools/audio/b14_impact.py 合成）"},
    {"file": "impact_low_2", "id": "sfx_impact_low", "group": "打击感第二轮", "what": "低频冲击 · 56→38 Hz，更沉、更长一点（第二个变体）",
     "seconds": 0.4, "built": True, "batch": 14, "gain_db": -2.1, "head_db": -60, "hp_hz": 25, "max_ms": 400, "hold_ms": 300, "fade_out_ms": 30,
     "text": "（不是单独生成的：tools/audio/b14_impact.py 合成）"},
    {"file": "impact_low_3", "id": "sfx_impact_low", "group": "打击感第二轮", "what": "低频冲击 · 50→40 Hz + 一点真实的闷响（第三个变体）",
     "seconds": 0.4, "built": True, "batch": 14, "head_db": -60, "hp_hz": 25, "max_ms": 400, "hold_ms": 300, "fade_out_ms": 30,
     "text": "（不是单独生成的：tools/audio/b14_impact.py 合成）"},

    # ---- 2026-11-28 第十五批：第二关 BOSS「MK II」（方案 docs/调研/锻造室-MKII.md，Jacky 已点头）。
    # 时间照 sk-forge 会话 worktree 里的 src/data/mk2.ts（只读）：踩踏抬脚 warn 0.8、钉住 plant 1.0；锤扫 warn 0.7；
    # 整舱导弹 warn 2.5 后 1.0 秒内落 16 发；机枪亮 windup 1.0、每秒 8 发、每 2.4 秒换弹停 1.5；跪下 kneelSec 2 后爆腿；
    # 阶段二冲刺瞄 0.6、撞墙愣 1.2、两次冲刺之间爬（crawl 150）；火箭发射口开 0.5、3–5 发；扇射预警 0.4、7 发；
    # 阶段三转圈激光预警 1.0、转 5 秒；八向爆射预警 0.8、亮 0.3；脉冲预警 1.0、扩散 0.35；护甲碎完剩下的工段每 0.8 秒塌一块。
    # 先出素材（都是 hold / layer_only），量完再挑、做成品。
    {"file": "mk2_step_1", "id": "sfx_mk2_step", "group": "BOSS MK II", "what": "阶段一 · 沉重脚步（第 1 个变体）",
     "seconds": 1.0, "batch": 15, "head_db": -30, "hp_hz": 35, "max_ms": 600, "hold_ms": 350,
     "text": "A giant steampunk walking machine taking one heavy step: a deep, ground-shaking iron foot thud on a steel floor, a short hydraulic hiss and servo whine as the leg settles, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_step_2", "id": "sfx_mk2_step", "group": "BOSS MK II", "what": "阶段一 · 沉重脚步（第 2 个变体）",
     "seconds": 1.0, "batch": 15, "gain_db": -1.5, "head_db": -30, "hp_hz": 35, "max_ms": 600, "hold_ms": 350,
     "text": "One footstep of a colossal iron mech: a massive metallic clank and deep boom on the floor, armor plates rattling, a short pneumatic sigh, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_step_3", "id": "sfx_mk2_step", "group": "BOSS MK II", "what": "阶段一 · 沉重脚步（第 3 个变体）",
     "seconds": 1.0, "batch": 15, "gain_db": -3.1, "head_db": -30, "hp_hz": 35, "max_ms": 600, "hold_ms": 350,
     "text": "A huge robot foot landing on a metal factory floor: a heavy low thump with a sharp metal clang on top, a piston hiss after, under one second, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_stomp_1", "id": "sfx_mk2_stomp", "group": "BOSS MK II", "what": "备选，没进游戏 · 踩踏（77% 在 150 Hz 以下，笔记本上只剩一点点）",
     "seconds": 1.5, "batch": 15, "hold": True, "head_db": -30,
     "text": "A giant war machine stomping down with full force: a colossal ground-shaking slam of an iron foot, the steel floor buckling and cracking, debris bouncing, a deep boom, starting instantly. No voice, no music."},
    {"file": "mk2_stomp_2", "id": "sfx_mk2_stomp", "group": "BOSS MK II", "what": "阶段一 · 踩踏砸下：铁脚砸弯地板、碎屑弹起来",
     # 56% 在 150 Hz–1 kHz：笔记本上也听得到砸地板的那一下。
     "seconds": 1.5, "batch": 15, "gain_db": -3.6, "head_db": -20, "hp_hz": 30, "max_ms": 1200, "hold_ms": 700,
     "text": "An enormous mechanical foot smashing into a metal floor: a massive crunching impact with a deep low boom, plates denting, rivets and rubble scattering, starting instantly. No voice, no music."},
    {"file": "mk2_stomp_3", "id": "sfx_mk2_stomp", "group": "BOSS MK II", "what": "阶段一 · 踩踏砸下：更沉、腿上的活塞喷一口汽（第二个变体）",
     # 前 140 ms 是起势，head_db −10 卡到快最响的地方，砸下那一下对得上画面。
     "seconds": 1.5, "batch": 15, "head_db": -10, "hp_hz": 30, "max_ms": 1200, "hold_ms": 700,
     "text": "A titanic robot stomp: a huge heavy thud and metallic crash that shakes the ground, a burst of steam from the leg pistons, gravel rattling after, starting instantly. No voice, no music."},
    {"file": "mk2_stomp_lift_1", "id": "sfx_mk2_stomp_lift", "group": "BOSS MK II", "what": "备选，没进游戏 · 抬脚（0.3 秒后就往下掉，73% 在 150 Hz 以下）",
     "seconds": 1.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "A giant mech lifting one enormous leg high: hydraulic pistons straining, a rising servo whine and hiss, metal joints creaking, building for under one second, no impact. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_stomp_lift_2", "id": "sfx_mk2_stomp_lift", "group": "BOSS MK II", "what": "阶段一 · 抬脚预警（额外）：液压嘶嘶、伺服越抬越紧，正好 0.8 秒",
     # 代码 stomp.warn 0.8 秒。素材 0.5 秒以后就往下掉，自己做：速度 0.8 滑到 1.1（越来越尖）、从 −12 dB 鼓上去，截在 0.8 秒接踩下。
     "seconds": 1.0, "batch": 15, "head_db": -30, "glide": {"from": 0.8, "to": 1.1}, "swell_db": -12, "max_ms": 800, "hold_ms": 700, "exact_ms": 800, "fade_out_ms": 30, "hp_hz": 60,
     "text": "Huge hydraulic legs of a walking machine raising up: a pneumatic hiss growing and a strained mechanical groan rising in pitch, under one second, no impact. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_hammer_1", "id": "sfx_mk2_hammer", "group": "BOSS MK II", "what": "阶段一 · 锤扫：一下很沉的「呼」，带关节咔的一声",
     # 71% 在 150 Hz–1 kHz，80 ms 就到最响：锤扫那一刻（预警 0.7 秒之后）放。
     "seconds": 1.0, "batch": 15, "head_db": -30, "hp_hz": 50, "max_ms": 700, "hold_ms": 400,
     "text": "A huge iron forge hammer swung in a wide sideways arc by a giant machine: a heavy, deep whoosh of a massive object cutting the air, a mechanical joint clunk at the start, no impact, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_hammer_2", "id": "sfx_mk2_hammer", "group": "BOSS MK II", "what": "阶段一 · 锤扫：更长的一股风声 + 伺服摩擦（第二个变体）",
     "seconds": 1.0, "batch": 15, "gain_db": -3.3, "head_db": -12, "hp_hz": 50, "max_ms": 700, "hold_ms": 400,
     "text": "A colossal mechanical arm sweeping a giant hammer: a low, powerful swoosh with a rushing roar of air and a servo grind, no impact, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_hammer_3", "id": "sfx_mk2_hammer", "group": "BOSS MK II", "what": "备选，没进游戏 · 锤扫（88% 在 150 Hz 以下，像闷雷不像挥锤）",
     "seconds": 1.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "A massive metal club swung fast by a war robot: a thick, heavy whoosh with chains rattling and a hydraulic burst, no impact, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_missile_launch_1", "id": "sfx_mk2_missile_launch", "group": "BOSS MK II", "what": "阶段一 · 导弹齐射：一串发射的「噗」+ 火箭嘶嘶飞上天",
     "seconds": 2.0, "batch": 15, "gain_db": -0.9, "head_db": -30, "hp_hz": 60, "max_ms": 1500, "hold_ms": 1000,
     "text": "A volley of small missiles fired in rapid succession from a war machine's shoulder pods: a ripple of sharp launch pops and hissing rocket whooshes flying up and away, about two seconds. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_missile_launch_2", "id": "sfx_mk2_missile_launch", "group": "BOSS MK II", "what": "备选，没进游戏 · 齐射（最响在 0.38 秒，开头太软）",
     "seconds": 2.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "A rocket pod firing a salvo of a dozen missiles one after another very quickly: thumping launches and screaming rocket trails rising into the sky, about two seconds. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_missile_launch_3", "id": "sfx_mk2_missile_launch", "group": "BOSS MK II", "what": "阶段一 · 导弹齐射：一串发射的「噗」+ 火箭嘶嘶飞上天（第二个变体）",
     "seconds": 2.0, "batch": 15, "head_db": -30, "hp_hz": 60, "max_ms": 1500, "hold_ms": 1000,
     "text": "Steampunk missile launchers unloading a full barrage upward: rapid whooshing launches with crackling exhaust, fading as they climb, about two seconds. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_missile_rain_1", "id": "sfx_mk2_missile_rain", "group": "BOSS MK II", "what": "备选，没进游戏 · 落满（一声大爆炸慢慢落，不是一串；拿它的开头当拼的素材）",
     "seconds": 2.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "A barrage of missiles raining down on a steel floor: a rapid ripple of many explosions within one second, booming and crackling over each other, metal debris and fire, then fading out. No voice, no music."},
    {"file": "mk2_missile_rain_2", "id": "sfx_mk2_missile_rain", "group": "BOSS MK II", "what": "备选，没进游戏 · 落满（只有三四下，47% 在 150 Hz 以下）",
     "seconds": 2.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "Carpet bombing of a factory floor: a dense, fast series of a dozen punchy explosions in one second, the ground shaking, shrapnel clattering, then dying down. No voice, no music."},
    {"file": "mk2_missile_rain_3", "id": "sfx_mk2_missile_rain", "group": "BOSS MK II", "what": "备选，没进游戏 · 落满（98% 在 1 kHz 以上的噼啪，像鞭炮）",
     "seconds": 2.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "Many small rockets hitting an iron floor all at once: a rolling chain of explosions in quick succession, fiery bangs and crackles overlapping, one second of chaos and a short smoky tail. No voice, no music."},
    {"file": "mk2_gun_1", "id": "sfx_mk2_gun", "group": "BOSS MK II", "what": "备选，没进游戏 · 机枪（掉 20 dB 要 170 ms，每秒 8 发会叠成一片）",
     "seconds": 0.5, "batch": 15, "hold": True, "head_db": -30,
     "text": "One single shot of a heavy mounted machine gun: a sharp, punchy mechanical bang with a metallic clack, very short, starting instantly. Only one shot. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_gun_2", "id": "sfx_mk2_gun", "group": "BOSS MK II", "what": "阶段一 · 机枪单发",
     # 代码每秒 8 发（隔 125 ms），每发放一次：收到 180 ms，90 ms 以后压下去，连着打不糊。
     "seconds": 0.5, "batch": 15, "gain_db": -0.8, "head_db": -30, "hp_hz": 60, "max_ms": 180, "hold_ms": 90,
     "text": "A steampunk autocannon firing one round: a hard, chunky gunshot with a brassy ring, very short, starting instantly. Only one shot. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_gun_3", "id": "sfx_mk2_gun", "group": "BOSS MK II", "what": "阶段一 · 机枪单发（第 2 个变体）",
     "seconds": 0.5, "batch": 15, "gain_db": -3.4, "head_db": -30, "hp_hz": 60, "max_ms": 180, "hold_ms": 90,
     "text": "One bullet fired from a large robot's chest gun: a tight, powerful pop with a mechanical clunk of the bolt, very short, starting instantly. Only one shot. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_gun_4", "id": "sfx_mk2_gun", "group": "BOSS MK II", "what": "阶段一 · 机枪单发（第 3 个变体）",
     "seconds": 0.5, "batch": 15, "head_db": -30, "hp_hz": 60, "max_ms": 180, "hold_ms": 90,
     "text": "A single heavy industrial rivet gun shot: a loud, sharp crack with a metallic thump, very short, starting instantly. Only one shot. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_gun_windup_1", "id": "sfx_mk2_gun_windup", "group": "BOSS MK II", "what": "阶段一 · 机枪转起来（额外）：电机越转越快越尖，正好 1.0 秒",
     # 代码 gun.windup 1.0 秒（胸口机枪亮起）。素材是一直一样响的转动声，自己做：速度 0.75 滑到 1.2、从 −10 dB 鼓上去，截在 1.0 秒接第一发。
     "seconds": 1.2, "batch": 15, "head_db": -40, "glide": {"from": 0.75, "to": 1.2}, "swell_db": -10, "exact_ms": 1000, "fade_out_ms": 15, "hp_hz": 80,
     "text": "A heavy rotary machine gun spinning up: a mechanical whir accelerating with a rising whine and rattling barrels, about one second, no shots. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_gun_windup_2", "id": "sfx_mk2_gun_windup", "group": "BOSS MK II", "what": "备选，没进游戏 · 机枪转起来（0.5 秒就到顶、后面往下掉）",
     "seconds": 1.2, "batch": 15, "hold": True, "head_db": -30,
     "text": "A big chest-mounted gatling gun powering on: gears engaging, a motor whine rising quickly and the barrels whirring faster, about one second, no shots. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_reload_1", "id": "sfx_mk2_reload", "group": "BOSS MK II", "what": "阶段一 · 机枪换弹：弹链哗啦、锁上（第二个变体，更脆）",
     "seconds": 1.5, "batch": 15, "head_db": -30, "hp_hz": 80, "max_ms": 1450, "hold_ms": 1300,
     "text": "A giant machine gun being reloaded: the ammunition belt rattling through, heavy metal latches clunking, a servo whir, and a final loud locking clack, about one and a half seconds. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_reload_2", "id": "sfx_mk2_reload", "group": "BOSS MK II", "what": "备选，没进游戏 · 换弹（只有一下、62% 在 150 Hz 以下）",
     "seconds": 1.5, "batch": 15, "hold": True, "head_db": -30,
     "text": "A huge robot reloading its mounted gun: a magazine ejected with a heavy clank, a new one slammed in, a bolt racked back with a loud mechanical chunk, about one and a half seconds. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_reload_3", "id": "sfx_mk2_reload", "group": "BOSS MK II", "what": "阶段一 · 机枪换弹：退弹匣「哐」、装上、拉栓「咔」",
     # 两下（0–0.4 秒、0.6–0.9 秒），四个频段都有：代码换弹停 1.5 秒，收在 1.45 秒。
     "seconds": 1.5, "batch": 15, "gain_db": -0.4, "head_db": -30, "hp_hz": 80, "max_ms": 1450, "hold_ms": 1300,
     "text": "Heavy mechanical reloading of a steampunk autocannon: chains and gears ratcheting, a hiss of steam, and a solid metal clunk as it locks, about one and a half seconds. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_kneel_drop_1", "id": "sfx_mk2_kneel", "group": "BOSS MK II", "what": "阶段一 · 跪下（垫层：倒下跪地）（素材 1）",
     "seconds": 1.5, "batch": 15, "layer_only": True,
     "text": "A giant iron robot collapsing onto its knees: servos powering down with a falling whine, joints groaning, then a massive crash of metal knees hitting the steel floor, debris rattling. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_kneel_drop_2", "id": "sfx_mk2_kneel", "group": "BOSS MK II", "what": "阶段一 · 跪下（垫层：倒下跪地）（素材 2）",
     "seconds": 1.5, "batch": 15, "layer_only": True,
     "text": "A huge walking machine buckling and dropping to its knees: a falling mechanical groan and a heavy double crash on a metal floor, plates rattling. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_kneel_drop_3", "id": "sfx_mk2_kneel", "group": "BOSS MK II", "what": "阶段一 · 跪下（垫层：倒下跪地）（素材 3）",
     "seconds": 1.5, "batch": 15, "layer_only": True,
     "text": "A colossal mech losing power and kneeling down hard: a hydraulic hiss, a descending motor whine, and a deep booming metal impact on the ground. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_overload_1", "id": "sfx_mk2_kneel", "group": "BOSS MK II", "what": "阶段一 · 跪下（垫层：过载、越来越尖，接爆腿）（素材 1）",
     "seconds": 2.0, "batch": 15, "layer_only": True,
     "text": "An overloaded machine about to blow: electrical sparks crackling, a high whine rising in pitch faster and faster, metal ticking and groaning under stress, two seconds, no explosion. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_overload_2", "id": "sfx_mk2_kneel", "group": "BOSS MK II", "what": "阶段一 · 跪下（垫层：过载、越来越尖，接爆腿）（素材 2）",
     "seconds": 2.0, "batch": 15, "layer_only": True,
     "text": "A damaged robot's power core going critical: an alarm-like electric whine climbing higher and higher, sparks spitting and pistons sputtering, two seconds, no explosion. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_overload_3", "id": "sfx_mk2_kneel", "group": "BOSS MK II", "what": "阶段一 · 跪下（垫层：过载、越来越尖，接爆腿）（素材 3）",
     "seconds": 2.0, "batch": 15, "layer_only": True,
     "text": "Pressure and electricity building inside broken mechanical legs: hissing steam, crackling arcs and a rising metallic shriek, getting frantic, two seconds, no explosion. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_legs_explode_1", "id": "sfx_mk2_legs_explode", "group": "BOSS MK II", "what": "备选，没进游戏 · 双腿炸开（六成以上在 150 Hz 以下，笔记本上发闷）",
     "seconds": 3.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "Both legs of a giant war robot blowing apart: a huge double explosion, steel shrapnel flying, the heavy body crashing down onto the floor with a deep metallic thud, debris clattering, about three seconds. No voice, no music."},
    {"file": "mk2_legs_explode_2", "id": "sfx_mk2_legs_explode", "group": "BOSS MK II", "what": "备选，没进游戏 · 双腿炸开（六成以上在 150 Hz 以下，笔记本上发闷）",
     "seconds": 3.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "A massive mechanical explosion tearing a walking machine's legs off: a deep, violent blast, metal parts ripping and flying, a heavy iron ball slamming to the ground, burning debris raining down. No voice, no music."},
    {"file": "mk2_legs_explode_3", "id": "sfx_mk2_legs_explode", "group": "BOSS MK II", "what": "阶段一 → 二 · 双腿炸开：两声大爆炸、铁片飞、驾驶舱「咚」地砸地",
     # 三条里中频最多的（36% 在 150 Hz–1 kHz）。一场只放一次，不要变体。
     "seconds": 3.0, "batch": 15, "head_db": -30, "hp_hz": 30, "max_ms": 2500, "hold_ms": 1800,
     "text": "Two powerful explosions in quick succession blowing up a robot's legs: booming blasts, screeching torn metal, a colossal thud as the body drops, then rattling wreckage and hissing steam. No voice, no music."},
    {"file": "mk2_crawl_1", "id": "sfx_mk2_crawl", "group": "BOSS MK II", "what": "备选，没进游戏 · 爬行（97% 在 4 kHz 以上的细碎嗒嗒，没有重量）",
     "seconds": 2.0, "batch": 15, "hold": True, "loop": True,
     "text": "A six-legged mechanical spider robot scuttling fast across a steel floor: rapid, rhythmic metal leg taps and clicks, servo buzzing, continuous. No voice, no music."},
    {"file": "mk2_crawl_2", "id": "sfx_mk2_crawl", "group": "BOSS MK II", "what": "备选，没进游戏 · 爬行（前 0.5 秒小 20 dB、中间几次再起音）",
     "seconds": 2.0, "batch": 15, "hold": True, "loop": True,
     "text": "Many sharp iron legs of a robot skittering quickly over a metal grate: a fast clattering tick-tick-tick with a low motor hum, continuous. No voice, no music."},
    {"file": "mk2_crawl_3", "id": "sfx_mk2_crawl", "group": "BOSS MK II", "what": "备选，没进游戏 · 爬行（中间 1.4 秒几乎没声）",
     "seconds": 2.0, "batch": 15, "hold": True, "loop": True,
     "text": "A heavy armored robot ball running on six short mechanical legs: quick thumping steps on metal, gears whirring and plates rattling, continuous. No voice, no music."},
    # 六足爬行第一轮三条都不能当循环：_1 全是 4 kHz 以上的细碎嗒嗒（97%），_2 前 0.5 秒小 20 dB、中间几次再起音，_3 中间 1.4 秒几乎没声。
    # 补两条，写明「从头到尾一样密、中频的金属脚步」。
    {"file": "mk2_crawl_4", "id": "sfx_mk2_crawl", "group": "BOSS MK II", "what": "备选，没进游戏 · 爬行（重脚步，拼成品用）",
     "seconds": 2.0, "batch": 15, "hold": True, "loop": True,
     "text": "A heavy armored robot ball running on six short mechanical legs across a steel floor: a fast, steady, even rhythm of metallic leg thumps and clanks from start to end, gears whirring underneath, no pauses, continuous. No voice, no music."},
    {"file": "mk2_crawl_5", "id": "sfx_mk2_crawl", "group": "BOSS MK II", "what": "备选，没进游戏 · 爬行（金属嗒嗒，拼成品用）",
     "seconds": 2.0, "batch": 15, "hold": True, "loop": True,
     "text": "Six iron legs of a big mechanical crab scuttling quickly over metal plates: a constant, evenly spaced clatter of mid-range metal footsteps with a steady servo buzz, same loudness all the way through, continuous. No voice, no music."},
    {"file": "mk2_dash_rev_1", "id": "sfx_mk2_dash_rev", "group": "BOSS MK II", "what": "阶段二 · 冲刺前蓄力（额外）：引擎轰起来、齿轮咬合，正好 0.6 秒",
     # 代码 dash.aim 0.6 秒（洋红箭头）。速度 0.9 滑到 1.15、从 −8 dB 鼓上去，截在 0.6 秒接冲出去。
     "seconds": 0.8, "batch": 15, "head_db": -30, "glide": {"from": 0.9, "to": 1.15}, "swell_db": -8, "exact_ms": 600, "fade_out_ms": 20, "hp_hz": 60,
     "text": "A heavy armored robot ball revving up to charge: a mechanical engine roar building quickly, gears grinding, a burst of steam, under one second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_dash_rev_2", "id": "sfx_mk2_dash_rev", "group": "BOSS MK II", "what": "备选，没进游戏 · 冲刺蓄力（99% 在 1 kHz 以上，只有嘶嘶）",
     "seconds": 0.8, "batch": 15, "hold": True, "head_db": -30,
     "text": "A steam-powered machine winding up for a sprint: pistons pumping faster, a rising motor growl and a sharp hiss, under one second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_wall_crash_1", "id": "sfx_mk2_wall_crash", "group": "BOSS MK II", "what": "阶段二 · 撞墙：「哐」地撞上铁墙、铆钉崩飞，后面冒火花愣住",
     # 四个频段最匀的一条（40% 在 150 Hz–1 kHz、20% 在 1–4 kHz）。代码撞墙后愣 1.2 秒，收在 1.3 秒。
     "seconds": 1.8, "batch": 15, "head_db": -30, "hp_hz": 35, "max_ms": 1300, "hold_ms": 900,
     "text": "A huge armored iron ball robot ramming into a thick steel wall at full speed: a colossal metal crash and crunch, the wall buckling, rivets popping, then the robot sputtering and sparking, stunned, starting instantly. No voice, no music."},
    {"file": "mk2_wall_crash_2", "id": "sfx_mk2_wall_crash", "group": "BOSS MK II", "what": "备选，没进游戏 · 撞墙（0.4 秒就没了，没有愣住那一段）",
     "seconds": 1.8, "batch": 15, "hold": True, "head_db": -30,
     "text": "A heavy steel machine slamming headfirst into an iron bulkhead: a deafening clang and crunch, the wall groaning, loose plates falling, then a dazed mechanical whine winding down, starting instantly. No voice, no music."},
    {"file": "mk2_wall_crash_3", "id": "sfx_mk2_wall_crash", "group": "BOSS MK II", "what": "阶段二 · 撞墙：更闷更重的一下（第二个变体）",
     "seconds": 1.8, "batch": 15, "gain_db": -3.4, "head_db": -30, "hp_hz": 35, "max_ms": 1300, "hold_ms": 900,
     "text": "A battering-ram robot crashing into a factory wall: a massive booming metallic impact, debris and bolts scattering, a hiss of steam and sparking servos after, starting instantly. No voice, no music."},
    {"file": "mk2_bay_collapse_1", "id": "sfx_mk2_bay_collapse", "group": "BOSS MK II", "what": "阶段二 · 工段塌进熔炉：钢梁断裂、轰隆塌下去、铁水溅起一大片火",
     # 43% 在 1–4 kHz：塌、溅、火一直响到 2.2 秒。护甲碎完时剩下的工段每 0.8 秒塌一块，会叠着放（试过，见记录）。
     "seconds": 3.5, "batch": 15, "gain_db": -3.7, "head_db": -30, "hp_hz": 35, "max_ms": 3000, "hold_ms": 2400,
     "text": "A large section of an iron factory floor breaking off and collapsing into molten metal below: steel girders snapping and groaning, a long rumbling crash, then a huge hissing splash and roar of fire as it sinks. No voice, no music."},
    {"file": "mk2_bay_collapse_2", "id": "sfx_mk2_bay_collapse", "group": "BOSS MK II", "what": "阶段二 · 工段塌进熔炉：先断开塌下去，1.8 秒处「哗」地掉进铁水（第二个变体）",
     "seconds": 3.5, "batch": 15, "head_db": -30, "hp_hz": 35, "max_ms": 3000, "hold_ms": 2400,
     "text": "A massive metal platform giving way and plunging into a lava furnace: a loud cracking snap, a deep grinding collapse, then a violent sizzling splash and a burst of roaring flames. No voice, no music."},
    {"file": "mk2_bay_collapse_3", "id": "sfx_mk2_bay_collapse", "group": "BOSS MK II", "what": "备选，没进游戏 · 塌（1 秒就完了，太薄）",
     "seconds": 3.5, "batch": 15, "hold": True, "head_db": -30,
     "text": "A whole steel floor bay tearing loose and falling into a pool of liquid iron: metal screeching and buckling, a heavy rumbling fall, a deep fiery splash and boiling hiss fading out. No voice, no music."},
    {"file": "mk2_rocket_1", "id": "sfx_mk2_rocket", "group": "BOSS MK II", "what": "阶段二 · 火箭弹发射一发：点火「噗」+ 火箭轰轰地飞走",
     "seconds": 1.2, "batch": 15, "head_db": -30, "hp_hz": 60, "max_ms": 1000, "hold_ms": 700,
     "text": "A single slow, heavy rocket launched from a war machine's back: an ignition pop and a roaring, sputtering rocket whoosh flying away, about one second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_rocket_2", "id": "sfx_mk2_rocket", "group": "BOSS MK II", "what": "备选，没进游戏 · 火箭（0.4 秒就没了，没有飞走那一段）",
     "seconds": 1.2, "batch": 15, "hold": True, "head_db": -30,
     "text": "One big steampunk rocket firing from a launch tube: a hollow thump and a hissing, crackling exhaust trail moving off, about one second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_rocket_3", "id": "sfx_mk2_rocket", "group": "BOSS MK II", "what": "阶段二 · 火箭弹发射一发：点火「噗」+ 火箭轰轰地飞走（第二个变体）",
     "seconds": 1.2, "batch": 15, "gain_db": -2.2, "head_db": -30, "hp_hz": 60, "max_ms": 1000, "hold_ms": 700,
     "text": "A heavy missile leaving its launcher: a punchy launch bang followed by a rumbling rocket burn fading into the distance, about one second. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_rocket_hit_1", "id": "sfx_mk2_rocket_hit", "group": "BOSS MK II", "what": "阶段二 · 火箭弹落地炸开（额外）：一下结实的爆炸 + 火的噼啪",
     # 主体六成在 150 Hz 以下，叠低 8 dB 的 rocket_hit_3（1 kHz 以上的噼啪），小喇叭上也听得到。
     "seconds": 1.0, "batch": 15, "head_db": -30, "hp_hz": 40, "max_ms": 800, "hold_ms": 450,
     "layers": [{"raw": "mk2_rocket_hit_3", "head_db": -30, "gain_db": -8}],
     "text": "A rocket exploding on a steel floor: a punchy, compact fiery explosion with metal fragments, under one second, starting instantly. No voice, no music."},
    {"file": "mk2_rocket_hit_2", "id": "sfx_mk2_rocket_hit", "group": "BOSS MK II", "what": "阶段二 · 火箭弹落地炸开（额外）：一下结实的爆炸 + 火的噼啪（第二个变体）",
     "seconds": 1.0, "batch": 15, "gain_db": -1.1, "head_db": -30, "hp_hz": 40, "max_ms": 800, "hold_ms": 450,
     "layers": [{"raw": "mk2_rocket_hit_3", "head_db": -30, "gain_db": -8}],
     "text": "A small missile blast: a sharp boom with a burst of flame and clattering debris, under one second, starting instantly. No voice, no music."},
    {"file": "mk2_rocket_hit_3", "id": "sfx_mk2_rocket_hit", "group": "BOSS MK II", "what": "备选，没进游戏 · 火箭落地（98% 在 1 kHz 以上，只当垫层）",
     "seconds": 1.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "A rocket hitting an iron floor and bursting: a tight, heavy explosion and a crackle of fire, under one second, starting instantly. No voice, no music."},
    {"file": "mk2_fan_1", "id": "sfx_mk2_fan", "group": "BOSS MK II", "what": "阶段二 · 子弹扇射：七根枪管一起「轰」",
     "seconds": 0.7, "batch": 15, "head_db": -30, "hp_hz": 60, "max_ms": 450, "hold_ms": 250,
     "text": "A multi-barrel steampunk gun firing seven heavy bullets at once in a fan: a single loud, wide, punchy blast with a metallic rattle, very short, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_fan_2", "id": "sfx_mk2_fan", "group": "BOSS MK II", "what": "阶段二 · 子弹扇射：七根枪管一起「轰」（第二个变体，更宽更炸）",
     "seconds": 0.7, "batch": 15, "gain_db": -1.3, "head_db": -30, "hp_hz": 60, "max_ms": 450, "hold_ms": 250,
     "text": "A robot's spread cannon discharging a volley all at once: one thick shotgun-like boom with a ringing metal clank, very short, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_fan_3", "id": "sfx_mk2_fan", "group": "BOSS MK II", "what": "备选，没进游戏 · 扇射（最响在 0.2 秒，开头软）",
     "seconds": 0.7, "batch": 15, "hold": True, "head_db": -30,
     "text": "Seven gun barrels on a war machine firing simultaneously: a sharp, chunky burst of gunfire in one instant, very short, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_armor_break_1", "id": "sfx_mk2_armor_break", "group": "BOSS MK II", "what": "阶段二 · 护甲片碎掉：铁甲「咔嚓」裂开、铆钉崩飞、甲片砸地",
     # 4 片护甲，三个变体轮着放。
     "seconds": 1.2, "batch": 15, "gain_db": -2.7, "head_db": -30, "hp_hz": 60, "max_ms": 800, "hold_ms": 500,
     "text": "A thick riveted iron armor plate being smashed and torn off a robot: a sharp cracking clang, bolts popping and the heavy plate clattering to the floor, about one second, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_armor_break_2", "id": "sfx_mk2_armor_break", "group": "BOSS MK II", "what": "阶段二 · 护甲片碎掉：铁甲「咔嚓」裂开、铆钉崩飞、甲片砸地（第 2 个变体）",
     "seconds": 1.2, "batch": 15, "gain_db": -0.2, "head_db": -30, "hp_hz": 60, "max_ms": 800, "hold_ms": 500,
     "text": "A heavy steel shield plate shattering on a machine: a loud metallic crunch and snap, fragments scattering and ringing, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_armor_break_3", "id": "sfx_mk2_armor_break", "group": "BOSS MK II", "what": "阶段二 · 护甲片碎掉：铁甲「咔嚓」裂开、铆钉崩飞、甲片砸地（第 3 个变体）",
     "seconds": 1.2, "batch": 15, "head_db": -30, "hp_hz": 60, "max_ms": 800, "hold_ms": 500,
     "text": "Armor breaking off a mechanical boss: a violent metal rip and crack, rivets pinging away and a heavy plate banging on the ground, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_laser_charge_1", "id": "sfx_mk2_laser_charge", "group": "BOSS MK II", "what": "阶段三 · 激光蓄力：电流嗡嗡越来越高越来越响，正好 1.0 秒",
     # 代码 spin.warn 1.0 秒（八向爆射是 0.8 秒，也用它：0.8 秒时被爆射那一声盖过去）。素材 0.9 秒以后往下掉，自己做：速度 0.8 滑到 1.2、从 −10 dB 鼓上去，截在 1.0 秒。
     "seconds": 1.2, "batch": 15, "gain_db": -0.2, "head_db": -40, "glide": {"from": 0.8, "to": 1.2}, "swell_db": -10, "exact_ms": 1000, "fade_out_ms": 10, "hp_hz": 80,
     "text": "A powerful energy laser charging up: a rising electric hum and whine climbing in pitch, crackling energy building to its peak, about one second, no blast. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_laser_charge_2", "id": "sfx_mk2_laser_charge", "group": "BOSS MK II", "what": "阶段三 · 激光蓄力：电流嗡嗡越来越高越来越响，正好 1.0 秒（第二个变体）",
     "seconds": 1.2, "batch": 15, "head_db": -40, "glide": {"from": 0.8, "to": 1.2}, "swell_db": -10, "exact_ms": 1000, "fade_out_ms": 10, "hp_hz": 80,
     "text": "A sci-fi energy weapon powering up: a fast ascending electronic whine with buzzing and fizzing, building to a bright peak, about one second, no blast. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_laser_charge_3", "id": "sfx_mk2_laser_charge", "group": "BOSS MK II", "what": "备选，没进游戏 · 激光蓄力（74% 在 150 Hz 以下，不像激光）",
     "seconds": 1.2, "batch": 15, "hold": True, "head_db": -30,
     "text": "A glowing reactor gathering energy for a beam: a deep hum sweeping upward into a high charging tone with crackling sparks, about one second, no blast. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_laser_1", "id": "sfx_mk2_laser", "group": "BOSS MK II", "what": "备选，没进游戏 · 激光（93% 在 4 kHz 以上的嘶嘶，拼成品时当灼烧层）",
     "seconds": 3.0, "batch": 15, "hold": True, "loop": True,
     "text": "A continuous high-energy laser beam: a steady, intense electric buzz and searing hum with crackling sizzle, constant. No voice, no music."},
    {"file": "mk2_laser_2", "id": "sfx_mk2_laser", "group": "BOSS MK II", "what": "备选，没进游戏 · 激光（0.85–2.65 秒那段稳的拿去拼循环）",
     "seconds": 3.0, "batch": 15, "hold": True, "loop": True,
     "text": "A powerful energy beam firing nonstop: a loud, thick electronic drone with a burning sizzle and fizzing sparks, constant. No voice, no music."},
    {"file": "mk2_laser_3", "id": "sfx_mk2_laser", "group": "BOSS MK II", "what": "备选，没进游戏 · 激光（前 1.4 秒几乎没声）",
     "seconds": 3.0, "batch": 15, "hold": True, "loop": True,
     "text": "A sci-fi laser cutting through metal continuously: a bright, buzzing beam tone with a crackling plasma hiss, constant. No voice, no music."},
    {"file": "mk2_laser_burst_1", "id": "sfx_mk2_laser_burst", "group": "BOSS MK II", "what": "阶段三 · 八向激光一闪（额外）：「滋——啪」一下",
     # 代码 burst.flash 0.3 秒，亮两轮：每轮放一次。
     "seconds": 0.6, "batch": 15, "gain_db": -5.8, "head_db": -30, "hp_hz": 80, "max_ms": 450, "hold_ms": 250,
     "text": "Eight energy laser beams firing at once for a split second: a sharp, bright electric zap and searing crack, very short, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_laser_burst_2", "id": "sfx_mk2_laser_burst", "group": "BOSS MK II", "what": "备选，没进游戏 · 八向激光（前面 50 ms 小 20 dB 的预响）",
     "seconds": 0.6, "batch": 15, "hold": True, "head_db": -30,
     "text": "A burst of energy beams flashing out in all directions: a quick, powerful electric snap with a fizzing sizzle, very short, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_laser_burst_3", "id": "sfx_mk2_laser_burst", "group": "BOSS MK II", "what": "阶段三 · 八向激光一闪（额外）：「滋——啪」一下（第二个变体，带一下低的电击）",
     "seconds": 0.6, "batch": 15, "head_db": -30, "hp_hz": 80, "max_ms": 450, "hold_ms": 250,
     "text": "A sci-fi laser blast that flashes and cuts off: one bright, crackling zap with a deep electric thump, very short, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_core_charge_1", "id": "sfx_mk2_core_pulse", "group": "BOSS MK II", "what": "阶段三 · 内核脉冲（垫层：1 秒蓄能）（素材 1）",
     "seconds": 1.2, "batch": 15, "layer_only": True,
     "text": "A green energy core powering up: a deep electric hum swelling and brightening, pulsing faster and faster, about one second, no blast. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_core_charge_2", "id": "sfx_mk2_core_pulse", "group": "BOSS MK II", "what": "阶段三 · 内核脉冲（垫层：1 秒蓄能）（素材 2）",
     "seconds": 1.2, "batch": 15, "layer_only": True,
     "text": "A glowing reactor core building pressure: throbbing low energy pulses rising in intensity and pitch, about one second, no blast. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_core_wave_1", "id": "sfx_mk2_core_pulse", "group": "BOSS MK II", "what": "阶段三 · 内核脉冲（垫层：冲击波）（素材 1）",
     "seconds": 1.2, "batch": 15, "layer_only": True,
     "text": "A powerful energy shockwave blasting outward: a deep, heavy whoomp with an electric crackle and a rush of air, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_core_wave_2", "id": "sfx_mk2_core_pulse", "group": "BOSS MK II", "what": "阶段三 · 内核脉冲（垫层：冲击波）（素材 2）",
     "seconds": 1.2, "batch": 15, "layer_only": True,
     "text": "A ring of force exploding out from a reactor: a punchy low boom with a sweeping electric whoosh, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_core_wave_3", "id": "sfx_mk2_core_pulse", "group": "BOSS MK II", "what": "阶段三 · 内核脉冲（垫层：冲击波）（素材 3）",
     "seconds": 1.2, "batch": 15, "layer_only": True,
     "text": "An energy pulse knocking everything back: a thick bass thump and a fast crackling wave rushing past, starting instantly. Dry one-shot game sound, no voice, no music, no reverb."},
    {"file": "mk2_core_explode_1", "id": "sfx_mk2_core_explode", "group": "BOSS MK II", "what": "阶段三 · 内核大爆炸：一上来就炸、带电的冲击、碎铁哗啦啦落下、长长的轰隆",
     # 一上来就最响（127 ms），四个频段最匀（38 / 23 / 27 / 12%）：和爆炸画面同一帧放。一场只放一次。
     "seconds": 5.0, "batch": 15, "head_db": -30, "hp_hz": 25, "max_ms": 4500, "hold_ms": 3000, "fade_out_ms": 400,
     "text": "A massive energy reactor core overloading and exploding: a colossal blast with an electric discharge, a deep rolling boom, metal debris raining down, a long rumbling tail fading out, about four seconds. No voice, no music."},
    {"file": "mk2_core_explode_2", "id": "sfx_mk2_core_explode", "group": "BOSS MK II", "what": "备选，没进游戏 · 内核爆炸（前 0.9 秒是小声的过载，最响在 0.95 秒——代码想先过载再炸的话可以用它）",
     "seconds": 5.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "The final explosion of a giant steampunk war machine: a huge booming detonation with crackling energy, metal parts flying and clanging down, fire roaring, slowly dying away, about four seconds. No voice, no music."},
    {"file": "mk2_core_explode_3", "id": "sfx_mk2_core_explode", "group": "BOSS MK II", "what": "备选，没进游戏 · 内核爆炸（68% 在 150 Hz 以下）",
     "seconds": 5.0, "batch": 15, "hold": True, "head_db": -30,
     "text": "A glowing power core bursting in a gigantic explosion: a thunderous blast, a sizzling energy shockwave, then a long deep rumble and falling wreckage, about four seconds. No voice, no music."},

    # ---- 第十五批：按代码时间拼的几条（tools/audio/b15_build.py）
    {"file": "mk2_rain_1", "id": "sfx_mk2_missile_rain", "group": "BOSS MK II", "what": "阶段一 · 导弹落满一整个工段：一秒里 12 下爆炸",
     # 代码：预警 2.5 秒后 spread 1.0 秒里落 16 发。放一次（第一发落地时），不要每发放一次。
     "seconds": 1.5, "built": True, "batch": 15, "head_db": -60, "hp_hz": 35, "fade_out_ms": 100,
     "text": "（不是单独生成的：tools/audio/b15_build.py 拼的）"},
    {"file": "mk2_rain_2", "id": "sfx_mk2_missile_rain", "group": "BOSS MK II", "what": "阶段一 · 导弹落满（第二个变体，另一种随机排法）",
     "seconds": 1.4, "built": True, "batch": 15, "gain_db": -0.4, "head_db": -60, "hp_hz": 35, "fade_out_ms": 100,
     "text": "（不是单独生成的：tools/audio/b15_build.py 拼的）"},
    {"file": "mk2_kneel_1", "id": "sfx_mk2_kneel", "group": "BOSS MK II", "what": "阶段一 · 跪下：轰地跪倒，过载的尖啸越来越尖，正好 2.0 秒接爆腿",
     # 代码 kneelSec 2：跪下那一刻放，2.0 秒后放 sfx_mk2_legs_explode。
     "seconds": 2.0, "built": True, "batch": 15, "head_db": -60, "hp_hz": 30, "exact_ms": 2000, "fade_out_ms": 5,
     "text": "（不是单独生成的：tools/audio/b15_build.py 拼的）"},
    {"file": "mk2_crawl_loop_1", "id": "sfx_mk2_crawl", "group": "BOSS MK II", "what": "阶段二 · 六足爬行（循环 2 秒）：重脚步 + 金属嗒嗒",
     # 代码爬的时候 setLoop 开着；冲刺时可以 rate 调到 1.3 左右（脚步更快、更尖）。
     "seconds": 2.0, "built": True, "batch": 15, "loop": True,
     "text": "（不是单独生成的：tools/audio/b15_build.py 拼的）"},
    {"file": "mk2_laser_loop_1", "id": "sfx_mk2_laser", "group": "BOSS MK II", "what": "阶段三 · 激光持续（循环 1.8 秒）：光束嗡嗡 + 灼烧的嘶嘶",
     # 代码转 5 秒时 setLoop 开着、停的时候关。
     "seconds": 1.8, "built": True, "batch": 15, "loop": True,
     "text": "（不是单独生成的：tools/audio/b15_build.py 拼的）"},
    {"file": "mk2_core_pulse_1", "id": "sfx_mk2_core_pulse", "group": "BOSS MK II", "what": "阶段三 · 内核脉冲：蓄能 1.0 秒越来越高，第 1.0 秒「轰」地放出冲击波",
     # 代码 pulse.warn 1.0 秒：预警开始那一刻放。
     "seconds": 1.9, "built": True, "batch": 15, "head_db": -60, "hp_hz": 30, "fade_out_ms": 100,
     "text": "（不是单独生成的：tools/audio/b15_build.py 拼的）"},
    {"file": "mk2_core_pulse_2", "id": "sfx_mk2_core_pulse", "group": "BOSS MK II", "what": "阶段三 · 内核脉冲（第二个变体：更低沉的蓄能、更闷的冲击波）",
     "seconds": 1.9, "built": True, "batch": 15, "gain_db": -0.2, "head_db": -60, "hp_hz": 30, "fade_out_ms": 100,
     "text": "（不是单独生成的：tools/audio/b15_build.py 拼的）"},

    # ---- 2026-11-29 第十六批：命中音分材质（Jacky 点头的打击感第三轮）。代码 GameScene：一刀只响一次，
    #   按离骑士最近那只怪的材质（ENEMIES.hitSound）挑 sfx_hit_flesh / sfx_hit_metal，音量 0.8 + 每多砍一只 0.05，最多 1.4；
    #   砍死了再叠 sfx_kill_confirm（1–4 kHz 的「咔」，110 ms）。高档一秒响好几次：要短（远低于 200 ms）、起音快、
    #   拖尾掐掉、听不腻。旧的 sfx_hit 四条 0.33–0.68 秒、掉 20 dB 要 110–230 ms，重心多在 4 kHz 以上。
    #   肉：本体放在 150 Hz–1 kHz 的闷响 + 一点湿的质感，4 kHz 以上（挥刀声所在）少放；金属：亮的「哐」+ 一点碎响，铃音掐掉。
    {"file": "hit_flesh_1", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏 · 94% 在 1–4 kHz、音高很清楚，是一声 3 kHz 的「叮」，不像肉，还和击杀确认音挤在一个频段",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 160, "hold_ms": 60, "hp_hz": 90,
     "text": "A sword chopping into a goblin's body: one short, wet, meaty thwack with a slight squelch, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_2", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "肉 · 刀切进生肉：偏闷的「咚」（78% 在 1 kHz 以下）+ 一点蛇鳞的湿啪（第 3 个变体）",
     "seconds": 0.5, "batch": 16, "gain_db": -4.9, "head_db": -30, "max_ms": 150, "hold_ms": 55, "hp_hz": 90, "lp_hz": 4000,
     "layers": [{"raw": "hit_flesh_8", "head_db": -10, "take_ms": 80, "gain_db": -8, "hp_hz": 400}],
     "text": "A blade slicing into a thick slab of raw meat: a quick, juicy slice-thud, punchy and very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_3", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "肉 · 菜刀剁进圆白菜：闷响和湿声各一半，高频 40 ms 就没了（第 1 个变体）",
     "seconds": 0.5, "batch": 16, "gain_db": -3.1, "head_db": -10, "max_ms": 150, "hold_ms": 60, "hp_hz": 90, "lp_hz": 3000,
     "text": "A cleaver chopping hard into a head of cabbage: one short, wet, crunchy chop, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_4", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏 · 全频段的一下，和旧的 sfx_hit 第 2 条几乎一样（频谱差 4 dB），听不出是肉",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 160, "hold_ms": 60, "hp_hz": 90,
     "text": "A sword striking a creature's body: a dull fleshy punch with a short wet splat, tight and very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_5", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏 · 闷的一拳 + 湿啪：冲击太尖，峰值一样高时比另两条轻 5 dB，又没法再推",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 55, "hp_hz": 120, "lp_hz": 7000,
     "layers": [{"raw": "hit_flesh_6", "head_db": -6, "take_ms": 80, "gain_db": -10, "hp_hz": 400}],
     "text": "A machete hacking into a ripe watermelon: one quick, wet, pulpy whack, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_6", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏（第 3 个变体的垫层）· 湿皮囊：一团噪声的「啪」，30% 在 4 kHz 以上，单独用太亮",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 160, "hold_ms": 60, "hp_hz": 90,
     "text": "A blade stabbing into a wet leather sack full of mud: one short squelching thud, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_7", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏 · 56% 在 4 kHz 以上，就是挥刀声那一段的「呲」",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 160, "hold_ms": 60, "hp_hz": 90,
     "text": "A sword cutting into a big rat: a tiny, sharp, wet slash with a soft fleshy pop, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_8", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏（第 2 个变体的垫层）· 蛇鳞湿啪：68% 在 1–4 kHz，单独用偏亮",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 160, "hold_ms": 60, "hp_hz": 90,
     "text": "A heavy blade hitting a slimy serpent's scales: one short, wet, slapping chop, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_9", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "肉 · 剁肉案上的生猪肉：和第 1 个同一路，更干一点（第 2 个变体）",
     "seconds": 0.5, "batch": 16, "gain_db": -2.1, "head_db": -30, "max_ms": 150, "hold_ms": 55, "hp_hz": 90, "lp_hz": 3000,
     "text": "A heavy cleaver chopping into a raw side of pork on a butcher's block: one short, thick, meaty chop with a wet smack, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_10", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏 · 拳打牛肉：最响那下在 43 ms，34% 在 150 Hz 以下（笔记本放不出），比别的轻 5–8 dB",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 55, "hp_hz": 90, "lp_hz": 7000,
     "text": "A fist punching a hanging side of beef: one deep, dull, meaty thud with a wet slap, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_11", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏 · 劈生菜：1–6 kHz 那段 40–80 ms 还满着，脆得像在嚼，不像砍进肉",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 55, "hp_hz": 90, "lp_hz": 7000,
     "text": "A sword hacking into a big head of lettuce: one quick, wet, crisp chop with a soft crunch, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_12", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏 · 扎生鸡：54% 在 4 kHz 以上，又是「呲」",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 55, "hp_hz": 90, "lp_hz": 7000,
     "text": "A sword stabbing into a raw whole chicken: one short, squishy, meaty stab with a wet pop, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_13", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏 · 劈南瓜：很闷（75% 在 1 kHz 以下），但冲击尖，比另两条轻 6 dB；和金属 4、12 号只差 4 dB",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 55, "hp_hz": 90, "lp_hz": 7000,
     "text": "A machete chopping into a pumpkin: one solid, thick, pulpy thud with a little wet crunch, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_flesh_14", "id": "sfx_hit_flesh", "group": "命中音分材质", "what": "备选，没进游戏 · 湿毛巾抽肉：冲击太尖，比别的轻 8 dB",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 55, "hp_hz": 90, "lp_hz": 7000,
     "text": "A wet towel slapping hard onto a slab of meat: one punchy, fleshy, wet smack, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_1", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 钢甲：亮，顶上 63% 在 8 kHz 以上，开头有 15 ms 弱音",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 50, "hp_hz": 150,
     "text": "A sword blade striking a steel armor plate: one bright, hard clang with a gritty crunch, very short, the ring cut off quickly, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_2", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 铁盔：最响那下在 48 ms，59% 在 4 kHz 以上",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 50, "hp_hz": 150,
     "text": "A heavy blade biting into an iron helmet: a sharp metallic clank with a crunching scrape, very short, no lingering ring, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_3", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 铸铁：音高在 7.4 kHz，顶上 86% 在 8 kHz 以上，是「叮」不是「哐」",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 50, "hp_hz": 150,
     "text": "A sword chopping into riveted iron plating: a punchy metallic chunk with a bit of crunch, tight and dampened, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_4", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 砸凹铁皮：铃音在 545 Hz，1–6 kHz 到 40 ms 就掉 22 dB、一半能量在 1 kHz 以下，和肉 5、13 号只差 4 dB，听着像闷响",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 140, "hold_ms": 50, "hp_hz": 150, "lp_hz": 9000,
     "text": "A sword hitting a dented iron robot shell: a short, crunchy metal impact, like a hammer denting a car door, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_5", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "金属 · 斧子咬进钢盾：2 kHz 的「哐」+ 碎响，一上来就最响（第 1 个变体）",
     "seconds": 0.5, "batch": 16, "gain_db": -1.1, "head_db": -30, "max_ms": 140, "hold_ms": 50, "hp_hz": 150, "lp_hz": 9000,
     "text": "A axe biting into a steel shield: one hard, bright clang with a crunching bite, damped quickly, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_6", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 铸铁实心：亮，顶上 71% 在 8 kHz 以上，满着撑 70 ms",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 50, "hp_hz": 150,
     "text": "A sword striking thick cast iron: a solid, punchy clank with a short metallic bite, no ringing tail, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_7", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 90% 在 4 kHz 以上（重心 9.5 kHz），和挥刀声几乎一样",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 150, "hold_ms": 50, "hp_hz": 150,
     "text": "A blade slashing across a mechanical beetle's metal shell: a quick, bright, scraping clank with a gritty crunch, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_8", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 蒸汽机铁壳：43% 在 4 kHz 以上，偏「嘶」，连着响容易烦",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 140, "hold_ms": 50, "hp_hz": 150, "lp_hz": 8000,
     "layers": [{"raw": "hit_metal_4", "head_db": -30, "take_ms": 100, "gain_db": -8}],
     "text": "A sword hitting a steam machine's brass and iron casing: a bright, short, crunchy clang, the ring choked off fast, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},

    {"file": "hit_metal_9", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 砍钢门：48% 在 1 kHz 以下，铃音不明显，和肉 5 号只差 4 dB",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 140, "hold_ms": 50, "hp_hz": 150, "lp_hz": 9000,
     "text": "A axe chopping into a thick steel door: one hard, punchy clang with a crunching metal bite, the ring stopped short, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_10", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 砍骑士胸甲：41% 在 4 kHz 以上，偏亮",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 140, "hold_ms": 50, "hp_hz": 150, "lp_hz": 9000,
     "text": "A sword striking a knight's steel breastplate: one bright, solid clank with a short gritty scrape, no lingering ring, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_11", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "金属 · 锤子砸凹厚铁桶：「哐」短一点、实一点（第 3 个变体）",
     "seconds": 0.5, "batch": 16, "gain_db": -0.3, "head_db": -30, "max_ms": 140, "hold_ms": 50, "hp_hz": 150, "lp_hz": 9000,
     "text": "A hammer denting a thick iron barrel: one heavy, crunchy metallic chunk, dampened, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_12", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 机器铁壳：60% 在 1 kHz 以下，和肉 13 号只差 4 dB",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 140, "hold_ms": 50, "hp_hz": 150, "lp_hz": 9000,
     "text": "A blade biting into the iron hull of a machine: one punchy mid-range metal clang with a crunch, choked quickly, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_13", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "备选，没进游戏 · 像缩小的撞车：频谱和肉 3 号几乎一样（重心 1.2 kHz），听不出是铁",
     "seconds": 0.5, "batch": 16, "hold": True, "head_db": -30, "max_ms": 140, "hold_ms": 50, "hp_hz": 150, "lp_hz": 9000,
     "text": "A sword chopping into a steel shield covered in rivets: one sharp clang and a crunching rattle of rivets, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    {"file": "hit_metal_14", "id": "sfx_hit_metal", "group": "命中音分材质", "what": "金属 · 砍满是铆钉的钢盾：「哐」+ 铆钉一抖，碎响多一点（第 2 个变体）",
     "seconds": 0.5, "batch": 16, "head_db": -30, "max_ms": 140, "hold_ms": 50, "hp_hz": 150, "lp_hz": 9000,
     "text": "A heavy blade striking iron armor plating: one thick, short, crunchy clang like a car crash in miniature, no ring, very short, starting instantly. Dry, one hit only, no voice, no scream, no music, no reverb."},
    # ---- 2026-12-02 第十八批：第一关新怪「猛犬」群袭前的狗嚎（被下水道辐射变异的野狗，和污泥巨蛇一路，不是机械狗）。
    # 代码 src/game/rush.ts：狗窜出来前 1.5 秒（RUSH.warnSec）在骑士身后那一边响一声，按方向偏左 / 右声道（最多 ±0.8），
    # 是唯一的预警（没文字没箭头）。要求：1.5 秒内听出「一群狗要扑过来了」，变异（湿、哑、走调）但听得出是狗，下水道的空间感，
    # 在战斗音乐和打击声里听得清，1.2–2 秒，单声道，2–3 个变体。三个取向都出：A 领头嚎 + 应和、B 一群一起嚎、C 嚎一声就冲。
    {"file": "hound_a_1", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "备选，没进游戏 · A · 领头嚎、两三只应和：Jacky 选了 B",
     "seconds": 2.0, "batch": 18, "gain_db": -3.2, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "A single mutated sewer dog starts a short, rising, hoarse and wet howl; two or three other sick dogs immediately answer with off-key howls and yelps, overlapping. A feral pack about to attack, echoing down a long brick sewer tunnel. No music, no human voices, no speech."},
    {"file": "hound_a_2", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "备选，没进游戏 · A · 领头颤嚎 + 乱嚎和吠：Jacky 选了 B；叠在音乐上最不清楚（中位 +6 dB）",
     "seconds": 2.0, "batch": 18, "gain_db": -0.7, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "A lead mongrel dog gives one wet, gurgling, warbling howl, then the rest of the pack joins in with ragged, hoarse howls and excited barks, echoing in a dripping sewer tunnel. Close and urgent. No music, no human voices, no speech."},
    {"file": "hound_a_3", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "备选，没进游戏 · A · 破音的嚎 + 一群跟着嚎：Jacky 选了 B",
     "seconds": 2.0, "batch": 18, "gain_db": -6.4, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "One sick, mutated hound howls a short, cracked, off-key note, and the pack answers with a chorus of rising howls and snarls, reverberating in a concrete sewer. Feral, wet and menacing. No music, no human voices, no speech."},
    {"file": "hound_b_1", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "B · 六只一起嚎，湿、哑、走调（第 1 个变体）",
     "seconds": 2.0, "batch": 18, "limit_db": 3, "head_db": -40, "hp_hz": 120,
     "text": "A pack of six mutated feral dogs howling together all at once, wet, hoarse and gurgling, off-key and dissonant, rising and urgent, echoing down a brick sewer tunnel. No music, no human voices, no speech."},
    {"file": "hound_b_2", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "B · 一群病狗同时乱嚎，越来越凶（第 2 个变体）",
     "seconds": 2.0, "batch": 18, "gain_db": -5.7, "head_db": -40, "hp_hz": 120,
     "text": "A chaotic chorus of sick sewer dogs howling at the same time, ragged, croaking, slightly out of tune, building in intensity, in an echoing underground drain. No music, no human voices, no speech."},
    {"file": "hound_b_3", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "备选，没进游戏 · B · 一群烂狗的颤嚎鼓起来：开头 0.3 秒很小（起音 383 ms），当预警慢了",
     "seconds": 2.0, "batch": 18, "gain_db": -5.3, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "Many diseased feral hounds howling and yowling together, a wet, warbling, dissonant pack howl that swells, reverberating in a large sewer pipe. No music, no human voices, no speech."},
    {"file": "hound_c_1", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "备选，没进游戏 · C · 短嚎接狂吠：Jacky 选了 B；出来几乎只有一声 450 Hz 的嚎",
     "seconds": 2.0, "batch": 18, "gain_db": -1.3, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "One short wet mutated dog howl, then a pack of feral dogs bursts into snarling and frantic barking, rushing closer through an echoing sewer tunnel, getting louder. No music, no human voices, no speech."},
    {"file": "hound_c_2", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "备选，没进游戏 · C · 嚎到一半断掉 + 踩水冲：Jacky 选了 B",
     "seconds": 2.0, "batch": 18, "gain_db": -4.2, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "A quick, hoarse howl cut short, followed by a stampede of feral dogs: paws splashing through shallow sewer water, growls and vicious barks coming closer fast, echoing. No music, no human voices, no speech."},
    {"file": "hound_c_3", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "备选，没进游戏 · C · 往上挑的嚎 + 扑出来：Jacky 选了 B",
     "seconds": 2.0, "batch": 18, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "A sick dog yelps a short rising howl, and the whole pack answers with savage barking and snarling as they charge out of a drain pipe toward you, wet and echoing. No music, no human voices, no speech."},
    {"file": "hound_solo_1", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "素材 · 一只变异狗的嚎（拼用）",
     "seconds": 1.5, "batch": 18, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "A single sick, mutated dog howling: wet, gurgling, hoarse and slightly off-key, a short rising howl, in a sewer tunnel with echo. No music, no human voices, no speech."},
    {"file": "hound_solo_2", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "素材 · 一只变异狗的嚎，更哑（拼用）",
     "seconds": 1.5, "batch": 18, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "A single diseased stray dog lets out a strained, raspy, wavering howl that cracks at the top, wet throat, sewer echo. No music, no human voices, no speech."},
    {"file": "hound_charge_1", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "素材 · 一群狗低吼狂吠冲过来（拼用）",
     "seconds": 1.5, "batch": 18, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "A pack of feral dogs snarling, growling and barking as they charge, paws splashing in shallow sewer water, close and aggressive, echoing tunnel. No music, no human voices, no speech."},
    {"file": "hound_charge_2", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "素材 · 一群狗喘着粗气、踩水狂奔（拼用）",
     "seconds": 1.5, "batch": 18, "hold": True, "head_db": -40, "hp_hz": 120,
     "text": "Several feral dogs running fast toward you through shallow water: panting, splashing paws, snapping jaws and short vicious barks, in a sewer tunnel. No music, no human voices, no speech."},
    # 拼的两条（A+、C+）：生成的 C 三条量下来几乎全是有音高的嚎（每 100 ms 的最强峰都很突出，噪音感 0.000–0.055），
    # 「冲过来的吠叫」没出来；A 也不一定是「先一只、后一群」。照取向自己拼，主体和垫层都是这一批的素材。
    {"file": "hound_mix_a", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "备选，没进游戏 · A+ · 拼的领头嚎 + 一群跟着嚎：Jacky 选了 B",
     "seconds": 1.5, "batch": 18, "hold": True, "head_db": -40, "hp_hz": 120, "gain_db": -2.0, "max_ms": 1950, "hold_ms": 1500,
     "from": {"raw": "hound_solo_1", "at_ms": 0, "len_ms": 1600, "pre_ms": 0},
     "layers": [{"raw": "hound_b_2", "head_db": -30, "take_ms": 1550, "gain_db": -3, "delay_ms": 400, "hp_hz": 120}],
     "text": "（拼的，见上）"},
    {"file": "hound_mix_c", "id": "sfx_hound_howl", "group": "猛犬群袭的狗嚎", "what": "备选，没进游戏 · C+ · 拼的短嚎 + 低吼狂吠：Jacky 选了 B",
     "seconds": 1.5, "batch": 18, "hold": True, "head_db": -40, "hp_hz": 120, "gain_db": -1.0, "max_ms": 1950, "hold_ms": 1500,
     "from": {"raw": "hound_solo_1", "at_ms": 0, "len_ms": 800, "pre_ms": 0},
     "layers": [{"raw": "hound_charge_1", "head_db": -30, "take_ms": 1450, "gain_db": 0, "delay_ms": 450, "hp_hz": 120}],
     "text": "（拼的，见上）"},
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
    # 第八批（2026-11-25）：同样按 b5_levels.py 的声级找起点，括号里是「声级 × 音量」折算出来的数，全是假设。
    # 对照：挥砍 −21.5 … −25，受击 −21.7，小怪击杀平均 −24.9，大怪击杀 −18.0，过热爆炸 −18.0，升档 −20 … −22，
    # 升级 −19.7，界面移动 −30.1，界面确认 −26.1，零件 −21.7。
    "sfx_player_down": 0.9,          # −17.2：和大怪击杀、过热爆炸一个量级，是这一局最后的一下
    "sfx_player_roll": 0.75,         # −22.9
    "sfx_player_last_breath": 0.55,  # −21.8
    "sfx_knight_standup": 0.7,       # −20.9
    "sfx_knight_dash_off": 0.8,      # −19.0
    "sfx_combo_tier": 0.7,           # −19.8：和升级声差不多；同一刻旁白也在报数，所以没有再大
    "sfx_magnet_pull": 0.5,          # −22.2
    "sfx_heal_tick": 0.3,            # −28.0：比零件拾取低 6 dB，会密集重复
    "sfx_shockwave_return": 0.8,     # −19.0
    "sfx_gear_zero": 0.6,            # −21.2：和升档一个量级
    "sfx_zero_charge": 0.46,         # −23.3（它最响的结尾处）；2026-11-27 改成 2 秒以后声级低了 1.3 dB，音量从 0.4 提到 0.46 保持不变
    "sfx_zero_shot": 0.65,           # −22.9：每秒 8 发，比普通挥砍略低
    "sfx_bullet_time_in": 0.5, "sfx_bullet_time_out": 0.4,  # −20.8 / −21.2
    "sfx_dash_slash": 0.75,          # −19.9：比普通挥砍高 2 dB 上下
    "sfx_chain_slash": 0.55,         # −23.3
    "sfx_chain_finisher": 0.8,       # −17.7
    "sfx_map_hover": 0.3, "sfx_map_select": 0.5,  # −31.4 / −25.6：悬停比 sfx_ui_move 再低 1 dB，选定和 sfx_ui_confirm 差不多
    "sfx_stage_clear": 0.45,         # −18.9；按响度算是 −19.2 LUFS，和音乐（−16 LUFS × 0.7）一样响
    # 地图氛围：成品 −19.0 LUFS，0.4 时是 −27 LUFS，比音乐低约 8 dB。对照：1 档的引擎循环音是 −27 LUFS，腐蚀液 −24。
    "amb_map": 0.4,
    # 第九批（村庄教学，2026-11-25）：同样按 b5_levels.py 的声级找起点，括号里是「声级 × 音量」，全是假设。
    # 对照：受击 −21.7，砍物件 −25.4，碎木箱 −23.6，界面确认 −26.1，升级 −19.7，过关 −18.9。
    "sfx_dummy_hit": 1.0,      # −23.4：在受击和砍物件之间；三个变体拉平到最轻的那条
    "sfx_dummy_break": 0.65,   # −23.0：和碎木箱差不多
    "sfx_tut_step": 0.26,      # −22.1：比界面确认响一点、比升级轻一点（钟琴很亮，声级高，所以音量给得小）
    "sfx_tut_flag": 0.5,       # −25.2：比「完成一步」轻 3 dB
    "sfx_tut_done": 0.55,      # −19.6；按响度是 −19.8 LUFS，和过关、音乐一样响
    "amb_village": 0.28,       # 成品 −14.8 LUFS，0.28 时 −25.9 LUFS，比音乐（−16 LUFS × 0.7）低约 7 dB；地图氛围是 −27
    # 第十批（2026-11-27）：同样按 b5_levels.py 的声级找起点，括号里是「声级 × 音量」，全是假设。
    "sfx_zero_cool": 0.5,      # −21.3：和挂零档（−21.2）一样响，它们同时响，频段错开（冷却声在高频，挂零档在中低频）
    "sfx_zero_denied": 0.45,   # −26.2：和界面确认差不多；「不行」要软，不能像在骂人
    "sfx_zero_ready": 0.55,    # −24.1：和过热卡扣扣死差不多
    # 对照：界面移动 −30.1，地图悬停 −31.4，界面确认 −26.1，地图选定 −25.6，升级 −19.7，过关 −18.9，教学完成 −19.6。
    "sfx_scroll_open": 0.32,   # −26.1：和界面确认、地图选定一样响
    "sfx_scroll_close": 0.6,   # −26.8：比展开轻一点
    "sfx_ui_tile": 0.4,        # −28.9：在界面移动和界面确认之间（会被点很多次）
    "sfx_ui_locked": 0.5,      # −28.2：和点小方块差不多，不比它响（「这里锁着」，不是报错）
    "sfx_comic_page": 0.5,     # −27.3：两个变体拉平到同一声级
    "sfx_score_new": 0.6,      # −19.5；按响度 −19.1 LUFS，和过关、教学完成一样响
    # 第十一批（BOSS 污泥巨蛇，2026-11-27）：同样按 b5_levels.py 的声级找起点，括号里是「声级 × 音量」，全是假设。
    # 对照：机械狂人登场 −16.4、召唤 −15.3、倒下 −18.5，过热爆炸 −18.0，大怪击杀 −18.7，受击 −21.7，炮弹落地 −20.8，野猪冲锋 −24.7。
    "sfx_serpent_rumble": 1.0,     # −20.5（按响度 −19 LUFS）：一路涨上去，最响处在 1.8 秒
    "sfx_serpent_emerge": 1.0,     # −17.2（−16.2 LUFS）：这一批最响的一声；同一刻全场小怪被震死，击杀声会一起响
    "sfx_serpent_hiss": 0.5,       # −21.0：预警，要听得见但不吓人
    "sfx_serpent_lunge": 0.9,      # −20.9
    "sfx_serpent_spit": 0.7,       # −23.0
    "sfx_serpent_splat": 0.8,      # −23.1
    "sfx_serpent_seg_break": 1.0,  # −21.3：打掉一节的奖励感，比受击略轻（会响 14 次）
    "sfx_serpent_clang": 0.5,      # −22.5：比受击轻，砍了没用，不能比砍中还响
    "sfx_serpent_pustule": 0.7,    # −22.0
    "sfx_serpent_death": 0.6,      # −17.8（−20.5 LUFS）：和机械狂人倒下差不多
    # 第十二批（锻造室机关，2026-11-28）：同样按 b5_levels.py 的声级，括号里是「声级 × 音量」，全是假设。代码里还会再乘：
    # 锤预警 0.6、锤砸 0.5–1（按离骑士远近）、蒸汽嘶 0.5、蒸汽喷 0.7、拉杆 0.8、地板预警 0.9、地板沉 1、低雾 0.9。
    # 对照：炮弹落地 −20.8，过热爆炸 −18.0，墙上齿轮 −23.9，零档冷却 −21.3，过热冷却（循环）−22.4。
    "sfx_forge_hammer_warn": 1.0,  # −24.0：铁链声本身很轻，最响的是第 1.0 秒那一下卡扣
    "sfx_forge_hammer_slam": 1.0,  # −19.4：和炮弹落地、过热爆炸一个量级
    "sfx_forge_steam_hiss": 0.35,  # −23.7：只是「要喷了」，不抢
    "sfx_forge_steam_burst": 0.9,  # −21.2
    "sfx_forge_lever": 0.6,        # −21.3
    "sfx_forge_floor_warn": 0.6,   # −20.3：要听得出「快跑」
    "sfx_forge_floor_sink": 0.8,   # −17.9：这一批最重的一声
    "sfx_forge_flood": 0.5,        # −18.9（按响度 −22 LUFS）：氛围，铺开就好
    # 第十三批（锻造室的 6 种机械敌人，2026-11-28）：同样按 b5_levels.py 的声级，括号里是「声级 × 音量」，全是假设。
    # 对照：油桶爆炸 −20.3，炮弹落地 −20.8，零件拾取 −21.7，小怪击杀 −23.4，野猪冲锋 −24.7。
    "sfx_forge_welder": 0.9,      # −25.0：20 秒喷 12 次，比挥砍轻
    "sfx_forge_drone_grab": 0.45, # −29.2：20 秒 48 次，最密，压得很轻
    "sfx_forge_bomb_fuse": 0.32,  # −21.1：汽笛的声级很高，音量给得小；还是要听得出「快跑」
    "sfx_forge_bomb_boom": 0.9,   # −20.0：和油桶爆炸差不多
    "sfx_forge_bomb_pop": 0.75,   # −26.9：20 秒 40 次、会连锁，轻
    "sfx_forge_ram_crash": 0.75,  # −20.9
    # 第十四批（打击感第二轮，2026-11-28）：全是假设，主线在游戏里试过再调。
    # 击杀确认按声级（A 计权快档）：三个变体拉平到 −24.6 dB；音量 1.0，代码再乘 0.8–1.2。命中声在游戏里约 −22 到 −26，
    # 确认音和它差不多响、但在另一个频段（1–4 kHz 对 4 kHz 以上），叠在一起分得开。
    "sfx_kill_confirm": 1.0,
    # 低频冲击按响度（声级对次低频没意义，A 计权把 50 Hz 压掉 30 dB）：三个变体拉平到 −16.9 LUFS；0.5 时约 −22.9 LUFS，
    # 比过热爆炸、大怪击杀（−16 到 −17 LUFS × 清单音量）低 5 dB 上下——它是垫在下面的一层，不该比大事件本身响。
    "sfx_impact_low": 0.5,
    # 第十五批（BOSS MK II，2026-11-28）：全是假设。按游戏里的响度（清单音量折进去）对照现有的声音定：
    # 一场只响一次的大事件（爆腿、内核爆炸）对齐过热爆炸 / 大怪击杀 / 巨蛇破土（−16 到 −18 LUFS）；
    # 普通招式（踩踏、撞墙、工段塌、护甲碎、导弹落满）对齐锅炉炸弹 / 油桶 / 冲车撞墙（约 −20 到 −22）；
    # 预警音、换弹、脚步、六足爬行再往下压（−23 到 −25）；激光循环一响 5 秒，压到 −22；机枪每秒 8 发，单发按快档 −24。
    "sfx_mk2_step": 0.7,            # −24 LUFS：每一步都响，不能盖过刀声
    "sfx_mk2_stomp": 0.95,          # −20
    "sfx_mk2_stomp_lift": 0.4,      # −23（预警）
    "sfx_mk2_hammer": 0.7,          # −20
    "sfx_mk2_missile_launch": 0.75, # −21
    "sfx_mk2_missile_rain": 0.75,   # −19：盖满一整个工段，比单发的火箭落地响
    "sfx_mk2_gun": 0.85,            # 单发快档 −24；每秒 8 发
    "sfx_mk2_gun_windup": 0.65,     # −23（预警）
    "sfx_mk2_reload": 0.7,          # −23
    "sfx_mk2_kneel": 0.8,           # −19：越来越响，接爆腿
    "sfx_mk2_legs_explode": 0.9,    # −17.7：阶段一 → 二
    "sfx_mk2_crawl": 0.4,           # −25（循环，爬的时候一直响）
    "sfx_mk2_dash_rev": 0.45,       # −23（预警）
    "sfx_mk2_wall_crash": 0.8,      # −20
    "sfx_mk2_bay_collapse": 0.75,   # −20：最后剩下的工段每 0.8 秒塌一块，会叠着响
    "sfx_mk2_rocket": 0.6,          # −22：一次 3–5 发
    "sfx_mk2_rocket_hit": 1.0,      # −22
    "sfx_mk2_fan": 0.5,             # −21
    "sfx_mk2_armor_break": 0.85,    # −20
    "sfx_mk2_laser_charge": 0.45,   # −21（预警，但激光要比别的预警醒目）
    "sfx_mk2_laser": 0.3,           # −22（循环，转 5 秒）
    "sfx_mk2_laser_burst": 0.95,    # −21
    "sfx_mk2_core_pulse": 0.8,      # −20
    "sfx_mk2_core_explode": 1.0,    # −19.4 LUFS（4.5 秒的长尾巴把平均拉低了），快档 −15.4：全游戏最响的一下，通关
    # 第十六批（命中音分材质，2026-11-29）：假设，主线和 Jacky 在游戏里试过再调。按声级（A 计权快档）：
    # 两组都对齐旧 sfx_hit 四条的平均（清单音量折进去 −23.2），定在 −23.5；代码再乘 0.8 + 每多砍一只 0.05（最多 1.4）。
    # 击杀确认音（重心 3.3 kHz）叠上来时，2–5 kHz 最响的 5 ms 在六条上都多出 2.7–11.5 dB，听得出来。
    "sfx_hit_flesh": 0.82,  # 三条拉平到 −21.8 → × 0.82 = −23.5
    "sfx_hit_metal": 0.54,  # 三条拉平到 −18.1 → × 0.54 = −23.5
    "sfx_hound_howl": 1.0,  # 第十八批：候选都拉到 −20 LUFS 左右 × 0.9 ≈ −21，和巨蛇嘶（预警）一样响。假设：它是群袭唯一的预警，试玩嫌小再加
    "sfx_gear_clank": 0.6,  # 贴脸时峰值和横扫挥砍相当、整体响度低约 6 dB，比 1 档引擎声高约 1 dB；代码还会按距离乘 0.2–1
    "sfx_acid_sizzle": 0.5,  # 按响度算：成品 −18.2 LUFS，冷却声 −11.5 LUFS；0.5 时在游戏里比冷却声（0.4）低约 5 dB
    "sfx_ui_move": 0.4, "sfx_ui_confirm": 0.5,
    "sfx_boar_charge": 0.7, "sfx_mortar_fire": 0.7, "sfx_mortar_land": 0.8,
    "sfx_boss_intro": 0.9, "sfx_boss_flame": 0.8, "sfx_boss_summon": 0.7, "sfx_boss_down": 1.0,
}
