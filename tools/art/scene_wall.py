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


# ---------------------------------------------------------------- 正式素材（2026-11-24，Jacky 通过样张 2）
TILES = S.ART / 'tiles' / 'px'
PROPS = S.ART / 'props' / 'px'
GEAR_RAMP = ['#1e1517', '#33231f', '#4a3229', '#5c2f22', '#7d3f28', '#575250', '#75706b']


def solidify(g, k_angle=0.0):
    """一帧齿轮 → 实心暗锈铁盘（辐条间填暗铁板、一圈铆钉跟着转、按亮度换成暗锈铁色阶）。返回 (RGBA, 齿根半径)。"""
    g = g.copy()
    fw = g.shape[0]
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
        bx = int(round(c + (r_root * 0.62) * math.cos(math.radians(a + k_angle))))
        by = int(round(c + (r_root * 0.62) * math.sin(math.radians(a + k_angle))))
        if hole[by, bx]:
            g[by, bx, :3] = iron[3]
    ramp = rgb_arr(GEAR_RAMP)
    L = g[..., :3].astype(np.float32) @ np.array([.299, .587, .114], np.float32)
    on = g[..., 3] > 0
    t = np.clip((L - 30) / 190, 0, 0.999)
    g[on, :3] = ramp[(t[on] * len(ramp)).astype(int)]
    return g, r_root


def gear_strip(src_sheet, fw, src_frames, out_frames):
    """实心齿轮转一整圈的帧条。out_frames = src_frames 时直接用原来的 24 帧；不等时从第 0 帧按新角度重新转。"""
    sheet = Image.open(src_sheet).convert('RGBA')
    frames = []
    for k in range(out_frames):
        if out_frames == src_frames:
            g = np.asarray(sheet.crop((k * fw, 0, k * fw + fw, fw)))
        else:
            g0 = sheet.crop((0, 0, fw, fw))
            g = np.asarray(g0 if k == 0 else S.rotsprite(g0, 360 * k / out_frames))
        g, r_root = solidify(g, 360 * k / out_frames)
        frames.append(g)
    strip = np.concatenate(frames, axis=1)
    return strip, r_root


def gear_bed(big_r_root, big_fw, mid_r_root, mid_fw, mid_dx, mid_dy, seed):
    """一对齿轮的「床」：两圈拱石（和墙同料）+ 两道齿槽（最暗），其余透明。返回 (RGBA, 大齿轮轴心在图里的坐标)。
    齿轮本身不在这张图里，由代码按位置叠上去转。"""
    rb_out = big_fw / 2 + 9
    rm_out = mid_fw / 2 + 9
    pad = 2
    x0 = min(-rb_out, mid_dx - rm_out) - pad
    x1 = max(rb_out, mid_dx + rm_out) + pad
    y0 = min(-rb_out, mid_dy - rm_out) - pad
    y1 = max(rb_out, mid_dy + rm_out) + pad
    W, H = int(math.ceil(x1 - x0)), int(math.ceil(y1 - y0))
    bx, by = -x0, -y0
    a = np.zeros((H, W, 4), np.uint8)
    rings = []
    rings.append(stone_ring(a, bx, by, big_r_root - 2, rb_out, 16, seed=seed))
    rings.append(stone_ring(a, bx + mid_dx, by + mid_dy, mid_r_root - 2, rm_out, 11, seed=seed + 1))
    yy, xx = np.mgrid[0:H, 0:W]
    ink = rgb_arr(['#1e1517'])[0]
    for (cx, cy, rr, fw) in ((bx, by, big_r_root, big_fw), (bx + mid_dx, by + mid_dy, mid_r_root, mid_fw)):
        d = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
        a[(d >= rr - 2) & (d < fw / 2 + 1), :3] = ink
        rings.append((d >= rr - 2) & (d < fw / 2 + 1))
    on = np.zeros((H, W), bool)
    for m in rings:
        on |= m
    a[on, 3] = 255
    return a, (int(round(bx)), int(round(by)))


def outlet_unit(frames=8, r_hole=40, seed=3):
    """顶门出口：墙上开圆洞，外圈拱石（同墙），洞口嵌原来那圈铆钉铜环（gate_px_sewer_wall 的铜环和洞里），
    毒液从铜环下沿涌出、顺墙往下淌、在墙脚溅开（frames 帧循环）。锚点在底边中间 = 墙脚。返回 (帧条 RGBA, 帧宽, 帧高)。"""
    old = np.asarray(Image.open(PROPS / 'gate_px_sewer_wall.png').convert('RGBA'))
    oh, ow = old.shape[:2]
    acid = rgb_arr(ACID)
    # 原图里的淌出来的那股（铜环下沿以下）去掉，只留铜环和洞里；淌的那股自己画成动画
    ring_r = ow / 2
    ocy = ring_r - 0.5
    yy0, xx0 = np.mgrid[0:oh, 0:ow]
    keep = (np.sqrt((yy0 - ocy) ** 2 + (xx0 - (ow - 1) / 2) ** 2) <= ring_r + 0.5)
    ring_img = old.copy()
    ring_img[~keep] = 0
    stone_w = 12
    W = ow + 2 * stone_w + 8
    hole_cy = stone_w + ring_r                     # 洞心离图顶
    foot = int(hole_cy + ring_r + 12)              # 墙脚（铜环下沿往下 12 像素）
    H = foot + 6                                    # 墙脚以下留 6 行给溅起的水花
    cx = (W - 1) / 2
    out = []
    for f in range(frames):
        a = np.zeros((H, W, 4), np.uint8)
        stone_ring(a, cx, hole_cy, ring_r - 1, ring_r + stone_w, 15, seed=seed)
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt((yy - hole_cy) ** 2 + (xx - cx) ** 2)
        a[(d >= ring_r - 1) & (d < ring_r + stone_w), 3] = 255
        S.stamp(a, ring_img, int(round(cx - (ow - 1) / 2)), int(round(hole_cy - ocy)))
        # 涌出来的那股：从铜环下沿（洞里液面）开始，往下越来越宽，亮纹往下走
        lip = int(hole_cy + ring_r * 0.55)
        for y in range(lip, foot):
            k = (y - lip) / max(foot - lip, 1)
            half = 5 + int(k * 7)
            for x in range(int(cx - half), int(cx + half) + 1):
                if not (0 <= x < W):
                    continue
                if y < hole_cy + ring_r - 2 and d[y, x] >= ring_r - 3:
                    continue                              # 铜环挡住的部分
                ph = (y - f * 3 + (x * 5) % 7) % 9
                edge = abs(x - cx) >= half - 1
                col = acid[2] if edge else (acid[5] if ph == 0 else (acid[4] if ph < 3 else acid[3]))
                a[y, x, :3] = col
                a[y, x, 3] = 255
        # 墙脚溅开：几点水花跳起来再落下
        rnd = random.Random(f)
        for i in range(6):
            sx = int(cx + rnd.randint(-14, 14))
            sy = foot - 1 - abs(int(3 * math.sin((f + i) * math.pi / frames * 2)))
            if 0 <= sx < W and 0 <= sy < H:
                a[sy, sx, :3] = acid[5]
                a[sy, sx, 3] = 255
        # 墙脚一条亮边（液体落地）
        for x in range(int(cx - 13), int(cx + 14)):
            a[foot - 1:foot + 1, x, :3] = acid[3]
            a[foot - 1:foot + 1, x, 3] = 255
        out.append(a)
    return np.concatenate(out, axis=1), W, H, foot


GROUPS = [(-640, 'l'), (-215, 'l'), (215, 'r'), (640, 'r')]   # 齿轮组在墙上的弧长位置（美术像素，正北为 0），中齿轮在哪一侧
BIG_LIFT = 92                                               # 大齿轮轴心比墙脚高多少


def export_wall_parts():
    import px_export_showroom as EX
    big_strip, rb = gear_strip(PROPS / 'mach_gear_huge.png', 161, 24, 24)
    mid_strip, rm = gear_strip(PROPS / 'mach_gear_mid.png', 108, 24, 18)   # 18 齿 → 每帧 20°，和大齿轮（24 齿、每帧 15°）同 fps 时咬合正好
    Image.fromarray(big_strip, 'RGBA').save(PROPS / 'gear_solid_huge.png')
    Image.fromarray(mid_strip, 'RGBA').save(PROPS / 'gear_solid_mid.png')
    entries = [
        {'id': 'mach_px_gear_solid_huge', 'type': 'spritesheet', 'path': 'art/props/px/gear_solid_huge.png',
         'frameWidth': 161, 'frameHeight': 161, 'frames': 24, 'fps': 4, 'displayHeight': 322, 'origin': [0.5, 0.5],
         'pixelArt': True, 'status': 'sample',
         'note': '砌在墙里的大齿轮（实心暗锈铁盘），24 齿，24 帧转一圈（每帧 15°），锚点在轴心。叠在 wall_px_gearbed_* 的大齿槽里。'},
        {'id': 'mach_px_gear_solid_mid', 'type': 'spritesheet', 'path': 'art/props/px/gear_solid_mid.png',
         'frameWidth': 108, 'frameHeight': 108, 'frames': 18, 'fps': 4, 'displayHeight': 216, 'origin': [0.5, 0.5],
         'pixelArt': True, 'status': 'sample',
         'note': '砌在墙里的中齿轮，18 齿，18 帧转一圈（每帧 20°），和大齿轮同 fps、帧倒着播，齿正好咬合。锚点在轴心。'},
    ]
    mid_off = {'l': (-96, -70), 'r': (96, -70)}
    beds = {}
    for side, (dx, dy) in mid_off.items():
        bed, (bx, by) = gear_bed(rb, 161, rm, 108, dx, dy, seed=7 if side == 'l' else 8)
        Image.fromarray(bed, 'RGBA').save(TILES / f'gearbed_{side}.png')
        beds[side] = (bed.shape[1], bed.shape[0], bx, by)
        entries.append({'id': f'wall_px_gearbed_{side}', 'type': 'image', 'path': f'art/tiles/px/gearbed_{side}.png',
                        'displayHeight': bed.shape[0] * 2, 'origin': [bx / bed.shape[1], by / bed.shape[0]],
                        'pixelArt': True, 'status': 'sample',
                        'bigGear': {'x': 0, 'y': 0}, 'midGear': {'x': dx, 'y': dy},
                        'note': f'一对齿轮的床（两圈拱石 + 两道齿槽，其余透明），{bed.shape[1]}×{bed.shape[0]} 美术像素，'
                                f'锚点 = 大齿轮轴心；中齿轮轴心在锚点的 ({dx},{dy})（美术像素）。竖直贴在墙上、不随墙列错开；'
                                '先画床，再叠 mach_px_gear_solid_huge / _mid。'})
    strip, fw, fh, foot = outlet_unit()
    Image.fromarray(strip, 'RGBA').save(PROPS / 'gate_sewer_wall2.png')
    entries.append({'id': 'gate_px_sewer_wall2', 'type': 'spritesheet', 'path': 'art/props/px/gate_sewer_wall2.png',
                    'frameWidth': fw, 'frameHeight': fh, 'frames': 8, 'fps': 10, 'displayHeight': fh * 2,
                    'origin': [0.5, foot / fh], 'pixelArt': True, 'status': 'sample',
                    'light': {'x': 0, 'y': -40, 'radius': 170, 'color': '#7CFF4F'},
                    'note': f'顶门出口（砌进墙）：外圈拱石同墙，洞口嵌原来那圈铆钉铜环，毒液从下沿涌出、顺墙淌到墙脚溅开，8 帧循环。'
                            f'{fw}×{fh} 美术像素，锚点 = 墙脚正中（墙脚以下还有 {fh - foot} 行水花）。代替 gate_px_sewer_wall。'})
    EX.upsert(entries)
    groups = [{'s': s, 'side': side, 'bigLift': BIG_LIFT} for s, side in GROUPS]
    (S.ROOT / 'raw' / 'art' / 'scene').mkdir(parents=True, exist_ok=True)
    print('齿轮组', groups, '床', beds, '出口', fw, fh, foot)
    return groups


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) > 1 and sys.argv[1] == 'mock2':
        mock2()
    elif len(sys.argv) > 1 and sys.argv[1] == 'parts':
        export_wall_parts()
    else:
        raise SystemExit(__doc__)
