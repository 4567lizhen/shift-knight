"""连击数的框「炉门舷窗」正式素材（2026-11-25 Jacky 选样图 ③，回复「3」）。

    python tools/art/px_combo.py convert [强度=400]   # PixelLab image-to-pixelart：样图 ③ 第 1 档那格（舷窗里的字已抹掉）转成原生像素
    python tools/art/px_combo.py build [--manifest]   # 本地：抠底、锁色、量数字空位、画 5 档叠加图、出自检图

层（从下往上）：代码的齿轮（框后面）→ hud_px_combo（底框，静态）→ hud_px_combo_tier（5 帧叠加，第 n 帧 = 第 n 档）→ 代码的数字 →
代码的火（框顶上）。叠加图只画亮起来的东西：舷窗里的炉火（从暗红余烬到白热）、舷窗边一圈门缝透光、铆钉变色、炉顶小窗变亮、
第 4 档起炉顶一顶金王冠、第 5 档外框贴着描边一圈烧到发白。
"""
import base64
import io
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
SRC = ROOT / 'raw' / 'art' / 'concept' / 'hud' / 'combo' / 'panels' / 'tier1_empty.png'
RAW = ROOT / 'raw' / 'art' / 'concept' / 'hud' / 'combo' / 'native'
OUT = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '连击框'
SHOT = ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图' / '04_120s.png'
OUT_W = 104


def b64(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}


def convert(strength=400, seed=21):
    src = Image.open(SRC).convert('RGB')
    W = OUT_W
    H = round(src.height * W / src.width)
    body = {'image': b64(src), 'image_size': {'width': src.width, 'height': src.height},
            'output_size': {'width': W, 'height': H}, 'fixer': True, 'init_image_strength': strength, 'seed': seed}
    r = P.call('POST', '/image-to-pixelart', body, timeout=300)
    P.log_usage('/image-to-pixelart', {'strength': strength, 'out': [W, H]}, {k: v for k, v in r.items() if k != 'image'},
                f'连击框 炉门舷窗 原生像素（强度 {strength}）')
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        r = j.get('last_response') or {}
    img = r.get('image') or (r.get('images') or [None])[0]
    data = img.get('base64') if isinstance(img, dict) else img
    RAW.mkdir(parents=True, exist_ok=True)
    out = RAW / f'pixelart_s{strength}.png'
    Image.open(io.BytesIO(base64.b64decode(data))).save(out)
    return {'strength': strength, 'out': out.name}


# ───────────────────────── 本地拼装（不花次数） ─────────────────────────
INK = np.array(PAL.rgb(PAL.SPEC['base']['ink'][0]), np.uint8)
TOP_PAD = 10            # 顶上多留 10 行透明：第 4 档起炉顶长出王冠
HUD_FIRE = ['#ffeaa4', '#ffd878', '#f4b446', '#f6a238', '#f8882c', '#f66a28', '#ee4c1e', '#be481a', '#c8341c', '#8e2414', '#5e200c']


def hx(h):
    return np.array(PAL.rgb(h) + (255,), np.uint8)


def palette():
    cols = PAL.hexes('base') + [c for r in PAL.SPEC['enemy'].values() for c in r] + HUD_FIRE
    return np.array([PAL.rgb(h) for h in dict.fromkeys(cols)], np.uint8)


def snap(rgb, pal):
    flat = rgb.reshape(-1, 3)
    u, inv = np.unique(flat, axis=0, return_inverse=True)
    d = ((PAL._lab(u)[:, None, :] - PAL._lab(pal)[None, :, :]) ** 2).sum(-1)
    return pal[d.argmin(1)][inv.reshape(-1)].reshape(rgb.shape)


def ring_out(m):
    P_ = np.pad(m, 1)
    H, W = m.shape
    nb = P_[0:H, 1:W + 1] | P_[2:H + 2, 1:W + 1] | P_[1:H + 1, 0:W] | P_[1:H + 1, 2:W + 2]
    return nb & ~m


def base_frame(strength=400):
    import cv2
    a = np.asarray(Image.open(RAW / f'pixelart_s{strength}.png').convert('RGBA')).copy()
    rgb = a[..., :3].astype(int)
    H, W = rgb.shape[:2]
    # 背景：四边一圈的中位色；从四边灌水，色差 < 22 的都算背景
    op = a[..., 3] > 0
    bord = np.zeros_like(op)
    bord[[0, -1], :] = True
    bord[:, [0, -1]] = True
    bg = np.median(rgb[bord & op], axis=0) if (bord & op).any() else np.array([28, 20, 18])
    close = ((np.abs(rgb - bg).sum(-1) < 22) | ~op).astype(np.uint8)       # 透明的也算背景
    n, lab = cv2.connectedComponents(close, connectivity=4)
    edge_labels = set(lab[0]) | set(lab[-1]) | set(lab[:, 0]) | set(lab[:, -1])
    bgm = np.isin(lab, [l for l in edge_labels if l != 0]) & (close > 0)
    al = ~bgm
    # 去小碎块
    n, lab, st, _ = cv2.connectedComponentsWithStats(al.astype(np.uint8), connectivity=8)
    main = 1 + int(np.argmax(st[1:, 4]))
    al = lab == main
    # 提一点反差（转出来偏灰）：亮的更亮、暗的更暗，再锁色板
    f = rgb.astype(float)
    Lm = f.mean(-1, keepdims=True)
    f = np.clip((f - 70) * 1.18 + 70 + (f - Lm) * 0.15, 0, 255)
    out = np.zeros((H + TOP_PAD, W, 4), np.uint8)
    sn = snap(f.astype(np.uint8), palette())
    body = np.zeros((H, W, 4), np.uint8)
    body[al, :3] = sn[al]
    body[al, 3] = 255
    out[TOP_PAD:] = body
    m = out[..., 3] > 0
    out[ring_out(m)] = list(INK) + [255]                      # 外面一圈墨描边（和档位表一样硬的边）
    return out


def window_of(f=None, strength=400):
    """舷窗：在锁色前的原图上找（玻璃是 (38,15,12) 那种暗红，铆钉环是暗褐，锁色以后都成了墨色、分不开）。
    取中间最大的暗红连通区，按它的外接框定圆心和半径；坐标挪到加了顶边的画布里。返回 (圆盘掩码, 圆心 x, y, 半径)。"""
    import cv2
    a = np.asarray(Image.open(RAW / f'pixelart_s{strength}.png').convert('RGBA')).astype(int)
    rgb = a[..., :3]
    L = rgb.mean(-1)
    glass = np.array([38, 15, 12])                                 # 转出来的玻璃就是这一种颜色（横 48–84、纵 32–70）
    red = ((np.abs(rgb - glass).sum(-1) <= 12) & (a[..., 3] > 0)).astype(np.uint8)
    red = cv2.morphologyEx(red, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(red, connectivity=4)
    Hn, Wn = red.shape
    best = max(range(1, n), key=lambda i: st[i, 4] - 6 * np.hypot(cen[i][0] - Wn * 0.62, cen[i][1] - Hn * 0.55))
    ys, xs = np.where(lab == best)
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2 + TOP_PAD
    r = ((xs.max() - xs.min()) + (ys.max() - ys.min())) / 4 + 0.5
    H, W = a.shape[0] + TOP_PAD, a.shape[1]
    yy, xx = np.mgrid[:H, :W]
    disc = np.hypot(xx - cx, yy - cy) <= r - 0.5
    return disc, cx, cy, r


def paint_glass(f, disc, cx, cy, r):
    """冷炉的玻璃：中间墨色，贴边一圈暗红褐（反光弧试过，像一块污渍，去掉了）。"""
    o = f.copy()
    H, W = disc.shape
    yy, xx = np.mgrid[:H, :W]
    d = np.hypot(xx - cx, yy - cy) / max(1.0, r)
    ang = np.degrees(np.arctan2(yy - cy, xx - cx))
    ink = PAL.SPEC['base']['ink']
    lea = PAL.SPEC['base']['leather']
    ramp = [ink[0], ink[0], ink[0], ink[0], ink[1]]               # 大部分墨色、只贴边一圈暗红褐（分太多圈会像靶心）
    for y, x in zip(*np.where(disc)):
        k = min(len(ramp) - 1, int(d[y, x] * len(ramp)))
        c = ramp[k]
        o[y, x] = hx(c)
    return o



# ───────────────────────── 5 档叠加图 ─────────────────────────
TIER_FIRE = [  # 火苗高（占窗直径）、火底（最热）、中段、火尖；火上面的暖光强度；门缝；铆钉
    dict(h=0.14, core='#be481a', mid='#8e2414', tip='#5e200c', glow=0.12, seam='#5e200c', rivet=None),
    dict(h=0.20, core='#ee4c1e', mid='#be481a', tip='#8e2414', glow=0.22, seam='#8e2414', rivet='brass'),
    dict(h=0.26, core='#f6a238', mid='#ee4c1e', tip='#be481a', glow=0.32, seam='#be481a', rivet='#f8882c'),
    dict(h=0.30, core='#ffd878', mid='#f8882c', tip='#ee4c1e', glow=0.42, seam='#f66a28', rivet='#ffd878'),
    dict(h=0.36, core='#ffeaa4', mid='#ffd878', tip='#f66a28', glow=0.52, seam='#ffd878', rivet='#ffeaa4'),
]
CROWN = ['...#....#....#...',
         '..###..###..###..',
         '..#############..',
         '.###############.',
         '.##.####R####.##.',
         '.###############.']
VENT_LIT = ['#f8882c', '#f6a238', '#f4b446', '#ffd878', '#ffeaa4']


def mix(c1, c2, t):
    a_, b_ = np.array(PAL.rgb(c1), float), np.array(PAL.rgb(c2), float)
    return tuple(int(round(v)) for v in a_ + (b_ - a_) * t)


def digits_rect(cx, cy, r):
    """窗里能放数字的横框（内接于圆、宽高约 2 : 1）：[左, 上, 宽, 高]。"""
    w = int(np.floor(1.75 * r))
    h = int(np.floor(0.88 * r))
    return [int(round(cx - w / 2)), int(round(cy - h / 2)), w, h]


def vent_of(f, cx, cy, r):
    """炉顶小窗（亮橙那几格）和炉顶口：返回 (小窗掩码, 炉顶最上面一行的中点 x, y)。"""
    rgb = f[..., :3].astype(int)
    al = f[..., 3] > 0
    H, W = al.shape
    yy, xx = np.mgrid[:H, :W]
    top_zone = (yy < cy - r - 2) & (np.abs(xx - cx) < 12)
    lit = top_zone & al & (rgb[..., 0] > 140) & (rgb[..., 0] > rgb[..., 2] + 60)
    ys = np.where((top_zone & al).any(1))[0]
    ty = int(ys.min())
    txs = np.where(al[ty] & top_zone[ty])[0]
    return lit, float(np.median(txs)), ty


def tier_frames(f, disc, cx, cy, r):
    al = f[..., 3] > 0
    H, W = al.shape
    yy, xx = np.mgrid[:H, :W]
    d = np.hypot(xx - cx, yy - cy)
    rgb = f[..., :3].astype(int)
    L = rgb.mean(-1)
    sat = rgb.max(-1) - rgb.min(-1)
    seam = al & (d > r - 0.5) & (d <= r + 1.2) & (L < 60)
    rivet = al & (d > r + 1.2) & (d <= r + 9) & (L > 62) & (sat < 40)
    lit, vx, vy = vent_of(f, cx, cy, r)
    ink = (np.abs(rgb - INK.astype(int)).sum(-1) < 6) & al
    P_ = np.pad(ink | ~al, 1)
    nb_ink = P_[0:H, 1:W + 1] | P_[2:H + 2, 1:W + 1] | P_[1:H + 1, 0:W] | P_[1:H + 1, 2:W + 2]
    rim = al & ~ink & nb_ink & ~(d <= r + 9) & (d <= r + 15)  # 贴着外描边的那一层金属，只取舷窗外圈附近（整圈都亮会像描了一圈选中框）
    rng = np.random.default_rng(7)
    ph = rng.uniform(0, 2 * np.pi, 2)
    brass = PAL.SPEC['base']['brass']
    frames = []
    for t, T in enumerate(TIER_FIRE):
        o = np.zeros_like(f)
        bot = cy + r
        diam = 2 * r
        for x in range(int(np.floor(cx - r)), int(np.ceil(cx + r)) + 1):
            if not (0 <= x < W) or not disc[:, x].any():
                continue
            u = (x - (cx - r)) / diam
            wave = 0.55 + 0.45 * (0.5 + 0.5 * np.sin(u * 2 * np.pi * 3 + ph[0])) * (0.7 + 0.3 * np.sin(u * 2 * np.pi * 5 + ph[1]))
            fh = T['h'] * diam * wave
            for y in np.where(disc[:, x])[0]:
                hfrac = (bot - y) / max(1.0, fh)
                if hfrac <= 1.0:
                    c = T['core'] if hfrac < 0.38 else (T['mid'] if hfrac < 0.72 else T['tip'])
                    o[y, x] = hx(c)
                else:
                    g = T['glow'] * max(0.0, 1 - (hfrac - 1) * 0.35)    # 火上面一层暖光，越往上越淡（数字那块保持暗）
                    if g > 0.06:
                        o[y, x] = list(mix(PAL.SPEC['base']['ink'][0], '#8e2414', min(1.0, g))) + [255]
        o[seam] = hx(T['seam'])
        if T['rivet']:
            o[rivet] = hx(brass[2] if T['rivet'] == 'brass' else T['rivet'])
            o[rivet & (L > 90)] = hx(brass[3] if T['rivet'] == 'brass' else '#ffeaa4')
        o[lit] = hx(VENT_LIT[t])
        if t >= 3:                                              # 第 4 档起：炉顶长出金王冠（红宝石）
            chh, cw = len(CROWN), len(CROWN[0])
            x0, y0 = int(round(vx - cw / 2)), vy - chh + 3                 # 往下压 3 行：盖住炉顶那几颗尖，坐在炉顶上
            m = np.zeros((H, W), bool)
            for j, row in enumerate(CROWN):
                for i, ch_ in enumerate(row):
                    Y, X = y0 + j, x0 + i
                    if ch_ != '.' and 0 <= Y < H and 0 <= X < W:
                        m[Y, X] = True
                        o[Y, X] = hx('#c8341c') if ch_ == 'R' else hx(brass[3] if j < 2 else (brass[2] if j < 4 else brass[1]))
            o[ring_out(m) & (o[..., 3] == 0)] = list(INK) + [255]
        if t == 4:                                              # 第 5 档：外圈贴着描边烧到发黄白
            o[rim & (o[..., 3] == 0)] = hx('#f66a28')                      # 亮黄会像一圈选中框；烧红的橙
        frames.append(o)
    return frames


def tiny_digits(text):
    """自检用的示意数字（3×5 点、每点 2 格），不交付。"""
    G = {'0': '###|#.#|#.#|#.#|###', '1': '.#.|##.|.#.|.#.|###', '2': '###|..#|###|#..|###', '5': '###|#..|###|..#|###'}
    rows = [G[c].split('|') for c in text]
    w = len(text) * 4 - 1
    a = np.zeros((10, w * 2, 4), np.uint8)
    for k, g in enumerate(rows):
        for j, r_ in enumerate(g):
            for i, ch in enumerate(r_):
                if ch == '#':
                    a[j * 2:j * 2 + 2, (k * 4 + i) * 2:(k * 4 + i) * 2 + 2] = [255, 242, 200, 255]
    return a


def build(manifest=False):
    import px_export_showroom as EX
    f = base_frame()
    disc, cx, cy, r = window_of()
    f = paint_glass(f, disc, cx, cy, r)
    tiers = tier_frames(f, disc, cx, cy, r)
    H, W = f.shape[:2]
    dg = digits_rect(cx, cy, r)
    _, vx, vy = vent_of(f, cx, cy, r)
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(f).save(OUT / 'hud_combo.png')
    Image.fromarray(np.concatenate(tiers, axis=1)).save(OUT / 'hud_combo_tier.png')
    print('框', W, H, '窗', round(cx, 1), round(cy, 1), round(r, 1), '数字空位', dg, '炉顶口', round(vx, 1), vy)
    if manifest:
        EX.upsert([
            {'id': 'hud_px_combo', 'type': 'image', 'path': 'art/ui/px/hud_combo.png', 'width': W, 'height': H, 'displayHeight': H * 2,
             'origin': [1, 0], 'pixelArt': True, 'status': 'sample', 'digits': dg,
             'window': [round(float(cx), 1), round(float(cy), 1), round(float(r), 1)], 'vent': [round(float(vx), 1), int(vy)],
             'note': '连击数的框「炉门舷窗」（Jacky 选样图 ③）：左边一截剑柄、中间圆舷窗（铆钉环）、顶上炉顶小窗 + 冠形口、四周卷曲花饰、底下垂饰。'
                     '静态；舷窗里是冷炉的暗玻璃。digits = 数字空位 [左, 上, 宽, 高]（美术像素，相对本图左上，内接在舷窗里）；'
                     'window = 舷窗 [圆心 x, 圆心 y, 半径]；vent = 炉顶口最上面一行的中点（代码的火从这里往上烧）。顶上 10 行留空给第 4 档起的王冠。'},
            {'id': 'hud_px_combo_tier', 'type': 'spritesheet', 'path': 'art/ui/px/hud_combo_tier.png', 'frameWidth': W, 'frameHeight': H,
             'frames': 5, 'displayHeight': H * 2, 'origin': [1, 0], 'pixelArt': True, 'status': 'sample',
             'note': '连击框 5 档叠加（和底框一样大，叠在底框上、数字下面；第 n 帧 = 第 n 档 25 / 50 / 100 / 200 / 500）：舷窗底部的炉火从暗红余烬烧到白热'
                     '（火苗最高只到数字空位下沿，数字那块保持暗）、火上面一层暖光、窗边一圈门缝透光、铆钉 铁 → 黄铜 → 烧橙 → 金 → 白热、'
                     '炉顶小窗一档比一档亮；第 4 档起炉顶长出金王冠（红宝石）；第 5 档外圈贴着描边烧到发黄白。'},
        ])
    REVIEW.mkdir(parents=True, exist_ok=True)
    S = 4
    tiles = []
    for t in range(-1, 5):
        cv = Image.new('RGBA', (W, H), (34, 28, 26, 255))
        cv.alpha_composite(Image.fromarray(f))
        if t >= 0:
            cv.alpha_composite(Image.fromarray(tiers[t]))
        dd = tiny_digits(['12', '25', '50', '100', '200', '500'][t + 1])
        cv.alpha_composite(Image.fromarray(dd), (int(dg[0] + (dg[2] - dd.shape[1]) / 2), int(dg[1] + (dg[3] - dd.shape[0]) / 2)))
        z = cv.resize((W * S, H * S), Image.NEAREST).convert('RGB')
        ImageDraw.Draw(z).rectangle([dg[0] * S, dg[1] * S, (dg[0] + dg[2]) * S - 1, (dg[1] + dg[3]) * S - 1], outline=(0, 255, 0))
        tiles.append(z)
    o = Image.new('RGB', (sum(t_.width + 8 for t_ in tiles), tiles[0].height), (12, 12, 12))
    x = 0
    for t_ in tiles:
        o.paste(t_, (x, 0))
        x += t_.width + 8
    o.save(REVIEW / '正式_底框和5档_4倍.png')
    shot = Image.open(SHOT).convert('RGBA').resize((640, 360), Image.NEAREST)
    crops = []
    for t in (-1, 2, 4):
        s_ = shot.copy()
        cv = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        cv.alpha_composite(Image.fromarray(f))
        if t >= 0:
            cv.alpha_composite(Image.fromarray(tiers[t]))
        s_.alpha_composite(cv, (640 - 6 - W, 6))
        crops.append(s_.crop((640 - 200, 0, 640, 130)).resize((400, 260), Image.NEAREST).convert('RGB'))
    o2 = Image.new('RGB', (400 * 3 + 16, 260), (12, 12, 12))
    for i, c in enumerate(crops):
        o2.paste(c, (i * 408, 0))
    o2.save(REVIEW / '正式_游戏大小_右上角.png')
    return f, tiers


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'convert':
        st = int(a[1]) if len(a) > 1 else 400
        PR.step(f'combo_pixelart_s{st}', 6, lambda s_: convert(st))
    elif a and a[0] == 'build':
        build(manifest='--manifest' in a)
    else:
        raise SystemExit(__doc__)


