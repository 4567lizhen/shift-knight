"""关卡「成套」场景件（2026-11-29 Jacky：小摆件库、接缝件、小灯、逐帧小动件都要做，「把所有的素材按照一套成套的出」）。

一关一套（KITS），一套分几类（cats），一类一次 generate-image-v2：同一张风格参考、同一份色板、同一句视角和描边要求，
32 像素以内一次回 64 张候选，从里面挑过质检的。这样同一套的东西是同一批出来的，画风对得上，也省次数。

    python tools/art/px_kit.py gen <套> <类> [种子]      # 出一批候选 → raw/art/pixellab/production/kit/<套>/<类>_<种子>/
    python tools/art/px_kit.py check <候选目录>           # 每张过一遍抠图 + 质检，出一张标了过 / 不过的总表 _qc.png
    python tools/art/px_kit.py list                       # 列出各套各类

约定：
- 有体积的件（碎石堆、骨头、废铁、蘑菇）：斜俯视（和箱子、油桶同一个俯角），外圈 1 格纯黑描边，过 sprite_qc。
- 平贴的件（污渍、苔藓斑）：正俯视，不描边（同尖塔贴地零碎的先例），质检只查散点和半透明。
- 颜色压在色板的暗半段：这些是地面的一部分，不能比怪、掉落物亮；不出齿轮、螺母、螺栓的形状（会被当成能捡的零件）。
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
RAW = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'kit'

B = PAL.SPEC['base']
VIEW = 'seen from a 3/4 top-down view like a top-down RPG prop, '
TAIL = ', small simple chunky shape, dull dark colors, 1-pixel black outline, no shadow, no floor'
FLAT = 'seen straight from above, completely flat on the ground, '

KITS = {
    'dungeon': {
        'style': 'prop_px_crate',
        # 墨 + 石 + 铁 + 锈 + 苔 + 皮革暗端 + 骨白；没有黄铜亮端、没有毒绿（毒绿只给毒液和怪）
        'palette': ['#000000'] + B['ink'] + B['stone'] + B['iron'][:5] + B['rust'][:3] + B['moss'] + B['leather'][:2] + ['#cfc5aa', '#e9e2d4'],
        'cats': {
            'rubble': dict(size=(32, 32), outline=True, desc='a small low pile of broken grey stone rubble and cobblestone fragments lying on a dungeon floor, ' + VIEW + 'a few big chunks and some small ones' + TAIL),
            'bones': dict(size=(32, 32), outline=True, desc='old yellowed bones scattered flat on a dungeon floor, ' + VIEW + 'a human skull, a few ribs and one or two long bones lying loosely side by side, low and spread out, not a heap' + TAIL),
            'scrap': dict(size=(32, 32), outline=True, desc='rusty medieval iron junk lying flat on a dungeon floor, ' + VIEW + 'a broken iron shackle with a short chain, or a bent iron bar, or a snapped sword blade, or a few rotten wooden planks, dark rust brown and dark grey, low and flat' + TAIL),
            'fungus': dict(size=(32, 32), outline=True, desc='a small clump of pale dungeon toadstool mushrooms and a tuft of dark weeds growing from a crack in the floor, ' + VIEW + 'three to five little mushrooms with round caps, low' + TAIL),
            'debris_s': dict(size=(16, 16), outline=True, desc='one tiny piece of debris on a dungeon floor, ' + VIEW + 'a single small broken stone, or a single small bone, or a small splinter of rotten wood, or a few pebbles' + TAIL),
        },
    },
    'forge': {
        'style': 'forge_px_anvil',
        # 墨 + 冷钢 + 铁 + 锈暗端 + 炭火的琥珀（只给烧红的渣和铁）
        'palette': ['#000000'] + B['ink'] + PAL.SPEC['enemy']['cold_steel'] + B['iron'] + B['rust'][:3] + ['#7d3f28', '#b8642c', '#e09a3e', '#f0c060'],
        'cats': {
            'slag': dict(size=(32, 32), outline=True, desc='a small low heap of black coal lumps and dark grey slag clinker lying on a steel factory floor, ' + VIEW + 'a few of the lumps have dull orange glowing cracks, low and spread out' + TAIL),
            'ironware': dict(size=(32, 32), outline=True, desc="a medieval blacksmith's leftovers lying flat on a steel floor, " + VIEW + 'a short stack of rough iron ingots, or a coil of heavy iron chain, or a pair of blacksmith tongs, or a forging hammer, or a bent offcut of iron plate, or a dented iron bucket, dark iron and cold grey steel, low' + TAIL),
            'bits': dict(size=(16, 16), outline=True, desc='one tiny piece of debris on a steel forge floor, ' + VIEW + 'a single lump of black coal, or a small blob of cooled grey slag, or a small bent iron strip, or a little pile of grey ash' + TAIL),
        },
    },
}


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def unb64(img):
    b = img.get('base64') if isinstance(img, dict) else img
    return Image.open(io.BytesIO(base64.b64decode(b))).convert('RGBA')


def manifest():
    return {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}


def style_image(eid):
    e = manifest()[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    return im.crop((0, 0, e.get('frameWidth', im.width), e.get('frameHeight', im.height)))


def contact(folder, z=4, cols=8, marks=None, name='_contact.png'):
    fs = sorted(Path(folder).glob('[0-9][0-9].png'))
    ims = [Image.open(f).convert('RGBA') for f in fs]
    w, h = max(i.width for i in ims), max(i.height for i in ims)
    cw, ch = w * z + 8, h * z + 22
    sheet = Image.new('RGBA', (cw * cols, ch * (-(-len(ims) // cols))), (70, 66, 60, 255))
    d = ImageDraw.Draw(sheet)
    for i, im in enumerate(ims):
        x, y = (i % cols) * cw, (i // cols) * ch
        sheet.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x + 4, y + 4))
        ok = None if marks is None else marks[i]
        d.text((x + 4, y + h * z + 6), f'{i:02d}' + ('' if ok is None else (' ok' if ok is True else ' ' + str(ok))),
               fill=(255, 225, 150) if ok in (None, True) else (255, 110, 100))
    sheet.save(Path(folder) / name)

# 第二关自己的可打碎摆件（2026-11-29 Jacky：「把第二关的这些油桶啊、箱子……换个样子，就是像一模一样特效，但是换一个样子」；方案他回「可以，出图」）：
# 木箱 → 独轮小推车（装生铁锭），油桶 → 三条腿的小坩埚（一层铁水），齿轮箱 → 铸模砂箱，小锅炉罐 → 横躺的压力罐。
# 大小照第一关那几件（32 格以内），风格图用它替换的那一件（俯角、画法、描边照抄），碎裂动画照 px_breakables.py 的做法从新图切碎片
_FP_TAIL = ', small simple chunky shape, 1-pixel black outline, no shadow, no floor'
KITS['forge_props'] = {
    'style': 'prop_px_crate',
    'palette': ['#000000'] + B['ink'] + PAL.SPEC['enemy']['cold_steel'] + B['iron'] + B['rust'][:4] + B['leather'][:3] + B['brass'] if 'brass' in B else
               ['#000000'] + B['ink'] + PAL.SPEC['enemy']['cold_steel'] + B['iron'] + B['rust'][:4] + B['leather'][:3],
    'cats': {
        'cart': dict(size=(32, 32), outline=True, style='prop_px_crate',
                     desc='a small medieval one-wheeled iron handcart (a wheelbarrow) standing on a steel forge floor, ' + VIEW
                          + 'one small iron-rimmed wheel at the front, two short wooden handles at the back, an open riveted iron tub loaded with '
                            'a few rough dark iron ingots stacked inside, dark iron, a little rust and worn wood' + _FP_TAIL),
        'crucible': dict(size=(32, 32), outline=True, style='prop_px_barrel',
                         desc='a small medieval cast-iron crucible pot standing on three short legs on a steel forge floor, ' + VIEW
                              + 'a round thick dark iron pot with two lifting lugs on its rim, its open top shows a layer of glowing orange molten iron '
                                'inside, sooty dark iron body' + _FP_TAIL,
                         palette_extra=['#5e200c', '#be481a', '#f8882c', '#ffd878']),
        'flask': dict(size=(32, 32), outline=True, style='prop_px_gearbox',
                      # 9961 出来全是深色铁箱子，和「箱子就不要是箱子」冲突 → 9962 起：浅灰砂面 + 浇口里一点铁水 + 两侧大铁夹子，不像箱子
                      desc='a medieval sand casting mould on a steel forge floor, ' + VIEW
                           + 'two thin iron frames stacked on top of each other with a visible gap line between them, held together by two big '
                             'iron C-clamps on the sides, its flat open top is pale grey packed casting sand with one round pouring hole that has a '
                             'little glowing orange molten iron in it, low and wide' + _FP_TAIL,
                      palette_extra=['#8a857c', '#a9a49b', '#c9c4ba', '#be481a', '#f8882c', '#ffd878']),
        'tank': dict(size=(32, 32), outline=True, style='prop_px_boiler',
                     desc='a small riveted iron pressure tank lying on its side on a low iron cradle stand on a steel forge floor, ' + VIEW
                          + 'a horizontal round-ended iron cylinder with rows of rivets, a small round brass pressure gauge on its side and a '
                            'small brass valve wheel on top, dark iron with a few brass parts' + _FP_TAIL),
    },
}



def gen(kit, cat, seed='1'):
    K = KITS[kit]
    C = K['cats'][cat]
    w, h = C['size']
    st = style_image(C.get('style', K['style']))
    body = {'description': C['desc'], 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': bool(C['outline']), 'detail': False, 'shading': True},
            'target_palette': {'colors': list(dict.fromkeys(C.get('palette', K['palette']) + C.get('palette_extra', []))), 'name': 'Shift Knight ' + kit}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    j = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    res = j.get('last_response') or {}
    out = RAW / kit / f'{cat}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    imgs = res.get('images') or []
    for i, img in enumerate(imgs):
        unb64(img).save(out / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'kit': kit, 'cat': cat, 'seed': int(seed), 'size': [w, h], 'job': jid}, {'cost': cost, 'images': len(imgs)}, f'套件 {kit}/{cat}')
    if imgs:
        contact(out)
    print(len(imgs), '张候选 →', out.relative_to(ROOT), '花了', cost, '次', flush=True)


def cut(path, outline=True):
    """候选 → 透明度一刀切、去掉 ≤3 格的散点、裁到外框；有体积的件外圈改纯黑。"""
    import px_spire_export as X
    import px_village as V
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    lab, k = V._label8(a[..., 3] > 0)
    for i in range(1, k + 1):
        if (lab == i).sum() <= 3:
            a[lab == i] = 0
    if not (a[..., 3] > 0).any():
        return None
    a = X.crop(a)
    return X.black_edge(a) if outline else a


def check(folder, outline='1'):
    import px_spire_export as X
    fs = sorted(Path(folder).glob('[0-9][0-9].png'))
    marks = []
    for f in fs:
        a = cut(f, outline == '1')
        if a is None:
            marks.append('空')
            continue
        r = X.qc(a)
        bad = [k for k in ('small_holes', 'strays', 'parts', 'no_outline', 'cuts') if r[k]] if outline == '1' else [k for k in ('strays',) if r[k]]
        marks.append(True if not bad else ','.join(b[:4] for b in bad))
    contact(folder, marks=marks, name='_qc.png')
    ok = [i for i, m in enumerate(marks) if m is True]
    print(len(ok), '/', len(fs), '过质检：', ' '.join(f'{i:02d}' for i in ok))


# ───────────────────────── 挑件 → 一件件的小图 + 清单 ─────────────────────────
# 每条：候选目录 → {类: [候选号]}；类名以 + 结尾 = 这张候选是一把散件（骨头），按连通块拆开，一块算一件
PICKS = {
    'dungeon': {
        'rubble_11': {'rubble_low': [17, 18, 30, 40, 44, 21, 22, 41], 'rubble_heap': [0, 3, 4, 5, 8, 16, 19, 20, 26, 28, 46, 47, 55, 39],
                      'rubble_moss': [56, 57, 59]},
        'bones_12': {'bone+': [0, 1, 2, 3, 4, 6, 8, 9, 12, 13, 14, 15, 16, 18, 19, 21, 22, 24, 25, 27, 28, 31, 32, 37, 40, 41, 42, 43, 44, 46, 48, 49, 52, 53, 56, 57, 59, 62]},
        'scrap_13': {'scrap': [0, 1, 8, 11, 26, 4, 13, 15, 60, 35, 42, 32, 34, 33], 'scrap+': [18, 5, 21, 22, 14, 7]},
        'fungus_14': {'fungus': [0, 4, 12, 17, 18, 23, 36, 39, 41, 43, 50, 52, 60, 1, 3, 6, 10, 14, 29, 30, 33, 35, 37, 51, 55, 59], 'weed': [5, 42, 56]},
        'debris_s_15': {'bit_stone': [0, 1, 3, 4, 5, 16, 32, 33, 34, 35, 37, 40, 44, 45, 56, 63], 'bit_bone': [9, 17, 18, 19, 41, 50, 52, 47, 43, 46, 10, 11, 28],
                        'bit_wood': [21, 36, 38, 12, 25, 30, 31, 60, 62], 'bit_misc': [13, 49, 57, 14, 15, 55, 48, 61, 53, 54]},
    },
}
PICKS['forge'] = {
    'slag_21': {'slag+': [4, 8, 9, 10, 14, 15, 20, 21, 23, 24, 25, 26, 27, 28, 32, 34, 36, 39, 44, 47, 50, 52, 12, 19, 22, 33, 56, 57, 58, 59, 60, 63]},
    'ironware_22': {'ingot': [0, 1, 2, 3, 4, 5, 6, 7], 'tool': [16, 18, 23, 24, 25, 26, 27, 29, 30, 31], 'plate': [32, 33, 34, 35, 36, 37, 53, 51],
                    'plate+': [38, 54, 55, 48], 'coal+': [56, 57, 58, 59, 62], 'ore': [60, 61]},
    'bits_23': {'bit_coal': [0, 1, 8, 9, 16, 17, 24, 25, 32, 33, 40, 41, 48, 56], 'bit_slag': [2, 3, 10, 11, 18, 19, 26, 27, 34, 35, 42, 43, 50, 51, 58, 59],
                'bit_iron': [5, 20, 21, 28, 29, 44, 45], 'bit_ash': [6, 22, 23, 38, 39, 46, 47, 54, 55, 62, 63]},
}
# 看过总表以后去掉的件（编号 = 目录_候选号[拆出来的第几块]）
DROP = {'dungeon': {'scrap_13_07b', 'scrap_13_07c', 'scrap_13_05b', 'scrap_13_11', 'scrap_13_33', 'debris_s_15_54', 'debris_s_15_61',
                    'bones_12_04a', 'bones_12_27a', 'bones_12_44a'},
        'forge': set()}        # 交叉的两根骨头：摆在地上像海盗旗，太刻意
SPLIT_MIN = 12       # 拆散件时，小于这么多格的碎块不要


def pieces(kit):
    """按 PICKS 把候选切成一件件：整件的过全套质检；散件按连通块拆，每块单独描黑边、过质检。返回 [(编号, 类, 图)]。"""
    import px_spire_export as X
    import px_village as V
    out, bad = [], []
    for folder, cats in PICKS[kit].items():
        for cat, idxs in cats.items():
            split = cat.endswith('+')
            for i in idxs:
                src = RAW / kit / folder / f'{i:02d}.png'
                a = np.asarray(Image.open(src).convert('RGBA')).copy()
                a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
                a[a[..., 3] == 0] = 0
                lab, k = V._label8(a[..., 3] > 0)
                comps = sorted(((lab == j).sum(), j) for j in range(1, k + 1))[::-1]
                if not split:
                    for n, j in comps[1:]:
                        if n <= 3:
                            a[lab == j] = 0
                    parts = [a]
                else:
                    parts = []
                    for n, j in comps:
                        if n >= SPLIT_MIN:
                            b = np.zeros_like(a)
                            b[lab == j] = a[lab == j]
                            parts.append(b)
                    parts.sort(key=lambda b: (np.where(b[..., 3] > 0)[1].min(), np.where(b[..., 3] > 0)[0].min()))
                for n, b in enumerate(parts):
                    pid = f'{folder}_{i:02d}' + (chr(97 + n) if split else '')
                    if pid in DROP[kit]:
                        continue
                    b = X.black_edge(X.crop(b))
                    r = X.qc(b)
                    if r['small_holes'] or r['strays'] or r['parts'] or r['no_outline']:
                        bad.append((pid, r))
                        continue
                    c = cat.rstrip('+')
                    if c == 'bone' and max(b.shape[:2]) < 13:
                        c = 'bit_bone'
                    if c == 'scrap' and max(b.shape[:2]) < 11:
                        c = 'bit_misc'
                    out.append((pid, c, b))
    return out, bad


def sheet(kit):
    """所有挑中的件排一张总表（地牢地面的颜色打底，放大 4 倍，带编号），自己先看一遍，不好的记进 DROP。"""
    ps, bad = pieces(kit)
    z, cols, cw, ch = 4, 12, 36 * 4 + 8, 36 * 4 + 22
    im = Image.new('RGBA', (cols * cw, ch * (-(-len(ps) // cols))), (84, 79, 70, 255))
    d = ImageDraw.Draw(im)
    for n, (pid, cat, b) in enumerate(ps):
        x, y = (n % cols) * cw, (n // cols) * ch
        t = Image.fromarray(b)
        im.alpha_composite(t.resize((t.width * z, t.height * z), Image.NEAREST), (x + 4, y + 4 + (34 - t.height) * z))
        d.text((x + 4, y + 36 * z + 6), f'{pid[-6:]} {cat}', fill=(255, 225, 150))
    out = RAW / kit / '_pieces.png'
    im.save(out)
    from collections import Counter
    print(len(ps), '件', dict(Counter(c for _, c, _ in ps)), '；没过质检', len(bad), [p for p, _ in bad][:40])
    print('→', out.relative_to(ROOT))


# ───────────────────────── 会发光 / 会动的小件：map-objects 出静止的一张，animate-pixminimax 逐帧做火苗、蒸汽 ─────────────────────────
FLAME = ['#7d3f28', '#b8642c', '#e09a3e', '#f0c060', '#f7e2a0', '#fff3cf']     # 琥珀色的火：不用热量那种橙红（那个颜色只长在骑士身上）
OBJ_TAIL = ', medieval, hand-forged black iron, no modern parts, dark dull colors except the fire, single object, transparent background'
OBJS = {
    'dungeon': {
        # 名字: (宽, 高, 视角, 描述)
        'brazier': (32, 40, 'high top-down', 'a medieval iron brazier standing on the floor: a round black iron fire bowl on three short legs, full of glowing coals with a small bright amber flame on top' + OBJ_TAIL),
        'candles': (32, 32, 'high top-down', 'a small cluster of three thick melted wax candles of different heights standing on the floor in a puddle of wax, each with a tiny lit amber flame' + OBJ_TAIL),
        'ember_grate': (32, 32, 'high top-down', 'a square black iron floor grate with thick bars, lying flat in the floor, seen straight from above, bright amber embers glowing underneath between the bars' + OBJ_TAIL),
        'steam_vent': (32, 32, 'high top-down', 'a small round black iron vent cover with slots, lying flat in the floor, seen straight from above, dark inside' + OBJ_TAIL),
        'puddle': (32, 32, 'high top-down', 'a small shallow puddle of dark water lying on a stone dungeon floor, seen straight from above, irregular round shape, dark blue-grey water with one pale highlight, no fire, single object, transparent background'),
        'torch_stand': (32, 48, 'high top-down', 'a tall thin black iron floor stand holding a burning wooden torch at the top, small bright amber flame' + OBJ_TAIL),
    },
}
ANIMS = {
    'brazier': 'the fire in the bowl burns: the small flame flickers, leans left and right and changes shape, coals pulse brighter and darker; the iron bowl and legs stay completely still',
    'candles': 'the three tiny candle flames flicker and waver gently, one after another; the candles and wax stay completely still',
    'ember_grate': 'the embers under the grate glow brighter and darker, small bright spots shift between the bars; the iron bars stay completely still',
    'torch_stand': 'the torch flame at the top flickers, leans and changes shape; the iron stand stays completely still',
    'steam_vent': 'the embers under the round grate glow brighter and darker, small bright spots shift between the bars; the iron ring and bars stay completely still',
    'puddle': 'a single drop of water falls from above into the middle of the puddle, a small splash, then ripple rings spread outward across the water and fade; the puddle outline stays completely still',
    'steam_puff': 'a puff of pale grey steam rises out of the round grate, drifts upward, spreads and fades away; the iron ring and bars stay completely still',
}


def swatch(colors):
    im = Image.new('RGB', (len(colors) * 4, 4))
    d = ImageDraw.Draw(im)
    for i, c in enumerate(colors):
        d.rectangle((i * 4, 0, i * 4 + 3, 3), fill=PAL.rgb(c))
    return im


def objs(kit, *names):
    """map-objects 一件一张（每件约 1 次）。名字后面可以带 @种子。"""
    import time
    out = RAW / kit / 'objs'
    out.mkdir(parents=True, exist_ok=True)
    before = P.generations_left()
    for raw in names or OBJS[kit]:
        n, _, sd = raw.partition('@')
        w, h, view, desc = OBJS[kit][n]
        seed = int(sd) if sd else 8100 + list(OBJS[kit]).index(n)
        body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'view': view, 'outline': 'single color outline',
                'shading': 'medium shading', 'detail': 'medium detail', 'seed': seed,
                'color_image': b64(swatch(list(dict.fromkeys(KITS[kit]['palette'] + FLAME))))}
        r = P.call('POST', '/map-objects', body)
        P.log_usage('/map-objects', {k: v for k, v in body.items() if k != 'color_image'}, r, f'套件 {kit}/{n}')
        j = P.wait_job(r['background_job_id'], quiet=True)          # 一件一件来：交完等完就存（同时在跑的任务有上限，撞了前面交的就取不回）
        img = (j.get('last_response') or {}).get('image')
        if j.get('status') != 'completed' or img is None:
            print('失败', n, json.dumps(j.get('last_response'), ensure_ascii=False)[:200])
            continue
        unb64(img).save(out / f'{n}_{seed}.png')
        print('  ', n, seed, flush=True)
    print('花了', round(before - P.generations_left(), 2), '次 →', out.relative_to(ROOT))


def block_mode(a, k):
    """按 k×k 一格取出现最多的颜色缩回原尺寸（放大了再送去做动画，回来按格取众数）。"""
    H, W = a.shape[0] // k, a.shape[1] // k
    out = np.zeros((H, W, 4), np.uint8)
    for y in range(H):
        for x in range(W):
            blk = a[y * k:(y + 1) * k, x * k:(x + 1) * k].reshape(-1, 4).copy()
            blk[blk[:, 3] < 128] = 0
            blk[blk[:, 3] >= 128, 3] = 255
            u, c = np.unique(blk, axis=0, return_counts=True)
            out[y, x] = u[c.argmax()]
    return out


def anim(kit, src, name, seed='71', frames='8', scale='3', pad='8', drift='0.1'):
    """逐帧动画：东西不动，只有火苗 / 蒸汽在变。四周先垫 pad 格透明（火苗、蒸汽要往外冒），放大 scale 倍送，回来按格缩回。"""
    src_im = Image.open(src).convert('RGBA')
    q, k = int(pad), int(scale)
    canvas = Image.new('RGBA', (src_im.width + 2 * q, src_im.height + 2 * q), (0, 0, 0, 0))
    canvas.alpha_composite(src_im, (q, q))
    im = canvas.resize((canvas.width * k, canvas.height * k), Image.NEAREST)
    body = {'first_frame': b64(im), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': float(drift),
            'description': ANIMS[name], 'subject_description': (OBJS[kit][name][3].split(OBJ_TAIL)[0][:200] if name in OBJS[kit] else 'a round black iron grate lying flat in a stone floor'),
            'view': 'high top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = P.wait_job(r['background_job_id'], quiet=True) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = RAW / kit / 'anims' / f'{name}_{Path(src).stem}_{seed}_x{k}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        a = np.asarray(unb64(img))
        Image.fromarray(block_mode(a, k) if k > 1 else a).save(out / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/animate-pixminimax', {kk: v for kk, v in body.items() if kk != 'first_frame'}, {'cost': cost, 'frames': len(imgs)}, f'套件 {kit}/{name} 动画')
    if imgs:
        contact(out, z=5, cols=len(imgs))
    print('动画', len(imgs), '帧 →', out.relative_to(ROOT), '花了', cost, '次', flush=True)


# ───────────────────────── 带火的小件 → 游戏素材（本体 + 发光层）+ 登记 ─────────────────────────
# 名字: 动画目录、是不是平贴在地上（炉栅）、灯（半径是美术像素，颜色，亮度）、说明
LIT = {
    'dungeon': {
        'brazier': dict(folder='brazier_brazier_8100_71_x3', flat=False, light=dict(radius=130, color='#FFB060', intensity=0.85),
                        note='火盆：三脚黑铁火盆，盆里炭火上一撮琥珀色火苗。站着的东西，按脚底排前后'),
        'candles': dict(folder='candles_candles_8101_72_x3', flat=False, light=dict(radius=64, color='#FFC070', intensity=0.55),
                        note='一撮蜡烛：三根粗蜡烛立在一摊蜡里，各一点小火苗。矮，按脚底排前后'),
        'torch': dict(folder='torch_stand_torch_stand_8104_74_x3', flat=False, light=dict(radius=150, color='#FFB060', intensity=0.9),
                      note='落地火把：细铁杆顶上一支火把。站着的东西，按脚底排前后'),
        'ember_grate': dict(folder='ember_grate_ember_grate_8102_73_x3', flat=True, light=dict(radius=84, color='#FF9A3C', intensity=0.6),
                            note='方炉栅：嵌在地上的方铁栅，栅条底下炉火在烧。平贴在地上（和排水格同一层），不排前后'),
        'ember_ring': dict(folder='steam_vent_steam_vent_8103_75_x3', flat=True, light=dict(radius=84, color='#FF8A3C', intensity=0.55),
                           note='圆炉栅：嵌在地上的圆铁栅，底下炭火一明一暗（暗红到琥珀）。平贴在地上，不排前后'),
        'steam_vent': dict(folder='steam_puff_steam_vent_8103_78_x3', flat=True, fx='steam', light=dict(radius=70, color='#FF8A3C', intensity=0.4),
                           note='蒸汽口：圆炉栅里喷出一团白汽，胀大、散成几小团、散掉（12 帧）。平贴在地上的那圈铁栅不动；建议播一遍停 3–6 秒再播（提议），别连着循环'),
        'drip': dict(folder='puddle_puddle_8104_77_x3', flat=True, fx='water', light=None,
                     note='滴水：石头围着的一小洼暗水，一滴水落下来、溅一下、水纹一圈圈荡开散掉（12 帧）。平贴在地上；建议播一遍停 2–5 秒再播（提议）。水纹是灰蓝色（青色只给能量球）'),
    },
}
ART_DIR = {'dungeon': 'dungeon'}


def is_fire(a):
    """火苗、炭火的像素：又亮又暖（红比蓝高一大截）。这些格子不描黑边，另外抠成发光层。"""
    r, g, b = [a[..., i].astype(int) for i in range(3)]
    return (a[..., 3] > 0) & (((r - b > 70) & (r > 140)) | ((r > 215) & (g > 190) & (r - b > 35)))     # 琥珀色的火，加上火心那几格发白的（偏黄的白；蒸汽那种纯白不算）


def set_entries(entries):
    """登记进 manifest：改之前重新读，只换 / 加自己这几行。"""
    man = ASSETS / 'manifest.art.json'
    text = man.read_text(encoding='utf-8')
    n0 = len(json.loads(text)['assets'])
    ids = {e['id'] for e in entries}
    lines = [ln for ln in text.rstrip().split('\n') if not any(f'"id": "{i}"' in ln for i in ids)]
    last = max(i for i, ln in enumerate(lines) if ln.strip().startswith('{'))
    if not lines[last].rstrip().endswith(','):
        lines[last] = lines[last].rstrip() + ','
    new = ['    ' + json.dumps(e, ensure_ascii=False) + ',' for e in entries]
    new[-1] = new[-1][:-1]
    lines[last + 1:last + 1] = new
    out = '\n'.join(lines) + '\n'
    n1 = len(json.loads(out)['assets'])
    man.write_text(out, encoding='utf-8')
    print('manifest', n0, '→', n1)


def export_lit(kit):
    import px_spire_export as X
    import px_village as V
    art = ASSETS / 'art' / ART_DIR[kit]
    art.mkdir(parents=True, exist_ok=True)
    entries = []
    for name, L in LIT[kit].items():
        fs = sorted((RAW / kit / 'anims' / L['folder']).glob('[0-9][0-9].png'))[1:]     # 第 0 帧是送进去的原图，丢掉
        fx = L.get('fx')
        frames = []
        for f in fs:
            a = np.asarray(Image.open(f).convert('RGBA')).copy()
            a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
            a[a[..., 3] == 0] = 0
            if fx == 'water':                              # 水滴和水纹出来是亮青色：换成灰蓝（青色全场只给能量球）
                r, g, bl = [a[..., i].astype(int) for i in range(3)]
                cy = (a[..., 3] > 0) & (bl > r + 50) & (g > r + 30)
                lum = (r + g + bl) / 3
                for lo, col in ((0, '#69707f'), (120, '#8c94a2'), (165, '#b1b8c3')):
                    a[cy & (lum >= lo), :3] = PAL.rgb(col)
            lab, k = V._label8(a[..., 3] > 0)
            big = max(range(1, k + 1), key=lambda j: (lab == j).sum())
            for j in range(1, k + 1):                      # 不连着本体的都去掉（飞出去的火星、蒸汽散开后飘走的小团）：一帧只留一整块
                if j != big:
                    a[lab == j] = 0
            frames.append(a)
        ys, xs = np.where(np.any([f[..., 3] > 0 for f in frames], axis=0))
        frames = [f[ys.min():ys.max() + 1, xs.min():xs.max() + 1] for f in frames]

        def soft(f):                                       # 不描黑边的格子：火；蒸汽（发白的）；水滴水纹（灰蓝）
            m = is_fire(f)
            if fx == 'steam':
                m |= (f[..., 3] > 0) & (f[..., :3].astype(int).min(-1) > 150)
            if fx == 'water':
                m |= (f[..., 3] > 0) & (f[..., 2].astype(int) - f[..., 0] > 18) & (f[..., :3].astype(int).sum(-1) > 300)
            return m
        out, glow = [], []
        for i, f in enumerate(frames):
            keep = soft(f)
            e = X.black_edge(f)
            e[keep] = f[keep]                              # 火、蒸汽、水纹不描边
            r = X.qc(X.black_edge(f))                      # 洞、散点、断块按整件查
            if r['small_holes'] or r['strays'] or r['parts']:
                if not fx:
                    raise SystemExit(f'{name} 第 {i} 帧不过关 {r}')
                print('  ', name, '第', i, '帧不过关，丢掉这一帧（不补）', {k: v for k, v in r.items() if v})
                continue
            g = np.zeros_like(f)
            fire = is_fire(f)
            g[fire] = f[fire]
            out.append(e)
            glow.append(g)
        h, w = out[0].shape[:2]
        eid = f'{kit}_px_{name}'
        Image.fromarray(np.concatenate(out, axis=1)).save(art / f'{name}.png')
        if L['flat']:                                      # 平贴的：锚点在地上那件东西（不算冒出去的蒸汽）的正中
            by_, bx_ = np.where(np.all([f[..., 3] > 0 for f in frames], axis=0))       # 每一帧都在的格子 = 地上那件不动的东西
            ax, ay = (bx_.min() + bx_.max() + 1) / 2, (by_.min() + by_.max() + 1) / 2
            origin = [round(float(ax / w), 4), round(float(ay / h), 4)]
        else:
            origin, ax, ay = [0.5, 1.0], w / 2, h
        base = {'type': 'spritesheet', 'frameWidth': w, 'frameHeight': h, 'frames': len(out), 'fps': 8, 'loop': True, 'displayHeight': h * 2,
                'origin': origin, 'pixelArt': True, 'status': 'sample'}
        e1 = {'id': eid, 'path': f'art/{ART_DIR[kit]}/{name}.png', **base, 'flat': L['flat']}
        tail = ''
        if L['light']:
            Image.fromarray(np.concatenate(glow, axis=1)).save(art / f'{name}_glow.png')
            fm = np.any([is_fire(f) for f in frames], axis=0)
            fy, fx_ = np.where(fm)
            e1['light'] = dict(x=round(float(fx_.mean() - ax)), y=round(float(fy.mean() - ay)), **L['light'])
            tail = f'light = 光心离锚点多远、半径（美术像素）、颜色、亮度（提议）。发光层 {eid}_glow 画在光照图上面。'
            entries.append({'id': eid + '_glow', 'path': f'art/{ART_DIR[kit]}/{name}_glow.png', **base,
                            'note': f'{eid} 的发光层：同帧大小、帧数、帧顺序、锚点，只有火苗和炭火的像素不透明；画在光照图上面，暗处也亮着。'})
        e1['note'] = L['note'] + f'。{w}×{h}，{len(out)} 帧（逐帧画的，本体不动）；' + tail + '还没接进游戏，摆哪儿见 docs/记录/美术.md「2026-11-29 场景套件」'
        if not L['flat']:
            e1['ground'] = V.ground_of(out[0])
        entries.insert(len(entries) - (1 if L['light'] else 0), e1)
        print(eid, w, '×', h, len(out), '帧', e1.get('light', ''))
    set_entries(entries)


# ───────────────────────── 锻造室：把这一套拼成地面贴花的新帧（forge_px_decal 游戏里已经接好，按帧数随机挑） ─────────────────────────
FORGE_TONE = {'slag': 0.95, 'ingot': 0.8, 'tool': 0.9, 'plate': 0.8, 'coal': 1.0, 'ore': 0.85, 'bit_coal': 1.0, 'bit_slag': 0.8, 'bit_iron': 0.58, 'bit_ash': 0.72}       # 锈铁条原图是亮橙色，压到暗锈色，免得像能捡的东西


def forge_decals(seed='9', n_scene='44', n_bits='10'):
    """每帧 32×32 一小景：一件大的（渣堆、铁锭、钳子、锤子、铁板、煤堆）旁边带一两件小碎件；另外几帧只有三五件小碎件。
    原来的 4 帧（油污、焦痕、地格栅、补丁板）留在最前面不动。"""
    import random
    rnd = random.Random(int(seed))
    art = ASSETS / 'art' / 'forge' / 'forge_decal.png'
    base = RAW / 'forge' / 'forge_decal_base.png'
    if not base.exists():
        Image.open(art).save(base)
    old = np.asarray(Image.open(base).convert('RGBA'))
    ps, _ = pieces('forge')
    by = {}
    for pid, cat, b in ps:
        t = b.astype(np.float32)
        ink = b[..., :3].sum(-1) == 0
        hot = is_fire(b)
        t[..., :3] *= FORGE_TONE[cat]
        t[ink, :3] = 0
        t[hot] = b[hot]                                  # 渣堆里烧红的裂缝不压暗
        by.setdefault(cat, []).append(np.clip(t, 0, 255).astype(np.uint8))
    bits = [c for c in by if c.startswith('bit_')]
    bigs = [c for c in by if not c.startswith('bit_')]
    wts = {'slag': 5, 'ingot': 2.5, 'tool': 2.5, 'plate': 3, 'coal': 2.5, 'ore': 0.6}

    def place(cell, occ, img, x0, y0, max_overlap=0.0):
        h, w = img.shape[:2]
        if x0 < 0 or y0 < 0 or x0 + w > 32 or y0 + h > 32:
            return False
        m = img[..., 3] > 0
        if (occ[y0:y0 + h, x0:x0 + w] & m).sum() > max_overlap * m.sum():
            return False
        cell[y0:y0 + h, x0:x0 + w][m] = img[m]
        pad = np.pad(m, 1)
        grow = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:] | m
        occ[y0:y0 + h, x0:x0 + w] |= grow
        return True

    frames = []
    used = set()
    for i in range(int(n_scene)):
        cell, occ = np.zeros((32, 32, 4), np.uint8), np.zeros((32, 32), bool)
        cat = rnd.choices(bigs, [wts.get(c, 1) for c in bigs])[0]
        pool = [k for k in range(len(by[cat])) if (cat, k) not in used] or list(range(len(by[cat])))
        k = rnd.choice(pool)
        used.add((cat, k))
        img = by[cat][k][:, ::-1] if rnd.random() < 0.5 else by[cat][k]
        h, w = img.shape[:2]
        place(cell, occ, img, rnd.randint(0, 32 - w), rnd.randint(0, 32 - h))
        kinds = {'slag': ['bit_slag', 'bit_coal', 'bit_ash'], 'coal': ['bit_coal', 'bit_coal', 'bit_ash'], 'ingot': ['bit_iron', 'bit_slag'],
                 'tool': ['bit_iron', 'bit_coal'], 'plate': ['bit_iron', 'bit_slag'], 'ore': ['bit_slag', 'bit_coal']}[cat]
        for _ in range(rnd.randint(0, 3)):
            b = rnd.choice(by[rnd.choice(kinds)])
            for _try in range(12):
                if place(cell, occ, b, rnd.randint(0, 32 - b.shape[1]), rnd.randint(0, 32 - b.shape[0])):
                    break
        frames.append(cell)
    for i in range(int(n_bits)):
        cell, occ = np.zeros((32, 32, 4), np.uint8), np.zeros((32, 32), bool)
        kind = rnd.choice([['bit_coal', 'bit_coal', 'bit_ash'], ['bit_slag', 'bit_slag', 'bit_iron'], ['bit_ash', 'bit_coal'], ['bit_iron', 'bit_slag', 'bit_coal']])
        for _ in range(rnd.randint(3, 5)):
            b = rnd.choice(by[rnd.choice(kind)])
            for _try in range(12):
                if place(cell, occ, b, rnd.randint(2, 30 - b.shape[1]), rnd.randint(2, 30 - b.shape[0])):
                    break
        frames.append(cell)
    sheet = np.concatenate([old[:, :128]] + frames, axis=1)
    Image.fromarray(sheet).save(art)
    n = sheet.shape[1] // 32
    set_entries([{'id': 'forge_px_decal', 'type': 'spritesheet', 'path': 'art/forge/forge_decal.png', 'frameWidth': 32, 'frameHeight': 32, 'frames': n,
                  'displayHeight': 64, 'pixelArt': True, 'status': 'sample',
                  'note': f'锻造室地面零碎 {n} 帧，每帧 32×32：前 4 帧是原来的（油污、焦痕、地格栅、补丁板，平贴不描边）；第 4–{3 + int(n_scene)} 帧是 2026-11-29 成套出的小景'
                          f'（渣堆 / 煤堆 / 铁锭 / 钳子 / 锤子 / 铁板，旁边带一两件小碎件，1 格黑描边）；最后 {n_bits} 帧只有三五件小碎件（煤块、渣滴、铁条、灰堆）。'
                          '代码按帧数随机挑，不用改；现在全场只撒 90 张（src/data/forge.ts 的 decals.count），帧多了以后建议加到 300 以上'}])
    print('forge_px_decal', n, '帧；用到大件', len(used), '种')
    z = 3
    prev = Image.fromarray(sheet).convert('RGBA')
    rows = -(-n // 12)
    im = Image.new('RGBA', (12 * 34 * z, rows * 34 * z), (74, 79, 96, 255))
    for i in range(n):
        c = prev.crop((i * 32, 0, i * 32 + 32, 32)).resize((32 * z, 32 * z), Image.NEAREST)
        im.alpha_composite(c, ((i % 12) * 34 * z + z, (i // 12) * 34 * z + z))
    out = ROOT / 'review' / '美术样张' / '场景套件' / '锻造室_地面零碎_全部帧.png'
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert('RGB').save(out)
    print('→', out.relative_to(ROOT))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        if cmd == 'gen':
            gen(*sys.argv[2:])
        elif cmd == 'check':
            check(*sys.argv[2:])
        elif cmd == 'objs':
            objs(*sys.argv[2:])
        elif cmd == 'anim':
            anim(*sys.argv[2:])
        elif cmd == 'export_lit':
            export_lit(*sys.argv[2:])
        elif cmd == 'forge_decals':
            forge_decals(*sys.argv[2:])
        elif cmd == 'sheet':
            sheet(*sys.argv[2:])
        elif cmd == 'list':
            for k, K in KITS.items():
                for c, C in K['cats'].items():
                    print(k, c, C['size'], '描边' if C['outline'] else '不描边')
        else:
            raise SystemExit(__doc__)
    except P.ApiError as e:
        raise SystemExit(str(e))
