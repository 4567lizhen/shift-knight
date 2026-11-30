"""MK II 二、三阶段重画：定型静帧给 Jacky 看（和骑士、现在的步行机同一个像素比例）。

    python tools/art/mk2_redraw_sheet.py   → review/美术样张/锻造室/MKII_二三阶段_定型.png
"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
ASSETS = ROOT / 'public' / 'assets'
RIG = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / '_rig'
OUTD = ROOT / 'review' / '美术样张' / '锻造室'
BG = (70, 74, 90)


def fr(eid):
    M = {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    e = M[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    f = im.crop((0, 0, e.get('frameWidth', im.width), e.get('frameHeight', im.height)))
    return f.crop(f.getbbox())


def gen(name):
    im = Image.open(RIG / f'{name}.png').convert('RGBA')
    return im.crop(im.getbbox())


def row(items, z, gap=40, h=None):
    h = h or max(im.height for _, im in items) * z
    w = sum(im.width * z + gap for _, im in items) + gap
    out = Image.new('RGB', (w, h + 20), BG)
    x = gap
    for _, im in items:
        big = im.resize((im.width * z, im.height * z), Image.NEAREST)
        out.paste(big, (x, h - big.height + 10), big)
        x += big.width + gap
    return out, [(lab, gap + sum(i.width * z + gap for _, i in items[:k])) for k, (lab, _) in enumerate(items)]


def main():
    S = SUM.Sheet()
    S.text('MK II 第二、第三阶段重画：定型静帧（先定样子，点头再出动作）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('Jacky：「先设计boss的美术素材，现在的二阶段和三阶段素材不过关」→ 方向「步行机被一层层拆开」，他回「可以，按这个方向」', SUM.F_S, SUM.DIM)
    S.text('二阶段 = 步行机的上半身（腿炸掉、躯干砸地、断口下伸出六条短腿）；三阶段 = 胸口绿窗后面的炉心被扯出来。绿 = 能打的地方。和骑士同一个俯角', SUM.F_S, SUM.DIM, dy=2)
    S.gap(10)
    S.text('同一个像素比例（放大 3 倍）：骑士 → 一阶段步行机 → 新二阶段 → 新三阶段', SUM.F_H, SUM.GOLD)
    items = [('骑士', fr('knight_px_glide_east')), ('一阶段（现在的）', fr('mk2_walker')),
             ('新二阶段', gen('gen_mk2_torso_9701_3')), ('新三阶段', gen('gen_mk2_core_9701_1'))]
    im, xs = row(items, 3, gap=80)
    y = S.y
    for lab, x in xs:
        S.items.append(('t', SUM.PAD + x, y, lab, SUM.F_L, SUM.INK))
    S.items.append(('i', SUM.PAD, y + 48, im))
    S.y = y + 48 + im.height + 20
    S.text('· 二阶段：水桶躯干、胸口绿窗、两块肩甲、背上两根烟囱都留着，顶上的舱盖和肩甲顶看得到（俯角对）；宽约 105 格，和步行机那截躯干差不多大，没缩小', SUM.F_S, SUM.INK, dy=4)
    S.text('· 三阶段：一颗毒绿反应堆罐（黄铜盖、能看到顶面），裹在几根烧红、弯掉的断骨架里，底下拖着断管线；约骑士 2.3 倍高', SUM.F_S, SUM.INK, dy=4)
    S.gap(10)
    S.text('其它候选（放大 2 倍）：冒烟、飞碎屑的那几张做动作时会出一堆散点，没挑', SUM.F_H, SUM.GOLD)
    alt = [(f'二阶段 {i + 1}', gen(f'gen_mk2_torso_9701_{i}')) for i in (0, 1, 2)] + [(f'三阶段 {i + 1}', gen(f'gen_mk2_core_9701_{i}')) for i in (0, 2, 3)]
    im2, xs2 = row(alt, 2, gap=30)
    y = S.y
    for lab, x in xs2:
        S.items.append(('t', SUM.PAD + x, y, lab, SUM.F_S, SUM.INK))
    S.items.append(('i', SUM.PAD, y + 40, im2))
    S.y = y + 40 + im2.height + 20
    S.text('· 次数：这两张定型用了 35 次（每轮 4 张：二阶段 25、三阶段 10）。点头后出动作和护甲叠图，估计还要 100–130 次（二阶段爬 / 冲刺 / 开火 + 4 片护甲，三阶段待机 / 蓄力 / 炸毁，加补坏帧）', SUM.F_S, SUM.INK, dy=6)
    out = S.render()
    p = OUTD / 'MKII_二三阶段_定型.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
