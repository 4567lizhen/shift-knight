"""地牢素材导出：原件（raw/art/pixellab/production/dungeon/）→ public/assets/art/ + manifest。

    python tools/art/px_export_dungeon.py floor <原件文件夹名> [不要的块号,...]

只读本地文件，不联网。
"""
import random
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_palette as PAL  # noqa: E402
import px_export_showroom as EX  # noqa: E402
import px_dungeon as D  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'public' / 'assets' / 'art'
REVIEW = ROOT / 'review' / '美术样张' / '量产'

# 地面统一用一条灰阶：缝最暗，石面落在中灰（代码会整体压暗再打灯，素材本身别太暗）
FLOOR_RAMP = ['#1e1517', '#33231f', '#3d3a3a', '#575250', '#655f52', '#75706b', '#7f7766', '#96908a']
MOSS = ['#47502f', '#626d3c']


def _lum(a):
    return a[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)


def _hue_green(a):
    hsv = cv2.cvtColor(np.ascontiguousarray(a[..., :3]), cv2.COLOR_RGB2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    return (h >= 25) & (h <= 50) & (s >= 60) & (v >= 40)


def recolor_floor(im, shift=0, edges=True):
    """保留原块的石头结构，颜色换成统一的灰阶。缝里一小撮一小撮的苔藓留着，整块绿的石头当普通石头。"""
    a = np.asarray(im.convert('RGBA')).copy()
    hole = a[..., 3] < 128          # 原件每块的四角是透明的圆角，当成石缝
    L = _lum(a)
    lo, mid, hi = np.percentile(L[~hole], 4), np.percentile(L[~hole], 55), np.percentile(L[~hole], 99)
    L[hole] = lo
    # 归一：缝 → 0，石面中位 → 0.62，最亮 → 0.90
    t = np.where(L <= mid, (L - lo) / max(mid - lo, 1) * 0.62, 0.62 + (L - mid) / max(hi - mid, 1) * 0.28)
    t = np.clip(t, 0, 0.999)
    ramp = np.array([PAL.rgb(h) for h in FLOOR_RAMP], np.uint8)
    idx = np.clip((t * len(ramp)).astype(int) + shift, 0, len(ramp) - 1)
    # 原件的约定是石缝在右边和下边（上边、左边石头直接顶到边），拼起来每条边界正好一道缝。
    # 少数块右边或下边没缝，补一道 2 像素的，免得两块石头直接粘在一起。
    if edges == 'rb1':
        # 只留右边、下边各 1 像素的缝（颜色取块里石缝最常见的那一档），左边、上边换成往里的石面。
        # 拼起来每条边界 1 像素，和块里的细缝一样，格子就看不出来了。不能翻转。
        inner = idx[3:-3, 3:-3]
        jc = 1 if (inner == 1).sum() >= (inner == 0).sum() else 0
        idx[0, :] = idx[2, :]
        idx[1, :] = idx[2, :]
        idx[:, 0] = idx[:, 2]
        idx[:, 1] = idx[:, 2]
        idx[-2, :] = idx[-3, :]
        idx[:, -2] = idx[:, -3]
        idx[-1, :] = jc
        idx[:, -1] = jc
    elif edges == 'all1':
        # 四条边都有缝的那批（32 像素）：每条边只留最外 1 像素的缝，往里那一行 / 列换成再往里的石面。
        # 两块拼起来边界正好 2 像素，和块里的缝一样粗，看不出格子。
        idx[1, :] = idx[2, :]
        idx[-2, :] = idx[-3, :]
        idx[:, 1] = idx[:, 2]
        idx[:, -2] = idx[:, -3]
        idx[0, :] = 0
        idx[-1, :] = 0
        idx[:, 0] = 0
        idx[:, -1] = 0
    elif edges:
        edge = np.zeros(idx.shape, bool)
        edge[-2:, :] = True
        edge[:, -2:] = True
        idx[edge & (idx > 1)] = 0
        # 2026-11-24 游戏里看：每块边上这道 2 像素的缝比块里的缝粗，整片地连成规律的大格子。
        # 边缝削成 1 像素（倒数第二行 / 列换成往里一行 / 列的石面），比块里的缝细，格子就淡了。
        idx[-2, :] = idx[-3, :]
        idx[:, -2] = idx[:, -3]
        idx[-1, :] = 0
        idx[:, -1] = 0
    out = ramp[idx]
    g = (_hue_green(a) & ~hole).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(g, connectivity=8)
    moss = np.zeros_like(g, bool)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] <= 40:
            moss |= lab == i
    mo = np.array([PAL.rgb(h) for h in MOSS], np.uint8)
    out[moss] = mo[(L[moss] > np.median(L[moss]) if moss.any() else 0).astype(int)] if moss.any() else out[moss]
    rgba = np.dstack([out, np.full(L.shape, 255, np.uint8)])
    return Image.fromarray(rgba, 'RGBA')


def export_floor(folder, drop='9,10,12,14'):
    src = D.OUT / folder
    bad = {int(x) for x in drop.split(',') if x.strip()}
    tiles = []
    for p in sorted(src.glob('tile_*.png'), key=lambda p: int(p.stem.split('_')[1])):
        k = int(p.stem.split('_')[1])
        im = Image.open(p).convert('RGBA')
        if k in bad or im.size != (64, 64) or (np.asarray(im)[..., 3] < 128).sum() > 500:
            continue
        tiles.append((k, im))
    # 每块挑一个整体亮度偏移，让各块平均亮度差不多，免得拼起来一块块发白或发黑
    frames = []
    for _, im in tiles:
        cand = [recolor_floor(im, shift=s) for s in (-1, 0, 1)]
        means = [_lum(np.asarray(c)).mean() for c in cand]
        frames.append(cand[int(np.argmin([abs(m - 92) for m in means]))])
    sheet = Image.new('RGBA', (64 * len(frames), 64))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (64 * i, 0))
    out = ART / 'tiles' / 'px' / 'dungeon_floor.png'
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    EX.upsert([{'id': 'tile_px_dungeon_floor', 'type': 'spritesheet', 'path': 'art/tiles/px/dungeon_floor.png',
               'frameWidth': 64, 'frameHeight': 64, 'frames': len(frames), 'displayHeight': 128, 'pixelArt': True,
               'status': 'sample',
               'note': f'地牢地面 {len(frames)} 种变体，每帧 64×64 像素，大小不一的旧石板，每帧随机挑一种拼；'
                       '**不要翻转**（石缝只画在每块的右边和下边，翻了会出现双缝或没缝）。颜色是平的中灰，压暗和打灯交给代码。'}])
    # 样张：随机拼一片，原样 ×2
    rnd = random.Random(3)
    field = Image.new('RGBA', (64 * 10, 64 * 6))
    for y in range(6):
        for x in range(10):
            f = rnd.choice(frames)
            field.alpha_composite(f, (64 * x, 64 * y))
    field.resize((field.width * 2, field.height * 2), Image.NEAREST).save(REVIEW / '地牢地面_统一色后随机拼.png')
    print('地面', len(frames), '帧 →', out.relative_to(ROOT), '用了原件块号', [k for k, _ in tiles])
    return frames


def export_floor32(folder='slab32_5300', drop='7'):
    """A3 定稿后的地面（2026-11-24）：32 像素一块，石头 8–20 像素，接近 A3 的不规则暗石板。
    这批原件四条边都有粗缝，拼起来格子很明显；导出时只留右边、下边各 1 像素的缝（颜色和块里的缝一样），边界就和块里的细缝一样，不能翻转。"""
    src = D.OUT / folder
    bad = {int(x) for x in drop.split(',') if x.strip()}
    tiles = [(int(p.stem.split('_')[1]), Image.open(p).convert('RGBA'))
             for p in sorted(src.glob('tile_*.png'), key=lambda p: int(p.stem.split('_')[1]))]
    tiles = [(k, im) for k, im in tiles if k not in bad and im.size == (32, 32)]
    frames = []
    for _, im in tiles:
        cand = [recolor_floor(im, shift=s, edges='rb1') for s in (-1, 0, 1)]
        means = [_lum(np.asarray(c)).mean() for c in cand]
        frames.append(cand[int(np.argmin([abs(m - 88) for m in means]))])
    T = 32
    sheet = Image.new('RGBA', (T * len(frames), T))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (T * i, 0))
    out = ART / 'tiles' / 'px' / 'dungeon_floor.png'
    sheet.save(out)
    EX.upsert([{'id': 'tile_px_dungeon_floor', 'type': 'spritesheet', 'path': 'art/tiles/px/dungeon_floor.png',
                'frameWidth': T, 'frameHeight': T, 'frames': len(frames), 'displayHeight': T * 2, 'pixelArt': True,
                'status': 'sample',
                'note': f'地牢地面 {len(frames)} 种变体，每帧 {T}×{T} 像素，大小不一的暗石板（A3 定稿），每格随机挑一种；'
                        '石缝只在右边、下边各 1 像素，**不要翻转**；每行照旧随机错开。颜色是平的中灰，压暗和打灯交给代码。'}])
    rnd = random.Random(3)
    field = Image.new('RGBA', (T * 20, T * 12))
    for y in range(12):
        for x in range(20):
            f = rnd.choice(frames)
            field.alpha_composite(f, (T * x, T * y))
    field.resize((field.width * 2, field.height * 2), Image.NEAREST).save(REVIEW / '地牢地面_A3_32像素随机拼.png')
    print('地面', len(frames), '帧', T, '像素，用了原件块号', [k for k, _ in tiles])
    return frames


IMG = D.PR.OUT / 'img'


def _clean(im, kind='base'):
    im = im.convert('RGBA')
    bb = im.getbbox()
    return PAL.snap(im.crop(bb) if bb else im, kind)


def export_wall(name='dungeon_wall_4400', cuts=((13, 37), (37, 61), (103, 126), (126, 149))):
    """长墙按石柱中线切段：每段左边是半根柱、右边是半根柱，任意顺序拼起来都是整根柱子。不够 24 宽的在砖面中间补一列。"""
    src = Image.open(IMG / f'{name}.png').convert('RGBA')
    bb = src.getbbox()
    top, bottom = bb[1], bb[3]
    W = max(b - a for a, b in cuts)
    frames = []
    for a, b in cuts:
        seg = np.asarray(src.crop((a, top, b, bottom)))
        while seg.shape[1] < W:
            mid = seg.shape[1] // 2
            seg = np.concatenate([seg[:, :mid + 1], seg[:, mid:]], axis=1)
        frames.append(PAL.snap(Image.fromarray(seg, 'RGBA'), 'base'))
    H = bottom - top
    sheet = Image.new('RGBA', (W * len(frames), H))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (W * i, 0))
    out = ART / 'tiles' / 'px' / 'dungeon_wall.png'
    sheet.save(out)
    EX.upsert([{'id': 'wall_px_dungeon', 'type': 'spritesheet', 'path': 'art/tiles/px/dungeon_wall.png',
                'frameWidth': W, 'frameHeight': H, 'frames': len(frames), 'displayHeight': H * 2, 'origin': [0.5, 1],
                'pixelArt': True, 'status': 'sample',
                'note': f'地牢矮墙段 {len(frames)} 种，每帧 {W}×{H} 像素，暗石砖 + 顶上锈铁管；两头各半根石柱，'
                        '任意顺序拼都接得上。按直段出，代码照旧转到圆的切线方向。不要水平翻转以外的翻转。'}])
    print('墙', len(frames), '段，每段', W, '×', H)
    return frames


def _rotsprite(im, deg, k=8):
    """像素图旋转：放大 k 倍（最近邻）→ 转 → 每 k×k 取出现最多的颜色，边缘不糊、不出新颜色。"""
    big = im.resize((im.width * k, im.height * k), Image.NEAREST).rotate(-deg, resample=Image.NEAREST)
    a = np.asarray(big)
    h, w = im.height, im.width
    blocks = a.reshape(h, k, w, k, 4).transpose(0, 2, 1, 3, 4).reshape(h, w, k * k, 4)
    # 取每格中间那一小块的众数（中心采样更稳）
    c = k // 2
    core = a.reshape(h, k, w, k, 4)[:, c - 2:c + 2, :, c - 2:c + 2, :].transpose(0, 2, 1, 3, 4).reshape(h, w, 16, 4)
    out = np.zeros((h, w, 4), np.uint8)
    keys = (core[..., 0].astype(np.int64) << 24) | (core[..., 1].astype(np.int64) << 16) | (core[..., 2].astype(np.int64) << 8) | core[..., 3]
    for y in range(h):
        for x in range(w):
            vals, cnt = np.unique(keys[y, x], return_counts=True)
            v = int(vals[cnt.argmax()])
            out[y, x] = [(v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255, v & 255]
    del blocks
    return Image.fromarray(out, 'RGBA')


def export_gear(name, gid, frames=36, fps=6, full_id=None):
    """墙上的大齿轮：一张正面图转一整圈，切成 frames 帧，循环播放就是在慢慢转。
    帧条宽 = 边长 × 帧数，大齿轮要控制在 4096 以内（有的显卡贴图最大 4096）。"""
    im = _clean(Image.open(IMG / f'{name}.png'))
    s = max(im.size) + 2
    sq = Image.new('RGBA', (s, s))
    sq.alpha_composite(im, ((s - im.width) // 2, (s - im.height) // 2))
    fr = [sq] + [_rotsprite(sq, 360 * i / frames) for i in range(1, frames)]
    sheet = Image.new('RGBA', (s * frames, s))
    for i, f in enumerate(fr):
        sheet.alpha_composite(f, (s * i, 0))
    out = ART / 'props' / 'px' / f'{gid}.png'
    sheet.save(out)
    r = im.width // 2
    e = {'id': full_id or f'prop_px_{gid}', 'type': 'spritesheet', 'path': f'art/props/px/{gid}.png',
         'frameWidth': s, 'frameHeight': s, 'frames': frames, 'fps': fps, 'displayHeight': s * 2,
         'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
         'note': f'墙后的大齿轮，{s}×{s} 像素（齿尖半径约 {r}），{frames} 帧转一整圈（顺时针），循环播放；'
                 '咬合的两个齿轮一个正放一个倒放（帧倒序）就是反着转，转速按半径反比。锚点在轴心。'
                 'sparks 是左右两侧齿尖的咬合点（离锚点的美术像素），和别的齿轮咬在哪边就用哪个。'}
    if full_id:
        e['sparks'] = [{'x': r - 2, 'y': 0}, {'x': -(r - 2), 'y': 0}]
    EX.upsert([e])
    print('齿轮', gid, s, '像素', frames, '帧')
    return fr


def export_arch(name='dungeon_arch_4600', cut_bottom=6):
    """出入口：拱形石洞。去掉底下那摊土和草，洞里涂成最暗的墨色，绿光交给代码（manifest 里的 light）。"""
    src = Image.open(IMG / f'{name}.png').convert('RGBA')
    bb = src.getbbox()
    im = src.crop((bb[0], bb[1], bb[2], bb[3] - cut_bottom))
    im = PAL.snap(im, 'base')
    a = np.asarray(im).copy()
    L = a[..., :3].astype(int) @ [299, 587, 114] // 1000
    a[(a[..., 3] > 0) & (L < 20)] = list(PAL.rgb('#1e1517')) + [255]
    im = Image.fromarray(a, 'RGBA')
    im.save(ART / 'props' / 'px' / 'dungeon_arch.png')
    EX.upsert([{'id': 'gate_px_dungeon', 'type': 'image', 'path': 'art/props/px/dungeon_arch.png',
                'displayHeight': im.height * 2, 'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample',
                'light': {'x': 0, 'y': -int(im.height * 0.35), 'radius': 150, 'color': '#7CFF4F'},
                'note': f'地牢出入口：拱形石洞，{im.width}×{im.height} 像素，锚点在底边中间，整个罩在墙的缺口上；'
                        '洞里是黑的，毒绿光由 light 打（来怪预警时代码再加亮）。'}])
    print('拱门', im.size)
    return im


# 墙面石头（比地面暗一档，在背景里）
WALL_RAMP = ['#1e1517', '#33231f', '#3d3a3a', '#4e4a40', '#575250', '#655f52', '#75706b']


def _ramp_recolor(a, ramp, lo_pct=4, hi_pct=99):
    """按亮度把不透明像素映射到一条色阶上，保留明暗结构，颜色统一。"""
    solid = a[..., 3] > 127
    L = _lum(a)
    lo, hi = np.percentile(L[solid], lo_pct), np.percentile(L[solid], hi_pct)
    t = np.clip((L - lo) / max(hi - lo, 1), 0, 0.999)
    rr = np.array([PAL.rgb(h) for h in ramp], np.uint8)
    out = a.copy()
    out[solid, :3] = rr[(t[solid] * len(rr)).astype(int)]
    out[..., 3] = np.where(solid, 255, 0)
    return out


def export_wallface(name='a3_wallface', period=34, x=140, pipe_rows=10):
    """北半圈的高墙面：从一整条墙里切出正好一个花纹周期，左右自己接自己，横着无限平铺。
    顶上的锈管按色板锁色；下面的石头原图是蓝的，锁色板会糊成一片黑，改成按亮度映射到墙面色阶。"""
    src = Image.open(IMG / f'{name}.png').convert('RGBA')
    x0, y0, x1, y1 = src.getbbox()
    seg = np.asarray(src.crop((x, y0, x + period, y1))).copy()
    top = np.asarray(PAL.snap(Image.fromarray(seg[:pipe_rows], 'RGBA'), 'base'))
    body = _ramp_recolor(seg[pipe_rows:], WALL_RAMP)
    out = Image.fromarray(np.concatenate([top, body], 0), 'RGBA')
    out.save(ART / 'tiles' / 'px' / 'wall_high.png')
    EX.upsert([{'id': 'wall_px_high', 'type': 'spritesheet', 'path': 'art/tiles/px/wall_high.png',
                'frameWidth': out.width, 'frameHeight': out.height, 'frames': 1,
                'displayHeight': out.height * 2, 'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample',
                'note': f'北半圈的高墙面，每帧 {out.width}×{out.height} 像素，每帧一种变体（现在只有 1 种），'
                        '左右自己接自己（正好一个花纹周期），横着平铺；竖直摆、不旋转，底边贴着圆一段段错开出弧度。顶上一根锈管。'}])
    print('墙面', out.size)
    return out


def export_piece(name, gid, kind='base', ramp=None, light=None, note='', origin=(0.5, 1)):
    """单张场景件：去掉散像素，锁色（或按亮度映射到色阶），登记。"""
    im = EX.keep_main(Image.open(IMG / f'{name}.png').convert('RGBA'))
    bb = im.getbbox()
    im = im.crop(bb)
    if ramp:
        im = Image.fromarray(_ramp_recolor(np.asarray(im).copy(), ramp), 'RGBA')
    else:
        im = PAL.snap(im, kind)
    im.save(ART / 'props' / 'px' / f'{gid}.png')
    e = {'id': gid, 'type': 'image', 'path': f'art/props/px/{gid}.png', 'displayHeight': im.height * 2,
         'origin': list(origin), 'pixelArt': True, 'status': 'sample', 'note': f'{im.width}×{im.height} 像素。{note}'}
    if light:
        e['light'] = light
    EX.upsert([e])
    print(gid, im.size)
    return im


def drop_ids(*ids):
    """从 manifest 里删掉这些编号（改名时用）。"""
    import json
    m = json.loads(EX.MANIFEST.read_text(encoding='utf-8'))
    keep = [a for a in m['assets'] if a['id'] not in ids]
    print('删掉', len(m['assets']) - len(keep), '条')
    with open(EX.MANIFEST, 'w', encoding='utf-8') as f:
        f.write('{\n  "version": 1,\n  "assets": [\n')
        f.write(',\n'.join('    ' + json.dumps(a, ensure_ascii=False) for a in keep))
        f.write('\n  ]\n}\n')


def export_a3_batch1():
    """A3 第一批，按主线 2026-11-24 定的编号：wall_px_high、gate_px_sewer_wall / _floor、mach_px_*。"""
    export_wallface()
    export_piece('a3_outlet_b', 'gate_px_sewer_wall', 'scene', light={'x': 0, 'y': -40, 'radius': 160, 'color': '#7CFF4F'},
                 note='北边 3 个出入口：嵌在高墙上的圆形下水道出口，锈铁圈、断栅栏，底下淌绿色污水。锚点在底边中间（污水落地处）。'
                      '洞里绿光走 light，来怪时代码加亮。不旋转。')
    export_piece('a3_hole', 'gate_px_sewer_floor', 'scene', light={'x': 0, 'y': 0, 'radius': 120, 'color': '#7CFF4F'},
                 origin=(0.5, 0.5), note='南边 3 个出入口：地上的圆形下水道口（俯视），平贴在地上，怪从里面爬出来。锚点在正中。')
    for n, g, nt in [('a3_pipe_v', 'mach_px_pipe_v', '竖管，下端一个小弯头和阀门。'), ('a3_pipe_elbow', 'mach_px_pipe_elbow', '粗弯管。'),
                     ('a3_piston', 'mach_px_piston', '蒸汽活塞柱。'), ('a3_chain', 'mach_px_chain', '垂下来的铁链。'),
                     ('a3_box', 'mach_px_box', '带压力表的铆钉铁机箱。')]:
        export_piece(n, g, 'base', note=nt + '墙后机械，摆在北半圈墙后、从墙顶露出来，不旋转。锚点在底边中间。')
    export_gear('a3_gear_huge', 'mach_gear_huge', frames=24, fps=4, full_id='mach_px_gear_huge')
    export_gear('a3_gear_mid', 'mach_gear_mid', frames=24, fps=5, full_id='mach_px_gear_mid')


BACK_RAMP = ['#1e1517', '#33231f', '#3d3a3a', '#4e4a40', '#575250', '#655f52']  # 后墙比墙面再暗一档


def export_backwall(name='b2_back_2', P=44, Q=36):
    """北边机械上面那条黑带的后墙砖：在砖面里找一块 P×Q（横竖都是花纹周期）、四边接缝差最小的，横竖都能无缝平铺。"""
    src = Image.open(IMG / f'{name}.png').convert('RGBA')
    a = np.asarray(src).astype(float)
    x0, y0, x1, y1 = src.getbbox()
    best = None
    for y in range(y0 + 8, y1 - Q - 14):
        for x in range(x0 + 1, x0 + 130 - P):
            d = (np.abs(a[y:y + Q, x + P] - a[y:y + Q, x]).mean() + np.abs(a[y + Q, x:x + P] - a[y, x:x + P]).mean())
            if best is None or d < best[0]:
                best = (d, x, y)
    _, x, y = best
    tile = _ramp_recolor(np.asarray(src.crop((x, y, x + P, y + Q))).copy(), BACK_RAMP)
    out = Image.fromarray(tile, 'RGBA')
    out.save(ART / 'tiles' / 'px' / 'wall_back.png')
    EX.upsert([{'id': 'wall_px_back', 'type': 'spritesheet', 'path': 'art/tiles/px/wall_back.png',
                'frameWidth': P, 'frameHeight': Q, 'frames': 1, 'displayHeight': Q * 2, 'pixelArt': True, 'status': 'sample',
                'note': f'后墙砖，每帧 {P}×{Q} 像素，横竖都能无缝平铺；填北边高墙和机械后面、一直到屏幕顶的那片黑。比墙面暗一档，不旋转、不翻转。'}])
    big = Image.new('RGBA', (P * 6, Q * 4))
    for yy in range(4):
        for xx in range(6):
            big.alpha_composite(out, (xx * P, yy * Q))
    big.resize((big.width * 3, big.height * 3), Image.NEAREST).save(REVIEW / '后墙砖_平铺.png')
    print('后墙砖', P, Q, '接缝差', round(best[0], 1))


def export_wall_variants():
    """高墙面加 2 种变体：在原来那段上贴竖管 / 铁板，贴的东西不碰左右两边，所以照样左右自己接自己。"""
    base = Image.open(ART / 'tiles' / 'px' / 'wall_high.png').convert('RGBA')
    W, H = 34, base.height
    base = base.crop((0, 0, W, H))
    pipe = EX.keep_main(Image.open(IMG / 'b2_pipe_tall.png').convert('RGBA'))
    pipe = PAL.snap(pipe.crop(pipe.getbbox()), 'base')
    v2 = base.copy()
    pw = pipe.width
    v2.alpha_composite(pipe.crop((0, 0, pw, H - 10)), ((W - pw) // 2, 8))      # 一根竖管从锈管下面一直通到墙脚
    box = Image.open(ART / 'props' / 'px' / 'mach_px_box.png').convert('RGBA')
    plate = box.crop((4, 4, 4 + 24, 4 + 22))                                      # 从铁机箱上切一块铆钉铁板
    v3 = base.copy()
    v3.alpha_composite(plate, ((W - 24) // 2, 22))
    sheet = Image.new('RGBA', (W * 3, H))
    for i, f in enumerate([base, v2, v3]):
        sheet.alpha_composite(f, (W * i, 0))
    sheet.save(ART / 'tiles' / 'px' / 'wall_high.png')
    EX.upsert([{'id': 'wall_px_high', 'type': 'spritesheet', 'path': 'art/tiles/px/wall_high.png',
                'frameWidth': W, 'frameHeight': H, 'frames': 3, 'displayHeight': H * 2, 'origin': [0.5, 1], 'pixelArt': True,
                'status': 'sample',
                'note': f'北半圈的高墙面，每帧 {W}×{H} 像素，3 种变体（素墙 / 中间一根竖管 / 中间一块铆钉铁板），'
                        '左右自己接自己、互相也接得上，横着平铺；竖直摆、不旋转，底边贴着圆一段段错开出弧度。'
                        '素墙多放一些（比如 2:1:1）。'}])
    print('高墙面 3 种变体')


def export_drain(folder='drain_5600'):
    """排水沟路面套件：每帧 32×32，沟以外的地面挖成透明，叠在地砖上用。按连接方向（N=1, E=2, S=4, W=8 相加）排帧。"""
    import json
    d = D.OUT / folder
    rules = json.loads((d / 'tiles.json').read_text(encoding='utf-8'))['tile_rules']['tiles']
    by_mask = {}
    for k, v in sorted(rules.items(), key=lambda kv: int(kv[0].split('_')[1])):
        if v['mask'] and v['mask'] not in by_mask:
            by_mask[v['mask']] = k
    lo, hi = 5, 28                                 # 沟（含两边石沿）占的那一条：5..27
    frames, order = [], []
    for mask in range(1, 16):
        k = by_mask.get(mask)
        if not k:
            continue
        a = np.asarray(PAL.snap(Image.open(d / f'{k}.png').convert('RGBA'), 'scene')).copy()
        keep = np.zeros((32, 32), bool)
        keep[lo:hi, lo:hi] = True
        if mask & 1:
            keep[:hi, lo:hi] = True
        if mask & 4:
            keep[lo:, lo:hi] = True
        if mask & 2:
            keep[lo:hi, lo:] = True
        if mask & 8:
            keep[lo:hi, :hi] = True
        if mask in (1, 2, 4, 8):                  # 断头：网站画成了带圆箅子的一块，整块留着
            keep[:] = True if mask in (2, 8) else keep
        a[~keep] = 0
        frames.append(Image.fromarray(a, 'RGBA'))
        order.append(mask)
    sheet = Image.new('RGBA', (32 * len(frames), 32))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (32 * i, 0))
    sheet.save(ART / 'tiles' / 'px' / 'drain.png')
    names = {1: 'N', 2: 'E', 4: 'S', 8: 'W'}
    desc = '；'.join(f'第 {i} 帧 = ' + '+'.join(names[b] for b in (1, 2, 4, 8) if m & b) for i, m in enumerate(order))
    EX.upsert([{'id': 'tile_px_drain', 'type': 'spritesheet', 'path': 'art/tiles/px/drain.png', 'frameWidth': 32,
                'frameHeight': 32, 'frames': len(frames), 'displayHeight': 64, 'pixelArt': True, 'status': 'sample',
                'connections': order,
                'note': f'排水沟套件，每帧 32×32，叠在地砖上（沟以外透明）。connections 是每帧连的方向，N=1、E=2、S=4、W=8 相加。'
                        f'{desc}。只连一边的是断头：E、W 两个是带圆箅子的整块。不旋转、不翻转。'}])
    print('排水沟', len(frames), '帧', order)


def export_ceil():
    """天花板水管（近景剪影）：长管一段 + 弯头一个。drips 是漏水点（离锚点的美术像素），锚点在正中。"""
    out = []
    for name, gid, find in [('b2_ceil_long', 'ceil_px_long', 'slime'), ('b2_ceil_bend', 'ceil_px_bend', 'slime')]:
        im = EX.keep_main(Image.open(IMG / f'{name}.png').convert('RGBA'), frac=0.02)
        im = PAL.snap(im.crop(im.getbbox()), 'scene')
        a = np.asarray(im).copy()
        green = (a[..., 1] > a[..., 0] + 40) & (a[..., 1] > a[..., 2] + 20) & (a[..., 3] > 0)
        if gid == 'ceil_px_bend':
            # 原图在管口下面画了一摊泼出来的绿液；挂在天花板上会悬在半空，只留管口里的，泼出来的那摊去掉
            yy = np.arange(a.shape[0])[:, None] * np.ones(a.shape[1])[None, :]
            a[green & (yy > a.shape[0] * 0.82)] = 0
            im = Image.fromarray(a, 'RGBA')
            im = im.crop(im.getbbox())
            a = np.asarray(im).copy()
            green = (a[..., 1] > a[..., 0] + 40) & (a[..., 1] > a[..., 2] + 20) & (a[..., 3] > 0)
            ys, xs = np.nonzero(green)
            i = int(np.argmax(ys))
            drips = [{'x': int(xs[i]) - im.width // 2, 'y': int(ys[i]) - im.height // 2}]
            im.save(ART / 'props' / 'px' / f'{gid}.png')
            EX.upsert([{'id': gid, 'type': 'image', 'path': f'art/props/px/{gid}.png', 'displayHeight': im.height * 2,
                        'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample', 'drips': drips,
                        'note': f'天花板上的水管弯头（近景），{im.width}×{im.height} 像素，画在最上层、代码压成暗剪影；'
                                '管口往外淌绿液，drips 是滴落点（离锚点的美术像素）。锚点在正中。'}])
            out.append((gid, im.size, drips))
            continue
        ys, xs = np.nonzero(green)
        drips = []
        if len(xs):
            # 每一撮绿色取最下面那一点当漏水点
            for cx in sorted(set((xs // 12).tolist())):
                sel = (xs // 12) == cx
                i = np.argmax(ys[sel])
                drips.append({'x': int(xs[sel][i]) - im.width // 2, 'y': int(ys[sel][i]) - im.height // 2})
        im.save(ART / 'props' / 'px' / f'{gid}.png')
        EX.upsert([{'id': gid, 'type': 'image', 'path': f'art/props/px/{gid}.png', 'displayHeight': im.height * 2,
                    'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample', 'drips': drips,
                    'note': f'天花板上的水管（近景），{im.width}×{im.height} 像素，画在最上层、代码压成暗剪影；'
                            'drips 是漏绿液的点（离锚点的美术像素）。锚点在正中。'}])
        out.append((gid, im.size, drips))
    print(out)


def export_ceil_set(names=('ceil_pipe_a', 'ceil_pipe_b', 'ceil_elbow', 'ceil_tee', 'ceil_beam', 'ceil_cables', 'ceil_chain')):
    """天花板一套（Jacky 2026-11-24：显出在地底下）：锁色、去散像素；drips = 每撮毒绿最下面那一点（离锚点的美术像素），锚点在正中。
    桁架那张四边都被画布切断、交叉乱，没用。"""
    entries, info = [], []
    for name in names:
        im = EX.keep_main(Image.open(IMG / f'{name}.png').convert('RGBA'), frac=0.02)
        im = PAL.snap(im.crop(im.getbbox()), 'scene')
        a = np.asarray(im)
        green = (a[..., 1].astype(int) > a[..., 0].astype(int) + 40) & (a[..., 1].astype(int) > a[..., 2].astype(int) + 20) & (a[..., 3] > 0)
        drips = []
        if green.any():
            n, lab, st, _ = cv2.connectedComponentsWithStats(green.astype(np.uint8), connectivity=8)
            for i in range(1, n):
                ys, xs = np.nonzero(lab == i)
                j = int(np.argmax(ys))
                drips.append({'x': int(xs[j]) - im.width // 2, 'y': int(ys[j]) - im.height // 2})
        gid = 'ceil_px_' + name.split('_', 1)[1]
        im.save(ART / 'props' / 'px' / f'{gid}.png')
        e = {'id': gid, 'type': 'image', 'path': f'art/props/px/{gid}.png', 'displayHeight': im.height * 2,
             'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
             'note': f'天花板上的东西（近景剪影），{im.width}×{im.height} 美术像素，画在最上层、代码压暗；锚点在正中。'
                     + ('drips 是漏绿液的点。' if drips else '')}
        if drips:
            e['drips'] = drips
        entries.append(e)
        info.append((gid, im.size, len(drips)))
    EX.upsert(entries)
    print(info)


def export_pipe_tall():
    export_piece('b2_pipe_tall', 'mach_px_pipe_tall', 'base', note='一根通到顶的高竖管，摆在后墙前、机械之间。锚点在底边中间。')


def export_orb_big(name='orb_big_0'):
    """大能量球：锁 energy 色板，3 帧闪烁（中间一帧亮一级），和小球同一套做法。代码不要再放大。"""
    base = EX.keep_main(PAL.snap(Image.open(IMG / f'{name}.png').convert('RGBA'), 'energy'))
    bb = base.getbbox()
    base = base.crop((bb[0] - 1, bb[1] - 1, bb[2] + 1, bb[3] + 1))
    # 原图左右各伸出一个小尖，像罐子的耳朵：只留圆里的像素，再补一圈墨色描边
    a = np.asarray(base).copy()
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    cy, cx = (a.shape[0] - 1) / 2, (a.shape[1] - 1) / 2
    a[(yy - cy) ** 2 + (xx - cx) ** 2 > (min(a.shape[:2]) / 2 - 1) ** 2] = 0
    base = EX.ink_ring(Image.fromarray(a, 'RGBA'))
    bb = base.getbbox()
    base = base.crop(bb)
    ramp = [PAL.rgb(h) for h in PAL.SPEC['energy']['orb']]
    a = np.asarray(base).copy()
    bright = a.copy()
    for i in range(len(ramp) - 1, 0, -1):
        m = np.all(a[..., :3] == ramp[i - 1], axis=-1) & (a[..., 3] > 0)
        bright[m, :3] = ramp[i]
    frames = [base, Image.fromarray(bright, 'RGBA'), base]
    w, h = base.size
    strip = Image.new('RGBA', (w * 3, h))
    for i, f in enumerate(frames):
        strip.paste(f, (i * w, 0))
    strip.save(ART / 'fx' / 'px' / 'orb_big.png')
    EX.upsert([{'id': 'orb_big', 'type': 'spritesheet', 'path': 'art/fx/px/orb_big.png', 'frameWidth': w, 'frameHeight': h,
                'frames': 3, 'fps': 6, 'displayHeight': h * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                'note': f'大能量球（值 ≥ 5），{w}×{h} 像素，原生画的，代替「小球放大 1.5 倍」，像素大小和全场一样。3 帧闪烁。'}])
    print('大能量球', w, h)


def export_glow():
    """怪身上的毒绿发光件（只取最亮的毒绿 #7CFF4F）抠成同尺寸的发光图 <编号>_glow，代码画的时候不压暗，黑暗里也看得见。"""
    import json
    man = json.loads(EX.MANIFEST.read_text(encoding='utf-8'))
    glow = np.array(PAL.rgb('#7cff4f'), np.uint8)
    add = []
    for a in man['assets']:
        if not (a['id'].startswith('enemy_') and a.get('pixelArt')) or a['id'].endswith('_glow'):
            continue
        im = np.asarray(Image.open(ROOT / 'public' / 'assets' / a['path']).convert('RGBA'))
        m = (im[..., :3] == glow).all(-1) & (im[..., 3] > 0)
        if not m.any():
            continue
        out = np.zeros_like(im)
        out[m] = list(glow) + [255]
        rel = a['path'].replace('.png', '_glow.png')
        Image.fromarray(out, 'RGBA').save(ROOT / 'public' / 'assets' / rel)
        e = {k: v for k, v in a.items() if k not in ('note', 'status')}
        e.update({'id': a['id'] + '_glow', 'path': rel, 'status': 'sample',
                  'note': f'{a["id"]} 的发光件（毒绿），和本体同帧同尺寸同锚点，叠在本体上、不受环境光压暗。'})
        add.append(e)
        print(e['id'], int(m.sum()), '像素')
    EX.upsert(add)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'a3':
        drop_ids('wall_px_face', 'gate_px_outlet', 'gate_px_hole', 'wall_px_gear_huge', 'wall_px_gear_mid',
                 'wall_px_pipe_v', 'wall_px_pipe_elbow', 'wall_px_piston', 'wall_px_chain', 'wall_px_box')
        export_a3_batch1()
        raise SystemExit(0)
    if cmd == 'glow':
        export_glow()
        raise SystemExit(0)
    if cmd == 'floor':
        export_floor(*sys.argv[2:4])
    elif cmd == 'floor32':
        export_floor32(*sys.argv[2:4])
    elif cmd == 'wall':
        export_wall()
    elif cmd == 'gears':
        export_gear('dungeon_gear_big', 'gear_big')
        export_gear('dungeon_gear_small', 'gear_small')
    elif cmd == 'arch':
        export_arch()
    else:
        raise SystemExit(__doc__)
