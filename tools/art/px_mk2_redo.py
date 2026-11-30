"""MK II 第二、三阶段重画的动作和护甲叠图（2026-11-30，Jacky 看过定型静帧：「可以，出动作」）。

定型静帧：二阶段 _rig/gen_mk2_torso_9701_3（168 画布）、三阶段 _rig/gen_mk2_core_9701_1（128 画布），出自 px_rig_gen.py。
不建 PixelLab 角色（会把俯角拉回 20°）：一张图直接 animate-pixminimax（第 0 帧 = 原图，drift 0 把颜色锁回第 0 帧）。

二阶段的 4 片护甲（锻造室要的：左肩甲、右肩甲、胸甲、背甲，碎一片露出底下发绿的管线）：
  1. 按图里本来的黑描边分块（亮度 < 50 当描边），四个种子点各取一块、补满块里的洞、带上外面一圈描边 = 每片护甲的范围（只是选区，不改像素）。
  2. inpaint-v3 把四片的范围重画成「护甲被扯掉、露出发绿的管线和炉心光」= 拆光的底图。
  3. 动作用拆光的底图出；护甲片 = 定型图里那几块的原像素，逐帧找底下那块挪到哪就贴在哪（同 px_mk2_export.export_plates）。

    python tools/art/px_mk2_redo.py masks                  → raw/.../mk2_redo/_plates.png（四片的范围，看对不对）
    python tools/art/px_mk2_redo.py strip [种子 ...]        → strip_<种子>.png（拆光的底图；inpaint-v3 一次约 10 次）
    python tools/art/px_mk2_redo.py anim <图> <动作> [种子] [帧数]   → anim_<图>_<动作>_<种子>/NN.png（pixminimax，drift 0）
    python tools/art/px_mk2_redo.py sheet <文件夹 ...>      → 逐帧排一行看

钥匙只从环境变量读（pixellab.py）；每次花次数记进 usage.jsonl。
"""
import base64
import io
import json
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RIG = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / '_rig'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'mk2_redo'
TORSO = RIG / 'gen_mk2_torso_9701_3.png'
CORE = RIG / 'gen_mk2_core_9701_1.png'
DARK = 50
# 四片护甲：编号顺序 = 代码里的 plate1..4。每片用几个种子点（美术像素，168 画布）取描边围起来的块
# 朝右前的躯干：图左边那块大圆肩甲、右上那块肩甲（带它内侧那条黄铜边）、绿窗下面那块前护板（带左边那条箍）、顶上两根烟囱前面的舱盖
PLATES = [
    ('左肩甲', [(60, 74), (56, 84)]),
    ('右肩甲', [(121, 59), (113, 67)]),
    ('胸甲', [(87, 99), (72, 98)]),
    ('背甲', [(89, 57)]),
]


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return base64.b64encode(b.getvalue()).decode()


def _label(m):
    h, w = m.shape
    lab = np.zeros((h, w), int)
    n = 0
    for y0, x0 in zip(*np.nonzero(m)):
        if lab[y0, x0]:
            continue
        n += 1
        lab[y0, x0] = n
        q = deque([(y0, x0)])
        while q:
            y, x = q.popleft()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = n
                    q.append((ny, nx))
    return lab


def _fill_holes(m):
    h, w = m.shape
    out = np.zeros_like(m)
    q = deque((y, x) for y in range(h) for x in range(w) if (y in (0, h - 1) or x in (0, w - 1)) and not m[y, x])
    for y, x in q:
        out[y, x] = True
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and not m[ny, nx] and not out[ny, nx]:
                out[ny, nx] = True
                q.append((ny, nx))
    return ~out


def _dilate(m):
    o = m.copy()
    h, w = m.shape
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            s = np.zeros_like(m)
            s[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = m[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
            o |= s
    return o


def plate_masks(src=TORSO):
    a = np.asarray(Image.open(src).convert('RGBA')).astype(int)
    op = a[..., 3] > 0
    lum = (a[..., 0] * 299 + a[..., 1] * 587 + a[..., 2] * 114) / 1000
    dark = op & (lum < DARK)
    lab = _label(op & ~dark)
    out = []
    for name, seeds in PLATES:
        m = np.isin(lab, [lab[y, x] for x, y in seeds if lab[y, x]])
        m = _fill_holes(m) & op
        m |= _dilate(m) & dark          # 外面那圈描边跟着护甲走
        out.append(m)
    # 两片挨着时描边只归一片（编号小的）
    for i in range(len(out)):
        for j in range(i):
            out[i] &= ~out[j]
    return out


def masks():
    OUT.mkdir(parents=True, exist_ok=True)
    a = Image.open(TORSO).convert('RGBA')
    ms = plate_masks()
    cols = [(255, 80, 80), (80, 160, 255), (255, 220, 60), (120, 255, 120)]
    k = 5
    bg = Image.new('RGBA', a.size, (70, 74, 90, 255))
    bg.alpha_composite(a)
    over = np.asarray(bg).copy()
    for m, c in zip(ms, cols):
        over[m, :3] = (over[m, :3] * 0.35 + np.array(c) * 0.65).astype(np.uint8)
    W = a.width * k
    sheet = Image.new('RGB', (W * 2 + 30, a.height * k + 60), (24, 24, 30))
    sheet.paste(bg.convert('RGB').resize((W, a.height * k), Image.NEAREST), (10, 50))
    sheet.paste(Image.fromarray(over).convert('RGB').resize((W, a.height * k), Image.NEAREST), (W + 20, 50))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype('msyh.ttc', 26)
    d.text((10, 10), '定型图', fill=(240, 230, 210), font=f)
    d.text((W + 20, 10), '四片护甲：红 左肩甲 / 蓝 右肩甲 / 黄 胸甲 / 绿 背甲', fill=(240, 230, 210), font=f)
    sheet.save(OUT / '_plates.png')
    print('四片格数', [(n, int(m.sum())) for (n, _), m in zip(PLATES, ms)], '→', OUT / '_plates.png')


STRIP_DESC = ('the riveted brass armor plates are torn off here: underneath, a dark iron frame with exposed glowing toxic green pipes, '
              'bundled cables and bright green furnace light shining out, ragged torn metal edges with broken rivets around it. '
              'Same rusty iron robot, same camera angle seen from high above, crisp pixel art, single color black outline')


def strip(*seeds):
    OUT.mkdir(parents=True, exist_ok=True)
    a = Image.open(TORSO).convert('RGBA')
    union = np.zeros(a.size[::-1], bool)
    for m in plate_masks():
        union |= m
    mask = Image.fromarray(np.where(union, 255, 0).astype(np.uint8)).convert('RGB')
    mask.save(OUT / '_strip_mask.png')
    w, h = a.size
    for seed in seeds or ('9711',):
        body = {'description': STRIP_DESC, 'seed': int(seed), 'crop_to_mask': True, 'no_background': True,
                'inpainting_image': {'image': {'type': 'base64', 'base64': b64(a)}, 'size': {'width': w, 'height': h}},
                'mask_image': {'image': {'type': 'base64', 'base64': b64(mask)}, 'size': {'width': w, 'height': h}}}
        before = P.generations_left()
        r = P.call('POST', '/inpaint-v3', body, timeout=300)
        res = P.wait_job(r['background_job_id'], quiet=True) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
        lr = res.get('last_response') or {}
        imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
        P.log_usage('/inpaint-v3', {'seed': int(seed)}, {'images': len(imgs)}, 'MK II 二阶段拆光护甲的底图')
        print('拆光', seed, len(imgs), '张；余额', before, '→', P.generations_left(), flush=True)
        for i, img in enumerate(imgs):
            data = img.get('base64') if isinstance(img, dict) else img
            o = Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')
            if o.size != a.size:
                print('  尺寸不同', o.size)
                o.save(OUT / f'strip_{seed}_{i}_raw.png')
                continue
            # 掩码外原样用定型图，掩码里用模型画的
            A = np.asarray(a).copy()
            O = np.asarray(o)
            A[union] = O[union]
            Image.fromarray(A).save(OUT / f'strip_{seed}_{i}.png')


CLEAN_DESC = ('two or three thick dark broken cables dragging on the ground behind the short jointed legs of the heavy robot, each cable '
              'one solid separate strand with a dark outline, crisp pixel art')


# 洞外扩 3 格的小掩码，模型照着周围继续画细线、洞还在（9731 / 9732：29 → 19 / 17）。改成把整团拖地的细管线框起来重画成两三根粗的
CLEAN_BOXES = [(96, 115, 137, 143), (82, 143, 90, 151), (52, 117, 60, 124), (121, 75, 128, 85)]   # x0, y0, x1, y1（不含）


# 第二遍（9733 之后）：剩下左腿边 2 格、中间那只脚尖 2×2 两个洞、粗电缆尾巴断开的 4 格。透明的洞 no_background 时模型当背景留着，第二遍关掉
CLEAN2_BOXES = [(52, 117, 60, 124), (82, 143, 90, 151), (114, 138, 125, 150)]
CLEAN2_DESC = ('solid dark iron robot leg foot and thick dark cable ends lying on the ground, filled solid with a dark outline, crisp pixel art')


def clean2(src='clean_9733_0', *seeds):
    """关掉 no_background（9735）模型把洞填成白色背景块，不能用。改成：送进去的图里洞先垫一格深色当提示（只是给模型看的输入），
    no_background 照开，掩码里的像素全用模型画的。"""
    global CLEAN_BOXES, CLEAN_DESC
    CLEAN_BOXES, CLEAN_DESC = CLEAN2_BOXES, CLEAN2_DESC
    clean(src, *seeds, hint=True)


# 第三遍（9736 之后）：出动作时两只脚边的灰烟飘成散点、两侧垂下的细管线夹出小洞（爬行 9741 每帧 1–7 洞、1–2 散点）。
# 把这四处重画：脚尖干净落地、侧面管线粗而实
CLEAN3_BOXES = [(44, 84, 63, 101), (61, 131, 73, 141), (114, 76, 131, 97), (133, 119, 149, 129)]
CLEAN3_DESC = ('the short jointed iron legs of the heavy robot planted on the ground with clean dark metal tips, a few thick solid dark '
               'cables hanging close against the sides of the round iron body, crisp pixel art with a dark outline')


def clean3(src='clean_9736_0', *seeds):
    global CLEAN_BOXES, CLEAN_DESC
    CLEAN_BOXES, CLEAN_DESC = CLEAN3_BOXES, CLEAN3_DESC
    clean(src, *seeds)


def cleancore(*seeds):
    """三阶段炉心定型图 1 格封闭小洞（91, 54）：洞外扩 3 格，洞先垫深色当提示，局部重画 → clean_<种子>_0.png"""
    global CLEAN_BOXES, CLEAN_DESC
    CLEAN_BOXES = [(87, 50, 96, 59)]
    CLEAN_DESC = ('red-hot bent broken iron rib wrapped around a glowing green glass reactor tank, solid metal with a dark outline, '
                  'crisp pixel art')
    clean(CORE, *seeds, hint=True)


def clean(src='strip_9711_0', *seeds, nobg=True, hint=False):
    """底图自带的封闭小洞（底下那团细管线挨太近夹出来的 1 格缝）：洞外扩 3 格当掩码，inpaint-v3 把那几处管线重画（不手补）。
    → clean_<种子>_0.png，打印重画后还剩几格小洞"""
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    src = Path(src) if Path(src).exists() else OUT / f'{src}.png'
    a = Image.open(src).convert('RGBA')
    r, marks = Q.check(a)
    m = np.zeros(a.size[::-1], bool)
    for x0, y0, x1, y1 in CLEAN_BOXES:
        m[y0:y1, x0:x1] = True
    mask = Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).convert('RGB')
    w, h = a.size
    send = a
    if hint:
        s = np.asarray(a).copy()
        for x, y in marks.get('hole', []):
            s[y, x] = (34, 22, 20, 255)
        send = Image.fromarray(s)
    for seed in seeds or ('9731',):
        body = {'description': CLEAN_DESC, 'seed': int(seed), 'crop_to_mask': True, 'no_background': nobg,
                'inpainting_image': {'image': {'type': 'base64', 'base64': b64(send)}, 'size': {'width': w, 'height': h}},
                'mask_image': {'image': {'type': 'base64', 'base64': b64(mask)}, 'size': {'width': w, 'height': h}}}
        before = P.generations_left()
        r0 = P.call('POST', '/inpaint-v3', body, timeout=300)
        res = P.wait_job(r0['background_job_id'], quiet=True) if 'background_job_id' in r0 else {'last_response': r0, 'status': 'completed'}
        lr = res.get('last_response') or {}
        imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
        P.log_usage('/inpaint-v3', {'seed': int(seed)}, {'images': len(imgs)}, 'MK II 二阶段底图：底下管线的封闭小洞重画')
        for i, img in enumerate(imgs):
            data = img.get('base64') if isinstance(img, dict) else img
            o = np.asarray(Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA'))
            A = np.asarray(a).copy()
            A[m] = o[m]
            out = Image.fromarray(A)
            out.save(OUT / f'clean_{seed}_{i}.png')
            rr, _ = Q.check(out)
            print('重画管线', seed, i, '小洞', r['small_holes'], '→', rr['small_holes'], '散点', rr['strays'], '断块', rr['parts'],
                  '；余额', before, '→', P.generations_left(), flush=True)


# ———————————————————————————— 出动作 ————————————————————————————
STRIPPED = OUT / 'strip_9711_0.png'      # 拆光的底图：四个洞里露出亮绿管线（9712 绿太淡，看不出是洞）
SUBJECT = {
    'torso': ('the heavy round rusty iron upper body of a giant steam walker robot with its legs blown off, crawling low on six short '
              'jointed spider legs, a round green glass window on its chest, two exhaust chimneys on its back, torn armor holes showing '
              'glowing green pipes, broken cables hanging under it'),
    'core': ('a toxic green glowing reactor tank torn out of a giant robot: an upright glass tank of bubbling green liquid with a brass '
             'lid, wrapped in red-hot bent broken iron ribs, broken pipes trailing on the ground'),
}
_SAME = ' The body keeps the same size, the same shape and the same camera angle, seen from high above.'
MOTION = {
    'crawl': ('crawls steadily forward to the right like a heavy spider: its six short jointed legs step in alternating sets, lifting '
              'and planting their feet, the heavy round iron body stays low and bobs slightly up and down, the hanging cables sway.' + _SAME),
    'dash': ('scuttles forward very fast to the right: the heavy round iron body presses down low close to the ground and leans forward, '
             'all six short legs scrabble in quick fast steps, the hanging cables whip backwards.' + _SAME),
    'fire': ('braces and fires: the six legs plant wide, the heavy round body rears its front up a little, the two chimneys on its back '
             'blast big puffs of bright orange fire, the green chest window and the green light in the torn armor holes flare brighter, '
             'then it settles back down into the starting pose.' + _SAME),
    'idle': ('the toxic green liquid inside the glass tank churns and bubbles, the green glow pulses softly brighter and dimmer, the '
             'red-hot bent ribs glow and flicker, everything stays in place.' + _SAME),
    'charge': ('charges up an attack: the toxic green light inside the tank grows much brighter and stronger, bright toxic green light '
               'leaks out between the bent ribs as green rays, the ribs glow hotter, then it calms back to the starting look. The light '
               'stays toxic green.' + _SAME),
    # 9801 / 9803 罐子整个闪白、9802 闪黄（锻造室要的是「绿，不要变白」）：改成只说绿得更浓
    'charge2': ('charges up an attack: the liquid in the glass tank glows a deeper, more intense and saturated toxic green, thin rays of '
                'toxic green light shine out through the gaps between the bent ribs, the ribs glow a little hotter, then it calms back to '
                'the starting look. The liquid stays deep toxic green the whole time, like green neon.' + _SAME),
    'death': ('is defeated: the glass tank cracks open, the green light flickers and goes dark, green liquid spills out, the red-hot ribs '
              'cool down to dark iron and sag, everything collapses into a low heap of dark scrap iron and broken glass on the ground, '
              'a little smoke rises.' + _SAME),
}


def _path(src):
    return Path(src) if Path(src).exists() else (OUT / f'{src}.png' if (OUT / f'{src}.png').exists() else RIG / f'{src}.png')


def anim(src, motion, seed='9721', frames='8', last=None):
    """一张图直接出动作：/animate-pixminimax，第 0 帧 = 原图，drift 0。→ OUT/anim_<图>_<动作>_<种子>/NN.png
    last：尾帧（循环动作给同一张图 = 'same'：最后一帧回到第 0 帧，首尾接得上；只从第 0 帧出的话爬着爬着姿势就跑了）"""
    import px_rig_gen as G
    src = _path(src)
    who = 'core' if 'core' in src.stem else 'torso'
    im = Image.open(src).convert('RGBA')
    body = {'first_frame': {'type': 'base64', 'base64': b64(im)}, 'description': MOTION[motion], 'frame_count': int(frames),
            'seed': int(seed), 'no_background': True, 'subject_description': SUBJECT[who],
            'initial_pose': 'crawling to the right' if who == 'torso' else 'standing still',
            'view': 'high top-down', 'direction': 'east', 'drift_threshold': 0.0}
    if last:
        body['last_frame'] = {'type': 'base64', 'base64': b64(im if last == 'same' else Image.open(_path(last)).convert('RGBA'))}
    before = P.generations_left()
    ims = G._run('/animate-pixminimax', body, f'MK II 重画 {src.stem} {motion}')
    d = OUT / (f'anim_{src.stem}_{motion}_{seed}' + ('_loop' if last == 'same' else ('_to' if last else '')))
    d.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(ims):
        f.save(d / f'{i:02d}.png')
    print(src.stem, motion, seed, len(ims), '帧 →', d.name, '；余额', before, '→', P.generations_left(), flush=True)


def sheet(*folders, k='3', crop=None):
    """每个文件夹一行：逐帧排开（放大 k 倍，灰底），左边写名字。→ OUT/_sheet.png"""
    import px_forge_enemies_export as FX
    k = int(k)
    rows = []
    for fd in folders:
        d = Path(fd) if Path(fd).exists() else OUT / fd
        fr = [Image.open(f).convert('RGBA') for f in sorted(d.glob('*.png'))]
        oks = [FX.strict_ok(f) for f in fr]
        if crop:
            fr = [f.crop(crop) for f in fr]
        rows.append((d.name, fr, oks))
    cw = max(f.width for _, fr, _ in rows for f in fr) * k
    chh = max(f.height for _, fr, _ in rows for f in fr) * k
    W = 10 + max(len(fr) for _, fr, _ in rows) * (cw + 6)
    s = Image.new('RGB', (W, len(rows) * (chh + 40) + 10), (24, 24, 30))
    d = ImageDraw.Draw(s)
    f = ImageFont.truetype('msyh.ttc', 22)
    for r, (name, fr, oks) in enumerate(rows):
        y = 10 + r * (chh + 40)
        d.text((10, y), name, fill=(240, 230, 210), font=f)
        for i, (im, ok) in enumerate(zip(fr, oks)):
            bg = Image.new('RGBA', im.size, (70, 74, 90, 255))
            bg.alpha_composite(im)
            x = 10 + i * (cw + 6)
            s.paste(bg.convert('RGB').resize((im.width * k, im.height * k), Image.NEAREST), (x, y + 30))
            d.text((x + 4, y + 32), f'{i}', fill=(255, 255, 255) if ok else (255, 90, 90), font=f)
    s.save(OUT / '_sheet.png')
    print('→', OUT / '_sheet.png')


def qc(*folders):
    """导出时的样子（补亮边黑描边 + 锁色板）逐帧质检：每帧 (小洞, 散点, 断块)"""
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    import px_forge_enemies_export as FX
    import px_palette as PAL
    for fd in folders:
        d = Path(fd) if Path(fd).exists() else OUT / fd
        row = []
        for f in sorted(d.glob('*.png')):
            r, _ = Q.check(PAL.snap(FX.outline_light_edges(Image.open(f).convert('RGBA')), 'forge_molten'))
            row.append((r['small_holes'], r['strays'], r['parts']))
        print(d.name, ' '.join(f'{i}:{h}/{s}/{p}' for i, (h, s, p) in enumerate(row)), flush=True)


HOLD = ('stays exactly in this pose without moving: identical pose, identical size and identical position, crisp clean pixel art with '
        'a closed dark outline. Solid closed silhouette: legs, cables and everything join the body fully, with no tiny see-through gaps '
        'inside the outline.')


def _export_look(im):
    import px_forge_enemies_export as FX
    import px_palette as PAL
    out = PAL.snap(FX.outline_light_edges(im), 'forge_molten')
    if out.size != im.size:                      # 补边会四周各多 1 格；画布边上本来就是空的，裁回原画布，坐标对得上
        out = out.crop((1, 1, 1 + im.width, 1 + im.height))
    return out


# 2026-11-30 Jacky 看过冲刺的细缝（`MKII_二阶段动作_细缝要你定.png`）：「放行就可以了……没什么太大问题，可以过」。
# MK II 腿和电缆之间夹出来的 1–3 格封闭缝不再算坏帧；散点、断块照查（开火、炸毁放过断块）
HOLES_OK = True


def _ok(im, loose=False):
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    r, _ = Q.check(_export_look(im))
    return (HOLES_OK or r['small_holes'] == 0) and r['strays'] == 0 and (loose or r['parts'] == 0)


def fix(folder, kind='loop', tries='4', seed0='9800', only=''):
    """逐帧补（同 px_rig_gen.fixrig 的规矩，不改像素）：过不了导出质检的帧，用 pixminimax 首尾都给这一帧（hold，原姿势重画）
    或前一帧→后一帧（interp）重出 4 帧，挑「导出后过质检 + 整帧挪 ≤ 2 格后和原帧剪影 IoU ≥ 0.85、高宽变化 ≤ 8%、颜色对得上」里最像原帧的。
    kind：loop = 首尾同图出的循环（用第 0 到倒数第 2 帧，最后一帧≈第 0 帧不用）；once = 不循环（开火、炸毁：从第 1 帧起都要）；
    loose = 不循环且放过断块（开火喷出去的火团、炸飞的碎片）。
    → <段>_fixed/NN.png + fix_log.json；候选存 <段>_fixcand/，下次先挑旧候选、不花次数。"""
    import px_rig_gen as G
    RD = G._RefCheck
    d = OUT / folder if (OUT / folder).exists() else Path(folder)
    fs = sorted(d.glob('*.png'))
    orig = [Image.open(f).convert('RGBA') for f in fs]
    frames = list(orig)
    loose = kind == 'loose'
    seq = list(range(1, len(fs) - 1)) if kind == 'loop' else list(range(1, len(fs)))
    who = 'core' if 'core' in d.name else 'torso'
    motion = next((m for m in MOTION if f'_{m}_' in d.name), 'crawl')
    candd = OUT / (d.name + '_fixcand')
    candd.mkdir(exist_ok=True)
    only = [int(v) for v in only.split(',')] if only else None
    ring = [0] + seq if kind == 'loop' else list(range(len(fs)))
    log = []
    for i in seq:
        if _ok(frames[i], loose) or (only is not None and i not in only):
            continue
        j = ring.index(i)
        prev = frames[ring[j - 1]]
        nxt = frames[ring[(j + 1) % len(ring)]] if (kind == 'loop' or j + 1 < len(ring)) else None

        def judge(paths):
            picks = []
            for pth in paths:
                cd = RD.fit_canvas(Image.open(pth).convert('RGBA'), orig[i].size)
                if cd is None:
                    continue
                cd2, sh = RD.align_to(cd, orig[i])
                if _ok(cd2, loose) and RD.ref_ok(cd2, orig[i]):
                    picks.append((cd2, sh, pth.name))
            return max(picks, key=lambda q: RD._sim(q[0], orig[i])) if picks else None
        best = judge(sorted(candd.glob(f'{i:02d}_*.png')))
        hows = [h for h in ('hold', 'interp', 'hold', 'interp', 'hold', 'hold') if not (h == 'interp' and nxt is None)]
        spent = 0
        for k, how in enumerate(hows):
            if best is not None or spent >= int(tries):
                break
            sd = int(seed0) + i * 20 + k
            tag = f'{i:02d}_{how}_{sd}'
            if not sorted(candd.glob(f'{tag}_*.png')):
                st, en = (orig[i], orig[i]) if how == 'hold' else (prev, nxt)
                body = {'first_frame': {'type': 'base64', 'base64': b64(st)}, 'last_frame': {'type': 'base64', 'base64': b64(en)},
                        'frame_count': 4, 'seed': sd, 'no_background': True,
                        'description': HOLD if how == 'hold' else MOTION[motion], 'subject_description': SUBJECT[who],
                        'initial_pose': 'in the middle of the motion', 'view': 'high top-down', 'direction': 'east', 'drift_threshold': 0.0}
                ims = G._run('/animate-pixminimax', body, f'MK II 重画补帧 {d.name} 第 {i} 帧 {how}')
                spent += 1
                for q, im in enumerate(ims[1:-1] if how == 'hold' else ims[1:-1], 1):    # 头尾是交上去的那两张
                    im.save(candd / f'{tag}_{q}.png')
            best = judge(sorted(candd.glob(f'{tag}_*.png')))
        if best is not None:
            frames[i] = best[0]
            iou = RD.ref_metrics(best[0], orig[i])[0]
            log.append({'frame': i, 'ok': True, 'cand': best[2], 'shift': best[1], 'iou': round(iou, 3), 'spent': spent})
            print(f'  第 {i} 帧：补上了（{best[2]}，IoU {iou:.2f}）', flush=True)
        else:
            log.append({'frame': i, 'ok': False, 'spent': spent})
            print(f'  第 {i} 帧：没补上（花了 {spent} 次）', flush=True)
    outd = OUT / (d.name + '_fixed')
    outd.mkdir(exist_ok=True)
    for k, f in enumerate(frames):
        f.save(outd / f'{k:02d}.png')
    (outd / 'fix_log.json').write_text(json.dumps({'src': d.name, 'kind': kind, 'log': log}, ensure_ascii=False, indent=1), encoding='utf-8')
    bad = [i for i in seq if not _ok(frames[i], loose)]
    print(d.name, '结果：', len(seq) - len(bad), '/', len(seq), '帧过关，坏帧', bad, '；余额', P.generations_left(), flush=True)


HOLE_DESC = ('solid dark iron jointed legs, thick dark cables and riveted rusty iron hull of a heavy robot, every part filled solid and '
             'joined together with a dark outline, crisp pixel art')


def holefix(folder, frames, seed='10500', pad='2', loose='0'):
    """整帧重画补不上的帧（腿细、管线多，几乎每次重画交叉处都夹出 1–3 格透明缝）：几帧横着拼成一张，只在每个小洞 / 散点
    周围 pad 格的范围让 inpaint-v3 局部重画（洞先垫深色当提示），一次修几帧。掩码外原样，掩码里全用模型画的。
    → <段>_holefix/NN.png（没动的帧原样拷过去），打印每帧修完的质检"""
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    d = OUT / folder if (OUT / folder).exists() else Path(folder)
    outd = OUT / (d.name + '_holefix')
    outd.mkdir(exist_ok=True)
    fs = sorted(d.glob('*.png'))
    for f in fs:
        if not (outd / f.name).exists():
            Image.open(f).save(outd / f.name)
    idx = [int(v) for v in frames.split(',')]
    ims = [Image.open(outd / f'{i:02d}.png').convert('RGBA') for i in idx]
    w, h = ims[0].size
    cols = max(1, 512 // w)                     # inpaint-v3 最大 512×512：168 的格子一张最多 3×3 = 9 帧
    rows = (len(ims) + cols - 1) // cols
    W, H = w * min(cols, len(ims)), h * rows
    canvas = np.zeros((H, W, 4), np.uint8)
    hint = np.zeros((H, W, 4), np.uint8)
    m = np.zeros((H, W), bool)
    pd = int(pad)

    def at(k):
        return (k // cols) * h, (k % cols) * w
    for k, im in enumerate(ims):
        a = np.asarray(im)
        y0, x0 = at(k)
        canvas[y0:y0 + h, x0:x0 + w] = a
        s = a.copy()
        _, marks = Q.check(_export_look(im))
        pts = marks.get('hole', []) + marks.get('stray', []) + (marks.get('part', []) if loose == '0' else [])
        for x, y in marks.get('hole', []):
            s[y, x] = (34, 22, 20, 255)
        hint[y0:y0 + h, x0:x0 + w] = s
        for x, y in pts:
            m[y0 + max(0, y - pd):y0 + min(h, y + pd + 1), x0 + max(0, x - pd):x0 + min(w, x + pd + 1)] = True
    mask = Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).convert('RGB')
    body = {'description': HOLE_DESC, 'seed': int(seed), 'crop_to_mask': True, 'no_background': True,
            'inpainting_image': {'image': {'type': 'base64', 'base64': b64(Image.fromarray(hint))}, 'size': {'width': W, 'height': H}},
            'mask_image': {'image': {'type': 'base64', 'base64': b64(mask)}, 'size': {'width': W, 'height': H}}}
    before = P.generations_left()
    r0 = P.call('POST', '/inpaint-v3', body, timeout=300)
    res = P.wait_job(r0['background_job_id'], quiet=True) if 'background_job_id' in r0 else {'last_response': r0, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
    P.log_usage('/inpaint-v3', {'seed': int(seed), 'frames': frames}, {'images': len(imgs)}, f'MK II 重画：{d.name} 几帧的小洞局部重画')
    print('局部重画', d.name, frames, len(imgs), '张；余额', before, '→', P.generations_left(), flush=True)
    if not imgs:
        print(json.dumps(lr, ensure_ascii=False)[:300])
        return
    data = imgs[0].get('base64') if isinstance(imgs[0], dict) else imgs[0]
    o = np.asarray(Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA'))
    if o.shape[:2] != (H, W):
        print('  尺寸不同', o.shape)
        return
    out = canvas.copy()
    out[m] = o[m]
    for k, i in enumerate(idx):
        y0, x0 = at(k)
        fr = Image.fromarray(np.ascontiguousarray(out[y0:y0 + h, x0:x0 + w]))
        r, _ = Q.check(_export_look(fr))
        good = r['small_holes'] == 0 and r['strays'] == 0 and (loose != '0' or r['parts'] == 0)
        if good:
            fr.save(outd / f'{i:02d}.png')
        print(f'  第 {i} 帧：小洞 {r["small_holes"]} 散点 {r["strays"]} 断块 {r["parts"]}', '换上' if good else '没过，不换', flush=True)


# ———————————————————————————— 导出 ————————————————————————————
# 编号、帧率照锻造室的约定（锻造室-请美术-MKII二三阶段重画.md）；格子 = 出图的画布（二阶段 168、三阶段 128），各段同一个锚点，不挪位置。
# (编号, 文件夹, 用哪几帧, fps, 循环)
CLIPS_OUT = {
    'cockpit': [
        ('mk2_cockpit', 'final_crawl', list(range(8)), 14, True),
        ('mk2_cockpit_dash', 'anim_dashpose_9761_4_dash_9782_loop_fixed', list(range(8)), 18, True),
        # 开火 9762：第 0–2 帧和起始姿势一样不要；第 11 帧火星散成一把散点，跳过
        ('mk2_cockpit_fire', 'anim_clean_9751_0_fire_9762', [3, 4, 5, 6, 7, 8, 9, 10, 12], 12, False),
    ],
    'core': [
        # 待机 9802：第 2、3、5、7 帧肋骨边飘小火星（散点），各补了 4 次没补上，不再花；用干净的 0、1、4、6 四帧循环（同原来待机 4 帧），放慢当呼吸
        ('mk2_core', 'anim_gen_mk2_core_9701_1_idle_9802_loop_fixed', [0, 1, 4, 6], 6, True),
        # 蓄力 9812：升温 → 绿光从肋骨缝射出 → 最亮那下多停一拍 → 收回；第 4、5 帧射线散成一圈「+」字小闪光（散点），不用。罐子一直是绿的
        ('mk2_core_fire', 'anim_gen_mk2_core_9701_1_charge2_9812_loop_fixed', [1, 2, 3, 3, 6, 7], 12, False),
        # 炸毁 9802：第 3 帧有散点，抽掉（倒下可以抽帧）；最后停在塌成一堆、冒一缕烟
        ('mk2_core_death', 'anim_gen_mk2_core_9701_1_death_9802', [0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12], 10, False),
    ],
}
GLOW = ['#7cff4f', '#f08a2a', '#ffd27a']
PLATE_LABEL = ['左肩甲（图左边那块大圆肩甲）', '右肩甲（右上那块）', '胸甲（绿窗下面那块前护板）', '背甲（顶上烟囱前面的舱盖）']
ARTDIR = ROOT / 'public' / 'assets' / 'art' / 'bosses' / 'mk2'
CLIP_LABEL = {'mk2_cockpit': '爬（循环）', 'mk2_cockpit_dash': '冲刺（循环）', 'mk2_cockpit_fire': '放火箭弹 / 子弹扇射（两招共用）',
              'mk2_core': '待机（循环）', 'mk2_core_fire': '激光招出手前的蓄力', 'mk2_core_death': '内核被打爆（最后停在一堆残骸）'}


def _glow_mask(a):
    import px_palette as PAL
    m = np.zeros(a.shape[:2], bool)
    for h in GLOW:
        m |= (a[..., :3] == np.array(PAL.rgb(h), np.uint8)).all(-1) & (a[..., 3] > 0)
    return m


def _shift(m, dx, dy):
    h, w = m.shape
    o = np.zeros_like(m)
    o[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = m[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return o


def _offset(ref, fr, region, r=6, guess=(0, 0)):
    """ref 里 region 那块在 fr 里挪了多少（比颜色，不比发绿 / 铁水那些会变亮的格子）→ (dx, dy, 差多少)"""
    gl = _glow_mask(ref)
    region = region & ~gl & (ref[..., 3] > 0)
    ys, xs = np.nonzero(region)
    best = None
    for dy in range(guess[1] - r, guess[1] + r + 1):
        for dx in range(guess[0] - r, guess[0] + r + 1):
            y2, x2 = ys + dy, xs + dx
            ok = (y2 >= 0) & (y2 < fr.shape[0]) & (x2 >= 0) & (x2 < fr.shape[1])
            a = ref[ys[ok], xs[ok]].astype(int)
            b = fr[y2[ok], x2[ok]].astype(int)
            cost = np.where(b[:, 3] > 0, np.abs(a[:, :3] - b[:, :3]).sum(-1), 765).mean()
            if best is None or cost < best[2]:
                best = (dx, dy, cost)
    return best


def _strip(frames):
    h, w = frames[0].shape[:2]
    s = np.zeros((h, w * len(frames), 4), np.uint8)
    for i, f in enumerate(frames):
        s[:, i * w:(i + 1) * w] = f
    return Image.fromarray(s)


def _entry(eid, cell, n, fps, loop, foot, note):
    e = {'id': eid, 'type': 'spritesheet', 'path': f'art/bosses/mk2/{eid}.png', 'frameWidth': cell, 'frameHeight': cell,
         'frames': n, 'fps': fps, 'displayHeight': cell * 2, 'origin': [0.5, round(foot / cell, 4)], 'pixelArt': True,
         'status': 'sample', 'note': note}
    if not loop:
        e['loop'] = False
    return e


def export(dry=''):
    """二阶段 3 段 + 每段 4 片护甲 + 发光层（护甲底下那块不进主发光层，另出 holeN_glow）；三阶段 3 段 + 发光层。
    → public/assets/art/bosses/mk2/，manifest 只换这些编号。dry=1 只出到 OUT/_export/ 看，不进游戏"""
    import px_forge_enemies_export as FX
    import px_kit as K
    import px_palette as PAL
    outdir = OUT / '_export' if dry else ARTDIR
    outdir.mkdir(parents=True, exist_ok=True)
    entries, report = [], {}
    # —— 二阶段的护甲片：定型图上那四块的原像素 ——
    A = Image.open(TORSO).convert('RGBA')
    masks = plate_masks()
    plates = []
    for k, m in enumerate(masks):
        a = np.zeros((A.height, A.width, 4), np.uint8)
        a[m] = np.asarray(A)[m]
        im = PAL.snap(FX.outline_light_edges(Image.fromarray(a), light=72), 'forge_molten')
        if im.size != A.size:
            im = im.crop((1, 1, 1 + A.width, 1 + A.height))
        plates.append(np.asarray(im))
    plate_cov = [p[..., 3] > 0 for p in plates]
    ref = np.asarray(_export_look(Image.open(OUT / 'clean_9751_0.png').convert('RGBA')))
    # 护甲片是叠在身子上看的：右肩甲内侧那条黄铜边单拿出来和肩甲本体分成两块，叠上去贴着身子不悬空。所以查「底图 + 四片」叠起来的样子
    comp = Image.fromarray(ref)
    for p in plates:
        comp.alpha_composite(Image.fromarray(p))
    if not _ok(comp):
        raise SystemExit('底图叠上四片护甲没过质检')
    hull = (ref[..., 3] > 0) & (np.mgrid[0:ref.shape[0], 0:ref.shape[1]][0] < 108)    # 躯干（腿和拖地电缆不算，它们自己在动）
    for m in plate_cov:
        hull &= ~_dilate(m)
    for form, clips in CLIPS_OUT.items():
        looks = {}
        for eid, folder, idx, fps, loop in clips:
            fs = sorted((OUT / folder).glob('*.png'))
            looks[eid] = [np.asarray(_export_look(Image.open(fs[i]).convert('RGBA'))) for i in idx]
        cell = next(iter(looks.values()))[0].shape[0]
        base = looks[clips[0][0]][0]
        foot = int(np.nonzero((base[..., 3] > 0).any(1))[0].max()) + 1
        for eid, folder, idx, fps, loop in clips:
            frs = looks[eid]
            gl_main, holes, plate_strips = [], [[] for _ in plates], [[] for _ in plates]
            prev = None
            for f in frs:
                g = _glow_mask(f)
                cover = np.zeros(g.shape, bool)
                if form == 'cockpit':
                    # 每段第一帧大范围找（冲刺姿势身子比爬行抬高一截），后面每帧只在上一帧附近找：一下跳太远会找到别处（冲刺 9782 第 3–5 帧护甲重影）
                    dx, dy, c0 = _offset(ref, f, hull, r=12) if prev is None else _offset(ref, f, hull, r=3, guess=prev)
                    prev = (dx, dy)
                    report.setdefault(eid, []).append((dx, dy, round(float(c0), 1)))
                    for k, (p, pc) in enumerate(zip(plates, plate_cov)):
                        ddx, ddy, _ = _offset(ref, f, masks[k], r=1, guess=(dx, dy))
                        layer = Image.new('RGBA', (cell, cell))
                        layer.alpha_composite(Image.fromarray(p), (int(ddx), int(ddy)))
                        plate_strips[k].append(np.asarray(layer))
                        under = _dilate(_shift(pc, int(ddx), int(ddy)))
                        cover |= under
                        hg = np.zeros_like(f)
                        hg[g & under] = f[g & under]
                        holes[k].append(hg)
                gm = np.zeros_like(f)
                gm[g & ~cover] = f[g & ~cover]
                gl_main.append(gm)
            n = len(frs)
            what = '二阶段 = 步行机上半身贴地爬（护甲拆光的底图，护甲另叠）' if form == 'cockpit' else '三阶段 = 扯出来的毒绿炉心'
            _strip(frs).save(outdir / f'{eid}.png', optimize=True)
            e = _entry(eid, cell, n, fps, loop, foot,
                       f'MK II {what}：{CLIP_LABEL[eid]}，{n} 帧，朝右（3/4），往左时代码翻转。2026-11-30 重画（块面草图 + pixminimax）')
            entries.append(e)
            if any(x.any() for x in gl_main):
                _strip(gl_main).save(outdir / f'{eid}_glow.png', optimize=True)
                entries.append(dict(e, id=eid + '_glow', path=f'art/bosses/mk2/{eid}_glow.png',
                                    note=f'{eid} 的发光件（毒绿 / 铁水），叠在光照上面' +
                                    ('；护甲底下那几块不在这层（在 holeN_glow），免得透过护甲亮' if form == 'cockpit' else '')))
            for k in range(len(plates) if form == 'cockpit' else 0):
                pid = f'{eid}_plate{k + 1}'
                _strip(plate_strips[k]).save(outdir / f'{pid}.png', optimize=True)
                entries.append(dict(e, id=pid, path=f'art/bosses/mk2/{pid}.png',
                                    note=f'{eid} 的第 {k + 1} 片护甲：{PLATE_LABEL[k]}，和本体同格子同帧，碎了就不画'))
                hid = f'{eid}_hole{k + 1}_glow'
                _strip(holes[k]).save(outdir / f'{hid}.png', optimize=True)
                entries.append(dict(e, id=hid, path=f'art/bosses/mk2/{hid}.png',
                                    note=f'{eid} 第 {k + 1} 片护甲底下那个洞的发光（毒绿管线）：护甲碎了才画，叠在光照上面（新加的，代码要接）'))
        if form == 'cockpit':
            # 护甲中心：世界像素（2 倍），相对锚点（脚底那条线、格子中间），朝右时；用爬行第 0 帧
            f0 = looks['mk2_cockpit'][0]
            dx, dy, _ = _offset(ref, f0, hull)
            centers = []
            for m in masks:
                ys, xs = np.nonzero(m)
                centers.append([round((xs.mean() + dx - cell / 2) * 2), round((ys.mean() + dy - foot) * 2)])
            report['plateCenters'] = centers
        report[f'{form}_cell_foot'] = (cell, foot)
    if not dry:
        K.set_entries(entries)
    print('导出', len(entries), '条 →', outdir)
    for k, v in report.items():
        print(' ', k, v)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    globals()[cmd](*args)
