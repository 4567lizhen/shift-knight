"""迫击甲虫的炮弹和落地爆炸（2026-11-29 Jacky：「这个甲虫啊，它没有发射的炮弹。……把它发射炮弹这个动作以及这个炮弹完整的模型做出来，
让玩家能看到这个炮弹，然后以及这个炮弹落在地上爆炸的这么一个动画也要需要做出来」）。

现状（src/game/scenes/GameScene.ts）：甲虫开炮只播 enemy_mortar_beetle_fire（炮口一团毒绿的火光），然后地上一个洋红预警圈，1 秒后落点一圈线。
没有炮弹，没有爆炸。巨蛇的酸团倒是有一个代码画的小球沿抛物线飞。

颜色：照颜色编码（美术规范）——橙红白只给骑士的热量；敌人的改造件是毒绿（甲虫的眼睛、炮口火光就是）；预警圈是洋红，不动。
所以炮弹 = 暗铁壳 + 毒绿的发光缝，爆炸 = 白绿芯 → 毒绿 → 深绿的烟。

    python tools/art/px_mortar.py gen shell [种子]     # 炮弹：32×32 一批 64 张左右
    python tools/art/px_mortar.py gen blast [种子]     # 爆炸最亮的那一帧：64×64 一批 16 张
    python tools/art/px_mortar.py sheet <shell|blast>  # 候选拼一张
    python tools/art/px_mortar.py anim <shell|blast> <候选序号> [种子]   # 逐帧：炮弹翻滚 / 爆炸炸开散成烟（animate-pixminimax，第 0 帧 = 原图）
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
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'mortar'
IRON = ['#000000', '#14151b', '#262933', '#3c4150', '#5a6170', '#8c94a2', '#c9ced6']
GREEN = ['#1c3a18', '#2b5e22', '#3d8f2a', '#5fd13a', '#7cff4f', '#c8ff9e', '#ffffff']

JOBS = {
    'shell': (32, True,
              'one small mortar shell seen from a high top-down angle: a fat dark iron bomb with a riveted band around its middle and a blunt nose, with a '
              'bright toxic green glowing seam and a small glowing green fuse at its tail. Nothing else, transparent background, 1-pixel black outline, '
              'pixel art, clean flat shading'),
    # 2026-11-29 Jacky：「那炮弹好像有点太大了」。量了：第一版弹体 29 格，甲虫炮口只有 9–10 格粗。像素图不能缩，重出小号的：
    # shell_m 画布 20（弹体约 16–18 格）、shell_s 画布 16（弹体约 12–14 格，和炮口差不多粗）
    'shell_m': (20, True,
                'one tiny mortar shell seen from a high top-down angle: a small fat dark iron bomb with a blunt nose, one bright toxic green glowing band around '
                'its middle and a tiny glowing green fuse at its tail. Very simple, few pixels. Nothing else, transparent background, 1-pixel black outline, '
                'pixel art, clean flat shading'),
    'shell_s': (16, True,
                'one tiny mortar shell seen from a high top-down angle: a small fat dark iron bomb with a blunt nose, one bright toxic green glowing band around '
                'its middle and a tiny glowing green fuse at its tail. Very simple, few pixels. Nothing else, transparent background, 1-pixel black outline, '
                'pixel art, clean flat shading'),
    'blast': (64, False,
              'one explosion burst on the ground seen from a high top-down angle, at its brightest moment: a white-hot core, around it a ragged ball of '
              'bright toxic green fire with tongues shooting outward, a few small dark iron shards flying out. Nothing else, transparent background, '
              'no outline, pixel art, flat colors, big simple shapes'),
}
MOTION = {
    'shell_m': 'the tiny iron shell tumbles end over end as it flies: it rotates steadily, its glowing green band and fuse flicker',
    'shell_s': 'the tiny iron shell tumbles end over end as it flies: it rotates steadily, its glowing green band and fuse flicker',
    'shell': 'the small iron shell tumbles end over end as it flies: it rotates steadily, its glowing green seam and fuse flicker',
    'blast': 'the explosion expands outward, then breaks apart into separate smaller green fireballs that scatter, shrink and turn into dark green smoke '
             'puffs, until only a few thin wisps of smoke are left',
}


def beetle():
    im = Image.open(ASSETS / 'art' / 'enemies' / 'px' / 'mortar_beetle.png').convert('RGBA').crop((0, 0, 92, 92))
    return im.crop(im.getbbox())


def gen(name, seed='9951'):
    OUT.mkdir(parents=True, exist_ok=True)
    n, outline, desc = JOBS[name]
    st = beetle()
    body = {'description': desc, 'image_size': {'width': n, 'height': n}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': E.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': outline, 'detail': True, 'shading': True},
            'target_palette': {'colors': (IRON + GREEN) if name.startswith('shell') else (GREEN + IRON[1:4]), 'name': 'mortar'}}
    before = P.generations_left()
    ims = E._v2(body, f'mortar_{name}_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def sheet(name):
    fs = sorted(OUT.glob(f'gen_{name}_*.png'), key=lambda p: (p.stem.rsplit('_', 2)[1], int(p.stem.rsplit('_', 1)[1])))
    if not fs:
        raise SystemExit('没有候选')
    ims = [Image.open(f).convert('RGBA') for f in fs]
    z = {'shell': 4, 'shell_m': 6, 'shell_s': 7}.get(name, 3)
    cols = 12 if name.startswith('shell') else 8
    cw, ch = ims[0].width * z + 8, ims[0].height * z + 16
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new('RGBA', (cw * cols + 8, ch * rows + 8), (70, 74, 90, 255))
    d = ImageDraw.Draw(sh)
    for i, (f, im) in enumerate(zip(fs, ims)):
        x, y = 8 + (i % cols) * cw, 8 + (i // cols) * ch
        sh.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x, y))
        d.text((x, y + im.height * z + 2), f.stem.rsplit('_', 1)[1], fill=(255, 255, 255))
    p = OUT / f'_sheet_{name}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size, len(ims), '张')


def anim(name, pick, seed='9961', frames='8', pad='8'):
    import px_mach_rig as R
    src = sorted(OUT.glob(f'gen_{name}_*_{pick}.png'))[0]
    im = Image.open(src).convert('RGBA')
    q = int(pad)
    c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
    c.alpha_composite(im, (q, q))
    body = {'first_frame': R.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[name], 'subject_description': JOBS[name][2][:220], 'view': 'high top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{name}_{pick}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    P.log_usage('/animate-pixminimax', {'name': name, 'pick': pick, 'seed': int(seed), 'frames': int(frames)}, {'frames': len(imgs)}, f'甲虫炮弹 {name} 动画')
    print('动画', len(imgs), '帧 →', out.relative_to(ROOT), '；余额', before, '→', P.generations_left(), '' if imgs else json.dumps(lr, ensure_ascii=False)[:200], flush=True)
    if imgs:
        fs = [Image.open(out / f'{i:02d}.png').convert('RGBA') for i in range(len(imgs))]
        z = 4 if name == 'shell' else 3
        sh = Image.new('RGBA', (len(fs) * (fs[0].width * z + 6) + 6, fs[0].height * z + 12), (70, 74, 90, 255))
        for i, f in enumerate(fs):
            sh.alpha_composite(f.resize((f.width * z, f.height * z), Image.NEAREST), (6 + i * (f.width * z + 6), 6))
        sh.convert('RGB').save(OUT / f'_anim_{name}_{pick}_{seed}.png')
        print('→', (OUT / f'_anim_{name}_{pick}_{seed}.png').relative_to(ROOT), sh.size)


# ───────────────────────── 导出 ─────────────────────────
PICK = {'shell': ('anim_shell_27_9961', [0, 1, 2, 3, 4, 5, 6, 7]), 'blast': ('anim_blast_4_9961', [0, 1, 2, 3, 4, 5, 6, 7, 8]),
        # 小号的两版（Jacky：「那炮弹好像有点太大了」）：中 = 弹体约 18 格，小 = 约 15 格。第一版是 29 格；甲虫炮口约 10 格粗
        'shell_m': ('anim_shell_m_21_9962', [0, 1, 2, 3, 4, 5, 6, 7]), 'shell_s': ('anim_shell_s_19_9962', [0, 1, 2, 3, 4, 5, 6, 7])}
SHELL = 'shell_s'      # 导出用哪一版炮弹。2026-11-29 Jacky 看了三个大小：「用小的」
REVIEW = ROOT / 'review' / '美术样张' / '敌人重做'


def _bin(p):
    a = np.asarray(Image.open(p).convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    return a


def is_green(a):
    r, g, b = [a[..., i].astype(int) for i in range(3)]
    return (a[..., 3] > 0) & (g - r > 45) & (g - b > 45) & (g > 140)


def frames(name):
    """→ 同样大小的一组帧。炮弹：描黑边、逐帧过质检（不过的丢掉不补）；爆炸：不描边，只裁到全部帧的外框。"""
    import px_spire_export as X
    import px_village as V
    folder, idx = PICK[name]
    raw = [_bin(OUT / folder / f'{i:02d}.png') for i in idx]
    if name.startswith('shell'):
        keep = []
        for i, a in zip(idx, raw):
            lab, k = V._label8(a[..., 3] > 0)
            big = max(range(1, k + 1), key=lambda q: (lab == q).sum())
            a[lab != big] = 0                                   # 飞出去的引信火星是散点：只留弹体那一整块
            r = X.qc(X.black_edge(a))
            if r['small_holes'] or r['strays'] or r['parts']:
                print('  炮弹第', i, '帧不过关，丢掉', {q: v for q, v in r.items() if v})
                continue
            keep.append(a)
        raw = keep
    ys, xs = np.where(np.any([f[..., 3] > 0 for f in raw], axis=0))
    side = max(ys.max() + 1 - ys.min(), xs.max() + 1 - xs.min())
    side += side % 2
    cy, cx = (ys.min() + ys.max() + 1) // 2, (xs.min() + xs.max() + 1) // 2
    out = []
    for f in raw:
        c = np.zeros((side, side, 4), np.uint8)
        y0, x0 = cy - side // 2, cx - side // 2
        sy0, sx0 = max(0, y0), max(0, x0)
        part = f[sy0:y0 + side, sx0:x0 + side]
        c[sy0 - y0:sy0 - y0 + part.shape[0], sx0 - x0:sx0 - x0 + part.shape[1]] = part
        out.append(X.black_edge(c) if name.startswith('shell') else c)
    return out


def export():
    import px_kit as K
    art = ASSETS / 'art' / 'fx'
    art.mkdir(parents=True, exist_ok=True)
    entries = []
    spec = {'shell': dict(fps=12, loop=True, note='迫击甲虫的炮弹，飞行循环：暗铁弹壳、一道毒绿的发光环、尾巴上一截绿引信；一圈圈翻滚（逐帧画的），所以不用再按方向翻转。'
                                              '从甲虫炮口沿抛物线飞到预警圈中心（飞的时间 = RANGED.telegraphSec），脚下地面画一个跟着走的影子'),
            'blast': dict(fps=16, loop=False, note='迫击炮弹落地爆炸，一次性：白芯毒绿星爆 → 一团团绿火球 → 散成深绿的烟。不描边、不受环境光压暗（和 vfx_px_explosion 一样画法）。'
                                               '中心对到落点；星爆那一帧的直径约等于伤害圈（RANGED.blastRadius 60 屏幕像素 = 30 格）的 1.6 倍')}
    for name in ('shell', 'blast'):
        fs = frames(SHELL if name == 'shell' else name)
        n, side = len(fs), fs[0].shape[0]
        Image.fromarray(np.concatenate(fs, axis=1)).save(art / f'mortar_{name}.png')
        e = {'id': f'fx_px_mortar_{name}', 'type': 'spritesheet', 'path': f'art/fx/mortar_{name}.png', 'frameWidth': side, 'frameHeight': side, 'frames': n,
             'fps': spec[name]['fps'], 'loop': spec[name]['loop'], 'displayHeight': side * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
             'note': f'每帧 {side}×{side}，{n} 帧。{spec[name]["note"]}。颜色照颜色编码：敌人的改造件 = 毒绿（甲虫炮口火光也是），不用橙红；预警圈洋红不变。'
                     '做法见 tools/art/px_mortar.py'}
        entries.append(e)
        gl = []
        for f in fs:
            g_ = np.zeros_like(f)
            m = is_green(f) if name == 'shell' else (f[..., 3] > 0)
            g_[m] = f[m]
            gl.append(g_)
        if name == 'shell':
            Image.fromarray(np.concatenate(gl, axis=1)).save(art / 'mortar_shell_glow.png')
            ge = dict(e)
            ge.update({'id': 'fx_px_mortar_shell_glow', 'path': 'art/fx/mortar_shell_glow.png',
                       'note': 'fx_px_mortar_shell 的发光层：同帧大小、帧数、帧顺序、锚点，只有毒绿的缝和引信，其余透明；叠在弹体上、不受环境光压暗'})
            entries.append(ge)
        print(e['id'], side, '×', side, n, '帧')
    K.set_entries(entries)


def preview():
    """一段「开炮 → 炮弹飞 → 落地爆炸」的示意（地牢地板上，放大 3 倍）：动图 + 一张关键时刻的静态图。位置、时间照代码里的数。"""
    import math
    REVIEW.mkdir(parents=True, exist_ok=True)
    E_ = ASSETS / 'art' / 'enemies' / 'px'
    walk = Image.open(E_ / 'mortar_beetle.png').convert('RGBA')
    fire = Image.open(E_ / 'mortar_beetle_fire.png').convert('RGBA')
    fglow = Image.open(E_ / 'mortar_beetle_fire_glow.png').convert('RGBA')
    shell = [Image.fromarray(f) for f in frames(SHELL)]
    blast = [Image.fromarray(f) for f in frames('blast')]
    floor = Image.open(ASSETS / 'art' / 'tiles' / 'px' / 'floor_full.png').convert('RGBA')
    W, H, z = 320, 180, 3
    bgc = floor.crop((1300, 1500, 1300 + W, 1500 + H))
    dark = Image.new('RGBA', (W, H), (10, 12, 20, 110))
    bgc = Image.alpha_composite(bgc, dark)
    bx, by = 70, 118                        # 甲虫脚下
    mx, my = bx + 22, by - 44               # 炮口
    tx, ty = 236, 128                       # 落点
    R = 30                                  # 伤害圈半径（美术像素）
    FPS = 20
    T_FIRE0, LEAD, FLY = 0.3, 0.5, 1.0      # 开炮动画什么时候开始、炮弹在动画第几秒出膛（fireLeadSec）、飞多久（telegraphSec）
    t_launch = T_FIRE0 + LEAD
    t_land = t_launch + FLY
    total = t_land + len(blast) / 16 + 0.5

    def frame(t, new=True):
        im = bgc.copy()
        d = ImageDraw.Draw(im)
        if t_launch <= t < t_land:          # 预警圈：虚线圈 + 里面一圈随时间长大（照 GameScene 的画法）
            p = (t - t_launch) / FLY
            for k in range(0, 360, 20):
                a0, a1 = math.radians(k), math.radians(k + 11)
                d.line((tx + R * math.cos(a0), ty + R * 0.9 * math.sin(a0), tx + R * math.cos(a1), ty + R * 0.9 * math.sin(a1)), fill=(255, 61, 170, 255))
            rr = max(1, R * p)
            d.ellipse((tx - rr, ty - rr * 0.9, tx + rr, ty + rr * 0.9), outline=(255, 61, 170, 200))
        elif t_land <= t < t_land + 0.25:   # 落地那一圈线
            d.ellipse((tx - R, ty - R * 0.9, tx + R, ty + R * 0.9), outline=(255, 61, 170, 255))
        if T_FIRE0 <= t < T_FIRE0 + 9 / 12:
            k = int((t - T_FIRE0) * 12)
            cell = fire.crop((k * 92, 0, k * 92 + 92, 92))
            gcell = fglow.crop((k * 92, 0, k * 92 + 92, 92))
        else:
            k = int(t * 10) % 8
            cell = walk.crop((k * 92, 0, k * 92 + 92, 92))
            gcell = None
        ox, oy = bx - 46, by - int(92 * 0.6522) - 14
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse((bx - 26, by - 6, bx + 26, by + 6), fill=(0, 0, 0, 110))
        im.alpha_composite(sh)
        im.alpha_composite(cell, (ox, oy))
        if gcell is not None:
            im.alpha_composite(gcell, (ox, oy))
        if new and t_launch <= t < t_land:
            p = (t - t_launch) / FLY
            gx = mx + (tx - mx) * p
            gy = my + (ty - my) * p - 80 * 4 * p * (1 - p)
            sy = my + 44 + (ty - (my + 44)) * p                 # 影子沿地面走
            s2 = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            w = 7 + 5 * abs(0.5 - p) * 2
            ImageDraw.Draw(s2).ellipse((gx - w, sy - 3, gx + w, sy + 3), fill=(0, 0, 0, 120))
            im.alpha_composite(s2)
            f = shell[int((t - t_launch) * 12) % len(shell)]
            if p > 0.5 and SHELL != 'shell_s':
                f = f.transpose(Image.FLIP_TOP_BOTTOM)          # 过了最高点头朝下（小号的自己在翻滚，不用翻）
            im.alpha_composite(f, (int(gx - f.width / 2), int(gy - f.height / 2)))
        if new and t >= t_land:
            k = int((t - t_land) * 16)
            if k < len(blast):
                f = blast[k]
                im.alpha_composite(f, (tx - f.width // 2, ty - f.height // 2))
        return im.resize((W * z, H * z), Image.NEAREST).convert('RGB')

    n = int(total * FPS)
    gif = [frame(i / FPS) for i in range(n)]
    gif[0].save(REVIEW / '甲虫炮弹_开炮到爆炸.gif', save_all=True, append_images=gif[1:], duration=1000 // FPS, loop=0)
    # 静态图：上排「现在」（只有圈），下排「加了炮弹和爆炸」，同样的六个时刻
    import px_scene_summary as SUM
    S = SUM.Sheet()
    S.text('迫击甲虫：炮弹和落地爆炸', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「这个甲虫啊，它没有发射的炮弹……让玩家能看到这个炮弹，然后以及这个炮弹落在地上爆炸的这么一个动画也要需要做出来」', SUM.F_S, SUM.DIM)
    S.text('下面是示意（地牢地板上拼的，位置和时间照代码里的数：炮口出膛、飞 1 秒、落在预警圈中心）；素材已导出，还没接进游戏', SUM.F_S, SUM.DIM)
    S.gap(10)
    moments = [('开炮', t_launch - 0.08), ('出膛', t_launch + 0.1), ('最高点', t_launch + 0.5), ('快落地', t_launch + 0.9), ('爆炸', t_land + 0.07), ('散成烟', t_land + 0.3)]
    for label, new in (('现在：只有地上的洋红圈，看不到炮弹，落地只有一圈线', False), ('加了炮弹和爆炸', True)):
        S.text(label, SUM.F_L, SUM.GOLD if new else SUM.DIM)
        y = S.y
        for i, (cap, t) in enumerate(moments):
            fr = frame(t, new).resize((426, 240), Image.LANCZOS)
            S.items.append(('i', SUM.PAD + i * 432, y, fr))
            S.items.append(('t', SUM.PAD + i * 432 + 8, y + 6, cap, SUM.F_S, SUM.INK))
        S.y = y + 240 + 14
    S.text('素材（放大 4 倍）', SUM.F_H, SUM.GOLD)
    y = S.y
    strip = Image.new('RGBA', (sum(f.width * 4 + 8 for f in shell) + 8, shell[0].height * 4 + 16), (70, 74, 90, 255))
    x = 8
    for f in shell:
        strip.alpha_composite(f.resize((f.width * 4, f.height * 4), Image.NEAREST), (x, 8))
        x += f.width * 4 + 8
    S.image(strip.convert('RGB'), SUM.PAD)
    S.text(f'炮弹：{len(shell)} 帧循环，弹体约 15 格（Jacky 看了三个大小：「用小的」），暗铁弹壳 + 毒绿发光环 + 绿引信，一圈圈翻滚（另有一张发光层）', SUM.F_S, SUM.INK)
    strip = Image.new('RGBA', (sum(f.width * 4 + 8 for f in blast) + 8, blast[0].height * 4 + 16), (70, 74, 90, 255))
    x = 8
    for f in blast:
        strip.alpha_composite(f.resize((f.width * 4, f.height * 4), Image.NEAREST), (x, 8))
        x += f.width * 4 + 8
    S.image(strip.convert('RGB'), SUM.PAD)
    S.text(f'爆炸：{len(blast)} 帧一次性，白芯毒绿星爆 → 一团团绿火球 → 散成深绿的烟', SUM.F_S, SUM.INK)
    for t in ('· 颜色为什么是毒绿：颜色编码里橙红白只给骑士的热量，敌人的改造件是毒绿——甲虫的眼睛和炮口火光本来就是毒绿。落点的预警圈还是洋红，没动。',
              '· 开炮的动作用的是甲虫原有的那 9 帧（炮口一团绿火光），没有重画；这次补的是从炮口飞出去的炮弹和落地的爆炸。',
              '· 炮弹第一版弹体 29 格，Jacky 说太大；现在这颗约 15 格（重新出的图，不是缩小的），比甲虫的炮口粗一圈。',
              '· 没验证：游戏里的实际效果（要主线接进去）；爆炸要不要在地上留痕迹没做。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    out.save(REVIEW / '甲虫炮弹_汇总.png', optimize=True)
    print('→', (REVIEW / '甲虫炮弹_汇总.png').relative_to(ROOT), out.size, '；动图', n, '帧')


def sizes():
    """三个大小的炮弹放进同一段示意里对照：每行一个大小，四个时刻 + 弹体放大。→ review/美术样张/敌人重做/甲虫炮弹_三个大小.png + 动图"""
    import math
    import px_scene_summary as SUM
    E_ = ASSETS / 'art' / 'enemies' / 'px'
    walk = Image.open(E_ / 'mortar_beetle.png').convert('RGBA')
    fire = Image.open(E_ / 'mortar_beetle_fire.png').convert('RGBA')
    fglow = Image.open(E_ / 'mortar_beetle_fire_glow.png').convert('RGBA')
    blast = [Image.fromarray(f) for f in frames('blast')]
    floor = Image.open(ASSETS / 'art' / 'tiles' / 'px' / 'floor_full.png').convert('RGBA')
    W, H = 320, 150
    bgc = Image.alpha_composite(floor.crop((1300, 1520, 1300 + W, 1520 + H)), Image.new('RGBA', (W, H), (10, 12, 20, 110)))
    bx, by, tx, ty, R = 70, 104, 236, 112, 30
    mx, my = bx + 22, by - 44
    T0, LEAD, FLY = 0.3, 0.5, 1.0
    tl, td = T0 + LEAD, T0 + LEAD + FLY
    VAR = [('shell', '大（第一版，弹体 29 格）'), ('shell_m', '中（约 18 格）'), ('shell_s', '小（约 15 格）')]
    SH = {k: [Image.fromarray(f) for f in frames(k)] for k, _ in VAR}

    def frame(t, key):
        im = bgc.copy()
        d = ImageDraw.Draw(im)
        if tl <= t < td:
            p = (t - tl) / FLY
            for k in range(0, 360, 20):
                a0, a1 = math.radians(k), math.radians(k + 11)
                d.line((tx + R * math.cos(a0), ty + R * 0.9 * math.sin(a0), tx + R * math.cos(a1), ty + R * 0.9 * math.sin(a1)), fill=(255, 61, 170, 255))
            rr = max(1, R * p)
            d.ellipse((tx - rr, ty - rr * 0.9, tx + rr, ty + rr * 0.9), outline=(255, 61, 170, 200))
        if T0 <= t < T0 + 9 / 12:
            k = int((t - T0) * 12)
            cell, gcell = fire.crop((k * 92, 0, k * 92 + 92, 92)), fglow.crop((k * 92, 0, k * 92 + 92, 92))
        else:
            k = int(t * 10) % 8
            cell, gcell = walk.crop((k * 92, 0, k * 92 + 92, 92)), None
        ox, oy = bx - 46, by - int(92 * 0.6522) - 14
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse((bx - 26, by - 6, bx + 26, by + 6), fill=(0, 0, 0, 110))
        im.alpha_composite(sh)
        im.alpha_composite(cell, (ox, oy))
        if gcell is not None:
            im.alpha_composite(gcell, (ox, oy))
        fs = SH[key]
        if tl <= t < td:
            p = (t - tl) / FLY
            gx, gy = mx + (tx - mx) * p, my + (ty - my) * p - 80 * 4 * p * (1 - p)
            sy = my + 44 + (ty - (my + 44)) * p
            w = fs[0].width * (0.22 + 0.12 * abs(0.5 - p) * 2)
            s2 = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(s2).ellipse((gx - w, sy - 2, gx + w, sy + 2), fill=(0, 0, 0, 120))
            im.alpha_composite(s2)
            f = fs[int((t - tl) * 12) % len(fs)]
            if p > 0.5 and key != 'shell_s':            # 小号的自己在翻滚，不用再整张翻
                f = f.transpose(Image.FLIP_TOP_BOTTOM)
            im.alpha_composite(f, (int(gx - f.width / 2), int(gy - f.height / 2)))
        if t >= td:
            k = int((t - td) * 16)
            if k < len(blast):
                im.alpha_composite(blast[k], (tx - blast[k].width // 2, ty - blast[k].height // 2))
        return im

    S = SUM.Sheet()
    S.text('甲虫的炮弹：三个大小', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「那炮弹好像有点太大了」 · 量了：第一版弹体 29 格，差不多半个甲虫；甲虫的炮口只有 9–10 格粗', SUM.F_S, SUM.DIM)
    S.text('小的两版是重新出的图，不是把大的缩小。下面是示意（地牢地板上拼的，位置和时间照代码里的数）', SUM.F_S, SUM.DIM)
    S.gap(10)
    moments = [('出膛', tl + 0.1), ('往上飞', tl + 0.3), ('最高点', tl + 0.5), ('快落地', tl + 0.9)]
    for key, label in VAR:
        S.text(label, SUM.F_L, SUM.GOLD)
        y = S.y
        for i, (cap, t) in enumerate(moments):
            fr = frame(t, key).resize((W * 2, H * 2), Image.NEAREST).convert('RGB').resize((520, 244), Image.LANCZOS)
            S.items.append(('i', SUM.PAD + i * 526, y, fr))
            S.items.append(('t', SUM.PAD + i * 526 + 8, y + 6, cap, SUM.F_S, SUM.INK))
        fs = SH[key]
        zz = 6
        strip = Image.new('RGBA', (4 * (fs[0].width * zz + 6) + 6, 2 * (fs[0].height * zz + 6) + 6), (70, 74, 90, 255))
        for i, f in enumerate(fs[:8]):
            strip.alpha_composite(f.resize((f.width * zz, f.height * zz), Image.NEAREST), (6 + (i % 4) * (f.width * zz + 6), 6 + (i // 4) * (f.height * zz + 6)))
        strip = strip.convert('RGB')
        if strip.height > 244:
            k = 244 / strip.height
            strip = strip.resize((int(strip.width * k), 244), Image.NEAREST)
        S.items.append(('i', SUM.PAD + 4 * 526, y, strip))
        S.y = y + 244 + 14
    for t in ('· 大的是第一版；中的大约是它的六成，小的大约一半，小的比炮口还粗一圈（再小就看不清那道绿环了）。',
              '· 小的那颗会一圈圈翻滚（看得出头尾在转）；中的和大的只是轻轻晃，过了最高点头朝下是整张上下翻的。',
              '· 爆炸没动。选哪个大小我就把哪个导出成正式的 fx_px_mortar_shell，另外两个不进游戏。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    REVIEW.mkdir(parents=True, exist_ok=True)
    out.save(REVIEW / '甲虫炮弹_三个大小.png', optimize=True)
    FPS = 20
    n = int((td + len(blast) / 16 + 0.4) * FPS)
    gif = []
    for i in range(n):
        col = Image.new('RGB', (W * 2, H * 2 * 3 + 8), (20, 20, 24))
        for r, (key, _) in enumerate(VAR):
            col.paste(frame(i / FPS, key).resize((W * 2, H * 2), Image.NEAREST).convert('RGB'), (0, r * (H * 2 + 4)))
        gif.append(col)
    gif[0].save(REVIEW / '甲虫炮弹_三个大小.gif', save_all=True, append_images=gif[1:], duration=1000 // FPS, loop=0)
    print('→', (REVIEW / '甲虫炮弹_三个大小.png').relative_to(ROOT), out.size, '；动图', n, '帧（从上到下：大 / 中 / 小）')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:] or ['sheet', 'shell']
    {'gen': gen, 'sheet': sheet, 'anim': anim, 'export': export, 'preview': preview, 'sizes': sizes}[cmd](*args)
