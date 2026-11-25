"""村庄教学关的地上标记（2026-11-25 主线派活，替换代码画的点圈）：转向目标的小旗杆（飘 + 骑士穿过时倒下）、泥地上的白粉圈。

    python tools/art/px_tut_markers.py [--manifest]

尺寸照 src/data/tutorial.ts：转向目标圈半径 70 屏幕像素（= 35 美术像素），出口圈 90（= 45）；旗色照 marker.flag / flagDim，白粉照 marker.chalk。
都是代码一帧帧画的：旗面每帧按这一帧的风重新算每一列的上下沿（波从旗杆往旗尖走），倒下时每帧按这一帧的角度重新画杆和旗（不是拿一张图转）。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_palette as PAL  # noqa: E402
import px_village as V  # noqa: E402

ART = V.ART
INK = '#2f271a'
FLAGS = {   # 名字: (主色, 背光 / 褶子, 受光)
    'flag': ('#d8402a', '#9a2e1c', '#ee6a48'),          # 现在要去的目标（tutorial.ts marker.flag）
    'flag_dim': ('#7a4a3a', '#5a3428', '#94604c'),      # 后面的目标（marker.flagDim）
}
W, H = 48, 58               # 杆脚下面留 18 行：倒地后旗平摊在杆的南边（画面下方）
FOOT = (10, 39)            # 杆脚
POLE_L = 30                # 杆露出地面多长
FLAG_L, FLAG_H = 15, 9     # 旗面长、旗根高
N_WAVE = 6


def hx(h, a=255):
    return np.array(list(PAL.rgb(h)) + [a], np.uint8)


def ring_out(m):
    return V.ring_out_(m)


def pole_pts(theta, L=POLE_L):
    """杆从杆脚往上，向右倒 theta（0 = 竖直）。返回从脚到顶的像素点。"""
    fx, fy = FOOT
    tx, ty = fx + L * np.sin(theta), fy - L * np.cos(theta)
    n = int(max(abs(tx - fx), abs(ty - fy))) + 1
    return [(int(round(fx + (tx - fx) * i / n)), int(round(fy + (ty - fy) * i / n))) for i in range(n + 1)]


def draw_pole(img, theta):
    """细木杆：两格宽（受光一格浅、背光一格深），顶上一颗黄铜小圆头；单独描一圈墨线。"""
    lay = np.zeros_like(img)
    pts = pole_pts(theta)
    nx, ny = np.cos(theta), np.sin(theta)               # 杆的法向（朝右下 = 背光那边）
    for (x, y) in pts:
        lay[y, x] = hx(V.WOOD['l'])
        X, Y = int(round(x + nx)), int(round(y + ny))
        if 0 <= X < W and 0 <= Y < H and lay[Y, X, 3] == 0:
            lay[Y, X] = hx(V.WOOD['d1'])
    tx, ty = pts[-1]
    for dx, dy, c in ((0, -1, '#e9b64a'), (1, -1, '#c08f2e'), (0, 0, '#c08f2e'), (1, 0, '#8e6a24')):
        X, Y = tx + dx, ty + dy
        if 0 <= X < W and 0 <= Y < H:
            lay[Y, X] = hx(c)
    m = lay[..., 3] > 0
    lay[ring_out(m)] = hx(INK)
    a = lay[..., 3] > 0
    img[a] = lay[a]
    return pts


def draw_flag(img, cols, t, theta=0.0, limp=0.0):
    """旗面：挂在杆顶往下 1 格那段，朝右飘。每一列：中线 = 旗根中点 + 波（从旗杆往旗尖走，越往尖摆得越大）+ 下垂；
    半高从旗根的 FLAG_H/2 收到旗尖 0。limp（0–1）= 倒下时旗没风、软塌塌地往杆身方向贴。"""
    base, dark, lit = (hx(c) for c in cols)
    pts = pole_pts(theta)
    top = pts[-2] if len(pts) > 2 else pts[-1]
    # 旗根沿着杆：旗根上端 = 杆顶下 1 格，下端 = 往杆脚方向 FLAG_H 格
    ux, uy = np.sin(theta), -np.cos(theta)               # 杆的方向（往上）
    px_, py_ = np.cos(theta), np.sin(theta)              # 垂直于杆、朝右
    lay = np.zeros_like(img)
    cx0, cy0 = top[0] - ux * (FLAG_H / 2 + 1), top[1] - uy * (FLAG_H / 2 + 1)
    for c in range(FLAG_L + 1):
        f = c / FLAG_L
        wave = (1 - limp) * 1.8 * np.sin(2 * np.pi * (f * 0.9) - t) * f
        droop = (1.2 + 5.0 * limp) * f * f
        hh = (FLAG_H / 2) * (1 - f) + 0.5
        # 这一列在旗面坐标里的中心：沿「垂直于杆」走 c 格，再沿杆的反方向（往下）垂 droop、加 wave
        mx = cx0 + px_ * c - ux * (wave + droop)
        my = cy0 + py_ * c - uy * (wave + droop)
        slope = (1 - limp) * 1.8 * np.cos(2 * np.pi * (f * 0.9) - t) * f
        for s in np.arange(-hh, hh + 0.01, 0.5):
            X, Y = int(round(mx - ux * s)), int(round(my - uy * s))
            if 0 <= X < W and 0 <= Y < H:
                if s > hh - 1.0:
                    col = lit if slope < 0.3 else base               # 上沿一条受光
                else:
                    col = dark if slope > 0.6 else base              # 往下翻的那段是褶子、暗
                lay[Y, X] = col
    m = lay[..., 3] > 0
    lay[ring_out(m)] = hx(INK)
    a = lay[..., 3] > 0
    img[a] = lay[a]


def flutter(name):
    out = []
    for k in range(N_WAVE):
        img = np.zeros((H, W, 4), np.uint8)
        draw_flag(img, FLAGS[name], 2 * np.pi * k / N_WAVE)
        draw_pole(img, 0.0)
        out.append(img)
    return out


FALL = [(0.42, 0.25), (0.95, 0.55), (1.38, 0.85), (np.pi / 2, 1.0)]   # (杆倒下的角度, 旗软塌的程度)


def fall(name):
    """骑士穿过：杆往右倒，4 帧（约 24° → 54° → 79° → 平躺在地上，落地那帧扬起一点土）。旗跟着没了风、软塌塌地贴着杆。"""
    out = []
    rng = np.random.default_rng(5)
    for i, (th, limp) in enumerate(FALL):
        img = np.zeros((H, W, 4), np.uint8)
        draw_flag(img, FLAGS[name], 1.0, theta=th, limp=limp)
        draw_pole(img, th)
        if i == len(FALL) - 1:                                       # 落地：杆两边扬起几颗土
            for _ in range(10):
                x = int(rng.integers(FOOT[0] + 4, FOOT[0] + POLE_L + 2))
                y = FOOT[1] - int(rng.integers(1, 4))
                if 0 <= x < W and img[y, x, 3] == 0:
                    img[y, x] = hx(['#e4a05a', '#d29354', '#edab63'][int(rng.integers(0, 3))])
        out.append(img)
    return out


# ───────────────────────── 白粉圈：泥地上用白灰撒的一圈（手画的不匀：粗细、浓淡一圈圈变，有断口、外面有零星粉点） ─────────────────────────
CHALK = ['#f4efe0', '#e8dcc0', '#fbf8ee']      # 主色（tutorial.ts marker.chalk）、薄处（透出土色）、厚处


def chalk_ring(R, seed=3):
    rng = np.random.default_rng(seed)
    S = int(2 * R + 12)
    c = S / 2 - 0.5
    yy, xx = np.mgrid[:S, :S].astype(float)
    ang = np.arctan2(yy - c, xx - c)
    r = np.hypot(xx - c, yy - c)
    wob = np.zeros_like(ang)
    for f, a in ((2, 0.9), (5, 0.6), (11, 0.35)):
        wob += a * np.sin(f * ang + rng.uniform(0, 2 * np.pi))
    width = 1.6 + 0.7 * np.sin(3 * ang + rng.uniform(0, 6)) + 0.4 * np.sin(7 * ang + 1)
    d = np.abs(r - (R + wob))
    ring = d < width / 2 + 0.35
    # 一两处断口（撒白灰时手抬起来了）
    for a0 in rng.uniform(-np.pi, np.pi, 2):
        gap = np.abs(np.angle(np.exp(1j * (ang - a0)))) < rng.uniform(0.06, 0.11)
        ring &= ~gap
    img = np.zeros((S, S, 4), np.uint8)
    dens = V.value_noise(S, S, 5, rng)
    main, thin, thick = (hx(h) for h in CHALK)
    img[ring] = main
    img[ring & (dens < 0.33)] = thin
    img[ring & (dens > 0.72) & (d < width / 2 - 0.3)] = thick
    # 薄处缺几颗（透出地面）
    holes = ring & (rng.random((S, S)) < 0.08)
    img[holes] = 0
    # 圈外零星粉点（越远越少）
    near = (~ring) & (d < 4.5) & (rng.random((S, S)) < 0.10 * np.clip(1 - d / 4.5, 0, 1) * 2)
    img[near] = hx(CHALK[1], 200)
    return img


def build(manifest=False):
    import px_export_showroom as EX
    ART.mkdir(parents=True, exist_ok=True)
    ents = []
    got = {}
    org = [round((FOOT[0] + 0.5) / W, 4), round((FOOT[1] + 1) / H, 4)]
    for nm, zh in (('flag', '现在要去的（红）'), ('flag_dim', '后面的（暗红）')):
        fl = flutter(nm)
        fa = fall(nm)
        Image.fromarray(np.concatenate(fl, axis=1)).save(ART / f'tut_{nm}.png')
        Image.fromarray(np.concatenate(fa, axis=1)).save(ART / f'tut_{nm}_fall.png')
        got[nm] = (fl, fa)
        ents.append({'id': f'village_px_tut_{nm}', 'type': 'spritesheet', 'path': f'art/village/px/tut_{nm}.png', 'frameWidth': W,
                     'frameHeight': H, 'frames': len(fl), 'fps': 8, 'loop': True, 'displayHeight': H * 2, 'origin': org,
                     'pixelArt': True, 'status': 'sample', 'ground': [FOOT[0] + 0.5, FOOT[1] - 0.5, 3, 1.5],
                     'note': f'转向目标的小旗杆，{zh}，飘 {len(fl)} 帧循环：插在地上的细木杆（露出地面 {POLE_L}、顶上黄铜小圆头），三角旗往右飘；'
                             '每帧按这一帧的风重新算旗面每一列的上下沿（波从旗杆往旗尖走，越往尖摆得越大），上沿一条受光、往下翻的褶子暗。'
                             '锚点 = 杆脚；插在白粉圈正中。旗朝右，目标在左边时可以水平翻转。'})
        ents.append({'id': f'village_px_tut_{nm}_fall', 'type': 'spritesheet', 'path': f'art/village/px/tut_{nm}_fall.png', 'frameWidth': W,
                     'frameHeight': H, 'frames': len(fa), 'fps': 14, 'loop': False, 'displayHeight': H * 2, 'origin': org,
                     'pixelArt': True, 'status': 'sample',
                     'note': f'骑士穿过时旗杆倒下，{len(fa)} 帧（杆往右倒约 24° → 54° → 79° → 平躺在地上，落地那帧扬起几颗土；旗没了风、软塌塌地贴着杆）。'
                             '每帧按这一帧的角度重新画杆和旗，不是拿一张图转。和飘的那套同帧大小、同锚点；播完停在最后一帧（或淡出）。骑士从右往左穿过就水平翻转。'})
    for R, zh, key in ((35, '转向目标（tutorial.ts waypointR 70 屏幕像素）', 'chalk_ring'), (45, '北门出口（exitR 90）', 'chalk_ring_exit')):
        im = chalk_ring(R, seed=3 if R == 35 else 8)
        Image.fromarray(im).save(ART / f'tut_{key}.png')
        got[key] = im
        ents.append({'id': f'village_px_tut_{key}', 'type': 'image', 'path': f'art/village/px/tut_{key}.png', 'width': im.shape[1],
                     'height': im.shape[0], 'displayHeight': im.shape[0] * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                     'layer': 'ground', 'radius': R,
                     'note': f'泥地上用白灰撒的一圈，半径 {R} 美术像素 = {2 * R} 屏幕像素，{zh}。手撒的不匀：粗细、浓淡一圈圈变（1–3 格宽），'
                             '有一两处断口、薄处透出地面几颗，圈外零星粉点。透明底，贴在泥地上、所有物件下面；锚点 = 圆心。'
                             '要闪 / 淡入淡出用透明度做；骑士走过后可以把透明度降到 0.4 表示「已经过了」。'})
    if manifest:
        EX.upsert(ents)
    print('登记', [e['id'] for e in ents])
    return got


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    build(manifest='--manifest' in sys.argv)
