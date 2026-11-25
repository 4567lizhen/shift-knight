"""左下角「档位 + 热量」表（2026-11-25 主线派活 ②，Jacky：「做一个热力条和档位的 UI……放在屏幕的左下角，
并且把这个热力值和档位融合起来，也是要像素画风，要直观炫酷，而且有创意」）。

    python tools/art/px_hud_gauge.py [--manifest]

全部代码逐像素画，布局对齐 src/data/hud.ts 的占位（圆表中心 (24,24)、灯从 135° 顺时针排到 405°）：
- hud_px_gauge        底板 84×48：黄铜表圈 + 深色玻璃表盘 + 16 颗灭着的灯 + 红区刷漆 + 表心滚筒窗 + 右上泄压阀；
                      右边一排 5 个台阶格子（全灭）+ 铁横档。（2026-11-25 Jacky 否了 H 型换挡槽：「一点也不直观」）
- hud_px_gauge_arc    热量灯 34 帧（0–16 颗亮；17–33 同样颗数、全白）。只画亮的灯。
- hud_px_gauge_digit  档位滚筒 14×16，11 帧：1、1→2、2、2→3、3、3→4、4、4→5、5、锁死、锁死闪。
- hud_px_gauge_gears  亮格叠加 34×28，6 帧（亮 0–5 格，当前档顶上一条近白）。
- hud_px_gauge_plugs  未解锁盖板叠加 34×28，5 帧（第 i 帧盖第 i+1 档）。
- hud_px_gauge_lock   过热卡扣 38×16，3 帧（落下 2 帧 + 扣住，横压在格子上）。
- hud_px_gauge_steam  泄压阀蒸汽 16×16，6 帧循环（逐帧画：冒出、长大、出洞、碎开）。
颜色：表和板只用 tools/art/px_palette.json；热量灯 / 锁的琥珀橙红白是玩法信号色（色板说明里留给代码画的那几种），和 hud.ts 一致。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '档位热量表'
PAL = json.loads((ROOT / 'tools' / 'art' / 'px_palette.json').read_text(encoding='utf-8'))


def hx(s):
    s = s.lstrip('#')
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)] + [255], np.uint8)


B = PAL['base']
INK, INK2, INK3 = (hx(c) for c in B['ink'])                       # 1e1517 33231f 4a3229
IRON = [hx(c) for c in B['iron']]                                 # 3d3a3a 575250 75706b 96908a b8b1a8 ddd5c8
BRASS = [hx(c) for c in B['brass']]                               # 6e5528 97773a c19d52 e2c27a
RUST = [hx(c) for c in B['rust']]                                 # 5c2f22 7d3f28 9e5532 b87447
LEATHER = [hx(c) for c in B['leather']]
HAIR = hx(B['hair'][0])                                           # e9e2d4
LAMPC = hx(PAL['prop_glow']['lamp'][0])                           # f7e2a0
# 玩法信号色（和 src/data/hud.ts 的 gauge.colors 一致；色板说明：热量的亮橙红、纯白留给信号用）
AMBER, ORANGE, RED = hx('#f4b446'), hx('#f8882c'), hx('#ee4c1e')
HOTLIGHT = hx('#ffeaa4')
WHITE = hx('#ffffff')
LOCKRED = hx('#c8341c')

W, H = 84, 48
CX, CY = 24.0, 24.0                    # 圆表中心（连续坐标：像素 k 占 [k, k+1)）
R_BEZEL, R_FACE, R_LAMP = 24.0, 20.6, 17.4
N_LAMP, A0, A1 = 16, 135.0, 405.0
ZONES = (10, 13)                       # 前 10 琥珀、11–13 橙、14–16 红
DIGIT_XY = (17, 16)                    # 滚筒窗左上（14×16）
# 右边一排 5 个档位格子（2026-11-25 Jacky 否了 H 槽：「一条直线代表你的档位……不要用这种车的这种档位」）
# 每格里面能亮的那块：左、上、宽、高；从左到右一格比一格高，底边对齐（像台阶）
BARS = [(50 + 7 * i, 42 - (6 + 5 * i), 4, 6 + 5 * i) for i in range(5)]
GEARS_XY = (49, 15)                    # 亮格 / 盖板叠加图（34×28）左上 = 那排格子外框的左上
GEARS_WH = (34, 28)
LOCK_XY = (47, 24)                     # 卡扣精灵（38×16）左上：扣住时横压在 5 个格子下半截
G_COL = ['#f4b446', '#f6a238', '#f8882c', '#f66a28', '#ee4c1e']
STEAM_XY = (32, -14)                   # 蒸汽精灵（16×16）左上：底边中点 (40, 2) 对准泄压阀出口
ARC_XY = (2, 2)                        # 热量灯精灵（44×44）左上


def blank(w, h):
    return np.zeros((h, w, 4), np.uint8)


def disc(w, h, cx, cy, r, ss=6):
    t = (np.arange(w * ss) + 0.5) / ss
    u = (np.arange(h * ss) + 0.5) / ss
    X, Y = np.meshgrid(t, u)
    return (((X - cx) ** 2 + (Y - cy) ** 2) <= r * r).reshape(h, ss, w, ss).mean((1, 3)) >= 0.5


def ring_out(mask):
    h, w = mask.shape
    P = np.pad(mask, 1)
    near = P[0:h, 1:w + 1] | P[2:h + 2, 1:w + 1] | P[1:h + 1, 0:w] | P[1:h + 1, 2:w + 2]
    return near & ~mask


def put(img, mask, col):
    img[mask] = col


def lamp_centers():
    out = []
    for i in range(N_LAMP):
        a = np.deg2rad(A0 + (A1 - A0) * i / (N_LAMP - 1))
        px = CX + R_LAMP * np.cos(a)
        py = CY + R_LAMP * np.sin(a)
        out.append((int(round(px - 0.5)), int(round(py - 0.5))))
    return out


def bulb(img, cx, cy, core, edge, hi=None):
    """3×3 灯泡：四角用 edge（看着圆），中间十字 core，左上一颗高光。"""
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            img[cy + dy, cx + dx] = edge if (dx and dy) else core
    if hi is not None:
        img[cy - 1, cx] = hi
        img[cy, cx - 1] = hi


# ───────────────────────── 底板 ─────────────────────────
def bars_base(img):
    """右边：一根铁横档（左端压在圆表下面，两块连成一体）+ 一排 5 个台阶格子：黄铜窄框、里面深色玻璃（灭着）。"""
    rail = np.zeros((H, W), bool)
    rail[43:46, 44:84] = True
    put(img, rail, IRON[1])
    img[43, 44:84] = IRON[2]
    img[45, 44:84] = IRON[0]
    put(img, ring_out(rail), INK)
    for x in (54, 68, 81):                                    # 横档上三颗铆钉
        img[44, x] = BRASS[3]
        img[44, x + 1] = BRASS[1]
    for (x, y, w, h) in BARS:
        fr = np.zeros((H, W), bool)
        fr[y - 1:y + h + 1, x - 1:x + w + 1] = True
        inner = np.zeros((H, W), bool)
        inner[y:y + h, x:x + w] = True
        put(img, fr & ~inner, BRASS[1])
        img[y - 1, x - 1:x + w + 1] = BRASS[2]                # 上沿、左沿受光
        img[y - 1:y + h + 1, x - 1] = BRASS[2]
        img[y + h, x - 1:x + w + 1] = BRASS[0]                # 下沿、右沿背光
        img[y - 1:y + h + 1, x + w] = BRASS[0]
        img[y - 1, x - 1] = BRASS[3]
        put(img, ring_out(fr) & ~rail, INK)
        put(img, inner, INK2)                                 # 灭着：深色玻璃
        img[y, x:x + w] = INK                                 # 框的唇压下来的一道影
        img[y + 1:y + h, x] = INK3                            # 左边一道淡反光
    return rail


def gauge(img):
    bez = disc(W, H, CX, CY, R_BEZEL)
    face = disc(W, H, CX, CY, R_FACE)
    ring = bez & ~face
    # 表圈：黄铜，按角度分明暗（左上亮、右下暗），外圈描边
    yy, xx = np.where(ring)
    for y, x in zip(yy, xx):
        a = np.arctan2(y + 0.5 - CY, x + 0.5 - CX)
        d = np.cos(a - np.deg2rad(-135))                         # 朝左上 = 1
        r = np.hypot(y + 0.5 - CY, x + 0.5 - CX)
        k = 3 if d > 0.55 else (2 if d > -0.1 else (1 if d > -0.7 else 0))
        if r < R_FACE + 1.0:                                     # 内沿压暗一级：表圈有厚度
            k = max(0, k - 1)
        img[y, x] = BRASS[k]
    put(img, ring_out(bez), INK)
    # 表圈铆钉（四个斜角）
    for ang in (225, 315, 45, 135):
        a = np.deg2rad(ang)
        x = int(round(CX + (R_BEZEL - 1.7) * np.cos(a) - 0.5))
        y = int(round(CY + (R_BEZEL - 1.7) * np.sin(a) - 0.5))
        img[y, x] = BRASS[3] if ang in (225,) else BRASS[2]
        img[y + 1, x + 1] = BRASS[0]
    # 表盘：深色玻璃，越往下越暗；左上一道弧形反光
    yy, xx = np.where(face)
    for y, x in zip(yy, xx):
        r = np.hypot(y + 0.5 - CY, x + 0.5 - CX)
        img[y, x] = INK2 if (y + 0.5 - CY) < -6 else INK
        if r > R_FACE - 1.0:
            img[y, x] = INK                                     # 贴着表圈一圈最暗：玻璃嵌进去
    # 红区刷漆：后 3 颗灯内侧 r≈14 一道暗红弧
    lc = lamp_centers()
    a_start = A0 + (A1 - A0) * (ZONES[1] - 0.5) / (N_LAMP - 1)
    for rr, col in ((14.4, RUST[2]), (13.5, RUST[1])):       # 两格宽：外沿亮一级
        for ang in np.arange(a_start, A1 + 5, 1.0):
            a = np.deg2rad(ang)
            x = int(round(CX + rr * np.cos(a) - 0.5))
            y = int(round(CY + rr * np.sin(a) - 0.5))
            img[y, x] = col
    # 灭着的灯
    for (x, y) in lc:
        bulb(img, x, y, INK3, INK2, hi=LEATHER[0])
    # 表心滚筒窗：黄铜窗框 + 深凹槽
    x0, y0 = DIGIT_XY
    fr = np.zeros((H, W), bool)
    fr[y0 - 1:y0 + 17, x0 - 1:x0 + 15] = True
    win = np.zeros((H, W), bool)
    win[y0:y0 + 16, x0:x0 + 14] = True
    put(img, fr & ~win, BRASS[1])
    img[y0 - 1, x0 - 1:x0 + 15] = BRASS[2]                      # 上沿亮
    img[y0 + 16, x0 - 1:x0 + 15] = BRASS[0]                     # 下沿暗
    put(img, ring_out(fr), INK)
    put(img, win, INK)
    # 泄压阀：表圈右上一根带法兰的短烟囱，出口在 (39–40, 1)
    valve = {(37, 5): BRASS[2], (38, 5): BRASS[3], (39, 5): BRASS[2], (40, 5): BRASS[1], (41, 5): BRASS[0], (42, 5): BRASS[0],
             (38, 4): IRON[3], (39, 4): IRON[4], (40, 4): IRON[2], (41, 4): IRON[1],
             (38, 3): IRON[3], (39, 3): IRON[4], (40, 3): IRON[2], (41, 3): IRON[1],
             (38, 2): IRON[4], (39, 2): INK, (40, 2): INK, (41, 2): IRON[2]}
    vm = np.zeros((H, W), bool)
    for (x, y), c in valve.items():
        img[y, x] = c
        vm[y, x] = True
    for yy, xx in zip(*np.where(ring_out(vm))):
        if img[yy, xx, 3] == 0:
            img[yy, xx] = INK
    return bez


def base_image():
    img = blank(W, H)
    bars_base(img)
    gauge(img)
    return img


# ───────────────────────── 热量灯 ─────────────────────────
def arc_frames():
    lc = lamp_centers()
    S = 44
    frames = []
    for white in (False, True):
        for n in range(N_LAMP + 1):
            f = blank(S, S)
            for i in range(n):
                x, y = lc[i][0] - ARC_XY[0], lc[i][1] - ARC_XY[1]
                if white:
                    bulb(f, x, y, WHITE, HOTLIGHT, hi=WHITE)
                elif i < ZONES[0]:
                    bulb(f, x, y, AMBER, BRASS[2], hi=HOTLIGHT)
                elif i < ZONES[1]:
                    bulb(f, x, y, ORANGE, RUST[3], hi=AMBER)
                else:
                    bulb(f, x, y, RED, RUST[2], hi=ORANGE)
            frames.append(f)
    return frames


# ───────────────────────── 档位滚筒 ─────────────────────────
BIG = {
    1: ['..##...', '.###...', '####...', '..##...', '..##...', '..##...', '..##...', '..##...', '..##...', '..##...', '######.'],
    2: ['.#####.', '##...##', '.....##', '.....##', '....##.', '...##..', '..##...', '.##....', '##.....', '##.....', '#######'],
    3: ['.#####.', '##...##', '.....##', '.....##', '..####.', '.....##', '.....##', '.....##', '##...##', '##...##', '.#####.'],
    4: ['....##.', '...###.', '..####.', '.##.##.', '##..##.', '##..##.', '#######', '#######', '....##.', '....##.', '....##.'],
    5: ['#######', '##.....', '##.....', '######.', '.....##', '.....##', '.....##', '.....##', '##...##', '##...##', '.#####.'],
}
LOCK_ICON = ['..####..', '.##..##.', '.#....#.', '.#....#.', '########', '###..###', '###..###', '####.###', '########']


def drum_face(lock=False):
    """滚筒的鼓面 14×16：深色，上下两行更暗（圆筒往里转），中间一道浅一级的高光带。"""
    f = blank(14, 16)
    f[:, :] = (RUST[0] if lock else INK2)
    f[0:2] = INK
    f[14:16] = INK
    f[2] = (RUST[1] if lock else INK3)
    f[13] = (RUST[0] if lock else INK)
    return f


def glyph(f, rows, x, y, col, shade=None):
    for j, r in enumerate(rows):
        yy = y + j
        if not (0 <= yy < f.shape[0]):
            continue
        for i, ch in enumerate(r):
            if ch == '#':
                c = shade if (shade is not None and j >= len(rows) - 3) else col
                f[yy, x + i] = c


def digit_frames():
    out = []
    for n in range(1, 6):
        f = drum_face()
        glyph(f, BIG[n], 3, 2, LAMPC, shade=BRASS[3])
        out.append(f)
        if n < 5:                                             # 往上滚到一半：上一个数字露下半截、下一个露上半截，中间一道接缝
            g = drum_face()
            glyph(g, BIG[n], 3, 2 - 8, LAMPC, shade=BRASS[3])
            glyph(g, BIG[n + 1], 3, 2 + 9, LAMPC, shade=BRASS[3])
            g[7:9] = INK
            out.append(g)
    lk = drum_face(lock=True)
    glyph(lk, LOCK_ICON, 3, 3, LOCKRED)
    for j, r in enumerate(LOCK_ICON):                         # 锁身左上一点亮
        pass
    lk[7, 4:10] = np.where((lk[7, 4:10] == LOCKRED).all(-1)[:, None], RED, lk[7, 4:10])
    out.append(lk)
    fl = blank(14, 16)
    fl[:, :] = LOCKRED
    fl[0:2] = RUST[1]
    fl[14:16] = RUST[1]
    glyph(fl, LOCK_ICON, 3, 3, HOTLIGHT)
    out.append(fl)
    return out


# ───────────────────────── 亮格、未解锁盖板、卡扣 ─────────────────────────
def mix(c, d, k):
    o = c.copy()
    o[:3] = (c[:3].astype(float) * (1 - k) + d[:3].astype(float) * k).astype(np.uint8)
    return o


def gears_frames():
    """亮格叠加 6 帧：第 k 帧亮前 k 格（琥珀 → 橙 → 橙红，一格比一格热）；第 k 格是当前档，顶上一条近白、左边更亮。"""
    out = []
    gx, gy = GEARS_XY
    for k in range(6):
        f = blank(*GEARS_WH)
        for i in range(k):
            x, y, w, h = BARS[i]
            x, y = x - gx, y - gy
            c = hx(G_COL[i])
            f[y:y + h, x:x + w] = c
            f[y:y + h, x] = mix(c, HOTLIGHT, 0.45)              # 左边受光
            f[y + h - 1, x:x + w] = mix(c, INK, 0.25)           # 底下一行压暗
            f[y, x:x + w] = mix(c, HOTLIGHT, 0.5)
            if i == k - 1:                                      # 当前档：顶上一条近白、左边更亮
                f[y, x:x + w] = HOTLIGHT
                f[y + 1, x:x + w] = mix(c, HOTLIGHT, 0.6)
                f[y:y + h, x] = mix(c, HOTLIGHT, 0.7)
        out.append(f)
    return out


def plugs_frames():
    """未解锁盖板 5 帧：第 i 帧只画第 i+1 档那一格被一块铁板铆死（上下两颗黄铜铆钉、高的格子中间一道压条）。"""
    out = []
    gx, gy = GEARS_XY
    for i in range(5):
        f = blank(*GEARS_WH)
        x, y, w, h = BARS[i]
        x, y = x - gx, y - gy
        f[y:y + h, x:x + w] = IRON[1]
        f[y, x:x + w] = IRON[3]
        f[y:y + h, x] = IRON[2]
        f[y + h - 1, x:x + w] = IRON[0]
        f[y:y + h, x + w - 1] = IRON[0]
        for (rx, ry) in ((x + 1, y + 1), (x + w - 2, y + h - 2)):
            f[ry, rx] = BRASS[3]
        if h >= 9:
            mid = y + h // 2
            f[mid, x:x + w] = INK2
            f[mid - 1, x + 1:x + w - 1] = IRON[2]
        out.append(f)
    return out


def lock_frames(width=38, tops=(1, 5, 8)):
    """卡扣：一根横的铁闩，黄铜端头、红黑斜条纹；第 0 帧在上面、第 1 帧往下掉（上方拖残影线）、
    第 2 帧扣住（横压在 5 个格子的下半截、闩身压扁一格、两头钩子往下扎、两侧各崩一颗火星）。"""
    out = []
    for t, top in enumerate(tops):
        f = blank(width, 16)
        h = 6 if t < 2 else 5
        y0 = top + (6 - h)
        m = np.zeros((16, width), bool)
        m[y0:y0 + h, 1:width - 1] = True
        put(f, m, IRON[1])
        for yy in range(y0, y0 + h):
            for xx in range(4, width - 4):
                f[yy, xx] = LOCKRED if ((xx - yy) // 3) % 2 == 0 else INK2
        f[y0, 4:width - 4] = np.where((f[y0, 4:width - 4] == LOCKRED).all(-1)[:, None], RED, IRON[2])
        for xx in (1, 2, 3, width - 4, width - 3, width - 2):    # 黄铜端头
            f[y0:y0 + h, xx] = BRASS[1]
            f[y0, xx] = BRASS[3]
            f[y0 + h - 1, xx] = BRASS[0]
        if t == 2:
            for xx in (2, width - 3):
                f[y0 + h:y0 + h + 2, xx] = BRASS[0]
                m[y0 + h:y0 + h + 2, xx] = True
        put(f, ring_out(m), INK)
        if t == 1:
            for xx in range(6, width - 5, 4):
                if y0 - 2 >= 0:
                    f[y0 - 2, xx] = IRON[3]
                if y0 - 3 >= 0:
                    f[y0 - 3, xx + 2] = IRON[2]
        if t == 2:
            f[y0 + h - 1, 0] = HOTLIGHT
            f[y0 + h - 1, width - 1] = HOTLIGHT
        out.append(f)
    return out


# ───────────────────────── 蒸汽 ─────────────────────────
def puff(f, p, x0=8.0, drift=0.35, k=1.0):
    """一团蒸汽的第 p 帧（0–5）：往上升、变大；第 3 帧起出洞，第 4 帧碎成两三块，第 5 帧只剩几缕。"""
    y = 14.2 - 2.5 * p
    r = (1.3 + 0.62 * p) * k
    dx = drift * p                                             # 一团往右飘、一团往左飘
    if p <= 3:
        blobs = [(x0 + dx, y, r), (x0 + dx - r * 0.55, y + r * 0.35, r * 0.7), (x0 + dx + r * 0.6, y + r * 0.25, r * 0.65)]
    elif p == 4:
        blobs = [(x0 + dx - 2.6, y + 0.5, 1.9), (x0 + dx + 2.4, y, 2.1), (x0 + dx, y - 1.6, 1.2)]
    else:
        blobs = [(x0 + dx - 3.6, y + 1.0, 1.0), (x0 + dx + 3.3, y + 0.4, 1.1), (x0 + dx, y - 0.6, 0.7)]
    m = np.zeros((16, 16), bool)
    core = np.zeros((16, 16), bool)
    for (bx, by, br) in blobs:
        if by + br < -0.5:
            continue
        m |= disc(16, 16, bx, by, br, ss=4)
        core |= disc(16, 16, bx - 0.4, by - 0.4, br * 0.55, ss=4)
    if p >= 3:                                                 # 出洞：团里按棋盘挖几格，越往后越多
        yy, xx = np.where(m)
        for y_, x_ in zip(yy, xx):
            if (x_ * 3 + y_ * 5 + p) % (7 if p == 3 else 4) == 0:
                m[y_, x_] = False
                core[y_, x_] = False
    P = np.pad(m, 1)
    yy, xx = np.where(m)
    for y_, x_ in zip(yy, xx):
        if f[y_, x_, 3] and (f[y_, x_] == HAIR).all():
            continue
        dark = (not P[y_ + 2, x_ + 1]) or (not P[y_ + 1, x_ + 2])
        f[y_, x_] = HAIR if core[y_, x_] else (IRON[3] if dark else IRON[4])


def steam_frames():
    """6 帧循环：每团 6 帧走完，每 3 帧冒一团新的（第 t 帧 = 相位 t 的 A 团 + 相位 t+3 的 B 团），首尾接得上。"""
    out = []
    for t in range(6):
        f = blank(16, 16)
        pa, pb = t, (t + 3) % 6                                # A 团大、往右飘；B 团小一圈、往左飘：第 t 帧和第 t+3 帧不一样
        for p, kw in sorted(((pa, dict(x0=8.0, drift=0.35, k=1.0)), (pb, dict(x0=7.6, drift=-0.3, k=0.85))), key=lambda z: -z[0]):
            puff(f, p, **kw)
        out.append(f)
    return out


# ───────────────────────── 导出 ─────────────────────────
def save_sheet(name, frames):
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.concatenate(frames, axis=1)).save(OUT / f'{name}.png')


def build():
    base = base_image()
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(base).save(OUT / 'hud_gauge.png')
    parts = {'arc': arc_frames(), 'digit': digit_frames(), 'gears': gears_frames(), 'plugs': plugs_frames(),
             'lock': lock_frames(), 'steam': steam_frames()}
    for old in ('hud_gauge_knob.png', 'hud_gauge_plug.png'):     # H 槽版的球头、堵头：Jacky 否了，丢掉
        if (OUT / old).exists():
            (OUT / old).unlink()
    for k, fr in parts.items():
        save_sheet(f'hud_gauge_{k}', fr)
    return base, parts


def manifest(parts):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import px_export_showroom as EX
    common = {'type': 'spritesheet', 'pixelArt': True, 'status': 'sample'}
    ent = [{
        'id': 'hud_px_gauge', 'type': 'image', 'path': 'art/ui/px/hud_gauge.png', 'width': W, 'height': H, 'displayHeight': H * 2, 'origin': [0, 1],
        'pixelArt': True, 'status': 'sample',
        'arc': list(ARC_XY), 'digit': list(DIGIT_XY), 'gears': list(GEARS_XY), 'bars': [list(b) for b in BARS],
        'lock': list(LOCK_XY), 'steam': list(STEAM_XY), 'dial': {'cx': CX, 'cy': CY, 'r': R_LAMP, 'startDeg': A0, 'endDeg': A1},
        'note': '左下角档位 + 热量表底板（美术像素，锚点 [0,1] 贴屏幕左下）。左边圆表（16 颗灯全灭、红区刷漆、表心滚筒窗、右上泄压阀），'
                '右边一排 5 个台阶格子（全灭）+ 底下一根铁横档。坐标都相对这张图左上角：arc / digit / gears / lock / steam = 那张精灵的左上角'
                '（steam 的 y 是负的，蒸汽冒到底板上面）；bars = 5 个格子里能亮的那块 [左, 上, 宽, 高]（代码按它画蓄力时从下往上涨的填充）。'}]
    specs = {
        'arc': (44, 44, '热量灯 34 帧：第 0–16 帧 = 亮 0–16 颗（前 10 琥珀、11–13 橙、14–16 红）；第 17–33 帧 = 同样颗数、全白（快过热时和正常帧交替闪）。只画亮的灯，放在底板的 arc 坐标。'),
        'digit': (14, 16, '档位滚筒 11 帧：1、1→2 半、2、2→3 半、3、3→4 半、4、4→5 半、5、锁死（红锁头）、锁死闪（红底亮锁头）。放在底板的 digit 坐标。'),
        'gears': (GEARS_WH[0], GEARS_WH[1], '档位亮格叠加 6 帧：第 0–5 帧 = 亮 0–5 格（琥珀 #f4b446 → #f6a238 → #f8882c → #f66a28 → 橙红 #ee4c1e），'
                  '最右边亮着的那格（当前档）顶上一条近白、左边更亮。只画亮着的格子，其余透明。放在底板的 gears 坐标。'),
        'plugs': (GEARS_WH[0], GEARS_WH[1], '未解锁盖板叠加 5 帧：第 i 帧只画第 i+1 档那一格被铁板铆死（上下两颗黄铜铆钉、高的格子中间一道压条），其余透明。'
                  '代码对每个没解锁的档位各叠一帧。放在底板的 gears 坐标。'),
        'lock': (38, 16, '过热卡扣 3 帧（落下 2 帧 + 扣住 1 帧，最后一帧停住）：红黑条纹铁闩横压在 5 个格子的下半截。放在底板的 lock 坐标。'),
        'steam': (16, 16, '泄压阀蒸汽 6 帧循环（逐帧画：冒出、长大、出洞、碎开，出口一直有一小团）。放在底板的 steam 坐标，底边中点 = 阀口。'),
    }
    for k, (fw, fh, note) in specs.items():
        e = dict(common, id=f'hud_px_gauge_{k}', path=f'art/ui/px/hud_gauge_{k}.png', frameWidth=fw, frameHeight=fh, displayHeight=fh * 2,
                 frames=len(parts[k]), origin=[0, 0], note=note)
        if k == 'steam':
            e.update(fps=10, loop=True)
        if k == 'lock':
            e.update(fps=20, loop=False)
        ent.append(e)
    # 2026-11-25 主线：整套先停、先出样图给 Jacky 挑；底板和格子叠加撤掉，只留 arc / digit / lock / steam 备用
    ent = [e for e in ent if e['id'] in ('hud_px_gauge_arc', 'hud_px_gauge_digit', 'hud_px_gauge_lock', 'hud_px_gauge_steam')]
    EX.upsert(ent)
    # H 槽版登记过的球头、堵头：从 manifest 里删掉
    m = json.loads(EX.MANIFEST.read_text(encoding='utf-8'))
    drop = {'hud_px_gauge_knob', 'hud_px_gauge_plug', 'hud_px_gauge', 'hud_px_gauge_gears', 'hud_px_gauge_plugs'}
    if any(a['id'] in drop for a in m['assets']):
        m['assets'] = [a for a in m['assets'] if a['id'] not in drop]
        with open(EX.MANIFEST, 'w', encoding='utf-8') as fh:
            fh.write('{\n  "version": 1,\n  "assets": [\n')
            fh.write(',\n'.join('    ' + json.dumps(a, ensure_ascii=False) for a in m['assets']))
            fh.write('\n  ]\n}\n')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    base, parts = build()
    if '--manifest' in sys.argv:
        manifest(parts)
    print('ok', {k: len(v) for k, v in parts.items()})
