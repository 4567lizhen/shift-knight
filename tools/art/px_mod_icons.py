"""机械改造卡面图标：3 种改造 × 3 级 = 9 个 32×32（2026-11-25 主线派活 P7）。

    python tools/art/px_mod_icons.py gen            # PixelLab /create-image-pixen，每个图标 2 个候选（种子 9301 / 9302），存 raw/art/pixellab/icons/
    python tools/art/px_mod_icons.py pick a,b,...   # 9 个各挑哪个候选（a / b = 第一轮两个种子，c / d = 重出那两个），锁色板、出图、登记 manifest、出自检图

三条线各一个主色，卡面上一眼分得开：火箭冲刺 = 橙 / 黄铜，零档射击 = 冷蓝 / 钢，过热斩击 = 红 / 银。透明底、深色描边、居中。
"""
import base64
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
RAW = ROOT / 'raw' / 'art' / 'pixellab' / 'icons'
OUT = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '改造图标'
STYLE = ('A single game UI icon, pixel art, 32x32, bold simple readable silhouette that fills most of the square, thick dark outline, '
         'centered, steampunk-medieval metal and brass, strong light from the top left, transparent background, no text, no letters, no frame. ')
ICONS = [  # (编号, 中文, 描述)
    ('ui_mod_rocket_1', '导弹冲刺', 'A brass steampunk missile flying diagonally up to the right with a bright orange flame and a short smoke trail.'),
    ('ui_mod_rocket_2', '磁力炸弹', 'A big red-and-steel horseshoe magnet pulling small brass gears and bolts flying toward it, orange sparks.'),
    ('ui_mod_rocket_3', '冲击波回收', 'A thin glowing orange circle (a shockwave ring) floating on its own, with four small orange arrows on the ring pointing inward to its center, a tiny brass gear in the middle. Nothing else around it: no square tile, no border, no frame, empty transparent corners.'),
    ('ui_mod_zero_1', '零档射击', 'A steel gatling gun barrel firing to the right with a small icy blue muzzle flash, mounted on a round brass gear dial.'),
    ('ui_mod_zero_2', '火力倾斜', 'A steel gun barrel on the left firing a long widening cone of icy blue bullets to the right, the cone grows wider and longer.'),
    ('ui_mod_zero_3', '子弹时间', 'A brass hourglass with icy blue sand and one silver bullet frozen in mid-air in front of it, cold blue glow.'),
    ('ui_mod_slash_1', '升档斩击', 'A silver sword thrusting forward to the upper right with white speed lines behind it and a small red upward arrow.'),
    ('ui_mod_slash_2', '过热斩击', 'A red-hot glowing sword pointing up, the blade glowing orange-red with heat and small flames licking along it.'),
    ('ui_mod_slash_3', '连锁斩击', 'Three short curved red sword-slash streaks joined end to end in a zigzag from the bottom left to the top right, like a lightning bolt made of sword cuts, small white sparks at each joint. Nothing else around it: no square tile, no border, no frame, empty transparent corners.'),
]
SEEDS = (9301, 9302)
RESEED = {'ui_mod_rocket_3': (9303, 9304), 'ui_mod_slash_3': (9303, 9304)}   # 第一轮两个候选都画成带方框的底块 → 改描述重出，存成 c / d


def gen():
    RAW.mkdir(parents=True, exist_ok=True)
    for iid, zh, desc in ICONS:
        seeds = [(k, sd) for k, sd in zip('ab', SEEDS)] + [(k, sd) for k, sd in zip('cd', RESEED.get(iid, ()))]
        for k, seed in seeds:
            p = RAW / f'{iid}_{k}.png'
            if p.exists():
                continue
            r = P.create_image_pixen(STYLE + desc, 32, 32, note=f'改造图标 {iid} {zh}', no_background=True, seed=seed)
            p.write_bytes(base64.b64decode(r['image']['base64']))
            print('  ', p.name, flush=True)
    return {'icons': len(ICONS) * len(SEEDS)}


def sheet(paths, labels, out, S=6):
    tiles = []
    for p in paths:
        im = Image.open(p).convert('RGBA')
        bg = Image.new('RGBA', im.size, (46, 40, 36, 255))
        bg.alpha_composite(im)
        tiles.append(bg.resize((im.width * S, im.height * S), Image.NEAREST))
    cols = 6
    W = cols * (tiles[0].width + 8)
    rows = (len(tiles) + cols - 1) // cols
    o = Image.new('RGB', (W, rows * (tiles[0].height + 22)), (16, 16, 16))
    d = ImageDraw.Draw(o)
    for i, (t, lb) in enumerate(zip(tiles, labels)):
        x, y = (i % cols) * (t.width + 8), (i // cols) * (t.height + 22)
        o.paste(t.convert('RGB'), (x, y + 18))
        d.text((x + 2, y + 2), lb, fill=(255, 220, 120))
    o.save(out)
    return out


def candidates():
    REVIEW.mkdir(parents=True, exist_ok=True)
    paths, labels = [], []
    for iid, zh, desc in ICONS:
        for k in 'abcd':
            if not (RAW / f'{iid}_{k}.png').exists():
                continue
            paths.append(RAW / f'{iid}_{k}.png')
            labels.append(f'{iid[7:]} {k}')
    return sheet(paths, labels, REVIEW / '候选_放大6倍.png')


# 图标色板 = 游戏色板（base + 敌人色）+ 能量球那条青 + 档位表那套火色 / 锁死红（HUD 本来就在用，卡面三条线才分得开颜色）
HUD_FIRE = ['#ffeaa4', '#ffd878', '#f4b446', '#f6a238', '#f8882c', '#f66a28', '#ee4c1e', '#be481a', '#c8341c', '#8e2414', '#5e200c']


def icon_palette():
    cols = PAL.hexes('enemy') + [c for ramp in PAL.SPEC['energy'].values() for c in ramp] + HUD_FIRE
    return np.array([PAL.rgb(h) for h in dict.fromkeys(cols)], np.uint8)


def clean(a):
    """锁图标色板、去半透明（阿尔法 < 128 的去掉，其余全不透明）、去 1–2 格的孤立碎点。"""
    import cv2
    a = a.copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    pal = icon_palette()
    m = a[..., 3] > 0
    px = a[m][:, :3]
    uniq, inv = np.unique(px, axis=0, return_inverse=True)
    d = ((PAL._lab(uniq)[:, None, :] - PAL._lab(pal)[None, :, :]) ** 2).sum(-1)
    a[m, :3] = pal[d.argmin(1)][inv.reshape(-1)]
    al = (a[..., 3] > 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(al, connectivity=8)
    for i in range(1, n):
        if st[i, 4] <= 2:
            a[lab == i] = 0
    return a


def pick(choice):
    import px_export_showroom as EX
    OUT.mkdir(parents=True, exist_ok=True)
    ent, paths = [], []
    for (iid, zh, desc), k in zip(ICONS, choice):
        a = clean(np.asarray(Image.open(RAW / f'{iid}_{k}.png').convert('RGBA')))
        Image.fromarray(a).save(OUT / f'{iid}.png')
        paths.append(OUT / f'{iid}.png')
        ent.append({'id': iid, 'type': 'image', 'path': f'art/ui/px/{iid}.png', 'width': 32, 'height': 32, 'displayHeight': 64,
                    'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                    'note': f'机械改造卡面图标：{zh}（{iid}）。32×32 透明底，深色描边，锁图标色板（游戏色板 + 能量青 + 档位表火色 / 锁死红）；火箭线橙 / 黄铜、零档线冷蓝 / 钢、斩击线红 / 银。'})
    EX.upsert(ent)
    REVIEW.mkdir(parents=True, exist_ok=True)
    sheet(paths, [i[0][7:] + ' ' + i[1] for i in ICONS], REVIEW / '定稿9个_放大6倍.png')
    # 游戏大小：2 倍，摆在暗底卡面色块上
    W = 9 * 76 + 8
    o = Image.new('RGB', (W, 92), (20, 18, 16))
    for i, p in enumerate(paths):
        im = Image.open(p).convert('RGBA').resize((64, 64), Image.NEAREST)
        card = Image.new('RGBA', (70, 80), (54, 46, 40, 255))
        card.alpha_composite(im, (3, 8))
        o.paste(card.convert('RGB'), (8 + i * 76, 6))
    o.save(REVIEW / '游戏大小_2倍.png')
    print(REVIEW)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'gen':
        PR.step('mod_icons', 2 * len(ICONS) + 6, lambda s_: gen())
        print(candidates())
    elif a and a[0] == 'cands':
        print(candidates())
    elif a and a[0] == 'pick':
        pick(a[1].split(','))
    else:
        raise SystemExit(__doc__)
