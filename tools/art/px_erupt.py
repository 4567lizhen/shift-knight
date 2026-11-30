"""第二关圆池喷发的「爆」那一下（锻造室会话 2026-11-29 来要；Jacky 嫌代码画的喷发难看——「中间这个大泡是什么鬼？浪的顶上还有个圆形球体？
这完全不符合物理学……去 Pixel Lab 上生成就可以了」，锻造室的方案「憋和落用代码、爆的那一下出逐帧图」他回「可以，按这个做」）。

要的：forge_px_erupt，12 帧、12 fps、不循环；每帧 160×176，喷发中心（池面上那一点）在 (80, 150)；俯角同骑士，池面上的东西压扁成约 0.45 的椭圆，
往上冲的东西竖直；透明底、不描边、自己发光（和 forge_px_ladle_splash 同一种画法）；颜色只用铁水那 8 档。
照真实的熔岩湖冒大泡：气泡顶着表层拱起 → 表层撕开、碎片冠状甩出去 → 空腔塌回去时中间冲起一股喷流，越往上越细、断成一串铁水滴（柱顶不顶球）
→ 落回去、荡成一圈圈涟漪、淡掉。

做法：
  bulge  第 1 帧：池面拱起一块、裂开几道白热的缝（generate-image-v2，84×56 一批 9 张，风格图 = 浇铁水落点那张溅花）
  anim   拱起那张摆到 160×176 画布的 (80,150)，animate-pixminimax 往后出（第 0 帧 = 原图），挑 12 帧

    python tools/art/px_erupt.py gen bulge [种子]
    python tools/art/px_erupt.py sheet bulge
    python tools/art/px_erupt.py anim <候选文件名> [种子] [帧数] [动作]
    python tools/art/px_erupt.py export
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
import px_forge_edge as E  # noqa: E402

ROOT = E.ROOT
ASSETS = E.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'erupt'
MOLTEN = ['#160a08', '#2a110c', '#4e170d', '#8a240f', '#c8481a', '#f08a2a', '#ffd27a', '#fff3c8']
W, H, CX, CY = 160, 176, 80, 150

JOBS = {
    'bulge': (84, 56,
              'on the surface of a glowing orange molten iron pool, seen from above at a three-quarter top-down angle: a big gas bubble pushes the molten '
              'surface up from below into one irregular lumpy hump of molten iron (not a smooth round ball), its stretched skin splitting along a few '
              'white-hot cracks, darker red folds at its base, a flattened ring of ripples around its base and two or three small droplets. Only the hump, '
              'the ripples and the droplets are drawn: the pool surface around them is transparent. Transparent background, no outline. Pixel art, flat colors.'),
    # 9971 一批太暗（棕红一坨，像面团 / 石头）、太高：改成又低又宽、和池面一样亮
    'swell': (64, 40,
              'a low, wide swelling on the surface of a bright glowing molten iron pool, seen from above at a three-quarter top-down angle: the bright orange '
              'molten surface bulges up into an irregular low mound, much wider than tall (not a ball, not a rock), as a big gas bubble rises under it; its '
              'stretched skin glows hotter, bright yellow and white-hot along a few tearing cracks; thin dark red lines only where the surface folds; a '
              'flattened ring of bright ripples around its base. Glowing hot liquid colors: bright orange, yellow, white. Only the mound and the ripples are '
              'drawn, the pool around them is transparent. Transparent background, no black outline. Pixel art, flat colors.'),
    # 2026-11-29 锻造室：池面 / 液面是正俯视的（圆池本身就是正圆），贴着液面的涟漪要正圆，往上的冠、喷流、铁水滴照 45° 画。
    # 原来那版的涟漪是压扁的（照需求写的 0.45 画的）。重做：往上的部分重出一段不带涟漪的（mound → anim nofx），涟漪另出一层正圆的（rings）再叠
    'mound': (64, 40,
              'a low, wide swelling on the surface of a bright glowing molten iron pool, seen from above at a three-quarter top-down angle: the bright orange '
              'molten surface bulges up into an irregular low mound, much wider than tall (not a ball, not a rock), as a big gas bubble rises under it; its '
              'stretched skin glows hotter, bright yellow and white-hot along a few tearing cracks; thin dark red lines only where the surface folds. '
              'Only the mound itself: no ripples, no rings, no splash around it. Glowing hot liquid colors: bright orange, yellow, white. '
              'Transparent background, no black outline. Pixel art, flat colors.'),
    'rings': (64, 64,
              'concentric ripple rings spreading on the surface of a glowing molten iron pool, seen straight from directly above so every ring is a perfect '
              'circle (not an ellipse): three thin bright yellow and orange rings with dark red edges, evenly spaced, the middle and the gaps between the '
              'rings are empty and transparent. Only the rings, transparent background, no outline. Pixel art, flat colors.'),
}
MOTION = {
    'full': 'the molten bubble bursts: the hump of molten iron tears open and its skin breaks into ragged glowing sheets flung up and outward in a crown '
            'splash that shatters into droplets of many sizes; as the crown collapses a single jet of molten iron shoots straight up from the center '
            'toward the top of the image, thinning as it rises and breaking into a string of droplets, the top droplet flying off first; then everything '
            'falls back down into the pool and spreads out as flattened rings of ripples that fade away until almost nothing is left',
    # 9981 三段喷流都只有 3–4 格宽，游戏里像一根细棍、不够猛：要一股粗的
    'thick': 'the molten bubble bursts violently: the hump of molten iron tears open and its skin breaks into ragged glowing sheets flung up and outward '
             'in a crown splash that shatters into droplets of many sizes; as the crown collapses a thick powerful column of molten iron, nearly as wide '
             'as the burst bubble, surges straight up from the center toward the top of the image, narrowing as it rises and tearing apart at its top '
             'into a string of big droplets of different sizes, the top droplet flying off first, never a round ball on top of the column; then the column '
             'falls back down into the pool and spreads out as flattened rings of ripples that fade away until almost nothing is left',
    'nofx': 'the molten bubble bursts: the hump of molten iron tears open and its skin breaks into ragged glowing sheets flung up and outward in a crown '
            'splash that shatters into droplets of many sizes; as the crown collapses a single jet of molten iron shoots straight up from the center '
            'toward the top of the image, thinning as it rises and breaking into a string of droplets, the top droplet flying off first; then everything '
            'falls back down into the pool and is gone. Draw no ripples and no rings on the pool surface at all',
    'round': 'the molten bubble bursts: the hump of molten iron tears open and its skin breaks into ragged glowing sheets flung up and outward in a '
             'crown splash that shatters into droplets of many sizes; as the crown collapses a single jet of molten iron shoots straight up from the '
             'center toward the top of the image, thinning as it rises and breaking into a string of elongated teardrop-shaped droplets of different '
             'sizes (not round beads, no ball on top of the jet), the top droplet flying off first; then '
             'everything falls back down into the pool and spreads out as rings of ripples that fade away. Only glowing orange, yellow and dark red, no grey. The ripple rings lie flat on the pool '
             'surface, seen from directly above: they are perfect circles, never squashed into ellipses',
    'ring': 'the circular ripple rings slowly expand outward and fade, new thin rings appear in the middle; every ring stays a perfect circle seen '
            'from directly above; nothing else moves',
}


def _style():
    """浇铁水落点那张溅花的第 2 帧（同一种画法）。"""
    sp = Image.open(ASSETS / 'art' / 'forge' / 'forge_ladle_splash.png').convert('RGBA')
    fw = 64
    return sp.crop((2 * fw, 0, 3 * fw, sp.height))


def gen(name, seed='9971'):
    OUT.mkdir(parents=True, exist_ok=True)
    w, h, desc = JOBS[name]
    st = _style()
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'target_palette': {'colors': MOLTEN, 'name': 'forge_molten8'},
            'style_image': {'image': E.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True}}
    before = P.generations_left()
    ims = E._v2(body, f'erupt_{name}_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def sheet(name):
    fs = sorted(OUT.glob(f'gen_{name}_*.png'), key=lambda p: (p.stem.rsplit('_', 2)[1], int(p.stem.rsplit('_', 1)[1])))
    if not fs:
        raise SystemExit('没有候选')
    ims = [Image.open(f).convert('RGBA') for f in fs]
    z = 4
    cols = max(1, min(len(ims), 1600 // (ims[0].width * z + 12)))
    cw, ch = ims[0].width * z + 12, ims[0].height * z + 22
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new('RGBA', (cw * cols + 12, ch * rows + 12), (70, 74, 90, 255))
    d = ImageDraw.Draw(sh)
    for i, (f, im) in enumerate(zip(fs, ims)):
        x, y = 12 + (i % cols) * cw, 12 + (i // cols) * ch
        sh.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x, y))
        d.text((x, y + im.height * z + 4), '_'.join(f.stem.rsplit('_', 2)[1:]), fill=(255, 255, 255))
    p = OUT / f'_sheet_{name}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size, len(ims), '张')


def _alpha(im):
    a = np.asarray(im.convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    return a


def first_frame(pick):
    """拱起那张按外框裁出来，横向中线对 x=80；它脚下那圈涟漪的中心（外框最下面往上 0.45×宽/2 的地方……按外框底边往上 ry）对 y=150。"""
    a = _alpha(Image.open(OUT / pick))
    ys, xs = np.where(a[..., 3] > 0)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape[:2]
    ry = int(round(w * 0.45 / 2))                      # 涟漪椭圆的半高
    if 'mound' in pick:                                 # 不带涟漪的拱起：底边那一圈（45° 画的底，半高约宽的 0.1）的中心对 (80,150)
        ry = int(round(w * 0.1))
    c = np.zeros((H, W, 4), np.uint8)
    x0, y0 = CX - w // 2, CY + ry - h
    c[y0:y0 + h, x0:x0 + w] = a
    return Image.fromarray(c)


def anim(pick, seed='9981', frames='12', motion='full'):
    import px_mach_rig as R
    c = first_frame(pick)
    body = {'first_frame': R.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[motion], 'subject_description': 'a bursting bubble of glowing molten iron on the surface of a molten iron pool',
            'view': 'high top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{motion}_{Path(pick).stem}_{seed}_{frames}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    P.log_usage('/animate-pixminimax', {'pick': pick, 'seed': int(seed), 'frames': int(frames)}, {'frames': len(imgs)}, f'圆池喷发 {motion}')
    print('动画', len(imgs), '帧 →', out.relative_to(ROOT), '；余额', before, '→', P.generations_left(),
          '' if imgs else json.dumps(lr, ensure_ascii=False)[:200], flush=True)
    if imgs:
        strip_of(out)


def strip_of(out):
    out = Path(out)
    fs = [Image.open(p).convert('RGBA') for p in sorted(out.glob('[0-9][0-9].png'))]
    z = 2
    cols = min(len(fs), 9)
    rows = (len(fs) + cols - 1) // cols
    hh = fs[0].height
    cw, ch = W * z + 8, hh * z + 24
    sh = Image.new('RGBA', (cols * cw + 8, rows * ch + 8), (70, 74, 90, 255))
    d = ImageDraw.Draw(sh)
    for i, f in enumerate(fs):
        x, y = 8 + (i % cols) * cw, 8 + (i // cols) * ch
        sh.alpha_composite(f.resize((f.width * z, f.height * z), Image.NEAREST), (x, y))
        d.line((x + CX * z - 6, y + CY * z, x + CX * z + 6, y + CY * z), fill=(0, 255, 255))
        d.text((x, y + hh * z + 4), f'{i:02d}', fill=(255, 255, 255))
    p = OUT / f'_{out.name}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size)




# ───────────────────────── 正圆涟漪版（画布加高） ─────────────────────────
# 正圆涟漪半径 30–50 格，中心下面 26 格放不下：画布加高到 160×208（中心还在 (80,150)，下面留 58 格）。
# 第 0 帧 = 不带涟漪的拱起（mound）叠在正圆涟漪（rings）上，让模型从正圆开始往后画
H2 = 208


def first_round(mound, rings):
    c = np.zeros((H2, W, 4), np.uint8)
    r = _alpha(Image.open(OUT / rings))
    ys, xs = np.where(r[..., 3] > 0)
    r = r[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    rh, rw = r.shape[:2]
    y0, x0 = CY - rh // 2, CX - rw // 2
    sub = c[y0:y0 + rh, x0:x0 + rw]
    m = r[..., 3] > 0
    sub[m] = r[m]
    a = _alpha(Image.open(OUT / mound))
    ys, xs = np.where(a[..., 3] > 0)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape[:2]
    ry = int(round(w * 0.1))
    y0, x0 = CY + ry - h, CX - w // 2
    sub = c[y0:y0 + h, x0:x0 + w]
    m = a[..., 3] > 0
    sub[m] = a[m]
    return Image.fromarray(c)


def anim_round(mound, rings, seed='9983', frames='12'):
    import px_mach_rig as R
    c = first_round(mound, rings)
    tag = f'{Path(mound).stem}+{Path(rings).stem}'
    c.save(OUT / f'_first_round_{tag}.png')
    body = {'first_frame': R.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION['round'], 'subject_description': 'a bursting bubble of glowing molten iron on the surface of a molten iron pool',
            'view': 'high top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_round_{tag}_{seed}_{frames}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    P.log_usage('/animate-pixminimax', {'tag': tag, 'seed': int(seed)}, {'frames': len(imgs)}, '圆池喷发 正圆涟漪版')
    print('动画', len(imgs), '帧 →', out.relative_to(ROOT), '；余额', before, '→', P.generations_left(), flush=True)
    if imgs:
        strip_of(out)


# ───────────────────────── 导出 ─────────────────────────
# 9981 那段（9972_9 拱起 → full 动作）：冠最好看、断开的铁水滴是长短不一的水滴形、柱顶没有球。thick 三段柱子像一根实心尖牙、断开时串成一串圆珠子（正是 Jacky 嫌的「柱顶顶球」），不用。
# 13 帧去掉第 10 帧（淡出那几帧里最像前后两帧的一张）
PICK = ('anim_full_gen_swell_9972_9_9981_12', [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12])


# 池子满了（会喷的时候）是亮黄色的；原色的冠偏橙、里面一圈深棕，在游戏里比池子还暗、发脏（溅起来的铁水不该比池子冷）。
# 整体往亮调一档（只换色板、不改画）：最暗两档留着当边，其余每档换成亮一档的。原色那版在 raw 的 _orig 里留着
UP1 = {'#4e170d': '#8a240f', '#8a240f': '#c8481a', '#c8481a': '#f08a2a', '#f08a2a': '#ffd27a', '#ffd27a': '#fff3c8'}


def _up1(a):
    b = a.copy()
    for k, v in UP1.items():
        c = tuple(int(k[i:i + 2], 16) for i in (1, 3, 5))
        m = (a[..., 0] == c[0]) & (a[..., 1] == c[1]) & (a[..., 2] == c[2]) & (a[..., 3] > 0)
        b[m, :3] = [int(v[i:i + 2], 16) for i in (1, 3, 5)]
    return b


def export():
    import px_kit as K
    import px_spire_export as X
    run, idx = PICK
    fs = []
    for i in idx:
        a = _alpha(Image.open(OUT / run / f'{i:02d}.png'))
        assert a.shape[:2] == (H, W), a.shape
        fs.append(_up1(X.snap(a, MOLTEN)))
    bad = []
    for k, f in enumerate(fs):
        r = X.qc(f)
        if any(r[q] for q in ('small_holes', 'strays', 'parts')):
            bad.append(k)
            print('  质检', k, {q: v for q, v in r.items() if v})
    sheet_ = np.concatenate(fs, axis=1)
    p = ASSETS / 'art' / 'forge' / 'forge_erupt.png'
    Image.fromarray(sheet_).save(p, optimize=True)
    print('→', p.relative_to(ROOT), sheet_.shape[1], '×', sheet_.shape[0], len(fs), '帧')
    K.set_entries([{
        'id': 'forge_px_erupt', 'type': 'spritesheet', 'path': 'art/forge/forge_erupt.png', 'frameWidth': W, 'frameHeight': H,
        'frames': len(fs), 'fps': 12, 'loop': False, 'displayHeight': H * 2, 'origin': [0.5, round(CY / H, 3)], 'pixelArt': True, 'status': 'sample',
        'note': f'每帧 {W}×{H}，{len(fs)} 帧、12 fps、不循环（约 1 秒）。第二关圆池喷发「爆」的那一下：池心拱起、裂开 → 表层撕开甩成一圈铁水冠 → 冠塌下去、中间冲起一股铁水，'
                '越往上越细、断成一串铁水滴（柱顶没有球）→ 铁水滴落回去、荡成一圈圈涟漪、淡掉（最后一帧只剩淡淡的涟漪）。锚点 = 喷发中心（池面上那一点，画布第 150 行中间）。'
                '透明底，只用铁水 8 档颜色（整体比出图时亮一档，和池满时的亮黄池面一样亮，靠深色边勾形），画在光照上面（不受环境光压暗）。憋和落由代码做。'
                f'质检报第 {bad} 帧：小洞是一圈圈涟漪之间 1–3 格的空当（透出池面），散点 / 断块是飞出去的铁水滴和断开的涟漪，没描边是特效本来就不描（同浇铁水那张溅花），都是故意的。'
                '2026-11-29 Jacky 看了代码画的喷发：「中间这个大泡是什么鬼？浪的顶上还有个圆形球体？这完全不符合物理学……去 Pixel Lab 上生成」；'
                '锻造室的方案「憋和落用代码、爆的那一下出逐帧图」他回「可以，按这个做」。做法见 tools/art/px_erupt.py'}])



# ───────────────────────── 正圆涟漪版导出（锻造室 2026-11-29 选 A：画布 160×208，中心还在 (80,150)） ─────────────────────────
# 9987：涟漪从头到尾正圆、往外荡开；冠一圈尖的；喷流细、断成长短不一的水滴形铁水滴、柱顶没有球。
# 别的几段：9988 后几帧涟漪又被压扁；9986 冠像一朵花；9985 后几帧圈又黑又粗；9983 / 9984 冠里冒灰、喷流顶上串圆珠子。13 帧去掉第 10 帧（淡出时和前后最像）
PICK_ROUND = ('anim_round_gen_mound_9973_14+gen_rings_9974_10_9987_12', [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12])


def ring_radius(f):
    """最外那圈涟漪的半径：只看中心以下（冠和飞着的铁水滴多在上面），按到中心的距离数格子，一圈上 ≥ 6 格的最大半径（零星铁水滴不算）。"""
    ys, xs = np.where(f[..., 3] > 0)
    m = ys >= CY
    h = np.bincount(np.round(np.hypot(xs[m] - CX, ys[m] - CY)).astype(int))
    rings = [r for r in range(len(h)) if h[r] >= 6]
    return int(max(rings)) if rings else 0


def export_round():
    import px_kit as K
    import px_spire_export as X
    run, idx = PICK_ROUND
    fs = []
    for i in idx:
        a = _alpha(Image.open(OUT / run / f'{i:02d}.png'))
        assert a.shape[:2] == (H2, W), a.shape
        fs.append(_up1(X.snap(a, MOLTEN)))
    bad = [k for k, f in enumerate(fs) if any(X.qc(f)[q] for q in ('small_holes', 'strays', 'parts'))]
    radii = [ring_radius(f) for f in fs]
    print('每帧最外圈半径', radii)
    sheet_ = np.concatenate(fs, axis=1)
    p = ASSETS / 'art' / 'forge' / 'forge_erupt.png'
    Image.fromarray(sheet_).save(p, optimize=True)
    print('→', p.relative_to(ROOT), sheet_.shape[1], '×', sheet_.shape[0], len(fs), '帧')
    K.set_entries([{
        'id': 'forge_px_erupt', 'type': 'spritesheet', 'path': 'art/forge/forge_erupt.png', 'frameWidth': W, 'frameHeight': H2,
        'frames': len(fs), 'fps': 12, 'loop': False, 'displayHeight': H2 * 2, 'origin': [0.5, round(CY / H2, 3)], 'pixelArt': True, 'status': 'sample',
        'rings': {'r': radii},
        'note': f'每帧 {W}×{H2}，{len(fs)} 帧、12 fps、不循环（约 1 秒）。第二关圆池喷发「爆」的那一下：池心拱起 → 表层撕开甩成一圈冠 → 冠塌下去、中间冲起一股铁水，'
                '越往上越细、断成一串铁水滴 → 铁水滴落回去、池面荡开一圈圈涟漪、淡掉。贴着池面的涟漪是正圆（池面正俯视），往上冲的冠、喷流、铁水滴按约 45° 画。'
                f'锚点 = 喷发中心（池面上那一点，画布第 {CY} 行中间）。rings.r = 每帧最外那圈涟漪的半径（美术像素，屏幕 ×2；第 1–8 帧冠底下的圈会被冠挡掉一部分，以第 9–12 帧为准），池面大涟漪从最后几帧的半径往外接。'
                '透明底，只用铁水 8 档颜色（整体比出图时亮一档，和池满时的亮黄池面一样亮），画在光照上面。憋和落由代码做。'
                f'质检报第 {bad} 帧：小洞是涟漪圈之间的空当（透出池面），散点 / 断块是飞出去的铁水滴和断开的涟漪，没描边是特效本来不描，都是故意的。'
                '2026-11-29 Jacky 看了代码画的喷发：「中间这个大泡是什么鬼？浪的顶上还有个圆形球体？这完全不符合物理学……去 Pixel Lab 上生成」；'
                '锻造室的方案「憋和落用代码、爆的那一下出逐帧图」他回「可以，按这个做」。第一版涟漪画扁了（照需求写的 0.45），锻造室指出池面正俯视、要正圆，'
                '重出：第 0 帧 = 拱起叠在正圆涟漪上，模型一路保持正圆。做法见 tools/art/px_erupt.py'}])


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    if cmd == 'gen':
        gen(*args)
    elif cmd == 'sheet':
        sheet(*args)
    elif cmd == 'anim':
        anim(*args)
    elif cmd == 'strip':
        strip_of(*args)
    elif cmd == 'export':
        export()
    elif cmd == 'round':
        anim_round(*args)
    elif cmd == 'export_round':
        export_round()
