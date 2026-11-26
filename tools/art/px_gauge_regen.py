"""档位热量表（剑格版）整套重新生成（2026-11-25，Jacky 五点 + 主线派活；「越补越乱」→ 以现图为参考重新生成，不在原图上补）。

    python tools/art/px_gauge_regen.py convert          # Codex 重画的整块表（raw/art/concept/hud/regen/gauge_regen_1.png）按表盘对位 → PixelLab 转原生像素（1 次）
    python tools/art/px_gauge_regen.py build [--manifest] # 外框 + 剑 8 帧 + 亮光 + 烧红边 + 齿轮（垫底板）+ 锁死动画 → 自检 + 登记

做法：
- Codex 照现在这块表（和第一版 b838683 的剑身颜色）重画一整张干净的大图，Jacky 那几点一次画对：配重球闭合、三根卷须用带铆钉的黄铜卡箍和花丝焊实在表圈上、
  外框里没有透空、剑身是暖青铜灰钢 + 黄铜刃口 + 中间黄铜镶条。
- 按 Codex 图里的表盘圆心和灯座圈半径对位、缩放（0.0815），放进 150×72 的白底画布，PixelLab image-to-pixelart 整张转成原生像素。
  这样表盘、16 颗灯、5 颗宝石、齿轮、王冠火口都落回原来的坐标，各层（cog / arc / digit / gears / plugs / steam / muzzle / cog_hot）不用动。
- 本地：从外面往里灌掉白底；表面玻璃、灯座圈、宝石脊照旧按坐标画（和灯、宝石叠加层逐格对得上）；左上齿轮那块挖空给后面的齿轮层，
  齿轮层每帧垫一块暗铁底板（原来齿缝透到游戏画面，Jacky 说的「左上一堆镂空」）。剑身拆出去做剑变枪 8 帧，张开后露出来的机关、撑杆、枪管改成暖青铜钢（原来是中性灰铁）。
- 锁死动画（新）：剑已经变回剑，一条铁链从左上甩进来 → 从护手往剑尖一圈圈缠（前面压着剑、后面那半圈被剑挡住）→ 两头在剑身中间合拢，一把红锁扣上、溅火星 → 停在锁住的样子（链子盖住 5 颗宝石）。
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
import px_gauge_a as GA  # noqa: E402
import px_production as PR  # noqa: E402
import px_village as V  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'raw' / 'art' / 'concept' / 'hud' / 'regen' / 'gauge_regen_1.png'
RAW = ROOT / 'raw' / 'art' / 'concept' / 'hud' / 'regen'
OUT = GA.OUT
REVIEW = GA.REVIEW
hx = GA.hx

# Codex 图里量的：表盘圆心、缩放（灯座圈半径 210 → 17.6 美术像素附近；剑尖、齿轮、宝石间距都对得上）
DIAL_SRC = (634.0, 450.0)
S = 0.0815
CROP = (23, 27)                         # 172×100 坐标系里，导出的 126×72 底图的左上角（和原来一样，坐标不变）
CANVAS = (150, 72)                      # 转像素的画布（裁好的坐标系，剑尖伸到 124）
DIAL_CROP = (GA.CX - CROP[0], GA.CY - CROP[1])
K = 8                                   # 输入图放大倍数

# 暖青铜钢（剑身张开后露出来的机关、撑杆、枪管用；从外框自己的色里挑，第一版剑身那种）
WSTEEL = [hx('#2e201a'), hx('#4a3a30'), hx('#6b5546'), hx('#8f7660'), hx('#b39a7e')]
WBRASS = [hx('#5c3f1e'), hx('#8a6a2e'), hx('#b38a3e'), hx('#d8b45a')]
INK = hx('#24170f')


# ───────────────────────── 转像素 ─────────────────────────
def prepare_input():
    src = Image.open(SRC).convert('RGB')
    a = np.asarray(src)
    bg = V.white_bg(a)
    big = Image.new('RGB', (CANVAS[0] * K, CANVAS[1] * K), (255, 255, 255))
    s = S * K
    im = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    m = Image.fromarray((~bg * 255).astype(np.uint8)).resize(im.size, Image.LANCZOS)
    ox = int(round(DIAL_CROP[0] * K - DIAL_SRC[0] * s))
    oy = int(round(DIAL_CROP[1] * K - DIAL_SRC[1] * s))
    big.paste(im, (ox, oy), m)
    return big


def convert(strength=350, seed=71):
    big = prepare_input()
    RAW.mkdir(parents=True, exist_ok=True)
    big.save(RAW / 'regen_input.png')
    buf = io.BytesIO()
    big.save(buf, 'PNG')
    body = {'image': {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}, 'image_size': {'width': big.width, 'height': big.height},
            'output_size': {'width': CANVAS[0], 'height': CANVAS[1]}, 'fixer': True, 'init_image_strength': strength, 'seed': seed}
    r = P.call('POST', '/image-to-pixelart', body, timeout=300)
    P.log_usage('/image-to-pixelart', {'strength': strength, 'out': list(CANVAS)}, {k: v for k, v in r.items() if k != 'image'}, f'档位表重做 原生像素（强度 {strength}）')
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        r = j.get('last_response') or {}
    img = r.get('image') or (r.get('images') or [None])[0]
    data = img.get('base64') if isinstance(img, dict) else img
    out = RAW / f'regen_px_s{strength}_{seed}.png'
    Image.open(io.BytesIO(base64.b64decode(data))).save(out)
    print('  →', out.name, flush=True)
    return {'out': out.name}


# ───────────────────────── 拼装 ─────────────────────────
PICK = 'regen_px_s850_71.png'


def keyed_canvas():
    """转出来的 150×72：白底从外往里灌掉；贴着透明、又浅又不带色的点剥两层；≤2 像素的孤块去掉。返回 RGBA（还在 150×72 画布上）。"""
    a = np.asarray(Image.open(RAW / PICK).convert('RGBA')).copy()
    bg = V.white_bg(a[..., :3], lo=200, sat=45)
    a[bg] = 0
    for _ in range(2):
        m = a[..., 3] > 0
        P_ = np.pad(m, 1)
        H, W = m.shape
        edge = m & ~(P_[0:H, 1:W + 1] & P_[2:H + 2, 1:W + 1] & P_[1:H + 1, 0:W] & P_[1:H + 1, 2:W + 2])
        c = a[..., :3].astype(int)
        a[edge & (c.min(-1) > 175) & (np.ptp(c, -1) < 50)] = 0
    for _ in range(2):                                          # 外沿发白 / 发粉的毛边（白底残留）：贴着透明、亮度高的点剥掉
        m = a[..., 3] > 0
        P_ = np.pad(m, 1)
        H, W = m.shape
        edge = m & ~(P_[0:H, 1:W + 1] & P_[2:H + 2, 1:W + 1] & P_[1:H + 1, 0:W] & P_[1:H + 1, 2:W + 2])
        c = a[..., :3].astype(int)
        a[edge & (c.min(-1) > 140)] = 0
    lab, k = V._label8(a[..., 3] > 0)
    for i in range(1, k + 1):
        if (lab == i).sum() <= 2:
            a[lab == i] = 0
    return a


def ink_rim(a):
    """描边：最外一圈（挨着透明的格）不是深色的改成墨色，轮廓不往外长。"""
    m = a[..., 3] > 0
    H, W = m.shape
    P_ = np.pad(m, 1)
    edge = m & ~(P_[0:H, 1:W + 1] & P_[2:H + 2, 1:W + 1] & P_[1:H + 1, 0:W] & P_[1:H + 1, 2:W + 2])
    L = a[..., :3].astype(int).mean(-1)
    out = a.copy()
    out[edge & (L > 62)] = INK
    return out


def quantize(a, n=48):
    """锁色板：只用这张图自己的颜色（中位切分 n 色），不套全局色板（全局色板里的铁是中性灰，剑身会被拉成冷灰）。"""
    m = a[..., 3] > 0
    px = a[m][:, :3]
    q = Image.fromarray(px.reshape(1, -1, 3)).quantize(colors=n, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:n * 3], np.uint8).reshape(-1, 3)
    idx = np.asarray(q).reshape(-1)
    out = a.copy()
    out[m, :3] = pal[idx]
    return out


def frame_regen():
    """150×72 的新外框放进 172×100（左上 (23,27)），再照原来的坐标画表面玻璃、灯座圈、宝石脊，挖掉左上齿轮那块。
    返回 (img172, 挖掉的齿轮区, 挖之前不透明的地方)。"""
    a = ink_rim(quantize(keyed_canvas()))
    img = np.zeros((100, 172, 4), np.uint8)
    img[CROP[1]:CROP[1] + CANVAS[1], CROP[0]:CROP[0] + CANVAS[0]] = a[:, :min(CANVAS[0], 172 - CROP[0])]
    opaque0 = img[..., 3] > 0
    H, W = img.shape[:2]
    yy, xx = np.mgrid[:H, :W] + 0.5
    r_dial = np.hypot(xx - GA.CX, yy - GA.CY)
    G1, G2 = GA.G1, GA.G2
    gmask = (np.hypot(xx - G1['c'][0], yy - G1['c'][1]) <= G1['rp'] + 2.6) | (np.hypot(xx - G2['c'][0], yy - G2['c'][1]) <= G2['rp'] + 2.4)
    crown = (xx >= 69) & (xx <= 87) & (yy < 47)
    grip = yy > 58
    erase = gmask & (r_dial > 24.2) & ~crown & ~grip
    img[erase] = 0
    face = r_dial <= GA.R_FACE
    img[face] = GA.INK
    img[face & (yy < GA.CY - 5)] = GA.INK2
    for t in range(-9, 10):
        x, y = int(GA.CX - 6 + t * 0.5 - 0.5), int(GA.CY - 9 + t)
        if 0 <= y < H and face[y, x] and abs(t) < 6:
            img[y, x] = GA.INK3
    band = (r_dial > GA.R_FACE) & (r_dial <= GA.R_LAMP + 2.4)
    img[band] = GA.INK2
    img[band & (r_dial > GA.R_LAMP + 1.6)] = GA.IRON[0]
    img[band & (r_dial <= GA.R_FACE + 0.9)] = GA.INK
    for (x, y) in GA.lamp_centers():
        GA.socket(img, x, y)
    gy, gx = GA.GEM_Y, GA.GEM_X
    img[gy - 2:gy + 4, gx[0] - 3:gx[-1] + 5] = WBRASS[1]
    img[gy - 2, gx[0] - 3:gx[-1] + 5] = WBRASS[0]
    img[gy + 3, gx[0] - 3:gx[-1] + 5] = WBRASS[2]
    for x in gx:
        GA.gem(img, x, gy, GA.INK2, GA.INK, hi=GA.INK3)
    return img, erase, opaque0


def barrel_img(H, W, length):
    """枪管（暖青铜钢 + 黄铜箍 + 黄铜枪口），几何和原来一样。"""
    f = np.zeros((H, W, 4), np.uint8)
    if length <= 0:
        return f
    x0 = GA.SPINE[2] + 1
    x1 = x0 + length
    rows = {39: WSTEEL[4], 40: WSTEEL[3], 41: WSTEEL[2], 42: WSTEEL[1]}
    m = np.zeros((H, W), bool)
    for x in range(x0, min(W, x1)):
        for y, c in rows.items():
            f[y, x] = c
            m[y, x] = True
        if (x - x0) % 4 == 3:
            f[39, x], f[40, x], f[41, x], f[42, x] = WBRASS[3], WBRASS[2], WBRASS[1], WBRASS[0]
    if length >= 6:
        for x in range(x1, min(W, x1 + GA.MUZZLE_LEN)):
            for y in range(37, 45):
                f[y, x] = WBRASS[3] if y == 37 else (WBRASS[2] if y < 40 else (WBRASS[1] if y < 43 else WBRASS[0]))
                m[y, x] = True
        ex = min(W - 1, x1 + GA.MUZZLE_LEN - 1)
        f[38:44, ex] = WBRASS[3]
        f[39:43, ex - 1:ex + 1] = INK
        f[39, ex - 1:ex + 1] = GA.INK2
    f[GA.ring_out(m) & (f[..., 3] == 0)] = INK
    return f


def gap_fill(f, u, lo):
    """张开后刃和脊之间露出来的空当：暖青铜钢机关（每 3 列一道亮一点的竖肋），贴着上刃的那一行压暗。"""
    H, W = f.shape[:2]
    sx0, sy0, sx1, sy1 = GA.SPINE
    m = np.zeros((H, W), bool)
    for x in range(GA.BLADE_X0, min(W, GA.BLADE_X1 + 3)):
        cu = np.where(u[:, x, 3] > 0)[0]
        cl = np.where(lo[:, x, 3] > 0)[0]
        if not len(cu) or not len(cl):
            continue
        ub, lt = cu.max(), cl.min()
        spans = [(ub + 1, sy0 - 1), (sy1 + 1, lt - 1)] if x <= sx1 else [(ub + 1, lt - 1)]
        for y0, y1 in spans:
            for y in range(y0, y1 + 1):
                if f[y, x, 3]:
                    continue
                c = WSTEEL[2] if (x - GA.BLADE_X0) % 3 == 0 else WSTEEL[1]
                if y == y0 and y0 == ub + 1:
                    c = WSTEEL[0]
                f[y, x] = c
                m[y, x] = True
    return m


def blade_frames(U, Lo):
    H, W0 = U.shape[:2]
    x0, y0, x1, y1 = GA.BLADE_BOX
    W = max(W0, x1)
    U = np.concatenate([U, np.zeros((H, W - W0, 4), np.uint8)], axis=1)
    Lo = np.concatenate([Lo, np.zeros((H, W - W0, 4), np.uint8)], axis=1)
    out = []
    for t in range(len(GA.LIFT)):
        f = np.zeros((H, W, 4), np.uint8)
        lift = GA.LIFT[t]
        u = GA.shear(U, lift, -1)
        lo = GA.shear(Lo, lift, +1)
        sh = GA.SHIFT[t]
        if sh:
            u = np.roll(u, -sh, axis=0)
            lo = np.roll(lo, sh, axis=0)
        bar = barrel_img(H, W, GA.BARREL[t])
        for part in (u, lo):
            f[part[..., 3] > 0] = part[part[..., 3] > 0]
        gap = gap_fill(f, u, lo)
        f[bar[..., 3] > 0] = bar[bar[..., 3] > 0]
        for part in (u, lo):
            f[part[..., 3] > 0] = part[part[..., 3] > 0]
        if lift >= 3:
            for sx in (100, 112):
                k = (sx - GA.HINGE_X) / (GA.BLADE_X1 - GA.HINGE_X)
                d = int(round(lift * k)) + GA.SHIFT[t]
                for y_top, y_bot in ((GA.SPINE[1] - d + 1, GA.SPINE[1] - 1), (GA.SPINE[3] + 1, GA.SPINE[3] + d - 1)):
                    for y in range(y_top, y_bot + 1):
                        if gap[y, sx]:
                            f[y, sx] = WSTEEL[4] if (y % 2) else WSTEEL[3]
                            for xx in (sx - 1, sx + 1):
                                if gap[y, xx]:
                                    f[y, xx] = INK
        out.append(f[y0:y1, x0:x1].copy())
    return out


def glint_frames(U, Lo):
    """挥剑亮光：几何和原来一样，只是认描边改成按亮度（新剑身的描边是深棕，不是纯墨色）。"""
    blade = np.zeros_like(U)
    for part in (U, Lo):
        blade[part[..., 3] > 0] = part[part[..., 3] > 0]
    al = blade[..., 3] > 0
    L = blade[..., :3].astype(int).mean(-1)
    metal = al & (L > 70)
    H, W = al.shape
    yy, xx = np.mgrid[:H, :W]
    x0, y0, x1, y1 = GA.GLINT_BOX
    plan = [(90, 9, 1.0), (101, 12, 1.0), (111, 9, 0.7), (119, 6, 0.45), (None, 0, 0)]
    out = []
    for (pos, half, k) in plan:
        f = np.zeros((H, W, 4), np.uint8)
        if pos is not None:
            band = np.abs((xx - pos) + (yy - 39) * 0.6)
            core = metal & (band <= half * 0.35)
            soft = metal & (band <= half) & ~core
            f[soft] = GA.HOT if k > 0.6 else GA.AMBER
            f[core] = GA.WHITE if k > 0.6 else GA.HOT
        else:
            tx, ty = GA.BLADE_X1 - 1, 39
            for (dx, dy, c) in ((0, 0, GA.WHITE), (1, 0, GA.HOT), (-1, 0, GA.HOT), (0, 1, GA.HOT), (0, -1, GA.HOT), (2, 0, GA.AMBER), (0, -2, GA.AMBER), (0, 2, GA.AMBER)):
                if 0 <= ty + dy < H and 0 <= tx + dx < W:
                    f[ty + dy, tx + dx] = c
        out.append(f[y0:y1, x0:x1].copy())
    return out


def glow_frame(img):
    """外框烧红：最外那圈描边（深）里面紧挨着的一层金属，按原来亮暗染 暗红 / 橙 / 琥珀；灯圈外唇一圈红。描边按亮度认。"""
    al = img[..., 3] > 0
    L = img[..., :3].astype(int).mean(-1)
    H, W = al.shape
    out = ~al
    Po = np.pad(out, 1, constant_values=True)
    near_out = Po[0:H, 1:W + 1] | Po[2:H + 2, 1:W + 1] | Po[1:H + 1, 0:W] | Po[1:H + 1, 2:W + 2]
    rim = al & near_out & (L < 75)
    shell = out | rim
    Ps = np.pad(shell, 1, constant_values=True)
    near = Ps[0:H, 1:W + 1] | Ps[2:H + 2, 1:W + 1] | Ps[1:H + 1, 0:W] | Ps[1:H + 1, 2:W + 2]
    edge = al & ~rim & near & (L > 60)
    f = np.zeros_like(img)
    f[edge] = GA.RUST[3]
    f[edge & (L > 105)] = GA.ORANGE
    f[edge & (L > 150)] = GA.AMBER
    yy, xx = np.mgrid[:H, :W] + 0.5
    r_dial = np.hypot(xx + CROP[0] - GA.CX, yy + CROP[1] - GA.CY)
    f[(r_dial > GA.R_LAMP + 1.6) & (r_dial <= GA.R_LAMP + 2.4) & al] = GA.RED
    return f


def cog_with_plate(cog_box, plate172):
    """齿轮层每帧垫一块暗铁底板：挖掉的齿轮区里、原来画着东西的地方（不含伸到外框外面的齿）。齿轮照原来的几何逐帧画在底板上面。"""
    x0, y0, x1, y1 = cog_box
    plate = plate172[y0:y1, x0:x1]
    fr = GA.cog_frames(cog_box)
    Hd, Wd = plate.shape
    yy, xx = np.mgrid[:Hd, :Wd] + 0.5
    c1 = (GA.G1['c'][0] - x0, GA.G1['c'][1] - y0)
    base = np.zeros((Hd, Wd, 4), np.uint8)
    base[plate] = WSTEEL[0]
    d = (xx - c1[0]) + (yy - c1[1])
    base[plate & (d < -6)] = WSTEEL[1]                                  # 左上受光一点
    ring = plate & GA.ring_out(~plate) if False else None
    out = []
    for f in fr:
        g = base.copy()
        g[f[..., 3] > 0] = f[f[..., 3] > 0]
        out.append(g)
    return out


# ───────────────────────── 轮廓自检 ─────────────────────────
def label4(m):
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
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy_ + dy, cx_ + dx
                        if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not lab[ny, nx]:
                            lab[ny, nx] = k
                            st.append((ny, nx))
    return lab, k


def silhouette_report(comp):
    """comp：外框 + 齿轮第 0 帧 + 剑第 0 帧叠好的 RGBA。返回各项数字和问题点的掩码。"""
    al = comp[..., 3] > 0
    H, W = al.shape
    # ① 封闭透空：透明、又不和外面（画布四边，4 连通走透明格）连着的
    outside = np.zeros_like(al)
    tr = ~al
    st = [(y, x) for y in range(H) for x in (0, W - 1) if tr[y, x]] + [(y, x) for x in range(W) for y in (0, H - 1) if tr[y, x]]
    for (y, x) in st:
        outside[y, x] = True
    while st:
        y, x = st.pop()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < H and 0 <= nx < W and tr[ny, nx] and not outside[ny, nx]:
                outside[ny, nx] = True
                st.append((ny, nx))
    holes = tr & ~outside
    # ② 4 连通的块
    lab, k = label4(al)
    sizes = sorted([(lab == i).sum() for i in range(1, k + 1)], reverse=True)
    # ③ 孤立像素（上下左右都没有不透明邻居）
    P_ = np.pad(al, 1)
    nb = P_[0:H, 1:W + 1].astype(int) + P_[2:H + 2, 1:W + 1] + P_[1:H + 1, 0:W] + P_[1:H + 1, 2:W + 2]
    lone = al & (nb == 0)
    # ④ 细脖子：3×3 开运算（腐蚀再膨胀）以后，主体之外还剩下的大块 = 只靠不到 3 格宽的地方连着
    er = al.copy()
    Pe = np.pad(al, 1)
    er = np.ones_like(al)
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            er &= Pe[dy:dy + H, dx:dx + W]
    op = V._dilate8(er)
    lab2, k2 = label4(op)
    s2 = sorted([((lab2 == i).sum(), i) for i in range(1, k2 + 1)], reverse=True)
    weak = np.zeros_like(al)
    for n_, i in s2[1:]:
        if n_ >= 6:
            weak |= lab2 == i
    return dict(holes=int(holes.sum()), parts4=k, part_sizes=sizes[:4], lone=int(lone.sum()), weak_parts=[n_ for n_, i in s2[1:] if n_ >= 6]), holes, lone, weak


# ───────────────────────── 锁死动画（新，12 帧 16 fps，一次性，停在最后一帧；解锁 = 代码倒着播） ─────────────────────────
LOCK_POS = (30, 0)              # 精灵左上（裁好的底图坐标）
LOCK_WH = (100, 64)
CHAIN = dict(hi=hx('#c8955a'), lit=hx('#5c4636'), mid=hx('#3e2f26'), dk=hx('#261b15'), link=hx('#2a1e18'), ink=hx('#140c08'))   # 深铁 + 链环上一点青铜高光（和外框一套色；第一版太浅，贴在暖色剑身上像花纹）
PAD = dict(body=hx('#c8341c'), body_hi=hx('#ee6a48'), body_dk=hx('#8e2414'), iron=hx('#6b5546'), iron_hi=hx('#b39a7e'), key=hx('#1e140e'))
LASH_P0, LASH_C, LASH_P1 = (40.0, 3.0), (62.0, -6.0), (82.0, 31.0)
COIL_PITCH = 9.5               # 圈距：圈和圈之间露出剑身（第一版 6，剑身被裹成一整块）
LOCK_AT = (103, 50)             # 两头合拢、挂锁的地方（剑身下沿中间，裁好的底图坐标）


def _bez(t, p0, c, p1):
    return ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0], (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1])


def blade_profile(comp):
    """合拢的剑（外框 + 剑第 0 帧叠好的）每一列的上沿、下沿（x 80–124）。"""
    al = comp[..., 3] > 0
    top, bot = {}, {}
    for x in range(78, 126):
        ys = np.where(al[30:52, x])[0]
        if len(ys):
            top[x], bot[x] = 30 + ys.min(), 30 + ys.max()
    return top, bot


def draw_chain(f, pts, occl=None, front=True, flash=False):
    """沿一串点画链子（旧版锁死那种：两格粗，上一行亮暗相间 = 一节节链环，下一行暗），返回占了哪些格。
    front=False：这段在剑后面，被剑挡住的格子不画。"""
    H, W = f.shape[:2]
    m = np.zeros((H, W), bool)
    s = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        seg = max(1e-6, np.hypot(x1 - x0, y1 - y0))
        n = int(seg * 2) + 1
        for k in range(n):
            t = k / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            ss = s + seg * t
            bright = (int(ss) // 2) % 3 != 2
            steep = abs(y1 - y0) > abs(x1 - x0)
            for o in (0, 1):
                X = int(round(x)) + (o if steep else 0) - LOCK_POS[0]
                Y = int(round(y)) + (0 if steep else o) - LOCK_POS[1]
                if not (0 <= X < W and 0 <= Y < H):
                    continue
                if not front and occl is not None and occl[Y, X]:
                    continue
                hil = bright and (int(ss) % 2 == 0)                 # 每节链环上只亮一格
                if o == 0:
                    c = (hx('#ffe6a8') if flash else CHAIN['hi']) if hil else (CHAIN['lit'] if bright else CHAIN['mid'])
                else:
                    c = CHAIN['mid'] if bright else CHAIN['dk']
                if not front:
                    c = CHAIN['mid'] if o == 0 else CHAIN['dk']
                f[Y, X] = c
                m[Y, X] = True
        s += seg
    return m


def padlock(f, cx, cy, shut):
    """红锁：锁身 11×9（红、左上亮、右下暗、中间钥匙孔），上面一道铁锁梁（宽 7、高 5）；没扣上时锁梁抬高 3 格、右腿离开锁身。"""
    H, W = f.shape[:2]
    m = np.zeros((H, W), bool)

    def put(x, y, c):
        X, Y = x - LOCK_POS[0], y - LOCK_POS[1]
        if 0 <= X < W and 0 <= Y < H:
            f[Y, X] = c
            m[Y, X] = True
    lift = 0 if shut else 3
    top = cy - 4                                               # 锁身上沿
    for dy in range(1, 5):
        put(cx - 3, top - dy - lift, PAD['iron_hi'] if dy > 2 else PAD['iron'])
        if shut or dy >= 3:
            put(cx + 3, top - dy - lift, PAD['iron'])
    for dx in range(-2, 3):
        put(cx + dx, top - 5 - lift, PAD['iron_hi'] if dx < 1 else PAD['iron'])
    for dy in range(9):
        for dx in range(-5, 6):
            if (dy in (0, 8)) and dx in (-5, 5):
                continue                                       # 圆角
            c = PAD['body']
            if dy <= 1 or dx == -5:
                c = PAD['body_hi']
            if dy >= 7 or dx == 5:
                c = PAD['body_dk']
            put(cx + dx, top + dy, c)
    for y in (cy - 1, cy, cy + 1):
        put(cx, y, PAD['key'])
    put(cx - 1, cy - 1, PAD['key'])
    put(cx + 1, cy - 1, PAD['key'])
    f[V.ring_out_(m) & (f[..., 3] == 0)] = CHAIN['ink']
    return m


def lock_frames(comp):
    """锁死 11 帧：0–2 从左上甩过来搭上护手；3–6 每帧多缠一圈（斜着压在剑前面，绕到后面那段只露出剑上下沿外面那一点），
    同时一条双股链顺着剑脊铺过去盖住 5 颗宝石；7 两头垂到剑身下面中间、挂上没扣的红锁；8 锁梁落下；9 扣上溅火星、链子亮一下；10 停住。"""
    top, bot = blade_profile(comp)
    W, H = LOCK_WH
    occl = np.zeros((H, W), bool)
    al = comp[..., 3] > 0
    for x in range(78, 126):
        if x in top:
            for y in range(top[x], bot[x] + 1):
                X, Y = x - LOCK_POS[0], y - LOCK_POS[1]
                if 0 <= X < W and 0 <= Y < H and al[y, x]:
                    occl[Y, X] = True
    wraps = [87, 97, 107, 117]                                   # 每圈前面那一道的起点 x（剑上沿），斜到 x+6 的下沿
    T = lambda x: top.get(int(x), 33) - 2
    B = lambda x: bot.get(int(x), 48) + 1

    def wrap_front(x):
        return [(x, T(x)), (x + 6, B(x + 6))]

    def wrap_back(x, x_next):                                      # 下沿绕到后面、再从上沿出来
        return [(x + 6, B(x + 6)), (x + 8, B(x + 8) + 1), (x_next - 2, T(x_next) - 1), (x_next, T(x_next))]
    gem_y = [GA.SPINE[1] + 1, GA.SPINE[1] + 3]                    # 双股链盖住宝石那 4 行（39–42）
    plan = [('lash', 0.35), ('lash', 0.7), ('lash', 1.0), ('wrap', 1), ('wrap', 2), ('wrap', 3), ('wrap', 4),
            ('drop', 0), ('open', 0), ('snap', 0), ('hold', 0)]
    rng = np.random.default_rng(3)
    out = []
    for kind, v in plan:
        f = np.zeros((H, W, 4), np.uint8)
        mm = np.zeros((H, W), bool)
        flash = kind == 'snap'
        if kind == 'lash':
            ts = np.linspace(0, v, int(40 * v) + 2)
            mm |= draw_chain(f, [_bez(t, LASH_P0, LASH_C, LASH_P1) for t in ts])
        else:
            n = v if kind == 'wrap' else 4
            if kind == 'wrap' and v <= 2:                          # 甩过来那截还拖着，越来越短
                t0 = 0.45 + 0.3 * v
                mm |= draw_chain(f, [_bez(t, LASH_P0, LASH_C, LASH_P1) for t in np.linspace(t0, 1.0, 10)])
            run_end = wraps[n - 1] + 6 if n < 4 else GA.SPINE[2] + 3
            for yy in gem_y:
                mm |= draw_chain(f, [(GA.SPINE[0] - 1, yy), (run_end, yy)], flash=flash)
            for i in range(n):
                if i + 1 < n:
                    mm |= draw_chain(f, wrap_back(wraps[i], wraps[i + 1]), occl=occl, front=False)
            for i in range(n):
                mm |= draw_chain(f, wrap_front(wraps[i]), flash=flash)
            if kind in ('drop', 'open', 'snap', 'hold'):
                mm |= draw_chain(f, [(wraps[-1] + 6, B(wraps[-1] + 6)), (LOCK_AT[0] + 3, LOCK_AT[1] - 5)], flash=flash)
                mm |= draw_chain(f, [(wraps[1] + 6, B(wraps[1] + 6)), (LOCK_AT[0] - 3, LOCK_AT[1] - 5)], flash=flash)
        f[V.ring_out_(mm) & (f[..., 3] == 0)] = CHAIN['ink']
        if kind in ('open', 'snap', 'hold'):
            padlock(f, LOCK_AT[0], LOCK_AT[1] + 2, shut=(kind != 'open'))
        if kind == 'snap':
            for _ in range(16):
                a = rng.uniform(0, 2 * np.pi)
                r = rng.uniform(7, 13)
                X = int(round(LOCK_AT[0] + r * np.cos(a) - LOCK_POS[0]))
                Y = int(round(LOCK_AT[1] + r * np.sin(a) * 0.8 - LOCK_POS[1]))
                if 0 <= X < W and 0 <= Y < H and f[Y, X, 3] == 0:
                    f[Y, X] = hx('#fff4c8') if rng.random() < 0.4 else hx('#f6a238')
        out.append(f)
    return out


# ───────────────────────── 整套导出 ─────────────────────────
OLD = RAW / 'old_kit'
CHANGED = ['hud_gauge', 'hud_gauge_blade', 'hud_gauge_glint', 'hud_gauge_glow', 'hud_gauge_cog', 'hud_gauge_lock']


def _put(dst, src, x, y):
    h, w = src.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if x0 >= x1 or y0 >= y1:
        return
    sub = src[y0 - y:y1 - y, x0 - x:x1 - x]
    m = sub[..., 3] > 0
    dst[y0:y1, x0:x1][m] = sub[m]


def build(manifest=False):
    import shutil
    img, erase, op0 = frame_regen()
    base_full = img[CROP[1]:CROP[1] + 72, CROP[0]:CROP[0] + 126]
    base, U, Lo = GA.split_blade(base_full)
    G1, G2 = GA.G1, GA.G2
    cog_box = (int(min(G1['c'][0] - G1['rp'] - 2, G2['c'][0] - G2['rp'] - 2)), int(min(G1['c'][1] - G1['rp'] - 2, G2['c'][1] - G2['rp'] - 2)),
               int(max(G1['c'][0] + G1['rp'] + 3, G2['c'][0] + G2['rp'] + 3)), int(max(G1['c'][1] + G1['rp'] + 3, G2['c'][1] + G2['rp'] + 3)))
    parts = {
        'blade': blade_frames(U, Lo),
        'glint': glint_frames(U, Lo),
        'cog': cog_with_plate(cog_box, erase & op0),
        'glow': [glow_frame(base)],
    }
    comp = np.zeros((72, 150, 4), np.uint8)
    _put(comp, base, 0, 0)
    _put(comp, parts['blade'][0], GA.BLADE_BOX[0], GA.BLADE_BOX[1])
    parts['lock'] = lock_frames(comp)
    OLD.mkdir(parents=True, exist_ok=True)
    for nm in CHANGED:
        p_ = OUT / f'{nm}.png'
        if p_.exists() and not (OLD / p_.name).exists():
            shutil.copy(p_, OLD / p_.name)                       # 旧的一套留底（只拷一次）
    GA.save('hud_gauge', base)
    for k, fr in parts.items():
        GA.save(f'hud_gauge_{k}', fr)
    # 自检：1 档剑 / 5 档枪 / 锁死
    cog_xy = (cog_box[0] - CROP[0], cog_box[1] - CROP[1])
    states = {}
    for nm, bf, lk in (('1档剑', 0, False), ('5档枪', 7, False), ('锁死', 0, True)):
        c = np.zeros((72, 160, 4), np.uint8)
        _put(c, parts['cog'][0], *cog_xy)
        _put(c, base, 0, 0)
        _put(c, parts['blade'][bf], GA.BLADE_BOX[0], GA.BLADE_BOX[1])
        if lk:
            _put(c, parts['lock'][-1], *LOCK_POS)
        states[nm] = c
    report = {nm: silhouette_report(c)[0] for nm, c in states.items()}
    print('自检', json.dumps(report, ensure_ascii=False, default=int))
    if manifest:
        write_manifest(base, parts, cog_xy)
    return base, parts, states, report


def write_manifest(base, parts, cog_xy):
    import px_export_showroom as EX
    m = json.load(open(ROOT / 'public' / 'assets' / 'manifest.art.json', encoding='utf-8'))
    E = {e['id']: e for e in (m['assets'] if isinstance(m, dict) else m)}
    g = dict(E['hud_px_gauge'])
    g['lock'] = list(LOCK_POS)
    g['note'] = ('档位表「剑格」外框 + 表盘（2026-11-25 整套重新生成：Codex 照现图重画一整张、PixelLab 转原生像素，Jacky 五点一次改对）：'
                 '配重球闭合、三根卷须用带铆钉的黄铜卡箍和花丝焊在表圈上、外框里没有透空（外框 + 齿轮层 + 剑第 0 帧叠起来，封闭透空 0、4 连通一整块、'
                 '没有孤立像素、所有连接 ≥3 像素宽）；宝石脊和 5 个宝石座、表面玻璃、16 个灯座照旧按坐标画。剑身拆到 blade 那层。'
                 '坐标（美术像素，相对本图左上）：cog / arc / digit / gears / lock / steam / glow / blade / glint / muzzle = 各层左上角（lock 换了：[30, 0]，其余不变）；'
                 'bars = 5 颗宝石能亮的那块 [左, 上, 宽, 高]；vent = 王冠火口正中。')
    ents = [g]
    notes = {
        'cog': ('表后左上两只咬合的黄铜齿轮（24 帧一圈，几何和原来一样），每帧垫一块暗铁底板（只垫在外框挖空的那块里，伸到外框外面的齿照样透空）：'
                '原来齿缝透到游戏画面，就是 Jacky 说的「表盘左上一堆镂空」。代码每跳一格换一帧。', {}),
        'blade': ('剑变枪 8 帧（24 fps，一次性），几何和原来一样（上下刃以护手那头为轴张开、枪管伸出 18 格、两根撑杆）；剑身改成外框自己那套暖色：'
                  '暖青铜灰钢 + 黄铜刃口 + 中间黄铜镶条托着宝石（像第一版），张开后露出来的机关、撑杆、枪管也是暖青铜钢 + 黄铜箍（原来是冷中性灰）。', {'fps': 24, 'loop': False}),
        'glint': ('挥剑亮光 5 帧（30 fps，一次性），按新剑身重算：只画在刃上（描边按亮度认）。', {'fps': 30, 'loop': False}),
        'glow': ('外框烧红叠加 1 帧，按新外框重算：最外那圈深色描边里面紧挨着的一层金属染暗红 / 橙 / 琥珀，灯圈外唇一圈红。', {}),
        'lock': (f'过热锁死 {len(parts["lock"])} 帧（16 fps，一次性，停在最后一帧；解锁 = 倒着播）。锁的时候剑已经变回剑：'
                 '0–2 一条铁链从左上甩过来搭上护手 → 3–6 每帧多缠一圈（斜着压在剑前面，绕到后面那段被剑挡住、只露出剑上下沿外面那一点），'
                 '同时一条双股链顺着剑脊铺过去 → 7 两头垂到剑身下面中间 → 8 红锁挂上、锁梁抬着 → 9 锁梁落下扣上、溅火星、链子亮一下 → 10 停住。'
                 '最后一帧 5 颗宝石那块 100% 被链子盖住。链子是深铁 + 链环上一点青铜高光（外框那套色）。'
                 f'帧 {LOCK_WH[0]}×{LOCK_WH[1]}，放在底图 [30, 0]（原来是 46×30 放在 [79, 25]）。', {'fps': 16, 'loop': False}),
    }
    for k, (note, extra) in notes.items():
        fr = parts[k]
        fh, fw = fr[0].shape[:2]
        e = {'id': f'hud_px_gauge_{k}', 'type': 'spritesheet', 'path': f'art/ui/px/hud_gauge_{k}.png', 'frameWidth': fw, 'frameHeight': fh,
             'frames': len(fr), 'displayHeight': fh * 2, 'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'note': note}
        e.update(extra)
        ents.append(e)
    EX.upsert(ents)


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'convert':
    sys.stdout.reconfigure(encoding='utf-8')
    st = int(sys.argv[2]) if len(sys.argv) > 2 else 350
    PR.step(f'gauge_regen_{st}', 3, lambda s_: convert(st))


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'build':
    sys.stdout.reconfigure(encoding='utf-8')
    build(manifest='--manifest' in sys.argv)
