"""整张地面（2026-11-24，场地半径 1400 美术像素）：不规则石板、毒液按石缝灌进去，一次烤成大图，主线直接摆，不再铺格子。

    python tools/art/scene_floor.py floor [边长=2880] [种子=11]       # 只出干地面，看效果和文件大小
    python tools/art/scene_floor.py acid <池子.json> [边长] [种子]     # 按主线给的池子位置出毒液层 + 遮罩，并把岸边浸湿画进地面

做法同 scene_gen.make_flagstones（样张已通过），只是为大图改了算法：按石头编号排序分组，一块石头只处理它自己的像素。
只读本地文件，不联网。
"""
import json
import math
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


R_FOOT = 1403            # 墙脚半径（美术像素）
GATE_ANGLES = (-90, -30, -150, 30, 90, 150)


def decorate_edge(floor, sid, size, seed, acid_mask, lay, band=18):
    """墙和地的衔接（Jacky：「让这个墙和地面衔接的这个部分更加自然」）：沿墙脚一圈往里 band 像素——
    越靠墙越潮（压暗）、墙根长苔藓、散着碎石子（亮一点的小块 + 右下一个暗像素当影子）、隔一段一小摊积水（顺着石头的形状，
    暗、上沿一条亮边）；正北出口脚下，绿色污泥顺着石缝渗开一片（只是染色，不伤人）。floor 原地改，返回积水遮罩（RGBA）。"""
    rnd = random.Random(seed + 100)
    nrng = np.random.default_rng(seed + 100)
    c0 = size // 2
    yy, xx = np.mgrid[0:size, 0:size]
    wx, wy = xx - c0, yy - c0
    r = np.sqrt(wx.astype(np.float32) ** 2 + wy.astype(np.float32) ** 2)
    dist = R_FOOT - r
    zone = (dist >= -2) & (dist < band)
    ang = np.degrees(np.arctan2(wy, wx))
    joint = sid < 0
    noise = S.value_noise(size, size, 7, rnd)
    # 1) 潮：越靠墙越暗，带一点斑驳
    f = np.clip(dist / band, 0, 1)
    damp = zone & (noise > 0.25 + 0.5 * f)
    floor[damp, :3] = (floor[damp, :3].astype(np.float32) * (0.62 + 0.3 * f[damp, None])).astype(np.uint8)
    # 2) 苔藓：墙根 8 像素以内，石头上一撮一撮，缝里更多
    moss = S.rgb_arr(S.MOSS)
    mk = zone & (dist < 9) & (noise > 0.55) & (nrng.random((size, size)) < np.where(joint, 0.7, 0.35) * (1 - dist / 9).clip(0, 1))
    floor[mk, :3] = moss[(nrng.random(int(mk.sum())) < 0.45).astype(int)]
    # 3) 积水：沿墙每隔一段，挑墙根附近几块石头灌成一小摊（避开出入口和毒液）
    water = np.zeros((size, size), bool)
    circ = 2 * math.pi * R_FOOT
    n = int(circ / 210)
    for i in range(n):
        a = 360 * i / n + rnd.uniform(-8, 8) - 180
        if any(abs(((a - g) + 180) % 360 - 180) < 6 for g in GATE_ANGLES):
            continue
        if rnd.random() < 0.35:
            continue
        rr = R_FOOT - rnd.uniform(6, 12)
        px, py = c0 + rr * math.cos(math.radians(a)), c0 + rr * math.sin(math.radians(a))
        rx, ry = rnd.uniform(10, 22), rnd.uniform(5, 9)
        x0, x1 = int(px - rx - 2), int(px + rx + 3)
        y0, y1 = int(py - ry - 2), int(py + ry + 3)
        sub_s = sid[y0:y1, x0:x1]
        sy, sx = np.mgrid[y0:y1, x0:x1]
        ell = ((sx - px) / rx) ** 2 + ((sy - py) / ry) ** 2 < 1
        m = np.zeros(ell.shape, bool)
        for k in np.unique(sub_s[(sub_s >= 0) & ell]):
            st = sub_s == k
            ys, xs2 = np.nonzero(st)
            if ell[int(ys.mean()), int(xs2.mean())]:
                m |= st
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).astype(bool)
        m &= ~acid_mask[y0:y1, x0:x1]
        water[y0:y1, x0:x1] |= m
    wl = S.rgb_arr(['#1e1517', '#33231f', '#3d3a3a', '#4e4a40'])
    L = floor[..., :3].astype(np.float32) @ np.array([.299, .587, .114], np.float32)
    lv = np.clip(((L - 40) / 60 * 3).astype(int), 0, 3)
    floor[water, :3] = wl[lv[water]]
    er = cv2.erode(water.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    top_edge = water & ~er & np.roll(~water, 1, axis=0)
    floor[top_edge, :3] = S.rgb_arr(['#75706b'])[0]
    # 4) 碎石子：沿墙撒，越靠墙越密
    light = S.rgb_arr(['#7f7766', '#96908a', '#655f52'])
    ink = S.rgb_arr(['#1e1517'])[0]
    for _ in range(int(circ / 4)):
        a = rnd.uniform(-math.pi, math.pi)
        d = min(rnd.expovariate(1 / 4.5), band - 1)
        rr = R_FOOT - 1 - d
        px, py = int(round(c0 + rr * math.cos(a))), int(round(c0 + rr * math.sin(a)))
        if water[py, px] or acid_mask[py, px]:
            continue
        sz = rnd.choice((1, 1, 2, 2, 3))
        col = light[rnd.randrange(3)]
        floor[py:py + sz, px:px + sz, :3] = col
        floor[py + sz, px + 1:px + sz + 1, :3] = ink
    # 5) 正北出口脚下：绿色污泥顺着石缝渗开（只染色）
    acid = S.rgb_arr(S.ACID)
    ox, oy = c0, c0 - R_FOOT
    d2 = np.sqrt((xx - ox) ** 2 / 1.0 + ((yy - oy) * 1.8) ** 2)
    seep = (d2 < 46) & (yy >= oy - 2) & (r <= R_FOOT + 1)
    js = seep & joint & (nrng.random((size, size)) < (1 - d2 / 46).clip(0, 1) * 1.3)
    floor[js, :3] = acid[np.where(d2[js] < 18, 3, 2)]
    ss = seep & ~joint & (d2 < 30) & (nrng.random((size, size)) < 0.5)
    floor[ss, :3] = (floor[ss, :3].astype(np.float32) * np.array([0.6, 0.85, 0.55])).astype(np.uint8)
    out = np.zeros((size, size, 4), np.uint8)
    out[water] = [40, 60, 70, 255]
    print('积水像素', int(water.sum()))
    return out


def paint_rim(floor, size, seed, r_in=R_FOOT, width=28):
    """东、西、南三面的矮墙改成一整圈压顶石，直接画进地面图（Jacky：墙不要一个个长方形堆起来）：
    r_in..r_in+width 之间按角度切成一块块石头（弧长 14–30 像素），里外两层；每块自己的明暗，靠场内那一边亮（上沿），
    外沿暗；缝是径向和环向的 1 像素；圈外全黑。北边 ±55° 被高墙盖住，画了也看不见。floor 原地改。"""
    rnd = random.Random(seed + 200)
    c0 = size // 2
    yy, xx = np.mgrid[0:size, 0:size]
    wx, wy = (xx - c0).astype(np.float32), (yy - c0).astype(np.float32)
    r = np.sqrt(wx ** 2 + wy ** 2)
    ang = (np.degrees(np.arctan2(wy, wx)) + 360) % 360
    ring = (r >= r_in) & (r < r_in + width)
    split = r_in + width * 0.45
    ramp = S.rgb_arr(S.WALL)
    out_val = np.zeros((size, size), np.float32)
    jt = np.zeros((size, size), bool)
    for layer, (ra, rb) in enumerate(((r_in, split), (split, r_in + width))):
        sel = ring & (r >= ra) & (r < rb)
        circ = 2 * math.pi * (ra + rb) / 2
        cuts, a = [], rnd.uniform(0, 1)
        while a < 360:
            cuts.append(a)
            a += 360 * rnd.uniform(14, 30) / circ
        cuts = np.array(cuts)
        seg = np.searchsorted(cuts, ang[sel]) % len(cuts)
        tones = np.array([0.5 + rnd.gauss(0, 0.07) for _ in cuts], np.float32)
        v = tones[seg]
        rr = r[sel]
        v = v + 0.10 * (rr < ra + 1.5) - 0.12 * (rr > rb - 1.5)        # 靠场内的上沿亮、外沿暗
        out_val[sel] = v
        d_cut = np.min(np.abs(((ang[sel][:, None] - cuts[None, :]) + 180) % 360 - 180), axis=1) * np.pi / 180 * rr
        j = np.zeros(sel.sum(), bool)
        j |= d_cut < 0.7
        j |= np.abs(rr - ra) < 0.7
        jt[sel] = j
    fine = S.value_noise(size, size, 3, rnd)
    out_val = out_val + (fine - 0.5) * 0.06
    idx = np.clip((out_val * len(S.WALL)).astype(int), 2, len(S.WALL) - 1)
    floor[ring, :3] = ramp[idx[ring]]
    floor[ring & jt, :3] = ramp[0]
    floor[r >= r_in + width, :3] = ramp[0]
    floor[r >= r_in + width + 1, :3] = 0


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
    water = decorate_edge(floor, sid, size, seed, acid_rgba[..., 3] > 0, lay)
    paint_rim(floor, size, seed)
    ART = S.ART / 'tiles' / 'px'
    Image.fromarray(water, 'RGBA').save(ART / 'water_full.png', optimize=True)
    EX.upsert([{'id': 'water_px_full', 'type': 'image', 'path': 'art/tiles/px/water_full.png', 'displayHeight': size * 2,
                'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                'note': f'墙脚积水的遮罩（{size}×{size}，和地面同对齐）：不透明的像素是积水（已经画进地面图了，这张只给代码做倒影 / 波纹用），'
                        '不伤人。'}])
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
