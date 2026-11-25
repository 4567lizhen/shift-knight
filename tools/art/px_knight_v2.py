"""骑士第四轮：黄铜机械面具 + 帧数加多（2026-11-25 Jacky：「人物动作不流畅……精灵图的帧太少了」）。

    python tools/art/px_knight_v2.py preview <朝向>           # 不花次数：把每套要交的骨架（含补间）画在新母帧上
    python tools/art/px_knight_v2.py gen <朝向> [套 ...]      # 出图（animate-with-skeleton-v3），存 production/knight_skel_v2/<朝向>/<套>/
    python tools/art/px_knight_v2.py build <朝向> [--export]  # 拼、量；--export 才写图和 manifest（编号沿用 knight_px_<套>_<朝向>）
    python tools/art/px_knight_v2.py review <朝向>            # 逐帧条 + 游戏大小的动图

做法（在第三轮 px_knight_skel 上加一层，不改它的姿势函数）：
- 母帧换成新造型（showroom/knight_mask 的 8 向，滑行姿势、同一个比例），按旧母帧的脚底和中线摆进同样大的画布，
  所以骨架（mother.json）、脚底行、68 格子里的位置全都不用重算。
- 关键姿势照旧（第三轮验证过幅度够大）；关键姿势之间按关节位置线性插出补间姿势，一起交给骨骼出图：
  滑行 / 前探 4 → 12、冲刺 3 → 9、压弯 2 → 4（从站姿起）、甩尾 起甩 1 → 2 + 压低 1 再加 3 帧发梢 / 颤动 = 6。
- 拼装同第三轮（锁色板、贴头、脚底对齐、腿上残影清理、头发飘动），只是帧数和节拍按新帧数走。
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
import px_knight_skel as KS  # noqa: E402

SHOW = P.ROOT / 'raw' / 'art' / 'pixellab' / 'showroom'
OUT2 = P.ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'knight_skel_v2'
REVIEW = P.ROOT / 'review' / '美术样张' / '骑士第四轮'
DESC = ('cartoon steampunk knight, short spiky white hair, his whole face hidden behind a smooth brass-and-iron mechanical mask with '
        'two round dark goggle lenses glowing warm orange and a small riveted breathing grille, brown leather armor with riveted steel '
        'plates, steel shoulder pads, small boxy leather backpack with a brass plate, heavy iron boots with small roller wheels, '
        'one-handed sword sheathed in a brown scabbard at his left hip, empty hands, crisp pixel art, no motion blur, no speed lines')

# ───────── 新母帧：新造型的 8 向，按旧母帧的脚底和中线摆进同样大的画布 ─────────
_old_base = KM.base_frame


def _bbox(a):
    ys, xs = np.where(a[..., 3] > 0)
    return xs.min(), ys.min(), xs.max(), ys.max()


def mask_base_frame(direction='east'):
    old = np.asarray(_old_base(direction).convert('RGBA'))
    rot = np.asarray(Image.open(SHOW / 'knight_mask' / 'rotations' / f'{direction}.png').convert('RGBA'))
    ox0, oy0, ox1, oy1 = _bbox(old)
    nx0, ny0, nx1, ny1 = _bbox(rot)
    dx = int(round((ox0 + ox1) / 2 - (nx0 + nx1) / 2))
    dy = int(oy1 - ny1)
    out = np.zeros_like(old)
    H, W = out.shape[:2]
    for y, x in zip(*np.where(rot[..., 3] > 0)):
        Y, X = y + dy, x + dx
        if 0 <= Y < H and 0 <= X < W:
            out[Y, X] = rot[y, x]
    return Image.fromarray(out)


KM.base_frame = mask_base_frame          # 第三轮的整套代码（mother80、mshift、stand_of……）都改读新造型


# ───────── 出图目录换到 v2（骨架 mother.json 仍读第三轮的：身体一样） ─────────
def load_set(kind, direction='east'):
    import glob
    d = OUT2 / direction / kind
    return [np.asarray(KM.clean_specks(np.asarray(PAL.snap(Image.open(f).convert('RGBA'), 'base'))))
            for f in sorted(glob.glob(str(d / '[0-9][0-9].png')))]


def load_poses(kind, d):
    j = json.loads((OUT2 / d / kind / 'poses.json').read_text(encoding='utf-8'))
    return j['view'], j['poses']


KS.load_set = load_set
KS.load_poses = load_poses


def expected_bottom(pose, G):
    """脚底该落在哪一行：往镜头伸的那只脚比母帧低多少，最低点就低多少（连续，不设门槛）。
    第三轮是「低 4 格以上才跟」：只有 4 个关键姿势时没事；补间以后只有伸到最远那一帧过门槛，整个人会单独沉一下。"""
    a = max(pose['LEFT LEG'][1], pose['RIGHT LEG'][1])
    return int(np.clip(round(KM.FOOT - 1 + max(0.0, a - G)), KM.FOOT - 1, KM.FOOT + 6))


KS.expected_bottom = expected_bottom


# ───────── 补间 ─────────
def lerp(a, b, t):
    return {j: tuple(float(a[j][i] + (b[j][i] - a[j][i]) * t) for i in (0, 1)) for j in KS.JOINTS}


def loop_expand(keys, n_between):
    """循环：每两个相邻关键姿势之间插 n_between 个（最后一个接回第一个）。"""
    out = []
    for i, a in enumerate(keys):
        b = keys[(i + 1) % len(keys)]
        out.append(a)
        for k in range(1, n_between + 1):
            out.append(lerp(a, b, k / (n_between + 1)))
    return out


def rest_pose(R):
    return {j: tuple(map(float, R.M[j])) for j in KS.JOINTS}


V2_KINDS = ['skate', 'sprint', 'dash', 'bank_l', 'bank_r', 'drift_l_t', 'drift_l_low', 'drift_r_t', 'drift_r_low']


def sets_v2(d):
    """朝向 d：套 -> (身体视角, 姿势列表)。关键姿势用第三轮的函数，再插补间。"""
    base = KS.sets8(d)
    out = {}
    for kind in V2_KINDS:
        view, fn = base[kind]
        R = KS.rig_of(view)
        keys = fn(R)
        if kind in ('skate', 'sprint'):
            poses = loop_expand(keys, 2)                       # 4 → 12
        elif kind == 'dash':
            poses = loop_expand(keys, 2)                       # 3 → 9
        elif kind.startswith('bank'):
            m = rest_pose(R)
            poses = [lerp(m, keys[0], 0.5), keys[0], lerp(keys[0], keys[1], 0.5), keys[1]]   # 站 → 浅倾 → 全倾
        elif kind.endswith('_t'):
            poses = [lerp(rest_pose(R), keys[0], 0.5), keys[0]]                            # 起甩先拧一半
        else:
            poses = keys
        out[kind] = (view, R, poses)
    return out


def preview(d, kinds=None):
    S = 4
    sets = sets_v2(d)
    tiles = []
    for k in (kinds or V2_KINDS):
        view, R, poses = sets[k]
        m = KS.mother80(view)
        for i, p in enumerate(poses):
            tmp = OUT2 / '_preview.png'
            tmp.parent.mkdir(parents=True, exist_ok=True)
            KS.draw_skel(m, p, tmp, S=S)
            im = Image.open(tmp).convert('RGB')
            ImageDraw.Draw(im).text((3, 3), f'{k} {i} ({view})', fill=(255, 255, 0))
            tiles.append(im)
    cols = 6
    W, H = tiles[0].size
    sheet = Image.new('RGB', (cols * (W + 4), ((len(tiles) + cols - 1) // cols) * (H + 4)), (40, 40, 48))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * (W + 4), (i // cols) * (H + 4)))
    REVIEW.mkdir(parents=True, exist_ok=True)
    sheet.save(REVIEW / f'骨架_{d}.png')
    return REVIEW / f'骨架_{d}.png'


MAX_KP = 16


def gen(kind, d, seed=7401):
    view, R, poses = sets_v2(d)[kind]
    m = KS.mother80(view)
    kps_all = [KS.kp_frac(p) for p in poses]
    chunks = [kps_all[i:i + MAX_KP] for i in range(0, len(kps_all), MAX_KP)]
    imgs = []
    for ci, kps in enumerate(chunks):
        while len(kps) < 3:
            kps = kps + [kps[-1]]
        body_ = {'description': DESC, 'action': kind.split('_')[0], 'direction': view, 'view': 'low top-down',
                 'first_frame': KS.b64(Image.fromarray(m)), 'first_frame_keypoints': KS.kp_frac(R.M),
                 'keypoints': kps, 'template_id': 'mannequin', 'seed': seed, 'no_background': True}
        r = P.call('POST', '/animate-with-skeleton-v3', body_, timeout=300)
        P.log_usage('/animate-with-skeleton-v3', {'kind': kind, 'facing': d, 'view': view, 'frames': len(kps), 'v2': True}, r,
                    f'骑士第四轮 {kind}（朝 {d}，{view} 的身体）')
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
        got = (j.get('last_response') or {}).get('images') or []
        imgs += got[:len(chunks[ci])]
    dd = OUT2 / d / kind
    dd.mkdir(parents=True, exist_ok=True)
    for f_ in dd.glob('*.png'):
        f_.unlink()
    for i, im in enumerate(imgs[:len(poses)]):
        data = im.get('base64') if isinstance(im, dict) else im
        Image.open(io.BytesIO(base64.b64decode(data))).save(dd / f'{i:02d}.png')
    (dd / 'poses.json').write_text(json.dumps({'view': view, 'facing': d, 'G': R.G, 'poses': poses}, indent=1), encoding='utf-8')
    return {'kind': kind, 'facing': d, 'frames': len(imgs), 'calls': len(chunks)}


NOTE_V2 = {
    'skate': '骑士直行滑行（{d}）：4 个关键姿势（右满蹬、右收、左满蹬、左收）各插 2 个补间，12 帧一圈。',
    'sprint': '骑士 2–3 档前探滑（{d}）：4 个关键姿势各插 2 个补间，12 帧一圈（1 秒蹬 2 下）。',
    'dash': '骑士 4–5 档冲刺（{d}）：上身压低前倾、腿低位交替，3 个关键姿势各插 2 个补间，9 帧一圈。',
    'bank_l': '骑士缓转往自己左手边压弯（{d}）：站 → 浅倾 → 全倾 4 帧，不循环（停在最后一帧；松手倒播回第 0 帧）。',
    'bank_r': '骑士缓转往自己右手边压弯（{d}）：站 → 浅倾 → 全倾 4 帧，不循环（停在最后一帧；松手倒播回第 0 帧）。',
    'drift_l': '骑士急转往自己左手边甩尾（{d}）：第 0–1 帧起甩（只播一次），2–5 帧压低横滑循环（loopFrom 2，发梢飘、一帧身体颤 1 格）。',
    'drift_r': '骑士急转往自己右手边甩尾（{d}）：第 0–1 帧起甩（只播一次），2–5 帧压低横滑循环（loopFrom 2，发梢飘、一帧身体颤 1 格）。',
}
FPS = {'skate': 14, 'sprint': 12, 'dash': 18, 'bank': 16, 'drift': 12}
# 自动找能量核找错的（落到胸口：面具是黄铜色，和背包上那块黄铜板同色）→ 用第三轮同一个关键姿势的位置（身体、姿势都一样）
KS.CORE_FORCE.update({('drift_r', 'south-east'): [34.6, 30.5], ('bank_r', 'south'): [34.9, 34.1],
                      ('drift_r', 'south'): [40.2, 34.5], ('drift_l', 'north'): [39.8, 41.2]})


def head_align(fr, poses):
    """一套循环里按头对齐：每帧头顶的行 = 骨架里鼻子的起伏（相对整套），整体高低取各帧的中位数。
    按脚对齐时 AI 画的脚和骨架差一两格就会带着整个人颠（滑行头顶在 11–16 行之间跳）；头是同一块贴回去的，最稳。"""
    tops = [int(np.where(f[..., 3].any(1))[0].min()) for f in fr]
    nose = [p['NOSE'][1] for p in poses]
    off = [t - n for t, n in zip(tops, nose)]
    ref = float(np.median(off))
    out = []
    for f, o in zip(fr, off):
        dy = int(round(ref - o))
        g = np.zeros_like(f)
        if dy > 0:
            g[dy:] = f[:-dy]
        elif dy < 0:
            g[:dy] = f[-dy:]
        else:
            g = f.copy()
        out.append(g)
    return out


def build(d, export=False):
    import px_export_showroom as EX
    place8 = KS.place8
    res, guess = {}, {}

    def gs(name, i, v):
        p, dx_, dy_ = place8.last[i]
        guess[name] = KS.backpack_guess(p, v, dx_, dy_)

    sk, v, _ = place8('skate', d, head=True)
    sk = head_align(sk, load_poses('skate', d)[1])
    gs('skate', 0, v)
    if ('skate', d) in KS.CLEAN_LEGS:
        sk = [KS.peel_legs(f) for f in sk]
    res['skate'] = (sk, {'fps': FPS['skate'], 'loop': True}, v)
    sp, v, _ = place8('sprint', d, head=True)
    sp = head_align(sp, load_poses('sprint', d)[1])
    gs('sprint', 0, v)
    if ('sprint', d) in KS.CLEAN_LEGS:
        sp = [KS.peel_legs(f) for f in sp]
    res['sprint'] = (sp, {'fps': FPS['sprint'], 'loop': True}, v)
    da, v, _ = place8('dash', d, head=True)
    da = head_align(da, load_poses('dash', d)[1])
    gs('dash', 0, v)
    if v in ('east', 'south-east', 'north-east'):
        da = [KS.hair_streak(f, t) for t, f in enumerate(da)]
    else:
        da = [KS.hair3(f, t % 3, v) for t, f in enumerate(da)]
    res['dash'] = (da, {'fps': FPS['dash'], 'loop': True}, v)
    for k in ('bank_l', 'bank_r'):
        fr, v, _ = place8(k, d, head=True, head_range=9)
        gs(k, len(fr) - 1, v)
        res[k] = (fr, {'fps': FPS['bank'], 'loop': False}, v)
    for side in ('l', 'r'):
        t2, vt, _ = place8(f'drift_{side}_t', d, head=True, head_range=9)
        lo, vl, _ = place8(f'drift_{side}_low', d)
        gs(f'drift_{side}', 0, vl)
        gl = lo[0]
        loop = [KS.hair3(gl, 0, vl), KS.tremble(KS.hair3(gl, 1, vl)), KS.hair3(gl, 2, vl), KS.hair3(gl, 1, vl)]
        res[f'drift_{side}'] = (list(t2) + loop, {'fps': FPS['drift'], 'loop': True, 'loopFrom': len(t2)}, vl)
    stand = KS.stand_of(d)
    ent = []
    for name, (fr, extra, v) in res.items():
        key = fr[-1] if name.startswith('bank') else (fr[extra.get('loopFrom', 0)] if name.startswith('drift') else fr[0])
        core = KS.CORE_FORCE.get((name, d)) if (name, d) in KS.CORE_FORCE else (None if (name, d) in KS.CORE_HIDE else
                                                                                   KS.core_view(key, v, guess=guess[name]))
        hs = [KS.hw(f) for f in fr]
        loopf = fr[extra.get('loopFrom', 0):]
        adj = [KS.iou(loopf[i], loopf[(i + 1) % len(loopf)]) for i in range(len(loopf))] if name in ('skate', 'sprint', 'dash') else []
        bots = [int(np.where(f[..., 3].any(1))[0].max()) for f in fr]
        print(f'{name:8s} 帧 {len(fr):2d} 身体 {v:10s} 高 {min(h for h, _ in hs)}–{max(h for h, _ in hs)}  '
              f'和站姿重合 {min(KS.iou(f, stand) for f in fr):.2f}  相邻 {min(adj) if adj else 0:.2f}–{max(adj) if adj else 0:.2f}  '
              f'脚底 {min(bots)}–{max(bots)}  core {core}')
        nm = f'knight_px_{name}_{KM.us(d)}'
        e = {'id': nm, 'type': 'spritesheet', 'path': f'art/characters/px/{nm}.png', 'frameWidth': KM.CELL, 'frameHeight': KM.CELL,
             'frames': len(fr), 'displayHeight': KM.CELL * 2, 'origin': [0.5, 0.75], 'pixelArt': True, 'status': 'sample',
             'note': NOTE_V2[name].format(d=d) + '（第四轮：黄铜机械面具；骨骼摆姿势 + 关节补间；同一套里头整块贴回。）'}
        e.update(extra, core=core)
        ent.append((nm, fr, e))
    if export:
        for nm, fr, e in ent:
            Image.fromarray(np.concatenate(fr, axis=1)).save(KM.ART / f'{nm}.png')
        EX.upsert([e for _, _, e in ent])
    return {nm: (fr, e) for nm, fr, e in ent}


def glide_mask(export=False):
    """停着 / 没有特殊姿势时显示的滑行图（knight_px_glide_*，9 帧，代码现在固定用第 0 帧）还是旧脸：
    不重出图，把新造型同一朝向的头（站姿里那块）逐帧贴上去（paste_head_r：先清旧头发和脸、在原头位置 ±3 格找最像的落点）。"""
    import px_export_showroom as EX
    ents = []
    for d in ('south', 'south-east', 'east', 'north-east', 'north', 'north-west', 'west', 'south-west'):
        nm = f'knight_px_glide_{KM.us(d)}'
        e = KS.manifest_entry(nm)
        fr = KS.sheet_frames(nm)
        src = KS.stand_of(d)
        out = [KS.paste_head_r(f, src) for f in fr]
        if export:
            Image.fromarray(np.concatenate(out, axis=1)).save(KM.ART / f'{nm}.png')
            e = dict(e, note=(e.get('note') or '') + '（2026-11-25 第四轮：头换成黄铜机械面具，逐帧贴新造型同一朝向的头。）')
            ents.append(e)
        yield d, fr, out
    if export:
        EX.upsert(ents)


def review(d, res):
    """逐帧条（3 倍，一行一套）+ 每套一个游戏大小（2 倍、地面色底、真实节奏）的动图。"""
    REVIEW.mkdir(parents=True, exist_ok=True)
    S = 3
    rows = []
    for nm, (fr, e) in res.items():
        tiles = []
        for f in fr:
            bg = Image.new('RGBA', (KM.CELL, KM.CELL), (58, 54, 50, 255))
            bg.alpha_composite(Image.fromarray(f))
            tiles.append(bg.resize((KM.CELL * S, KM.CELL * S), Image.NEAREST).convert('RGB'))
        row = Image.new('RGB', (len(tiles) * (KM.CELL * S + 4) + 4, KM.CELL * S + 18), (20, 20, 20))
        ImageDraw.Draw(row).text((4, 2), f'{nm}  {len(fr)} 帧  fps {e.get("fps")}', fill=(255, 220, 120))
        for i, t in enumerate(tiles):
            row.paste(t, (4 + i * (KM.CELL * S + 4), 16))
        rows.append(row)
    W = max(r.width for r in rows)
    o = Image.new('RGB', (W, sum(r.height + 4 for r in rows)), (12, 12, 12))
    y = 0
    for r in rows:
        o.paste(r, (0, y))
        y += r.height + 4
    o.save(REVIEW / f'逐帧_{d}.png')
    # 动图：所有套并排，按各自 fps 播 3 秒
    G = 2
    names = list(res)
    cellw = KM.CELL * G
    frames = []
    T = 3.0
    step = 1 / 30
    for k in range(int(T / step)):
        t = k * step
        canvas = Image.new('RGB', (len(names) * cellw, cellw), (58, 54, 50))
        for i, nm in enumerate(names):
            fr, e = res[nm]
            n = len(fr)
            idx = int(t * e.get('fps', 12))
            lf = e.get('loopFrom', 0) if e.get('loop') else None
            if lf is None:
                idx = min(idx, n - 1)
            elif idx >= n:
                idx = lf + (idx - n) % (n - lf)
            im = Image.fromarray(fr[idx]).resize((cellw, cellw), Image.NEAREST)
            canvas.paste(im, (i * cellw, 0), im)
        frames.append(canvas)
    frames[0].save(REVIEW / f'动起来_{d}.gif', save_all=True, append_images=frames[1:], duration=int(step * 1000), loop=0)
    return REVIEW / f'逐帧_{d}.png', REVIEW / f'动起来_{d}.gif'


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'preview':
        print(preview(a[1]))
    elif a[0] == 'gen':
        d = a[1]
        kinds = a[2:] or V2_KINDS
        for k in kinds:
            PR.step(f'knight_v2_{k}_{d}', 8, lambda s_, k_: gen(k_, d), k)
    elif a[0] == 'build':
        r = build(a[1], export='--export' in a)
        print(*review(a[1], r))
    elif a[0] == 'glide':                                    # glide [--export]：滑行静止图换头
        S = 4
        rows = []
        for d, old, new in glide_mask(export='--export' in a):
            for fr in (old, new):
                bg = Image.new('RGBA', (KM.CELL * 3, KM.CELL), (58, 54, 50, 255))
                for i in range(3):
                    bg.alpha_composite(Image.fromarray(np.ascontiguousarray(fr[i])), (i * KM.CELL, 0))
                rows.append(bg.resize((bg.width * S, bg.height * S), Image.NEAREST).convert('RGB'))
        W = rows[0].width
        o = Image.new('RGB', (W * 4 + 30, ((len(rows) + 3) // 4) * (rows[0].height + 6)), (12, 12, 12))
        for i, r in enumerate(rows):
            o.paste(r, ((i % 4) * (W + 10), (i // 4) * (r.height + 6)))
        REVIEW.mkdir(parents=True, exist_ok=True)
        o.save(REVIEW / '滑行静止图_换头_前后.png')
        print(REVIEW / '滑行静止图_换头_前后.png')
    elif a[0] == 'review':
        print(*review(a[1], build(a[1], export=False)))
    else:
        raise SystemExit(__doc__)
