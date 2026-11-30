"""第二关地图外「A 为主，北墙用 B」第三步：泡在铁水里的大件（十九件）。

截图都是真游戏里截的（raw/art/scene/shots/forge_bgA3_*.png）：地板是合并进来的新大钢板；素材是正式导出的，摆法和光照是在浏览器里临时做的。

    python tools/art/forge_bg_a3_sheet.py   → review/美术样张/背景/第二关_地图外A_第三步_铁水里的大件.png
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
ASSETS = ROOT / 'public' / 'assets'
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots'
OUT = ROOT / 'review' / '美术样张' / '背景' / '第二关_地图外A_第三步_铁水里的大件.png'
CN = {'gear_big': '半沉的大齿轮', 'pipe_arc': '拱出铁水的粗管', 'girder': '倒下的钢梁', 'islet_boiler': '带锅炉的小平台', 'gear_small': '半沉的小齿轮',
      'pipe_end': '伸出铁水的断管', 'chain_post': '系缆桩', 'block': '沉下去的模块'}


def lineup():
    M = [a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets'] if a['id'].startswith('forge_px_sunk_')]
    mol = Image.open(ASSETS / 'art' / 'forge' / 'forge_molten.png').convert('RGBA')
    ims = [(a['id'].replace('forge_px_sunk_', ''), Image.open(ASSETS / a['path']).convert('RGBA')) for a in M]
    z, gap = 2, 14
    rows, row, x = [], [], gap
    for n, im in ims:
        if x + im.width * z + gap > SUM.W - 2 * SUM.PAD and row:
            rows.append(row)
            row, x = [], gap
        row.append((n, im))
        x += im.width * z + gap
    if row:
        rows.append(row)
    rh = max(im.height for _, im in ims) * z + 44
    sh = Image.new('RGBA', (SUM.W - 2 * SUM.PAD, rh * len(rows) + 10), (0, 0, 0, 255))
    for yy in range(0, sh.height, mol.height * z):
        for xx in range(0, sh.width, mol.width * z):
            sh.alpha_composite(mol.resize((mol.width * z, mol.height * z), Image.NEAREST), (xx, yy))
    d = ImageDraw.Draw(sh)
    f = SUM.font(22, True)
    for r, row in enumerate(rows):
        x = gap
        for n, im in row:
            big = im.resize((im.width * z, im.height * z), Image.NEAREST)
            y = r * rh + rh - 34 - big.height
            sh.alpha_composite(big, (x, y))
            base = n.rsplit('_', 1)[0] if n[-2:] in ('_b', '_c') else n
            lab = CN.get(base, base) + (' ' + n[-1] if n[-2:] in ('_b', '_c') else '')
            w = d.textlength(lab, font=f)
            d.rectangle((x - 2, r * rh + rh - 30, x + w + 4, r * rh + rh - 4), fill=(16, 14, 18, 255))
            d.text((x, r * rh + rh - 30), lab, font=f, fill=SUM.INK)
            x += big.width + gap
    return sh.convert('RGB'), len(ims)


def main():
    S = SUM.Sheet()
    S.text('第二关地图外第三步：泡在铁水里的大件', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「A 为主，北墙用 B」「可以，接着出」 · 都是真游戏截图，地板是刚合进来的新大钢板；素材是正式的，摆法和光照是临时做的', SUM.F_S, SUM.DIM)
    S.gap(14)
    xr = SUM.PAD + 1280 + SUM.GAP
    for la, lb, fa, fb in (('东南角', '厅和厅之间的铁水湾', 'forge_bgA3_sunk_se.png', 'forge_bgA3_sunk_inner.png'),
                           ('南边', '东边', 'forge_bgA3_sunk_s.png', 'forge_bgA3_sunk_e.png')):
        y = S.y
        S.text(la, SUM.F_L, SUM.GOLD)
        S.y = y
        S.text(lb, SUM.F_L, SUM.GOLD, x=xr)
        S.image(Image.open(SHOTS / fa).convert('RGB'), SUM.PAD, advance=False)
        S.image(Image.open(SHOTS / fb).convert('RGB'), xr)
        S.gap(6)
    im, n = lineup()
    S.text(f'这一步出的 {n} 件（不打光，放大 2 倍，垫在铁水面上）', SUM.F_H, SUM.GOLD)
    S.image(im, SUM.PAD)
    for t in ('· 都是暗铁、只有朝铁水的一面亮、脚下一圈亮的涟漪，和平台底下的铁墩是一套。每件都过了轮廓质检。',
              '· 它们和铁水面一起动（比地板慢），所以会被平台的边挡住一部分——看着像在平台下面很远的地方。',
              '· 吊着坩埚的小平台还没有：出的四张吊臂和链子里全是小洞，过不了质检，改了描述在重出。带花格的钢梁也是同样原因没用，留了一根实心的。',
              '· 截图里摆得还比较稀；密度、哪几件多放，等代码接的时候可以调。铁水和这些东西都还不会动。',
              '· 还没有：北墙的机器墙（正在出）、前景剪影、火星热气。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)
    print('→', OUT.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
