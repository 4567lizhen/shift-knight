"""第二关北墙的「机器墙」（概念图 B：机器一层层往上堆）——Jacky 2026-11-29：「A 为主，北墙用 B」「可以，接着出」。

游戏里北墙现在是：墙面（71 格高，嵌着炉口）+ 墙顶（25 格）。往后（往北）原来是站在暗地板上的五台机器，再往后是黑的。
改成在墙顶后面再叠两层，都是正对着的立面（和墙面、炉口同一个画法）：
  第二层 tier2：紧挨着墙顶上沿的一条「挤满的机器」，一块 128×96，五种，随便排（每块左右两边各有半根铁柱，挨在一起就是一根）
      furnace 砖炉 + 烟囱 / pistons 一排活塞 + 曲轴 / boilers 两台锅炉 / gears 齿轮组 / bellows 风箱 + 吊着的坩埚
  第三层 far：最远的一条暗红剪影（烟囱、吊臂、齿轮顶），128×64，透明底，后面由代码垫一个暗红到黑的渐变

    python tools/art/px_forge_nwall.py sketch            # 草图拼一张看（不花次数）
    python tools/art/px_forge_nwall.py gen <名字> [种子]  # 出一批候选（128 宽的一批 4 张）
    python tools/art/px_forge_nwall.py sheet <名字>       # 候选叠在真墙上面看
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_forge_edge as E  # noqa: E402

ROOT = E.ROOT
ASSETS = E.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge_nwall'
W, H = 128, 96
BRICK, BRICK_D, IRON, IRON_D, STEEL, BRASS, GLOW, GLOW2, LEATHER = ((92, 47, 34), (61, 32, 26), (61, 58, 58), (34, 32, 36), (87, 82, 80), (151, 119, 58),
                                                                    (240, 138, 42), (255, 210, 122), (110, 70, 44))


def _bay():
    """一块的底子：暗砖背墙，左右各半根铁柱，底下一道压在墙顶上的铁梁。"""
    im = Image.new('RGB', (W, H), BRICK_D)
    d = ImageDraw.Draw(im)
    for y in range(6, H, 10):
        d.line((0, y, W, y), fill=IRON_D)
    d.rectangle((0, 0, 4, H), fill=IRON_D)
    d.rectangle((W - 5, 0, W - 1, H), fill=IRON_D)
    d.rectangle((0, H - 7, W, H), fill=IRON)
    for x in range(8, W, 12):
        d.point((x, H - 4), fill=BRASS)
    return im, d


def sk_furnace():
    im, d = _bay()
    d.rectangle((30, 26, 98, H - 8), fill=BRICK)                       # 砖炉
    d.pieslice((42, 40, 86, 110), 180, 360, fill=IRON_D)               # 拱形炉口
    d.rectangle((42, 74, 86, H - 8), fill=IRON_D)
    d.pieslice((48, 48, 80, 106), 180, 360, fill=GLOW)
    d.rectangle((48, 76, 80, H - 10), fill=GLOW)
    d.ellipse((56, 66, 72, 84), fill=GLOW2)
    d.rectangle((54, 0, 74, 26), fill=IRON)                            # 烟囱
    d.rectangle((50, 20, 78, 28), fill=IRON_D)
    d.rectangle((10, 50, 26, H - 8), fill=STEEL)                       # 旁边一只煤斗
    d.rectangle((102, 40, 118, H - 8), fill=STEEL)                     # 另一边一根粗管
    return im


def sk_pistons():
    im, d = _bay()
    for x in (16, 50, 84):
        d.rectangle((x, 40, x + 26, H - 8), fill=STEEL)                # 缸
        d.rectangle((x + 10, 12, x + 16, 40), fill=BRASS)              # 活塞杆
        d.rectangle((x + 2, 54, x + 24, 58), fill=IRON_D)
    d.rectangle((8, 6, 118, 14), fill=IRON)                            # 曲轴
    d.ellipse((98, 0, 126, 28), outline=IRON, width=4)                 # 飞轮
    return im


def sk_boilers():
    im, d = _bay()
    for x in (12, 68):
        d.rectangle((x, 30, x + 46, H - 8), fill=STEEL)
        d.pieslice((x, 10, x + 46, 52), 180, 360, fill=STEEL)
        for y in (40, 62):
            d.rectangle((x, y, x + 46, y + 3), fill=BRASS)
        d.ellipse((x + 16, 46, x + 28, 58), fill=BRASS)                # 表
    d.rectangle((56, 20, 70, 26), fill=BRASS)                          # 连通管
    d.rectangle((26, 72, 42, H - 8), fill=GLOW)                        # 一个小炉门
    d.rectangle((30, 0, 38, 12), fill=IRON)
    d.rectangle((86, 0, 94, 12), fill=IRON)
    return im


def sk_gears():
    im, d = _bay()
    d.ellipse((14, -30, 104, 60), fill=IRON, outline=IRON_D, width=5)  # 大齿轮（上半截出画）
    d.ellipse((46, 2, 72, 28), fill=IRON_D)
    d.ellipse((6, 44, 50, 88), fill=STEEL, outline=IRON_D, width=4)
    d.ellipse((22, 60, 34, 72), fill=IRON_D)
    d.ellipse((74, 40, 122, 88), fill=STEEL, outline=IRON_D, width=4)
    d.ellipse((92, 58, 104, 70), fill=IRON_D)
    d.rectangle((0, H - 7, W, H), fill=IRON)
    return im


def sk_bellows():
    im, d = _bay()
    d.polygon([(10, 34), (66, 22), (66, 76), (10, 64)], fill=LEATHER)  # 风箱
    for x in (22, 34, 46, 58):
        d.line((x, 30, x, 70), fill=BRICK_D, width=2)
    d.rectangle((4, 44, 12, 54), fill=IRON)
    d.rectangle((60, 6, 122, 12), fill=IRON)                           # 吊臂
    d.line((100, 12, 100, 40), fill=IRON_D, width=2)
    d.pieslice((84, 26, 116, 66), 0, 180, fill=IRON_D)                 # 坩埚
    d.ellipse((88, 40, 112, 50), fill=GLOW2)
    d.rectangle((98, 50, 102, H - 10), fill=GLOW)                      # 倒下来的铁水
    d.rectangle((82, H - 18, 118, H - 8), fill=STEEL)                  # 模子
    return im


def sk_far():
    """128×64，透明底：一排暗红的剪影，两档暗色，没有细节。"""
    im = Image.new('RGBA', (W, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a, b = (58, 24, 20, 255), (40, 16, 16, 255)
    d.rectangle((0, 44, W, 64), fill=b)
    for x, w_, h_ in ((6, 12, 40), (30, 8, 52), (70, 14, 34), (104, 10, 46)):
        d.rectangle((x, 64 - h_, x + w_, 64), fill=a)                  # 烟囱
        d.rectangle((x - 2, 64 - h_, x + w_ + 2, 64 - h_ + 3), fill=b)
    d.pieslice((40, 30, 76, 66), 180, 360, fill=b)                     # 一个大齿轮的上半圈
    d.line((84, 20, 124, 30), fill=a, width=3)                         # 吊臂
    d.line((122, 30, 122, 44), fill=a, width=1)
    return im


_COMMON = (' It is one bay of a wall of machinery seen flat from the front (a front elevation, no perspective, not turned), filling the whole image from edge '
           'to edge: half an iron column at the left edge and half an iron column at the right edge, a riveted iron beam along the bottom, dark sooty brick '
           'behind. Lit dimly from below by firelight. Medieval, hand-forged, soot and rust, no stripes, no painted markings, no text. Pixel art, clean flat '
           'shading with big simple shapes.')
JOBS = {
    'furnace': (sk_furnace, 'a big brick furnace with a wide arched iron mouth full of glowing orange fire and hot coals, a thick iron chimney pipe rising from its '
                            'top out of the image, an iron coal hopper on the left and a thick pipe on the right.'),
    'pistons': (sk_pistons, 'a bank of three heavy steel steam cylinders standing side by side, each with a brass piston rod going up to a long iron crankshaft '
                            'across the top, and a spoked iron flywheel at the top right.'),
    'boilers': (sk_boilers, 'two big round-topped riveted iron boilers standing side by side, each with two brass bands and a round brass pressure gauge, joined '
                            'by a brass pipe, short chimney pipes rising out of the image, one small glowing firebox door at the bottom.'),
    'gears': (sk_gears, 'a train of three big iron cogwheels meshing together on an iron frame: one very large wheel at the top, partly cut off by the top edge, '
                        'and two smaller ones below it at the left and right.'),
    'bellows': (sk_bellows, 'a huge leather forge bellows with iron fittings on the left, and on the right an iron crane arm from which a crucible hangs on a chain '
                            'and pours a thin stream of glowing molten iron into a steel mould at the bottom.'),
}
FAR = ('a long row of very distant forge machinery seen from the front as flat dark silhouettes, running off the left and right edges: chimney stacks of '
       'different heights, the top half of a giant cogwheel, a crane arm with a hanging hook. Only two very dark red-brown tones, no detail, no highlights, '
       'no outline. Transparent above the silhouettes. Pixel art, flat colors')


def _wall_ref():
    """材质和机位：一段真北墙（墙顶 + 墙面 + 炉口）。"""
    import px_wallmach as WM
    return WM.ref_image()


def gen(name, seed='9901'):
    import px_mach_rig as R
    OUT.mkdir(parents=True, exist_ok=True)
    if name == 'far':
        sk = sk_far()
        body = {'description': FAR, 'image_size': {'width': W, 'height': 64}, 'seed': int(seed), 'no_background': True,
                'reference_images': [{'image': E.b64(sk), 'size': {'width': W, 'height': 64},
                                      'usage_description': 'the layout of the silhouettes: where the chimneys, the cogwheel and the crane are. Keep it this simple'}],
                'target_palette': {'colors': ['#1e1517', '#33231f', '#4a1206', '#3a1814', '#2a1012'], 'name': 'forge_far'}}
    else:
        fn, desc = JOBS[name]
        sk = fn()
        sk.save(OUT / f'sketch_{name}.png')
        ref = _wall_ref().convert('RGB')
        st = Image.open(ASSETS / 'art' / 'forge' / 'forge_furnace.png').convert('RGBA')
        body = {'description': desc + _COMMON, 'image_size': {'width': W, 'height': H}, 'seed': int(seed), 'no_background': False,
                'reference_images': [
                    {'image': E.b64(sk), 'size': {'width': W, 'height': H},
                     'usage_description': 'the exact layout: where every machine part, column, beam and glowing opening is. Its flat colors are only '
                                          'placeholders: paint real brick, iron, steel, brass and fire in their place, keep every part where it is'},
                    {'image': E.b64(ref), 'size': {'width': ref.width, 'height': ref.height},
                     'usage_description': 'material, color and camera only: the wall of the same game with a furnace mouth in it. The new bay stands right on '
                                          'top of this wall: same flat front view, same riveted iron, brick and brass, same rendering'}],
                'style_image': {'image': E.b64(st), 'size': {'width': st.width, 'height': st.height}},
                'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True},
                'target_palette': {'colors': R.PALETTE, 'name': 'forge wall machines'}}
    before = P.generations_left()
    ims = E._v2(body, f'nwall_{name}_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def sketch():
    OUT.mkdir(parents=True, exist_ok=True)
    sks = [fn() for fn, _ in JOBS.values()] + [sk_far()]
    z = 3
    sh = Image.new('RGB', (len(sks) * (W * z + 10) + 10, H * z + 20), (120, 40, 20))
    for i, s in enumerate(sks):
        s = s.convert('RGBA').resize((s.width * z, s.height * z), Image.NEAREST)
        sh.paste(s, (10 + i * (W * z + 10), 10), s)
    sh.save(OUT / '_sketches.png')
    print('→', (OUT / '_sketches.png').relative_to(ROOT), sh.size)


def sheet(name):
    """每张候选叠在一段真墙上面（墙顶上沿 = 这一块的底边），放大 3 倍。"""
    import px_wallmach as WM
    fs = sorted(OUT.glob(f'gen_{name}_*.png'))
    if not fs:
        raise SystemExit('没有候选')
    z = 3
    cells = []
    for f in fs:
        im = Image.open(f).convert('RGBA')
        strip, foot = WM.wall_strip(W, floor=20)
        c = Image.new('RGBA', (W, im.height + strip.height), (120, 40, 20, 255))
        c.alpha_composite(strip, (0, im.height))
        fu = WM.furnace()
        c.alpha_composite(fu, ((W - fu.width) // 2, im.height + foot - fu.height))
        c.alpha_composite(im, (0, 0))
        cells.append((f.stem.replace('gen_', ''), c))
    sh = Image.new('RGBA', (len(cells) * (W * z + 10) + 10, cells[0][1].height * z + 30), (30, 30, 36, 255))
    d = ImageDraw.Draw(sh)
    for i, (lab, c) in enumerate(cells):
        sh.alpha_composite(c.resize((c.width * z, c.height * z), Image.NEAREST), (10 + i * (W * z + 10), 6))
        d.text((10 + i * (W * z + 10), c.height * z + 10), lab, fill=(255, 225, 150))
    p = OUT / f'_sheet_{name}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size, len(cells), '张')


# ───────────────────────── 导出 ─────────────────────────
# 第二层：每种挑一两张。都是 128×96、不透明、占满；底边那道铁梁压在墙顶上沿
PICK = {'furnace': [0, 2], 'pistons': [1, 2], 'boilers': [0, 2], 'gears': [1, 0], 'bellows': [1, 3]}
CN = {'furnace': '砖炉和烟囱', 'pistons': '一排活塞和曲轴', 'boilers': '两台锅炉', 'gears': '齿轮组', 'bellows': '风箱和吊着的坩埚'}
# 会发光的地方（图里的大概位置，美术像素，相对本块左上）：给代码打灯用
GLOW = {'furnace': (64, 74), 'pistons': (64, 84), 'boilers': (34, 80), 'gears': (64, 88), 'bellows': (100, 56)}
FAR_PICK = [1, 2, 0]   # 1、2 带一根吊臂，0 最简单；3 的吊臂像现代塔吊，不用


def export():
    import px_kit as K
    art = ASSETS / 'art' / 'forge'
    entries = []
    for name, idx in PICK.items():
        for k, i in enumerate(idx):
            f = OUT / f'gen_{name}_9901_{i}.png'
            if not f.exists():
                continue
            im = Image.open(f).convert('RGB')
            suffix = '' if k == 0 else '_' + 'bcd'[k - 1]
            im.save(art / f'forge_nwall_{name}{suffix}.png')
            gx, gy = GLOW[name]
            entries.append({'id': f'forge_px_nwall_{name}{suffix}', 'type': 'image', 'path': f'art/forge/forge_nwall_{name}{suffix}.png', 'width': W, 'height': H,
                            'displayHeight': H * 2, 'origin': [0.0, 1.0], 'pixelArt': True, 'status': 'sample',
                            'light': {'x': gx, 'y': gy - H, 'radius': 90, 'color': '#FF9A3C', 'intensity': 0.5},
                            'note': f'{W}×{H} 像素，不透明、占满。北墙机器墙的第二层：{CN[name]}。一块块紧挨着排在北墙墙顶的上沿（锚点左下角 = 墙顶上沿），'
                                    '随便排、可以重复；每块底下自带一道压在墙顶上的铁梁。light 是火光的大概位置（相对锚点、美术像素，提议）。'
                                    '2026-11-29 Jacky：「A 为主，北墙用 B」。做法见 tools/art/px_forge_nwall.py'})
            print(entries[-1]['id'])
    for k, i in enumerate(FAR_PICK):
        f = OUT / f'gen_far_9901_{i}.png'
        if not f.exists():
            continue
        im = Image.open(f).convert('RGBA')
        suffix = '' if k == 0 else '_' + 'bcd'[k - 1]
        im.save(art / f'forge_nwall_far{suffix}.png')
        entries.append({'id': f'forge_px_nwall_far{suffix}', 'type': 'image', 'path': f'art/forge/forge_nwall_far{suffix}.png', 'width': im.width, 'height': im.height,
                        'displayHeight': im.height * 2, 'origin': [0.0, 1.0], 'pixelArt': True, 'status': 'sample',
                        'note': f'{im.width}×{im.height} 像素，透明底。北墙机器墙最远的一层：暗红的剪影（烟囱、吊臂、齿轮顶），排在第二层的上面、往后退；'
                                '后面由代码垫一个暗红到黑的渐变。跟着镜头动得比墙慢一点'})
        print(entries[-1]['id'])
    K.set_entries(entries)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:] or ['sketch']
    {'sketch': sketch, 'gen': gen, 'sheet': sheet, 'export': export}[cmd](*args)
