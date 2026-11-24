"""整张地面（2026-11-24，场地半径 1400 美术像素）：不规则石板、毒液按石缝灌进去，一次烤成大图，主线直接摆，不再铺格子。

    python tools/art/scene_floor.py floor [边长=2880] [种子=11]       # 只出干地面，看效果和文件大小
    python tools/art/scene_floor.py acid <池子.json> [边长] [种子]     # 按主线给的池子位置出毒液层 + 遮罩，并把岸边浸湿画进地面

做法同 scene_gen.make_flagstones（样张已通过），只是为大图改了算法：按石头编号排序分组，一块石头只处理它自己的像素。
只读本地文件，不联网。
"""
import json
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scene_gen as S  # noqa: E402

ROOT = S.ROOT
RAW = ROOT / 'raw' / 'art' / 'scene'


def groups(lab_flat):
    """按编号把像素下标分组：返回 (编号数组, 每组的下标数组列表)。"""
    order = np.argsort(lab_flat, kind='stable')
    sl = lab_flat[order]
    cut = np.flatnonzero(np.diff(sl)) + 1
    starts = np.concatenate([[0], cut])
    ends = np.concatenate([cut, [len(sl)]])
    return sl[starts], [order[a:b] for a, b in zip(starts, ends)]


def _voronoi(w, h, spacing, rnd, pad=16):
    Wp, Hp = w + 2 * pad, h + 2 * pad
    seeds = np.ones((Hp, Wp), np.uint8)
    for gy in range(0, Hp, spacing):
        for gx in range(0, Wp, spacing):
            x = min(Wp - 1, max(0, gx + rnd.randint(-spacing // 2 + 1, spacing // 2 - 1)))
            y = min(Hp - 1, max(0, gy + rnd.randint(-spacing // 2 + 1, spacing // 2 - 1)))
            seeds[y, x] = 0
    _, lab = cv2.distanceTransformWithLabels(seeds, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    nx = (S.value_noise(Wp, Hp, 9, rnd) - 0.5) * 5
    ny = (S.value_noise(Wp, Hp, 9, rnd) - 0.5) * 5
    gx, gy = np.meshgrid(np.arange(Wp, dtype=np.float32), np.arange(Hp, dtype=np.float32))
    return cv2.remap(lab.astype(np.float32), gx + nx, gy + ny, cv2.INTER_NEAREST,
                     borderMode=cv2.BORDER_REPLICATE).astype(np.int64)[pad:pad + h, pad:pad + w]


def flagstones(w, h, seed=11, spacing=15, merge=0.2):
    """三种区域交替（大尺度噪声决定）：普通石板（间距 15）、大石板（间距 24，人走得多、磨得平）、碎石带（间距 9，裂得多）。
    区域交界处石头大小自然过渡，整张地看不出重复。"""
    rnd = random.Random(seed)
    nrng = np.random.default_rng(seed)
    labM = _voronoi(w, h, spacing, rnd)
    labB = _voronoi(w, h, 24, rnd)
    labS = _voronoi(w, h, 9, rnd)
    zone = S.value_noise(w, h, 160, rnd)
    # 按普通石板那一层的整块石头分区（取石头中心的区域值），交界就顺着石缝走，不会有一条弧线把石头切开
    idsM, grpM = groups(labM.ravel())
    zcell = np.zeros(int(labM.max()) + 1, np.float32)
    for u, idx in zip(idsM, grpM):
        zcell[u] = zone.flat[idx[len(idx) // 2]]
    zpix = zcell[labM]
    big = zpix > 0.66
    small = zpix < 0.30
    off = int(labM.max()) + 1
    lab = np.where(big, labB + off, np.where(small, labS + 2 * off + int(labB.max()) + 1, labM))
    rubble = small
    # 两成的石头并到右下的邻居（并查集，数组实现）
    ids, grp = groups(lab.ravel())
    parent = np.arange(int(lab.max()) + 1)
    for u, idx in zip(ids, grp):
        if rnd.random() < merge:
            j = idx.max()
            y0, x0 = divmod(int(j), w)
            for (dy, dx) in ((1, 0), (0, 1)):
                yy, xx = min(y0 + dy, h - 1), min(x0 + dx, w - 1)
                v = int(lab[yy, xx])
                if v != u:
                    parent[u] = v
                    break
    for _ in range(64):
        nxt = parent[parent]
        if np.array_equal(nxt, parent):
            break
        parent = nxt
    lab = parent[lab]
    joint = np.zeros((h, w), bool)
    joint[:, :-1] |= lab[:, :-1] != lab[:, 1:]
    joint[:-1, :] |= lab[:-1, :] != lab[1:, :]
    lab[joint] = -1
    ids, grp = groups(lab.ravel())
    sid = np.full((h, w), -1, np.int32)
    val = np.zeros((h, w), np.float32)
    fine = S.value_noise(w, h, 3, rnd)
    speck = nrng.random((h, w)).astype(np.float32)
    stones = []
    for u, idx in zip(ids, grp):
        if u < 0:
            continue
        k = len(stones)
        ys, xs = np.divmod(idx, w)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        stones.append((int(x0), int(y0), int(x1), int(y1)))
        sid.flat[idx] = k
        mm = np.zeros((y1 - y0, x1 - x0), bool)
        mm[ys - y0, xs - x0] = True
        base = 0.55 + rnd.gauss(0, 0.07)
        cyx = (int((y0 + y1) // 2), int((x0 + x1) // 2))
        in_rubble = bool(rubble[min(cyx[0], h - 1), min(cyx[1], w - 1)])
        f = fine[y0:y1, x0:x1]
        sp = speck[y0:y1, x0:x1]
        vv = base + ((f - 0.5) * 0.9 + (sp < 0.06) * -0.6 + (sp > 0.95) * 0.5) * 0.12
        up = np.zeros_like(mm); up[1:] = mm[:-1]
        left = np.zeros_like(mm); left[:, 1:] = mm[:, :-1]
        down = np.zeros_like(mm); down[:-1] = mm[1:]
        right = np.zeros_like(mm); right[:, :-1] = mm[:, 1:]
        vv = vv + 0.14 * (mm & ~up) + 0.07 * (mm & ~left) - 0.15 * (mm & ~down) - 0.09 * (mm & ~right)
        # 坑点：几个暗像素一小撮
        for _ in range(rnd.randint(0, 3) if min(mm.shape) >= 4 else 0):
            py, px = rnd.randint(1, mm.shape[0] - 2), rnd.randint(1, mm.shape[1] - 2)
            vv[py, px] -= 0.22
            if rnd.random() < 0.5 and px + 1 < mm.shape[1]:
                vv[py, px + 1] -= 0.15
        if rnd.random() < (0.4 if in_rubble else 0.15) and mm.shape[0] > 6 and mm.shape[1] > 6:
            cy, cx = rnd.randint(2, mm.shape[0] - 3), 0
            while 0 <= cy < mm.shape[0] and cx < mm.shape[1]:
                vv[cy, cx] -= 0.28
                cx += 1
                cy += rnd.choice((-1, 0, 0, 1))
        sub = val[y0:y1, x0:x1]
        sub[mm] = vv[mm]
    grime = S.value_noise(w, h, 30, rnd)
    val -= np.clip(grime - 0.55, 0, 1) * 0.5
    ramp = S.rgb_arr(S.FLOOR)
    idxs = np.clip((val * 9).astype(int), 2, 8)
    idxs[joint] = np.where(grime[joint] > 0.6, 0, 1)
    out = ramp[idxs]
    moss = S.rgb_arr(S.MOSS)
    mk = joint & (grime > 0.5) & (nrng.random((h, w)) < 0.35)
    out[mk] = moss[(nrng.random(int(mk.sum())) < 0.4).astype(int)]
    pk = joint & (nrng.random((h, w)) < 0.02)
    out[pk] = S.rgb_arr(['#75706b'])[0]
    return np.dstack([out, np.full((h, w), 255, np.uint8)]), sid, stones


def cmd_floor(size=2880, seed=11):
    RAW.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    img, sid, stones = flagstones(size, size, seed=seed)
    p = RAW / f'floor_{size}_{seed}.png'
    Image.fromarray(img, 'RGBA').convert('RGB').quantize(colors=64, method=Image.Quantize.MEDIANCUT,
                                                          dither=Image.Dither.NONE).save(p, optimize=True)
    np.save(RAW / f'floor_{size}_{seed}_sid.npy', sid)
    (RAW / f'floor_{size}_{seed}_stones.json').write_text(json.dumps(stones), encoding='utf-8')
    print('地面', size, '石头', len(stones), '用时', round(time.time() - t0, 1), '秒', '文件', round(p.stat().st_size / 1e6, 2), 'MB')
    return p


def cmd_acid(layout_path, size=2880, seed=11):
    """按主线的池子表（tools/acid_layout.json，美术像素、原点在场地圆心）把毒液灌进石缝：
    一块石头整块落在这个池子的椭圆们里才算淹了，再把淹了的石头之间的缝闭合进去，所以边缘顺着石缝走，而且严格在池子范围里。
    输出 acid.png（只有液体不透明，液面深浅、泡着的石头、岸边泡沫都画好）和更新后的地面（岸边一圈浸湿压暗）。"""
    import px_export_showroom as EX
    lay = json.loads(Path(layout_path).read_text(encoding='utf-8'))
    floor = np.asarray(Image.open(RAW / f'floor_{size}_{seed}.png').convert('RGBA')).copy()
    sid = np.load(RAW / f'floor_{size}_{seed}_sid.npy')
    c0 = size // 2
    acid_rgba = np.zeros_like(floor)
    total = 0
    for pool in lay['pools']:
        reach = pool['reach'] + 12
        x0, x1 = int(c0 + pool['x'] - reach), int(c0 + pool['x'] + reach) + 1
        y0, y1 = int(c0 + pool['y'] - reach), int(c0 + pool['y'] + reach) + 1
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size), min(y1, size)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        union = np.zeros(yy.shape, bool)
        for b in pool['blobs']:
            union |= ((xx - (c0 + b['x'])) / b['rx']) ** 2 + ((yy - (c0 + b['y'])) / b['ry']) ** 2 < 1
        s = sid[y0:y1, x0:x1]
        ok = s >= 0
        m = np.zeros(yy.shape, bool)
        for k in np.unique(s[ok & union]):
            st = s == k
            if union[st].all():                       # 整块石头都在池子里
                m |= st
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).astype(bool) & union
        if not m.any():
            # 池子太小、一块整石头都装不下：退一步，中心落在池子里的石头算淹
            for k in np.unique(s[ok & union]):
                st = s == k
                ys, xs = np.nonzero(st)
                if union[int(ys.mean()), int(xs.mean())]:
                    m |= st
            m &= union
        crop = floor[y0:y1, x0:x1]
        a = S.draw_acid(crop, m, t=0, seed=seed + pool['id'])
        acid_rgba[y0:y1, x0:x1][m] = a[m]
        acid_rgba[y0:y1, x0:x1][m, 3] = 255
        wet = ~m & np.any(a[..., :3] != crop[..., :3], axis=-1)    # 岸边浸湿压暗的那圈画回地面
        crop[wet] = a[wet]
        total += int(m.sum())
    ART = S.ART / 'tiles' / 'px'
    Image.fromarray(acid_rgba, 'RGBA').save(ART / 'acid_full.png', optimize=True)
    Image.fromarray(floor, 'RGBA').convert('RGB').quantize(colors=64, method=Image.Quantize.MEDIANCUT,
                                                            dither=Image.Dither.NONE).save(ART / 'floor_full.png', optimize=True)
    EX.upsert([{'id': 'acid_px_full', 'type': 'image', 'path': 'art/tiles/px/acid_full.png', 'displayHeight': size * 2,
                'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                'note': f'毒液层（{size}×{size} 美术像素，和整张地面同大同对齐）。只有液体像素不透明（alpha 255），其余全透明；'
                        'alpha ≥ 128 就是毒液（判定）。按 tools/acid_layout.json 的 36 个池子、顺着石缝灌的，严格在池子椭圆里。'
                        '液面深浅、泡着的石头、岸边泡沫已画好，流动的光、倒影、波纹由代码加。叠在地面上面。'}])
    print('毒液像素', total, '个，池子', len(lay['pools']))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'floor':
        cmd_floor(int(a[1]) if len(a) > 1 else 2880, int(a[2]) if len(a) > 2 else 11)
    elif a and a[0] == 'acid':
        cmd_acid(a[1], int(a[2]) if len(a) > 2 else 2880, int(a[3]) if len(a) > 3 else 11)
    else:
        raise SystemExit(__doc__)
