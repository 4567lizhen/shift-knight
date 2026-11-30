"""MK II 的弹药和爆炸（2026-11-30 锻造室会话的美术请求：`锻造室-2026-11-30-MKII弹药和爆炸-美术请求.md`；
Jacky 点头「写清单发给美术」，颜色定了「用铁水橙」：尾焰、爆炸和 MK II 发射那团火、这一关铁水同一组色，最亮只到浅黄、不发白，纯白留给骑士）。

造型：中世纪疯狂机械——锈红铁皮、黄铜箍、铆钉、煤烟；1 格纯黑边；空中的东西按骑士的约 45° 斜俯视，地上的痕迹 90°。

    python tools/art/px_mk2_ammo.py gen <件> [种子]      # 样图候选：missile_up / missile_down / bullet / rocket_e / blast
    python tools/art/px_mk2_ammo.py sheet <件>          # 候选拼一张（洋红底，看得出漏不漏）
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_impact_fx as F  # noqa: E402
import px_mach_rig as MR  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = F.ROOT
ASSETS = F.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'mk2_ammo'
MOLTEN = ['#4a1206', '#7a1e08', '#c8481a', '#f08a2a', '#ffd27a']          # 这一关的铁水（最亮 #ffd27a，不发白）
SMOKE = ['#14151b', '#262933', '#3c4150', '#5a6170']                       # 煤烟
PAL_AMMO = list(dict.fromkeys(['#000000'] + PAL.hexes('base') + MOLTEN + SMOKE))
VIEW = 'seen from a high 3/4 top-down view, '
TAIL = ' 1-pixel black outline, pixel art, clean simple shading, nothing else, transparent background'

JOBS = {
    'missile_up': ((16, 32), True,
                   'one small medieval iron missile flying straight up, nose pointing to the top of the image, ' + VIEW +
                   'a riveted rust-red iron cylinder with one brass band, a blunt dark iron nose cone on top, three small iron fins at its tail, '
                   'a short orange flame with a pale yellow core shooting down out of its tail.' + TAIL),
    'missile_down': ((16, 32), True,
                     'one small medieval iron missile falling straight down, nose pointing to the bottom of the image, ' + VIEW +
                     'a riveted rust-red iron cylinder with one brass band, a blunt dark iron nose cone at the bottom, three small iron fins at its '
                     'top end, a short orange flame with a pale yellow core trailing up out of its tail.' + TAIL),
    'bullet': ((16, 16), True,
               'one tiny round red-hot iron shot, a small glowing ball: pale yellow centre, orange around it, dark red rim. Very small and simple, '
               'a perfect round dot shape.' + TAIL),
    'rocket_e': ((32, 16), True,
                 'one short fat medieval iron rocket flying to the right, nose pointing right, ' + VIEW +
                 'a riveted rust-red iron tube with a brass ring behind its blunt dark iron nose, small fins at its back end, an orange flame '
                 'with a pale yellow core and a small puff of dark coal smoke shooting out of its tail to the left.' + TAIL),
    'blast': ((128, 96), True,
              'one big explosion at its peak, ' + VIEW + 'a rolling fireball billowing upward from one point on the ground: pale yellow '
              'core, molten orange flames around it, dark red at the edges, thick black coal smoke puffs rolling out of its top and sides, a few '
              'small dark iron shards flying out, and a flat ring of dust and fire spreading on the ground around its base. No white.' + TAIL),
    # 第一批导弹（16×32、喂 MK II 当参考）全画成胖胖的火药桶，占满 16 格宽 → 画布收窄、喂选中的那支火箭当参考，导弹和火箭一家
    'missile_down2': ((16, 32), True,
                      'one slender medieval iron missile falling straight down, nose pointing to the bottom of the image, ' + VIEW +
                      'a thin riveted rust-red iron tube with a brass ring behind its pointed dark iron nose, small iron fins at its top end, a short '
                      'orange flame with a pale yellow core trailing up out of its tail. Slim and long, only half as wide as the image, much taller than wide.' + TAIL),
}
STYLE_ROCKET = 'rocket_e_9801/00.png'


def style():
    """画法参考：MK II 步行机发射导弹那段动作的第 0 帧（锈红铁皮、黄铜、肩上发射口的橙火）"""
    M = MR.manifest()
    e = M['mk2_walker_missile']
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    im = sh.crop((0, 0, e['frameWidth'], e['frameHeight']))
    return im.crop(im.getbbox())


def gen(name, seed='9801'):
    (w, h), outline, desc = JOBS[name]
    st = Image.open(OUT / STYLE_ROCKET).convert('RGBA') if name.endswith('2') or name == 'rblast' else style()
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': F.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': outline, 'detail': True, 'shading': True},
            'target_palette': {'colors': PAL_AMMO, 'name': 'mk2 ammo'}}
    F.OUT = OUT
    OUT.mkdir(parents=True, exist_ok=True)
    d = OUT / f'{name}_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    for i, im in enumerate(F._v2(body, f'mk2_{name}_{seed}')):
        im.save(d / f'{i:02d}.png')


def sheet(name, seed='9801'):
    import cv2
    import px_spire_export as X
    d = OUT / f'{name}_{seed}'
    fs = sorted(d.glob('[0-9][0-9].png'))
    ims = [Image.open(f).convert('RGBA') for f in fs]
    w, h = ims[0].size
    z = max(2, min(10, 160 // max(w, h)))
    cols = 8 if w <= 32 else 4
    cw, ch = w * z + 8, h * z + 22
    sh = Image.new('RGBA', (cw * cols + 8, ch * (-(-len(ims) // cols)) + 8), (200, 60, 200, 255))
    dr = ImageDraw.Draw(sh)
    for i, (f, im) in enumerate(zip(fs, ims)):
        a = np.asarray(im).copy()
        a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
        a[a[..., 3] == 0] = 0
        op = a[..., 3] > 0
        pad = np.pad((~op).astype(np.uint8), 1, constant_values=1)
        cv2.floodFill(pad, None, (0, 0), 2)
        holes = int((pad[1:-1, 1:-1] == 1).sum())
        q = X.qc(a)
        bad = (['洞'] if holes else []) + (['散点'] if q['strays'] else []) + (['断块'] if q['parts'] else []) + (['缺边'] if q['no_outline'] > 3 else [])
        x, y = 8 + (i % cols) * cw, 8 + (i // cols) * ch
        sh.alpha_composite(Image.fromarray(a).resize((w * z, h * z), Image.NEAREST), (x, y))
        dr.text((x, y + h * z + 4), f'{i:02d} ' + ' '.join(bad), fill=(255, 255, 255))
    p = OUT / f'_sheet_{name}_{seed}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size)



# ───────────────────────── 全套（Jacky 看了样图：「可以，出全套」） ─────────────────────────
JOBS.update({
    'missile_up2': ((16, 32), True,
                    'one slender medieval iron missile flying straight up, nose pointing to the top of the image, ' + VIEW +
                    'a thin riveted rust-red iron tube with a brass ring behind its pointed dark iron nose, small iron fins at its bottom end, a short '
                    'orange flame with a pale yellow core shooting down out of its tail. Slim and long, only half as wide as the image, much taller than wide.' + TAIL),
    'smoke': ((16, 16), True,
              'one small puff of dark grey coal smoke, a round billowing little cloud with a slightly lighter top, ' + VIEW + 'soft simple shapes.' + TAIL),
    'rblast': ((96, 72), True,
               'one explosion at its peak, ' + VIEW + 'a rolling fireball billowing upward from one point on the ground: pale yellow core, molten '
               'orange flames around it, dark red at the edges, black coal smoke puffs rolling out of its top, a few small dark iron shards flying out, '
               'and a flat ring of dust and fire on the ground around its base. No white.' + TAIL),
})
MOTION = {
    'flame': 'the flame and the little smoke at the tail flicker and flutter, the body itself stays completely still',
    'bullet': 'the red-hot iron shot glows and flickers slightly, it keeps the same size, shape and position',
    'blast': 'the fireball keeps rolling upward and burns out, the black smoke rises, spreads and thins out, the dust ring on the ground settles, '
             'until only a few small wisps of smoke are left',
    'smoke': 'the little puff of smoke swells a bit, then breaks apart into smaller wisps that thin out and vanish',
}
DIRS = ['south', 'south-east', 'east', 'north-east', 'north', 'north-west', 'west', 'south-west']


def _job(endpoint, body, tag):
    import io
    import base64
    import json as _json
    import pixellab as P
    r = P.call('POST', endpoint, body, timeout=300)
    res = MR.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    if res.get('status') != 'completed':
        raise SystemExit(tag + ' 失败 ' + _json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    P.log_usage(endpoint, {'name': tag}, {'n': len(imgs)}, f'MK II 弹药 {tag}')
    return [Image.open(io.BytesIO(base64.b64decode(i.get('base64') if isinstance(i, dict) else i))) for i in imgs]


def anim(tag, src, motion, frames='4', loop='1', pad='4', seed='9811'):
    """逐帧（animate-pixminimax，第 0 帧 = 原图）；loop=1 时最后一帧也给原图，首尾接得上。src = OUT 下的相对路径"""
    im = Image.open(OUT / src).convert('RGBA')
    q = int(pad)
    c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
    c.alpha_composite(im, (q, q))
    body = {'first_frame': F.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[motion], 'view': 'high top-down', 'direction': 'south'}
    if loop == '1':
        body['last_frame'] = F.b64(c)
    out = OUT / f'anim_{tag}'
    out.mkdir(parents=True, exist_ok=True)
    ims = _job('/animate-pixminimax', body, tag)
    for i, f in enumerate(ims):
        f.save(out / f'{i:02d}.png')
    print(tag, len(ims), '帧', flush=True)


def rotations(src='rocket_e_9801/00.png', canvas='48', seed='9821'):
    """火箭 8 个朝向：朝东那张放在 canvas×canvas 正中 → generate-8-rotations-v3（交回来的顺序不一定对，要逐张看）"""
    im = Image.open(OUT / src).convert('RGBA')
    im = im.crop(im.getbbox())
    n = int(canvas)
    c = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    c.alpha_composite(im, ((n - im.width) // 2, (n - im.height) // 2))
    body = {'first_frame': F.b64(c), 'first_frame_direction': 'east', 'no_background': True, 'seed': int(seed),
            'description': 'a short fat medieval iron rocket flying, a riveted rust-red iron tube with a brass ring, blunt dark iron nose, small fins, '
                           'an orange flame and a little dark smoke at its tail, seen from a high 3/4 top-down view'}
    out = OUT / f'rot_rocket_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for d, f in zip(DIRS, _job('/generate-8-rotations-v3', body, 'rocket 8 朝向')):
        f.save(out / f'{d}.png')
    print('火箭 8 朝向 →', out.relative_to(ROOT), flush=True)



# 第一次 8 朝向（rot_rocket_9821）交回来的顺序是乱的，逐张认出来的真朝向（文件名 → 真朝向）；东南、西南没画出来
ROT1 = {'south': 'east', 'south-east': 'north-east', 'north-east': 'north', 'north': 'north-west', 'west': 'west', 'south-west': 'south'}


def rotations_fill(seed='9822'):
    """把认出来的 6 个朝向当 direction_images 喂回去，只让它补东南、西南"""
    src = OUT / 'rot_rocket_9821'
    known = {real: Image.open(src / f'{f}.png').convert('RGBA') for f, real in ROT1.items()}
    body = {'first_frame': F.b64(known['east']), 'first_frame_direction': 'east', 'no_background': True, 'seed': int(seed),
            'view': 'high top-down', 'direction_images': {d: F.b64(im) for d, im in known.items() if d != 'east'},
            'description': 'a short fat medieval iron rocket flying, a riveted rust-red iron tube with a brass ring, blunt dark iron nose, small fins, '
                           'an orange flame and a little dark smoke at its tail, seen from a high 3/4 top-down view'}
    out = OUT / f'rot_rocket_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(_job('/generate-8-rotations-v3', body, 'rocket 补朝向')):
        f.save(out / f'{i}.png')
    print('火箭补朝向 →', out.relative_to(ROOT), flush=True)


MOTION.update({
    'blast2': 'the fireball rolls upward and slowly burns down into glowing embers, the black smoke clouds drift upward and slowly shrink into '
              'fewer, smaller round puffs that always keep solid rounded shapes with black outlines, the dust ring on the ground settles and fades '
              'from the outside in; no scattered dots or specks',
    'smoke2': 'the little round puff of smoke drifts up slightly and shrinks into a smaller puff, then into a tiny puff, keeping a solid rounded '
              'shape with a black outline the whole time; no scattered dots',
})
JOBS['smoke2'] = ((16, 16), True,
                  'one small round puff of black coal smoke, made of three or four bubbly round lobes like a little cloud, dark charcoal grey with a '
                  'slightly lighter grey top, ' + VIEW + 'soft simple rounded shapes, not a rock, not a stone.' + TAIL)
STYLE_SMOKE = ('blast_9801/03.png', (28, 0, 100, 46))           # 导弹爆炸关键帧里那团黑烟


def gen_smoke2(seed='9806'):
    (w, h), outline, desc = JOBS['smoke2']
    st = Image.open(OUT / STYLE_SMOKE[0]).convert('RGBA').crop(STYLE_SMOKE[1])
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': F.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': False, 'shading': True},
            'target_palette': {'colors': ['#000000'] + SMOKE + ['#75706b', '#96908a'], 'name': 'coal smoke'}}
    d = OUT / f'smoke2_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    F.OUT = OUT
    for i, im in enumerate(F._v2(body, f'mk2_smoke2_{seed}')):
        im.save(d / f'{i:02d}.png')



MOTION.update({
    'burst': 'a small glowing hot shot hits the ground and bursts: a bright flash quickly swells into a big rolling fireball with black smoke '
             'puffs and a ring of dust spreading on the ground',
    'smoke3': 'the little puff of smoke swells a bit, then splits into two smaller round puffs that drift apart, shrink and vanish; every puff keeps '
              'a solid rounded shape with a black outline',
})
GROUND = {'blast_9801/03.png': (64, 76), 'rblast_9805/02.png': (48, 58), 'spark_9851/17.png': (8, 8), 'legblast2_9877/03.png': (81, 116)}     # 爆炸关键帧里地上那圈的中心（落点）


def rise(tag, key, seed='9831', frames='4'):
    """爆炸起头：子弹那颗烧红的铁弹放在落点上 → 爆炸关键帧（给 last_frame），中间补帧 = 小火球炸开变大"""
    k = Image.open(OUT / key).convert('RGBA')
    if k.width < 32:                                   # 小图（子弹火花）四周留 4 格给火星飞
        c = Image.new('RGBA', (k.width + 8, k.height + 8), (0, 0, 0, 0))
        c.alpha_composite(k, (4, 4))
        k = c
    b = Image.open(OUT / 'bullet_9801/47.png').convert('RGBA')
    b = b.crop(b.getbbox())
    gx, gy = GROUND[key]
    if k.width < 40:
        gx, gy = gx + 4, gy + 4
    first = Image.new('RGBA', k.size, (0, 0, 0, 0))
    first.alpha_composite(b, (gx - b.width // 2, gy - b.height // 2))
    body = {'first_frame': F.b64(first), 'last_frame': F.b64(k), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True,
            'drift_threshold': 0.0, 'description': MOTION['burst'], 'view': 'high top-down', 'direction': 'south'}
    out = OUT / f'anim_{tag}'
    out.mkdir(parents=True, exist_ok=True)
    ims = _job('/animate-pixminimax', body, tag)
    for i, f in enumerate(ims):
        f.save(out / f'{i:02d}.png')
    print(tag, len(ims), '帧', flush=True)


ROT_FINAL = {'east': 0, 'north-east': 1, 'north': 2, 'north-west': 3, 'west': 4, 'south-west': 5, 'south': 6, 'south-east': 7}   # rot_rocket_9822 里第几张是哪个真朝向（逐张认的）



# ───────────────────────── 导出 ─────────────────────────
DUST = ['#1e1517', '#33231f', '#4a3229', '#5c2f22', '#6b4430', '#7d3f28', '#8a5a3b', '#3d3a3a', '#575250', '#75706b']
PAL_FIRE = list(dict.fromkeys(['#000000'] + MOLTEN + SMOKE + DUST))                       # 火、爆炸、尾烟：铁水几档 + 煤烟 + 尘土，没有发白的
PAL_BODY = [c for c in PAL_AMMO if c not in ('#ddd5c8', '#e9e2d4', '#f5cfa8', '#cfc5aa')]  # 弹体：去掉几个近白的
ART = ASSETS / 'art' / 'bosses' / 'mk2'
# (编号, [(文件夹, [帧])], 色板, 锚点规则, fps, 循环, 有没有发光层, 说明)
CLIPS = [
    ('mk2_fx_missile_up', [('anim_missile_up', [0, 1, 2, 3])], 'body', 'center', 12, True, True,
     '一阶段「整舱导弹」升空：细长锈红铁管、黄铜箍、黑铁尖头朝上、尾翼在下，尾焰往下喷，4 帧尾焰循环。锚点 = 弹身中心'),
    ('mk2_fx_missile_down', [('anim_missile_down', [0, 1, 2, 3])], 'body', 'nose_bottom', 12, True, True,
     '导弹落下：同一支导弹尖头朝下、尾翼和尾焰在上面（另画的，不是升空那张翻过来，受光方向对），4 帧尾焰循环。锚点 = 弹头尖（最下面那一格），落到落点正好扎在地上'),
    ('mk2_fx_bullet', [('anim_bullet', [0, 1, 2])], 'fire', 'center', 12, True, True,
     '机枪 / 扇形散射子弹：烧红的圆铁弹，不分方向，3 帧闪一闪。锚点 = 中心'),
    ('mk2_fx_rocket_smoke', [('anim_smoke_24', [0, 1, 2, 3, 4, 5])], 'fire', 'center', 10, False, False,
     '火箭尾烟一朵：一团黑煤烟鼓一下 → 分成两小团 → 缩小没了，6 帧一次性（逐帧散，不整体淡出）。锚点 = 中心'),
    ('mk2_fx_missile_blast', [('anim_blast_rise', [1, 2, 3, 4]), ('anim_blast_c', [1, 2, 3])], 'fire', ('ground', 'blast_9801/03.png'), 14, False, True,
     '导弹落地爆炸，7 帧一次性：落点一点火星 → 星形闪光 → 炸成火球、黑煤烟往上翻、地上一圈尘土（第 4 帧最大）→ 火烧下去、烟缩成几团（最后两帧地上那圈尘土剪掉了，它在原图里散成了一圈点线）。锚点 = 落点（地上那圈的中心）'),
    ('mk2_fx_rocket_blast', [('anim_rblast_rise', [1, 2, 3, 4]), ('anim_rblast_b', [1, 2, 3])], 'fire', ('ground', 'rblast_9805/02.png'), 14, False, True,
     '火箭落地爆炸，7 帧一次性，和导弹爆炸同一种画法、原生小一号。锚点 = 落点（地上那圈的中心）'),
]


def _clean(a, pal, min_px=3):
    import cv2
    a = a.copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 0).astype(np.uint8), 8)
    for j in range(1, n):
        if st[j, 4] < min_px:
            a[lab == j] = 0
    return F._snap(a, pal)


def _frames(parts, pal):
    out = []
    for folder, idx in parts:
        for i in idx:
            out.append(_clean(np.asarray(Image.open(OUT / folder / f'{i:02d}.png').convert('RGBA')), pal))
    return out


def _crop_common(frs, keep=None, pad=1):
    """全部帧的外框（加 pad），keep = 必须留在画布里的点（锚点）"""
    m = np.any([f[..., 3] > 0 for f in frs], axis=0)
    ys, xs = np.nonzero(m)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    if keep:
        x0, x1, y0, y1 = min(x0, keep[0]), max(x1, keep[0] + 1), min(y0, keep[1]), max(y1, keep[1] + 1)
    x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
    x1, y1 = min(frs[0].shape[1], x1 + pad), min(frs[0].shape[0], y1 + pad)
    return [f[y0:y1, x0:x1] for f in frs], (x0, y0)


def _glow(frs):
    out = []
    for f in frs:
        g = np.zeros_like(f)
        hot = F._is(f, MOLTEN[1:])          # 最暗那档 #4a1206 是烧过的结壳，不发光
        g[hot] = f[hot]
        out.append(g)
    return out


def _entry(eid, w, h, n, fps, loop, origin, note):
    e = {'id': eid, 'type': 'spritesheet', 'path': f'art/bosses/mk2/{eid}.png', 'frameWidth': w, 'frameHeight': h, 'frames': n, 'fps': fps,
         'displayHeight': h * 2, 'origin': origin, 'pixelArt': True, 'status': 'sample', 'note': note}
    if not loop:
        e['loop'] = False
    return e


TAIL_NOTE = ('。颜色：MK II 锈红铁皮、黄铜箍；火和爆炸是这一关铁水那几档（#7a1e08 #c8481a #f08a2a #ffd27a），最亮只到浅黄、不发白（Jacky 2026-11-30：「用铁水橙」）。'
             '1 格黑边，空中的东西按骑士的约 45° 斜俯视。2026-11-30 PixelLab 出（tools/art/px_mk2_ammo.py），锁色板、去掉 1–2 格的碎点，没改别的')


RING_CUT = {'mk2_fx_missile_blast': [5, 6], 'mk2_fx_rocket_blast': [5, 6]}   # 这几帧地上那圈尘土已经散成一圈稀稀拉拉的点线（落地溅开被说粗糙的那种），剪掉


def _cut_ring(f, gy):
    """落点那一带（gy-18 往下）的尘土色（最暗两档棕除外，烟的阴影里也有）剪掉，再去掉那一带剩下 ≤6 格的零星小块（尘土外面那圈黑边）。只剪不画"""
    import cv2
    f = f.copy()
    band = np.zeros(f.shape[:2], bool)
    band[max(0, gy - 18):] = True
    dust = F._is(f, DUST[2:] + SMOKE[2:]) & band
    f[dust] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats((f[..., 3] > 0).astype(np.uint8), 8)
    for j in range(1, n):
        if st[j, 4] <= 6 and band[lab == j].all():
            f[lab == j] = 0
    return f


def export(dry=''):
    import px_kit as K
    import px_spire_export as X
    ART.mkdir(parents=True, exist_ok=True)
    entries, report = [], []
    for eid, parts, pal, rule, fps, loop, glow, note in CLIPS:
        frs = _frames(parts, PAL_BODY if pal == 'body' else PAL_FIRE)
        keep = None
        if isinstance(rule, tuple):
            keep = GROUND[rule[1]]
            for k in RING_CUT.get(eid, []):
                frs[k] = _cut_ring(frs[k], keep[1])
        frs, (ox, oy) = _crop_common(frs, keep)
        h, w = frs[0].shape[:2]
        if rule == 'center':
            ys, xs = np.nonzero(frs[0][..., 3] > 0)
            ax, ay = (xs.min() + xs.max() + 1) / 2, (ys.min() + ys.max() + 1) / 2
        elif rule == 'nose_bottom':
            ys, xs = np.nonzero(frs[0][..., 3] > 0)
            ay = ys.max() + 1
            ax = xs[ys == ys.max()].mean() + 0.5
        else:
            ax, ay = keep[0] - ox + 0.5, keep[1] - oy + 0.5
        origin = [round(float(ax) / w, 4), round(float(ay) / h, 4)]
        qs = [X.qc(f) for f in frs]
        report.append((eid, len(frs), (w, h), origin, sum(q['strays'] for q in qs), sum(q['parts'] for q in qs), sum(q['small_holes'] for q in qs)))
        if dry:
            Image.fromarray(np.concatenate(frs, axis=1)).save(OUT / f'_dry_{eid}.png')
            continue
        Image.fromarray(np.concatenate(frs, axis=1)).save(ART / f'{eid}.png', optimize=True)
        entries.append(_entry(eid, w, h, len(frs), fps, loop, origin, note + TAIL_NOTE))
        if glow:
            Image.fromarray(np.concatenate(_glow(frs), axis=1)).save(ART / f'{eid}_glow.png', optimize=True)
            entries.append(dict(_entry(eid + '_glow', w, h, len(frs), fps, loop, origin,
                                       f'{eid} 的发光层：同帧大小、帧数、锚点，只有火（铁水那三档亮的），其余透明；画在光照上面'), path=f'art/bosses/mk2/{eid}_glow.png'))
    # 火箭：8 个方向 × 4 帧尾焰循环，同一张图。方向顺序：东、东南、南、西南、西、西北、北、东北（从东开始顺时针），第 k 个方向 = 第 4k–4k+3 帧
    order = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east']
    frs = []
    for d in order:
        frs += _frames([(f'anim_rocket_d{ROT_FINAL[d]}', [0, 1, 2, 3])], PAL_BODY)
    frs, (ox, oy) = _crop_common(frs, keep=(24, 24))
    h, w = frs[0].shape[:2]
    origin = [round((24 - ox) / w, 4), round((24 - oy) / h, 4)]
    qs = [X.qc(f) for f in frs]
    report.append(('mk2_fx_rocket', len(frs), (w, h), origin, sum(q['strays'] for q in qs), sum(q['parts'] for q in qs), sum(q['small_holes'] for q in qs)))
    if dry:
        Image.fromarray(np.concatenate(frs, axis=1)).save(OUT / '_dry_mk2_fx_rocket.png')
    else:
        Image.fromarray(np.concatenate(frs, axis=1)).save(ART / 'mk2_fx_rocket.png', optimize=True)
        Image.fromarray(np.concatenate(_glow(frs), axis=1)).save(ART / 'mk2_fx_rocket_glow.png', optimize=True)
        note = ('二阶段火箭：粗短锈红铁管、黄铜环、黑铁钝头、尾翼，尾巴喷火冒一点烟。8 个方向 × 4 帧尾焰循环，32 帧排一行：'
                '方向顺序 东、东南、南、西南、西、西北、北、东北（从东开始顺时针），第 k 个方向 = 第 4k 到 4k+3 帧；代码按飞行方向挑最近的那个方向播。'
                '锚点 = 火箭中心。8 个方向是 PixelLab generate-8-rotations-v3 从朝东那张出的（第一次东南、西南没画出来，把认出来的 6 个喂回去补的），'
                '只有 8 个、没有 16 个')
        e = _entry('mk2_fx_rocket', w, h, len(frs), 12, True, origin, note + TAIL_NOTE)
        e['directions'] = order
        e['framesPerDirection'] = 4
        entries.append(e)
        entries.append(dict(_entry('mk2_fx_rocket_glow', w, h, len(frs), 12, True, origin,
                                   'mk2_fx_rocket 的发光层：同帧大小、帧数、帧顺序、锚点，只有尾焰；画在光照上面'), path='art/bosses/mk2/mk2_fx_rocket_glow.png',
                            directions=order, framesPerDirection=4))
        K.set_entries(entries)
    for r in report:
        print(' ', r[0], r[1], '帧', r[2], 'origin', r[3], '散点', r[4], '断块', r[5], '小洞', r[6])



# ───────────────────────── 第二批 ─────────────────────────
GREEN = ['#000000', '#13240f', '#1f3d1a', '#2b5e22', '#3d8f2a', '#5fd13a', '#7cff4f', '#c8ff9e']   # 反应罐的绿（地上毒液同一条色板）
JOBS.update({
    'spark': ((16, 16), True,
              'a small burst of hot sparks where a bullet hits metal, ' + VIEW + 'a pale yellow flash in the centre with short orange sparks '
              'flying out in all directions. No white.' + TAIL),
    'muzzle': ((24, 24), True,
               'a glowing toxic green energy flare where a laser beam shoots out: a round bright green orb of light with a pale green core and '
               'short pointed rays around it, ' + VIEW + 'No white.' + TAIL),
    'lend': ((24, 24), True,
             'the spot where a toxic green laser beam hits the ground: a round flat splash of bright green light on the ground with a pale green '
             'core and a few small green sparks jumping up, ' + VIEW + 'No white.' + TAIL),
})
PALETTES = {'spark': PAL_FIRE, 'muzzle': GREEN, 'lend': GREEN}
MOTION.update({
    'spark': 'the little burst of sparks flies apart: the flash shrinks away and the sparks shoot outward and burn out',
    'glowloop': 'the green light pulses and flickers, its short rays flicker and turn, it keeps the same size and position',
})


def gen2(name, seed='9851'):
    (w, h), outline, desc = JOBS[name]
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'style_options': {'color_palette': False, 'outline': outline, 'detail': True, 'shading': True},
            'target_palette': {'colors': PALETTES[name], 'name': 'mk2 ' + name}}
    d = OUT / f'{name}_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    F.OUT = OUT
    for i, im in enumerate(F._v2(body, f'mk2_{name}_{seed}')):
        im.save(d / f'{i:02d}.png')



GREEN_HOT = ['#5fd13a', '#7cff4f', '#c8ff9e']
# 激光光束（代码一格格画）：横截面 8 格，从一边到另一边；三种样子按 A B A C 轮着换（每帧 1/12 秒）
LASER_XSECTION = {
    'A': ['#000000', '#3d8f2a', '#7cff4f', '#c8ff9e', '#c8ff9e', '#7cff4f', '#3d8f2a', '#000000'],
    'B': ['#000000', '#5fd13a', '#7cff4f', '#c8ff9e', '#c8ff9e', '#7cff4f', '#5fd13a', '#000000'],
    'C': ['#000000', '#2b5e22', '#5fd13a', '#7cff4f', '#7cff4f', '#5fd13a', '#2b5e22', '#000000'],
    'order': ['A', 'B', 'A', 'C'], 'fps': 12,
}
# (编号, [(文件夹, [帧])], 色板, fps, 循环, 去掉多小的碎块, 发光色, 说明)
CLIPS2 = [
    ('mk2_fx_hit_spark', [('anim_spark_rise', [3, 4]), ('anim_spark', [1])], 'fire', 16, False, 3, MOLTEN[1:],
     '子弹打中骑士 / 墙 / 护栏时炸一下，3 帧一次性：一点小闪光 → 炸开的火花团 → 火星往外飞。锚点 = 中心（打中的那一点）。'
     '颜色是铁水那几档（不发白）'),
    ('mk2_fx_laser_muzzle', [('anim_muzzle', [0, 1, 2, 3])], 'green', 12, True, 3, GREEN_HOT,
     '三阶段激光的枪口：反应罐那种毒绿的八角光球，4 帧一明一暗循环，圆的、不分方向。锚点 = 中心（光束从这里出去）'),
    ('mk2_fx_laser_end', [('anim_lend', [0, 1, 2, 3])], 'green', 12, True, 5, GREEN_HOT,
     '激光打到的地方：贴地一摊扁圆的绿光（90° 平贴），4 帧闪动循环，偶尔冒几根光刺。锚点 = 中心（光束落点）'),
]


def export2():
    import px_kit as K
    import px_spire_export as X
    entries = []
    for eid, parts, pal, fps, loop, min_px, hot, note in CLIPS2:
        frs = []
        for folder, idx in parts:
            for i in idx:
                frs.append(_clean(np.asarray(Image.open(OUT / folder / f'{i:02d}.png').convert('RGBA')), PAL_FIRE if pal == 'fire' else GREEN, min_px))
        frs, _ = _crop_common(frs)
        h, w = frs[0].shape[:2]
        ys, xs = np.nonzero(np.any([f[..., 3] > 0 for f in frs], axis=0))
        origin = [round(((xs.min() + xs.max() + 1) / 2) / w, 4), round(((ys.min() + ys.max() + 1) / 2) / h, 4)]
        glows = []
        for f in frs:
            g = np.zeros_like(f)
            m = F._is(f, hot)
            g[m] = f[m]
            glows.append(g)
        Image.fromarray(np.concatenate(frs, axis=1)).save(ART / f'{eid}.png', optimize=True)
        Image.fromarray(np.concatenate(glows, axis=1)).save(ART / f'{eid}_glow.png', optimize=True)
        tail = '。2026-11-30 PixelLab 出（tools/art/px_mk2_ammo.py），锁色板、去掉零星碎点，没改别的'
        if eid == 'mk2_fx_laser_muzzle':
            tail += ('。光束本身代码按像素画，横截面 8 格（从一边到另一边）：A = ' + ' '.join(LASER_XSECTION['A']) + '；B = ' + ' '.join(LASER_XSECTION['B']) +
                     '；C = ' + ' '.join(LASER_XSECTION['C']) + '；按 A B A C 轮着换，每帧 1/12 秒；两边那格黑 = 黑边，其余都画在光照上面')
        entries.append(_entry(eid, w, h, len(frs), fps, loop, origin, note + tail))
        entries.append(dict(_entry(eid + '_glow', w, h, len(frs), fps, loop, origin, f'{eid} 的发光层：同帧大小、帧数、锚点，只有亮的那几档，画在光照上面'),
                            path=f'art/bosses/mk2/{eid}_glow.png'))
        qs = [X.qc(f) for f in frs]
        print(' ', eid, len(frs), '帧', (w, h), 'origin', origin, '散点', sum(q['strays'] for q in qs), '断块', sum(q['parts'] for q in qs))
    K.set_entries(entries)



# ───────────────────────── 第二批大的三样（锻造室定了出法；半径按美术像素 = 清单里世界像素的一半） ─────────────────────────
STOMP = 150                       # 踩踏画布（照铁人砸地）；缝、灰尘圈最远约 65 格（半径 130 世界像素）


def stomp_sketch():
    """踩踏裂纹草图：先照铁人砸地第三版那种从一点往外的直折缝，中间再压三道 MK II 爪脚踩出的爪印（往前张开的三道粗黑楔子 + 后跟一道）"""
    from PIL import ImageDraw as D_
    import math
    im = F.crack_sketch(seed=8)
    d = D_.Draw(im)
    c = STOMP // 2
    BLACK, DARK, PALE = F.rgba('#14151b'), F.rgba('#1c1e26'), F.rgba('#8c94a2')
    for ang in (-35, 0, 35, 180):
        a = math.radians(ang - 90)
        L = 28 if ang != 180 else 14
        x1, y1 = c + math.cos(a) * L, c + math.sin(a) * L
        nx, ny = -math.sin(a), math.cos(a)
        w0 = 6 if ang != 180 else 7
        poly = [(c + nx * w0, c + ny * w0), (x1 + nx * 1.5, y1 + ny * 1.5), (x1 - nx * 1.5, y1 - ny * 1.5), (c - nx * w0, c - ny * w0)]
        d.polygon(poly, fill=BLACK)
        d.line([(c + nx * (w0 + 1), c + ny * (w0 + 1)), (x1 + nx * 2.5, y1 + ny * 2.5)], fill=PALE if nx + ny < 0 else DARK, width=1)
    return im                       # 中间不画圆（铁人砸地第二版中间那圈被画成了一只眼睛）


def gen_stomp(seed='9871'):
    sk = stomp_sketch()
    sk.save(OUT / 'stomp_sketch.png')
    st = F.deck_style()
    body = {'description': ('a riveted dark steel floor smashed by the stomp of a giant iron claw foot, seen straight from above, completely flat: three '
                            'deep claw gouges and a heel dent in the centre, straight jagged black cracks running outward from them exactly like the shape '
                            'reference, wide in the centre and tapering to hairline tips, a thin line of molten orange iron glowing deep inside the inner '
                            'cracks only. Only the cracks and gouges themselves, nothing else, no floor plates, transparent background between the cracks, '
                            'no outline around the image'),
            'image_size': {'width': STOMP, 'height': STOMP}, 'seed': int(seed), 'no_background': True,
            'reference_images': [{'image': F.b64(sk), 'size': {'width': STOMP, 'height': STOMP},
                                  'usage_description': 'the exact layout, length and thickness of the cracks and the claw gouges; everything between the cracks stays transparent'}],
            'style_image': {'image': F.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True},
            'target_palette': {'colors': list(dict.fromkeys(['#000000'] + F.FLOOR_PAL + F.MOLTEN)), 'name': 'mk2 stomp crack'}}
    d = OUT / f'stomp_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    F.OUT = OUT
    for i, im in enumerate(F._v2(body, f'mk2_stomp_{seed}')):
        im.save(d / f'{i:02d}.png')


JOBS.update({
    'dust': ((STOMP, STOMP), True,
             'a ring of grey-brown dust and grit blown outward along a steel floor by a heavy stomp, seen straight from above, completely flat: a thick '
             'round ring of billowing dust puffs about two thirds as wide as the image, empty in the middle, small bits of grit at its outer edge. '
             'Dull grey and brown dust, darker undersides.' + TAIL),
    'legblast': ((208, 160), True,
                 'one huge explosion at its peak, ' + VIEW + 'a giant rolling fireball billowing upward from the ground: pale yellow core, molten '
                 'orange flames around it, dark red at the edges, thick black coal smoke puffs rolling out of its top and sides, broken iron plates and '
                 'bolts flying out, a wide flat ring of dust and fire on the ground around its base. No white.' + TAIL),
    'pflash': ((96, 96), True,
               'one burst of toxic green energy at its peak, ' + VIEW + 'a round bright flash of green light from a glowing reactor core: pale green '
               'centre, bright green rays and short jagged arcs of energy shooting out in all directions, darker green at the edges. No white.' + TAIL),
})
PALETTES.update({'dust': list(dict.fromkeys(['#000000'] + SMOKE + DUST + ['#96908a', '#655f52', '#7f7766'])), 'legblast': PAL_FIRE, 'pflash': GREEN})



# 炸腿第一版按 208×160 出（一次 1 张），两张煤烟都顶到画布上沿、地上那圈被底边切平 → 168×132 一次 4 张，提示词写明四周留空
JOBS['legblast2'] = ((168, 132), True,
                     'one huge explosion at its peak, ' + VIEW + 'a giant rolling fireball billowing upward from the ground: pale yellow core, molten '
                     'orange flames around it, dark red at the edges, black coal smoke puffs rolling out of its top, broken iron bits flying out, a flat '
                     'ring of dust and fire on the ground around its base. The whole explosion fits completely inside the image with an empty margin on '
                     'every side, nothing touches the edges. No white.' + TAIL)
PALETTES['legblast2'] = PAL_FIRE
MOTION.update({
    'dust': 'the ring of dust keeps rolling outward a little and gets thinner, its puffs drift apart and shrink into fewer, smaller round puffs that '
            'keep solid rounded shapes with dark outlines, then they vanish; no scattered dots or specks',
    'pburst': 'a small glowing green orb of energy flares up and bursts into a big round flash of green light with jagged rays',
    'pfade': 'the big green flash shrinks back and fades: the rays pull in, the light shrinks to a small glowing core and goes out, keeping solid '
             'shapes; no scattered dots or specks',
})


def rise_from(tag, key, small, motion, frames='4', seed='9881'):
    """起头：small（小图，放在 key 正中）→ key（last_frame），补出「小的炸开变大」"""
    k = Image.open(OUT / key).convert('RGBA')
    s = Image.open(ROOT / small).convert('RGBA') if small.startswith('public') else Image.open(OUT / small).convert('RGBA')
    s = s.crop(s.getbbox())
    first = Image.new('RGBA', k.size, (0, 0, 0, 0))
    first.alpha_composite(s, ((k.width - s.width) // 2, (k.height - s.height) // 2))
    body = {'first_frame': F.b64(first), 'last_frame': F.b64(k), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True,
            'drift_threshold': 0.0, 'description': MOTION[motion], 'view': 'high top-down', 'direction': 'south'}
    out = OUT / f'anim_{tag}'
    out.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(_job('/animate-pixminimax', body, tag)):
        f.save(out / f'{i:02d}.png')
    print(tag, '起头', flush=True)



# ───────────────────────── 第二批大的三样：导出 ─────────────────────────
STOMP_PICK = 'stomp_9871/00.png'
STOMP_R = 66                       # 缝最远露到几格（伤害半径 130 世界像素 = 65 美术像素；原图最远伸到 81，外面几根缝尖不要）
STOMP_STEPS = (0.32, 0.56, 0.8, 1.0)
# 跪下炸腿最后两帧，地上那圈散成一根细线：落点那一带整块在带里的小连通块剪掉（这次那圈是铁水色，按颜色剪不掉，按「整块都在地上那一带」剪）
LEG_CUT = [5, 6]
# 两个圈（代码按像素画）：每帧从里到外的颜色，最外 / 最里一格黑 = 黑边
SHOCK_RING = [  # 跪下炸腿，半径 0 → 130 美术像素（260 世界像素），铁水色
    ['#000000', '#c8481a', '#f08a2a', '#ffd27a', '#ffd27a', '#f08a2a', '#c8481a', '#000000'],
    ['#000000', '#c8481a', '#f08a2a', '#ffd27a', '#f08a2a', '#c8481a', '#000000'],
    ['#000000', '#7a1e08', '#c8481a', '#f08a2a', '#c8481a', '#000000'],
    ['#000000', '#7a1e08', '#c8481a', '#7a1e08', '#000000'],
    ['#000000', '#7a1e08', '#7a1e08', '#000000'],
    ['#4a1206', '#4a1206'],
]
PULSE_RING = [  # 内核脉冲，半径 0 → 150 美术像素（300 世界像素），反应罐的绿
    ['#000000', '#3d8f2a', '#7cff4f', '#c8ff9e', '#c8ff9e', '#7cff4f', '#3d8f2a', '#000000'],
    ['#000000', '#3d8f2a', '#7cff4f', '#c8ff9e', '#7cff4f', '#3d8f2a', '#000000'],
    ['#000000', '#2b5e22', '#5fd13a', '#7cff4f', '#5fd13a', '#000000'],
    ['#000000', '#2b5e22', '#5fd13a', '#2b5e22', '#000000'],
    ['#000000', '#1f3d1a', '#3d8f2a', '#000000'],
    ['#1f3d1a', '#1f3d1a'],
]


def _cut_ground_bits(f, gy, band_up=20):
    """落点那一带（gy-20 往下）：1–2 格粗的细线剪掉（3×3 开运算去不掉的才留，火球那几团是粗的不受影响），再把整块都在那一带、没连到火球的剪掉。只剪不画"""
    import cv2
    f = f.copy()
    op = (f[..., 3] > 0).astype(np.uint8)
    band = np.zeros(op.shape, bool)
    band[max(0, gy - band_up):] = True
    thick = cv2.dilate(cv2.erode(op, np.ones((3, 3), np.uint8)), np.ones((3, 3), np.uint8)).astype(bool)
    f[band & (op > 0) & ~thick] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats((f[..., 3] > 0).astype(np.uint8), 8)
    for j in range(1, n):
        if band[lab == j].all():               # 整块都在地上那一带（没连到火球）的，不管多大都剪
            f[lab == j] = 0
    return f


def export3():
    import px_kit as K
    import px_spire_export as X
    entries = []
    tail = TAIL_NOTE
    # 1 踩踏裂纹 + 发光层（照 forge_px_slam_crack）
    a = _clean(np.asarray(Image.open(OUT / STOMP_PICK).convert('RGBA')), list(dict.fromkeys(['#000000'] + F.FLOOR_PAL + F.MOLTEN)), 4)
    hot = F._is(a, F.MOLTEN)
    body = a.copy()
    body[hot, :3] = F.rgba('#14151b')[:3]
    glow = np.zeros_like(a)
    glow[hot] = a[hot]
    yy, xx = np.mgrid[0:STOMP, 0:STOMP]
    rr = np.hypot(xx - STOMP // 2, yy - STOMP // 2)
    fb, fg = [], []
    for t in STOMP_STEPS:
        keep = rr <= t * STOMP_R
        b, g = body.copy(), glow.copy()
        b[~keep] = 0
        g[~keep] = 0
        fb.append(b)
        fg.append(g)
    Image.fromarray(np.concatenate(fb, axis=1)).save(ART / 'mk2_fx_stomp_crack.png', optimize=True)
    Image.fromarray(np.concatenate(fg, axis=1)).save(ART / 'mk2_fx_stomp_crack_glow.png', optimize=True)
    base = {'type': 'spritesheet', 'frameWidth': STOMP, 'frameHeight': STOMP, 'frames': 4, 'fps': 16, 'loop': False, 'displayHeight': STOMP * 2,
            'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample', 'flat': True}
    entries.append(dict(base, id='mk2_fx_stomp_crack', path='art/bosses/mk2/mk2_fx_stomp_crack.png',
                        note=f'一阶段大脚踩踏的地面裂纹，4 帧从落脚点往外一圈圈裂开，照 forge_px_slam_crack 的做法：平贴（90°）、不描边、缝之间全透明；中间是 MK II 爪脚踩出的三道爪印 + 脚跟。'
                             f'最远露到 {STOMP_R} 格（伤害半径 130 世界像素 = 65 美术像素；原图有几根缝伸到 81，最后一帧也只露到 {STOMP_R} 格以内）。'
                             '缝里有铁水的格子在这层是缝底的黑（#14151b），热的颜色全在 _glow（只用 #ffd27a #f08a2a #c8481a #7a1e08，可以照铁人砸地那样逐色冷却）。'
                             '锚点 = 落脚点 = 画布正中。2026-11-30 PixelLab 按布局草图出的一张图（tools/art/px_mk2_ammo.py），4 帧是同一张按半径露出来'))
    entries.append(dict(base, id='mk2_fx_stomp_crack_glow', path='art/bosses/mk2/mk2_fx_stomp_crack_glow.png',
                        note='mk2_fx_stomp_crack 的发光层：同画布、同帧、同锚点，只有缝里的铁水（4 个色），画在光照上面'))
    # 2 踩踏灰尘圈：4 帧（第 5 帧以后散成一圈小点，不要）
    frs = [_clean(np.asarray(Image.open(OUT / f'anim_dust/{i:02d}.png').convert('RGBA')), PALETTES['dust'], 4) for i in range(4)]
    Image.fromarray(np.concatenate(frs, axis=1)).save(ART / 'mk2_fx_stomp_dust.png', optimize=True)
    entries.append(dict(base, id='mk2_fx_stomp_dust', path='art/bosses/mk2/mk2_fx_stomp_dust.png', fps=12,
                        note='踩踏落地一圈灰尘（平贴 90°），4 帧一次性：一整圈灰烟团 → 变薄 → 分成一团团（外沿半径 55–59 格，在伤害圈 65 格以内）。'
                             '原动画第 5 帧以后散成一圈小点，没要，播完就没了。叠在裂纹上面。锚点 = 画布正中 = 落脚点' + tail))
    # 3 跪下炸腿：起头 4 帧 + 后面 3 帧；最后两帧地上那圈细线剪掉
    frs = _frames([('anim_legblast_rise', [1, 2, 3, 4]), ('anim_legblast_b', [1, 2, 3])], PAL_FIRE)
    gx, gy = GROUND['legblast2_9877/03.png']
    for k in LEG_CUT:
        frs[k] = _cut_ground_bits(frs[k], gy)
    frs, (ox, oy) = _crop_common(frs, keep=(gx, gy))
    h, w = frs[0].shape[:2]
    origin = [round((gx - ox + 0.5) / w, 4), round((gy - oy + 0.5) / h, 4)]
    Image.fromarray(np.concatenate(frs, axis=1)).save(ART / 'mk2_fx_leg_blast.png', optimize=True)
    Image.fromarray(np.concatenate(_glow(frs), axis=1)).save(ART / 'mk2_fx_leg_blast_glow.png', optimize=True)
    rings = ' / '.join(f'第 {i + 1} 帧 ' + ' '.join(c) for i, c in enumerate(SHOCK_RING))
    entries.append(_entry('mk2_fx_leg_blast', w, h, len(frs), 14, False, origin,
                          f'一阶段两只脚坏掉跪下、双腿炸开：一团大爆炸，约 {w} 宽，7 帧一次性：火星 → 大星形闪光 → 火球 + 黑煤烟 + 碎铁片 + 地上一圈火（第 4 帧最大）→ 缩成一团团。'
                          '代码在两条腿的位置各放一团、错开几帧。锚点 = 落点（地上那圈的中心）。最后两帧地上那圈散成一根细线，剪掉了。'
                          f'半径 260 世界像素的冲击圈由代码按像素画，每帧从里到外的颜色（最外 / 最里一格黑 = 黑边）：{rings}' + tail))
    entries.append(dict(_entry('mk2_fx_leg_blast_glow', w, h, len(frs), 14, False, origin, 'mk2_fx_leg_blast 的发光层：只有火（铁水三档亮的），画在光照上面'),
                        path='art/bosses/mk2/mk2_fx_leg_blast_glow.png'))
    # 4 内核脉冲中心爆闪：起头 3 帧 + 收回 3 帧
    frs = []
    for folder, idx in (('anim_pflash_rise', [2, 3, 4]), ('anim_pflash', [1, 2, 3])):
        for i in idx:
            frs.append(_clean(np.asarray(Image.open(OUT / f'{folder}/{i:02d}.png').convert('RGBA')), GREEN, 3))
    h, w = frs[0].shape[:2]
    gl = []
    for f in frs:
        g = np.zeros_like(f)
        m = F._is(f, GREEN_HOT)
        g[m] = f[m]
        gl.append(g)
    Image.fromarray(np.concatenate(frs, axis=1)).save(ART / 'mk2_fx_pulse_flash.png', optimize=True)
    Image.fromarray(np.concatenate(gl, axis=1)).save(ART / 'mk2_fx_pulse_flash_glow.png', optimize=True)
    prings = ' / '.join(f'第 {i + 1} 帧 ' + ' '.join(c) for i, c in enumerate(PULSE_RING))
    entries.append(_entry('mk2_fx_pulse_flash', w, h, len(frs), 12, False, [0.5, 0.5],
                          '三阶段内核脉冲：反应罐中心的毒绿爆闪，6 帧一次性：小绿光球炸开 → 一大团带锯齿光刺的绿光 → 缩回去。锚点 = 中心（反应罐）。'
                          f'半径 300 世界像素的那圈由代码按像素画，每帧从里到外的颜色（最外 / 最里一格黑 = 黑边）：{prings}。'
                          '2026-11-30 PixelLab 出（tools/art/px_mk2_ammo.py），起头用激光枪口那颗绿光球当第一帧补出来的'))
    entries.append(dict(_entry('mk2_fx_pulse_flash_glow', w, h, len(frs), 12, False, [0.5, 0.5], 'mk2_fx_pulse_flash 的发光层：亮的三档绿，画在光照上面'),
                        path='art/bosses/mk2/mk2_fx_pulse_flash_glow.png'))
    K.set_entries(entries)
    for e in entries:
        if not e['id'].endswith('_glow'):
            print(' ', e['id'], e['frames'], '帧', e['frameWidth'], '×', e['frameHeight'], 'origin', e['origin'])


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'gen':
        gen(*sys.argv[2:])
    elif cmd == 'anim':
        anim(*sys.argv[2:])
    elif cmd == 'rotfill':
        rotations_fill(*sys.argv[2:])
    elif cmd == 'smoke2':
        gen_smoke2(*sys.argv[2:])
    elif cmd == 'risefrom':
        rise_from(*sys.argv[2:])
    elif cmd == 'stomp':
        gen_stomp(*sys.argv[2:])
    elif cmd == 'gen2':
        gen2(*sys.argv[2:])
    elif cmd == 'export3':
        export3()
    elif cmd == 'export2':
        export2()
    elif cmd == 'export':
        export(*sys.argv[2:])
    elif cmd == 'rise':
        rise(*sys.argv[2:])
    elif cmd == 'rot':
        rotations(*sys.argv[2:])
    elif cmd == 'sheet':
        sheet(*sys.argv[2:])
    else:
        raise SystemExit(__doc__)
