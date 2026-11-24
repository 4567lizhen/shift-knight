"""地牢场景改版（2026-11-24，Jacky：「场景的拼接感太严重了」）：一整张不重复的地面、沿圆弧一整条的墙、嵌在墙里的齿轮、融进地面的毒液。

    python tools/art/scene_gen.py mock            # 出一屏样张 + 齿轮转动 GIF（review/美术样张/场景改版/）

地面石头的表面纹理取自 PixelLab 出的地砖（raw/art/pixellab/production/dungeon/ 里的原件，去掉石缝后当纹理库），
石头怎么排、缝怎么走由这里随机生成，所以整张地不重复、没有格子。全部按美术像素画，颜色只用色板。只读本地文件，不联网。
"""
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'dungeon'
ART = ROOT / 'public' / 'assets' / 'art'
OUTDIR = ROOT / 'review' / '美术样张' / '场景改版'

FLOOR = ['#1e1517', '#33231f', '#3d3a3a', '#4e4a40', '#575250', '#655f52', '#75706b', '#7f7766', '#96908a']
MOSS = ['#47502f', '#626d3c']
ACID = PAL.SPEC['acid']['acid']           # 7 个绿，从深到亮
WALL = ['#1e1517', '#33231f', '#3d3a3a', '#4e4a40', '#575250', '#655f52', '#75706b']
IRON = PAL.SPEC['base']['iron']


def rgb_arr(hexes):
    return np.array([PAL.rgb(h) for h in hexes], np.uint8)


# ---------------------------------------------------------------- 纹理库：PixelLab 地砖去掉石缝后的石面细节
def texture_bank():
    bank = []
    for folder in ('floor_4100', 'slab32_5300'):
        for p in sorted((SRC / folder).glob('tile_*.png')):
            a = np.asarray(Image.open(p).convert('RGBA')).astype(np.float32)
            L = a[..., :3] @ np.array([.299, .587, .114], np.float32)
            solid = a[..., 3] > 127
            if solid.sum() < 0.8 * solid.size:
                continue
            joint = (L < np.percentile(L[solid], 18)) | ~solid
            g = np.clip(L, 0, 255).astype(np.uint8)
            fill = cv2.inpaint(g, joint.astype(np.uint8), 3, cv2.INPAINT_TELEA).astype(np.float32)
            detail = fill - cv2.blur(fill, (9, 9))          # 只要细节，不要整体明暗
            bank.append(detail / 40.0)
    return bank


def value_noise(w, h, scale, rnd):
    gw, gh = w // scale + 3, h // scale + 3
    g = np.array([[rnd.random() for _ in range(gw)] for _ in range(gh)], np.float32)
    big = cv2.resize(g, (gw * scale, gh * scale), interpolation=cv2.INTER_CUBIC)
    return big[:h, :w]


# ---------------------------------------------------------------- 地面
def make_floor(w, h, seed=1):
    """石头排成不规则的行：行高 9–13，石宽 8–24，一部分石头上下劈成两块、一部分往下多占一行；
    缝 1 像素、会随机歪 1 像素；每块石头自己一个底色 + PixelLab 纹理 + 左上亮右下暗的边；
    再加裂缝、缺角、成片的污渍、缝里的苔藓和碎石子。返回 (RGBA 图, 石头编号图)。"""
    rnd = random.Random(seed)
    bank = texture_bank()
    val = np.zeros((h, w), np.float32)          # 0..1 的明暗，最后映射到色阶
    sid = -np.ones((h, w), np.int32)            # 每个像素属于哪块石头（缝 = -1）
    stones = []
    y = 0
    taken = np.zeros((h, w), bool)
    while y < h:
        rh = rnd.randint(9, 13)
        x = -rnd.randint(0, 20)
        while x < w:
            sw = rnd.randint(8, 24)
            span = rh
            if rnd.random() < 0.12:                      # 往下多占一行：打断横缝
                span = rh + rnd.randint(9, 12)
            parts = [(y, span)]
            if span == rh and rh >= 11 and rnd.random() < 0.22:   # 上下劈成两块
                cut = rnd.randint(4, rh - 5)
                parts = [(y, cut), (y + cut, rh - cut)]
            for (py, ph) in parts:
                x0, y0 = max(x, 0), max(py, 0)
                x1, y1 = min(x + sw - 1, w), min(py + ph - 1, h)
                if x1 <= x0 or y1 <= y0:
                    continue
                region = taken[y0:y1, x0:x1]
                free = ~region
                if free.sum() < 12:
                    continue
                stones.append((x0, y0, x1, y1))
                k = len(stones) - 1
                m = np.zeros((y1 - y0, x1 - x0), bool)
                m[free] = True
                # 缺角（圆一点）
                for (cy, cx) in ((0, 0), (0, -1), (-1, 0), (-1, -1)):
                    if rnd.random() < 0.55:
                        m[cy, cx] = False
                # 缝歪 1 像素：随机让上边或下边往里缩一段
                if rnd.random() < 0.4 and m.shape[1] > 6:
                    a0 = rnd.randint(0, m.shape[1] - 4)
                    m[0, a0:a0 + rnd.randint(3, 6)] = False
                sid[y0:y1, x0:x1][m] = k
                taken[y0:y1, x0:x1] |= m
                base = 0.55 + rnd.gauss(0, 0.07)
                tex = bank[rnd.randrange(len(bank))]
                th, tw = tex.shape
                ty, tx = rnd.randint(0, th - 1), rnd.randint(0, tw - 1)
                tt = np.roll(np.roll(tex, -ty, 0), -tx, 1)
                tt = np.tile(tt, ((y1 - y0) // th + 1, (x1 - x0) // tw + 1))[:y1 - y0, :x1 - x0]
                v = base + tt * 0.12
                # 左上亮、右下暗的边（光从左上来）
                vv = np.full(m.shape, 0.0, np.float32)
                vv[:] = v
                mm = m.copy()
                up = np.zeros_like(mm); up[1:] = mm[:-1]
                left = np.zeros_like(mm); left[:, 1:] = mm[:, :-1]
                down = np.zeros_like(mm); down[:-1] = mm[1:]
                right = np.zeros_like(mm); right[:, :-1] = mm[:, 1:]
                vv[mm & ~up] += 0.10
                vv[mm & ~left] += 0.06
                vv[mm & ~down] -= 0.12
                vv[mm & ~right] -= 0.08
                # 裂缝
                if rnd.random() < 0.14 and m.shape[0] > 5 and m.shape[1] > 5:
                    cy, cx = rnd.randint(1, m.shape[0] - 2), 0
                    while 0 <= cy < m.shape[0] and cx < m.shape[1]:
                        vv[cy, cx] -= 0.28
                        cx += 1
                        cy += rnd.choice((-1, 0, 0, 1))
                # 缺一块
                if rnd.random() < 0.1 and m.shape[0] > 6 and m.shape[1] > 6:
                    vv[-3:, -3:] -= 0.3
                val[y0:y1, x0:x1][m] = vv[m]
            x += sw
        y += rh
    joint = sid < 0
    # 成片的污渍：大尺度噪声压暗
    grime = value_noise(w, h, 28, rnd)
    val -= np.clip(grime - 0.55, 0, 1) * 0.5
    # 映射到色阶：石面 2..8，缝 0..1
    ramp = rgb_arr(FLOOR)
    idx = np.clip((val * 9).astype(int), 2, 8)
    idx[joint] = np.where(grime[joint] > 0.62, 0, 1)
    out = ramp[idx]
    # 缝里的苔藓和碎石子
    moss = rgb_arr(MOSS)
    mk = joint & (grime > 0.5) & (np.random.default_rng(seed).random((h, w)) < 0.35)
    out[mk] = moss[(np.random.default_rng(seed + 1).random(mk.sum()) < 0.4).astype(int)]
    pk = joint & (np.random.default_rng(seed + 2).random((h, w)) < 0.025)
    out[pk] = rgb_arr(['#75706b'])[0]
    img = np.dstack([out, np.full((h, w), 255, np.uint8)])
    return img, sid, stones


def make_flagstones(w, h, seed=1, spacing=15):
    """不规则石板（2026-11-24 第二版；第一版按行排，看着像砖墙）：
    按 spacing 撒带抖动的种子点 → 每个像素归最近的点（cv2 距离变换带标签）→ 坐标先用噪声扭一下，石缝就不是直线；
    两成的石头和邻居并成一块大的。每块石头自己一个底色 + PixelLab 纹理 + 左上亮右下暗，再加裂缝、污渍、缝里苔藓。
    返回 (RGBA, 石头编号图, 石头外接框列表)。"""
    rnd = random.Random(seed)
    nrng = np.random.default_rng(seed)
    pad = 16
    Wp, Hp = w + 2 * pad, h + 2 * pad
    seeds = np.ones((Hp, Wp), np.uint8)
    pts = []
    for gy in range(0, Hp, spacing):
        for gx in range(0, Wp, spacing):
            x = min(Wp - 1, max(0, gx + rnd.randint(-spacing // 2 + 1, spacing // 2 - 1)))
            y = min(Hp - 1, max(0, gy + rnd.randint(-spacing // 2 + 1, spacing // 2 - 1)))
            seeds[y, x] = 0
            pts.append((x, y))
    _, lab = cv2.distanceTransformWithLabels(seeds, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    # 扭一下坐标，石缝有点弯
    nx = (value_noise(Wp, Hp, 9, rnd) - 0.5) * 5
    ny = (value_noise(Wp, Hp, 9, rnd) - 0.5) * 5
    gx, gy = np.meshgrid(np.arange(Wp, dtype=np.float32), np.arange(Hp, dtype=np.float32))
    lab = cv2.remap(lab.astype(np.float32), gx + nx, gy + ny, cv2.INTER_NEAREST, borderMode=cv2.BORDER_REPLICATE).astype(np.int32)
    lab = lab[pad:pad + h, pad:pad + w]
    # 两成的石头并到右边或下边的邻居
    uniq = np.unique(lab)
    parent = {int(u): int(u) for u in uniq}
    for u in uniq:
        if rnd.random() < 0.2:
            ys, xs = np.nonzero(lab == u)
            if len(ys) == 0:
                continue
            y0, x0 = ys.max(), xs.max()
            for (dy, dx) in ((1, 0), (0, 1)):
                yy, xx = min(y0 + dy, h - 1), min(x0 + dx, w - 1)
                v = int(lab[yy, xx])
                if v != u:
                    parent[int(u)] = v
                    break
    def find(v):
        while parent[v] != v:
            v = parent[v]
        return v
    lab = np.vectorize(find)(lab)
    # 缝：和右边或下边不是同一块的像素
    joint = np.zeros((h, w), bool)
    joint[:, :-1] |= lab[:, :-1] != lab[:, 1:]
    joint[:-1, :] |= lab[:-1, :] != lab[1:, :]
    ids = np.unique(lab)
    remap = {int(v): i for i, v in enumerate(ids)}
    sid = np.vectorize(remap.get)(lab).astype(np.int32)
    sid[joint] = -1
    val = np.zeros((h, w), np.float32)
    fine = value_noise(w, h, 3, rnd)
    speck = nrng.random((h, w))
    stones = []
    for k in range(len(ids)):
        m = sid == k
        ys, xs = np.nonzero(m)
        if len(ys) == 0:
            stones.append((0, 0, 0, 0))
            continue
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        stones.append((x0, y0, x1, y1))
        mm = m[y0:y1, x0:x1]
        base = 0.55 + rnd.gauss(0, 0.07)
        # 石面细节：细颗粒噪声 + 零星的深浅点（PixelLab 地砖当纹理时，残留的石缝直线会在石面上露出来，不用了）
        tt = (fine[y0:y1, x0:x1] - 0.5) * 0.9 + (speck[y0:y1, x0:x1] < 0.06) * -0.6 + (speck[y0:y1, x0:x1] > 0.95) * 0.5
        vv = base + tt * 0.12
        up = np.zeros_like(mm); up[1:] = mm[:-1]
        left = np.zeros_like(mm); left[:, 1:] = mm[:, :-1]
        down = np.zeros_like(mm); down[:-1] = mm[1:]
        right = np.zeros_like(mm); right[:, :-1] = mm[:, 1:]
        vv = vv + 0.10 * (mm & ~up) + 0.05 * (mm & ~left) - 0.12 * (mm & ~down) - 0.07 * (mm & ~right)
        if rnd.random() < 0.15 and mm.shape[0] > 6 and mm.shape[1] > 6:       # 裂缝
            cy, cx = rnd.randint(2, mm.shape[0] - 3), 0
            while 0 <= cy < mm.shape[0] and cx < mm.shape[1]:
                vv[cy, cx] -= 0.28
                cx += 1
                cy += rnd.choice((-1, 0, 0, 1))
        val[y0:y1, x0:x1][mm] = vv[mm]
    grime = value_noise(w, h, 30, rnd)
    val -= np.clip(grime - 0.55, 0, 1) * 0.5
    ramp = rgb_arr(FLOOR)
    idx = np.clip((val * 9).astype(int), 2, 8)
    idx[joint] = np.where(grime[joint] > 0.6, 0, 1)
    out = ramp[idx]
    moss = rgb_arr(MOSS)
    mk = joint & (grime > 0.5) & (nrng.random((h, w)) < 0.35)
    out[mk] = moss[(nrng.random(mk.sum()) < 0.4).astype(int)]
    pk = joint & (nrng.random((h, w)) < 0.02)
    out[pk] = rgb_arr(['#75706b'])[0]
    return np.dstack([out, np.full((h, w), 255, np.uint8)]), sid, stones


# ---------------------------------------------------------------- 毒液：顺着石头灌进去
def acid_mask(sid, stones, cx, cy, rx, ry, seed=1):
    """椭圆里的整块石头算淹了，再把它们之间的缝也算进去，边缘就顺着石缝走。"""
    rnd = random.Random(seed)
    h, w = sid.shape
    keep = np.zeros(len(stones), bool)
    for k, (x0, y0, x1, y1) in enumerate(stones):
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        d = ((mx - cx) / rx) ** 2 + ((my - cy) / ry) ** 2
        keep[k] = d < 1.0 - rnd.random() * 0.25
    m = np.zeros((h, w), bool)
    ok = sid >= 0
    m[ok] = keep[sid[ok]]
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).astype(bool)
    return m


def draw_acid(img, m, t=0, seed=1):
    """按离岸的远近分深浅：岸边浅，看得见泡着的石头；往里越深越亮（毒液自己发光），石头慢慢看不见。
    液面上有几道往右下慢慢漂的亮纹（光从左上来），边上零星几点泡沫，岸上的石头被浸湿发暗。"""
    a = img.copy()
    h, w = m.shape
    L = a[..., :3].astype(np.float32) @ np.array([.299, .587, .114], np.float32)
    acid = rgb_arr(ACID)
    depth = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 3)
    lo, hi = np.percentile(L[m], 5), np.percentile(L[m], 95)
    st = np.clip((L - lo) / max(hi - lo, 1), 0, 1)              # 底下石头的明暗 0..1
    vis = np.clip(1 - depth / 6, 0, 1)                          # 石头的可见度：岸边 1，深 6 像素以后 0
    level = 2.0 + np.clip(depth / 5, 0, 1.6) + (st - 0.5) * 1.4 * vis
    yy, xx = np.mgrid[0:h, 0:w]
    rng = np.random.default_rng(seed)
    noise = rng.random((h, w))
    streak = (((xx - yy * 3 + t * 2) % 37) < 1) & (((xx + t) // 5) % 3 == 0) & (depth > 2)
    level = level + streak * 1.2
    idx = np.clip(np.round(level).astype(int), 1, 5)
    foam = m & (depth <= 1.5) & (noise < 0.18)
    idx[foam] = 5
    glint = streak & (noise < 0.12)
    idx[glint] = 6
    a[m, :3] = acid[idx[m]]
    di = cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & ~m
    a[di, :3] = (a[di, :3].astype(np.float32) * 0.7).astype(np.uint8)
    # 冒泡：深处偶尔一个小圈
    ys, xs = np.nonzero(depth > 4)
    for i in range(min(3, len(ys))):
        j = (i * 7919 + t // 4 * 104729) % len(ys)
        by, bx = ys[j], xs[j]
        if (t // 4 + i) % 3 == 0:
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                a[by + dy, bx + dx, :3] = acid[6]
    return a


# ---------------------------------------------------------------- 墙：一整条沿圆弧，齿轮嵌在墙里
def rotsprite(im, deg, k=8):
    big = im.resize((im.width * k, im.height * k), Image.NEAREST).rotate(-deg, resample=Image.NEAREST)
    a = np.asarray(big)
    h, w = im.height, im.width
    c = k // 2
    core = a.reshape(h, k, w, k, 4)[:, c - 2:c + 2, :, c - 2:c + 2, :].transpose(0, 2, 1, 3, 4).reshape(h, w, 16, 4)
    keys = (core[..., 0].astype(np.int64) << 24) | (core[..., 1].astype(np.int64) << 16) | (core[..., 2].astype(np.int64) << 8) | core[..., 3]
    out = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        for x in range(w):
            vals, cnt = np.unique(keys[y, x], return_counts=True)
            v = int(vals[cnt.argmax()])
            out[y, x] = [(v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255, v & 255]
    return Image.fromarray(out, 'RGBA')


def wall_strip(length, height=96, seed=1):
    """一整条墙的展开图（还没弯）：墙身是大小不一的石块（同地面的排法，石头更大更暗），
    顶上一道压顶石、底下一道墙脚石，中间随机几道铆钉铁箍。"""
    img, sid, _ = make_floor(length, height, seed=seed + 50)
    a = img.copy()
    L = a[..., :3].astype(np.float32) @ np.array([.299, .587, .114], np.float32)
    ramp = rgb_arr(WALL)
    t = np.clip((L - 20) / 110, 0, 0.999)
    a[..., :3] = ramp[(t * len(WALL)).astype(int)]
    # 压顶石：顶上 6 行亮一档、底边一道暗线
    cap = rgb_arr(['#575250', '#655f52', '#33231f'])
    a[0:5, :, :3] = cap[0]
    a[1:3, :, :3] = cap[1]
    a[5, :, :3] = cap[2]
    # 墙脚：底下 4 行暗
    a[-4:, :, :3] = (a[-4:, :, :3].astype(np.float32) * 0.6).astype(np.uint8)
    # 铁箍：随机间距的竖铁条 + 铆钉
    rnd = random.Random(seed)
    x = rnd.randint(20, 60)
    iron = rgb_arr(IRON)
    while x < length - 6:
        a[6:-4, x:x + 4, :3] = iron[1]
        a[6:-4, x, :3] = iron[2]
        a[6:-4, x + 3, :3] = iron[0]
        for yy in range(10, height - 6, 9):
            a[yy, x + 1:x + 3, :3] = iron[4]
        x += rnd.randint(70, 140)
    return a


def bend_onto_arc(strip, canvas, cx, cy, R, x_from, x_to, foot_pad=2):
    """把展开的墙一列一列贴到圆弧上：每一列的墙脚落在这一列的圆边上（整数像素），所以墙是一整条弯的，看不出段。"""
    h = strip.shape[0]
    out = canvas
    for x in range(max(x_from, 0), min(x_to, out.shape[1])):
        dx = x - cx
        if abs(dx) >= R:
            continue
        foot = int(round(cy - math.sqrt(R * R - dx * dx))) + foot_pad
        u = (x - x_from) % strip.shape[1]
        top = foot - h
        y0, y1 = max(top, 0), min(foot, out.shape[0])
        if y1 <= y0:
            continue
        col = strip[y0 - top:y1 - top, u]
        sel = col[:, 3] > 0
        out[y0:y1, x][sel] = col[sel]
    return out


def gear_housing(gear_sheet_path, frame_w, rim_r, frames, k):
    """嵌在墙里的齿轮：圆槽（最暗）+ 齿轮第 k 帧 + 外面一圈螺栓铁框压住齿尖。"""
    sheet = Image.open(gear_sheet_path).convert('RGBA')
    g = sheet.crop(((k % frames) * frame_w, 0, (k % frames) * frame_w + frame_w, frame_w))
    S = frame_w + 12
    a = np.zeros((S, S, 4), np.uint8)
    c = (S - 1) / 2
    yy, xx = np.mgrid[0:S, 0:S]
    r = np.sqrt((yy - c) ** 2 + (xx - c) ** 2)
    ink = PAL.rgb('#1e1517')
    a[r <= rim_r + 1] = list(ink) + [255]
    a[(r <= rim_r - 2) & (r > rim_r - 10)] = list(PAL.rgb('#33231f')) + [255]   # 槽里一圈阴影
    gi = np.asarray(g)
    off = (S - frame_w) // 2
    sub = a[off:off + frame_w, off:off + frame_w]
    sel = gi[..., 3] > 0
    sub[sel] = gi[sel]
    iron = rgb_arr(IRON)
    ring = (r > rim_r - 3) & (r <= rim_r + 2)
    a[ring] = list(iron[1]) + [255]
    a[(r > rim_r - 3) & (r <= rim_r - 2)] = list(iron[3]) + [255]
    a[(r > rim_r + 1) & (r <= rim_r + 2)] = list(ink) + [255]
    for ang in range(0, 360, 20):
        bx = int(round(c + (rim_r - 0.5) * math.cos(math.radians(ang))))
        by = int(round(c + (rim_r - 0.5) * math.sin(math.radians(ang))))
        a[by, bx] = list(iron[5]) + [255]
    return a


def make_ashlar(w, h, seed=1):
    """墙身：大块方石错缝砌（行高 12–16、块宽 18–40），比地面暗；每块自己的底色、细颗粒、左上亮右下暗、缺角；
    从上往下淌的水渍（竖着拉长的噪声）；最下面几行带苔藓。返回 RGBA。"""
    rnd = random.Random(seed)
    nrng = np.random.default_rng(seed)
    val = np.full((h, w), -1.0, np.float32)
    fine = value_noise(w, h, 3, rnd)
    y = 0
    while y < h:
        rh = rnd.randint(12, 16)
        x = -rnd.randint(0, 30)
        while x < w:
            bw = rnd.randint(18, 40)
            x0, y0, x1, y1 = max(x, 0), y, min(x + bw - 1, w), min(y + rh - 1, h)
            if x1 > x0 and y1 > y0:
                m = np.ones((y1 - y0, x1 - x0), bool)
                for (cy, cx) in ((0, 0), (0, -1), (-1, 0), (-1, -1)):
                    if rnd.random() < 0.6:
                        m[cy, cx] = False
                base = 0.5 + rnd.gauss(0, 0.06)
                vv = base + (fine[y0:y1, x0:x1] - 0.5) * 0.12
                vv[0, :] += 0.09
                vv[:, 0] += 0.05
                vv[-1, :] -= 0.12
                vv[:, -1] -= 0.08
                if rnd.random() < 0.12:
                    vv[-4:, -5:] -= 0.25
                val[y0:y1, x0:x1][m] = vv[m]
            x += bw
        y += rh
    joint = val < 0
    streak = cv2.resize(nrng.random((max(h // 24, 2), max(w // 2, 2))).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    val = np.where(joint, val, val - np.clip(streak - 0.6, 0, 1) * 0.6)
    ramp = rgb_arr(WALL)
    idx = np.clip((val * len(WALL)).astype(int), 2, len(WALL) - 1)
    idx[joint] = 0
    out = ramp[idx]
    moss = rgb_arr(MOSS)
    yy = np.arange(h)[:, None] * np.ones(w)[None, :]
    mk = (yy > h - 18) & (nrng.random((h, w)) < 0.12 * (yy - (h - 18)) / 18)
    out[mk & ~joint] = moss[0]
    out[mk & joint] = moss[1]
    return np.dstack([out, np.full((h, w), 255, np.uint8)])


def sunk_gear(wall, gear_sheet, fw, frames, k, gx, gy, sink=0.38, bearing=True):
    """把齿轮「沉」进墙里：齿轮外圈往外 3 像素挖成槽（最暗，带一圈内阴影），齿轮第 k 帧画进去，
    槽的下面 sink 那一截用墙原来的石头盖回去（齿轮像从墙缝里转出来），盖口那条边上亮下暗像石台；
    轴心压一块不转的螺栓铁板（齿轮绕着它转）。wall 是 RGBA，原地改。"""
    sheet = Image.open(gear_sheet).convert('RGBA')
    g = np.asarray(sheet.crop(((k % frames) * fw, 0, (k % frames) * fw + fw, fw)))
    H, W = wall.shape[:2]
    orig = wall.copy()
    r_out = fw / 2 - 1
    c = (fw - 1) / 2
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((yy - gy) ** 2 + (xx - gx) ** 2)
    ink = np.array(PAL.rgb('#1e1517'), np.uint8)
    rec = d <= r_out + 3
    wall[rec, :3] = ink
    wall[rec & (d > r_out - 2), :3] = rgb_arr(['#33231f'])[0]
    x0, y0 = int(round(gx - c)), int(round(gy - c))
    xs0, ys0 = max(x0, 0), max(y0, 0)
    xs1, ys1 = min(x0 + fw, W), min(y0 + fw, H)
    sub = g[ys0 - y0:ys1 - y0, xs0 - x0:xs1 - x0]
    sel = sub[..., 3] > 0
    wall[ys0:ys1, xs0:xs1][sel] = sub[sel]
    lip = int(round(gy + r_out * (1 - 2 * sink)))
    cover = rec & (yy >= lip)
    wall[cover] = orig[cover]
    edge = rec & (yy == lip)
    wall[edge, :3] = rgb_arr(['#75706b'])[0]
    wall[rec & (yy == lip + 1), :3] = rgb_arr(['#33231f'])[0]
    if bearing:
        iron = rgb_arr(IRON)
        b = 7
        bx0, by0 = int(gx) - b, int(gy) - b
        wall[by0:by0 + 2 * b + 1, bx0:bx0 + 2 * b + 1, :3] = iron[1]
        wall[by0, bx0:bx0 + 2 * b + 1, :3] = iron[3]
        wall[by0:by0 + 2 * b + 1, bx0, :3] = iron[3]
        wall[by0 + 2 * b, bx0:bx0 + 2 * b + 1, :3] = ink
        wall[by0:by0 + 2 * b + 1, bx0 + 2 * b, :3] = ink
        for (dy, dx) in ((2, 2), (2, 2 * b - 2), (2 * b - 2, 2), (2 * b - 2, 2 * b - 2)):
            wall[by0 + dy, bx0 + dx, :3] = iron[5]
        wall[int(gy) - 1:int(gy) + 2, int(gx) - 1:int(gx) + 2, :3] = iron[4]
    return lip


# ---------------------------------------------------------------- 一屏样张
def stamp(canvas, a, x, y):
    h, w = a.shape[:2]
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, canvas.shape[1]), min(y + h, canvas.shape[0])
    if x1 <= x0 or y1 <= y0:
        return
    sub = a[y0 - y:y1 - y, x0 - x:x1 - x]
    sel = sub[..., 3] > 0
    canvas[y0:y1, x0:x1][sel] = sub[sel]


BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16.0


def light(canvas, lights, ambient=0.09, levels=8):
    """点光源打光，亮度分 levels 档，档和档之间用 4×4 抖点过渡（像素画的渐变做法，不出现平滑渐变也不出现硬圈）。"""
    H, W = canvas.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    dither = np.tile(BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W]
    L = np.zeros((H, W, 3), np.float32) + ambient
    for (x, y, r, col, inten) in lights:
        f = np.clip(1 - np.sqrt((xx - x) ** 2 + (yy - y) ** 2) / r, 0, 1) ** 1.4 * inten
        f = np.floor(f * levels + dither) / levels
        L += f[..., None] * np.array(col, np.float32)[None, None, :]
    L = np.minimum(L, 1.35)
    return np.clip(canvas[..., :3].astype(np.float32) * L, 0, 255).astype(np.uint8)


def mock(seed=3):
    """一屏样张（640×360 美术像素，放大 2 倍）：北墙一整条沿圆弧、齿轮沉在墙里转、不规则石板地、灌进石缝的毒液，只用点光源。
    同时出 24 帧 GIF 看动画。"""
    OUTDIR.mkdir(parents=True, exist_ok=True)
    W, H = 640, 360
    cx, cy, R = 320, 760, 620               # 场地圆心在屏幕下方：北墙横过屏幕上部，往两边弯下去
    floor, sid, stones = make_flagstones(W, H, seed=seed)
    yy, xx = np.mgrid[0:H, 0:W]
    inside = (xx - cx) ** 2 + (yy - cy) ** 2 < R ** 2
    pool = acid_mask(sid, stones, 470, 290, 75, 30, seed=seed) & inside
    pool &= ((xx - cx) ** 2 + (yy - cy) ** 2 < (R - 12) ** 2)
    WH = 260
    strip = make_ashlar(W, WH, seed=seed + 7)
    foot = lambda x: int(round(cy - math.sqrt(R * R - (x - cx) ** 2)))
    # 墙：每一列的墙脚落在这一列的圆边上，往上一直到屏幕顶
    wall = np.zeros((H, W, 4), np.uint8)
    for x in range(W):
        f = foot(x)
        top = f - WH
        y0, y1 = max(top, 0), min(f, H)
        if y1 > y0:
            wall[y0:y1, x] = strip[y0 - top:y1 - top, x]
    # 墙脚一道阴影
    for x in range(W):
        f = foot(x)
        if 0 <= f < H:
            wall[max(f - 2, 0):f, x, :3] = (wall[max(f - 2, 0):f, x, :3] * 0.6).astype(np.uint8)
    gb = ART / 'props' / 'px' / 'mach_gear_huge.png'
    gm = ART / 'props' / 'px' / 'mach_gear_mid.png'
    gears = []
    for gx, side in ((150, 1), (490, -1)):
        gy = foot(gx) - 58
        gears.append((gb, 161, gx, gy, 0.36, 1.0))
        mx = gx + side * 100
        my = gy - int(round(math.sqrt(max(127 ** 2 - 100 ** 2, 0))))
        gears.append((gm, 108, mx, my, 0.0, -79 / 53))
    outlet = np.asarray(Image.open(ART / 'props' / 'px' / 'gate_px_sewer_wall.png').convert('RGBA'))
    knight = np.asarray(Image.open(ART / 'characters' / 'px' / 'knight_px_glide_east.png').convert('RGBA').crop((0, 0, 68, 68)))
    gob = np.asarray(Image.open(ART / 'enemies' / 'px' / 'rivet_goblin.png').convert('RGBA').crop((0, 0, 56, 56)))
    frames = []
    for t in range(24):
        c = np.zeros((H, W, 4), np.uint8)
        c[..., 3] = 255
        f = draw_acid(floor, pool, t=t, seed=seed)
        c[inside] = f[inside]
        w2 = wall.copy()
        # 齿轮：先全部挖槽，再画齿轮，最后盖墙沿、压轴承（两个齿轮的槽连在一起，咬合处的齿都看得见）
        ink = np.array(PAL.rgb('#1e1517'), np.uint8)
        for (sheet, fw, gx, gy, sink, speed) in gears:
            # 齿轮挂在墙面上：后面的墙压暗当影子（往右下偏 3 像素），辐条之间还看得到墙
            d = np.sqrt((yy - gy - 3) ** 2 + (xx - gx - 3) ** 2)
            sh = d <= fw / 2 - 2
            w2[sh, :3] = (wall[sh, :3].astype(np.float32) * 0.45).astype(np.uint8)
        for (sheet, fw, gx, gy, sink, speed) in gears:
            k = int(round(t * speed)) % 24
            g = np.asarray(Image.open(sheet).convert('RGBA').crop((k * fw, 0, k * fw + fw, fw)))
            stamp(w2, g, int(round(gx - (fw - 1) / 2)), int(round(gy - (fw - 1) / 2)))
        for (sheet, fw, gx, gy, sink, speed) in gears:
            if sink <= 0:
                continue
            d = np.sqrt((yy - gy) ** 2 + (xx - gx) ** 2)
            r_out = fw / 2
            lip = int(round(gy + r_out * (1 - 2 * sink)))
            rec = d <= r_out + 2
            cover = rec & (yy >= lip)
            w2[cover] = wall[cover]
            w2[rec & (yy == lip), :3] = rgb_arr(['#75706b'])[0]
            w2[rec & (yy == lip + 1), :3] = rgb_arr(['#33231f'])[0]
        for (sheet, fw, gx, gy, sink, speed) in gears:   # 轴承铁板（不转）
            iron = rgb_arr(IRON)
            b = 6 if fw > 120 else 4
            x0, y0 = int(gx) - b, int(gy) - b
            w2[y0:y0 + 2 * b + 1, x0:x0 + 2 * b + 1, :3] = iron[1]
            w2[y0, x0:x0 + 2 * b + 1, :3] = iron[3]
            w2[y0:y0 + 2 * b + 1, x0, :3] = iron[3]
            w2[y0 + 2 * b, x0:x0 + 2 * b + 1, :3] = ink
            w2[y0:y0 + 2 * b + 1, x0 + 2 * b, :3] = ink
            for (dy, dx) in ((1, 1), (1, 2 * b - 1), (2 * b - 1, 1), (2 * b - 1, 2 * b - 1)):
                w2[y0 + dy, x0 + dx, :3] = iron[5]
        sel = w2[..., 3] > 0
        c[sel] = w2[sel]
        stamp(c, outlet, cx - outlet.shape[1] // 2, foot(cx) - outlet.shape[0] + 3)
        stamp(c, knight, 250, 205)
        for (x, y) in ((360, 190), (400, 235), (190, 170), (520, 215), (110, 250), (560, 300)):
            stamp(c, gob, x, y)
        lights = [(284, 255, 120, (1.0, 0.58, 0.25), 1.35), (cx, foot(cx) - 35, 115, (0.45, 1.0, 0.3), 0.8),
                  (470, 290, 105, (0.45, 1.0, 0.3), 0.75)]
        for i, (sheet, fw, gx, gy, sink, speed) in enumerate(gears[::2]):
            mx, my = gears[i * 2 + 1][2], gears[i * 2 + 1][3]
            px = gx + (mx - gx) * 79 / 127
            py = gy + (my - gy) * 79 / 127
            lights.append((gx, gy, 150, (1.0, 0.62, 0.3), 0.28))            # 齿轮这一片的暖光
            if (t + i * 5) % 9 < 2:
                lights.append((px, py, 70, (1.0, 0.65, 0.3), 1.0))          # 咬合处火花一闪
                for _ in range(6):
                    sx, sy = int(px + random.randint(-6, 6)), int(py + random.randint(0, 10))
                    if 0 <= sx < W and 0 <= sy < H:
                        c[sy, sx, :3] = PAL.rgb('#ffb238')
        frames.append(Image.fromarray(light(c, lights, ambient=0.07), 'RGB'))
    frames[0].resize((W * 2, H * 2), Image.NEAREST).save(OUTDIR / '样张_一屏_点光源.png')
    Image.fromarray(np.where(wall[..., 3:4] > 0, wall[..., :3], floor[..., :3]), 'RGB').resize((W * 2, H * 2), Image.NEAREST).save(OUTDIR / '样张_一屏_不打光.png')
    big = [f.resize((W * 2, H * 2), Image.NEAREST) for f in frames]
    big[0].save(OUTDIR / '样张_一屏_动起来.gif', save_all=True, append_images=big[1:], duration=120, loop=0)
    print('样张 →', OUTDIR)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) > 1 and sys.argv[1] == 'mock':
        mock()
    else:
        raise SystemExit(__doc__)
