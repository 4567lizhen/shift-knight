"""第二关自己的四件可打碎摆件：新旧对照 + 碎裂 + 游戏截图 —— 给 Jacky 看的一张大图和一个动图。

    python tools/art/forge_props_sheet.py   → review/美术样张/锻造室/第二关_摆件换样.png、第二关_摆件换样_碎裂.gif
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
ASSETS = ROOT / 'public' / 'assets'
OUTD = ROOT / 'review' / '美术样张' / '锻造室'
SHOT = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'forge_props_new.png'
BG = (70, 74, 90, 255)
MAGENTA = (255, 61, 170)
PAIRS = (('crate', 'cart', '木箱 → 独轮小推车（斗里装着生铁锭）', '打一下就散架，掉 3–5 个零件'),
         ('barrel', 'crucible', '油桶 → 三条腿的小坩埚（一层铁水，带一盏小灯）', '打一下就炸'),
         ('gearbox', 'flask', '齿轮箱 → 铸模砂箱（浅灰砂面、浇口、两侧铁夹子）', '打两下碎开，弹出小齿轮，掉一大把零件'),
         ('boiler', 'tank', '小锅炉罐 → 横躺的压力罐（阀门、压力表）', '打两下才炸'))


def man():
    return {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}


def frames(M, eid):
    e = M[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    fw, fh = e.get('frameWidth', im.width), e.get('frameHeight', im.height)
    return [im.crop((i * fw, 0, i * fw + fw, fh)) for i in range(im.width // fw)]


def on64(im):
    c = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    c.alpha_composite(im, (32 - im.width // 2, 48 - im.height))
    return c


def strip(fs, z, bg=BG):
    fw, fh = fs[0].size
    out = Image.new('RGBA', (len(fs) * (fw * z + 6) + 6, fh * z + 12), bg)
    for i, f in enumerate(fs):
        out.alpha_composite(f.resize((fw * z, fh * z), Image.NEAREST), (6 + i * (fw * z + 6), 6))
    return out.convert('RGB')


def main():
    M = man()
    S = SUM.Sheet()
    S.text('第二关的摆件换个样子（特效一模一样）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「把第二关的这些油桶啊、箱子……换个样子，就是像一模一样特效」→ 方案「可以，出图」', SUM.F_S, SUM.DIM)
    S.text('挨几下碎、炸不炸、掉几个零件都照第一关那一件；碎裂动画用同一套做法从新图切碎片。第一关的不变', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    # —— 截图 ——
    im = Image.open(SHOT).convert('RGB')
    d = ImageDraw.Draw(im)
    boxes = ((490, 280, 560, 340), (310, 360, 385, 420), (810, 300, 875, 355), (980, 370, 1050, 430))
    for b in boxes:
        d.rectangle(b, outline=MAGENTA, width=3)
    y = S.y
    S.items.append(('t', SUM.PAD, y, '真游戏截图（第一关那几件先藏起来了；摆法是我临时摆的、灯是临时加的，代码没动）', SUM.F_L, SUM.GOLD))
    S.items.append(('i', SUM.PAD, y + 46, im))
    x = SUM.PAD + 1280 + 28
    S.items.append(('t', x, y, '放大（框里那四件）', SUM.F_L, SUM.GOLD))
    zy = y + 46
    zs = [Image.open(SHOT).convert('RGB').crop(b) for b in boxes]
    for i, zim in enumerate(zs):
        zim = zim.resize((zim.width * 4, zim.height * 4), Image.NEAREST)
        S.items.append(('i', x + (i % 2) * 300, zy + (i // 2) * 260, zim))
    S.y = y + 46 + 720 + 16
    # —— 新旧对照 + 碎裂 ——
    S.text('新旧对照（同样放大 3 倍）+ 新的碎裂 6 帧', SUM.F_H, SUM.GOLD)
    for old, new, lab, eff in PAIRS:
        S.text(f'{lab} —— {eff}', SUM.F_S, SUM.INK, dy=4)
        o = on64(frames(M, f'prop_px_{old}')[0])
        n = on64(frames(M, f'forge_prop_px_{new}')[0])
        row = [o, n] + frames(M, f'forge_prop_px_{new}_break')
        st = strip(row, 3)
        dd = ImageDraw.Draw(st)
        dd.text((10, 8), '旧', fill=(255, 225, 150), font=SUM.F_S)
        dd.text((10 + 64 * 3 + 6, 8), '新', fill=(255, 225, 150), font=SUM.F_S)
        S.image(st, SUM.PAD)
    S.text('· 坩埚锅里的铁水带一盏小灯（打碎就灭）；砂箱的砂面比别的亮一点，暗处也看得到。', SUM.F_S, SUM.INK, dy=6)
    S.text('· 新编号是 forge_prop_px_*（第二关自己的），第一关还是原来的木箱、油桶；锻造室关卡会话接代码。', SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    p = OUTD / '第二关_摆件换样.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)
    # —— 动图：上排旧、下排新，同时碎 ——
    z = 3
    seqs = []
    for old, new, _, _ in PAIRS:
        for pre, nm in (('prop_px_', old), ('forge_prop_px_', new)):
            fr = [on64(frames(M, pre + nm)[0])] * 6 + frames(M, pre + nm + '_break') + [frames(M, pre + nm + '_break')[-1]] * 8
            seqs.append(fr)
    n = max(len(s) for s in seqs)
    W, H = 4 * (64 * z + 10) + 10, 2 * (64 * z + 10) + 10
    gif = []
    for i in range(n):
        fr = Image.new('RGB', (W, H), BG[:3])
        for k, s in enumerate(seqs):
            col, row = k // 2, k % 2
            f = s[min(i, len(s) - 1)].resize((64 * z, 64 * z), Image.NEAREST)
            fr.paste(f, (10 + col * (64 * z + 10), 10 + row * (64 * z + 10)), f)
        gif.append(fr)
    p2 = OUTD / '第二关_摆件换样_碎裂.gif'
    gif[0].save(p2, save_all=True, append_images=gif[1:], duration=67, loop=0)
    print('→', p2.relative_to(ROOT), len(gif), '帧（上排旧、下排新）')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
