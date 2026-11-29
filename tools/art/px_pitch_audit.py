"""俯角普查：把游戏里的怪和物件一个个和骑士同框（同一块地、同样放大），看是不是和骑士同一个俯角
（2026-11-28 Jacky 定：地板 90°、角色约 45°；「按理来说你都不应该让我提醒」→ 自己全量查一遍）。

    python tools/art/px_pitch_audit.py            # → review/美术样张/俯角普查/俯角普查_汇总.png

怎么判（锻造室会话的经验笔记第一节）：看得到顶面吗（头顶、肩顶、桶盖、台面）？远侧的手脚 / 轮子是不是画得更高？
两只脚踩在一条线上、只看得到正侧面 = 平视。结论写在 VERDICT 里（对 / 平视 / 存疑 + 一句理由），是我逐张看图判的，不是算出来的。
只读本地文件，不联网，不花生成次数。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_kit as K  # noqa: E402

ROOT = K.ROOT
ASSETS = K.ASSETS
OUT = ROOT / 'review' / '美术样张' / '俯角普查'

GROUPS = [
    ('标杆（已经按骑士俯角重画过的）', (84, 79, 70), ['enemy_goblin_wild', 'enemy_goblin_wild_armed', 'enemy_rivet_goblin', 'enemy_welder']),
    ('第一关的怪', (84, 79, 70), ['enemy_cog_rat', 'enemy_steel_bat', 'enemy_iron_boar', 'enemy_mortar_beetle', 'enemy_cog_rat_elite', 'enemy_steel_bat_elite',
                               'enemy_iron_boar_elite', 'enemy_mortar_beetle_elite', 'serpent_head', 'serpent_seg', 'serpent_tail']),
    ('第一关的物件（含这次新做的小动件）', (84, 79, 70), ['prop_px_crate', 'prop_px_barrel', 'prop_px_gearbox', 'prop_px_boiler', 'dungeon_px_brazier', 'dungeon_px_candles',
                                                 'dungeon_px_torch']),
    ('第二关的怪', (74, 79, 96), ['enemy_cog_roller', 'enemy_hook_drone', 'enemy_ram_cart', 'enemy_slag_mortar', 'enemy_boiler_bomb', 'enemy_cog_roller_elite',
                               'enemy_hook_drone_elite', 'enemy_ram_cart_elite', 'enemy_boiler_bomb_elite', 'mk2_walker', 'mk2_cockpit', 'mk2_core']),
    ('第二关的机器和物件', (74, 79, 96), ['forge_px_mach_tower', 'forge_px_mach_rack', 'forge_px_mach_press', 'forge_px_mach_crucible', 'forge_px_mach_pump', 'forge_px_pillar',
                                     'forge_px_furnace', 'forge_px_hammer', 'forge_px_anvil', 'forge_px_lever', 'forge_px_roller_v', 'forge_px_roller_h', 'forge_px_vent',
                                     'forge_px_wall']),
    ('村庄（教学关）', (196, 150, 90), ['enemy_px_dummy', 'village_px_well', 'village_px_bench', 'village_px_barrel', 'village_px_haybale', 'village_px_firewood',
                                    'village_px_target', 'village_px_swordrack', 'village_px_workbench', 'village_px_rock_big', 'village_px_cottage_a', 'village_px_cottage_b',
                                    'village_px_cottage_c', 'village_px_windmill']),
]

# 逐张看图判的：编号 → (结论, 一句理由)。结论：'对' | '平视' | '存疑'。没写的在图上标「没判」
VERDICT = {
    # 标杆
    'enemy_goblin_wild': ('对', '11-29 按骑士俯角重画过'), 'enemy_goblin_wild_armed': ('对', '11-29 重画过'), 'enemy_rivet_goblin': ('对', '11-29 重画过'),
    'enemy_welder': ('对', '11-29 重画过；看得到头顶和背上的罐子顶'),
    # 第一关的怪
    'enemy_cog_rat': ('对', '看得到背和背上的齿轮'), 'enemy_steel_bat': ('对', '从上往下看的展翅'), 'enemy_iron_boar': ('对', '看得到鬃毛和背'),
    'enemy_mortar_beetle': ('对', '看得到甲壳顶和炮管顶面'), 'enemy_cog_rat_elite': ('对', '同普通版'), 'enemy_steel_bat_elite': ('对', '同普通版'),
    'enemy_iron_boar_elite': ('对', '同普通版'), 'enemy_mortar_beetle_elite': ('对', '同普通版'), 'serpent_head': ('对', '看得到头骨顶面'),
    'serpent_seg': ('对', '铁箍是往下弯的弧，看得到顶'), 'serpent_tail': ('对', '同身体节'),
    # 第一关的物件
    'prop_px_crate': ('对', '看得到箱盖'), 'prop_px_barrel': ('对', '看得到桶盖'), 'prop_px_gearbox': ('对', '看得到顶面'), 'prop_px_boiler': ('对', '看得到圆顶和盖子'),
    'dungeon_px_brazier': ('对', '这次新做的；看得到盆口和炭'), 'dungeon_px_candles': ('对', '这次新做的；底下那摊蜡是椭圆'),
    'dungeon_px_torch': ('存疑', '这次新做的；细杆子，底座画成了侧面的梯形，看不出俯角'),
    # 第二关的怪
    'enemy_cog_roller': ('平视', '正侧面的圆轮，看不到轮缘的顶面'), 'enemy_cog_roller_elite': ('存疑', '看得到轮缘，但那是左右转了个角度，不是从上往下看'),
    'enemy_hook_drone': ('存疑', '会飞的；螺旋桨画成一条横线（从上看该是个椭圆）'), 'enemy_hook_drone_elite': ('存疑', '同普通版'),
    'enemy_ram_cart': ('对', '看得到车顶和撞锤顶面。另：车头还带黄黑警示条'), 'enemy_ram_cart_elite': ('对', '同普通版。另：车头还带黄黑警示条'),
    'enemy_slag_mortar': ('对', '看得到炮管顶面和履带顶'), 'enemy_boiler_bomb': ('存疑', '球形身子看不出俯角；两只脚踩在一条线上'),
    'enemy_boiler_bomb_elite': ('存疑', '同普通版'),
    'mk2_walker': ('存疑', '基本是正面站姿：两只脚几乎在一条线上，肩顶和头顶露得很少。另：腰上还带黄黑警示条'),
    'mk2_cockpit': ('对', '看得到舱顶，远处的腿画得更高'), 'mk2_core': ('存疑', '一个正对着镜头的圆盘，没有顶面'),
    # 第二关的机器和物件
    'forge_px_mach_tower': ('对', '11-29 重画过：看得到塔顶盖，铜箍是往下弯的弧'), 'forge_px_mach_rack': ('对', '11-29 重画过：每层搁板的上面都看得到'),
    'forge_px_mach_press': ('对', '11-29 重画过（Jacky 选的甲）：看得到顶梁和底座的上面'), 'forge_px_mach_crucible': ('对', '11-29 重画过：看得到横梁顶、坩埚口和模子里的铁水'),
    'forge_px_mach_pump': ('对', '11-29 重画过：两层桶顶都是完整的椭圆'), 'forge_px_pillar': ('对', '正面机位铁柱：看得到柱顶（Jacky 选过的）'),
    'forge_px_furnace': ('平视', '嵌在墙里的炉口，跟墙面一样是正面'), 'forge_px_hammer': ('存疑', '基本是正面，只露一点顶。另：还带黄黑警示条'),
    'forge_px_anvil': ('对', '贴地的铁板，按地板 90° 画的。另：四边还带黄黑警示条'), 'forge_px_lever': ('对', '底座看得到顶面'),
    'forge_px_roller_v': ('对', '贴地的滚筒，从正上方看'), 'forge_px_roller_h': ('对', '贴地的滚筒，从正上方看'), 'forge_px_vent': ('对', '一圈圈都是椭圆，看得到上面'),
    'forge_px_wall': ('平视', '墙面：正面立面，没有墙顶（Jacky 点过名）'),
    # 村庄
    'enemy_px_dummy': ('存疑', '正面立着的假人，头顶和肩顶看不出；只有脚座是椭圆'), 'village_px_well': ('对', '看得到井口里的水和桶'), 'village_px_bench': ('对', '看得到凳面'),
    'village_px_barrel': ('对', '看得到桶里的水'), 'village_px_haybale': ('对', '看得到顶面'), 'village_px_firewood': ('对', '看得到柴堆顶和木墩顶'),
    'village_px_target': ('存疑', '靶面是个正圆（斜着看该是扁的），像正面立面'), 'village_px_swordrack': ('对', '看得到横梁顶和进深'),
    'village_px_workbench': ('对', '看得到台面'), 'village_px_rock_big': ('对', ''), 'village_px_cottage_a': ('对', '屋顶占大半，正面墙矮'),
    'village_px_cottage_b': ('对', '同上'), 'village_px_cottage_c': ('对', '同上'), 'village_px_windmill': ('对', '看得到锥顶的上面；塔身偏正面'),
}
NAMES = {
    'enemy_goblin_wild': '野哥布林', 'enemy_goblin_wild_armed': '持械哥布林', 'enemy_rivet_goblin': '铆钉哥布林', 'enemy_welder': '焊工',
    'enemy_cog_rat': '齿轮鼠', 'enemy_steel_bat': '钢蝠', 'enemy_iron_boar': '铁野猪', 'enemy_mortar_beetle': '迫击炮甲虫', 'enemy_cog_rat_elite': '精英齿轮鼠',
    'enemy_steel_bat_elite': '精英钢蝠', 'enemy_iron_boar_elite': '精英铁野猪', 'enemy_mortar_beetle_elite': '精英甲虫', 'serpent_head': '巨蛇 头',
    'serpent_seg': '巨蛇 身体节', 'serpent_tail': '巨蛇 尾', 'prop_px_crate': '箱子', 'prop_px_barrel': '油桶', 'prop_px_gearbox': '齿轮箱', 'prop_px_boiler': '锅炉罐',
    'dungeon_px_brazier': '火盆（新）', 'dungeon_px_candles': '蜡烛（新）', 'dungeon_px_torch': '落地火把（新）', 'enemy_cog_roller': '滚轮', 'enemy_hook_drone': '钩爪无人机',
    'enemy_ram_cart': '冲车', 'enemy_slag_mortar': '炉渣炮', 'enemy_boiler_bomb': '锅炉炸弹', 'enemy_cog_roller_elite': '精英滚轮', 'enemy_hook_drone_elite': '精英无人机',
    'enemy_ram_cart_elite': '精英冲车', 'enemy_boiler_bomb_elite': '精英锅炉炸弹', 'mk2_walker': 'MK II 步行机', 'mk2_cockpit': 'MK II 驾驶舱', 'mk2_core': 'MK II 炉心',
    'forge_px_mach_tower': '墙后 锅炉塔', 'forge_px_mach_rack': '墙后 货架', 'forge_px_mach_press': '墙后 冲压机', 'forge_px_mach_crucible': '墙后 坩埚', 'forge_px_mach_pump': '墙后 泵',
    'forge_px_pillar': '铁柱', 'forge_px_furnace': '炉口', 'forge_px_hammer': '落锤', 'forge_px_anvil': '砧板', 'forge_px_lever': '拉杆', 'forge_px_roller_v': '竖滚筒',
    'forge_px_roller_h': '横滚筒', 'forge_px_vent': '蒸汽阀', 'forge_px_wall': '墙面', 'enemy_px_dummy': '木头人', 'village_px_well': '水井', 'village_px_bench': '长凳',
    'village_px_barrel': '水桶', 'village_px_haybale': '草垛', 'village_px_firewood': '柴堆', 'village_px_target': '箭靶', 'village_px_swordrack': '剑架',
    'village_px_workbench': '工作台', 'village_px_rock_big': '大石头', 'village_px_cottage_a': '农舍 A', 'village_px_cottage_b': '农舍 B', 'village_px_cottage_c': '农舍 C',
    'village_px_windmill': '风车塔',
}

BG, INK, DIM, GOLD = (24, 22, 28), (240, 232, 214), (150, 146, 140), (255, 200, 61)
TAG = {'对': (96, 190, 110), '平视': (232, 86, 74), '存疑': (236, 190, 70), '没判': (130, 130, 130)}


def font(size, bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc', size)


def frame0(M, eid):
    e = M[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    im = im.crop((0, 0, e.get('frameWidth', im.width), e.get('frameHeight', im.height)))
    return im.crop(im.getbbox())


def cell(M, eid, knight, bg):
    """一格：左边骑士、右边这件东西，脚底对齐，同样放大（小的 3 倍、大的 2 倍、特别大的 1 倍）。"""
    im = frame0(M, eid)
    z = 3 if max(im.size) <= 100 else 2 if max(im.size) <= 190 else 1
    k = knight.resize((knight.width * z, knight.height * z), Image.NEAREST)
    t = im.resize((im.width * z, im.height * z), Image.NEAREST)
    w, h = k.width + t.width + 36, max(k.height, t.height) + 24
    c = Image.new('RGBA', (w, h), bg + (255,))
    c.alpha_composite(k, (12, h - 12 - k.height))
    c.alpha_composite(t, (k.width + 24, h - 12 - t.height))
    return c.convert('RGB'), z, im.size


def build(only=None):
    M = K.manifest()
    knight = frame0(M, 'knight_px_glide_east')
    W = 2644
    F_T, F_H, F_L, F_S = font(64, True), font(42, True), font(28, True), font(24)
    items = []          # ('t', x, y, s, f, fill) | ('i', x, y, im) | ('r', box, fill)
    y = 28
    items.append(('t', 28, y, '俯角普查：游戏里的怪和物件，逐个和骑士同框', F_T, INK))
    y += 84
    cnt = {k: 0 for k in TAG}
    for g in GROUPS:
        for eid in g[2]:
            cnt[VERDICT.get(eid, ('没判',))[0]] += 1
    items.append(('t', 28, y, '美术会话 · 2026-11-29 · 标准：地板 90° 俯视、角色约 45°（和骑士一样看得到头顶、肩顶、桶盖）。每格左边是骑士，右边是要查的东西，同样放大、脚底对齐。'
                  , F_S, DIM))
    y += 40
    items.append(('t', 28, y, f'结论（我逐张看图判的，不是算的）：对 {cnt["对"]}　平视 {cnt["平视"]}　存疑 {cnt["存疑"]}' + (f'　没判 {cnt["没判"]}' if cnt['没判'] else ''), F_L, GOLD))
    y += 52
    allids = [e for g in GROUPS for e in g[2]]
    for v, lead in (('平视', '平视'), ('存疑', '存疑')):
        names = '、'.join(NAMES.get(e, e) for e in allids if VERDICT.get(e, ('',))[0] == v)
        items.append(('r', (28, y + 4, 28 + 96, y + 40), TAG[v]))
        items.append(('t', 36, y + 4, lead, F_S, (20, 18, 16)))
        items.append(('t', 136, y + 4, names, F_S, INK))
        y += 44
    stripes = '、'.join(NAMES.get(e, e) for e in allids if '警示条' in VERDICT.get(e, ('', ''))[1])
    items.append(('t', 28, y + 4, f'另外发现还带黄黑警示条的（11-28 定的规矩是不放）：{stripes}', F_S, INK))
    y += 60
    for gi, (title, bg, ids) in enumerate(GROUPS):
        if only is not None and gi != only:
            continue
        items.append(('t', 28, y, f'{"①②③④⑤⑥"[gi]} {title}', F_H, GOLD))
        y += 64
        x, rowh = 28, 0
        for eid in ids:
            if eid not in M:
                continue
            c, z, size = cell(M, eid, knight, bg)
            v, why = VERDICT.get(eid, ('没判', ''))
            cw = max(c.width, 340)
            if x + cw > W - 28:
                x, y, rowh = 28, y + rowh + 20, 0
            items.append(('r', (x, y, x + cw, y + 40), TAG[v]))
            items.append(('t', x + 8, y + 2, v, F_L, (20, 18, 16)))
            items.append(('t', x + 8 + F_L.getlength(v) + 14, y + 2, NAMES.get(eid, eid), F_L, (20, 18, 16)))
            items.append(('i', x, y + 40, c))
            hh = 40 + c.height
            if why:
                # 理由折行
                toks, cur = [], ''                       # 英文单词、数字不从中间断开
                for ch in why:
                    if ch.isascii() and (ch.isalnum() or ch in '°-'):
                        cur += ch
                    else:
                        if cur:
                            toks.append(cur)
                            cur = ''
                        toks.append(ch)
                if cur:
                    toks.append(cur)
                line, lines = '', []
                for tk in toks:
                    if line and F_S.getlength(line + tk) > cw - 8:
                        lines.append(line)
                        line = ''
                    line += tk
                lines.append(line)
                for li, ln in enumerate(lines):
                    items.append(('t', x + 4, y + hh + 4 + li * 30, ln, F_S, INK))
                hh += 8 + len(lines) * 30
            items.append(('t', x + 4, y + hh + 2, f'{eid}  {size[0]}×{size[1]}  ×{z}', font(18), DIM))
            hh += 28
            rowh = max(rowh, hh)
            x += cw + 20
        y += rowh + 36
    if only is None:
        # 游戏里实拍：第二关西墙外的泵和冲压机（正面立面）挨着正俯视的地板
        import px_scene_summary as SUM
        shot = Image.open(ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'world_forge_northwall2.png').convert('RGB')
        boxes = [(8, 60, 172, 336), (8, 548, 172, 716), (1016, 110, 1120, 200)]
        items.append(('t', 28, y, '⑦ 游戏里实拍（第二关西北角，没画界面；墙后机器重画之前截的）：黄框放大 2 倍', F_H, GOLD))
        y += 64
        items.append(('i', 28, y, SUM.boxed(shot, boxes, 'ABC')))
        x = 28 + 1280 + 28
        for b, lab in zip(boxes, ('A 墙后的泵', 'B 冲压机', 'C 滚轮')):
            zi = SUM.zoom(shot, b, 2, lab)
            if x + zi.width > W - 28:
                break
            items.append(('i', x, y, zi))
            x += zi.width + 16
        y += 720 + 16
        for t in ('A、B：这是重画之前的泵和冲压机——地板是从正上方看的，它们却是从正前方看的立面图（现在已经重画，见 墙后机器_重画_汇总.png）。C：滚轮是正侧面的圆，还没重画。',
                  '同一张图里还能看到这次新加的锻造室地面零碎（铁锭、钳子、渣堆），它们的俯角是对的。'):
            items.append(('t', 28, y, t, F_S, INK))
            y += 36
        y += 20
    im = Image.new('RGB', (W, y + 20), BG)
    d = ImageDraw.Draw(im)
    for it in items:
        if it[0] == 't':
            d.text((it[1], it[2]), it[3], font=it[4], fill=it[5])
        elif it[0] == 'i':
            im.paste(it[3], (it[1], it[2]))
        else:
            d.rectangle(it[1], fill=it[2])
    return im


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    OUT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 2 and sys.argv[1] == 'group':            # 只出一组（自己逐组看图用）
        im = build(int(sys.argv[2]))
        im.save(sys.argv[3])
        print(im.size)
    else:
        im = build()
        im.save(OUT / '俯角普查_汇总.png', optimize=True)
        print('→', (OUT / '俯角普查_汇总.png').relative_to(ROOT), im.size)
