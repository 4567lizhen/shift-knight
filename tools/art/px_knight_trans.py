"""骑士换挡过渡 3 段 + 挥刀（2026-11-25 主线派活，P4 方案的后半；新造型）。

    python tools/art/px_knight_trans.py preview <朝向>
    python tools/art/px_knight_trans.py gen <朝向> [trans|slash]
    python tools/art/px_knight_trans.py build [朝向 ...] [--export]     # 西边 3 向镜像

编号（每个朝向一套，<朝向> 同其他骑士图：east / south_east / …）：
- knight_px_shift_up1_<朝向>：1 档滑行 → 2 档前探，4 帧，最后一帧 = 前探第 0 帧
- knight_px_shift_up2_<朝向>：3 档前探 → 4 档冲刺，4 帧，最后一帧 = 冲刺第 0 帧
- knight_px_shift_down_<朝向>：降回 1 档的刹车（冲刺 / 前探 → 直身、脚往前蹬 → 滑行），4 帧，最后一帧 = 滑行第 0 帧
- knight_px_slash_<朝向>：挥刀 6 帧（蓄力 → 举刀 → 劈下 → 收势 → 回滑行），最后一帧 = 滑行第 0 帧
做法同第四轮：骨骼摆姿势（母帧 = 新造型），过渡帧 = 两套第 0 帧之间按关节插、中间加一下下沉（换挡的「咔」）；挥刀身体姿势由我摆，AI 照着画。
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
import px_production as PR  # noqa: E402
import px_knight_moves as KM  # noqa: E402
import px_knight_v2 as V  # noqa: E402
import px_knight_skel as KS  # noqa: E402

GEN = ['east', 'south-east', 'south', 'north-east', 'north']
MIRROR = {'west': 'east', 'south-west': 'south-east', 'north-west': 'north-east'}
SLASH_DESC = V.DESC.replace('one-handed sword sheathed in a brown scabbard at his left hip, empty hands',
                            'swinging a short one-handed steel sword with his right hand in a fast forward slash: the blade always points '
                            'ahead of him in the direction he is facing, never behind his back; an empty brown scabbard at his left hip')
FPS = {'shift_up1': 16, 'shift_up2': 16, 'shift_down': 14, 'slash': 20}


def dip(p, k):
    """换挡那一下往下一沉：上半身和胯往下 k 格，膝盖往下 k/2，脚踝不动。"""
    o = {}
    for j, (x, y) in p.items():
        if j.endswith(' LEG'):
            o[j] = (x, y)
        elif j.endswith(' KNEE'):
            o[j] = (x, y + k / 2)
        else:
            o[j] = (x, y + k)
    return o


def key0(d):
    s = V.sets_v2(d)
    return s['skate'][2][0], s['sprint'][2][0], s['dash'][2][0]


def trans_poses(d):
    """12 个：up1 4 + up2 4 + down 4。"""
    sk, sp, da = key0(d)
    R = KS.rig_of(d)
    f = KS.gvec(d)
    up1 = [dip(V.lerp(sk, sp, 0.3), 2), dip(V.lerp(sk, sp, 0.6), 3), dip(V.lerp(sk, sp, 0.85), 1), sp]
    up2 = [dip(V.lerp(sp, da, 0.3), 2), dip(V.lerp(sp, da, 0.6), 3), dip(V.lerp(sp, da, 0.85), 1), da]
    # 刹车：直身略往后仰、两脚往前蹬（脚跟着地）、两手往外撑
    R.body(lean_g=f, lean=-12, drop=3)
    R.leg('LEFT', 6 * f + R.side('LEFT', 3), bend=1, kup=0.5)
    R.leg('RIGHT', 4 * f + R.side('RIGHT', 3), bend=1, kup=0.5)
    for s in ('LEFT', 'RIGHT'):
        R.arm(s, -4 * f + R.side(s, 7), down=-2)
    brake = R.pose()
    down = [V.lerp(da, brake, 0.5), brake, V.lerp(brake, sk, 0.5), sk]
    return up1 + up2 + down


def slash_poses(d):
    sk = key0(d)[0]
    R = KS.rig_of(d)
    f = KS.gvec(d)
    L, Rt = 'LEFT', 'RIGHT'
    out = []
    plan = [  # (前倾, 右手（地面向量, 往下）, 左手)
        (15, (-7 * f + R.side(Rt, 4), -10), (5 * f + R.side(L, 3), 4)),      # 蓄力：右手往后上方
        (18, (2 * f + R.side(Rt, 2), -13), (6 * f + R.side(L, 3), 3)),        # 举刀过头
        (30, (11 * f + R.side(L, 2), 2), (-3 * f + R.side(L, 5), 2)),         # 劈下：右手往前下方横过身前
        (28, (4 * f + R.side(L, 7), 8), (-5 * f + R.side(L, 6), 0)),          # 收势：右手落到左下
    ]
    for lean, (rh, rd), (lh, ld) in plan:
        R.body(lean_g=f, lean=lean, drop=4, shift_g=f)
        R.leg(L, 3 * f + R.side(L, 3), bend=2.5, kup=1)
        R.leg(Rt, -6 * f + R.side(Rt, 4), lift=1, bend=1, kup=1)
        R.arm(Rt, rh, down=rd)
        R.arm(L, lh, down=ld)
        out.append(R.pose())
    out.append(V.lerp(out[-1], sk, 0.5))
    out.append(sk)
    return out


def gen(d, what, seed=None):
    seed = seed if seed is not None else (7611 if what == 'slash' else 7601)   # 挥刀 7611：剑往前扫（7601 那版剑尖一直朝后）
    poses = trans_poses(d) if what == 'trans' else slash_poses(d)
    R = KS.rig_of(d)
    m = KS.mother80(d)
    body_ = {'description': V.DESC if what == 'trans' else SLASH_DESC, 'action': what, 'direction': d, 'view': 'low top-down',
             'first_frame': KS.b64(Image.fromarray(m)), 'first_frame_keypoints': KS.kp_frac(R.M),
             'keypoints': [KS.kp_frac(p) for p in poses], 'template_id': 'mannequin', 'seed': seed, 'no_background': True}
    r = P.call('POST', '/animate-with-skeleton-v3', body_, timeout=300)
    P.log_usage('/animate-with-skeleton-v3', {'kind': what, 'facing': d, 'frames': len(poses), 'trans': True}, r, f'骑士 {what}（朝 {d}）')
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
    imgs = (j.get('last_response') or {}).get('images') or []
    dd = V.OUT2 / d / what
    dd.mkdir(parents=True, exist_ok=True)
    for f_ in dd.glob('*.png'):
        f_.unlink()
    for i, im in enumerate(imgs[:len(poses)]):
        data = im.get('base64') if isinstance(im, dict) else im
        Image.open(io.BytesIO(base64.b64decode(data))).save(dd / f'{i:02d}.png')
    (dd / 'poses.json').write_text(json.dumps({'view': d, 'facing': d, 'G': R.G, 'poses': poses}, indent=1), encoding='utf-8')
    return {'kind': what, 'facing': d, 'frames': len(imgs)}


def _shift_y(f, dy):
    g = np.zeros_like(f)
    if dy > 0:
        g[dy:] = f[:-dy]
    elif dy < 0:
        g[:dy] = f[-dy:]
    else:
        g = f.copy()
    return g


def _top(f):
    return int(np.where(f[..., 3].any(1))[0].min())


def _bot(f):
    return int(np.where(f[..., 3].any(1))[0].max())


def built(d):
    tr, _, _ = KS.place8('trans', d, head=True)
    sl, _, _ = KS.place8('slash', d, head=False)
    sl = [sl[0]] + [KS.paste_head_r(f, sl[0]) for f in sl[1:]]
    _, tp = V.load_poses('trans', d)
    # 最后一帧换成真正的那一套第 0 帧（导出的图），保证接上时一点不跳
    sk0 = KS.sheet_frames(f'knight_px_skate_{KM.us(d)}')[0]
    sp0 = KS.sheet_frames(f'knight_px_sprint_{KM.us(d)}')[0]
    da0 = KS.sheet_frames(f'knight_px_dash_{KM.us(d)}')[0]

    def anchored(frs, poses, tgt, tpose):
        """过渡帧以接上的那一帧为准：每帧「头顶 − 骨架鼻子」和目标帧一样（目标帧是导出的、按头对齐过的）。"""
        ref = _top(tgt) - tpose['NOSE'][1]
        return [_shift_y(f, int(round(ref - (_top(f) - p['NOSE'][1])))) for f, p in zip(frs, poses)]
    up1 = anchored(tr[0:3], tp[0:3], sp0, tp[3]) + [sp0]
    up2 = anchored(tr[4:7], tp[4:7], da0, tp[7]) + [da0]
    dn = anchored(tr[8:11], tp[8:11], sk0, tp[11]) + [sk0]
    # 挥刀：举起的剑会顶到最上面，按头对不了 → 按脚底对到滑行第 0 帧（腿一直是同一个站姿）
    sl = [_shift_y(f, _bot(sk0) - _bot(f)) for f in sl[0:5]] + [sk0]
    return {'shift_up1': up1, 'shift_up2': up2, 'shift_down': dn, 'slash': sl}


NOTE = {
    'shift_up1': '骑士换挡过渡：1 档滑行 → 2 档前探（{d}），4 帧一次性，中间往下一沉（换挡的「咔」），最后一帧 = 前探第 0 帧。',
    'shift_up2': '骑士换挡过渡：3 档前探 → 4 档冲刺（{d}），4 帧一次性，中间往下一沉，最后一帧 = 冲刺第 0 帧。',
    'shift_down': '骑士降回 1 档的刹车（{d}）：冲刺 / 前探 → 直身略后仰、脚往前蹬 → 滑行，4 帧一次性，最后一帧 = 滑行第 0 帧。',
    'slash': '骑士挥刀（{d}）：蓄力 → 举刀过头 → 劈下横过身前 → 收势 → 回滑行，6 帧一次性，最后一帧 = 滑行第 0 帧。',
}


def build(dirs, export=False):
    import px_export_showroom as EX
    res = {}
    for d in dirs:
        for k, fr in built(d).items():
            res[f'knight_px_{k}_{KM.us(d)}'] = (k, d, fr)
    if export:
        for dst, src in MIRROR.items():
            if any(r[1] == src for r in res.values()):
                for k in FPS:
                    s = res.get(f'knight_px_{k}_{KM.us(src)}')
                    if s:
                        res[f'knight_px_{k}_{KM.us(dst)}'] = (k, dst, [f[:, ::-1].copy() for f in s[2]])
        ents = []
        for nm, (k, d, fr) in res.items():
            Image.fromarray(np.concatenate(fr, axis=1)).save(KM.ART / f'{nm}.png')
            ents.append({'id': nm, 'type': 'spritesheet', 'path': f'art/characters/px/{nm}.png', 'frameWidth': KM.CELL,
                         'frameHeight': KM.CELL, 'frames': len(fr), 'fps': FPS[k], 'loop': False, 'displayHeight': KM.CELL * 2,
                         'origin': [0.5, 0.75], 'pixelArt': True, 'status': 'sample', 'core': None, 'note': NOTE[k].format(d=d)})
        EX.upsert(ents)
    return res


def review(res, tag):
    V.REVIEW.mkdir(parents=True, exist_ok=True)
    S = 3
    rows = []
    for nm, (k, d, fr) in res.items():
        row = Image.new('RGB', (len(fr) * (KM.CELL * S + 3) + 4, KM.CELL * S + 16), (20, 20, 20))
        ImageDraw.Draw(row).text((4, 2), f'{nm} {len(fr)} 帧 {FPS[k]} fps', fill=(255, 220, 120))
        for i, f in enumerate(fr):
            bg = Image.new('RGBA', (KM.CELL, KM.CELL), (58, 54, 50, 255))
            bg.alpha_composite(Image.fromarray(f))
            row.paste(bg.resize((KM.CELL * S, KM.CELL * S), Image.NEAREST).convert('RGB'), (4 + i * (KM.CELL * S + 3), 14))
        rows.append(row)
    W = max(r.width for r in rows)
    o = Image.new('RGB', (W, sum(r.height + 4 for r in rows)), (12, 12, 12))
    y = 0
    for r in rows:
        o.paste(r, (0, y))
        y += r.height + 4
    o.save(V.REVIEW / f'换挡挥刀_逐帧_{tag}.png')
    return V.REVIEW / f'换挡挥刀_逐帧_{tag}.png'


def preview(d):
    S = 3
    tiles = []
    for name, poses in (('trans', trans_poses(d)), ('slash', slash_poses(d))):
        m = KS.mother80(d)
        for i, p in enumerate(poses):
            tmp = V.OUT2 / '_preview.png'
            KS.draw_skel(m, p, tmp, S=S)
            im = Image.open(tmp).convert('RGB')
            ImageDraw.Draw(im).text((3, 3), f'{name} {i}', fill=(255, 255, 0))
            tiles.append(im)
    cols = 6
    W, H = tiles[0].size
    sheet = Image.new('RGB', (cols * (W + 3), ((len(tiles) + cols - 1) // cols) * (H + 3)), (40, 40, 48))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * (W + 3), (i // cols) * (H + 3)))
    sheet.save(V.REVIEW / f'换挡挥刀_骨架_{d}.png')
    return V.REVIEW / f'换挡挥刀_骨架_{d}.png'


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'preview':
        print(preview(a[1]))
    elif a[0] == 'gen':
        d = a[1]
        for what in (a[2:] or ['trans', 'slash']):
            PR.step(f'knight_{what}_{d}', 6, lambda s_, w_: gen(d, w_), what)
    elif a[0] == 'build':
        dirs = [x for x in a[1:] if not x.startswith('--')] or GEN
        print(review(build(dirs, export='--export' in a), '_'.join(dirs) if len(dirs) < 3 else 'all'))
    else:
        raise SystemExit(__doc__)
