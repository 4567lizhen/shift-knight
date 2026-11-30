"""巨蛇酸团落地溅开、鼓包喷射整段重画（2026-11-30 Jacky：「落地溅开的那个攻击特效还是太粗糙了，不符合我们的美术标准」；
看了原因和改法说「两个一起重画」）。

上一版毛病：没黑边（飞的酸团有、一落地就没了）、满屏 1–2 格的绿点、最后缩成一根细线圈、两张不相干的关键帧硬补出来的形状一直在变。
这一版：画法和飞的酸团 fx_px_acid_glob 一样（1 格纯黑边、同一条毒液绿，喂酸团当画法参考）；每一段两头都用干净的关键帧夹住再补中间
（溅开：酸团本身 → 最高那一下 → 落定那一下；喷射：一颗酸团 → 炸开那一下 → 落到四周那一圈），不靠它自己慢慢散；液滴至少 3 格带黑边，不要单格的点。

    python tools/art/px_acid_redo.py gen <splash_key|splash_end|spray_key|spray_ring> [种子]
    python tools/art/px_acid_redo.py sheet <名> [种子]
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_impact_fx as F  # noqa: E402
import px_mk2_ammo as A  # noqa: E402

ROOT = F.ROOT
ASSETS = F.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'acid_redo'
PAL = ['#000000'] + F.ACIDP
LOOK = ('Same thick glowing toxic green slime as the style reference: bright green body, darker green shading, small pale green highlights, a '
        'clean 1-pixel black outline around every shape. Every droplet is a fat round blob at least three pixels wide with its own black outline, '
        'no tiny specks or dots. Nothing else, transparent background, pixel art')
JOBS = {
    'splash_key': ((90, 70), 'a splash of toxic green acid where a glob of acid has just hit the ground, seen from a high 3/4 top-down view, at its '
                             'highest moment: a crown of thick liquid splashing up in a ring with round fat tips, five or six fat round droplets '
                             'flying up and outward, a flat splat of liquid on the ground under it, the whole splash in the middle of the image. ' + LOOK),
    'splash_end': ((90, 70), 'a low flat splat of toxic green acid that has just landed and settled on the ground, seen from a high 3/4 top-down view, '
                             'a wide flat puddle shape much wider than tall with a slightly raised rounded rim, three or four fat round droplets '
                             'just landing at its edge, in the lower middle of the image. ' + LOOK),
    'spray_key': ((168, 132), 'a blister full of toxic green acid bursting open at the moment it pops, seen from a high 3/4 top-down view: a thick '
                              'fountain of slime shooting upward and outward from one point at the bottom middle in a wide fan of fat rounded tongues, '
                              'about a dozen fat round globs flying out in all directions. No ground, no basin, no plant. ' + LOOK),
    'spray_ring': ((168, 132), 'about twelve fat splats of toxic green acid landing on the ground in a wide oval ring around an empty middle, seen '
                               'from a high 3/4 top-down view, the ring much wider than tall and almost as wide as the image, each splat a small flat '
                               'blob with a little splash crown. ' + LOOK),
}


def glob_style():
    e = A.MR.manifest()['fx_px_acid_glob']
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    im = sh.crop((0, 0, e['frameWidth'], e['frameHeight']))
    return im.crop(im.getbbox())


def gen(name, seed='9701'):
    (w, h), desc = JOBS[name]
    st = glob_style()
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': F.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
            'target_palette': {'colors': PAL, 'name': 'acid outlined'}}
    d = OUT / f'{name}_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    F.OUT = OUT
    for i, im in enumerate(F._v2(body, f'acid_{name}_{seed}')):
        im.save(d / f'{i:02d}.png')


def sheet(name, seed='9701'):
    A.OUT = OUT
    A.sheet(name, seed)



# ───────────────────────── 补帧：每段两头都是干净的关键帧 ─────────────────────────
PICK = {'splash_key': 'splash_key_9701/05.png', 'splash_end': 'splash_end_9701/01.png',
        'spray_key': 'spray_key_9701/00.png', 'spray_ring': 'spray_ring_9701/00.png'}
SPLASH_W, SPLASH_H, SPLASH_G = 90, 78, (45, 57)          # 溅开画布（原 90×70 往下加 8 格装落定那摊）、落点
SPRAY_W, SPRAY_H, SPRAY_G = 192, 156, (96, 97)           # 喷射画布、落点（地上那一圈的中心 = 鼓包）
# 每张关键帧里「落点」在哪（量的）：溅开最高那张地上那摊的中心；落定那张主体中心；炸开那张鼓包底下的中心；那一圈的中心
ANCHOR = {'splash_key': (45, 57), 'splash_end': (45, 39), 'spray_key': (84, 108), 'spray_ring': (84, 65), 'glob': None}
MOTION = {
    'splash_rise': 'the falling blob of acid hits the ground, squashes flat and bursts up into a splashing crown with fat droplets flying up and out',
    'splash_fall': 'the crown of liquid collapses back down, the fat droplets fall and land, the liquid spreads out flat on the ground and settles',
    'spray_rise': 'a small blob of acid on a swollen blister bursts open and shoots up into a wide fountain of slime with fat globs flying out',
    'spray_fall': 'the fountain of slime falls back down, the fat globs arc outward and land on the ground all around in a wide ring of splats',
    'spray_sink': 'every splat in the ring sinks into the ground: its little crown flattens and it shrinks into a smaller flat round drop, then a tiny '
                  'drop; each drop keeps a solid round shape with a black outline; no scattered specks',
}


def place(name, cw, ch, g):
    """name 那张关键帧放进 cw×ch 的画布，让它的落点对到 g（只挪位置，不改像素）"""
    if name == 'glob':
        e = A.MR.manifest()['fx_px_acid_glob']
        sh = Image.open(ASSETS / e['path']).convert('RGBA')
        im = sh.crop((0, 0, e['frameWidth'], e['frameHeight']))
        im = im.crop(im.getbbox())
        ax, ay = im.width // 2, im.height // 2 + 4           # 酸团球心稍上一点 = 快砸到地上
    else:
        im = Image.open(OUT / PICK[name]).convert('RGBA')
        ax, ay = ANCHOR[name]
    c = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    c.alpha_composite(im, (g[0] - ax, g[1] - ay)) if (g[0] - ax >= 0 and g[1] - ay >= 0) else c.paste(im, (g[0] - ax, g[1] - ay), im)
    return c


def anim(tag, seed='9711'):
    """splash_rise：酸团 → 溅开最高；splash_fall：最高 → 落定；spray_rise：酸团 → 炸开；spray_fall：炸开 → 落到四周那一圈"""
    which = tag.split('_')[0]
    cw, ch, g = (SPLASH_W, SPLASH_H, SPLASH_G) if which == 'splash' else (SPRAY_W, SPRAY_H, SPRAY_G)
    first, last = {'splash_rise': ('glob', 'splash_key'), 'splash_fall': ('splash_key', 'splash_end'),
                   'spray_rise': ('glob', 'spray_key'), 'spray_fall': ('spray_key', 'spray_ring'), 'spray_sink': ('spray_ring', None)}[tag]
    body = {'first_frame': F.b64(place(first, cw, ch, g)), 'frame_count': 4,
            'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0, 'description': MOTION[tag], 'view': 'high top-down', 'direction': 'south'}
    if last:
        body['last_frame'] = F.b64(place(last, cw, ch, g))
    out = OUT / f'anim_{tag}'
    out.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(A._job('/animate-pixminimax', body, tag)):
        f.save(out / f'{i:02d}.png')
    print(tag, '补好了', flush=True)



# ───────────────────────── 导出（替换 fx_px_acid_splash / fx_px_acid_spray 和它们的 _glow） ─────────────────────────
CLIPS = {
    'splash': ('fx_px_acid_splash', 'fx_acid_splash', [('anim_splash_rise', [1, 2, 3, 4]), ('anim_splash_fall', [1, 2, 3, 4])], SPLASH_G, 14,
               '巨蛇的酸团落地溅开，8 帧不循环：酸团砸扁 → 摊成一片 → 冲起一圈皇冠（第 4 帧最高，几颗液滴往上飞）→ 塌下去、液滴落回 → 落成一摊'
               '（主体约 69×36，和 fx_px_acid_puddle 差不多大），播完就没了，底下的毒池接着在。锚点 = 落点（地上那摊的中心），毒池的锚点对这里。'),
    'spray': ('fx_px_acid_spray', 'fx_acid_spray', [('anim_spray_rise', [2, 3, 4]), ('anim_spray_fall', [1, 2, 3, 4]), ('anim_spray_sink', [1, 2])],
              SPRAY_G, 12,
              '巨蛇身上鼓包爆开，9 帧不循环：鼓包上一小团 → 冲起一小股 → 一大扇黏液炸开、液团往外飞（第 3 帧最大）→ 散成几道弧往外落 → 落成一圈（半径约 70×48 格，'
              '伤害圈 80 按 0.55 压扁）→ 一圈小水花 → 压扁成圆片、缩小。锚点 = 鼓包 = 落地那一圈的中心（喷泉从这一点冲起来）。'),
}
NOTE_TAIL = ('2026-11-30 重画（Jacky：上一版「太粗糙了，不符合我们的美术标准」，「两个一起重画」）：画法和飞的酸团 fx_px_acid_glob 一样——1 格纯黑边、同一条毒液绿'
             '（喂酸团当画法参考），液滴都是带黑边的一颗；每一段两头都用干净的关键帧夹住再补中间（PixelLab generate-image-v2 出关键帧 + animate-pixminimax 补帧），'
             '去掉 5 格以下的碎点、锁色板（毒液绿 + 黑），没改别的。做法见 tools/art/px_acid_redo.py')


def export():
    import px_kit as K
    import px_spire_export as X
    entries = []
    for key, (eid, stem, parts, g, fps, note) in CLIPS.items():
        frs = []
        for folder, idx in parts:
            for i in idx:
                frs.append(A._clean(np.asarray(Image.open(OUT / folder / f'{i:02d}.png').convert('RGBA')), PAL, 6))   # 5 格以下的碎点都去掉（真液滴最小也有 9 格）
        frs, (ox, oy) = A._crop_common(frs, keep=g)
        h, w = frs[0].shape[:2]
        origin = [round((g[0] - ox + 0.5) / w, 4), round((g[1] - oy + 0.5) / h, 4)]
        glows = []
        for f in frs:
            gl = np.zeros_like(f)
            m = F._is(f, F.GLOW_GREENS)
            gl[m] = f[m]
            glows.append(gl)
        art = ASSETS / 'art' / 'fx' / 'px'
        Image.fromarray(np.concatenate(frs, axis=1)).save(art / f'{stem}.png', optimize=True)
        Image.fromarray(np.concatenate(glows, axis=1)).save(art / f'{stem}_glow.png', optimize=True)
        base = {'type': 'spritesheet', 'frameWidth': w, 'frameHeight': h, 'frames': len(frs), 'fps': fps, 'loop': False,
                'displayHeight': h * 2, 'origin': origin, 'pixelArt': True, 'status': 'sample'}
        entries.append(dict(base, id=eid, path=f'art/fx/px/{stem}.png', note=note + NOTE_TAIL))
        entries.append(dict(base, id=eid + '_glow', path=f'art/fx/px/{stem}_glow.png',
                            note=f'{eid} 的发光层：同帧大小、帧数、锚点，只有亮的三档绿（#5fd13a / #7cff4f / #c8ff9e），画在光照上面'))
        qs = [X.qc(f) for f in frs]
        print(' ', eid, len(frs), '帧', (w, h), 'origin', origin, '小洞', sum(q['small_holes'] for q in qs), '散点', sum(q['strays'] for q in qs),
              '断块', sum(q['parts'] for q in qs), '缺边', sum(q['no_outline'] for q in qs))
    K.set_entries(entries)



OLD = {'fx_px_acid_splash': ('_old/fx_acid_splash.png', 90, 70, 8, (0.4973, 0.707)), 'fx_px_acid_spray': ('_old/fx_acid_spray.png', 192, 156, 9, (0.5052, 0.6282))}


def summary():
    import json
    import px_scene_summary as SUM
    REV = ROOT / 'review' / '美术样张' / '攻击特效'
    REV.mkdir(parents=True, exist_ok=True)
    man = {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    fl = Image.open(ASSETS / 'art' / 'tiles' / 'px' / 'floor_full.png').convert('RGBA')
    pud = Image.open(ASSETS / 'art' / 'fx' / 'px' / 'fx_acid_puddle.png').convert('RGBA').crop((72, 0, 144, 44))

    def frames_new(eid, glow=True):
        e = man[eid]
        sh = Image.open(ASSETS / e['path']).convert('RGBA')
        g = Image.open(ASSETS / man[eid + '_glow']['path']).convert('RGBA') if glow else None
        w, h = e['frameWidth'], e['frameHeight']
        out = []
        for i in range(e['frames']):
            f = sh.crop((i * w, 0, i * w + w, h))
            if g:
                f.alpha_composite(g.crop((i * w, 0, i * w + w, h)))
            out.append(f)
        return out, e['origin']

    def frames_old(eid):
        p, w, h, n, o = OLD[eid]
        sh = Image.open(OUT / p).convert('RGBA')
        return [sh.crop((i * w, 0, i * w + w, h)) for i in range(n)], o

    def tile(f, origin, W, H, gx, gy, puddle=False, fx=1300, fy=1500):
        t = fl.crop((fx, fy, fx + W, fy + H)).copy()
        t = Image.alpha_composite(t, Image.new('RGBA', (W, H), (10, 12, 20, 70)))
        if puddle:
            t.alpha_composite(pud, (gx - 36, gy - 22))
        t.alpha_composite(f, (int(round(gx - origin[0] * f.width)), int(round(gy - origin[1] * f.height))))
        return t

    S = SUM.Sheet()
    S.text('落地溅开、鼓包喷射：重画了（上一版 / 这一版）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-30 · 已替换 manifest 里同一个编号，没提交、还没进游戏看。拼图：第一关地面，溅开底下垫着毒液池（游戏里毒池在溅开那一刻出现在底下）。动图另附', SUM.F_S, SUM.DIM)
    S.gap(10)
    for eid, title, W, H, gx, gy, z, pud_ in (('fx_px_acid_splash', '① 酸团落地溅开（8 帧，放大 3 倍）', 96, 84, 48, 62, 3, True),
                                              ('fx_px_acid_spray', '② 巨蛇身上鼓包爆开（9 帧，放大 2 倍）', 196, 160, 98, 104, 2, False)):
        S.text(title, SUM.F_H, SUM.GOLD)
        for lab, (frs, o) in (('上一版（被说粗糙）：没黑边、满屏 1–2 格绿点、最后缩成一根细线圈', frames_old(eid)),
                              ('这一版：和飞的酸团一样有黑边、液滴都是带黑边的一颗、每段两头是干净的关键帧', frames_new(eid))):
            S.text(lab, SUM.F_L, (255, 170, 150) if lab.startswith('上') else (150, 230, 140))
            x, y0 = SUM.PAD, S.y
            for i, f in enumerate(frs):
                t = tile(f, o, W, H, gx, gy, pud_).resize((W * z, H * z), Image.NEAREST)
                if x + t.width > SUM.W:
                    x, y0 = SUM.PAD, y0 + t.height + 8
                S.items.append(('i', x, y0, t))
                S.items.append(('t', x + 6, y0 + 4, str(i + 1), SUM.F_L, (255, 255, 255)))
                x += t.width + 8
            S.y = y0 + H * z + 14
        S.gap(6)
    S.text('③ 说明', SUM.F_H, SUM.GOLD)
    for t in ('· 溅开：酸团砸扁 → 一片 → 冲起皇冠（第 4 帧最高）→ 塌下、液滴落回 → 落成一摊（和毒液池差不多大，播完就没了，底下的毒池接着在）。',
              '· 喷射：一小团 → 冲起小喷泉 → 炸开一大扇（第 3 帧）→ 散成几道弧往外落 → 落成一圈 → 一圈小水花 → 压扁缩小。落地那圈和伤害圈一样大。',
              '· 液滴拖的亮绿尾巴是速度线，没有黑边；喷泉几股黏液之间夹着几处 1–2 格的缝（放大才看得出），没补。',
              '· PixelLab 约 175 次（四种关键帧带参考图，一批 40–50 次，比我估的贵；补帧一共约 4 次）。'):
        S.text(t, SUM.F_S, SUM.INK)
    im = S.render()
    p = REV / '溅开和喷射_重画_新旧对照.png'
    im.save(p, optimize=True)
    print('→', p.relative_to(ROOT), im.size)
    # 动图
    sp, so = frames_new('fx_px_acid_splash')
    gl, go = frames_new('fx_px_acid_glob')
    g = []
    W_, H_, lx, ly = 200, 110, 140, 72
    for k in range(18):
        t = fl.crop((1300, 1500, 1300 + W_, 1500 + H_)).copy()
        t = Image.alpha_composite(t, Image.new('RGBA', (W_, H_), (10, 12, 20, 70)))
        u = k / 17
        x, y = 20 + (lx - 20) * u, 60 + (ly - 4 - 60) * u - 60 * 4 * u * (1 - u)
        f = gl[k % 8]
        t.alpha_composite(f, (int(round(x - go[0] * f.width)), int(round(y - go[1] * f.height))))
        g.append(t.resize((W_ * 3, H_ * 3), Image.NEAREST).convert('RGB'))
    for k in range(len(sp) + 10):
        t = fl.crop((1300, 1500, 1300 + W_, 1500 + H_)).copy()
        t = Image.alpha_composite(t, Image.new('RGBA', (W_, H_), (10, 12, 20, 70)))
        t.alpha_composite(pud, (lx - 36, ly - 22))
        if k < len(sp):
            f = sp[k]
            t.alpha_composite(f, (int(round(lx - so[0] * f.width)), int(round(ly - so[1] * f.height))))
        g.append(t.resize((W_ * 3, H_ * 3), Image.NEAREST).convert('RGB'))
    g[0].save(REV / '巨蛇吐酸_飞行落地_重画.gif', save_all=True, append_images=g[1:], duration=1000 // 14, loop=0)
    pr, po = frames_new('fx_px_acid_spray')
    g = []
    for k in range(len(pr) + 6):
        t = fl.crop((1200, 1700, 1396, 1860)).copy()
        t = Image.alpha_composite(t, Image.new('RGBA', t.size, (10, 12, 20, 70)))
        if k < len(pr):
            f = pr[k]
            t.alpha_composite(f, (int(round(98 - po[0] * f.width)), int(round(104 - po[1] * f.height))))
        g.append(t.resize((t.width * 2, t.height * 2), Image.NEAREST).convert('RGB'))
    g[0].save(REV / '巨蛇鼓包喷射_重画.gif', save_all=True, append_images=g[1:], duration=1000 // 12, loop=0)
    print('动图 2 张')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'gen':
        gen(*sys.argv[2:])
    elif cmd == 'anim':
        anim(*sys.argv[2:])
    elif cmd == 'summary':
        summary()
    elif cmd == 'export':
        export()
    elif cmd == 'sheet':
        sheet(*sys.argv[2:])
    else:
        raise SystemExit(__doc__)
