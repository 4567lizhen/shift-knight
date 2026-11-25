"""骑士动作（2026-11-25，Jacky：「角色的每个方位的动态效果需要继续加强……转身、小范围转身、大范围转身的时候，应该带有不同的这个动作」）。

    python tools/art/px_knight_moves.py poses [朝向=east]     # v3 文字动画出姿势关键帧（每段约 1 次）
    python tools/art/px_knight_moves.py build [朝向=east]     # 本地：挑关键帧、锁上身、拼循环、导出、登记 manifest
    python tools/art/px_knight_moves.py qc [朝向=east]        # 只量：相邻帧变化、重心、外接框、剪影

做法（调研 08：PixelLab 的动画每帧都是整张重画，所以会「抽」）：
- AI 只用来出「姿势」：从现有滑行第 0 帧出发，用 v3 文字动画各出一段，挑最到位的一帧当关键帧；
- 循环里上身锁死在关键帧上，只换腿（滑行蹬腿取 AI 那几帧的腿）、只改头发 / 衣角的边缘像素（逐帧画的飘动），
  所以身体稳、细节不乱跳，但看得出在动；不做整块平移、整体旋转（Jacky 的动效规矩）。
帧 68×68、脚底在第 51 行（origin [0.5, 0.75]），和 knight_px_glide_<朝向> 同画布同锚点。
和量产共用一本账（px_production）。
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402

ROOT = P.ROOT
SHOW = ROOT / 'raw' / 'art' / 'pixellab' / 'showroom'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'knight_moves'
ART = ROOT / 'public' / 'assets' / 'art' / 'characters' / 'px'
CHAR_ID = json.loads((SHOW / 'state.json').read_text(encoding='utf-8'))['chars']['knight_sheath']['id']
BASE_ANIM = 'glide_loop_sheathed__bbfb683c'     # 现在游戏里滑行用的那组（第 0 帧 = 滑行姿势）
CELL, FOOT = 68, 51

SKATE = ('roller skating forward with long smooth strides on the wheels of his boots: the left skate pushes out sideways '
         'and back, glides, then the right skate pushes out sideways and back; upper body, head, arms and backpack stay '
         'steady and do not bob, only the legs move, sword stays in the scabbard, seamless loop')
POSES = {
    # 名字: (帧数, 动作描述)
    'skate': (8, SKATE),
    'bank_l': (4, 'leans his whole body to his left into a smooth curving turn while rolling on the wheels of his boots, '
                  'knees bent, both skates stay on the ground, then holds this leaning pose, sword stays in the scabbard'),
    'bank_r': (4, 'leans his whole body to his right into a smooth curving turn while rolling on the wheels of his boots, '
                  'knees bent, both skates stay on the ground, then holds this leaning pose, sword stays in the scabbard'),
    # 第一版「往他自己的左 / 右倾」朝右时被理解反了、而且只是扭身：改用画面方向说
    'bank_l2': (4, 'starts a gentle curve: turns his upper body a little toward the top of the screen, away from the viewer, '
                   'and leans into the curve, showing a bit more of his back and backpack, arms slightly out for balance, '
                   'both skates stay on the ground, then holds this pose, sword stays in the scabbard'),
    'bank_r2': (4, 'starts a gentle curve: turns his upper body a little toward the bottom of the screen, toward the viewer, '
                   'and leans into the curve, showing a bit more of his chest, arms slightly out for balance, '
                   'both skates stay on the ground, then holds this pose, sword stays in the scabbard'),
    'drift_l': (4, 'sharp skidding drift turn to his left: drops into a very low crouch with the body tilted hard to his left, '
                   'his right leg stretched out sideways with that skate scraping along the ground, then holds this low '
                   'drifting pose, sword stays in the scabbard'),
    'dash': (4, 'full speed tuck: knees deeply bent, body crouched very low and stretched forward almost horizontal, head low '
                'and forward, arms tucked back, short white hair streaming straight back, then holds this tuck, '
                'sword stays in the scabbard'),
    'sprint': (4, 'skating fast: upper body leans strongly forward so his head is ahead of his feet, knees bent, then holds '
                  'this forward lean, sword stays in the scabbard'),
}


def b64(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode(), 'format': 'png'}


def base_frame(direction='east'):
    return Image.open(SHOW / 'knight_sheath' / 'anim' / BASE_ANIM / direction / '00.png').convert('RGBA')


def do_poses(s, direction='east', *names):
    names = list(names) or list(POSES)
    start = base_frame(direction)
    jobs = {}
    for i, n in enumerate(names):
        fc, text = POSES[n]
        r = P.animate(CHAR_ID, note=f'骑士动作 {n} {direction}', mode='v3', action_description=text,
                      animation_name=f'move {n} {direction}', frame_count=fc, directions=[direction],
                      custom_start_frame=b64(start), target_palette=PAL.target_palette('base'), seed=7100 + 17 * i)
        jobs.update({j: n for j in (r.get('background_job_ids') or [])})
        s = PR.load()
        s.setdefault('knight_moves', {})[f'{n}_{direction}'] = r.get('animation_group_id')
        PR.save(s)
        if len(jobs) >= 3:                     # 同时排队太多会被 429
            P.wait_jobs(list(jobs))
            jobs = {}
    if jobs:
        P.wait_jobs(list(jobs))
    info = P.fetch_character(CHAR_ID, OUT)
    return {'poses': names, 'direction': direction, 'anims': len(info['animations'])}


# ───────────────────────── 本地拼装（不花次数） ─────────────────────────
BRASS = {(0xc9, 0x95, 0x60), (0xe2, 0xc2, 0x7a), (0xab, 0x75, 0x48)}   # 背包上那块黄铜板 = 核心的位置
SETS = {
    # 套: src = AI 动画，key = 关键帧，seq = 腿按哪几帧换（('mix', a, b) = a、b 之间的过渡帧），hip = 腰线（距脚底几格），
    #     n = 帧数（没有 seq 时），pump = 后脚每隔一帧上下抖 1 格（蹬 / 蹭地），fps
    'east': {
        'skate': dict(src='skate', key=0, hip=9, fps=9, seq=[1, 3, ('mix', 3, 4), 4, 5, ('mix', 5, 6), 6, ('mix', 6, 1)]),
        'sprint': dict(src='sprint', key=2, hip=10, fps=10, seq=[2, ('mix', 2, 3), 3, ('mix', 3, 2)]),
        'dash': dict(src='dash', key=4, n=4, fps=10, pump=True),
        'bank_l': dict(src='bank_l2', key=3, n=2, fps=6),
        'bank_r': dict(src='bank_r2', key=2, n=2, fps=6),
        'drift_l': dict(src='drift_l', key=4, n=4, fps=12, pump=True),
    },
}


def anim_frames(name, direction):
    import glob
    d = sorted(glob.glob(str(OUT / 'anim' / f'move_{name}_{direction}__*')))[-1]
    return [np.asarray(PAL.snap(Image.open(f).convert('RGBA'), 'base')) for f in sorted(glob.glob(d + f'/{direction}/*.png'))]


def place(a, dx, dy):
    c = np.zeros((CELL, CELL, 4), np.uint8)
    for y in range(a.shape[0]):
        if 0 <= y + dy < CELL:
            c[y + dy, dx:dx + a.shape[1]] = a[y]
    return c


def feet_row(a):
    return int(np.where((a[..., 3] > 0).any(1))[0].max())


def shx(a, dx):
    o = np.zeros_like(a)
    if dx > 0:
        o[:, dx:] = a[:, :-dx]
    elif dx < 0:
        o[:, :dx] = a[:, -dx:]
    else:
        o = a.copy()
    return o


def lock_torso(key, f, hip):
    """f 的上身按左右整格对齐到关键帧，腰线以上换成关键帧，腰线以下（腿）留 f 的。"""
    best = min(((shx(f, dx)[:hip] != key[:hip]).any(-1).sum(), dx) for dx in range(-3, 4))
    g = shx(f, best[1])
    g[:hip] = key[:hip]
    return g


def mix(key, a, b, hip):
    """过渡帧：腰线以下，身体中线左边（后腿）取 b、右边（前腿）取 a——一条腿先动，每步变化减半。"""
    xs = np.where((key[:hip, :, 3] > 0).any(0))[0]
    mid = int(round((xs.min() + xs.max()) / 2))
    o = a.copy()
    o[hip:, :mid] = b[hip:, :mid]
    o[:hip] = key[:hip]
    return o


def hair_flutter(f, t, n, seed=0):
    """头发往后飘：头发那几行里，最外面（身后）的发梢 4 格整体往后伸 0 或 1 格，每行相位不同——逐帧画的像素变化。"""
    o = f.copy()
    al = f[..., 3] > 0
    ys = np.where(al.any(1))[0]
    top, bot = ys.min(), ys.min() + 14
    L = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    rng = np.random.default_rng(seed)
    for y in range(top, bot):
        xs = np.where(al[y])[0]
        if len(xs) < 6:
            continue
        xl = xs.min()
        if not (L[y, xl + 1:xl + 4] > 140).any():           # 发梢那头是浅色头发才飘
            continue
        ph = rng.random() * 2 * np.pi
        if np.sin(2 * np.pi * t / n + ph + 0.8 * y) > 0.2 and xl > 0:
            o[y, xl - 1:xl + 3] = f[y, xl:xl + 4]
    return o


def foot_pump(f, t):
    """后面那只滑轮鞋（脚底 6 行、最左 8 列）在奇数帧往上抬 1 格：蹬地 / 蹭地的抖动，只动这十几个像素。"""
    if t % 2 == 0:
        return f
    o = f.copy()
    al = f[..., 3] > 0
    ys = np.where(al.any(1))[0]
    bot = ys.max()
    rows = slice(bot - 5, bot + 1)
    xs = np.where(al[rows].any(0))[0]
    x0 = xs.min()
    box = np.zeros(al.shape, bool)
    box[bot - 5:bot + 1, x0:x0 + 8] = True
    R = box & al
    o[R] = 0
    yy, xx = np.where(R)
    o[yy - 1, xx] = f[yy, xx]
    return o


def core_of(f):
    """核心 = 身体后半边最大的一团黄铜色（背包上那块板）的中心；找不到（背包被身体挡住）返回 None。"""
    m = np.zeros(f.shape[:2], bool)
    for c in BRASS:
        m |= (f[..., :3] == c).all(-1) & (f[..., 3] > 0)
    al = f[..., 3] > 0
    xs = np.where(al.any(0))[0]
    ys = np.where(al.any(1))[0]
    mid = (xs.min() + xs.max()) / 2
    m[:, int(mid):] = False
    h = ys.max() - ys.min() + 1
    m[:ys.min() + 9] = False                                # 头不算
    m[int(ys.min() + 0.62 * h):] = False                    # 腰线以下（腰带扣、腿上的扣）不算
    import cv2
    n, lab, st, cen = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    if n < 2:
        return None
    i = 1 + int(np.argmax(st[1:, 4]))
    if st[i, 4] < 3:
        return None
    return [round(float(cen[i][0]), 1), round(float(cen[i][1]), 1)]


def build(direction='east'):
    import knight_qc as QC
    import px_export_showroom as EX
    out, ent = {}, []
    for name, cfg in SETS[direction].items():
        src, k, fps = cfg['src'], cfg['key'], cfg['fps']
        raw = anim_frames(src, direction)
        dy = (FOOT - 1) - feet_row(raw[k])                    # 关键帧的脚底落在第 50 行（锚点 = 第 51 行上沿）
        F = [place(r, 2, dy) for r in raw]
        key = F[k]
        if cfg.get('seq'):
            hip = FOOT - 1 - cfg['hip']
            fr = []
            for it in cfg['seq']:
                if isinstance(it, tuple):
                    fr.append(mix(key, lock_torso(key, F[it[1]], hip), lock_torso(key, F[it[2]], hip), hip))
                else:
                    fr.append(lock_torso(key, F[it], hip))
        else:
            fr = [key.copy() for _ in range(cfg['n'])]
        if cfg.get('pump'):
            fr = [foot_pump(f, t) for t, f in enumerate(fr)]
        fr = [hair_flutter(f, t, len(fr), seed=len(name)) for t, f in enumerate(fr)]
        sheet = np.concatenate(fr, axis=1)
        nm = f'knight_px_{name}_{direction.replace("-", "_")}'
        Image.fromarray(sheet).save(ART / f'{nm}.png')
        q = QC.stats(fr)
        core = core_of(key)
        out[name] = (fr, q, core)
        ent.append({'id': nm, 'type': 'spritesheet', 'path': f'art/characters/px/{nm}.png', 'frameWidth': CELL,
                    'frameHeight': CELL, 'frames': len(fr), 'fps': fps, 'loop': True, 'displayHeight': CELL * 2,
                    'origin': [0.5, 0.75], 'pixelArt': True, 'status': 'sample', 'core': core,
                    'note': f'骑士 {name}（{direction}），{len(fr)} 帧 {fps} fps。AI 只出姿势，循环里上身锁在关键帧上，'
                            f'只换腿 / 头发梢逐帧飘。相邻帧最多变 {q["change_max"] * 100:.0f}%，重心横晃 {q["cx_sway"]:.1f} 像素。'
                            f'core = 背包黄铜板中心（帧内美术像素）。'})
        print(f'{nm:30s} 帧 {len(fr)}  相邻最多 {q["change_max"] * 100:4.1f}%  横晃 {q["cx_sway"]:.2f}  竖晃 {q["cy_sway"]:.2f}  '
              f'框跳 {q["bbox_jump"]}  高 {q["h"]} 宽 {q["w"]}  脚底 {q["feet"]}  核心 {core}')
    EX.upsert(ent)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'poses':
        d = a[1] if len(a) > 1 else 'east'
        names = a[2:]
        cost = sum(max(1, -(-64 * 64 * POSES[n][0] // 65536)) for n in (names or POSES))
        try:
            PR.step(f'knight_poses_{d}', cost + 2, do_poses, d, *names)
        except P.ApiError as e:
            raise SystemExit(str(e))
    elif a[0] == 'build':
        build(a[1] if len(a) > 1 else 'east')
    else:
        raise SystemExit(__doc__)
