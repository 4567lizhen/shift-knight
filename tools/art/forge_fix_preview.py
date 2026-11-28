"""锻造室去警示条 + 铁柱的样张（拼图，不是游戏截图）：按 480×300 美术像素拼一屏，放大 2 倍。

    python tools/art/forge_fix_preview.py        # → review/美术样张/锻造室/样张_去警示条_铁柱.png

- 北墙：新墙顶（forge_px_cap）在墙面上面，墙面照旧；西墙只有墙顶（转 90°，铆钉边朝场内）。
- 右半边一块会沉的地板：四周新钢边（forge_px_rim，竖边转 90°），画在工段那一侧。
- 两根铁柱候选，各压在一块 80×80 的方形阴影上（落地时柱子底边 = 阴影南边），骑士比大小。
- 右边：第二关小地图旧 / 新对照（放大 3 倍）。
光照只是整体压暗一点（照 forge.ts 的 ambient 近似），没打灯。
"""
import json
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'public' / 'assets'
M = {a['id']: a for a in json.loads((A / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
OUT = ROOT / 'review' / '美术样张' / '锻造室' / '样张_去警示条_铁柱.png'
IMG = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge' / 'img'
W, H = 480, 300


def frames(eid):
    e = M[eid]
    im = Image.open(A / e['path']).convert('RGBA')
    w = e.get('frameWidth', im.width)
    h = e.get('frameHeight', im.height)
    return [im.crop((i * w, 0, (i + 1) * w, h)) for i in range(im.width // w)]


def scene(pillars):
    rnd = random.Random(3)
    fl = frames('forge_px_floor')
    plain = M['forge_px_floor'].get('plainFrames', 5)
    c = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    for y in range(0, H, 32):
        for x in range(0, W, 32):
            c.alpha_composite(fl[rnd.randrange(plain) if rnd.random() < 0.7 else rnd.randrange(len(fl))], (x, y))
    cap = frames('forge_px_cap')[0]
    wall = frames('forge_px_wall')
    top = cap.height + wall[0].height
    for x in range(0, W, cap.width):                      # 北墙：墙顶在上、墙面在下
        c.alpha_composite(cap, (x, 0))
    for x in range(0, W, wall[0].width):
        c.alpha_composite(rnd.choice(wall), (x, cap.height))
    capv = cap.rotate(90, expand=True)                   # 西墙：只有墙顶，转 90°（铆钉边朝场内 = 朝右）
    capv = capv.transpose(Image.FLIP_LEFT_RIGHT) if False else capv
    for y in range(top, H, capv.height):
        c.alpha_composite(capv, (0, y))
    rim = frames('forge_px_rim')[0]
    rimv = rim.rotate(90, expand=True)
    x0, y0, y1 = 330, 150, H                             # 会沉的一块：x ≥ 330、y ≥ 150
    for x in range(x0, W, rim.width):
        c.alpha_composite(rim, (x, y0))
    for y in range(y0, y1, rimv.height):
        c.alpha_composite(rimv, (x0, y))
    shade = np.asarray(c).astype(float)
    shade[..., :3] *= np.array([0x9e, 0xa2, 0xb4]) / 255 * 0.85
    c = Image.fromarray(shade.astype(np.uint8))
    for (px, py), pim in pillars:                        # 方形阴影 80×80（脚印），柱子底边 = 阴影南边
        sh = Image.new('RGBA', (80, 80), (0, 0, 0, 150))
        c.alpha_composite(sh, (px - 40, py - 80))
        c.alpha_composite(pim, (px - pim.width // 2, py - pim.height))
    kn = M['knight_px_skate_south']
    k = frames('knight_px_skate_south')[0]
    ox, oy = kn.get('origin', (0.5, 0.75))
    c.alpha_composite(k, (int(250 - k.width * ox), int(262 - k.height * oy)))
    return c


def main():
    sys.path.insert(0, str(ROOT / 'tools' / 'art'))
    import px_forge as F
    import px_spire_export as X
    pal = F.B['ink'] + F.B['iron'] + F.COLD + F.B['rust'][:2]
    pick = {n: Image.fromarray(X.crop(X.black_edge(X.snap(X.keyed(IMG / f'{n}.png'), pal)))) for n in ('forge_pillar4_6453', 'forge_pillar_v2_6601_1')}
    pub = A / 'art' / 'forge' / 'forge_pillar.png'
    pillars = [((140, 270), Image.open(pub).convert('RGBA') if pub.exists() else pick['forge_pillar4_6453']),
               ((410, 270), pick['forge_pillar_v2_6601_1'])]
    big = scene(pillars).resize((W * 2, H * 2), Image.NEAREST)
    old = Image.open(ROOT / 'raw' / 'art' / 'levelui' / '旧_ui_lvl_terrain_2_警示条.png').convert('RGBA')
    new = Image.open(A / 'art' / 'ui' / 'px' / 'ui_lvl_terrain_2.png').convert('RGBA')
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 16)
    side = Image.new('RGBA', (old.width * 3 + 20, H * 2), (24, 24, 26, 255))
    sd = ImageDraw.Draw(side)
    for i, (t, im) in enumerate((('第二关小地图：旧（黄黑警示边）', old), ('新（碳黑铸铁缝）', new))):
        y = 10 + i * (im.height * 3 + 40)
        sd.text((10, y), t, font=font, fill=(255, 225, 150))
        side.alpha_composite(im.resize((im.width * 3, im.height * 3), Image.NEAREST), (10, y + 24))
    out = Image.new('RGBA', (big.width + side.width, big.height + 34), (24, 24, 26, 255))
    d = ImageDraw.Draw(out)
    d.text((10, 6), '锻造室（拼图示意，不是游戏截图）：上面北墙 + 新墙顶，左边西墙墙顶，右下会沉的地板 + 新钢边；铁柱左 = 交的那张、右 = 正面机位备选', font=font, fill=(255, 225, 150))
    out.alpha_composite(big, (0, 34))
    out.alpha_composite(side, (big.width, 34))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.convert('RGB').save(OUT)
    print('→', OUT)


if __name__ == '__main__':
    main()
