"""敌人死亡动画（2026-11-25 Jacky：「给每个敌人都加入他们自己的死亡动画……玩家需要看到自己一炮下去，黑压压的敌人成片的倒下」）。

    python tools/art/px_enemy_death.py gen <编号...>        # 给 PixelLab 角色加一段 v3 文字动作「death」（朝右；蝙蝠朝右下），下载
    python tools/art/px_enemy_death.py export <编号...> [--manifest]   # 放进走路图同一个格子、同一个脚底偏移，出 <编号>_death（+ _death_glow）

第 2–5 种死法（做法表 VARIANTS，精英沿用）：
    python tools/art/px_enemy_death.py end-preview-n <编号> flip,ball,...      # 先看本地做的尸体结束帧（不花次数）
    python tools/art/px_enemy_death.py skel-preview-n <编号> 3                 # 先看人形骨架姿势（不花次数）
    python tools/art/px_enemy_death.py queue <编号>:2,3,4,5 ... [--seed=N]     # 排队交 PixelLab（同时最多 8 个，满了自动等）
    python tools/art/px_enemy_death.py export-n <编号> 2,3,4,5 [--manifest]    # 出 <编号>_death2..5（+ _glow）、逐帧条、五种尸体图
    python tools/art/px_enemy_death_check.py crowd                              # 成片倒下实机图 + 五种尸体总览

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
    pick = ANIM_PICK.get((cfg['key'], kind))
    if pick:
        return f'{pick}'
    # 同一种动作出过几次时取最新的（接口返回的列表是新的在前，不能取最后一个）：按文件夹修改时间
    hits.sort(key=lambda a: (store_dir(cfg) / a['folder']).stat().st_mtime)
    return hits[-1]['folder'].split('/', 1)[1]


# 同一种动作出过几次、要用的不是最新那次：(角色 key, 动作) -> 文件夹名
ANIM_PICK = {('beetle_elite', 'deathi2'): 'deathi2_east__45d6bedb',      # 第一版（后两版喷绿更厉害），绿色特效后处理删掉
             ('beetle_elite', 'deathi5'): 'deathi5_east__703f6f53'}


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


def placed(eid, kind, pad=0):
    """按走路图的放法把某段动作的帧放进格子：返回 [格子 RGBA 数组], cell, base。pad > 0：格子四周各多 pad 格（先别切）。"""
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
        c = Image.new('RGBA', (cell + 2 * pad, cell + 2 * pad), (0, 0, 0, 0))
        c.paste(g, (dx + pad, dy + pad), g)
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


def skel_dir(eid, n=1):
    d = store_dir(ENEMIES[eid]) / ('death_skel' if n == 1 else f'death_skel{n}')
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


def skel_frames(eid, n=1, pad=0):
    """骨架出的 C×C 帧 → 走路图那个格子（同一个偏移）。"""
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
    for fp in sorted(glob.glob(str(skel_dir(eid, n) / '[0-9][0-9].png'))):
        g = PAL.snap(Image.open(fp).convert('RGBA'), 'enemy')
        c = Image.new('RGBA', (cell + 2 * pad, cell + 2 * pad), (0, 0, 0, 0))
        c.paste(g, (ox + pad, oy + pad), g)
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


def export(eid, manifest=False, fps=14, hold=None, n=1):
    if n != 1:
        frames, cell, base = variant_frames(eid, n)
    elif eid not in HUMAN and USE.get(eid) == 'deathi':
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
    suf = '_death' if n == 1 else f'_death{n}'
    fname = eid.replace('enemy_', '') + suf
    ART.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.concatenate(frames, axis=1)).save(ART / f'{fname}.png')
    we = manifest_entry(eid)
    hs = []
    for f in frames:
        ys = np.where(f[..., 3].any(1))[0]
        hs.append(int(ys.max() - ys.min() + 1) if len(ys) else 0)
    walk_frames, _, _ = placed(eid, ENEMIES[eid]['walk'])
    wh = max(int(np.ptp(np.where(w[..., 3].any(1))[0]) + 1) for w in walk_frames)
    ent = [{'id': f'{eid}{suf}', 'type': 'spritesheet', 'path': f'art/enemies/px/{fname}.png', 'frameWidth': cell,
            'frameHeight': cell, 'frames': len(frames), 'fps': fps, 'hold': list(hold[:len(frames)]), 'loop': False,
            'displayHeight': we['displayHeight'], 'origin': we['origin'], 'pixelArt': True, 'status': 'sample',
            'note': f'{eid} 的死亡动画（朝右，往后 = 往画面左边倒；最后一帧是尸体，代码留在地上几秒）。'
                    f'{len(frames)} 帧，高 {hs[0]}→{hs[-1]}（走路最高 {wh}）。帧大小、锚点和走路图一样。'}]
    if n != 1:
        land = LAND[(eid, n)] if (eid, n) in LAND else land_of(frames, base, hs)
        ent[0]['land'] = land
        ent[0]['note'] = (f'{eid} 的第 {n} 种死法：{VARIANTS[base_id(eid)][n]["name"]}（朝右画；最后一帧是尸体）。'
                          f'{len(frames)} 帧，高 {hs[0]}→{hs[-1]}（走路最高 {wh}），第 {land} 帧砸地。帧大小、锚点和走路图一样。')
    if has_glow:
        Image.fromarray(np.concatenate(glow_frames, axis=1)).save(ART / f'{fname}_glow.png')
        ent.append(dict(ent[0], id=f'{eid}{suf}_glow', path=f'art/enemies/px/{fname}_glow.png',
                        note=f'{eid}{suf} 的发光件（毒绿）：前两帧亮、第 3 帧灭、第 4 帧暗亮一下、之后灭（本体上的毒绿同时压暗）。'))
    if manifest:
        import px_export_showroom as EX
        EX.upsert(ent)
    return frames, glow_frames, walk_frames, hs, wh


def review(eid, frames, walk_frames, hs, wh, n=1, land=None):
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
        d.text((x + 2, 2), 'walk' if i == 0 else f'{i - 1} h{hs[i - 1]}' + (' LAND' if land == i - 1 else ''), fill=(255, 220, 120))
    name = f'{eid}_逐帧.png' if n == 1 else f'{eid}_death{n}_逐帧.png'
    im.save(REVIEW / name)
    return REVIEW / name



# ───────────────────────── 第 2–5 种死法（2026-11-25 Jacky：「每个怪物至少有五种死亡姿态」） ─────────────────────────
# 每种怪 4 段：text = v3 文字动作；skel = 骨架摆姿势（人形）；interp = 起止帧插值（结束帧本地做）。精英沿用同一张表。
VPACE = ('Death animation. In the first frame it is clearly hit (a big, obvious silhouette change). Then it dies exactly as described '
         'and ends lying low and flat on the ground, completely motionless, a corpse, in the last two frames. It stays on the same spot '
         '(no walking, no running away) and never gets back up. No blood, no gore, no liquid, no splashes, no extra particles except '
         'what is described. Crisp pixel art, no motion blur.')

_G2 = ('The goblin is hit hard in the back and pitches FORWARD toward the RIGHT: it stumbles one step, its knees hit the ground and it '
       'falls flat on its face. It ends lying face-DOWN on its belly, head on the RIGHT, both arms stretched out on the ground in front '
       'of its head, legs straight out behind it.')
_G4 = ('The hit spins the goblin around half a turn, it wobbles with its arms flailing, then its legs fold and it collapses sideways '
       'onto its side, ending curled on its side with both knees bent, lying still.')
VARIANTS = {
    'enemy_goblin_wild': {
        2: dict(m='text', name='往前扑、脸朝下', what=_G2),
        3: dict(m='skel', name='跪下、往前蜷成一团侧躺', plan='curl'),
        4: dict(m='skel', name='一屁股坐地上、再往后仰躺，膝盖弓着', plan='sitback'),
        5: dict(m='skel', name='膝盖一软跪下、往前栽、脸着地撅着', plan='faceplant'),
    },
    'enemy_goblin_wild_armed': {
        2: dict(m='text', name='往前扑、脸朝下，武器飞到前面', what=_G2 + ' Its weapon flies out of its hand far ahead and lands on the '
                                                                        'ground in front of its outstretched hands.'),
        3: dict(m='skel', name='跪下、往前蜷成一团侧躺（武器还攥着）', plan='curl'),
        4: dict(m='skel', name='一屁股坐地上、再往后仰躺，膝盖弓着（武器还攥着）', plan='sitback'),
        5: dict(m='skel', name='膝盖一软跪下、往前栽、脸着地撅着（武器还攥着）', plan='faceplant'),
    },
    'enemy_rivet_goblin': {
        2: dict(m='text', name='往前扑、脸朝下，背上铁片崩到脚后', what=_G2 + ' One riveted iron plate pops off its back with a small spark '
                                                                           'and lands on the ground behind its feet.'),
        3: dict(m='skel', name='跪下、往前蜷成一团侧躺', plan='curl'),
        4: dict(m='skel', name='一屁股坐地上、再往后仰躺，膝盖弓着', plan='sitback'),
        5: dict(m='skel', name='膝盖一软跪下、往前栽、脸着地撅着', plan='faceplant'),
    },
    'enemy_cog_rat': {
        2: dict(m='interp', name='翻成四脚朝天、腿乱蹬', end='flip', what='The cog rat is flipped over onto its back by the hit: it flips '
                'upside down, its four legs kick wildly in the air twice, then stick up stiffly, and it lies belly-up, still.'),
        3: dict(m='interp', name='往前翻一个跟头、拍扁在地上', end='pancake', what='The cog rat is launched into a forward somersault, '
                'tumbles once and slams down flat on its belly, squashed flat with all four legs splayed out to the sides, then lies still.'),
        4: dict(m='interp', name='缩成一团', end='ball', start='crouch', what='The cog rat curls up into a tight ball, its tail wrapped around its body and '
                'its head tucked in, rocks once and then lies still as a small round lump on the ground.'),
        5: dict(m='interp', name='背上的机关被打飞、掉在身后，身子趴扁', end='split', what="The hit knocks the mechanical pack off the cog "
                "rat's back: the pack flies off and lands on the ground behind it, and the rat slumps flat on its belly in front of it, "
                'still.'),
    },
    'enemy_steel_bat': {
        2: dict(m='interp', name='翅膀张平、滑下来趴着', end='flat_wings', what="The steel bat's wings lock stiff and wide open, it glides "
                'down at a slant, crash-lands belly-down and lies spread flat on the ground with both steel wings stretched out wide, '
                'completely flat, still.'),
        3: dict(m='text', name='一边翅膀折断、歪着砸地', what='One steel wing snaps and crumples; the bat spirals down lopsided, hits the '
                'ground on its side and lies crooked on the ground, the broken wing folded under it and the other wing lying bent '
                'flat across the ground, still.'),
        4: dict(m='text', name='头朝下直直掉、翻成肚皮朝天', what='The steel bat goes limp in mid-air and drops straight down head-first '
                'like a stone, its nose hits the ground, it flops over onto its back and lies belly-up with its wings folded against its '
                'body, still.'),
        5: dict(m='text', name='翅膀裹住身子翻滚、摔成一小卷', what='The steel bat wraps its wings tightly around its body like a cocoon and '
                'tumbles end over end as it falls, hits the ground, rolls once and lies still as a small tightly wrapped bundle on the '
                'ground.'),
    },
    'enemy_iron_boar': {
        2: dict(m='interp', name='翻成四脚朝天', end='flip_boar', what='The armored boar is knocked over onto its back: it rolls over, '
                'its four armored legs kick in the air twice, then stick up stiffly, and it lies belly-up, still.'),
        3: dict(m='interp', name='四腿往两边一摊、拍扁在地上', end='pancake_boar', what="The armored boar's legs splay out to the sides "
                'and it belly-flops flat onto the ground, squashed flat with all four legs sticking out sideways, chin on the ground, '
                'then lies still.'),
        4: dict(m='interp', name='侧翻、四条腿往一边伸', end='side', what='The armored boar is knocked over onto its side: it tips '
                'sideways and falls on its flank, its four armored legs stick out sideways, kick twice, then go limp; it lies on its side '
                'with its head on the ground, still.'),
        5: dict(m='interp', name='护甲一片片掉下来、光身子瘫在甲片中间', end='armor_off', what="The armored boar's iron armor plates "
                'come loose and fall off its body one by one, dropping onto the ground around it as solid grey metal plates; the bare boar '
                'slumps down flat among the fallen plates and lies still. No flash, no white light.'),
    },
    'enemy_mortar_beetle': {
        2: dict(m='interp', name='翻成肚皮朝天、腿乱蹬', end='belly_up',
                what='The mortar beetle is flipped over onto its back: its belly faces up, its legs flail in the air, the mortar barrel '
                     'breaks off and lies on the ground beside it, then the legs curl up and it lies still.'),
        3: dict(m='interp', name='往一边歪倒、侧躺，腿朝一边伸', end='side', what='The mortar beetle tips over onto its side: its whole '
                'body rolls sideways, its legs stick out sideways and twitch, the heavy barrel slams into the ground, then it lies on its '
                'side, still.'),
        4: dict(m='interp', name='炮管炸成几截、冒烟趴下', end='barrel_burst', what="The mortar barrel on the beetle's back bursts apart "
                "with a puff of grey smoke and a few small sparks; the broken barrel pieces fall onto the ground beside it, the beetle's "
                'legs fold and its body drops flat, smoke rising from the stump, then it lies still.'),
        5: dict(m='interp', name='腿往两边摊平、壳裂成两半', end='pancake_crack', what="All of the beetle's legs splay out flat sideways "
                'like a squashed bug, its body drops flat onto the ground and a big crack splits its shell down the middle, then it lies '
                'flat and still.'),
    },
}


# 精英单独改的（普通版试过没问题、精英出了毛病的）
_NO_GREEN = (' Nothing green flies out of it: no green sparks, no green particles, no green burst, no green smoke, no green '
             'lines. Any smoke is grey.')
ELITE_OVR = {
    ('enemy_iron_boar', 5): dict(start='crouch'),                 # 第一版第 1 帧就直接躺平
    # 精英甲虫 ②⑤：第一版喷绿尖刺 / 甩绿线；第二版写明不要绿还是喷；第三版起止帧亮绿先压暗，反而喷出大股绿流 / 墨绿爆团
    # → 用第一版（ANIM_PICK），身体外面的绿色特效后处理删掉（clean）
    ('enemy_mortar_beetle', 2): dict(extra=_NO_GREEN, dim=True, clean=True),
    ('enemy_mortar_beetle', 4): dict(extra=_NO_GREEN, clean=True),  # 第二版：第 0 帧一团绿色爆闪、之后灰烟；身体外的绿闪也删掉
    ('enemy_mortar_beetle', 5): dict(extra=_NO_GREEN, dim=True, clean=True),
}


def vcfg(eid, n):
    v = dict(VARIANTS[base_id(eid)][n])
    if eid.endswith('_elite'):
        v.update(ELITE_OVR.get((base_id(eid), n), {}))
    return v


def vwhat(eid, n):
    v = vcfg(eid, n)
    return (v['what'] + v.get('extra', '') + (' No liquid, no splashes, no green fluid.' if eid.endswith('_elite') else '') + ' '
            + VPACE)


def gen_text_n(eid, ns, seed=None):
    """同一个角色的几段文字动作一起提交、一起等，最后只下载一次（并发下载同一个角色会互相覆盖）。"""
    cfg = ENEMIES[eid]
    cid = char_id(cfg)
    jobs = []
    for n in ns:
        kw = dict(seed=seed + n) if seed is not None else {}
        r = P.animate(cid, note=f'死亡动画第 {n} 种：{eid}', mode='v3', frame_count=8, action_description=vwhat(eid, n),
                      directions=[cfg['dir']], animation_name=f'death{n} {cfg["dir"]}', target_palette=PAL.target_palette('enemy'), **kw)
        jobs += r.get('background_job_ids') or []
    done = P.wait_jobs(jobs)
    bad = [j for j, v in done.items() if v.get('status') != 'completed']
    for j in bad:
        print('失败', eid, json.dumps(done[j].get('last_response'), ensure_ascii=False)[:300])
    P.fetch_character(cid, store_dir(cfg))
    return {'death_n': eid, 'ns': list(ns), 'failed_jobs': len(bad)}


def pose_plan(name, M, k=1.0):
    """人形姿势表（按普通怪的像素写，build_poses 再统一乘精英倍数 k）。hy = 胯离地高；legs = ((膝 x, 膝离地), (踝 x, 踝离地)) 相对胯 x；
    arms = ((肘), (手)) 相对肩，手的 y 写 None = 贴地。H = 站姿胯高，先除以 k 换回普通怪的尺子，免得精英被放大两次。"""
    G = max(M['LEFT LEG'][1], M['RIGHT LEG'][1])
    hip0 = (np.array(M['LEFT HIP']) + np.array(M['RIGHT HIP'])) / 2
    H = (G - hip0[1]) / k
    if name == 'curl':      # 中招弯腰 → 膝盖一软 → 跪下 → 往前趴、手撑地 → 往右歪倒 → 蜷着侧躺 ×2
        return [
            dict(lean=22, hy=H - 1, sx=1, legs=(((2, H * 0.5), (1, 0)), ((-1, H * 0.5), (-2, 0))), arms=(((2, 3), (4, 5)), ((2, 3), (5, 4)))),
            dict(lean=12, hy=H * 0.6, sx=1, legs=(((4, 2.5), (-1, 0)), ((3, 2), (-3, 0))), arms=(((2, 3), (3, 6)), ((1, 3), (2, 6)))),
            dict(lean=8, hy=4.5, sx=0, legs=(((3, 0.5), (-3, 0.5)), ((2, 0.5), (-4, 0.5))), arms=(((1, 4), (1, 7)), ((1, 4), (2, 7)))),
            dict(lean=60, hy=3.5, sx=-1, legs=(((4, 0.5), (-2, 0.5)), ((3, 0.5), (-3, 0.5))), arms=(((3, 3), (5, None)), ((2, 3), (4, None)))),
            dict(lean=80, hy=2.5, sx=0, legs=(((4, 2.5), (-1, 1)), ((5, 2), (0, 0.5))), arms=(((-2, 2), (-4, 2)), ((-1, 2), (-3, 3)))),
            dict(lean=88, hy=2.0, sx=0, legs=(((5, 2.5), (0, 1)), ((6, 1.5), (1, 0.5))), arms=(((-2, 1.5), (-4, 2)), ((-1, 2), (-3, 3)))),
            dict(lean=88, hy=2.0, sx=0, legs=(((5, 2.5), (0, 1)), ((6, 1.5), (1, 0.5))), arms=(((-2, 1.5), (-4, 2)), ((-1, 2), (-3, 3)))),
        ]
    if name == 'spread':    # 被炸起来、手往上甩 → 腾空往后 → 往下掉 → 仰面砸地 → 弹一下 → 摊成大字 ×2
        return [
            dict(lean=-28, hy=H + 2, sx=-2, legs=(((1, H * 0.5 + 2), (2, 2)), ((-2, H * 0.5 + 2), (-3, 3))), arms=(((-3, -5), (-5, -10)), ((3, -5), (5, -10)))),
            dict(lean=-60, hy=H + 5, sx=-6, legs=(((4, H + 2), (8, H + 1)), ((2, H + 3), (5, H + 5))), arms=(((-4, -3), (-8, -5)), ((2, -5), (3, -10)))),
            dict(lean=-85, hy=H * 0.6, sx=-9, legs=(((4, 6), (8, 9)), ((4, 4), (9, 5))), arms=(((-4, -1), (-9, -2)), ((-3, -3), (-7, -6)))),
            dict(lean=-92, hy=1.5, sx=-10, legs=(((5, 2), (10, 3)), ((4, 1), (9, 0.5))), arms=(((-4, 1), (-9, None)), ((-3, -1), (-8, -2)))),
            dict(lean=-88, hy=2.5, sx=-10, legs=(((5, 3), (10, 1.5)), ((4, 1.5), (9, 0.5))), arms=(((-4, 0), (-9, None)), ((-3, -2), (-7, -3)))),
            dict(lean=-90, hy=1.5, sx=-10, legs=(((5, 1), (11, 0.5)), ((5, 3.5), (8, 0.5))), arms=(((-4, 1), (-9, None)), ((-3, -2), (-7, -4)))),
            dict(lean=-90, hy=1.5, sx=-10, legs=(((5, 1), (11, 0.5)), ((5, 3.5), (8, 0.5))), arms=(((-4, 1), (-9, None)), ((-3, -2), (-7, -4)))),
        ]
    if name == 'sitback':     # 中招两手往前一抓 → 一屁股坐地上、腿往前伸 → 坐着晃 → 往后仰 → 仰躺、膝盖弓着 ×3
        return [
            dict(lean=-20, hy=H - 1, sx=-1, legs=(((2, H * 0.5), (1, 0)), ((-1, H * 0.5), (-2, 0))), arms=(((3, -3), (6, -4)), ((2, -2), (5, -5)))),
            dict(lean=-10, hy=3.0, sx=-2, legs=(((4, 4), (8, 0.5)), ((3, 3), (7, 0.5))), arms=(((-2, 3), (-3, None)), ((-1, 3), (-2, None)))),
            dict(lean=-25, hy=2.5, sx=-2, legs=(((4, 4), (8, 0.5)), ((3, 3), (7, 0.5))), arms=(((-1, 3), (-2, None)), ((0, 3), (-1, None)))),
            dict(lean=-60, hy=2.0, sx=-2, legs=(((4, 5), (8, 1)), ((3, 4), (7, 0.5))), arms=(((-3, -1), (-6, -2)), ((-2, -2), (-5, -3)))),
            dict(lean=-88, hy=1.5, sx=-2, legs=(((4, 6), (8, 1)), ((3, 5), (7, 0.5))), arms=(((-3, 1), (-6, None)), ((-2, 0), (-5, None)))),
            dict(lean=-90, hy=1.5, sx=-2, legs=(((4, 5.5), (8, 0.5)), ((3, 4.5), (7, 0.5))), arms=(((-3, 1), (-7, None)), ((-2, 0), (-5, None)))),
            dict(lean=-90, hy=1.5, sx=-2, legs=(((4, 5.5), (8, 0.5)), ((3, 4.5), (7, 0.5))), arms=(((-3, 1), (-7, None)), ((-2, 0), (-5, None)))),
        ]
    if name == 'faceplant':   # 弯腰 → 膝盖一软 → 跪地 → 往前栽、脸着地 → 屁股撅着瘫住 ×3（鼻子点在走路图里本来就朝前斜 35°，身子再前倾 80° 脸正好贴地）
        return [
            dict(lean=34, hy=H - 1, sx=1, legs=(((2, H * 0.5), (0, 0)), ((-1, H * 0.5), (-2, 0))), arms=(((1, 4), (2, 8)), ((2, 4), (3, 8)))),
            dict(lean=30, hy=H * 0.55, sx=1, legs=(((4, 2.5), (-2, 0)), ((3, 2), (-3, 0))), arms=(((1, 4), (2, 8)), ((2, 4), (3, 8)))),
            dict(lean=42, hy=5.0, sx=0, legs=(((3, 0.5), (-4, 0.5)), ((2, 0.5), (-5, 0.5))), arms=(((1, 4), (1, None)), ((2, 4), (2, None)))),
            dict(lean=70, hy=5.5, sx=0, legs=(((3, 0.5), (-4, 0.5)), ((2, 0.5), (-5, 0.5))), arms=(((1, 3), (0, None)), ((2, 3), (1, None)))),
            dict(lean=86, hy=5.5, sx=0, legs=(((3, 0.5), (-4, 0.5)), ((2, 0.5), (-5, 0.5))), arms=(((-2, 1), (-5, None)), ((-1, 1), (-4, None)))),
            dict(lean=80, hy=6.0, sx=0, legs=(((3, 0.5), (-4, 0.5)), ((2, 0.5), (-5, 0.5))), arms=(((-2, 1), (-5, None)), ((-1, 1), (-4, None)))),
            dict(lean=80, hy=6.0, sx=0, legs=(((3, 0.5), (-4, 0.5)), ((2, 0.5), (-5, 0.5))), arms=(((-2, 1), (-5, None)), ((-1, 1), (-4, None)))),
        ]
    raise KeyError(name)


def build_poses(M, name, k=1.0):
    G = max(M['LEFT LEG'][1], M['RIGHT LEG'][1])
    hip0 = (np.array(M['LEFT HIP']) + np.array(M['RIGHT HIP'])) / 2
    out = []
    for q in pose_plan(name, M, k):
        o, h = KS.body(M, lean=q['lean'], drop=(G - q['hy'] * k) - hip0[1], shift=(q['sx'] * k, 0))
        hx, _ = h
        for side, (kn, an) in zip(('LEFT', 'RIGHT'), q['legs']):
            KS.leg(o, side, (hx + kn[0] * k, G - kn[1] * k), (hx + an[0] * k, G - an[1] * k))
        for side, (el, ha) in zip(('RIGHT', 'LEFT'), q['arms']):
            sh = np.array(o[f'{side} SHOULDER'])
            hy_ = (G - 0.5 - sh[1]) if ha[1] is None else ha[1] * k
            KS.arm(o, side, (el[0] * k, el[1] * k), (ha[0] * k, hy_))
        out.append({j: tuple(map(float, o[j])) for j in KS.JOINTS})
    return out


def skel_poses_n(eid, n):
    C = canvas_of(eid)
    M = kp_px_c(json.loads((skel_dir(eid) / 'mother.json').read_text(encoding='utf-8')), C)
    return M, C, build_poses(M, vcfg(eid, n)['plan'], body_scale(eid))


def preview_poses_n(eid, n):
    from PIL import ImageDraw
    M, C, poses = skel_poses_n(eid, n)
    m = Image.open(skel_dir(eid) / 'mother80.png').convert('RGB')
    G = max(M['LEFT LEG'][1], M['RIGHT LEG'][1])
    tiles = []
    for pz in poses:
        im = m.resize((C * 4, C * 4), Image.NEAREST)
        dr = ImageDraw.Draw(im)
        dr.line([(0, G * 4), (C * 4, G * 4)], fill=(90, 200, 90))
        for a_, b_ in KS.BONES:
            dr.line([(pz[a_][0] * 4, pz[a_][1] * 4), (pz[b_][0] * 4, pz[b_][1] * 4)], fill=(255, 80, 80) if 'RIGHT' in a_ + b_ else (80, 200, 255), width=2)
        tiles.append(im)
    out = Image.new('RGB', (sum(t.width for t in tiles), tiles[0].height))
    x = 0
    for t in tiles:
        out.paste(t, (x, 0))
        x += t.width
    REVIEW.mkdir(parents=True, exist_ok=True)
    out.save(REVIEW / f'{eid}_death{n}_骨架.png')
    return REVIEW / f'{eid}_death{n}_骨架.png'


def gen_skel_n(eid, n, seed=8400):
    cfg = ENEMIES[eid]
    M, C, poses = skel_poses_n(eid, n)
    d = skel_dir(eid, n)
    info = json.loads((store_dir(cfg) / 'character.json').read_text(encoding='utf-8'))
    desc = (info.get('prompt') or '') + ' Dying, collapsing onto the ground. Crisp pixel art, no motion blur, no blood.'
    body_ = {'description': desc[:1900], 'action': 'death', 'direction': 'east', 'view': 'low top-down',
             'first_frame': KS.b64(Image.open(skel_dir(eid) / 'mother80.png')), 'first_frame_keypoints': kp_frac_c(M, C),
             'keypoints': [kp_frac_c(pz, C) for pz in poses], 'template_id': 'mannequin', 'seed': seed + n, 'no_background': True}
    r = P.call('POST', '/animate-with-skeleton-v3', body_, timeout=300)
    P.log_usage('/animate-with-skeleton-v3', {'enemy': eid, 'n': n, 'frames': len(poses)}, r, f'死亡动画第 {n} 种（骨架）{eid}')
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
    return {'enemy': eid, 'n': n, 'frames': len(imgs)}


def end_belly_up(eid):
    """甲虫翻过来：炮管（上面 30% 那几行）拆下来横躺在左边地上；身子连腿上下翻（腿朝天），压扁到 70% 高，背贴地面线。"""
    im, feet = walk0(eid)
    a = np.asarray(im).copy()
    al = a[..., 3] > 0
    ys, xs = np.where(al)
    top, bot = ys.min(), ys.max()
    cut = int(top + (bot - top) * 0.3)
    barrel = a.copy()
    barrel[cut:] = 0
    body = a.copy()
    body[:cut] = 0
    body = body[::-1]
    bys = np.where(body[..., 3].any(1))[0]
    sub = body[bys.min():bys.max() + 1]
    h2 = max(4, int(round(sub.shape[0] * 0.7)))
    sub = np.asarray(Image.fromarray(sub).resize((sub.shape[1], h2), Image.NEAREST))
    out = np.zeros_like(a)
    out[feet - h2 + 1:feet + 1] = sub
    # 炮管转 90° 横躺，放在身子左边地上
    bys2, bxs2 = np.where(barrel[..., 3] > 0)
    bb = barrel[bys2.min():bys2.max() + 1, bxs2.min():bxs2.max() + 1]
    oxs = np.where(out[..., 3].any(0))[0]
    x0 = oxs.min() - bb.shape[1] // 2
    if x0 < 0:                                                  # 左边放不下炮管（精英画布）：身子整张往右挪
        out = np.roll(out, -x0, axis=1)
        out[:, :-x0] = 0
        x0 = 0
    y0 = feet - bb.shape[0] + 1
    m = bb[..., 3] > 0
    reg = out[y0:y0 + bb.shape[0], x0:x0 + bb.shape[1]]
    w = min(reg.shape[1], bb.shape[1])
    reg[:, :w][m[:, :w] & (reg[:, :w, 3] == 0)] = bb[:, :w][m[:, :w] & (reg[:, :w, 3] == 0)]
    return Image.fromarray(out)


def _content(a):
    ys, xs = np.where(a[..., 3] > 0)
    return ys.min(), ys.max(), xs.min(), xs.max()


def _put_ground(canvas_shape, sub, feet, cx):
    """把 sub 放到画布上：底边贴 feet、水平中心在 cx。"""
    out = np.zeros(canvas_shape, np.uint8)
    h, w = sub.shape[:2]
    y0 = feet - h + 1
    x0 = int(round(cx - w / 2))
    for y in range(h):
        for x in range(w):
            Y, X = y0 + y, x0 + x
            if sub[y, x, 3] and 0 <= Y < out.shape[0] and 0 <= X < out.shape[1]:
                out[Y, X] = sub[y, x]
    return out


def _resize(sub, w, h):
    return np.asarray(Image.fromarray(sub).resize((max(1, int(round(w))), max(1, int(round(h)))), Image.NEAREST))


def end_flip(eid, hk=0.6):
    """四脚朝天：上下翻过来，压到原高 hk 倍，背贴地面线。"""
    im, feet = walk0(eid)
    a = np.asarray(im)
    y0, y1, x0, x1 = _content(a)
    sub = a[y0:y1 + 1, x0:x1 + 1][::-1]
    sub = _resize(sub, sub.shape[1], sub.shape[0] * hk)
    return Image.fromarray(_put_ground(a.shape, sub, feet, (x0 + x1) / 2))


def end_pancake(eid, hk=0.45, wk=1.15, crack=False):
    """拍扁：高压到 hk 倍、宽拉到 wk 倍（腿往两边摊）；crack = 壳中间裂开、两半各往外挪 1 格。"""
    im, feet = walk0(eid)
    a = np.asarray(im)
    y0, y1, x0, x1 = _content(a)
    sub = _resize(a[y0:y1 + 1, x0:x1 + 1], (x1 - x0 + 1) * wk, (y1 - y0 + 1) * hk)
    if crack:
        h, w = sub.shape[:2]
        cx = w // 2
        g = np.zeros((h, w + 2, 4), np.uint8)
        g[:, :cx] = sub[:, :cx]
        g[:, cx + 2:] = sub[:, cx:]
        ink = np.array(PAL.rgb('#1e1517'), np.uint8)
        for y in range(h):
            for x in (cx, cx + 1):
                if g[y, x - 1 if x == cx else x + 1, 3] or g[y, max(0, x - 2), 3]:
                    if (y + x) % 3 != 0 and (g[y, :cx, 3].any() and g[y, cx + 2:, 3].any()):
                        g[y, x, :3] = ink
                        g[y, x, 3] = 255
        sub = g
    return Image.fromarray(_put_ground(a.shape, sub, feet, (x0 + x1) / 2))


def end_ball(eid):
    """缩成一团：去掉细腿细尾巴（开运算），剩下的身子压成圆团。"""
    import cv2
    im, feet = walk0(eid)
    a = np.asarray(im)
    al = (a[..., 3] > 0).astype(np.uint8)
    body = cv2.morphologyEx(al, cv2.MORPH_OPEN, np.ones((4, 4), np.uint8)).astype(bool)
    n, lab, st, _ = cv2.connectedComponentsWithStats(body.astype(np.uint8), connectivity=8)
    if n > 1:
        body = lab == (1 + int(np.argmax(st[1:, 4])))
    b = np.zeros_like(a)
    b[body] = a[body]
    y0, y1, x0, x1 = _content(b)
    sub = b[y0:y1 + 1, x0:x1 + 1]
    side = max(sub.shape[0], sub.shape[1]) * 0.62
    sub = _resize(sub, side * 1.15, side * 0.85)
    return Image.fromarray(_put_ground(a.shape, sub, feet, (x0 + x1) / 2))


def _k1_last(eid, mirror=False):
    """第 1 种的尸体（原始最后一帧），放进走路画布：底边贴走路地面线；mirror = 以走路第 0 帧中线为轴左右翻（原地转身）。"""
    cfg = ENEMIES[eid]
    im, feet = walk0(eid)
    w0 = np.asarray(im)
    _, _, x0, x1 = _content(w0)
    kind = USE.get(eid, 'death')
    last = np.asarray(S.anim_frames(store_dir(cfg), anim_folder(cfg, kind))[cfg['dir']][-1].convert('RGBA'))
    off = (w0.shape[1] - last.shape[1]) / 2                     # 画布宽不一样（精英野猪 132 / 168）：按两边画布中线对齐
    y0b, y1b, x0b, x1b = _content(last)
    sub = last[y0b:y1b + 1, x0b:x1b + 1]
    cx = (x0b + x1b) / 2 + off
    if mirror:
        sub = sub[:, ::-1]
        cx = (x0 + x1) - cx
    return _put_ground(w0.shape, sub, feet, cx)


def end_mirror1(eid):
    """转过身、朝左倒：第 1 种的尸体左右翻（原地）。"""
    return Image.fromarray(_k1_last(eid, mirror=True))


def _grey_mask(a):
    """铁甲：蓝灰（色相 200–240、饱和 < 0.3、不太暗）或中性灰（饱和 < 0.08）；象牙色獠牙（色相 30–60）不算。"""
    import colorsys
    out = np.zeros(a.shape[:2], bool)
    for y, x in zip(*np.where(a[..., 3] > 0)):
        h, s_, v = colorsys.rgb_to_hsv(*(a[y, x, :3] / 255.0))
        h *= 360
        out[y, x] = (200 <= h <= 240 and s_ < 0.3 and v > 0.3) or (s_ < 0.08 and 0.2 < v < 0.6)
    return out


def end_armor_off(eid):
    """野猪护甲崩飞：身子 = 第 1 种的尸体（趴着）把铁甲换成暗皮；走路图上抠下的大块甲片散在左右地上。"""
    import cv2
    im, feet = walk0(eid)
    a = np.asarray(im).copy()
    gm = _grey_mask(a)                                          # 甲片从走路图上抠（先闭运算连成整片，再连描边一起抠）
    gm = cv2.morphologyEx(gm.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(gm, connectivity=8)
    for i in range(1, n):
        grow = cv2.dilate((lab == i).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & (a[..., 3] > 0) & (lab == 0)
        lab[grow] = i
    pieces = sorted(range(1, n), key=lambda i: -st[i, 4])[:5]
    # 铁甲常常连成一整块：最大那块按 2 列 × 3 行切开当甲片（每片带原来的描边），切出来的按大小排在前面
    big = pieces[0]
    ys_, xs_ = np.where(lab == big)
    ycut = np.linspace(ys_.min(), ys_.max() + 1, 4).astype(int)
    xcut = np.linspace(xs_.min(), xs_.max() + 1, 3).astype(int)
    nxt = n
    chunks = []
    for r in range(3):
        for c_ in range(2):
            m = (lab == big)
            m[:ycut[r]] = False
            m[ycut[r + 1]:] = False
            m[:, :xcut[c_]] = False
            m[:, xcut[c_ + 1]:] = False
            if m.sum() >= 30:
                lab[m] = nxt
                st = np.vstack([st, [0, 0, 0, 0, int(m.sum())]])
                chunks.append(nxt)
                nxt += 1
    if chunks:
        pieces = sorted(chunks, key=lambda i: -st[i, 4])[:4]
    out = _k1_last(eid)                                         # 身子用第 1 种的尸体（趴着），甲换成暗皮
    gm2 = _grey_mask(out)
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(gm2.astype(np.uint8), connectivity=8)
    skin = np.array(PAL.rgb('#4a2c22'), np.uint8)
    for i in range(1, n2):
        if st2[i, 4] >= 6:
            out[lab2 == i, :3] = skin
    _, _, ox0, ox1 = _content(out)
    W_ = out.shape[1]
    front = ox0 < 14 or ox1 > W_ - 14                          # 尸体占满画布（精英）：甲片改放在身子前面的地上，盖住身子下沿
    if front:
        w_ = ox1 - ox0
        spots = [(ox0 + w_ * 0.2, 2), (ox0 + w_ * 0.74, 1), (ox0 + w_ * 0.46, 3), (ox0 + w_ * 0.06, 0)]
    else:
        spots = [(max(6, ox0 - 2), 1), (min(W_ - 6, ox1 + 1), 0), ((ox0 + ox1) // 2 - 6, 2)]
    for (sx, dy), i in zip(spots, pieces[:len(spots)]):
        ys, xs = np.where(lab == i)
        pc = np.zeros((ys.max() - ys.min() + 1, xs.max() - xs.min() + 1, 4), np.uint8)
        pc[ys - ys.min(), xs - xs.min()] = a[ys, xs]
        if pc.shape[0] > 18:                                      # 甲片保持原样（不转、不压扁成条），太高的等比缩到 18
            pc = _resize(pc, pc.shape[1] * 18 / pc.shape[0], 18)
        Y0 = feet - pc.shape[0] + 1 + dy
        X0 = int(sx - pc.shape[1] / 2)
        for y in range(pc.shape[0]):
            for x in range(pc.shape[1]):
                Y, X = Y0 + y, X0 + x
                if pc[y, x, 3] and 0 <= Y < out.shape[0] and 0 <= X < out.shape[1] and (front or not out[Y, X, 3]):
                    out[Y, X] = pc[y, x]
    return Image.fromarray(out)


def end_barrel_burst(eid):
    """甲虫炮管炸开：腿收掉、身子落地（同第 1 种的做法）；炮管那几行切成三块散在左右地上；炮管根上冒一团灰烟。"""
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
    y0, y1, x0, x1 = _content(b)
    cut = int(y0 + (y1 - y0) * 0.3)
    barrel = b[y0:cut, x0:x1 + 1].copy()
    b[:cut] = 0
    y0b, y1b, x0b, x1b = _content(b)
    out = _put_ground(a.shape, b[y0b:y1b + 1, x0b:x1b + 1], feet, (x0b + x1b) / 2)
    _, _, ox0, ox1 = _content(out)
    oy0 = _content(out)[0]
    bx = np.where(barrel[..., 3].any(0))[0]
    if len(bx):
        thirds = np.array_split(np.arange(bx.min(), bx.max() + 1), 3)
        for k, cols in enumerate(thirds):
            pc = barrel[:, cols.min():cols.max() + 1]
            rows = np.where(pc[..., 3].any(1))[0]
            if not len(rows):
                continue
            pc = pc[rows.min():rows.max() + 1]
            if pc.shape[0] > pc.shape[1]:
                pc = np.rot90(pc, 1 if k % 2 else -1)
            X0 = [ox0 - pc.shape[1] + 2, ox1 - 2, ox0 - pc.shape[1] // 2 - 6][k]
            Y0 = feet - pc.shape[0] + 1
            for y in range(pc.shape[0]):
                for x in range(pc.shape[1]):
                    Y, X = Y0 + y, X0 + x
                    if pc[y, x, 3] and 0 <= Y < out.shape[0] and 0 <= X < out.shape[1] and not out[Y, X, 3]:
                        out[Y, X] = pc[y, x]
    greys = [np.array(PAL.rgb(c), np.uint8) for c in ('#96908a', '#6f6a66')]
    cx = (ox0 + ox1) // 2 - 6
    rng = np.random.default_rng(5)
    for y in range(-9, 1):
        r = 3.5 - abs(y + 4) * 0.45
        for x in range(-4, 5):
            if x * x / max(0.5, r * r) + 0.0 <= 1 and rng.random() < 0.85:
                Y, X = oy0 + y - 1, cx + x + int(-y * 0.3)
                if 0 <= Y < out.shape[0] and 0 <= X < out.shape[1] and not out[Y, X, 3]:
                    out[Y, X, :3] = greys[int(abs(x) > r * 0.6)]
                    out[Y, X, 3] = 255
    return Image.fromarray(out)


def end_flat_wings(eid, h=None):
    """蝙蝠翅膀张平趴着：走路（飞）第 0 帧本来就是张翅，整只压到 h 高（默认 = 第 1 种尸体高：普通 9、精英 15）。"""
    if h is None:
        h = corpse_h1(eid)
    im, feet = walk0(eid)
    a = np.asarray(im)
    y0, y1, x0, x1 = _content(a)
    sub = _resize(a[y0:y1 + 1, x0:x1 + 1], (x1 - x0 + 1) * 1.05, h)
    return Image.fromarray(_put_ground(a.shape, sub, feet, (x0 + x1) / 2))


def end_side(eid, h=None, cw=True):
    """侧躺：整只转 90°（顺时针 = 背朝右、腿朝左伸、头着地），缩到 h 高（默认 = 第 1 种尸体高 − 2），底边贴地面线。"""
    im, feet = walk0(eid)
    a = np.asarray(im)
    y0, y1, x0, x1 = _content(a)
    sub = np.rot90(a[y0:y1 + 1, x0:x1 + 1], -1 if cw else 1)
    if h is None:
        h = corpse_h1(eid) - 2
    k = min(1.0, h / sub.shape[0])
    sub = _resize(sub, sub.shape[1] * max(k, 0.8), sub.shape[0] * k)
    return Image.fromarray(_put_ground(a.shape, sub, feet, (x0 + x1) / 2))


def end_split(eid, frac=0.42, hk=0.62):
    """拆成两截：上面 frac 那块（背上的机关）掉下来躺在身后（左边）地上，下面的身子拍扁、往前挪一点趴着。"""
    im, feet = walk0(eid)
    a = np.asarray(im)
    y0, y1, x0, x1 = _content(a)
    cut = int(y0 + (y1 - y0) * frac)
    top = a[y0:cut, x0:x1 + 1]
    bot = a[cut:y1 + 1, x0:x1 + 1]
    bot = bot[np.where(bot[..., 3].any(1))[0].min():]
    bot = _resize(bot, bot.shape[1], (y1 - y0 + 1) * hk * 0.75)
    out = _put_ground(a.shape, bot, feet, (x0 + x1) / 2 + 4)
    tx = np.where(top[..., 3].any(0))[0]
    ty = np.where(top[..., 3].any(1))[0]
    top = top[ty.min():ty.max() + 1, tx.min():tx.max() + 1]
    top = np.rot90(top, -1) if top.shape[0] > top.shape[1] * 1.3 else top
    _, _, ox0, ox1 = _content(out)
    piece = _put_ground(a.shape, top, feet, max(top.shape[1] / 2, ox0 - top.shape[1] / 2 + 5))   # 掉在身后（左边）地上
    m = (piece[..., 3] > 0) & (out[..., 3] == 0)
    out[m] = piece[m]
    return Image.fromarray(out)


def start_crouch(eid, hk=0.8):
    """中招先缩一下：走路第 0 帧压到 hk 高、略宽，脚底不动。"""
    im, feet = walk0(eid)
    a = np.asarray(im)
    y0, y1, x0, x1 = _content(a)
    sub = _resize(a[y0:y1 + 1, x0:x1 + 1], (x1 - x0 + 1) * 1.06, (y1 - y0 + 1) * hk)
    return Image.fromarray(_put_ground(a.shape, sub, feet, (x0 + x1) / 2))


START_N = {'crouch': start_crouch}


def _dim_green(im):
    """亮绿（色相 80–160、饱和 > 0.4、亮度 > 0.5）压成熄火的暗绿 #2b5e22，其余不动。"""
    import colorsys
    a = np.asarray(im.convert('RGBA')).copy()
    dark = np.array(PAL.rgb('#2b5e22'), np.uint8)
    for y, x in zip(*np.where(a[..., 3] > 0)):
        h, s_, v_ = colorsys.rgb_to_hsv(*(a[y, x, :3] / 255.0))
        if 80 <= h * 360 <= 160 and s_ > 0.4 and v_ > 0.5:
            a[y, x, :3] = dark
    return Image.fromarray(a)


ENDS_N = {'side': end_side, 'split': end_split, 'belly_up': end_belly_up, 'flip': end_flip, 'flip_boar': lambda e: end_flip(e, 0.68),
          'pancake': end_pancake, 'pancake_boar': lambda e: end_pancake(e, 0.55, 1.1),
          'pancake_crack': lambda e: end_pancake(e, 0.6, 1.12, crack=True), 'ball': end_ball, 'mirror1': end_mirror1,
          'armor_off': end_armor_off, 'barrel_burst': end_barrel_burst, 'flat_wings': end_flat_wings}


def gen_interp_n(eid, n, seed=None):
    cfg = ENEMIES[eid]
    cid = char_id(cfg)
    v = vcfg(eid, n)
    start, _ = walk0(eid)
    end = ENDS_N[v['end']](eid)
    d = store_dir(cfg) / f'death_interp{n}'
    d.mkdir(parents=True, exist_ok=True)
    start.save(d / 'start.png')
    end.save(d / 'end.png')
    seed = seed if seed is not None else 8500 + n
    r = P.animate(cid, note=f'死亡动画第 {n} 种（起止帧插值）：{eid}', mode='v3', frame_count=8, action_description=vwhat(eid, n),
                  directions=[cfg['dir']], animation_name=f'deathi{n} {cfg["dir"]}', custom_start_frame=KS.b64(start),
                  end_frame=KS.b64(end), keep_first_frame=False, target_palette=PAL.target_palette('enemy'), seed=seed)
    done = P.wait_jobs(r.get('background_job_ids') or [])
    bad = [j for j, v_ in done.items() if v_.get('status') != 'completed']
    for j in bad:
        print('失败', eid, json.dumps(done[j].get('last_response'), ensure_ascii=False)[:300])
    P.fetch_character(cid, store_dir(cfg))
    return {'deathi_n': eid, 'n': n, 'failed_jobs': len(bad)}


def _variant_raw(eid, n, pad=0):
    v = vcfg(eid, n)
    if v['m'] == 'skel':
        frames, cell, base = skel_frames(eid, n, pad)
        return frames[:-1] + [frames[-2]], cell, base       # 最后两帧一模一样：躺着不动
    if v['m'] == 'interp':
        return placed(eid, f'deathi{n}', pad)                # keep_first_frame=False：8 帧全是生成的
    frames, cell, base = placed(eid, f'death{n}', pad)
    return frames[1:], cell, base                            # v3 第 0 帧是起始姿势（站着），不要


def _clean_green(frames):
    """删身体外面的绿色特效：绿（色相 70–170、饱和 > 0.3）只留在身体轮廓（非绿像素填洞、外扩 1 格）里面；
    删完以后不连着大块身体的零碎小块（< 8 格）也删。"""
    import colorsys
    import cv2
    out = []
    for f in frames:
        f = f.copy()
        al = f[..., 3] > 0
        g = np.zeros(al.shape, bool)
        for y, x in zip(*np.where(al)):
            h, s_, v_ = colorsys.rgb_to_hsv(*(f[y, x, :3] / 255.0))
            g[y, x] = 70 <= h * 360 <= 170 and s_ > 0.3
        body = (al & ~g).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(body, connectivity=8)
        if n > 1:
            main = 1 + int(np.argmax(st[1:, 4]))
            keep = np.zeros_like(body)
            for i in range(1, n):
                if st[i, 4] >= 30:
                    keep[lab == i] = 1
            body = keep
        ff = body.copy()
        h_, w_ = ff.shape
        mask = np.zeros((h_ + 2, w_ + 2), np.uint8)
        cv2.floodFill(ff, mask, (0, 0), 2)
        filled = (ff != 2).astype(np.uint8)                      # 填洞
        sil = cv2.dilate(filled, np.ones((3, 3), np.uint8)).astype(bool)
        f[g & ~sil] = 0
        al2 = (f[..., 3] > 0).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(al2, connectivity=8)
        for i in range(1, n):
            if st[i, 4] < 8:
                f[lab == i] = 0
        out.append(f)
    return out


def _cx(f):
    xs = np.where(f[..., 3].any(0))[0]
    return (xs.min() + xs.max()) / 2 if len(xs) else None


PAD = 48


def variant_frames(eid, n):
    """第 0 帧（中招）和走路第 0 帧横向对齐：差 2 格以上就整段一起挪（脚底线不动）。
    在四周各多 PAD 格的大画布上挪，挪完再切回格子；切的时候整段左右多挪几格，尽量让每一帧都不出格子
    （对齐差 ≤ 3 格就算对上；实在放不下的记在 CLIP 里，自检时看）。"""
    frames, cell, base = _variant_raw(eid, n, PAD)
    if vcfg(eid, n).get('clean'):
        frames = _clean_green(frames)
    walk, _, _ = placed(eid, ENEMIES[eid]['walk'], PAD)
    dx = int(round(_cx(walk[0]) - _cx(frames[0])))
    if abs(dx) < 2:
        dx = 0
    xs = [np.where(f[..., 3].any(0))[0] for f in frames]
    lo = min(x.min() for x in xs if len(x)) + dx              # 整段内容的最左、最右（挪完以后，大画布坐标）
    hi = max(x.max() for x in xs if len(x)) + dx
    extra = 0
    if lo < PAD and hi <= PAD + cell - 1 - (PAD - lo):         # 左边出格、右边有地方：往右挪
        extra = PAD - lo
    elif hi > PAD + cell - 1 and lo >= PAD + (hi - (PAD + cell - 1)):
        extra = -(hi - (PAD + cell - 1))
    elif lo < PAD or hi > PAD + cell - 1:                      # 两边都放不下：居中，两边各切一点
        extra = int(round((PAD + (cell - 1) / 2) - (lo + hi) / 2))
    extra = int(np.clip(extra, -3, 3))                         # 为了不出格最多多挪 3 格（第 0 帧和走路差 ≤ 3 格看不出跳）
    tot = dx + extra
    out = []
    lost = 0
    for f in frames:
        g = np.roll(f, tot, axis=1)
        if tot > 0:
            g[:, :tot] = 0
        elif tot < 0:
            g[:, tot:] = 0
        crop = g[PAD:PAD + cell, PAD:PAD + cell]
        lost += int((g[..., 3] > 0).sum() - (crop[..., 3] > 0).sum())
        out.append(np.ascontiguousarray(crop))
    frames = out
    SHIFT[(eid, n)] = tot
    if lost:
        CLIP[(eid, n)] = lost
    try:
        lim = corpse_h1(eid)
    except StopIteration:
        lim = None
    if lim:
        frames = [f.copy() for f in frames]
        for i in range(len(frames) - 1, 0, -1):
            ys = np.where(frames[i][..., 3].any(1))[0]
            h = int(ys.max() - ys.min() + 1)
            if h <= lim or h > lim * 1.4:
                break
            sub = frames[i][ys.min():ys.max() + 1]
            sub = np.asarray(Image.fromarray(sub).resize((sub.shape[1], lim), Image.NEAREST))
            g = np.zeros_like(frames[i])
            g[ys.max() - lim + 1:ys.max() + 1] = sub
            frames[i] = g
            FLAT.setdefault((eid, n), []).append((i, h, lim))
    return frames, cell, base


FLAT = {}


SHIFT = {}
CLIP = {}


LAND = {}   # (编号, n) -> 手动指定砸地帧（自动判断不对时）


def land_of(frames, base, hs):
    """砸地帧：从第 1 帧起，第一帧「脚底到地面线、高度已经接近尸体」的；找不到就倒数第二帧。"""
    end_h = hs[-1]
    for i in range(1, len(frames) - 1):
        ys = np.where(frames[i][..., 3].any(1))[0]
        if len(ys) and ys.max() >= base - 2 and hs[i] <= end_h * 1.15 + 1:
            return i
    return len(frames) - 2


def corpse_h1(eid):
    """第 1 种的尸体高（最后一帧）。"""
    e = manifest_entry(eid + '_death')
    a = np.asarray(Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA'))
    c = e['frameWidth']
    f = a[:, (e['frames'] - 1) * c:e['frames'] * c]
    ys = np.where(f[..., 3].any(1))[0]
    return int(ys.max() - ys.min() + 1)


def corpses_sheet(eid, ns=(1, 2, 3, 4, 5)):
    """五种尸体并排：上一行游戏大小（2 倍，贴实机地面，单数个左右翻），下一行 4 倍放大。"""
    from PIL import ImageDraw
    shot = Image.open(ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图' / '04_120s.png').convert('RGBA')
    shot = shot.resize((640, 360), Image.NEAREST)
    m = {a['id']: a for a in json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    corpses = []
    for n in ns:
        e = m.get(eid + ('_death' if n == 1 else f'_death{n}'))
        if not e:
            continue
        a = np.asarray(Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA'))
        c = e['frameWidth']
        corpses.append((n, a[:, (e['frames'] - 1) * c:e['frames'] * c], e))
    c = corpses[0][1].shape[0]
    gap = int(c * 0.8)
    W = gap * (len(corpses) + 1)
    ground = shot.crop((40, 120, 40 + W, 120 + c)).copy()
    for i, (n, f, e) in enumerate(corpses):
        ff = f[:, ::-1] if i % 2 else f
        ground.alpha_composite(Image.fromarray(ff), (int(gap * (i + 0.6) - c / 2), 0))
    g2 = ground.resize((W * 2, c * 2), Image.NEAREST)                               # 640×360 上 1:1 = 游戏大小，再 ×2 看（同自检图）
    S_ = 4 if c <= 56 else 3
    zoom = []
    for n, f, e in corpses:
        bg = Image.new('RGBA', (c, c), (58, 54, 50, 255))
        bg.alpha_composite(Image.fromarray(f))
        zoom.append((n, bg.resize((c * S_, c * S_), Image.NEAREST).convert('RGB')))
    Wz = sum(z.width + 6 for _, z in zoom)
    out = Image.new('RGB', (max(g2.width, Wz), g2.height + zoom[0][1].height + 34), (20, 20, 20))
    out.paste(g2.convert('RGB'), (0, 0))
    d = ImageDraw.Draw(out)
    x = 0
    for n, z in zoom:
        out.paste(z, (x, g2.height + 30))
        d.text((x + 2, g2.height + 16), f'{n}', fill=(255, 220, 120))
        x += z.width + 6
    REVIEW.mkdir(parents=True, exist_ok=True)
    out.save(REVIEW / f'{eid}_五种尸体.png')
    return REVIEW / f'{eid}_五种尸体.png'



# ───────────────────────── 排队提交（PixelLab 同时最多 8 个任务；满了返回 429，等手上的好一个再交） ─────────────────────────
def _save_skel(eid, n, j):
    import base64
    import io
    d = skel_dir(eid, n)
    for f_ in d.glob('[0-9][0-9].png'):
        f_.unlink()
    imgs = (j.get('last_response') or {}).get('images') or []
    for i, im in enumerate(imgs[:7]):
        data = im.get('base64') if isinstance(im, dict) else im
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i:02d}.png')
    return len(imgs)


def _submit(eid, n, seed=None):
    """交一个任务，返回 (任务号, 类型)。"""
    cfg = ENEMIES[eid]
    v = vcfg(eid, n)
    if v['m'] == 'skel':
        M, C, poses = skel_poses_n(eid, n)
        info = json.loads((store_dir(cfg) / 'character.json').read_text(encoding='utf-8'))
        desc = (info.get('prompt') or '') + ' Dying, collapsing onto the ground. Crisp pixel art, no motion blur, no blood.'
        body_ = {'description': desc[:1900], 'action': 'death', 'direction': 'east', 'view': 'low top-down',
                 'first_frame': KS.b64(Image.open(skel_dir(eid) / 'mother80.png')), 'first_frame_keypoints': kp_frac_c(M, C),
                 'keypoints': [kp_frac_c(pz, C) for pz in poses], 'template_id': 'mannequin', 'seed': (seed or 8400) + n,
                 'no_background': True}
        r = P.call('POST', '/animate-with-skeleton-v3', body_, timeout=300)
        P.log_usage('/animate-with-skeleton-v3', {'enemy': eid, 'n': n, 'frames': len(poses)}, r, f'死亡动画第 {n} 种（骨架）{eid}')
        return r['background_job_id'], 'skel'
    kw = dict(seed=seed + n) if seed is not None else {}
    if v['m'] == 'interp':
        start = START_N[v['start']](eid) if 'start' in v else walk0(eid)[0]
        end = ENDS_N[v['end']](eid)
        if v.get('dim'):                                          # 起止帧里的亮绿先压暗（精英甲虫：亮绿核心一炸就喷绿）
            start, end = _dim_green(start), _dim_green(end)
        d = store_dir(cfg) / f'death_interp{n}'
        d.mkdir(parents=True, exist_ok=True)
        start.save(d / 'start.png')
        end.save(d / 'end.png')
        kw = dict(seed=seed + n if seed is not None else 8500 + n, custom_start_frame=KS.b64(start), end_frame=KS.b64(end),
                  keep_first_frame=False)
        name = f'deathi{n} {cfg["dir"]}'
    else:
        name = f'death{n} {cfg["dir"]}'
    r = P.animate(char_id(cfg), note=f'死亡动画第 {n} 种：{eid}', mode='v3', frame_count=8, action_description=vwhat(eid, n),
                  directions=[cfg['dir']], animation_name=name, target_palette=PAL.target_palette('enemy'), **kw)
    return (r.get('background_job_ids') or [None])[0], v['m']


def run_queue(items, seed=None, also_fetch=()):
    import time
    pending = list(items)
    active = {}
    touched = set(also_fetch)
    out = []
    while pending or active:
        while pending:
            eid, n = pending[0]
            try:
                jid, kind = _submit(eid, n, seed)
            except P.ApiError as e:
                if e.code == 429 and active:
                    break
                if e.code == 429:
                    time.sleep(15)
                    continue
                raise
            pending.pop(0)
            active[jid] = (eid, n, kind)
            print(f'  交了 {eid} 第 {n} 种（{kind}），在跑 {len(active)}，还剩 {len(pending)}', flush=True)
        time.sleep(6)
        for j in list(active):
            r = P.call('GET', f'/background-jobs/{j}')
            if r.get('status') not in ('completed', 'failed'):
                continue
            eid, n, kind = active.pop(j)
            if r.get('status') == 'failed':
                print('  失败', eid, n, json.dumps(r.get('last_response'), ensure_ascii=False)[:300], flush=True)
                out.append((eid, n, 'failed'))
                continue
            if kind == 'skel':
                _save_skel(eid, n, r)
            else:
                touched.add(eid)
            out.append((eid, n, 'ok'))
            print(f'  好了 {eid} 第 {n} 种（{kind}）', flush=True)
    for eid in sorted(touched):
        P.fetch_character(char_id(ENEMIES[eid]), store_dir(ENEMIES[eid]))
        print('  下载了', eid, flush=True)
    return {'queue': [f'{e}:{n}:{st}' for e, n, st in out]}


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
    elif a[0] == 'gen-n':                                     # gen-n <编号> 2,4   文字那几种一起出
        eid, ns = a[1], [int(x) for x in a[2].split(',')]
        seed = int(a[3]) if len(a) > 3 else None
        PR.step(f'death_n_{eid}_{a[2]}', 2 * len(ns), lambda s_, e_: gen_text_n(e_, ns, seed), eid)
    elif a[0] == 'skel-preview-n':                            # skel-preview-n <编号> 3
        print(preview_poses_n(a[1], int(a[2])))
    elif a[0] == 'skel-gen-n':                                # skel-gen-n <编号> 3 [seed]
        eid, n = a[1], int(a[2])
        PR.step(f'death_skel{n}_{eid}', 6, lambda s_, e_: gen_skel_n(e_, n, *( [int(a[3])] if len(a) > 3 else [])), eid)
    elif a[0] == 'geni-n':                                    # geni-n <编号> 2 [seed]
        eid, n = a[1], int(a[2])
        PR.step(f'deathi{n}_{eid}', 6, lambda s_, e_: gen_interp_n(e_, n, *( [int(a[3])] if len(a) > 3 else [])), eid)
    elif a[0] == 'end-preview-n':                             # end-preview-n <编号> flip,ball,...   （第一格 = 走路第 0 帧）
        st_, feet_ = walk0(a[1])
        ims = [st_] + [ENDS_N[k](a[1]) for k in a[2].split(',')]
        tiles = []
        for im_ in ims:
            bg = Image.new('RGBA', im_.size, (58, 54, 50, 255))
            bg.alpha_composite(im_)
            z = bg.resize((im_.width * 4, im_.height * 4), Image.NEAREST).convert('RGB')
            from PIL import ImageDraw
            ImageDraw.Draw(z).line([(0, feet_ * 4 + 4), (z.width, feet_ * 4 + 4)], fill=(90, 200, 90))
            tiles.append(z)
        o = Image.new('RGB', (sum(t.width + 6 for t in tiles), tiles[0].height), (15, 15, 15))
        x = 0
        for t in tiles:
            o.paste(t, (x, 0))
            x += t.width + 6
        REVIEW.mkdir(parents=True, exist_ok=True)
        o.save(REVIEW / f'{a[1]}_结束帧.png')
        print(REVIEW / f'{a[1]}_结束帧.png')
    elif a[0] == 'queue':                                     # queue 编号:2,3 编号:4 ... [--seed=N] [--fetch=编号,编号]
        items, fetch, seed = [], [], None
        for x in a[1:]:
            if x.startswith('--seed='):
                seed = int(x.split('=', 1)[1])
            elif x.startswith('--fetch='):
                fetch = x.split('=', 1)[1].split(',')
            else:
                e_, ns_ = x.split(':')
                items += [(e_, int(k)) for k in ns_.split(',')]
        PR.step(f'death_queue_{len(items)}', 4 * len(items) + 1, lambda s_: run_queue(items, seed, fetch))
    elif a[0] == 'export-n':                                  # export-n <编号> 2,3,4,5 [--manifest]
        eid, ns = a[1], [int(x) for x in a[2].split(',')]
        h1 = corpse_h1(eid)
        for n in ns:
            fr, gl, wf, hs, wh = export(eid, manifest='--manifest' in a, n=n)
            ld = LAND[(eid, n)] if (eid, n) in LAND else land_of(fr, int(round(manifest_entry(eid)['origin'][1] * fr[0].shape[0])), hs)
            flag = '' if hs[-1] <= h1 else f'  ← 比第 1 种（{h1}）高'
            print(eid, n, '高', hs, '尸体', hs[-1], '第 1 种', h1, 'land', ld, review(eid, fr, wf, hs, wh, n, ld), flag)
        print(corpses_sheet(eid))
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
