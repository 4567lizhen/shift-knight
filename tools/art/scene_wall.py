"""地牢场景改版第二步（2026-11-24，Jacky：齿轮要是墙面的一部分，下水道口也要完全融进墙面）。

    python tools/art/scene_wall.py mock2      # 齿轮和出口砌进墙里的样张（review/美术样张/场景改版/样张2_*）

齿轮做成实心铁盘，嵌在墙上一圈拱石里（拱石和墙是同一种石头），齿在石圈上刻出的槽里转；几个齿轮的石圈连成一片，
咬合处共用一道槽。下水道口是墙上直接开的圆洞，拱石同墙，几根铁栅，污水顺着墙面淌到地上。只读本地文件，不联网。
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_palette as PAL  # noqa: E402
import scene_gen as S  # noqa: E402

rgb_arr = S.rgb_arr
ART, OUTDIR = S.ART, S.OUTDIR
WALL, ACID, IRON = S.WALL, S.ACID, S.IRON


def stone_ring(wall, cx, cy, r_in, r_out, nseg, seed=1, ramp=WALL):
    """在墙上砌一圈拱石：r_in..r_out 之间按 nseg 块分，块间是径向的缝，每块自己的明暗，上半圈亮一点（光从上来），
    里外两圈也是缝。wall 原地改，返回这一圈的遮罩。"""
    rnd = random.Random(seed)
    H, W = wall.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    ang = (np.degrees(np.arctan2(yy - cy, xx - cx)) + 360) % 360
    ring = (d >= r_in) & (d < r_out)
    cuts = np.array(sorted((i * 360 / nseg + rnd.uniform(-4, 4)) % 360 for i in range(nseg)))
    seg = np.searchsorted(cuts, ang) % nseg
    tones = np.array([0.52 + rnd.gauss(0, 0.06) for _ in range(nseg)], np.float32)
    val = tones[seg] + 0.10 * (-np.sin(np.radians(ang)))
    val = val + np.where(d < r_in + 1.5, 0.08, 0) - np.where(d > r_out - 1.5, 0.08, 0)
    rr = rgb_arr(ramp)
    idx = np.clip((val * len(ramp)).astype(int), 2, len(ramp) - 1)
    jt = np.zeros_like(ring)
    for c in cuts:
        dd = np.abs(((ang - c) + 180) % 360 - 180) * np.pi / 180 * d
        jt |= dd < 0.7
    jt |= (np.abs(d - r_in) < 0.7) | (np.abs(d - (r_out - 1)) < 0.7)
    wall[ring, :3] = rr[idx[ring]]
    wall[ring & jt, :3] = rr[0]
    return ring


_GEAR_CACHE = {}


def solid_gear_frame(sheet, fw, k):
    """齿轮第 k 帧，辐条之间填上暗铁板，变成实心盘（砌在墙里的是实心盘，不是镂空的轮子），盘上一圈铆钉跟着转。"""
    key = (str(sheet), fw, k)
    if key in _GEAR_CACHE:
        return _GEAR_CACHE[key]
    g = np.asarray(Image.open(sheet).convert('RGBA').crop((k * fw, 0, k * fw + fw, fw))).copy()
    c = (fw - 1) / 2
    yy, xx = np.mgrid[0:fw, 0:fw]
    d = np.sqrt((yy - c) ** 2 + (xx - c) ** 2)
    solid = g[..., 3] > 0
    r_root = fw / 2
    for r in np.arange(fw / 2, fw / 4, -0.5):
        band = (d >= r - 0.5) & (d < r + 0.5)
        if band.sum() and solid[band].mean() > 0.92:
            r_root = r
            break
    hole = ~solid & (d < r_root)
    iron = rgb_arr(IRON)
    g[hole, :3] = iron[0]
    g[hole, 3] = 255
    for a in range(0, 360, 30):
        bx = int(round(c + (r_root * 0.62) * math.cos(math.radians(a + k * 15))))
        by = int(round(c + (r_root * 0.62) * math.sin(math.radians(a + k * 15))))
        if hole[by, bx]:
            g[by, bx, :3] = iron[3]
    # 原图是亮铜色，和灰墙一比像贴上去的：按亮度换成暗锈铁色阶，和墙在同一个明度范围
    ramp = rgb_arr(['#1e1517', '#33231f', '#4a3229', '#5c2f22', '#7d3f28', '#575250', '#75706b'])
    L = g[..., :3].astype(np.float32) @ np.array([.299, .587, .114], np.float32)
    on = g[..., 3] > 0
    t = np.clip((L - 30) / 190, 0, 0.999)
    g[on, :3] = ramp[(t[on] * len(ramp)).astype(int)]
    _GEAR_CACHE[key] = (g, r_root)
    return g, r_root


def wall_outlet(wall, cx, foot, r=40, seed=1, t=0):
    """砌在墙里的下水道口：墙上开圆洞（洞底贴着墙脚），拱石一圈同墙；洞里从边上的黑到深处的绿；几根铁栅（一根断了）；
    污水从洞口下沿漫出来、顺墙面淌下、在墙脚摊开（亮纹随 t 往下走）；洞口两边的墙被浸湿发暗、挂着绿色的污渍。返回洞心 y。"""
    H, W = wall.shape[:2]
    cy = foot - r - 4
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    acid = rgb_arr(ACID)
    hole = d < r
    depth = 1 - d / r
    lvl = np.clip(((yy - (cy - r * 0.2)) / (r * 0.65) * 3).astype(int), 0, 3)   # 上面黑，越靠近下面的污水越绿（光从污水往上照）
    pal = np.array([PAL.rgb('#1e1517'), acid[0], acid[1], acid[2]], np.uint8)
    wall[hole, :3] = pal[lvl[hole]]
    surf = hole & (np.abs(yy - (cy + r * 0.45)) < 1)            # 洞里的污水液面一条亮线
    wall[surf, :3] = acid[3]
    wall[hole & (yy > cy + r * 0.45), :3] = acid[2]
    iron = rgb_arr(IRON)
    for i, bx in enumerate(range(int(cx - r * 0.66), int(cx + r * 0.66) + 1, int(r * 0.33))):
        h = math.sqrt(max(r * r - (bx - cx) ** 2, 0))
        top, bot = int(cy - h), int(cy + h)
        if i == 2:
            bot = int(cy - r * 0.15)                           # 断掉的一根
        wall[top:bot, bx, :3] = iron[2]
        wall[top:bot, bx + 1, :3] = iron[0]
    # 两边墙面浸湿发暗、挂绿色污渍
    wet = (np.abs(xx - cx) < r + 16) & (yy > cy) & (yy < foot) & ~hole & (d >= r + 11)
    wall[wet, :3] = (wall[wet, :3] * 0.65).astype(np.uint8)
    rng = np.random.default_rng(seed)
    slime = wet & (rng.random((H, W)) < 0.05) & ((xx + yy // 3) % 5 == 0)
    wall[slime, :3] = acid[1]
    stone_ring(wall, cx, cy, r, r + 11, 15, seed=seed)
    lip = int(cy + r - 3)
    for y in range(lip, min(foot + 1, H)):
        half = 5 + (y - lip) // 3
        for x in range(int(cx - half), int(cx + half) + 1):
            if 0 <= x < W and 0 <= y < H:
                ph = (y - t * 2 + (x * 7) % 5) % 7
                wall[y, x, :3] = acid[4] if ph == 0 else (acid[3] if abs(x - cx) < half - 2 else acid[2])
    return cy


def outlet_spill(acid_mask_img, cx, foot, half=14, depth=10):
    """墙脚摊开的那一小摊（落在地面上，交给地面的毒液层）。返回地面上的遮罩。"""
    H, W = acid_mask_img.shape
    yy, xx = np.mgrid[0:H, 0:W]
    m = (((xx - cx) / half) ** 2 + ((yy - foot) / depth) ** 2 < 1) & (yy >= foot - 1)
    return acid_mask_img | m


def build_gears(w2, layout, t, yy, xx):
    """把一组齿轮砌进墙：先每个齿轮外面砌拱石圈，再把齿槽挖成最暗，最后画转到第 t 帧的实心齿轮。"""
    ink = rgb_arr(['#1e1517'])[0]
    for (sheet, fw, gx, gy, speed) in layout:
        _, r_root = solid_gear_frame(sheet, fw, 0)
        stone_ring(w2, gx, gy, r_root - 2, fw / 2 + 9, 16 if fw > 120 else 11, seed=int(gx))
    for (sheet, fw, gx, gy, speed) in layout:
        _, r_root = solid_gear_frame(sheet, fw, 0)
        d = np.sqrt((yy - gy) ** 2 + (xx - gx) ** 2)
        w2[(d >= r_root - 2) & (d < fw / 2 + 1), :3] = ink
    for (sheet, fw, gx, gy, speed) in layout:
        k = int(round(t * speed)) % 24
        g, _ = solid_gear_frame(sheet, fw, k)
        S.stamp(w2, g, int(round(gx - (fw - 1) / 2)), int(round(gy - (fw - 1) / 2)))


def mock2(seed=3):
    OUTDIR.mkdir(parents=True, exist_ok=True)
    W, H = 640, 360
    cx, R = 320, 1400                        # 新场地：半径 1400 美术像素，北墙很平
    cy = R + 165                             # 镜头贴着北墙（游戏里靠近北墙时镜头会上抬），墙脚在屏幕 165 行
    floor, sid, stones = S.make_flagstones(W, H, seed=seed)
    yy, xx = np.mgrid[0:H, 0:W]
    inside = (xx - cx) ** 2 + (yy - cy) ** 2 < R ** 2
    pool = S.acid_mask(sid, stones, 480, 305, 70, 26, seed=seed) & ((xx - cx) ** 2 + (yy - cy) ** 2 < (R - 12) ** 2)
    WH = 300
    strip = S.make_ashlar(W, WH, seed=seed + 7)
    foot = lambda x: int(round(cy - math.sqrt(R * R - (x - cx) ** 2)))
    pool |= S.acid_mask(sid, stones, cx, foot(cx) + 8, 26, 11, seed=seed + 1) & inside   # 出口下面墙脚摊开的一小摊
    wall = np.zeros((H, W, 4), np.uint8)
    for x in range(W):
        f = foot(x)
        top = f - WH
        y0, y1 = max(top, 0), min(f, H)
        if y1 > y0:
            wall[y0:y1, x] = strip[y0 - top:y1 - top, x]
        if 0 <= f < H:
            wall[max(f - 2, 0):f, x, :3] = (wall[max(f - 2, 0):f, x, :3] * 0.6).astype(np.uint8)
    gb = ART / 'props' / 'px' / 'mach_gear_huge.png'
    gm = ART / 'props' / 'px' / 'mach_gear_mid.png'
    layout = []
    for gx, side in ((175, -1), (465, 1)):
        gy = foot(gx) - 88
        layout.append((gb, 161, gx, gy, 1.0))
        mx = gx + side * 96
        my = gy - 70
        layout.append((gm, 108, mx, my, -79 / 53))
    knight = np.asarray(Image.open(ART / 'characters' / 'px' / 'knight_px_glide_east.png').convert('RGBA').crop((0, 0, 68, 68)))
    gob = np.asarray(Image.open(ART / 'enemies' / 'px' / 'rivet_goblin.png').convert('RGBA').crop((0, 0, 56, 56)))
    frames = []
    for t in range(24):
        c = np.zeros((H, W, 4), np.uint8)
        c[..., 3] = 255
        f = S.draw_acid(floor, pool, t=t, seed=seed)
        c[inside] = f[inside]
        w2 = wall.copy()
        build_gears(w2, layout, t, yy, xx)
        wall_outlet(w2, cx, foot(cx), r=40, seed=seed, t=t)
        sel = w2[..., 3] > 0
        c[sel] = w2[sel]
        S.stamp(c, knight, 250, 235)
        for (x, y) in ((360, 225), (400, 265), (190, 215), (520, 250), (110, 290), (560, 300)):
            S.stamp(c, gob, x, y)
        lights = [(284, 285, 120, (1.0, 0.58, 0.25), 1.35), (cx, foot(cx) - 40, 130, (0.45, 1.0, 0.3), 0.9),
                  (480, 305, 100, (0.45, 1.0, 0.3), 0.7)]
        for i in range(2):
            gx, gy = layout[i * 2][2], layout[i * 2][3]
            mx, my = layout[i * 2 + 1][2], layout[i * 2 + 1][3]
            dd = math.hypot(mx - gx, my - gy)
            px, py = gx + (mx - gx) * 79 / dd, gy + (my - gy) * 79 / dd
            lights.append((gx, gy, 160, (1.0, 0.62, 0.3), 0.3))
            if (t + i * 5) % 9 < 2:
                lights.append((px, py, 70, (1.0, 0.65, 0.3), 1.0))
                rr = random.Random(t * 10 + i)
                for _ in range(7):
                    sx, sy = int(px + rr.randint(-7, 7)), int(py + rr.randint(0, 12))
                    if 0 <= sx < W and 0 <= sy < H:
                        c[sy, sx, :3] = PAL.rgb('#ffb238')
        frames.append(Image.fromarray(S.light(c, lights, ambient=0.08), 'RGB'))
    frames[0].resize((W * 2, H * 2), Image.NEAREST).save(OUTDIR / '样张2_齿轮砌进墙_点光源.png')
    w0 = wall.copy()
    build_gears(w0, layout, 0, yy, xx)
    wall_outlet(w0, cx, foot(cx), r=40, seed=seed, t=0)
    unlit = np.where(w0[..., 3:4] > 0, w0[..., :3], floor[..., :3])
    Image.fromarray(unlit, 'RGB').resize((W * 2, H * 2), Image.NEAREST).save(OUTDIR / '样张2_齿轮砌进墙_不打光.png')
    big = [f.resize((W * 2, H * 2), Image.NEAREST) for f in frames]
    big[0].save(OUTDIR / '样张2_齿轮砌进墙_动起来.gif', save_all=True, append_images=big[1:], duration=120, loop=0)
    print('样张2 →', OUTDIR)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) > 1 and sys.argv[1] == 'mock2':
        mock2()
    else:
        raise SystemExit(__doc__)
