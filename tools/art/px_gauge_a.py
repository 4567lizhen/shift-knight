"""档位表「A 剑格」正式素材（2026-11-25 Jacky 选定：「A 剑格」）。

    python tools/art/px_gauge_a.py convert            # PixelLab image-to-pixelart：样图 A「1 档凉」那份转成原生像素底图（试两档强度）
    python tools/art/px_gauge_a.py build [--manifest] # 本地：外框清理 + 各层 + 自检

层（从下往上，编号见 docs/规范/资产交接.md「档位表」）：cog（表后齿轮，逐帧转）→（代码的火）→ gauge（外框 + 表盘 + 剑，静态）
→ arc（16 颗热量灯）→ digit（档位数字）→ gears / plugs（剑脊 5 颗宝石）→ glow（烧红）/ steam / lock。
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_production as PR  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'art' / 'concept' / 'hud' / 'A_native'
SRC = ROOT / 'raw' / 'art' / 'concept' / 'hud' / 'hud_A_crossguard.png'


def b64(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}


def state1_crop():
    import hud_concept as HC
    pieces = HC.split3(Image.open(SRC))
    return pieces[0].convert('RGB'), HC.split3.body_w


def convert(strength, seed=11):
    src, body_w = state1_crop()
    W = 172
    H = round(src.height * W / src.width)
    body = {'image': b64(src), 'image_size': {'width': src.width, 'height': src.height},
            'output_size': {'width': W, 'height': H}, 'fixer': True, 'init_image_strength': strength, 'seed': seed}
    r = P.call('POST', '/image-to-pixelart', body, timeout=300)
    P.log_usage('/image-to-pixelart', {'strength': strength, 'out': [W, H]}, {k: v for k, v in r.items() if k != 'image'},
                f'档位表 A 剑格 原生像素底图（强度 {strength}）')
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
    return {'strength': strength, 'out': str(out.name)}


# ───────────────────────── 本地拼装（不花次数） ─────────────────────────
import px_palette as PAL  # noqa: E402

OUT = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '档位热量表A'
PALJ = json.loads((ROOT / 'tools' / 'art' / 'px_palette.json').read_text(encoding='utf-8'))


def hx(s_):
    s_ = s_.lstrip('#')
    return np.array([int(s_[i:i + 2], 16) for i in (0, 2, 4)] + [255], np.uint8)


B_ = PALJ['base']
INK, INK2, INK3 = (hx(c) for c in B_['ink'])
IRON = [hx(c) for c in B_['iron']]
BRASS = [hx(c) for c in B_['brass']]
RUST = [hx(c) for c in B_['rust']]
LEATHER = [hx(c) for c in B_['leather']]
HAIR = hx(B_['hair'][0])
LAMPC = hx(PALJ['prop_glow']['lamp'][0])
AMBER, ORANGE, RED = hx('#f4b446'), hx('#f8882c'), hx('#ee4c1e')
HOT = hx('#ffeaa4')
WHITE = hx('#ffffff')
LOCKRED = hx('#c8341c')
GEM_COL = [hx(c) for c in ('#f4b446', '#f6a238', '#f8882c', '#f66a28', '#ee4c1e')]

# 172×100 底图里量的（见记录）；导出时整张裁到内容框，所有坐标一起平移
CX, CY = 75.5, 65.3            # 表盘圆心（连续坐标）
R_FACE, R_LAMP = 13.2, 17.6
N_LAMP, A0, A1 = 16, 135.0, 405.0
ZONES = (10, 13)
GEM_Y = 67                     # 剑脊宝石中心行
GEM_X = [110, 117, 124, 131, 138]
VENT = (77, 35)                # 王冠火口口子正中（火的底边中点）
G1 = dict(c=(58.0, 42.0), T=11, rp=7.8)    # 大齿轮：中心、齿数、节圆半径
G2 = dict(c=(49.0, 51.0), T=7, rp=4.9)
N_COG = 24                     # 一圈 24 帧 = 两只齿轮各走 6 个齿（首尾接得上）
COG_TEETH_PER_LOOP = 6


def disc(w, h, cx, cy, r, ss=6):
    t = (np.arange(w * ss) + 0.5) / ss
    u = (np.arange(h * ss) + 0.5) / ss
    X, Y = np.meshgrid(t, u)
    return (((X - cx) ** 2 + (Y - cy) ** 2) <= r * r).reshape(h, ss, w, ss).mean((1, 3)) >= 0.5


def ring_out(mask):
    h, w = mask.shape
    P_ = np.pad(mask, 1)
    near = P_[0:h, 1:w + 1] | P_[2:h + 2, 1:w + 1] | P_[1:h + 1, 0:w] | P_[1:h + 1, 2:w + 2]
    return near & ~mask


def lamp_centers():
    out = []
    for i in range(N_LAMP):
        a = np.deg2rad(A0 + (A1 - A0) * i / (N_LAMP - 1))
        out.append((int(round(CX + R_LAMP * np.cos(a) - 0.5)), int(round(CY + R_LAMP * np.sin(a) - 0.5))))
    return out


def bulb(img, cx, cy, core, edge, hi=None):
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            img[cy + dy, cx + dx] = edge if (dx and dy) else core
    if hi is not None:
        img[cy - 1, cx] = hi
        img[cy, cx - 1] = hi


def socket(img, cx, cy):
    """灭着的灯座 3×3：左上两边是受光的铁边、右下暗铁、中间墨色玻璃。"""
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            img[cy + dy, cx + dx] = IRON[1] if (dx == -1 or dy == -1) and not (dx == 1 or dy == 1) else IRON[0]
    img[cy, cx] = INK
    img[cy - 1, cx - 1] = IRON[2]


def gem(img, cx, cy, core, edge, hi=None, top=None):
    """宝石 4×4（四角切掉 = 圆）：中心 (cx, cy) 是左上那颗中心像素。"""
    for dy in (-1, 0, 1, 2):
        for dx in (-1, 0, 1, 2):
            if dx in (-1, 2) and dy in (-1, 2):
                continue
            img[cy + dy, cx + dx] = edge if (dx in (-1, 2) or dy in (-1, 2)) else core
    if hi is not None:
        img[cy, cx] = hi
    if top is not None:
        img[cy - 1, cx:cx + 2] = top


def gem_bar(i):
    """第 i 颗宝石里能亮的那一小块 [左, 上, 宽, 高]（蓄力时代码从下往上涨）。"""
    return [GEM_X[i] - 1, GEM_Y - 1, 4, 4]


# ───────────────────────── 外框 ─────────────────────────
def frame():
    src = Image.open(RAW / 'pixelart_s300.png').convert('RGB')
    a = np.asarray(src).astype(int)
    cols, cnt = np.unique(a.reshape(-1, 3), axis=0, return_counts=True)
    bgc = cols[cnt.argmax()]                                   # 背景 = 全图最多的颜色
    fg = np.abs(a - bgc).sum(-1) > 30
    import cv2
    n, lab, st, _ = cv2.connectedComponentsWithStats(fg.astype(np.uint8), connectivity=8)
    keep = np.zeros_like(fg)
    Hh, Ww = fg.shape
    for i in range(1, n):
        x, y, w, h = st[i, :4]
        touches = x == 0 or y == 0 or x + w >= Ww or y + h >= Hh   # 贴图边的是切图时填的色带
        if st[i, 4] >= 25 and not touches:
            keep |= lab == i
    rgba = np.zeros((a.shape[0], a.shape[1], 4), np.uint8)
    rgba[..., :3] = a
    rgba[..., 3] = np.where(keep, 255, 0)
    img = np.asarray(PAL.snap(Image.fromarray(rgba), 'base')).copy()
    H, W = img.shape[:2]
    yy, xx = np.mgrid[:H, :W] + 0.5
    r_dial = np.hypot(xx - CX, yy - CY)
    # 烟：王冠以上全擦
    img[:27] = 0
    sat = img[..., :3].max(-1).astype(int) - img[..., :3].min(-1)
    smoke = (img[..., 3] > 0) & (sat < 18) & (yy < 31) & (img[..., :3].mean(-1) > 70)
    img[smoke] = 0
    # 旧齿轮：两只齿轮的圆里、表圈和王冠以外的全擦（新齿轮在下面一层）
    gmask = (np.hypot(xx - G1['c'][0], yy - G1['c'][1]) <= G1['rp'] + 2.6) | (np.hypot(xx - G2['c'][0], yy - G2['c'][1]) <= G2['rp'] + 2.4)
    crown = (xx >= 69) & (xx <= 87) & (yy < 47)
    grip = yy > 58                                             # 剑柄那一行不擦
    erase = gmask & (r_dial > 24.2) & ~crown & ~grip
    img[erase] = 0
    # 表面：深色玻璃（上半略亮）+ 一道斜反光
    face = r_dial <= R_FACE
    img[face] = INK
    img[face & (yy < CY - 5)] = INK2
    for t in range(-9, 10):
        x, y = int(CX - 6 + t * 0.5 - 0.5), int(CY - 9 + t)
        if 0 <= y < H and face[y, x] and abs(t) < 6:
            img[y, x] = INK3
    # 灯圈：刷一圈暗铁，再排 16 个灭着的灯座
    band = (r_dial > R_FACE) & (r_dial <= R_LAMP + 2.4)
    img[band] = INK2
    img[band & (r_dial > R_LAMP + 1.6)] = IRON[0]              # 外沿一圈铁唇
    img[band & (r_dial <= R_FACE + 0.9)] = INK                 # 表面一圈压暗：玻璃嵌进去
    for (x, y) in lamp_centers():
        socket(img, x, y)
    # 剑脊：刷成暗黄铜槽，排 5 个灭着的宝石座
    img[GEM_Y - 2:GEM_Y + 4, GEM_X[0] - 3:GEM_X[-1] + 5] = BRASS[0]
    img[GEM_Y - 2, GEM_X[0] - 3:GEM_X[-1] + 5] = INK2
    img[GEM_Y + 3, GEM_X[0] - 3:GEM_X[-1] + 5] = BRASS[1]
    for x in GEM_X:
        gem(img, x, GEM_Y, INK2, INK, hi=INK3)
    return img


# ───────────────────────── 齿轮 ─────────────────────────
def gear_mask(Wd, Hd, c, T, rp, ang, spokes, ss=4):
    t = (np.arange(Wd * ss) + 0.5) / ss
    u = (np.arange(Hd * ss) + 0.5) / ss
    X, Y = np.meshgrid(t, u)
    dx, dy = X - c[0], Y - c[1]
    R = np.hypot(dx, dy)
    A = (np.arctan2(dy, dx) - ang) % (2 * np.pi)
    ph = (A / (2 * np.pi) * T) % 1.0
    tooth = (ph > 0.25) & (ph < 0.75)                          # 齿占半个齿距（齿心在 0.5）
    ro, rr = rp + 1.3, rp - 1.2
    body = (R <= rr) | ((R <= ro) & tooth)
    hub = R <= max(1.6, rp * 0.32)
    holes = np.zeros_like(body)
    if spokes:
        ri, ro2 = rp * 0.42, rr - 1.3
        sp = ((A / (2 * np.pi) * spokes) % 1.0)
        holes = (R > ri) & (R < ro2) & (sp > 0.22) & (sp < 0.78)
    m = (body & ~holes) | hub
    axle = R <= 0.8
    m &= ~axle
    return m.reshape(Hd, ss, Wd, ss).mean((1, 3)) >= 0.5


def shade_brass(mask, c, rp):
    h, w = mask.shape
    out = np.zeros((h, w, 4), np.uint8)
    P_ = np.pad(mask, 1)
    for y in range(h):
        for x in range(w):
            if not mask[y, x]:
                continue
            ul = not P_[y, x + 1] or not P_[y + 1, x]
            dr = not P_[y + 2, x + 1] or not P_[y + 1, x + 2]
            d = (x + 0.5 - c[0]) + (y + 0.5 - c[1])
            k = 2 if d < -2 else (1 if d < 3 else 0)
            if ul and not dr:
                k = min(3, k + 1)
            if dr and not ul:
                k = max(0, k - 1)
            out[y, x] = BRASS[k]
    out[ring_out(mask)] = INK
    return out


def cog_frames(box):
    x0, y0, x1, y1 = box
    Wd, Hd = x1 - x0, y1 - y0
    c1 = (G1['c'][0] - x0, G1['c'][1] - y0)
    c2 = (G2['c'][0] - x0, G2['c'][1] - y0)
    phi = np.arctan2(c2[1] - c1[1], c2[0] - c1[0])
    # 咬合相位：大齿轮在连线方向上是齿缝、小齿轮在反方向上是齿心
    th1 = phi - (0.0 + 0.0) * 2 * np.pi / G1['T']             # 齿心在 ph=0.5 → 连线上 ph=0 是齿缝
    th2 = phi + np.pi - 0.5 * 2 * np.pi / G2['T']              # 小齿轮连线上 ph=0.5 = 齿心
    out = []
    for t in range(N_COG):
        frac = t / N_COG * COG_TEETH_PER_LOOP
        a1 = th1 + frac * 2 * np.pi / G1['T']
        a2 = th2 - frac * 2 * np.pi / G2['T']
        m1 = gear_mask(Wd, Hd, c1, G1['T'], G1['rp'], a1, spokes=4)
        m2 = gear_mask(Wd, Hd, c2, G2['T'], G2['rp'], a2, spokes=0)
        f = np.zeros((Hd, Wd, 4), np.uint8)
        s2 = shade_brass(m2, c2, G2['rp'])
        s1 = shade_brass(m1, c1, G1['rp'])
        f[s2[..., 3] > 0] = s2[s2[..., 3] > 0]
        f[s1[..., 3] > 0] = s1[s1[..., 3] > 0]                 # 大齿轮在上
        hubr = disc(Wd, Hd, c2[0], c2[1], 1.9, ss=4) & ~disc(Wd, Hd, c2[0], c2[1], 0.9, ss=4)
        f[hubr & (f[..., 3] > 0)] = BRASS[0]                   # 小齿轮一圈暗轴套
        for (cc, r) in ((c1, 1.0), (c2, 0.8)):                 # 轴心一颗暗铁
            f[int(cc[1]), int(cc[0])] = IRON[1]
        out.append(f)
    return out


# ───────────────────────── 叠加层 ─────────────────────────
def arc_frames(box):
    x0, y0, x1, y1 = box
    lc = lamp_centers()
    out = []
    for white in (False, True):
        for n in range(N_LAMP + 1):
            f = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
            for i in range(n):
                x, y = lc[i][0] - x0, lc[i][1] - y0
                if white:
                    bulb(f, x, y, WHITE, HOT, hi=WHITE)
                elif i < ZONES[0]:
                    bulb(f, x, y, AMBER, BRASS[2], hi=HOT)
                elif i < ZONES[1]:
                    bulb(f, x, y, ORANGE, RUST[3], hi=AMBER)
                else:
                    bulb(f, x, y, RED, RUST[2], hi=ORANGE)
            out.append(f)
    return out


BIGD = {   # 9×13，三像素粗的竖笔画
    1: ['...###...', '..####...', '.#####...', '...###...', '...###...', '...###...', '...###...', '...###...', '...###...', '...###...', '...###...', '.#######.', '.#######.'],
    2: ['.#######.', '###...###', '###...###', '......###', '.....###.', '....###..', '...###...', '..###....', '.###.....', '###......', '###......', '#########', '#########'],
    3: ['.#######.', '###...###', '......###', '......###', '......###', '..######.', '..######.', '......###', '......###', '......###', '###...###', '###...###', '.#######.'],
    4: ['.....###.', '....####.', '...#####.', '..###.##.', '.###..##.', '###...##.', '###...##.', '#########', '#########', '......##.', '......##.', '......##.', '......##.'],
    5: ['#########', '###......', '###......', '###......', '#######..', '.......##', '......###', '......###', '......###', '......###', '###...###', '###...###', '.#######.'],
}
PADLOCK = ['..#####..', '.##...##.', '.#.....#.', '.#.....#.', '#########', '####.####', '###...###', '####.####', '####.####', '#########', '.#######.']
DW, DH = 13, 17                 # 数字精灵（表心窗）大小


def glyph_img(rows, col, shade, hi):
    """一个大数字：亮色字身、底下三行压一级、左上一道近白，外面一圈墨描边。"""
    h, w = len(rows), len(rows[0])
    f = np.zeros((h + 2, w + 2, 4), np.uint8)
    m = np.zeros((h + 2, w + 2), bool)
    for j, r in enumerate(rows):
        for i, ch in enumerate(r):
            if ch == '#':
                m[j + 1, i + 1] = True
                f[j + 1, i + 1] = shade if j >= h - 3 else col
    P_ = np.pad(m, 1)
    for j in range(h + 2):
        for i in range(w + 2):
            if m[j, i] and (not P_[j, i + 1] or not P_[j + 1, i]):
                f[j, i] = hi
    f[ring_out(m)] = INK
    return f


def place(dst, src, x, y):
    h, w = src.shape[:2]
    for j in range(h):
        Y = y + j
        if not (0 <= Y < dst.shape[0]):
            continue
        for i in range(w):
            X = x + i
            if 0 <= X < dst.shape[1] and src[j, i, 3]:
                dst[Y, X] = src[j, i]


def digit_frames():
    g = {n: glyph_img(BIGD[n], LAMPC, BRASS[3], HOT) for n in BIGD}
    gw, gh = g[1].shape[1], g[1].shape[0]                      # 11×15
    ox, oy = (DW - gw) // 2, (DH - gh) // 2
    out = []
    for n in range(1, 6):
        f = np.zeros((DH, DW, 4), np.uint8)
        place(f, g[n], ox, oy)
        out.append(f)
        if n < 5:
            f2 = np.zeros((DH, DW, 4), np.uint8)
            place(f2, g[n], ox, oy - 9)                        # 往上滚到一半：上一个露下半截、下一个露上半截
            place(f2, g[n + 1], ox, oy + 9)
            out.append(f2)
    lk = glyph_img(PADLOCK, LOCKRED, RUST[1], RED)
    f = np.zeros((DH, DW, 4), np.uint8)
    place(f, lk, (DW - lk.shape[1]) // 2, (DH - lk.shape[0]) // 2)
    out.append(f)
    lk2 = glyph_img(PADLOCK, HOT, AMBER, WHITE)
    f = np.zeros((DH, DW, 4), np.uint8)
    place(f, lk2, (DW - lk2.shape[1]) // 2, (DH - lk2.shape[0]) // 2)
    out.append(f)
    return out


def gem_box():
    return (GEM_X[0] - 3, GEM_Y - 3, GEM_X[-1] + 5, GEM_Y + 4)


def gears_frames():
    x0, y0, x1, y1 = gem_box()
    out = []
    for k in range(6):
        f = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
        for i in range(k):
            c = GEM_COL[i]
            cur = i == k - 1
            gem(f, GEM_X[i] - x0, GEM_Y - y0, HOT if cur else c, c if cur else RUST[2] if i >= 3 else BRASS[1],
                hi=WHITE if cur else HOT, top=WHITE if cur else None)
        out.append(f)
    return out


def plugs_frames():
    x0, y0, x1, y1 = gem_box()
    out = []
    for i in range(5):
        f = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
        cx, cy = GEM_X[i] - x0, GEM_Y - y0
        gem(f, cx, cy, IRON[2], IRON[0], hi=IRON[4])
        f[cy + 1, cx - 1:cx + 3] = INK2                       # 一道横铆条
        f[cy, cx + 1] = IRON[1]
        out.append(f)
    return out


def glow_frame(img):
    """外框烧红：只染最外一圈金属（挨着外面或外描边的那层），按原来亮暗分 暗红 / 橙 / 琥珀；灯圈外唇一圈红。里面的细节不动。"""
    al = img[..., 3] > 0
    ink = (img[..., :3] == INK[:3]).all(-1) | (img[..., :3] == INK2[:3]).all(-1)
    H, W = al.shape
    out = ~al
    Po = np.pad(out, 1)
    near_out = Po[0:H, 1:W + 1] | Po[2:H + 2, 1:W + 1] | Po[1:H + 1, 0:W] | Po[1:H + 1, 2:W + 2]
    rim = ink & al & near_out                                 # 外描边
    shell = out | rim
    Ps = np.pad(shell, 1)
    near = Ps[0:H, 1:W + 1] | Ps[2:H + 2, 1:W + 1] | Ps[1:H + 1, 0:W] | Ps[1:H + 1, 2:W + 2]   # 只挨着外边那一格（4 邻）
    L = img[..., :3].astype(int).mean(-1)
    edge = al & ~ink & near & (L > 70)                         # 暗的金属不染：细节留着
    f = np.zeros_like(img)
    f[edge] = RUST[3]
    f[edge & (L > 110)] = ORANGE
    f[edge & (L > 160)] = AMBER
    yy, xx = np.mgrid[:H, :W] + 0.5
    r_dial = np.hypot(xx - CX, yy - CY)
    f[(r_dial > R_LAMP + 1.6) & (r_dial <= R_LAMP + 2.4) & al] = RED
    return f


STEAM_WH = (72, 26)


def steam_frames():
    """王冠两侧各喷一股，左股往左上、右股往右上；每股两团错开 3 帧（一直有一团在冒），左右两股再错开 1 帧。
    每团 6 帧走完：冒出 → 长大 → 第 5 帧出洞 → 第 6 帧碎开。"""
    Wd, Hd = STEAM_WH
    out = []
    for t in range(6):
        f = np.zeros((Hd, Wd, 4), np.uint8)
        for side, off in ((-1, 0), (1, 1)):
            for k in sorted({(t + off) % 6, (t + off + 3) % 6}, reverse=True):
                prog = k / 5.0
                bx = Wd / 2 + side * (7 + 22 * prog)
                by = Hd - 5 - 10 * prog
                r = 1.4 + 3.6 * prog
                m = disc(Wd, Hd, bx, by, r, ss=4)
                m |= disc(Wd, Hd, bx - side * r * 0.6, by + r * 0.3, r * 0.65, ss=4)
                core = disc(Wd, Hd, bx - 0.6, by - 0.6, r * 0.55, ss=4)
                if k >= 4:                                      # 出洞 / 碎开：每团固定种子的随机洞（不成条纹）
                    rng = np.random.default_rng(100 + k * 7 + (side + 1) * 3)
                    hole = rng.random(m.shape) < (0.45 if k == 5 else 0.18)
                    m &= ~hole
                    core &= ~hole
                P_ = np.pad(m, 1)
                for y_, x_ in zip(*np.where(m)):
                    dark = (not P_[y_ + 2, x_ + 1]) or (not P_[y_ + 1, x_ + 2])
                    f[y_, x_] = HAIR if core[y_, x_] else (IRON[3] if dark else IRON[4])
        out.append(f)
    return out


def chain_line(f, m, x0, y0, x1, y1):
    """一条两像素粗的铁链：沿线每 3 格一环，环亮、环间暗，外面一圈墨。"""
    n = int(max(abs(x1 - x0), abs(y1 - y0)))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / max(1, n)
        y = y0 + (y1 - y0) * i / max(1, n)
        c = IRON[3] if (i // 2) % 3 != 2 else IRON[1]
        for dy in (0, 1):
            X, Y = int(round(x)), int(round(y)) + dy
            if 0 <= Y < f.shape[0] and 0 <= X < f.shape[1]:
                f[Y, X] = c if dy == 0 else IRON[1] if c is IRON[3] else IRON[0]
                m[Y, X] = True


PADLOCK_S = ['..###..', '.#...#.', '.#...#.', '#######', '###.###', '##...##', '###.###', '#######']


def lock_frames():
    """过热锁死 3 帧：铁链从上面砸下来（2 帧，横的一截），第 3 帧两道链斜缠过剑身成 X、压住 5 颗宝石，交叉点下面挂一把大红锁。"""
    x0, y0, x1, y1 = gem_box()
    Wd, Hd = (x1 - x0) + 10, 30
    ox, oy = x0 - 5, GEM_Y - 15                               # 精灵左上（相对 172×100 底图）
    cy_blade = GEM_Y - oy                                      # 剑脊在精灵里的行
    out = []
    for t in range(3):
        f = np.zeros((Hd, Wd, 4), np.uint8)
        m = np.zeros((Hd, Wd), bool)
        if t < 2:
            yy = (2, 8)[t]
            chain_line(f, m, 3, yy, Wd - 4, yy)
            f[ring_out(m) & (f[..., 3] == 0)] = INK
            if t == 1:
                for x in range(5, Wd - 5, 6):
                    f[yy - 3, x] = IRON[2]
        else:
            chain_line(f, m, 2, cy_blade - 8, Wd - 3, cy_blade + 6)
            chain_line(f, m, 2, cy_blade + 6, Wd - 3, cy_blade - 8)
            f[ring_out(m) & (f[..., 3] == 0)] = INK
            lk = glyph_img(PADLOCK_S, LOCKRED, RUST[1], RED)
            place(f, lk, Wd // 2 - lk.shape[1] // 2, cy_blade + 1)
        out.append(f)
    return out, (ox, oy)


# ───────────────────────── 导出 ─────────────────────────
def save(name, frames):
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.concatenate(frames, axis=1) if isinstance(frames, list) else frames).save(OUT / f'{name}.png')


def build(manifest=False):
    img = frame()
    H, W = img.shape[:2]
    cog_box = (int(min(G1['c'][0] - G1['rp'] - 2, G2['c'][0] - G2['rp'] - 2)), int(min(G1['c'][1] - G1['rp'] - 2, G2['c'][1] - G2['rp'] - 2)),
               int(max(G1['c'][0] + G1['rp'] + 3, G2['c'][0] + G2['rp'] + 3)), int(max(G1['c'][1] + G1['rp'] + 3, G2['c'][1] + G2['rp'] + 3)))
    # 底板裁到内容框（外框 + 齿轮区）
    ys, xs = np.where(img[..., 3] > 0)
    bx0, by0 = min(xs.min(), cog_box[0]), min(ys.min(), cog_box[1])
    bx1, by1 = max(xs.max() + 1, cog_box[2]), max(ys.max() + 1, cog_box[3])
    base = img[by0:by1, bx0:bx1]
    arc_box = (int(CX - R_LAMP - 3), int(CY - R_LAMP - 3), int(CX + R_LAMP + 4), int(CY + R_LAMP + 4))
    dg = (int(round(CX - DW / 2)), int(round(CY - DH / 2)))
    parts = {
        'cog': cog_frames(cog_box),
        'arc': arc_frames(arc_box),
        'digit': digit_frames(),
        'gears': gears_frames(),
        'plugs': plugs_frames(),
        'glow': [glow_frame(img)[by0:by1, bx0:bx1]],
        'steam': steam_frames(),
    }
    lock, lock_xy = lock_frames()
    parts['lock'] = lock
    steam_xy = (int(VENT[0] - STEAM_WH[0] // 2), int(VENT[1] + 6 - STEAM_WH[1]))
    gb = gem_box()
    pos = {
        'cog': [cog_box[0] - bx0, cog_box[1] - by0], 'arc': [arc_box[0] - bx0, arc_box[1] - by0], 'digit': [dg[0] - bx0, dg[1] - by0],
        'gears': [gb[0] - bx0, gb[1] - by0], 'lock': [lock_xy[0] - bx0, lock_xy[1] - by0], 'steam': [steam_xy[0] - bx0, steam_xy[1] - by0],
        'glow': [0, 0], 'vent': [VENT[0] - bx0, VENT[1] - by0],
        'bars': [[b[0] - bx0, b[1] - by0, b[2], b[3]] for b in (gem_bar(i) for i in range(5))],
    }
    pos = json.loads(json.dumps(pos, default=int))             # numpy 整数 → 普通整数（不然 manifest 写不出去）
    save('hud_gauge', base)
    for k, fr in parts.items():
        save(f'hud_gauge_{k}', fr)
    if manifest:
        write_manifest(base, parts, pos)
    return base, parts, pos


def write_manifest(base, parts, pos):
    import px_export_showroom as EX
    H, W = base.shape[:2]
    ent = [{'id': 'hud_px_gauge', 'type': 'image', 'path': 'art/ui/px/hud_gauge.png', 'width': W, 'height': H, 'displayHeight': H * 2,
            'origin': [0, 1], 'pixelArt': True, 'status': 'sample', **pos,
            'note': '档位表「A 剑格」外框 + 表盘 + 剑（静态，锚点左下贴屏幕）：护手两头卷曲、剑柄配重球、剑身、王冠火口、表圈尖刺铆钉、百合垂饰；'
                    '16 颗热量灯和剑脊 5 颗档位宝石都是灭的，表心留空。坐标（美术像素，相对本图左上）：cog / arc / digit / gears / lock / steam / glow = '
                    '各层左上角；bars = 5 颗宝石能亮的那块 [左, 上, 宽, 高]；vent = 王冠火口正中（火的底边中点）。'}]
    spec = {
        'cog': ('表后左上两只咬合的黄铜齿轮（大 11 齿 4 辐、小 7 齿 3 辐，反向转），24 帧一圈 = 各走 6 个齿，首尾接得上；每帧大齿轮转约 8°。代码每跳一格换一帧。', True),
        'arc': ('热量灯 34 帧：0–16 = 亮 0–16 颗（从表的左下顺时针，前 10 琥珀、11–13 橙、14–16 红），17–33 = 同样颗数全白。只画亮的灯。', False),
        'digit': ('档位数字 11 帧：1、1→2、2、2→3、3、3→4、4、4→5、5、锁死（红锁）、锁死闪（亮锁）。9×13 三像素粗、亮色 + 墨描边。', False),
        'gears': ('剑脊 5 颗档位宝石叠加 6 帧：亮 0–5 颗（琥珀 → 橙红），当前档那颗最亮、顶上一条白。', False),
        'plugs': ('没解锁的宝石 5 帧：第 i 帧只画第 i+1 颗被铁盖铆死。', False),
        'glow': ('外框烧红叠加 1 帧：贴着描边那层金属变暗红 / 橙、亮的边变琥珀、灯圈外沿一圈红。快过热时闪、锁死时常亮。', False),
        'steam': ('表两侧喷蒸汽 6 帧循环：左股往左上、右股往右上，每股 6 帧走完（冒出 → 长大 → 出洞碎开），两股错开 3 帧。', True),
        'lock': ('过热锁死 3 帧（落下 2 帧 + 扣住 1 帧，最后一帧停住）：一截铁链掉下来，最后两道链斜缠在剑身上压住宝石，中间挂一把红锁。', False),
    }
    for k, (note, loop) in spec.items():
        fr = parts[k]
        fh, fw = fr[0].shape[:2]
        e = {'id': f'hud_px_gauge_{k}', 'type': 'spritesheet', 'path': f'art/ui/px/hud_gauge_{k}.png', 'frameWidth': fw, 'frameHeight': fh,
             'frames': len(fr), 'displayHeight': fh * 2, 'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'note': note}
        if k == 'steam':
            e.update(fps=10, loop=True)
        if k == 'lock':
            e.update(fps=20, loop=False)
        ent.append(e)
    EX.upsert(ent)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'build':
        base_, parts_, pos_ = build('--manifest' in a)
        print('ok', base_.shape, {k: (len(v), v[0].shape[:2]) for k, v in parts_.items()}, pos_)
    elif a and a[0] == 'convert':
        for s in (int(x) for x in (a[1:] or ['300', '600'])):
            PR.step(f'gauge_a_pixelart_s{s}', 8, lambda s_, st: convert(st), s)
