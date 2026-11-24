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
    "sfx_gear_clank": 0.6,  # 贴脸时峰值和横扫挥砍相当、整体响度低约 6 dB，比 1 档引擎声高约 1 dB；代码还会按距离乘 0.2–1
    "sfx_acid_sizzle": 0.5,  # 按响度算：成品 −18.2 LUFS，冷却声 −11.5 LUFS；0.5 时在游戏里比冷却声（0.4）低约 5 dB
    "sfx_ui_move": 0.4, "sfx_ui_confirm": 0.5,
    "sfx_boar_charge": 0.7, "sfx_mortar_fire": 0.7, "sfx_mortar_land": 0.8,
    "sfx_boss_intro": 0.9, "sfx_boss_flame": 0.8, "sfx_boss_summon": 0.7, "sfx_boss_down": 1.0,
}
