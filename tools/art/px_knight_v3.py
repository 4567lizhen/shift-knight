"""骑士动作重做（2026-11-29，方案和原因见 docs/调研/骑士动作重做.md；Jacky：「先出小样」）。

做法：每个朝向一张「标准像」，加上主线写好的一整段连续骨架，一次交给 PixelLab 出整段循环（animate-with-skeleton-v3，
每一帧都从同一张标准像画出来）。脚钉在同一条线上，上身最多起伏 1 格，只有腿在蹬、手轻轻摆。
出完不修图、不贴头：只按脚底对齐摆回 68 格子，然后过质检。不过关就换种子重出。

    python tools/art/px_knight_v3.py ref [east]                 # 标准像放进 80 格子，读骨架（estimate-skeleton，花得很少）
    python tools/art/px_knight_v3.py gen skate [east] [种子]     # 出一整段（8 帧 = 3 次生成）
    python tools/art/px_knight_v3.py qc skate [east] [种子]      # 摆回 68 格子、量数、拼图（不花次数）

原图放 raw/art/pixellab/production/knight_v3/<朝向>/（raw/ 不进仓库）。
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

ROOT = P.ROOT
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'knight_v3'
PX = ROOT / 'public' / 'assets' / 'art' / 'characters' / 'px'
CELL = 68
C80, FOOT80, MID80 = 80, 70, 40      # 80 格子：脚底那一行、脚的中心列
DESC = ('steampunk knight wearing a brass mechanical mask with round orange goggle eyes and a mouth grille, '
        'swept-back white hair, dark brown leather armor with riveted iron shoulder pads, boxy leather backpack boiler, '
        'iron boots with roller-skate wheels, sword sheathed at his left hip, empty hands')
JOINTS = ['NOSE', 'NECK', 'RIGHT SHOULDER', 'RIGHT ELBOW', 'RIGHT ARM', 'LEFT SHOULDER', 'LEFT ELBOW', 'LEFT ARM',
          'RIGHT HIP', 'RIGHT KNEE', 'RIGHT LEG', 'LEFT HIP', 'LEFT KNEE', 'LEFT LEG', 'RIGHT EYE', 'LEFT EYE', 'RIGHT EAR', 'LEFT EAR']
UPPER = ['NOSE', 'NECK', 'RIGHT SHOULDER', 'LEFT SHOULDER', 'RIGHT EYE', 'LEFT EYE', 'RIGHT EAR', 'LEFT EAR', 'RIGHT HIP', 'LEFT HIP']
BONES = [('NECK', 'NOSE'), ('NECK', 'RIGHT SHOULDER'), ('RIGHT SHOULDER', 'RIGHT ELBOW'), ('RIGHT ELBOW', 'RIGHT ARM'),
         ('NECK', 'LEFT SHOULDER'), ('LEFT SHOULDER', 'LEFT ELBOW'), ('LEFT ELBOW', 'LEFT ARM'), ('NECK', 'RIGHT HIP'),
         ('RIGHT HIP', 'RIGHT KNEE'), ('RIGHT KNEE', 'RIGHT LEG'), ('NECK', 'LEFT HIP'), ('LEFT HIP', 'LEFT KNEE'),
         ('LEFT KNEE', 'LEFT LEG')]
# 标准像从哪来：现有图里最干净、最中性的一帧（朝右是 glide 第 0 帧：直身、两只滑轮都着地、黄铜面具）
# east_lean（2026-11-29 第二版）：Jacky 看了第一版：「方向不对，动作加大」——直身站姿、上身不动只蹬腿太死。
# 改用旧 skate 第 4 帧当标准像：侧面、前倾、半蹲、两脚在身子底下；动作改成全身都动的大步滑（见 skate_big）
REF_SRC = {'east': ('knight_px_glide_east', 0), 'east_lean': ('knight_px_skate_east', 4)}


def api_dir(key):
    return key.split('_lean')[0].replace('_', '-')


def b64(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode(), 'format': 'png'}


def cell_frames(asset, fw=CELL):
    im = Image.open(PX / f'{asset}.png').convert('RGBA')
    return [im.crop((i * fw, 0, (i + 1) * fw, im.height)) for i in range(im.width // fw)]


def feet(a):
    """脚底那一行、最下面三行不透明像素的平均列。"""
    al = a[..., 3] > 0
    bot = int(np.where(al.any(1))[0].max())
    cx = float(np.where(al[bot - 2:bot + 1].any(0))[0].mean())
    return bot, cx


def placement(direction):
    """标准像在 68 格子里的脚底 → 80 格子的 (dx, dy)。出完的帧用同一组数挪回去，人在格子里的位置和原来一样。"""
    asset, i = REF_SRC[direction]
    a = np.asarray(cell_frames(asset)[i])
    bot, cx = feet(a)
    return int(round(MID80 - cx)), FOOT80 - bot


def ref80(direction):
    asset, i = REF_SRC[direction]
    f = cell_frames(asset)[i]
    dx, dy = placement(direction)
    c = Image.new('RGBA', (C80, C80), (0, 0, 0, 0))
    c.alpha_composite(f, (dx, dy))
    return c


def px(kps):
    return {k['label']: np.array([k['x'] * C80, k['y'] * C80], float) for k in kps}


def frac(pts):
    return [{'label': j, 'x': float(np.clip(pts[j][0] / C80, 0, 1)), 'y': float(np.clip(pts[j][1] / C80, 0, 1))} for j in JOINTS]


def draw_skel(img, pts, path, S=6):
    im = img.resize((C80 * S, C80 * S), Image.NEAREST).convert('RGB')
    d = ImageDraw.Draw(im)
    for a, b in BONES:
        d.line([tuple(pts[a] * S), tuple(pts[b] * S)], fill=(255, 80, 80) if 'RIGHT' in a + b else (80, 200, 255), width=2)
    for j, p in pts.items():
        d.ellipse([p[0] * S - 3, p[1] * S - 3, p[0] * S + 3, p[1] * S + 3], fill=(255, 255, 0))
    im.save(path)


def ref(direction='east'):
    d = OUT / direction
    d.mkdir(parents=True, exist_ok=True)
    m = ref80(direction)
    m.save(d / 'ref80.png')
    r = P.call('POST', '/estimate-skeleton', {'image': b64(m)}, timeout=120)
    P.log_usage('/estimate-skeleton', {'direction': direction}, r, f'骑士标准像骨架 {direction}（动作重做小样）')
    (d / 'ref.json').write_text(json.dumps(r['keypoints'], ensure_ascii=False, indent=1), encoding='utf-8')
    draw_skel(m, px(r['keypoints']), d / 'ref_skel.png')
    print('骨架已存', d / 'ref.json', '用量', r.get('usage'))


# ───────────────────────── 滑行：一蹬一滑（8 帧） ─────────────────────────
# 每条腿蹬 4 帧：往后伸出去（0 → 0.55 → 1）、收回来时脚抬一点（0.5），再落回身子底下。前 4 帧右腿蹬、后 4 帧左腿蹬。
PUSH = [0.0, 0.55, 1.0, 0.5]
LIFT = [0.0, 0.0, 0.0, 2.0]          # 收腿那一帧脚离地几格
# bob：满蹬那一帧上身往下沉几格。第一次试 1 格（种子 4242）：上身被整个重画了一遍（第 6 帧上身 25% 的像素变了），
# 不沉的帧上身一格不变 → 不沉，要起伏以后在代码里整体挪（和 glideBob 一样）
SKATE = {'amp': 9.0, 'bob': [0, 0, 0, 0, 0, 0, 0, 0], 'hand': 3.0, 'elbow': 1.5}


def leg(o, side, hip, ankle, knee_off):
    o[f'{side} LEG'] = ankle
    o[f'{side} KNEE'] = (hip + ankle) / 2 + knee_off


def skate_poses(M, S=SKATE):
    """M = 标准像骨架（80 格子像素）。返回 8 个姿势。朝右：往后 = -x。
    两只脚的「站位」= 各自胯往前 2 格、踩在同一条地线上（标准像里后腿本来就伸在后面，不能拿它当站位）；膝盖往前弯 3 格"""
    ground = max(M['LEFT LEG'][1], M['RIGHT LEG'][1])
    stand = {s: np.array([M[f'{s} HIP'][0] + 2.0, ground]) for s in ('RIGHT', 'LEFT')}
    poses = []
    for i in range(8):
        push, sup = ('RIGHT', 'LEFT') if i < 4 else ('LEFT', 'RIGHT')
        t = i % 4
        bob = np.array([0.0, S['bob'][i]])
        o = {j: M[j] + bob for j in UPPER}
        # 支撑腿：脚钉在站位不动
        leg(o, sup, o[f'{sup} HIP'], stand[sup].copy(), np.array([3.0, 0.0]))
        # 蹬地腿：往后伸，收回时抬一点
        a = stand[push] + np.array([-S['amp'] * PUSH[t], -LIFT[t]])
        leg(o, push, o[f'{push} HIP'], a, np.array([3.0 * (1 - 0.3 * PUSH[t]), 0.0]))
        # 手：蹬地那一侧的手往前、另一只往后，幅度很小
        k = PUSH[t]
        for side, sgn in ((push, 1), (sup, -1)):
            o[f'{side} ELBOW'] = M[f'{side} ELBOW'] + bob + np.array([sgn * S['elbow'] * k, 0])
            o[f'{side} ARM'] = M[f'{side} ARM'] + bob + np.array([sgn * S['hand'] * k, -0.5 * k])
        poses.append(o)
    return poses


# ───────────────────────── 大步滑（12 帧，全身都动） ─────────────────────────
# 一条腿蹬 6 帧：往后伸到 14 格（0 → .35 → .75 → 1 → 收 .6 → .2），收腿两帧膝盖往前提、脚离地 3 / 2 格；
# 蹬的时候整个身子往下压 1–2 格、往前送 1 格；蹬地那一侧的手往前上摆 8 格、另一只往后摆 7 格（速滑的摆臂）
BIG = {'amp': 14.0, 'push': [0.0, 0.35, 0.75, 1.0, 0.6, 0.2], 'lift': [0, 0, 0, 0, 3, 2], 'bob': [0, 1, 2, 2, 1, 0],
       'fwd': [0, 0, 1, 1, 0, 0], 'front': (8.0, -3.0), 'back': (-7.0, -1.0)}


def skate_big(M, B=BIG):
    ground = max(M['LEFT LEG'][1], M['RIGHT LEG'][1])
    stand = {s: np.array([M[f'{s} HIP'][0] + 3.0, ground]) for s in ('RIGHT', 'LEFT')}
    poses = []
    for i in range(12):
        push, sup = ('RIGHT', 'LEFT') if i < 6 else ('LEFT', 'RIGHT')
        t = i % 6
        k = B['push'][t]
        shift = np.array([B['fwd'][t], B['bob'][t]], float)
        o = {j: M[j] + shift for j in UPPER}
        # 支撑腿：脚钉在站位，身子往下压时膝盖往前多弯一点
        leg(o, sup, o[f'{sup} HIP'], stand[sup].copy(), np.array([3.0 + B['bob'][t], 0.0]))
        # 蹬地腿：往后伸；收腿时膝盖往前提、脚抬起来
        a = stand[push] + np.array([-B['amp'] * k, -B['lift'][t]])
        if B['lift'][t] > 0:
            o[f'{push} LEG'] = a
            o[f'{push} KNEE'] = o[f'{push} HIP'] + np.array([4.0, 4.0])
        else:
            leg(o, push, o[f'{push} HIP'], a, np.array([2.0 * (1 - 0.5 * k), 0.0]))
        # 摆臂：蹬地那一侧往前上，另一侧往后
        for side, (hx, hy) in ((push, B['front']), (sup, B['back'])):
            o[f'{side} ELBOW'] = M[f'{side} ELBOW'] + shift + np.array([hx * 0.5 * k, hy * 0.5 * k])
            o[f'{side} ARM'] = M[f'{side} ARM'] + shift + np.array([hx * k, hy * k])
        poses.append(o)
    return poses


SETS = {'skate': skate_poses, 'skate_big': skate_big}


def gen(kind='skate', direction='east', seed='4242'):
    d = OUT / direction
    M = px(json.loads((d / 'ref.json').read_text(encoding='utf-8')))
    poses = SETS[kind](M)
    m = Image.open(d / 'ref80.png').convert('RGBA')
    body = {'description': DESC, 'action': kind.split('_')[0], 'direction': api_dir(direction), 'view': 'low top-down',
            'first_frame': b64(m), 'first_frame_keypoints': frac(M), 'keypoints': [frac(p) for p in poses],
            'template_id': 'mannequin', 'seed': int(seed), 'no_background': True}
    r = P.call('POST', '/animate-with-skeleton-v3', body, timeout=300)
    P.log_usage('/animate-with-skeleton-v3', {'kind': kind, 'direction': direction, 'frames': len(poses), 'seed': seed}, r,
                f'骑士动作重做小样 {kind} {direction}')
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
    imgs = (j.get('last_response') or {}).get('images') or []
    o = d / f'{kind}_s{seed}'
    o.mkdir(parents=True, exist_ok=True)
    for f in o.glob('*.png'):
        f.unlink()
    for i, im in enumerate(imgs):
        data = im.get('base64') if isinstance(im, dict) else im
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(o / f'{i:02d}.png')
    for i, p in enumerate(poses):
        if (o / f'{i:02d}.png').exists():
            draw_skel(Image.open(o / f'{i:02d}.png').convert('RGBA'), p, o / f'{i:02d}_skel.png', S=4)
    print(kind, direction, '种子', seed, '帧数', len(imgs), '用量', r.get('usage'))


# ───────────────────────── 质检（不花次数） ─────────────────────────
def to68(im80, direction):
    """80 格子挪回 68 格子：和标准像同一组挪法（只摆位置，不改像素）。"""
    dx, dy = placement(direction)
    c = Image.new('RGBA', (CELL, CELL), (0, 0, 0, 0))
    c.alpha_composite(im80, (-dx, -dy))
    lost = int((np.asarray(im80)[..., 3] > 0).sum() - (np.asarray(c)[..., 3] > 0).sum())
    return c, lost


def measure(frs):
    a = [np.asarray(f) for f in frs]
    al = [x[..., 3] > 0 for x in a]
    n = len(a)
    ch = []
    for i in range(n):
        u = al[i] | al[(i + 1) % n]
        ch.append(float(((a[i] != a[(i + 1) % n]).any(-1) & u).sum() / max(1, u.sum())))
    cx = [np.where(m)[1].mean() for m in al]
    bots, hs = [], []
    for m in al:
        ys = np.where(m.any(1))[0]
        bots.append(ys.max())
        hs.append(ys.max() - ys.min() + 1)
    return {'meanChange': float(np.mean(ch)), 'maxChange': float(np.max(ch)), 'cxSwing': float(np.ptp(cx)),
            'footJump': int(np.ptp(bots)), 'heightJump': int(np.ptp(hs)), 'meanH': float(np.mean(hs)),
            'semi': int(sum(((x[..., 3] > 0) & (x[..., 3] < 255)).sum() for x in a))}


def qc(kind='skate', direction='east', seed='4242'):
    d = OUT / direction / f'{kind}_s{seed}'
    frs80 = [Image.open(p).convert('RGBA') for p in sorted(d.glob('[0-9][0-9].png'))]
    frs, lost = zip(*[to68(f, direction) for f in frs80])
    st = measure(frs)
    st['lostPx'] = int(sum(lost))
    sheet = Image.new('RGBA', (CELL * len(frs), CELL), (0, 0, 0, 0))
    for i, f in enumerate(frs):
        sheet.alpha_composite(f, (i * CELL, 0))
    sheet.save(d / f'knight_px_{kind}_{direction}.png')
    (d / 'qc.json').write_text(json.dumps(st, indent=1), encoding='utf-8')
    print(json.dumps(st, ensure_ascii=False))


if __name__ == '__main__':
    cmd, *rest = sys.argv[1:]
    {'ref': ref, 'gen': gen, 'qc': qc}[cmd](*rest)
