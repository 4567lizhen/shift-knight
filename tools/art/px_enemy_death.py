"""敌人死亡动画（2026-11-25 Jacky：「给每个敌人都加入他们自己的死亡动画……玩家需要看到自己一炮下去，黑压压的敌人成片的倒下」）。

    python tools/art/px_enemy_death.py gen <编号...>        # 给 PixelLab 角色加一段 v3 文字动作「death」（朝右；蝙蝠朝右下），下载
    python tools/art/px_enemy_death.py export <编号...> [--manifest]   # 放进走路图同一个格子、同一个脚底偏移，出 <编号>_death（+ _death_glow）

做法：敌人都是 PixelLab 的「角色」（编号存在 production/state.json，普通鼠在 showroom/state.json），死亡动作直接加在同一个角色上，
造型不会跑偏。导出时**沿用走路那段的放法**（画布水平居中、纵向用走路那段的脚底偏移），所以帧大小、锚点、地面线和走路图一样。
发光件（毒绿 #7cff4f）抠成 _death_glow：前两帧亮、第 3 帧灭、第 4 帧暗亮一下、之后灭；灭了以后本体上的毒绿也压暗（「熄火」）。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402
import pixellab_sheet as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PIX = ROOT / 'raw' / 'art' / 'pixellab'
ART = ROOT / 'public' / 'assets' / 'art' / 'enemies' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '死亡动画'
GLOW = np.array(PAL.rgb('#7cff4f'), np.uint8)
DEAD_GLOW = np.array(PAL.rgb('#2b5e22'), np.uint8)          # 熄火后的眼睛 / 灯：腐蚀液最暗那级绿

PACE = ('Death animation. A heavy hit from the RIGHT side knocks it BACKWARD: in the first frame its head snaps back, its arms fly up '
        'and its body leans back (big clear silhouette change). It stumbles backward toward the LEFT, its feet slide out from under it, '
        'and it falls onto its BACK. It lands face-up with its head on the LEFT and its feet on the RIGHT, bounces once, then lies flat '
        'on its back, completely motionless, a corpse. It never falls forward and never lies face-down. It keeps facing right until it falls. '
        'No blood, no gore, no extra particles except what is described. Crisp pixel art, no motion blur.')

ENEMIES = {
    'enemy_cog_rat': dict(store='showroom', key='rat', dir='east', walk='walk',
                          what='The mechanical cog rat is flipped over onto its back by the hit, its four little legs stick up in the air '
                               'and twitch twice, then go still.',
                          what3d='dies: knocked backward by a heavy hit, it flips over onto its back with all four legs up in the air, '
                                 'legs twitch twice, then it lies still on its back'),
    'enemy_goblin_wild': dict(store='production', key='goblin_wild', dir='east', walk='walk',
                              what='The goblin buckles at the knees, then topples backward onto its back.'),
    'enemy_goblin_wild_armed': dict(store='production', key='goblin_wild_armed', dir='east', walk='walk',
                                    what='The weapon flies out of the goblin\'s hand and lands on the ground beside it, '
                                         'the goblin topples backward and lies flat on its back next to the dropped weapon.'),
    'enemy_rivet_goblin': dict(store='production', key='goblin_mod', dir='east', walk='walk',
                               what='A riveted iron plate bursts off its body with two small sparks, then the goblin collapses backward '
                                    'and lies flat on its back, the loose iron plate lying beside it.'),
    'enemy_steel_bat': dict(store='production', key='bat', dir='south-east', walk='fly',
                            what='The steel bat folds its wings, spins once as it drops out of the air, crashes onto the ground and '
                                 'lies broken and flat with its steel wings splayed.'),
    'enemy_iron_boar': dict(store='production', key='boar', dir='east', walk='walk',
                            what='The armored boar\'s front legs buckle, it tips over onto its side, a few sparks pop from its armor '
                                 'plates, then it lies on its side motionless.'),
    'enemy_mortar_beetle': dict(store='production', key='beetle', dir='east', walk='walk',
                                what='The beetle\'s legs fold under it, its shell cracks open, the mortar barrel on its back tilts over and '
                                     'a thin wisp of grey smoke rises, then it lies flat and still.'),
}

ELITE_KEYS = {'enemy_cog_rat': 'rat_elite', 'enemy_goblin_wild': 'goblin_wild_elite', 'enemy_goblin_wild_armed': 'goblin_wild_armed_elite',
              'enemy_rivet_goblin': 'goblin_mod_elite', 'enemy_steel_bat': 'bat_elite', 'enemy_iron_boar': 'boar_elite',
              'enemy_mortar_beetle': 'beetle_elite'}
for _base, _key in ELITE_KEYS.items():
    ENEMIES[_base + '_elite'] = dict(ENEMIES[_base], store='production', key=_key)


def base_id(eid):
    return eid[:-len('_elite')] if eid.endswith('_elite') else eid


def store_dir(cfg):
    return PIX / cfg['store'] / cfg['key']


def char_id(cfg):
    s = json.loads((PIX / cfg['store'] / 'state.json').read_text(encoding='utf-8'))
    return s['chars'][cfg['key']]['id']


def anim_folder(cfg, kind):
    info = json.loads((store_dir(cfg) / 'character.json').read_text(encoding='utf-8'))
    exact = [a for a in info['animations'] if a['folder'].split('/')[-1].startswith(f'{kind}_') and cfg['dir'] in a['directions']]
    hits = exact or [a for a in info['animations']        # 精确匹配（death_ 不含 death3d_ / deathi_）；没有再按名字找（鼠的走路叫 v3_walking）
                     if ((a.get('display_name') or '').startswith(kind) or kind in a['folder']) and cfg['dir'] in a['directions']]
    if not hits:
        raise SystemExit(f'{cfg["key"]} 没有 {kind} {cfg["dir"]}')
    # 同一种动作出过几次时取最新的（接口返回的列表是新的在前，不能取最后一个）：按文件夹修改时间
    hits.sort(key=lambda a: (store_dir(cfg) / a['folder']).stat().st_mtime)
    return hits[-1]['folder'].split('/', 1)[1]


def gen3d(eid):
    """mode=skeleton-v3 + 文字：先写成一段 3D 运动再画（接口说明：人形和四足都行），试四足的倒地方向能不能听话。"""
    cfg = ENEMIES[eid]
    cid = char_id(cfg)
    r = P.animate(cid, note=f'死亡动画（3D 运动）：{eid}', mode='skeleton-v3', frame_count=9,
                  action_description=cfg.get('what3d', cfg['what']), directions=[cfg['dir']],
                  animation_name=f'death3d {cfg["dir"]}')
    done = P.wait_jobs(r.get('background_job_ids') or [])
    bad = [j for j, v in done.items() if v.get('status') != 'completed']
    for j in bad:
        print('失败', eid, json.dumps(done[j].get('last_response'), ensure_ascii=False)[:300])
    P.fetch_character(cid, store_dir(cfg))
    return {'death3d': eid, 'failed_jobs': len(bad)}


def gen(eid):
    cfg = ENEMIES[eid]
    cid = char_id(cfg)
    r = P.animate(cid, note=f'死亡动画：{eid}', mode='v3', frame_count=8, action_description=cfg['what'] + ' ' + PACE,
                  directions=[cfg['dir']], animation_name=f'death {cfg["dir"]}', target_palette=PAL.target_palette('enemy'))
    done = P.wait_jobs(r.get('background_job_ids') or [])
    bad = [j for j, v in done.items() if v.get('status') != 'completed']
    for j in bad:
        print('失败', eid, json.dumps(done[j].get('last_response'), ensure_ascii=False)[:300])
    P.fetch_character(cid, store_dir(cfg))
    return {'death': eid, 'failed_jobs': len(bad)}


def manifest_entry(eid):
    m = json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))
    return next(a for a in m['assets'] if a['id'] == eid)


def placed(eid, kind):
    """按走路图的放法把某段动作的帧放进格子：返回 [68 格子 RGBA 数组], cell, base。"""
    cfg = ENEMIES[eid]
    e = manifest_entry(eid)
    cell = e['frameWidth']
    base = int(round(e['origin'][1] * cell))
    walk = S.anim_frames(store_dir(cfg), anim_folder(cfg, cfg['walk']))[cfg['dir']]
    feet = max(S.bbox_of(f)[3] for f in walk)
    cw = walk[0].size[0]
    dx, dy = (cell - cw) // 2, base - feet
    src = walk if kind == cfg['walk'] else S.anim_frames(store_dir(cfg), anim_folder(cfg, kind))[cfg['dir']]
    if src[0].size[0] != cw:                                   # 这段动作的画布和走路不一样大（精英野猪 132 / 168）：按它自己的画布居中、第 0 帧（站姿）脚底对地面线
        dx = (cell - src[0].size[0]) // 2
        dy = base - S.bbox_of(src[0])[3]
    out = []
    for f in src:
        g = PAL.snap(f, 'enemy')
        c = Image.new('RGBA', (cell, cell), (0, 0, 0, 0))
        c.paste(g, (dx, dy), g)
        out.append(np.asarray(c))
    return out, cell, base



# ───────────────────────── 人形（三种哥布林）：骨骼摆姿势 ─────────────────────────
# v3 文字动作两次都往前扑、脸朝下（模型习惯），所以人形改用骨架：姿势全由我定，往后（画面左边）仰面倒。
import px_knight_skel as KS  # noqa: E402

SKEL_OFF = (16, 12)              # 原图放进画布的位置（左边多留给往后倒）
HUMAN_BASE = {'enemy_goblin_wild', 'enemy_goblin_wild_armed', 'enemy_rivet_goblin'}
HUMAN = HUMAN_BASE | {e + '_elite' for e in HUMAN_BASE}


def canvas_of(eid):
    cfg = ENEMIES[eid]
    walk = S.anim_frames(store_dir(cfg), anim_folder(cfg, cfg['walk']))[cfg['dir']]
    return walk[0].size[0] + 24


def kp_px_c(kps, C):
    return {k['label']: (k['x'] * C, k['y'] * C) for k in kps}


def kp_frac_c(pts, C):
    return [{'label': j, 'x': float(np.clip(pts[j][0] / C, 0, 1)), 'y': float(np.clip(pts[j][1] / C, 0, 1))} for j in KS.JOINTS]


def mother80(eid):
    """原图（走路第 0 帧）放进 C×C 画布（C = 原图边长 + 24；普通 56 → 80，精英 76 → 100）。"""
    cfg = ENEMIES[eid]
    walk = S.anim_frames(store_dir(cfg), anim_folder(cfg, cfg['walk']))[cfg['dir']]
    f = PAL.snap(walk[0], 'enemy')
    C = walk[0].size[0] + 24
    c = Image.new('RGBA', (C, C), (0, 0, 0, 0))
    c.paste(f, SKEL_OFF, f)
    return c


def skel_dir(eid):
    d = store_dir(ENEMIES[eid]) / 'death_skel'
    d.mkdir(parents=True, exist_ok=True)
    return d


def estimate(eid):
    m = mother80(eid)
    r = P.call('POST', '/estimate-skeleton', {'image': KS.b64(m)}, timeout=120)
    P.log_usage('/estimate-skeleton', {'enemy': eid}, r, f'死亡动画骨架 {eid}')
    d = skel_dir(eid)
    (d / 'mother.json').write_text(json.dumps(r['keypoints'], ensure_ascii=False, indent=1), encoding='utf-8')
    m.save(d / 'mother80.png')
    return r['keypoints']


def fall_back_poses(M, k=1.0):
    """往后（画面左边）仰面倒的 7 个姿势：中招后仰 → 踉跄 → 倒下 → 砸地 → 弹一下 → 躺平 → 躺平。"""
    G = max(M['LEFT LEG'][1], M['RIGHT LEG'][1])
    hip0 = (np.array(M['LEFT HIP']) + np.array(M['RIGHT HIP'])) / 2
    H = G - hip0[1]
    P_ = []
    plan = [  # lean（负 = 头往左）、胯下沉、左右挪、两脚（相对胯：x, 离地抬高）、两手（相对肩：x, y）
        dict(lean=-24, drop=1, sx=-1, feet=((3, 0), (-2, 0)), hands=((6, -9), (8, -7))),
        dict(lean=-42, drop=3, sx=-3, feet=((7, 2), (0, 0)), hands=((3, -11), (6, -10))),
        dict(lean=-64, drop=H * 0.55, sx=-4, feet=((9, 6), (6, 3)), hands=((-2, -9), (2, -10))),
        dict(lean=-86, drop=H - 2, sx=-5, feet=((11, 5), (12, 3)), hands=((-5, 2), (-1, 3))),
        dict(lean=-80, drop=H - 3.5, sx=-5, feet=((11, 3), (12, 2)), hands=((-3, 1), (3, 1))),
        dict(lean=-90, drop=H - 1.0, sx=-5, feet=((13, 0), (14, 0)), hands=((5, 2), (6, 1))),     # 躺平：两手顺着身体搭在地上、腿伸直
        dict(lean=-90, drop=H - 1.0, sx=-5, feet=((13, 0), (14, 0)), hands=((5, 2), (6, 1))),
    ]
    if k != 1.0:                                               # 精英：位移按身高比例放大（角度、胯下沉不放大）
        for q in plan:
            q['sx'] *= k
            q['feet'] = tuple((fx * k, lift * k) for fx, lift in q['feet'])
            q['hands'] = tuple((hx_ * k, hy_ * k) for hx_, hy_ in q['hands'])
    for q in plan:
        o, h = KS.body(M, lean=q['lean'], drop=q['drop'], shift=(q['sx'], 0))
        hx, hy = h
        flat = q['lean'] <= -86
        for side, (fx, lift) in zip(('LEFT', 'RIGHT'), q['feet']):
            ax, ay = hx + fx, G - lift
            if flat:                                           # 躺平：腿伸直贴地（膝盖不弓起来，尸体才够矮）
                KS.leg(o, side, ((hx + ax) / 2, max(hy, ay) - 0.5), (ax, ay))
            else:
                KS.leg(o, side, ((hx + ax) / 2 + 1.5, (hy + ay) / 2 - 1.5), (ax, ay))
        for side, (hx_, hy_) in zip(('RIGHT', 'LEFT'), q['hands']):
            KS.arm(o, side, (hx_ * 0.55, hy_ * 0.5), (hx_, hy_))
        P_.append({j: tuple(map(float, o[j])) for j in KS.JOINTS})
    return P_


def body_scale(eid):
    """精英比普通高多少（按走路最高身高比）。"""
    if not eid.endswith('_elite'):
        return 1.0

    def tall(e):
        cfg = ENEMIES[e]
        walk = S.anim_frames(store_dir(cfg), anim_folder(cfg, cfg['walk']))[cfg['dir']]
        return max(S.bbox_of(f)[3] - S.bbox_of(f)[1] for f in walk)
    return tall(eid) / tall(base_id(eid))


def preview_poses(eid):
    d = skel_dir(eid)
    C = canvas_of(eid)
    M = kp_px_c(json.loads((d / 'mother.json').read_text(encoding='utf-8')), C)
    poses = fall_back_poses(M, body_scale(eid))
    m = Image.open(d / 'mother80.png').convert('RGB')
    from PIL import ImageDraw
    tiles = []
    for i, pz in enumerate(poses):
        im = m.resize((C * 4, C * 4), Image.NEAREST)
        dr = ImageDraw.Draw(im)
        for a_, b_ in KS.BONES:
            dr.line([(pz[a_][0] * 4, pz[a_][1] * 4), (pz[b_][0] * 4, pz[b_][1] * 4)], fill=(255, 80, 80) if 'RIGHT' in a_ + b_ else (80, 200, 255), width=2)
        tiles.append(im)
    W = sum(t.width for t in tiles)
    out = Image.new('RGB', (W, tiles[0].height))
    x = 0
    for t in tiles:
        out.paste(t, (x, 0))
        x += t.width
    REVIEW.mkdir(parents=True, exist_ok=True)
    out.save(REVIEW / f'{eid}_骨架.png')
    return REVIEW / f'{eid}_骨架.png'


def gen_skel(eid, seed=8101):
    cfg = ENEMIES[eid]
    d = skel_dir(eid)
    C = canvas_of(eid)
    M = kp_px_c(json.loads((d / 'mother.json').read_text(encoding='utf-8')), C)
    poses = fall_back_poses(M, body_scale(eid))
    info = json.loads((store_dir(cfg) / 'character.json').read_text(encoding='utf-8'))
    desc = (info.get('prompt') or '') + ' ' + cfg['what'] + ' Crisp pixel art, no motion blur, no blood.'
    body_ = {'description': desc[:1900], 'action': 'death', 'direction': 'east', 'view': 'low top-down',
             'first_frame': KS.b64(Image.open(d / 'mother80.png')), 'first_frame_keypoints': kp_frac_c(M, C),
             'keypoints': [kp_frac_c(pz, C) for pz in poses], 'template_id': 'mannequin', 'seed': seed, 'no_background': True}
    r = P.call('POST', '/animate-with-skeleton-v3', body_, timeout=300)
    P.log_usage('/animate-with-skeleton-v3', {'enemy': eid, 'frames': len(poses)}, r, f'死亡动画（骨架）{eid}')
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    imgs = (j.get('last_response') or {}).get('images') or []
    import base64
    import io
    for f_ in d.glob('[0-9][0-9].png'):
        f_.unlink()
    for i, im in enumerate(imgs[:len(poses)]):
        data = im.get('base64') if isinstance(im, dict) else im
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i:02d}.png')
    return {'enemy': eid, 'frames': len(imgs)}


def skel_frames(eid):
    """骨架出的 80×80 帧 → 走路图那个格子（同一个偏移）。"""
    import glob
    cfg = ENEMIES[eid]
    e = manifest_entry(eid)
    cell = e['frameWidth']
    base = int(round(e['origin'][1] * cell))
    walk = S.anim_frames(store_dir(cfg), anim_folder(cfg, cfg['walk']))[cfg['dir']]
    feet = max(S.bbox_of(f)[3] for f in walk)
    cw = walk[0].size[0]
    dx, dy = (cell - cw) // 2, base - feet
    ox, oy = dx - SKEL_OFF[0], dy - SKEL_OFF[1]
    out = []
    for fp in sorted(glob.glob(str(skel_dir(eid) / '[0-9][0-9].png'))):
        g = PAL.snap(Image.open(fp).convert('RGBA'), 'enemy')
        c = Image.new('RGBA', (cell, cell), (0, 0, 0, 0))
        c.paste(g, (ox, oy), g)
        out.append(np.asarray(c))
    return out, cell, base



# ───────────────────────── 起止帧插值：起始 = 走路第 0 帧，结束 = 本地做好的尸体 ─────────────────────────
def walk0(eid):
    cfg = ENEMIES[eid]
    walk = S.anim_frames(store_dir(cfg), anim_folder(cfg, cfg['walk']))[cfg['dir']]
    return walk[0].convert('RGBA'), max(S.bbox_of(f)[3] for f in walk)


def end_rat(eid):
    """鼠：上下翻过来（四脚朝天），背贴到走路的地面线上。"""
    im, feet = walk0(eid)
    a = np.asarray(im)[::-1].copy()
    ys = np.where(a[..., 3].any(1))[0]
    shift = feet - ys.max()
    out = np.zeros_like(a)
    if shift >= 0:
        out[shift:] = a[:a.shape[0] - shift]
    else:
        out[:shift] = a[-shift:]
    return Image.fromarray(out)


def end_beetle(eid):
    """甲虫：细腿去掉（开运算），身子落到地面；壳上一道之字形裂缝；背上的炮管按列错位往左下歪倒；上方一小缕烟。"""
    import cv2
    im, feet = walk0(eid)
    a = np.asarray(im).copy()
    al = (a[..., 3] > 0).astype(np.uint8)
    body = cv2.morphologyEx(al, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(bool)
    n, lab, st, _ = cv2.connectedComponentsWithStats(body.astype(np.uint8), connectivity=8)
    if n > 1:
        body = lab == (1 + int(np.argmax(st[1:, 4])))
    body = cv2.dilate(body.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & (al > 0)
    b = np.zeros_like(a)
    b[body] = a[body]
    ys, xs = np.where(body)
    top, bot = ys.min(), ys.max()
    # 炮管：身体最上面 30% 那几行，按列错位往左下歪（越靠右下得越多）
    cut = int(top + (bot - top) * 0.3)
    barrel = b.copy()
    barrel[cut:] = 0
    b[:cut] = 0
    bx = np.where(barrel[..., 3].any(0))[0]
    tilted = np.zeros_like(barrel)
    if len(bx):
        for x in range(a.shape[1]):
            col = barrel[:, x]
            if not col[..., 3].any():
                continue
            d = int(round((x - bx.min()) / max(1, bx.max() - bx.min()) * 10)) + 6
            for y in np.where(col[..., 3] > 0)[0]:
                Y, X = y + d, x - 6
                if 0 <= Y < a.shape[0] and 0 <= X < a.shape[1]:
                    tilted[Y, X] = col[y]
    out = b.copy()
    m = tilted[..., 3] > 0
    out[m] = tilted[m]
    # 整个落到地面
    ys2 = np.where(out[..., 3].any(1))[0]
    shift = feet - ys2.max()
    out = np.roll(out, shift, axis=0)
    if shift > 0:
        out[:shift] = 0
    # 裂缝：壳中间一道之字形暗线
    ys3, xs3 = np.where(out[..., 3] > 0)
    cx = int(np.median(xs3))
    yt, yb = ys3.min() + 4, ys3.max() - 3
    ink = np.array(PAL.rgb('#1e1517'), np.uint8)
    for i, y in enumerate(range(yt, yb)):
        x = cx + (1 if (i // 2) % 2 else -1)
        if out[y, x, 3]:
            out[y, x, :3] = ink
            out[y, x, 3] = 255
    # 一小缕烟
    grey = np.array(PAL.rgb('#96908a'), np.uint8)
    for (dx, dy) in ((0, 0), (1, -1), (0, -2), (-1, -3), (0, -4)):
        X, Y = cx - 10 + dx, ys3.min() - 3 + dy
        if 0 <= Y < out.shape[0] and 0 <= X < out.shape[1]:
            out[Y, X, :3] = grey
            out[Y, X, 3] = 255
    return Image.fromarray(out)


END = {'enemy_cog_rat': end_rat, 'enemy_mortar_beetle': end_beetle, 'enemy_mortar_beetle_elite': end_beetle}


def gen_interp(eid, seed=None):
    cfg = ENEMIES[eid]
    cid = char_id(cfg)
    start, _ = walk0(eid)
    end = END[eid](eid)
    d = store_dir(cfg) / 'death_interp'
    d.mkdir(parents=True, exist_ok=True)
    start.save(d / 'start.png')
    end.save(d / 'end.png')
    seed = seed if seed is not None else (8211 if eid.endswith('_elite') else 8201)
    what = cfg['what'] + (' No liquid, no splashes, no green fluid.' if eid.endswith('_elite') else '')
    r = P.animate(cid, note=f'死亡动画（起止帧插值）：{eid}', mode='v3', frame_count=8, action_description=what + ' ' + PACE,
                  directions=[cfg['dir']], animation_name=f'deathi {cfg["dir"]}', custom_start_frame=KS.b64(start),
                  end_frame=KS.b64(end), keep_first_frame=False, target_palette=PAL.target_palette('enemy'), seed=seed)
    done = P.wait_jobs(r.get('background_job_ids') or [])
    bad = [j for j, v in done.items() if v.get('status') != 'completed']
    for j in bad:
        print('失败', eid, json.dumps(done[j].get('last_response'), ensure_ascii=False)[:300])
    P.fetch_character(cid, store_dir(cfg))
    return {'deathi': eid, 'failed_jobs': len(bad)}


GLOW_ON = [1.0, 1.0, 0.0, 0.5, 0.0, 0.0, 0.0, 0.0]          # 发光件：亮、亮、灭、暗亮一下、灭……


USE = {'enemy_mortar_beetle': 'deathi', 'enemy_mortar_beetle_elite': 'deathi'}   # 编号 -> 用哪段（默认 'death' 文字 v3；'deathi' 起止帧插值；'death3d' 3D 运动）；人形一律骨架
# 2026-11-25 试过的：鼠 3D 运动变成一团、起止帧插值最后又站回去 → 用文字 v3；野猪 3D 运动不侧翻 → 用文字 v3；甲虫文字 v3 没死 → 起止帧插值


def export(eid, manifest=False, fps=14, hold=None):
    if eid not in HUMAN and USE.get(eid) == 'deathi':
        frames, cell, base = placed(eid, 'deathi')             # keep_first_frame=False：8 帧全是生成的
    elif eid not in HUMAN and USE.get(eid) == 'death3d':
        frames, cell, base = placed(eid, 'death3d')
        frames = frames[1:]                                    # 第 0 帧是起始姿势
    elif eid in HUMAN:
        frames, cell, base = skel_frames(eid)
        frames = frames[:-1] + [frames[-2]]                    # 最后两帧一模一样：躺着不动
    else:
        frames, cell, base = placed(eid, 'death')
        frames = frames[1:]                                    # v3 第 0 帧是起始姿势（站着），不要
    frames = [f.copy() for f in frames]
    if hold is None:                                           # 第一帧（中招）和最后一帧（尸体）各停 2 拍
        hold = tuple([2] + [1] * (len(frames) - 2) + [2])
    glow_frames, has_glow = [], False
    for i, f in enumerate(frames):
        m = (f[..., :3] == GLOW).all(-1) & (f[..., 3] > 0)
        g = np.zeros_like(f)
        k = GLOW_ON[i] if i < len(GLOW_ON) else 0.0
        if m.any():
            has_glow = True
            if k >= 1.0:
                g[m] = list(GLOW) + [255]
            elif k > 0:
                g[m] = list(PAL.rgb('#3d8f2a')) + [255]
            if k < 1.0:
                f[m] = list(DEAD_GLOW) + [255]               # 灭了：本体上的毒绿也压暗
        glow_frames.append(g)
    fname = eid.replace('enemy_', '')
    ART.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.concatenate(frames, axis=1)).save(ART / f'{fname}_death.png')
    we = manifest_entry(eid)
    hs = []
    for f in frames:
        ys = np.where(f[..., 3].any(1))[0]
        hs.append(int(ys.max() - ys.min() + 1) if len(ys) else 0)
    walk_frames, _, _ = placed(eid, ENEMIES[eid]['walk'])
    wh = max(int(np.ptp(np.where(w[..., 3].any(1))[0]) + 1) for w in walk_frames)
    ent = [{'id': f'{eid}_death', 'type': 'spritesheet', 'path': f'art/enemies/px/{fname}_death.png', 'frameWidth': cell,
            'frameHeight': cell, 'frames': len(frames), 'fps': fps, 'hold': list(hold[:len(frames)]), 'loop': False,
            'displayHeight': we['displayHeight'], 'origin': we['origin'], 'pixelArt': True, 'status': 'sample',
            'note': f'{eid} 的死亡动画（朝右，往后 = 往画面左边倒；最后一帧是尸体，代码留在地上几秒）。'
                    f'{len(frames)} 帧，高 {hs[0]}→{hs[-1]}（走路最高 {wh}）。帧大小、锚点和走路图一样。'}]
    if has_glow:
        Image.fromarray(np.concatenate(glow_frames, axis=1)).save(ART / f'{fname}_death_glow.png')
        ent.append(dict(ent[0], id=f'{eid}_death_glow', path=f'art/enemies/px/{fname}_death_glow.png',
                        note=f'{eid}_death 的发光件（毒绿）：前两帧亮、第 3 帧灭、第 4 帧暗亮一下、之后灭（本体上的毒绿同时压暗）。'))
    if manifest:
        import px_export_showroom as EX
        EX.upsert(ent)
    return frames, glow_frames, walk_frames, hs, wh


def review(eid, frames, walk_frames, hs, wh):
    """逐帧条（4 倍）：第一格是走路第 0 帧，后面是死亡 8 帧；格子底下画脚底线。"""
    from PIL import ImageDraw
    REVIEW.mkdir(parents=True, exist_ok=True)
    cell = frames[0].shape[0]
    e = manifest_entry(eid)
    base = int(round(e['origin'][1] * cell))
    S_ = 4 if cell <= 56 else (3 if cell <= 92 else 2)
    row = [walk_frames[0]] + frames
    W = len(row) * (cell * S_ + 6)
    im = Image.new('RGB', (W, cell * S_ + 18), (34, 30, 28))
    d = ImageDraw.Draw(im)
    for i, f in enumerate(row):
        bg = Image.new('RGBA', (cell, cell), (58, 54, 50, 255))
        bg.alpha_composite(Image.fromarray(f))
        z = bg.resize((cell * S_, cell * S_), Image.NEAREST).convert('RGB')
        x = i * (cell * S_ + 6)
        im.paste(z, (x, 16))
        d.line([(x, 16 + base * S_), (x + cell * S_, 16 + base * S_)], fill=(90, 200, 90))
        d.text((x + 2, 2), 'walk' if i == 0 else f'{i - 1} h{hs[i - 1]}', fill=(255, 220, 120))
    im.save(REVIEW / f'{eid}_逐帧.png')
    return REVIEW / f'{eid}_逐帧.png'


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'skel-estimate':
        for eid in a[1:]:
            PR.step(f'death_skel_est_{eid}', 1, lambda s_, e_: {'kp': len(estimate(e_))}, eid)
            print(preview_poses(eid))
    elif a[0] == 'skel-preview':
        for eid in a[1:]:
            print(preview_poses(eid))
    elif a[0] == 'skel-gen':
        for eid in a[1:]:
            PR.step(f'death_skel_{eid}', 6, lambda s_, e_: gen_skel(e_), eid)
    elif a[0] == 'end-preview':
        from PIL import ImageDraw
        tiles = []
        for eid in a[1:]:
            st_, _ = walk0(eid)
            en = END[eid](eid)
            for im_ in (st_, en):
                bg = Image.new('RGBA', im_.size, (58, 54, 50, 255))
                bg.alpha_composite(im_)
                tiles.append(bg.resize((im_.width * 5, im_.height * 5), Image.NEAREST).convert('RGB'))
        W = sum(t.width + 6 for t in tiles)
        o = Image.new('RGB', (W, max(t.height for t in tiles)), (20, 20, 20))
        x = 0
        for t in tiles:
            o.paste(t, (x, 0))
            x += t.width + 6
        REVIEW.mkdir(parents=True, exist_ok=True)
        o.save(REVIEW / '尸体结束帧.png')
        print(REVIEW / '尸体结束帧.png')
    elif a[0] == 'geni':
        for eid in a[1:]:
            PR.step(f'deathi_{eid}', 6, lambda s_, e_: gen_interp(e_), eid)
    elif a[0] == 'gen3d':
        for eid in a[1:]:
            PR.step(f'death3d_{eid}', 6, lambda s_, e_: gen3d(e_), eid)
    elif a[0] == 'gen':
        for eid in a[1:]:
            PR.step(f'death_{eid}', 4, lambda s_, e_: gen(e_), eid)
    elif a[0] == 'export':
        for x in a[1:]:
            if x.startswith('--use3d='):
                for e_ in x.split('=', 1)[1].split(','):
                    USE[e_] = 'death3d'
            if x.startswith('--usei='):
                for e_ in x.split('=', 1)[1].split(','):
                    USE[e_] = 'deathi'
        for eid in [x for x in a[1:] if not x.startswith('--')]:
            fr, gl, wf, hs, wh = export(eid, manifest='--manifest' in a)
            print(eid, '高', hs, '走路最高', wh, '尸体 / 走路', round(hs[-1] / wh, 2), review(eid, fr, wf, hs, wh))
