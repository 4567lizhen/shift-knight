"""第二批的 manifest。用法：python b2_manifest.py [--register]

默认只写「备好的」完整清单到 tools/audio/manifest.staged.json，不动游戏正在读的那份：
2026-11-10 Jacky 让我先把游戏里的声音关掉（主线的预览窗在后台跑游戏，会一直响），
所以 public/assets/manifest.audio.json 保持为空，直到他说登记回去。
加 --register 才会把完整清单写进 public/assets/manifest.audio.json。

编号以 src/data/audio.ts 和 GameScene 里实际调用的为准。全部 status = sample。
"""
from __future__ import annotations

import json
import sys

import b2_defs as D
import el

DATA2 = el.REVIEW / "data2"
DATA1 = el.REVIEW / "data"
PUBLIC = el.ROOT / "public" / "assets"
STAGED = el.ROOT / "tools" / "audio" / "manifest.staged.json"


# 第一关 BOSS 污泥巨蛇的战斗曲现在登记哪一版（boss_serpent = A「管道工业」，boss_serpent_b = B「毒雾低吟」），等 Jacky 挑
SERPENT_PICK = "boss_serpent"

# 个别编号单独写说明
NOTES = {
    "sfx_mk2_step": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：阶段一走路的沉重脚步，0.5–0.6 秒，三个变体：铁脚踩钢板的闷响 + 一点液压嘶嘶。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_stomp": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：踩踏砸下，1.2 秒，两个变体：铁脚砸弯地板、碎屑弹起来。在砸下那一刻（抬脚预警 0.8 秒之后）放。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_stomp_lift": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：（额外）抬脚预警，正好 0.8 秒：液压越抬越紧、越来越尖，停在最高处接 sfx_mk2_stomp。代码 stomp.warn 改了告诉音频会话重切。Jacky 还没听。音量是假设。",
    "sfx_mk2_hammer": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：锤扫，0.7 秒，两个变体：很沉的一股「呼」。在挥出去那一刻（预警 0.7 秒之后）放。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_missile_launch": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：导弹齐射（发射），1.5 秒，两个变体：一串发射的「噗」+ 火箭嘶嘶飞上天。在预警开始时放。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_missile_rain": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：导弹落满一整个工段，1.3–1.5 秒，两个变体：一秒里 12 下爆炸（自己排的，对上 missiles.spread 1.0 秒）。第一发落地时放一次，不要每发放一次。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_gun": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：机枪单发，0.18 秒，三个变体。每秒 8 发、每发放一次（每发都带 ±85 音分随机，连着打不像复读）。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_gun_windup": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：（额外）机枪转起来，正好 1.0 秒：越转越快越尖，停在最高处接第一发。代码 gun.windup 改了告诉音频会话重切。Jacky 还没听。音量是假设。",
    "sfx_mk2_reload": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：机枪换弹，1.1 秒，两个变体：退弹匣、装上、拉栓。换弹停 1.5 秒，开始时放。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_kneel": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：两只脚打空、跪下，正好 2.0 秒：轰地跪倒，0.25 秒起过载的尖啸越来越尖越来越响，停在最高处接 sfx_mk2_legs_explode。代码 kneelSec 改了告诉音频会话重切。Jacky 还没听。音量是假设。",
    "sfx_mk2_legs_explode": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：双腿炸开（阶段一 → 二），2.5 秒：两声大爆炸、铁片飞、驾驶舱咚地砸地。一个变体（一场只响一次）。Jacky 还没听。音量是假设。",
    "sfx_mk2_crawl": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：阶段二六足爬行，2 秒无缝循环：重脚步 + 金属嗒嗒。爬的时候 setLoop 开着；冲刺时可以 rate 调到 1.3 左右。Jacky 还没听。音量是假设。",
    "sfx_mk2_dash_rev": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：（额外）冲刺前蓄力，正好 0.6 秒：引擎轰起来，接冲出去。代码 dash.aim 改了告诉音频会话重切。Jacky 还没听。音量是假设。",
    "sfx_mk2_wall_crash": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：撞墙，1.3 秒，两个变体：「哐」地撞上铁墙、铆钉崩飞，后面冒火花愣住（代码愣 1.2 秒）。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_bay_collapse": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：工段塌进熔炉，3.0 秒，两个变体：钢梁断裂、塌下去、铁水溅起一片火。护甲碎完后剩下的工段每 0.8 秒塌一块，叠着放我试过（见记录）。已按最响的那一下拉平。Jacky 还没听。音量是假设。",
    "sfx_mk2_rocket": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：火箭弹发射一发，1.0 秒，两个变体：点火 + 轰轰地飞走。3–5 发就放 3–5 次。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_rocket_hit": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：（额外）火箭弹落地炸开，0.8 秒，两个变体：结实的爆炸 + 火的噼啪。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_fan": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：子弹扇射，0.45 秒，两个变体：七根枪管一起「轰」。扇射一次放一次。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_armor_break": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：护甲片碎掉，0.75–0.8 秒，三个变体：铁甲裂开、铆钉崩飞、甲片砸地。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_laser_charge": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：激光蓄力，正好 1.0 秒，两个变体：电流嗡嗡越来越高越来越响，停在最高处接激光。八向爆射（预警 0.8 秒）也用它。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_laser": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：激光持续，1.8 秒无缝循环：光束嗡嗡 + 灼烧的嘶嘶。转 5 秒时 setLoop 开着、停的时候关。Jacky 还没听。音量是假设。",
    "sfx_mk2_laser_burst": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：（额外）八向激光一闪，0.45 秒，两个变体：「滋——啪」。每轮放一次（两轮）。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_core_pulse": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：内核脉冲，1.85 秒，两个变体：蓄能 1.0 秒越来越高，第 1.0 秒放出冲击波。预警开始那一刻放。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_mk2_core_explode": "2026-11-28 新增（第十五批，第二关 BOSS MK II）：内核大爆炸（通关），4.5 秒：一上来就炸、带电的冲击、碎铁落下、长长的轰隆。全游戏最响的一下。和爆炸画面同一帧放。Jacky 还没听。音量是假设。",
    "sfx_hit_flesh": "2026-11-29 新增（第十六批，命中音分材质）：砍中肉（野哥布林、齿轮鼠、污泥巨蛇），150 ms，三个变体（剁圆白菜、剁生猪肉、切生肉的闷「咚」）："
                     "本体在 150 Hz–1 kHz，湿声在 1–3 kHz，3–4 kHz 以上收掉，给击杀确认音（重心 3.3 kHz）让出频段；掉 20 dB 只要 38–67 ms。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_hit_metal": "2026-11-29 新增（第十六批，命中音分材质）：砍中铁（铆钉哥布林、钢蝙蝠、铁野猪、迫击甲虫、锻造室机器、MK II），140 ms，三个变体（斧子咬钢盾、砍铆钉钢盾、砸凹厚铁桶）："
                     "1–4 kHz 的「哐」+ 碎响，铃音 50 ms 后压掉，8 kHz 以上（挥刀声那一段）收掉；掉 20 dB 只要 61–68 ms。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_hound_howl": "2026-12-02 新增（第十八批）：第一关猛犬群袭前的狗嚎（被下水道辐射变异的野狗）。Jacky 在三个取向里选了 B「一群一起嚎」，两个变体：六只一起嚎（湿、哑、走调）/ 一群病狗同时乱嚎，1.8 秒，单声道，能量在 370–700 Hz（叠在第一关音乐上 300 Hz–4 kHz 那段多出 16–17 dB）。一上来就最响。代码在狗窜出来前 1.5 秒放、按方向偏左 / 右。拉平到 −20 LUFS（第 1 个变体开头那一下压了 3 dB 峰值）。音量是假设。",
    "sfx_kill_confirm": "2026-11-28 新增（第十四批，打击感第二轮）：击杀确认，110 ms，三个变体（骨头折断、薄铁皮切开、甲壳劈开）：1–4 kHz 的一下「咔」，900 Hz 以下全切掉、"
                        "7 kHz 以上收掉，和 sfx_hit（4 kHz 以上的「呲」）错开一个频段。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_impact_low": "2026-11-28 新增（第十四批，打击感第二轮）：大事件的低频冲击，400 ms，三个变体：40–60 Hz 往下滑的「咚」（合成的正弦）+ 100–200 Hz 的胸腔层"
                      "（生成的闷锤滤出来的，占一半以上的能量，笔记本喇叭上也有）。起音 1–11 ms。已按响度拉平。Jacky 还没听。音量是假设。",
    "sfx_forge_welder": "2026-11-28 新增（第十三批，锻造室的机械敌人）：焊工，0.95 秒，两个变体：焊枪嗞嗞起弧、越来越响，第 0.5 秒呼地喷一股火（对的是 FORGE.enemies.welder.aimSec 0.5、fireSec 0.25），在开始瞄的那一刻放。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_forge_drone_grab": "2026-11-28 新增（第十三批，锻造室的机械敌人）：钩爪无人机抓零件，0.22 秒，三个变体：钢爪咔地合上，很轻（20 秒抓 48 次）。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_forge_bomb_fuse": "2026-11-28 新增（第十三批，锻造室的机械敌人）：锅炉炸弹升压，正好 1.0 秒：汽笛越叫越高、越来越响，停在最高处接炸（对的是 bomb.fuseSec 1.0）。Jacky 还没听。音量是假设。",
    "sfx_forge_bomb_boom": "2026-11-28 新增（第十三批，锻造室的机械敌人）：锅炉炸弹炸开，0.75 秒，两个变体：铁罐崩开 + 一大股汽。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_forge_bomb_pop": "2026-11-28 新增（第十三批，锻造室的机械敌人）：锅炉炸弹被打死、原地泄压，0.26 秒，两个变体：闷的「噗」+ 一小股嘶，轻（20 秒 40 次、会连锁）。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_forge_ram_crash": "2026-11-28 新增（第十三批，锻造室的机械敌人）：冲车撞墙，1.1 秒，两个变体：「哐」地撞上、铁片哗啦，后面是冒汽愣住的一段（对的是 ram.wallStunSec 1.0）。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_forge_hammer_warn": "2026-11-28 新增（第十二批，第二关锻造室）：锻造锤预警，1.12 秒：铁链绷紧哗啦越来越响，第 1.0 秒卡扣「咔」地松开（对的是 FORGE.hammer.warnSec = 1.0）。Jacky 还没听。音量是假设。",
    "sfx_forge_hammer_slam": "2026-11-28 新增（第十二批，第二关锻造室）：锤砸到底，1.8 秒，两个变体：很沉的「轰」+ 铁的「哐」，0.45 秒起绞盘把锤拉回去（对的是 holdSec 0.45、riseSec 1.1）。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_forge_steam_hiss": "2026-11-28 新增（第十二批，第二关锻造室）：蒸汽炉要喷，正好 1.0 秒，两个变体，越来越响、接喷（对的是 FORGE.steam.hissSec = 1.0）。Jacky 还没听。音量是假设。",
    "sfx_forge_steam_burst": "2026-11-28 新增（第十二批，第二关锻造室）：蒸汽炉喷，2.3 秒，两个变体：「轰」+「呲——」，重心在低频，和零档冷却分得开。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_forge_lever": "2026-11-28 新增（第十二批，第二关锻造室）：拉杆，0.6 秒，两个变体：铁拉杆哐地扳到底、机构咬上。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_forge_floor_warn": "2026-11-28 新增（第十二批，第二关锻造室）：升降地板预警，正好 3.0 秒：钢板越抖越厉害 + 一声长的蒸汽汽笛（对的是 FORGE.floor.warnSec = 3）。Jacky 还没听。音量是假设。",
    "sfx_forge_floor_sink": "2026-11-28 新增（第十二批，第二关锻造室）：地板沉下去，2.2 秒：整块钢板轰地落下、液压泄气，下面的火窜上来。Jacky 还没听。音量是假设。",
    "sfx_forge_flood": "2026-11-28 新增（第十二批，第二关锻造室）：满地低雾，5.6 秒：管子嘶起来 1.5 秒（对的是 FORGE.flood.hissSec），1.5 秒起一大片汽涌开，之后交给画面。Jacky 还没听。音量是假设。",
    "sfx_serpent_rumble": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：进场前地面震动，2.0 秒，从小到大一路涨上去，最响在第 1.78 秒，接破土。Jacky 还没听。音量是假设。",
    "sfx_serpent_emerge": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：蛇头破土而出 + 吼，2.5 秒：0 秒地面炸开、石头铁管砸下来，0.3 秒起带金属尖啸的嘶吼。这一批最响的一声。Jacky 还没听。音量是假设。",
    "sfx_serpent_hiss": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：扑咬预警，0.65 秒，两个变体（喉音的嘶、带蒸汽的嘶），已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_serpent_lunge": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：猛冲，0.65 秒，两个变体：破风 + 铁管刮擦，最响在 0.15–0.35 秒。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_serpent_spit": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：吐酸，0.39–0.40 秒，两个变体，湿黏的「噗」。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_serpent_splat": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：酸团落地，0.8 秒，两个变体：啪地溅开 + 滋滋。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_serpent_seg_break": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：打爆一节身体，0.47–0.55 秒，三个变体（肉多、重、铁环亮），都是金属崩 + 湿的爆。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_serpent_clang": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：打蛇头没伤害，0.4 秒，两个变体：被弹开的「当」，比受击声轻。Jacky 还没听。音量是假设。",
    "sfx_serpent_pustule": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：身上鼓包，1.3 秒：咕噜咕噜鼓起来，第 0.88 秒啪地爆开。代码要让「爆开」和画面对上，就在爆开前 0.88 秒放。Jacky 还没听。音量是假设。",
    "sfx_serpent_death": "2026-11-27 新增（第十一批，BOSS 污泥巨蛇）：蛇头被打死，5.0 秒：长的哀嚎，0.8 秒起身体砸下来、铁管哗啦、漏气。Jacky 还没听。音量是假设。",
    "sfx_scroll_open": "2026-11-27 新增（第十批）：关卡选择的卷轴展开，0.62 秒：开头一声干脆的纸响，一路「唰——」展开，0.3 秒处木轴磕一下。Jacky 还没听。音量是假设。",
    "sfx_scroll_close": "2026-11-27 新增（第十批）：卷轴收起，0.34 秒：展开用的那声纸响倒过来放、加快一点，越卷越紧，停在最响的那一下（第 0.26 秒）。Jacky 还没听。音量是假设。",
    "sfx_ui_tile": "2026-11-27 新增（第十批）：点图鉴里的敌人小方块，0.11 秒：黄铜小开关「嗒」，带一点很短的音。Jacky 还没听。音量是假设。",
    "sfx_ui_locked": "2026-11-27 新增（第十批）：点到没解锁的关卡或图鉴，0.19 秒：锁住的箱扣一卡，闷的「咔咚」，只有一下（零档的「不行」是往下走的两下）。Jacky 还没听。音量是假设。",
    "sfx_comic_page": "2026-11-27 新增（第十批）：漫画换下一格，0.21 / 0.22 秒，两个变体（一脆一厚），已拉平响度，一上来就是翻过去那一下。Jacky 还没听。音量是假设。",
    "sfx_score_new": "2026-11-27 新增（第十批）：刷新最高分，1.3 秒：号角 A → D 上扬到长音，上面一层铜管和钟琴的亮音，D 大调（和通关尾声同调）。"
                     "对过调，最好加进 SFX_EXACT 不加随机音高。Jacky 还没听。音量是假设。",
    "sfx_zero_cool": "2026-11-27 新增（第十批）：切进零档时锅炉急速冷却，1.14 秒：「呲——」满响约 0.45 秒、拖到 0.8 秒，底下铁件收缩咔、叮几下。"
                     "主体在 1–4 kHz（55%），和同时响的 sfx_gear_zero（中低频）错开。Jacky 还没听。音量是假设。",
    "sfx_zero_denied": "2026-11-27 新增（第十批）：零档冷却中还想切零档，0.3 秒：闷的两下「咚、咚」，第二下低三个半音（往下走 = 不行）。Jacky 还没听。音量是假设。",
    "sfx_zero_ready": "2026-11-27 新增（第十批）：零档冷却完可以再用，0.26 秒：棘轮一拉、枪栓「咔—嚓」推到位；拉的声音从 0 秒就响，「嚓」在第 0.14 秒。Jacky 还没听。音量是假设。",
    "sfx_dummy_hit": "2026-11-25 新增（第九批，村庄新手教学关）：打在草袋木头人上，220 ms，三个变体（草袋闷响 + 刀碰上去的那一下 + 铁桶头的「当」，三样比例不同；"
                     "第三个基本只有草袋），已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_dummy_break": "2026-11-25 新增（第九批，村庄新手教学关）：木头人碎了，0.78–0.91 秒，两个变体：木桩断 + 草散开 + 铁桶落地（变体 1 在第 0.3 秒「哐」一下再滚）。已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_tut_step": "2026-11-25 新增（第九批，村庄新手教学关）：完成一步，0.65 秒：盖章的「咚」+ 钟琴两个音 D6 → G6（属音到主音）。已经对过音高，不要加随机音高。Jacky 还没听。音量是假设。",
    "sfx_tut_flag": "2026-11-25 新增（第九批，村庄新手教学关）：穿过小旗，0.37–0.41 秒，两个变体：旗子「哗」+ 鲁特琴轻拨 B4。已拉平响度。对过音高，不要加随机音高；"
                    "想让三面旗一面比一面高，可以按 +0 / +300 / +500 音分升（B → D → E）。Jacky 还没听。音量是假设。",
    "sfx_tut_done": "2026-11-25 新增（第九批，村庄新手教学关）：教学完成，2.1 秒：号角从 D 上扬到 G 长音 + 两下大鼓，和「完成一步」的 D → G 是同一个动机。"
                    "对过音高，不要加随机音高。Jacky 还没听。音量是假设。",
    "amb_village": "2026-11-25 新增（第九批，村庄新手教学关）：村庄环境，60 秒无缝循环，**立体声**（规范里音效是单声道，环境声的底留了立体声，见记录）。"
                   "风吹草 + 云雀和麻雀一直有；乌鸫 / 知更鸟 5 次、风车吱呀 4 次、牛铃 2 次、远处鸡鸣 1 次，间隔都不一样。"
                   "用 setLoop('amb_village', true) 放，离开村庄时关掉。Jacky 还没听。音量是假设。",
    "sfx_player_down": "2026-11-25 新增（第八批）：骑士扑倒，0.6 秒，重的一下 + 甲片哗啦散开，起音 8 ms。Jacky 还没听。音量是假设。",
    "sfx_player_roll": "2026-11-25 新增（第八批）：打滚的一圈，0.32 秒，三个变体（甲片磕碰 + 身体闷响，比例不同），已拉平响度。连放 2–3 次用。Jacky 还没听。音量是假设。",
    "sfx_player_last_breath": "2026-11-25 新增（第八批）：咽气，1.8 秒：引擎转速掉下去 + 一声蒸汽的叹息（不是人声）。Jacky 还没听。音量是假设。",
    "sfx_knight_standup": "2026-11-25 新增（第八批）：开场站起，1.4 秒：伺服一路转上去，「站定」的那一脚在第 1.05 秒（对的是 MAP.intro.riseSec = 1.1；改了这个数告诉音频会话重切）。两条素材拼的。Jacky 还没听。音量是假设。",
    "sfx_knight_dash_off": "2026-11-25 新增（第八批）：起跑，0.54 秒：一脚蹬地，紧跟一声喷射。Jacky 还没听。音量是假设。",
    "sfx_combo_tier": "2026-11-25 新增（第八批）：连击升档，0.7 秒的一声钟琴「叮」，对到 E6（1318.5 Hz）+ 高八度一层。只有一条，代码升调用。"
                      "同一刻旁白也在报数。Jacky 还没听。音量是假设。",
    "sfx_magnet_pull": "2026-11-25 新增（第八批）：吸零件，0.62 秒：一把零件越吸越密（倒放做的），第 0.42 秒啪地贴回身上。Jacky 还没听。音量是假设。",
    "sfx_heal_tick": "2026-11-25 新增（第八批）：回血，90 ms，两个变体（拇指琴、水滴），都落在 B5（988 Hz），已拉平响度，很轻。"
                     "会密集重复：间隔 60 ms 以上每声分得开。Jacky 还没听。音量是假设。",
    "sfx_shockwave_return": "2026-11-25 新增（第八批）：冲击波倒吸，0.7 秒：过热爆炸自己的原始文件倒放，越吸越响，「落到身上的闷响」在第 0.30 秒（对的是 MODS.rocket.recall.returnSec = 0.3；改了这个数告诉音频会话重切）。Jacky 还没听。音量是假设。",
    "sfx_gear_zero": "2026-11-25 新增（第八批）：挂零档，1.1 秒：哐地落进空挡（一上来就响），引擎音高一路掉一个八度多（自己做的滑音）。Jacky 还没听。音量是假设。",
    "sfx_zero_charge": "2026-11-25 新增（第八批）；2026-11-27 跟着代码改成正好 2 秒（MODS.zero.chargeSec）：音高和音量一路升（自己做的滑音，叠了引擎循环音升两个八度），停在最高最响处，不带发射。"
                       "提前松手的话代码要自己掐掉。Jacky 还没听。音量是假设。",
    "sfx_zero_shot": "2026-11-25 新增（第八批）：单发枪声，120 ms，三个变体，已拉平响度。每秒 8 发连放时每发之间落得下 50 dB 以上，分得开。Jacky 还没听。音量是假设。",
    "sfx_bullet_time_in": "2026-11-25 新增（第八批）：进子弹时间，0.98 秒：音高从约 590 Hz 一路掉到 290 Hz。Jacky 还没听。音量是假设。",
    "sfx_bullet_time_out": "2026-11-25 新增（第八批）：出子弹时间，0.51 秒：「进」的那条倒放加快，音高一路升回去，停在最响处。Jacky 还没听。音量是假设。",
    "sfx_dash_slash": "2026-11-25 新增（第八批）：升档冲刺斩，0.48 秒，两个变体，已拉平响度。Jacky 还没听。音量是假设。",
    "sfx_chain_slash": "2026-11-25 新增（第八批）：连锁斩的一跳，160 ms，三个变体，已拉平响度。间隔 100 ms 连放分得开，60 ms 会连成一片。Jacky 还没听。音量是假设。",
    "sfx_chain_finisher": "2026-11-25 新增（第八批）：连锁斩收尾，0.95 秒：先是钢的呼啸扫过来（0.12 秒，正好是卡帧的 7 帧），然后重的一下，带过热爆炸的低频。Jacky 还没听。音量是假设。",
    "sfx_map_hover": "2026-11-25 新增（第八批）：地图悬停，50 ms 的一声小「嗒」，比 sfx_ui_move 低、软。Jacky 还没听。音量是假设。",
    "sfx_map_select": "2026-11-25 新增（第八批）：地图选定，180 ms 的一声「咔哒」。Jacky 还没听。音量是假设。",
    "sfx_stage_clear": "2026-11-25 新增（第八批）：过关，2.06 秒，铜管上行的短句收在大和弦上，升了两个半音到 D 大调（和 music_victory 同调）。"
                       "音量按响度和音乐一样响。Jacky 还没听。音量是假设。",
    "amb_map": "2026-11-25 新增（第八批）：世界地图的循环氛围，12 秒无缝循环，单声道。三层拼的：远处的轰鸣（80–640 Hz）+ 放慢的引擎循环音 + 很轻的蒸汽。"
               "登记成循环音效（type sfx、loop true），用 AudioBus.setLoop('amb_map', true) 放，跟的是音效音量；"
               "要跟音乐音量的话告诉音频会话改登记。Jacky 还没听。音量是假设。",
    "sfx_fall_small": "2026-11-25 新增：小怪倒地，180 ms 的一声闷响带一点铁件，三个变体已拉平响度，起音都在 5 ms 以内。"
                      "垫在击杀声后面用：按声级比 sfx_kill_small 的平均低约 4 dB。Jacky 还没听。音量是假设，代码按只数另乘的倍率没算在内。",
    "sfx_fall_big": "2026-11-25 新增：大怪倒地，380 ms，重重砸地 + 铁壳哐的一声，两个变体已拉平响度。"
                    "按声级比 sfx_kill_big 的平均低约 4 dB。Jacky 还没听。音量是假设，代码按只数另乘的倍率没算在内。",
    "sfx_gauge_tick": "2026-11-25 新增：档位表后面的齿轮跳一格的嘎哒声，60 ms，四个变体是同一段棘轮素材里的四下，已拉平响度。"
                      "偏低、不亮（2 kHz 以上的能量不到 6%）。Jacky 还没听。音量是假设：按声级比 sfx_part 低约 5.6 dB，代码还会再乘 0.5 / 0.32。",
    "sfx_gauge_ignite": "2026-11-25 新增：升到 3 档时表顶的火点着的一小声「呼」，340 ms，低调。会和 sfx_upshift 叠在一起。Jacky 还没听。音量是假设。",
    "sfx_part": "2026-11-25 新增：捡到小零件，75 ms 的一声叮，三个变体都对到 G6（1568 Hz）并拉平了响度，"
                "代码逐个升调用。Jacky 还没听。音量是假设（比旧的 sfx_orb 轻约 2.5 dB）。",
    "sfx_part_big": "2026-11-25 新增：捡到大零件，240 ms 的哐叮，主音同样是 G6，下面多一层中低频。Jacky 还没听。音量是假设。",
    "sfx_prop_hit": "2026-11-25 新增：砍到没碎的物件，120 ms 的闷响；变体 1 是木头、变体 2 是铁皮。Jacky 还没听。音量是假设。",
    "sfx_crate_break": "2026-11-25 新增：木箱碎开，约 430 ms。Jacky 还没听。音量是假设。",
    "sfx_gearbox_break": "2026-11-25 新增：齿轮箱裂开，600 ms，壳子崩开 + 零件洒地。Jacky 还没听。音量是假设。",
    "sfx_barrel_explode": "2026-11-25 新增：油桶 / 铁罐爆炸，约 680 ms，脆的一声炸 + 铁皮桶身。比 sfx_overheat_boom 短得多、"
                          "低频少得多。Jacky 还没听。音量是假设。",
    "sfx_gauge_lock": "2026-11-25 新增：过热时档位表的卡扣扣死，190 ms 的咔哒（先一声轻的，60 ms 后一声重的）。Jacky 还没听。音量是假设。",
    "sfx_gauge_unlock": "2026-11-25 新增：冷却完卡扣弹开，150 ms，比扣死轻。Jacky 还没听。音量是假设。",
    "sfx_gear_clank": "2026-11-24 新增：地牢墙上巨大齿轮咬合的一声，环境音。两个变体已拉平响度。Jacky 还没听。"
                      "音量是假设值：贴脸时峰值和横扫挥砍相当、整体响度低约 6 dB；代码还会按距离乘 0.2–1。",
    "sfx_acid_sizzle": "2026-11-24 新增：骑士站在绿色腐蚀液里的循环音，1.8 秒无缝循环。Jacky 还没听。"
                       "音量是按响度算的假设值（在游戏里比 sfx_cooldown 低约 5 dB）。",
}


def load(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def loop_entry(mid: str, prefix: str, loop: dict, stems: bool, note: str) -> dict:
    e = {
        "id": mid, "type": "music",
        "files": [f"audio/music/{prefix}.ogg", f"audio/music/{prefix}.m4a"],
        "bpm": 140, "firstBeatMs": int(round(loop["beat"]["first_beat_ms"])),
        "loopStartMs": 0, "loopEndMs": int(round(loop["loop_ms"])),
        "bars": loop["bars"], "beatsPerBar": 4, "loopSamples": loop["loop_samples"], "sampleRate": 44100,
    }
    if stems:
        e["stems"] = {k: f"audio/music/{prefix}_{k}" for k in ("drums", "bass", "other")}
    e.update({"volume": 0.7, "status": "sample", "note": note})
    return e


def build() -> list:
    assets = []
    main = load(DATA1 / "loop.json")
    boss = load(DATA2 / "loop_boss.json")
    menu = load(DATA2 / "loop_menu.json")
    if main:
        assets.append(loop_entry("music_main", "main", main, True,
                                 "B 方向（电子摇滚 + 工业打击）。Jacky 2026-11-10 定为主战斗曲，循环接缝他听过、通过。"
                                 "整个文件就是 32 小节循环体；三条分轨和整曲等长、同增益，other = 整曲 − 鼓 − 贝斯。"))
    if boss:
        assets.append(loop_entry("music_boss", "boss", boss, True,
                                 "A 方向（交响摇滚 + 铜管），第一版，Jacky 还没听。结构和 music_main 完全一样：32 小节、同 BPM、三条分轨。"))
    # 第十一批：第一关 BOSS 污泥巨蛇的战斗曲，出了两版等 Jacky 挑。游戏开局会把清单里的音乐全部下载下来，
    # 两版都登记的话多下载约 7 MB，所以清单里只登记现在选中的那一版（SERPENT_PICK），另一版只在试听页里。
    # Jacky 挑了另一版：把 SERPENT_PICK 改成它、重跑 python b2_manifest.py --register（不花积分，文件都在 raw/audio/processed 里）。
    # 结构和 music_boss 一样：140 BPM、32 小节，走分层引擎。
    SERPENT = {
        "boss_serpent": "A「管道工业」：C 小调（带降 II 级），铁管 / 铁砧 / 大鼓的工业打击，嘶嘶的蛇形合成器旋律，低音铜管重音，水滴回声",
        "boss_serpent_b": "B「毒雾低吟」：E 弗里吉亚（和主战斗曲同一个主音、更暗），低音太鼓、低音弦乐跳弓、低音铜管、带滑音的蛇形合成器旋律",
    }
    L = load(DATA2 / f"loop_{SERPENT_PICK}.json")
    if L:
        e = loop_entry("music_boss_serpent", SERPENT_PICK, L, True,
                       f"2026-11-27 新增（第十一批）：第一关 BOSS 污泥巨蛇的战斗曲。现在登记的是 {SERPENT[SERPENT_PICK]}。"
                       "另一版在试听页里，Jacky 还没挑。结构和 music_boss 一样：140 BPM（半拍感，军鼓在第 3 拍）、32 小节 = 54.857 秒。"
                       "分轨只有鼓和其余：六轨分离把贝斯全分进了鼓里（贝斯那一轨比整曲低 40 dB 以上，等于没声音），所以清单里不列贝斯，"
                       "1 档 = 只有鼓（再加低通），过热锁档 = 只有鼓。Jacky 还没听。")
        if L["files"][f"{SERPENT_PICK}_bass"]["level_vs_mix_db"] < -30:
            e["stems"].pop("bass", None)
        lufs = L["files"][SERPENT_PICK]["loudness"]["lufs"]
        if lufs < -16.5:
            # 峰值太尖，对到 −16 LUFS 之前就顶到真峰值上限了：用清单音量补回来，和别的曲子一样响
            e["volume"] = round(0.7 * 10 ** ((-16.0 - lufs) / 20), 2)
            e["note"] += f"成品只到 {lufs} LUFS（峰值先顶到上限），清单音量从 0.7 提到 {e['volume']} 补齐。"
        assets.append(e)
    # 第十五批：第二关 BOSS MK II 的战斗曲，三段（跟着阶段换）。三段同速（140 BPM）、都走分层引擎。
    MK2 = {
        "boss_mk2": ("music_boss_mk2", "阶段一「行进」：F 小调，半拍感（军鼓在第 3 拍，像巨人一步一步踩），铜管 + 合成器主旋律、铁砧重音，32 小节 = 54.857 秒。"),
        "boss_mk2_p2": ("music_boss_mk2_p2", "阶段二「冲刺」：每拍大鼓、二四拍军鼓、八分踩镲，16 小节 = 27.429 秒。"),
        "boss_mk2_p3": ("music_boss_mk2_p3", "阶段三「过载」：大鼓和军鼓八分音符连打（双倍速感），16 小节 = 27.429 秒。"),
    }
    for pre, (mid, what) in MK2.items():
        L = load(DATA2 / f"loop_{pre}.json")
        if not L:
            continue
        e = loop_entry(mid, pre, L, True,
                       f"2026-11-28 新增（第十五批）：第二关 BOSS MK II 的战斗曲，{what}"
                       "三段是同一套乐器、同一个速度，换阶段时换下一段：music.stop(0.4) 再 music.start(下一段)，"
                       "就在爆腿 / 护甲碎完的爆炸那一刻换，爆炸盖住接缝。Jacky 还没听。")
        if L["files"][f"{pre}_bass"]["level_vs_mix_db"] < -30:
            e["stems"].pop("bass", None)
            e["note"] += "分轨只有鼓和其余（贝斯被分进了其余，贝斯那一轨等于没声音），1 档 = 只有鼓（再加低通）。"
        e["firstBeatMs"] = max(0, e["firstBeatMs"])  # 阶段三量出来 −1 ms：循环就从强拍起，是测量误差
        lufs = L["files"][pre]["loudness"]["lufs"]
        if lufs < -16.5:
            e["volume"] = round(0.7 * 10 ** ((-16.0 - lufs) / 20), 2)
            e["note"] += f"成品只到 {lufs} LUFS（峰值先顶到上限），清单音量从 0.7 提到 {e['volume']} 补齐。"
        assets.append(e)
    # 第十七批：第二关锻造室自己的战斗曲（Jacky 2026-11-30 三轮小样里挑的 E2）。结构和 music_main 一样，走分层引擎。
    L = load(DATA2 / "loop_forge.json")
    if L:
        e = loop_entry("music_forge", "forge", L, True,
                       "2026-11-30 新增（第十七批）：第二关锻造室的战斗曲。complextro / 电子浩室：轻的四拍底鼓 + 拍手，"
                       "会变声、切得很碎的合成器贝斯，带滑音的主奏，金属和铁砧的音色；低音在 F 上（MK II 是 F 小调）。"
                       "Jacky 在三轮小样里挑的 E2（原曲第 5–36 小节）。140 BPM、32 小节 = 54.857 秒，三条分轨都有声音"
                       "（贝斯那一轨比整曲低 6 dB、98% 在 250 Hz 以下，是第一首贝斯能分出来的 BOSS 以外的新曲子），"
                       "1 档 = 鼓 + 贝斯。接 MK II：照现在的代码 music.stop(0.4) 再 start('music_boss_mk2')。音量是假设（对齐别的曲子 −16 LUFS）。"
                       "起伏是用分轨排的（Jacky 2026-11-30「用分轨把起伏排出来」，烧进三条分轨里）：1–12 小节高潮；13–16 落下来"
                       "（底鼓拿掉、贝斯只留低的）；17–20 底鼓回来；21–24 三条一起高通扫上去、第 24 小节最后一拍全静；25–32 高潮。"
                       "高潮和别的曲子一样响，落下来那几段小 5–8 dB，所以整首平均是 −16.5 LUFS。")
        if L["files"]["forge_bass"]["level_vs_mix_db"] < -30:
            e["stems"].pop("bass", None)
        e["firstBeatMs"] = max(0, e["firstBeatMs"])  # 量出来 −1 ms：循环就从强拍起，是测量误差
        lufs = L["files"]["forge"]["loudness"]["lufs"]
        if lufs < -16.5:
            e["volume"] = round(0.7 * 10 ** ((-16.0 - lufs) / 20), 2)
        assets.append(e)
    village = load(DATA2 / "loop_village.json")
    if village:
        e = loop_entry("music_village", "village", village, False,
                       "2026-11-25 新增（第九批，村庄新手教学关）：村庄音乐，G 调（带 F 的混合利底亚调式，中世纪民谣常用；和主战斗曲的 E 小调只差一个音），"
                       "112 BPM、32 小节 = 68.57 秒无缝循环；鲁特琴、木笛、锡口笛、框鼓、手鼓、摇弦琴。没有分轨。"
                       "第一拍按生成时的小节网格写 0：节拍检测落在 262 ms（半拍），因为这首的重音在第 2、4 拍的反拍上（民谣的摇摆感）。"
                       "注意：走 MusicEngine 的话 1 档会被低通到 1.1 kHz、很闷；想要它一直清亮就用 playMusic。Jacky 还没听。音量是假设。")
        e["bpm"] = village["bpm"]
        e["firstBeatMs"] = 0
        assets.append(e)
    if menu:
        assets.append(loop_entry("music_menu", "menu", menu, False,
                                 "主菜单短循环，16 小节，第一版，Jacky 还没听。没有分轨。代码里还没有用到这个编号。"))
    for s in load(DATA2 / "stingers.json") or []:
        assets.append({"id": f"music_{s['name']}", "type": "music",
                       "files": [f"audio/music/{s['name']}.ogg", f"audio/music/{s['name']}.m4a"],
                       "durationMs": int(round(s["duration_s"] * 1000)), "loop": False,
                       "volume": 0.8, "status": "sample",
                       "note": "一次性的尾声，不循环（现在 AudioBus.playMusic 一律循环，接的时候要注意）。第一版，Jacky 还没听。"})

    groups: dict[str, list] = {}
    meta: dict[str, dict] = {}
    for s in load(DATA2 / "sfx.json") or []:
        if s.get("hold"):
            continue  # 备选：只在试听页里，不进游戏
        groups.setdefault(s["id"], []).append("audio/sfx/" + s["file"])
        meta.setdefault(s["id"], {"loop": s["loop"], "all_round1": True})
        meta[s["id"]]["all_round1"] &= s["round1"]
    for sid, variants in groups.items():
        e = {"id": sid, "type": "sfx", "variants": variants, "volume": D.SFX_VOLUME.get(sid, 0.6)}
        if meta[sid]["loop"]:
            e["loop"] = True
        e["status"] = "sample"
        e["note"] = NOTES.get(sid) or (("Jacky 听过并认可。" if meta[sid]["all_round1"] else "含第二批新出的变体，Jacky 还没听。") + "音量是假设。")
        assets.append(e)

    for v in load(DATA2 / "vo.json") or []:
        assets.append({"id": v["id"], "type": "voice",
                       "files": [f"audio/vo/{v['key']}.ogg", f"audio/vo/{v['key']}.m4a"],
                       "volume": 1.0, "status": "sample",
                       "note": f"{v['voice']}（{v['model']}），" + ("Jacky 听过并认可。" if v["round1"] else "第二批新出，内容用语音识别核对过，Jacky 还没听。")})
    return assets


def main() -> None:
    assets = build()
    doc = json.dumps({"version": 1, "assets": assets}, ensure_ascii=False, indent=2) + "\n"
    STAGED.write_text(doc, encoding="utf-8")
    missing = []
    used = set()
    for a in assets:
        paths = list(a.get("files") or [p + e for p in a.get("variants", []) for e in (".ogg", ".m4a")])
        for st in (a.get("stems") or {}).values():
            paths += [st + ".ogg", st + ".m4a"]
        for p in paths:
            used.add(p)
            if not (PUBLIC / p).exists():
                missing.append(p)
    # public/assets/audio 里没被清单用到的文件（第一批留下的）清掉，免得进仓库
    stale = [f for f in (PUBLIC / "audio").rglob("*") if f.is_file()
             and f.relative_to(PUBLIC).as_posix() not in used]
    for f in stale:
        f.unlink()
    files = [f for f in (PUBLIC / "audio").rglob("*") if f.is_file()]
    print("备好的清单：", STAGED, "共", len(assets), "条；缺文件：", missing or "无",
          "；清掉没用到的旧文件", [f.name for f in stale] or "无")
    print("public/assets/audio：", len(files), "个文件", round(sum(f.stat().st_size for f in files) / 1e6, 1), "MB")
    if "--register" in sys.argv:
        (PUBLIC / "manifest.audio.json").write_text(doc, encoding="utf-8")
        print("已登记进 public/assets/manifest.audio.json")
    else:
        print("没有改 public/assets/manifest.audio.json（游戏仍然静音）。要登记：python b2_manifest.py --register")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
