"""骑士大幅度动作（2026-11-25 第三轮，主线：「大动作要大到游戏大小下一眼看得出，细节不许乱跳」）。

    python tools/art/px_knight_skel.py estimate [朝向=east]      # 读母帧骨架（0.1 次），存 raw/.../knight_skel/<朝向>/mother.json + 画骨架图
    python tools/art/px_knight_skel.py gen <套> [朝向=east]      # 按 POSES 里的目标骨架出图（animate-with-skeleton-v3）

做法：母帧（现在滑行那张）放进 80×80 画布（给伸展留空间，脚底在第 FOOT80 行），读出 18 个关节；
每个关键姿势 = 把母帧骨架按规则改（躯干前倾、腿后伸、手臂摆、整体压低……），一次交给 PixelLab 照骨架画。
画完在本地：锁色板、把母帧的头整块贴到每帧的头位置（头最容易「每帧画得不一样」），再放回 68 格子、脚底对齐。
和量产共用一本账（px_production）。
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
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402
import px_knight_moves as KM  # noqa: E402

OUT = P.ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'knight_skel'
C80, FOOT80 = 80, 70          # 80 格子里脚底那一行
DESC = ('cartoon steampunk knight, short white hair, brass goggles on his forehead, brown leather armor with riveted steel plates, '
        'steel shoulder pads, small boxy leather backpack with a brass plate, heavy iron boots with small roller wheels, '
        'one-handed sword sheathed in a brown scabbard at his left hip, empty hands, crisp pixel art, no motion blur, no speed lines')
JOINTS = ['NOSE', 'NECK', 'RIGHT SHOULDER', 'RIGHT ELBOW', 'RIGHT ARM', 'LEFT SHOULDER', 'LEFT ELBOW', 'LEFT ARM',
          'RIGHT HIP', 'RIGHT KNEE', 'RIGHT LEG', 'LEFT HIP', 'LEFT KNEE', 'LEFT LEG', 'RIGHT EYE', 'LEFT EYE', 'RIGHT EAR', 'LEFT EAR']
BONES = [('NECK', 'NOSE'), ('NECK', 'RIGHT SHOULDER'), ('RIGHT SHOULDER', 'RIGHT ELBOW'), ('RIGHT ELBOW', 'RIGHT ARM'),
         ('NECK', 'LEFT SHOULDER'), ('LEFT SHOULDER', 'LEFT ELBOW'), ('LEFT ELBOW', 'LEFT ARM'), ('NECK', 'RIGHT HIP'),
         ('RIGHT HIP', 'RIGHT KNEE'), ('RIGHT KNEE', 'RIGHT LEG'), ('NECK', 'LEFT HIP'), ('LEFT HIP', 'LEFT KNEE'),
         ('LEFT KNEE', 'LEFT LEG')]


def b64(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode(), 'format': 'png'}


def mother80(direction='east'):
    """母帧（64×64）放进 80×80：左右居中，脚底在第 FOOT80 行。"""
    m = np.asarray(PAL.snap(KM.base_frame(direction), 'base'))
    feet = KM.feet_row(m)
    c = np.zeros((C80, C80, 4), np.uint8)
    ox, oy = (C80 - m.shape[1]) // 2, FOOT80 - feet
    h = min(m.shape[0], C80 - oy)                       # 母帧脚底以下全是空白，超出画布的几行直接不要
    c[oy:oy + h, ox:ox + m.shape[1]] = m[:h]
    return c


def kp_px(kps):
    """接口给的 0–1 小数 → 80 格子里的像素坐标 {关节: (x, y)}。"""
    return {k['label']: (k['x'] * C80, k['y'] * C80) for k in kps}


def kp_frac(pts):
    return [{'label': j, 'x': float(np.clip(pts[j][0] / C80, 0, 1)), 'y': float(np.clip(pts[j][1] / C80, 0, 1))} for j in JOINTS]


def draw_skel(img, pts, path, S=6):
    im = Image.fromarray(img).resize((C80 * S, C80 * S), Image.NEAREST).convert('RGB')
    d = ImageDraw.Draw(im)
    for a, b in BONES:
        if a in pts and b in pts:
            d.line([(pts[a][0] * S, pts[a][1] * S), (pts[b][0] * S, pts[b][1] * S)],
                   fill=(255, 80, 80) if 'RIGHT' in a + b else (80, 200, 255), width=2)
    for j, (x, y) in pts.items():
        d.ellipse([x * S - 3, y * S - 3, x * S + 3, y * S + 3], fill=(255, 255, 0))
    im.save(path)


def estimate(direction='east'):
    m = mother80(direction)
    r = P.call('POST', '/estimate-skeleton', {'image': b64(Image.fromarray(m))}, timeout=120)
    P.log_usage('/estimate-skeleton', {'direction': direction}, r, f'骑士骨架 {direction}')
    d = OUT / direction
    d.mkdir(parents=True, exist_ok=True)
    (d / 'mother.json').write_text(json.dumps(r['keypoints'], ensure_ascii=False, indent=1), encoding='utf-8')
    Image.fromarray(m).save(d / 'mother80.png')
    draw_skel(m, kp_px(r['keypoints']), d / 'mother_skel.png')
    return r['keypoints']


# ───────────────────────── 摆姿势（朝右，80 格子像素坐标；前 = +x，上 = -y） ─────────────────────────
def rot(v, deg):
    """把向量往前（画面顺时针，朝 +x）转 deg 度。"""
    t = np.deg2rad(deg)
    return np.array([v[0] * np.cos(t) - v[1] * np.sin(t), v[0] * np.sin(t) + v[1] * np.cos(t)])


def body(M, lean=0.0, drop=0.0, shift=(0.0, 0.0)):
    """上半身（脖子、头、肩、手肘、手）绕胯中心往前倾 lean 度、整体下沉 drop、再平移 shift；返回新上半身关节 + 胯中心。"""
    hip = (np.array(M['LEFT HIP']) + np.array(M['RIGHT HIP'])) / 2
    nh = hip + np.array([shift[0], drop + shift[1]])
    out = {}
    for j in ['NOSE', 'NECK', 'RIGHT SHOULDER', 'LEFT SHOULDER', 'RIGHT EYE', 'LEFT EYE', 'RIGHT EAR', 'LEFT EAR']:
        out[j] = nh + rot(np.array(M[j]) - hip, lean)
    for side in ('RIGHT', 'LEFT'):
        out[f'{side} HIP'] = nh + (np.array(M[f'{side} HIP']) - hip)
    return out, nh


def arm(out, side, elbow, hand):
    """手臂：相对肩膀给手肘、手的位置（像素）。"""
    sh = out[f'{side} SHOULDER']
    out[f'{side} ELBOW'] = sh + np.array(elbow)
    out[f'{side} ARM'] = sh + np.array(hand)


def leg(out, side, knee, ankle):
    """腿：给膝盖、脚踝的绝对位置（像素）。"""
    out[f'{side} KNEE'] = np.array(knee, float)
    out[f'{side} LEG'] = np.array(ankle, float)


def skate_poses(M):
    """速滑侧面 6 个关键姿势：右腿蹬（起、满、收）→ 左腿蹬（起、满、收）。踝在 66。
    第二版加大：前倾 20°、胯压低 5、满蹬时蹬地脚踝在胯后 15 格（腿短，必须几乎水平才够得着）、两臂前后各 13–14 格。"""
    G = 66.0
    P = []
    for push, sup in (('RIGHT', 'LEFT'), ('LEFT', 'RIGHT')):
        for phase in range(3):
            o, h = body(M, lean=20 if phase != 1 else 24, drop=5 if phase != 1 else 6, shift=(1, 0))
            hx, hy = h
            leg(o, sup, (hx + 5, hy + 4), (hx + 3, G))                 # 支撑腿：弯膝、脚在身体前下方
            if phase == 0:      # 起蹬
                leg(o, push, (hx - 4, hy + 5), (hx - 8, G))
                fa, ba = (7, 5), (-7, 6)
            elif phase == 1:    # 满蹬：几乎水平地伸到后外侧
                leg(o, push, (hx - 8, hy + 3), (hx - 15, G - 2))
                fa, ba = (14, 1), (-13, 2)
            else:               # 收腿：膝盖往前抬高
                leg(o, push, (hx + 4, hy + 1), (hx - 1, G - 5))
                fa, ba = (3, 9), (-3, 9)
            arm(o, push, (fa[0] * 0.55, fa[1] * 0.5 + 3), (fa[0], fa[1] + 3))
            arm(o, sup, (ba[0] * 0.55, ba[1] * 0.5 + 3), (ba[0], ba[1] + 3))
            P.append({j: tuple(map(float, o[j])) for j in JOINTS})
    return P


def stride_poses(M, lean, drop, full_back, fa_full, ba_full, rec_knee, sup=(5, 4, 3)):
    """侧面的「蹬 → 收」两条腿各一次，4 个姿势：右满蹬、右收、左满蹬、左收。"""
    G = 66.0
    P = []
    for push, sp in (('RIGHT', 'LEFT'), ('LEFT', 'RIGHT')):
        for phase in (1, 2):
            o, h = body(M, lean=lean + (3 if phase == 1 else 0), drop=drop + (1 if phase == 1 else 0), shift=(1, 0))
            hx, hy = h
            leg(o, sp, (hx + sup[0], hy + sup[1]), (hx + sup[2], G))
            if phase == 1:
                leg(o, push, (hx - full_back * 0.5, hy + 3), (hx - full_back, G - 2))
                fa, ba = fa_full, ba_full
            else:
                leg(o, push, (hx + rec_knee, hy + 1), (hx - 1, G - 5))
                fa, ba = (3, 9), (-3, 9)
            arm(o, push, (fa[0] * 0.55, fa[1] * 0.5 + 3), (fa[0], fa[1] + 3))
            arm(o, sp, (ba[0] * 0.55, ba[1] * 0.5 + 3), (ba[0], ba[1] + 3))
            P.append({j: tuple(map(float, o[j])) for j in JOINTS})
    return P


def skate4(M):
    return stride_poses(M, lean=20, drop=5, full_back=15, fa_full=(14, 1), ba_full=(-13, 2), rec_knee=4)


def sprint4(M):
    """前探：前倾 35°、胯压低 8、蹬得更远、手摆更大。"""
    return stride_poses(M, lean=38, drop=5, full_back=16, fa_full=(15, 0), ba_full=(-14, 1), rec_knee=6, sup=(6, 4, 4))


def dash3(M):
    """冲刺：躯干接近水平（前倾 62°）、胯压低 12，两臂往后收，腿在低位小幅交替（3 个姿势）。"""
    G = 66.0
    P = []
    for back, front, bx in (('LEFT', 'RIGHT', 16), ('LEFT', 'RIGHT', 13), ('RIGHT', 'LEFT', 15)):
        o, h = body(M, lean=62, drop=12, shift=(2, 0))
        hx, hy = h
        leg(o, back, (hx - bx * 0.5, hy + 2), (hx - bx, G - 2))
        leg(o, front, (hx + 6, hy + 2), (hx + 3, G))
        for side in ('RIGHT', 'LEFT'):
            arm(o, side, (-4, 3), (-9, 4))
        P.append({j: tuple(map(float, o[j])) for j in JOINTS})
    return P


def bank2(M, inner):
    """压弯：浅倾、全倾。内侧手伸向地面、外侧手抬起；全倾时头相对两脚往前（弯内）偏 ≥ 8。"""
    outer = 'LEFT' if inner == 'RIGHT' else 'RIGHT'
    G = 66.0
    P = []
    for lean, drop, sh, k in ((14, 3, 2, 0.5), (30, 6, 5, 1.0)):
        o, h = body(M, lean=lean, drop=drop, shift=(sh, 0))
        hx, hy = h
        leg(o, inner, (hx + 4, hy + 4), (hx + 1, G))
        leg(o, outer, (hx - 5, hy + 4), (hx - 9, G))
        si = o[f'{inner} SHOULDER']
        down = (G - 1) - si[1]
        arm(o, inner, (2 * k, down * 0.5 * k + 2 * (1 - k)), (4 * k, down * k + 6 * (1 - k)))
        arm(o, outer, (-3 * k, -5 * k + 3 * (1 - k)), (-6 * k, -11 * k + 6 * (1 - k)))
        P.append({j: tuple(map(float, o[j])) for j in JOINTS})
    return P


def drift_low(M, inner, lean_dir=-1, lean=44):
    """急刹横滑（正面 / 背面的身体）：胯沉 8 到地面附近、两腿东西向大劈开（拖后的脚伸出 22），身体往滑的反方向斜 28°，
    内侧手撑地，外侧手往外甩。（第一版让胯沉 13、比脚还低，AI 画不出来、就没照着画。）"""
    G = 66.0
    outer = 'LEFT' if inner == 'RIGHT' else 'RIGHT'
    o, h = body(M, lean=lean * lean_dir, drop=9, shift=(-2 * lean_dir * -1, 0))
    hx, hy = h
    lead, trail = ('LEFT', 'RIGHT') if M['LEFT HIP'][0] > M['RIGHT HIP'][0] else ('RIGHT', 'LEFT')
    leg(o, lead, (hx + 8, hy + 4), (hx + 15, G))
    leg(o, trail, (hx - 11, hy + 3), (hx - 24, G))
    si = o[f'{inner} SHOULDER']
    arm(o, inner, (-3, ((G - 1) - si[1]) * 0.5), (-6, (G - 1) - si[1]))
    arm(o, outer, (7, -1), (14, -3))
    return [{j: tuple(map(float, o[j])) for j in JOINTS}]


def drift_turn(M):
    """起甩：身体刚拧过去（斜向的身体）、半蹲、两腿前后分开、两臂张开。"""
    G = 66.0
    o, h = body(M, lean=12, drop=6, shift=(1, 0))
    hx, hy = h
    leg(o, 'RIGHT', (hx + 6, hy + 4), (hx + 8, G))
    leg(o, 'LEFT', (hx - 6, hy + 4), (hx - 11, G))
    arm(o, 'RIGHT', (5, 1), (9, 2))
    arm(o, 'LEFT', (-5, 1), (-9, 2))
    return [{j: tuple(map(float, o[j])) for j in JOINTS}]


# 套: (用哪个视角的身体, 姿势) —— 都是给「朝右」用的
POSE_SETS = {
    'skate': ('east', skate4),
    'sprint': ('east', sprint4),
    'dash': ('east', dash3),
    'bank_l': ('north-east', lambda M: bank2(M, 'LEFT')),          # 往自己左手边（画面上方）转：身体先拧向右上
    'bank_r': ('south-east', lambda M: bank2(M, 'RIGHT')),         # 往右手边（画面下方）转：身体先拧向右下
    'drift_l_t': ('north-east', drift_turn),
    'drift_l_low': ('north', lambda M: drift_low(M, 'LEFT')),      # 往左甩：身体横过来、背对镜头
    'drift_r_t': ('south-east', drift_turn),
    'drift_r_low': ('south', lambda M: drift_low(M, 'RIGHT', lean=56)),   # 往右甩：身体横过来、面朝镜头（正面头大，侧倒更多）
}


def gen(kind, direction='east', seed=7301):
    """direction = 给哪个朝向用（现在只做 east）；身体视角在 POSE_SETS 里。"""
    view, fn = POSE_SETS[kind]
    m = mother80(view)
    mk = json.loads((OUT / view / 'mother.json').read_text(encoding='utf-8'))
    M = kp_px(mk)
    poses = fn(M)
    kps = [kp_frac(p) for p in poses]
    while len(kps) < 3:                                    # 接口最少 3 帧：单姿势就重复，取第一张
        kps.append(kps[-1])
    body_ = {'description': DESC, 'action': kind.split('_')[0], 'direction': view, 'view': 'low top-down',
             'first_frame': b64(Image.fromarray(m)), 'first_frame_keypoints': kp_frac(M),
             'keypoints': kps, 'template_id': 'mannequin', 'seed': seed, 'no_background': True}
    r = P.call('POST', '/animate-with-skeleton-v3', body_, timeout=300)
    P.log_usage('/animate-with-skeleton-v3', {'kind': kind, 'view': view, 'frames': len(kps)}, r, f'骑士骨骼姿势 {kind}（{view} 的身体）')
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
    imgs = (j.get('last_response') or {}).get('images') or []
    d = OUT / direction / kind
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob('*.png'):
        f.unlink()
    for i, im in enumerate(imgs[:len(poses)]):
        data = im.get('base64') if isinstance(im, dict) else im
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i:02d}.png')
    (d / 'poses.json').write_text(json.dumps({'view': view, 'poses': poses}, indent=1), encoding='utf-8')
    for i, p in enumerate(poses):
        draw_skel(np.asarray(Image.open(d / f'{i:02d}.png').convert('RGBA')), p, d / f'{i:02d}_skel.png', S=4)
    return {'kind': kind, 'view': view, 'frames': len(poses)}

# ───────────────────────── 本地拼装（不花次数） ─────────────────────────
def load_set(kind, direction='east'):
    import glob
    d = OUT / direction / kind
    return [np.asarray(KM.clean_specks(np.asarray(PAL.snap(Image.open(f).convert('RGBA'), 'base'))))
            for f in sorted(glob.glob(str(d / '[0-9][0-9].png')))]


def to68(f80, view):
    """80 格子 → 68 格子：和这个视角的 skate 母帧同一个锚点（脚底第 50 行、脚中心 x 34）。返回 (图, 裁掉的像素数)。"""
    sh = KM.mother_shift(view)
    feet = KM.feet_row(np.asarray(PAL.snap(KM.base_frame(view), 'base')))
    dx = 2 + sh - (C80 - 64) // 2
    dy = (KM.FOOT - 1 - feet) - (FOOT80 - feet)
    out = np.zeros((KM.CELL, KM.CELL, 4), np.uint8)
    lost = 0
    ys, xs = np.where(f80[..., 3] > 0)
    for y, x in zip(ys, xs):
        y2, x2 = y + dy, x + dx
        if 0 <= y2 < KM.CELL and 0 <= x2 < KM.CELL:
            out[y2, x2] = f80[y, x]
        else:
            lost += 1
    return out, lost


def head_box(f):
    """头（含头发、脸、护目镜）的框：最上面一块到「最宽的头发那行往下 8 行」。"""
    al = f[..., 3] > 0
    ys = np.where(al.any(1))[0]
    top = ys.min()
    L = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    hair = al & (L > 150)
    rows = [y for y in range(top, top + 16) if hair[y].sum() > 0]
    bot = (max(rows) if rows else top + 10) + 3
    xs = np.where(al[top:bot].any(0))[0]
    return int(xs.min()), int(top), int(xs.max()) + 1, int(bot)


def paste_head(dst, src):
    """把 src 的头整块贴到 dst 的头上（在 ±5 格里找最像的位置；先清掉 dst 那块里的头）。"""
    x0, y0, x1, y1 = head_box(src)
    H = src[y0:y1, x0:x1]
    hm = H[..., 3] > 0
    best = None
    for dy in range(-5, 6):
        for dx in range(-5, 6):
            yy0, xx0 = y0 + dy, x0 + dx
            if yy0 < 0 or xx0 < 0 or yy0 + H.shape[0] > dst.shape[0] or xx0 + H.shape[1] > dst.shape[1]:
                continue
            W = dst[yy0:yy0 + H.shape[0], xx0:xx0 + H.shape[1]]
            e = int(((W[..., 3] > 0) != hm).sum()) * 3 + int((W[..., :3] != H[..., :3]).any(-1)[hm].sum())
            if best is None or e < best[0]:
                best = (e, dx, dy)
    _, dx, dy = best
    o = dst.copy()
    yy0, xx0 = y0 + dy, x0 + dx
    # 清掉 dst 那块里「头发 / 脸」颜色的像素（别的部位，比如抬起的手，不清）
    reg = o[yy0:yy0 + H.shape[0], xx0:xx0 + H.shape[1]]
    L = 0.2126 * reg[..., 0] + 0.7152 * reg[..., 1] + 0.0722 * reg[..., 2]
    skin = (reg[..., 0] > 180) & (reg[..., 1] > 120) & (reg[..., 2] > 90) & (reg[..., 0] > reg[..., 2] + 30)
    headish = (reg[..., 3] > 0) & ((L > 150) | skin)
    reg[headish & ~hm] = 0
    reg[hm] = H[hm]
    return o


def hair_streak(f, t, n=3, base=10):
    """冲刺：头发往后（左）拉成一面旗，3 帧波浪（每帧发梢动 2–3 格）。
    每行从「最靠后的那颗头发」往后续（盖过背包也行），中间几行最长；最顶上一行不拉（会变成一根天线）。"""
    o = f.copy()
    al = f[..., 3] > 0
    L = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    sat = f[..., :3].max(-1).astype(int) - f[..., :3].min(-1).astype(int)
    hairpx = al & (L > 170) & (sat < 40)
    x0, y0, x1, y1 = head_box(f)
    rows = [y for y in range(y0 + 1, y1) if hairpx[y].sum() >= 3]
    if len(rows) < 2:
        return o
    mid = (rows[0] + rows[-1]) / 2
    half = max(1, (rows[-1] - rows[0]) / 2)
    edge = f[y0, np.where(al[y0])[0].min()] if al[y0].any() else np.array([30, 21, 23, 255], np.uint8)
    lens = []
    for y in rows:
        taper = 1 - abs(y - mid) / (half + 0.5)
        lens.append(base * max(0.25, taper) + 2.5 * np.sin(2 * np.pi * t / n + 1.1 * (y - rows[0])))
    lens = [int(round(v)) for v in lens]
    for i in range(1, len(lens)):                       # 相邻两行最多差 2 格：收成一个楔形，不留断开的长条
        lens[i] = min(lens[i], lens[i - 1] + 2)
    for i in range(len(lens) - 2, -1, -1):
        lens[i] = min(lens[i], lens[i + 1] + 2)
    for y, ln in zip(rows, lens):
        xh = int(np.where(hairpx[y])[0].min())
        col = f[y, xh]
        for k in range(1, ln + 1):
            x = xh - k
            if x < 0:
                break
            o[y, x] = edge if k == ln else col
        if xh - ln - 1 >= 0 and ln > 0:
            o[y, xh - ln - 1] = 0
    # 上下各补一圈描边，免得头发旗是一条没边的白带
    m2 = (o[..., 3] > 0) & ~al
    for y in range(1, o.shape[0] - 1):
        for x in np.where(m2[y])[0]:
            for yy in (y - 1, y + 1):
                if o[yy, x, 3] == 0:
                    o[yy, x] = edge
    return o


def tremble(f):
    """身体颤 1 格：脚（最底 4 行）不动，上面整体往下沉 1。"""
    al = f[..., 3] > 0
    bot = np.where(al.any(1))[0].max()
    o = np.zeros_like(f)
    o[bot - 3:] = f[bot - 3:]
    up = f[:bot - 3]
    o[1:bot - 2] = np.where(up[..., 3:4] > 0, up, o[1:bot - 2])
    return o


def iou(a, b):
    A = a[..., 3] > 0
    B = b[..., 3] > 0
    return float((A & B).sum() / max(1, (A | B).sum()))


def hw(f):
    ys, xs = np.where(f[..., 3] > 0)
    return int(ys.max() - ys.min() + 1), int(xs.max() - xs.min() + 1)


def build(direction='east'):
    import px_export_showroom as EX
    res, ent, lost_all = {}, [], {}
    stand = np.asarray(Image.open(KM.ART / f'knight_px_skate_{direction}.png').convert('RGBA'))[:, :KM.CELL] \
        if False else KM.place_at(np.asarray(PAL.snap(KM.base_frame('east'), 'base')), 2, KM.FOOT - 1 - KM.feet_row(np.asarray(PAL.snap(KM.base_frame('east'), 'base'))))
    stand = KM.shx(stand, KM.mother_shift('east'))

    def put(name, frames80, view, extra):
        fr, lost = [], 0
        for f in frames80:
            g, l = to68(f, view)
            fr.append(KM.align_feet(g))                    # 每帧最低一行对到第 50 行：不钻地、不浮空
            lost += l
        lost_all[name] = lost
        res[name] = (fr, extra)

    # skate：6 张里按「每步重合度 ≤ 0.75」挑的 4 张（右满蹬、右收、左满蹬、左收），统一贴第 1 张的头
    sk = load_set('skate', direction)
    sk = [sk[i] for i in (1, 2, 4, 5)]
    sk = [sk[0]] + [paste_head(f, sk[0]) for f in sk[1:]]
    put('skate', sk, 'east', {'fps': 8, 'hold': [1, 2, 1, 2], 'loop': True})
    sp = load_set('sprint', direction)
    sp = [sp[0]] + [paste_head(f, sp[0]) for f in sp[1:]]
    put('sprint', sp, 'east', {'fps': 6, 'hold': [1, 2, 1, 2], 'loop': True})      # 一圈 1 秒、蹬 2 下
    da = load_set('dash', direction)
    da = [da[0]] + [paste_head(f, da[0]) for f in da[1:]]
    da = [hair_streak(f, t) for t, f in enumerate(da)]
    put('dash', da, 'east', {'fps': 10, 'loop': True})
    put('bank_l', load_set('bank_l', direction)[:2], 'north-east', {'fps': 14, 'loop': False})
    put('bank_r', load_set('bank_r', direction)[:2], 'south-east', {'fps': 14, 'loop': False})
    for side, low_view, t_view, hm in (('l', 'north', 'north-east', 'sides'), ('r', 'south', 'south-east', 'up')):
        t0 = load_set(f'drift_{side}_t', direction)[0]
        lo = load_set(f'drift_{side}_low', direction)[0]
        g0, _ = to68(t0, t_view)
        gl, _ = to68(lo, low_view)
        g0, gl = KM.align_feet(g0), KM.align_feet(gl)
        loop = [KM.hair_flutter3(gl, 0, hm), tremble(KM.hair_flutter3(gl, 1, hm)), KM.hair_flutter3(gl, 2, hm)]
        res[f'drift_{side}'] = ([g0] + loop, {'fps': 10, 'loop': True, 'loopFrom': 1})
        lost_all[f'drift_{side}'] = 0
    # 量 + 导出
    sh_h, sh_w = hw(stand)
    print(f'站姿（母帧）高 {sh_h} 宽 {sh_w}')
    for name, (fr, extra) in res.items():
        hs = [hw(f) for f in fr]
        ious = [iou(f, stand) for f in fr]
        adj = [iou(fr[i], fr[(i + 1) % len(fr)]) for i in range(len(fr))] if len(fr) > 1 else []
        if name == 'dash':
            core = [38.2, 31.0]                             # 横着的身体，背包朝上；自动找会落空（看图数的 4 颗黄铜）
        elif name == 'drift_r':
            core = None                                     # 压低那几帧是正面的身体，背包在身后
        elif name == 'drift_l':
            core = KM.core_of(fr[1], full=True) or KM.core_of(fr[1], full=True, low=0.85)   # 背面的身体，背包整个露着
        else:
            core = KM.core_any(fr[0], direction)
        extra = dict(extra, core=core)
        nm = f'knight_px_{name}_{KM.us(direction)}'
        Image.fromarray(np.concatenate(fr, axis=1)).save(KM.ART / f'{nm}.png')
        e = {'id': nm, 'type': 'spritesheet', 'path': f'art/characters/px/{nm}.png', 'frameWidth': KM.CELL,
             'frameHeight': KM.CELL, 'frames': len(fr), 'displayHeight': KM.CELL * 2, 'origin': [0.5, 0.75], 'pixelArt': True,
             'status': 'sample', 'note': f'骑士 {name}（{direction}，第三轮：骨骼摆大幅度姿势 + 同一套里头整块贴回）。'}
        e.update(extra)
        ent.append(e)
        print(f'{name:8s} 帧 {len(fr)}  高 {min(h for h, _ in hs)}–{max(h for h, _ in hs)}  宽 {min(w for _, w in hs)}–{max(w for _, w in hs)}  '
              f'和站姿重合 {min(ious):.2f}–{max(ious):.2f}  相邻重合 {(", ".join(f"{a:.2f}" for a in adj))}  '
              f'裁掉 {lost_all[name]} 像素  core {core}')
    EX.upsert(ent)
    return res


# ───────────────────────── 8 向（2026-11-25 铺开）：身体坐标摆姿势 ─────────────────────────
# 朝右那版是在画面平面里转关节；换到朝下 / 右上就不对了（朝下时「前倾」是往镜头压）。
# 这里所有偏移都用地面向量（x 东、z 南）+ 高度，投到画面：dx = gx，dy = gz × ZS − 高度。
DIRS8 = KM.DIRS8                       # 顺时针：东、东南、南、西南、西、西北、北、东北
R2 = 0.7071
GV = {'east': (1, 0), 'south-east': (R2, R2), 'south': (0, 1), 'south-west': (-R2, R2), 'west': (-1, 0),
      'north-west': (-R2, -R2), 'north': (0, -1), 'north-east': (R2, -R2)}
ZS = 0.5                               # 地面纵深压成一半
UPPER = ['NOSE', 'NECK', 'RIGHT SHOULDER', 'LEFT SHOULDER', 'RIGHT EYE', 'LEFT EYE', 'RIGHT EAR', 'LEFT EAR']


def turn(d, k):
    """k > 0：往角色右手边转 k × 45°。"""
    return DIRS8[(DIRS8.index(d) + k) % 8]


def gvec(d):
    return np.array(GV[d], float)


def left_g(d):
    g = GV[d]
    return np.array([g[1], -g[0]])


def scr(g, up=0.0):
    return np.array([g[0], g[1] * ZS - up])


def match_angle(deg, g):
    """往镜头（南）倾在画面上是「整个人往下缩」，比侧面倾缩得多；往北倾反过来缩得少。
    往南（朝镜头）倾：按「头往下沉多少」和侧面（朝右那版）一样来换角度：1 − cos θ' + ZS·gz·sin θ' = 1 − cos θ，θ' 限在 [5, θ+12]。"""
    if deg <= 0:
        return deg
    gz = float(np.asarray(g, float)[1])
    if abs(gz) < 0.05:
        return deg
    if gz < 0:                                     # 往北（背离镜头）倾：画面上头几乎不往下沉，只按倾角大小多倾一点（62° → 74°）
        return float(deg + 12 * min(1.0, deg / 62) * min(1.0, -gz / R2))
    target = 1 - np.cos(np.deg2rad(deg))
    cand = np.arange(5.0, deg + 12.01, 0.5)
    r = np.deg2rad(cand)
    err = np.abs(1 - np.cos(r) + ZS * gz * np.sin(r) - target)
    return float(cand[int(np.argmin(err))])


def sgn(side):
    return 1 if side == 'LEFT' else -1


def other(side):
    return 'LEFT' if side == 'RIGHT' else 'RIGHT'


class Rig:
    """一个视角的母骨架。body() 摆上半身，leg()/arm() 摆四肢，pose() 取结果。"""

    def __init__(self, M, view):
        self.M = {j: np.array(v, float) for j, v in M.items()}
        self.view = view
        self.f = gvec(view)
        self.l = left_g(view)
        self.hip0 = (self.M['LEFT HIP'] + self.M['RIGHT HIP']) / 2
        self.G = max(self.M['LEFT LEG'][1], self.M['RIGHT LEG'][1])      # 脚踝那一行（前后站的取靠前那只）
        self.H = self.G - self.hip0[1]

    def side(self, side, k):
        """身体左 / 右手边 k 格（地面向量）。"""
        return sgn(side) * k * self.l

    def body(self, lean_g=None, lean=0.0, tilt_g=None, tilt=0.0, drop=0.0, shift_g=(0.0, 0.0), match_tilt=True):
        """上半身绕胯往 lean_g 方向倾 lean 度、再往 tilt_g 方向歪 tilt 度；胯下沉 drop、整个人挪 shift_g。"""
        h = np.zeros(2)
        self.angles = []
        if lean_g is not None:
            lean = match_angle(lean, lean_g)
            h += np.sin(np.deg2rad(lean)) * np.asarray(lean_g, float)
        if tilt_g is not None:
            tilt = match_angle(tilt, tilt_g) if match_tilt else tilt
            h += np.sin(np.deg2rad(tilt)) * np.asarray(tilt_g, float)
        self.angles = [round(lean), round(tilt)]
        n = float(np.linalg.norm(h))
        if n > 0.97:
            h *= 0.97 / n
        v = float(np.sqrt(1 - (h ** 2).sum()))
        sh = scr(np.asarray(shift_g, float))
        self.root = np.array([self.hip0[0], self.G]) + sh          # 胯正下方那点地面
        self.hip = self.hip0 + sh + np.array([0.0, drop])
        o = {}
        for j in UPPER:
            off = self.M[j] - self.hip0
            U = -off[1]
            o[j] = self.hip + np.array([off[0] + U * h[0], -U * v + U * h[1] * ZS])
        for s_ in ('LEFT', 'RIGHT'):
            o[f'{s_} HIP'] = self.hip + (self.M[f'{s_} HIP'] - self.hip0)
        self.o = o
        return o

    def leg(self, side, ankle_g, lift=0.0, bend=2.5, kup=1.0):
        """ankle_g：脚踝离「胯正下方那点地面」的地面向量；膝盖 = 胯和脚踝的中点往身体前方弯 bend、往上 kup。"""
        a = self.root + scr(np.asarray(ankle_g, float)) - np.array([0.0, lift])
        hp = self.o[f'{side} HIP']
        self.o[f'{side} KNEE'] = (hp + a) / 2 + scr(bend * self.f) - np.array([0.0, kup])
        self.o[f'{side} LEG'] = a

    def arm(self, side, hand_g, down):
        """手 = 肩 + 地面向量 hand_g，再往下 down（负 = 往上）。"""
        sh = self.o[f'{side} SHOULDER']
        self.hand_at(side, sh + scr(np.asarray(hand_g, float)) + np.array([0.0, down]))

    def hand_at(self, side, hnd):
        sh = self.o[f'{side} SHOULDER']
        d = np.asarray(hnd, float) - sh
        self.o[f'{side} ELBOW'] = sh + np.array([0.55 * d[0], 0.5 * d[1] + 1.5])
        self.o[f'{side} ARM'] = np.asarray(hnd, float)

    def ground_under(self, side, g=(0.0, 0.0)):
        """这一侧肩膀正下方的地面，再挪地面向量 g。"""
        return np.array([self.o[f'{side} SHOULDER'][0], self.G - 1.0]) + scr(np.asarray(g, float))

    def pose(self):
        return {j: tuple(map(float, self.o[j])) for j in JOINTS}


def stride8(R, d, lean, drop, back, out, fa, ba, rec, sup=3, sway=3, tilt=10):
    """蹬 → 收，两条腿各一次：右满蹬、右收、左满蹬、左收。
    速滑：胯和上身压到滑行那只脚上（sway 格、往那边歪 tilt 度），蹬地脚往侧后方蹬出去；前摆的手横过身前，后摆的手往外。"""
    f = gvec(d)
    P_ = []
    for push, sp in (('RIGHT', 'LEFT'), ('LEFT', 'RIGHT')):
        for phase in (1, 2):
            k = 1.0 if phase == 1 else 0.6
            gs = R.side(sp, 1)
            R.body(lean_g=f, lean=lean + (3 if phase == 1 else 0), tilt_g=gs, tilt=tilt * k,
                   drop=drop + (1 if phase == 1 else 0), shift_g=f + sway * k * gs)
            R.leg(sp, sup * f + R.side(sp, 3 - sway * k), bend=3, kup=1)
            if phase == 1:
                R.leg(push, -back * f + R.side(push, 3 + out + sway), lift=2, bend=0, kup=1.5)
                R.arm(push, fa * f + R.side(push, -5), down=4)
                R.arm(sp, ba * f + R.side(sp, 6), down=4)
            else:
                R.leg(push, -1 * f + R.side(push, 4 + sway * k), lift=5, bend=rec, kup=1.5)
                R.arm(push, 3 * f + R.side(push, 2), down=12)
                R.arm(sp, -3 * f + R.side(sp, 2), down=12)
            P_.append(R.pose())
    return P_


def dash8(R, d):
    """冲刺：躯干前倾 62°（正面 / 背面由 match_angle 换算）、胯压低，两臂往后外侧收；
    两条腿轮流往侧后方蹬（左蹬、右蹬、两脚收在身下滑），3 个姿势一圈。"""
    f = gvec(d)
    side_view = abs(R.f[0])
    drop = 12 * side_view + min(12.0, R.H - 2.5) * (1 - side_view)
    P_ = []
    for push in ('LEFT', 'RIGHT', None):
        if push:
            sp = other(push)
            gs = R.side(sp, 1)
            R.body(lean_g=f, lean=62, tilt_g=gs, tilt=8, drop=drop, shift_g=2 * f + 2 * gs)
            R.leg(push, -13 * f + R.side(push, 3 + 8 + 2), lift=2, bend=0, kup=2)
            R.leg(sp, 3 * f + R.side(sp, 2), bend=4.5, kup=3)
        else:
            R.body(lean_g=f, lean=62, drop=drop, shift_g=2 * f)
            for s_ in ('LEFT', 'RIGHT'):
                R.leg(s_, -4 * f + R.side(s_, 4), lift=1, bend=4.5, kup=3)
        for s_ in ('RIGHT', 'LEFT'):
            R.arm(s_, -9 * f + R.side(s_, 5), down=3)
        P_.append(R.pose())
    return P_


def bank8(R, d, inner):
    """压弯：浅倾、全倾。往前倾 + 往弯内歪；胯往弯内挪、两脚留在外面；内侧手伸向地面、外侧手抬起。"""
    f = gvec(d)
    gi = left_g(d) if inner == 'LEFT' else -left_g(d)
    outer = other(inner)
    P_ = []
    cancel = bank_cancel(d, inner)                  # 往前倾和往弯内歪在画面上左右相反：会抵消成「人变高」
    for lean, tilt, drop, sh, k in ((14, 15, 3, 2, 0.5), (30, 28, 6, 5, 1.0)):
        if cancel:
            lean, tilt = 0, tilt + 4
        R.body(lean_g=f, lean=lean, tilt_g=gi, tilt=tilt, drop=drop, shift_g=sh * ((0.0 if cancel else 0.5) * f + 0.5 * gi),
               match_tilt=not cancel)
        R.leg(inner, 1 * f + 1 * gi, bend=2.5, kup=1)
        R.leg(outer, -9 * f - 6 * gi, bend=0.5, kup=1)
        sh_i = R.o[f'{inner} SHOULDER']
        tgt = R.ground_under(inner, 4 * f + 5 * gi)
        rest = sh_i + np.array([0.0, 7.0])
        R.hand_at(inner, rest + k * (tgt - rest))
        R.arm(outer, k * (-6 * f - 4 * gi), down=-11 * k + 3 * (1 - k))
        P_.append(R.pose())
    return P_


def drift_low8(R, d, tilt=44, drop=None, lead_d=None, trail_d=None, squat=None):
    """急刹横滑：身体横过来（R 的身体朝向和滑行方向 d 垂直），胯沉到地面附近，两脚沿滑行方向劈开，
    上身往来的方向（上游）歪，上游那侧的手撑地，下游那侧的手往前甩。
    滑行方向越接近上下（朝上 / 朝下），劈腿在画面上是上下拉长、往上游歪也看不出，就改成侧身深蹲：
    两脚分得小一点，膝盖往身前弯、上身往身前压 squat 度。"""
    f = gvec(d)
    sv = abs(f[0])                                                   # 1 = 左右滑，0 = 上下滑
    lead_d = 8 + 7 * sv if lead_d is None else lead_d
    trail_d = 12 + 12 * sv if trail_d is None else trail_d
    squat = 40 * (1 - sv) if squat is None else squat
    drop = (9 * sv + (R.H - 1.5) * (1 - sv)) if drop is None else drop
    lead = 'LEFT' if float(np.dot(R.l, f)) > 0 else 'RIGHT'          # 胯在下游那侧的腿
    trail = other(lead)
    R.body(lean_g=R.f, lean=squat, tilt_g=-f, tilt=tilt, drop=drop, shift_g=-2 * f - 2 * (1 - sv) * R.f)
    kb = 2 + 5 * (1 - sv)
    R.leg(lead, lead_d * f, bend=kb * (1 - sv), kup=1)
    R.leg(trail, -trail_d * f, bend=kb * (1 - sv), kup=2)
    R.hand_at(trail, R.ground_under(trail, -6 * f + 3 * (1 - sv) * R.f))   # 上游那侧的手撑地
    R.arm(lead, 14 * f + 4 * (1 - sv) * R.f, down=-3)                       # 下游那侧的手往前甩
    return [R.pose()]


def drift_turn8(R, d, lead):
    """起甩：身体刚拧过 45°、半蹲、两脚沿滑行方向前后分开（弯内那只在前）、两臂前后张开。"""
    f = gvec(d)
    trail = other(lead)
    R.body(lean_g=f, lean=12, drop=6, shift_g=f)
    R.leg(lead, 8 * f + R.side(lead, 3), bend=2, kup=1)
    R.leg(trail, -11 * f + R.side(trail, 3), bend=0, kup=1)
    R.arm(lead, 9 * f, down=2)
    R.arm(trail, -9 * f, down=2)
    return [R.pose()]


def bank_cancel(d, inner):
    """往前倾和往弯内歪在画面上左右相反（东南往右压、东北往左压……）：先拧 45° 的身体是纯正面 / 纯背面，AI 不肯侧歪，
    这时用这个朝向本身的身体、只往弯内歪（不按「头往下沉多少」减角度）。"""
    f = gvec(d)
    gi = left_g(d) if inner == 'LEFT' else -left_g(d)
    return f[0] * gi[0] < -0.1


def sets8(d):
    """朝向 d 的 7 套要出的图：kind -> (身体视角, 姿势函数)。"""
    return {
        'skate': (d, lambda R: stride8(R, d, lean=20, drop=5, back=10, out=9, fa=12, ba=-11, rec=4, sway=3, tilt=10)),
        'sprint': (d, lambda R: stride8(R, d, lean=38, drop=5, back=11, out=11, fa=14, ba=-13, rec=6, sup=4, sway=4, tilt=14)),
        'dash': (d, lambda R: dash8(R, d)),
        'bank_l': (d if bank_cancel(d, 'LEFT') else turn(d, -1), lambda R: bank8(R, d, 'LEFT')),
        'bank_r': (d if bank_cancel(d, 'RIGHT') else turn(d, 1), lambda R: bank8(R, d, 'RIGHT')),
        'drift_l_t': (turn(d, -1), lambda R: drift_turn8(R, d, 'LEFT')),
        'drift_l_low': (turn(d, -2), lambda R: drift_low8(R, d, tilt=56 if turn(d, -2) in ('south', 'north') else 44)),
        'drift_r_t': (turn(d, 1), lambda R: drift_turn8(R, d, 'RIGHT')),
        'drift_r_low': (turn(d, 2), lambda R: drift_low8(R, d, tilt=56 if turn(d, 2) in ('south', 'north') else 44)),
    }


def rig_of(view):
    return Rig(kp_px(json.loads((OUT / view / 'mother.json').read_text(encoding='utf-8'))), view)


def poses8(kind, d, override=None):
    view, fn = (override or sets8(d))[kind]
    R = rig_of(view)
    return view, R, fn(R)


def preview8(d, kinds=None, out=None):
    """不花次数：把每套要交给 AI 的骨架画在母帧上，拼一张总览。"""
    S = 4
    kinds = kinds or list(sets8(d))
    tiles = []
    for k in kinds:
        view, R, poses = poses8(k, d)
        m = mother80(view)
        for i, p in enumerate(poses):
            tmp = OUT / '_preview.png'
            draw_skel(m, p, tmp, S=S)
            im = Image.open(tmp).convert('RGB')
            ImageDraw.Draw(im).text((3, 3), f'{k} {i} ({view}) lean/tilt {R.angles}', fill=(255, 255, 0))
            tiles.append(im)
    cols = 5
    W, H = tiles[0].size
    sheet = Image.new('RGB', (cols * (W + 4), ((len(tiles) + cols - 1) // cols) * (H + 4)), (40, 40, 48))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * (W + 4), (i // cols) * (H + 4)))
    out = out or (P.ROOT / 'review' / '美术样张' / '量产' / f'骑士_骨架_{d}.png')
    sheet.save(out)
    return out


def gen8(kind, d, seed=7301, override=None):
    """朝向 d 的一套（kind）：按 sets8 的身体视角和姿势出图，存 OUT/<d>/<kind>/。"""
    view, R, poses = poses8(kind, d, override)
    m = mother80(view)
    kps = [kp_frac(p) for p in poses]
    while len(kps) < 3:
        kps.append(kps[-1])
    body_ = {'description': DESC, 'action': kind.split('_')[0], 'direction': view, 'view': 'low top-down',
             'first_frame': b64(Image.fromarray(m)), 'first_frame_keypoints': kp_frac(R.M),
             'keypoints': kps, 'template_id': 'mannequin', 'seed': seed, 'no_background': True}
    r = P.call('POST', '/animate-with-skeleton-v3', body_, timeout=300)
    P.log_usage('/animate-with-skeleton-v3', {'kind': kind, 'facing': d, 'view': view, 'frames': len(kps)}, r,
                f'骑士骨骼姿势 {kind}（朝 {d}，{view} 的身体）')
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
    imgs = (j.get('last_response') or {}).get('images') or []
    dd = OUT / d / kind
    dd.mkdir(parents=True, exist_ok=True)
    for f_ in dd.glob('*.png'):
        f_.unlink()
    for i, im in enumerate(imgs[:len(poses)]):
        data = im.get('base64') if isinstance(im, dict) else im
        Image.open(io.BytesIO(base64.b64decode(data))).save(dd / f'{i:02d}.png')
    (dd / 'poses.json').write_text(json.dumps({'view': view, 'facing': d, 'G': R.G, 'poses': poses}, indent=1), encoding='utf-8')
    for i, p in enumerate(poses):
        draw_skel(np.asarray(Image.open(dd / f'{i:02d}.png').convert('RGBA')), p, dd / f'{i:02d}_skel.png', S=4)
    return {'kind': kind, 'facing': d, 'view': view, 'frames': len(poses)}



# ───────────────────────── 8 向拼装（不花次数） ─────────────────────────
def mshift(view):
    """这个视角的母帧放进 68 格子后，脚中心挪到 x 34 要挪几格（不靠 skate2 动画，8 个视角都能算）。"""
    m = np.asarray(PAL.snap(KM.base_frame(view), 'base'))
    pl = KM.place_at(m, 2, KM.FOOT - 1 - KM.feet_row(m))
    al = pl[..., 3] > 0
    bot = np.where(al.any(1))[0].max()
    fx = np.where(al[bot - 2:bot + 1].any(0))[0].mean()
    return int(round(KM.CELL / 2 - 0.5 - fx))


def stand_of(view):
    m = np.asarray(PAL.snap(KM.base_frame(view), 'base'))
    return KM.shx(KM.place_at(m, 2, KM.FOOT - 1 - KM.feet_row(m)), mshift(view))


def to68v(f80, view):
    """80 格子 → 68 格子（只平移）：母帧脚底第 70 行 → 第 50 行，脚中心 → x 34。返回 (图, 裁掉的像素数)。"""
    dx = 2 + mshift(view) - (C80 - 64) // 2
    dy = (KM.FOOT - 1) - FOOT80
    out = np.zeros((KM.CELL, KM.CELL, 4), np.uint8)
    lost = 0
    ys, xs = np.where(f80[..., 3] > 0)
    for y, x in zip(ys, xs):
        y2, x2 = y + dy, x + dx
        if 0 <= y2 < KM.CELL and 0 <= x2 < KM.CELL:
            out[y2, x2] = f80[y, x]
        else:
            lost += 1
    return out, lost


def align_bottom(f, row):
    """整帧上下挪，最低一行落在 row。"""
    al = f[..., 3] > 0
    bot = np.where(al.any(1))[0].max()
    d = int(row) - bot
    o = np.zeros_like(f)
    if d >= 0:
        o[d:] = f[:KM.CELL - d]
    else:
        o[:d] = f[-d:]
    return o


def expected_bottom(pose, G):
    """脚底该落在哪一行：最靠前（画面最低）的脚踝比母帧低几格，脚底就比第 50 行低几格（往镜头伸的脚在画面上更低，身体不跟着跳）。"""
    a = max(pose['LEFT LEG'][1], pose['RIGHT LEG'][1])
    off = a - G
    if off < 4:                                    # 小于 4 格当噪声：脚底线和站姿一样在第 50 行，换套 / 循环里不颠
        return KM.FOOT - 1
    return int(np.clip(round(KM.FOOT - 1 + off), KM.FOOT - 1, KM.FOOT + 6))


def flip_mode(fn, f, *a):
    return fn(f[:, ::-1].copy(), *a)[:, ::-1].copy()


def hair3(f, phase, view):
    """发梢 3 帧一圈；方向按身体视角（头发甩在脑后）。"""
    if view in ('east', 'south-east', 'north-east'):
        return KM.hair_flutter3(f, phase, 'left')
    if view in ('west', 'south-west', 'north-west'):
        return flip_mode(KM.hair_flutter3, f, phase, 'left')
    return KM.hair_flutter3(f, phase, 'up' if view == 'south' else 'sides')


_CAL = {}


def backpack_cal(view):
    """母帧里黄铜板相对脖子的位置：沿「脖子 → 胯」走 a 那么远，再横挪 kx 格（按母帧量的，朝南的母帧看不到背包，借东南 / 西南的平均）。"""
    if view not in _CAL:
        m = mother80(view)
        R = rig_of(view)
        full = view in ('north', 'north-east', 'north-west')
        if view in ('west', 'south-west', 'north-west'):
            c = KM.core_of(m[:, ::-1].copy(), full)
            c = None if c is None else [C80 - 1 - c[0], c[1]]
        else:
            c = KM.core_of(m, full)
        nk, hc = R.M['NECK'], R.hip0
        if c is None:
            _CAL[view] = (0.3, 0.0)
        else:
            a_ = (c[1] - nk[1]) / (hc[1] - nk[1])
            _CAL[view] = (float(a_), float(c[0] - nk[0] - a_ * (hc[0] - nk[0])))
    return _CAL[view]


def backpack_guess(pose, view, dx, dy):
    """按骨架估背包中心（68 格子坐标）：母帧里量的「脖子 → 胯」比例 + 横向偏移，跟着这一帧的躯干走。"""
    a_, kx = backpack_cal(view)
    nk = np.array(pose['NECK'], float)
    hc = (np.array(pose['LEFT HIP'], float) + np.array(pose['RIGHT HIP'], float)) / 2
    g = nk + a_ * (hc - nk) + np.array([kx, 0.0])
    return np.array([g[0] + dx, g[1] + dy])


def core_view(f, view, guess=None, force=False):
    """背包黄铜板的中心（像素序号的平均）。只在骨架估的背包位置 7 格以内找黄铜（脸上的阴影色、腰带扣、剑柄都和黄铜同色），
    找最大一团；背包朝外的身体（东、东北、北、西北、西）找不到就用估的位置；正面（南）背包在身后 → None；
    东南 / 西南背包从身后露一角，找得到才算。"""
    if view == 'south' and not force:
        return None
    import cv2
    m = np.zeros(f.shape[:2], bool)
    for c in KM.BRASS:
        m |= (f[..., :3] == c).all(-1) & (f[..., 3] > 0)
    x0, y0, x1, y1, _ = head_box2(f)
    m[y0:y1, x0:x1] = False
    if guess is not None:
        yy, xx = np.mgrid[:f.shape[0], :f.shape[1]]
        m &= ((xx - guess[0]) ** 2 + (yy - guess[1]) ** 2 <= 30) & (yy <= guess[1] + 2)   # 背包板在估计点附近、不在它下面（下面是腰带扣、剑柄）
    grown = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(grown, connectivity=8)
    cnt = [int((m & (lab == i)).sum()) for i in range(n)]
    if n >= 2 and max(cnt[1:]) >= 3:
        i = 1 + int(np.argmax(cnt[1:]))
        yy, xx = np.where(m & (lab == i))
        return [round(float(xx.mean()), 1), round(float(yy.mean()), 1)]
    if guess is not None and view != 'south':                     # 东南 / 西南的母帧里背包板也露在身侧，按估的位置给
        return [round(float(guess[0]), 1), round(float(guess[1]), 1)]
    return None


def load_poses(kind, d):
    j = json.loads((OUT / d / kind / 'poses.json').read_text(encoding='utf-8'))
    if isinstance(j, list):                       # 最早那版只存了姿势
        return sets8(d)[kind][0], j
    return j['view'], j['poses']


def place8(kind, d, head=False, head_range=5, pick=None):
    """一套的每张：锁色板、去碎点、（可选）贴第 0 张的头、放进 68 格子、脚底落到该落的行。"""
    view, poses = load_poses(kind, d)
    G = rig_of(view).G
    fr80 = load_set(kind, d)[:len(poses)]
    if pick:
        fr80, poses = [fr80[i] for i in pick], [poses[i] for i in pick]
    if head:
        fr80 = [fr80[0]] + [paste_head_r(f, fr80[0]) for f in fr80[1:]]
    out, lost = [], 0
    place8.last = []
    for f, p in zip(fr80, poses):
        g, l = to68v(f, view)
        b0 = int(np.where(g[..., 3].any(1))[0].max())
        eb = expected_bottom(p, G)
        out.append(align_bottom(g, eb))
        place8.last.append((p, 2 + mshift(view) - (C80 - 64) // 2, (KM.FOOT - 1) - FOOT80 + (eb - b0)))
        lost += l
    return out, view, lost


def head_box2(f):
    """头的框：最上面一行到「最低一行头发」再往下 3 行；左右只按头发的范围外扩 2 格（举到头边的手不算头）。
    返回 (x0, y0, x1, y1, 头发最低一行)。"""
    al = f[..., 3] > 0
    ys = np.where(al.any(1))[0]
    top = int(ys.min())
    L = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    hair = al & (L > 150)
    rows = [y for y in range(top, min(top + 16, f.shape[0])) if hair[y].any()]
    hb = max(rows) if rows else top + 10
    xs = np.where(hair[top:hb + 1].any(0))[0] if rows else np.where(al[top:hb + 1].any(0))[0]
    x0, x1 = max(0, int(xs.min()) - 2), min(f.shape[1], int(xs.max()) + 3)
    return x0, top, x1, min(f.shape[0], hb + 4), hb


def paste_head_r(dst, src, r=3):
    """把 src 的头整块贴到 dst 自己的头那里：在 dst 头的位置 ±r 格里找最像的落点；
    先把 dst 原来的头清掉（头发那几行整块清、下面 3 行只清头发 / 皮肤色），再贴，免得留下旧头的描边。"""
    sx0, sy0, sx1, sy1, _ = head_box2(src)
    H = src[sy0:sy1, sx0:sx1]
    hm = H[..., 3] > 0
    dx0, dy0, dx1, dy1, dhb = head_box2(dst)
    cx = (dx0 + dx1) / 2 - (sx0 + sx1) / 2
    base = (int(round(cx)), dy0 - sy0)
    best = None
    for dy in range(base[1] - r, base[1] + r + 1):
        for dx in range(base[0] - r, base[0] + r + 1):
            yy0, xx0 = sy0 + dy, sx0 + dx
            if yy0 < 0 or xx0 < 0 or yy0 + H.shape[0] > dst.shape[0] or xx0 + H.shape[1] > dst.shape[1]:
                continue
            W = dst[yy0:yy0 + H.shape[0], xx0:xx0 + H.shape[1]]
            e = int(((W[..., 3] > 0) != hm).sum()) * 3 + int((W[..., :3] != H[..., :3]).any(-1)[hm].sum())
            if best is None or e < best[0]:
                best = (e, dx, dy)
    _, dx, dy = best
    o = dst.copy()
    o[dy0:dhb + 1, dx0:dx1] = 0                                     # 旧头：头发那几行整块清
    reg = o[dhb + 1:dy1, dx0:dx1]
    L = 0.2126 * reg[..., 0] + 0.7152 * reg[..., 1] + 0.0722 * reg[..., 2]
    skin = (reg[..., 0] > 180) & (reg[..., 1] > 120) & (reg[..., 2] > 90) & (reg[..., 0] > reg[..., 2] + 30)
    reg[(reg[..., 3] > 0) & ((L > 150) | skin)] = 0
    yy0, xx0 = sy0 + dy, sx0 + dx
    tgt = o[yy0:yy0 + H.shape[0], xx0:xx0 + H.shape[1]]
    tgt[hm] = H[hm]
    # 清掉后旧头留下的、不和身体连着的碎描边
    return np.asarray(KM.clean_specks(o))


# ───────────────────────── 腿上的残影（AI 画的运动模糊）清理：2026-11-25 主线要求，不花次数 ─────────────────────────
OUTLINE = np.array([0x1e, 0x15, 0x17, 255], np.uint8)
DARK = {(0x1e, 0x15, 0x17), (0x33, 0x23, 0x1f)}


def peel_legs(f, top_frac=0.45, iters=2):
    """腿上的残影：外缘（挨着透明）不是描边色、也不是浅色高光（轮子、头发，亮度 > 150）的像素——
    外面已经有描边挨着它 → 是挂在描边外面的残影，删；没有描边挨着 → 描边断了，改成描边色补上。做 iters 层。
    另外：腿部区域里整团没有描边、挨着透明的灰色小坨（≤ 14 格）整团删。"""
    import cv2
    o = f.copy()
    ys = np.where(o[..., 3].any(1))[0]
    y0 = int(ys.min() + (ys.max() - ys.min()) * top_frac)
    H, W = o.shape[:2]
    for _ in range(iters):
        al = o[..., 3] > 0
        P = np.pad(al, 1)
        nbt = (~P[0:H, 1:W + 1]) | (~P[2:H + 2, 1:W + 1]) | (~P[1:H + 1, 0:W]) | (~P[1:H + 1, 2:W + 2])
        rgb = o[..., :3].astype(int)
        L = rgb.mean(-1)
        dark = np.zeros((H, W), bool)
        for c in DARK:
            dark |= (o[..., :3] == c).all(-1) & al
        cand = al & nbt & ~dark & (L <= 150)
        cand[:y0] = False
        if not cand.any():
            break
        D = np.pad(dark, 1)
        has_dark = D[0:H, 1:W + 1] | D[2:H + 2, 1:W + 1] | D[1:H + 1, 0:W] | D[1:H + 1, 2:W + 2]
        o[cand & has_dark] = 0
        o[cand & ~has_dark] = OUTLINE
    # 没描边的灰色小坨
    al = o[..., 3] > 0
    rgb = o[..., :3].astype(int)
    sat = rgb.max(-1) - rgb.min(-1)
    grey = al & (sat < 28) & (rgb.mean(-1) > 70)
    grey[:y0] = False
    n, lab, st, _ = cv2.connectedComponentsWithStats(grey.astype(np.uint8), connectivity=8)
    P = np.pad(~al, 1)
    nbt = P[0:H, 1:W + 1] | P[2:H + 2, 1:W + 1] | P[1:H + 1, 0:W] | P[1:H + 1, 2:W + 2]
    for i in range(1, n):
        comp = lab == i
        if st[i, 4] <= 14 and (comp & nbt).sum() >= 0.5 * st[i, 4]:
            o[comp] = 0
    o = np.asarray(KM.clean_specks(o)).copy()                 # 剥完剩下、不和身体连着的碎块
    # 只靠斜角挂在身体上的小块（≤ 14 格，残影外圈被补成描边后会变成这样一个小圈）
    al = (o[..., 3] > 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(al, connectivity=4)
    if n > 2:
        main = 1 + int(np.argmax(st[1:, 4]))
        for i in range(1, n):
            if i != main and st[i, 4] <= 14 and st[i, 1] >= y0:
                o[lab == i] = 0
    return o

CLEAN_LEGS = {(k, d) for k in ('skate', 'sprint') for d in ('south', 'south-east', 'north')}


NOTE8 = {
    'skate': '骑士直行滑行（{d}）：4 个关键姿势（右满蹬、右收、左满蹬、左收），停 1/2/1/2 拍。',
    'sprint': '骑士 3 档前探滑（{d}）：4 个关键姿势（右满蹬、右收、左满蹬、左收），停 1/2/1/2 拍，一圈 1 秒蹬 2 下。',
    'dash': '骑士 4–5 档冲刺（{d}）：上身压低前倾，腿在低位交替，3 帧一圈。',
    'bank_l': '骑士缓转往自己左手边压弯（{d}）：第 0 帧浅倾、第 1 帧全倾，不循环（停在第 1 帧；松手退回第 0 帧）。',
    'bank_r': '骑士缓转往自己右手边压弯（{d}）：第 0 帧浅倾、第 1 帧全倾，不循环（停在第 1 帧；松手退回第 0 帧）。',
    'drift_l': '骑士急转往自己左手边甩尾（{d}）：第 0 帧起甩（只播一次），1–3 帧压低横滑循环（loopFrom 1，发梢飘、中间一帧身体颤 1 格）。',
    'drift_r': '骑士急转往自己右手边甩尾（{d}）：第 0 帧起甩（只播一次），1–3 帧压低横滑循环（loopFrom 1，发梢飘、中间一帧身体颤 1 格）。',
}
SKATE_PICK = {'east': (1, 2, 4, 5)}      # 朝右那套出了 6 张，按「相邻重合 ≤ 0.75」挑的 4 张
CORE_FORCE = {('dash', 'east'): [38.2, 31.0]}   # (套, 朝向) -> [x, y]：自动找不到 / 找错时看图手填（朝右 dash 横着、背包朝上，看图数的 4 颗黄铜）
CORE_HIDE = {('dash', 'south')}   # (套, 朝向)：看图确认背包真被挡住（朝下 dash 自动找落在护目镜带子上：脸上的阴影色和黄铜同色）


def build8(d, export=True):
    """朝向 d（东南 / 南 / 东北 / 北）的 7 套：拼、量、导出。返回 {套: (帧, 额外字段, 身体视角)}。"""
    import px_export_showroom as EX
    res, lost_all = {}, {}
    guess = {}

    def gs(name, i):
        p, dx_, dy_ = place8.last[i]
        guess[name] = backpack_guess(p, v, dx_, dy_)

    sk, v, l1 = place8('skate', d, head=True, pick=SKATE_PICK.get(d))
    gs('skate', 0)
    if ('skate', d) in CLEAN_LEGS:
        sk = [peel_legs(f) for f in sk]
    res['skate'] = (sk, {'fps': 8, 'hold': [1, 2, 1, 2], 'loop': True}, v)
    sp, v, l2 = place8('sprint', d, head=True)
    gs('sprint', 0)
    if ('sprint', d) in CLEAN_LEGS:
        sp = [peel_legs(f) for f in sp]
    res['sprint'] = (sp, {'fps': 6, 'hold': [1, 2, 1, 2], 'loop': True}, v)
    da, v, l3 = place8('dash', d, head=True)
    gs('dash', 0)
    if v in ('east', 'south-east', 'north-east'):
        da = [hair_streak(f, t) for t, f in enumerate(da)]
    else:
        da = [hair3(f, t, v) for t, f in enumerate(da)]
    res['dash'] = (da, {'fps': 10, 'loop': True}, v)
    for k in ('bank_l', 'bank_r'):
        fr, v, _ = place8(k, d, head=True, head_range=9)
        gs(k, 1)
        res[k] = (fr[:2], {'fps': 14, 'loop': False}, v)
    for side in ('l', 'r'):
        t0, vt, _ = place8(f'drift_{side}_t', d)
        lo, vl, _ = place8(f'drift_{side}_low', d)
        v = vl
        gs(f'drift_{side}', 0)
        g0, gl = t0[0], lo[0]
        loop = [hair3(gl, 0, vl), tremble(hair3(gl, 1, vl)), hair3(gl, 2, vl)]
        res[f'drift_{side}'] = ([g0] + loop, {'fps': 10, 'loop': True, 'loopFrom': 1}, vl)
    stand = stand_of(d)
    sh_h, sh_w = hw(stand)
    print(f'== {d}  站姿高 {sh_h} 宽 {sh_w}（指标：冲刺 / 甩尾高 ≤ {0.75 * sh_h:.0f}；和站姿重合 ≤ 0.45，压弯 / 前探 ≤ 0.55；循环相邻 ≤ 0.75）')
    ent = []
    build8.cores = {}
    for name, (fr, extra, v) in res.items():
        hs = [hw(f) for f in fr]
        key = fr[1] if name.startswith(('drift', 'bank')) else fr[0]
        ious = [iou(f, stand) for f in fr]
        loop = fr[1:] if name.startswith('drift') else fr
        adj = [iou(loop[i], loop[(i + 1) % len(loop)]) for i in range(len(loop))] if name in ('skate', 'sprint', 'dash') else []
        if (name, d) in CORE_FORCE:
            core = CORE_FORCE[(name, d)]
        elif (name, d) in CORE_HIDE:
            core = None
        else:
            core = core_view(key, v, guess=guess[name])
        bots = [int(np.where(f[..., 3].any(1))[0].max()) for f in fr]
        feetx = []
        for f in fr:
            al = f[..., 3] > 0
            b = np.where(al.any(1))[0].max()
            feetx.append(round(float(np.where(al[b - 2:b + 1].any(0))[0].mean()), 1))
        print(f'{name:8s} 帧 {len(fr)} 身体 {v:10s} 高 {min(h for h, _ in hs)}–{max(h for h, _ in hs)} 宽 {min(w for _, w in hs)}–{max(w for _, w in hs)}  '
              f'重合(站) {min(ious):.2f}–{max(ious):.2f} 关键 {iou(key, stand):.2f}  相邻 {", ".join(f"{a:.2f}" for a in adj)}  '
              f'脚底 {bots} 脚中心 {feetx}  core {core}')
        build8.cores[name] = core
        extra = dict(extra, core=core)
        nm = f'knight_px_{name}_{KM.us(d)}'
        e = {'id': nm, 'type': 'spritesheet', 'path': f'art/characters/px/{nm}.png', 'frameWidth': KM.CELL,
             'frameHeight': KM.CELL, 'frames': len(fr), 'displayHeight': KM.CELL * 2, 'origin': [0.5, 0.75], 'pixelArt': True,
             'status': 'sample', 'note': NOTE8[name].format(d=d) + '（第三轮：骨骼摆大幅度姿势，身体坐标铺到 8 向；同一套里头整块贴回。）'}
        e.update(extra)
        ent.append((nm, fr, e))
    if export:
        for nm, fr, e in ent:
            Image.fromarray(np.concatenate(fr, axis=1)).save(KM.ART / f'{nm}.png')
        EX.upsert([e for _, _, e in ent])
    return res


def sheet8(d, res, out=None):
    """审图：一行一套，每张放大 3 倍，左边第一格是这个朝向的站姿。"""
    S = 3
    cw = KM.CELL * S
    rows = list(res.items())
    n = max(len(fr) for _, (fr, _, _) in rows) + 1
    im = Image.new('RGBA', (n * (cw + 4) + 90, len(rows) * (cw + 4)), (58, 54, 50, 255))
    dr = ImageDraw.Draw(im)
    st = Image.fromarray(stand_of(d)).resize((cw, cw), Image.NEAREST)
    for r, (name, (fr, _, v)) in enumerate(rows):
        dr.text((4, r * (cw + 4) + 6), f'{name}\n{v}', fill=(255, 255, 0))
        im.alpha_composite(st, (90, r * (cw + 4)))
        for i, f in enumerate(fr):
            im.alpha_composite(Image.fromarray(f).resize((cw, cw), Image.NEAREST), (90 + (i + 1) * (cw + 4), r * (cw + 4)))
        dr.line([(90, r * (cw + 4) + 50 * S + S), (90 + n * (cw + 4), r * (cw + 4) + 50 * S + S)], fill=(90, 160, 90))
    out = out or (P.ROOT / 'review' / '美术样张' / '量产' / f'骑士_第三轮_{d}.png')
    im.convert('RGB').save(out)
    return out



# ───────────────────────── 单帧重出、西侧镜像、8 向一圈 ─────────────────────────
def regen_frame(kind, d, idx, seed):
    """某套里只重出一张（比如朝右前探第 0 帧糊了）：同一个姿势连给 3 帧，取第一张换进去；旧的留成 NN_old.png。"""
    dd = OUT / d / kind
    view, poses = load_poses(kind, d)
    m = mother80(view)
    M = kp_px(json.loads((OUT / view / 'mother.json').read_text(encoding='utf-8')))
    kps = [kp_frac(poses[idx])] * 3
    body_ = {'description': DESC, 'action': kind.split('_')[0], 'direction': view, 'view': 'low top-down',
             'first_frame': b64(Image.fromarray(m)), 'first_frame_keypoints': kp_frac(M),
             'keypoints': kps, 'template_id': 'mannequin', 'seed': seed, 'no_background': True}
    r = P.call('POST', '/animate-with-skeleton-v3', body_, timeout=300)
    P.log_usage('/animate-with-skeleton-v3', {'kind': kind, 'facing': d, 'view': view, 'frame': idx}, r, f'骑士骨骼姿势 {kind} 第 {idx} 张重出（朝 {d}）')
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
    imgs = (j.get('last_response') or {}).get('images') or []
    old = dd / f'{idx:02d}.png'
    if old.exists() and not (dd / f'{idx:02d}_old.png').exists():
        old.replace(dd / f'{idx:02d}_old.png')
    for i, im in enumerate(imgs[:3]):
        data = im.get('base64') if isinstance(im, dict) else im
        Image.open(io.BytesIO(base64.b64decode(data))).save(dd / f'alt{idx:02d}_{i}.png')
    (dd / f'alt{idx:02d}_0.png').replace(old)
    draw_skel(np.asarray(Image.open(old).convert('RGBA')), poses[idx], dd / f'{idx:02d}_skel.png', S=4)
    return {'kind': kind, 'facing': d, 'frame': idx}


SWAP_LR = {'bank_l': 'bank_r', 'bank_r': 'bank_l', 'drift_l': 'drift_r', 'drift_r': 'drift_l'}
MIRROR_OF = {'west': 'east', 'south-west': 'south-east', 'north-west': 'north-east'}
KINDS7 = ['skate', 'sprint', 'dash', 'bank_l', 'bank_r', 'drift_l', 'drift_r']


def manifest_entry(nm):
    m = json.loads((P.ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))
    return next(a for a in m['assets'] if a['id'] == nm)


def sheet_frames(nm):
    a = np.asarray(Image.open(KM.ART / f'{nm}.png').convert('RGBA'))
    return [a[:, i * KM.CELL:(i + 1) * KM.CELL].copy() for i in range(a.shape[1] // KM.CELL)]


def mirror8(export=True):
    """西、西南、西北 = 东、东南、东北左右翻；往左 / 往右的套对调（朝右的「往右甩」翻过来是朝左的「往左甩」）。"""
    import px_export_showroom as EX
    ents = []
    for dst, src in MIRROR_OF.items():
        for k in KINDS7:
            sk = SWAP_LR.get(k, k)
            snm = f'knight_px_{sk}_{KM.us(src)}'
            e = dict(manifest_entry(snm))
            fr = [f[:, ::-1].copy() for f in sheet_frames(snm)]
            c = e.get('core')
            nm = f'knight_px_{k}_{KM.us(dst)}'
            e.update({'id': nm, 'path': f'art/characters/px/{nm}.png',
                      'core': None if c is None else [round(KM.CELL - 1 - c[0], 1), c[1]],
                      'note': NOTE8[k].format(d=dst) + f'（{src} 的「{sk}」左右翻。）'})
            if export:
                Image.fromarray(np.concatenate(fr, axis=1)).save(KM.ART / f'{nm}.png')
            ents.append(e)
    if export:
        EX.upsert(ents)
    return ents


def ring8(kind):
    """一套的 8 个朝向放一排：每个朝向的第 0 帧（甩尾取第 1 帧）+ 站姿；量高、宽、脚底行、脚中心。"""
    S = 3
    cw = KM.CELL * S
    im = Image.new('RGBA', (8 * (cw + 4), 2 * (cw + 4)), (58, 54, 50, 255))
    rows = []
    for i, d in enumerate(DIRS8):
        fr = sheet_frames(f'knight_px_{kind}_{KM.us(d)}')
        f = fr[1] if kind.startswith('drift') else fr[0]
        st = stand_of(d) if d not in MIRROR_OF else stand_of(MIRROR_OF[d])[:, ::-1]
        im.alpha_composite(Image.fromarray(st).resize((cw, cw), Image.NEAREST), (i * (cw + 4), 0))
        im.alpha_composite(Image.fromarray(f).resize((cw, cw), Image.NEAREST), (i * (cw + 4), cw + 4))
        al = f[..., 3] > 0
        ys, xs = np.where(al)
        b = ys.max()
        fx = np.where(al[b - 2:b + 1].any(0))[0].mean()
        sal = st[..., 3] > 0
        sb = np.where(sal.any(1))[0].max()
        sfx = np.where(sal[sb - 2:sb + 1].any(0))[0].mean()
        rows.append((d, int(ys.max() - ys.min() + 1), int(xs.max() - xs.min() + 1), int(b), round(float(fx), 1), int(sb), round(float(sfx), 1)))
    out = P.ROOT / 'review' / '美术样张' / '量产' / f'骑士_{kind}_8向一圈_第三轮.png'
    im.convert('RGB').save(out)
    return rows, out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'regen':
        k, d_, i_, sd = a[1], a[2], int(a[3]), int(a[4])
        PR.step(f'knight_skel_{k}_{d_}_f{i_}', 6, lambda s_: regen_frame(k, d_, i_, sd))
    elif a[0] == 'mirror8':
        mirror8()
        for k in KINDS7:
            rows, out = ring8(k)
            print(k, out)
            for r in rows:
                print('   ', r)
    elif a[0] == 'build8':
        r_ = build8(a[1], export='--dry' not in a)
        print(sheet8(a[1], r_))
    elif a[0] == 'preview8':
        print(preview8(a[1], a[2:] or None))
    elif a[0] == 'gen8':
        d_ = a[1]
        for k in a[2:]:
            PR.step(f'knight_skel8_{k}_{d_}', 6, lambda s_, k_, d2: gen8(k_, d2), k, d_)
    elif a[0] == 'build':
        build(a[1] if len(a) > 1 else 'east')
    elif a[0] == 'gen':
        k, d = a[1], (a[2] if len(a) > 2 else 'east')
        PR.step(f'knight_skel_{k}_{d}', 6, lambda s_, k_, d_: gen(k_, d_), k, d)
    elif a[0] == 'estimate':
        kps = estimate(a[1] if len(a) > 1 else 'east')
        for k in kps:
            print(k['label'], round(k['x'] * C80, 1), round(k['y'] * C80, 1), k.get('z_index'))
