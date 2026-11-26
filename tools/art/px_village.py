"""村庄新手教学关素材（2026-11-25，Jacky 定稿：第二轮样图 ②「风车和小溪」+ ① 的大橡树；定稿概念图 review/美术样张/村庄教学关/定稿_风车小溪加橡树.png）。

    python tools/art/px_village.py palette                 # 从定稿概念图取色板（不花次数）→ tools/art/village_palette.json
    python tools/art/px_village.py tiles grass|grassplain|dirt [种子]  # PixelLab tiles-pro 32 格地砖 16 块 → raw/art/pixellab/production/village/<kind>_<种子>/
    python tools/art/px_village.py ground [--manifest]      # 挑能无缝的块出变体图 village_px_grass / village_px_dirt，拼圆形练武场 village_px_yard
    python tools/art/px_village.py pixel 名字 [强度] [种子]  # Codex 单件参考（raw/art/concept/village/assets/名字.png，白底）→ PixelLab image-to-pixelart，约 1 次
    python tools/art/px_village.py objects [--manifest]    # 茅屋 3 间、风车塔身 + 扇叶帧（代码画）、大橡树（树干 / 树冠 / 树荫）
    python tools/art/px_village.py props [--manifest]      # 小物件 16 件 + 小溪（静态 + 流动帧）+ 彩旗串（3 种长度 + 旗杆）
    python tools/art/px_village.py road [--manifest]       # 北边土路（接练武场北口往北约 450）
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
YARD_D = 1100              # 练武场直径（美术像素）= 2200 屏幕像素（2026-11-25 Jacky：太小，3–4 档冲过去 3–4 秒就撞栅栏 → 半径 275 → 550）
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


# ───────────────────────── 草地第二版（2026-11-25：游戏里一大片平的橄榄绿；照定稿概念图重新生成，不在旧图上改） ─────────────────────────
# 概念图草地按美术像素量的颜色（从暗到亮）；旧版底色只有一种 #778427（概念图里的中间档），草芽稀稀拉拉
GRASS_SHADES = ['#343120', '#43573b', '#5c6b2c', '#778319', '#9ba324', '#a1a42b', '#b5b91d', '#bfbe35']
GRASS_BASE_SHARE = {2: 0.05, 3: 0.33, 4: 0.38, 5: 0.24}        # 底色只用中间 4 档；最暗两档给叶根和阴影，最亮两档给叶尖
GRASS_FLOWERS = ['#f1ea93', '#f4f8ee', '#e9d262']
GRASS_T = 256
BORDER = 7                                                       # 四边这一圈的草叶 4 块共用（种子相同），所以随便拼都接得上


def _pnoise(T, cell, rng):
    """周期为 T 的值噪声（双三次插值的周期网格）。"""
    n = T // cell
    g = rng.random((n, n))
    big = np.tile(g, (3, 3))
    im = Image.fromarray((big * 255).astype(np.uint8)).resize((3 * T, 3 * T), Image.BICUBIC)
    return np.asarray(im, float)[T:2 * T, T:2 * T] / 255


def _blade(img, idx, x, y, h, lean, T, wrap):
    """一根草叶：根在 (x, y)，往上 h 格；根一格比底色深两档，往上逐格变亮，叶尖最亮。"""
    for t in range(h + 1):
        X = x + (lean if t >= max(1, h - 1) and h >= 2 else 0)
        Y = y - t
        if wrap:
            X, Y = X % T, Y % T
        elif not (0 <= X < T and 0 <= Y < T):
            continue
        b = idx[Y, X]
        if t == 0:
            img[Y, X] = max(0, b - 2)
        elif t == h:
            img[Y, X] = min(7, b + 2)
        else:
            img[Y, X] = min(7, b + 1) if t >= h - 1 else b


def grass_tiles_v2(n=4, seed=31):
    """草地大块 n 块（GRASS_T 见方）：底色按噪声分 4 档、草叶一簇簇（2–5 根，叶根深、叶尖亮，簇底一格影）、零星小野花。
    四边 BORDER+18 那一圈的底色噪声和草叶所有块共用，里面每块各自生成——所以随便拼都无缝，又不会每 256 重复同一块斑。
    （第一版：底色 4 块共用、每 256 重复；草叶太密像噪点。）"""
    T = GRASS_T
    rs = np.random.default_rng(seed)

    def field(r):
        F = 0.40 * _pnoise(T, 64, r) + 0.35 * _pnoise(T, 32, r) + 0.25 * _pnoise(T, 16, r)
        return F + r.uniform(-0.03, 0.03, (T, T))
    Fs = field(rs)
    yy, xx = np.mgrid[:T, :T]
    dist_edge = np.minimum(np.minimum(xx, T - 1 - xx), np.minimum(yy, T - 1 - yy))
    w = np.clip((BORDER + 18 - dist_edge) / 18.0, 0, 1)            # 1 = 边上（共用），0 = 里面（各块自己）
    lv = sorted(GRASS_BASE_SHARE)
    shares = np.cumsum([GRASS_BASE_SHARE[k] for k in lv])[:-1]
    cuts = np.quantile(Fs, shares)
    pal = np.array([PAL.rgb(c) for c in GRASS_SHADES], np.uint8)
    fl = [np.array(PAL.rgb(c), np.uint8) for c in GRASS_FLOWERS]

    def tufts(idx, base, r, count, region):
        for _ in range(count):
            if region == 'border':
                side = r.integers(0, 4)
                a = int(r.integers(0, T))
                d = int(r.integers(-BORDER, BORDER))
                x, y = (a, d) if side % 2 == 0 else (d, a)
                wrap = True
            else:
                x = int(r.integers(BORDER + 3, T - BORDER - 3))
                y = int(r.integers(BORDER + 6, T - BORDER - 1))
                wrap = False
            k = int(r.integers(2, 6))
            for b in range(k):
                bx = x + int(r.integers(-2, 3))
                _blade(idx, base, bx, y, int(r.choice([2, 3, 3, 4])), int(r.choice([-1, 0, 0, 1])), T, wrap)
            for dx in (-1, 0, 1):                                     # 簇底一格影
                X, Y = (x + dx) % T, (y + 1) % T
                if wrap or (0 <= X < T and 0 <= Y < T):
                    idx[Y, X] = max(1, base[Y, X] - 1)
    shared_rng = np.random.default_rng(seed + 100)
    out = []
    for v in range(n):
        rv = np.random.default_rng(seed + 1 + v)
        Fv = field(rv)
        F = w * Fs + (1 - w) * Fv
        jit = np.random.default_rng(seed + 200).uniform(-0.045, 0.045, (T, T))     # 抖动也 4 块共用（边上要一样）
        jit = w * jit + (1 - w) * rv.uniform(-0.045, 0.045, (T, T))
        base = np.array(lv)[np.digitize(F + jit, cuts)]                         # 深浅交界参差，不是一圈圈等高线
        idx = base.copy()
        tufts(idx, base, np.random.default_rng(seed + 100), int(4 * T * BORDER / 40), 'border')
        tufts(idx, base, rv, int((T - 2 * BORDER) ** 2 / 55), 'inner')
        img = np.zeros((T, T, 4), np.uint8)
        img[..., :3] = pal[idx]
        img[..., 3] = 255
        for _ in range(int(rv.integers(3, 7))):                       # 小野花：几簇，每簇 2–5 朵
            cx_, cy_ = int(rv.integers(BORDER + 8, T - BORDER - 8)), int(rv.integers(BORDER + 8, T - BORDER - 8))
            col = fl[int(rv.integers(0, len(fl)))]
            for _ in range(int(rv.integers(2, 6))):
                x, y = cx_ + int(rv.integers(-4, 5)), cy_ + int(rv.integers(-3, 4))
                img[y, x, :3] = col
                img[y + 1, x, :3] = pal[1]
        out.append((0.0, f'v2_{v}', img, 1))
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


# ───────────────────────── 练武场第二版（2026-11-25 主线：游戏里一大片平的橙色；照定稿概念图重新生成，不在旧图上改） ─────────────────────────
# 概念图泥地那块量出来的 8 种土色（从亮到暗），旧版 95% 只有两种色
# 概念图泥地那块按美术像素（640×360、最近邻）量出来的颜色：铺底 8 种（从亮到暗）+ 细节 2 种（土块的中深棕、深棕）。旧版 95% 只有两种色
YARD_SHADES = ['#edab63', '#eba85e', '#eda856', '#e3a15e', '#e4a05a', '#e09e55', '#dd9c59', '#d29354']
YARD_SHARE = [0.08, 0.17, 0.10, 0.13, 0.17, 0.10, 0.13, 0.12]   # 铺底每种占多少（照概念图的比例、压平一点，没有哪种独大）
YARD_DETAIL = ['#bd884d', '#8b6144']                             # 只用在土块、踩实那圈（第一版 8 种全按噪声分，深色连成大块、像霉斑）
SPROUT = dict(dark='#4d6534', mid='#5e793d', green='#77842b', lit='#9aa225', tip='#b9bd34')
PEBBLE = dict(ink='#674b33', mid='#b5a88c', lit='#d8cdb2', dark='#8e8068')


def value_noise(H, W, cell, rng):
    """值噪声：粗网格随机数双三次放大（平滑的一片片）。"""
    g = rng.random((H // cell + 3, W // cell + 3))
    im = Image.fromarray((g * 255).astype(np.uint8)).resize(((W // cell + 3) * cell, (H // cell + 3) * cell), Image.BICUBIC)
    ox, oy = int(rng.integers(0, cell)), int(rng.integers(0, cell))
    return np.asarray(im, float)[oy:oy + H, ox:ox + W] / 255


def yard_image_v2(grass, seed=11):
    rng = np.random.default_rng(seed)
    S = YARD_D + 2 * YARD_PAD
    H, W = S + ROAD_LEN, S
    cx, cy = W / 2, ROAD_LEN + S / 2
    R = YARD_D / 2
    yy, xx = np.mgrid[:H, :W].astype(float)
    # 形状和旧版一样：边缘按角度叠几层正弦，北边一条土路
    ang = np.arctan2(yy - cy, xx - cx)
    wob = np.zeros_like(ang)
    for f, amp in ((3, 2.5), (7, 2.0), (13, 1.4), (29, 0.9)):
        wob += amp * np.sin(f * ang + rng.uniform(0, 2 * np.pi))
    r = np.hypot(xx - cx, yy - cy)
    inside = r < R + wob
    road_wob = 2.0 * np.sin(yy / 9.0 + 1.3) + 1.2 * np.sin(yy / 4.0)
    road = (np.abs(xx - cx) < ROAD_W / 2 + road_wob) & (yy < cy)
    dirt_m = inside | road

    # ① 土色：低频一片片 + 中频 + 每像素一点抖动，按分位数分到 8 种色（每种占比照 YARD_SHARE）
    F = 0.38 * value_noise(H, W, 40, rng) + 0.32 * value_noise(H, W, 14, rng) + 0.18 * value_noise(H, W, 6, rng)
    F += rng.uniform(-0.07, 0.07, (H, W))
    # 栅栏里面一圈踩实的、颜色深一点（r 在 R-44 … R-6 之间，往里渐淡），北门口也是
    ring = np.clip(1 - np.abs(r - (R - 22)) / 22, 0, 1) ** 1.2
    gate = np.clip(1 - np.hypot(xx - cx, yy - (cy - R + 10)) / 60, 0, 1)
    F -= 0.16 * ring + 0.10 * gate
    # 北边土路中间被踩得更实
    F -= 0.08 * (road & ~inside) * np.clip(1 - np.abs(xx - cx) / (ROAD_W / 2), 0, 1)
    vals = F[dirt_m]
    cuts = np.quantile(vals, np.cumsum(YARD_SHARE[::-1])[:-1])       # 从暗到亮的分界
    idx = np.digitize(F, cuts) + 2                                    # 2..7 = 铺底的 6 种；0、1 = 最深两种（只给细节用）
    # 踩实的那圈里，最暗那档的低处再压一档（零星几片，不连成大块）
    deep = (idx == 2) & (ring > 0.55) & (value_noise(H, W, 7, rng) > 0.62)
    idx[deep] = 1
    shades = np.array([PAL.rgb(c) for c in YARD_DETAIL[::-1] + YARD_SHADES[::-1]], np.uint8)   # 0 深棕、1 中深棕、2..9 铺底从暗到亮
    out = np.zeros((H, W, 4), np.uint8)
    out[dirt_m, :3] = shades[idx[dirt_m]]
    out[dirt_m, 3] = 255

    def darker(y, x, k=1):
        i = max(2, int(idx[y, x]) - k)                                # 车辙、蹄印只在铺底那几档里压暗
        out[y, x, :3] = shades[i]

    def lighter(y, x, k=1):
        i = min(len(shades) - 1, int(idx[y, x]) + k)
        out[y, x, :3] = shades[i]

    # ② 土块：横着的 2–4 像素深色小条，上面一格亮（概念图里那种土疙瘩），踩实的那圈多一点
    # 扎堆在偏暗的地方（概念图里深色的区域是一堆小土块，不是一整块深色）
    n = int(dirt_m.sum() / 14)
    for _ in range(n):
        y, x = int(rng.integers(2, H - 4)), int(rng.integers(2, W - 8))
        if not dirt_m[y, x]:
            continue
        p_ = 0.55 if idx[y, x] <= 3 else (0.18 if idx[y, x] <= 5 else 0.04)
        if rng.random() > min(1.0, p_ + 0.4 * ring[y, x]):
            continue
        L = int(rng.integers(1, 7))
        rows = 2 if (L >= 3 and rng.random() < 0.5) else 1
        for rw in range(rows):
            x0 = x + (int(rng.integers(-1, 2)) if rw else 0)
            Lr = L if rw == 0 else max(2, L - 2)
            for j in range(Lr):
                Y, X = y + rw, x0 + j
                if dirt_m[Y, X]:
                    out[Y, X, :3] = shades[0] if (0 < j < Lr - 1 or Lr == 2) and rng.random() < 0.85 else shades[1]
        for j in range(L - 1):
            if dirt_m[y - 1, x + j] and rng.random() < 0.6:
                lighter(y - 1, x + j, 2)

    # ③ 车辙（两道平行的弧，从北门进来往里拐）和蹄印（成对的小月牙），只压暗一档、断断续续
    for (a0, a1, rr, ox) in ((-1.75, -0.55, R * 0.62, 0.0), (-2.6, -1.95, R * 0.55, 0.0), (0.3, 1.6, R * 0.7, 0.0), (2.0, 2.9, R * 0.45, 0.0)):
        for off in (-5, 5):
            for t in np.linspace(a0, a1, int(abs(a1 - a0) * rr * 1.2)):
                x = int(round(cx + (rr + off) * np.cos(t) + ox))
                y = int(round(cy + (rr + off) * np.sin(t) * 0.92))
                if 0 < x < W - 1 and 0 < y < H - 1 and dirt_m[y, x] and rng.random() < 0.8:
                    darker(y, x, 1)
                    if rng.random() < 0.35:
                        darker(y, x + 1, 1)
    for x_ in (-6, 6):                                                # 路上两道车辙
        for y in range(4, int(cy - R + 20)):
            x = int(round(cx + x_ + 1.5 * np.sin(y / 23.0)))
            if dirt_m[y, x] and rng.random() < 0.8:
                darker(y, x, 1)
    for _ in range(int(26 * (R / 275) ** 2)):                         # 蹄印：一串串成对的小月牙（数量跟面积走）
        t0 = rng.uniform(-np.pi, np.pi)
        rr = R * rng.uniform(0.25, 0.85)
        for k in range(int(rng.integers(3, 7))):
            t = t0 + k * 0.05
            for side in (-3, 3):
                x = int(round(cx + (rr + side) * np.cos(t)))
                y = int(round(cy + (rr + side) * np.sin(t)))
                for (dy, dx) in ((0, 0), (0, 1), (1, -1), (1, 2)):
                    Y, X = y + dy, x + dx
                    if 0 < X < W - 1 and 0 < Y < H - 1 and dirt_m[Y, X]:
                        darker(Y, X, 1)

    # ④ 石子：1–3 像素的石芯，一圈深棕描边，左上一格亮
    pk = {k: np.array(PAL.rgb(v), np.uint8) for k, v in PEBBLE.items()}
    for _ in range(int(dirt_m.sum() / 2200)):
        y, x = int(rng.integers(3, H - 5)), int(rng.integers(3, W - 5))
        if not dirt_m[y:y + 4, x:x + 5].all():
            continue
        w, h = [(1, 1), (2, 1), (2, 1), (2, 2), (3, 2)][int(rng.integers(0, 5))]
        for j in range(h):
            for i in range(w):
                out[y + j, x + i, :3] = pk['lit'] if j == 0 and i < w - (w > 1) else pk['mid']
        out[y + h, x:x + w, :3] = pk['dark']                       # 底下一行深（石头的背光面）
        out[y + h, x + w, :3] = pk['ink']                          # 右下角一格墨
        out[y:y + h, x + w, :3] = pk['dark'] if h > 1 else pk['ink']
        darker(y + h + 1, x + 1, 2) if dirt_m[y + h + 1, x + 1] else None   # 一格小影子

    # ⑤ 草芽：一丛 2–6 根，满场都有（靠边多），丛底一小条深绿，叶尖黄绿
    sp = {k: np.array(PAL.rgb(v), np.uint8) for k, v in SPROUT.items()}
    clumps = 0
    tries = 0
    n_clumps = int(120 * (R / 275) ** 2)                              # 草芽丛数跟面积走（半径 275 时 120 丛）
    while clumps < n_clumps and tries < 30000:
        tries += 1
        a = rng.uniform(-np.pi, np.pi)
        rr = R * np.sqrt(rng.uniform(0.0, 1.0))
        if rr < R * 0.6 and rng.random() < 0.45:
            continue
        x, y = int(cx + rr * np.cos(a)), int(cy + rr * np.sin(a))
        if not (8 <= x < W - 10 and 8 <= y < H - 4) or not dirt_m[y - 6:y + 2, x - 6:x + 8].all():
            continue
        big = rng.random() < 0.15                                     # 偶尔一块大一点的草皮（概念图里 10–16 宽的那种）
        k = int(rng.integers(6, 11)) if big else int(rng.integers(2, 7))
        span = int(rng.integers(10, 17)) if big else max(3, k + int(rng.integers(1, 4)))
        if big and not dirt_m[y - 8:y + 3, x - 2:x + span + 2].all():
            continue
        if big:                                                       # 大草皮多一行底
            for i in range(1, span - 1):
                if rng.random() < 0.8:
                    out[y - 2, x + i, :3] = sp['green'] if rng.random() < 0.6 else sp['lit']
        # 丛底：一小团不规则的叶子（2 行，下深上浅，两头缺角），底下一行土压暗当影子
        for i in range(span):
            if dirt_m[y + 1, x + i]:
                darker(y + 1, x + i, 2)
            out[y, x + i, :3] = sp['dark'] if rng.random() < 0.7 else sp['mid']
            if 0 < i < span - 1 or rng.random() < 0.3:
                out[y - 1, x + i, :3] = sp['mid'] if rng.random() < 0.6 else sp['green']
        # 叶尖：k 根 1–4 格往上冒，有的歪，顶上黄绿
        for b_ in range(k):
            bx = x + int(rng.integers(0, span))
            hgt = int(rng.integers(1, 5))
            lean = int(rng.choice([-1, 0, 0, 1]))
            for t in range(1, hgt + 1):
                X = bx + (lean if t == hgt and hgt > 1 else 0)
                c = sp['tip'] if t == hgt else (sp['lit'] if t == hgt - 1 else sp['green'])
                out[y - 1 - t, X, :3] = c
        clumps += 1

    # ⑥ 边：圆外一圈草（大块草地铺，往外渐稀接背景），土这边贴着草的一格压暗，草叶往土里伸
    G = np.zeros((H, W, 4), np.uint8)
    T = grass[0][2].shape[0]
    for y in range(0, H, T):
        for x in range(0, W, T):
            t_ = grass[int(rng.integers(0, len(grass)))][2]
            G[y:y + T, x:x + T] = t_[:min(T, H - y), :min(T, W - x)]
    ring_g = (~dirt_m) & (r < R + YARD_PAD)
    near_road = (~dirt_m) & (np.abs(xx - cx) < ROAD_W / 2 + 10) & (yy < cy)
    gm = (ring_g | near_road) & (rng.random((H, W)) < np.clip((R + YARD_PAD - r) / YARD_PAD + 0.25, 0, 1))
    out[gm] = G[gm]
    P_ = np.pad(dirt_m, 1)
    nb = ~(P_[0:H, 1:W + 1] & P_[2:H + 2, 1:W + 1] & P_[1:H + 1, 0:W] & P_[1:H + 1, 2:W + 2])
    edge = dirt_m & nb
    out[edge, :3] = shades[np.maximum(0, idx[edge] - 3)]
    # 边上往土里伸的草叶：沿边每隔几格一根 2–4 像素
    ey, ex = np.where(edge)
    pick = rng.random(len(ey)) < 0.16
    for y, x in zip(ey[pick], ex[pick]):
        dy, dx = cy - y, cx - x
        n_ = np.hypot(dy, dx) + 1e-6
        L = int(rng.integers(2, 5))
        for t in range(1, L + 1):
            Y, X = int(round(y + dy / n_ * t)), int(round(x + dx / n_ * t))
            if 0 <= Y < H and 0 <= X < W and dirt_m[Y, X]:
                out[Y, X, :3] = sp['tip'] if t == L else (sp['lit'] if t > 1 else sp['mid'])
    return out, (cx, cy, R)


def build_ground(manifest=False):
    import px_export_showroom as EX
    grass = grass_tiles_v2()          # 第二版：照概念图 8 种草色、一簇簇草叶（第一版 grass_tiles 留着对比）
    dirt, dirt_patch = dirt_tiles()
    ART.mkdir(parents=True, exist_ok=True)
    Image.fromarray(tile_strip(grass)).save(ART / 'grass.png')
    Image.fromarray(tile_strip(dirt)).save(ART / 'dirt.png')
    yard, (cx, cy, R) = yard_image_v2(grass)        # 第二版：照概念图 8 种土色重新生成（第一版 yard_image 留着对比，原图存在 raw/.../village/yard_v1.png）
    Image.fromarray(yard).save(ART / 'yard.png')
    H, W = yard.shape[:2]
    print('草', [(t[1], t[3]) for t in grass], '土', [(t[1], t[3]) for t in dirt], '土斑', dirt_patch[1], '练武场', W, H, '圆心', cx, cy, '半径', R)
    if manifest:
        EX.upsert([
            {'id': 'village_px_grass', 'type': 'spritesheet', 'path': 'art/village/px/grass.png', 'frameWidth': GRASS_T, 'frameHeight': GRASS_T,
             'frames': len(grass), 'displayHeight': GRASS_T * 2, 'pixelArt': True, 'status': 'sample',
             'note': f'村庄草地第二版 {len(grass)} 块（每块 {GRASS_T}×{GRASS_T} 美术像素 = {GRASS_T * 2} 屏幕像素，彼此随便怎么拼都无缝，随机混铺）。'
                     '2026-11-25 照定稿概念图重新生成：草色 8 种（概念图量的），底色按噪声分 4 档、交界逐像素参差；上面一簇簇草叶（2–5 根，叶根深、叶尖亮、簇底一格影）、'
                     '零星小野花。四边一圈的底色和草叶 4 块共用、里面各块自己生成，所以不会每块重复同一片斑。旧版是一种平的橄榄绿加稀疏草芽。'},
            {'id': 'village_px_dirt', 'type': 'spritesheet', 'path': 'art/village/px/dirt.png', 'frameWidth': 32, 'frameHeight': 32,
             'frames': len(dirt), 'displayHeight': 64, 'pixelArt': True, 'status': 'sample', 'weights': [t[3] for t in dirt],
             'note': '村庄泥土地砖（1 块，自己接自己无缝）。泥土是大片平色，几块变体混铺会出一格格的棋盘，所以只给最素的一块；'
                     '练武场大图里另用一块次素的砖按不规则斑块铺出深浅。别处要土地（小路）就铺这一块。'},
            {'id': 'village_px_yard', 'type': 'image', 'path': 'art/village/px/yard.png', 'width': W, 'height': H, 'displayHeight': H * 2,
             'origin': [cx / W, cy / H], 'pixelArt': True, 'status': 'sample', 'center': [cx, cy], 'radius': R,
             'note': f'圆形练武场第二版（直径 {YARD_D} 美术像素 = {YARD_D * 2} 屏幕像素；2026-11-25 照定稿概念图重新生成，不用地砖）：'
                     '铺底 8 种土色（概念图泥地量的，每种 8–17%）按低频 + 中频噪声一片片分布、每像素再抖一点；偏暗的地方扎堆小土块（深棕 / 中深棕横条，上面一格亮）；'
                     '栅栏里面一圈踩实、更深，北门口也是；两道车辙、几串蹄印（只压暗一档）；满场草芽（一小团叶子 + 几根叶尖，靠边多）和十几块大草皮；'
                     f'带描边的小石子；边上一圈渐稀的草、草叶往土里伸。北边一条土路出口（宽 {ROAD_W}，往北伸 {ROAD_LEN}）。'
                     '透明底，铺在草地上面；锚点 = 圆心，center / radius 是美术像素。树荫不在这张里（另一张 village_px_oak_shade）。'},
        ])
    return grass, dirt, yard


# ───────────────────────── 栅栏：代码照定稿概念图画（粗圆木桩 + 两道圆木横杆 + 草绳绑扎），沿圆一段一段精确画 ─────────────────────────
# 尺寸照概念图量：概念图练武场横向约 575 美术像素，和游戏里 550 几乎一样大，所以桩高、桩距直接照抄：
# 骑士约 44 高 → 中景木桩约 26 高、桩距约 44。
FENCE_R = 557              # 栅栏圆半径（美术像素），练武场土边外面一点、站在草上（桩内沿约 553；2026-11-25 跟着练武场放大，原来 282）
FENCE_SEG = 44             # 桩距（沿地面，美术像素）
GATE_W = 76                # 北边门口宽（两根门柱中心距）
POST_W = 7                 # 木桩粗
POST_H = 24                # 木桩露出地面多高（不算桩顶切面）
RAIL_H = (8, 17)           # 两道横杆（中心）离地多高
RAIL_R = 2.1               # 横杆半粗
GATE_POST_W, GATE_POST_H = 9, 34
SEG_CW, SEG_CH = 108, 112  # 每帧画布；锚点 = 这段起点那根木桩的底（半径 557 时北门那段几乎水平，门柱草绳要超过 100）
SEG_AX, SEG_AY = 54, 70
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


# ───────────────────────── 大件：Codex 照定稿出单件参考（白底）→ PixelLab image-to-pixelart 转原生像素 → 本地抠底、登记 ─────────────────────────
OBJ_SRC = ROOT / 'raw' / 'art' / 'concept' / 'village' / 'assets'
OBJ_RAW = OUT / 'objects'
# 名字: 游戏里的宽（美术像素）。按门高定：骑士约 44 高，门约 40 高；风车塔身门约 40、橡树高约 230
OBJ_W = {'cottage_a': 194, 'cottage_b': 136, 'cottage_c': 296, 'windmill_tower': 104, 'oak': 300}


def _b64(im):
    import base64
    import io
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}


def magenta_mask(rgb):
    """洋红底（和压像素后被带偏的洋红边）：R、B 都高、G 明显低。"""
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    return (r > 150) & (b > 120) & (g < 0.62 * np.minimum(r, b)) & (np.abs(r - b) < 90)


def white_bg(rgb, lo=222, sat=34):
    """白底：从四边往里灌，只走近白、不怎么带色的像素，碰到物件的深色描边就停（物件里的白墙、白石头不会被吃掉）。
    （Codex 不肯出洋红底，给的是黑底加一圈发光，改让它出纯白底。）"""
    a = rgb.astype(int)
    cand = (a.min(-1) > lo) & (a.max(-1) - a.min(-1) < sat)
    m = np.zeros_like(cand)
    m[0], m[-1], m[:, 0], m[:, -1] = cand[0], cand[-1], cand[:, 0], cand[:, -1]
    while True:
        P_ = np.pad(m, 1)
        H, W = m.shape
        n = (P_[0:H, 1:W + 1] | P_[2:H + 2, 1:W + 1] | P_[1:H + 1, 0:W] | P_[1:H + 1, 2:W + 2] | m) & cand
        if (n == m).all():
            return m
        m = n


# 小物件：一张 Codex 图里一排好几个（Codex 出成了透明底），名字: (图, 从左数第几个)
OBJ_SHEET = {'bench': ('props_a', 0), 'barrel': ('props_a', 1), 'haybale': ('props_a', 2),
             'firewood': ('props_b', 0), 'target': ('props_b', 1), 'swordrack': ('props_b', 2),
             'rock_big': ('rocks', 0), 'rock_flat': ('rocks', 1), 'rock_pebbles': ('rocks', 2), 'rock_jag': ('rocks', 3),
             'flower_rose': ('flowers', 0), 'flower_lupin': ('flowers', 1), 'flower_daisy': ('flowers', 2), 'flower_buttercup': ('flowers', 3)}
OBJ_W.update({'well': 64, 'bench': 56, 'barrel': 30, 'haybale': 46, 'firewood': 58, 'target': 36, 'swordrack': 52,
              'rock_big': 40, 'rock_flat': 30, 'rock_pebbles': 24, 'rock_jag': 20,
              'flower_rose': 30, 'flower_lupin': 28, 'flower_daisy': 30, 'flower_buttercup': 30, 'bridge': 128})


def sheet_parts(sheet):
    """透明底的一排物件 → 每个物件的外框（从左到右）。缩 4 倍、膨胀两圈再找连通块（斧头和木墩这种挨着的并成一个）。"""
    a = np.asarray(Image.open(OBJ_SRC / f'{sheet}.png').convert('RGBA'))
    m = a[..., 3] >= 160
    sm = m[::4, ::4]
    for _ in range(2):
        sm = _dilate8(sm)
    lab, k = _label8(sm)
    boxes = []
    for i in range(1, k + 1):
        ys, xs = np.where(lab == i)
        if len(ys) < 40:
            continue
        boxes.append((xs.min() * 4, ys.min() * 4, (xs.max() + 1) * 4, (ys.max() + 1) * 4, len(ys)))
    boxes.sort(key=lambda b: b[0])
    return a, m, boxes


KEY_RGB = {'white': (255, 255, 255), 'magenta': (255, 0, 255)}


def src_crop(name, margin=0.05, key='white'):
    """Codex 图：去白底（拼图是透明底，按透明度切），按物件外框裁出来，四周留一点底色边。
    key='magenta'：底色换洋红，白底图里被物件围住的大块纯白（透空处）也换成洋红——从外往里灌白底灌不进去，转完像素还是白的。"""
    bgc = KEY_RGB[key]
    if name in OBJ_SHEET:
        sheet, i = OBJ_SHEET[name]
        a, m, boxes = sheet_parts(sheet)
        x0, y0, x1, y1, _ = boxes[i]
        sub = a[y0:y1, x0:x1].copy()
        sub[~m[y0:y1, x0:x1]] = 0
        sub[..., 3] = np.where(m[y0:y1, x0:x1], 255, 0)
        ys, xs = np.where(sub[..., 3] > 0)
        sub = sub[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        mg = int(max(sub.shape[:2]) * margin)
        c = Image.new('RGBA', (sub.shape[1] + 2 * mg, sub.shape[0] + 2 * mg), bgc + (255,))
        c.alpha_composite(Image.fromarray(sub), (mg, mg))
        return c.convert('RGB')
    im = Image.open(OBJ_SRC / f'{name}.png').convert('RGB')
    a = np.asarray(im)
    bgm = white_bg(a)
    if key == 'magenta':
        near = (a.astype(int).min(-1) > 232) & (np.ptp(a.astype(int), -1) < 20) & ~bgm
        sm = near[::2, ::2]
        lab, k = _label8(sm)
        for i in range(1, k + 1):
            mm = lab == i
            if mm.sum() * 4 > 0.0015 * a.shape[0] * a.shape[1]:
                big_ = np.repeat(np.repeat(mm, 2, 0), 2, 1)[:a.shape[0], :a.shape[1]]
                bgm |= big_ & near
        a = a.copy()
        a[bgm] = bgc
        im = Image.fromarray(a)
    fg = ~bgm
    ys, xs = np.where(fg)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    m = int(max(y1 - y0, x1 - x0) * margin)
    c = Image.new('RGB', (x1 - x0 + 2 * m, y1 - y0 + 2 * m), bgc)
    c.paste(im.crop((x0, y0, x1, y1)), (m, m))
    return c


def to_pixel(name, strength=400, seed=31, width=None, key='white'):
    """PixelLab image-to-pixelart：白底的参考 → 目标宽的原生像素图（还是白底）。约 1 次。"""
    import base64
    import io
    src = src_crop(name, key=key)
    W = width or OBJ_W[name]
    H = round(src.height * W / src.width)
    if max(W, H) > 320:
        k = 320 / max(W, H)
        W, H = round(W * k), round(H * k)
    s = min(1.0, 768 / max(src.size))
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    body = {'image': _b64(src), 'image_size': {'width': src.width, 'height': src.height},
            'output_size': {'width': W, 'height': H}, 'fixer': True, 'init_image_strength': strength, 'seed': seed}
    r = P.call('POST', '/image-to-pixelart', body, timeout=300)
    P.log_usage('/image-to-pixelart', {'strength': strength, 'out': [W, H]}, {k: v for k, v in r.items() if k != 'image'},
                f'村庄 {name} 原生像素（强度 {strength}）')
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        r = j.get('last_response') or {}
    img = r.get('image') or (r.get('images') or [None])[0]
    data = img.get('base64') if isinstance(img, dict) else img
    OBJ_RAW.mkdir(parents=True, exist_ok=True)
    out = OBJ_RAW / f'{name}{"_m" if key == "magenta" else ""}_s{strength}_{seed}.png'
    Image.open(io.BytesIO(base64.b64decode(data))).save(out)
    print('  ', name, '→', out.name, W, H, flush=True)
    return {name: out.name}


def keyed(path, holes_from=None):
    """抠白底 → RGBA；去掉零星的洋红残点和 ≤3 像素的孤岛；裁到外框。"""
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    bg = white_bg(a[..., :3]) | magenta_mask(a[..., :3]) | (a[..., 3] == 0)
    if holes_from is not None:
        # 透空处：颜色用白底那版（洋红底会把整件颜色带偏），透空的位置从洋红底那版取（两版同尺寸、逐像素对齐），只抠掉那些位置上发白的点
        m = np.asarray(Image.open(holes_from).convert('RGB'))
        hole = magenta_mask(m)
        hole = _dilate8(hole) & ~_dilate8(~hole) | hole
        rgb = a[..., :3].astype(int)
        whiteish = (rgb.min(-1) > 190) & (rgb.max(-1) - rgb.min(-1) < 45)
        bg |= hole & whiteish
        bg |= hole & _dilate8(bg) & (rgb.min(-1) > 150)
    a[bg] = 0
    fg = a[..., 3] > 0
    lab, k = _label8(fg)
    for i in range(1, k + 1):
        if (lab == i).sum() <= 3:
            a[lab == i] = 0
    # 白边：贴着透明、又浅又不带色的点（白底和描边之间的过渡色）剥两层
    for _ in range(2):
        m = a[..., 3] > 0
        P_ = np.pad(m, 1)
        H, W = m.shape
        edge = m & ~(P_[0:H, 1:W + 1] & P_[2:H + 2, 1:W + 1] & P_[1:H + 1, 0:W] & P_[1:H + 1, 2:W + 2])
        rgb = a[..., :3].astype(int)
        light = (rgb.min(-1) > 165) & (rgb.max(-1) - rgb.min(-1) < 42)
        pink = ((rgb[..., 0] + rgb[..., 2]) / 2 - rgb[..., 1] > 55) & (rgb[..., 0] > 110) & (rgb[..., 2] > 90)
        a[edge & (light | pink)] = 0
    ys, xs = np.where(a[..., 3] > 0)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def has_outline(a):
    """外轮廓那一圈有多少是深色（墨线）。"""
    m = a[..., 3] > 0
    P_ = np.pad(m, 1)
    H, W = m.shape
    inner = m & ~(P_[0:H, 1:W + 1] & P_[2:H + 2, 1:W + 1] & P_[1:H + 1, 0:W] & P_[1:H + 1, 2:W + 2])
    L = a[..., :3].astype(int).sum(-1)
    return float((L[inner] < 200).mean())


def ground_of(a, depth=0.32, ry_max=None):
    """着地那块（美术像素，相对本图左上）：最底下几行的左右范围当宽，深度按宽的 depth 估（房子、塔的地基被屋顶挡着看不到）。"""
    m = a[..., 3] > 0
    H, W = m.shape
    rows = [y for y in range(H) if m[y].any()]
    yb = rows[-1]
    xs = np.where(m[max(0, yb - 6):yb + 1].any(0))[0]
    cx = (xs.min() + xs.max() + 1) / 2
    rx = (xs.max() + 1 - xs.min()) / 2
    ry = max(2.0, rx * depth)
    if ry_max:
        ry = min(ry, ry_max)                     # 长条房子：进深不跟着宽涨
    return [round(float(cx), 1), round(float(yb + 1 - ry), 1), round(float(rx), 1), round(float(ry), 1)]


# ───────────────────────── 风车扇叶：代码按每个角度原生画一帧（不是拿一张图转）。4 片叶 90° 一循环 ─────────────────────────
SAIL = dict(R=96, r0=17, w=20, step=9.0, spar=2, frames=8, squash=1.0, hub_r=10)   # hub_r：塔身上那个轴心的半径，扇叶从它外沿伸出来
SAIL_COL = dict(ink='#2f271a', spar='#996d40', spar_d='#674b33', bar='#855a39', bar_d='#503624',
                cloth='#f2e6c4', cloth_d='#dcc79a', cloth_h='#fbf3dc', hub='#674b33', hub_h='#996d40', bolt='#d29353')


def _sc(k):
    return np.array(PAL.rgb(SAIL_COL[k]), np.uint8)


def _bres(x0, y0, x1, y1):
    x0, y0, x1, y1 = (int(round(v)) for v in (x0, y0, x1, y1))
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    pts = []
    while True:
        pts.append((x0, y0))
        if x0 == x1 and y0 == y1:
            return pts
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def sail_frame(theta, S=None):
    """一帧扇叶：4 片，每片 = 一根主桁（粗）+ 一侧的格子帆（横档、外框、帆布）。全部按这一帧的角度在原生像素上画线、填多边形。"""
    c = SAIL
    R = c['R']
    S = S or int(2 * R + 12)
    o = S / 2 - 0.5
    img = np.zeros((S, S, 4), np.uint8)
    yy, xx = np.mgrid[:S, :S].astype(float)

    def put(pts, col):
        for (x, y) in pts:
            if 0 <= x < S and 0 <= y < S:
                img[y, x, :3] = col
                img[y, x, 3] = 255
    for i in range(4):
        a = theta + i * np.pi / 2
        u = np.array([np.cos(a), np.sin(a) * c['squash']])
        v = np.array([-np.sin(a), np.cos(a) * c['squash']])
        # 帆布：主桁一侧 r0..R、宽 w 的四边形（像素中心在里面就算）
        px_, py_ = xx - o, yy - o
        ru = px_ * u[0] + py_ * u[1]
        rv = px_ * v[0] + py_ * v[1]
        un = u[0] ** 2 + u[1] ** 2
        vn = v[0] ** 2 + v[1] ** 2
        ru, rv = ru / un, rv / vn
        cloth = (ru > c['r0']) & (ru < R) & (rv > 1.5) & (rv < c['w'])
        lit = np.cos(a + np.pi / 4)                       # 朝左上的那几片亮一点
        img[cloth, :3] = _sc('cloth_h') if lit > 0.6 else (_sc('cloth') if lit > -0.4 else _sc('cloth_d'))
        img[cloth, 3] = 255
        # 横档：每 step 一根，从主桁到外框
        r = c['r0']
        while r <= R + 0.01:
            p0 = o + u * r + v * 1.0
            p1 = o + u * r + v * c['w']
            put(_bres(p0[0], p0[1], p1[0], p1[1]), _sc('bar'))
            r += c['step']
        # 中间一根纵条（格子帆），外框（帆的外沿那根长条）
        p0, p1 = o + u * c['r0'] + v * (c['w'] / 2 + 0.5), o + u * R + v * (c['w'] / 2 + 0.5)
        put(_bres(p0[0], p0[1], p1[0], p1[1]), _sc('bar'))
        p0, p1 = o + u * c['r0'] + v * c['w'], o + u * R + v * c['w']
        put(_bres(p0[0], p0[1], p1[0], p1[1]), _sc('bar_d'))
        # 主桁：从轴心到尖，两根并排（粗 2），背光那根暗
        for k_, col in ((0, 'spar'), (-1, 'spar_d')):
            p0, p1 = o + v * k_ * 1.0 + u * c['hub_r'], o + u * (R + 2) + v * k_ * 1.0
            put(_bres(p0[0], p0[1], p1[0], p1[1]), _sc(col))
    # 墨线：整片外轮廓
    m = img[..., 3] > 0
    img[ring_out_(m)] = list(_sc('ink')) + [255]
    # 不画轴帽：塔身图上自带轴心（带铆钉的圆盘），扇叶从它外沿伸出来，叠在塔身上面
    return img


def windmill_blades():
    n = SAIL['frames']
    return [sail_frame(-k * (np.pi / 2) / n) for k in range(n)]      # 角度递减 = 屏幕上逆时针转


# ───────────────────────── 第二批登记：茅屋 3 间、风车（塔身 + 扇叶帧）、大橡树（树干 + 树冠 + 树荫） ─────────────────────────
PICK = {}          # 名字: 选用的原生像素文件名（OBJ_RAW 里），挑完写这里
HUB = {}           # 风车塔身里轴心的位置（相对塔身图左上，量的）
INK_V = np.array(PAL.rgb(WOOD['ink']), np.uint8)


def finish(name):
    """抠底 → 缺墨线就补一圈 → 存成游戏图。返回 (数组, 路径)。"""
    pk = PICK[name]
    a = keyed(OBJ_RAW / pk[0], holes_from=OBJ_RAW / pk[1]) if isinstance(pk, tuple) else keyed(OBJ_RAW / pk)
    if has_outline(a) < 0.5:
        a = np.pad(a, ((1, 1), (1, 1), (0, 0)))
        m = a[..., 3] > 0
        a[ring_out_(m)] = list(INK_V) + [255]
    ART.mkdir(parents=True, exist_ok=True)
    p = ART / f'{name}.png'
    Image.fromarray(a).save(p)
    return a, p


# 橡树叶色锁到定稿概念图的橡树色板（2026-11-25 主线：游戏里树冠是一片柠檬黄，概念图是深绿打底、中绿为主、只有受光的边是黄绿）
# 概念图橡树叶子按美术像素量的（从暗到亮）和要的占比：深绿 22%、中绿 58%、黄绿 20%
OAK_LEAF = [('#313c26', 0.08), ('#405127', 0.14), ('#526c36', 0.18), ('#7a8d40', 0.20), ('#93a452', 0.20), ('#b6b927', 0.14), ('#c1ca62', 0.06)]


def _is_leaf(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return (g >= r - 12) & (g > b + 8) & (rgb.sum(-1) > 150)


def oak_leaf_map(canopy):
    """树冠里每一种叶色按亮度排队，按累计占比的中点落到 OAK_LEAF 哪一档就换成哪一档（同一种颜色换成同一种，明暗结构不变）。"""
    a = canopy[..., :3].astype(int)
    m = (canopy[..., 3] > 0) & _is_leaf(a)
    cols, cnt = np.unique(a[m], axis=0, return_counts=True)
    lum = cols @ np.array([0.299, 0.587, 0.114])
    order = np.argsort(lum)
    cum = np.cumsum(cnt[order]) - cnt[order] / 2
    cum = cum / cnt.sum()
    edges = np.cumsum([s for _, s in OAK_LEAF])
    tgt = [np.array(PAL.rgb(h), np.uint8) for h, _ in OAK_LEAF]
    mp = {}
    for j, i in enumerate(order):
        k = int(np.searchsorted(edges, cum[j]))
        mp[tuple(cols[i])] = tgt[min(k, len(tgt) - 1)]
    return mp


def apply_leaf_map(img, mp):
    out = img.copy()
    a = img[..., :3].astype(int)
    m = (img[..., 3] > 0) & _is_leaf(a)
    ys, xs = np.where(m)
    for y, x in zip(ys, xs):
        c = mp.get(tuple(a[y, x]))
        if c is not None:
            out[y, x, :3] = c
    return out


def split_oak(a):
    """整棵树 → 树冠层（叶子那一大团，连同叶缝里露出的枝和外圈墨线）+ 树干层（其余：树冠下面露出来的干和根）。两层一样大、同一个锚点。
    叶子 = 不是棕色（绿、黄绿、最亮的黄叶都算：G 不比 R 低太多）；树根上的青苔在下半截，不算。"""
    rgb = a[..., :3].astype(int)
    al = a[..., 3] > 0
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    H, W = al.shape
    L = rgb.sum(-1)
    ink = al & (L < 150)
    leaf = al & (g >= r - 12) & (g > b + 8) & ~ink
    leaf[int(H * 0.7):] = False
    # 叶团：膨胀 3 格再收 3 格（把叶缝里的枝、墨线包进来）
    m = leaf.copy()
    for _ in range(3):
        m = _dilate8(m)
    for _ in range(3):
        m = ~_dilate8(~m)
    m &= al
    lab, k = _label8(m)
    sizes = np.array([(lab == i).sum() for i in range(1, k + 1)])
    big = np.zeros_like(m)
    for i, sz in enumerate(sizes, 1):
        if sz >= 0.01 * sizes.max():
            big |= lab == i
    # 外圈墨线：挨着树冠（2 格内）的深色点归树冠
    near = _dilate8(_dilate8(big))
    big |= near & ink
    canopy = a.copy()
    canopy[~big] = 0
    trunk = a.copy()
    trunk[big] = 0
    # 树干层里剩下的零星小点（≤4 像素的孤岛）并回树冠
    lab2, k2 = _label8(trunk[..., 3] > 0)
    for i in range(1, k2 + 1):
        mm = lab2 == i
        if mm.sum() <= 4:
            canopy[mm] = a[mm]
            trunk[mm] = 0
    return canopy, trunk


def oak_shade(canopy, seed=5):
    """树荫：树冠的剪影压扁一半投到地上（往右下偏一点，光从左上来），里面随机挖叶子大小的光斑。半透明黑。"""
    rng = np.random.default_rng(seed)
    m = canopy[..., 3] > 0
    H, W = m.shape
    ys, xs = np.where(m)
    y0, y1 = ys.min(), ys.max() + 1
    blk = m[y0:y1]
    sh = np.asarray(Image.fromarray((blk * 255).astype(np.uint8)).resize((W, max(1, (y1 - y0) // 2)), Image.NEAREST)) > 0
    out = np.zeros((sh.shape[0] + 8, W + 8, 4), np.uint8)
    yy, xx = np.mgrid[:sh.shape[0], :W]
    holes = np.zeros_like(sh)
    for _ in range(int(sh.sum() / 60)):
        cy_, cx_ = rng.integers(0, sh.shape[0]), rng.integers(0, W)
        rr = rng.uniform(1.5, 3.5)
        holes |= ((yy - cy_) / (rr * 0.6)) ** 2 + ((xx - cx_) / rr) ** 2 <= 1
    keep = sh & ~holes
    out[4:4 + sh.shape[0], 6:6 + W][keep] = [0, 0, 0, 70]
    return out


PICK.update({n: f'{n}_s400_31.png' for n in ('cottage_a', 'cottage_b', 'cottage_c', 'windmill_tower', 'oak')})
HUB['windmill_tower'] = [43.5, 52.0]          # 2026-11-25 放大量的：带铆钉圆盘的中心，半径约 10
COTTAGE_NOTE = {
    'cottage_a': '大茅屋（定稿左边那间）：圆鼓鼓的金色草顶、屋顶老虎窗、石烟囱，白灰墙 + 深棕木筋，拱门居中，两扇窗下挂红黄花箱，石头地基',
    'cottage_b': '小茅屋（定稿中间那间）：陡草顶、石烟囱，下半截粗石墙、上半截木筋白墙，一扇小门一扇带木百叶的窗，墙角爬山虎',
    'cottage_c': '长条农舍（定稿右边那间）：长草顶带老虎窗、石烟囱，木筋白墙，左头一个柴火棚，两扇窗，右头一扇铁合页木门',
}


def oak_shade_at(canopy, base):
    """树荫：树冠剪影压扁到 0.45 高，中心放在树干脚往上 6 格（树冠正下方），里面随机挖叶子大小的光斑。半透明黑。
    返回 (图, 中心相对树锚点的偏移)。"""
    rng = np.random.default_rng(5)
    m = canopy[..., 3] > 0
    ys, xs = np.where(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    blk = m[y0:y1, x0:x1]
    Wc, Hc = x1 - x0, max(1, int((y1 - y0) * 0.45))
    sh = np.asarray(Image.fromarray((blk * 255).astype(np.uint8)).resize((Wc, Hc), Image.NEAREST)) > 0
    yy, xx = np.mgrid[:Hc, :Wc]
    holes = np.zeros_like(sh)
    for _ in range(int(sh.sum() / 45)):
        cy_, cx_ = rng.integers(0, Hc), rng.integers(0, Wc)
        rr = rng.uniform(1.5, 4.0)
        holes |= ((yy - cy_) / (rr * 0.6)) ** 2 + ((xx - cx_) / rr) ** 2 <= 1
    out = np.zeros((Hc, Wc, 4), np.uint8)
    out[sh & ~holes] = [0, 0, 0, 64]
    ccx = (x0 + x1) / 2
    off = [round(float(ccx - base[0]), 1), round(float(-6.0), 1)]
    return out, off


def build_objects(manifest=False):
    import px_export_showroom as EX
    ents = []
    got = {}
    for n in ('cottage_a', 'cottage_b', 'cottage_c'):
        a, p = finish(n)
        H, W = a.shape[:2]
        g = ground_of(a, depth=0.30, ry_max=16)
        got[n] = a
        ents.append({'id': f'village_px_{n}', 'type': 'image', 'path': f'art/village/px/{n}.png', 'width': W, 'height': H,
                     'displayHeight': H * 2, 'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample', 'ground': g,
                     'note': COTTAGE_NOTE[n] + '。Codex 照定稿出单件参考（白底）→ PixelLab image-to-pixelart 转原生像素 → 抠底、补一圈墨线。'
                             '门约 40 高（骑士约 44）。锚点 = 底边中点；ground = 着地那块 [中心 x, 中心 y, 半宽, 半高]（地基被屋顶挡着，半高按半宽的 0.3 估、最多 16）。'})
    # 风车：塔身 + 扇叶帧
    t, _ = finish('windmill_tower')
    got['windmill_tower'] = t
    Ht, Wt = t.shape[:2]
    Image.fromarray(t).save(ART / 'windmill.png')
    (ART / 'windmill_tower.png').unlink(missing_ok=True)
    blades = windmill_blades()
    S = blades[0].shape[0]
    Image.fromarray(np.concatenate(blades, axis=1)).save(ART / 'windmill_blades.png')
    got['blades'] = blades
    hub = HUB['windmill_tower']
    ents.append({'id': 'village_px_windmill', 'type': 'image', 'path': 'art/village/px/windmill.png', 'width': Wt, 'height': Ht,
                 'displayHeight': Ht * 2, 'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample', 'ground': ground_of(t, depth=0.45),
                 'hub': hub,
                 'note': '风车塔身（定稿左上那座）：浅灰石砌圆塔、金色草顶、拱门、小窗，草顶下沿正面一个带铆钉的木轴心；不带扇叶。'
                         '扇叶是另一张 village_px_windmill_blades，叠在塔身上面、中心对准 hub（美术像素，相对本图左上）。锚点 = 底边中点。'})
    ents.append({'id': 'village_px_windmill_blades', 'type': 'spritesheet', 'path': 'art/village/px/windmill_blades.png',
                 'frameWidth': S, 'frameHeight': S, 'frames': len(blades), 'displayHeight': S * 2, 'origin': [0.5, 0.5],
                 'pixelArt': True, 'status': 'sample', 'loop': True, 'frameRate': 6,
                 'note': f'风车扇叶 {len(blades)} 帧循环（4 片格子帆：木主桁 + 横档 + 中间纵条 + 外框 + 米白帆布，朝左上那几片亮）。'
                         '代码按每一帧的角度在原生像素上重新画线、填帆，不是拿一张图转；4 片叶转 1/4 圈正好接回第 1 帧，逆时针。'
                         f'锚点 = 轴心，放在塔身的 hub 上（塔身左上 + hub），深度和塔身一样、略高一点盖在塔身上。半径 {SAIL["R"]}，'
                         '最低的叶尖离塔脚约 16。帧率 6 = 每秒转 1/4 圈，慢一点调低。'})
    # 大橡树：整棵转像素 → 拆两层 + 树荫
    o, _ = finish('oak')
    (ART / 'oak.png').unlink(missing_ok=True)
    rgb = o[..., :3].astype(int)                  # 叶缝里透出来的白底（被叶子围住，从外往里灌灌不进去）；橡树没有白色的部分，近白的点一律抠掉
    o[(rgb.min(-1) > 185) & (np.ptp(rgb, -1) < 50)] = 0
    canopy, trunk = split_oak(o)
    lm = oak_leaf_map(canopy)                     # 叶色锁到概念图橡树的绿（只换颜色，轮廓、像素位置不变）
    canopy, trunk = apply_leaf_map(canopy, lm), apply_leaf_map(trunk, lm)
    H, W = o.shape[:2]
    m = trunk[..., 3] > 0
    rows = np.where(m.any(1))[0]
    yb = rows[-1]
    xs = np.where(m[int(yb - (yb - rows[0]) * 0.35)])[0]           # 根往两边散，取树干下段那一行的中点当锚点 x
    bx = float((xs.min() + xs.max() + 1) / 2)
    base = (bx, yb + 1)
    Image.fromarray(trunk).save(ART / 'oak_trunk.png')
    Image.fromarray(canopy).save(ART / 'oak_canopy.png')
    shade, off = oak_shade_at(canopy, base)
    Image.fromarray(shade).save(ART / 'oak_shade.png')
    got['oak'] = (o, canopy, trunk, shade, off, base)
    gt = ground_of(trunk, depth=0.35)
    ents += [
        {'id': 'village_px_oak_trunk', 'type': 'image', 'path': 'art/village/px/oak_trunk.png', 'width': W, 'height': H,
         'displayHeight': H * 2, 'origin': [round(bx / W, 4), 1], 'pixelArt': True, 'status': 'sample', 'ground': gt,
         'note': '大橡树的树干层（树冠下面露出来的粗干、往两边散的根）。和树冠层一样大、同一个锚点，放在同一个位置；树干按锚点 y 和骑士比前后。'
                 '锚点 = 树干下段的中点、底边。被树冠挡住的那截树干没有画（树冠永远在上面，看不到）。'},
        {'id': 'village_px_oak_canopy', 'type': 'image', 'path': 'art/village/px/oak_canopy.png', 'width': W, 'height': H,
         'displayHeight': H * 2, 'origin': [round(bx / W, 4), 1], 'pixelArt': True, 'status': 'sample', 'layer': 'above',
         'note': '大橡树的树冠层（整团叶子连同叶缝里的枝），永远画在骑士和所有物件上面。叶色锁在定稿概念图橡树的 7 档绿上（深绿打底、中绿为主、只有最亮的 20% 是黄绿；2026-11-25 第一版是一片柠檬黄）。和树干层同一张画布、同一个锚点。'
                 '要做「骑士走到树冠下面时树冠变半透明」也行，但树冠后面那截树干没画，半透明时那块是空的，透明度别低于 0.75。'},
        {'id': 'village_px_oak_shade', 'type': 'image', 'path': 'art/village/px/oak_shade.png', 'width': int(shade.shape[1]),
         'height': int(shade.shape[0]), 'displayHeight': int(shade.shape[0]) * 2, 'origin': [0.5, 0.5], 'pixelArt': True,
         'status': 'sample', 'offset': off, 'layer': 'ground',
         'note': '大橡树的树荫（贴在地上，半透明黑、带光斑，照定稿里练武场东北角那片斑驳树荫）：树冠剪影压扁到 0.45 高。'
                 '中心放在橡树锚点 + offset（美术像素），画在地面上面、所有物件下面。'},
    ]
    if manifest:
        EX.upsert(ents)
    print('登记', [e['id'] for e in ents])
    return got, ents


# ───────────────────────── 彩旗串：代码按每一帧重新画（绳子的弧、每面三角旗的旗尖位置每帧不同），不是整串平移 ─────────────────────────
FLAG_COLS = [('#d24a2c', '#a8341c'), ('#f0e4c8', '#cdbd9a'), ('#6aa6d6', '#4a7fae'), ('#e9b64a', '#c08f2e'),
             ('#8fb04a', '#6a8a34'), ('#a070b8', '#7a5294')]          # 定稿概念图里的红、米白、天蓝、金黄，加草绿、淡紫
BUNT = dict(frames=8, gap=15, fw=12, fh=15, sag=0.10, pad=16)
POLE_H = 62


def bunting_frames(span, seed=3):
    """一串彩旗：两头挂在同一高度，中间下垂 sag×span；每 gap 一面三角旗（宽 fw、长 fh），旗尖左右摆、上下微微翘，相邻几面相位错开像风一阵阵吹过。
    第 k 帧整体相位 2πk/N，首尾接得上。"""
    rng = np.random.default_rng(seed)
    c = BUNT
    N = c['frames']
    W = span + 2 * c['pad']
    H = int(span * c['sag']) + c['fh'] + 2 * c['pad']
    x0, y0 = c['pad'], c['pad']
    n = max(2, int((span - 6) // c['gap']))
    cols = [FLAG_COLS[i % len(FLAG_COLS)] for i in range(n)]
    ph = rng.uniform(0, 2 * np.pi, n) * 0.25 + np.arange(n) * 0.7
    ink = np.array(PAL.rgb(WOOD['ink']), np.uint8)
    rope = np.array(PAL.rgb(WOOD['rope']), np.uint8)
    rope_d = np.array(PAL.rgb(WOOD['rope_d']), np.uint8)
    frames = []
    yy, xx = np.mgrid[:H, :W].astype(float)
    for k in range(N):
        t = 2 * np.pi * k / N
        img = np.zeros((H, W, 4), np.uint8)
        sag = span * c['sag'] * (1 + 0.06 * np.sin(t))              # 绳子跟着风一起一伏（±6%）

        def rope_y(x):
            u = (x - x0) / span
            return y0 + 4 * sag * u * (1 - u)
        # 旗子（先画旗，再画绳压在旗顶上）
        for i in range(n):
            ax = x0 + 3 + i * (span - 6) / (n - 1) - c['fw'] / 2 if n > 1 else x0 + span / 2
            bx = ax + c['fw']
            ay, by = rope_y(ax), rope_y(bx)
            sw = 2.4 * np.sin(t + ph[i])                              # 旗尖左右摆
            lift = 1.6 * (0.5 + 0.5 * np.sin(t + ph[i] + 1.2))         # 风大时往上翘、变短
            tx = (ax + bx) / 2 + sw
            ty = (ay + by) / 2 + c['fh'] - lift
            # 三角形内的像素（像素中心）
            def side(px, py, qx, qy, rx, ry):
                return (qx - px) * (ry - py) - (qy - py) * (rx - px)
            d1 = side(ax, ay, bx, by, xx, yy)
            d2 = side(bx, by, tx, ty, xx, yy)
            d3 = side(tx, ty, ax, ay, xx, yy)
            inside = ((d1 >= 0) & (d2 >= 0) & (d3 >= 0)) | ((d1 <= 0) & (d2 <= 0) & (d3 <= 0))
            inside &= yy >= np.minimum(ay, by)
            base, dark = (np.array(PAL.rgb(h), np.uint8) for h in cols[i])
            # 明暗：朝着摆过去的那一半暗（旗面翻过去），另一半亮
            mid = (ax + bx) / 2 + sw * 0.5 * (yy - ay) / c['fh']
            shade = (xx > mid) if sw > 0.4 else ((xx < mid) if sw < -0.4 else np.zeros_like(inside))
            lay = np.zeros((H, W, 4), np.uint8)
            lay[inside] = list(base) + [255]
            lay[inside & shade] = list(dark) + [255]
            m = lay[..., 3] > 0
            lay[ring_out_(m) & (yy > np.minimum(ay, by))] = list(ink) + [255]
            a_ = lay[..., 3] > 0
            img[a_] = lay[a_]
        # 绳：每列一格，深浅相间像拧的
        for x in range(x0, x0 + span + 1):
            y = int(round(rope_y(x)))
            img[y, x] = list(rope if x % 3 else rope_d) + [255]
            img[y + 1, x] = list(ink) + [255] if img[y + 1, x, 3] == 0 else img[y + 1, x]
        frames.append(img)
    return frames, (x0, y0)


def pole_image():
    """挂彩旗的细木杆：5 宽、露出地面 POLE_H，顶上一圈草绳；和栅栏同一套木头色。锚点 = 杆脚。"""
    H, W = POLE_H + 8, 13
    rng = np.random.default_rng(9)
    img = np.zeros((H, W, 4), np.uint8)
    x, y = W // 2, H - 2
    top = y - POLE_H
    shade = ['l', 'h', 'm2', 'm', 'd1']
    for i, k in enumerate(shade):
        img[top:y + 1, x - 2 + i] = list(_c(k)) + [255]
    for _ in range(6):
        i = int(rng.integers(1, 4))
        yy_ = int(rng.integers(top + 3, y - 3))
        img[yy_:yy_ + 3, x - 2 + i, :3] = _c('d1')
    img[top - 1, x - 1:x + 2] = list(_c('cut')) + [255]
    img[top, x - 2:x + 3] = list(_c('cut2')) + [255]
    img = _outlined(img)
    for r in range(3):                                                 # 顶上一圈绳（彩旗挂这儿）
        for i in range(-1, 4):
            img[top + 3 + r, x - 2 + i] = list(_c('rope_d' if (i + r) % 3 == 0 else 'rope')) + [255]
    return img, (x, y), (x, top + 4)


def build_bunting(manifest=False):
    import px_export_showroom as EX
    ents = []
    pole, foot, attach = pole_image()
    Image.fromarray(pole).save(ART / 'bunting_pole.png')
    ents.append({'id': 'village_px_bunting_pole', 'type': 'image', 'path': 'art/village/px/bunting_pole.png',
                 'width': pole.shape[1], 'height': pole.shape[0], 'displayHeight': pole.shape[0] * 2,
                 'origin': [foot[0] / pole.shape[1], (foot[1] + 1) / pole.shape[0]], 'pixelArt': True, 'status': 'sample',
                 'attach': [attach[0], attach[1]], 'ground': [foot[0] + 0.5, foot[1] - 0.5, 4, 2],
                 'note': f'挂彩旗的细木杆（代码画的，和栅栏同一套木头色、墨线、草绳），露出地面 {POLE_H}。锚点 = 杆脚；'
                         'attach = 彩旗挂的那一点（相对本图左上）。北门口可以在两根门柱后面各立一根，挂 village_px_bunting_gate。'})
    out = {}
    for key, span in (('gate', 76), ('mid', 120), ('long', 168)):
        fr, (ax, ay) = bunting_frames(span, seed={'gate': 3, 'mid': 5, 'long': 7}[key])
        Hh, Ww = fr[0].shape[:2]
        Image.fromarray(np.concatenate(fr, axis=1)).save(ART / f'bunting_{key}.png')
        out[key] = fr
        ents.append({'id': f'village_px_bunting_{key}', 'type': 'spritesheet', 'path': f'art/village/px/bunting_{key}.png',
                     'frameWidth': Ww, 'frameHeight': Hh, 'frames': len(fr), 'displayHeight': Hh * 2,
                     'origin': [ax / Ww, ay / Hh], 'pixelArt': True, 'status': 'sample', 'loop': True, 'frameRate': 8, 'span': span,
                     'note': f'彩旗串（两头挂点相距 {span} 美术像素，同一高度），{len(fr)} 帧循环：每一帧重新画绳子的弧和每面三角旗（旗尖左右摆、'
                             '风大时往上翘，相邻几面错开像一阵阵风），不是整串平移。红 / 米白 / 天蓝 / 金黄 / 草绿 / 淡紫轮着来，带墨线。'
                             f'锚点 = 左挂点，右挂点在左挂点往右 {span}。两头挂在 village_px_bunting_pole 的 attach 上；深度跟着两根杆里靠前那根。'})
    if manifest:
        EX.upsert(ents)
    print('彩旗', [e['id'] for e in ents])
    return out


# ───────────────────────── 小溪：静态一层（溪床、深浅水色、湿泥岸、岸边和水里的石头）+ 流动一层（逐帧：水面的亮纹、闪点、石头边的白沫顺着水流往下走） ─────────────────────────
# 路线（相对练武场圆心，美术像素）：从东北角外面下来，贴着橡树后面往南，在东南角外面拐向西南出画——照定稿概念图「右边一条小溪、右下一座木桥」
STREAM_PATH = [(737, -880), (714, -670), (720, -460), (722, -250), (746, -40), (771, 170), (753, 380), (736, 590), (724, 800), (706, 1010), (728, 1220)]   # 2026-11-25 练武场放大到半径 550：整条挪到东边，水边离栅栏外沿约 130；北从远景树排后面下来，南出草地下沿
STREAM = dict(hw=30, bank=3, rim=4, period=64, frames=6, pad=30)
WATER = dict(deep='#3f82a0', mid='#4f9cbb', base='#62b2cf', light='#86c9de', shallow='#a6d6de', bed='#b9b48a',
             hi='#c4e8ee', spark='#f4f8ee', ripple='#356b80', mud='#584732', mud_d='#403c37', foam='#e6f2ee')
BRIDGE_Y = 450            # 木桥放在溪流经过 y = 450 那里（东南）


def _catmull(pts, step=0.5):
    P_ = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(P_) - 2):
        p0, p1, p2, p3 = (np.array(P_[j], float) for j in (i - 1, i, i + 1, i + 2))
        L = np.linalg.norm(p2 - p1)
        for t in np.linspace(0, 1, max(2, int(L / step)), endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(np.array(pts[-1], float))
    return np.array(out)


def _periodic_noise(s, t, P, cell_s, cell_t, rng):
    """沿流向 s 有周期 P 的值噪声（双线性），t 方向不周期。用来做逐帧往下游走的亮纹：第 k 帧取 s - kP/N，首尾接得上。"""
    ns = int(P // cell_s)
    nt = 64
    g = rng.random((ns, nt))
    u = (s / cell_s) % ns
    v = (t / cell_t) % nt
    i0, j0 = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - i0, v - j0
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    i1, j1 = (i0 + 1) % ns, (j0 + 1) % nt
    a, b, c, d = g[i0, j0], g[i1, j0], g[i0, j1], g[i1, j1]
    return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv


def stream_fields():
    c = STREAM
    path = _catmull(STREAM_PATH)
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    S = np.concatenate([[0], np.cumsum(seg)])
    x0 = int(np.floor(path[:, 0].min())) - c['pad']
    y0 = int(np.floor(path[:, 1].min())) - c['pad']
    W = int(np.ceil(path[:, 0].max())) + c['pad'] - x0
    H = int(np.ceil(path[:, 1].max())) + c['pad'] - y0
    D = np.full((H, W), 1e9)
    SS = np.zeros((H, W))
    SG = np.zeros((H, W))
    R = c['hw'] + c['pad']
    for k in range(0, len(path) - 1, 3):
        px, py = path[k] - (x0, y0)
        tx, ty = path[min(k + 3, len(path) - 1)] - path[k]
        tl = np.hypot(tx, ty) + 1e-9
        tx, ty = tx / tl, ty / tl
        xa, xb = max(0, int(px - R)), min(W, int(px + R) + 1)
        ya, yb = max(0, int(py - R)), min(H, int(py + R) + 1)
        yy, xx = np.mgrid[ya:yb, xa:xb].astype(float)
        d = np.hypot(xx - px, yy - py)
        sub = D[ya:yb, xa:xb]
        better = d < sub
        sub[better] = d[better]
        SS[ya:yb, xa:xb][better] = S[k] + ((xx - px) * tx + (yy - py) * ty)[better]
        SG[ya:yb, xa:xb][better] = np.sign((xx - px) * (-ty) + (yy - py) * tx)[better]
    return path, S, (x0, y0, W, H), D, SS, SG


def build_stream(rocks, manifest=False, seed=4):
    """rocks: {名字: RGBA 数组}，岸边和水里的石头（PixelLab 转的那几块）。"""
    import px_export_showroom as EX
    rng = np.random.default_rng(seed)
    c = STREAM
    path, S, (x0, y0, W, H), D, SS, SG = stream_fields()
    L = S[-1]
    col = {k: np.array(PAL.rgb(v), np.uint8) for k, v in WATER.items()}
    # 宽度沿流向慢慢变（20–26），边上抖 ±1.5
    yy, xx = np.mgrid[:H, :W].astype(float)
    hw = c['hw'] + 3 * np.sin(SS / 95) + 1.5 * np.sin(SS / 37 + 1)
    edge_n = value_noise(H, W, 6, rng) * 3 - 1.5
    water = D < hw + edge_n
    bank = (D < hw + c['bank'] + edge_n) & ~water
    rim = (D < hw + c['bank'] + c['rim'] + edge_n) & ~water & ~bank
    u = np.clip(D / np.maximum(hw, 1), 0, 1)
    static = np.zeros((H, W, 4), np.uint8)
    # 水色：中间深、往两边浅，岸边一窄条看得见的沙石底；再叠一层低频斑让深浅不是死的同心带
    vn = value_noise(H, W, 18, rng) * 0.18
    uu = u + vn - 0.09
    for lo, hi, k in ((-1, 0.38, 'deep'), (0.38, 0.62, 'mid'), (0.62, 0.8, 'base'), (0.8, 0.9, 'light'), (0.9, 9, 'shallow')):
        m = water & (uu >= lo) & (uu < hi)
        static[m] = list(col[k]) + [255]
    bedm = water & (u > 0.86) & (value_noise(H, W, 4, rng) > 0.62)
    static[bedm] = list(col['bed']) + [255]
    static[bank] = list(col['mud']) + [255]
    static[bank & (value_noise(H, W, 3, rng) > 0.6)] = list(col['mud_d']) + [255]
    static[rim] = [0, 0, 0, 52]                                          # 岸上一圈草被水汽压暗（半透明，叠在草地上）
    # 岸上的草叶往水里伸（2–5 格），盖住一部分湿泥岸
    spc = {k: np.array(PAL.rgb(v), np.uint8) for k, v in SPROUT.items()}
    ey, ex = np.where(bank & ~_dilate8(water))
    pick = rng.random(len(ey)) < 0.22
    for y, x in zip(ey[pick], ex[pick]):
        k = min(len(path) - 1, int(np.searchsorted(S, SS[y, x])))
        q_ = path[k] - (x0, y0)
        dy, dx = q_[1] - y, q_[0] - x
        n_ = np.hypot(dy, dx) + 1e-6
        Lb = int(rng.integers(2, 6))
        for t in range(0, Lb + 1):
            Y, X = int(round(y + dy / n_ * t - (t > 1))), int(round(x + dx / n_ * t))
            if 0 <= Y < H and 0 <= X < W:
                static[Y, X] = list(spc['tip'] if t == Lb else (spc['lit'] if t >= Lb - 1 else spc['green'])) + [255]
    # 石头：岸边一串（压在泥岸上、一半探进水里），水里几块（露出水面）
    placed = []
    rk = list(rocks.items())
    def stamp(img, a, cx, cy):
        h, w = a.shape[:2]
        X, Y = int(round(cx - w / 2)), int(round(cy - h + 3))
        if X < 0 or Y < 0 or X + w > W or Y + h > H:
            return None
        m = a[..., 3] > 0
        img[Y:Y + h, X:X + w][m] = a[m]
        return (X, Y, w, h, m)
    s_bridge = S[int(np.argmin(np.abs(path[:, 1] - BRIDGE_Y)))]
    s_ = 30.0
    while s_ < L - 30:
        k = int(np.searchsorted(S, s_))
        p = path[min(k, len(path) - 1)] - (x0, y0)
        tg = path[min(k + 4, len(path) - 1)] - path[max(k - 4, 0)]
        tg /= np.linalg.norm(tg) + 1e-9
        nrm = np.array([-tg[1], tg[0]])
        side = rng.choice([-1, 1])
        for _ in range(6):                                               # 不连着用同一块石头
            name, a = rk[int(rng.choice(len(rk), p=[0.2, 0.3, 0.3, 0.2] if len(rk) == 4 else None))]
            if name != getattr(build_stream, '_last', None):
                break
        build_stream._last = name
        if abs(s_ - s_bridge) < 42:                                     # 桥脚两边不放
            s_ += 20
            continue
        hwl = c['hw'] + 3 * np.sin(s_ / 95)
        off = hwl + rng.uniform(-3, 3)
        cxy = p + nrm * side * off
        r = stamp(static, a, cxy[0], cxy[1] + a.shape[0] / 2 - 3)
        if r:
            placed.append(('bank', r))
        s_ += rng.uniform(22, 48)
    for f in (0.1, 0.22, 0.36, 0.5, 0.63, 0.78, 0.9):                  # 水里露头的石头（白沫绕着它；溪变长了多放几块）
        k = int(np.searchsorted(S, f * L))
        p = path[k] - (x0, y0) + rng.uniform(-6, 6, 2)
        name, a = rk[2 if len(rk) > 2 else 0]
        r = stamp(static, a, p[0], p[1] + a.shape[0] / 2 - 3)
        if r:
            placed.append(('water', r))
    stone = np.zeros((H, W), bool)
    for kind, (X, Y, w, h, m) in placed:
        stone[Y:Y + h, X:X + w] |= m
    open_water = water & ~stone
    # 流动层：每帧重新算——沿流向周期噪声取 s - kP/N，亮纹（拉长在流向上）、闪点、亮纹下面一格暗纹；石头边一圈白沫跟着闪
    N, P = c['frames'], c['period']
    t_ = SG * D
    frames = []
    near_stone = _dilate8(_dilate8(stone)) & ~stone & water
    for k in range(N):
        sh = SS - k * P / N
        n1 = _periodic_noise(sh, t_, P, 8, 3.0, np.random.default_rng(seed + 1))
        n2 = _periodic_noise(sh, t_, P, 4, 1.6, np.random.default_rng(seed + 2))
        q = 0.65 * n1 + 0.35 * n2
        fr = np.zeros((H, W, 4), np.uint8)
        calm = u < 0.92
        hi = open_water & calm & (q > 0.725)
        sp = open_water & calm & (((q > 0.80) & (n2 > 0.66)) | (_periodic_noise(sh, t_, P, 2, 2.0, np.random.default_rng(seed + 5)) > 0.93))
        # 横着水流的短暗纹（概念图里水面那种一道道的小波纹）
        cr = _periodic_noise(sh, t_, P, 2, 7.0, np.random.default_rng(seed + 4))
        dark_line = open_water & calm & (cr > 0.8) & (u < 0.8)
        fr[dark_line] = list(col['ripple']) + [255]
        fr[hi] = list(col['hi']) + [255]
        fr[sp] = list(col['spark']) + [255]
        dn = np.zeros_like(hi)
        dn[1:] = hi[:-1]
        rip = dn & open_water & ~hi & (q > 0.6)
        fr[rip] = list(col['ripple']) + [255]
        fo = near_stone & (_periodic_noise(sh, t_, P, 4, 1.0, np.random.default_rng(seed + 3)) > 0.45)
        fr[fo] = list(col['foam']) + [255]
        # 岸边水线：一条断断续续的浅色，跟着流动
        lip = water & (u > 0.9) & (n2 > 0.55) & ~stone
        fr[lip] = list(col['hi']) + [255]
        frames.append(fr)
    ART.mkdir(parents=True, exist_ok=True)
    Image.fromarray(static).save(ART / 'stream.png')
    Image.fromarray(np.concatenate(frames, axis=1)).save(ART / 'stream_flow.png')
    kb = int(np.argmin(np.abs(path[:, 1] - BRIDGE_Y)))
    bx, by = path[kb]
    tg = path[min(kb + 6, len(path) - 1)] - path[max(kb - 6, 0)]
    out = dict(origin=(x0, y0), size=(W, H), bridge=(round(float(bx), 1), round(float(by), 1)),
               bridge_dir=round(float(np.degrees(np.arctan2(tg[1], tg[0]))), 1))
    print('小溪', W, H, '左上（相对练武场圆心）', x0, y0, '石头', len(placed), '桥位', out['bridge'], '流向角', out['bridge_dir'])
    if manifest:
        ents = [
            {'id': 'village_px_stream', 'type': 'image', 'path': 'art/village/px/stream.png', 'width': W, 'height': H,
             'displayHeight': H * 2, 'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'layer': 'ground',
             'at': [x0, y0], 'course': [list(p) for p in STREAM_PATH], 'bridgeAt': list(out['bridge']),
             'note': '小溪静态层（照定稿概念图：右边一条小溪、右下一座木桥）：中间深、两边浅的溪水，岸边一窄条看得见的沙石底，湿泥岸，'
                     '岸上一圈半透明压暗（叠在草地上），岸边一串石头、水里 4 块露头的石头（PixelLab 转的石头盖上去的）。'
                     'at = 本图左上角相对练武场圆心的位置（美术像素），锚点 = 左上角；贴地，画在草地上、所有物件下面。'
                     'course = 溪流中线经过的点（同一坐标）；bridgeAt = 木桥的锚点（village_px_bridge 底边中点放这儿，桥横着跨过去）。'
                     '路线在练武场东边栅栏外（水边离栅栏外沿约 130），从北边远景树排后面下来、往南出草地下沿；两头的圆头都在画面外。骑士碰不到。'},
            {'id': 'village_px_stream_flow', 'type': 'spritesheet', 'path': 'art/village/px/stream_flow.png', 'frameWidth': W, 'frameHeight': H,
             'frames': N, 'displayHeight': H * 2, 'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'loop': True, 'frameRate': 8,
             'layer': 'ground', 'at': [x0, y0],
             'note': f'小溪流动层，{N} 帧循环，和静态层一样大、叠在它正上面（同一个 at）：水面的亮纹（顺着流向拉长）、白闪点、亮纹下一格暗纹、'
                     '岸边断续的水线、石头边一圈白沫。每一帧按「沿流向的位置 − 帧号 × 周期 / 帧数」重新算一遍，所以纹路是顺着弯弯的溪道往下游走，'
                     '不是整张图平移；最后一帧接回第一帧。'},
        ]
        EX.upsert(ents)
    return static, frames, out


# ───────────────────────── 第三批登记：小物件、花丛、石头、木桥、彩旗、小溪 ─────────────────────────
PICK.update({n: f'{n}_s400_31.png' for n in ('bench', 'barrel', 'haybale', 'firewood', 'target', 'rock_big', 'rock_flat', 'rock_pebbles',
                                             'rock_jag', 'flower_rose', 'flower_lupin', 'flower_daisy', 'flower_buttercup')})
PICK.update({n: (f'{n}_s400_31.png', f'{n}_m_s400_31.png') for n in ('well', 'swordrack', 'bridge')})   # 有透空处的：颜色用白底版、透空位置取洋红底版
PROPS = {  # 名字: (编号, 着地那块的半高上限, 说明)
    'well': ('village_px_well', 12, '石井：灰石砌的圆井台（石缝里有青苔）、两根木柱撑一个小草顶、摇把、绳子吊着木桶，井里看得见暗水'),
    'bench': ('village_px_bench', 6, '长凳：厚木板、两条粗腿'),
    'barrel': ('village_px_barrel', 5, '水桶：铁箍木桶，敞口、装满清水'),
    'haybale': ('village_px_haybale', 7, '干草垛：方草捆，两道草绳'),
    'firewood': ('village_px_firewood', 8, '木柴堆：木架里码着劈好的柴（圆截面朝外），旁边一个木墩、斧头砍在上面'),
    'target': ('village_px_target', 6, '草靶：圆草靶画红白黄环、插两支箭，架在木三脚架上'),
    'swordrack': ('village_px_swordrack', 7, '木剑架：三把练习木剑竖插在架上，一面圆木盾靠着'),
    'rock_big': ('village_px_rock_big', 7, '大圆石，顶上一块青苔'),
    'rock_flat': ('village_px_rock_flat', 5, '扁平石'),
    'rock_pebbles': ('village_px_rock_pebbles', 4, '三颗小卵石'),
    'rock_jag': ('village_px_rock_jag', 4, '小尖石'),
    'flower_rose': ('village_px_flowers_rose', 5, '花丛：粉色野蔷薇'),
    'flower_lupin': ('village_px_flowers_lupin', 5, '花丛：紫色羽扇豆（一支支竖的花穗）'),
    'flower_daisy': ('village_px_flowers_daisy', 5, '花丛：白色雏菊（黄心）'),
    'flower_buttercup': ('village_px_flowers_buttercup', 5, '花丛：黄色毛茛'),
    'bridge': ('village_px_bridge', 10, '木桥：微拱的木板桥面、两边粗木桩之间挂草绳栏杆、两头石头桥墩；桥底是空的（下面露出溪水）'),
}


def build_props(manifest=False):
    import px_export_showroom as EX
    ents, got = [], {}
    for n, (iid, rymax, zh) in PROPS.items():
        a, p = finish(n)
        fn = iid.replace('village_px_', '') + '.png'
        if p.name != fn:
            Image.fromarray(a).save(ART / fn)
            p.unlink(missing_ok=True)
        got[n] = a
        H, W = a.shape[:2]
        ents.append({'id': iid, 'type': 'image', 'path': f'art/village/px/{fn}', 'width': W, 'height': H, 'displayHeight': H * 2,
                     'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample', 'ground': ground_of(a, depth=0.3, ry_max=rymax),
                     'note': zh + '。Codex 照定稿出参考 → PixelLab image-to-pixelart 转原生像素 → 抠底、补墨线。锚点 = 底边中点；ground = 着地那块。'})
    rocks = {k: got[k] for k in ('rock_big', 'rock_flat', 'rock_pebbles', 'rock_jag')}
    static, frames, info = build_stream(rocks, manifest=manifest)
    got['stream'] = (static, frames, info)
    got['bunting'] = build_bunting(manifest=manifest)
    if manifest:
        EX.upsert(ents)
    print('登记', [e['id'] for e in ents])
    return got


# ───────────────────────── 北边土路：接着练武场北口往北，弯弯绕绕穿过村子（照定稿概念图那条往远处去的土路） ─────────────────────────
# 中线（相对接口中点，美术像素，y 往上为负）：先直着出来，往右拐过风车和农舍之间，再往左摆、再往右，越走越窄
ROAD_COURSE = [(0, 8), (0, -40), (6, -110), (34, -190), (52, -260), (36, -330), (8, -390), (-4, -450)]
ROAD_HW = (30.0, 23.0)      # 半宽：接口处（和练武场北口最上面一行对上）→ 最远处
ROAD_OVERLAP = 8            # 往下多画 8 行压在练武场的路上，这几行逐像素抖成透明，接缝看不出来


def road_image(seed=17):
    rng = np.random.default_rng(seed)
    path = _catmull(ROAD_COURSE, step=0.5)
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    S = np.concatenate([[0], np.cumsum(seg)])
    Ltot = S[-1]
    pad = 12
    x0 = int(np.floor(path[:, 0].min() - ROAD_HW[0] - pad))
    x1 = int(np.ceil(path[:, 0].max() + ROAD_HW[0] + pad))
    y0 = int(np.floor(path[:, 1].min() - pad))
    y1 = ROAD_OVERLAP
    W, H = x1 - x0, y1 - y0
    D = np.full((H, W), 1e9)
    SS = np.zeros((H, W))
    SG = np.zeros((H, W))
    R = ROAD_HW[0] + pad
    for k in range(0, len(path), 2):
        px, py = path[k] - (x0, y0)
        kk = min(k + 2, len(path) - 1)
        tx, ty = path[kk] - path[max(0, kk - 2)]
        tl = np.hypot(tx, ty) + 1e-9
        tx, ty = tx / tl, ty / tl
        xa, xb = max(0, int(px - R)), min(W, int(px + R) + 1)
        ya, yb = max(0, int(py - R)), min(H, int(py + R) + 1)
        yy, xx = np.mgrid[ya:yb, xa:xb].astype(float)
        d = np.hypot(xx - px, yy - py)
        sub = D[ya:yb, xa:xb]
        better = d < sub
        sub[better] = d[better]
        SS[ya:yb, xa:xb][better] = S[k]
        SG[ya:yb, xa:xb][better] = np.sign((xx - px) * (-ty) + (yy - py) * tx)[better]
    yy, xx = np.mgrid[:H, :W].astype(float)
    f = np.clip(SS / Ltot, 0, 1)
    hw = ROAD_HW[0] + (ROAD_HW[1] - ROAD_HW[0]) * f
    # 接口那一段的边用练武场北路同一个抖动公式（练武场图里 yy = 0 那一行接着往上），宽度对得上
    yard_y = yy - (H - ROAD_OVERLAP)                                   # 接口那行 = 0，往上为负
    wob_yard = 2.0 * np.sin(yard_y / 9.0 + 1.3) + 1.2 * np.sin(yard_y / 4.0)
    wob_far = value_noise(H, W, 9, rng) * 4 - 2
    blend = np.clip(-yard_y / 40.0, 0, 1)
    hw = hw + (1 - blend) * (wob_yard - 2.0 * np.sin(1.3)) + blend * wob_far
    road = D < hw
    # ① 土色：和练武场同一套 8 种铺底 + 2 种细节色
    F = 0.38 * value_noise(H, W, 40, rng) + 0.32 * value_noise(H, W, 14, rng) + 0.18 * value_noise(H, W, 6, rng)
    F += rng.uniform(-0.07, 0.07, (H, W))
    u = D / np.maximum(hw, 1)
    F += 0.06 * np.clip(1 - u * 1.6, 0, 1)                             # 路中间被走得亮一点
    F -= 0.08 * np.clip(u - 0.75, 0, 1) * 4                            # 路边暗一点
    cuts = np.quantile(F[road], np.cumsum(YARD_SHARE[::-1])[:-1])
    idx = np.digitize(F, cuts) + 2
    shades = np.array([PAL.rgb(c) for c in YARD_DETAIL[::-1] + YARD_SHADES[::-1]], np.uint8)
    out = np.zeros((H, W, 4), np.uint8)
    out[road, :3] = shades[idx[road]]
    out[road, 3] = 255

    def darker(y, x, k=1):
        out[y, x, :3] = shades[max(2, int(idx[y, x]) - k)]
    # ② 两道车辙：顺着路、离中线 ±8，断断续续压暗一档；车辙中间一溜稀疏草芽
    for side in (-1, 1):
        for k in range(0, len(path), 2):
            p = path[k] - (x0, y0)
            kk = min(k + 2, len(path) - 1)
            tg = path[kk] - path[max(0, kk - 2)]
            tg /= np.linalg.norm(tg) + 1e-9
            n_ = np.array([-tg[1], tg[0]])
            q = p + n_ * side * (8 - 2 * S[k] / Ltot)
            X, Y = int(round(q[0])), int(round(q[1]))
            if 0 <= X < W - 1 and 0 <= Y < H and road[Y, X] and rng.random() < 0.85:
                darker(Y, X, 2)
                if rng.random() < 0.4:
                    darker(Y, X + 1, 1)
    # ③ 土块（偏暗处扎堆）、石子
    for _ in range(int(road.sum() / 7)):
        y, x = int(rng.integers(2, H - 3)), int(rng.integers(2, W - 8))
        if not road[y, x]:
            continue
        p_ = 0.55 if idx[y, x] <= 3 else (0.2 if idx[y, x] <= 5 else 0.05)
        if rng.random() > p_:
            continue
        Lc = int(rng.integers(1, 6))
        for j in range(Lc):
            if road[y, x + j]:
                out[y, x + j, :3] = shades[0] if (0 < j < Lc - 1 or Lc <= 2) and rng.random() < 0.85 else shades[1]
                if road[y - 1, x + j] and j < Lc - 1 and rng.random() < 0.6:
                    out[y - 1, x + j, :3] = shades[min(9, int(idx[y - 1, x + j]) + 2)]
    pk = {k: np.array(PAL.rgb(v), np.uint8) for k, v in PEBBLE.items()}
    for _ in range(int(road.sum() / 1300)):
        y, x = int(rng.integers(3, H - 5)), int(rng.integers(3, W - 5))
        if not road[y:y + 4, x:x + 5].all():
            continue
        w, h = [(1, 1), (2, 1), (2, 1), (2, 2), (3, 2)][int(rng.integers(0, 5))]
        for j in range(h):
            for i in range(w):
                out[y + j, x + i, :3] = pk['lit'] if j == 0 and i < w - (w > 1) else pk['mid']
        out[y + h, x:x + w, :3] = pk['dark']
        out[y + h, x + w, :3] = pk['ink']
        out[y:y + h, x + w, :3] = pk['dark'] if h > 1 else pk['ink']
    sp = {k: np.array(PAL.rgb(v), np.uint8) for k, v in SPROUT.items()}
    for k in range(0, len(path), 9):                                   # 车辙中间那溜草
        if rng.random() < 0.55:
            continue
        p = path[k] - (x0, y0) + rng.uniform(-2, 2, 2)
        X, Y = int(round(p[0])), int(round(p[1]))
        if not (3 <= X < W - 4 and 6 <= Y < H - 2) or not road[Y - 5:Y + 2, X - 2:X + 4].all():
            continue
        for i in range(-1, 3):
            out[Y, X + i, :3] = sp['dark'] if rng.random() < 0.7 else sp['mid']
        for _b in range(int(rng.integers(1, 4))):
            bx = X + int(rng.integers(-1, 3))
            for t in range(1, int(rng.integers(2, 5))):
                out[Y - t, bx, :3] = sp['lit'] if t > 1 else sp['green']
            out[Y - t - 1, bx, :3] = sp['tip']
    # ④ 边：贴着草的一格压暗；往外 3 格逐像素抖进草地（越往外越稀），草叶从两边伸进路里
    edge = road & ~(_dilate8(~road) == False)
    edge = road & _dilate8(~road)
    out[edge, :3] = shades[np.maximum(0, idx[edge] - 3)]
    fringe = (~road) & (D < hw + 3)
    keep = rng.random((H, W)) < np.clip(1 - (D - hw) / 3.2, 0, 1) * 0.55
    fm = fringe & keep
    out[fm, :3] = shades[np.clip(idx[fm] - 3, 0, 9)]
    out[fm, 3] = 255
    gs = np.array([PAL.rgb(c) for c in GRASS_SHADES], np.uint8)
    ey, ex = np.where(edge)
    pick = rng.random(len(ey)) < 0.2
    for y, x in zip(ey[pick], ex[pick]):
        k = min(len(path) - 1, int(np.searchsorted(S, SS[y, x])))
        q = path[k] - (x0, y0)
        dy, dx = q[1] - y, q[0] - x
        n_ = np.hypot(dy, dx) + 1e-6
        Lb = int(rng.integers(2, 5))
        for t in range(0, Lb + 1):
            Y, X = int(round(y + dy / n_ * t)), int(round(x + dx / n_ * t))
            if 0 <= Y < H and 0 <= X < W:
                out[Y, X, :3] = gs[7 if t == Lb else (6 if t >= Lb - 1 else 4)]
                out[Y, X, 3] = 255
    # ⑤ 和练武场接口：最下面 ROAD_OVERLAP 行压在练武场的路上，越往下越稀（逐像素抖成透明）
    for r in range(ROAD_OVERLAP + 4):
        y = H - 1 - r
        p_keep = r / (ROAD_OVERLAP + 4)
        drop = rng.random(W) > p_keep
        out[y, drop, 3] = 0
    ax, ay = -x0, -y0                                                   # 接口中点在本图里的位置
    return out, (ax, ay), (W, H)


def build_road(manifest=False):
    import px_export_showroom as EX
    img, (ax, ay), (W, H) = road_image()
    ART.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(ART / 'road.png')
    off = -(YARD_D / 2 + ROAD_LEN)
    print('土路', W, H, '接口中点', ax, ay, '放在练武场圆心 + (0,', off, ')')
    if manifest:
        EX.upsert([{
            'id': 'village_px_road', 'type': 'image', 'path': 'art/village/px/road.png', 'width': W, 'height': H, 'displayHeight': H * 2,
            'origin': [round(ax / W, 5), round(ay / H, 5)], 'pixelArt': True, 'status': 'sample', 'layer': 'ground',
            'offsetFromYardCenter': [0, off], 'course': [list(p) for p in ROAD_COURSE],
            'note': f'北边土路：接着练武场北口往北约 450，先直着出来、往右拐过风车和农舍之间、再往左摆，越走越窄（半宽 {ROAD_HW[0]:g} → {ROAD_HW[1]:g}）。'
                    '土色和练武场第二版同一套（8 种铺底 + 深棕土块），两道车辙、车辙中间一溜稀疏草芽、几颗石子；路边一格压暗，往外 3 格逐像素抖进草地，草叶从两边伸进路里。'
                    f'锚点 = 和练武场北口的接口中点：放在练武场圆心 + (0, {off:g}) 美术像素（练武场图最上面一行的中点）。'
                    f'接口往下多画了 {ROAD_OVERLAP} 行压在练武场的路上，越往下越稀（逐像素抖成透明），接缝看不出来——所以图的底边比锚点低 {ROAD_OVERLAP}。'
                    '画在草地上面、练武场下面或上面都行（压的那几行本来就是同色的土）。course = 中线点（相对锚点，y 往上为负）。',
        }])
    return img, (ax, ay)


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
    elif a[0] == 'pixel':                                  # pixel 名字 [强度] [种子]：Codex 参考 → PixelLab 原生像素
        nm = a[1]
        st = int(a[2]) if len(a) > 2 else 400
        sd = int(a[3]) if len(a) > 3 else 31
        ky = 'magenta' if 'magenta' in a else 'white'
        PR.step(f'village_px_{nm}_{st}_{sd}_{ky}', 3, lambda s_: to_pixel(nm, st, sd, key=ky))
    elif a[0] == 'road':
        build_road(manifest='--manifest' in a)
    elif a[0] == 'props':
        build_props(manifest='--manifest' in a)
    elif a[0] == 'bunting':
        build_bunting(manifest='--manifest' in a)
    elif a[0] == 'objects':
        build_objects(manifest='--manifest' in a)
    elif a[0] == 'fence':
        build_fence(manifest='--manifest' in a)
    elif a[0] == 'ground':
        build_ground(manifest='--manifest' in a)
    else:
        raise SystemExit(__doc__)
