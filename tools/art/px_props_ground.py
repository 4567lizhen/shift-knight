"""四件能打碎的物件「放到地上」（2026-11-25 Jacky：「物品放在场景当中有点太突兀了，就感觉好像是直接用 Photoshop 贴上去的一样」）。

    python tools/art/px_props_ground.py            # 调 crate / barrel / gearbox / boiler，再用新图重出碎裂图，出自检图

量出来的问题（原图对原图，都还没打光）：物件亮度中位 56–75 不比地面（95）亮，但最亮 10% 到 136–156、最亮 1% 到 178–226（地面 113 / 145），
饱和度中位 0.30–0.45、最高 10% 0.51–0.68（地面 0.19 / 0.30，墙 0.09 / 0.30）——跳出来的是高光太白、颜色太艳。
做法（每件同一套）：亮度 100 以上的部分压到 45%；饱和度 ×0.72；左上到右下渐暗 14%、右边和下边一圈再暗一档；贴地两行压暗（AO）；
底边换几颗土色 / 苔色点；最后锁回色板（不用近白：亮度 > 175 的颜色不进）。原图先备份到 raw/art/props_orig/，每次从备份做（可以反复调）。
碎裂图（px_breakables）读的就是这几张，重跑一遍第 0 帧自然对得上。
"""
import colorsys
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PROPS = ROOT / 'public' / 'assets' / 'art' / 'props' / 'px'
ORIG = ROOT / 'raw' / 'art' / 'props_orig'
REVIEW = ROOT / 'review' / '美术样张' / '物件接地'
NAMES = ['crate', 'barrel', 'gearbox', 'boiler']
SPEC = json.loads((ROOT / 'tools' / 'art' / 'px_palette.json').read_text(encoding='utf-8'))
INK = np.array(PAL.rgb(SPEC['base']['ink'][0]), np.uint8)


def lum(rgb):
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def palette():
    cols = [PAL.rgb(h) for g in SPEC['base'].values() for h in g]
    cols = [c for c in cols if lum(np.array(c, float)) <= 175]     # 近白不进：高光只能用暖灰
    return np.array(cols, np.uint8)


def snap(rgb_arr, pal):
    from px_palette import _lab
    flat = rgb_arr.reshape(-1, 3)
    uniq, inv = np.unique(flat, axis=0, return_inverse=True)
    d = ((_lab(uniq)[:, None, :] - _lab(pal)[None, :, :]) ** 2).sum(-1)
    return pal[d.argmin(1)][inv.reshape(-1)].reshape(rgb_arr.shape)


def adjust(a):
    a = a.copy()
    al = a[..., 3] > 0
    H, W = al.shape
    ink = (a[..., :3] == INK).all(-1) & al
    ys, xs = np.where(al)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    rgb = a[..., :3].astype(float) / 255.0
    out = rgb.copy()
    P_ = np.pad(al, 1)
    right_out = ~P_[1:H + 1, 2:W + 2]
    below_out = ~P_[2:H + 2, 1:W + 1]
    # 每列最底下两颗（贴地）
    ao = np.zeros((H, W), int)
    for x in range(W):
        col = np.where(al[:, x])[0]
        if len(col):
            b = col.max()
            ao[b, x] = 2
            if b - 1 >= 0 and al[b - 1, x]:
                ao[b - 1, x] = 1
    for y, x in zip(ys, xs):
        if ink[y, x]:
            continue
        h, s, v = colorsys.rgb_to_hsv(*rgb[y, x])
        s *= 0.72
        Lv = v * 255
        if Lv > 100:
            v = (100 + (Lv - 100) * 0.45) / 255
        t = ((x - x0) / max(1, x1 - x0) + (y - y0) / max(1, y1 - y0)) / 2
        v *= 1.04 - 0.14 * t                                           # 左上来光
        if right_out[y, x] or below_out[y, x]:
            v *= 0.84                                                  # 右边、下边一圈暗一档
        if ao[y, x] == 2:
            v *= 0.72                                                  # 贴地那行
        elif ao[y, x] == 1:
            v *= 0.86
        out[y, x] = colorsys.hsv_to_rgb(h, s, min(1.0, v))
    o = (out * 255).round().clip(0, 255).astype(np.uint8)
    pal = palette()
    o[al & ~ink] = snap(o[al & ~ink][None], pal)[0]
    a[..., :3] = np.where(al[..., None], o, a[..., :3])
    # 底边几颗土 / 苔：每隔几格换一颗，左右两头外面各补一颗（同一行、格子里有空位才补）
    dirt = [np.array(PAL.rgb(c), np.uint8) for c in (SPEC['base']['stone'][0], SPEC['base']['stone'][1], SPEC['base']['moss'][0],
                                                     SPEC['base']['moss'][1])]
    rng = np.random.default_rng(int(a[..., :3].sum()) % 9973)
    for x in range(W):
        col = np.where(al[:, x])[0]
        if len(col) and rng.random() < 0.3:
            a[col.max(), x, :3] = dirt[int(rng.integers(0, len(dirt)))]
    bx = np.where(al[y1])[0]
    for x in (bx.min() - 1, bx.max() + 1):
        if 0 <= x < W and not al[y1, x]:
            a[y1, x] = list(dirt[int(rng.integers(0, 2))]) + [255]
    return a


def stats(a):
    m = a[..., 3] > 0
    px = a[m][:, :3].astype(float) / 255
    L = lum(px) * 255
    S = np.array([colorsys.rgb_to_hsv(*p)[1] for p in px])
    return dict(L中=round(float(np.median(L)), 1), L90=round(float(np.percentile(L, 90)), 1), L99=round(float(np.percentile(L, 99)), 1),
                S中=round(float(np.median(S)), 2), S90=round(float(np.percentile(S, 90)), 2))


def main():
    ORIG.mkdir(parents=True, exist_ok=True)
    rows = []
    for n in NAMES:
        src = ORIG / f'{n}.png'
        if not src.exists():
            shutil.copy(PROPS / f'{n}.png', src)                       # 第一次：先备份原图
        a = np.asarray(Image.open(src).convert('RGBA'))
        b = adjust(a)
        Image.fromarray(b).save(PROPS / f'{n}.png')
        print(n, '前', stats(a), '后', stats(b))
        rows.append((n, a, b))
    REVIEW.mkdir(parents=True, exist_ok=True)
    S_ = 6
    tiles = []
    for n, a, b in rows:
        for x in (a, b):
            bg = Image.new('RGBA', (x.shape[1], x.shape[0]), (58, 54, 50, 255))
            bg.alpha_composite(Image.fromarray(x))
            tiles.append(bg.resize((x.shape[1] * S_, x.shape[0] * S_), Image.NEAREST).convert('RGB'))
    Wd = sum(t.width + 8 for t in tiles)
    out = Image.new('RGB', (Wd, max(t.height for t in tiles)), (20, 20, 20))
    x = 0
    for t in tiles:
        out.paste(t, (x, 0))
        x += t.width + 8
    out.save(REVIEW / '前后_放大.png')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
