"""档位热量表样图（2026-11-25，只出样图给 Jacky 挑，不是游戏素材）。

    python tools/art/hud_concept.py <Codex 原图.png> <方案名> [表宽=104]

Codex 一张图里并排画了同一个表的三个状态（1 档凉 / 3 档中热 / 5 档快过热），背景是平的 #201818。
这里：按背景色把三份切开 → 每份按面积平均缩到游戏大小（表宽约 104 美术像素）→ 压到色板（色板全套 + 热量信号色 +
图里自动挑的 32 色，逐像素 Lab 最近）→ 去背景 → 贴到 640×360 实机截图左下角（离边 6）。
出：review/美术样张/档位热量表样图/<方案名>.png —— 上排三张左下角（游戏大小 = 2 倍），下排三个状态 4 倍放大；
另出 <方案名>_全屏.png（3 档那张整屏 1280×720，看占屏多大）。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图'
OUT = ROOT / 'review' / '美术样张' / '档位热量表样图'
BG = np.array([0x20, 0x18, 0x18], float)
LABEL = {'样图A_剑格': 'A  Crossguard', '样图B_纹章盾': 'B  Heraldic shield', '样图C_炉门': 'C  Furnace door'}
SIGNAL = ['#f4b446', '#f6a238', '#f8882c', '#f66a28', '#ee4c1e', '#ffeaa4', '#ffffff', '#ffd878', '#be481a', '#5e200c']


def lab(rgb):
    a = rgb.astype(float) / 255.0
    a = np.where(a > 0.04045, ((a + 0.055) / 1.055) ** 2.4, a / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = a @ M.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def split3(im):
    """按「和背景色差多少」找前景，按列投影切成三份（取三段最宽的前景列段）。"""
    global BG
    a = np.asarray(im.convert('RGB')).astype(float)
    BG = np.median(np.array([a[5, 5], a[5, -5], a[-5, 5], a[-5, -5], a[a.shape[0] // 2, 5]]), 0)   # 背景色按四角实量
    fg = np.abs(a - BG).sum(-1) > 40
    cols = fg.sum(0) > 2
    segs, x = [], 0
    W = len(cols)
    while x < W:
        if cols[x]:
            s = x
            while x < W and cols[x]:
                x += 1
            segs.append((s, x))
        x += 1
    # 合并间隔很小的段（同一个表里的空隙）
    merged = []
    for s, e in segs:
        if merged and s - merged[-1][1] < 10:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    merged = sorted(sorted(merged, key=lambda t: t[1] - t[0], reverse=True)[:3])
    # 三份用同一个切框：表身左右范围按「下半截」（没有火、没有蒸汽的地方）量，框 = 最宽的表身 + 两边各留 18%，
    # 以各自表身中心对齐；上下 = 三份里最高的火尖到最低的底边。这样三个状态缩放比例一样、表身不左右跳。
    bodies, tops, bots = [], [], []
    for s_, e_ in merged:
        rows = np.where(fg[:, s_:e_].sum(1) > 2)[0]
        top, bot = rows.min(), rows.max()
        lower = fg[top + int((bot - top) * 0.55):bot + 1, s_:e_]
        xs = np.where(lower.sum(0) > 1)[0]
        bodies.append((s_ + xs.min(), s_ + xs.max() + 1))
        tops.append(top)
        bots.append(bot)
    bw = max(b - a_ for a_, b in bodies)
    half = int(bw * (0.5 + 0.18))
    top, bot = min(tops), max(bots)
    out = []
    for (a_, b), (s_, e_) in zip(bodies, merged):
        c = (a_ + b) // 2
        own = a.copy()                                        # 别的份所在的列填背景色，免得切进来
        own[:, :s_] = BG
        own[:, e_:] = BG
        own_im = Image.fromarray(own.astype(np.uint8))
        out.append(own_im.crop((c - half, top, c + half, bot + 1)))
    split3.body_w = bw
    split3.box_w = 2 * half
    return out


def trim_alpha(a):
    """三份一起裁：只裁左右下的透明边，左右各留到前景为止（三份左右裁的量不一样会让表身跳，所以只裁上面的空白）。"""
    ys = np.where(a[..., 3].any(1))[0]
    return a[ys.min():]


def pixelize(piece, width, pal_lab, pal_rgb):
    h = max(1, round(piece.height * width / piece.width))
    a = np.asarray(piece.convert('RGB').resize((width, h), Image.BOX)).astype(float)
    fg = np.abs(a - BG).sum(-1) > 36
    L = lab(a.reshape(-1, 3)).reshape(h, width, 3)
    d = ((L[:, :, None, :] - pal_lab[None, None]) ** 2).sum(-1)
    idx = d.argmin(-1)
    out = np.zeros((h, width, 4), np.uint8)
    out[..., :3] = pal_rgb[idx]
    out[..., 3] = np.where(fg, 255, 0)
    # 去掉孤立的单像素前景（背景压缩噪点）
    P = np.pad(fg, 1)
    nb = P[0:h, 1:width + 1].astype(int) + P[2:h + 2, 1:width + 1] + P[1:h + 1, 0:width] + P[1:h + 1, 2:width + 2]
    out[fg & (nb == 0)] = 0
    return out


def main(src, name, width=104):
    im = Image.open(src)
    pieces = split3(im)
    a = np.asarray(im.convert('RGB').resize((im.width // 4, im.height // 4), Image.BOX))
    auto = Image.fromarray(a).quantize(colors=32, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = np.array(auto.getpalette()[:96], np.uint8).reshape(-1, 3)
    fixed = [PAL.rgb(h) for g in ('base', 'enemy', 'prop_glow') for r in PAL.SPEC[g].values() for h in r]
    fixed += [PAL.rgb(h) for h in SIGNAL]
    pal = np.unique(np.vstack([pal, np.array(fixed, np.uint8)]), axis=0)
    pal = pal[np.abs(pal.astype(float) - BG).sum(-1) > 20]          # 背景色本身不要
    pal_lab = lab(pal)
    box_w = round(width * split3.box_w / split3.body_w)          # width = 表身宽（美术像素）
    states = [pixelize(p, box_w, pal_lab, pal) for p in pieces]
    states = [trim_alpha(s_) for s_ in states]
    OUT.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(states):
        Image.fromarray(s).save(OUT / f'{name}_状态{i + 1}.png')
    # 上排：三张实机截图左下角（640×360 里取左下 240×150，2 倍 = 游戏大小）
    shots = ['04_120s.png', '11_330s_dense.png', '07_topgear_hot.png']
    crops = []
    full = None
    left = min(int(np.where(s_[..., 3].any(0))[0].min()) for s_ in states)   # 三份一起往左挪：表身最左那列贴到离边 6
    for i, s in enumerate(states):
        shot = Image.open(SHOTS / shots[i]).convert('RGBA').resize((640, 360), Image.NEAREST)
        spr = Image.fromarray(s)
        shot.alpha_composite(spr, (6 - left, 360 - 6 - spr.height))
        if i == 1:
            full = shot.resize((1280, 720), Image.NEAREST).convert('RGB')
        cw, ch = 240, 150
        crops.append(shot.crop((0, 360 - ch, cw, 360)).resize((cw * 2, ch * 2), Image.NEAREST).convert('RGB'))
    zooms = []
    for s in states:
        bg = Image.new('RGBA', (s.shape[1], s.shape[0]), (34, 28, 26, 255))
        bg.alpha_composite(Image.fromarray(s))
        zooms.append(bg.resize((s.shape[1] * 4, s.shape[0] * 4), Image.NEAREST).convert('RGB'))
    W = max(sum(c.width for c in crops) + 16, sum(z.width for z in zooms) + 16)
    H = max(c.height for c in crops) + max(z.height for z in zooms) + 60
    sheet = Image.new('RGB', (W, H), (16, 14, 14))
    d = ImageDraw.Draw(sheet)
    x = 0
    for i, c in enumerate(crops):
        sheet.paste(c, (x, 20))
        x += c.width + 8
    d.text((4, 4), f'{LABEL.get(name, name)}  -  game size (2x): gear 1 cold / gear 3 warm / gear 5 about to overheat', fill=(255, 220, 120))
    y0 = 20 + max(c.height for c in crops) + 20
    d.text((4, y0 - 16), '4x zoom', fill=(255, 220, 120))
    x = 0
    zh = max(z.height for z in zooms)
    for z in zooms:                                             # 底对齐：表身在同一高度
        sheet.paste(z, (x, y0 + zh - z.height))
        x += z.width + 8
    sheet.save(OUT / f'{name}.png')
    full.save(OUT / f'{name}_全屏.png')
    print(name, '三份大小', [s.shape[:2] for s in states], '颜色数', len(pal))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 104)
