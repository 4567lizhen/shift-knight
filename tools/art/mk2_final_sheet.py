"""MK II 二、三阶段动作导出后的总表（给 Jacky 看）+ 每段一张动图。读 public/assets/art/bosses/mk2/ 里导出的图。

    python tools/art/mk2_final_sheet.py [游戏截图 ...]
    → review/美术样张/锻造室/MKII_二三阶段动作_成品.png + MKII_<段>.gif
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'public' / 'assets' / 'art' / 'bosses' / 'mk2'
OUT = ROOT / 'review' / '美术样张' / '锻造室'
BG = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'edge_pour' / 'new2' / 'e_00.png'
BX, BY = 10, 290
F = 'C:/Windows/Fonts/msyhbd.ttc'
MAN = {a['id']: a for a in json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}


def font(n):
    return ImageFont.truetype(F, n)


def frames(eid):
    e = MAN[eid]
    im = Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA')
    c = e['frameWidth']
    return [im.crop((i * c, 0, i * c + c, c)) for i in range(e['frames'])]


def composed(eid, plates=(1, 2, 3, 4), holes=()):
    body = frames(eid)
    out = []
    for i, b in enumerate(body):
        f = b.copy()
        for k in holes:
            hid = f'{eid}_hole{k}_glow'
            if hid in MAN:
                f.alpha_composite(frames(hid)[i])
        for k in plates:
            pid = f'{eid}_plate{k}'
            if pid in MAN:
                f.alpha_composite(frames(pid)[i])
        if f'{eid}_glow' in MAN:
            f.alpha_composite(frames(f'{eid}_glow')[i])
        out.append(f)
    return out


def on_floor(fr, k=2):
    c = fr.width
    bg = Image.open(BG).convert('RGBA').crop((BX, BY, BX + c * k, BY + c * k))
    bg.alpha_composite(fr.resize((c * k, c * k), Image.NEAREST))
    return bg.convert('RGB')


def main(shots):
    W = 2600
    s = Image.new('RGB', (W, 4200), (22, 22, 28))
    d = ImageDraw.Draw(s)
    d.text((30, 20), 'MK II 第二、三阶段：动作和护甲（已导出进游戏）', fill=(245, 232, 200), font=font(52))
    d.text((30, 92), '都是游戏里的大小（2 倍），垫第二关平台地板；动图另附。腿和电缆之间的 1–3 格细缝照你说的放行', fill=(180, 176, 168), font=font(26))
    y = 150

    def row(title, ims, labels, color=(255, 210, 120), size=None):
        nonlocal y
        d.text((30, y), title, fill=color, font=font(34))
        y += 52
        x = 30
        h = 0
        for im, lab in zip(ims, labels):
            if size:
                im = im.resize(size, Image.NEAREST)
            s.paste(im, (x, y))
            d.text((x + 6, y + 4), lab, fill=(255, 255, 255), font=font(22))
            x += im.width + 12
            h = max(h, im.height)
        y += h + 26

    crawl = composed('mk2_cockpit')
    row('二阶段 · 爬（8 帧循环，14 帧 / 秒）', [on_floor(crawl[i]) for i in (0, 2, 4, 6)], [f'第 {i + 1} 帧' for i in (0, 2, 4, 6)])
    dash = composed('mk2_cockpit_dash')
    row('二阶段 · 冲刺（8 帧循环，18 帧 / 秒）：腿全张开往前扑', [on_floor(dash[i]) for i in (0, 2, 4, 6)], [f'第 {i + 1} 帧' for i in (0, 2, 4, 6)])
    fire = composed('mk2_cockpit_fire')
    row('二阶段 · 开火（9 帧，火箭弹和子弹扇射共用）：烟囱喷火、洞里的绿光一起亮', [on_floor(fire[i]) for i in (0, 3, 5, 7)], [f'第 {i + 1} 帧' for i in (0, 3, 5, 7)])
    steps = [((1, 2, 3, 4), (), '四片都在'), ((2, 3, 4), (1,), '碎了左肩甲'), ((3, 4), (1, 2), '再碎右肩甲'), ((), (1, 2, 3, 4), '全碎了')]
    row('二阶段 · 护甲一片片碎（碎了露出发绿的管线，那块发光）', [on_floor(composed('mk2_cockpit', p, h)[0]) for p, h, _ in steps], [lab for *_, lab in steps])
    idle = composed('mk2_core')
    row('三阶段 · 待机（4 帧循环，6 帧 / 秒）：绿液冒泡、肋骨一明一暗', [on_floor(f) for f in idle], [f'第 {i + 1} 帧' for i in range(len(idle))])
    ch = composed('mk2_core_fire')
    row('三阶段 · 激光蓄力（6 帧）：罐子一直是绿的，绿光从肋骨缝里射出来', [on_floor(ch[i]) for i in (0, 2, 3, 5)], [f'第 {i + 1} 帧' for i in (0, 2, 3, 5)])
    de = composed('mk2_core_death')
    row('三阶段 · 炸毁（12 帧，新加的）：罐子裂开、绿液漏出来、塌成一堆冒烟', [on_floor(de[i]) for i in (0, 3, 5, 7, 11)], [f'第 {i + 1} 帧' for i in (0, 3, 5, 7, 11)])
    if shots:
        ims = [Image.open(p).convert('RGB') for p in shots]
        ims = [im.resize((im.width * 1200 // im.width, im.height * 1200 // im.width)) for im in ims]
        row('游戏里（骑士在旁边对比大小）', ims, ['二阶段', '三阶段'][:len(ims)], color=(140, 230, 120))
    s = s.crop((0, 0, W, y + 10))
    s.save(OUT / 'MKII_二三阶段动作_成品.png', optimize=True)
    for eid, fps in (('mk2_cockpit', 14), ('mk2_cockpit_dash', 18), ('mk2_cockpit_fire', 12), ('mk2_core', 6), ('mk2_core_fire', 12), ('mk2_core_death', 10)):
        g = [on_floor(f) for f in composed(eid)]
        name = {'mk2_cockpit': '二阶段_爬', 'mk2_cockpit_dash': '二阶段_冲刺', 'mk2_cockpit_fire': '二阶段_开火',
                'mk2_core': '三阶段_待机', 'mk2_core_fire': '三阶段_蓄力', 'mk2_core_death': '三阶段_炸毁'}[eid]
        g[0].save(OUT / f'MKII_{name}.gif', save_all=True, append_images=g[1:], duration=1000 // fps, loop=0)
    print('→', OUT / 'MKII_二三阶段动作_成品.png', s.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(sys.argv[1:])
