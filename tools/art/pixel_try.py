"""像素风试转：把现有的东西（3 渲 2 的骑士帧、两只小怪、地面）直接缩到像素格 + 限色，看个大概。

    python tools/art/pixel_try.py

不出新图、不花点数、不用显卡。注意：这只是「现有素材转一下」，造型不是按像素格设计的。
输入：raw/art/3d/tripo/static16、run16（512px 渲染帧），public/assets/art/ 里的小怪和地面。
输出：review/美术样张/像素风试转/
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
import knight3d_post as K  # noqa: E402
from make_overview import font, ground  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
T = ROOT / 'raw' / 'art' / '3d' / 'tripo'
ENEMY = ROOT / 'public' / 'assets' / 'art' / 'enemies'
OUT = ROOT / 'review' / '美术样张' / '像素风试转'
INK = np.array(A.hex2rgb(A.OUTLINE), np.float32)
STAND_H = 331.0            # 站姿在 512px 渲染帧里的高度（量过，朝右那帧）


# ---------------------------------------------------------------- 基本操作
def lab(rgb):
    return cv2.cvtColor((np.clip(rgb, 0, 255) / 255.0).astype(np.float32).reshape(-1, 1, 3),
                        cv2.COLOR_RGB2LAB).reshape(-1, 3)


def make_palette(samples, k, seed=3):
    """k-means（Lab 空间）取 k 个颜色。"""
    cv2.setRNGSeed(seed)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.2)
    _, _, centers = cv2.kmeans(lab(samples), k, None, crit, 4, cv2.KMEANS_PP_CENTERS)
    rgb = cv2.cvtColor(centers.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_LAB2RGB).reshape(-1, 3) * 255.0
    return np.clip(rgb, 0, 255).astype(np.float32)


def quantize(rgb, pal):
    """每个像素换成色板里最近的颜色。返回 (图, 色号)。"""
    h, w = rgb.shape[:2]
    d = ((lab(rgb)[:, None, :] - lab(pal)[None, :, :]) ** 2).sum(-1)
    idx = d.argmin(1)
    return pal[idx].reshape(h, w, 3), idx.reshape(h, w)


def to_grid(rgb, a, size):
    """缩到像素格：面积平均缩小，透明度一刀切。"""
    rgb, a = A.resize_rgba(rgb, a, size=size)
    return rgb, a > 0.5


def outline1(rgb, mask):
    """外面加一圈 1 像素的描边。"""
    k = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8)
    big = cv2.dilate(mask.astype(np.uint8), k).astype(bool)
    out = rgb.copy()
    out[big & ~mask] = INK
    return out, big


def up(img, z):
    return np.repeat(np.repeat(img, z, axis=0), z, axis=1)


def paste(canvas, rgb, mask, x, y):
    h, w = mask.shape
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas.shape[1], x + w), min(canvas.shape[0], y + h)
    if x1 <= x0 or y1 <= y0:
        return
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x]
    canvas[y0:y1, x0:x1][m] = rgb[y0 - y:y1 - y, x0 - x:x1 - x][m]


def hard_shadow(canvas, cx, cy, rx, ry, k=0.66):
    ys, xs = np.mgrid[0:canvas.shape[0], 0:canvas.shape[1]]
    m = ((xs - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2 < 1
    canvas[m] *= k


def orphans(idx, mask):
    """孤立像素比例：上下左右没有一个同色邻居的像素。手画的像素画里这个数很低。"""
    same = np.zeros(idx.shape, bool)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        sh = np.roll(idx, (dy, dx), (0, 1))
        shm = np.roll(mask, (dy, dx), (0, 1))
        same |= (sh == idx) & shm
    return float((~same & mask).sum() / max(1, mask.sum()))


# ---------------------------------------------------------------- 骑士
class Knight:
    def __init__(self, height, colors=16):
        self.h = height
        self.s = height / STAND_H
        self.n = round(K.RES * self.s)
        ax, ay = K.anchor_px()
        self.anchor = (round(ax * self.s), round(ay * self.s))
        px = []
        for d in range(0, 16, 2):
            for p in (T / 'static16' / f'd{d:02d}_t0.png', T / 'run16' / f'd{d:02d}_t2.png'):
                rgb, m = self.raw(p)
                px.append(rgb[m])
        self.pal = make_palette(np.concatenate(px), colors)

    def raw(self, path):
        rgb, a = A.load_rgba(path)
        return to_grid(rgb, a, (self.n, self.n))

    def frame(self, path, stats=None):
        rgb, m = self.raw(path)
        rgb, idx = quantize(rgb, self.pal)
        if stats is not None:
            stats.append(orphans(idx, m))
        return outline1(rgb, m)


def enemy(name, scale, colors=10):
    rgb, a = A.load_rgba(ENEMY / f'{name}.png')
    h, w = a.shape
    rgb, m = to_grid(rgb, a, (round(w * scale), round(h * scale)))
    pal = make_palette(rgb[m], colors)
    rgb, idx = quantize(rgb, pal)
    return rgb, m, orphans(idx, m)


def pixel_ground(w, h, seed, colors=10):
    g = ground(w * 2, h * 2, 'mix', seed=seed, scale=0.5)          # 显示大小 → 再缩一半到像素格
    g = cv2.resize(g, (w, h), interpolation=cv2.INTER_AREA)
    pal = make_palette(g.reshape(-1, 3)[::7], colors)
    return quantize(g, pal)[0]


# ---------------------------------------------------------------- 图 1：粗细对比
def density_sheet():
    dirs = (14, 0, 4)
    cols = [('现在的平滑渲染', None), ('64 像素高', 64), ('48 像素高', 48), ('32 像素高', 32)]
    cw, ch, top, show_h = 430, 470, 110, 384
    bg = np.array((74, 76, 60), np.float32)
    sheet = np.zeros((top + ch * len(dirs), cw * len(cols), 3), np.float32)
    sheet[:] = bg
    report = {}
    for ci, (label, hgt) in enumerate(cols):
        kn = Knight(hgt) if hgt else None
        st = []
        for ri, d in enumerate(dirs):
            p = T / 'static16' / f'd{d:02d}_t0.png'
            if kn is None:
                rgb, a = A.load_rgba(p)
                rgb, a = A.pad(rgb, a, 12)
                rgb, a = A.add_outline(rgb, a, 7)
                rgb, a = A.resize_rgba(rgb, a, scale=show_h / STAND_H)
                b = A.bbox(a, 0.5)
                rgb, a = A.crop(rgb, a, b, pad=2)
                x = ci * cw + (cw - a.shape[1]) // 2
                y = top + ri * ch + (ch - a.shape[0]) // 2
                A.over(sheet, rgb, a, x, y)
            else:
                rgb, m = kn.frame(p, st)
                z = show_h // hgt
                ys, xs = np.where(m)
                rgb, m = rgb[ys.min():ys.max() + 1, xs.min():xs.max() + 1], m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
                rgb, m = up(rgb, z), up(m, z)
                paste(sheet, rgb, m, ci * cw + (cw - m.shape[1]) // 2, top + ri * ch + (ch - m.shape[0]) // 2)
        if hgt:
            report[hgt] = float(np.mean(st))
    im = A.to_pil(sheet)
    d = ImageDraw.Draw(im)
    d.text((24, 14), '同一个骑士模型，直接转成像素（没有为像素重新设计造型）', font=font(34, True), fill=(255, 210, 63))
    for ci, (label, hgt) in enumerate(cols):
        d.text((ci * cw + 24, 64), label + ('，16 色' if hgt else ''), font=font(28, True), fill=(240, 240, 240))
    im.save(OUT / '像素风试转_粗细对比.png')
    return report


# ---------------------------------------------------------------- 图 2：场景动图（48 像素高）
def scene_gif(height=48, z=4):
    kn = Knight(height)
    lw, lh = 210, 150
    g = pixel_ground(lw, lh, seed=42)
    rat, rat_m, rat_o = enemy('cog_rat', 0.25)
    gob, gob_m, gob_o = enemy('rivet_goblin', 0.25)
    base = g.copy()
    for spr, m, x, y in ((rat, rat_m, 22, 42), (gob, gob_m, 140, 30)):
        hard_shadow(base, x + m.shape[1] / 2, y + m.shape[0] - 2, m.shape[1] * 0.32, 3)
        paste(base, spr, m, x, y)
    frames, st = [], []
    N, R = 64, 52
    cx, cy = lw / 2, lh / 2 + 30
    for k in range(N):
        th = 360.0 * k / N
        d = int(round(th / 22.5)) % 16
        r = math.radians(th)
        x, y = round(cx + R * math.sin(r)), round(cy + 0.5 * R * math.cos(r))
        cv = base.copy()
        rgb, m = kn.frame(T / 'run16' / f'd{d:02d}_t{k % 8}.png', st)
        hard_shadow(cv, x, y, height * 0.30, 3)
        paste(cv, rgb, m, x - kn.anchor[0], y - kn.anchor[1])
        im = A.to_pil(up(cv, z))
        K.text_bar(im, f'现有素材直接转像素 · 骑士 {height} 像素高 · 放大 {z} 倍', 18)
        frames.append(im)
    K.save_gif(frames, OUT / '像素风试转_场景.gif', 16)
    frames[56].save(OUT / '像素风试转_场景_静帧.png')
    frames[20].save(OUT / '像素风试转_场景_静帧_背面.png')
    return dict(knight_run=float(np.mean(st)), rat=rat_o, goblin=gob_o)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    rep = density_sheet()
    print('孤立像素比例（站姿三个朝向平均）:', {k: round(v, 3) for k, v in rep.items()})
    rep2 = scene_gif()
    print('孤立像素比例（场景，48 像素高）:', {k: round(v, 3) for k, v in rep2.items()})
    print('ok ->', OUT)
