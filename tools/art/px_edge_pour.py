"""第二关平台边铁水流进铁水湖（锻造室会话 2026-11-29 来要）。

Jacky：「现在我们的这个岩浆在平台边缘的时候，没有流到这个铁水湖当中的这么个视觉效果。我希望看到就是在这些平台的边缘有这种不同角度的动画，
并且这些铁水流到铁水湖当中的时候，也应该溅一点水花。所以说铁水湖应该也有反应。」

五张，都是逐帧循环（不整张平移），铁水 8 档颜色，透明底，自己发光：
  s       南边（朝镜头）：渠里的铁水流到边沿、卷过去、顺着平台侧面（forge_px_edge_s，高 40）往下淌
  fall    侧面底下到湖面那一截往下落的铁水柱，竖着能无缝接（从原来那条 forge_px_spill 的原图做逐帧）
  side    东边（西边代码翻）：铁水从平台右边沿流出去、在边外往下落
  n       北边（背对镜头）：流到边沿翻过去往后落，只看得到翻过边沿那一段、后面冒起来的光和火星
  splash  铁水柱落进湖面：一直在翻的落点、往外溅的铁水珠、一小圈涟漪（不画上面那截铁水流）
渠里那股铁水宽 10 美术像素，各张接上这个宽度。

    python tools/art/px_edge_pour.py sketch            → raw/.../edge_pour/_sketch_*.png（块面草图，只当参考）
    python tools/art/px_edge_pour.py gen <名字> [种子]
    python tools/art/px_edge_pour.py sheet <名字>
    python tools/art/px_edge_pour.py anim <名字> <候选文件名> [种子] [帧数]
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_forge_edge as E  # noqa: E402

ROOT = E.ROOT
ASSETS = E.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'edge_pour'
LADLE = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'ladle'
MOLTEN = ['#160a08', '#2a110c', '#4e170d', '#8a240f', '#c8481a', '#f08a2a', '#ffd27a', '#fff3c8']
C = {k: tuple(int(MOLTEN[i][j:j + 2], 16) for j in (1, 3, 5)) for k, i in
     (('k', 0), ('d', 2), ('r', 3), ('o', 4), ('m', 5), ('y', 6), ('w', 7))}

_TAIL = ' Glowing molten iron only, transparent background, no ground, no wall, no outline. Pixel art, flat colors.'
JOBS = {
    # 名字: (宽, 高, 描述)
    's': (32, 64,
          'seen from above at a three-quarter top-down angle: a narrow stream of glowing molten iron, about ten pixels wide, flows toward the viewer '
          'from the top of the image, reaches a straight ledge a quarter of the way down, bulges and rolls over it with a bright yellow-white highlight '
          'along the curl, then runs straight down a vertical wall to the bottom edge of the image, clinging to the wall, with a few drips beside it. '
          'Bright yellow core, orange body, dark red edges.' + _TAIL),
    'side': (48, 56,
             'seen from above at a three-quarter top-down angle: a narrow stream of glowing molten iron, about ten pixels wide, flows from the left edge '
             'of the image to the right, reaches a straight edge a third of the way across, spills over it in a short bright arc and falls straight down '
             'to the bottom edge of the image as a thinner falling stream, with a few droplets beside it. Bright yellow core, orange body, dark red edges.' + _TAIL),
    'n': (32, 40,
          'seen from above at a three-quarter top-down angle: a narrow stream of glowing molten iron, about ten pixels wide, flows away from the viewer '
          'from the bottom of the image upward, reaches a straight ledge a third of the way down from the top and pours over it away from the viewer, '
          'disappearing behind the ledge; above the ledge only a soft orange glow, a few sparks and a thin wisp of hot smoke rise from where it falls. '
          'Bright yellow-white highlight on the lip.' + _TAIL),
    'splash': (64, 40,
               'seen from above at a three-quarter top-down angle: the churning spot where a falling stream of molten iron hits the surface of a molten '
               'iron lake: a bright bubbling boil in the middle, molten droplets jumping out, a small flattened ring of glowing ripples around it, a few '
               'sparks. The falling stream itself is not drawn. Nothing else, transparent background, no outline. Pixel art, flat colors.'),
}
MOTION = {
    's': 'the sheet of molten iron keeps pouring over the ledge and running down the wall: bright streaks run down from top to bottom, drips '
         'form and fall beside it, the splash at the bottom keeps churning with bright ripples and spray; the sheet stays in place',
    'e': 'the molten iron keeps flowing: bright streaks run along the stream to the right, over the edge and down the falling part, droplets fall and splash at the bottom keeps churning and spraying; the stream stays in place',
    'side': 'the molten iron keeps flowing: bright streaks run along the stream to the right, over the edge and down the falling part, droplets fall '
            'beside it; the stream stays in place',
    'n': 'the molten iron keeps flowing up the channel toward the far edge and over it: bright streaks run along the stream, the molten seen '
         'between the railing bars churns, small sparks rise and fade; the stream stays in place',
    'splash': 'the landing spot keeps boiling: the molten surface churns and bubbles, droplets jump up and fall back, sparks fly out and fade, the '
              'ripple ring expands and a new one appears; nothing moves away',
    'n2': 'the molten iron keeps pouring over the far edge: the bright molten seen between the railing bars churns and flickers, small sparks rise '
          'and fade; nothing moves sideways',
    'n3': 'the molten iron keeps tipping over the far edge: the bright curl of molten iron at the edge churns and flickers as more molten iron '
          'pours over it, small sparks rise and fade above; nothing moves sideways',
    'fall': 'the molten iron keeps flowing straight down: bright streaks and drips move downward along the stream, the stream itself stays in place',
}


def _stream(d, x0, y0, x1, y1, w, vertical=True):
    """一段直的铁水流：暗红边、橙身、亮芯（只当草图）。"""
    if vertical:
        cx = (x0 + x1) // 2
        d.rectangle((cx - w // 2, y0, cx - w // 2 + w - 1, y1), fill=C['r'])
        d.rectangle((cx - w // 2 + 1, y0, cx - w // 2 + w - 2, y1), fill=C['m'])
        d.rectangle((cx - 1, y0, cx, y1), fill=C['y'])
    else:
        cy = (y0 + y1) // 2
        d.rectangle((x0, cy - w // 2, x1, cy - w // 2 + w - 1), fill=C['r'])
        d.rectangle((x0, cy - w // 2 + 1, x1, cy - w // 2 + w - 2), fill=C['m'])
        d.rectangle((x0, cy - 1, x1, cy), fill=C['y'])


def sketches():
    sk = {}
    # 南：渠里流过来（0–13 行），边沿卷过去（14–19，鼓出来、亮），顺着侧面往下淌（20–63）
    im = Image.new('RGBA', (32, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    _stream(d, 11, 0, 21, 13, 10)
    d.ellipse((8, 12, 23, 21), fill=C['r'])
    d.ellipse((9, 12, 22, 20), fill=C['m'])
    d.rectangle((11, 14, 20, 16), fill=C['y'])
    d.rectangle((13, 14, 18, 15), fill=C['w'])
    _stream(d, 11, 20, 21, 63, 10)
    for x, y in ((8, 30), (23, 41), (9, 52)):
        d.rectangle((x, y, x + 1, y + 2), fill=C['o'])
    sk['s'] = im
    # 东：渠从左边流过来（第 12–21 行），到边（第 16 列）弯下去，在边外往下落（第 20–27 列）
    im = Image.new('RGBA', (48, 56), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    _stream(d, 0, 12, 17, 21, 10, vertical=False)
    d.pieslice((10, 12, 30, 32), 270, 360, fill=C['r'])
    d.pieslice((11, 13, 29, 31), 270, 360, fill=C['m'])
    d.rectangle((16, 12, 22, 14), fill=C['y'])
    _stream(d, 20, 22, 28, 55, 8)
    for x, y in ((29, 30), (18, 44)):
        d.rectangle((x, y, x + 1, y + 2), fill=C['o'])
    sk['side'] = im
    # 北：渠从下面往上流（第 14–39 行），在第 10–14 行翻过边沿（亮），上面只有一团光和几点火星
    im = Image.new('RGBA', (32, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    _stream(d, 11, 14, 21, 39, 10)
    d.ellipse((9, 9, 22, 16), fill=C['r'])
    d.ellipse((10, 9, 21, 15), fill=C['m'])
    d.rectangle((12, 10, 19, 11), fill=C['w'])
    for x, y in ((12, 3), (18, 1), (15, 6), (21, 4)):
        d.point((x, y), fill=C['y'])
    sk['n'] = im
    # 落点：中间一团翻的、四周一圈压扁的涟漪
    im = Image.new('RGBA', (64, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for r, col in ((26, C['r']), (20, C['o'])):
        d.ellipse((32 - r, 26 - r * 0.42, 32 + r, 26 + r * 0.42), outline=col, width=1)
    d.ellipse((24, 20, 40, 31), fill=C['o'])
    d.ellipse((26, 19, 38, 28), fill=C['m'])
    d.ellipse((29, 20, 35, 25), fill=C['y'])
    for x, y in ((20, 14), (44, 12), (27, 9), (38, 16)):
        d.rectangle((x, y, x + 1, y + 1), fill=C['m'])
    sk['splash'] = im
    return sk


def sketch():
    OUT.mkdir(parents=True, exist_ok=True)
    for k, im in sketches().items():
        im.save(OUT / f'_sketch_{k}.png')
        im.resize((im.width * 6, im.height * 6), Image.NEAREST).save(OUT / f'_sketch_{k}_x6.png')
    print('草图 →', OUT.relative_to(ROOT))


def _style(name):
    if name == 'splash':
        sp = Image.open(ASSETS / 'art' / 'forge' / 'forge_ladle_splash.png').convert('RGBA')
        return sp.crop((2 * 64, 0, 3 * 64, sp.height))
    return Image.open(ASSETS / 'art' / 'forge' / 'forge_spill.png').convert('RGBA')


def gen(name, seed='9991'):
    OUT.mkdir(parents=True, exist_ok=True)
    w, h, desc = JOBS[name]
    sk = sketches()[name]
    st = _style(name)
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'target_palette': {'colors': MOLTEN, 'name': 'forge_molten8'},
            'reference_images': [{'image': E.b64(sk), 'size': {'width': sk.width, 'height': sk.height},
                                  'usage_description': 'rough block sketch of the shape and layout: follow where the molten iron is and its width; '
                                                       'redraw it as proper pixel art'}],
            'style_image': {'image': E.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True}}
    before = P.generations_left()
    ims = E._v2(body, f'edge_pour_{name}_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def sheet(name):
    fs = sorted(OUT.glob(f'gen_{name}_*.png'), key=lambda p: (p.stem.rsplit('_', 2)[1], int(p.stem.rsplit('_', 1)[1])))
    if not fs:
        raise SystemExit('没有候选')
    ims = [Image.open(f).convert('RGBA') for f in fs]
    z = 5 if ims[0].height <= 64 else 3
    cols = max(1, min(len(ims), 1800 // (ims[0].width * z + 12)))
    cw, ch = ims[0].width * z + 12, ims[0].height * z + 22
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new('RGBA', (cw * cols + 12, ch * rows + 12), (70, 74, 90, 255))
    d = ImageDraw.Draw(sh)
    for i, (f, im) in enumerate(zip(fs, ims)):
        x, y = 12 + (i % cols) * cw, 12 + (i // cols) * ch
        sh.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x, y))
        d.text((x, y + im.height * z + 4), '_'.join(f.stem.rsplit('_', 2)[1:]), fill=(255, 255, 255))
    p = OUT / f'_sheet_{name}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size, len(ims), '张')


def anim(name, pick, seed='9995', frames='8', pad='4'):
    import px_mach_rig as R
    src = (LADLE / pick) if name == 'fall' else (OUT / pick)
    im = Image.open(src).convert('RGBA')
    q = int(pad)
    c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
    c.alpha_composite(im, (q, q))
    body = {'first_frame': R.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[name], 'subject_description': 'a stream of glowing molten iron', 'view': 'high top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{name}_{Path(pick).stem}_{seed}_{frames}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    P.log_usage('/animate-pixminimax', {'name': name, 'pick': pick, 'seed': int(seed)}, {'frames': len(imgs)}, f'平台边铁水 {name}')
    print('动画', len(imgs), '帧 →', out.relative_to(ROOT), '；余额', before, '→', P.generations_left(),
          '' if imgs else json.dumps(lr, ensure_ascii=False)[:200], flush=True)
    if imgs:
        strip_of(out)


def strip_of(out):
    out = Path(out)
    fs = [Image.open(p).convert('RGBA') for p in sorted(out.glob('[0-9][0-9].png'))]
    z = 5 if fs[0].height <= 72 else 3
    cw, ch = fs[0].width * z + 8, fs[0].height * z + 22
    sh = Image.new('RGBA', (len(fs) * cw + 8, ch + 8), (70, 74, 90, 255))
    d = ImageDraw.Draw(sh)
    for i, f in enumerate(fs):
        sh.alpha_composite(f.resize((f.width * z, f.height * z), Image.NEAREST), (8 + i * cw, 8))
        d.text((8 + i * cw, 8 + f.height * z + 4), f'{i:02d}', fill=(255, 255, 255))
    p = OUT / f'_{out.name}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size)



# ───────────────────────── 在真截图上局部重绘（inpaint-v3） ─────────────────────────
# 第一轮 gen 照块面草图出的南 / 东 / 北都像一截弯管子带法兰（草图太规整，模型照着画了），不像流动的铁水。
# 改成：真游戏截图缩回美术像素当底图（空水渠、护栏、边沿、侧面、湖都在），只在要流铁水的那一条（白色掩码）让它画，
# 出来的图和底图逐格比，变了的格子就是它画的铁水（只抠、不画）。
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'edge_pour'
CTX = {
    # 名字: (截图, 左上角屏幕坐标, 美术像素宽高, 掩码 [(x0, y0, x1, y1) 美术像素，含两端], 描述)
    's': ('edge_s.png', (388, 380), (96, 128),
          [(44, 30, 54, 74), (38, 74, 60, 112), (26, 112, 72, 127)],
          'glowing molten iron flows down the empty iron channel toward the viewer, rolls over the edge of the steel platform under the railing, '
          'and runs down the dark steel side wall of the platform as a bright stream with a few drips, splashing into the molten lake below. Pixel art.'),
    # 东边：渠（第 34–44 行）从左往右流到平台东沿（第 56–63 列是东边的压条和栏杆），翻出去、在边外往下落 40 格落进湖
    'e': ('edge_e.png', (752, 130), (96, 96),
          [(20, 34, 56, 44), (56, 32, 70, 80), (50, 72, 84, 92)],
          'glowing molten iron flows along the empty iron channel from left to right, reaches the right edge of the steel platform, spills over it '
          'and falls straight down outside the edge as a bright stream with a few drips, splashing into the molten lake below. Pixel art.'),
    # 北边：渠（第 26–38 列）从下往上流到平台北沿（第 48 行，护栏在第 28–48 行），翻过去往后落；后面只冒起一团光、火星、一点烟
    'n': ('edge_n.png', (420, 64), (64, 96),
          [(26, 44, 38, 74), (22, 28, 42, 50), (14, 6, 50, 34)],
          'glowing molten iron flows up the empty iron channel away from the viewer, reaches the far edge of the steel platform under the railing '
          'and pours over it, falling away behind the platform out of sight; from behind the edge a warm glow, a few sparks and a thin wisp of '
          'smoke rise. Pixel art.'),
    # 北边第二版：护栏横栏（第 28–40 行）不让它动，只画渠口最后一截和翻过边沿的那一下（第 40–60 行），上面湖面那块只留火星
    'n3': ('edge_n.png', (420, 64), (64, 96),
           [(25, 40, 39, 60), (14, 8, 50, 27)],
           'at the far end of the iron channel the glowing molten iron reaches the edge of the steel platform under the railing and tips over it: a '
           'bright yellow-white curl of molten iron right at the edge, falling away out of sight behind the platform; above, beyond the railing, a few '
           'bright sparks and embers fly up from where it falls. Pixel art.'),
}


def ctx_image(name):
    from numpy import asarray
    shot, (x0, y0), (w, h), _, _ = CTX[name]
    a = asarray(Image.open(SHOTS / shot).convert('RGB'))[y0:y0 + 2 * h:2, x0:x0 + 2 * w:2]
    return Image.fromarray(a.copy()).convert('RGBA')


def ctx_mask(name):
    _, _, (w, h), rects, _ = CTX[name]
    m = Image.new('RGB', (w, h), (0, 0, 0))
    d = ImageDraw.Draw(m)
    for r in rects:
        d.rectangle(r, fill=(255, 255, 255))
    return m


def inpaint(name, seed='9996'):
    import px_mach_rig as R
    OUT.mkdir(parents=True, exist_ok=True)
    ctx, mask = ctx_image(name), ctx_mask(name)
    ctx.save(OUT / f'_ctx_{name}.png')
    mask.save(OUT / f'_mask_{name}.png')
    w, h = ctx.size
    body = {'description': CTX[name][4], 'seed': int(seed), 'crop_to_mask': True, 'no_background': False,
            'inpainting_image': {'image': E.b64(ctx), 'size': {'width': w, 'height': h}},
            'mask_image': {'image': E.b64(mask), 'size': {'width': w, 'height': h}}}
    before = P.generations_left()
    r = P.call('POST', '/inpaint-v3', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
    P.log_usage('/inpaint-v3', {'name': name, 'seed': int(seed)}, {'images': len(imgs)}, f'平台边铁水 {name}（截图上局部重绘）')
    print('局部重绘', name, seed, len(imgs), '张；余额', before, '→', P.generations_left(), '' if imgs else json.dumps(lr, ensure_ascii=False)[:300], flush=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(OUT / f'inp_{name}_{seed}_{i}.png')
        layer_of(name, f'inp_{name}_{seed}_{i}.png')


def layer_of(name, fn, tol=24):
    """和底图逐格比：掩码里变了的格子 = 模型画的东西，抠出来（透明底）。"""
    ctx = np.asarray(ctx_image(name)).astype(int)
    out = np.asarray(Image.open(OUT / fn).convert('RGBA')).astype(int)
    m = np.asarray(ctx_mask(name))[..., 0] > 0
    if out.shape[:2] != ctx.shape[:2]:
        print('  尺寸不同', out.shape, ctx.shape)
        return
    changed = (np.abs(out[..., :3] - ctx[..., :3]).sum(-1) > tol) & m
    lay = np.zeros_like(out, dtype=np.uint8)
    lay[changed] = out[changed].astype(np.uint8)
    lay[changed, 3] = 255
    Image.fromarray(lay).save(OUT / fn.replace('inp_', 'lay_'))
    print('  抠出', int(changed.sum()), '格 →', fn.replace('inp_', 'lay_'))



# 抠出来的格子里混着模型顺手重画的护栏 / 地板 / 湖面和灰烟：按颜色归类——离铁水 8 档近的留下，离底图原来那些颜色近的扔掉；
# 湖面那几块（LAKE，美术像素矩形）湖本身就是铁水色，只留比湖亮的（水花、火星）
LAKE = {'s': [(0, 113, 95, 127)], 'e': [], 'n': [(0, 0, 63, 27)], 'n3': [(0, 0, 63, 27)]}
DARK_DROP = {'e': [(40, 80, 61, 95)]}
PLAT_SKIP = {'e': [(62, 0, 95, 95)]}          # 东边：第 62 列往右是湖（铁水柱就落在那，不能拿湖色当底图色）


def clean(name, fn):
    lay = np.asarray(Image.open(OUT / fn).convert('RGBA')).astype(int)
    # 底图色只取平台上的（钢板、护栏、地板）：湖面那几块、本来就是暖色（铜钉、被照亮的边）的格子不算
    c = np.asarray(ctx_image(name).convert('RGB')).astype(int)
    solid = ~((c[..., 0] > c[..., 2] + 50) & (c[..., 0] >= c[..., 1]))
    for x0, y0, x1, y1 in LAKE.get(name, []) + PLAT_SKIP.get(name, []):
        solid[y0:y1 + 1, x0:x1 + 1] = False
    px = c[solid].astype(np.uint8)
    cq = Image.fromarray(px.reshape(1, -1, 3)).quantize(24, method=Image.Quantize.MEDIANCUT)
    cp = np.array(cq.getpalette()[:72]).reshape(-1, 3)
    mp = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in MOLTEN])
    rgb = lay[..., :3]
    dm = np.min(((rgb[..., None, :] - mp) ** 2).sum(-1), -1)
    dc = np.min(((rgb[..., None, :] - cp) ** 2).sum(-1), -1)
    keep = (lay[..., 3] > 0) & (dm < dc)
    lum = rgb @ np.array([0.3, 0.59, 0.11])
    for x0, y0, x1, y1 in LAKE.get(name, []):
        z = np.zeros(keep.shape, bool)
        z[y0:y1 + 1, x0:x1 + 1] = True
        keep &= ~z | (lum > 205)
    for x0, y0, x1, y1 in DARK_DROP.get(name, []):            # 湖里被重画的深色硬壳（只在这几块里扔暗的）
        z = np.zeros(keep.shape, bool)
        z[y0:y1 + 1, x0:x1 + 1] = True
        keep &= ~(z & (lum < 70))
    # 铁水流里被包住的小洞（≤ 16 格）：模型在那几格画的颜色和底图太近，没被当成「它画的」。取模型自己那张图在这几格的颜色（不是我画的）
    inp = np.asarray(Image.open(OUT / fn.replace('lay_', 'inp_')).convert('RGBA')).astype(int)
    from collections import deque
    hgt, wid = keep.shape
    seen = np.zeros_like(keep)
    for y in range(hgt):
        for x in range(wid):
            if keep[y, x] or seen[y, x]:
                continue
            comp, q, edge = [], deque([(y, x)]), False
            seen[y, x] = True
            while q:
                cy, cx = q.popleft()
                comp.append((cy, cx))
                if cy in (0, hgt - 1) or cx in (0, wid - 1):
                    edge = True
                for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                    if 0 <= ny < hgt and 0 <= nx < wid and not keep[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
            if not edge and len(comp) <= 16:
                for cy, cx in comp:
                    keep[cy, cx] = True
                    lay[cy, cx, :3] = inp[cy, cx, :3]
                    lay[cy, cx, 3] = 255
    out = np.zeros_like(lay, dtype=np.uint8)
    out[keep] = lay[keep].astype(np.uint8)
    import px_spire_export as X
    out = X.snap(out, MOLTEN)
    Image.fromarray(out).save(OUT / fn.replace('lay_', 'clean_'))
    print('  留下', int(keep.sum()), '/', int((lay[..., 3] > 0).sum()), '格 →', fn.replace('lay_', 'clean_'))



# ───────────────────────── 裁成一块块、定锚点 ─────────────────────────
# 截图坐标换算（镜头卷动都是偶数，所以屏幕 2×2 格 = 1 美术像素）：
#   南 ctx 第 c 列 = 世界 x 4004+2c，第 r 行 = 世界 y 7250+2r → 渠中线第 48 列、南沿（护栏底 = 侧面顶）第 75 行、侧面底第 112 行
#   东 ctx 第 c 列 = 世界 x 7488+2c，第 r 行 = 世界 y 4020+2r → 东沿第 56 列、渠中线第 40 行
#   北 ctx 第 c 列 = 世界 x 4036+2c，第 r 行 = 世界 y 704+2r  → 渠中线第 32 列、北沿第 48 行
PIECE = {
    # 名字: (清理过的图, 裁切 (x0, y0, x1, y1) 不含右下, 锚点（ctx 坐标）)
    's': ('clean_s_9998_0.png', (24, 60, 74, 128), (48, 75)),
    'e': ('clean_e_9996_0.png', (36, 26, 90, 96), (56, 40)),
    'n': ('clean_n_9996_0.png', (12, 8, 52, 76), (32, 48)),
    # 9995 动画把整条渠里的铁水拉成一根直柱子：只留护栏附近（翻过边沿那一截 + 火星），渠里的交给代码
    'n2': ('clean_n_9996_0.png', (12, 8, 52, 58), (32, 48)),
    # 北边第二版（n3 局部重绘：护栏不动，只画渠口翻过边沿那一卷 + 火星）
    'n3': ('clean_n3_9996_0.png', (16, 6, 48, 62), (32, 48)),
}


def piece(name):
    fn, box, _ = PIECE[name]
    im = Image.open(OUT / fn).convert('RGBA').crop(box)
    im.save(OUT / f'piece_{name}.png')
    print('→', f'piece_{name}.png', im.size)



# ───────────────────────── 导出 ─────────────────────────
# 动画坐标 = 裁出来那块 + 4 格垫边。都是 8 帧、12 fps、循环（用第 1–8 帧：第 8 帧接回第 1 帧比第 7 帧接回第 0 帧顺）；锚点写在 note 里，也写成 manifest 的 origin
# 截图里东边压条在锚点右边 1–6 格、第 7 格起是湖；模型画的往下落那一截在锚点右边 3–14 格，压在压条上：锚点往左挪 4 格（整张往外挪），
# 再把平台顶面以下（锚点下面 8 行起）、压条以内的格子裁掉（落到湖面的水花本来被平台挡住）
CUT = {'forge_px_pour_side': [(0, 26, 27, 76)]}
EXPORT = {
    # 编号: (动画文件夹, 帧号, 行范围 [y0, y1)（动画坐标）, 锚点 (x, y)（动画坐标）, 说明)
    'forge_px_pour_s': ('anim_s_piece_s_9997_8', list(range(1, 9)), (0, 56), (28, 19),
                        '南边（朝镜头）：渠里的铁水流到平台南沿、从护栏底下漫过边沿、顺着平台侧面淌成一片往下流（到侧面底为止）。'
                        '锚点 = 渠中线和南沿（护栏底边 = 侧面顶边）的交点；图的最底下一行 = 侧面底（锚点往下 37 行，侧面高 40 行里最上面 3 行是压条）。'
                        '下面直接接 forge_px_pour_splash（湖面紧贴侧面底时），要更长就中间接 forge_px_pour_fall。锚点往上那几行是渠里的铁水、会被护栏挡住一部分'),
    'forge_px_pour_side': ('anim_e_piece_e_9995_8', list(range(1, 9)), (0, 76), (20, 18),
                           '东边（西边左右翻）：渠里的铁水流到平台东沿、弯出去，在边外往下落 42 格（平台的高度）落进湖里、溅开。整段一张，自带落点水花。'
                           '锚点 = 东沿（场地边界）和渠中线的交点。东边压条在锚点右边第 1–6 格，往下落那一截在第 7–18 格，整个在压条外面落进湖；'
                           '平台顶面以下、压条以内的水花本来会被平台挡住，已经裁掉。锚点左边那十几格是渠里的铁水（叠在代码画的渠上）'),
    'forge_px_pour_n': ('anim_n3_piece_n3_{seed}_8', list(range(1, 9)), (0, 64), (20, 46),
                        '北边（背对镜头）：渠里的铁水流到平台北沿、在边上卷一下翻过去（掉到平台后面看不见），上面湖那边飘几点火星。'
                        '锚点 = 渠中线和北沿的交点；护栏由代码画在它前面'),
    'forge_px_pour_splash': ('anim_s_piece_s_9997_8', list(range(1, 9)), (56, 72), (28, 58),
                             '铁水柱落进湖面的地方：一圈亮涟漪和往外溅的铁水珠（不带上面那截铁水流）。锚点 = 铁水柱落到湖面那一点（图的上半，水花往下、往两边散）。'
                             '是从南边那张最底下切的，和 forge_px_pour_s 首尾接得上'),
    'forge_px_pour_fall': ('anim_fall_gen_spill_9701_2_9998_8', list(range(0, 8)), (28, 74), None,
                           '往下落的铁水柱一节，竖着无缝平铺（量过：每帧第 28 行和第 74 行对得上），8 帧每帧都能接。按整节往下接几节；'
                           '图本身在帧之间往下流（每帧约 4 格），不用再滚动贴图。宽约 14 格，比南边侧面那一片（约 22 格）窄'),
}


def export(n3seed='9995'):
    import px_kit as K
    import px_spire_export as X
    art = ASSETS / 'art' / 'forge'
    entries = []
    for eid, (run, idx, (y0, y1), anc, what) in EXPORT.items():
        run = run.replace('{seed}', n3seed)
        base = LADLE if 'fall_gen' in run else OUT
        fs = [np.asarray(Image.open(OUT / run / f'{i:02d}.png').convert('RGBA')).copy() for i in idx]
        for f in fs:
            for cx0, cy0, cx1, cy1 in CUT.get(eid, []):
                f[cy0:cy1, cx0:cx1] = 0
        fs = [f[y0:y1] for f in fs]
        for f in fs:
            f[..., 3] = np.where(f[..., 3] >= 128, 255, 0)
            f[f[..., 3] == 0] = 0
        xs = np.where(np.any([f[..., 3] > 0 for f in fs], axis=0).any(0))[0]
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        fs = [X.snap(f[:, x0:x1], MOLTEN) for f in fs]
        h, w = fs[0].shape[:2]
        bad = [k for k, f in enumerate(fs) if any(X.qc(f)[q] for q in ('small_holes', 'strays', 'parts'))]
        fn = eid.replace('forge_px_', 'forge_') + '.png'
        Image.fromarray(np.concatenate(fs, axis=1)).save(art / fn, optimize=True)
        e = {'id': eid, 'type': 'spritesheet', 'path': f'art/forge/{fn}', 'frameWidth': w, 'frameHeight': h, 'frames': len(fs), 'fps': 12,
             'loop': True, 'displayHeight': h * 2, 'pixelArt': True, 'status': 'sample'}
        if anc:
            ax, ay = anc[0] - x0, anc[1] - y0
            e['origin'] = [round(ax / w, 4), round(ay / h, 4)]
            e['anchor'] = [ax, ay]
        else:
            e['origin'] = [0.5, 0.0]
            e['tile'] = 'y'
        e['note'] = (f'每帧 {w}×{h}，{len(fs)} 帧、12 fps、循环，逐帧画的（不整张平移）。第二关平台边铁水流进铁水湖——{what}。'
                     + (f'锚点像素 ({e["anchor"][0]}, {e["anchor"][1]})。' if anc else '')
                     + '透明底、只用铁水 8 档颜色、画在光照上面。'
                     + (f'质检报第 {bad} 帧：小洞是溅开的铁水珠之间、往下滴的铁水和流之间 1 格的空当（落点水花那张是一圈圈涟漪之间的空当），散点 / 断块是溅出去的铁水珠、火星和往下滴的铁水，「没描边」是特效本来不描，都是故意的。' if bad else '')
                     + '2026-11-29 Jacky：「在这些平台的边缘有这种不同角度的动画，并且这些铁水流到铁水湖当中的时候，也应该溅一点水花」。'
                     '做法：真游戏截图缩回美术像素当底图，PixelLab 局部重绘只在那一条画铁水，抠出它画的格子，再出逐帧。见 tools/art/px_edge_pour.py')
        entries.append(e)
        print(eid, w, '×', h, len(fs), '帧', e['origin'], '质检报', bad)
    K.set_entries(entries)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    {'sketch': sketch, 'gen': gen, 'sheet': sheet, 'anim': anim, 'strip': strip_of, 'inpaint': inpaint, 'layer': layer_of, 'clean': clean, 'piece': piece, 'export': export}[cmd](*args)
