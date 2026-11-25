"""村庄新手教学关素材（2026-11-25，Jacky 定稿：第二轮样图 ②「风车和小溪」+ ① 的大橡树；定稿概念图 review/美术样张/村庄教学关/定稿_风车小溪加橡树.png）。

    python tools/art/px_village.py palette                 # 从定稿概念图取色板（不花次数）→ tools/art/village_palette.json
    python tools/art/px_village.py tiles grass|grassplain|dirt [种子]  # PixelLab tiles-pro 32 格地砖 16 块 → raw/art/pixellab/production/village/<kind>_<种子>/
    python tools/art/px_village.py ground [--manifest]      # 挑能无缝的块出变体图 village_px_grass / village_px_dirt，拼圆形练武场 village_px_yard
    python tools/art/px_village.py fence [--manifest]       # 代码画的栅栏：沿圆一段一帧（横杆 + 两头的桩 + 淡影），manifest 里给每段的位置和排序 y

画风：对齐目标画面 A3 的像素画法，白天暖阳（色板从定稿概念图取）。改素材按「长期规矩」重新生成，不在原图上补。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CONCEPT = ROOT / 'raw' / 'art' / 'concept' / 'village' / 'final.png'
PALJ = ROOT / 'tools' / 'art' / 'village_palette.json'
OUT = PR.OUT / 'village'
ART = ROOT / 'public' / 'assets' / 'art' / 'village' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '村庄教学关' / '素材'

GRASS = ('square top-down ground tiles of lush short green meadow grass seen from directly above in bright warm sunny daylight, '
         'flat and evenly lit, small tufts and blades, a few tiny yellow and white wildflowers, a few small clover patches, '
         'no stones, no paths, no shadows of objects, seamless, cozy medieval countryside, crisp pixel art')
GRASS_PLAIN = ('square top-down ground tiles of short even meadow grass seen from directly above in bright warm sunny daylight, '
               'flat and evenly lit, dense fine blades with soft subtle light and dark variation spread evenly over the whole tile, '
               'no flowers, no clover, no tufts that stand out, no stones, no paths, uniform texture, seamless, crisp pixel art')
DIRT = ('square top-down ground tiles of packed light sandy tan-orange dirt of a village training yard seen from directly above in bright warm '
        'sunny daylight, flat and evenly lit, fine soil texture with a few tiny pebbles, small footprints and scuffs, '
        'a very few tiny grass sprouts, no big stones, no shadows of objects, seamless, crisp pixel art')


def palette_from_concept(n=40):
    """定稿概念图压到 640×360（同 A3 的规矩）后自动挑 n 色，按亮度排，存成 hex 列表。"""
    im = Image.open(CONCEPT).convert('RGB').resize((640, 360), Image.BOX)
    q = im.quantize(colors=n, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:n * 3], np.uint8).reshape(-1, 3)
    L = pal.astype(float) @ np.array([0.2126, 0.7152, 0.0722])
    pal = pal[np.argsort(L)]
    hexes = ['#%02x%02x%02x' % tuple(c) for c in pal]
    PALJ.write_text(json.dumps({'from': str(CONCEPT.name), 'colors': hexes}, indent=1), encoding='utf-8')
    return hexes


def village_palette():
    return json.loads(PALJ.read_text(encoding='utf-8'))['colors']


OUTLINE = 'segmentation'   # 默认 outline 会给每块地砖描一圈深色边（拼起来全是格子线）；segmentation = 不描边、给平铺地面用


REGION = {'grass': (30, 300, 120, 350), 'dirt': (200, 170, 420, 260)}   # 定稿概念图（压到 640×360）里纯草地 / 纯泥地的一块


def region_palette(kind, n=8):
    """只取概念图里草地那块 / 泥地那块的颜色（n 色）：给全图 40 色时 PixelLab 挑偏暗的，出来比概念图暗一截。"""
    im = Image.open(CONCEPT).convert('RGB').resize((640, 360), Image.BOX)
    x0, y0, x1, y1 = REGION[kind]
    q = im.crop((x0, y0, x1, y1)).quantize(colors=n, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:n * 3], np.uint8).reshape(-1, 3)
    return ['#%02x%02x%02x' % tuple(c) for c in pal]


def do_tiles(s, kind, seed):
    desc = {'grass': GRASS, 'grassplain': GRASS_PLAIN, 'dirt': DIRT}[kind]
    r = P.create_tiles_pro(desc, note=f'村庄地砖 {kind}', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           outline_mode=OUTLINE, target_palette={'colors': region_palette(kind.replace('plain', '')), 'name': f'village_{kind}'}, seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    t = P.get_tiles_pro(r['tile_id'])
    d = OUT / f'{kind}_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, d / f'{k}.png')
    print(f'  {kind}', len(urls), '块 →', d, flush=True)
    return {kind: f'{seed}:{len(urls)}'}


def seam_score(a):
    """一块地砖自己接自己时接缝有多明显：左右边、上下边的颜色差（越小越能无缝）。"""
    f = a[..., :3].astype(float)
    return float(np.abs(f[:, 0] - f[:, -1]).mean() + np.abs(f[0] - f[-1]).mean()) / 2


def tile_sheet(d, k=8):
    """一组地砖里挑接缝最小的 k 块。"""
    import glob
    tiles = []
    for p in sorted(glob.glob(str(d / '*.png'))):
        a = np.asarray(Image.open(p).convert('RGBA'))
        if a.shape[0] != 32 or (a[..., 3] < 255).any():
            continue
        tiles.append((seam_score(a), Path(p).stem, a))
    tiles.sort(key=lambda t: t[0])
    return tiles[:k], tiles


# ───────────────────────── 地面：变体图 + 圆形练武场（本地拼，不花次数） ─────────────────────────
TILE_SETS = {'grass': ['grass_6101', 'grass_6102'], 'dirt': ['dirt_6202']}
TARGET = {'grass': (128, 150, 50), 'dirt': (218, 155, 87)}    # 定稿概念图里草地 / 泥地的颜色（量的）
YARD_D = 550               # 练武场直径（美术像素）= 1100 屏幕像素
YARD_PAD = 24              # 圆外多留一圈（边上的草）
ROAD_W = 56                # 北边出口那条土路宽（美术像素）
ROAD_LEN = 120             # 土路从圆边往北伸出去多长


TIGHT = {'grass': 4.0, 'dirt': 1.5}
LOWSTD = {'grass': 3.5, 'dirt': 1.2}   # 砖里 8×8 块均值的标准差：大于它的砖带一大块浅斑 / 深斑，铺开会排成一格格（2026-11-25 看全图发现）


def low_std(a):
    L = a[..., :3].astype(float) @ [0.2126, 0.7152, 0.0722]
    return float(L.reshape(4, 8, 4, 8).mean((1, 3)).std())   # 泥土是大片平色，差 2–3 就看得出格子


def pick_tiles(kind, k=8, max_d=22):
    """几组地砖合起来挑：接缝 < 2、颜色和概念图的草地 / 泥地 Lab 距离 < max_d；花纹弱的当底（权重 3），花纹强的少铺（权重 1）。
    返回 [(接缝, 名字, 图, 权重)]，底在前。"""
    cand = []
    tgt = PAL._lab(np.array([TARGET[kind]], np.uint8))[0]
    for st in TILE_SETS[kind]:
        _, all_ = tile_sheet(OUT / st, k=16)
        for sc, n, a in all_:
            if sc >= 2.0 or low_std(a) > LOWSTD[kind]:
                continue
            f = a[..., :3].astype(float)
            d = float(np.linalg.norm(PAL._lab(f.reshape(-1, 3).mean(0, keepdims=True).astype(np.uint8))[0] - tgt))
            if d < max_d:
                cand.append((d, float((f @ [0.2126, 0.7152, 0.0722]).std()), f'{st}/{n}', a, sc))
    # 只要彼此底色几乎一样的一簇（和簇心 Lab 距离 < TIGHT）：底色差一点点，铺开就是一格格的棋盘
    labs = []
    for c in cand:
        f = c[3][..., :3].astype(float)
        labs.append(PAL._lab(f.reshape(-1, 3).mean(0, keepdims=True).astype(np.uint8))[0])
    best = []
    for i, ci in enumerate(cand):
        grp = [j for j in range(len(cand)) if np.linalg.norm(labs[j] - labs[i]) < TIGHT[kind]]
        if len(grp) > len(best) or (len(grp) == len(best) and ci[0] < cand[best[0]][0] if best else False):
            best = grp
    cand = [cand[j] for j in best]
    cand.sort(key=lambda t: t[0])
    cand = cand[:k]
    plain = min(range(len(cand)), key=lambda j: cand[j][1]) if cand else 0
    out = [(c[4], c[2], c[3], 4 if j == plain else 1) for j, c in enumerate(cand)]   # 最素的那块占大头，其余各 1（有花纹的块多了会排成规律）
    out.sort(key=lambda t: -t[3])
    return out


def dirt_tiles():
    """泥土是大片平色：底色差一点、接缝差一点，铺开都是一格一格的。所以只用一块接缝为 0、最素的当底（地砖图只给这一块），
    再挑一块次素的、接缝 < 1 的，只在练武场大图里按低频噪声铺成一片片不规则的斑块（边缘抖动），像踩出来的深一点的土。"""
    _, all_ = tile_sheet(OUT / TILE_SETS['dirt'][0], k=16)
    ok = [(sc, n, a) for sc, n, a in all_ if sc < 1.0]
    ok.sort(key=lambda t: (t[0] > 0.01, low_std(t[2])))
    main = ok[0]
    patch = min([t for t in ok[1:]], key=lambda t: low_std(t[2]))
    return [(main[0], main[1], main[2], 1)], (patch[0], patch[1], patch[2], 1)


GRASS_SRC = 'grass_6101'
GRASS_BASE = (119, 132, 43)   # 这组草砖里大多数块的底色（量的），和概念图草地 (128,150,50) 接近
GRASS_BIG = 128               # 草地大块边长（美术像素）= 256 屏幕像素：32 格的小砖里的草芽排得太规律，铺开一眼看出格子
GRASS_N = 4


def _dilate8(m):
    P_ = np.pad(m, 1)
    H, W = m.shape
    o = np.zeros_like(m)
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            o |= P_[dy:dy + H, dx:dx + W]
    return o


def _label8(m):
    """8 连通标号（小图用，不引 scipy）。"""
    H, W = m.shape
    lab = np.zeros((H, W), int)
    k = 0
    for y in range(H):
        for x in range(W):
            if m[y, x] and not lab[y, x]:
                k += 1
                st = [(y, x)]
                lab[y, x] = k
                while st:
                    cy_, cx_ = st.pop()
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy_ + dy, cx_ + dx
                            if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not lab[ny, nx]:
                                lab[ny, nx] = k
                                st.append((ny, nx))
    return lab, k


def grass_decals():
    """从同一底色的 PixelLab 草砖里把「不是底色」的像素按连通块抠出来（相隔 ≤2 格的并成一块，花丛就整丛抠），当贴花。"""
    _, all_ = tile_sheet(OUT / GRASS_SRC, k=16)
    base = np.array(GRASS_BASE)
    small, big = [], []
    for sc, n, a in all_:
        rgb = a[..., :3].astype(int)
        if (np.abs(rgb - base).sum(-1) == 0).mean() < 0.6:
            continue
        fg = np.abs(rgb - base).sum(-1) > 0
        grow = _dilate8(fg)
        lab, k = _label8(grow)
        for i in range(1, k + 1):
            m = (lab == i) & fg
            ys, xs = np.where(m)
            if len(ys) < 2 or ys.min() == 0 or xs.min() == 0 or ys.max() == 31 or xs.max() == 31:
                continue      # 碰到砖边的不要（可能被切了一半）
            y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
            d = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
            mm = m[y0:y1, x0:x1]
            d[mm, :3] = a[y0:y1, x0:x1][mm][:, :3]
            d[mm, 3] = 255
            bright = (a[y0:y1, x0:x1][mm][:, :3].astype(int).sum(-1) > 480).sum()
            (big if (mm.sum() > 14 or bright >= 2) else small).append(d)
    return small, big


def grass_tiles(seed=21):
    """草地大块：底色铺满，随机撒草芽（小）和少量花丛（大）；贴花不压到块边，所以 4 块彼此随便怎么拼都无缝。"""
    small, big = grass_decals()
    rng = np.random.default_rng(seed)
    out = []
    S = GRASS_BIG
    for t in range(GRASS_N):
        img = np.zeros((S, S, 4), np.uint8)
        img[..., :3] = GRASS_BASE
        img[..., 3] = 255
        taken = np.zeros((S, S), bool)
        plan = [big] * int(rng.integers(1, 4)) + [small] * 150
        for pool in plan:
            for _ in range(30):
                d = pool[int(rng.integers(0, len(pool)))]
                h, w = d.shape[:2]
                y, x = int(rng.integers(1, S - h - 1)), int(rng.integers(1, S - w - 1))
                if taken[max(0, y - 2):y + h + 2, max(0, x - 2):x + w + 2].any():
                    continue
                m = d[..., 3] > 0
                img[y:y + h, x:x + w][m] = d[m]
                taken[y:y + h, x:x + w] = True
                break
        out.append((0.0, f'big_{t}', img, 1))
    print('草地贴花', len(small), '小', len(big), '大')
    return out


def tile_strip(tiles):
    return np.concatenate([t[2] for t in tiles], axis=1)


def yard_image(grass, dirt, seed=11, dirt_patch=None):
    """圆形练武场：泥土砖随机铺满一个边缘带噪声的圆，圆外一圈草砖；交界一格暗土边（草压在土上的那道阴影），
    再往里零星几簇草芽。北边一条土路出口。透明底，代码铺在草地上面。"""
    rng = np.random.default_rng(seed)
    S = YARD_D + 2 * YARD_PAD
    H = S + ROAD_LEN
    W = S
    cx, cy = W / 2, ROAD_LEN + S / 2
    R = YARD_D / 2
    T = 32
    # 两层底图：泥土、草（各自随机铺砖）
    def tiled(tiles):
        T = tiles[0][2].shape[0]
        Hh, Ww = -(-H // T) * T, -(-W // T) * T
        img = np.zeros((Hh, Ww, 4), np.uint8)
        for y in range(0, Hh, T):
            for x in range(0, Ww, T):
                w = np.array([t[3] for t in tiles], float)
                img[y:y + T, x:x + T] = tiles[int(rng.choice(len(tiles), p=w / w.sum()))][2]
        return img[:H, :W]
    D = tiled(dirt)
    G = tiled(grass)
    yy, xx = np.mgrid[:H, :W]
    if dirt_patch is not None:                       # 一片片深一点的土：粗网格随机数放大成平滑场，取上面 30% 当斑块，边缘按像素抖一抖
        D2 = tiled([dirt_patch])
        coarse = rng.random((H // 28 + 2, W // 28 + 2))
        field = np.asarray(Image.fromarray((coarse * 255).astype(np.uint8)).resize((W + 56, H + 56), Image.BICUBIC), float)[:H, :W] / 255
        thr = np.quantile(field, 0.70)
        pm = field + rng.uniform(-0.035, 0.035, (H, W)) > thr
        D[pm] = D2[pm]
    # 边缘噪声：几层不同频率的正弦叠起来（按角度），半径上下浮动 ±7 格
    ang = np.arctan2(yy - cy, xx - cx)
    wob = np.zeros_like(ang)
    for f, amp in ((3, 2.5), (7, 2.0), (13, 1.4), (29, 0.9)):
        wob += amp * np.sin(f * ang + rng.uniform(0, 2 * np.pi))
    r = np.hypot(xx - cx, yy - cy)
    inside = r < R + wob
    # 北边土路：从圆顶往北，两边也带噪声
    road_wob = 2.0 * np.sin(yy / 9.0 + 1.3) + 1.2 * np.sin(yy / 4.0)
    road = (np.abs(xx - cx) < ROAD_W / 2 + road_wob) & (yy < cy)
    dirt_m = inside | road
    out = np.zeros((H, W, 4), np.uint8)
    # 圆外一圈草（只到 YARD_PAD 那么宽，往外渐稀，让代码铺的草地接得上）
    ring = (~dirt_m) & ((r < R + YARD_PAD) | (road_wob is None))
    near_road = (~dirt_m) & (np.abs(xx - cx) < ROAD_W / 2 + 10) & (yy < cy)
    grass_m = (ring | near_road) & (rng.random((H, W)) < np.clip((R + YARD_PAD - r) / YARD_PAD + 0.25, 0, 1))
    out[grass_m] = G[grass_m]
    out[dirt_m] = D[dirt_m]
    # 交界：土这边紧挨着草的一格压暗（草压在土上的阴影）
    P_ = np.pad(dirt_m, 1)
    nb_grass = ~(P_[0:H, 1:W + 1] & P_[2:H + 2, 1:W + 1] & P_[1:H + 1, 0:W] & P_[1:H + 1, 2:W + 2])
    edge = dirt_m & nb_grass
    dark = np.array(PAL.rgb(village_palette()[6]), np.uint8)      # 色板里偏暗的土色
    out[edge, :3] = (out[edge, :3].astype(int) * 0.62 + dark * 0.38).astype(np.uint8)
    # 土里零星几簇草芽（靠边多、中间少）：从草砖里抠 3×3 的小块贴进去
    n_tufts = 140
    for _ in range(n_tufts):
        a = rng.uniform(-np.pi, np.pi)
        rr = R * np.sqrt(rng.uniform(0.15, 1.0)) ** 0.5
        if rr < R * 0.55 and rng.random() < 0.7:
            continue
        x0, y0 = int(cx + rr * np.cos(a)), int(cy + rr * np.sin(a))
        if not (2 <= x0 < W - 3 and 2 <= y0 < H - 3) or not dirt_m[y0, x0]:
            continue
        sx, sy = int(rng.integers(0, W - 3)), int(rng.integers(0, H - 3))
        patch = G[sy:sy + 3, sx:sx + 3]
        mask = rng.random((3, 3)) < 0.6
        out[y0:y0 + 3, x0:x0 + 3][mask] = patch[mask]
    return out, (cx, cy, R)


def build_ground(manifest=False):
    import px_export_showroom as EX
    grass = grass_tiles()
    dirt, dirt_patch = dirt_tiles()
    ART.mkdir(parents=True, exist_ok=True)
    Image.fromarray(tile_strip(grass)).save(ART / 'grass.png')
    Image.fromarray(tile_strip(dirt)).save(ART / 'dirt.png')
    yard, (cx, cy, R) = yard_image(grass, dirt, dirt_patch=dirt_patch)
    Image.fromarray(yard).save(ART / 'yard.png')
    H, W = yard.shape[:2]
    print('草', [(t[1], t[3]) for t in grass], '土', [(t[1], t[3]) for t in dirt], '土斑', dirt_patch[1], '练武场', W, H, '圆心', cx, cy, '半径', R)
    if manifest:
        EX.upsert([
            {'id': 'village_px_grass', 'type': 'spritesheet', 'path': 'art/village/px/grass.png', 'frameWidth': GRASS_BIG, 'frameHeight': GRASS_BIG,
             'frames': len(grass), 'displayHeight': GRASS_BIG * 2, 'pixelArt': True, 'status': 'sample',
             'note': f'村庄草地 {len(grass)} 块（每块 {GRASS_BIG}×{GRASS_BIG} 美术像素 = {GRASS_BIG * 2} 屏幕像素，彼此随便怎么拼都无缝，随机混铺）。'
                     '底色铺满，草芽和少量花丛从 PixelLab 草砖（tiles-pro，不描边）里按连通块抠出来随机撒；32 格小砖里的草芽排得太规律，铺开看得出格子，所以改大块。'},
            {'id': 'village_px_dirt', 'type': 'spritesheet', 'path': 'art/village/px/dirt.png', 'frameWidth': 32, 'frameHeight': 32,
             'frames': len(dirt), 'displayHeight': 64, 'pixelArt': True, 'status': 'sample', 'weights': [t[3] for t in dirt],
             'note': '村庄泥土地砖（1 块，自己接自己无缝）。泥土是大片平色，几块变体混铺会出一格格的棋盘，所以只给最素的一块；'
                     '练武场大图里另用一块次素的砖按不规则斑块铺出深浅。别处要土地（小路）就铺这一块。'},
            {'id': 'village_px_yard', 'type': 'image', 'path': 'art/village/px/yard.png', 'width': W, 'height': H, 'displayHeight': H * 2,
             'origin': [cx / W, cy / H], 'pixelArt': True, 'status': 'sample', 'center': [cx, cy], 'radius': R,
             'note': f'圆形练武场（直径 {YARD_D} 美术像素 = {YARD_D * 2} 屏幕像素）：泥土砖铺的圆，边缘带噪声、外面一圈渐稀的草、交界一格暗土边，'
                     f'土里零星草芽；北边一条土路出口（宽 {ROAD_W}，往北伸 {ROAD_LEN}）。透明底，铺在草地上面；锚点 = 圆心，center / radius 是美术像素。'},
        ])
    return grass, dirt, yard


# ───────────────────────── 栅栏：代码照定稿概念图画（粗圆木桩 + 两道圆木横杆 + 草绳绑扎），沿圆一段一段精确画 ─────────────────────────
# 尺寸照概念图量：概念图练武场横向约 575 美术像素，和游戏里 550 几乎一样大，所以桩高、桩距直接照抄：
# 骑士约 44 高 → 中景木桩约 26 高、桩距约 44。
FENCE_R = 282              # 栅栏圆半径（美术像素），练武场土边外面一点、站在草上
FENCE_SEG = 44             # 桩距（沿地面，美术像素）
GATE_W = 76                # 北边门口宽（两根门柱中心距）
POST_W = 7                 # 木桩粗
POST_H = 24                # 木桩露出地面多高（不算桩顶切面）
RAIL_H = (8, 17)           # 两道横杆（中心）离地多高
RAIL_R = 2.1               # 横杆半粗
GATE_POST_W, GATE_POST_H = 9, 34
SEG_CW, SEG_CH = 100, 112  # 每帧画布；锚点 = 这段起点那根木桩的底
SEG_AX, SEG_AY = 50, 70
FENCE_COLS = 10            # 图集一行几帧（总宽别超 4096）
WOOD = dict(ink='#2f271a', d2='#503624', d1='#674b33', m='#855a39', m2='#996d40', l='#c18047', h='#d29353',
            cut='#e3a15f', cut2='#f0ba76', rope='#bea653', rope_d='#776846', rope_h='#e9d262')


def _c(k):
    return np.array(PAL.rgb(WOOD[k]), np.uint8)


def _outlined(layer):
    """一个零件自己描一圈墨线（零件之间也有线，跟概念图一样）。"""
    m = layer[..., 3] > 0
    layer[ring_out_(m)] = list(_c('ink')) + [255]
    return layer


def ring_out_(m):
    P_ = np.pad(m, 1)
    H, W = m.shape
    nb = P_[0:H, 1:W + 1] | P_[2:H + 2, 1:W + 1] | P_[1:H + 1, 0:W] | P_[1:H + 1, 2:W + 2]
    return nb & ~m


def _over(dst, src):
    a = src[..., 3] > 0
    dst[a] = src[a]


def rail_layer(shape, x0, y0, x1, y1, h, rng):
    """一根圆木横杆：沿中心线盖圆点得到粗线，再按「离中心线往左上 / 右下的偏移」上明暗（光从左上来）；隔一段一个木节。"""
    H, W = shape
    L = np.zeros((H, W, 4), np.uint8)
    yy, xx = np.mgrid[:H, :W].astype(float)
    ax, ay, bx, by = x0, y0 - h, x1, y1 - h
    dx, dy = bx - ax, by - ay
    ln = max(1e-6, np.hypot(dx, dy))
    t = np.clip(((xx - ax) * dx + (yy - ay) * dy) / ln ** 2, 0, 1)
    px, py = ax + t * dx, ay + t * dy
    ox, oy = xx - px, yy - py
    d = np.hypot(ox, oy)
    m = d <= RAIL_R
    # 法向上的明暗：光从左上 (-1,-1)
    s = -(ox + oy) / np.sqrt(2) / RAIL_R
    tone = np.where(s > 0.55, 2, np.where(s > -0.1, 1, np.where(s > -0.6, 0, -1)))
    for v, k in ((2, 'h'), (1, 'm2'), (0, 'm'), (-1, 'd1')):
        L[m & (tone == v)] = list(_c(k)) + [255]
    # 木节 / 树皮纹：沿杆每 9–14 像素一个暗点
    pos = 0.0
    while True:
        pos += rng.uniform(9, 14)
        if pos > ln - 4:
            break
        cx_, cy_ = ax + dx * pos / ln, ay + dy * pos / ln
        X, Y = int(round(cx_)), int(round(cy_))
        if 0 <= Y < H and 0 <= X < W and m[Y, X]:
            L[Y, X, :3] = _c('d1') if rng.random() < 0.6 else _c('d2')
    return _outlined(L)


def post_layer(shape, x, y, w, h, rng, rope_at=()):
    """圆木桩：竖条明暗（左亮右暗）、顶上露一个切面（椭圆，年轮色），几道竖纹；rope_at 那几个高度绑一圈草绳。"""
    H, W = shape
    L = np.zeros((H, W, 4), np.uint8)
    x0 = x - w // 2
    shade = {7: ['l', 'h', 'l', 'm2', 'm', 'd1', 'd2'], 9: ['l', 'h', 'h', 'l', 'm2', 'm', 'm', 'd1', 'd2']}[w]
    top = y - h
    for i, k in enumerate(shade):
        L[top:y + 1, x0 + i] = list(_c(k)) + [255]
    # 竖纹：中间几列随机几段暗一档
    for _ in range(h // 6):
        i = int(rng.integers(1, w - 2))
        y1 = int(rng.integers(top + 3, y - 2))
        ln = int(rng.integers(2, 5))
        k = shade[i]
        darker = {'h': 'l', 'l': 'm2', 'm2': 'm', 'm': 'd1', 'd1': 'd2', 'd2': 'd2'}[k]
        L[y1:y1 + ln, x0 + i, :3] = _c(darker)
    # 桩顶切面：两行椭圆（上行窄、下行宽），外圈年轮色深一点
    L[top - 2, x0 + 1:x0 + w - 1] = list(_c('cut')) + [255]
    L[top - 1, x0:x0 + w] = list(_c('cut2')) + [255]
    L[top - 1, x0] = list(_c('l')) + [255]
    L[top - 1, x0 + w - 1] = list(_c('m2')) + [255]
    L[top - 2, x0 + w // 2] = list(_c('l')) + [255]                  # 年轮心
    L[top, x0:x0 + w] = list(_c('m2')) + [255]                       # 切面下沿一圈树皮
    L = _outlined(L)
    for rh in rope_at:                                               # 草绳：比桩宽一格，斜着拧的纹
        for r in range(3):
            yy_ = y - rh - 1 + r
            for i in range(-1, w + 1):
                k = 'rope_d' if (i + r) % 3 == 0 else ('rope_h' if r == 0 and (i + r) % 3 == 1 else 'rope')
                L[yy_, x0 + i] = list(_c(k)) + [255]
        L[y - rh - 2, x0 - 1:x0 + w + 1] = list(_c('ink')) + [255]
        L[y - rh + 2, x0 - 1:x0 + w + 1] = list(_c('ink')) + [255]
        L[y - rh - 1:y - rh + 2, x0 - 2] = list(_c('ink')) + [255]
        L[y - rh - 1:y - rh + 2, x0 + w + 1] = list(_c('ink')) + [255]
    return L


def shadow_layer(shape, x0, y0, x1, y1, posts):
    """地上的影子：横杆在地上投一道淡影（往下偏 2 格），木桩脚下一小团。半透明黑，铺在草和土上都行。"""
    H, W = shape
    L = np.zeros((H, W, 4), np.uint8)
    yy, xx = np.mgrid[:H, :W].astype(float)
    ax, ay, bx, by = x0, y0 + 2, x1, y1 + 2
    dx, dy = bx - ax, by - ay
    ln = max(1e-6, np.hypot(dx, dy))
    t = np.clip(((xx - ax) * dx + (yy - ay) * dy) / ln ** 2, 0, 1)
    d = np.hypot(xx - (ax + t * dx), yy - (ay + t * dy))
    L[d <= 1.2] = [0, 0, 0, 56]
    for (px_, py_, w) in posts:
        e = ((xx - px_ - 1) / (w / 2 + 2)) ** 2 + ((yy - py_ - 0.5) / 2.2) ** 2 <= 1
        L[e] = [0, 0, 0, 72]
    return L


def fence_points():
    """北边留门：门口两边是门柱，其余沿圆等分。角度从门口东侧那根起顺时针（屏幕 y 朝下，角度增大 = 顺时针）。"""
    a_half = np.degrees(np.arcsin((GATE_W / 2) / FENCE_R))
    a0, a1 = -90 + a_half, 270 - a_half
    arc = np.radians(a1 - a0) * FENCE_R
    n = int(round(arc / FENCE_SEG))
    angs = np.radians(np.linspace(a0, a1, n + 1))
    return [(FENCE_R * np.cos(t), FENCE_R * np.sin(t)) for t in angs]


def segment_frame(p0, p1, gate0=False, gate1=False, seed=0):
    """一段：横杆 + 两头的桩（两头都画，相邻两段在同一位置画出一模一样的桩，谁先谁后都对）。"""
    rng = np.random.default_rng(seed)
    shape = (SEG_CH, SEG_CW)
    img = np.zeros(shape + (4,), np.uint8)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ex, ey = SEG_AX + dx, SEG_AY + dy
    w0 = GATE_POST_W if gate0 else POST_W
    w1 = GATE_POST_W if gate1 else POST_W
    _over(img, shadow_layer(shape, SEG_AX, SEG_AY, ex, ey, [(SEG_AX, SEG_AY, w0), (ex, ey, w1)]))
    for h in RAIL_H:
        _over(img, rail_layer(shape, SEG_AX, SEG_AY, ex, ey, h, rng))
    # 先画靠后（y 小）的那根桩，再画靠前的
    posts = [(SEG_AX, SEG_AY, gate0, p0), (int(round(ex)), int(round(ey)), gate1, p1)]
    posts.sort(key=lambda p: p[1])
    for (x, y, g, pa) in posts:
        prng = np.random.default_rng(int(round((pa[0] + 1000) * 7919 + (pa[1] + 1000) * 104729)) & 0xffffff)   # 按绝对位置取种子：同一根桩不管哪段画都一模一样
        _over(img, post_layer(shape, x, y, GATE_POST_W if g else POST_W, GATE_POST_H if g else POST_H, prng, rope_at=RAIL_H))
    return img


def build_fence(manifest=False):
    import px_export_showroom as EX
    pts = fence_points()
    frames, layout = [], []
    n = len(pts) - 1
    for k in range(n):
        p0, p1 = pts[k], pts[k + 1]
        frames.append(segment_frame(p0, p1, gate0=(k == 0), gate1=(k == n - 1), seed=k))
        layout.append([round(float(p0[0]), 1), round(float(p0[1]), 1), round(float(max(p0[1], p1[1])), 1)])
    rows = (len(frames) + FENCE_COLS - 1) // FENCE_COLS
    sheet = np.zeros((rows * SEG_CH, FENCE_COLS * SEG_CW, 4), np.uint8)
    for i, f in enumerate(frames):
        r, c = divmod(i, FENCE_COLS)
        sheet[r * SEG_CH:(r + 1) * SEG_CH, c * SEG_CW:(c + 1) * SEG_CW] = f
    ART.mkdir(parents=True, exist_ok=True)
    Image.fromarray(sheet).save(ART / 'fence.png')
    print('栅栏', n, '段，半径', FENCE_R, '桩距', FENCE_SEG, '门口', GATE_W, '图集', sheet.shape[1], sheet.shape[0])
    if manifest:
        EX.upsert([{
            'id': 'village_px_fence', 'type': 'spritesheet', 'path': 'art/village/px/fence.png', 'frameWidth': SEG_CW, 'frameHeight': SEG_CH,
            'frames': len(frames), 'displayHeight': SEG_CH * 2, 'origin': [SEG_AX / SEG_CW, SEG_AY / SEG_CH], 'pixelArt': True, 'status': 'sample',
            'layout': layout, 'radius': FENCE_R, 'gateWidth': GATE_W,
            'shadowBaked': True,
            'note': f'练武场一圈木栅栏（照定稿概念图：粗圆木桩、桩顶露切面、两道圆木横杆、草绳绑扎），代码画的。沿半径 {FENCE_R} 美术像素的圆排了 {n} 段（桩距 {FENCE_SEG}），'
                    f'北边留门口（两根门柱中心距 {GATE_W}，门柱更粗更高）。第 k 帧 = 第 k 段，从门口东侧门柱起顺时针；每帧画这段的两根横杆 + 两头的桩 + 地上的淡影，'
                    '相邻两段在同一位置画出一模一样的桩，所以先后都对。锚点 = 这段起点那根桩的脚。'
                    'layout[k] = [x, y, 排序 y]（美术像素，相对练武场圆心）：精灵放在 (x, y)，深度按排序 y（这段靠前那头的 y）和骑士比；'
                    f'图集每行 {FENCE_COLS} 帧。影子已经画在图里（半透明黑），代码别再给栅栏加影子（所以没给 ground）。'
                    f'碰撞：骑士离圆心别超过约 {FENCE_R - 12}（桩半粗 + 骑士脚宽），北门口两根门柱之间 {GATE_W - GATE_POST_W - 2} 宽能过。',
        }])
    return frames, layout


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'palette':
        print(palette_from_concept())
    elif a[0] == 'tiles':
        kind = a[1]
        seed = a[2] if len(a) > 2 else ('6100' if kind == 'grass' else '6200')
        PR.step(f'village_tiles_{kind}_{seed}', 20, lambda s_: do_tiles(s_, kind, seed))
    elif a[0] == 'fence':
        build_fence(manifest='--manifest' in a)
    elif a[0] == 'ground':
        build_ground(manifest='--manifest' in a)
    else:
        raise SystemExit(__doc__)
