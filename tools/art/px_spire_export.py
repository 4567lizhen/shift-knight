"""第三关塔顶环境素材导出：raw 里的 PixelLab 原图 → public/assets/art/spire/，登记 manifest（编号都是 spire_px_ 开头）。

    python tools/art/px_spire_export.py floor <原件文件夹> [去掉的块号,逗号分隔]
    python tools/art/px_spire_export.py wall <原件名> <编号> <周期> <起点x> [段数] [底边裁几行]
    python tools/art/px_spire_export.py piece <原件名> <编号>
    python tools/art/px_spire_export.py anim <动画文件夹> <编号> [去掉最后一帧 0/1]
    python tools/art/px_spire_export.py decals <原件名,...>
    python tools/art/px_spire_export.py qc                      所有 spire_px_ 跑一遍质检

只做不改长相的事（2026-11-26 Jacky 的规矩）：抠底、锁色板、裁切、按周期切段、外轮廓那一圈格子改纯黑（只改不加：不在外面补一圈，
也不填围出来的小凹口，所以轮廓形状不变、不会凭空多出小洞；质检不过就重出）。只读本地文件，不联网。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import px_palette as PAL  # noqa: E402
import sprite_qc as Q  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'spire'
IMG = RAW / 'img'
ART = ROOT / 'public' / 'assets' / 'art' / 'spire'
DONE = RAW / 'exported.json'           # 导出过的编号 → manifest 条目（manifest 最后一次性写）

B = PAL.SPEC['base']
COLD = PAL.SPEC['enemy']['cold_steel']
TOX = PAL.SPEC['enemy']['toxic']
ACID = PAL.SPEC['acid']['acid']
LAMP = PAL.SPEC['prop_glow']['lamp']
BLACK = (0, 0, 0)
# 物件色板：墨 + 铁 + 冷钢 + 黄铜 + 一点锈 + 毒绿（炉心、电解罐、状态灯）+ 灯的奶白
OBJ_PAL = B['ink'] + B['iron'] + COLD + B['brass'] + B['rust'][:2] + ACID + LAMP + B['hair']
FLOOR_PAL = B['ink'] + B['iron'][:4] + COLD[:2] + B['brass'][:2]


def rgb(h):
    return PAL.rgb(h)


def snap(a, colors):
    """锁色板（Lab 最近色），透明一刀切"""
    im = Image.fromarray(a)
    pal = np.array([rgb(h) for h in colors], np.uint8)
    pl = PAL._lab(pal)
    a = np.asarray(im.convert('RGBA')).copy()
    solid = a[..., 3] >= 128
    px = a[solid][:, :3]
    if len(px):
        uniq, inv = np.unique(px.reshape(-1, 3), axis=0, return_inverse=True)
        d = ((PAL._lab(uniq)[:, None, :] - pl[None, :, :]) ** 2).sum(-1)
        a[solid, :3] = pal[d.argmin(1)][inv.reshape(-1)]
    a[..., 3] = np.where(solid, 255, 0)
    a[~solid, :3] = 0
    return a


def black_edge(a, sides='all'):
    """外轮廓那一圈（挨着透明或图边的不透明格）改纯黑；只改不加。sides='lr' 时只改左右图边以外的轮廓（平铺块的上下边不描）。"""
    a = a.copy()
    op = a[..., 3] > 0
    p = np.pad(op, 1, constant_values=False)
    H, W = op.shape
    nb = ~(p[0:H, 1:W + 1] & p[2:H + 2, 1:W + 1] & p[1:H + 1, 0:W] & p[1:H + 1, 2:W + 2])
    edge = op & nb
    a[edge, :3] = BLACK
    return a


def crop(a):
    ys, xs = np.where(a[..., 3] > 0)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def keyed(path):
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    return a


def qc(a):
    r, _ = Q.check(Image.fromarray(a))
    return {k: r[k] for k in ('small_holes', 'strays', 'parts', 'no_outline', 'cuts')}


def record(eid, entry):
    d = json.loads(DONE.read_text(encoding='utf-8')) if DONE.exists() else {}
    d[eid] = entry
    DONE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')


def save(eid, frames, note, origin=(0.5, 1.0), fps=None, loop=None, extra=None):
    ART.mkdir(parents=True, exist_ok=True)
    h = max(f.shape[0] for f in frames)
    w = max(f.shape[1] for f in frames)
    cells = []
    for f in frames:
        c = np.zeros((h, w, 4), np.uint8)
        c[h - f.shape[0]:, (w - f.shape[1]) // 2:(w - f.shape[1]) // 2 + f.shape[1]] = f   # 底边对齐、左右居中
        cells.append(c)
    sheet = np.concatenate(cells, axis=1)
    Image.fromarray(sheet).save(ART / f'{eid}.png')
    if len(frames) > 1:
        e = {'id': eid, 'type': 'spritesheet', 'path': f'art/spire/{eid}.png', 'frameWidth': w, 'frameHeight': h, 'frames': len(frames)}
    else:
        e = {'id': eid, 'type': 'image', 'path': f'art/spire/{eid}.png', 'width': w, 'height': h}
    e.update({'displayHeight': h * 2, 'origin': list(origin), 'pixelArt': True, 'status': 'sample'})
    if fps:
        e['fps'] = fps
    if loop is not None:
        e['loop'] = loop
    if extra:
        e.update(extra)
    e['note'] = note
    record(eid, e)
    print(eid, sheet.shape[1], 'x', sheet.shape[0], len(frames), '帧', [qc(c) for c in cells][:3], flush=True)
    return cells


def best_period(a, lo, hi):
    """按列亮度自相关找重复周期"""
    g = (a[..., :3].astype(float) @ [0.299, 0.587, 0.114]) * (a[..., 3] > 0)
    col = g.mean(0)
    col = col - col.mean()
    best, bp = -1e9, lo
    for p in range(lo, hi + 1):
        v = (col[:-p] * col[p:]).mean() / (col[:-p].std() * col[p:].std() + 1e-6)
        if v > best:
            best, bp = v, p
    return bp, best


FLOOR_RAMP = ['#1e1517', '#3d3a3a', '#575250', '#75706b']    # 缝 → 暗铁 → 铁 → 铆钉高光（全用一条铁的色阶，块与块同一个亮度）
FLOOR_TARGET = 56.0                                            # 钢板平均亮度对齐到这一档（只调颜色，不改形状）


def floor_tile(a):
    """一块地砖：黄铜包边锁黄铜色；其余按亮度对齐到同一档、映射到铁色阶；上边、左边那一行缝换成紧挨着的那一行（只留右下 1 像素缝，同地牢 / 锻造室）。"""
    a = a.copy()
    a[..., 3] = 255
    rgbf = a[..., :3].astype(float)
    lu = rgbf @ [0.299, 0.587, 0.114]
    mx, mn = rgbf.max(-1), rgbf.min(-1)
    brass = ((mx - mn) > 45) & (rgbf[..., 0] > rgbf[..., 2] + 30) & (lu > 70)
    body = ~brass & (lu > 30)
    shift = FLOOR_TARGET - (np.median(lu[body]) if body.any() else FLOOR_TARGET)
    l2 = np.clip(lu + shift, 0, 255)
    ramp = np.array([rgb(h) for h in FLOOR_RAMP], np.uint8)
    cuts = [42, 64, 96]                                        # 缝 / 暗铁 / 铁 / 高光 的分界
    idx = np.digitize(l2, cuts)
    out = ramp[idx]
    a[..., :3] = out
    if brass.any():
        a[brass] = snap(np.dstack([rgbf.astype(np.uint8), np.full(lu.shape, 255, np.uint8)]), B['brass'])[brass]
    a[0, :, :] = a[1, :, :]
    a[:, 0, :] = a[:, 1, :]
    return a


def export_floor(folder, drop=''):
    src = RAW / folder
    fs = sorted(src.glob('tile_*.png'), key=lambda p: int(p.stem.split('_')[1]))
    drops = {int(x) for x in drop.split(',') if x}
    tiles = []
    for i, f in enumerate(fs):
        if i in drops:
            continue
        tiles.append(floor_tile(np.asarray(Image.open(f).convert('RGBA'))))
    # 按「花样多少」排：亮度标准差小的（素板）在前
    tiles.sort(key=lambda t: (t[..., :3].astype(float) @ [0.299, 0.587, 0.114]).std())
    plain = sum(1 for t in tiles if (t[..., :3].astype(float) @ [0.299, 0.587, 0.114]).std() < 14)
    save('spire_px_floor', tiles, f'塔顶地砖 {len(tiles)} 种，每帧 32×32，暗铁板 + 铆钉 + 少量黄铜包边（tiles-pro）。按花样多少排序，前 {plain} 帧是素板（plainFrames），'
         '代码让多数格子用素板；每格随机挑一帧，不翻转。', origin=(0.5, 0.5), extra={'plainFrames': plain})


def export_wall(name, eid, period, x0, n='3', trim='0'):
    a = keyed(IMG / f'{name}.png')
    a = snap(a, OBJ_PAL)
    trim = int(trim)
    if trim:
        a = a[:-trim]
    ys = np.where(a[..., 3].any(1))[0]
    a = a[ys.min():ys.max() + 1]
    period, x0, n = int(period), int(x0), int(n)
    segs = [a[:, x0 + k * period:x0 + (k + 1) * period] for k in range(n)]
    segs = [black_edge(s) for s in segs]
    save(eid, segs, f'{eid}：每帧 {period}×{a.shape[0]}，{n} 种变体，按立柱周期从一整条墙切出来，任意顺序左右接得上，可以平铺；锚点在底边中间。', origin=(0.5, 1.0))


def export_piece(name, eid, note, origin=(0.5, 1.0), extra=None, outline=True):
    a = crop(snap(keyed(IMG / f'{name}.png'), OBJ_PAL))
    if outline:
        a = black_edge(a)
    save(eid, [a], note, origin=origin, extra=extra)


def export_anim(folder, eid, note, fps=8, drop_last=False, origin=(0.5, 1.0), extra=None):
    fs = sorted((RAW / folder).glob('[0-9][0-9].png'))
    frames = [snap(keyed(f), OBJ_PAL) for f in fs]
    if len(frames) > 1:
        frames = frames[1:]                         # 第 0 帧是送进去的原图，循环里不要（不然每圈在原图上顿一下）
    if drop_last:
        frames = frames[:-1]
    # 统一画布：按所有帧的并集外框裁
    al = np.any([f[..., 3] > 0 for f in frames], axis=0)
    ys, xs = np.where(al)
    frames = [black_edge(f[ys.min():ys.max() + 1, xs.min():xs.max() + 1]) for f in frames]
    save(eid, frames, note, origin=origin, fps=fps, loop=True, extra=extra)


def export_decals(names):
    frames = []
    for n in names.split(','):
        a = crop(snap(keyed(IMG / f'{n}.png'), OBJ_PAL))
        c = np.zeros((32, 32, 4), np.uint8)
        h, w = min(32, a.shape[0]), min(32, a.shape[1])
        c[(32 - h) // 2:(32 - h) // 2 + h, (32 - w) // 2:(32 - w) // 2 + w] = a[:h, :w]
        frames.append(c)                            # 贴地零碎不描边（同地牢、锻造室）
    save('spire_px_decal', frames, f'塔顶贴地零碎 {len(frames)} 种（每帧 32×32，居中）：' + '、'.join(n.split('_', 2)[-1].rsplit('_', 1)[0] for n in names.split(',')) +
         '。平贴在地砖上、在人和怪下面，随机翻转；贴地不描边。', origin=(0.5, 0.5))


def qc_all():
    for f in sorted(ART.glob('spire_px_*.png')):
        e = json.loads(DONE.read_text(encoding='utf-8')).get(f.stem, {})
        a = np.asarray(Image.open(f).convert('RGBA'))
        w = e.get('frameWidth', a.shape[1])
        rows = [qc(a[:, i * w:(i + 1) * w]) for i in range(a.shape[1] // w)]
        bad = [i for i, r in enumerate(rows) if r['small_holes'] or r['strays'] or r['parts']]
        print(f.stem, len(rows), '帧', '坏帧', bad, rows[0])


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'floor':
        export_floor(*args)
    elif cmd == 'wall':
        export_wall(*args)
    elif cmd == 'decals':
        export_decals(args[0])
    elif cmd == 'qc':
        qc_all()
