"""锻造室地图素材导出：raw 里的 PixelLab 原图 → public/assets/art/forge/，登记 manifest（编号都是 forge_px_ 开头）。

    python tools/art/px_forge_export.py floor [原件文件夹] [去掉的块号,逗号分隔]
    python tools/art/px_forge_export.py wall <原件名> <周期> <起点x>
    python tools/art/px_forge_export.py piece <原件名> <编号> [origin_y] [描述]
    python tools/art/px_forge_export.py sample                 在本地拼一屏看（不进游戏）

只做不改长相的事：抠底、去散点、锁色板 / 按亮度映射到色阶、裁切、切周期、外轮廓改纯黑 1 格（2026-11-26 Jacky 的规矩）。
只读本地文件，不联网。
"""
import json
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_palette as PAL  # noqa: E402
import px_export_showroom as EX  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge'
IMG = RAW / 'img'
ART = ROOT / 'public' / 'assets' / 'art' / 'forge'
REVIEW = Path('D:/GameDev/Shift Knight/review/美术样张/锻造室')

B = PAL.SPEC['base']
COLD = PAL.SPEC['enemy']['cold_steel']
# 地面色阶（暗 → 亮）：缝用墨，钢板四档冷钢，最亮一档给铆钉和铁屑
FLOOR_RAMP = ['#1e1517', '#3d3a3a', '#4b5160', '#69707f', '#8c94a2']
# 北墙：比地面暗一档（墙在后面）
WALL_RAMP = ['#1e1517', '#33231f', '#3d3a3a', '#4b5160', '#69707f', '#8c94a2']
OBJ_PAL = B['ink'] + B['iron'] + COLD + B['brass'] + B['rust'][:2]
MOLTEN = ['#5c1a0c', '#8a2a10', '#c0481a', '#f08a2a', '#ffd27a']
BLACK = (0, 0, 0)


def lum(a):
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def ramp_recolor(a, ramp, lo_pct=2, hi_pct=99.5, mean_t=None):
    """按亮度把不透明像素映射到一条色阶上（保留明暗结构，颜色统一）。mean_t：把平均档位拉到这个值（0–1），各块亮度拉齐"""
    a = a.copy()
    solid = a[..., 3] > 127
    L = lum(a.astype(np.float32))
    lo, hi = np.percentile(L[solid], lo_pct), np.percentile(L[solid], hi_pct)
    t = np.clip((L - lo) / max(hi - lo, 1), 0, 0.999)
    if mean_t is not None:
        m = t[solid].mean()
        t = np.clip(t + (mean_t - m), 0, 0.999)
    rr = np.array([PAL.rgb(h) for h in ramp], np.uint8)
    a[solid, :3] = rr[(t[solid] * len(rr)).astype(int)]
    a[..., 3] = np.where(solid, 255, 0)
    return a


def snap_list(im, colors):
    """锁到一组颜色上（Lab 最近）"""
    a = np.asarray(im.convert('RGBA')).copy()
    pal = np.array([PAL.rgb(h) for h in colors], np.uint8)
    pl = PAL._lab(pal)
    solid = a[..., 3] >= 128
    px = PAL._lab(a[solid][:, :3])
    d = ((px[:, None, :] - pl[None, :, :]) ** 2).sum(-1)
    a[solid, :3] = pal[d.argmin(1)]
    a[..., 3] = np.where(solid, 255, 0)
    return Image.fromarray(a, 'RGBA')


def black_outline(im):
    """外轮廓一律纯黑 1 格：挨着透明的不透明格子里，暗的直接改纯黑；亮的（原图没描边的地方）在它外面补一格纯黑。"""
    a = np.asarray(im.convert('RGBA')).copy()
    a = np.pad(a, ((1, 1), (1, 1), (0, 0)))
    op = a[..., 3] > 127
    nb = np.zeros_like(op)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb |= np.roll(np.roll(~op, dy, 0), dx, 1)
    edge = op & nb
    dark = lum(a.astype(np.float32)) < 72
    a[edge & dark, :3] = BLACK
    light_edge = edge & ~dark
    out = np.zeros_like(op)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        out |= np.roll(np.roll(light_edge, dy, 0), dx, 1)
    add = out & ~op
    a[add, :3] = BLACK
    a[add, 3] = 255
    # 补上的描边把 1 格宽的小凹口围死了：围出来的小洞（≤ 4 格、走不到图边）也算描边，填黑
    from collections import deque
    op2 = a[..., 3] > 127
    h, w = op2.shape
    seen = np.zeros_like(op2)
    q = deque((y, x) for y in range(h) for x in (0, w - 1) if not op2[y, x])
    q.extend((y, x) for x in range(w) for y in (0, h - 1) if not op2[y, x])
    for y, x in q:
        seen[y, x] = True
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and not op2[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                q.append((ny, nx))
    hole = ~op2 & ~seen
    lab = np.zeros(hole.shape, int)
    n = 0
    for y, x in zip(*np.nonzero(hole)):
        if lab[y, x]:
            continue
        n += 1
        stack = [(y, x)]
        cells = []
        lab[y, x] = n
        while stack:
            cy, cx = stack.pop()
            cells.append((cy, cx))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < h and 0 <= nx < w and hole[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = n
                    stack.append((ny, nx))
        if len(cells) <= 4:
            for cy, cx in cells:
                a[cy, cx, :3] = BLACK
                a[cy, cx, 3] = 255
    im2 = Image.fromarray(a, 'RGBA')
    return im2.crop(im2.getbbox())


def save_sheet(frames, path):
    W, H = frames[0].size
    sheet = Image.new('RGBA', (W * len(frames), H))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (W * i, 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
    return W, H


# ---------------------------------------------------------------- 地面
def floor_recolor(a, base_idx=2, step=26):
    """钢板本身（出现最多的亮度）对到色阶第 base_idx 档，别的像素按和它差多少一档档往上 / 往下；块与块的板色一样"""
    a = a.copy()
    L = lum(a.astype(np.float32))
    hist = np.bincount(np.clip(L.astype(int), 0, 255).ravel(), minlength=256)
    base = float(np.argmax(np.convolve(hist, np.ones(9), 'same')))
    idx = np.clip(np.round(base_idx + (L - base) / step), 0, len(FLOOR_RAMP) - 1).astype(int)
    rr = np.array([PAL.rgb(h) for h in FLOOR_RAMP], np.uint8)
    a[..., :3] = rr[idx]
    a[..., 3] = 255
    return a, float(np.abs(idx - base_idx).mean())


def export_floor(folder='floor_6100', drop='3'):
    """冷钢地砖：钢板主色对齐到同一档冷钢色（floor_recolor）；原件四边都有深缝，拼起来缝是双倍宽，
    只留右边、下边各 1 像素的缝（左边、上边那一行换成挨着它的里面那一行）。按花样多少排序：素板在前（manifest 的 plainFrames = 前几帧是素板），
    代码让大多数格子用素板、花样块偶尔出现。不翻转。"""
    src = RAW / folder
    bad = {int(x) for x in drop.split(',') if x.strip()}
    tiles = sorted(src.glob('tile_*.png'), key=lambda p: int(p.stem.split('_')[1]))
    got = []
    for p in tiles:
        k = int(p.stem.split('_')[1])
        if k in bad:
            continue
        a = np.asarray(Image.open(p).convert('RGBA')).copy()
        if a.shape[:2] != (32, 32):
            continue
        a[0, :] = a[1, :]
        a[:, 0] = a[:, 1]
        a, busy = floor_recolor(a)
        seam = np.array(PAL.rgb(FLOOR_RAMP[0]), np.uint8)
        a[-1, :, :3] = seam
        a[:, -1, :3] = seam
        got.append((busy, k, Image.fromarray(a, 'RGBA')))
    got.sort(key=lambda g: g[0])
    frames = [g[2] for g in got]
    used = [g[1] for g in got]
    plain = sum(1 for g in got if g[0] < 0.12)
    W, H = save_sheet(frames, ART / 'forge_floor.png')
    EX.upsert([{'id': 'forge_px_floor', 'type': 'spritesheet', 'path': 'art/forge/forge_floor.png', 'frameWidth': W, 'frameHeight': H,
                'frames': len(frames), 'displayHeight': H * 2, 'pixelArt': True, 'status': 'sample', 'plainFrames': max(1, plain),
                'note': f'锻造室地面 {len(frames)} 种：冷钢铆接钢板（概念图 1），每帧 {W}×{H}；按花样多少排序，前 plainFrames 帧是素板，'
                        f'代码让大多数格子用素板。缝只在右边、下边各 1 像素，不要翻转。原件块号（按顺序）{used}'}])
    rnd = random.Random(5)
    field = Image.new('RGBA', (32 * 20, 32 * 12))
    for y in range(12):
        for x in range(20):
            f = frames[rnd.randrange(max(1, plain))] if rnd.random() < 0.8 else rnd.choice(frames)
            field.alpha_composite(f, (32 * x, 32 * y))
    REVIEW.mkdir(parents=True, exist_ok=True)
    field.resize((field.width * 2, field.height * 2), Image.NEAREST).save(REVIEW / '正式_地面_随机拼.png')
    print('地面', len(frames), '帧，素板', plain, '，原件块号', used)


# ---------------------------------------------------------------- 北墙
def _cut(name, period, x0, axis=0):
    """从原图里切一段正好一个周期（axis 0 = 横着切，1 = 竖着切），透明一刀切"""
    src = Image.open(IMG / f'{name}.png').convert('RGBA')
    bx0, by0, bx1, by1 = src.getbbox()
    box = (int(x0), by0, int(x0) + int(period), by1) if axis == 0 else (bx0, int(x0), bx1, int(x0) + int(period))
    seg = np.asarray(src.crop(box)).copy()
    seg[..., 3] = np.where(seg[..., 3] > 127, 255, 0)
    return seg


def export_wall(name='forge_wall_a_6300', period=35, starts='98,63', trim_bottom=3):
    """北墙墙面：从整条墙里切正好一个立柱周期（每段一根立柱），左右自己接自己；按亮度映射到 WALL_RAMP（原图是饱和的蓝）。
    切几个起点 = 几种变体（同一个周期，任意顺序都接得上）；顶上一行描成纯黑（墙顶的外轮廓）"""
    frames = []
    for x0 in str(starts).split(','):
        seg = _cut(name, int(period), int(x0))
        # 原图墙脚最底下 3 行那条花边有透明小洞（质检 9 个），裁掉
        seg = seg[:seg.shape[0] - int(trim_bottom)]
        seg = ramp_recolor(seg, WALL_RAMP)
        seg[0, :, :3] = BLACK
        frames.append(Image.fromarray(seg, 'RGBA'))
    W, H = save_sheet(frames, ART / 'forge_wall.png')
    EX.upsert([{'id': 'forge_px_wall', 'type': 'spritesheet', 'path': 'art/forge/forge_wall.png', 'frameWidth': W, 'frameHeight': H,
                'frames': len(frames), 'displayHeight': H * 2, 'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample',
                'note': f'锻造室北墙墙面 {len(frames)} 种，每帧 {W}×{H}，正好一个立柱周期，任意顺序左右都接得上、横着平铺；底边贴墙脚。'}])
    print('北墙', len(frames), '种', W, H)


def export_cap(name='forge_cap2_6304', period=17, x0=146, stripe='forge_cap_6303'):
    """东西南三面的墙顶（从上往下看）：暗钢板带切一个周期；靠场内那一边拼第一次出的那条细警示条（同样按周期截），
    上下沿描纯黑。横着用；竖墙由代码转 90°（像素转直角不变形）。"""
    body = _cut(name, int(period), int(x0))
    st_im = Image.open(IMG / f'{stripe}.png').convert('RGBA')
    st = np.asarray(st_im.crop(st_im.getbbox())).copy()
    best = None
    for p in range(int(period) - 3, int(period) + 4):
        for x in range(0, st.shape[1] - 2 * p):
            d = np.abs(st[:, x:x + p, :3].astype(float) - st[:, x + p:x + 2 * p, :3]).mean()
            if best is None or d < best[0]:
                best = (d, p, x)
    _, sp, sx = best
    strip = st[:, sx:sx + sp]
    reps = int(np.ceil(body.shape[1] / strip.shape[1])) + 1
    strip = np.concatenate([strip] * reps, 1)[:, :body.shape[1]].copy()
    strip[..., 3] = np.where(strip[..., 3] > 127, 255, 0)
    cap = np.concatenate([body, strip], 0)
    cap = np.asarray(snap_list(Image.fromarray(cap, 'RGBA'), OBJ_PAL)).copy()
    cap[0, :, :3] = BLACK
    cap[-1, :, :3] = BLACK
    W, H = save_sheet([Image.fromarray(cap, 'RGBA')], ART / 'forge_cap.png')
    EX.upsert([{'id': 'forge_px_cap', 'type': 'spritesheet', 'path': 'art/forge/forge_cap.png', 'frameWidth': W, 'frameHeight': H,
                'frames': 1, 'displayHeight': H * 2, 'pixelArt': True, 'status': 'sample',
                'note': f'锻造室墙顶（从上往下看）{W}×{H}，横着平铺；警示条在下边（朝场内）。南墙照用，东西墙代码转 90°、警示条朝场内。'}])
    print('墙顶', W, H, '警示条周期', sp)


def _rails(seg, axis):
    """哪几行（axis 0）/ 几列（axis 1）是导轨（有黄色警示色的）"""
    a = seg.astype(int)
    yellow = (a[..., 0] > 150) & (a[..., 1] > 110) & (a[..., 2] < 100) & (a[..., 3] > 0)
    cnt = yellow.sum(1) if axis == 0 else yellow.sum(0)
    return cnt >= 2


def export_belt(name, gid, period, x0, axis, step, fps):
    """传送带：切一个板条周期；带面（两条导轨之间）每帧往前错 step 像素（周期内循环），导轨不动——
    和逐帧画传送带一样，每帧板条往前挪一格，不是拿整张图平移。第 0 帧 → 最后一帧 = 往 +x（横）/ +y（竖）走；反方向倒着播。"""
    seg = _cut(name, period, x0, axis)
    rail = _rails(seg, axis)   # 锁色板之前认导轨（锁完黄色变成浅黄铜，认不出来）
    seg = np.asarray(snap_list(Image.fromarray(seg, 'RGBA'), OBJ_PAL)).copy()
    idx = np.where(rail)[0]
    half = len(rail) // 2
    lo = int(idx[idx < half].max() + 1) if (idx < half).any() else 0
    hi = int(idx[idx >= half].min()) if (idx >= half).any() else len(rail)
    n = period // step
    frames = []
    for k in range(n):
        f = seg.copy()
        if axis == 0:
            f[lo:hi] = np.roll(seg[lo:hi], k * step, axis=1)
            f[0, :, :3] = BLACK
            f[-1, :, :3] = BLACK
        else:
            f[:, lo:hi] = np.roll(seg[:, lo:hi], k * step, axis=0)
            f[:, 0, :3] = BLACK
            f[:, -1, :3] = BLACK
        frames.append(Image.fromarray(f, 'RGBA'))
    fname = gid.replace('forge_px_', 'forge_') + '.png'
    W, H = save_sheet(frames, ART / fname)
    EX.upsert([{'id': gid, 'type': 'spritesheet', 'path': f'art/forge/{fname}', 'frameWidth': W, 'frameHeight': H, 'frames': n,
                'fps': fps, 'displayHeight': H * 2, 'pixelArt': True, 'status': 'sample', 'band': [lo, hi],
                'note': f'锻造室传送带（{"横" if axis == 0 else "竖"}）每帧 {W}×{H}，{n} 帧一圈、每帧板条往{"右" if axis == 0 else "下"}走 {step} 像素'
                        f'（{fps} 帧/秒 = 每秒 {step * fps} 美术像素 = 游戏里 {step * fps * 2} 像素）；导轨不动。顺着带子方向平铺；反方向倒着播。'
                        f'band = 带面占的{"行" if axis == 0 else "列"}'}])
    print(gid, n, '帧', W, H, '带面', lo, hi)


def export_trough(folder='trough_6200', lo=7, hi=25):
    """空熔炼槽（tiles-pro roads，每帧 32×32）：槽和两边槽沿以外的地面挖透明，叠在地砖上。按连接方向（N=1, E=2, S=4, W=8）排帧。
    原件缺 E+S（6）、S+W（12）两个拐角：用 N+E（3）、N+W（9）上下翻过来。槽底（铁水灌进去的地方）是 bed 那几行 / 列。"""
    d = RAW / folder
    rules = json.loads((d / 'tiles.json').read_text(encoding='utf-8'))['tile_rules']['tiles']
    by_mask = {}
    for k, v in sorted(rules.items(), key=lambda kv: int(kv[0].split('_')[1])):
        if v['mask'] and v['mask'] not in by_mask:
            by_mask[v['mask']] = k
    pal = B['ink'] + COLD + B['iron'][:5]
    frames, order, flipped = [], [], []
    for mask in range(1, 16):
        k = by_mask.get(mask)
        flip = False
        if not k and mask in (6, 12):
            k = by_mask.get({6: 3, 12: 9}[mask])
            flip = True
        if not k:
            continue
        im = Image.open(d / f'{k}.png').convert('RGBA')
        if flip:
            im = im.transpose(Image.FLIP_TOP_BOTTOM)
            flipped.append(mask)
        a = np.asarray(snap_list(im, pal)).copy()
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
        a[~keep] = 0
        frames.append(Image.fromarray(a, 'RGBA'))
        order.append(mask)
    save_sheet(frames, ART / 'forge_trough.png')
    names = {1: 'N', 2: 'E', 4: 'S', 8: 'W'}
    desc = '；'.join(f'第 {i} 帧 = ' + '+'.join(names[b] for b in (1, 2, 4, 8) if m & b) for i, m in enumerate(order))
    EX.upsert([{'id': 'forge_px_trough', 'type': 'spritesheet', 'path': 'art/forge/forge_trough.png', 'frameWidth': 32, 'frameHeight': 32,
                'frames': len(frames), 'displayHeight': 64, 'pixelArt': True, 'status': 'sample', 'connections': order, 'bed': [11, 21],
                'note': f'锻造室空熔炼槽，每帧 32×32，叠在地砖上（槽和槽沿以外透明）。connections = 每帧连的方向（N=1 E=2 S=4 W=8 相加）。{desc}。'
                        f'bed = 槽底占的那几行 / 列（铁水只灌这一条）。拐角 {flipped} 是原件上下翻过来的。不旋转。'}])
    print('熔炼槽', len(frames), '帧', order, '翻过来的', flipped)


# ---------------------------------------------------------------- 单件
def export_piece(name, gid, origin_y=1.0, note='', colors=None, outline=True):
    im = EX.keep_main(Image.open(IMG / f'{name}.png').convert('RGBA'))
    im = im.crop(im.getbbox())
    im = snap_list(im, colors or OBJ_PAL)
    if outline:
        im = black_outline(im)
    path = ART / f'{gid.replace("forge_px_", "forge_")}.png'
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)
    EX.upsert([{'id': gid, 'type': 'image', 'path': f'art/forge/{path.name}', 'displayHeight': im.height * 2,
                'origin': [0.5, float(origin_y)], 'pixelArt': True, 'status': 'sample', 'note': f'{im.width}×{im.height} 像素。{note}'}])
    print(gid, im.size)
    return im


def best_period(a, plo, phi):
    """横着找一个周期：整段和下一段最像的（周期, 起点）"""
    best = None
    for p in range(plo, phi + 1):
        for x in range(0, a.shape[1] - 2 * p + 1):
            d = np.abs(a[:, x:x + p, :3].astype(float) - a[:, x + p:x + 2 * p, :3]).mean()
            if best is None or d < best[0]:
                best = (d, p, x)
    return best


def export_rim(name='forge_rim_6317'):
    """沉降地板的警示钢边（从上往下看的一条警示条）：按条纹周期切一段，横着平铺；竖边代码转 90°。上下沿描纯黑。"""
    src = Image.open(IMG / f'{name}.png').convert('RGBA')
    a = np.asarray(src.crop(src.getbbox())).copy()
    d, p, x = best_period(a, 12, 64)
    seg = a[:, x:x + p].copy()
    seg[..., 3] = np.where(seg[..., 3] > 127, 255, 0)
    seg = np.asarray(snap_list(Image.fromarray(seg, 'RGBA'), OBJ_PAL)).copy()
    seg[0, :, :3] = BLACK
    seg[-1, :, :3] = BLACK
    W, H = save_sheet([Image.fromarray(seg, 'RGBA')], ART / 'forge_rim.png')
    EX.upsert([{'id': 'forge_px_rim', 'type': 'spritesheet', 'path': 'art/forge/forge_rim.png', 'frameWidth': W, 'frameHeight': H, 'frames': 1,
                'displayHeight': H * 2, 'pixelArt': True, 'status': 'sample',
                'note': f'沉降地板的警示钢边 {W}×{H}（条纹周期 {p}），横着平铺；沿会沉的工段和中厅交界画在工段那一侧，竖边代码转 90°。'}])
    print('钢边', W, H, '周期', p, '差', round(d, 2))


def export_decals(names=('forge_decal_oil_6318', 'forge_decal_scorch_6319', 'forge_decal_grate_6321', 'forge_decal_patch_6322')):
    """地面零碎：每张放进 32×32 一帧（居中），锁色板；贴地的东西不描边（和地砖一样）。铁屑那张画成了一个「?」形，不用"""
    frames = []
    pal = B['ink'] + COLD + B['iron'] + B['rust'][:2]
    for n in names:
        im = EX.keep_main(Image.open(IMG / f'{n}.png').convert('RGBA'))
        im = snap_list(im.crop(im.getbbox()), pal)
        c = Image.new('RGBA', (32, 32))
        c.alpha_composite(im, ((32 - im.width) // 2, (32 - im.height) // 2))
        frames.append(c)
    save_sheet(frames, ART / 'forge_decal.png')
    EX.upsert([{'id': 'forge_px_decal', 'type': 'spritesheet', 'path': 'art/forge/forge_decal.png', 'frameWidth': 32, 'frameHeight': 32,
                'frames': len(frames), 'displayHeight': 64, 'pixelArt': True, 'status': 'sample',
                'note': f'锻造室地面零碎 {len(frames)} 种（油污、焦痕、地格栅、补丁板），每帧 32×32、居中；平贴在地砖上，不描边。'}])
    print('零碎', len(frames))


def export_anim(folder, gid, origin_y=1.0, note='', fps=12, loop=False, drop_last_if_same=False):
    """PixelLab 动画（raw/…/anim_<名字>/00.png …）→ 一条精灵表：所有帧按同一个外框裁（锚点不跳），锁色板，外轮廓纯黑 1 格。
    循环动画：最后一帧要是和第一帧几乎一样（网站画回了起点），去掉它，免得循环时那一下停顿。"""
    d = RAW / folder
    ims = [Image.open(p).convert('RGBA') for p in sorted(d.glob('*.png'))]
    if drop_last_if_same and len(ims) > 2:
        a0 = np.asarray(ims[0]).astype(int)
        a1 = np.asarray(ims[-1]).astype(int)
        diff = (np.abs(a0 - a1).sum(-1) > 60).mean()
        print('  最后一帧和第一帧不一样的像素占', round(float(diff) * 100, 1), '%')
        if diff < 0.02:
            ims = ims[:-1]
    ims = [EX.keep_main(im) for im in ims]
    boxes = [im.getbbox() for im in ims]
    box = (min(b[0] for b in boxes) - 1, min(b[1] for b in boxes) - 1, max(b[2] for b in boxes) + 1, max(b[3] for b in boxes) + 1)
    frames = []
    for im in ims:
        f = snap_list(im.crop(box), OBJ_PAL)
        o = black_outline(f)
        # black_outline 会按内容重新裁：放回同样大小的画布、对齐到同一个位置（底边、水平居中）
        c = Image.new('RGBA', (box[2] - box[0] + 2, box[3] - box[1] + 2))
        fb = f.getbbox()
        c.alpha_composite(o, (fb[0], fb[1]))
        frames.append(c)
    W, H = save_sheet(frames, ART / f'{gid.replace("forge_px_", "forge_")}.png')
    EX.upsert([{'id': gid, 'type': 'spritesheet', 'path': f'art/forge/{gid.replace("forge_px_", "forge_")}.png', 'frameWidth': W,
                'frameHeight': H, 'frames': len(frames), 'fps': fps, 'loop': loop, 'displayHeight': H * 2, 'origin': [0.5, float(origin_y)],
                'pixelArt': True, 'status': 'sample', 'note': f'{len(frames)} 帧，每帧 {W}×{H}。{note}'}])
    print(gid, len(frames), '帧', W, H)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    args = sys.argv[2:]
    if cmd == 'floor':
        export_floor(*args)
    elif cmd == 'wall':
        export_wall(*args)
    elif cmd == 'cap':
        export_cap(*args)
    elif cmd == 'trough':
        export_trough(*args)
    elif cmd == 'belts':
        export_belt('forge_belt_h_6304', 'forge_px_belt_h', 16, 66, 0, 2, 30)
        export_belt('forge_belt_v_6305', 'forge_px_belt_v', 22, 57, 1, 2, 30)
    elif cmd == 'piece':
        name, gid = args[0], args[1]
        export_piece(name, gid, float(args[2]) if len(args) > 2 else 1.0, args[3] if len(args) > 3 else '')
    else:
        raise SystemExit(__doc__)
