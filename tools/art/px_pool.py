"""第二关中厅的圆形铁水池（2026-11-29 Jacky 定：「地图中间有一个圆形的铁水槽」；「只有圆池伤人」）。

地板是正俯视（90°），所以池子画成正圆，不是椭圆。只出空池（暗的池底 + 一圈带铜铆钉的暗铁框 + 四个出水口）；
灌满以后的铁水由代码画（forge_px_molten 按圆裁、从浇的地方一点点涨满），所以池底颜色随便、反正会被盖住。
四个出水口在正北 / 正东 / 正南 / 正西，口子里的槽底宽 10 格，和铁水槽 forge_px_trough 的槽底（第 11–20 行 / 列）一样宽，
口子伸到图边，铁水槽的格子直接接上去。框的样子照现在的铁水槽和机关井口（同一种暗铁框 + 铜铆钉）。

    python tools/art/px_pool.py sketch           # 布局草图（不花次数）
    python tools/art/px_pool.py gen [种子]       # 出一张（192 宽一次只给 1 张）
    python tools/art/px_pool.py sheet            # 候选拼一张 + 放在新地板上、接上四段槽看
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_forge_edge as E  # noqa: E402

ROOT = E.ROOT
ASSETS = E.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'pool'
# 2026-11-29 第二版：Jacky 对锻造室的布局图回「可以，就这样」——圆池直径约 450 屏幕像素。锻造室代码：铁水面半径 224 屏幕（= 112 格），
# 框在铁水面外面；主渠的第一格中心离圆心 256 屏幕（128 格），槽底对 forge_px_trough 的第 11–20 格。
# 第一版（192 画布，草图框外沿 84 / 内沿 77）出来整体缩了约两成（外沿 66、内沿 56）→ 这版画布 256、草图的框一直画到图边
N = 256
C = N // 2
R_OUT, R_IN = 127, 116         # 框的外圈 / 内圈半径（草图）
BED = (C - 5, C + 5)           # 出水口槽底的列（北 / 南口）或行（东 / 西口）：10 格，圆心左 5 右 4，和渠格子（中心对准圆心那条线、左右各 16 格）的第 11–20 格对齐
FRAME = 4                      # 出水口两边的框宽
IRON, IRON_D, BRASS, BED_C = (61, 58, 58, 255), (38, 36, 40, 255), (151, 119, 58, 255), (22, 20, 24, 255)


def sketch():
    im = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lo, hi = BED[0] - FRAME, BED[1] + FRAME - 1
    for box in ((lo, 0, hi, C), (lo, C, hi, N - 1), (0, lo, C, hi), (C, lo, N - 1, hi)):     # 四个口子的框
        d.rectangle(box, fill=IRON)
    d.ellipse((C - R_OUT, C - R_OUT, C + R_OUT, C + R_OUT), fill=IRON)
    for k in range(0, 360, 12):                                                             # 框上一圈铜铆钉
        a = math.radians(k)
        x, y = C + (R_OUT - 3) * math.cos(a), C + (R_OUT - 3) * math.sin(a)
        d.point((round(x), round(y)), fill=BRASS)
    d.ellipse((C - R_IN, C - R_IN, C + R_IN, C + R_IN), fill=BED_C)                         # 池底
    for box in ((BED[0], 0, BED[1] - 1, C), (BED[0], C, BED[1] - 1, N - 1), (0, BED[0], C, BED[1] - 1), (C, BED[0], N - 1, BED[1] - 1)):
        d.rectangle(box, fill=BED_C)                                                        # 口子里的槽底
    return im


DESC = ('a big empty round casting basin sunk into a riveted steel floor, seen from directly above (straight top-down, 90 degrees), a perfect circle: '
        'a thick dark iron rim with a ring of brass rivets around a deep dark sooty empty basin floor, and four narrow channels leaving the basin straight '
        'to the north, east, south and west, each channel lined on both sides by the same dark iron frame with brass rivets and running out to the edge of '
        'the image. Outside the rim and the channels it is transparent. Medieval, hand-forged, soot, no molten metal, no stripes, no text. '
        'Pixel art, clean flat shading.')


def gen(seed='9801'):
    OUT.mkdir(parents=True, exist_ok=True)
    sk = sketch()
    sk.save(OUT / 'sketch_pool.png')
    so = Image.open(E.FLOOR_RAW / 'gen_socketb_8116_4.png').convert('RGB')
    tr = Image.open(ASSETS / 'art' / 'forge' / 'forge_trough.png').convert('RGBA')
    st = Image.new('RGBA', (128, 64), (0, 0, 0, 0))
    for i, k in enumerate((4, 9, 2, 12)):                       # 风格图：四格现成的槽
        st.alpha_composite(tr.crop((k * 32, 0, k * 32 + 32, 32)), ((i % 4) * 32, 16))
    body = {'description': DESC, 'image_size': {'width': N, 'height': N}, 'seed': int(seed), 'no_background': True,
            'reference_images': [
                {'image': E.b64(sk), 'size': {'width': N, 'height': N},
                 'usage_description': 'the exact layout: the round basin, the rim, the rivet ring and the four channels exactly where they are. Its flat colors are '
                                      'only placeholders: paint real worn forged iron and a sooty basin floor in their place, keep every edge where it is'},
                {'image': E.b64(so), 'size': {'width': so.width, 'height': so.height},
                 'usage_description': 'material and color only: the dark iron frame with brass rivets around this panel is exactly how the rim and the channel '
                                      'frames must look'}],
            'style_image': {'image': E.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True},
            'target_palette': {'colors': E.FLOOR_PAL, 'name': 'forge_floor'}}
    before = P.generations_left()
    ims = E._v2(body, f'pool_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_pool_{seed}_{i}.png')
    print('pool', seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def sheet():
    """每张候选放在一片新地板上、四个口子各接两格现成的直槽（看接不接得上），放大 2 倍。"""
    fs = sorted(OUT.glob('gen_pool_*.png'))
    if not fs:
        raise SystemExit('没有候选')
    deck = Image.open(ASSETS / 'art' / 'forge' / 'forge_deck.png').convert('RGBA')
    tr = Image.open(ASSETS / 'art' / 'forge' / 'forge_trough.png').convert('RGBA')
    cells = []
    for f in fs:
        W = N + 128
        c = Image.new('RGBA', (W, W), (0, 0, 0, 255))
        for y in range(0, W, 96):
            for x in range(0, W, 128):
                c.alpha_composite(deck.crop((((x // 128 + y // 96) % 8) * 128, 0, ((x // 128 + y // 96) % 8) * 128 + 128, 96)), (x, y))
        o = 64
        # 直槽：connections 5 = 南北（frame 4），10 = 东西（frame 9）。槽底在格子的第 11–20 列 → 格子左边 = 口子槽底左边 − 11
        v, h = tr.crop((4 * 32, 0, 5 * 32, 32)), tr.crop((9 * 32, 0, 10 * 32, 32))
        for k in range(2):
            c.alpha_composite(v, (o + BED[0] - 11, o - 32 * (k + 1)))
            c.alpha_composite(v, (o + BED[0] - 11, o + N + 32 * k))
            c.alpha_composite(h, (o - 32 * (k + 1), o + BED[0] - 11))
            c.alpha_composite(h, (o + N + 32 * k, o + BED[0] - 11))
        c.alpha_composite(Image.open(f).convert('RGBA'), (o, o))
        cells.append((f.stem.replace('gen_', ''), c))
    z = 2
    sh = Image.new('RGBA', (len(cells) * (cells[0][1].width * z + 10) + 10, cells[0][1].height * z + 30), (30, 30, 36, 255))
    d = ImageDraw.Draw(sh)
    for i, (lab, c) in enumerate(cells):
        sh.alpha_composite(c.resize((c.width * z, c.height * z), Image.NEAREST), (10 + i * (c.width * z + 10), 6))
        d.text((10 + i * (c.width * z + 10), c.height * z + 12), lab, fill=(255, 225, 150))
    p = OUT / '_sheet_pool.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size, len(cells), '张')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:] or ['sketch']
    if cmd == 'sketch':
        OUT.mkdir(parents=True, exist_ok=True)
        sketch().resize((N * 3, N * 3), Image.NEAREST).save(OUT / '_sketch.png')
        print('→', (OUT / '_sketch.png').relative_to(ROOT))
    elif cmd in ('gen', 'sheet'):
        {'gen': gen, 'sheet': sheet}[cmd](*args)
    elif cmd == 'measure':
        pass


# ───────────────────────── 导出 ─────────────────────────
PICK = 'gen_pool_9813_0.png'       # 256 画布这批里最大的一张：框外沿约 127 格，框内沿（铁水面）约 99 格；口子槽底正好是第 123–132 列 / 行。
                                   # （9811 画成两圈靶子；9812 外沿 100；9814 外沿 104 内沿 ~88；9815 内沿 ~93。第一版 192 的是 9803）
BED_R = 99                         # 沿八个斜方向量的：池底暗色到第 98 格，第 100 格起是框的亮边


def export():
    import px_kit as K
    im = Image.open(OUT / PICK).convert('RGBA')
    im.save(ASSETS / 'art' / 'forge' / 'forge_pool.png')
    K.set_entries([{'id': 'forge_px_pool', 'type': 'image', 'path': 'art/forge/forge_pool.png', 'width': N, 'height': N, 'displayHeight': N * 2,
                    'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                    'bed': {'r': BED_R, 'outlet': list(BED)},
                    'note': f'{N}×{N} 像素。第二关中厅中间的圆形铁水池（空的）：一圈带铜铆钉的暗铁框、暗的池底，正北 / 东 / 南 / 西四个出水口伸到图边。'
                            f'正俯视、正圆；框的外沿半径约 127 格（屏幕直径约 508）。铁水由代码画：forge_px_molten 按半径 {BED_R} 格（屏幕 {BED_R * 2}）的圆裁，'
                            f'从浇的地方一点点涨满；满了从四个口子溢进铁水槽。伤人的范围也按这个半径。'
                            f'出水口里的槽底是第 {BED[0]}–{BED[1] - 1} 列 / 行（10 格，圆心左 5 右 4），接 forge_px_trough：渠格子中心对准圆心那条线，槽底第 11–20 格正好对上；'
                            f'图边离圆心 128 格（屏幕 256），渠的第一格可以压在口子底下（同一条槽底）。锚点中间。'
                            '2026-11-29 Jacky：「地图中间有一个圆形的铁水槽」「只有圆池伤人」；布局图「可以，就这样」（直径约 450）。做法见 tools/art/px_pool.py'}])
    print('forge_px_pool', N, '×', N)


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'export':
    export()


def measure(*names):
    """候选放大 3 倍，叠上几圈参考线：洋红 = 锻造室代码的铁水面（半径 112 格），黄 = 100 格，青 = 第一格渠的起点（112 格）对应的槽底两条边。肉眼看框在哪。"""
    fs = [OUT / n for n in names] if names else sorted(OUT.glob('gen_pool_981*.png'))
    z = 3
    cells = []
    for f in fs:
        im = Image.open(f).convert('RGBA')
        n = im.width
        c = n / 2
        bg = Image.new('RGBA', im.size, (70, 74, 90, 255))
        bg.alpha_composite(im)
        big = bg.resize((n * z, n * z), Image.NEAREST)
        d = ImageDraw.Draw(big)
        for r, col in ((112, (255, 61, 170)), (100, (255, 220, 60))):
            d.ellipse(((c - r) * z, (c - r) * z, (c + r) * z, (c + r) * z), outline=col, width=2)
        for x in (c - 5, c + 5):
            d.line((x * z, 0, x * z, 30 * z), fill=(0, 230, 255), width=1)
        cells.append((f.stem, big))
    W = sum(b.width + 12 for _, b in cells) + 12
    sh = Image.new('RGB', (W, cells[0][1].height + 30), (30, 30, 36))
    d = ImageDraw.Draw(sh)
    x = 12
    for lab, b in cells:
        sh.paste(b, (x, 6))
        d.text((x, b.height + 10), lab, fill=(255, 225, 150))
        x += b.width + 12
    p = OUT / '_measure.png'
    sh.save(p)
    print('→', p.relative_to(ROOT), sh.size)

if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'measure':
    measure(*sys.argv[2:])
