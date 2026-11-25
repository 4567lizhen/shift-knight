"""掉落物：机械零件（2026-11-25 主线派活 ①，Jacky：「打的怪都是机械的怪，掉的应该都是些机械的部件」）。

    python tools/art/px_pickups.py            # 出四张精灵表 + 放大预览 + 自检图，写 manifest

全是代码逐像素画（11×11 太小，AI 出图控制不住）：先用形状定轮廓，再按左上来光分明暗、外圈描边，
高光带逐帧扫过（只改颜色，轮廓不动、不转）。颜色全部取自 tools/art/px_palette.json。
- pickup_px_gear / nut / bolt：11×11，4 帧 8 fps：第 0、3 帧不亮，第 1 帧高光在左上，第 2 帧高光到右下 + 边上闪一颗星。
- pickup_px_core：16×16，4 帧：黄铜大齿轮 + 中间青色发光芯（原来能量球的青，场上唯一的青），芯一呼一吸 + 高光扫过。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'public' / 'assets' / 'art' / 'fx' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '掉落物'
PAL = json.loads((ROOT / 'tools' / 'art' / 'px_palette.json').read_text(encoding='utf-8'))


def hx(s):
    s = s.lstrip('#')
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)] + [255], np.uint8)


INK = hx(PAL['base']['ink'][0])
STEEL = [hx(c) for c in PAL['enemy']['cold_steel']]            # 4b5160 69707f 8c94a2 b1b8c3
WHITE = hx(PAL['base']['hair'][0])                               # e9e2d4 近白
BRASS = [hx(c) for c in PAL['base']['brass']]                   # 6e5528 97773a c19d52 e2c27a
CYAN = [hx(c) for c in PAL['energy']['orb']]                    # 0f5e57 1fa898 2ef2d0 a3fbea
SS = 8                                                           # 画形状时的超采样倍数


def supersample(N, fn):
    """fn(x, y) → bool（以格子中心为原点、单位 = 1 像素），返回 N×N 的覆盖率。"""
    t = (np.arange(N * SS) + 0.5) / SS - N / 2
    X, Y = np.meshgrid(t, t)
    return fn(X, Y).reshape(N, SS, N, SS).mean((1, 3))


def gear_fn(r_body, r_tooth, teeth, r_hole, phase=0.0, tooth_frac=0.5):
    def f(X, Y):
        R = np.hypot(X, Y)
        A = np.arctan2(Y, X) + phase
        on_tooth = ((A / (2 * np.pi) * teeth) % 1.0) < tooth_frac
        return ((R <= r_body) | ((R <= r_tooth) & on_tooth)) & (R > r_hole)
    return f


def hex_fn(r, r_hole, rot=0.0):
    def f(X, Y):
        inside = np.ones_like(X, bool)
        for k in range(6):
            a = rot + k * np.pi / 3
            inside &= (X * np.cos(a) + Y * np.sin(a)) <= r * np.cos(np.pi / 6)
        return inside & (np.hypot(X, Y) > r_hole)
    return f


def outline(mask):
    """mask 外面贴着的一圈（4 邻接）。"""
    H, W = mask.shape
    P = np.pad(mask, 1)
    near = P[0:H, 1:W + 1] | P[2:H + 2, 1:W + 1] | P[1:H + 1, 0:W] | P[1:H + 1, 2:W + 2]
    return near & ~mask


def shade(mask, ramp, light=(-1, -1), hole=None):
    """按「离左上多近」分明暗：每个像素看它左上和右下邻居是不是空 → 亮边 / 暗边，中间用中间色。"""
    H, W = mask.shape
    out = np.zeros((H, W, 4), np.uint8)
    P = np.pad(mask, 1)
    for y in range(H):
        for x in range(W):
            if not mask[y, x]:
                continue
            ul = not P[y, x + 1] or not P[y + 1, x]          # 上 / 左挨着空：受光边
            dr = not P[y + 2, x + 1] or not P[y + 1, x + 2]  # 下 / 右挨着空：背光边
            d = (x - W / 2) + (y - H / 2)                    # 越往右下越暗
            k = 2 if d < -1 else (1 if d < 2.5 else 0)
            if ul and not dr:
                k = min(len(ramp) - 1, k + 1)
            if dr and not ul:
                k = max(0, k - 1)
            out[y, x] = ramp[k]
    if hole is not None:
        out[hole] = INK
    return out


def finish(rgba, mask_all):
    o = rgba.copy()
    o[outline(mask_all)] = INK
    return o


def glint(base, band, width=1.5, sparkle=None):
    """高光带：x + y ≈ band 的像素提亮一级、正中那条换近白；只改身体上的像素，轮廓不动。"""
    o = base.copy()
    H, W = base.shape[:2]
    ramp_all = STEEL + BRASS
    for y in range(H):
        for x in range(W):
            c = base[y, x]
            if c[3] == 0 or (c == INK).all():
                continue
            d = abs((x + y) - band)
            if d <= 0.5:
                o[y, x] = WHITE
            elif d <= width:
                for ramp in (STEEL + [WHITE], BRASS):
                    for i, rc in enumerate(ramp[:-1]):
                        if (c == rc).all():
                            o[y, x] = ramp[i + 1]
    if sparkle is not None:
        sx, sy = sparkle
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            if 0 <= sx + dx < W and 0 <= sy + dy < H:
                o[sy + dy, sx + dx] = WHITE
    return o


# ───────────────────────── 小零件（手画：9 像素太小，形状采样画出来歪） ─────────────────────────
# 自检后整体提亮一级（暗处只有一半亮，原来那档和击杀碎片一样暗）：1–4 = 69707f 8c94a2 b1b8c3 近白
LEG = {'1': STEEL[1], '2': STEEL[2], '3': STEEL[3], '4': WHITE, 'w': WHITE,
       'a': BRASS[0], 'b': BRASS[1], 'c': BRASS[2], 'd': BRASS[3], 'k': hx(PAL['base']['ink'][1])}
SMALL = {
    'gear': ['...4.3...',          # 方孔齿轮，孔里一颗黄铜轴心
             '..44433..',
             '.4443332.',
             '443dcb322',
             '.43cka32.',
             '432baa221',
             '.3332221.',
             '..32211..',
             '...2.1...'],
    'nut': ['.........',           # 平顶平底、左右尖的六角，中间方孔
            '..44443..',
            '.4441333.',
            '.43kkk32.',
            '443kkk322',
            '.43kkk22.',
            '.3331222.',
            '..33221..',
            '.........'],
    'bolt': ['.........',          # 横放：黄铜六角头（三个面）+ 带螺纹的钢杆（上下沿一格一格缺口，描边包出锯齿）
             'cdd......',
             'bdc.4.4..',
             'bdc444443',
             'bdc333332',
             'bdc.2.2..',
             'abb......',
             '.........',
             '.........'],
}


def draw_map(rows, N=11, off=1):
    img = np.zeros((N, N, 4), np.uint8)
    m = np.zeros((N, N), bool)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch != '.':
                img[y + off, x + off] = LEG[ch]
                m[y + off, x + off] = True
    return finish(img, m), m


def gear_small():
    return draw_map(SMALL['gear'])


def nut_small():
    return draw_map(SMALL['nut'])


def bolt_small():
    return draw_map(SMALL['bolt'])


def frames_small(base, sparkle_at):
    """4 帧：不亮、高光在左上、高光到右下 + 闪星、不亮。"""
    return [base, glint(base, 6), glint(base, 12, sparkle=sparkle_at), base]


# ───────────────────────── 大零件 ─────────────────────────
BIG_Q = ['.....##',                  # 大齿轮左上四分之一，左右上下镜像：上下左右 4 格宽方齿 + 四个斜角齿
         '.##..##',
         '.######',
         '..#####',
         '..#####',
         '##.####',
         '#######']


def core_big():
    N = 16
    top = [q + q[::-1] for q in BIG_Q]
    body = np.zeros((N, N), bool)
    for y, r in enumerate(top + top[::-1]):
        for x, ch in enumerate(r):
            body[y + 1, x + 1] = ch == '#'
    steel_ring = supersample(N, lambda X, Y: np.hypot(X, Y) <= 3.9) >= 0.5
    socket = supersample(N, lambda X, Y: np.hypot(X, Y) <= 2.9) >= 0.5
    img = shade(body, BRASS)                                  # 黄铜大齿轮
    sr = shade(steel_ring, STEEL[2:] + [WHITE])
    img[steel_ring] = sr[steel_ring]
    img[socket] = INK
    return img, body, socket


def core_frames():
    img, body, socket = core_big()
    N = 16
    out = []
    # 芯：3×3 / 十字，一呼一吸（暗 → 亮 → 最亮 → 亮）
    levels = [0, 1, 2, 1]
    for t, lv in enumerate(levels):
        f = img.copy()
        cy = cx = N / 2 - 0.5
        for y in range(N):
            for x in range(N):
                if not socket[y, x]:
                    continue
                r = np.hypot(x - cx, y - cy)
                if r <= 0.8:
                    f[y, x] = [CYAN[2], CYAN[3], WHITE][lv]
                elif r <= 1.7:
                    f[y, x] = [CYAN[1], CYAN[2], CYAN[3]][lv]
                elif r <= 2.5:
                    f[y, x] = [CYAN[0], CYAN[1], CYAN[2]][lv]
        f = finish(f, body)
        if t == 1:
            f = glint(f, 9, width=1.5)
        elif t == 2:
            f = glint(f, 17, width=1.5, sparkle=(12, 3))
        out.append(f)
    return out


# ───────────────────────── 导出 ─────────────────────────
def sheet(frames):
    return np.concatenate(frames, axis=1)


def zoom(a, S, bg=(58, 54, 50)):
    im = Image.new('RGBA', (a.shape[1], a.shape[0]), bg + (255,))
    im.alpha_composite(Image.fromarray(a))
    return im.resize((a.shape[1] * S, a.shape[0] * S), Image.NEAREST)


def build():
    ART.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    out = {}
    g, _ = gear_small()
    n, _ = nut_small()
    b, _ = bolt_small()
    out['gear'] = frames_small(g, (8, 2))
    out['nut'] = frames_small(n, (8, 2))
    out['bolt'] = frames_small(b, (9, 4))
    out['core'] = core_frames()
    for k, fr in out.items():
        Image.fromarray(sheet(fr)).save(ART / f'pickup_{k}.png')
    return out


def manifest():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import px_export_showroom as EX
    notes = {
        'gear': '掉落小零件：齿轮（值 1，代码在 gear / nut / bolt 里随机挑）。冷钢 + 黄铜轴心，1 像素深色描边。',
        'nut': '掉落小零件：螺母（值 1）。冷钢，孔口压暗。',
        'bolt': '掉落小零件：螺栓（值 1）。黄铜六角头 + 冷钢杆。',
        'core': '掉落大零件（值 ≥ 5，替换 orb_big）：黄铜大齿轮 + 中间青色发光芯（原来能量球的青色，场上唯一的青），芯 4 帧一呼一吸。',
    }
    ent = []
    for k in ('gear', 'nut', 'bolt', 'core'):
        N = 16 if k == 'core' else 11
        e = {'id': f'pickup_px_{k}', 'type': 'spritesheet', 'path': f'art/fx/px/pickup_{k}.png', 'frameWidth': N, 'frameHeight': N,
             'frames': 4, 'fps': 8, 'loop': True, 'displayHeight': N * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
             'note': notes[k] + ('' if k == 'core' else ' 4 帧 8 fps：第 0、3 帧不亮，第 1 帧高光在左上、第 2 帧高光到右下 + 边上闪一颗星；不转。')
                     + ' 代码画在主光照下面，本身做得偏亮。'}
        ent.append(e)
    EX.upsert(ent)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    fr = build()
    rows = [zoom(sheet(fr[k]), 12) for k in ('gear', 'nut', 'bolt', 'core')]
    W = max(r.width for r in rows)
    H = sum(r.height + 12 for r in rows)
    pv = Image.new('RGBA', (W, H), (30, 30, 30, 255))
    y = 0
    for r in rows:
        pv.alpha_composite(r, (0, y))
        y += r.height + 12
    pv.convert('RGB').save(REVIEW / '掉落物_放大.png')
    if '--manifest' in sys.argv:
        manifest()
    print('ok', REVIEW / '掉落物_放大.png')
