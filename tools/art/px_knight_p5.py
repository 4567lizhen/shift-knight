"""骑士倒地（knight_px_death_<朝向>，8 向）和开场起身（knight_px_standup，朝北），新造型（黄铜机械面具）。2026-11-25 主线派活 P5。

    python tools/art/px_knight_p5.py preview                 # 不花次数：骨架画在母帧上
    python tools/art/px_knight_p5.py gen [death|standup] [朝向 ...]
    python tools/art/px_knight_p5.py build [--export]        # 拼、出逐帧条和动图；--export 写图、登记 manifest（倒地西边 3 向镜像）

Jacky：「播放一段玩家朝着死亡时的方向摔倒，然后在地上打几个滚，最后彻底咽气儿的动画」「主角缓缓站起来，然后一个起跑开始移动」。
代码（GameScene.updateDying / MAP.intro）：倒地按死的那一刻的朝向播一遍、人往前滑 150 像素 0.9 秒停、1.25 秒咽气变暗、2.3 秒结算；
起身 1.1 秒站起、1.3 秒起跑。
- 倒地 20 帧、16 fps（1.25 秒）：中招 → 踉跄 → 往前扑 → 砸地 → 抱团滚两圈（同一个抱团姿势按 60° 一格转一圈，交给 AI 画 6 张，滚两遍）
  → 摊开趴着 → 抽一下 → 不动（最后一帧停住）。打滚是骨架转、AI 逐帧画，不是整张图转。
- 起身 15 帧、12 fps（1.25 秒）：趴着 → 撑起上身 → 收腿跪 → 单膝 → 半起 → 站直 → 前倾起跑；最后一个姿势就是滑行第 0 帧的骨架，接得上跑动。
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
import px_knight_v2 as V  # noqa: E402   （导入时已把母帧换成新造型、出图目录换到 v2）
import px_knight_skel as KS  # noqa: E402

GEN = ['east', 'south-east', 'south', 'north-east', 'north']
MIRROR = {'west': 'east', 'south-west': 'south-east', 'north-west': 'north-east'}
ROLL_DEG = [0, 60, 120, 180, 240, 300]
DEATH_SEQ = [0, 1, 2, 3] + [4, 5, 6, 7, 8, 9] * 2 + [10, 11, 12, 12]     # 姿势编号 → 20 帧
DEATH_FPS = 16
STAND_FPS = 12


def rotate_pose(p, deg, G):
    pts = np.array([p[j] for j in KS.JOINTS], float)
    c = pts.mean(0)
    t = np.deg2rad(deg)
    R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
    q = (pts - c) @ R.T + c
    q[:, 1] += (G - 1.0) - q[:, 1].max()                    # 滚的时候最低那一点贴地
    return {j: (float(x), float(y)) for j, (x, y) in zip(KS.JOINTS, q)}


def death_poses(d):
    R = KS.rig_of(d)
    f = KS.gvec(d)
    H = R.H
    L, Rt = 'LEFT', 'RIGHT'
    P_ = []
    # 0 中招：上身一顿前倾、两手往后甩
    R.body(lean_g=f, lean=20, drop=1)
    R.leg(L, 2 * f + R.side(L, 3), bend=2)
    R.leg(Rt, -3 * f + R.side(Rt, 3), bend=2)
    for s in (L, Rt):
        R.arm(s, -6 * f + R.side(s, 5), down=-5)
    P_.append(R.pose())
    # 1 踉跄：前腿一软、两手往前够
    R.body(lean_g=f, lean=42, drop=3, shift_g=2 * f)
    R.leg(L, 5 * f + R.side(L, 3), bend=4, kup=2)
    R.leg(Rt, -6 * f + R.side(Rt, 3), lift=2, bend=1)
    for s in (L, Rt):
        R.arm(s, 8 * f + R.side(s, 3), down=-2)
    P_.append(R.pose())
    # 2 往前扑：离地、腿往后翘
    R.body(lean_g=f, lean=66, drop=H * 0.45, shift_g=4 * f)
    R.leg(L, -6 * f + R.side(L, 2), lift=4, bend=0)
    R.leg(Rt, -9 * f + R.side(Rt, 2), lift=6, bend=0)
    for s in (L, Rt):
        R.arm(s, 10 * f + R.side(s, 3), down=4)
    P_.append(R.pose())
    # 3 砸地：趴平，手撑在头前
    R.body(lean_g=f, lean=88, drop=H - 2, shift_g=6 * f)
    R.leg(L, -10 * f + R.side(L, 2), lift=1, bend=0, kup=0.5)
    R.leg(Rt, -11 * f + R.side(Rt, 2), lift=1, bend=0, kup=0.5)
    for s in (L, Rt):
        R.hand_at(s, R.ground_under(s, 6 * f + R.side(s, 3)))
    P_.append(R.pose())
    # 4–9 抱团滚：抱团姿势（上身前压、膝盖收到胸口、两手抱腿）按 60° 一格转一圈
    R.body(lean_g=f, lean=70, drop=H - 4, shift_g=6 * f)
    for s in (L, Rt):
        R.leg(s, 2 * f + R.side(s, 2), lift=6, bend=5, kup=4)
        R.arm(s, 4 * f + R.side(s, 1), down=6)
    tuck = R.pose()
    sign = -1 if f[0] < -0.1 else 1                        # 往右（和朝下 / 朝上）顺时针，往左逆时针
    for deg in ROLL_DEG:
        P_.append(rotate_pose(tuck, sign * deg, R.G))
    if d == 'north':
        # 朝北：背对镜头趴平 AI 不肯画（画成站着的背影）→ 滚完接抱团、往一侧倒、蜷着侧躺；抽一下 = 一只手甩出去
        P_.append(rotate_pose(tuck, 0, R.G))
        R.body(lean_g=f, lean=70, drop=H - 4, shift_g=6 * f)
        for s in (L, Rt):
            R.leg(s, 2 * f + R.side(s, 2), lift=6, bend=5, kup=4)
        R.arm(L, 4 * f + R.side(L, 1), down=6)
        R.arm(Rt, 6 * f + R.side(Rt, 8), down=0)
        P_.append(rotate_pose(R.pose(), sign * 90, R.G))
        P_.append(rotate_pose(tuck, sign * 90, R.G))
        return P_
    # 10 摊开趴着 / 11 抽一下（一只手抬、一条腿弯）/ 12 不动
    for twitch in (False, True, False):
        R.body(lean_g=f, lean=88, drop=H - 1.5, shift_g=8 * f)
        R.leg(L, -11 * f + R.side(L, 5), lift=3 if twitch else 0, bend=2 if twitch else 0, kup=0.5)
        R.leg(Rt, -12 * f + R.side(Rt, 4), bend=0, kup=0.5)
        R.hand_at(L, R.ground_under(L, 3 * f + R.side(L, 8)))
        if twitch:
            R.arm(Rt, 4 * f + R.side(Rt, 6), down=-4)
        else:
            R.hand_at(Rt, R.ground_under(Rt, 3 * f + R.side(Rt, 8)))
        P_.append(R.pose())
    return P_


def _stand_keys(R, f, H, L, Rt):
    """趴着、撑起、收腿跪、单膝、半起：5 个关键姿势（身体视角由 R 定）。"""
    keys = []
    R.body(lean_g=f, lean=88, drop=H - 1.5)
    for s, k in ((L, -11), (Rt, -12)):
        R.leg(s, k * f + R.side(s, 4), bend=0, kup=0.5)
        R.hand_at(s, R.ground_under(s, 3 * f + R.side(s, 5)))
    keys.append(R.pose())
    R.body(lean_g=f, lean=60, drop=H - 3)
    for s, k in ((L, -10), (Rt, -11)):
        R.leg(s, k * f + R.side(s, 4), bend=0, kup=0.5)
        R.hand_at(s, R.ground_under(s, 5 * f + R.side(s, 4)))
    keys.append(R.pose())
    R.body(lean_g=f, lean=40, drop=H * 0.6)
    for s in (L, Rt):
        R.leg(s, -4 * f + R.side(s, 3), bend=4, kup=1)
        R.hand_at(s, R.ground_under(s, 4 * f + R.side(s, 4)))
    keys.append(R.pose())
    R.body(lean_g=f, lean=22, drop=H * 0.45)
    R.leg(L, 4 * f + R.side(L, 3), bend=4, kup=3)
    R.leg(Rt, -5 * f + R.side(Rt, 3), bend=5, kup=0)
    for s in (L, Rt):
        R.arm(s, 3 * f + R.side(s, 3), down=8)
    keys.append(R.pose())
    R.body(lean_g=f, lean=15, drop=H * 0.2)
    R.leg(L, 2 * f + R.side(L, 3), bend=2)
    R.leg(Rt, -3 * f + R.side(Rt, 3), bend=2)
    for s in (L, Rt):
        R.arm(s, R.side(s, 4), down=10)
    keys.append(R.pose())
    return keys


STAND_A = 'north-east'     # 前半的身体：背对镜头趴着 AI 不肯画（朝北画成站着的背影），斜背的东北画得出


def standup_poses_a():
    """前半（东北的身体）：趴着 ×2 → 撑起 → 收腿跪 → 单膝 → 半起，相邻插 1 个补间 → 10 帧。"""
    R = KS.rig_of(STAND_A)
    k = _stand_keys(R, KS.gvec(STAND_A), R.H, 'LEFT', 'RIGHT')
    out = [k[0], k[0]]
    for a, b in zip(k[:-1], k[1:]):
        out += [V.lerp(a, b, 0.5), b]
    return out


def standup_poses_b():
    """后半（北的身体）：半起 → 站直 → 前倾起跑（= 滑行第 0 帧的骨架），相邻插 1 个补间 → 5 帧（第 1 帧是接缝，拼的时候不要）。"""
    d = 'north'
    R = KS.rig_of(d)
    f = KS.gvec(d)
    half = _stand_keys(R, f, R.H, 'LEFT', 'RIGHT')[-1]
    R.body(lean_g=f, lean=0, drop=0)
    R.leg('LEFT', R.side('LEFT', 3), bend=0.5)
    R.leg('RIGHT', R.side('RIGHT', 3), bend=0.5)
    for s in ('LEFT', 'RIGHT'):
        R.arm(s, R.side(s, 3), down=11)
    stand = R.pose()
    run0 = V.sets_v2(d)['skate'][2][0]
    return [half, V.lerp(half, stand, 0.5), stand, V.lerp(stand, run0, 0.5), run0]


def gen_set(name, d, poses, seed=7501):
    view = d
    R = KS.rig_of(view)
    m = KS.mother80(view)
    kps = [KS.kp_frac(p) for p in poses]
    body_ = {'description': V.DESC, 'action': name, 'direction': view, 'view': 'low top-down',
             'first_frame': KS.b64(Image.fromarray(m)), 'first_frame_keypoints': KS.kp_frac(R.M),
             'keypoints': kps, 'template_id': 'mannequin', 'seed': seed, 'no_background': True}
    r = P.call('POST', '/animate-with-skeleton-v3', body_, timeout=300)
    P.log_usage('/animate-with-skeleton-v3', {'kind': name, 'facing': d, 'frames': len(kps), 'p5': True}, r, f'骑士 {name}（朝 {d}）')
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
    imgs = (j.get('last_response') or {}).get('images') or []
    dd = V.OUT2 / d / name
    dd.mkdir(parents=True, exist_ok=True)
    for f_ in dd.glob('*.png'):
        f_.unlink()
    for i, im in enumerate(imgs[:len(poses)]):
        data = im.get('base64') if isinstance(im, dict) else im
        Image.open(io.BytesIO(base64.b64decode(data))).save(dd / f'{i:02d}.png')
    (dd / 'poses.json').write_text(json.dumps({'view': view, 'facing': d, 'G': R.G, 'poses': poses}, indent=1), encoding='utf-8')
    return {'kind': name, 'facing': d, 'frames': len(imgs)}


def placed(name, d, head_idx):
    """放进 68 格子、脚底对齐；head_idx 里的帧（直立 / 趴着的，不含滚的）贴第 0 帧的头。"""
    fr, view, _ = KS.place8(name, d, head=False)
    out = []
    for i, f in enumerate(fr):
        out.append(KS.paste_head_r(f, fr[0]) if (i in head_idx and i > 0) else f)
    return out, view


def build(export=False):
    import px_export_showroom as EX
    res, ents = {}, []
    for d in GEN:
        fr, v = placed('death', d, head_idx={1, 2})
        seq = [fr[i] for i in DEATH_SEQ]
        nm = f'knight_px_death_{KM.us(d)}'
        res[nm] = (seq, DEATH_FPS)
        ents.append((nm, seq, d))
    for dst, src in MIRROR.items():
        seq = [f[:, ::-1].copy() for f in res[f'knight_px_death_{KM.us(src)}'][0]]
        nm = f'knight_px_death_{KM.us(dst)}'
        res[nm] = (seq, DEATH_FPS)
        ents.append((nm, seq, dst + '（' + src + ' 左右翻）'))
    fa, _ = placed('standup_a', STAND_A, head_idx=set())
    fb, _ = placed('standup_b', 'north', head_idx={1, 2, 3, 4})
    fr = fa + fb[1:]                                       # 后半第 0 帧（半起）和前半最后一帧是同一个姿势，不要
    res['knight_px_standup'] = (fr, STAND_FPS)
    ents.append(('knight_px_standup', fr, 'north'))
    if export:
        man = []
        for nm, fr, d in ents:
            Image.fromarray(np.concatenate(fr, axis=1)).save(KM.ART / f'{nm}.png')
            if nm == 'knight_px_standup':
                note = (f'开场起身（开局朝北）：趴着 → 撑起上身 → 收腿跪 → 单膝 → 半起（这几帧是东北斜背的身体：背对镜头趴着 AI 画不出）→ 站直 → 前倾起跑（朝北），'
                        f'{len(fr)} 帧 {STAND_FPS} fps 一次性；最后一帧是朝北滑行第 0 帧的骨架，接得上跑动。新造型（黄铜机械面具）。')
            else:
                note = (f'骑士倒地（{d}）：中招 → 踉跄 → 往前扑 → 砸地 → 抱团滚两圈（每圈 6 帧，AI 逐帧画的转身）→ 摊开趴着 → 抽一下 → 不动，'
                        f'{len(fr)} 帧 {DEATH_FPS} fps 一次性（约 1.25 秒），最后一帧停住。新造型（黄铜机械面具）。')
            man.append({'id': nm, 'type': 'spritesheet', 'path': f'art/characters/px/{nm}.png', 'frameWidth': KM.CELL,
                        'frameHeight': KM.CELL, 'frames': len(fr), 'fps': STAND_FPS if nm == 'knight_px_standup' else DEATH_FPS,
                        'loop': False, 'displayHeight': KM.CELL * 2, 'origin': [0.5, 0.75], 'pixelArt': True, 'status': 'sample',
                        'core': None, 'note': note})
        EX.upsert(man)
    return res


def review(res):
    V.REVIEW.mkdir(parents=True, exist_ok=True)
    S = 3
    rows = []
    for nm, (fr, fps) in res.items():
        row = Image.new('RGB', (len(fr) * (KM.CELL * S + 3) + 4, KM.CELL * S + 16), (20, 20, 20))
        ImageDraw.Draw(row).text((4, 2), f'{nm} {len(fr)} 帧 {fps} fps', fill=(255, 220, 120))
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
    o.save(V.REVIEW / '倒地_起身_逐帧.png')
    # 动图：倒地 5 个画的方向 + 起身，按各自 fps 播一遍、末帧停 0.8 秒
    names = [f'knight_px_death_{KM.us(d)}' for d in GEN] + ['knight_px_standup']
    G = 2
    cw = KM.CELL * G
    step = 1 / 30
    T = 2.2
    frames = []
    for k in range(int(T / step)):
        t = k * step
        canvas = Image.new('RGB', (len(names) * cw, cw), (58, 54, 50))
        for i, nm in enumerate(names):
            fr, fps = res[nm]
            idx = min(len(fr) - 1, int(t * fps))
            im = Image.fromarray(fr[idx]).resize((cw, cw), Image.NEAREST)
            canvas.paste(im, (i * cw, 0), im)
        frames.append(canvas)
    frames[0].save(V.REVIEW / '倒地_起身_动起来.gif', save_all=True, append_images=frames[1:], duration=int(step * 1000), loop=0)
    return V.REVIEW / '倒地_起身_逐帧.png'


def preview():
    S = 3
    tiles = []
    sets = [('death', d, death_poses(d)) for d in ('north',)] + [('standup_a', STAND_A, standup_poses_a()), ('standup_b', 'north', standup_poses_b())]
    for name, d, poses in sets:
        m = KS.mother80(d)
        for i, p in enumerate(poses):
            tmp = V.OUT2 / '_preview.png'
            KS.draw_skel(m, p, tmp, S=S)
            im = Image.open(tmp).convert('RGB')
            ImageDraw.Draw(im).text((3, 3), f'{name} {d} {i}', fill=(255, 255, 0))
            tiles.append(im)
    cols = 8
    W, H = tiles[0].size
    sheet = Image.new('RGB', (cols * (W + 3), ((len(tiles) + cols - 1) // cols) * (H + 3)), (40, 40, 48))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * (W + 3), (i // cols) * (H + 3)))
    V.REVIEW.mkdir(parents=True, exist_ok=True)
    sheet.save(V.REVIEW / '倒地_起身_骨架.png')
    return V.REVIEW / '倒地_起身_骨架.png'


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'preview':
        print(preview())
    elif a[0] == 'gen':
        what = a[1] if len(a) > 1 else 'all'
        dirs = a[2:] or GEN
        if what in ('death', 'all'):
            for d in dirs:
                PR.step(f'knight_death_{d}', 6, lambda s_, d_: gen_set('death', d_, death_poses(d_)), d)
        if what in ('standup', 'all'):
            PR.step('knight_standup_a', 6, lambda s_: gen_set('standup_a', STAND_A, standup_poses_a()))
            PR.step('knight_standup_b', 6, lambda s_: gen_set('standup_b', 'north', standup_poses_b()))
    elif a[0] == 'build':
        print(review(build(export='--export' in a)))
    else:
        raise SystemExit(__doc__)
