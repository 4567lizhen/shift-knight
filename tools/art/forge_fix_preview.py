"""锻造室去警示条 + 铁柱的样张（拼图，不是游戏截图）：按 480×300 美术像素拼一屏，放大 2 倍。

    python tools/art/forge_fix_preview.py          # → review/美术样张/锻造室/样张_去警示条_铁柱.png
    python tools/art/forge_fix_preview.py rollers  # → review/美术样张/锻造室/样张_滚筒_冲压机.png
    python tools/art/forge_fix_preview.py belt_h   # → review/美术样张/锻造室/样张_横传送带.png / .gif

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


if __name__ == '__main__' and sys.argv[1:2] not in (['rollers'], ['belt_h']):
    main()


def rollers_press():
    """滚筒、冲压机新旧对照：→ review/美术样张/锻造室/样张_滚筒_冲压机.png。左旧右新；滚筒装在一段传送带两头；底下一排是冲压机动画第 4 次的帧（整台被压扁，没用）。"""
    out_path = OUT.parent / '样张_滚筒_冲压机.png'
    old = {k: Image.open(IMG / f'old_{k}.png').convert('RGBA') for k in ('roller_v', 'roller_h', 'press')}
    old = {k: v.crop(v.getbbox()) for k, v in old.items()}
    new = {'roller_v': frames('forge_px_roller_v')[0], 'roller_h': frames('forge_px_roller_h')[0], 'press': frames('forge_px_mach_press')[0]}
    belt_h, belt_v = frames('forge_px_belt_h')[0], frames('forge_px_belt_v')[0]
    fl = frames('forge_px_floor')
    w, h = 520, 200
    c = Image.new('RGBA', (w, h))
    for y in range(0, h, 32):
        for x in range(0, w, 32):
            c.alpha_composite(fl[(x // 32 + y // 32) % 5], (x, y))
    for col, src in ((0, old), (1, new)):
        ox = 10 + col * 260
        for x in range(ox + 10, ox + 100, belt_h.width):                 # 横带 + 两头竖滚筒
            c.alpha_composite(belt_h, (x, 30))
        rv = src['roller_v']
        c.alpha_composite(rv, (ox + 10 - rv.width // 2, 30 + belt_h.height // 2 - rv.height // 2))
        c.alpha_composite(rv, (ox + 106 - rv.width // 2, 30 + belt_h.height // 2 - rv.height // 2))
        for y in range(100, 190, belt_v.height):                          # 竖带 + 两头横滚筒
            c.alpha_composite(belt_v, (ox + 30, y))
        rh = src['roller_h']
        c.alpha_composite(rh, (ox + 30 + belt_v.width // 2 - rh.width // 2, 100 - rh.height // 2))
        pr = src['press']
        c.alpha_composite(pr, (ox + 250 - pr.width, h - 4 - pr.height))
    arr = np.asarray(c).astype(float)
    arr[..., :3] *= np.array([0x9e, 0xa2, 0xb4]) / 255 * 0.9
    big = Image.fromarray(arr.astype(np.uint8)).resize((w * 2, h * 2), Image.NEAREST)
    an = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge' / 'anim_forge_press2_6903_6914'
    fr = [Image.open(f).convert('RGBA') for f in sorted(an.glob('[0-9][0-9].png'))]
    strip = Image.new('RGBA', (len(fr) * fr[0].width, fr[0].height), (60, 62, 66, 255))
    for i, f in enumerate(fr):
        strip.alpha_composite(f, (i * f.width, 0))
    strip = strip.resize((strip.width * 2 // 2, strip.height * 2 // 2), Image.NEAREST)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 16)
    out = Image.new('RGBA', (max(big.width, strip.width), 34 + big.height + 34 + strip.height), (24, 24, 26, 255))
    d = ImageDraw.Draw(out)
    d.text((10, 6), '左：旧（黄黑警示条）    右：新（铸铁支架 / 中世纪螺旋压机）——滚筒装在传送带两头，冲压机在右下', font=font, fill=(255, 225, 150))
    out.alpha_composite(big, (0, 34))
    d.text((10, 34 + big.height + 6), '冲压机逐帧动画（第 4 次）：第 3、4 帧整台机器被压矮 8 格，四次都这样，所以先交静止的一帧', font=font, fill=(255, 225, 150))
    out.alpha_composite(strip, (0, 34 + big.height + 34))
    out.convert('RGB').save(out_path)
    print('→', out_path)


if __name__ == '__main__' and sys.argv[1:2] == ['rollers']:
    rollers_press()


def belt_h():
    """横传送带新旧对照：→ review/美术样张/锻造室/样张_横传送带.png（静的）+ 样张_横传送带.gif（8 帧在走）。上旧下新，两头装滚筒；右边放竖带对照（没改）。"""
    old_sheet = Image.open(IMG / 'old_belt_h_sheet.png').convert('RGBA')
    old = [old_sheet.crop((i * 16, 0, (i + 1) * 16, 37)) for i in range(old_sheet.width // 16)]
    new = frames('forge_px_belt_h')
    rv = frames('forge_px_roller_v')[0]
    bv = frames('forge_px_belt_v')
    fl = frames('forge_px_floor')
    w, h = 260, 120

    def frame(k):
        c = Image.new('RGBA', (w, h))
        for y in range(0, h, 32):
            for x in range(0, w, 32):
                c.alpha_composite(fl[(x // 32 + y // 32) % 5], (x, y))
        for row, src in ((0, old), (1, new)):
            y = 12 + row * 52
            for x in range(20, 180, 16):
                c.alpha_composite(src[k % len(src)], (x, y))
            for x in (20, 180):
                c.alpha_composite(rv, (x - rv.width // 2, y + 18 - rv.height // 2))
        for y in range(0, h, bv[0].height):
            c.alpha_composite(bv[k % len(bv)], (200, y))
        a = np.asarray(c).astype(float)
        a[..., :3] *= np.array([0x9e, 0xa2, 0xb4]) / 255 * 0.9
        return Image.fromarray(a.astype(np.uint8)).resize((w * 3, h * 3), Image.NEAREST)

    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 16)
    shots = []
    for k in range(8):
        f = frame(k)
        out = Image.new('RGBA', (f.width, f.height + 30), (24, 24, 26, 255))
        ImageDraw.Draw(out).text((10, 5), '上：旧（导轨亮黄虚线）  下：新（暗铸铁导轨）  右：竖带（没改，素铜边）  放大 3 倍', font=font, fill=(255, 225, 150))
        out.alpha_composite(f, (0, 30))
        shots.append(out.convert('RGB'))
    shots[0].save(OUT.parent / '样张_横传送带.png')
    shots[0].save(OUT.parent / '样张_横传送带.gif', save_all=True, append_images=shots[1:], duration=1000 // 15, loop=0)
    print('→', OUT.parent / '样张_横传送带.png', '/ .gif')


if __name__ == '__main__' and sys.argv[1:2] == ['belt_h']:
    belt_h()
