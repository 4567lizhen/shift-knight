"""主菜单背景（2026-11-25，Jacky：「用样图 1」）。

    python tools/art/menu_layers.py bg      # 第一步：整图 menu_bg（640×360 美术像素）+ 标题 menu_logo（透明底）
    python tools/art/menu_layers.py masks   # 分区遮罩（已存在就不重算；--force 重算，GrabCut 结果可能差几个像素）
    python tools/art/menu_layers.py split   # 第二步：拆层，导出 art/menu/layers/ 并登记 manifest，最后自动核对叠回去是否逐像素一致
    python tools/art/menu_layers.py verify  # 只核对
    预演动图：python tools/art/menu_preview.py <输出.gif>

样图 1 = review/美术样张/主菜单/主菜单样图_1.png（1280×720，每 2×2 一个美术像素）。
只读本地文件，不联网，不花额度。
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_export_showroom as EX  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'review' / '美术样张' / '主菜单' / '主菜单样图_1.png'
OUT = ROOT / 'public' / 'assets' / 'art' / 'menu'
W, H = 640, 360


def native():
    """样图 1 → 640×360 美术像素（检查每 2×2 一致，不一致就报错）。"""
    a = np.asarray(Image.open(SRC).convert('RGB'))
    b = a.reshape(H, 2, W, 2, 3)
    if not (b == b[:, :1, :, :1]).all():
        raise SystemExit('样图 1 不是严格 2×2 像素格')
    return a[::2, ::2].copy()


def logo_mask(a):
    """标题 SHIFT KNIGHT（连齿轮、管子、剑）的像素。标题在左上，底下是冷色的暗烟。
    字身亮或偏暖 → 连起来、填洞 → 往外扩 1 像素带上深色描边；只留和字身连着的大块，塔的烟囱不要。"""
    r, g, b = (a[..., i].astype(int) for i in range(3))
    L = 0.2126 * r + 0.7152 * g + 0.0722 * b
    box = np.zeros((H, W), bool)
    box[4:150, 4:236] = True
    core = box & ((L > 34) | ((r - b) > 22) & (L > 14))
    k3 = np.ones((3, 3), np.uint8)
    core = cv2.morphologyEx(core.astype(np.uint8), cv2.MORPH_CLOSE, k3) > 0
    core = fill_holes(core)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(core.astype(np.uint8), connectivity=8)
    keep = np.zeros_like(core)
    for i in range(1, n):
        x, y, w, h, s = stats[i]
        if s >= 40 and not (x > 192 and y > 100):   # 烟囱在标题右下外面
            keep |= lab == i
    # 描边：扩 1 像素，只收偏暗的像素（描边是黑褐色）
    ring = (cv2.dilate(keep.astype(np.uint8), k3) > 0) & ~keep & (L < 40)
    return keep | ring


def fill_holes(m):
    """从图边灌水，灌不到的背景就是洞。"""
    ff = (~m).astype(np.uint8)
    pad = np.pad(ff, 1, constant_values=1)
    mask = np.zeros((pad.shape[0] + 2, pad.shape[1] + 2), np.uint8)
    cv2.floodFill(pad, mask, (0, 0), 2)
    return m | (pad[1:-1, 1:-1] == 1)


def cmd_bg():
    OUT.mkdir(parents=True, exist_ok=True)
    a = native()
    Image.fromarray(a, 'RGB').save(OUT / 'menu_bg.png')
    m = logo_mask(a)
    ys, xs = np.where(m)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    rgba = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
    rgba[..., :3] = a[y0:y1, x0:x1]
    rgba[..., 3] = m[y0:y1, x0:x1] * 255
    Image.fromarray(rgba, 'RGBA').save(OUT / 'menu_logo.png')
    EX.upsert([
        {'id': 'menu_bg', 'type': 'image', 'path': 'art/menu/menu_bg.png', 'displayHeight': 720,
         'origin': [0, 0], 'pixelArt': True, 'status': 'sample',
         'note': '主菜单背景整图（Jacky 2026-11-25 定「用样图 1」），640×360 美术像素，按 2 倍铺满 1280×720。'
                 '标题 SHIFT KNIGHT 已画在图里（左上）；要单独用标题就用 menu_logo，叠在原位置正好盖住。'
                 '左下 x≈45–260、y≈200–320 美术像素（屏幕 x≈90–520、y≈400–640）是按钮区，暗、没有会动的东西。'
                 '拆好的层在 art/menu/layers/（menu_sky … menu_acid），按层序叠回去第 0 帧和这张逐像素一样。'},
        {'id': 'menu_logo', 'type': 'image', 'path': 'art/menu/menu_logo.png', 'displayHeight': int(2 * (y1 - y0)),
         'origin': [0, 0], 'pixelArt': True, 'status': 'sample',
         'note': f'主菜单标题 SHIFT KNIGHT（连齿轮、管子、剑），从 menu_bg 里抠出来的，透明底，'
                 f'{x1 - x0}×{y1 - y0} 美术像素。原位置：左上角在 menu_bg 的美术像素 ({x0}, {y0})，'
                 f'屏幕像素 ({2 * x0}, {2 * y0})；origin [0,0] 放在这一点就和整图严丝合缝。'},
    ])
    print('menu_bg', a.shape[1], a.shape[0], '| menu_logo', x1 - x0, y1 - y0, '左上', (int(x0), int(y0)))
    return a, m, (x0, y0, x1, y1)


# ───────────────────────── 第二步：拆层 ─────────────────────────
# 分区用的遮罩（场景 / 黑烟 / 天 / 烟柱）存在 raw/art/concept/menu/masks/，做法见 cmd_masks 的注释。
# 每层的不透明像素都直接取 menu_bg 的原值；补画只出现在第 0 帧被上面一层盖住的地方，所以叠回去逐像素一致。
MASKS = ROOT / 'raw' / 'art' / 'concept' / 'menu' / 'masks'
LAYERS = OUT / 'layers'
LOGO_XY = (12, 14)
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16.0
SKY_BASE = np.array([(76, 86, 101), (75, 81, 96), (105, 112, 127), (140, 148, 162)], np.uint8)   # 上半天的三档蓝灰
CLOUD_MAX_Y = 118          # 这行以下是夕阳带，云和天混在一起，留在天空底里不动
PUSH = (14, 5)             # 黑烟最多往右 / 往下推的格数（主线的推法）；黑烟层画布左边、上边各多画这么多，放在 (-14, -5)
PLUME_FRAMES = 12
GEAR_FRAMES = 60           # 一圈 60 帧、每帧 6°：齿距 15°，每帧走 0.4 个齿，看得出往哪转（24 帧会像不动，36 帧像倒转）
HI_SRC = ROOT / 'raw' / 'art' / 'concept' / 'menu' / 'menu_bg_v1_1_dark.png'   # 压像素前的原图（已压暗）
HI_CROP = (0, 0, 1672, 940)                                                    # concept_pixelize 的 16:9 裁切
GEARS = {
    # 轴心 = 原图里的 cv2 像素坐标（按「转 60° 后和自身差最小」找的）；R = 美术像素半径；dir 1 顺时针 / -1 逆时针
    'big': {'hi': (822.36, 259.19), 'R': 23.5, 'dir': 1},
    'small': {'hi': (680.81, 350.19), 'R': 14.5, 'dir': -1},
}
ACID_FRAMES = 12
FIRE_FRAMES = 8
# 着火的窗（美术像素：窗洞框 x, y, 宽, 高, 火苗最高, 熏黑最高）。前 7 扇原来就亮着，后 9 扇是新点着的。
FIRE_WINDOWS = [
    (302, 57, 11, 11, 6, 9), (304, 127, 9, 10, 5, 8), (266, 161, 14, 11, 6, 9), (368, 163, 14, 10, 5, 7),
    (230, 115, 8, 7, 5, 7), (300, 41, 13, 6, 4, 5), (279, 92, 15, 13, 5, 6),
    (316, 131, 6, 8, 4, 6), (252, 116, 3, 7, 4, 6), (328, 138, 3, 4, 3, 5), (333, 139, 3, 4, 3, 5),
    (319, 67, 3, 6, 3, 5), (351, 72, 3, 6, 3, 5), (353, 109, 3, 5, 3, 5), (234, 171, 4, 8, 4, 6), (294, 63, 6, 4, 3, 5),
]
# 火的颜色（亮 → 暗）：近白黄、黄、橙黄、橙、橙红、红、暗红
FIRE_RAMP = np.array([(255, 242, 196), (255, 214, 110), (255, 178, 56), (255, 128, 40), (232, 74, 28), (160, 42, 22), (92, 28, 20)], np.uint8)
# 塔上和远处工厂的烟囱口（美术像素，烟从这里冒）
CHIMNEYS = [(285, 59), (339, 49), (352, 57), (232, 92), (203, 133), (365, 135), (402, 165)]
# 远处工厂那股烟是深棕色、自成一团（从烟囱口往右上冒），按这个多边形整团算烟柱（不用方框：方框会切到上面的黑烟）
PLUME_FAR = [(399, 177), (399, 164), (404, 157), (410, 151), (416, 145), (425, 143), (446, 143), (448, 150), (448, 164),
             (430, 165), (418, 167), (410, 169), (406, 177)]


def load_mask(name):
    return np.asarray(Image.open(MASKS / f'{name}.png')) > 127


def logo_full():
    m = np.zeros((H, W), bool)
    lg = np.asarray(Image.open(OUT / 'menu_logo.png'))
    x, y = LOGO_XY
    m[y:y + lg.shape[0], x:x + lg.shape[1]] = lg[..., 3] > 0
    return m


def lum(a):
    a = a.astype(np.float32)
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def nearest(cols, pal):
    """cols N×3 → 色板里最近的颜色（分块算，省内存）。"""
    out = np.empty((len(cols), 3), np.uint8)
    p = pal.astype(np.float32)
    for i in range(0, len(cols), 4096):
        c = cols[i:i + 4096].astype(np.float32)
        out[i:i + 4096] = pal[((c[:, None, :] - p[None]) ** 2).sum(-1).argmin(1)]
    return out


def quantize_at(img, where, pal, dither=0.0):
    """只把 where 里的像素量化到色板；dither > 0 时先加 4×4 有序抖点（像素画的过渡）。"""
    ys, xs = np.where(where)
    c = img[ys, xs].astype(np.float32)
    if dither:
        c = c + (BAYER4[ys % 4, xs % 4] - 0.47)[:, None] * dither
    out = img.copy()
    out[ys, xs] = nearest(np.clip(c, 0, 255), pal)
    return out


def shift_fill(img, have, want, offsets, passes=10):
    """补画：want 里还没有的像素，按偏移列表去 have 里抄（保留原来的像素纹理，比糊开好）。"""
    out, have, todo = img.copy(), have.copy(), want & ~have
    for _ in range(passes):
        if not todo.any():
            break
        for dx, dy in offsets:
            ys, xs = np.where(todo)
            sx, sy = xs + dx, ys + dy
            ok = (sx >= 0) & (sx < img.shape[1]) & (sy >= 0) & (sy < img.shape[0])
            ys, xs, sx, sy = ys[ok], xs[ok], sx[ok], sy[ok]
            ok = have[sy, sx]
            out[ys[ok], xs[ok]] = out[sy[ok], sx[ok]]
            have[ys[ok], xs[ok]] = True
            todo[ys[ok], xs[ok]] = False
    return out, todo


def value_noise(h, w, cell, seed):
    """块状噪声（0–1），cell 像素一格，三次插值。"""
    g = np.random.default_rng(seed).random((h // cell + 3, w // cell + 3)).astype(np.float32)
    return cv2.resize(g, (g.shape[1] * cell, g.shape[0] * cell), interpolation=cv2.INTER_CUBIC)[:h, :w]


def dil(m, r):
    return cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0


def bbox(m):
    ys, xs = np.where(m)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def crop_rgba(rgb, m):
    x0, y0, x1, y1 = bbox(m)
    t = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
    t[..., :3] = rgb[y0:y1, x0:x1]
    t[..., 3] = m[y0:y1, x0:x1] * 255
    return t, (int(x0), int(y0))


def find_clouds(d, sky, blockers):
    """上半天里的云：不是那三档蓝灰的像素，连成块。会动的只挑整朵看得见的；
    只有右边一点被挡（树干）的也算，但只能往右飘（切口一直藏在挡它的东西后面）。
    返回 [(遮罩, 只能往右)]，相距 ≤ 3 像素的小云丝并进同一朵。"""
    isbase = np.zeros((H, W), bool)
    for c in SKY_BASE:
        isbase |= (d == c).all(-1)
    cand = sky & ~isbase
    cand[CLOUD_MAX_Y:] = False
    n, lab, st, _ = cv2.connectedComponentsWithStats(cand.astype(np.uint8), connectivity=8)
    blk = dil(blockers, 1)
    pieces = []
    for i in range(1, n):
        m = (lab == i)
        if m.sum() < 20:
            continue
        x0, y0, x1, y1 = bbox(m)
        if y1 >= CLOUD_MAX_Y or x0 <= 0 or y0 <= 0 or x1 >= W:
            continue
        hit = m & blk
        right_only = False
        if hit.any():
            hx = np.where(hit)[1]
            if hx.min() < x0 + 0.85 * (x1 - x0):
                continue
            right_only = True
        pieces.append([m, right_only])
    # 小云丝并进离它最近的大块（≤ 3 像素）
    pieces.sort(key=lambda p: -p[0].sum())
    out = []
    for m, ro in pieces:
        for o in out:
            if m.sum() < 200 and (dil(o[0], 3) & m).any():
                o[0] |= m
                o[1] |= ro
                break
        else:
            out.append([m.copy(), ro])
    out = [(fill_holes(m) & sky, ro) for m, ro in out]
    out.sort(key=lambda p: bbox(p[0])[0])
    return out


def hi_scale():
    x0, y0, x1, y1 = HI_CROP
    return (x1 - x0) / W, (y1 - y0) / H


def art_center(g):
    """轴心的美术像素连续坐标（像素 (i, j) 占 [i, i+1)）。"""
    sx, sy = hi_scale()
    return (g['hi'][0] + 0.5) / sx, (g['hi'][1] + 0.5) / sy


def art_disc(g):
    cx, cy = art_center(g)
    yy, xx = np.mgrid[0:H, 0:W]
    return (xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2 <= g['R'] ** 2


def pixelize_hi(hi, pal, region):
    """和 concept_pixelize 同一套：16:9 裁切 → 按面积平均缩到 640×360 → Lab 最近色（色板 = menu_bg 用到的颜色）。只算 region。"""
    small = np.asarray(Image.fromarray(hi).crop(HI_CROP).resize((W, H), Image.BOX))
    ys, xs = np.where(region)
    uniq, inv = np.unique(small[ys, xs], axis=0, return_inverse=True)
    D = ((PAL._lab(uniq)[:, None, :] - PAL._lab(pal)[None]) ** 2).sum(-1)
    out = np.zeros((H, W, 3), np.uint8)
    out[ys, xs] = pal[D.argmin(1)][inv.reshape(-1)]
    return out


def gear_frames_hi(hi, d, g, hole_art, pal):
    """齿轮逐帧：在压像素前的原图（细 2.6 倍）里转，再按原来的办法压回美术像素——比在美术像素上转干净得多。
    被挡住 / 带绿的部分先按旋转对称从别的角度抄过来补齐，不然缺块会跟着转。第 0 帧 = menu_bg 原样。"""
    sx, sy = hi_scale()
    Hh, Wh = hi.shape[:2]
    c = g['hi']
    Rhi = g['R'] * (sx + sy) / 2
    yy, xx = np.mgrid[0:Hh, 0:Wh]
    rr = (xx - c[0]) ** 2 + (yy - c[1]) ** 2
    disc_hi = rr <= (Rhi + 1) ** 2
    hx0, hy0, hx1, hy1 = HI_CROP
    hole = cv2.resize(hole_art.astype(np.uint8), (hx1 - hx0, hy1 - hy0), interpolation=cv2.INTER_NEAREST)
    hole = np.pad(hole, ((hy0, Hh - hy1), (hx0, Wh - hx1))) > 0
    hr, hg, hb = (hi[..., i].astype(int) for i in range(3))
    hole |= (hg > hr + 15) & (hg > hb + 10)
    hole = (cv2.dilate(hole.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & disc_hi
    src, todo = hi.copy(), hole.copy()
    for ang in (120, -120, 60, -60, 180, 90, -90, 30, -30, 150, -150):
        if not todo.any():
            break
        M = cv2.getRotationMatrix2D(c, ang, 1.0)
        rimg = cv2.warpAffine(hi, M, (Wh, Hh), flags=cv2.INTER_LINEAR)
        rbad = cv2.warpAffine((hole | ~disc_hi).astype(np.uint8), M, (Wh, Hh), flags=cv2.INTER_NEAREST) > 0
        ok = todo & ~rbad
        src[ok] = rimg[ok]
        todo &= ~ok
    disc = art_disc(g)
    x0, y0, x1, y1 = bbox(disc)
    alpha = disc[y0:y1, x0:x1] * 255
    raw = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
    raw[..., :3] = d[y0:y1, x0:x1]
    raw[..., 3] = alpha
    frames = [raw]
    inner = rr <= Rhi ** 2
    for i in range(1, GEAR_FRAMES):
        M = cv2.getRotationMatrix2D(c, -g['dir'] * i * 360 / GEAR_FRAMES, 1.0)
        rot = cv2.warpAffine(src, M, (Wh, Hh), flags=cv2.INTER_LINEAR)
        F = hi.copy()
        F[inner] = rot[inner]
        art = pixelize_hi(F, pal, disc)
        f = raw.copy()
        f[..., :3] = art[y0:y1, x0:x1]
        frames.append(f)
    return frames, disc, (int(x0), int(y0)), int(todo.sum())


def plume_frames(d, plume, n):
    """烟往上冒：每股烟归到最近的烟囱口，方向 = 烟囱口 → 这股烟的重心；沿这个方向切成一条条「烟道」，
    每条烟道里的颜色往外滚（n 帧滚完一圈，首尾接得上）。形状不变；短于 4 格的烟道不动。"""
    n_lab, lab = cv2.connectedComponents(plume.astype(np.uint8), connectivity=8)
    base = np.zeros((H, W, 4), np.uint8)
    base[plume, :3] = d[plume]
    base[plume, 3] = 255
    groups = {}
    for i in range(1, n_lab):
        ys, xs = np.where(lab == i)
        dd = [np.min((xs - cx) ** 2 + (ys - cy) ** 2) for cx, cy in CHIMNEYS]
        g = groups.setdefault(int(np.argmin(dd)), [[], []])
        g[0].append(ys)
        g[1].append(xs)
    frames = [base.copy() for _ in range(n)]
    for ci, (yl, xl) in groups.items():
        ys, xs = np.concatenate(yl), np.concatenate(xl)
        mx, my = CHIMNEYS[ci]
        vx, vy = xs.mean() - mx, ys.mean() - my
        ln = np.hypot(vx, vy)
        vx, vy = vx / ln, vy / ln
        s_ = (xs - mx) * vx + (ys - my) * vy
        t_ = np.round((xs - mx) * (-vy) + (ys - my) * vx).astype(int)
        for lane in np.unique(t_):
            sel = np.where(t_ == lane)[0]
            if len(sel) < 4:
                continue
            sel = sel[np.argsort(s_[sel])]
            cols = d[ys[sel], xs[sel]]
            for k in range(1, n):
                frames[k][ys[sel], xs[sel], :3] = np.roll(cols, int(round(k * len(sel) / n)) % len(sel), axis=0)
    return frames


def fire_frames(d, scene, light, warm, n):
    """窗户冒火（逐帧画，n 帧一圈、首尾接得上）：
    - 窗洞：原来亮的 / 偏暖的像素换成火光（下亮上暗、一明一暗），暗的窗框窗棂留着；
    - 火舌：每扇窗 1–3 条，下宽上尖，高度按两个正弦叠起来变，整条左右摆、尖上抖；
    - 火光映墙：窗口一圈的墙按火的明暗往暖色提一点（上面多一点）；
    - 熏黑：窗口上方几道竖的黑条（静态），压在火光上才看得出；
    - 火星：每扇窗一颗，往上飘 1 格 / 帧。"""
    rng = np.random.default_rng(5)
    frames = [np.zeros((H, W, 4), np.uint8) for _ in range(n)]
    pal = np.unique(d.reshape(-1, 3), axis=0)
    L = lum(d)
    yy, xx = np.mgrid[0:H, 0:W]
    for (x, y, w, h, hf, hs) in FIRE_WINDOWS:
        rect = np.zeros((H, W), bool)
        rect[y:y + h, x:x + w] = True
        inner = rect & (light | (warm & (L > 40)))
        if inner.sum() < 3:
            inner = rect & warm
        if inner.sum() < 3:
            inner = rect.copy()
        # 火光映墙的范围：窗框外 4 格以内的墙（上面伸到火苗顶上）
        dx_ = np.maximum(np.maximum(x - xx, xx - (x + w - 1)), 0)
        dy_ = np.where(yy < y, (y - yy) / (1.0 + hf / 4.0), np.maximum(yy - (y + h - 1), 0) * 2.2)   # 往上照得远，窗下只一点
        dist = np.hypot(dx_, dy_)
        glow_m = (dist > 0) & (dist <= 4) & scene & ~inner
        gI = 1 - dist / 4.5
        # 熏黑条（静态）：窗宽里挑 2–3 列，往上 hs 格左右，越往上越淡、偶尔断
        soot = np.zeros((H, W), bool)
        ncol = 2 if w <= 5 else 3
        for c in rng.choice(np.arange(x, x + w), size=min(ncol, w), replace=False):
            hc = int(round(hs * (0.7 + 0.5 * rng.random())))
            for k in range(hc):
                yk = y - 1 - k
                if 0 <= yk < H and scene[yk, c] and not (k > 2 and rng.random() < 0.18):
                    soot[yk, c] = True
                    if k < hc // 2 and c + 1 < W and rng.random() < 0.5 and scene[yk, c + 1]:
                        soot[yk, c + 1] = True
        soot_col = nearest((d[soot].astype(np.float32) * 0.3), pal)
        ys_i, xs_i = np.where(inner)
        ph = rng.random(len(ys_i)) * 2 * np.pi
        lvl = (ys_i - y) / max(h - 1, 1)
        nt = max(1, int(round(w / 4.0)))
        centers = np.linspace(x + w / (2 * nt) - 0.5, x + w - w / (2 * nt) - 0.5, nt)
        half0 = max(1.0, w / (2.0 * nt) - 0.3)
        phi = rng.random(nt) * 2 * np.pi
        psi = rng.random(nt) * 2 * np.pi
        sway = rng.random() * 2 * np.pi
        flick = rng.random() * 2 * np.pi
        ember_c = x + int(rng.integers(0, w))
        ember_o = int(rng.integers(0, n))
        gy_, gx_ = np.where(glow_m)
        base_g = d[gy_, gx_].astype(np.float32)
        for t in range(n):
            f = frames[t]
            a = 2 * np.pi * t / n
            g = 0.75 + 0.25 * np.sin(a + flick)
            col = base_g + np.array([120, 52, 12], np.float32)[None] * (gI[gy_, gx_] * g)[:, None]
            f[gy_, gx_, :3] = nearest(np.clip(col, 0, 255), pal)
            f[gy_, gx_, 3] = 255
            f[soot, :3] = soot_col
            f[soot, 3] = 255
            idx = np.clip(np.round(3.0 - 2.0 * lvl - 0.9 * np.sin(a + ph)), 0, 5).astype(int)
            f[ys_i, xs_i, :3] = FIRE_RAMP[idx]
            f[ys_i, xs_i, 3] = 255
            lean = 0.3 * np.sin(a + sway)
            for j in range(nt):
                hj = hf * (0.62 + 0.26 * np.sin(a + phi[j]) + 0.12 * np.sin(2 * a + psi[j]))
                hk = max(1, int(round(hj)))
                for k in range(1, hk + 1):
                    fr = k / hk
                    half = half0 * (1 - (k - 1) / hk) ** 0.8
                    xc = centers[j] + lean * k + 0.5 * np.sin(2 * a + phi[j] + 0.9 * k) * fr
                    ci = 1 if fr <= 0.3 else 2 if fr <= 0.55 else 3 if fr <= 0.8 else 4 if k < hk else 5
                    for xp in range(int(np.floor(xc - half + 0.5)), int(np.floor(xc + half + 0.5)) + 1):
                        yp = y - k
                        if 0 <= yp < H and 0 <= xp < W:
                            f[yp, xp, :3] = FIRE_RAMP[ci]
                            f[yp, xp, 3] = 255
            k = (t + ember_o) % n
            ey = y - hf - 1 - k
            if 0 <= ey < H:
                f[ey, ember_c, :3] = FIRE_RAMP[2] if k < n - 2 else FIRE_RAMP[5]
                f[ey, ember_c, 3] = 255
    return frames


def acid_frames(d, acid, n):
    """毒液往下流：每一列里连着的一段绿液，颜色整体往下滚（滚完一圈正好 n 帧，所以首尾接得上）；短于 4 格的不动。"""
    base = np.zeros((H, W, 4), np.uint8)
    base[acid, :3] = d[acid]
    base[acid, 3] = 255
    out = []
    for t in range(n):
        f = base.copy()
        for x in np.where(acid.any(0))[0]:
            ys = np.where(acid[:, x])[0]
            for run in np.split(ys, np.where(np.diff(ys) != 1)[0] + 1):
                if len(run) < 4:
                    continue
                k = int(round(t * len(run) / n)) % len(run)
                f[run, x, :3] = np.roll(d[run, x], k, axis=0)
        out.append(f)
    return out


def cmd_split():
    d = np.asarray(Image.open(OUT / 'menu_bg.png').convert('RGB')).copy()
    scene, smoke, sky, plume = (load_mask(k) for k in ('scene', 'smoke', 'sky', 'plume'))
    logo = logo_full()
    # 远处工厂的烟（深棕）整团并进烟柱
    fp = np.zeros((H, W), np.uint8)
    cv2.fillPoly(fp, [np.array(PLUME_FAR, np.int32)], 1)
    far = smoke & (fp > 0)
    plume |= far
    smoke &= ~plume
    # 互不重叠、铺满
    assert not (scene & (smoke | sky | plume)).any() and not (smoke & sky).any()
    rest = ~(scene | smoke | sky | plume | logo)
    smoke |= rest                       # 剩下的零星像素算黑烟
    # 左边地平线（x < 186，原画这里近黑、看不出界）当初按直线切的：改成参差的线（黑烟变淡时不露一条横线）。
    # 只是像素在场景层和黑烟层之间换归属，叠回去照样逐像素一致。
    hx = np.arange(186)
    rag = np.where(hx < 85, 166, 158) + np.round((value_noise(1, 186, 9, 21)[0] - 0.5) * 12
                                                 + (value_noise(1, 186, 3, 22)[0] - 0.5) * 4).astype(int)
    yy0 = np.arange(H)[:, None]
    band = (yy0 >= 140) & (yy0 < 185)
    lzone = np.zeros((H, W), bool)
    lzone[:, :186] = band
    above = np.zeros((H, W), bool)
    above[:, :186] = yy0 < rag[None, :]
    fixed = logo | plume | sky
    to_smoke = lzone & above & scene & ~fixed
    to_scene = lzone & ~above & smoke & ~fixed
    scene = (scene & ~to_smoke) | to_scene
    smoke = (smoke & ~to_scene) | to_smoke
    # 不和黑烟主体连着的小块（天上的小黑点、贴着远处烟囱的碎片）改归场景，不跟着黑烟漂
    n_, lab_, st_, _ = cv2.connectedComponentsWithStats((smoke | logo | plume).astype(np.uint8), connectivity=8)
    main_id = 1 + int(np.argmax(st_[1:, 4]))
    stray = smoke & (lab_ != main_id)
    smoke &= ~stray
    scene |= stray
    L = lum(d)
    r, g, b = (d[..., i].astype(int) for i in range(3))
    pal_all = np.unique(d.reshape(-1, 3), axis=0)

    # ── 窗灯（塔那一片的亮橙像素）→ 三批
    zone = np.zeros((H, W), bool)
    zone[0:215, 180:420] = True
    light = zone & scene & (r >= 200) & (g >= 80) & (b <= 0.6 * r)
    warm = zone & scene & (r >= 120) & (r > g * 1.3) & (r > b * 1.8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(dil(light, 1).astype(np.uint8), connectivity=8)
    order = np.random.default_rng(7).permutation(np.arange(1, n))
    batches = [np.zeros((H, W), bool) for _ in range(3)]
    for j, i in enumerate(order):
        batches[j % 3] |= (lab == i) & light
    # ── 毒液
    acid = np.zeros((H, W), bool)
    acid[50:240, 180:420] = True
    acid &= scene & (g >= 1.3 * r) & (g >= 1.2 * b) & (g >= 70)
    # ── 齿轮前面挡着的石檐（只大齿轮左下有）：圆盘里、轴心左下、偏灰偏亮的石头（用压暗前的图判断）
    u = np.asarray(Image.open(ROOT / 'raw' / 'art' / 'concept' / 'menu' / 'menu_bg_v1_1_px.png').convert('RGB'))[::2, ::2].astype(int)
    ur, ub = u[..., 0], u[..., 2]
    gb = GEARS['big']
    cx, cy = art_center(gb)
    yy, xx = np.mgrid[0:H, 0:W]
    disc_big = art_disc(gb)
    far_hub = (xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2 >= 8 ** 2
    front = disc_big & far_hub & (xx + 0.5 <= cx - 2) & (yy + 0.5 >= cy + 3) & (np.abs(ur - ub) < 25) & (lum(u) > 35)
    front = fill_holes(front) & disc_big & far_hub
    # ── 齿轮
    hi = np.asarray(Image.open(HI_SRC).convert('RGB')).copy()
    gears = {}
    for k, gcfg in GEARS.items():
        frames, disc, pos, left = gear_frames_hi(hi, d, gcfg, front | acid | light, pal_all)
        gears[k] = (frames, disc, pos)
        if left:
            print(f'  齿轮 {k}：{left} 个原图像素没补上')

    # ── 场景层：原图；窗灯压暗（亮的在灯层）；齿轮圆盘底下补暗墙
    sc = d.copy()
    dim = light
    sc = quantize_at((sc.astype(np.float32) * np.where(dim[..., None], 0.32, 1)).astype(np.uint8), dim, pal_all)
    for k, (frames, disc, _) in gears.items():
        ring = dil(disc, 2) & ~disc
        wall = np.median(d[ring], axis=0)
        sc[disc] = nearest(np.tile(wall, (int(disc.sum()), 1)), pal_all)
    sc_rgba = np.zeros((H, W, 4), np.uint8)
    sc_rgba[..., :3] = sc
    sc_rgba[..., 3] = scene * 255

    # ── 黑烟层：只有烟。画布比屏幕大一圈（左 +14、上 +5），放在 (-14, -5)：往右下推到头也不露边。
    # 被挡住的地方（场景、标题、烟柱、画布外）烟延不延伸：把「看得见的烟 = 1、看得见的天 = 0」往里延伸（inpaint），
    # 加块状噪声取 0.5 为界 → 边缘参差、不跟着场景的直边走；远处工厂四周全是天，所以不会带上建筑。
    epx, epy = PUSH
    EH, EW = H + epy, W + epx

    def pad(a):
        o = np.zeros((EH, EW) + a.shape[2:], a.dtype)
        o[epy:, epx:] = a
        return o
    vis = pad(smoke)
    skyv = pad(sky)
    hidden = ~(vis | skyv)
    # 黑烟下沿：逐列取「看得见的烟正下方就是看得见的天」那一格；看不见下沿的列（被塔、地面挡着）在左右两边之间连直线，
    # 最左边那些列（烟一直压到地面）取地面顶再往下 20 格。被挡住的地方：在下沿以上（加 ±3 格噪声）才算有烟。
    yb = np.full(EW, np.nan, np.float32)
    below_sky = np.zeros_like(vis)
    below_sky[:-2] = skyv[1:-1] | skyv[2:]
    for x in range(EW):
        ys_ = np.where(vis[:, x] & below_sky[:, x])[0]
        if len(ys_):
            yb[x] = ys_.max()
    top_scene = np.argmax(pad(scene), axis=0).astype(np.float32)
    left_cols = np.arange(EW) < epx + 228
    no_edge = np.isnan(yb)
    yb[left_cols & no_edge] = top_scene[left_cols & no_edge] + 20
    has_smoke = vis.any(0)
    xs_k = np.where(~np.isnan(yb))[0]
    yb = np.interp(np.arange(EW), xs_k, yb[xs_k]).astype(np.float32)
    yb[~has_smoke & ~left_cols] = -1e9                     # 没有烟的列（黑烟前沿右边）不长烟
    yy_e = np.arange(EH, dtype=np.float32)[:, None]
    nzy = (value_noise(EH, EW, 4, 11) - 0.5) * 6 + (value_noise(EH, EW, 2, 12) - 0.5) * 3
    want = vis | (hidden & (yy_e < yb[None, :] + nzy))
    hd = cv2.distanceTransform(hidden.astype(np.uint8), cv2.DIST_L2, 5)
    want &= ~hidden | (hd <= 60)                           # 再深的推 14 格也露不出来，不要
    n, lab, st, _ = cv2.connectedComponentsWithStats(want.astype(np.uint8), connectivity=8)
    keep = np.zeros_like(want)
    for i in range(1, n):
        if (vis & (lab == i)).any():
            keep |= lab == i                               # 只留和看得见的烟连着的
    want = keep | (fill_holes(keep) & hidden)
    offs = [(-23, 0), (23, 0), (-41, 0), (41, 0), (-61, 0), (61, 0), (0, -17), (-23, -17), (23, -17), (0, 17),
            (-23, 17), (23, 17), (0, -31), (-41, -31), (41, -31), (0, 31)]
    # 先按列：看得见的烟底那一截整体往下挪到新下沿（烟底偏亮的那圈跟着下来），只管浅的（≤ 24 格）；深处再按偏移抄
    dk0 = pad(d)
    have = vis.copy()
    # 烟柱、标题底下（四周都是烟）：用四周的烟色糊进去，再量化回黑烟用的颜色（不抖点），亮度和周围一致
    inner = want & hidden & pad((plume & ~far) | logo)
    blur = cv2.inpaint(dk0, (~vis).astype(np.uint8) * 255, 4, cv2.INPAINT_TELEA)
    pal_smoke = np.unique(d[smoke], axis=0)
    dk0[inner] = nearest(blur[inner], pal_smoke)
    have |= inner
    # 塔、地面后面延伸出来的烟底：顺着下沿那条斜线，从左右看得见的、离下沿一样深的地方抄（隔 19 格一段），
    # 烟底偏亮的那圈就顺着接过来，不会按列出现竖的明暗分界
    ext_m = want & hidden & ~inner
    ys_, xs_ = np.where(ext_m)
    dep = yb[xs_] - ys_
    sel = (dep >= -8) & (dep <= 30)
    ys_, xs_, dep = ys_[sel], xs_[sel], dep[sel]
    done = np.zeros(len(ys_), bool)
    for k in (1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6):
        sx_ = xs_ + 19 * k
        ok = ~done & (sx_ >= 0) & (sx_ < EW)
        sy_ = np.full(len(ys_), -1)
        sy_[ok] = np.round(yb[sx_[ok]] - dep[ok]).astype(int)
        ok &= (sy_ >= 0) & (sy_ < EH)
        ok[ok] &= vis[sy_[ok], sx_[ok]]
        dk0[ys_[ok], xs_[ok]] = dk0[sy_[ok], sx_[ok]]
        have[ys_[ok], xs_[ok]] = True
        done |= ok
    dk, left = shift_fill(dk0, have, want, offs)
    if left.any():
        dk = cv2.inpaint(dk, left.astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA)
    dark_rgba = np.zeros((EH, EW, 4), np.uint8)
    dark_rgba[..., :3] = dk
    dark_rgba[..., 3] = want * 255

    # ── 云（会动的）
    clouds = find_clouds(d, sky, ~sky)
    cloud_all = np.zeros((H, W), bool)
    for m, _ in clouds:
        cloud_all |= m

    # ── 天空底：看得见的天原样；云底下补三档蓝灰；黑烟底下往里越来越暗。都是色阶分块（最近色），不抖点。
    known = sky & ~cloud_all
    unk = ~known
    inp = cv2.inpaint(d, unk.astype(np.uint8) * 255, 6, cv2.INPAINT_TELEA)
    sk = d.copy()
    sk[cloud_all] = nearest(inp[cloud_all], SKY_BASE)
    deep = unk & ~cloud_all
    dist = cv2.distanceTransform(deep.astype(np.uint8), cv2.DIST_L2, 5)
    # 深处是暴风天：上面暗青灰、往地平线暗褐，再压暗一点，带大块起伏（块状噪声）；离看得见的天 45 格以内往原天色过渡
    f = np.clip(1 - dist / 45.0, 0.0, 1.0)[..., None]
    yy_ = np.arange(H, dtype=np.float32)[:, None, None] / 170.0
    storm = (1 - np.clip(yy_, 0, 1)) * np.array([36, 38, 46], np.float32) + np.clip(yy_, 0, 1) * np.array([30, 26, 28], np.float32)
    storm = storm + (value_noise(H, W, 24, 31)[..., None] - 0.5) * 14
    col = inp.astype(np.float32) * f + storm * (1 - f)
    pal_sky = np.unique(np.vstack([d[sky], d[smoke]]), axis=0)
    sk[deep] = nearest(col[deep], pal_sky)

    # ── 窗户冒火（2026-11-25 Jacky：工厂窗户冒出更多火焰的痕迹）
    fire = fire_frames(d, scene, light, warm, FIRE_FRAMES)
    fire_any = np.zeros((H, W), bool)
    for f in fire:
        fire_any |= f[..., 3] > 0
    Image.fromarray((fire_any * 255).astype(np.uint8)).save(MASKS / 'changed.png')   # 核对用：只有火的范围和 menu_bg 不同

    # ── 写文件
    LAYERS.mkdir(parents=True, exist_ok=True)
    for p in LAYERS.glob('*.png'):
        p.unlink()
    ent = []

    def save(name, arr, note, extra=None, origin=(0, 0)):
        Image.fromarray(arr).save(LAYERS / f'{name}.png')
        e = {'id': name, 'type': 'image', 'path': f'art/menu/layers/{name}.png', 'displayHeight': int(arr.shape[0] * 2),
             'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'note': note}
        if extra:
            e.update(extra)
        ent.append(e)
        return e

    save('menu_sky', sk, '主菜单第 1 层（最底）天空底，640×360，铺满，左上 (0,0)。看得见的天原样；会动的云底下补了三档蓝灰；'
         '黑烟底下是暗的暴风天（上面暗青灰、往地平线暗褐，带大块起伏，靠近黑烟前沿过渡到原来的天色）。全是色阶分块，没有抖点。')
    for i, (m, ro) in enumerate(clouds, 1):
        t, (cx0, cy0) = crop_rgba(d, m)
        how = ('右边一小段原本被树干挡着（那里是切口），**只能往右飘**：切口一直藏在树干和屏幕右边后面。' if ro else
               '整朵都在天上、没被挡，往哪飘都行。')
        save(f'menu_cloud_{i}', t, f'主菜单第 2 层：一朵云，透明底，{t.shape[1]}×{t.shape[0]}。原位置左上角 = 美术像素 ({cx0}, {cy0})。'
             + how + '飘出屏再从左边绕回（在黑烟、塔、树、骑士后面过）。', {'pos': [cx0, cy0], 'driftRightOnly': ro})
    save('menu_dark', dark_rgba, f'主菜单第 3 层：塔上方那团黑烟（黑暗笼罩），只有烟，{EW}×{EH} 透明底，'
         f'**左上角放在美术像素 (-{epx}, -{epy})**（比屏幕左边、上边各多画了一圈）。往右最多推 {epx} 格、往下最多 {epy} 格'
         '（整格挪；也可以分几档透明度），露出来的地方都还是烟或暗天：不露直边、不露抖点、不带建筑。边缘是原画的参差边，'
         '被塔和地面挡住的那一截按旁边看得见的烟边延伸、加了噪声。', {'pos': [-epx, -epy], 'push': [epx, epy]})
    pf = plume_frames(d, plume, PLUME_FRAMES)
    px0, py0, px1, py1 = bbox(plume)
    sheet = np.concatenate([f[py0:py1, px0:px1] for f in pf], axis=1)
    Image.fromarray(sheet).save(LAYERS / 'menu_plumes.png')
    ent.append({'id': 'menu_plumes', 'type': 'spritesheet', 'path': 'art/menu/layers/menu_plumes.png',
                'frameWidth': int(px1 - px0), 'frameHeight': int(py1 - py0), 'frames': PLUME_FRAMES, 'fps': 6, 'loop': True,
                'displayHeight': int(2 * (py1 - py0)), 'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'pos': [int(px0), int(py0)],
                'note': f'主菜单第 4 层：7 股烟囱烟，{px1 - px0}×{py1 - py0}，{PLUME_FRAMES} 帧往上冒（烟柱形状不变，里面的颜色'
                        f'顺着每股烟的方向从烟囱口往外滚，{PLUME_FRAMES} 帧滚完一圈，首尾接得上）。左上 ({px0}, {py0})。第 0 帧和原图一样。'
                        '建议 5–6 fps。'})
    save('menu_scene', sc_rgba, '主菜单第 5 层：塔 + 远中景 + 农田庄园 + 骑士 + 前景，静态，640×360 透明底（天和烟的地方透明），左上 (0,0)。'
         '窗灯压暗了（亮的在 menu_lights_a/b/c），两个齿轮圆盘里补成暗墙（齿轮在 menu_gear_*）。', {'chimneys': [list(c) for c in CHIMNEYS]})
    for k, (frames, disc, (gx, gy)) in gears.items():
        sheet = np.concatenate(frames, axis=1)
        gcfg = GEARS[k]
        fh, fw = frames[0].shape[:2]
        ax, ay = art_center(gcfg)
        Image.fromarray(sheet).save(LAYERS / f'menu_gear_{k}.png')
        ent.append({'id': f'menu_gear_{k}', 'type': 'spritesheet', 'path': f'art/menu/layers/menu_gear_{k}.png',
                    'frameWidth': fw, 'frameHeight': fh, 'frames': GEAR_FRAMES, 'fps': 8, 'loop': True,
                    'displayHeight': fh * 2, 'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'pos': [gx, gy],
                    'axle': [round(ax, 2), round(ay, 2)],
                    'note': f'主菜单第 6 层：塔上{"大" if k == "big" else "小"}齿轮，{fw}×{fh}，{GEAR_FRAMES} 帧转一圈（每帧 6°，'
                            f'{"顺" if gcfg["dir"] > 0 else "逆"}时针），逐帧画好的，不要代码旋转。左上角 = 美术像素 ({gx}, {gy})；'
                            f'轴心 = 美术像素 ({ax:.1f}, {ay:.1f})（屏幕 ({2 * ax:.0f}, {2 * ay:.0f})），只供参考，按左上角摆就行。第 0 帧和原图一样。'})
    if front.any():
        t, (fx0, fy0) = crop_rgba(d, front)
        save('menu_front', t, f'主菜单第 7 层：大齿轮左下挡在它前面的石檐，{t.shape[1]}×{t.shape[0]}，左上 ({fx0}, {fy0})。叠在齿轮上面。', {'pos': [fx0, fy0]})
    for nm, m in zip('abc', batches):
        t, (lx0, ly0) = crop_rgba(d, m)
        save(f'menu_lights_{nm}', t, f'主菜单第 8 层：窗灯第 {nm} 批（亮的像素，透明底），{t.shape[1]}×{t.shape[0]}，左上 ({lx0}, {ly0})。'
             '三批分开明暗闪；全亮时和原图一样，全灭时露出 menu_scene 里压暗的窗。', {'pos': [lx0, ly0]})
    fr = acid_frames(d, acid, ACID_FRAMES)
    ax0, ay0, ax1, ay1 = bbox(acid)
    sheet = np.concatenate([f[ay0:ay1, ax0:ax1] for f in fr], axis=1)
    Image.fromarray(sheet).save(LAYERS / 'menu_acid.png')
    ent.append({'id': 'menu_acid', 'type': 'spritesheet', 'path': 'art/menu/layers/menu_acid.png', 'frameWidth': int(ax1 - ax0),
                'frameHeight': int(ay1 - ay0), 'frames': ACID_FRAMES, 'fps': 8, 'loop': True, 'displayHeight': int(2 * (ay1 - ay0)),
                'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'pos': [int(ax0), int(ay0)],
                'note': f'主菜单第 9 层：从塔上淌下来的绿液，{ax1 - ax0}×{ay1 - ay0}，{ACID_FRAMES} 帧往下流（每道竖着的液流颜色往下滚，'
                        f'{ACID_FRAMES} 帧滚完一圈，首尾接得上；地上横着的几摊不动）。左上 ({ax0}, {ay0})。第 0 帧和原图一样。'})
    fx0, fy0, fx1, fy1 = bbox(fire_any)
    sheet = np.concatenate([f[fy0:fy1, fx0:fx1] for f in fire], axis=1)
    Image.fromarray(sheet).save(LAYERS / 'menu_fire.png')
    ent.append({'id': 'menu_fire', 'type': 'spritesheet', 'path': 'art/menu/layers/menu_fire.png', 'frameWidth': int(fx1 - fx0),
                'frameHeight': int(fy1 - fy0), 'frames': FIRE_FRAMES, 'fps': 8, 'loop': True, 'displayHeight': int(2 * (fy1 - fy0)),
                'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'pos': [int(fx0), int(fy0)],
                'note': f'主菜单：塔窗冒火，{fx1 - fx0}×{fy1 - fy0}，{FIRE_FRAMES} 帧一圈（首尾接得上）。{len(FIRE_WINDOWS)} 扇窗'
                        '（7 扇原来亮着 + 9 扇新点着）：窗洞里火光明暗、火舌从窗上沿往上舔、火光映墙、窗口上方熏黑（静态）、一颗火星往上飘。'
                        f'左上 ({fx0}, {fy0})。叠在窗灯上面（盖住着火窗的窗灯，窗灯明灭不冲突）、毒液下面。建议 8 fps。'})
    EX.upsert(ent)
    print('层：', ', '.join(e['id'] for e in ent))
    print('云', len(clouds), '朵；灯', [int(m.sum()) for m in batches], '；毒液', int(acid.sum()), '；石檐', int(front.sum()))
    return verify()


# 塔的轮廓（美术像素，对着放大图手描；宁可多包一点烟，不让塔身跟着烟动）
TOWER = [(186, 152), (200, 152), (200, 134), (207, 134), (207, 150), (228, 150), (228, 92), (237, 92), (237, 99), (266, 99),
         (266, 95), (271, 95), (271, 97), (281, 97), (281, 59), (291, 59), (288, 35), (295, 35), (295, 15), (300, 15), (300, 33),
         (319, 33), (319, 42), (324, 42), (324, 48), (335, 48), (335, 49), (342, 49), (342, 66), (348, 66), (348, 57), (356, 57),
         (356, 138), (362, 138), (362, 135), (368, 135), (368, 150), (380, 150), (380, 215), (186, 215)]
PLUME_ROIS = {'p1': (222, 14, 292, 62), 'p2': (330, 14, 352, 51), 'p3': (345, 18, 380, 59), 'p4': (200, 58, 236, 94),
              'p5': (178, 104, 210, 136), 'p6': (360, 112, 385, 137)}


def cmd_masks(force=False):
    """分区遮罩（场景 / 黑烟 / 天 / 烟柱）。都在压暗前的同构图上算（暗处对比大），存到 MASKS。
    1. 场景 = x ≥ 380 用 GrabCut（远山、庄园、骑士、树和天对比够）；x < 380 = 手描的塔轮廓 ∪ 地平线以下。
    2. 剩下的分黑烟 / 天：GrabCut，种子 = 左上大片烟、塔右边烟团 vs 右边几块晴天。x ≥ 500 的「烟」改回天（骑士头发边）。
    3. 烟柱 = 每根烟囱上方的框里、比周围黑烟亮 10 以上的中性灰（远处工厂那股深棕的在 cmd_split 里整团并进来）。
    GrabCut 每次结果可能差几个像素，所以默认不覆盖已有遮罩（--force 才重算）。"""
    if (MASKS / 'scene.png').exists() and not force:
        print('遮罩已存在，不重算（要重算加 --force）')
        return
    u = np.asarray(Image.open(ROOT / 'raw' / 'art' / 'concept' / 'menu' / 'menu_bg_v1_1_px.png').convert('RGB'))[::2, ::2].copy()
    logo = logo_full()

    def R(M, x0, y0, x1, y1, v):
        M[y0:y1, x0:x1] = v
    # 1. 场景
    img = u.copy()
    img[logo] = np.median(u[0:12, 0:200].reshape(-1, 3), axis=0).astype(np.uint8)
    M = np.full((H, W), cv2.GC_PR_BGD, np.uint8)
    for rr in [(0, 160, 640, 360), (240, 20, 360, 170), (490, 100, 610, 170), (520, 0, 640, 40), (610, 0, 640, 200)]:
        R(M, *rr, cv2.GC_PR_FGD)
    for rr in [(0, 232, 640, 360), (0, 200, 240, 232), (275, 75, 333, 200), (245, 125, 350, 200), (298, 40, 322, 75),
               (515, 140, 590, 232), (548, 110, 578, 124), (628, 30, 640, 120)]:
        R(M, *rr, cv2.GC_FGD)
    R(M, 560, 104, 590, 118, cv2.GC_PR_FGD)
    R(M, 0, 0, 640, 8, cv2.GC_BGD)
    M[0:8, 520:640] = cv2.GC_PR_FGD
    for rr in [(0, 0, 10, 150), (0, 0, 230, 150), (360, 0, 450, 45), (225, 0, 285, 35), (400, 40, 440, 60), (440, 85, 500, 112),
               (470, 40, 520, 60), (560, 55, 600, 80), (600, 130, 625, 160)]:
        R(M, *rr, cv2.GC_BGD)
    M[logo] = cv2.GC_BGD
    cv2.grabCut(cv2.cvtColor(img, cv2.COLOR_RGB2BGR), M, None, np.zeros((1, 65)), np.zeros((1, 65)), 8, cv2.GC_INIT_WITH_MASK)
    gc = (M == cv2.GC_FGD) | (M == cv2.GC_PR_FGD)
    poly = np.zeros((H, W), np.uint8)
    cv2.fillPoly(poly, [np.array(TOWER, np.int32)], 1)
    yy, xx = np.mgrid[0:H, 0:W]
    scene = np.zeros((H, W), bool)
    scene[:, 380:] = gc[:, 380:]
    scene |= poly > 0
    scene |= yy >= np.where(xx < 85, 166, np.where(xx < 186, 158, 9999))
    scene[:, :380] |= gc[:, :380] & (yy[:, :380] >= 200)
    # 2. 黑烟 / 天
    img = u.copy()
    img[logo] = (20, 18, 20)
    img[scene] = (0, 0, 0)
    M = np.full((H, W), cv2.GC_PR_FGD, np.uint8)
    M[:, 420:] = cv2.GC_PR_BGD
    for rr in [(0, 0, 230, 150), (225, 0, 290, 30), (360, 0, 450, 45), (360, 60, 400, 110)]:
        R(M, *rr, cv2.GC_FGD)
    for rr in [(440, 85, 500, 112), (470, 40, 520, 60), (560, 55, 600, 80), (600, 130, 625, 160), (540, 90, 600, 105)]:
        R(M, *rr, cv2.GC_BGD)
    M[logo] = cv2.GC_FGD
    M[scene] = cv2.GC_BGD
    cv2.grabCut(cv2.cvtColor(img, cv2.COLOR_RGB2BGR), M, None, np.zeros((1, 65)), np.zeros((1, 65)), 8, cv2.GC_INIT_WITH_MASK)
    smoke = ((M == cv2.GC_FGD) | (M == cv2.GC_PR_FGD)) & ~scene & ~logo
    n, lab, st, _ = cv2.connectedComponentsWithStats(smoke.astype(np.uint8), connectivity=4)
    for i in range(1, n):
        if st[i, 4] < 12:
            smoke[lab == i] = False
    sky = ~scene & ~logo & ~smoke
    n, lab, st, _ = cv2.connectedComponentsWithStats(sky.astype(np.uint8), connectivity=4)
    for i in range(1, n):
        if st[i, 4] < 12:
            smoke[lab == i] = True
            sky[lab == i] = False
    fix = smoke.copy()
    fix[:, :500] = False
    smoke &= ~fix
    sky |= fix
    # 3. 烟柱
    ui = u.astype(int)
    r, g, b = ui[..., 0], ui[..., 1], ui[..., 2]
    L = lum(u)
    neutral = (np.abs(r - b) <= 14) & (np.abs(r - g) <= 14)
    plume = np.zeros((H, W), bool)
    for x0, y0, x1, y1 in PLUME_ROIS.values():
        roi = np.zeros((H, W), bool)
        roi[y0:y1, x0:x1] = True
        c = roi & smoke & neutral & (L > np.median(L[roi & smoke]) + 10)
        plume |= (cv2.morphologyEx(c.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0) & smoke
    MASKS.mkdir(parents=True, exist_ok=True)
    for k, m in (('scene', scene), ('smoke', smoke), ('sky', sky), ('plume', plume)):
        Image.fromarray((m * 255).astype(np.uint8)).save(MASKS / f'{k}.png')
    print('遮罩已重算：场景', int(scene.sum()), '黑烟', int(smoke.sum()), '天', int(sky.sum()), '烟柱', int(plume.sum()))


def compose(frame=0):
    """按层序叠回去（会动的取第 frame 帧）。"""
    m = json.loads(EX.MANIFEST.read_text(encoding='utf-8'))
    A = {a['id']: a for a in m['assets'] if a['id'].startswith('menu_') and a['path'].startswith('art/menu/layers/')}
    order = ['menu_sky'] + sorted(k for k in A if k.startswith('menu_cloud_')) + ['menu_dark', 'menu_plumes', 'menu_scene',
             'menu_gear_big', 'menu_gear_small', 'menu_front', 'menu_lights_a', 'menu_lights_b', 'menu_lights_c', 'menu_fire', 'menu_acid']
    canvas = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    for k in order:
        if k not in A:
            continue
        a = A[k]
        im = Image.open(ROOT / 'public' / 'assets' / a['path']).convert('RGBA')
        if a['type'] == 'spritesheet':
            fw = a['frameWidth']
            i = frame % a['frames']
            im = im.crop((i * fw, 0, (i + 1) * fw, a['frameHeight']))
        x, y = (int(v) for v in a.get('pos', [0, 0]))
        canvas.alpha_composite(im, (max(x, 0), max(y, 0)), (max(-x, 0), max(-y, 0)))
    lg = Image.open(OUT / 'menu_logo.png').convert('RGBA')
    canvas.alpha_composite(lg, LOGO_XY)
    return np.asarray(canvas)[..., :3]


def verify():
    """第 0 帧叠回去：除了火（masks/changed.png），和 menu_bg 逐像素一致。"""
    d = np.asarray(Image.open(OUT / 'menu_bg.png').convert('RGB'))
    c = compose(0)
    diff = (c != d).any(-1)
    ch = np.asarray(Image.open(MASKS / 'changed.png')) > 127 if (MASKS / 'changed.png').exists() else np.zeros((H, W), bool)
    out = int((diff & ~ch).sum())
    print('叠回去和 menu_bg 不同的像素：', int(diff.sum()), '；其中不在火的范围里的：', out)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'bg':
        cmd_bg()
    elif cmd == 'masks':
        cmd_masks('--force' in sys.argv)
    elif cmd == 'split':
        cmd_split()
    elif cmd == 'verify':
        verify()
    else:
        raise SystemExit(__doc__)
