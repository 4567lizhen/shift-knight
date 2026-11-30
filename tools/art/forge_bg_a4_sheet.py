"""第二关地图外「A 为主，北墙用 B」第四步：北墙的机器墙（B）。

截图都是真游戏里截的（raw/art/scene/shots/forge_bgA4_*.png）：素材是正式导出的，摆法和光照是在浏览器里临时做的，代码没动。

    python tools/art/forge_bg_a4_sheet.py   → review/美术样张/背景/第二关_地图外A_第四步_北墙机器墙.png
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
ASSETS = ROOT / 'public' / 'assets'
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots'
OUT = ROOT / 'review' / '美术样张' / '背景' / '第二关_地图外A_第四步_北墙机器墙.png'
CN = {'furnace': '砖炉', 'pistons': '活塞', 'boilers': '锅炉', 'gears': '齿轮组', 'bellows': '风箱坩埚'}


def modules():
    """十块模块排成一条，叠在一段真北墙上面（墙顶 + 墙面 + 炉口），再在最上面放三条远景剪影。不打光，放大 2 倍。"""
    import px_wallmach as WM
    names = [f'{k}{s}' for k in CN for s in ('', '_b')]
    ims = [(n, Image.open(ASSETS / 'art' / 'forge' / f'forge_nwall_{n}.png').convert('RGBA')) for n in names]
    W = sum(im.width for _, im in ims)
    strip, foot = WM.wall_strip(W, floor=10)
    fu = WM.furnace()
    far = [Image.open(ASSETS / 'art' / 'forge' / f'forge_nwall_far{s}.png').convert('RGBA') for s in ('', '_b', '_c')]
    H = 64 + 96 + strip.height
    c = Image.new('RGBA', (W, H), (40, 16, 14, 255))
    x = 0
    for k in range(0, W, 128):
        c.alpha_composite(far[(k // 128) % 3], (k, 0))
    c.alpha_composite(strip, (0, 64 + 96))
    for xx in range(60, W, 300):
        c.alpha_composite(fu, (xx, 64 + 96 + foot - fu.height))
    d = ImageDraw.Draw(c)
    for n, im in ims:
        c.alpha_composite(im, (x, 64))
        x += im.width
    z = 2
    big = c.resize((W * z, H * z), Image.NEAREST).convert('RGB')
    if big.width > SUM.W - 2 * SUM.PAD:
        k = (SUM.W - 2 * SUM.PAD) / big.width
        big = big.resize((int(big.width * k), int(big.height * k)), Image.NEAREST)
    d = ImageDraw.Draw(big)
    f = SUM.font(22, True)
    k = big.width / W
    x = 0
    for n, im in ims:
        lab = CN[n.replace('_b', '')] + (' b' if n.endswith('_b') else '')
        d.rectangle((x * k + 4, 64 * k + 4, x * k + 10 + d.textlength(lab, font=f), 64 * k + 32), fill=(16, 14, 18))
        d.text((x * k + 7, 64 * k + 4), lab, font=f, fill=SUM.INK)
        x += im.width
    return big


def main():
    S = SUM.Sheet()
    S.text('第二关地图外第四步：北墙的机器墙', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「A 为主，北墙用 B」「可以，接着出」 · 都是真游戏截图；素材是正式的，摆法和光照是临时做的，代码还没动', SUM.F_S, SUM.DIM)
    S.gap(14)
    xr = SUM.PAD + 1280 + SUM.GAP
    for la, lb, fa, fb in (('现在：北墙（墙后是暗地板上的旧机器）', '北墙加了机器墙（西翼）', 'now_edge_forge_n.png', 'forge_bgA4_nwall_w.png'),
                           ('北墙加了机器墙（东翼，和铁水湖的拐角）', '北墙加了机器墙（中间那段）', 'forge_bgA4_nwall_ne.png', 'forge_bgA4_nwall_n.png')):
        y = S.y
        S.text(la, SUM.F_L, SUM.DIM if la.startswith('现在') else SUM.GOLD)
        S.y = y
        S.text(lb, SUM.F_L, SUM.GOLD, x=xr)
        S.image(Image.open(SHOTS / fa).convert('RGB'), SUM.PAD, advance=False)
        S.image(Image.open(SHOTS / fb).convert('RGB'), xr)
        S.gap(6)
    S.text('这一步出的：五种模块各两张 + 三条远景剪影（不打光，叠在一段真墙上面）', SUM.F_H, SUM.GOLD)
    S.image(modules(), SUM.PAD)
    for t in ('· 三层：墙面（原来就有，嵌着炉口）→ 墙顶上面紧挨着一排挤满的机器（砖炉、活塞、锅炉、齿轮组、风箱坩埚）→ 最远一层暗红的剪影（烟囱、吊臂、齿轮顶）。',
              '· 模块都是正对着画的，和墙面、炉口同一套砖、铁、铜铆钉；每块左右各半根铁柱、底下一道铁梁，挨着排就接上了，可以随便排、重复。',
              '· 每块都有火（炉口、活塞底下、锅炉炉门、坩埚的铁水），我按火的位置各配了一盏暖灯，所以墙顶那一条是亮的、暖的。',
              '· 游戏里镜头靠近北墙只会往上抬一点，所以平时只看得到机器墙的下半截，远景剪影基本看不到；要看到更多，要么镜头多抬，要么把这一层做矮。',
              '· 东翼北墙和铁水湖的拐角，墙的东头还留着原来的竖墙顶，和铁水之间有一小块没处理好（左下那张）——要代码正式接的时候一起收。',
              '· 吊着坩埚的小平台也补齐了（重出了一版实心吊臂 + 钩子，两张过了质检）。地图外的大件一共 21 件。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)
    print('→', OUT.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
