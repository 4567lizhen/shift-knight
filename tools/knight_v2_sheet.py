"""骑士 v2 检查图（后处理 + 拼图）。先跑 tools/knight_v2_render.py 出渲染，再：

    python tools/knight_v2_sheet.py <渲染文件夹> <输出 png> [--frames <出像素帧的文件夹>] [--alt <另一版渲染文件夹> <标签>]

后处理（每个朝向）：
1. SS×SS 小格平均成一个美术像素（预乘透明度平均颜色；覆盖一半以上才算实心，没有半透明像素）。
2. 内线：相邻两格深度差超过 DEPTH_LINE（世界单位），把后面那一格压暗（画在被挡住的那边，前面的东西轮廓不变）。
3. 8 个朝向一起挑一套 PALETTE_N 色的色板，每格换成最近的颜色（不抖动）。
4. 清孤点：一格和上下左右都不一样、而周围有 3 格以上是同一个颜色 → 改成那个颜色。
5. 外描边：贴着人物外面一圈（上下左右相邻）画深色。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

DIRS = ['east', 'south_east', 'south', 'south_west', 'west', 'north_west', 'north', 'north_east']
DIR_CN = {'east': '东', 'south_east': '东南', 'south': '南', 'south_west': '西南',
          'west': '西', 'north_west': '西北', 'north': '北', 'north_east': '东北'}
DEPTH_LINE = 0.06          # 深度差超过这么多（世界单位，人高 1.0）画内线
DEPTH_RANGE = 2.0          # 深度图 0..1 对应的世界单位跨度（knight_v2_render.py 的 DEPTH_FAR - DEPTH_NEAR）
INNER_DARK = 0.62          # 内线：把后面那格颜色乘这个
OUTLINE = (26, 20, 32)     # 外描边颜色（和以前 3D 渲染的黑壳同色 #1A1420）
PALETTE_N = 24
ROOT = Path(__file__).resolve().parent.parent
OLD = ROOT / 'public/assets/art/characters/px'


def font(size):
    for f in ['C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf']:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def downsample(color_p, depth_p, ss):
    c = np.asarray(Image.open(color_p).convert('RGBA'), dtype=np.float64) / 255.0
    d = np.asarray(Image.open(depth_p), dtype=np.float64)
    if d.ndim == 3:
        d = d[..., 0]
    d = d / (65535.0 if d.max() > 255 else 255.0)
    h, w = c.shape[0] // ss, c.shape[1] // ss
    a = (c[..., 3] >= 0.5).astype(np.float64)
    blk = lambda x: x.reshape(h, ss, w, ss)
    cov = blk(a).mean(axis=(1, 3))
    rgb = np.stack([blk(c[..., i] * a).sum(axis=(1, 3)) for i in range(3)], -1) / np.maximum(blk(a).sum(axis=(1, 3)), 1e-9)[..., None]
    dd = np.where(a > 0, d, 9.0)
    dep = blk(dd).min(axis=(1, 3))
    solid = cov >= 0.5
    return rgb, dep, solid


def inner_lines(rgb, dep, solid):
    out = rgb.copy()
    thr = DEPTH_LINE / DEPTH_RANGE
    h, w = solid.shape
    mark = np.zeros_like(solid)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        q_dep = np.full_like(dep, 9.0)
        q_sol = np.zeros_like(solid)
        ys, yd = (slice(max(0, -dy), h - max(0, dy)), slice(max(0, dy), h - max(0, -dy)))
        xs, xd = (slice(max(0, -dx), w - max(0, dx)), slice(max(0, dx), w - max(0, -dx)))
        q_dep[ys, xs] = dep[yd, xd]
        q_sol[ys, xs] = solid[yd, xd]
        mark |= solid & q_sol & (dep - q_dep > thr)
    out[mark] *= INNER_DARK
    return out


def make_palette(frames):
    px = np.concatenate([(f[0][f[1]] * 255).astype(np.uint8) for f in frames])
    strip = Image.fromarray(px.reshape(1, -1, 3), 'RGB')
    pal = strip.quantize(colors=PALETTE_N, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE)
    return pal


def apply_palette(rgb, solid, pal):
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), 'RGB')
    q = np.asarray(im.quantize(palette=pal, dither=Image.Dither.NONE).convert('RGB'))
    return q


def clean_strays(q, solid):
    out = q.copy()
    h, w = solid.shape
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if not solid[y, x]:
                continue
            nb = [tuple(q[y + dy, x + dx]) for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)) if solid[y + dy, x + dx]]
            me = tuple(q[y, x])
            if len(nb) == 4 and me not in nb:
                best = max(set(nb), key=nb.count)
                if nb.count(best) >= 3:
                    out[y, x] = best
    return out


def finish(q, solid):
    h, w = solid.shape
    img = np.zeros((h, w, 4), np.uint8)
    img[solid, :3] = q[solid]
    img[solid, 3] = 255
    ring = np.zeros_like(solid)
    ring[:, 1:] |= solid[:, :-1]
    ring[:, :-1] |= solid[:, 1:]
    ring[1:, :] |= solid[:-1, :]
    ring[:-1, :] |= solid[1:, :]
    ring &= ~solid
    img[ring, :3] = OUTLINE
    img[ring, 3] = 255
    return Image.fromarray(img, 'RGBA')


def pixelate(src, ss, frames_dir):
    raw = {d: downsample(src / f'{d}_color.png', src / f'{d}_depth.png', ss) for d in DIRS}
    lined = {d: (inner_lines(*raw[d]), raw[d][2]) for d in DIRS}
    pal = make_palette(list(lined.values()))
    out = {}
    for d in DIRS:
        rgb, solid = lined[d]
        q = clean_strays(apply_palette(rgb, solid, pal), solid)
        out[d] = finish(q, solid)
        if frames_dir:
            frames_dir.mkdir(parents=True, exist_ok=True)
            out[d].save(frames_dir / f'{d}.png')
    return out


def bbox_hw(im):
    bb = im.getchannel('A').point(lambda v: 255 if v >= 128 else 0).getbbox()
    return (bb[3] - bb[1], bb[2] - bb[0]) if bb else (0, 0)


def tile(im, z, bg):
    t = Image.new('RGBA', (im.width * z, im.height * z), bg)
    t.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST))
    return t


def main():
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    frames_dir = Path(sys.argv[sys.argv.index('--frames') + 1]) if '--frames' in sys.argv else None
    meta = json.loads((src / 'meta.json').read_text(encoding='utf-8'))
    ss = meta.get('ss', 1)
    new = pixelate(src, ss, frames_dir)
    rows = [('新模型', new)]
    if '--alt' in sys.argv:
        i = sys.argv.index('--alt')
        alt_dir, alt_label = Path(sys.argv[i + 1]), sys.argv[i + 2]
        alt = pixelate(alt_dir, ss, (frames_dir.parent / (frames_dir.name + '_alt')) if frames_dir else None)
        rows.append((alt_label, alt))
    old = {d: Image.open(OLD / f'knight_px_skate_{d}.png').convert('RGBA').crop((0, 0, 68, 68)) for d in DIRS}

    z = 4
    F = meta['frame'] * z
    f_t, f_s = font(26), font(18)
    pose_names = [('rest', '站姿'), ('crouch', '压低滑行'), ('reach', '抬手扭身'), ('stride', '大跨步')]
    views = [('se', '正面偏右'), ('nw', '背面偏左'), ('e', '侧面')]
    pr = meta.get('pose_res', 320)
    W = F * 8
    rows.append(('现在游戏里的（滑行第 1 帧）', old))
    H = 50 + (F + 34) * len(rows) + 40 + (68 * 2 + 10) * (len(rows) - 1) + 60 + 50 + (pr + 30) * 2 + 20
    sheet = Image.new('RGBA', (W, H), (34, 34, 38, 255))
    d = ImageDraw.Draw(sheet)
    y = 10
    d.text((10, y), '骑士 v2 检查图 · 8 个朝向按游戏大小渲染（68×68 一帧，放大 4 倍看）', fill=(255, 255, 255), font=f_t)
    y += 40
    grey = (150, 150, 150, 255)
    for row, (lab, imgs) in enumerate(rows):
        d.text((6, y + 4), f'▼ {lab}', fill=(255, 220, 120), font=f_s)
        y += 30
        for i, dn in enumerate(DIRS):
            sheet.alpha_composite(tile(imgs[dn], z, grey), (i * F, y))
            hh, ww = bbox_hw(imgs[dn])
            d.text((i * F + 6, y + 4), f'{DIR_CN[dn]}  高 {hh} 宽 {ww}', fill=(20, 20, 20), font=f_s)
        y += F + 4
    d.text((10, y + 6), '实际屏幕大小（游戏放大 2 倍）：左边 = ' + ' / '.join(r[0] for r in rows[:-1]) + '，右边 = 现在的', fill=(255, 255, 255), font=f_s)
    y += 40
    ground = (92, 120, 64, 255)
    for lab, imgs in rows[:-1]:
        strip = Image.new('RGBA', (W, 68 * 2 + 10), ground)
        for i, dn in enumerate(DIRS):
            strip.alpha_composite(tile(imgs[dn], 2, (0, 0, 0, 0)), (i * 120, 5))
            strip.alpha_composite(tile(old[dn], 2, (0, 0, 0, 0)), (W // 2 + 30 + i * 120, 5))
        sheet.alpha_composite(strip, (0, y))
        y += 68 * 2 + 10
    y += 60
    d.text((10, y), '绑骨测试（细线 = 骨骼）：只是看网格跟着骨头动有没有被扯坏，不是正式动作', fill=(255, 255, 255), font=f_t)
    y += 50
    bones = json.loads((src / 'bones.json').read_text(encoding='utf-8')) if (src / 'bones.json').exists() else {}
    k = 0
    for pn, pcn in pose_names:
        for vn, vcn in views:
            p = src / f'pose_{pn}_{vn}.png'
            if not p.exists():
                continue
            im = Image.open(p).convert('RGBA')
            t = Image.new('RGBA', im.size, (120, 120, 126, 255))
            t.alpha_composite(im)
            td = ImageDraw.Draw(t)
            for name, h, tl in bones.get(f'{pn}_{vn}', []):
                td.line([tuple(h), tuple(tl)], fill=(0, 255, 230), width=2)
                td.ellipse([h[0] - 3, h[1] - 3, h[0] + 3, h[1] + 3], fill=(0, 255, 230))
            td.text((6, 4), f'{pcn} · {vcn}', fill=(255, 255, 255), font=f_s)
            col, row = k % 6, k // 6
            sheet.alpha_composite(t, (col * (pr + 8), y + row * (pr + 30)))
            k += 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert('RGB').save(dst)
    print('检查图', dst)
    for dn in DIRS:
        print(dn, ' '.join(f'{lab} 高宽 {bbox_hw(imgs[dn])}' for lab, imgs in rows))


main()
