"""村庄北边远景（2026-11-25 主线派活）：天空 + 远山上很远的蒸汽城堡剪影 + 近一点的山丘 + 前景一排树和灌木挡住草地的边。

    python tools/art/px_backdrop.py pixel castle|tree1..tree5   # Codex 参考 → PixelLab image-to-pixelart（各 1 次）
    python tools/art/px_backdrop.py build [--manifest]         # 拼：天空、云、三层山丘按像素画，城堡、树盖上去；出分层 + 整张

宽 2400 美术像素（= 4800 屏幕像素；2026-11-25 练武场放大后从 1200 加宽）。分三层，宽高一样、左下角对齐（主线可以做视差，也可以只用拼好的整张）：
  village_px_backdrop_far   天空、云、最远的山、城堡（最慢）
  village_px_backdrop_hills 近一点的两层山丘（中）
  village_px_backdrop_trees 前景一排树和灌木，底边逐像素抖进草地（和地面一起动）
颜色照定稿概念图的远景量：天 #8ac8e9、远山蓝绿、近山黄绿；越远越蓝越淡（空气透视）。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402
import px_village as V  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'raw' / 'art' / 'concept' / 'village' / 'backdrop'
RAW = PR.OUT / 'village' / 'backdrop'
ART = V.ART
W, H = 2400, 250            # 2026-11-25 练武场放大后相机左右能到 ±870（加半屏 ±1190），原来 1200 不够
GROUND_Y = H - 14          # 树根那一行（往下 14 行是树脚下的草，逐像素抖成透明，接地上的草地）


def hx(h, a=255):
    return np.array(list(PAL.rgb(h)) + [a], np.uint8)


# ───────────────────────── 天空：从上往下 4 档渐亮（交界逐像素抖），几朵像素云 ─────────────────────────
SKY = ['#5fa6d8', '#6fb4e0', '#8ac8e9', '#a8d8ef', '#c8e6f0']


def sky(rng):
    img = np.zeros((H, W, 4), np.uint8)
    yy = np.arange(H)[:, None] + rng.uniform(-3, 3, (H, W))
    edges = [22, 48, 78, 100]
    idx = np.digitize(yy, edges)
    for i, c in enumerate(SKY):
        img[idx == i] = hx(c)
    return img


def cloud(img, cx, cy, w, rng):
    """一朵云：几个圆叠起来，上半白、下半一档灰白、最底一行淡灰蓝。"""
    yy, xx = np.mgrid[:H, :W].astype(float)
    m = np.zeros((H, W), bool)
    n = max(4, w // 7)
    for k in range(n):                                       # 一串大小不一的鼓包（中间高、两头低），底边压平
        f = (k + 0.5) / n
        x = cx - w / 2 + f * w + rng.uniform(-2, 2)
        r = w * (0.10 + 0.16 * np.sin(np.pi * f)) * rng.uniform(0.75, 1.25)
        m |= ((xx - x) / r) ** 2 + ((yy - cy + r * 0.55) / (r * 0.9)) ** 2 <= 1
    m &= yy <= cy + 2
    ys = np.where(m.any(1))[0]
    if not len(ys):
        return
    y0, y1 = ys.min(), ys.max()
    img[m] = hx('#ffffff')
    img[m & (yy > y0 + (y1 - y0) * 0.55)] = hx('#e9e2d4')
    img[m & (yy >= y1)] = hx('#b1b8c3')


# ───────────────────────── 山丘：每层一条山脊线（几层正弦 + 噪声），脊下填色；向阳坡（左边）亮一档，深处暗一档，交界抖；脊上一溜小树团 ─────────────────────────
HILLS = [  # 名字, 山脊平均高度（离图顶）, 起伏, 主色 / 亮 / 暗 / 树团, 树团密度, 放在哪一层
    ('far', 96, 14, ['#9cc6d0', '#b5d6d8', '#86b4c2', '#76a8b8'], 0.25, 'far'),
    ('far2', 118, 12, ['#9dc0a4', '#b6d0a8', '#86ab90', '#6f9a86'], 0.45, 'far'),
    ('mid', 142, 11, ['#b8ba42', '#c8c95a', '#96aa58', '#7a9b6d'], 0.6, 'hills'),
    ('near', 166, 9, ['#a1a42b', '#b5b91d', '#8a9426', '#5c6b2c'], 0.8, 'hills'),
]


def ridge(rng, base, amp):
    x = np.arange(W)
    h = np.zeros(W)
    for f, a in ((1 / 520, 1.0), (1 / 230, 0.55), (1 / 97, 0.25), (1 / 41, 0.1)):
        h += a * np.sin(2 * np.pi * f * x + rng.uniform(0, 2 * np.pi))
    return base + amp * h / 1.9


def hill_layer(img, rng, spec):
    name, base, amp, cols, dens, _ = spec
    main, lit, dark, tree = (hx(c) for c in cols)
    top = ridge(rng, base, amp)
    yy = np.arange(H)[:, None] * np.ones((1, W))
    below = yy >= top[None, :]
    slope = np.gradient(top)
    depth = yy - top[None, :]
    lay = np.zeros((H, W, 4), np.uint8)
    lay[below] = main
    # 明暗：山脊下面一条受光带（往下渐窄、逐像素抖开），往下越深越暗一档（被下一层山挡住的那截本来就看不到）
    # 第一版按每一列的坡度上明暗，出了一块块竖条方块
    sm = np.convolve(slope, np.ones(31) / 31, mode='same')
    band = 3 + 3 * np.clip(sm * 6, 0, 1)                                                # 向阳坡（往右下降）亮带宽一点
    jit = rng.uniform(-1.6, 1.6, (H, W))
    lay[below & (depth < band[None, :] + jit)] = lit
    lay[below & (depth > 16 + jit * 3)] = dark
    lay[below & (np.abs(depth) < 0.8)] = lit                                            # 山脊一条亮线
    # 脊上一溜小树团（3–6 像素的圆，左上一格亮）
    x = 0
    while x < W:
        x += int(rng.integers(3, 14 if dens > 0.5 else 22))
        if x >= W or rng.random() > dens:
            continue
        r = rng.uniform(1.4, 3.2)
        cy = top[x] + rng.uniform(-1.5, 3.5)
        ys, xs = np.mgrid[int(cy - r - 1):int(cy + r + 2), int(x - r - 1):int(x + r + 2)]
        m = ((xs - x) ** 2 + (ys - cy) ** 2 <= r * r) & (ys >= 0) & (ys < H) & (xs >= 0) & (xs < W)
        for yv, xv in zip(ys[m], xs[m]):
            lay[yv, xv] = tree
        if 0 <= int(cy - r * 0.5) < H and 0 <= int(x - r * 0.4) < W:
            lay[int(cy - r * 0.5), int(x - r * 0.4)] = lit
    a = lay[..., 3] > 0
    img[a] = lay[a]
    return top


def place(img, spr, cx, by):
    h, w = spr.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(by - h))
    xa, ya = max(0, x0), max(0, y0)
    xb, yb = min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb:
        return
    sub = spr[ya - y0:yb - y0, xa - x0:xb - x0]
    m = sub[..., 3] > 0
    img[ya:yb, xa:xb][m] = sub[m]


# ───────────────────────── PixelLab：城堡、树 ─────────────────────────
SKY_BG = (138, 200, 233)    # #8ac8e9，概念图的天
OBJ = {'castle': 240, 'tree1': 64, 'tree2': 34, 'tree3': 52, 'tree4': 60, 'tree5': 36}
TREE_IDX = {'tree1': 0, 'tree2': 1, 'tree3': 2, 'tree4': 3, 'tree5': 4}


def crop_src(name):
    if name == 'castle':
        a = np.asarray(Image.open(SRC / 'castle.png').convert('RGBA'))
        rgb = a[..., :3].astype(int)
        m = a[..., 3] >= 160
        mist = (rgb.min(-1) > 215) & (np.ptp(rgb, -1) < 30)           # 城堡底下那团白雾：不要
        m &= ~mist
        # 只留城堡 + 一截山顶：山顶绿色最早出现的那行往下 18%
        green = m & (rgb[..., 1] > rgb[..., 2] + 6) & (rgb[..., 1] > rgb[..., 0])
        gy = np.where(green.sum(1) > 20)[0]
        if len(gy):
            cut = int(gy.min() + (a.shape[0] - gy.min()) * 0.18)
            m[cut:] = False
        ys, xs = np.where(m)
        sub = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
        mm = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    else:
        a = np.asarray(Image.open(SRC / 'trees.png').convert('RGBA'))
        m = (a[..., 3] >= 160) if a[..., 3].min() < 200 else ~V.white_bg(a[..., :3])
        cols = m.any(0)
        runs, x = [], 0
        while x < len(cols):
            if cols[x]:
                x0 = x
                while x < len(cols) and cols[x]:
                    x += 1
                runs.append((x0, x))
            x += 1
        runs = [r for r in runs if r[1] - r[0] > 30]
        x0, x1 = runs[TREE_IDX[name]]
        ys = np.where(m[:, x0:x1].any(1))[0]
        sub = a[ys.min():ys.max() + 1, x0:x1].copy()
        mm = m[ys.min():ys.max() + 1, x0:x1]
    bgc = SKY_BG if name == 'castle' else (255, 255, 255)        # 城堡很淡，白底抠的时候会把浅边吃掉；用它要贴的天空色当底
    sub[~mm] = list(bgc) + [255]
    sub[..., 3] = 255
    mg = int(max(sub.shape[:2]) * 0.04)
    c = Image.new('RGB', (sub.shape[1] + 2 * mg, sub.shape[0] + 2 * mg), bgc)
    c.paste(Image.fromarray(sub[..., :3]), (mg, mg))
    return c


def to_pixel(name, strength=400, seed=61):
    import base64
    import io
    src = crop_src(name)
    Wt = OBJ[name]
    Ht = round(src.height * Wt / src.width)
    if max(Wt, Ht) > 320:
        k = 320 / max(Wt, Ht)
        Wt, Ht = round(Wt * k), round(Ht * k)
    s = min(1.0, 1024 / max(src.size))
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    buf = io.BytesIO()
    src.save(buf, 'PNG')
    body = {'image': {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}, 'image_size': {'width': src.width, 'height': src.height},
            'output_size': {'width': Wt, 'height': Ht}, 'fixer': True, 'init_image_strength': strength, 'seed': seed}
    r = P.call('POST', '/image-to-pixelart', body, timeout=300)
    P.log_usage('/image-to-pixelart', {'strength': strength, 'out': [Wt, Ht]}, {k: v for k, v in r.items() if k != 'image'}, f'远景 {name}')
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        r = j.get('last_response') or {}
    img = r.get('image') or (r.get('images') or [None])[0]
    data = img.get('base64') if isinstance(img, dict) else img
    RAW.mkdir(parents=True, exist_ok=True)
    out = RAW / f'{name}_s{strength}_{seed}.png'
    Image.open(io.BytesIO(base64.b64decode(data))).save(out)
    print('  ', name, '→', out.name, Wt, Ht, flush=True)
    return {name: out.name}


def keyed(name, strength=400, seed=61):
    path = RAW / f'{name}_s{strength}_{seed}.png'
    if name != 'castle':
        a = V.keyed(path)
        c = a[..., :3].astype(int)
        a[(c.min(-1) > 200) & (np.ptp(c, -1) < 40)] = 0
        return a
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    d = np.abs(a[..., :3].astype(int) - np.array(SKY_BG)).sum(-1)
    cand = d < 34
    m = np.zeros_like(cand)
    m[0], m[-1], m[:, 0], m[:, -1] = cand[0], cand[-1], cand[:, 0], cand[:, -1]
    while True:
        n = V._dilate8(m) & cand
        if (n == m).all():
            break
        m = n
    a[m] = 0
    ys, xs = np.where(a[..., 3] > 0)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def trees_recolored():
    out = {}
    for nm in ('tree1', 'tree2', 'tree3', 'tree4', 'tree5'):
        a = keyed(nm)
        lm = V.oak_leaf_map(a)                       # 叶色锁到橡树改绿后的那套（Codex 给的也是柠檬黄绿）
        a = V.apply_leaf_map(a, lm)
        if V.has_outline(a) < 0.5:
            a = np.pad(a, ((1, 1), (1, 1), (0, 0)))
            m = a[..., 3] > 0
            a[V.ring_out_(m)] = hx(V.WOOD['ink'])
        out[nm] = a
    return out


def build(manifest=False, seed=7):
    import px_export_showroom as EX
    rng = np.random.default_rng(seed)
    far = sky(rng)
    xs = np.sort(rng.uniform(60, W - 60, 11))
    for cx in xs:
        cloud(far, float(cx), float(rng.uniform(18, 60)), int(rng.uniform(34, 80)), rng)
    tops = {}
    for spec in HILLS[:2]:
        tops[spec[0]] = hill_layer(far, rng, spec)
        if spec[0] == 'far':                        # 城堡站在最远那层山脊上（偏右，照概念图），下面那层山会挡住它的山脚
            cas = keyed('castle')
            cx = int(W * 0.5 + 230)                 # 正中略偏右（照概念图）；骑士在北门时正好在屏幕上方偏右
            by = int(tops['far'][cx]) + 10
            place(far, cas, cx, by)
    hills = np.zeros((H, W, 4), np.uint8)
    for spec in HILLS[2:]:
        tops[spec[0]] = hill_layer(hills, rng, spec)
    # 树排：后排大树（根在 GROUND_Y-9 附近），前排灌木（根在 GROUND_Y 附近）；按根的 y 从后往前画
    T = trees_recolored()
    trees = np.zeros((H, W, 4), np.uint8)
    # 树脚下一条草地（草地第二版的草），最下面 10 行逐像素抖成透明，接上地面的草
    g = np.asarray(Image.open(ART / 'grass.png').convert('RGBA'))[:, :256]
    strip_top = GROUND_Y - 16
    for y in range(strip_top, H):
        for x0 in range(0, W, 256):
            w = min(256, W - x0)
            trees[y, x0:x0 + w] = g[(y - strip_top) % 256, :w]
    fade = np.clip((np.arange(H) - (H - 10)) / 10.0, 0, 1)
    drop = rng.random((H, W)) < fade[:, None]
    trees[drop] = 0
    top_fade = np.clip((strip_top + 4 - np.arange(H)) / 4.0, 0, 1)
    trees[(rng.random((H, W)) < top_fade[:, None]) & (np.arange(H)[:, None] >= strip_top)] = 0
    # 第一版同一棵树排成一道树篱 → 随机左右翻、多些杨树、高低错开（后排根在 -14…-4）、偶尔空一段
    items = []
    x = -20
    while x < W + 20:
        nm = str(rng.choice(['tree1', 'tree3', 'tree2', 'tree1', 'tree3', 'tree2'], p=[0.25, 0.25, 0.15, 0.1, 0.15, 0.1]))
        items.append((GROUND_Y - rng.uniform(4, 14), x, nm, bool(rng.random() < 0.5)))
        x += int(T[nm].shape[1] * rng.uniform(0.45, 0.9)) + (int(rng.integers(10, 30)) if rng.random() < 0.08 else 0)
    x = -10
    while x < W + 10:
        if rng.random() < 0.18:                              # 前排偶尔空一段，露出后排的树脚
            x += int(rng.integers(20, 50))
            continue
        nm = str(rng.choice(['tree4', 'tree5', 'tree4']))
        items.append((GROUND_Y + rng.uniform(-2, 1), x, nm, bool(rng.random() < 0.5)))
        x += int(T[nm].shape[1] * rng.uniform(0.6, 1.2))
    for by, cx, nm, flip in sorted(items, key=lambda t: t[0]):
        spr = T[nm][:, ::-1] if flip else T[nm]
        place(trees, spr, cx, by)
    full = far.copy()
    for lay in (hills, trees):
        m = lay[..., 3] > 0
        full[m] = lay[m]
    ART.mkdir(parents=True, exist_ok=True)
    for nm, im in (('backdrop_far', far), ('backdrop_hills', hills), ('backdrop_trees', trees), ('backdrop', full)):
        Image.fromarray(im).save(ART / f'{nm}.png')
    org = [0.5, round(GROUND_Y / H, 4)]
    base = {'type': 'image', 'width': W, 'height': H, 'displayHeight': H * 2, 'origin': org, 'pixelArt': True, 'status': 'sample', 'groundY': GROUND_Y}
    ents = [
        dict(base, id='village_px_backdrop', path='art/village/px/backdrop.png',
             note=f'村庄北边远景整张（{W}×{H} 美术像素 = {W * 2}×{H * 2} 屏幕像素）：上面蓝天白云，最远一层蓝绿山脊上偏右是很远的蒸汽城堡剪影（淡紫蓝、冒烟、带齿轮，空气透视），'
                  '往近一层层山丘越来越绿越暖，最下面一排树和灌木挡住草地的边，树脚下一条草地，最底 10 行逐像素抖成透明接地面的草。'
                  f'锚点 = 树根那一行（groundY = {GROUND_Y}）的正中，放在练武场圆心 + (0, −795)（练武场半径 550 + 245）。'
                  f'**图的顶边就是天空的上沿**（锚点往上 {GROUND_Y}），镜头再往北会露出外面的草地和路——镜头往北最多到这条边，'
                  '或者把 far 那层钉在屏幕上方做视差。画在地面（草地、练武场、土路）上面、所有物件下面：风车、房子站在树排前面，土路钻进树排后面。'
                  '不想做视差就只用这一张；要视差就用下面三层。'),
        dict(base, id='village_px_backdrop_far', path='art/village/px/backdrop_far.png',
             note='远景分层 ①（最远、动得最慢）：天空、云、两层远山、城堡。不透明。和另外两层同宽同高、同锚点。'),
        dict(base, id='village_px_backdrop_hills', path='art/village/px/backdrop_hills.png',
             note='远景分层 ②（中）：近一点的两层山丘（黄绿田野、山脊上一溜小树团），山脊以上透明。'),
        dict(base, id='village_px_backdrop_trees', path='art/village/px/backdrop_trees.png',
             note='远景分层 ③（最近，和地面一起动）：前景一排树（后排大树 + 前排灌木，叶色锁在橡树那套绿上）和树脚下一条草地，底边抖成透明接地上的草。'),
    ]
    if manifest:
        EX.upsert(ents)
    print('远景', W, H, '树', len(items), '城堡脚', cx, by)
    return full, far, hills, trees


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'pixel':
        nm = a[1]
        PR.step(f'backdrop_{nm}', 3, lambda s_: to_pixel(nm))
    elif a[0] == 'build':
        build(manifest='--manifest' in a)
    elif a[0] == 'crops':
        RAW.mkdir(parents=True, exist_ok=True)
        for nm in OBJ:
            c = crop_src(nm)
            c.save(RAW / f'{nm}_src.png')
            print(nm, c.size)
    else:
        raise SystemExit(__doc__)
