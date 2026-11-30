"""第二关地图外「A 为主，北墙用 B」的素材：平台的边、铁水散件（2026-11-29 Jacky：「可以，接着出」）。

场地 = 铁水湖上的钢平台。东、南、西三面现在是一条墙顶（forge_px_cap），外面原来是黑的；现在外面垫了铁水（forge_px_molten），
这三面要换成「平台的边」：
  edge_s   南边：平台往下露出来的侧面（铆钉钢梁 + 底边被铁水照亮的一条亮线），横着平铺
  rail_s   南边的护栏（站在平台南沿上，透明底），横着平铺
  rail_v   东、西边：一条边梁 + 护栏（从上面看是一根竖着的栏杆带一排柱头），竖着平铺；西边用它左右翻过来
  pier     插进铁水的墩子（南边侧面底下，每隔一段一个）
  post     护栏的转角 / 端头柱
  crust    漂在铁水上的暗壳（散件，透明底），打破铁水面的重复

做法照锻造室地板那套（草图管布局、井口管材质、过了样板的钢板管画法）：
    python tools/art/px_forge_edge.py sketch            # 草图拼一张看（不花次数）
    python tools/art/px_forge_edge.py gen <名字> [种子]  # 出一批候选；被判「违反政策」会隔几分钟自己重试（那是网站的毛病，不扣次数）
    python tools/art/px_forge_edge.py sheet <名字>       # 候选拼一张看（放大 + 放进场景里）
"""
import base64
import io
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge_edge'
FLOOR_RAW = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge_floor'       # 锻造室会话拷过来的原件（井口、钢板）
FLOOR_PAL = ['#14151b', '#1c1e26', '#262933', '#313541', '#3c4150', '#4b5160', '#5a6170', '#69707f', '#8c94a2',
             '#1e1517', '#33231f', '#4a3229', '#3d3a3a', '#575250', '#75706b', '#6e5528', '#97773a', '#c19d52']
MOLTEN = ['#7a1e08', '#c8481a', '#f08a2a', '#ffd27a']
PAL = FLOOR_PAL + MOLTEN

# 草图的颜色（只是占位：哪里是钢、哪里是暗铁框、哪里是铜、哪里发光）
STEEL, STEEL_D, IRON, IRON_D, BRASS, GLOW, GLOW2 = (92, 99, 114), (60, 65, 80), (61, 58, 58), (38, 36, 40), (151, 119, 58), (240, 138, 42), (255, 210, 122)


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode(), 'format': 'png'}


# ───────────────────────── 草图 ─────────────────────────
def sk_edge_s():
    """128×40：最上面 5 行是平台南沿的压条；往下是侧面（暗铁钢梁，每 32 格一道竖肋，中间一道横法兰）；最底下 4 行被铁水照亮。"""
    im = Image.new('RGB', (128, 40), IRON)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 127, 4), fill=STEEL)
    d.line((0, 5, 127, 5), fill=IRON_D)
    for x in range(0, 128, 32):
        d.rectangle((x, 6, x + 3, 35), fill=IRON_D)
        for y in (10, 20, 30):
            d.point((x + 1, y), fill=BRASS)
    d.rectangle((0, 18, 127, 20), fill=IRON_D)
    for x in range(8, 128, 8):
        d.point((x, 2), fill=BRASS)
        d.point((x, 19), fill=BRASS)
    d.rectangle((0, 36, 127, 37), fill=GLOW)
    d.rectangle((0, 38, 127, 39), fill=GLOW2)
    return im


def sk_rail_s():
    """128×26，透明底：每 32 格一根柱（顶上一个铜球），上下两道横栏。"""
    im = Image.new('RGBA', (128, 26), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 6, 127, 8), fill=IRON + (255,))
    d.rectangle((0, 15, 127, 16), fill=IRON + (255,))
    for x in range(14, 128, 32):
        d.rectangle((x, 4, x + 4, 25), fill=IRON_D + (255,))
        d.ellipse((x - 1, 0, x + 5, 6), fill=BRASS + (255,))
    return im


def sk_rail_v():
    """28×128：左边 12 格是平台东沿的边梁（钢 + 铆钉），梁上每 32 格一根柱，柱顶之间一根竖着的栏杆；右边透明（外面是铁水）。"""
    im = Image.new('RGBA', (28, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 11, 127), fill=STEEL + (255,))
    d.rectangle((10, 0, 11, 127), fill=IRON_D + (255,))
    for y in range(4, 128, 8):
        d.point((4, y), fill=BRASS + (255,))
    d.rectangle((15, 0, 17, 127), fill=IRON + (255,))           # 栏杆（竖着走）
    for y in range(12, 128, 32):
        d.rectangle((13, y, 19, y + 12), fill=IRON_D + (255,))  # 柱
        d.ellipse((13, y - 4, 19, y + 2), fill=BRASS + (255,))
    return im


def sk_pier():
    """40×56，透明底：一根粗铆钉铁墩（上宽下窄一点），两道箍；最底下一圈被铁水照亮。"""
    im = Image.new('RGBA', (40, 56), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((4, 0, 35, 6), fill=IRON + (255,))
    d.rectangle((8, 6, 31, 49), fill=IRON_D + (255,))
    for y in (16, 34):
        d.rectangle((6, y, 33, y + 3), fill=IRON + (255,))
        for x in (10, 18, 26):
            d.point((x, y + 1), fill=BRASS + (255,))
    d.ellipse((2, 46, 37, 55), fill=GLOW + (255,))
    d.rectangle((8, 44, 31, 50), fill=IRON_D + (255,))
    d.rectangle((8, 48, 31, 50), fill=GLOW2 + (255,))
    return im


def sk_post():
    """28×44，透明底：护栏的转角柱：比普通柱粗一圈，方的，顶上一个大铜球，底下一块带铆钉的座。"""
    im = Image.new('RGBA', (28, 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((4, 34, 23, 43), fill=IRON + (255,))
    d.rectangle((8, 10, 19, 36), fill=IRON_D + (255,))
    d.rectangle((6, 16, 21, 18), fill=IRON + (255,))
    d.ellipse((7, 0, 20, 12), fill=BRASS + (255,))
    for x in (7, 20):
        d.point((x, 39), fill=BRASS + (255,))
    return im


_SET = (' Medieval, hand-forged dark iron and worn blue-grey steel with brass rivets, exactly the materials of the reference. No stripes, no painted markings, '
        'no text. Pixel art, clean flat shading.')
JOBS = {
    # 名字: (宽, 高, 草图, 透明底?, 描边?, 描述)
    'edge_s': (128, 40, sk_edge_s, False, False,
               'the south side face of a big riveted steel platform seen straight from the front, as a long horizontal strip that fills the whole image and '
               'runs off the left and right edges: along the top a narrow lighter steel edge beam with a row of brass rivets; below it the dark iron side '
               'girder with a thick vertical rib at exactly regular intervals and one horizontal flange; the very bottom edge is lit from below by glowing '
               'molten iron: a thin bright orange and yellow rim line.' + _SET),
    'rail_s': (128, 26, sk_rail_s, True, True,
               'a straight iron safety railing seen from the front, a long horizontal strip that runs off the left and right edges: square iron posts at '
               'exactly regular intervals, each topped with a small round brass knob, joined by one top rail and one middle rail of flat iron bar. '
               'Nothing behind it, transparent background, 1-pixel black outline.' + _SET),
    'rail_v': (28, 128, sk_rail_v, True, True,
               'the east edge of a riveted steel platform seen from straight above, a long vertical strip that runs off the top and bottom edges: on the '
               'left a narrow steel edge beam with a row of brass rivets; standing on it a row of short square iron railing posts at exactly regular '
               'intervals, each with a small round brass knob on top, joined by one iron rail bar running vertically. Transparent to the right of the beam, '
               '1-pixel black outline.' + _SET),
    'pier': (40, 56, sk_pier, True, True,
             'one heavy riveted iron pier column seen from the front, standing in molten iron: a wide cap plate on top, a thick round dark iron shaft with '
             'two riveted bands, its foot lit bright orange from below with a small glowing ripple ring where it meets the molten surface. Nothing else, '
             'transparent background, 1-pixel black outline.' + _SET),
    'post': (28, 44, sk_post, True, True,
             'one corner post of an iron railing seen from the front: a thick square dark iron post on a small riveted base plate, one riveted band, a big '
             'round brass knob on top. Nothing else, transparent background, 1-pixel black outline.' + _SET),
}
# ───────────────────────── 泡在铁水里的大件（视差层）：不给草图，照已经定下来的铁墩那一套画 ─────────────────────────
_SUNK = (' Seen from above at a three-quarter top-down angle: we see its top and its front. Dark hand-forged riveted iron, lit only from below by the '
         'molten glow: the lower edges are rim-lit orange, the upper parts stay dark. A thin bright ripple ring where it meets the molten surface, exactly '
         'like the iron pier in the reference. Medieval, no stripes, no painted markings, no text. Nothing else, transparent background, 1-pixel black outline. '
         'Pixel art, clean flat shading with big simple shapes.')
BIG = {
    # 名字: (边长, 描述)
    'gear_big': (128, 'a giant iron cogwheel standing tilted and half sunk in molten iron: only its upper half rises out of the glowing surface, thick square teeth, '
                      'heavy spokes and a big hub.'),
    'pipe_arc': (128, 'a very thick riveted iron pipe that rises out of molten iron, bends over in a low arch and dives back in, with bolted flange collars.'),
    'girder': (128, 'a fallen riveted iron lattice girder lying at a slight angle, half sunk in molten iron, one end sticking up.'),
    'islet_boiler': (128, 'a small round riveted steel platform on a thick iron pier standing in molten iron, carrying a squat iron boiler with a short chimney and '
                          'a small glowing firebox door, ringed by a low iron railing.'),
    'islet_crucible': (128, 'a small round riveted steel platform on a thick iron pier standing in molten iron, carrying a short crane made of one solid thick '
                            'iron beam (a plain solid beam, not a lattice, no holes in it), from whose tip a big iron crucible hangs on a thick solid iron hook '
                            '(no chain) and tips a thick stream of glowing molten iron down into the molten below.'),
    'gear_small': (84, 'an iron cogwheel lying almost flat, half sunk in molten iron, thick teeth and a round hub.'),
    'pipe_end': (84, 'a broken thick riveted iron pipe end sticking up out of molten iron at an angle, with a round valve wheel on its side.'),
    'chain_post': (84, 'a thick iron mooring post standing in molten iron with a big iron ring on top and a heavy chain hanging from the ring down into the molten.'),
    'block': (84, 'a sunken square iron casting mould block, only its top above the molten iron, with an empty rectangular hollow in the top.'),
}


# ───────────────────────── 护栏边上的小件、前景剪影（2026-11-29 Jacky：「可以，接着出」；同天定了不要墙）─────────────────────────
_DECK = (' Standing on a riveted steel deck near the edge of the platform, seen from above at a three-quarter top-down angle: we see its top and its front. '
         'Dark hand-forged riveted iron with brass rivets, lit warmly from below and from the side by molten iron, exactly the materials and camera of the '
         'iron railing post in the reference. Medieval, no stripes, no painted markings, no text. Nothing else, transparent background, 1-pixel black outline. '
         'Pixel art, clean flat shading with big simple shapes.')
SMALL = {
    'stove': (64, 'a small squat iron forge stove on four stubby legs with a glowing orange firebox door at the front and a short chimney pipe on top.'),
    'valve': (48, 'a thick iron pipe that comes up out of the deck, bends over and goes back down into the deck, with a big round spoked iron valve wheel on top.'),
    'bollard': (40, 'one heavy iron mooring bollard: a short thick round post with a wide mushroom-shaped cap on a square riveted base plate.'),
    'stack': (48, 'a short iron steam stack: a thick riveted pipe standing on a bolted square base, with a small conical cap on top.'),
    'coal': (48, 'a small iron coal bin full of black coal lumps, a few glowing orange embers among them, a shovel leaning on its side.'),
}
_FG = (' A very dark foreground silhouette that hangs into the picture from the edge: almost black iron, only a thin warm orange rim of light along its '
       'lower edges from molten iron far below. No detail inside the dark shape, no background, transparent, no outline. Pixel art, flat colors.')
FG = {
    'fg_chain': ((48, 128), 'one heavy iron chain hanging straight down from the top edge of the image, with a big iron crane hook at its lower end.'),
    'fg_pipe': ((128, 96), 'a huge thick iron pipe coming in from the bottom left corner of the image, bending up with a bolted flange elbow and leaving through the left edge.'),
    'fg_beam': ((128, 64), 'a huge riveted iron girder crossing the top of the image from the left edge to the right edge, seen from below, with a few big bolts.'),
}


CRUST = ('one flat irregular flake of dark cooling crust floating on molten iron, seen from straight above: a thin dark red-brown slab with a ragged edge and '
         'a few thin glowing orange cracks across it. Nothing else, transparent background, no outline. Pixel art, flat colors')


def _style():
    """画法照过了样板的两块钢板（不带血、不带具体污渍的拼法也别太重）。"""
    im = Image.new('RGBA', (128, 192), (0, 0, 0, 255))
    for i, n in enumerate(('gen_vsplit_8101_2.png', 'gen_hsplit_8104_0.png')):
        if (FLOOR_RAW / n).exists():
            im.paste(Image.open(FLOOR_RAW / n).convert('RGBA'), (0, i * 96))
    return im


def _v2(body, tag, tries=4, pause=150):
    """提交一批，等结果。被判「违反政策」是网站一阵一阵的毛病（同样的请求过一会儿又能过，不扣次数）：隔一会儿原样重试。"""
    for k in range(tries):
        r = P.call('POST', '/generate-image-v2', body, timeout=300)
        jid = r.get('background_job_id')
        res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
        out = res.get('last_response') or {}
        if res.get('status') == 'completed' and out.get('images'):
            P.log_usage('/generate-image-v2', {'tag': tag, 'seed': body.get('seed'), 'job': jid}, {'images': len(out['images'])}, f'锻造室平台边 {tag}')
            return [Image.open(io.BytesIO(base64.b64decode(i.get('base64') if isinstance(i, dict) else i))) for i in out['images']]
        msg = json.dumps(out, ensure_ascii=False)[:160]
        print(f'  {tag} 第 {k + 1} 次没出图：{msg}', flush=True)
        if 'policy' not in msg:
            break
        time.sleep(pause)
    return []


def gen(name, seed='9701'):
    OUT.mkdir(parents=True, exist_ok=True)
    if name == 'crust':
        body = {'description': CRUST, 'image_size': {'width': 48, 'height': 48}, 'seed': int(seed), 'no_background': True,
                'target_palette': {'colors': ['#4a1206'] + MOLTEN, 'name': 'forge_molten'}}
    elif name in SMALL or name in FG:
        import px_mach_rig as R
        pk = Image.fromarray(R.cut(OUT / PICK['post']))
        if name in SMALL:
            n, desc = SMALL[name]
            w = h = n
            desc = desc + _DECK
            pal = PAL
        else:
            (w, h), desc = FG[name]
            desc = desc + _FG
            pal = ['#000000', '#0a0606', '#140b0a', '#1e1517', '#33231f', '#7a1e08', '#c8481a']
        pc = Image.new('RGBA', (max(w, 48), max(h, 48)), (0, 0, 0, 0))
        pc.alpha_composite(pk, ((pc.width - pk.width) // 2, pc.height - pk.height - 2))
        body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
                'reference_images': [{'image': b64(pc), 'size': {'width': pc.width, 'height': pc.height},
                                      'usage_description': 'another object of the same set, already finished (an iron railing corner post standing on the deck): '
                                                           'match its dark riveted iron with brass rivets, its camera angle and its rendering. Ignore what object it is'}],
                'style_image': {'image': b64(pk), 'size': {'width': pk.width, 'height': pk.height}},
                'style_options': {'color_palette': False, 'outline': name in SMALL, 'detail': True, 'shading': True},
                'target_palette': {'colors': pal, 'name': 'forge_edge'}}
    elif name in BIG:
        n, desc = BIG[name]
        import px_mach_rig as R
        pk = Image.fromarray(R.cut(OUT / PICK['pier']))
        pc = Image.new('RGBA', (max(n, 64), max(n, 64)), (0, 0, 0, 0))
        pc.alpha_composite(pk, ((pc.width - pk.width) // 2, pc.height - pk.height - 2))
        body = {'description': desc + _SUNK, 'image_size': {'width': n, 'height': n}, 'seed': int(seed), 'no_background': True,
                'reference_images': [{'image': b64(pc), 'size': {'width': pc.width, 'height': pc.height},
                                      'usage_description': 'another object of the same set, already finished (an iron pier standing in molten iron): match its dark '
                                                           'riveted iron with brass rivets, its glowing ripple ring at the molten surface, its camera angle and its '
                                                           'rendering. Ignore what object it is'}],
                'style_image': {'image': b64(pk), 'size': {'width': pk.width, 'height': pk.height}},
                'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
                'target_palette': {'colors': PAL, 'name': 'forge_edge'}}
    else:
        w, h, fn, clear, outline, desc = JOBS[name]
        sk = fn()
        sk.save(OUT / f'sketch_{name}.png')
        so = Image.open(FLOOR_RAW / 'gen_socketb_8116_4.png').convert('RGB')
        st = _style()
        body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': clear,
                'reference_images': [
                    {'image': b64(sk), 'size': {'width': w, 'height': h},
                     'usage_description': 'the exact layout: where every beam, rib, post, rail, rivet and the glowing rim is. Its flat colors are only '
                                          'placeholders: paint real worn forged iron and steel in their place, keep every part where it is'},
                    {'image': b64(so), 'size': {'width': so.width, 'height': so.height},
                     'usage_description': 'material and color only: the dark iron frame with brass rivets around this panel is exactly how the iron must look; '
                                          'the grey steel plates show the platform steel'}],
                'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
                'style_options': {'color_palette': False, 'outline': outline, 'detail': True, 'shading': True},
                'target_palette': {'colors': PAL, 'name': 'forge_edge'}}
    before = P.generations_left()
    ims = _v2(body, f'{name}_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def sketch():
    OUT.mkdir(parents=True, exist_ok=True)
    z = 4
    sks = [(n, JOBS[n][2]()) for n in JOBS]
    W = sum(s.width * z + 16 for _, s in sks) + 16
    H = max(s.height for _, s in sks) * z + 40
    sh = Image.new('RGB', (W, H), (150, 60, 20))
    d = ImageDraw.Draw(sh)
    x = 16
    for n, s in sks:
        s = s.convert('RGBA').resize((s.width * z, s.height * z), Image.NEAREST)
        sh.paste(s, (x, 8), s)
        d.text((x, H - 24), n, fill=(255, 255, 255))
        x += s.width + 16
    sh.save(OUT / '_sketches.png')
    print('→', (OUT / '_sketches.png').relative_to(ROOT), sh.size)


def sheet(name):
    fs = sorted(OUT.glob(f'gen_{name}_*.png'))
    if not fs:
        raise SystemExit('没有候选')
    z = 4 if name not in ('crust',) else 3
    ims = [Image.open(f).convert('RGBA') for f in fs]
    cols = 1 if ims[0].width >= 100 else (4 if ims[0].width <= 48 else 2)
    cw, ch = ims[0].width * z + 16, ims[0].height * z + 30
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new('RGBA', (cw * cols + 16, ch * rows + 16), (150, 60, 20, 255))
    d = ImageDraw.Draw(sh)
    for i, (f, im) in enumerate(zip(fs, ims)):
        x, y = 16 + (i % cols) * cw, 16 + (i // cols) * ch
        big = im.resize((im.width * z, im.height * z), Image.NEAREST)
        sh.alpha_composite(big, (x, y))
        d.text((x, y + im.height * z + 4), f.stem.replace('gen_', ''), fill=(255, 255, 255))
    p = OUT / f'_sheet_{name}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size, len(ims), '张')


# ───────────────────────── 导出 ─────────────────────────
# 能平铺的两件：(候选, 从第几列切, 一个周期多少列)。切点是量出来的——第 x0 列和第 x0+L 列逐格一样（或只差一两格噪点），所以首尾直接相接
PICK = {'edge_s': ('gen_edge_s_9701_0.png', 34, 65), 'rail_s': ('gen_rail_s_9701_0.png', 23, 66),
        'pier': 'gen_pier_9701_2.png', 'post': 'gen_post_9701_14.png',
        'crust': [10, 11, 13, 2, 20, 22, 23, 3]}
LIP_ROWS = 5            # edge_s 最上面 5 行 = 平台边沿的压条（亮线 + 钢梁 + 暗线）；东西两边的压条就是它转 90°
RAIL = dict(top=(3, 8), post=(11, 19), period=33)      # rail_s 候选里：上横栏占第 3–7 行；一根柱占第 11–18 列；柱距 33


def _rgba(path):
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    return a


def _black_edge(a):
    import px_spire_export as X
    return X.black_edge(a)


def parts():
    """→ {名字: RGBA 数组}。东、西边的压条和护栏是从南边那两件上切下来、转 90° 拼的（只切、只转、只贴，不画）。"""
    out = {}
    f, x0, L = PICK['edge_s']
    es = _rgba(OUT / f)[:, x0:x0 + L]
    out['edge_s'] = es
    f, x0, L = PICK['rail_s']
    rs_full = _rgba(OUT / f)
    ys = np.where((rs_full[..., 3] > 0).any(1))[0]
    out['rail_s'] = rs_full[ys.min():ys.max() + 1, x0:x0 + L]
    # 东边：压条（edge_s 最上面几行逆时针转 90°：亮线在里、暗线在外）+ 竖着走的栏杆（上横栏的一段转 90°）+ 每 33 格一根柱
    lip = np.rot90(es[:LIP_ROWS], 1)                                   # (L, LIP_ROWS)
    P_ = RAIL['period']
    H = P_ * 2
    lipcol = np.concatenate([lip] * (H // lip.shape[0] + 1))[:H]
    bar = np.rot90(rs_full[RAIL['top'][0]:RAIL['top'][1], RAIL['post'][1] + 2:RAIL['post'][1] + 2 + 24], 1)    # 横栏的一段 → 竖条
    barcol = np.concatenate([bar] * (H // bar.shape[0] + 1))[:H]
    post = rs_full[:, RAIL['post'][0]:RAIL['post'][1]]
    pys = np.where((post[..., 3] > 0).any(1))[0]
    post = post[pys.min():pys.max() + 1]
    W = max(LIP_ROWS + 2, post.shape[1]) + 2
    canvas = np.zeros((H, W, 4), np.uint8)
    canvas[:, :LIP_ROWS] = lipcol
    bx = LIP_ROWS - 3
    m = barcol[..., 3] > 0
    canvas[:, bx:bx + barcol.shape[1]][m] = barcol[m]
    px = bx + barcol.shape[1] // 2 - post.shape[1] // 2
    for k in range(2):
        y = k * P_ + 4
        hgt = min(post.shape[0], H - y)
        m = post[:hgt, :, 3] > 0
        canvas[y:y + hgt, px:px + post.shape[1]][m] = post[:hgt][m]
    out['rail_e'] = canvas
    out['rail_w'] = canvas[:, ::-1]
    for k in ('pier', 'post'):
        import px_mach_rig as R
        out[k] = R.cut(OUT / PICK[k])
    return out


def crusts():
    import px_village as V
    fs = []
    for i in PICK['crust']:
        a = _rgba(OUT / f'gen_crust_9701_{i}.png')
        lab, k = V._label8(a[..., 3] > 0)
        big = max(range(1, k + 1), key=lambda q: (lab == q).sum())
        a[lab != big] = 0                                              # 只留最大的一整片，碎渣去掉
        fs.append(a)
    return fs


def export():
    import px_kit as K
    art = ASSETS / 'art' / 'forge'
    p = parts()
    notes = {
        'edge_s': '平台南边露出来的侧面：最上面 5 行是平台边沿的压条，往下是钢板和暗铁钢梁，最底下 2 行被铁水照亮。横着无缝平铺。'
                  '顶边对到场地南沿（原来 forge_px_cap 的位置），整条在地板外面',
        'rail_s': '平台南边的护栏（透明底）：暗铁方柱 + 小铜帽，上下两道横栏。横着无缝平铺；底边对到场地南沿，按这条线和角色排前后（人在它北边就被它挡住下半身）',
        'rail_e': '平台东边：5 格宽的压条 + 一根竖着走的栏杆 + 每 33 格一根柱。竖着无缝平铺；左边对到场地东沿。是从 edge_s / rail_s 上切下来转 90° 拼的',
        'rail_w': '平台西边：rail_e 左右翻过来。右边对到场地西沿',
        'pier': '插进铁水的铁墩：暗铁圆柱，两道铆钉箍，脚下一圈被铁水照亮的涟漪。放在南边侧面底下，每隔一段一根（顶上被侧面压住一点）；也可以单独立在铁水里',
        'post': '护栏的转角 / 端头柱：粗一圈的方柱，顶上一个大铜球。放在护栏拐弯和断开的地方',
    }
    entries = []
    for k, a in p.items():
        h, w = a.shape[:2]
        Image.fromarray(a).save(art / f'forge_{k}.png')
        tile = {'edge_s': 'x', 'rail_s': 'x', 'rail_e': 'y', 'rail_w': 'y'}.get(k)
        e = {'id': f'forge_px_{k}', 'type': 'image', 'path': f'art/forge/forge_{k}.png', 'width': w, 'height': h, 'displayHeight': h * 2,
             'origin': [0.5, 1.0] if k in ('pier', 'post') else [0.0, 0.0], 'pixelArt': True, 'status': 'sample',
             'note': f'{w}×{h} 像素。{notes[k]}。2026-11-29「A 为主，北墙用 B」：场地是铁水湖上的钢平台。做法见 tools/art/px_forge_edge.py'}
        if tile:
            e['tile'] = tile
        entries.append(e)
        print(e['id'], w, '×', h, tile or '')
    cs = crusts()
    Image.fromarray(np.concatenate(cs, axis=1)).save(art / 'forge_crust.png')
    entries.append({'id': 'forge_px_crust', 'type': 'spritesheet', 'path': 'art/forge/forge_crust.png', 'frameWidth': 48, 'frameHeight': 48, 'frames': len(cs),
                    'displayHeight': 96, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                    'note': f'每帧 48×48，{len(cs)} 种。漂在铁水面上的暗壳（透明底、不描边）：散着贴在 forge_px_molten 上，打破铁水面的重复；'
                            '要动的话让它整片慢慢漂是可以的（它本来就是漂着的一块），裂缝的亮暗交给换色'})
    print('forge_px_crust', len(cs), '帧')
    K.set_entries(entries)


def scene(z=3):
    """自查：一段南边 + 东南角，拼在铁水和地板上（不打光）。"""
    p = parts()
    mol = Image.open(ASSETS / 'art' / 'forge' / 'forge_molten.png').convert('RGBA')
    W, H = 420, 230
    im = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    for y in range(0, H, mol.height):
        for x in range(0, W, mol.width):
            im.alpha_composite(mol, (x, y))
    deck = FLOOR_RAW / 'gen_vsplit_8101_2.png'
    fx1, fy1 = 330, 120                                                 # 场地的东沿、南沿
    if deck.exists():
        d = Image.open(deck).convert('RGBA')
        for y in range(fy1 - 96 * 2, fy1, 96):
            for x in range(fx1 - 128 * 3, fx1, 128):
                im.alpha_composite(d, (x, y))
    cs = crusts()
    for i, (x, y) in enumerate(((350, 20), (372, 150), (60, 180), (220, 196), (396, 90))):
        im.alpha_composite(Image.fromarray(cs[i % len(cs)]), (x - 24, y - 24))
    pier = Image.fromarray(p['pier'])
    for x in (40, 170, 300):
        im.alpha_composite(pier, (x - pier.width // 2, fy1 + 28))
    es = Image.fromarray(p['edge_s'])
    for x in range(fx1 - es.width * 6, fx1, es.width):
        im.alpha_composite(es, (x, fy1))
    re_ = Image.fromarray(p['rail_e'])
    for y in range(fy1 - re_.height * 2, fy1, re_.height):
        im.alpha_composite(re_, (fx1, y))
    rs = Image.fromarray(p['rail_s'])
    for x in range(fx1 - rs.width * 6, fx1, rs.width):
        im.alpha_composite(rs, (x, fy1 - rs.height + 2))
    post = Image.fromarray(p['post'])
    im.alpha_composite(post, (fx1 - post.width // 2 + 3, fy1 - post.height + 6))
    import px_mach_rig as R
    k = R.frame0(R.manifest(), 'knight_px_glide_east')
    im.alpha_composite(k, (200, fy1 - 20 - k.height))
    out = im.resize((W * z, H * z), Image.NEAREST).convert('RGB')
    out.save(OUT / '_scene.png')
    print('→', (OUT / '_scene.png').relative_to(ROOT), out.size)


# ───────────────────────── 泡在铁水里的大件：导出 ─────────────────────────
# 名字 → 想要的候选（按喜欢的先后）。逐张过轮廓质检，不过的跳过（不补），过的都导出成 forge_px_sunk_<名字>[_b]
BIG_PICK = {
    'gear_big': [3, 1, 0], 'pipe_arc': [1, 0], 'islet_boiler': [1, 0, 2], 'islet_crucible': ['9802_1', '9802_3'],   # 9801 四张都有小洞；9802 改成实心吊臂 + 钩子以后有两张过了
    'gear_small': [1, 4, 7], 'pipe_end': [1, 4, 6], 'chain_post': [1, 4], 'block': [0, 3, 5], 'girder': [2, 0],
}
BIG_CN = {'gear_big': '半沉的大齿轮', 'pipe_arc': '拱出铁水的粗管', 'girder': '倒在铁水里的钢梁', 'islet_boiler': '带锅炉的小平台', 'islet_crucible': '吊着坩埚的小平台',
          'gear_small': '半沉的小齿轮', 'pipe_end': '伸出铁水的断管', 'chain_post': '系缆桩', 'block': '沉下去的模块'}


def big_export(keep='2'):
    """每件最多留 keep 张过了质检的。"""
    import px_kit as K
    import px_mach_rig as R
    import px_spire_export as X
    art = ASSETS / 'art' / 'forge'
    entries = []
    for name, want in BIG_PICK.items():
        got = 0
        for i in want:
            f = OUT / (f'gen_{name}_{i}.png' if isinstance(i, str) else f'gen_{name}_9801_{i}.png')
            if not f.exists():
                continue
            a = R.cut(f)
            r = X.qc(a)
            bad = [k for k in ('small_holes', 'strays', 'parts', 'no_outline') if r[k]]
            if bad:
                print('  ', name, i, '不过关，跳过', {k: r[k] for k in bad})
                continue
            suffix = '' if got == 0 else '_' + 'bcd'[got - 1]
            h, w = a.shape[:2]
            Image.fromarray(a).save(art / f'forge_sunk_{name}{suffix}.png')
            entries.append({'id': f'forge_px_sunk_{name}{suffix}', 'type': 'image', 'path': f'art/forge/forge_sunk_{name}{suffix}.png', 'width': w, 'height': h,
                            'displayHeight': h * 2, 'origin': [0.5, 1.0], 'pixelArt': True, 'status': 'sample',
                            'note': f'{w}×{h} 像素。泡在铁水里的大件：{BIG_CN[name]}。暗铁，只有朝铁水的一面亮，脚下一圈亮的涟漪。'
                                    '放在地图外的铁水层上（垫在地板烤图下面，和铁水同一个视差，所以会被平台的边挡住一部分）；锚点底边中间，按 y 排前后。'
                                    '做法见 tools/art/px_forge_edge.py 的 BIG'})
            print(entries[-1]['id'], w, '×', h)
            got += 1
            if got >= int(keep):
                break
        if want and not got:
            print('  ', name, '没有过关的')
    if entries:
        K.set_entries(entries)


def big_sheet(*names):
    """几件的候选排一张（放大 3 倍），标上序号和质检。"""
    import px_mach_rig as R
    import px_spire_export as X
    rows = []
    for n in names:
        fs = sorted(OUT.glob(f'gen_{n}_9801_*.png'), key=lambda p: int(p.stem.rsplit('_', 1)[1]))
        if not fs:
            continue
        z = 3 if BIG[n][0] > 84 else 2
        cw = BIG[n][0] * z + 10
        row = Image.new('RGBA', (len(fs) * cw + 10, BIG[n][0] * z + 26), (150, 60, 20, 255))
        d = ImageDraw.Draw(row)
        for k, f in enumerate(fs):
            im = Image.open(f).convert('RGBA')
            r = X.qc(R.cut(f))
            bad = [q[:5] for q in ('small_holes', 'strays', 'parts', 'no_outline') if r[q]]
            row.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (10 + k * cw, 4))
            d.text((10 + k * cw, BIG[n][0] * z + 8), f'{n}_{f.stem.rsplit("_", 1)[1]} ' + ('ok' if not bad else ','.join(bad)), fill=(255, 255, 255))
        rows.append(row)
    sh = Image.new('RGB', (max(r.width for r in rows), sum(r.height for r in rows)), (150, 60, 20))
    y = 0
    for r in rows:
        sh.paste(r.convert('RGB'), (0, y))
        y += r.height
    p = OUT / ('_big_' + '_'.join(names) + '.png')
    sh.save(p)
    print('→', p.relative_to(ROOT), sh.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:] or ['sketch']
    {'sketch': sketch, 'gen': gen, 'sheet': sheet, 'export': export, 'scene': scene, 'big_export': big_export, 'big_sheet': big_sheet}[cmd](*args)
