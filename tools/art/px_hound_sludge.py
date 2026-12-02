"""猛犬出场的毒泥（2026-12-02 Jacky「加毒泥」）。
一群 8 只从骑士身后同一个点（散开半径 26 px）0.06 秒一只窜出来（src/game/rush.ts、HOUND_RUSH）：
那个点的地上先冒出一滩下水道毒泥，狗一只只从泥里窜出来（每只溅起一小团泥），泥再慢慢干掉。
不放回下水道口（11-27 拿掉了），和巨蛇破土是一路的。

要和巨蛇吐的毒液池（fx_px_acid_puddle，亮毒绿、踩了掉血）一眼分开：这滩不伤人，是下水道的烂泥。
贴地的部分不描边（地上的液体），溅起来飞在空中的泥点 1 格纯黑外轮廓。

    python tools/art/px_hound_sludge.py gen <色> [种子]      → raw/art/pixellab/production/hound_sludge/<色>_<种子>/NN.png + _contact.png
    python tools/art/px_hound_sludge.py sheet 甲=文件 乙=文件 …  → 候选摆在第一关地板上（一群狗从泥里窜出、旁边放巨蛇毒液池对比），拼样图
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_tut_bench as TB  # noqa: E402

ROOT = TB.ROOT
ASSETS = TB.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'hound_sludge'
REVIEW = ROOT / 'review' / '美术样张' / '猛犬'

# 一滩多大（美术像素，游戏里 2 倍）：8 只狗的落点散在半径 26 屏幕 px（13 格）里，狗身子半宽约 21 格 → 主体约 50×28（按 0.55 压扁），四周留给溅出去的泥舌头
POOL_W, POOL_H = 64, 40

SHAPE = ('a fresh puddle of thick sewer sludge that has just welled up out of the cracks of a stone floor, seen from straight above and squashed flat '
         'like a shadow on the ground: one irregular blobby pool with rounded lobes, a few short splashed tongues sticking out of its edge and two or '
         'three small separate drops near it, wider than tall, ')
TAIL = 'flat on the ground, no outline, nothing else, transparent background, pixel art, clean simple shading'
COLORS = {
    # 甲：和巨蛇、猛犬身上同一窝的泥褐橄榄色（敌人色板里的那几格），水面亮的地方是油光，泥里零星几个毒绿小泡
    'mud': ('thick oily dark olive-brown muck with a wet glossy sheen on its surface, darker at its edges, a few tiny glowing toxic green bubbles '
            'and specks floating in it, ',
            ['#1e1517', '#33231f', '#4a3229', '#47502f', '#626d3c', '#6e5528', '#7f7766', '#9a917c', '#3d8f2a', '#7cff4f']),
    # 乙：发黑的绿色烂泥（毒液色板最暗的那几格 + 橄榄），亮绿泡多一些
    'slime': ('thick dark blackish-green slime with a wet glossy sheen on its surface, darker at its edges, a handful of glowing toxic green '
              'bubbles and specks in it, ',
              ['#0e120c', '#13240f', '#1f3d1a', '#2b5e22', '#47502f', '#626d3c', '#7f8a5a', '#5fd13a', '#7cff4f']),
}


def gen(color, seed='12701'):
    desc_c, pal = COLORS[color]
    body = {'description': SHAPE + desc_c + TAIL, 'image_size': {'width': POOL_W, 'height': POOL_H}, 'seed': int(seed), 'no_background': True,
            'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True},
            'target_palette': {'colors': pal, 'name': 'sludge ' + color}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('没出成：' + json.dumps(res, ensure_ascii=False)[:400])
    imgs = (res.get('last_response') or {}).get('images') or []
    P.log_usage('/generate-image-v2', {'name': color, 'seed': int(seed), 'job': jid}, {}, '猛犬出场毒泥')
    d = OUT / f'{color}_{seed}'
    TB.save_all(imgs, d)
    print(color, seed, len(imgs), '张，花了', round(before - P.generations_left(), 2), '次，余额', round(P.generations_left(), 1), flush=True)


# ───────── 2026-12-02 Jacky：毒泥要有自己的出场——地上突然裂开一道口子，里面喷出许多绿色的毒泥，
# 一边喷一边在地上张开、摊开，然后咕噜咕噜冒泡；大家就知道狗是从这道裂缝里出来的。颜色照乙（发黑的绿烂泥、亮绿泡）。
# 拆成两层：地上（裂缝 → 泥摊开 → 冒泡 → 干掉，贴地不描边）+ 喷发（从裂缝喷起来再落下，飞在空中，1 格纯黑外轮廓 + 发光层）
GROUND_W, GROUND_H = 80, 48          # 比样张大一圈：主体约 70×38（游戏里 140×76），一群狗的落点都在里面
GUSH_W, GUSH_H = 80, 64
SLIME = COLORS['slime'][1]
FLOORC = ['#1e1517', '#231815', '#33231f', '#3d3a3a', '#4e4a40', '#575250', '#655f52', '#75706b']   # 第一关地板的颜色
JOBS = {
    'crack': ((GROUND_W, GROUND_H), False, FLOORC + ['#1f3d1a', '#2b5e22', '#5fd13a', '#7cff4f'],
              'a jagged fresh crack that has just split open in a grey stone dungeon floor, seen from straight above and flat on the ground like a '
              'shadow: one ragged gaping fissure about half the image wide running left to right, with a few short thin cracks branching off it, '
              'broken stone edges and small loose chips of stone along its lips, deep black inside with toxic green slime glowing at the bottom of '
              'the fissure, no outline, nothing else, transparent background, pixel art, clean simple shading', None),
    'pool': ((GROUND_W, GROUND_H), False, SLIME,
             'a big puddle of thick dark blackish-green toxic slime that has gushed up out of a crack in a stone floor and spread out around it, '
             'seen from straight above and squashed flat like a shadow on the ground: one wide irregular blobby pool with rounded lobes and short '
             'splashed tongues at its edge and a few separate drops around it, the dark jagged crack from the reference still showing as a darker '
             'seam in its middle where the slime wells up, a wet glossy sheen, darker at its edges, a handful of glowing toxic green bubbles of '
             'different sizes on its surface, flat on the ground, no outline, nothing else, transparent background, pixel art, clean simple shading',
             'the crack in the floor: the pool spreads out around this crack and covers it, the crack stays in the middle of the pool'),
    # 第一批（64×64「一根柱子往上喷」）一半画成了西兰花、棕榈、草丛，颜色也全是亮绿 → 沿着裂缝又宽又矮地往上翻涌的一道浪、甩出泥团，泥身发黑、只有少数亮绿
    'gush': ((GUSH_W, GUSH_H), True, ['#000000'] + SLIME,
             'thick dark blackish-green toxic sludge violently bursting up out of a long crack in the ground, seen from a high 3/4 top-down view: '
             'a wide low surging wave of heavy slime heaving up along the whole length of the crack like a crown of splashing liquid, a few heavy '
             'blobs flung up and outward and drops falling back down, mostly dark green sludge with darker blackish green shading and only a few '
             'small glowing toxic green bubbles and highlights, 1-pixel black outline. Not a plant, not a tree, not a bush, not a mushroom, no '
             'ground, no basin. Nothing else, transparent background, pixel art, clean simple shading', None),
}


def gen_job(name, seed='12711', ref=None):
    """关键帧：crack 裂缝 / pool 泥摊开（拿选好的裂缝当参考，裂缝留在泥中间）/ gush 喷发"""
    (w, h), outline, pal, desc, ref_use = JOBS[name]
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'style_options': {'color_palette': False, 'outline': outline, 'detail': True, 'shading': True},
            'target_palette': {'colors': pal, 'name': 'sludge ' + name}}
    if ref:
        r = Image.open(OUT / ref).convert('RGBA')
        body['reference_images'] = [{'image': {'type': 'base64', 'base64': TB.b64(r)}, 'size': {'width': r.width, 'height': r.height}, 'usage_description': ref_use}]
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('没出成：' + json.dumps(res, ensure_ascii=False)[:400])
    imgs = (res.get('last_response') or {}).get('images') or []
    P.log_usage('/generate-image-v2', {'name': name, 'seed': int(seed), 'ref': ref, 'job': jid}, {}, '猛犬出场毒泥 关键帧')
    TB.save_all(imgs, OUT / f'{name}_{seed}')
    print(name, seed, len(imgs), '张，花了', round(before - P.generations_left(), 2), '次，余额', round(P.generations_left(), 1), flush=True)


KEY = dict(crack='crack_12711/10.png', pool='pool_12721/04.png', heave='gush_12732/02.png', gush='gush_12732/01.png')   # 喷发原来挑 03，它自己就有 1 个小洞、9 格缺黑边 → 01（皇冠一样往上炸开，质检全过）
GUSH_DY = 6          # 喷发那张往下挪几格，让它的底对到裂缝中间
SUBJ = {'ground': 'a puddle of thick dark green toxic slime spreading on a grey stone floor around a crack, seen from straight above, flat on the ground',
        'gush': 'thick dark green toxic slime bursting up out of a crack in the ground, seen from a high 3/4 top-down view, 1-pixel black outline'}
MOTION = {
    'spread': ('ground', 'thick green slime suddenly wells up out of the crack and spreads outward across the floor in all directions, the puddle '
                         'grows wider and wider with bulging lobes until it lies flat and wide around the crack'),
    'bubble': ('ground', 'the slime puddle bubbles: round bubbles swell up on its surface and pop one after another, the surface ripples slowly, '
                         'the puddle keeps exactly the same size and shape'),
    'dry': ('ground', 'the slime puddle slowly drains back down into the crack and dries up, shrinking in from its edges, until only the empty '
                      'crack and a few dark wet stains are left'),
    'rise': ('gush', 'the low heave of slime suddenly shoots up higher into a big splashing burst and heavy blobs are flung upward'),
    'fall': ('gush', 'the burst of slime collapses and falls back down, the flung blobs drop to the ground and splat, the slime flattens out and '
                     'sinks away until only a few small drops are left'),
}


def _img(im):
    return {'type': 'base64', 'base64': TB.b64(im)}


def _canvas(key, kind):
    im = Image.open(OUT / KEY[key]).convert('RGBA')
    if kind == 'gush':
        c = Image.new('RGBA', (GUSH_W, GUSH_H), (0, 0, 0, 0))
        c.alpha_composite(im, (0, 0))
        return c
    return im


def anim(motion, seed='12741', frames='8', loop='0'):
    """逐帧动作（animate-pixminimax，第 0 帧 = 原图）。spread：裂缝 → 泥摊开（最后一帧给摊开的那张）；bubble：摊开那张冒泡（首尾都是它）；
    dry：摊开那张干掉；rise：矮的一道泥浪 → 大喷发；fall：大喷发落下去"""
    kind, desc = MOTION[motion]
    first, last = dict(spread=('crack', 'pool'), bubble=('pool', 'pool'), dry=('pool', None), rise=('heave', 'gush'), fall=('gush', None))[motion]
    f0 = _canvas(first, kind)
    body = {'first_frame': _img(f0), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': desc, 'subject_description': SUBJ[kind], 'view': 'high top-down', 'direction': 'south'}
    if last:
        body['last_frame'] = _img(_canvas(last, kind))
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = P.wait_job(r['background_job_id'], quiet=True) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{motion}_{seed}'
    TB.save_all(imgs, out)
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/animate-pixminimax', {'name': motion, 'seed': int(seed), 'frames': int(frames)}, {}, '猛犬出场毒泥 动作')
    print(motion, seed, len(imgs), '帧，花了', cost, '次，余额', round(P.generations_left(), 1), '' if imgs else json.dumps(lr, ensure_ascii=False)[:300], flush=True)


def onfloor(folder, z=4, cols=8):
    """一批候选垫第一关地板放大看"""
    fl = Image.open(ASSETS / 'art' / 'tiles' / 'px' / 'floor_full.png').convert('RGBA')
    d = OUT / folder
    fs = sorted(d.glob('[0-9][0-9].png'))
    w, h = Image.open(fs[0]).size
    rows = (len(fs) + cols - 1) // cols
    out = Image.new('RGB', (cols * (w * z + 8), rows * (h * z + 30)), (30, 30, 30))
    dr = ImageDraw.Draw(out)
    for i, f in enumerate(fs):
        bg = fl.crop((1960 + i * 37 % 300, 2000, 1960 + i * 37 % 300 + w, 2000 + h)).copy()
        bg.alpha_composite(Image.open(f).convert('RGBA'))
        x, y = (i % cols) * (w * z + 8), (i // cols) * (h * z + 30)
        out.paste(bg.resize((w * z, h * z), Image.NEAREST).convert('RGB'), (x, y + 26))
        dr.text((x + 4, y + 4), f.stem, fill=(255, 220, 80))
    out.save(d / '_onfloor.png')
    print('→', (d / '_onfloor.png').relative_to(ROOT), out.size)


def _manifest():
    return {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}


def _sprite(eid, frame=0, flip=False):
    """按游戏大小（displayHeight）取一帧，连同锚点（屏幕像素）"""
    a = _manifest()[eid]
    sh = Image.open(ASSETS / a['path']).convert('RGBA')
    w = a.get('frameWidth') or sh.width
    h = a.get('frameHeight') or sh.height
    cols = sh.width // w
    im = sh.crop(((frame % cols) * w, (frame // cols) * h, (frame % cols) * w + w, (frame // cols) * h + h))
    s = a['displayHeight'] / h
    im = im.resize((round(w * s), round(h * s)), Image.NEAREST)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    o = a.get('origin') or [0.5, 0.5]
    return im, (round(im.width * o[0]), round(im.height * o[1]))


def _put(g, im_anchor, x, y):
    im, (ax, ay) = im_anchor
    g.alpha_composite(im, (x - ax, y - ay))


def _floor(W, H, x0=1960, y0=2000):
    """第一关地板原图（tile_px_floor_full）裁一块干净的，放到游戏大小（2 倍）"""
    fl = Image.open(ASSETS / 'art' / 'tiles' / 'px' / 'floor_full.png').convert('RGBA')
    return fl.crop((x0, y0, x0 + W // 2, y0 + H // 2)).resize((W, H), Image.NEAREST)


# 狗群从泥里出来的那一刻（屏幕 px，相对泥的中心）：两只还在泥上、三只已经窜出去扑向右边的骑士
DOGS = [(-14, 8, 2), (12, -10, 0), (80, -24, 3), (120, 16, 1), (190, -6, 4)]


def scene(pool, W=960, H=250):
    """游戏大小：左 = 刚冒出来的一滩；中 = 狗从泥里窜出来往右扑向骑士；右 = 巨蛇的毒液池（对比）"""
    g = _floor(W, H)
    big = pool.resize((pool.width * 2, pool.height * 2), Image.NEAREST)
    cy = 140
    for cx in (110, 330):
        g.alpha_composite(big, (cx - big.width // 2, cy - big.height // 2))
    _put(g, _sprite('fx_px_acid_puddle', 0), W - 95, cy)
    items = [(cy + dy, 330 + dx, _sprite('enemy_hound', f)) for dx, dy, f in DOGS]
    items.append((cy - 6, 650, _sprite('knight_px_glide_east', 0)))
    for y, x, sp in sorted(items, key=lambda t: t[0]):
        _put(g, sp, x, y)
    return g, [(110, '只有泥'), (330, '狗从泥里窜出来'), (650, '骑士'), (W - 95, '巨蛇的毒液池')]


def sheet(*picks):
    F = TB._font
    labels = {'甲': '甲  泥褐色烂泥（和巨蛇、猛犬身上同一窝的泥色），零星几个毒绿小泡',
              '乙': '乙  发黑的绿烂泥，亮绿泡多一些（离巨蛇的毒液近）'}
    rows = []
    for pk in picks:
        lab, f = pk.split('=', 1)
        im = TB._bin(Image.open(OUT / f))
        rows.append((labels.get(lab, lab), im))
    Z = 2
    pics = [scene(p) for _, p in rows]
    pw, ph = pics[0][0].size
    W = 40 + pw * Z + 40
    out = Image.new('RGB', (W, 190 + len(rows) * (ph * Z + 120)), (22, 20, 26))
    d = ImageDraw.Draw(out)
    d.text((20, 16), '猛犬出场的毒泥：两种颜色', font=F(40), fill=(245, 232, 200))
    d.text((20, 74), '一群狗从骑士身后同一个点窜出来（8 只散在半径 26 像素里），所以是一大滩：先冒出来，狗一只只从泥里窜出去，泥再慢慢干掉。', font=F(22), fill=(180, 176, 168))
    d.text((20, 106), '最右是巨蛇吐的毒液池（踩了掉血），放在一起看分不分得开。第一关地板原图，游戏里的大小再放大 2 倍；这是静止的一张，动起来是下一步。', font=F(22), fill=(180, 176, 168))
    y = 160
    for (lab, p), (pc, marks) in zip(rows, pics):
        d.text((20, y), lab, font=F(30), fill=(255, 200, 61))
        y += 46
        out.paste(pc.resize((pw * Z, ph * Z), Image.NEAREST).convert('RGB'), (40, y))
        for mx, mt in marks:
            tw = d.textlength(mt, font=F(24))
            d.text((40 + mx * Z - tw / 2, y + ph * Z + 6), mt, font=F(24), fill=(200, 196, 186))
        y += ph * Z + 74
    REVIEW.mkdir(parents=True, exist_ok=True)
    dst = REVIEW / '毒泥_两种颜色.png'
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)


# ───────── 导出 ─────────
# 地上一张 fx_px_hound_sludge（贴地、不描边）：0–1 = 裂缝从中间往两头裂开（三成、六成五），2–9 = 整道裂缝 → 泥涌出来摊开（spread 0–7），
# 10–17 = 咕噜咕噜冒泡（bubble 0–7，循环），18–25 = 泥渗回裂缝里干掉（dry 1–8）
# 第一版只有一帧「裂到一半」、喷发紧跟着整道裂缝就盖上去，裂缝只露 0.07 秒看不出来 → 裂两步，喷发从第 GUSH_START 帧才开始（裂缝先亮 0.2 秒）
# 喷发一张 fx_px_hound_gush（飞在空中、1 格纯黑外轮廓）：0–3 = 矮的一道泥浪 → 往上炸开（rise 0 2 3 4），
# 4–6 = 塌回去（fall 2–4；再往后摊成一条斜的黑泥痕，和底下圆的一摊对不上，不要）
# 挑帧看质检：rise 12775 第 1 帧有 2 格缺黑边 → 跳过；fall 一共出了 7 个种子，12788 的 2–4 帧全过；dry 12762 第 6 帧有个小洞 → 12764 全过
PICK = dict(spread='anim_spread_12741', bubble='anim_bubble_12752', dry='anim_dry_12764', rise='anim_rise_12775', fall='anim_fall_12788')
GROUND = [('crack', 0.3), ('crack', 0.65)] + [('spread', i) for i in range(8)] + [('bubble', i) for i in range(8)] + [('dry', i) for i in range(1, 9)]
GUSH = [('rise', i) for i in (0, 2, 3, 4)] + [('fall', i) for i in (2, 3, 4)]
GUSH_PEAK = 3             # 喷发炸得最高的那一帧
OPEN, LOOP, DRY = (0, 9), (10, 17), (18, 25)
GUSH_START = 3            # 地上那张播到第几帧时开始喷（0–2 只有裂缝）
FPS = 14
GLOW = ['#7cff4f', '#5fd13a']


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _snap(im, hexes):
    """锁色板：不透明格子换成色板里 Lab 最近的颜色（补帧会混进色板外的颜色），透明度一刀切"""
    import px_palette as PL
    a = np.asarray(im.convert('RGBA')).copy()
    pal = np.array([_rgb(h) for h in hexes], np.uint8)
    solid = a[..., 3] >= 128
    if solid.any():
        uniq, inv = np.unique(a[solid][:, :3], axis=0, return_inverse=True)
        d = ((PL._lab(uniq)[:, None, :] - PL._lab(pal)[None, :, :]) ** 2).sum(-1)
        a[solid, :3] = pal[d.argmin(1)][inv.reshape(-1)]
    a[..., 3] = np.where(solid, 255, 0)
    a[~solid] = 0
    return Image.fromarray(a)


def _drop_specks(im, max_px):
    """只剪不画：不超过 max_px 格的碎点去掉（补帧留下的脏点）"""
    import cv2
    a = np.asarray(im).copy()
    m = (a[..., 3] > 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    for j in range(1, n):
        if st[j, 4] <= max_px:
            a[lab == j] = 0
    return Image.fromarray(a)


def _crack_center():
    a = np.asarray(Image.open(OUT / KEY['crack']).convert('RGBA'))[..., 3] >= 128
    ys, xs = np.nonzero(a)
    return float(xs.mean()), float(ys.mean())


def _crack_part(frac):
    """裂缝裂开的那几帧：照原图只留离中心近的 frac 成（按横向距离，裂缝是左右走向），别的格子去掉——只选不画"""
    a = np.asarray(Image.open(OUT / KEY['crack']).convert('RGBA')).copy()
    cx, _ = _crack_center()
    xs = np.arange(a.shape[1])[None, :].repeat(a.shape[0], 0)
    op = a[..., 3] >= 128
    far = np.abs(xs - cx)[op].max()
    a[np.abs(xs - cx) > far * frac] = 0
    return Image.fromarray(a)


def _frames(seq):
    out = []
    for name, i in seq:
        if name == 'crack':
            out.append(_crack_part(i))
        else:
            out.append(Image.open(OUT / PICK[name] / f'{i:02d}.png').convert('RGBA'))
    return out


# 2026-12-02 主线游戏实拍：出口离骑士 380、在灯照不到的暗处，泥身发黑几乎看不出来，只看得到亮绿的泡和泥浪 → Jacky「两种一起做，发光层和绿光都加」
# （绿光主线在代码里加）。发光层除了亮绿的泡，再抠进：泥面上本来就亮一些的高光（原色，亮处看着不变），
# 地上那张再加一圈「泥边往里第 RIM_IN 格」的边，换成暗一档的绿 RIM_COLOR——暗处也看得出一整滩的轮廓。
SHEEN = ['#2b5e22', '#47502f', '#626d3c', '#7f8a5a']      # 泥面高光那几格（原色进发光层）
SLIME_BODY = ['#0e120c', '#13240f', '#1f3d1a', '#2b5e22', '#47502f', '#626d3c', '#7f8a5a']
RIM_IN = (2, 2)           # 泥边往里第几格到第几格算「边」（第 1 格是最外面那圈最暗的边，留着）
RIM_COLOR = '#2b5e22'


def _is(a, hexes):
    m = np.zeros(a.shape[:2], bool)
    for h in hexes:
        m |= (a[..., 3] > 0) & np.all(a[..., :3] == _rgb(h), -1)
    return m


def _glow_split(im, kind='ground'):
    import cv2
    a = np.asarray(im).copy()
    g = np.zeros_like(a)
    m = _is(a, GLOW + SHEEN)
    g[m] = a[m]
    if kind == 'ground':
        slime = _is(a, SLIME_BODY + GLOW)
        # 按离透明多远量（裂缝那几格是地板色、不算泥，但算在泥里头，不当边）
        d = cv2.distanceTransform(np.pad(a[..., 3] > 0, 1).astype(np.uint8), cv2.DIST_L1, 3)[1:-1, 1:-1]
        rim = slime & (d >= RIM_IN[0]) & (d <= RIM_IN[1]) & ~_is(a, GLOW)
        g[rim, :3] = _rgb(RIM_COLOR)
        g[rim, 3] = 255
    return Image.fromarray(g)


def build():
    """两张都处理好（锁色板、去碎点、喷发锁纯黑外轮廓），返回 (地上帧, 喷发帧, 地上锚点, 喷发锚点)"""
    gpal = SLIME + FLOORC
    ground = [_drop_specks(_snap(f, gpal), 2) for f in _frames(GROUND)]
    gush = []
    for f in _frames(GUSH):
        f = _snap(TB._bin(f), ['#000000'] + SLIME)
        f = _drop_specks(f, 6)
        gush.append(TB.black_rim(f))
    cx, cy = _crack_center()
    g_or = (round((cx + 0.5) / GROUND_W, 4), round((cy + 0.5) / GROUND_H, 4))
    # 喷发的锚点 = 第 0 帧（贴着裂缝的那道矮泥浪，斜着趴在地上）所有格子的中心：放在地上锚点同一点，泥浪正好盖在裂缝上
    a = np.asarray(gush[0])[..., 3] > 0
    ys, xs = np.nonzero(a)
    gx, gy = float(xs.mean()), float(ys.mean())
    u_or = (round((gx + 0.5) / GUSH_W, 4), round((gy + 0.5) / GUSH_H, 4))
    return ground, gush, g_or, u_or


def qc(ground, gush):
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    bad = []
    for name, fs, keys in (('地上', ground, ('small_holes',)), ('喷发', gush, ('small_holes', 'strays', 'no_outline'))):
        for i, f in enumerate(fs):
            r, _ = Q.check(f)
            b = {k: r[k] for k in keys if r[k]}
            info = f"{name} {i:2d}: 格子 {r['opaque']:4d} 洞 {r['small_holes']} 散点 {r['strays']} 分块 {r['parts']} 缺描边 {r['no_outline']}"
            print(info + ('   ← 不过' if b else ''))
            if b:
                bad.append((name, i, b))
    return bad


def _sheet(frames):
    w, h = frames[0].size
    sh = Image.new('RGBA', (w * len(frames), h))
    for i, f in enumerate(frames):
        sh.alpha_composite(f, (i * w, 0))
    return sh


def export(dry_run=''):
    import px_kit as K
    ground, gush, g_or, u_or = build()
    bad = qc(ground, gush)
    print('地上锚点', g_or, '喷发锚点', u_or)
    if bad:
        raise SystemExit(f'质检没过：{bad}')
    if dry_run:
        return
    dst = ASSETS / 'art' / 'fx' / 'px'
    files = {'fx_px_hound_sludge': ground, 'fx_px_hound_sludge_glow': [_glow_split(f, 'ground') for f in ground],
             'fx_px_hound_gush': gush, 'fx_px_hound_gush_glow': [_glow_split(f, 'gush') for f in gush]}
    for eid, fs in files.items():
        _sheet(fs).save(dst / f"{eid.replace('fx_px_', 'fx_')}.png", optimize=True)
    note_g = ('猛犬出场的毒泥，贴地那一层（2026-12-02 Jacky：地上突然裂开一道口子，里面喷出许多绿色的毒泥，一边喷一边在地上张开、摊开，然后咕噜咕噜冒泡，'
              '大家就知道狗是从这道裂缝里出来的）。贴地、不描边；和巨蛇的亮绿毒液池分开：这滩是发黑的绿烂泥、不伤人。'
              f'{len(GROUND)} 帧、每帧 1/{FPS} 秒：{OPEN[0]}–{OPEN[1]} = 裂开（0–1 裂缝从中间往两头裂 → 2 整道裂缝 → 3–{OPEN[1]} 泥从缝里涌出来摊开），'
              f'{LOOP[0]}–{LOOP[1]} = 冒泡（循环，泡鼓起来、破成一圈），{DRY[0]}–{DRY[1]} = 泥渗回缝里干掉（最后只剩缝中间几格，播完就拿掉）；phases 写了这三段的首尾帧。'
              f'锚点 = 裂缝中心 {list(g_or)}（狗从这里窜出来）；喷发那张 fx_px_hound_gush 放同一点。'
              '_glow = 亮绿的泡（#7cff4f #5fd13a）。PixelLab generate-image-v2 出裂缝 / 摊开两张关键帧（摊开那张拿裂缝当参考）+ animate-pixminimax 补帧，'
              'tools/art/px_hound_sludge.py。')
    note_u = ('猛犬出场的毒泥，从裂缝里喷起来那一层（飞在空中，1 格纯黑外轮廓 + _glow）。'
              f'{len(GUSH)} 帧、每帧 1/{FPS} 秒，不循环：0–{GUSH_PEAK} = 一道矮泥浪沿着裂缝往上翻、炸开甩出泥团，{GUSH_PEAK + 1}–{len(GUSH) - 1} = 塌回去落到泥摊上'
              '（播完拿掉，底下的泥摊已经摊开）。'
              f'锚点 {list(u_or)} = 泥浪的中心，和 fx_px_hound_sludge 的锚点放同一点，泥浪正好盖在裂缝上。建议地上那张播到第 {GUSH_START} 帧（整道裂缝亮过一下）时开始播，'
              f'第 {GUSH_PEAK} 帧炸得最高，狗从这时开始窜出来。PixelLab generate-image-v2（矮泥浪 / 炸开两张关键帧）+ animate-pixminimax，tools/art/px_hound_sludge.py。')
    ents = []
    for eid, fs, org, note, flat in (('fx_px_hound_sludge', ground, g_or, note_g, True), ('fx_px_hound_gush', gush, u_or, note_u, False)):
        w, h = fs[0].size
        for suf in ('', '_glow'):
            e = {'id': eid + suf, 'type': 'spritesheet', 'path': f"art/fx/px/{(eid + suf).replace('fx_px_', 'fx_')}.png",
                 'frameWidth': w, 'frameHeight': h, 'frames': len(fs), 'fps': FPS, 'loop': False, 'displayHeight': h * 2,
                 'origin': list(org), 'pixelArt': True, 'status': 'sample'}
            if flat:
                e['flat'] = True
                e['phases'] = {'open': list(OPEN), 'bubble': list(LOOP), 'dry': list(DRY)}
            glow_what = ('亮绿的泡 + 泥面高光（原色）+ 泥边往里一圈换成暗一档的绿 ' + RIM_COLOR) if flat else '亮绿的泡 + 泥浪上亮一些的高光（原色）'
            e['note'] = note if not suf else (f'{eid} 的发光层（{glow_what}；2026-12-02 Jacky：暗处看不出泥 →「发光层和绿光都加」），'
                                              '同帧同锚点，画在光照图上面')
            ents.append(e)
    K.set_entries(ents)
    print('→ 4 张', [e['id'] for e in ents])


# ───────── 给 Jacky 看：时间线拼图 + 动图 ─────────
ANCHOR = (150, 140)       # 场景里裂缝中心（游戏像素）
DOG_SEED = 5
SPAWN_GAP = FPS * 0.06    # 狗 0.06 秒一只（HOUND_RUSH.gapSec）
APPEAR = round(FPS * 0.3) # 一格格显形 0.3 秒（appearSec）
RUN = 270 / FPS           # 冲刺每帧多少游戏像素


def _layer(im, org):
    big = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
    return big, (round(big.width * org[0]), round(big.height * org[1]))


def _dogs():
    rng = np.random.default_rng(DOG_SEED)
    out = []
    for i in range(8):
        a, r = rng.uniform(-np.pi, np.pi), rng.uniform(0, 26)
        out.append((ANCHOR[0] + np.cos(a) * r, ANCHOR[1] + np.sin(a) * r * 0.9, GUSH_START + GUSH_PEAK + i * SPAWN_GAP, rng.random(), i))
    return out


def _reveal(im, frac, seed):
    """显形：照游戏里的做法，不透明度一档档跳（SPAWN.appear.steps = 4 档），不平滑淡入"""
    a = np.asarray(im).copy()
    a[..., 3] = (a[..., 3].astype(float) * frac).astype(np.uint8)
    return Image.fromarray(a)


def timeline(n_bubble=2):
    """整段时间线：每一项 = (地上帧号, 喷发帧号或 None)。喷发从地上第 1 帧（整道裂缝露出来）开始"""
    g = list(range(OPEN[0], OPEN[1] + 1)) + list(range(LOOP[0], LOOP[1] + 1)) * n_bubble + list(range(DRY[0], DRY[1] + 1)) + [None] * 4
    return [(gi, (t - GUSH_START) if GUSH_START <= t < GUSH_START + len(GUSH) else None) for t, gi in enumerate(g)]


def scene_at(t, gi, ui, ground, gush, g_or, u_or, W=620, H=240, dogs=True):
    g = _floor(W, H)
    if gi is not None:
        im, (ax, ay) = _layer(ground[gi], g_or)
        g.alpha_composite(im, (ANCHOR[0] - ax, ANCHOR[1] - ay))
    items = []
    if dogs:
        run = [_sprite('enemy_hound', f) for f in range(5)]
        for x, y, t0, ph, i in _dogs():
            if t < t0:
                continue
            k = t - t0
            sp, anc = run[int(ph * 5 + k * 12 / FPS) % 5]
            if k < APPEAR:
                sp = _reveal(sp, (int(k * 4 / APPEAR) + 1) / 4, 100 + i)
                dx = k * 1.5
            else:
                dx = APPEAR * 1.5 + (k - APPEAR) * RUN
            items.append((y, round(x + dx), round(y), (sp, anc)))
    kn = _sprite('knight_px_glide_east', 0)
    items.append((ANCHOR[1] - 4, W - 70, ANCHOR[1] - 4, kn))
    if ui is not None:
        im, anc = _layer(gush[ui], u_or)
        items.append((ANCHOR[1] + 0.5, ANCHOR[0], ANCHOR[1], (im, anc)))
    for _, x, y, sa in sorted(items, key=lambda t: t[0]):
        _put(g, sa, x, y)
    return g


def review():
    F = TB._font
    ground, gush, g_or, u_or = build()
    tl = timeline()
    # 动图：游戏大小再放大 2 倍，调色板 APNG
    frames = [scene_at(t, gi, ui, ground, gush, g_or, u_or) for t, (gi, ui) in enumerate(tl)]
    big = [f.resize((f.width * 2, f.height * 2), Image.NEAREST).convert('RGB') for f in frames]
    diffs = [int((np.asarray(big[i]) != np.asarray(big[i + 1])).any(-1).sum()) for i in range(len(big) - 1)]
    same = [i for i, d in enumerate(diffs) if d == 0]
    print('动图', len(big), '帧；相邻两帧变了多少格（最少）', min(diffs), '；完全一样的', same)
    pal = Image.new('RGB', (big[0].width, big[0].height * len(big)))
    for i, f in enumerate(big):
        pal.paste(f, (0, i * f.height))
    q = pal.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pf = [q.crop((0, i * big[0].height, big[0].width, (i + 1) * big[0].height)) for i in range(len(big))]
    REVIEW.mkdir(parents=True, exist_ok=True)
    apng = REVIEW / '毒泥_裂开喷出来_动图.png'
    pf[0].save(apng, save_all=True, append_images=pf[1:], duration=round(1000 / FPS), loop=0, optimize=False)
    print('→', apng.relative_to(ROOT))
    # 拼图：第一行时间线关键几刻（带狗），第二行地上那层每一帧，第三行喷发那层每一帧（放大 4 倍、垫地板）
    keys = [(0, '地上裂开'), (2, '整道裂缝'), (GUSH_START, '泥浪翻上来'), (GUSH_START + GUSH_PEAK, '炸得最高，狗开始窜出来'),
            (GUSH_START + GUSH_PEAK + 3, '狗一只只窜出来'), (LOOP[0] + 1, '摊开、冒泡'), (LOOP[0] + 3, '泡破成一圈'), (len(tl) - 10, '渗回缝里'), (len(tl) - 7, '快干了')]
    Z = 2
    cw, ch = 300, 170
    cells = []
    for t, lab in keys:
        f = frames[t].crop((ANCHOR[0] - 120, ANCHOR[1] - 110, ANCHOR[0] - 120 + cw, ANCHOR[1] - 110 + ch))
        cells.append((f'{t / FPS:.2f} 秒：{lab}', f.resize((cw * Z, ch * Z), Image.NEAREST)))
    cols = 3
    gz = 4
    gw, gh = GROUND_W * gz, GROUND_H * gz
    uw, uh = GUSH_W * gz, GUSH_H * gz
    W = 40 + cols * (cw * Z + 24)
    rows_t = (len(cells) + cols - 1) // cols
    H = 170 + rows_t * (ch * Z + 60) + 80 + 5 * (gh + 40) + 80 + 2 * (uh + 40) + 40
    out = Image.new('RGB', (W, H), (22, 20, 26))
    d = ImageDraw.Draw(out)
    d.text((20, 16), '猛犬出场：地上裂开、喷出毒泥、摊开冒泡', font=F(40), fill=(245, 232, 200))
    d.text((20, 74), '照你说的：地上突然裂开一道口子 → 绿毒泥从缝里喷出来，一边喷一边在地上摊开 → 咕噜咕噜冒泡 → 狗从这道缝里窜出来。泥最后渗回缝里干掉。', font=F(22), fill=(180, 176, 168))
    d.text((20, 106), f'第一关地板原图，游戏里的大小再放大 2 倍；一秒 {FPS} 帧，冒泡那段游戏里想停多久都行（这里循环两遍）。8 只狗照游戏里的出法：0.06 秒一只、一格格显形 0.3 秒再冲。', font=F(22), fill=(180, 176, 168))
    y = 160
    for i, (lab, im) in enumerate(cells):
        x = 40 + (i % cols) * (cw * Z + 24)
        yy = y + (i // cols) * (ch * Z + 60)
        d.text((x, yy), lab, font=F(26), fill=(255, 200, 61))
        out.paste(im.convert('RGB'), (x, yy + 40))
    y += rows_t * (ch * Z + 60) + 20
    fl = Image.open(ASSETS / 'art' / 'tiles' / 'px' / 'floor_full.png').convert('RGBA')

    def strip(fs, w, h, y, lab, per):
        d.text((20, y), lab, font=F(30), fill=(255, 200, 61))
        y += 46
        for i, f in enumerate(fs):
            bg = fl.crop((2000, 2000, 2000 + f.width, 2000 + f.height)).copy()
            bg.alpha_composite(f)
            x = 40 + (i % per) * (w + 12)
            yy = y + (i // per) * (h + 40)
            out.paste(bg.resize((w, h), Image.NEAREST).convert('RGB'), (x, yy + 30))
            d.text((x, yy), str(i), font=F(22), fill=(200, 196, 186))
        return y + ((len(fs) + per - 1) // per) * (h + 40)
    per = (W - 60) // (gw + 12)
    y = strip(ground, gw, gh, y, f'地上那一层（贴地、不描边）{len(ground)} 帧：{OPEN[0]}–{OPEN[1]} 裂开 + 泥涌出来摊开，{LOOP[0]}–{LOOP[1]} 冒泡（循环），{DRY[0]}–{DRY[1]} 渗回缝里干掉。美术像素放大 4 倍', per)
    y = strip(gush, uw, uh, y + 20, f'喷出来那一层（飞在空中，1 格纯黑外轮廓）{len(gush)} 帧：0–{GUSH_PEAK} 往上炸开，{GUSH_PEAK + 1}–{len(gush) - 1} 塌回去。放大 4 倍', (W - 60) // (uw + 12))
    out = out.crop((0, 0, W, y + 30))
    dst = REVIEW / '毒泥_裂开喷出来_汇总.png'
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)


# ───────── 暗处看不看得出：旧发光层 / 新发光层，照游戏里暗处的亮度合成 ─────────
# 主线实拍（review/主线/猛犬出场毒泥_游戏实拍.png）里灯照不到的地板约 #0b0e14，原色约 #575250 → 暗处每个通道大约乘 DARK（偏蓝）。
# 光照图只压在本体上，_glow 画在光照图上面、原色不变（src/game/rushExit.ts）。
DARK = (0.13, 0.17, 0.25)


def _old_glow(im):
    a = np.asarray(im).copy()
    g = np.zeros_like(a)
    m = _is(a, GLOW)
    g[m] = a[m]
    return Image.fromarray(g)


def _dim(im, k):
    a = np.asarray(im.convert('RGBA')).astype(float)
    a[..., :3] *= np.array(k)[None, None, :]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def dark_sheet():
    F = TB._font
    ground, gush, g_or, u_or = build()
    moments = [(GUSH_START + GUSH_PEAK, GUSH_PEAK, '喷得最高'), (LOOP[0] + 3, None, '摊开冒泡'), (DRY[0] + 3, None, '渗回缝里')]
    W, H = 220, 150
    A = (110, 90)

    def shot(gi, ui, glow_fn, dark):
        fl = _floor(W, H)
        base = fl.copy()
        im, (ax, ay) = _layer(ground[gi], g_or)
        base.alpha_composite(im, (A[0] - ax, A[1] - ay))
        if ui is not None:
            im, (ax, ay) = _layer(gush[ui], u_or)
            base.alpha_composite(im, (A[0] - ax, A[1] - ay))
        if dark:
            base = _dim(base, DARK)
        gl, (ax, ay) = _layer(glow_fn(ground[gi], 'ground'), g_or)
        base.alpha_composite(gl, (A[0] - ax, A[1] - ay))
        if ui is not None:
            gl, (ax, ay) = _layer(glow_fn(gush[ui], 'gush'), u_or)
            base.alpha_composite(gl, (A[0] - ax, A[1] - ay))
        return base
    rows = [('原来的发光层，灯照不到的暗处（只有亮绿的泡亮）', lambda f, k: _old_glow(f), True),
            ('新的发光层，灯照不到的暗处（泥边一圈 + 泥面高光也亮）', _glow_split, True),
            ('新的发光层，灯照得到的地方（和原来几乎一样，泥边多一圈亮一点的绿）', _glow_split, False)]
    Z = 2
    cw, chh = W * Z, H * Z
    out = Image.new('RGB', (40 + len(moments) * (cw + 20), 170 + len(rows) * (chh + 70)), (22, 20, 26))
    d = ImageDraw.Draw(out)
    d.text((20, 16), '毒泥在暗处：发光层加了泥边和高光', font=F(40), fill=(245, 232, 200))
    d.text((20, 74), '主线实拍里出口常在灯照不到的地方，泥身发黑看不出来。按实拍里暗处的亮度合成（地板原图，游戏大小再放大 2 倍）；', font=F(22), fill=(180, 176, 168))
    d.text((20, 106), '绿光是主线在代码里加的，这张还没有。', font=F(22), fill=(180, 176, 168))
    y = 150
    for lab, fn, dark in rows:
        d.text((20, y), lab, font=F(28), fill=(255, 200, 61))
        y += 44
        for i, (gi, ui, ml) in enumerate(moments):
            x = 40 + i * (cw + 20)
            out.paste(shot(gi, ui, fn, dark).resize((cw, chh), Image.NEAREST).convert('RGB'), (x, y))
            if y < 260:
                pass
        for i, (gi, ui, ml) in enumerate(moments):
            d.text((40 + i * (cw + 20) + 8, y + 6), ml, font=F(22), fill=(230, 226, 216))
        y += chh + 26
    out = out.crop((0, 0, out.width, y + 10))
    dst = REVIEW / '毒泥_暗处发光层_前后.png'
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'gen':
        gen(*sys.argv[2:])
    elif cmd == 'sheet':
        sheet(*sys.argv[2:])
    elif cmd == 'job':
        gen_job(*sys.argv[2:])
    elif cmd == 'onfloor':
        onfloor(sys.argv[2])
    elif cmd == 'anim':
        anim(*sys.argv[2:])
    elif cmd == 'export':
        export(*sys.argv[2:])
    elif cmd == 'review':
        review()
    elif cmd == 'dark':
        dark_sheet()
    else:
        print(__doc__)
