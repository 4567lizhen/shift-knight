"""用正式素材按主线的接法在本地拼一屏北墙（验证素材能对上，不是游戏截图）。

    python tools/art/scene_preview.py [帧数=8]     # → review/美术样张/场景改版/正式素材_北墙_*.png / .gif

接法（和交给主线的说明一致）：地面图圆心 = 场地圆心；墙图第 x 列放在墙脚圆弧（半径 1403）弧长 x−1351 处、竖直、底边贴圆；
齿轮床和出口竖直贴，不随墙列错开；齿轮叠在床上转（大齿轮正放，中齿轮倒放，同 fps）。只读本地文件。
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scene_gen as S  # noqa: E402
import scene_wall as SW  # noqa: E402

ART = S.ART
RF = 1403


def load(p):
    return np.asarray(Image.open(p).convert('RGBA'))


def preview(frames=8, cam_x=0, cam_y=-1388):
    W, H = 640, 360
    floor = load(ART / 'tiles' / 'px' / 'floor_full.png')
    acid = load(ART / 'tiles' / 'px' / 'acid_full.png')
    wall = load(ART / 'tiles' / 'px' / 'wall_full.png')
    man = {a['id']: a for a in json.loads((ART.parent / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    big = load(ART / 'props' / 'px' / 'gear_solid_huge.png')
    mid = load(ART / 'props' / 'px' / 'gear_solid_mid.png')
    beds = {s: load(ART / 'tiles' / 'px' / f'gearbed_{s}.png') for s in 'lr'}
    outl = load(ART / 'props' / 'px' / 'gate_sewer_wall2.png')
    oe = man['gate_px_sewer_wall2']
    ofw, ofh = oe['frameWidth'], oe['frameHeight']
    ofoot = int(round(oe['origin'][1] * ofh))
    x0w, y0w = cam_x - W // 2, cam_y - H // 2         # 屏幕左上角的世界坐标（美术像素，原点场地圆心）
    out = []
    for f in range(frames):
        c = np.zeros((H, W, 4), np.uint8)
        c[..., 3] = 255
        fl = floor.copy()
        sel = acid[..., 3] >= 128
        fl[sel] = acid[sel]
        yy, xx = np.mgrid[0:H, 0:W]
        wx, wy = xx + x0w, yy + y0w
        inside = wx ** 2 + wy ** 2 < (RF + 1) ** 2      # 地面一直铺到墙脚，墙和地之间不留黑缝
        fx, fy = wx + 1440, wy + 1440
        okf = inside & (fx >= 0) & (fx < 2880) & (fy >= 0) & (fy < 2880)
        c[okf] = fl[fy[okf], fx[okf]]
        # 墙：每一列
        for sx in range(W):
            x = sx + x0w
            if abs(x) >= RF * math.sin(math.radians(55)):
                continue
            col = int(round(RF * math.asin(x / RF))) + wall.shape[1] // 2
            if not (0 <= col < wall.shape[1]):
                continue
            foot = -math.sqrt(RF * RF - x * x)
            top = int(round(foot)) - wall.shape[0]
            for r in range(wall.shape[0]):
                sy = top + r - y0w
                if 0 <= sy < H:
                    c[sy, sx] = wall[r, col]
        # 齿轮组
        for (s, side) in SW.GROUPS:
            ang = s / RF
            gx = RF * math.sin(ang)
            gy = -RF * math.cos(ang) - SW.BIG_LIFT
            bed = beds[side]
            e = man[f'wall_px_gearbed_{side}']
            ox, oy = int(round(e['origin'][0] * bed.shape[1])), int(round(e['origin'][1] * bed.shape[0]))
            S.stamp(c, bed, int(round(gx - ox - x0w)), int(round(gy - oy - y0w)))
            kb = f % 24
            S.stamp(c, big[:, kb * 161:(kb + 1) * 161], int(round(gx - 80 - x0w)), int(round(gy - 80 - y0w)))
            dx, dy = e['midGear']['x'], e['midGear']['y']
            km = (-f) % 18
            S.stamp(c, mid[:, km * 108:(km + 1) * 108], int(round(gx + dx - 53.5 - x0w)), int(round(gy + dy - 53.5 - y0w)))
        # 出口（正北）
        k = f % oe['frames']
        S.stamp(c, outl[:, k * ofw:(k + 1) * ofw], int(round(0 - (ofw - 1) / 2 - x0w)), int(round(-RF - ofoot - y0w)))
        lights = [(W / 2, H / 2 + 60, 120, (1.0, 0.58, 0.25), 1.3), (W / 2 - x0w - W / 2, -RF - 45 - y0w, 140, (0.45, 1.0, 0.3), 0.9)]
        for (s, side) in SW.GROUPS:
            ang = s / RF
            lights.append((RF * math.sin(ang) - x0w, -RF * math.cos(ang) - SW.BIG_LIFT - y0w, 170, (1.0, 0.62, 0.3), 0.32))
        out.append(Image.fromarray(S.light(c, lights, ambient=0.08), 'RGB'))
        if f == 0:
            unlit = Image.fromarray(c[..., :3], 'RGB')
    d = S.OUTDIR
    unlit.resize((W * 2, H * 2), Image.NEAREST).save(d / '正式素材_北墙_不打光.png')
    out[0].resize((W * 2, H * 2), Image.NEAREST).save(d / '正式素材_北墙_点光源.png')
    big_frames = [o.resize((W * 2, H * 2), Image.NEAREST) for o in out]
    big_frames[0].save(d / '正式素材_北墙_动起来.gif', save_all=True, append_images=big_frames[1:], duration=110, loop=0)
    print('预览 →', d)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    preview(int(sys.argv[1]) if len(sys.argv) > 1 else 24)
