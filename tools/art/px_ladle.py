"""第二关开局的铁水桶（2026-11-29 Jacky 定：「开局就浇……玩家出生在铁水罐的下方……看着铁水浇下来」；长相照美术会话的提议，他回「可以」）。

粗铁链从画面上方垂下来，吊着一个大铸铁浇包（两边耳朵挂在吊环上、一个出铁嘴），满时口上冒红光和烟；
开局慢慢降到圆池正上方，慢慢倾斜，一股粗铁水流浇进圆池、落点溅火星；浇完回正、空桶被吊上去出画。

件：
  ladle   满桶 + 吊环 + 一小截链子（一张，128×128）           → 倾斜的逐帧从它出（animate-pixminimax，第 0 帧 = 原图）
  chain   一节能竖着无缝平铺的铁链（代码往上接到画面外）     → 从 ladle 的链子上切（只切不画）
  stream  浇下去的那股铁水流（竖着平铺，逐帧往下流）
  splash  落点：溅火星 + 一圈亮涟漪（循环）
  empty   空桶：桶里是黑的、冒一缕烟（从倾斜完的那一帧回正……用 ladle 重出一张空的）

    python tools/art/px_ladle.py gen <ladle|stream|splash|empty> [种子]
    python tools/art/px_ladle.py sheet <名字>
    python tools/art/px_ladle.py anim <名字> <候选序号> [种子]
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_forge_edge as E  # noqa: E402

ROOT = E.ROOT
ASSETS = E.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'ladle'
PAL = E.PAL + ['#4a1206', '#ffffff']

_SET = (' Medieval, hand-forged dark riveted iron with brass rivets, the same materials and rendering as the reference objects. '
        'No stripes, no painted markings, no text.')
JOBS = {
    # 名字: (宽, 高, 描边, 描述)
    'ladle': (128, 128, True,
              'one huge cast-iron foundry ladle hanging in the air, seen from above at a three-quarter top-down angle: we see its open round top as an ellipse '
              'and its front. A big round riveted iron bucket with a pouring lip on its right side, two round trunnions on its sides hooked into a heavy U-shaped '
              'iron bail; from the top of the bail a thick iron chain goes straight up and out of the top edge of the image. It is full to the brim with glowing '
              'orange molten iron, a little dark smoke rising. Nothing else, transparent background, 1-pixel black outline. Pixel art, clean flat shading.' + _SET),
    'empty': (128, 128, True,
              'one huge cast-iron foundry ladle hanging in the air, seen from above at a three-quarter top-down angle: we see its open round top as an ellipse '
              'and its front. A big round riveted iron bucket with a pouring lip on its right side, two round trunnions on its sides hooked into a heavy U-shaped '
              'iron bail; from the top of the bail a thick iron chain goes straight up and out of the top edge of the image. It is EMPTY: the inside is dark and '
              'sooty with a thin crust of cooled dark red iron at the bottom, one thin wisp of smoke. Nothing else, transparent background, 1-pixel black outline. '
              'Pixel art, clean flat shading.' + _SET),
    'stream': (32, 128, False,
               'one thick vertical stream of glowing molten iron falling straight down from the top edge of the image to the bottom edge, filling the whole '
               'height: a bright yellow-white core, orange sides, darker red edges, a few drips beside it. It runs off the top and the bottom edges so it can be '
               'stacked. Nothing else, transparent background, no outline. Pixel art, flat colors.'),
    # 9701 的 stream 是 32 宽、占满画布，比桶倒出来的那股（约 7 格）粗三四倍，接不上。桶下面的那段从倾斜动画自己的铁水流上切；
    # 这里另出一条 16 宽的，给「水渠从平台边往下流」和「沉下去的房间那边渠口往下流」用（渠的槽底 10 格宽）
    'spill': (16, 96, False,
              'one narrow vertical stream of glowing molten iron falling straight down from the top edge of the image to the bottom edge: about ten pixels '
              'wide in the middle of the image, a bright yellow core, orange sides, thin dark red edges, transparent on both sides. It runs off the top and '
              'the bottom edges so it can be stacked. Nothing else, transparent background, no outline. Pixel art, flat colors.'),
    'splash': (64, 48, False,
               'where a thick stream of molten iron lands in a pool of molten iron, seen from above at a three-quarter top-down angle: a bright splash crown '
               'of molten droplets, a few orange sparks flying out, a glowing ripple ring around it. Nothing else, transparent background, no outline. '
               'Pixel art, flat colors.'),
}
MOTION = {
    'ladle': 'the heavy ladle slowly tips over to the right on its trunnions until molten iron starts to pour out of its lip in a thick stream; '
             'the chain and the U-shaped bail stay still; the ladle does not move sideways',
    'spill': 'the molten iron keeps flowing straight down: bright streaks move downward along the narrow stream, the stream itself stays in place',
    'stream': 'the molten iron keeps flowing straight down: bright streaks and drips move downward along the stream, the stream itself stays in place',
    'pour': 'the tipped ladle keeps pouring steadily: the thick stream of molten iron flows down from its lip without stopping, bright streaks run down the stream and the molten surface in the ladle shimmers; the ladle, the bail and the chain do not move at all',
    'back': 'the stream of molten iron thins and stops, then the empty ladle slowly tips back upright on its trunnions; it is empty and dark inside now, a thin wisp of smoke rises from it; the chain and the bail stay still',
    'splash': 'the molten splash keeps bubbling: droplets jump up and fall back, sparks fly out and fade, the ripple ring expands and a new one appears',
}


def _refs(w, h):
    """套里已经定下来的两件：吊坩埚的小平台（坩埚的画法）、铁墩（铁的画法）。"""
    import px_mach_rig as R
    cr = Image.fromarray(R.cut(E.OUT / 'gen_islet_crucible_9802_1.png'))
    pi = Image.fromarray(R.cut(E.OUT / E.PICK['pier']))
    c = Image.new('RGBA', (max(w, 128), max(h, 128)), (0, 0, 0, 0))
    c.alpha_composite(cr, (4, c.height - cr.height - 2))
    c.alpha_composite(pi, (c.width - pi.width - 4, c.height - pi.height - 2))
    return c, cr


def gen(name, seed='9701'):
    OUT.mkdir(parents=True, exist_ok=True)
    w, h, outline, desc = JOBS[name]
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'target_palette': {'colors': PAL if name in ('ladle', 'empty') else ['#4a1206', '#7a1e08', '#c8481a', '#f08a2a', '#ffd27a', '#fff2c8'],
                               'name': 'ladle'}}
    if name in ('ladle', 'empty'):
        ref, st = _refs(w, h)
        body['reference_images'] = [{'image': E.b64(ref), 'size': {'width': ref.width, 'height': ref.height},
                                     'usage_description': 'two objects of the same set, already finished (a crucible on a crane, an iron pier): match their dark riveted '
                                                          'iron, brass rivets, glowing molten iron, camera angle and rendering. Ignore what objects they are'}]
        body['style_image'] = {'image': E.b64(st), 'size': {'width': st.width, 'height': st.height}}
        body['style_options'] = {'color_palette': False, 'outline': outline, 'detail': True, 'shading': True}
    before = P.generations_left()
    ims = E._v2(body, f'ladle_{name}_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def sheet(name):
    fs = sorted(OUT.glob(f'gen_{name}_*.png'), key=lambda p: (p.stem.rsplit('_', 2)[1], int(p.stem.rsplit('_', 1)[1])))
    if not fs:
        raise SystemExit('没有候选')
    import px_mach_rig as R
    import px_spire_export as X
    ims = [Image.open(f).convert('RGBA') for f in fs]
    z = 3 if ims[0].width >= 64 else 4
    cols = max(1, min(len(ims), 1600 // (ims[0].width * z + 12)))
    cw, ch = ims[0].width * z + 12, ims[0].height * z + 22
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new('RGBA', (cw * cols + 12, ch * rows + 12), (70, 74, 90, 255))
    d = ImageDraw.Draw(sh)
    for i, (f, im) in enumerate(zip(fs, ims)):
        x, y = 12 + (i % cols) * cw, 12 + (i // cols) * ch
        sh.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x, y))
        lab = f.stem.rsplit('_', 1)[1]
        if JOBS[name][2]:
            r = X.qc(R.cut(f))
            bad = [k[:5] for k in ('small_holes', 'strays', 'parts', 'no_outline') if r[k]]
            lab += ' ' + ('ok' if not bad else ','.join(bad))
        d.text((x, y + im.height * z + 4), lab, fill=(255, 255, 255))
    p = OUT / f'_sheet_{name}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size, len(ims), '张')


def anim(name, pick, seed='9711', frames='8', pad='10'):
    import px_mach_rig as R
    if name in ('back', 'pour'):                             # 浇完回正 / 一直在浇：从倾斜动画的最后一帧接着出（那一帧已经垫过边了，不再垫）
        c = Image.open(OUT / pick).convert('RGBA')
    else:
        src = sorted(OUT.glob(f'gen_{name}_*_{pick}.png'))[0]
        im = Image.open(src).convert('RGBA')
        q = int(pad)
        c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
        c.alpha_composite(im, (q, q))
    body = {'first_frame': R.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[name], 'subject_description': JOBS['ladle' if name in ('back', 'pour') else name][3][:220], 'view': 'high top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{name}_{Path(pick).stem.replace("/", "_")}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    P.log_usage('/animate-pixminimax', {'name': name, 'pick': pick, 'seed': int(seed)}, {'frames': len(imgs)}, f'铁水桶 {name} 动画')
    print('动画', len(imgs), '帧 →', out.relative_to(ROOT), '；余额', before, '→', P.generations_left(), '' if imgs else json.dumps(lr, ensure_ascii=False)[:200], flush=True)
    if imgs:
        fs = [Image.open(out / f'{i:02d}.png').convert('RGBA') for i in range(len(imgs))]
        z = 2 if fs[0].width > 100 else 3
        sh = Image.new('RGBA', (len(fs) * (fs[0].width * z + 6) + 6, fs[0].height * z + 12), (70, 74, 90, 255))
        for i, f in enumerate(fs):
            sh.alpha_composite(f.resize((f.width * z, f.height * z), Image.NEAREST), (6 + i * (f.width * z + 6), 6))
        sh.convert('RGB').save(OUT / f'_{out.name}.png')
        print('→', (OUT / f'_{out.name}.png').relative_to(ROOT))




# ───────────────────────── 导出 ─────────────────────────
# 桶的三段用同一个画布（按所有帧的外框裁），锚点 = 链子顶端的中间：代码把链子往上接到画面外，桶就挂在那一点下面
SEQ = {'tilt': ('anim_ladle_3_9711', list(range(0, 9))),      # 第 0 帧 = 满桶立着；慢慢倾斜、最后几帧开始倒
       'pour': ('anim_pour_08_9731', list(range(1, 9))),      # 一直在浇（循环）
       'back': ('anim_back_08_9721', list(range(1, 9)))}      # 铁水流变细、停，桶回正、空了、冒一缕烟
CHAIN = ('anim_ladle_3_9711', 0, 17, 7)                       # 链子：第 0 帧第 17 行起 7 行一节（量过，上下接得上）
SPILL = ('gen_spill_9701_2.png', 39, 28)                      # 细铁水流：第 39 行起 28 行一节（量过）
SPLASH = ('anim_splash_11_9721', list(range(1, 9)))


def _load(folder, i):
    import numpy as np
    a = np.asarray(Image.open(OUT / folder / f'{i:02d}.png').convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    return a


def export():
    import numpy as np
    import px_kit as K
    import px_spire_export as X
    art = ASSETS / 'art' / 'forge'
    entries = []
    frames = {k: [_load(f, i) for i in idx] for k, (f, idx) in SEQ.items()}
    allf = [f for fs in frames.values() for f in fs]
    ys, xs = np.where(np.any([f[..., 3] > 0 for f in allf], axis=0))
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    w, h = int(x1 - x0), int(y1 - y0)
    top = frames['tilt'][0][y0:y1, x0:x1]
    cxs = np.where(top[0, :, 3] > 0)[0]
    cx = (cxs.min() + cxs.max() + 1) / 2                     # 链子顶端的中间（列）
    note = {'tilt': '满桶从立着慢慢倾斜到开始倒铁水，播一遍；第 0 帧就是满桶立着（降下来的时候一直用这一帧）',
            'pour': '一直在浇：桶歪着、出铁嘴流下一股铁水、桶里的铁水面在闪；循环，浇多久就播多久',
            'back': '铁水流变细、停住，桶回正、里面空了、冒一缕烟；播一遍，最后一帧就是空桶（吊上去的时候一直用这一帧）'}
    for k, fs in frames.items():
        fs = [X.black_edge(X.snap(f[y0:y1, x0:x1], PAL)) for f in fs]
        for i, f in enumerate(fs):
            r = X.qc(f)
            if r['strays'] or r['parts']:
                print('  ', k, i, {q: v for q, v in r.items() if v}, '（铁水滴 / 烟会有散点，算正常）')
        Image.fromarray(np.concatenate(fs, axis=1)).save(art / f'forge_ladle_{k}.png')
        entries.append({'id': f'forge_px_ladle_{k}', 'type': 'spritesheet', 'path': f'art/forge/forge_ladle_{k}.png', 'frameWidth': w, 'frameHeight': h,
                        'frames': len(fs), 'fps': 8 if k != 'pour' else 10, 'loop': k == 'pour', 'displayHeight': h * 2,
                        'origin': [round(cx / w, 4), 0.0], 'pixelArt': True, 'status': 'sample',
                        'note': f'每帧 {w}×{h}，{len(fs)} 帧。第二关开局吊下来的铁水桶：{note[k]}。三段同一个画布，锚点 = 链子顶端的中间（往上接 forge_px_ladle_chain 到画面外）。'
                                '倾斜以后铁水流从桶嘴一直流到图的最底下一行：落点放在铁水流最下面（第 {h} 行附近、出铁嘴那一列），或者在下面接 forge_px_ladle_stream。'
                                '2026-11-29 Jacky：「开局就浇……玩家出生在铁水罐的下方……看着铁水浇下来」。做法见 tools/art/px_ladle.py'})
        print(entries[-1]['id'], w, '×', h, len(fs), '帧，锚点列', round(cx, 1))
    # 铁水流最下面一行的位置（给落点用）
    last = frames['pour'][0][y0:y1, x0:x1]
    ry = np.where(last[..., 3].any(1))[0].max()
    rxs = np.where(last[ry, :, 3] > 0)[0]
    print('  铁水流最下面：第', int(ry), '行，列', int(rxs.min()), '–', int(rxs.max()))
    entries[-2]['stream'] = {'x': int(rxs.min()), 'w': int(rxs.max() + 1 - rxs.min()), 'bottom': int(ry)}
    # 链子
    f, i, cy, L = CHAIN
    a = _load(f, i)
    cxs2 = np.where(a[cy:cy + L, :, 3].any(0))[0]
    ch = X.black_edge(a[cy:cy + L, cxs2.min():cxs2.max() + 1]) if False else a[cy:cy + L, cxs2.min():cxs2.max() + 1]
    Image.fromarray(ch).save(art / 'forge_ladle_chain.png')
    entries.append({'id': 'forge_px_ladle_chain', 'type': 'image', 'path': 'art/forge/forge_ladle_chain.png', 'width': int(ch.shape[1]), 'height': int(ch.shape[0]),
                    'displayHeight': int(ch.shape[0]) * 2, 'origin': [0.5, 1.0], 'pixelArt': True, 'status': 'sample', 'tile': 'y',
                    'note': f'{ch.shape[1]}×{ch.shape[0]} 像素。铁水桶的链子一节，竖着无缝平铺：从桶的锚点往上接到画面外（每节底边对上一节顶边）。从桶的图上切的（只切不画）'})
    print('forge_px_ladle_chain', ch.shape[1], '×', ch.shape[0])
    # 细铁水流（水渠从平台边往下流、沉下去的房间那边渠口往下流）
    fn, sy, L = SPILL
    s = np.asarray(Image.open(OUT / fn).convert('RGBA')).copy()
    s[..., 3] = np.where(s[..., 3] >= 128, 255, 0)
    s[s[..., 3] == 0] = 0
    sp = s[sy:sy + L]
    sxs = np.where(sp[..., 3].any(0))[0]
    sp = sp[:, sxs.min():sxs.max() + 1]
    Image.fromarray(sp).save(art / 'forge_spill.png')
    entries.append({'id': 'forge_px_spill', 'type': 'image', 'path': 'art/forge/forge_spill.png', 'width': int(sp.shape[1]), 'height': int(sp.shape[0]),
                    'displayHeight': int(sp.shape[0]) * 2, 'origin': [0.5, 0.0], 'pixelArt': True, 'status': 'sample', 'tile': 'y',
                    'note': f'{sp.shape[1]}×{sp.shape[0]} 像素。一股往下流的铁水，竖着无缝平铺（量过）：水渠流到平台边、沉下去的房间那边的渠口，从渠口往下接到铁水海。'
                            '宽度和水渠的槽底（10 格）加两边差不多。要它「流」：纹理往下滚（液体往下流，这里滚动是对的），或者两三个起点错开轮流用'})
    print('forge_px_spill', sp.shape[1], '×', sp.shape[0])
    # 落点溅火星
    sf, idx = SPLASH
    fs = [_load(sf, i) for i in idx]
    ys2, xs2 = np.where(np.any([f[..., 3] > 0 for f in fs], axis=0))
    fs = [f[ys2.min():ys2.max() + 1, xs2.min():xs2.max() + 1] for f in fs]
    Image.fromarray(np.concatenate(fs, axis=1)).save(art / 'forge_ladle_splash.png')
    sw, sh_ = fs[0].shape[1], fs[0].shape[0]
    entries.append({'id': 'forge_px_ladle_splash', 'type': 'spritesheet', 'path': 'art/forge/forge_ladle_splash.png', 'frameWidth': int(sw), 'frameHeight': int(sh_),
                    'frames': len(fs), 'fps': 12, 'loop': True, 'displayHeight': int(sh_) * 2, 'origin': [0.5, 0.75], 'pixelArt': True, 'status': 'sample',
                    'note': f'每帧 {sw}×{sh_}，{len(fs)} 帧循环。铁水浇进圆池的落点：一小截铁水流 + 溅起的铁水珠 + 一圈圈亮涟漪 + 火星。浇的时候放在铁水流的最下面；'
                            '也可以用在平台边往下流的那股铁水落进海里的地方。不受环境光压暗'})
    print('forge_px_ladle_splash', sw, '×', sh_, len(fs), '帧')
    K.set_entries(entries)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    {'gen': gen, 'sheet': sheet, 'anim': anim, 'export': export}[cmd](*args)
