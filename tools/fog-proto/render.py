"""离线小样的画图部分：把 sample.mjs 存下来的雾画成像素图，叠在真的地牢地面和骑士图上。
相当于以后游戏里那一遍着色器做的事：把粗网格的浓淡放大到美术像素 → 分成几档 → 档和档之间用网点过渡 → 按灯光染色。
用法：python render.py <frames 目录> <输出目录> [nofog]
"""
import json
import sys
import os
import numpy as np
from PIL import Image

SRC = sys.argv[1]
OUT = sys.argv[2]
NOFOG = len(sys.argv) > 3 and sys.argv[3] == 'nofog'
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'public', 'assets') + '/'
meta = json.load(open(os.path.join(SRC, 'meta.json'), encoding='utf-8'))
VW, VH = meta['VW'], meta['VH']
gw, gh = meta['vw'], meta['vh']
raw = np.fromfile(os.path.join(SRC, 'dens.bin'), dtype=np.float32).reshape(len(meta['frames']), gh, gw, 3)
os.makedirs(OUT, exist_ok=True)

# 真的地面：整张地牢地面图里裁一块
floor = Image.open(ROOT + 'art/tiles/px/floor_full.png').convert('RGB')
FX, FY = 1180, 1500
floor = np.asarray(floor.crop((FX, FY, FX + VW, FY + VH)), dtype=np.float32) / 255.0

knight_sheet = Image.open(ROOT + 'art/characters/px/knight_px_glide_east.png').convert('RGBA')
rat_sheet = Image.open(ROOT + 'art/enemies/px/cog_rat.png').convert('RGBA')

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16.0 + 1 / 32
yy, xx = np.mgrid[0:VH, 0:VW]
dither = BAYER[yy % 4, xx % 4]

def tile_noise(size, seed):
    """可平铺的细节噪声（几个倍频），0~1"""
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size), dtype=np.float32)
    for n, a in ((8, 0.4), (16, 0.33), (32, 0.27)):
        g = rng.random((n, n), dtype=np.float32)
        big = np.asarray(Image.fromarray(np.tile(g, (3, 3)), mode='F').resize((size * 3, size * 3), Image.BICUBIC), dtype=np.float32)
        out += big[size:size * 2, size:size * 2] * a
    out -= out.min()
    return out / out.max()


DETAIL = tile_noise(256, 5)
FLOW_T = 0.9  # 细节顺着流动拉多久再换一轮（秒）

AMBIENT = np.array([0.20, 0.21, 0.26], dtype=np.float32)
LAMP = np.array([1.0, 0.60, 0.28], dtype=np.float32)
LAMP_R = 165.0
FOG_COLOR = np.array([0.78, 0.88, 0.86], dtype=np.float32)
# 雾分几档：浓淡过了这些门槛就多一档不透明度
LEVELS = [0.2, 0.4, 0.6, 0.8]
ALPHAS = [0.0, 0.15, 0.28, 0.41, 0.54]
KNEE = 10  # 雾没到脚上多高（美术像素）


def banded(v, levels, dither_k=0.75):
    """把连续的值分档：档和档之间 dither_k 那么宽的一段用网点过渡。返回每个像素落在第几档。"""
    idx = np.zeros(v.shape, dtype=np.int32)
    prev = 0.0
    for lv in levels:
        width = (lv - prev) * dither_k
        idx += (v > lv - width * (1 - dither)).astype(np.int32)
        prev = lv
    return idx


def light_at(kx, ky):
    d = np.hypot(xx - kx, (yy - (ky - 15)) * 1.15)
    k = np.clip(1 - d / LAMP_R, 0, 1) ** 1.6
    b = banded(k, [0.1, 0.25, 0.45, 0.7], 0.7).astype(np.float32) / 4.0
    return AMBIENT[None, None, :] + LAMP[None, None, :] * b[..., None] * 0.95, b


def paste(dst, sheet, frame, fw, fh, ox, oy, x, y, light, fog_a=None, fog_rgb=None, flip=False):
    fr = sheet.crop((frame * fw, 0, frame * fw + fw, fh))
    if flip:
        fr = fr.transpose(Image.FLIP_LEFT_RIGHT)
    a = np.asarray(fr, dtype=np.float32) / 255.0
    x0 = int(round(x - ox * fw))
    y0 = int(round(y - oy * fh))
    feet = int(round(y))
    for sy in range(fh):
        py = y0 + sy
        if py < 0 or py >= VH:
            continue
        for sx in range(fw):
            px = x0 + sx
            if px < 0 or px >= VW or a[sy, sx, 3] < 0.5:
                continue
            c = a[sy, sx, :3] * np.clip(light[py, px] * 1.9, 0, 1.25)
            # 小腿以下泡在雾里：离脚越近盖得越多（按脚下那一点的雾算）
            if fog_a is not None:
                hgt = feet - py
                if 0 <= hgt < KNEE:
                    fa = fog_a[min(VH - 1, feet), px] * (1.0 if hgt < KNEE * 0.55 else 0.55) * 1.5
                    if fa > 0 and dither[py, px] < min(1.0, fa * 1.6):
                        c = c * (1 - min(0.85, fa)) + fog_rgb[min(VH - 1, feet), px] * min(0.85, fa)
            dst[py, px] = c


for n, fr in enumerate(meta['frames']):
    kx, ky = fr['knight']['x'], fr['knight']['y']
    light, lamp_b = light_at(kx, ky)
    # 爆炸闪一下光
    if 0 <= fr['boom'] < 0.3:
        k = 1 - fr['boom'] / 0.3
        d = np.hypot(xx - kx, yy - ky)
        light = light + (np.array([1.0, 0.75, 0.45]) * k)[None, None, :] * np.clip(1 - d / 200, 0, 1)[..., None]
    img = floor * np.clip(light, 0, 1.3)
    dens = raw[n, :, :, 0]
    up = np.asarray(Image.fromarray(dens, mode='F').resize((VW, VH), Image.BILINEAR), dtype=np.float32)
    # 细节：一张细噪声顺着雾的流速被拉长（两轮交替淡入淡出，不会越拉越花），雾动起来才有一缕一缕的感觉
    cell = meta['cell']
    vx = np.asarray(Image.fromarray(np.ascontiguousarray(raw[n, :, :, 1]), mode='F').resize((VW, VH), Image.BILINEAR), dtype=np.float32) * cell
    vy = np.asarray(Image.fromarray(np.ascontiguousarray(raw[n, :, :, 2]), mode='F').resize((VW, VH), Image.BILINEAR), dtype=np.float32) * cell
    t = fr['t']
    det = np.zeros((VH, VW), dtype=np.float32)
    for ph0 in (0.0, 0.5):
        ph = (t / FLOW_T + ph0) % 1.0
        wgt = 1 - abs(2 * ph - 1)
        sx = (xx - vx * ph * FLOW_T * 0.55 + t * 2.0 + ph0 * 97).astype(np.int32) % 256
        sy = (yy - vy * ph * FLOW_T * 0.55 + t * 0.7 + ph0 * 53).astype(np.int32) % 256
        det += DETAIL[sy, sx] * wgt
    up = np.clip(up * (0.05 + 1.75 * det), 0, 1.3)
    idx = banded(up, LEVELS)
    fog_a = np.array(ALPHAS, dtype=np.float32)[idx]
    # 雾被灯照亮：环境光下是淡淡的冷灰，骑士的灯里偏暖、更亮
    lamp_fog = LAMP * 0.55 + 0.45
    fog_rgb = FOG_COLOR[None, None, :] * (AMBIENT[None, None, :] * 1.5 + lamp_fog[None, None, :] * lamp_b[..., None] * 0.7)
    if NOFOG:
        fog_a = fog_a * 0
    img = img * (1 - fog_a[..., None]) + fog_rgb * fog_a[..., None]
    # 角色（按脚的位置从上到下画）
    actors = []
    for i, r in enumerate(fr['rats']):
        if r['alive']:
            actors.append((r['y'], 'rat', r, i))
    actors.append((ky, 'knight', fr['knight'], 0))
    actors.sort(key=lambda a: a[0])
    for _, kind, a, i in actors:
        if kind == 'knight':
            frame = int(fr['t'] * 10) % 9 if a['speed'] > 5 else 0
            paste(img, knight_sheet, frame, 68, 68, 0.5, 0.75, a['x'], a['y'], light, None if NOFOG else fog_a, fog_rgb)
        else:
            frame = (int(fr['t'] * 10) + i * 3) % 8
            paste(img, rat_sheet, frame, 40, 40, 0.5, 0.7, a['x'], a['y'], light, None if NOFOG else fog_a, fog_rgb, flip=a['x'] > kx)
    # 刀光、爆炸圈：只是标一下发生了什么（游戏里有现成的特效）
    if 0 <= fr['slash'] < 0.12:
        for ang in np.linspace(-75, 75, 60):
            r = np.radians(ang)
            for rr in (54, 55, 56, 57):
                px = int(kx + np.cos(r) * rr)
                py = int(ky - 12 + np.sin(r) * rr * 0.8)
                if 0 <= px < VW and 0 <= py < VH:
                    img[py, px] = (1.0, 0.93, 0.75)
    if 0 <= fr['boom'] < 0.2:
        rad = 20 + fr['boom'] / 0.2 * 95
        for ang in np.linspace(0, 360, 400):
            r = np.radians(ang)
            px = int(kx + np.cos(r) * rad)
            py = int(ky + np.sin(r) * rad * 0.9)
            if 0 <= px < VW and 0 <= py < VH and (px + py) % 2 == 0:
                img[py, px] = (1.0, 0.8, 0.5)
    out = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    out = out.resize((VW * 2, VH * 2), Image.NEAREST)
    out.save(os.path.join(OUT, f'f{n:04d}.png'))
print('rendered', len(meta['frames']))
