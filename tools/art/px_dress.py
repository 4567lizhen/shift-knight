"""把一关的成套小摆件（px_kit.py 挑出来的）按规则摆进整张地面（2026-11-29 Jacky：小摆件库、接缝件都要做）。

    python tools/art/px_dress.py dungeon [种子=5]      # 摆好 → public/assets/art/tiles/px/floor_full.png，并出前后对比
    python tools/art/px_dress.py restore               # 换回没摆之前的地面
    python tools/art/px_dress.py stats                 # 只算不写：各区摆了多少件、一屏平均多少件

为什么烤进地面：这些件都是贴地的矮东西，本来就该画在所有站着的东西下面；烤进去不用改代码，刷新就能看到，
地面的光照、雾、血迹、倒影照旧盖在它们上面。高的东西（火盆这类）不在这里，要主线按前后排序摆。

规则（星之海的摆法：墙根和水边成堆，空地上一小撮一小撮，不是均匀撒）：
- 北墙脚：碎石堆贴着墙脚线往南堆，夹骨头、蘑菇、碎木（墙压在地面上面，所以整件都在墙脚线以南）
- 压顶石一圈（东西南三面）：圈里侧和压顶石上面散碎石、杂草、小碎件
- 毒液岸边：骨头、锈铁、蘑菇（不压到毒液上）
- 积水边：蘑菇、杂草、长苔的碎石（不压到水上）
- 空地：按「主题」成撮——塌方（碎石 + 小石子）、遗骸（头骨 + 骨头 + 镣铐 / 断剑）、朽木（木板 + 蘑菇）、杂草、废铁；另外零星撒小碎件
- 每件压暗到地面的亮度附近（骨头、蘑菇原图比地面亮近一倍），右下贴一格接地暗边；遗骸、朽木、废铁底下的地面染一块深色渍
只读本地文件，不联网，不花生成次数。
"""
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_kit as K  # noqa: E402

ROOT = K.ROOT
TILES = ROOT / 'public' / 'assets' / 'art' / 'tiles' / 'px'
SCENE = ROOT / 'raw' / 'art' / 'scene'
BASE = SCENE / 'floor_full_base.png'          # 摆之前的地面：第一次跑时从当时的 floor_full.png 存一份，以后每次都从它开始摆
REVIEW = ROOT / 'review' / '美术样张' / '场景套件'

SIZE, C = 2880, 1440
R_IN, R_FOOT, R_RIM = 1400, 1403, 1431        # 能走的半径、墙脚 / 压顶石里沿、压顶石外沿
SPAN = math.radians(55)                       # 北墙盖住正北两边各 55°
SCREEN = 640 * 360                            # 一屏多少美术像素

# 压暗到多少（乘在颜色上；描边不动）
TONE = {'rubble_low': 0.84, 'rubble_heap': 0.84, 'rubble_moss': 0.86, 'bone': 0.6, 'bit_bone': 0.62, 'scrap': 0.92, 'fungus': 0.7, 'weed': 0.9,
        'bit_stone': 0.84, 'bit_wood': 0.9, 'bit_misc': 0.8}
# 地面染渍：乘在地面原来的颜色上（石缝和纹理都还在），a = 最浓处染几成
STAIN = {'blood': ((0.56, 0.40, 0.38), 0.75), 'damp': ((0.66, 0.70, 0.66), 0.7), 'rust': ((0.86, 0.60, 0.44), 0.6), 'soot': ((0.52, 0.52, 0.55), 0.7)}

# 空地上的一撮：主题 → (权重, [(类, 最少, 最多)], 底下的渍)
THEMES = {
    'collapse': (3.0, [('rubble_low', 1, 1), ('rubble_heap', 0, 1), ('bit_stone', 3, 6)], None),
    'remains': (2.0, [('bone', 2, 4), ('bit_bone', 2, 4), ('scrap', 0, 1)], 'blood'),
    'rot': (1.6, [('wood', 1, 2), ('fungus', 1, 2), ('bit_wood', 1, 3)], 'damp'),
    'growth': (2.0, [('fungus', 1, 3), ('weed', 0, 2), ('bit_stone', 0, 2)], 'damp'),
    'junk': (1.2, [('iron', 1, 2), ('bit_misc', 1, 3), ('bit_stone', 0, 2)], 'rust'),
}
DENSITY = dict(cluster_gap=205, cluster_r=25, lone_gap=96, wall_step=13, rim_step=17, shore_gap=44, water_gap=40)


def load_pieces(kit):
    ps, _ = K.pieces(kit)
    by = defaultdict(list)
    for pid, cat, b in ps:
        t = b.astype(np.float32)
        ink = b[..., :3].sum(-1) == 0
        t[..., :3] *= TONE[cat]
        t[ink, :3] = 0
        p = dict(id=pid, cat=cat, img=np.clip(t, 0, 255).astype(np.uint8), w=b.shape[1], h=b.shape[0])
        by[cat].append(p)
        # 废铁再分木头（木板）和铁（镣铐、断剑、盾、铁板、链子）；头骨单独一类，少放
        if cat == 'scrap':
            m = b[..., 3] > 0
            r, g, bl = [b[..., i][m].astype(int).mean() for i in range(3)]
            by['wood' if r - bl > 38 else 'iron'].append(p)
        if cat == 'bone':
            by['skull' if p['w'] <= 20 and p['h'] <= 20 and (b[..., 3] > 0).mean() > 0.6 else 'longbone'].append(p)
    return by


class Board:
    """地面 + 已经摆了哪些件。"""

    def __init__(self, floor, acid, water, rnd):
        self.f = floor.astype(np.float32)
        self.acid = acid
        self.water = water
        self.rnd = rnd
        self.placed = []          # (件, x, y, 翻转, 区)
        self.occ = np.zeros((SIZE, SIZE), bool)
        self.stains = []

    def free(self, p, x, y, pad=1, allow_overlap=0.0):
        x0, y0 = int(x - p['w'] // 2), int(y - p['h'])
        if x0 < 2 or y0 < 2 or x0 + p['w'] > SIZE - 2 or y0 + p['h'] > SIZE - 2:
            return False
        sl = np.s_[y0 - pad:y0 + p['h'] + pad, x0 - pad:x0 + p['w'] + pad]
        if self.acid[sl].any() or self.water[sl].any():
            return False
        return self.occ[sl].mean() <= allow_overlap

    def put(self, p, x, y, zone, allow_overlap=0.0):
        if p is None:
            return False
        x, y = int(round(x)), int(round(y))
        if not self.free(p, x, y, allow_overlap=allow_overlap):
            return False
        flip = self.rnd.random() < 0.5
        x0, y0 = x - p['w'] // 2, y - p['h']
        self.occ[y0:y0 + p['h'], x0:x0 + p['w']] |= (p['img'][..., 3] > 0)[:, ::-1] if flip else (p['img'][..., 3] > 0)
        self.placed.append((p, x, y, flip, zone))
        return True

    def stain(self, kind, x, y, r):
        self.stains.append((kind, int(x), int(y), int(r)))

    def bake(self):
        f = self.f
        nrng = np.random.default_rng(self.rnd.randrange(1 << 30))
        # 1 染渍：不规则的一块（粗噪声 + 离中心远近），边上按 4×4 抖点过渡
        bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16
        for kind, x, y, r in self.stains:
            tint, amt = STAIN[kind]
            x0, y0, x1, y1 = max(0, x - r), max(0, y - r), min(SIZE, x + r), min(SIZE, y + r)
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            n = cv2.resize(nrng.random((max(2, (y1 - y0) // 7 + 2), max(2, (x1 - x0) // 7 + 2)), dtype=np.float32), (x1 - x0, y1 - y0), interpolation=cv2.INTER_CUBIC)
            d = np.hypot((xx - x) / r, (yy - y) / (r * 0.72))
            v = 1.25 - d * 1.35 + (n - 0.5) * 0.5
            a = (np.clip(v, 0, 1) > bayer[(yy.astype(int) % 4), (xx.astype(int) % 4)] * 0.3 + 0.3).astype(np.float32) * amt
            a[self.acid[y0:y1, x0:x1] | self.water[y0:y1, x0:x1]] = 0
            a[np.hypot(xx - C, yy - C) > R_FOOT] = 0
            f[y0:y1, x0:x1] *= (1 - a[..., None]) + a[..., None] * np.array(tint, np.float32)
        # 2 摆件：按底边从上到下画（靠下的压着靠上的），先在右下贴一格暗边
        for p, x, y, flip, zone in sorted(self.placed, key=lambda t: (t[2], t[1])):
            img = p['img'][:, ::-1] if flip else p['img']
            x0, y0 = x - p['w'] // 2, y - p['h']
            m = img[..., 3] > 0
            sh = np.zeros((p['h'] + 2, p['w'] + 2), bool)
            sh[2:, 2:] |= m
            sh[2:, 1:-1] |= m
            sh[1:-1, 1:-1] &= ~m
            sh[0, :] = False
            reg = f[y0 - 1:y0 + p['h'] + 1, x0 - 1:x0 + p['w'] + 1]
            reg[sh] *= 0.66
            reg = f[y0:y0 + p['h'], x0:x0 + p['w']]
            reg[m] = img[..., :3][m]
        return np.clip(f, 0, 255).astype(np.uint8)


def poisson(rnd, gap, ok, tries=60000):
    """圆盘里撒点，两点至少隔 gap；ok(x, y) 说这一点能不能要。"""
    cell = gap / math.sqrt(2)
    grid = {}
    pts = []
    for _ in range(tries):
        a, rr = rnd.random() * math.tau, R_IN * math.sqrt(rnd.random())
        x, y = C + math.cos(a) * rr, C + math.sin(a) * rr
        if not ok(x, y):
            continue
        gx, gy = int(x / cell), int(y / cell)
        if any((x - q[0]) ** 2 + (y - q[1]) ** 2 < gap * gap for i in range(gx - 2, gx + 3) for j in range(gy - 2, gy + 3) for q in grid.get((i, j), ())):
            continue
        grid.setdefault((gx, gy), []).append((x, y))
        pts.append((x, y))
    return pts


def pick(rnd, by, cat):
    if cat == 'bone':                       # 头骨少一些：五件骨头里大约一件
        cat = 'skull' if rnd.random() < 0.2 and by['skull'] else 'longbone'
    pool = by.get(cat) or []
    return rnd.choice(pool) if pool else None


def wall_foot_y(x):
    """北墙脚在这一列的 y（墙脚是半径 R_FOOT 的圆弧）；不在北墙范围内返回 None。"""
    dx = x - C
    if abs(dx) > R_FOOT * math.sin(SPAN):
        return None
    return C - math.sqrt(R_FOOT * R_FOOT - dx * dx)


def dress_dungeon(seed=5, write=True):
    rnd = random.Random(int(seed))
    if not BASE.exists():
        Image.open(TILES / 'floor_full.png').save(BASE)
        print('存了一份摆之前的地面 →', BASE.relative_to(ROOT))
    base = Image.open(BASE)
    floor = np.asarray(base.convert('RGB')).copy()
    acid = np.asarray(Image.open(TILES / 'acid_full.png').convert('RGBA'))[..., 3] > 0
    water = np.asarray(Image.open(TILES / 'water_full.png').convert('RGBA'))[..., 3] > 0
    by = load_pieces('dungeon')
    B = Board(floor, acid, water, rnd)
    d_acid = cv2.distanceTransform((~acid).astype(np.uint8), cv2.DIST_L2, 5)
    d_water = cv2.distanceTransform((~water).astype(np.uint8), cv2.DIST_L2, 5)
    D = DENSITY

    def near(cx, cy, r):
        a, rr = rnd.random() * math.tau, r * math.sqrt(rnd.random())
        return cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.75

    # ── 固定的小灯（火盆、炉栅、火把、月光斑；蜡烛等遗骸摆好了再插）：这些是会动、会发光的，游戏里按素材摆，不烤进地面；
    #    这里只定位置、占住脚下那块不让别的件压上来、在地上烤一圈烟熏
    xm = R_FOOT * math.sin(SPAN)
    fixtures = []
    FOOT = {'brazier': (24, 12, 1.0), 'torch': (12, 8, 1.0), 'candles': (27, 12, 1.0), 'ember_grate': (24, 24, 0.5), 'ember_ring': (28, 28, 0.5), 'steam_vent': (28, 28, 0.5), 'drip': (24, 24, 0.5), 'moon': (56, 40, 0.5)}

    def fixture(kind, x, y, soot=True):
        x, y = int(round(x)), int(round(y))
        w, h, oy = FOOT[kind]
        x0, y0 = x - w // 2 - 2, int(y - h * oy) - 2
        sl = np.s_[y0:y0 + h + 4, x0:x0 + w + 4]
        if acid[sl].any() or water[sl].any() or B.occ[sl].any() or d_acid[y, x] < 26:
            return False
        if kind != 'moon':
            B.occ[sl] = True
        fixtures.append(dict(id=kind, dx=x - C, dy=y - C))
        if soot and kind not in ('moon', 'drip'):
            B.stain('soot', x, y - (0 if oy == 0.5 else 4), rnd.randint(20, 30))
        return True

    a = -math.pi / 2 + SPAN + math.radians(9)          # 火把：压顶石里侧一圈，隔十几度一支
    while a < -math.pi / 2 + math.tau - SPAN - math.radians(6):
        rr = rnd.uniform(1338, 1372)
        fixture('torch', C + math.cos(a) * rr, C + math.sin(a) * rr)
        a += math.radians(rnd.uniform(14, 21))
    x = C - xm + rnd.uniform(110, 170)                  # 北墙前面：隔两三百格一个火盆
    while x < C + xm - 100:
        fixture('brazier', x, wall_foot_y(x) + rnd.uniform(46, 70))
        x += rnd.uniform(230, 330)
    kinds, kw = ['ember_grate', 'ember_ring', 'brazier', 'moon', 'steam_vent', 'drip'], [0.2, 0.13, 0.22, 0.15, 0.15, 0.15]
    for fx, fy in poisson(rnd, 330, lambda x, y: 150 < math.hypot(x - C, y - C) < 1270 and (wall_foot_y(x) is None or y > wall_foot_y(x) + 130) and d_acid[int(y), int(x)] > 60 and d_water[int(y), int(x)] > 30, tries=30000):
        fixture(rnd.choices(kinds, kw)[0], fx, fy)

    # ── 北墙脚：沿墙脚线一段密一段疏；整件在墙脚线以南
    x = C - xm + 6
    run = 0
    while x < C + xm - 6:
        if run <= 0:                                    # 换一段：密的一段长 60–200，疏的一段长 30–110
            dense = rnd.random() < 0.62
            run = rnd.uniform(60, 200) if dense else rnd.uniform(30, 110)
        step = D['wall_step'] * (rnd.uniform(0.7, 1.5) if dense else rnd.uniform(2.2, 4.5))
        x += step
        run -= step
        fy = wall_foot_y(x)
        if fy is None:
            continue
        r = rnd.random()
        cat = 'rubble_heap' if r < (0.5 if dense else 0.2) else 'rubble_low' if r < 0.62 else 'rubble_moss' if r < 0.7 else 'bone' if r < 0.78 else 'fungus' if r < 0.88 else 'wood'
        p = pick(rnd, by, cat)
        if p is None:
            continue
        # 件的顶边贴着这件所占各列里最靠南的墙脚（整件都不被墙盖住）
        top = max(wall_foot_y(min(C + xm, max(C - xm, x + dxx))) or fy for dxx in (-p['w'] / 2, 0, p['w'] / 2)) + 1
        off = rnd.choice([0, 0, 1, 2, 3, 5, 8, 12]) if dense else rnd.randint(0, 16)
        if B.put(p, x, top + p['h'] + off, 'wall', allow_overlap=0.2):
            if dense and rnd.random() < 0.45:           # 前面再压一件矮的，堆成一堆
                q = pick(rnd, by, rnd.choice(['rubble_low', 'rubble_heap', 'bone', 'wood']))
                B.put(q, x + rnd.uniform(-14, 14), top + p['h'] + off + rnd.uniform(6, 13), 'wall', allow_overlap=0.45)
            for _ in range(rnd.randint(1, 3) if dense else rnd.randint(0, 1)):
                q = pick(rnd, by, rnd.choice(['bit_stone', 'bit_stone', 'bit_bone', 'bit_wood']))
                B.put(q, x + rnd.uniform(-16, 16), top + p['h'] + rnd.uniform(4, 22), 'wall')

    # ── 压顶石一圈（北墙以外的方向）：圈里侧一条，压顶石上面零星几件
    a = -math.pi / 2 + SPAN + 0.01
    end = -math.pi / 2 + math.tau - SPAN - 0.01
    run = 0
    while a < end:
        if run <= 0:
            dense = rnd.random() < 0.5
            run = rnd.uniform(70, 220) if dense else rnd.uniform(50, 160)
        step = D['rim_step'] * (rnd.uniform(0.7, 1.5) if dense else rnd.uniform(2.5, 5))
        a += step / R_FOOT
        run -= step
        r = rnd.random()
        cat = 'rubble_low' if r < 0.3 else 'rubble_heap' if r < (0.5 if dense else 0.36) else 'rubble_moss' if r < 0.58 else 'weed' if r < 0.68 else 'fungus' if r < 0.8 else 'bone' if r < 0.88 else 'bit_stone'
        p = pick(rnd, by, cat)
        if p is None:
            continue
        rr = R_FOOT - rnd.uniform(3, 20)
        px_, py_ = C + math.cos(a) * rr, C + math.sin(a) * rr
        if B.put(p, px_, py_ + p['h'] / 2, 'rim', allow_overlap=0.1):
            for _ in range(rnd.randint(0, 2)):
                q = pick(rnd, by, rnd.choice(['bit_stone', 'bit_stone', 'bit_misc', 'bit_wood']))
                rr2 = rr - rnd.uniform(6, 30)
                B.put(q, C + math.cos(a + rnd.uniform(-0.012, 0.012)) * rr2, C + math.sin(a + rnd.uniform(-0.012, 0.012)) * rr2, 'rim')
        if rnd.random() < 0.3:                          # 压顶石上面躺一小件
            q = pick(rnd, by, rnd.choice(['bit_stone', 'bit_stone', 'bit_bone', 'bit_misc']))
            rr2 = rnd.uniform(R_FOOT + 6, R_RIM - 4)
            B.put(q, C + math.cos(a) * rr2, C + math.sin(a) * rr2 + q['h'] / 2, 'rim')

    inside = lambda x, y: math.hypot(x - C, y - C) < R_IN - 36 and (wall_foot_y(x) is None or y > wall_foot_y(x) + 40)  # noqa: E731

    # ── 毒液岸边
    for x, y in poisson(rnd, D['shore_gap'], lambda x, y: inside(x, y) and 5 < d_acid[int(y), int(x)] < 30, tries=200000):
        r = rnd.random()
        cat = 'bone' if r < 0.3 else 'bit_bone' if r < 0.52 else 'fungus' if r < 0.72 else 'iron' if r < 0.8 else 'bit_stone'
        p = pick(rnd, by, cat)
        if p and B.put(p, x, y + p['h'] / 2, 'acid') and rnd.random() < 0.5:
            q = pick(rnd, by, rnd.choice(['bit_bone', 'bit_stone']))
            B.put(q, *near(x, y + 6, 14), 'acid')

    # ── 积水边
    for x, y in poisson(rnd, D['water_gap'], lambda x, y: inside(x, y) and 3 < d_water[int(y), int(x)] < 22 and d_acid[int(y), int(x)] > 30, tries=200000):
        r = rnd.random()
        cat = 'fungus' if r < 0.4 else 'weed' if r < 0.6 else 'rubble_moss' if r < 0.68 else 'bit_stone' if r < 0.9 else 'bit_wood'
        p = pick(rnd, by, cat)
        if p:
            B.put(p, x, y + p['h'] / 2, 'water')

    # ── 空地上一撮一撮
    names = list(THEMES)
    weights = [THEMES[n][0] for n in names]
    for cx, cy in poisson(rnd, D['cluster_gap'], lambda x, y: inside(x, y) and d_acid[int(y), int(x)] > 44):
        th = rnd.choices(names, weights)[0]
        _, recipe, stain = THEMES[th]
        n0 = len(B.placed)
        first = True
        for cat, lo, hi in recipe:
            for _ in range(rnd.randint(lo, hi)):
                p = pick(rnd, by, cat)
                if p is None:
                    continue
                for _try in range(6):
                    x, y = (cx, cy) if first else near(cx, cy, D['cluster_r'])
                    if B.put(p, x, y + p['h'] / 2, th, allow_overlap=0.0 if first else 0.15):
                        first = False
                        break
        if stain and len(B.placed) > n0:
            B.stain(stain, cx, cy, rnd.randint(22, 40))
        if th == 'remains' and len(B.placed) > n0 and rnd.random() < 0.6:       # 遗骸旁边点一撮蜡烛
            for _try in range(24):
                qx, qy = near(cx, cy, 44)
                if fixture('candles', qx, qy, soot=False):
                    break

    # ── 零星的小碎件
    for x, y in poisson(rnd, D['lone_gap'], lambda x, y: inside(x, y) and d_acid[int(y), int(x)] > 12):
        p = pick(rnd, by, rnd.choices(['bit_stone', 'bit_bone', 'bit_wood', 'bit_misc'], [5, 2, 2, 1])[0])
        B.put(p, x, y + p['h'] / 2, 'lone')

    zones = Counter(z for *_, z in B.placed)
    area = math.pi * R_IN * R_IN
    print(len(B.placed), '件', dict(zones), '；整场平均一屏', round(len(B.placed) / (area / SCREEN), 1), '件；用到', len({p['id'] for p, *_ in B.placed}), '种')
    print('固定的灯', len(fixtures), dict(Counter(f['id'] for f in fixtures)), '；一屏平均', round(len(fixtures) / (area / SCREEN), 1), '盏')
    B.fixtures = fixtures
    if not write:
        return B
    out = B.bake()
    Image.fromarray(out).quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(TILES / 'floor_full.png', optimize=True)
    lay = [dict(id=p['id'], cat=p['cat'], x=x, y=y, flip=bool(fl), zone=z) for p, x, y, fl, z in B.placed]
    (SCENE / 'dress_dungeon.json').write_text(json.dumps(dict(seed=int(seed), size=SIZE, center=C, fixtures=fixtures, pieces=lay, stains=B.stains), ensure_ascii=False), encoding='utf-8')
    print('→', (TILES / 'floor_full.png').relative_to(ROOT), (TILES / 'floor_full.png').stat().st_size // 1024, 'KB')
    compare(B)
    return B


def compare(B=None):
    """前后对比：几处各裁一屏（640×360 美术像素，原大），上 = 之前，下 = 之后；没打光，看的是素材本身。"""
    before = Image.open(BASE).convert('RGB')
    after = Image.open(TILES / 'floor_full.png').convert('RGB')
    acid = Image.open(TILES / 'acid_full.png').convert('RGBA')
    spots = {'空地': (1440 + 120, 1440 + 60), '毒液岸边': None, '北墙脚': (1440, 1440 - 1403 + 150), '南边压顶石': (1440, 1440 + 1403 - 150), '东边压顶石': (1440 + 1403 - 290, 1440)}
    if B is not None:                                   # 毒液岸边：找岸边件最多的一屏
        pts = [(x, y) for p, x, y, fl, z in B.placed if z == 'acid']
        best = max(pts, key=lambda c: sum(abs(x - c[0]) < 300 and abs(y - c[1]) < 170 for x, y in pts)) if pts else (1440, 1700)
        spots['毒液岸边'] = best
    else:
        spots['毒液岸边'] = (1440, 1700)
    REVIEW.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 18)
    for name, (cx, cy) in spots.items():
        x0, y0 = int(min(max(cx - 320, 0), SIZE - 640)), int(min(max(cy - 180, 0), SIZE - 360))
        box = (x0, y0, x0 + 640, y0 + 360)
        sheet = Image.new('RGB', (1280, 720 * 2 + 64), (24, 24, 26))
        d = ImageDraw.Draw(sheet)
        for i, (im, label) in enumerate(((before, '之前'), (after, '之后（小摆件已经烤进地面；火盆、炉栅、蜡烛、火把、月光斑是另外的素材，要主线接进游戏才有）'))):
            c = im.crop(box).convert('RGBA')
            c.alpha_composite(acid.crop(box))
            if i == 1 and B is not None:
                M = K.manifest()
                for f in sorted(B.fixtures, key=lambda f: f['dy']):
                    e = M.get('dungeon_px_' + ('moonpatch' if f['id'] == 'moon' else f['id']))
                    fx_, fy_ = C + f['dx'] - x0, C + f['dy'] - y0
                    if e is None or not (-40 < fx_ < 680 and -40 < fy_ < 420):
                        continue
                    t = Image.open(K.ASSETS / e['path']).convert('RGBA')
                    t = t.crop((0, 0, e.get('frameWidth', t.width), e.get('frameHeight', t.height)))
                    if f['id'] == 'moon':
                        t.putalpha(t.getchannel('A').point(lambda v: v * 0.3))
                    layer = Image.new('RGBA', c.size)
                    layer.paste(t, (int(fx_ - t.width * e['origin'][0]), int(fy_ - t.height * e['origin'][1])))
                    c.alpha_composite(layer)
            n = '' if i == 0 or B is None else f'  这一屏 {sum(x0 <= x < x0 + 640 and y0 <= y - p["h"] / 2 < y0 + 360 for p, x, y, fl, z in B.placed)} 件'
            d.text((10, i * (720 + 32) + 4), f'{name}  {label}{n}   （一屏 640×360 原图放大 2 倍；没打光、没放怪和物件）', font=font, fill=(255, 225, 150))
            sheet.paste(c.convert('RGB').resize((1280, 720), Image.NEAREST), (0, i * (720 + 32) + 32))
        sheet.save(REVIEW / f'地牢_前后_{name}.png')
    print('→', REVIEW.relative_to(ROOT))


def restore():
    if not BASE.exists():
        raise SystemExit('没有存过摆之前的地面')
    Image.open(BASE).save(TILES / 'floor_full.png', optimize=True)
    print('已换回摆之前的地面')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'dungeon':
        dress_dungeon(*sys.argv[2:])
    elif cmd == 'stats':
        dress_dungeon(*sys.argv[2:], write=False)
    elif cmd == 'compare':
        compare()
    elif cmd == 'restore':
        restore()
    else:
        raise SystemExit(__doc__)
