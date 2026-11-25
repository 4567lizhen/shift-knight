"""死亡动画自检：每种怪摆三个瞬间（第 0 帧中招 / 第 3 帧倒下 / 最后一帧尸体），一半左右翻，贴实机截图按 2 倍看。"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SHOT = ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图' / '04_120s.png'
OUT = ROOT / 'review' / '美术样张' / '死亡动画'
IDS0 = ['enemy_cog_rat', 'enemy_goblin_wild', 'enemy_goblin_wild_armed', 'enemy_rivet_goblin', 'enemy_steel_bat',
       'enemy_iron_boar', 'enemy_mortar_beetle']
IDS = [i + '_elite' for i in IDS0] if 'elite' in sys.argv else IDS0


def main():
    m = {a['id']: a for a in json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    shot = Image.open(SHOT).convert('RGBA').resize((640, 360), Image.NEAREST)
    x = 30
    for i, eid in enumerate(IDS):
        e = m[eid + '_death']
        a = np.asarray(Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA'))
        cell = e['frameWidth']
        n = e['frames']
        fr = [a[:, k * cell:(k + 1) * cell] for k in range(n)]
        ox, oy = e['origin']
        for j, k in enumerate((0, 3, n - 1)):
            f = fr[k][:, ::-1] if (i + j) % 2 else fr[k]
            gx = x + j * (cell * 0.75)
            gy = 150 + (i % 2) * 110 + (j % 2) * 8
            shot.alpha_composite(Image.fromarray(f), (int(gx - cell * ox), int(gy - cell * oy)))
        x += int(cell * 1.9 * (0.75 if 'elite' in sys.argv else 1))
        if x > 560:
            x = 30
    name = '自检_游戏大小_精英.png' if 'elite' in sys.argv else '自检_游戏大小.png'
    shot.resize((1280, 720), Image.NEAREST).convert('RGB').save(OUT / name)
    print(OUT / name)


def crowd():
    """成片倒下：实机截图上撒 48 具尸体（7 种怪 × 随机第 1–5 种、随机左右翻），按 2 倍看；再出一张只有尸体、按怪分行的总览。"""
    import random
    m = {a['id']: a for a in json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    shot = Image.open(SHOT).convert('RGBA').resize((640, 360), Image.NEAREST)
    rnd = random.Random(7)
    suf = '_elite' if 'elite' in sys.argv else ''

    def corpse(eid, n):
        e = m.get(eid + ('_death' if n == 1 else f'_death{n}'))
        if not e:
            return None, None
        a = np.asarray(Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA'))
        c = e['frameWidth']
        return a[:, (e['frames'] - 1) * c:e['frames'] * c], e
    pts = []
    for _ in range(48):
        eid = rnd.choice(IDS0) + suf
        n = rnd.randint(1, 5)
        f, e = corpse(eid, n)
        if f is None:
            continue
        if rnd.random() < 0.5:
            f = f[:, ::-1]
        pts.append((rnd.randint(40, 600), rnd.randint(120, 330), f, e))
    for x, y, f, e in sorted(pts, key=lambda t: t[1]):
        c = f.shape[0]
        shot.alpha_composite(Image.fromarray(f), (int(x - c * e['origin'][0]), int(y - c * e['origin'][1])))
    name = f'自检_成片倒下{"_精英" if suf else ""}.png'
    shot.resize((1280, 720), Image.NEAREST).convert('RGB').save(OUT / name)
    print(OUT / name)
    # 总览：每种怪一行，第 1–5 种尸体（原大 ×3，纯地面色），第 2、4 个左右翻
    rows = []
    ground = Image.open(SHOT).convert('RGBA').resize((640, 360), Image.NEAREST)
    for eid in [i + suf for i in IDS0]:
        fs = [corpse(eid, n) for n in range(1, 6)]
        fs = [(f, e) for f, e in fs if f is not None]
        if not fs:
            continue
        c = fs[0][0].shape[0]
        crops = []
        for i, (f, e) in enumerate(fs):
            ff = f[:, ::-1] if i % 2 else f
            xs = np.where(ff[..., 3].any(0))[0]
            crops.append(ff[:, xs.min():xs.max() + 1])
        ys = [np.where(cr[..., 3].any(1))[0] for cr in crops]
        top = min(y.min() for y in ys) - 2
        W = sum(cr.shape[1] + 8 for cr in crops) + 8
        g = Image.new('RGBA', (W, c - top), (62, 52, 44, 255))    # 纯地面色，轮廓看得清；按内容宽排，不重叠
        x = 8
        for cr in crops:
            g.alpha_composite(Image.fromarray(np.ascontiguousarray(cr[top:])), (x, 0))
            x += cr.shape[1] + 8
        rows.append(g.resize((g.width * 3, g.height * 3), Image.NEAREST).convert('RGB'))
    Wt = max(r.width for r in rows)
    out = Image.new('RGB', (Wt, sum(r.height + 4 for r in rows)), (12, 12, 12))
    y = 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.height + 4
    name = f'五种尸体_总览{"_精英" if suf else ""}.png'
    out.save(OUT / name)
    print(OUT / name)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if 'crowd' in sys.argv:
        crowd()
    else:
        main()
