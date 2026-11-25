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
    # 第二版（2026-11-25 主线：游戏大小下动得太细）：蹬地那一下腿伸得更开
    'skate2': (8, 'powerful speed-skating strides on the wheels of his boots: with each push the skating leg kicks far back '
                  'and out to the side until it is fully stretched, then snaps back under his body while the other leg glides, '
                  'alternating legs; upper body leans slightly forward and stays still, arms stay still, head stays still, '
                  'sword stays in the scabbard, seamless loop'),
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


# 8 向（第二轮）：左 / 右一律按画面方向说（「他自己的左边」朝右时模型理解反）
SIDE = {   # 朝向: (骑士左手边在画面上是哪边, 右手边)
    'east': ('the top of the screen, away from the viewer', 'the bottom of the screen, toward the viewer'),
    'south-east': ('the upper right of the screen', 'the lower left of the screen'),
    'south': ('the right side of the screen', 'the left side of the screen'),
    'north-east': ('the upper left of the screen', 'the lower right of the screen'),
    'north': ('the left side of the screen', 'the right side of the screen'),
}


def pose_text(name, direction):
    l, r = SIDE[direction]
    side = l if name.endswith('_l') or name[:-1].endswith('_l') else r
    if name.startswith('bank'):
        return (f'starts a gentle curve: turns his upper body a little toward {side} and leans into the curve, '
                'arms slightly out for balance, both skates stay on the ground, then holds this pose, sword stays in the scabbard')
    if name.startswith('drift'):
        return (f'sharp skidding drift turn toward {side}: drops into a very low crouch with the body tilted hard toward {side}, '
                'the outer leg stretched out sideways with that skate scraping along the ground, then holds this low drifting pose, '
                'sword stays in the scabbard, no dust, no smoke, no sparks, no shadow on the ground')
    raise KeyError(name)


POSES.update({
    'bank_l3': (4, None), 'bank_r3': (4, None), 'drift_l2': (4, None), 'drift_r2': (4, None), 'drift_r3': (4, None),
    'sprint3': (4, 'skating fast: his upper body leans far forward so his head is clearly ahead of his feet, knees bent, '
                   'arms swinging back, then holds this strong forward lean, sword stays in the scabbard'),
})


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
        text = text or pose_text(n.rstrip('0123456789'), direction)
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
    """放进 68 格子：图宽 64 时左移 dx（=2，居中）；图宽 68 时不挪。"""
    c = np.zeros((CELL, CELL, 4), np.uint8)
    dx = (CELL - a.shape[1]) // 2
    for y in range(a.shape[0]):
        if 0 <= y + dy < CELL:
            c[y + dy, dx:dx + a.shape[1]] = a[y]
    return c


def place_at(a, x, y):
    """把 a 的左上角放在 68 格子的 (x, y)，超出格子的裁掉。"""
    c = np.zeros((CELL, CELL, 4), np.uint8)
    h, w = a.shape[:2]
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, CELL), min(y + h, CELL)
    if x1 > x0 and y1 > y0:
        c[y0:y1, x0:x1] = a[y0 - y:y1 - y, x0 - x:x1 - x]
    return c


def placed_anim(src, direction):
    """一段 AI 动画放进 68 格子：起始帧（64×64）按脚底落在第 50 行、左右居中放；
    AI 回来的画布大小会变（64×68、72×68……），用它的第 0 帧（= 起始帧）找和起始帧逐像素重合的位置，整段按这个位置放。"""
    raw = anim_frames(src, direction)
    base = np.asarray(PAL.snap(base_frame(direction), 'base'))
    by = (FOOT - 1) - feet_row(base)
    bx = (CELL - base.shape[1]) // 2
    ref = place_at(base, bx, by)
    best = None
    h, w = raw[0].shape[:2]
    for y in range(by - 12, by + 13):
        for x in range(bx - 12, bx + 13):
            g = place_at(raw[0], x, y)
            e = int(((g != ref).any(-1) & ((g[..., 3] > 0) | (ref[..., 3] > 0))).sum())
            if best is None or e < best[0]:
                best = (e, x, y)
    return [place_at(r, best[1], best[2]) for r in raw], best[0]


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


def core_of(f, full=False, low=0.62):
    """核心 = 身体后半边最大的一团黄铜色（背包上那块板）的中心；找不到（背包被身体挡住）返回 None。"""
    m = np.zeros(f.shape[:2], bool)
    for c in BRASS:
        m |= (f[..., :3] == c).all(-1) & (f[..., 3] > 0)
    al = f[..., 3] > 0
    xs = np.where(al.any(0))[0]
    ys = np.where(al.any(1))[0]
    mid = (xs.min() + xs.max()) / 2
    if not full:                                            # 背朝镜头（朝上）时背包在正中间，整宽找
        m[:, int(mid):] = False
    h = ys.max() - ys.min() + 1
    m[:ys.min() + 9] = False                                # 头不算
    m[int(ys.min() + low * h):] = False                     # 腰线以下（腰带扣、腿上的扣）不算
    import cv2
    grown = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8))       # 黄铜板常是零散几颗，先连成一团
    n, lab, st, _ = cv2.connectedComponentsWithStats(grown, connectivity=8)
    if n < 2:
        return None
    cnt = [int((m & (lab == i)).sum()) for i in range(n)]
    i = 1 + int(np.argmax(cnt[1:]))
    if cnt[i] < 3:
        return None
    yy, xx = np.where(m & (lab == i))
    return [round(float(xx.mean()), 1), round(float(yy.mean()), 1)]          # 和 skate 同一个约定（像素序号的平均）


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


# ───────────────────────── 8 向（第二轮，2026-11-25 主线 + 调研 骑士动作/01） ─────────────────────────
DIRS8 = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east']
GEN = ['east', 'south-east', 'south', 'north-east', 'north']           # 出图的 5 个；另外 3 个是镜像
MIRROR = {'west': 'east', 'south-west': 'south-east', 'north-west': 'north-east'}
HAIR_MODE = {'east': 'left', 'south-east': 'left', 'north-east': 'left', 'south': 'up', 'north': 'sides'}
LATERAL = {'east': 0, 'south-east': 1, 'south': 1, 'north-east': 1, 'north': 1}   # 重心左右换的格数（朝右是侧面，换重心看不出，只靠蹬地下压）
CORE_HIDDEN = {'south', 'south-east', 'south-west'}                   # 面朝镜头，背包被身体挡住
SKATE_HOLD = [2, 1, 2, 1]                                             # 重心 A 停 2 拍 → 蹬 1 拍 → 重心 C 停 2 拍 → 蹬 1 拍（蹬快、滑慢）
SKATE_FPS = 8.3                                                       # 1 拍 ≈ 120 毫秒


def us(d):
    return d.replace('-', '_')


def hair_flutter3(f, phase, mode):
    """头发 / 发梢飘：3 帧一圈。头发那几行（或几列）里，序号 ≡ phase (mod 3) 的那些行，发梢往后伸 1 格。
    mode：left = 每行最左的发梢往左伸；up = 每列最上的发梢往上伸；sides = 每行左右两头轮流往外伸。"""
    o = f.copy()
    al = f[..., 3] > 0
    L = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    ys = np.where(al.any(1))[0]
    top = ys.min()
    if mode in ('left', 'sides'):
        for y in range(top, top + 14):
            xs = np.where(al[y])[0]
            if len(xs) < 4:
                continue
            for side in ((-1,) if mode == 'left' else (-1, 1)):
                if (y + phase + (0 if side < 0 else 1)) % 3:
                    continue
                if side < 0:
                    xl = xs.min()
                    if xl > 0 and (L[y, xl + 1:xl + 4] > 140).any():
                        o[y, xl - 1:xl + 3] = f[y, xl:xl + 4]
                else:
                    xr = xs.max()
                    if xr < CELL - 1 and (L[y, xr - 3:xr] > 140).any():
                        o[y, xr - 2:xr + 2] = f[y, xr - 3:xr + 1]
    else:
        xs_all = np.where(al[top:top + 8].any(0))[0]
        for x in xs_all:
            if (x + phase) % 3:
                continue
            col = np.where(al[:, x])[0]
            yt = col.min()
            if yt > 0 and yt <= top + 6 and (L[yt + 1:yt + 4, x] > 140).any():
                o[yt - 1:yt + 3, x] = f[yt:yt + 4, x]
    return o


def compose(legs, torso, hip, off):
    """腰线以下取 legs，腰线以上取 torso（整格挪 off=(dx,dy)）盖上去。"""
    o = np.zeros_like(legs)
    o[hip:] = legs[hip:]
    t = np.zeros_like(torso)
    t[:hip] = torso[:hip]
    dx, dy = off
    t2 = np.zeros_like(t)
    h, w = t.shape[:2]
    t2[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = t[max(-dy, 0):h - max(dy, 0), max(-dx, 0):w - max(dx, 0)]
    m = t2[..., 3] > 0
    o[m] = t2[m]
    return o


def leg_diff(a, b, hip):
    al = (a[hip:, :, 3] > 0) | (b[hip:, :, 3] > 0)
    return int(((a[hip:] != b[hip:]).any(-1) & al).sum())


def extension(x, m, hip):
    """x 的脚（最底下 3 行）比母帧多伸出去几格（左 / 右各量，取大的）。"""
    def ext(a):
        al = a[..., 3] > 0
        bot = np.where(al.any(1))[0].max()
        xs = np.where(al[bot - 2:bot + 1].any(0))[0]
        return xs.min(), xs.max()
    a0, a1 = ext(m)
    b0, b1 = ext(x)
    return max(a0 - b0, b1 - a1)


def stretch_leg(m, hip, side, ext):
    """蹬地：把母帧腰线以下、身体中线 side 那一侧（-1 左 / +1 右）的腿往外拉，越往脚越拉得多，脚伸出去 ext 格。
    按整列取最近的像素（复制，不插值），像素格不变，人还是同一个人。"""
    o = m.copy()
    al = m[..., 3] > 0
    ys = np.where(al.any(1))[0]
    feet = ys.max()
    xs = np.where(al[hip:hip + 3].any(0))[0]
    mid = int(round((xs.min() + xs.max()) / 2))
    for y in range(hip, feet + 1):
        t = (y - hip) / max(1, feet - hip)
        e = int(round(ext * t))
        if e <= 0:
            continue
        row = m[y]
        rx = np.where(row[:, 3] > 0)[0]
        if side < 0:
            x0 = rx.min() if len(rx) else mid
            if x0 >= mid:
                continue
            n0 = mid - x0
            new = np.zeros((n0 + e, 4), np.uint8)
            for i in range(n0 + e):
                src = x0 + int(i * n0 / (n0 + e))
                new[i] = row[src]
            lo = max(0, x0 - e)
            o[y, lo:mid] = new[(x0 - e) - lo if x0 - e < 0 else 0:][:mid - lo]
        else:
            x1 = rx.max() if len(rx) else mid
            if x1 <= mid:
                continue
            n0 = x1 - mid + 1
            new = np.zeros((n0 + e, 4), np.uint8)
            for i in range(n0 + e):
                src = mid + int(i * n0 / (n0 + e))
                new[i] = row[min(src, x1)]
            hi = min(CELL, mid + n0 + e)
            o[y, mid:hi] = new[:hi - mid]
    return o


PUSH = {   # 朝向: (B 那一下：哪一侧、脚伸出去几格), (D 那一下)
    'east': ((-1, 5), (-1, 3)), 'south-east': ((-1, 5), (1, 4)), 'south': ((-1, 5), (1, 5)),
    'north-east': ((-1, 5), (1, 4)), 'north': ((-1, 5), (1, 5)),
}


def skate8(direction, src='skate2', hip_above=9):
    """一个出图朝向的 skate：母帧 + 4 个身体状态 × 发梢 3 帧 = 12 帧。返回 (帧, 说明)。"""
    F, mis = placed_anim(src, direction)
    M = F[0]
    # 脚的中心挪到格子正中（x = 34）：各朝向转来转去时人不左右跳
    al = M[..., 3] > 0
    bot = np.where(al.any(1))[0].max()
    fx = np.where(al[bot - 2:bot + 1].any(0))[0].mean()
    sh = int(round(CELL / 2 - 0.5 - fx))
    M = shx(M, sh)
    hip = FOOT - 1 - hip_above
    (sb, eb), (sd, ed) = PUSH[direction]
    lat = LATERAL[direction]
    A = compose(M, M, hip, (0, 0))                          # 重心左右只换 1 格（A 不挪、C 挪 1）
    B = compose(stretch_leg(M, hip, sb, eb), M, hip, (0, 1))
    C = compose(M, M, hip, (lat, 0))
    D = compose(stretch_leg(M, hip, sd, ed), M, hip, (0, 1))
    states = [A, B, C, D]
    frames = []
    for r in range(3):
        for st in states:
            frames.append(hair_flutter3(st, len(frames) % 3, HAIR_MODE[direction]))
    info = {'align_miss': mis, 'push_frames': ['母帧拉腿', '母帧拉腿'], 'ext': [extension(B, M, hip), extension(D, M, hip)],
            'core': None if direction in CORE_HIDDEN else core_of(M, full=(direction == 'north'))}
    return frames, info


def mirror_frames(frames):
    return [f[:, ::-1].copy() for f in frames]


def ring_check(frames_by_dir, out_png, out_gif):
    """8 个朝向的第 0 帧放同一位置：高、宽、脚底行、脚中心 x 列表，并出一张连成一圈的图和 GIF。"""
    rows = []
    for dname in DIRS8:
        f = frames_by_dir[dname][0]
        al = f[..., 3] > 0
        ys, xs = np.where(al)
        bot = ys.max()
        fx = np.where(al[bot - 2:bot + 1].any(0))[0]
        rows.append((dname, int(ys.max() - ys.min() + 1), int(xs.max() - xs.min() + 1), int(bot), round(float(fx.mean()), 1)))
    S = 3
    strip = Image.new('RGBA', (len(DIRS8) * (CELL * S + 6), CELL * S), (58, 54, 50, 255))
    gif = []
    for i, dname in enumerate(DIRS8):
        im = Image.fromarray(frames_by_dir[dname][0]).resize((CELL * S, CELL * S), Image.NEAREST)
        strip.alpha_composite(im, (i * (CELL * S + 6), 0))
        g = Image.new('RGBA', (CELL * S, CELL * S), (58, 54, 50, 255))
        g.alpha_composite(im)
        gif.append(g.convert('RGB'))
    strip.convert('RGB').save(out_png)
    gif[0].save(out_gif, save_all=True, append_images=gif[1:], duration=250, loop=0)
    return rows


def export_set(name, frames_by_dir, extra_by_dir, note):
    import px_export_showroom as EX
    ent = []
    for dname in DIRS8:
        fr = frames_by_dir[dname]
        nm = f'knight_px_{name}_{us(dname)}'
        Image.fromarray(np.concatenate(fr, axis=1)).save(ART / f'{nm}.png')
        e = {'id': nm, 'type': 'spritesheet', 'path': f'art/characters/px/{nm}.png', 'frameWidth': CELL, 'frameHeight': CELL,
             'frames': len(fr), 'displayHeight': CELL * 2, 'origin': [0.5, 0.75], 'pixelArt': True, 'status': 'sample',
             'note': note.format(d=dname)}
        e.update(extra_by_dir[dname])
        ent.append(e)
    EX.upsert(ent)
    return ent


def build_skate8():
    import knight_qc as QC
    fr, info = {}, {}
    for dname in GEN:
        fr[dname], info[dname] = skate8(dname)
    for dname, srcd in MIRROR.items():
        fr[dname] = mirror_frames(fr[srcd])
        c = info[srcd]['core']
        info[dname] = dict(info[srcd], core=None if (c is None or dname in CORE_HIDDEN) else [round(CELL - c[0], 1), c[1]])
    extra = {}
    for dname in DIRS8:
        extra[dname] = {'fps': SKATE_FPS, 'hold': SKATE_HOLD * 3, 'loop': True, 'core': info[dname]['core']}
        q = QC.stats(fr[dname])
        hipr = FOOT - 1 - 9
        lg = [leg_diff(fr[dname][i], fr[dname][(i + 1) % len(fr[dname])], hipr + 2) /
              max(1, (fr[dname][i][hipr + 2:, :, 3] > 0).sum()) for i in range(len(fr[dname]))]
        info[dname]['legs_change'] = round(max(lg) * 100, 1)
        print(f'skate {dname:11s} 腿部相邻最多 {max(lg) * 100:4.1f}% 对齐差 {info[dname]["align_miss"]}  蹬地帧 {info[dname]["push_frames"]} 多伸 {info[dname]["ext"]} 格  相邻最多 {q["change_max"] * 100:4.1f}%  '
              f'横晃 {q["cx_sway"]:.2f} 竖晃 {q["cy_sway"]:.2f}  高 {q["h"]} 宽 {q["w"]} 脚底 {q["feet"]}  core {info[dname]["core"]}')
    export_set('skate', fr, extra, '骑士直行滑行（{d}），12 帧 = 4 个身体状态（重心 A → 蹬 → 重心 C → 蹬，停 2/1/2/1 拍，fps 8.3 ≈ '
                                  '240/120/240/120 毫秒）× 发梢 3 帧一圈。上身全是同一张母帧（只整格挪 1 格：蹬地时下压、换重心时左右），'
                                  '蹬地两帧换成 AI 里腿伸得最开的那两帧。西、西南、西北是东、东南、东北的镜像。')
    rows = ring_check(fr, str(ROOT / 'review' / '美术样张' / '量产' / '骑士_skate_8向一圈.png'),
                      str(ROOT / 'review' / '美术样张' / '量产' / '骑士_skate_8向一圈.gif'))
    for r in rows:
        print('  一圈', r)
    return fr


# ───────────────────────── 8 向：bank / drift / sprint / dash ─────────────────────────
# 挑帧（看过总览图后填）：(套, 朝向) -> (AI 动画, [帧号...])
PICK = {
    # 倾身：[浅倾, 全倾]
    ('bank_l', 'east'): ('bank_l2', [2, 3]), ('bank_r', 'east'): ('bank_r2', [1, 2]),
    ('bank_l', 'south-east'): ('bank_l3', [2, 3]), ('bank_r', 'south-east'): ('bank_r3', [2, 3]),
    ('bank_l', 'south'): ('bank_l3', [2, 3]), ('bank_r', 'south'): ('bank_r3', [2, 3]),
    ('bank_l', 'north-east'): ('bank_l3', [2, 3]), ('bank_r', 'north-east'): ('bank_r3', [2, 3]),
    ('bank_l', 'north'): ('bank_l3', [1, 2]), ('bank_r', 'north'): ('bank_r3', [2, 4]),      # 北左第 3–4 帧剑鞘横甩
    # 甩尾：关键帧
    ('drift_l', 'east'): ('drift_l', [4]), ('drift_r', 'east'): ('drift_r2', [4]),
    ('drift_l', 'south-east'): ('drift_l2', [4]), ('drift_r', 'south-east'): ('drift_r3', [4]),   # r2 脚下画了烟尘，重出
    ('drift_l', 'south'): ('drift_l2', [3]), ('drift_r', 'south'): ('drift_r2', [4]),
    ('drift_l', 'north-east'): ('drift_l2', [4]), ('drift_r', 'north-east'): ('drift_r2', [4]),
    ('drift_l', 'north'): ('drift_l2', [4]), ('drift_r', 'north'): ('@mirror', 'drift_l'),   # 北 r2 也往左倒，用左的镜像
    # 前探 / 冲刺：关键帧
    ('sprint', 'east'): ('sprint3', [3]), ('sprint', 'south-east'): ('sprint3', [3]), ('sprint', 'south'): ('sprint3', [3]),
    ('sprint', 'north-east'): ('sprint3', [3]), ('sprint', 'north'): ('sprint3', [2]),               # 北第 3–4 帧手举得怪
    ('dash', 'east'): ('dash', [4]), ('dash', 'south-east'): ('dash', [4]), ('dash', 'south'): ('dash', [4]),
    ('dash', 'north-east'): ('dash', [4]), ('dash', 'north'): ('dash', [4]),
}
MIRROR_LR = {'bank_l': 'bank_r', 'bank_r': 'bank_l', 'drift_l': 'drift_r', 'drift_r': 'drift_l', 'sprint': 'sprint', 'dash': 'dash'}


def mother_shift(direction):
    """skate 母帧那次的左右挪动（脚中心 → x 34）；同一朝向的所有套都挪一样多，换套时人不左右跳。"""
    F, _ = placed_anim('skate2', direction)
    M = F[0]
    al = M[..., 3] > 0
    bot = np.where(al.any(1))[0].max()
    fx = np.where(al[bot - 2:bot + 1].any(0))[0].mean()
    return int(round(CELL / 2 - 0.5 - fx))


def align_feet(f):
    """整帧上下挪到最低一行 = 第 50 行（脚底接触线不变）。"""
    al = f[..., 3] > 0
    bot = np.where(al.any(1))[0].max()
    d = (FOOT - 1) - bot
    o = np.zeros_like(f)
    if d >= 0:
        o[d:] = f[:CELL - d]
    else:
        o[:d] = f[-d:]
    return o


def clean_specks(f):
    """只留和身体连着的：去掉 AI 顺手画的火花点、碎屑（不和最大那块相连、且少于 12 格的）。"""
    import cv2
    al = (f[..., 3] > 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(al, connectivity=8)
    main = 1 + int(np.argmax(st[1:, 4])) if n > 1 else 0
    o = f.copy()
    for i in range(1, n):
        if i != main and st[i, 4] < 12:
            o[lab == i] = 0
    # 脚边贴着鞋的白色火花点（滑轮是浅灰 b8b1a8，不会被误删）
    L = 0.2126 * o[..., 0] + 0.7152 * o[..., 1] + 0.0722 * o[..., 2]
    ys = np.where(o[..., 3].any(1))[0]
    bot = ys.max()
    spark = (o[..., 3] > 0) & (L > 225)
    spark[:bot - 5] = False
    o[spark] = 0
    return o


def pose(direction, src, idx):
    F, _ = placed_anim(src, direction)
    return align_feet(clean_specks(shx(F[idx], mother_shift(direction))))


def outer_side(f):
    """脚伸得更远的那一侧（-1 左 / +1 右）：最底下 6 行的左右两头离身体中线谁更远。"""
    al = f[..., 3] > 0
    ys = np.where(al.any(1))[0]
    bot = ys.max()
    xs = np.where(al[ys.min():ys.min() + 20].any(0))[0]
    mid = (xs.min() + xs.max()) / 2
    fx = np.where(al[bot - 5:bot + 1].any(0))[0]
    return -1 if (mid - fx.min()) >= (fx.max() - mid) else 1


def foot_jitter(f, side):
    """外侧那只脚（最底 6 行、那一侧最外 8 列）抬 1 格：蹭地 / 蹬地的抖，只动这十几个像素。"""
    o = f.copy()
    al = f[..., 3] > 0
    bot = np.where(al.any(1))[0].max()
    xs = np.where(al[bot - 5:bot + 1].any(0))[0]
    box = np.zeros(al.shape, bool)
    if side < 0:
        box[bot - 5:bot + 1, xs.min():xs.min() + 8] = True
    else:
        box[bot - 5:bot + 1, xs.max() - 7:xs.max() + 1] = True
    R = box & al
    o[R] = 0
    yy, xx = np.where(R)
    o[yy - 1, xx] = f[yy, xx]
    return o


CORE_FIX = {('drift_r', 'east'): [34.3, 32.0]}    # 压低前扑，背包在身体正中、黄铜板零散，自动找会落到腰带扣上（看图手数的 7 颗黄铜）


def core_any(f, direction):
    if direction in CORE_HIDDEN:
        return None
    full = direction == 'north'
    return core_of(f, full) or core_of(f, full, low=0.85)        # 压得很低的姿势背包也低，放宽再找一次


def make_set(kind, direction):
    """一个出图朝向的一套。返回 (帧, manifest 额外字段)。"""
    src, idx = PICK[(kind, direction)]
    if src == '@mirror':                                          # 同一朝向用另一侧那套左右翻
        fr, ex = make_set(idx, direction)
        fr = mirror_frames(fr)
        c = ex['core']
        return fr, dict(ex, core=None if c is None else [round(CELL - c[0], 1), c[1]])
    hm = HAIR_MODE[direction]
    full = direction == 'north'
    if kind.startswith('bank'):
        fr = [pose(direction, src, i) for i in idx]               # [浅倾, 全倾]
        return fr, {'fps': 14, 'loop': False, 'core': core_any(fr[-1], direction)}
    key = pose(direction, src, idx[0])
    core = CORE_FIX.get((kind, direction)) or core_any(key, direction)
    if kind.startswith('drift'):
        side = outer_side(key)
        fr = [hair_flutter3(key, t, hm) for t in range(3)]
        fr[1] = foot_jitter(fr[1], side)                         # 3 拍里外脚抖 1 拍
        return fr, {'fps': 12, 'loop': True, 'core': core}
    if kind == 'dash':
        side = outer_side(key)
        fr = [hair_flutter3(key, t, hm) for t in range(3)]
        fr[1] = foot_jitter(fr[1], side)
        return fr, {'fps': 6, 'loop': True, 'core': core}       # 一秒蹬 2 下
    if kind == 'sprint':
        hip = FOOT - 1 - 9
        (sb, eb), (sd, ed) = PUSH[direction]
        A = key
        B = compose(stretch_leg(key, hip, sb, eb), key, hip, (0, 1))     # 只在蹬地那一拍沉 1 格
        D = compose(stretch_leg(key, hip, sd, ed), key, hip, (0, 1))
        states = [A, B, A, D]
        fr = []
        for r in range(3):
            for st in states:
                fr.append(hair_flutter3(st, len(fr) % 3, hm))
        return fr, {'fps': 8, 'hold': [3, 1, 3, 1] * 3, 'loop': True, 'core': core}   # 一圈 1 秒、蹬 2 下
    raise KeyError(kind)


def build_set8(kind):
    """kind = bank_l / bank_r / drift_l / drift_r / sprint / dash。西、西南、西北取东、东南、东北那边「镜像套」的镜像。"""
    import knight_qc as QC
    fr, extra = {}, {}
    need = {kind} | ({MIRROR_LR[kind]} if MIRROR_LR[kind] != kind else set())
    got = {}
    for k in need:
        for d in GEN:
            got[(k, d)] = make_set(k, d)
    for d in GEN:
        fr[d], extra[d] = got[(kind, d)]
    for d, srcd in MIRROR.items():
        f2, e2 = got[(MIRROR_LR[kind], srcd)]
        fr[d] = mirror_frames(f2)
        c = e2['core']
        extra[d] = dict(e2, core=None if (c is None or d in CORE_HIDDEN) else [round(CELL - c[0], 1), c[1]])
    for d in DIRS8:
        q = QC.stats(fr[d]) if len(fr[d]) > 1 else QC.stats(fr[d] + fr[d])
        print(f'{kind:8s} {d:11s} 帧 {len(fr[d])}  相邻最多 {q["change_max"] * 100:4.1f}%  横晃 {q["cx_sway"]:.2f} 竖晃 {q["cy_sway"]:.2f}  '
              f'高 {q["h"]} 宽 {q["w"]} 脚底 {q["feet"]}  core {extra[d]["core"]}')
    notes = {
        'bank_l': '骑士缓转往自己左手边倾（{d}）：第 0 帧浅倾、第 1 帧全倾，不循环（播到第 1 帧停住；松手时退回第 0 帧）。',
        'bank_r': '骑士缓转往自己右手边倾（{d}）：第 0 帧浅倾、第 1 帧全倾，不循环（播到第 1 帧停住；松手时退回第 0 帧）。',
        'drift_l': '骑士急转往自己左手边甩尾（{d}）：3 帧一圈，上身不动，只有发梢飘、外侧脚 3 拍里抖 1 拍（蹭地）。火花擦痕代码加。',
        'drift_r': '骑士急转往自己右手边甩尾（{d}）：3 帧一圈，上身不动，只有发梢飘、外侧脚 3 拍里抖 1 拍（蹭地）。火花擦痕代码加。',
        'sprint': '骑士 3 档前倾滑（{d}）：12 帧 = 4 个状态（前倾母帧 → 蹬（只这一拍沉 1 格）→ 母帧 → 另一条腿蹬）停 3/1/3/1 拍、fps 8'
                  '（一圈 1 秒、蹬 2 下）× 发梢 3 帧一圈。上身不左右挪。',
        'dash': '骑士 4–5 档深蹲冲刺（{d}）：3 帧一圈 fps 6，上身不动，发梢飘、后脚 3 拍里抖 1 拍（一秒 2 下）。',
    }
    export_set(kind, fr, extra, notes[kind] + ' 西、西南、西北是东、东南、东北镜像（左右互换）。')
    rows = ring_check(fr, str(ROOT / 'review' / '美术样张' / '量产' / f'骑士_{kind}_8向一圈.png'),
                      str(ROOT / 'review' / '美术样张' / '量产' / f'骑士_{kind}_8向一圈.gif'))
    for r in rows:
        print('  一圈', r)
    return fr


def sheet_of(src_by_dir, out_png):
    """看帧用的总览：每个朝向一行，AI 动画的所有帧（已对齐、已挪到母帧位置）。"""
    from PIL import ImageDraw
    S = 3
    rows = list(src_by_dir.items())
    cw = CELL * S
    out = Image.new('RGBA', (6 * (cw + 4) + 130, len(rows) * (cw + 4)), (70, 72, 84, 255))
    dr = ImageDraw.Draw(out)
    for j, (label, (src, d)) in enumerate(rows):
        F, _ = placed_anim(src, d)
        sh = mother_shift(d)
        dr.text((4, j * (cw + 4) + 6), label, fill=(255, 255, 0))
        for i, f in enumerate(F[:6]):
            out.alpha_composite(Image.fromarray(shx(f, sh)).resize((cw, cw), Image.NEAREST), (130 + i * (cw + 4), j * (cw + 4)))
            dr.text((130 + i * (cw + 4) + 3, j * (cw + 4) + 3), str(i), fill=(0, 255, 255))
    out.convert('RGB').save(out_png)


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
    elif a[0] == 'set8':
        build_set8(a[1])
    elif a[0] == 'skate8':
        build_skate8()
    elif a[0] == 'build':
        build(a[1] if len(a) > 1 else 'east')
    else:
        raise SystemExit(__doc__)
