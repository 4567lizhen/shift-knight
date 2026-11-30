"""铁人砸地、巨蛇毒液的攻击特效（2026-11-30 主线派活。Jacky：「他们的攻击特效现在就是最普通、最简陋的那种圆形的素材……需要从 Pixel Lab 重新出他们，
而且最好用代码的方式让他们的攻击就砸在地上的时候特别的和地形特别的融合……铁人砸地……给地面砸裂的那种感觉……巨蛇……毒液池最好能融入环境……」，
主线的方案他点头了：「可以，开始做」）。

要交的（美术像素；屏幕 ×2），按这个顺序交给主线：
  forge_px_slam_crack(+_glow)  铁人砸地的裂纹 4 帧 150×150，平贴地面、不描边、裂纹之间全透明；发光层只用这关铁水的 4 个色（主线逐色换成凉的做冷却）
  fx_px_metal_debris           碎钢片 + 铆钉螺母 16 帧 12×12
  fx_px_acid_puddle / _scar    毒液一摊 4 种形状 64×40（材质 = acid_px_full 同一套画法）+ 干了的焦痕
  fx_px_acid_glob(+_glow)      飞在空中的酸团 24×24 循环
  fx_px_acid_splash / _spray   酸团落地溅开 90×70；鼓包爆开 190×150

    python tools/art/px_impact_fx.py sketch crack          # 布局草图（不花次数）
    python tools/art/px_impact_fx.py gen crack [种子]       # generate-image-v2，一次 4 张
    python tools/art/px_impact_fx.py check crack           # 候选拼一张（垫锻造室地板）
"""
import base64
import io
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_mach_rig as MR  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'impact_fx'
REVIEW = ROOT / 'review' / '美术样张' / '攻击特效'

# 锻造室地面色板（px_forge_floor.FLOOR_PAL）+ 这关铁水的 4 个色（主线按这 4 个色逐格换成凉的做冷却，别的颜色换不了）
FLOOR_PAL = ['#14151b', '#1c1e26', '#262933', '#313541', '#3c4150', '#4b5160', '#5a6170', '#69707f', '#8c94a2',
             '#1e1517', '#33231f', '#4a3229', '#3d3a3a', '#575250', '#75706b', '#6e5528', '#97773a', '#c19d52']
MOLTEN = ['#7a1e08', '#c8481a', '#f08a2a', '#ffd27a']
SLAM = 150                       # 砸地裂纹的画布
SC = SLAM // 2
SLAM_R = 65                      # 裂纹最远伸到的半径（伤害圈 slamR 140 屏幕 = 70 格）


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def rgba(h, a=255):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


# ───────────────────────── 1 + 2 砸地裂纹 ─────────────────────────
def crack_sketch(seed=5):
    """裂纹布局草图（第三版。第一版的圆坑被画成两个发光的圆球、弯缝像触手；第二版中间那圈多边形被画成一只红眼睛、缝的末端是粗疙瘩）：
    十条直的折线缝从正中心往外，越往外越细、尖端 1 格；离中心 10–26 格之间两段绕圈的缝把中间切成一圈碎板，碎板靠圈里那条边左上半是亮线（翘起来迎光）；
    铁水的光只在靠里的缝正中一条细线，最亮的黄只在中心几格。缝之间全透明。"""
    rnd = random.Random(seed)
    im = Image.new('RGBA', (SLAM, SLAM), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    BLACK, PALE = rgba('#14151b'), rgba('#8c94a2')
    cracks = []
    k = 10
    for i in range(k):
        a = i / k * math.tau + rnd.uniform(-0.15, 0.15)
        L = rnd.uniform(46, SLAM_R) if i % 2 else rnd.uniform(56, SLAM_R)
        pts, r, a2 = [(SC + math.cos(a) * 2, SC + math.sin(a) * 2)], 2.0, a
        while r < L:
            r = min(L, r + rnd.uniform(9, 15))
            a2 += rnd.uniform(-0.2, 0.2)
            pts.append((SC + math.cos(a2) * r, SC + math.sin(a2) * r))
        cracks.append(pts)
        if rnd.random() < 0.5 and len(pts) > 3:
            p0 = pts[2]
            b = a2 + rnd.choice((-1, 1)) * rnd.uniform(0.5, 0.8)
            q = (p0[0] + math.cos(b) * 13, p0[1] + math.sin(b) * 13)
            cracks.append([p0, ((p0[0] + q[0]) / 2 + rnd.uniform(-2, 2), (p0[1] + q[1]) / 2 + rnd.uniform(-2, 2)), q])
    rings = []
    for R0, n_ in ((13, 7), (25, 9)):
        a0 = rnd.uniform(0, math.tau)
        arc = [(SC + math.cos(a0 + t * 0.32) * (R0 + rnd.uniform(-2, 2)), SC + math.sin(a0 + t * 0.32) * (R0 + rnd.uniform(-2, 2)) * 0.95)
               for t in range(n_ * 2)]
        rings.append(arc[:n_ + 3])
        rings.append(arc[n_ + 5:])

    def rr(p):
        return math.hypot(p[0] - SC, p[1] - SC)

    def stroke(pts, wfun, col):
        for q in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[q], pts[q + 1]
            n = max(1, int(math.hypot(x1 - x0, y1 - y0)))
            for t in range(n + 1):
                x, y = x0 + (x1 - x0) * t / n, y0 + (y1 - y0) * t / n
                w = wfun(math.hypot(x - SC, y - SC))
                if w <= 1:
                    d.point((round(x), round(y)), fill=col)
                else:
                    h = (w - 1) / 2
                    d.ellipse((x - h, y - h, x + h, y + h), fill=col)
    # 碎板翘起来的边：绕圈缝的里侧、左上半圈，一条亮线
    for arc in rings:
        hl = [(SC + (x - SC) * 0.86, SC + (y - SC) * 0.86) for x, y in arc]
        for q in range(len(hl) - 1):
            if (hl[q][0] - SC) + (hl[q][1] - SC) < 0:
                d.line([hl[q], hl[q + 1]], fill=PALE, width=1)
    taper = lambda r: max(1.0, 5.5 * (1 - r / (SLAM_R + 4)))           # noqa: E731
    for pts in cracks:
        stroke(pts, taper, BLACK)
    for arc in rings:
        stroke(arc, lambda r: 3 if r < 20 else 2, BLACK)
    for pts in cracks + rings:                                        # 缝里的铁水：靠里的缝正中一条细线
        stroke(pts, lambda r: 1, None) if False else None
        for q in range(len(pts) - 1):
            r = (rr(pts[q]) + rr(pts[q + 1])) / 2
            if r < 32:
                col = '#ffd27a' if r < 7 else '#f08a2a' if r < 16 else '#c8481a' if r < 24 else '#7a1e08'
                d.line([pts[q], pts[q + 1]], fill=rgba(col), width=1)
    d.ellipse((SC - 2, SC - 2, SC + 2, SC + 2), fill=rgba('#ffd27a'))
    return im


def deck_style():
    """画法参考：锻造室地面的一块钢板（128×96，带铆接压条）"""
    M = MR.manifest()
    e = M['forge_px_deck']
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    return sh.crop((0, 0, e['frameWidth'], e['frameHeight']))


DESC = {
    'crack': ('a riveted dark steel floor smashed by a heavy blow, seen straight from above, completely flat: straight jagged black cracks '
              'running outward from one impact point exactly like the shape reference, wide in the centre and tapering to hairline tips; near the '
              'centre two broken rings of cracks cut the steel into angular shards whose edges are bent upward with thin pale highlights; a thin '
              'line of molten orange iron glowing deep inside the inner cracks only, a tiny bright yellow spot at the impact point. Only the cracks, the dents and the torn edges themselves, nothing else, no '
              'floor plates, transparent background between the cracks, no outline around the image'),
}
REF_USE = {
    'crack': 'the exact layout, length and thickness of the cracks; everything between the cracks stays transparent',
}


def sketch(name='crack'):
    OUT.mkdir(parents=True, exist_ok=True)
    sk = crack_sketch()
    sk.save(OUT / f'{name}_sketch.png')
    bg = floor_bg(SLAM, SLAM)
    bg.alpha_composite(sk)
    big = Image.new('RGBA', (SLAM * 8 + 30, SLAM * 4 + 20), (40, 40, 48, 255))
    big.alpha_composite(sk.resize((SLAM * 4, SLAM * 4), Image.NEAREST), (10, 10))
    big.alpha_composite(bg.resize((SLAM * 4, SLAM * 4), Image.NEAREST), (SLAM * 4 + 20, 10))
    big.convert('RGB').save(OUT / f'_sketch_{name}.png')
    print('→', (OUT / f'_sketch_{name}.png').relative_to(ROOT))


def floor_bg(w, h, frame=0, x=0, y=0):
    """锻造室地面：forge_px_deck 铺两列两行（不打光，原色）"""
    M = MR.manifest()
    e = M['forge_px_deck']
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    fw, fh = e['frameWidth'], e['frameHeight']
    tiles = [sh.crop((i * fw, 0, (i + 1) * fw, fh)) for i in (frame, frame + 1, frame + 2, frame + 3)]
    big = Image.new('RGBA', (fw * 2, fh * 2))
    for k, t in enumerate(tiles):
        big.paste(t, ((k % 2) * fw, (k // 2) * fh))
    return big.crop((x, y, x + w, y + h))


def gen(name='crack', seed='9901'):
    sk = crack_sketch()
    st = deck_style()
    W_, H_ = sk.size
    body = {'description': DESC[name], 'image_size': {'width': W_, 'height': H_}, 'seed': int(seed), 'no_background': True,
            'reference_images': [{'image': b64(sk), 'size': {'width': W_, 'height': H_}, 'usage_description': REF_USE[name]}],
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True},
            'target_palette': {'colors': list(dict.fromkeys(['#000000'] + FLOOR_PAL + MOLTEN)), 'name': 'forge slam crack'}}
    before = P.generations_left()
    OUT.mkdir(parents=True, exist_ok=True)
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'{name} {seed} {jid}\n')
    res = MR.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    imgs = (res.get('last_response') or {}).get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{name}_{seed}_{i}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'name': name, 'seed': int(seed), 'size': [W_, H_], 'job': jid}, {'cost': cost, 'images': len(imgs)}, f'攻击特效 {name}')
    print(name, len(imgs), '张，花了', cost, '次（并行时不准），余额', round(P.generations_left(), 1), flush=True)


def check(name='crack', z=3):
    z = int(z)
    fs = sorted(OUT.glob(f'gen_{name}_*.png'))
    ims = [Image.open(f).convert('RGBA') for f in fs]
    w, h = ims[0].size
    cols = 4
    sh = Image.new('RGBA', ((w * z + 12) * cols + 12, ((h * z) * 2 + 40) * (-(-len(fs) // cols))), (30, 30, 36, 255))
    d = ImageDraw.Draw(sh)
    for i, (f, im) in enumerate(zip(fs, ims)):
        x, y = 12 + (i % cols) * (w * z + 12), (i // cols) * ((h * z) * 2 + 40)
        bg = floor_bg(w, h) if name == 'crack' else Image.new('RGBA', (w, h), (84, 79, 70, 255))
        bg.alpha_composite(im)
        sh.alpha_composite(bg.resize((w * z, h * z), Image.NEAREST), (x, y + 4))
        sh.alpha_composite(im.resize((w * z, h * z), Image.NEAREST), (x, y + 8 + h * z))
        d.text((x, y + h * z * 2 + 14), f.stem.replace(f'gen_{name}_', ''), fill=(255, 225, 150))
    sh.convert('RGB').save(OUT / f'_check_{name}.png')
    print('→', (OUT / f'_check_{name}.png').relative_to(ROOT), sh.size)


# ───────────────────────── 3 碎钢片 + 铆钉 ─────────────────────────
STEEL = ['#000000', '#14151b', '#1c1e26', '#262933', '#313541', '#3c4150', '#4b5160', '#5a6170', '#69707f', '#8c94a2', '#b1b8c3']


def gen_bits(seed='9911'):
    """碎钢片 / 铆钉：16×16 一批几十张候选。画法参考 = 现成的击杀碎片（vfx_px_debris 第 3 帧螺母），颜色锁锻造室地板钢板那几个蓝灰。"""
    M = MR.manifest()
    e = M['vfx_px_debris']
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    st = sh.crop((36, 0, 48, 12))
    body = {'description': ('one tiny piece of metal debris thrown up from a smashed steel floor, seen from a high 3/4 top-down view: either a '
                            'jagged torn shard of flat dark blue-grey steel plate with one bent edge catching pale light, or a round domed steel '
                            'rivet head, or a short steel bolt, or a hex nut. Small simple chunky shape, cold blue-grey steel, 1-pixel black '
                            'outline, no shadow, no floor, transparent background'),
            'image_size': {'width': 16, 'height': 16}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': False, 'shading': True},
            'target_palette': {'colors': STEEL, 'name': 'forge steel'}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'bits {seed} {jid}'+chr(10))
    res = MR.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    imgs = (res.get('last_response') or {}).get('images') or []
    d = OUT / f'bits_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'name': 'bits', 'seed': int(seed), 'size': [16, 16], 'job': jid}, {'cost': cost, 'images': len(imgs)}, '攻击特效 碎钢片铆钉')
    if imgs:
        import px_kit as K
        K.contact(d)
    print('碎钢片', len(imgs), '张，花了', cost, '次，余额', round(P.generations_left(), 1), flush=True)


# ───────────────────────── 4 毒液一摊 + 焦痕 ─────────────────────────
PUD_W, PUD_H = 72, 44                    # 一摊的主体约 52×26 = 判定圈（puddleR 52 屏幕 = 26 格，按 0.55 压扁）；四周留给小液滴、压暗那圈和焦痕


def gen_shapes(seed='9921'):
    """毒液一摊的形状：64×40 一批候选，只要剪影（材质用 acid_px_full 同一段代码 scene_gen.draw_acid 填）。"""
    body = {'description': ('one splash of green liquid spilled on a stone floor, seen from above and squashed flat like a shadow on the ground: '
                            'an irregular splattered puddle with rounded lobes, a few short splash tongues sticking out of its edge and one or two '
                            'small separate droplets near it, wider than tall, plain flat green, no outline, nothing else, transparent background'),
            'image_size': {'width': PUD_W, 'height': PUD_H}, 'seed': int(seed), 'no_background': True,
            'style_options': {'color_palette': False, 'outline': False, 'detail': False, 'shading': False},
            'target_palette': {'colors': ['#2b5e22', '#3d8f2a', '#5fd13a'], 'name': 'acid shape'}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'shapes {seed} {jid}' + chr(10))
    res = MR.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    imgs = (res.get('last_response') or {}).get('images') or []
    d = OUT / f'shapes_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'name': 'shapes', 'seed': int(seed), 'size': [PUD_W, PUD_H], 'job': jid}, {'cost': cost, 'images': len(imgs)}, '攻击特效 毒液形状')
    if imgs:
        import px_kit as K
        K.contact(d, z=3, cols=4)
    print('形状', len(imgs), '张，花了', cost, '次，余额', round(P.generations_left(), 1), flush=True)


SHAPES_DIR = 'shapes_9922'
PUDDLES = [9, 5, 11, 3]                  # 尖刺溅开 / 几瓣 / 圆鼓带小液滴 / 不规则
SCAR_GROW = 3                            # 焦痕比毒池大一圈：往外扩几格


def shape_mask(i):
    """PixelLab 出的剪影（alpha ≥ 128），整体挪到「最大那块的中心 = 画布正中」（落点就是锚点；只挪位置）"""
    import cv2
    a = np.asarray(Image.open(OUT / SHAPES_DIR / f'{i:02d}.png').convert('RGBA'))
    m = a[..., 3] >= 128
    n, lab, st, cen = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
    j = 1 + int(np.argmax(st[1:, 4]))
    dx, dy = int(round(PUD_W / 2 - 0.5 - cen[j][0])), int(round(PUD_H / 2 - 0.5 - cen[j][1]))
    return np.roll(m, (dy, dx), (0, 1))


def scar_mask(i):
    import cv2
    k = 2 * SCAR_GROW + 1
    return cv2.dilate(shape_mask(i).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))).astype(bool)


def puddle_img(i, seed=None):
    """毒液一摊：形状 = PixelLab 出的剪影；材质 = acid_px_full 的同一段代码（scene_gen.draw_acid：离岸近浅、往里越深越亮、
    岸边零星泡沫、液面亮纹）。底下垫一块地牢地面让岸边那几格透出石头的明暗（和原毒池一样）。
    岸上压暗那一圈（原毒池画进了地面，×0.7）在这里是半透明的黑（alpha 77 = 压暗到 0.7），叠在地面上效果一样。"""
    import cv2
    import scene_gen as S
    m = shape_mask(i)
    fl = np.asarray(Image.open(ASSETS / 'art' / 'tiles' / 'px' / 'floor_full.png').convert('RGBA'))
    ux, uy = 1500 + 97 * i % 600, 1560 + 61 * i % 400
    under = fl[uy:uy + PUD_H, ux:ux + PUD_W].copy()
    a = S.draw_acid(under, m, t=0, seed=1000 + i if seed is None else seed)
    out = np.zeros_like(a)
    out[m] = a[m]
    out[m, 3] = 255
    ring = cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & ~m
    out[ring] = (0, 0, 0, 77)
    return out


def scar_img(i):
    """焦痕 A 方案：代码在地上压暗一块（半透明的黑，往里越深越黑：边上 0.3、往里 0.45、中间 0.58），底下的石缝照样看得见；
    边上零星几格残绿（毒液色板的 #2b5e22，少数 #3d8f2a），中间零星几格烧黑的坑点。比毒池往外大 SCAR_GROW 格。"""
    import cv2
    import scene_gen as S
    m = scar_mask(i)
    acid = [S.rgb_arr(S.ACID)[k] for k in range(7)]
    depth = cv2.distanceTransform(np.pad(m, 1).astype(np.uint8), cv2.DIST_L2, 3)[1:-1, 1:-1]
    rng = np.random.default_rng(2000 + i)
    noise = rng.random(m.shape)
    out = np.zeros((PUD_H, PUD_W, 4), np.uint8)
    al = np.where(depth <= 1.5, 77, np.where(depth <= 4, 115, 148))
    out[m, 3] = al[m]
    rim = m & (depth <= 2) & (noise < 0.2)
    out[rim, :3] = acid[2]
    out[rim, 3] = 255
    rim2 = rim & (noise < 0.06)
    out[rim2, :3] = acid[3]
    pit = m & (depth > 3.5) & (noise > 0.965)
    out[pit] = (0x13, 0x0e, 0x0c, 255)
    return out


def gen_scar(shape=5, seed='9931'):
    """焦痕的 B 方案（拿来和代码压暗的 A 方案对比）：PixelLab 按毒池形状往外扩一圈的剪影画一块腐蚀焦痕。"""
    m = scar_mask(int(shape))
    ref = np.zeros((PUD_H, PUD_W, 4), np.uint8)
    ref[m] = (40, 36, 30, 255)
    ref = Image.fromarray(ref)
    fl = Image.open(ASSETS / 'art' / 'tiles' / 'px' / 'floor_full.png').convert('RGBA').crop((1500, 1560, 1564, 1624))
    body = {'description': ('a dark corrosion burn stain on a grey stone dungeon floor where a puddle of acid has dried up, seen from above and '
                            'squashed flat like a shadow: blackened, charred and pitted stone in exactly the shape of the reference, darkest in the '
                            'middle, a few faded dark green specks of residue along its edge, flat, no outline, nothing else, transparent background'),
            'image_size': {'width': PUD_W, 'height': PUD_H}, 'seed': int(seed), 'no_background': True,
            'reference_images': [{'image': b64(ref), 'size': {'width': PUD_W, 'height': PUD_H}, 'usage_description': 'the exact outline and size of the stain'}],
            'style_image': {'image': b64(fl), 'size': {'width': fl.width, 'height': fl.height}},
            'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True},
            'target_palette': {'colors': ['#000000', '#1e1517', '#33231f', '#3d3a3a', '#4e4a40', '#575250', '#655f52', '#13240f', '#1f3d1a', '#2b5e22'],
                               'name': 'acid scar'}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'scar {seed} {jid}' + chr(10))
    res = MR.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    imgs = (res.get('last_response') or {}).get('images') or []
    d = OUT / f'scar_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'name': 'scar', 'seed': int(seed), 'size': [PUD_W, PUD_H], 'job': jid}, {'cost': cost, 'images': len(imgs)}, '攻击特效 焦痕 B 方案')
    print('焦痕', len(imgs), '张，花了', cost, '次，余额', round(P.generations_left(), 1), flush=True)


# ───────────────────────── 5 飞行的酸团 / 6 溅开 ─────────────────────────
ACIDP = ['#13240f', '#1f3d1a', '#2b5e22', '#3d8f2a', '#5fd13a', '#7cff4f', '#c8ff9e']   # 和地上毒液同一条色板（同一种液体）
SMALL = {
    # 第一批（20 格、喂了炮弹当画法参考）全是梨子 / 叶子形、尖尾巴朝右上，方向一变就不对，而且比炮弹大一截 → 圆的液球、16 格、不喂参考
    # 第二批（16 格圆球）多数画成玻璃泡，下半圈空心（透明），实心的几张又整颗暗绿像弹珠 → 强调实心、亮绿黏液、有点疙瘩
    'glob': (16, True,
             'one lumpy ball of bright glowing toxic green slime flying through the air, seen from a high 3/4 top-down view: completely solid and '
             'filled, slightly irregular with one or two small bumps, bright green body, darker green shading only on its lower right edge, a tiny '
             'pale shine on its upper left, 1-pixel black outline. Not glass, not a bubble, no transparent parts, no tail. Nothing else, '
             'transparent background, pixel art, clean simple shading'),
}
MOTION = {
    'glob': 'the blob of liquid wobbles and squishes as it flies, its surface ripples, the drip at its bottom stretches, breaks off and a new drip forms',
}


def _v2(body, tag):
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'{tag} {jid}' + chr(10))
    res = MR.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    imgs = (res.get('last_response') or {}).get('images') or []
    ims = [Image.open(io.BytesIO(base64.b64decode(img.get('base64') if isinstance(img, dict) else img))) for img in imgs]
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'name': tag, 'job': jid}, {'cost': cost, 'images': len(ims)}, f'攻击特效 {tag}')
    print(tag, len(ims), '张，花了', cost, '次，余额', round(P.generations_left(), 1), flush=True)
    return ims


def gen_small(name, seed='9941'):
    n, outline, desc = SMALL[name]
    body = {'description': desc, 'image_size': {'width': n, 'height': n}, 'seed': int(seed), 'no_background': True,
            'style_options': {'color_palette': False, 'outline': outline, 'detail': True, 'shading': True},
            'target_palette': {'colors': ['#000000'] + ACIDP, 'name': 'acid'}}
    d = OUT / f'{name}_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    for i, im in enumerate(_v2(body, f'{name}_{seed}')):
        im.save(d / f'{i:02d}.png')
    import px_kit as K
    K.contact(d, z=5, cols=8)


def anim_small(name, folder, pick, seed='9951', frames='8', pad='8', loop='1', last=''):
    """逐帧动画（animate-pixminimax，第 0 帧 = 原图）；loop=1 时最后一帧也给原图，首尾接得上。"""
    src = OUT / folder / (f'{int(pick):02d}.png' if pick.isdigit() else pick)
    im = Image.open(src).convert('RGBA')
    q = int(pad)
    c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
    c.alpha_composite(im, (q, q))
    body = {'first_frame': b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[name], 'subject_description': (SMALL.get(name) or (0, 0, BIG[name.split('_')[0]][1]))[2][:220], 'view': 'high top-down', 'direction': 'south'}
    if loop == '1':
        body['last_frame'] = b64(c)
    elif last:
        lim = Image.open(OUT / folder / last).convert('RGBA')
        lc = Image.new('RGBA', c.size, (0, 0, 0, 0))
        lc.alpha_composite(lim, (q, q))
        body['last_frame'] = b64(lc)
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = MR.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{name}_{Path(pick).stem.rsplit("_", 1)[-1] if not pick.isdigit() else pick}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/animate-pixminimax', {'name': name, 'pick': pick, 'seed': int(seed), 'frames': int(frames)}, {'cost': cost, 'frames': len(imgs)}, f'攻击特效 {name} 动画')
    print('动画', len(imgs), '帧，花了', cost, '次 →', out.relative_to(ROOT), '' if imgs else json.dumps(lr, ensure_ascii=False)[:200], flush=True)
    if imgs:
        import px_kit as K
        K.contact(out, z=5, cols=len(imgs))


BIG = {
    'splash': ((90, 70),
               'a splash of bright toxic green acid where a glob of acid has just hit the ground, seen from a high 3/4 top-down view: a ring-shaped '
               'crown of liquid splashing up and outward around the impact point, small droplets flying outward in all directions, a flat splat of '
               'liquid spreading on the ground under it. Glowing toxic green liquid with darker green edges and pale green highlights, no black '
               'outline. Nothing else, transparent background, pixel art, clean simple shading'),
}
# 第一版按 190×150 出：一次只回 1 张（20 次），画成了带石盆的喷泉 / 一棵绿棕榈，盆叠在巨蛇身上会很怪 → 168×132 一次 4 张，导出时放进 190×150
BIG['spray'] = ((168, 132),
                'a blister full of toxic green acid bursting open at the moment it pops, seen from a high 3/4 top-down view: a ragged explosive spray '
                'of liquid shooting upward and outward from one point in a tall wide fan, thick globs and many droplets flying out in all directions. '
                'Glowing toxic green liquid with darker green edges and pale green highlights, no black outline. No ground, no basin, no fountain, '
                'no plant. Nothing else, transparent background, pixel art, clean simple shading')
MOTION.update({
    'spray': 'the column of liquid falls back down, the arcing globs land on the ground in a wide ring and splash, then the liquid soaks away '
             'until only a few small drops are left',
    'spray_rise': 'a small burst of liquid shoots up into a tall column and globs start flying outward from its top',
    'splash_rise': 'the low ring of liquid shoots up higher into a tall crown and small droplets fly up and outward from its tips',
    'splash': 'the crown of liquid collapses back down, the flying droplets arc outward and fall back down onto the ground, the liquid settles '
              'flat and soaks away until only a few tiny drops are left',
})


def gen_big(name, seed='9961'):
    (w, h), desc = BIG[name]
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True},
            'target_palette': {'colors': ACIDP, 'name': 'acid'}}
    for i, im in enumerate(_v2(body, f'{name}_{seed}')):
        im.save(OUT / f'gen_{name}_{seed}_{i}.png')


SPRAY_W, SPRAY_H = 192, 156          # 鼓包喷射的画布：落点（地上那一大圈的中心）在 SPRAY_BASE，往上留出喷起来的那一扇，往外留出半径 80 那圈（按 0.55 压扁）
SPRAY_BASE = (96, 110)


def _place(src, base_xy):
    """把一张图放进喷射的画布，让 base_xy（这张图里的落点）对到 SPRAY_BASE"""
    im = Image.open(OUT / src).convert('RGBA')
    c = Image.new('RGBA', (SPRAY_W, SPRAY_H), (0, 0, 0, 0))
    c.alpha_composite(im, (SPRAY_BASE[0] - base_xy[0], SPRAY_BASE[1] - base_xy[1])) if SPRAY_BASE[1] >= base_xy[1] else         c.paste(im.crop((0, base_xy[1] - SPRAY_BASE[1], im.width, im.height)), (SPRAY_BASE[0] - base_xy[0], 0), im.crop((0, base_xy[1] - SPRAY_BASE[1], im.width, im.height)))
    return c


def anim_spray(phase, seed='9991'):
    """rise：从溅开那张矮皇冠（gen_splash_9961_0，落点约 (42, 50)）冲到喷射关键帧（gen_spray_9982_0，落点 (84, 119)），4 帧；
    fall：从喷射关键帧往后落成一大圈，8 帧。都在 192×156 的画布里、落点对齐。"""
    key = _place('gen_spray_9982_0.png', (84, 119))
    if phase == 'rise':
        first, last, n, mo = _place('gen_splash_9961_0.png', (42, 50)), key, 4, MOTION['spray_rise']
    else:
        first, last, n, mo = key, None, 8, MOTION['spray']
    body = {'first_frame': b64(first), 'frame_count': n, 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': mo, 'subject_description': BIG['spray'][1][:220], 'view': 'high top-down', 'direction': 'south'}
    if last is not None:
        body['last_frame'] = b64(last)
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = MR.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_spray_{phase}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/animate-pixminimax', {'name': 'spray_' + phase, 'seed': int(seed), 'frames': n}, {'cost': cost, 'frames': len(imgs)}, '攻击特效 鼓包喷射 动画')
    print('喷射', phase, len(imgs), '帧，花了', cost, '次', '' if imgs else json.dumps(lr, ensure_ascii=False)[:300], flush=True)


# ───────────────────────── 导出 ─────────────────────────
PICK = dict(crack='gen_crack_9903_0.png')
CRACK_STEPS = (0.32, 0.56, 0.8, 9.0)    # 裂纹 4 帧各露到最远那条缝的几成（最后一帧全露）


def _load(name):
    a = np.asarray(Image.open(OUT / name).convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    return a


def _is(a, cols):
    m = np.zeros(a.shape[:2], bool)
    for c in cols:
        m |= (a[..., :3] == np.array(rgba(c)[:3], np.uint8)).all(-1)
    return m & (a[..., 3] > 0)


def crack_layers():
    """砸地裂纹：PixelLab 那张图去掉 1–3 格的零星散点；整张挪到砸点 = 画布正中（只挪位置，不改像素）。
    → (本体 4 帧, 发光 4 帧)。发光层 = 铁水 4 个色的像素；本体里这些格子换成缝底最暗的 #14151b（发光层画在上面盖住，
    主线把发光层冷却到看不见以后，剩下的就是一条凉了的黑缝）。按半径一圈圈露出来，不改像素。"""
    import cv2
    a = _load(PICK['crack'])
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 0).astype(np.uint8), 8)
    for j in range(1, n):
        if st[j, 4] <= 3:
            a[lab == j] = 0
    yel = _is(a, ['#ffd27a'])
    n, lab, st, cen = cv2.connectedComponentsWithStats(yel.astype(np.uint8), 8)
    j = 1 + int(np.argmax(st[1:, 4]))
    cx, cy = cen[j]
    dx, dy = int(round(SC - cx)), int(round(SC - cy))
    a = np.roll(a, (dy, dx), (0, 1))
    hot = _is(a, MOLTEN)
    body = a.copy()
    body[hot, :3] = rgba('#14151b')[:3]
    glow = np.zeros_like(a)
    glow[hot] = a[hot]
    yy, xx = np.mgrid[0:SLAM, 0:SLAM]
    rr = np.hypot(xx - SC, yy - SC)
    rmax = rr[a[..., 3] > 0].max()
    frames, glows = [], []
    for t in CRACK_STEPS:
        keep = rr <= t * rmax
        f, g = body.copy(), glow.copy()
        f[~keep] = 0
        g[~keep] = 0
        frames.append(f)
        glows.append(g)
    print('砸点挪了', (dx, dy), '最远', round(float(rmax), 1), '格；发光格', int(hot.sum()))
    return frames, glows, float(rmax)


def export_crack():
    import px_kit as K
    art = ASSETS / 'art' / 'forge'
    frames, glows, rmax = crack_layers()
    Image.fromarray(np.concatenate(frames, axis=1)).save(art / 'forge_slam_crack.png', optimize=True)
    Image.fromarray(np.concatenate(glows, axis=1)).save(art / 'forge_slam_crack_glow.png', optimize=True)
    base = {'type': 'spritesheet', 'frameWidth': SLAM, 'frameHeight': SLAM, 'frames': 4, 'fps': 16, 'loop': False, 'displayHeight': SLAM * 2,
            'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample', 'flat': True}
    tail = (f'画布 {SLAM}×{SLAM}，锚点 = 砸点 = 画布正中；最远那条缝离砸点 {round(rmax)} 格（屏幕 {round(rmax * 2)}，伤害圈 slamR 140）。'
            '2026-11-30 PixelLab generate-image-v2 按布局草图出的一张图（tools/art/px_impact_fx.py），4 帧是同一张图按半径一圈圈露出来，没改像素')
    entries = [
        dict(base, id='forge_px_slam_crack', path='art/forge/forge_slam_crack.png',
             note='铁人双拳砸地的裂纹，4 帧：从砸点往外一圈圈裂开（第 3 帧全露）。平贴地面（90°）、不描边、缝之间全透明——底下的钢板、铆钉照样看得见。'
                  '只有缝（#14151b / #1e1517）、缝边几格暗棕、碎板翘起来的几格亮边（#8c94a2）。缝里有铁水的格子在这层是缝底的黑（#14151b），'
                  '热的颜色全在 forge_px_slam_crack_glow；fps 是提议，裂多快由代码定。' + tail),
        dict(base, id='forge_px_slam_crack_glow', path='art/forge/forge_slam_crack_glow.png',
             note='forge_px_slam_crack 的发光层：同画布、同帧数、同锚点，只有缝里铁水的格子，而且只用这关铁水的 4 个色：'
                  '#ffd27a（只在砸点那一小团和最里面几段）、#f08a2a、#c8481a、#7a1e08（越往外越暗）。画在光照上面；冷却时按这 4 个色逐格换成更凉的颜色，'
                  '换到看不见以后底下本体的那条缝就是凉了的黑缝。' + tail),
    ]
    K.set_entries(entries)
    print('登记', [e['id'] for e in entries])


BITS_DIR = 'bits_9911'
SHARDS = [0, 48, 16, 6, 4, 7, 3, 56]          # 碎钢片（两块带弯起来的边：48；从大到小）
FASTENERS = [36, 41, 9, 17, 46, 14, 12, 24]   # 螺母、圆头铆钉、螺栓（从大到小）


def export_debris():
    """fx_px_metal_debris：16 帧 × 12×12，居中。0–7 碎钢片、8–15 铆钉 / 螺栓 / 螺母，都是 bits_9911 这一批里挑的原图（只裁边、居中），
    全过质检（洞 / 散点 / 断块 / 缺描边）。"""
    import px_kit as K
    import px_spire_export as X
    cells = []
    for i in SHARDS + FASTENERS:
        a = np.asarray(Image.open(OUT / BITS_DIR / f'{i:02d}.png').convert('RGBA')).copy()
        a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
        a[a[..., 3] == 0] = 0
        b = X.crop(a)
        q = X.qc(b)
        if q['small_holes'] or q['strays'] or q['parts'] or q['no_outline']:
            raise SystemExit(f'{i} 没过质检 {q}')
        c = np.zeros((12, 12, 4), np.uint8)
        h, w = b.shape[:2]
        c[(12 - h) // 2:(12 - h) // 2 + h, (12 - w) // 2:(12 - w) // 2 + w] = b
        cells.append(c)
    out = ASSETS / 'art' / 'fx' / 'px' / 'fx_metal_debris.png'
    Image.fromarray(np.concatenate(cells, axis=1)).save(out, optimize=True)
    K.set_entries([{'id': 'fx_px_metal_debris', 'type': 'spritesheet', 'path': 'art/fx/px/fx_metal_debris.png', 'frameWidth': 12, 'frameHeight': 12,
                    'frames': 16, 'displayHeight': 24, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                    'note': '铁人砸地崩出去的碎件 16 帧，每帧 12×12、居中、1 格黑描边，每帧一块（不是动画，代码随机挑帧往外抛）：'
                            '第 0–7 帧碎钢片（从大到小，冷蓝灰，和锻造室地板钢板同一组颜色；第 1 帧带一道弯起来的边），'
                            '第 8–15 帧螺母、圆头铆钉、螺栓（从大到小）。格式照 fx_px_debris。2026-11-30 PixelLab 16×16 出的一批（64 张）里挑的原图，'
                            '只裁边、居中（tools/art/px_impact_fx.py）'}])
    print('→', out.relative_to(ROOT))


def export_puddle():
    import px_kit as K
    art = ASSETS / 'art' / 'fx' / 'px'
    pud = [puddle_img(i) for i in PUDDLES]
    scar = [scar_img(i) for i in PUDDLES]
    Image.fromarray(np.concatenate(pud, axis=1)).save(art / 'fx_acid_puddle.png', optimize=True)
    Image.fromarray(np.concatenate(scar, axis=1)).save(art / 'fx_acid_scar.png', optimize=True)
    base = {'type': 'spritesheet', 'frameWidth': PUD_W, 'frameHeight': PUD_H, 'frames': len(PUDDLES), 'displayHeight': PUD_H * 2,
            'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample', 'flat': True}
    tail = (f'画布 {PUD_W}×{PUD_H}，锚点 = 落点 = 画布正中（每种形状最大那块的中心都挪到了正中）。平贴地面、不描边。'
            '形状是 2026-11-30 PixelLab generate-image-v2 出的剪影（一批 16 张里挑 4 张），做法见 tools/art/px_impact_fx.py')
    K.set_entries([
        dict(base, id='fx_px_acid_puddle', path='art/fx/px/fx_acid_puddle.png',
             note=f'巨蛇吐的酸落地留下的一摊，{len(PUDDLES)} 帧 = {len(PUDDLES)} 种形状（不是动画）：尖刺溅开 / 几瓣 / 圆鼓带小液滴 / 不规则，旁边带一两颗分开的小液滴。'
                  '主体约 50×25 格 ≈ 判定圈（puddleR 52 屏幕 = 26 格，按 0.55 压扁）。材质和地上原本的毒池 acid_px_full 是同一段代码画的'
                  '（scene_gen.draw_acid：同一条 acid 色板，岸边浅、往里越深越亮，岸边零星泡沫，液面亮纹），所以液面待机着色器那几档颜色也对得上。'
                  '外面一圈 2 格是半透明的黑（alpha 77 = 把地面压暗到 0.7，原毒池岸上那圈浸湿压暗），干掉时和液体一起从边上一格格没掉就行。' + tail),
        dict(base, id='fx_px_acid_scar', path='art/fx/px/fx_acid_scar.png',
             note=f'fx_px_acid_puddle 同一帧同一形状的腐蚀焦痕，往外大 {SCAR_GROW} 格；画在毒池底下，毒池干了露出来。'
                  '半透明的黑把地面压暗（边上 alpha 77、往里 115、中间 148），底下的石缝照样看得见，像地被腐蚀黑了一块；边上零星几格残绿'
                  '（#2b5e22，少数 #3d8f2a），中间零星几格烧黑的坑点（这些是不透明的）。PixelLab 照同形状画的焦痕试过一批 16 张（实心的棕黑一坨，盖住石缝，像贴上去的泥坑），没用。' + tail),
    ])
    print('毒液一摊 / 焦痕', len(PUDDLES), '种')


GLOB = ('anim_glob_5_9952', list(range(8)))   # 第 8 帧 = 第 0 帧（首尾接上），不要。4_9951 那张原图下半圈是空心的，弃
GLOB_SIDE = 24
GLOW_GREENS = ['#5fd13a', '#7cff4f', '#c8ff9e']


def _snap(a, cols):
    """锁色板：不透明格子换成 cols 里 Lab 最近的颜色（pixminimax 补帧会混进几格灰）"""
    import px_palette as PAL
    pal = np.array([rgba(c)[:3] for c in cols], np.uint8)
    pl = PAL._lab(pal)
    m = a[..., 3] > 0
    if m.any():
        px = PAL._lab(a[m][:, :3])
        a[m, :3] = pal[np.argmin(((px[:, None, :] - pl[None]) ** 2).sum(-1), axis=1)]
    return a


def export_glob():
    """fx_px_acid_glob(+_glow)：8 帧循环，24×24，锚点 = 球心。去 ≤6 格的散点、锁色板（毒液色板 + 黑）、外圈补黑边；
    断开往下掉的那一滴保留（设计）。发光层 = 亮的三档绿。"""
    import cv2
    import px_kit as K
    import px_spire_export as X
    folder, idx = GLOB
    raw = [_load(f'{folder}/{i:02d}.png') for i in idx]
    ys, xs = np.nonzero(raw[0][..., 3] > 0)
    cx, cy = (xs.min() + xs.max() + 1) // 2, (ys.min() + ys.max() + 1) // 2
    x0, y0 = cx - GLOB_SIDE // 2, raw[0].shape[0] - GLOB_SIDE          # 底边对齐动画画布底边：往下掉那一滴少裁一点
    body, glow = [], []
    for a in raw:
        n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 0).astype(np.uint8), 8)
        big = 1 + int(np.argmax(st[1:, 4]))
        for j in range(1, n):
            if j != big and st[j, 4] <= 6:                     # 散点（最后一帧那滴只剩 3–4 格、几乎全是黑边，像个脏点）
                a[lab == j] = 0
        a = _snap(a, ['#000000'] + ACIDP)
        c = np.zeros((GLOB_SIDE, GLOB_SIDE, 4), np.uint8)
        part = a[max(0, y0):y0 + GLOB_SIDE, max(0, x0):x0 + GLOB_SIDE]
        c[:part.shape[0], :part.shape[1]] = part
        c = X.black_edge(c)
        g = np.zeros_like(c)
        hot = _is(c, GLOW_GREENS)
        g[hot] = c[hot]
        body.append(c)
        glow.append(g)
        q = X.qc(c)
        print('  质检', {k: v for k, v in q.items() if v})
    art = ASSETS / 'art' / 'fx' / 'px'
    Image.fromarray(np.concatenate(body, axis=1)).save(art / 'fx_acid_glob.png', optimize=True)
    Image.fromarray(np.concatenate(glow, axis=1)).save(art / 'fx_acid_glob_glow.png', optimize=True)
    origin = [round((cx - x0) / GLOB_SIDE, 4), round((cy - y0) / GLOB_SIDE, 4)]
    base = {'type': 'spritesheet', 'frameWidth': GLOB_SIDE, 'frameHeight': GLOB_SIDE, 'frames': len(body), 'fps': 12, 'loop': True,
            'displayHeight': GLOB_SIDE * 2, 'origin': origin, 'pixelArt': True, 'status': 'sample'}
    tail = (f'每帧 {GLOB_SIDE}×{GLOB_SIDE}，锚点 = 球心（下面留给往下滴的那一滴）。颜色 = 地上毒液同一条 acid 色板（同一种液体）+ 黑描边；'
            '规矩照甲虫炮弹 fx_px_mortar_shell（1 格黑描边、亮的部分另出发光层）。2026-11-30 PixelLab 16×16 出的一张圆液球 + animate-pixminimax 逐帧'
            '（首尾同一张图），做法见 tools/art/px_impact_fx.py')
    K.set_entries([
        dict(base, id='fx_px_acid_glob', path='art/fx/px/fx_acid_glob.png',
             note=f'巨蛇吐出去飞在空中的一团酸，{len(body)} 帧循环：液球晃一晃、底下拉出一根液柱、断开一滴往下掉，再圆回去。液球本体约 15 格（甲虫炮弹约 13–15 格）。'
                  '往下滴是朝图的下方，所以别按飞行方向转它、也不用翻转（和炮弹一样）。第 6、7 帧掉下去那一滴是分开的一小块（设计）。' + tail),
        dict(base, id='fx_px_acid_glob_glow', path='art/fx/px/fx_acid_glob_glow.png',
             note='fx_px_acid_glob 的发光层：同帧大小、帧数、帧顺序、锚点，只有亮的三档绿（#5fd13a / #7cff4f / #c8ff9e），其余透明；叠在本体上、不受环境光压暗。' + tail),
    ])
    print('酸团', len(body), '帧，origin', origin)


# 溅开：两段逐帧接起来。rise = 从 gen 0（矮的一圈皇冠）到 gen 6（高皇冠、液滴往上飞）；fall = 从 gen 6 往后（塌成一圈落在地上、液滴落回去）。
# rise 的最后一帧就是 gen 6 = fall 的第 0 帧，所以只取一次。fall 第 5 帧以后只剩稀稀拉拉的点，不要。
SPLASH = [('anim_splash_rise_0_9971', [0, 1, 2, 4]), ('anim_splash_6_9971', [1, 2, 3, 4])]


def _clean(a, cols, min_px=2):
    """去掉 ≤min_px-1 格的碎点（补帧散出来的 1 格亮点），锁色板"""
    import cv2
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 0).astype(np.uint8), 8)
    for j in range(1, n):
        if st[j, 4] < min_px:
            a[lab == j] = 0
    return _snap(a, cols)


def export_fx(eid, path_stem, parts, note, glow_note, ring_frame=None, fps=14, center=None):
    """不循环的特效（溅开 / 喷射）：按 parts 取帧，去 1 格碎点、锁毒液色板，不描边；锚点 = 落在地上那一圈的中心（ring_frame 那一帧最大一块的中心）。
    另出 _glow：亮的三档绿，画在光照上面。"""
    import cv2
    import px_kit as K
    frames = []
    for folder, idx in parts:
        for i in idx:
            frames.append(_clean(_load(f'{folder}/{i:02d}.png'), ACIDP))
    h, w = frames[0].shape[:2]
    rf = frames[ring_frame if ring_frame is not None else -1]
    n, lab, st, cen = cv2.connectedComponentsWithStats((rf[..., 3] > 0).astype(np.uint8), 8)
    j = 1 + int(np.argmax(st[1:, 4]))
    cx, cy = cen[j] if center is None else center
    glows = []
    for f in frames:
        g = np.zeros_like(f)
        hot = _is(f, GLOW_GREENS)
        g[hot] = f[hot]
        glows.append(g)
    art = ASSETS / 'art' / 'fx' / 'px'
    Image.fromarray(np.concatenate(frames, axis=1)).save(art / f'{path_stem}.png', optimize=True)
    Image.fromarray(np.concatenate(glows, axis=1)).save(art / f'{path_stem}_glow.png', optimize=True)
    origin = [round(float(cx) / w, 4), round(float(cy) / h, 4)]
    base = {'type': 'spritesheet', 'frameWidth': w, 'frameHeight': h, 'frames': len(frames), 'fps': fps, 'loop': False,
            'displayHeight': h * 2, 'origin': origin, 'pixelArt': True, 'status': 'sample'}
    K.set_entries([dict(base, id=eid, path=f'art/fx/px/{path_stem}.png', note=note),
                   dict(base, id=eid + '_glow', path=f'art/fx/px/{path_stem}_glow.png', note=glow_note)])
    print(eid, len(frames), '帧', w, '×', h, 'origin', origin, '（地上那圈中心', round(float(cx), 1), round(float(cy), 1), '，大小', st[j, 2], '×', st[j, 3], '）')


def export_splash():
    export_fx('fx_px_acid_splash', 'fx_acid_splash', SPLASH, ring_frame=6,
              note='巨蛇的酸团落地溅开，8 帧不循环：落地一圈矮皇冠 → 溅高、液滴往上往外飞（第 3 帧最高）→ 皇冠塌下去、液滴落回地面 → 最后剩一圈贴地的液痕'
                   '（约 49×23 格，和 fx_px_acid_puddle 的主体一样大），播完就没了，底下的毒池接着在。锚点 = 落地那一圈的中心 = 落点（毒池的锚点对这里）。'
                   '地上那圈平贴、飞起来的皇冠和液滴照角色俯角（约 45°）。不描边（和地上毒液一样），颜色 = 地上毒液同一条 acid 色板。'
                   '2026-11-30 PixelLab generate-image-v2 出关键帧（矮皇冠、高皇冠两张）+ animate-pixminimax 两段逐帧接起来，去掉了 1 格的碎点、锁色板，'
                   '做法见 tools/art/px_impact_fx.py',
              glow_note='fx_px_acid_splash 的发光层：同帧大小、帧数、锚点，只有亮的三档绿（#5fd13a / #7cff4f / #c8ff9e），画在光照上面')


# 喷射：rise 取第 2、3 帧（一摊鼓起来 → 冲起一小股；第 4 帧 = 关键帧，用 fall 第 1 帧代替，那一帧多了往外飞的液滴），
# fall 取第 1–7 帧（炸开 → 往外飞 → 落在四周砸成一圈小水花 → 一圈小摊 → 淡掉）；第 8 帧几乎全空，不要
SPRAY = [('anim_spray_rise_9991', [2, 3]), ('anim_spray_fall_9991', [1, 2, 3, 4, 5, 6, 7])]
SPRAY_RING = (97, 98)               # 落地那一圈的中心（fall 第 4 帧量的：半径约 80×44 格）


def export_spray():
    export_fx('fx_px_acid_spray', 'fx_acid_spray', SPRAY, center=SPRAY_RING, fps=12,
              note=f'巨蛇身上鼓包爆开，9 帧不循环：一摊鼓起来 → 冲起一小股 → 一大扇酸液往上往外炸开、液滴往外飞（第 3 帧最大）→ 往四周落下，'
                   f'砸成一圈小水花（第 6 帧）→ 变成一圈小摊 → 淡掉。画布 {SPRAY_W}×{SPRAY_H}；锚点 = 落地那一圈的中心 = 鼓包的位置，'
                   '那一圈半径约 80×44 格（伤害圈半径 80 按 0.55 压扁）；喷起来那一扇的根部在锚点下方 12 格。地上的水花平贴、飞起来的液体照角色俯角（约 45°）。'
                   '不描边，颜色 = 地上毒液同一条 acid 色板。2026-11-30 PixelLab generate-image-v2 出炸开那一下的关键帧（168×132，放进大画布）'
                   '+ animate-pixminimax 两段逐帧（起头借了溅开那张矮皇冠），去掉 1 格的碎点、锁色板，做法见 tools/art/px_impact_fx.py',
              glow_note='fx_px_acid_spray 的发光层：同帧大小、帧数、锚点，只有亮的三档绿（#5fd13a / #7cff4f / #c8ff9e），画在光照上面')


def summary():
    """一图看完六样（拼图：素材按游戏里的叠法摆在两关地面上）+ 三张动图 → review/美术样张/攻击特效/"""
    import px_scene_summary as SUM
    REVIEW.mkdir(parents=True, exist_ok=True)
    A = ASSETS / 'art'

    def ld(p):
        return Image.open(A / p).convert('RGBA')
    crack, cglow = ld('forge/forge_slam_crack.png'), ld('forge/forge_slam_crack_glow.png')
    deb = ld('fx/px/fx_metal_debris.png')
    pud, scar = ld('fx/px/fx_acid_puddle.png'), ld('fx/px/fx_acid_scar.png')
    glob, gglow = ld('fx/px/fx_acid_glob.png'), ld('fx/px/fx_acid_glob_glow.png')
    spl, spg = ld('fx/px/fx_acid_splash.png'), ld('fx/px/fx_acid_splash_glow.png')
    spr, sprg = ld('fx/px/fx_acid_spray.png'), ld('fx/px/fx_acid_spray_glow.png')
    dfl = ld('tiles/px/floor_full.png')
    dac = ld('tiles/px/acid_full.png')

    def dark(im, a=110):                     # 粗略模拟光照压暗
        return Image.alpha_composite(im, Image.new('RGBA', im.size, (8, 10, 18, a)))

    def fr(sh, i, w, h):
        return sh.crop((i * w, 0, (i + 1) * w, h))

    def big(im, z):
        return im.resize((im.width * z, im.height * z), Image.NEAREST)

    def dfloor(w, h, x=1300, y=1500):
        return dfl.crop((x, y, x + w, y + h)).copy()

    S = SUM.Sheet()
    S.text('攻击特效：铁人砸地、巨蛇毒液（6 样都进了游戏）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-30 · 没提交 · 都还没进游戏看：下面是拼图，素材按游戏里的叠法摆在两关的地面上（压暗了一点，接近打光后的样子）。动图另附', SUM.F_S, SUM.DIM)
    S.gap(14)
    # ① 砸地裂纹
    S.text('① 铁人砸地裂纹（第二关钢板地面，放大 3 倍）：4 帧从砸点往外裂开；最后一张 = 铁水凉了（发光层拿掉）剩下的黑缝', SUM.F_H, SUM.GOLD)
    S.text('缝之间全透明，底下的钢板、铆钉照样看得见；缝里的铁水只用这关铁水的 4 个色，越往外越暗，主线按颜色一格格换凉', SUM.F_S, SUM.DIM)
    x, y0 = SUM.PAD, S.y
    for i in range(5):
        t = floor_bg(SLAM, SLAM, frame=4, x=40, y=20)
        t.alpha_composite(fr(crack, min(i, 3), SLAM, SLAM))
        t = dark(t)
        if i < 4:
            t.alpha_composite(fr(cglow, i, SLAM, SLAM))
        t = big(t, 3)
        S.items.append(('i', x, y0, t))
        S.items.append(('t', x + 8, y0 + 6, '凉了' if i == 4 else f'第 {i + 1} 帧', SUM.F_L, (255, 255, 255)))
        x += t.width + 12
    S.y = y0 + SLAM * 3 + 20
    # ② 碎件
    S.text('② 崩出去的碎件（放大 8 倍）：前 8 块碎钢片（和地板钢板一个色），后 8 块螺母、圆头铆钉、螺栓；代码随机挑着往外抛', SUM.F_H, SUM.GOLD)
    b = Image.new('RGBA', deb.size, (58, 62, 78, 255))
    b.alpha_composite(deb)
    S.image(big(b, 8))
    S.gap(6)
    # ③ 毒液一摊 + 焦痕
    S.text('③ 巨蛇的毒液一摊 4 种 + 干了以后的焦痕（第一关地面，放大 4 倍）：上 = 毒液（最上面那两摊是地上原本的毒池，对比用）｜下 = 焦痕', SUM.F_H, SUM.GOLD)
    S.text('毒液是 PixelLab 出的形状 + 画原毒池的同一段代码填的材质，所以和原毒池一模一样；焦痕是把地面压暗，底下石缝照样透出来', SUM.F_S, SUM.DIM)
    x0, y0 = 2097 - 90, 1313 - 10
    top = dfl.crop((x0, y0, x0 + 300, y0 + 80)).copy()
    top.alpha_composite(dac.crop((x0, y0, x0 + 300, y0 + 80)))
    bot = dfl.crop((x0, y0 + 90, x0 + 300, y0 + 150)).copy()
    for k in range(4):
        px = 4 + k * 74
        top.alpha_composite(fr(scar, k, PUD_W, PUD_H), (px, 34))
        top.alpha_composite(fr(pud, k, PUD_W, PUD_H), (px, 34))
        bot.alpha_composite(fr(scar, k, PUD_W, PUD_H), (px, 8))
    S.image(big(dark(top, 70), 4))
    S.image(big(dark(bot, 70), 4))
    S.gap(6)
    # ④ 酸团
    S.text('④ 飞在空中的酸团（8 帧循环，放大 8 倍）：晃一晃 → 底下拉出一根液柱 → 断开一滴往下掉 → 圆回去；亮的绿另有发光层', SUM.F_H, SUM.GOLD)
    row = Image.new('RGBA', (8 * 26, 24), (40, 38, 46, 255))
    for i in range(8):
        c = Image.new('RGBA', (24, 24), (40, 38, 46, 255))
        c.alpha_composite(fr(glob, i, 24, 24))
        c.alpha_composite(fr(gglow, i, 24, 24))
        row.alpha_composite(c, (i * 26, 0))
    S.image(big(row, 8))
    S.gap(6)
    # ⑤ 溅开
    S.text('⑤ 酸团落地溅开（8 帧，放大 3 倍，底下垫着毒池）：溅起 → 皇冠塌下、液滴落回 → 最后一圈贴地的液痕落在毒池边上，播完毒池接着在', SUM.F_H, SUM.GOLD)
    x, y0 = SUM.PAD, S.y
    for i in range(8):
        t = dark(dfloor(90, 70), 70)
        t.alpha_composite(fr(pud, 1, PUD_W, PUD_H), (45 - 36, 50 - 22))
        t.alpha_composite(fr(spl, i, 90, 70))
        t = big(t, 3)
        S.items.append(('i', x, y0, t))
        S.items.append(('t', x + 6, y0 + 4, f'{i + 1}', SUM.F_L, (255, 255, 255)))
        x += t.width + 10
        if x + t.width > SUM.W and i < 7:
            S.y = y0 + t.height + 12
            x, y0 = SUM.PAD, S.y
    S.y = y0 + 70 * 3 + 16
    # ⑥ 喷射
    S.text('⑥ 巨蛇身上鼓包爆开喷射（9 帧，放大 2 倍）：鼓起 → 一大扇炸开 → 落到四周砸成一圈（半径约 80，= 伤害圈）→ 淡掉', SUM.F_H, SUM.GOLD)
    x, y0 = SUM.PAD, S.y
    for i in range(9):
        t = dark(dfloor(SPRAY_W, SPRAY_H, 1200, 1700), 70)
        t.alpha_composite(fr(spr, i, SPRAY_W, SPRAY_H))
        t = big(t, 2)
        S.items.append(('i', x, y0, t))
        S.items.append(('t', x + 6, y0 + 4, f'{i + 1}', SUM.F_L, (255, 255, 255)))
        x += t.width + 10
        if x + t.width > SUM.W and i < 8:
            S.y = y0 + t.height + 12
            x, y0 = SUM.PAD, S.y
    S.y = y0 + SPRAY_H * 2 + 16
    S.text('⑦ 没做好的、没验证的', SUM.F_H, SUM.GOLD)
    for t in ('· 都还没进游戏看（主线在接），上面全是拼图；光照、毒气、碎件抛物线、冷却换色都是主线的代码，还没有。',
              '· 毒液一摊的画布是 72×44（不是要的 64×40）：主体做到和判定圈一样大；喷射画布 192×156（不是 190×150）：要装下喷起来那一扇和半径 80 那圈。',
              '· 溅开、喷射不描边（地上的毒液也不描边）；酸团照甲虫炮弹的规矩有 1 格黑描边。喷射落地那一圈是十几朵差不多大的小水花，排得比较整齐。',
              '· 焦痕没用 PixelLab：照同形状让它画过一批（实心棕黑一坨、盖住石缝，像贴上去的泥坑），改成把地面压暗。',
              '· PixelLab 一共用了 258 次（余额 2764 → 2507）。不行重出的：砸地裂纹前两批（两个发光圆球 / 一只红眼睛）、酸团前两批（梨子形 / 空心玻璃泡）、喷射第一版（带石盆的喷泉）。'):
        S.text(t, SUM.F_S, SUM.INK)
    im = S.render()
    out = REVIEW / '攻击特效_汇总.png'
    im.save(out, optimize=True)
    print('→', out.relative_to(ROOT), im.size)
    # 动图
    z = 3
    g = []
    for i in list(range(4)) + [3] * 6:
        t = floor_bg(SLAM, SLAM, frame=4, x=40, y=20)
        t.alpha_composite(fr(crack, i, SLAM, SLAM))
        t = dark(t)
        t.alpha_composite(fr(cglow, i, SLAM, SLAM))
        g.append(big(t, z).convert('RGB'))
    g[0].save(REVIEW / '铁人砸地裂纹.gif', save_all=True, append_images=g[1:], duration=1000 // 12, loop=0)
    g = []
    W_, H_ = 200, 110
    lx, ly = 140, 70
    for k in range(18):                                                   # 飞过来
        t = dark(dfloor(W_, H_), 70)
        u = k / 17
        gx, gy = 20 + (lx - 20) * u, 60 + (ly - 60) * u - 60 * 4 * u * (1 - u)
        t.alpha_composite(fr(glob, k % 8, 24, 24), (round(gx - 12), round(gy - 10)))
        t.alpha_composite(fr(gglow, k % 8, 24, 24), (round(gx - 12), round(gy - 10)))
        g.append(big(t, z).convert('RGB'))
    for k in range(8 + 10):                                               # 溅开，毒池在底下
        t = dark(dfloor(W_, H_), 70)
        t.alpha_composite(fr(scar, 1, PUD_W, PUD_H), (lx - 36, ly - 22))
        t.alpha_composite(fr(pud, 1, PUD_W, PUD_H), (lx - 36, ly - 22))
        if k < 8:
            t.alpha_composite(fr(spl, k, 90, 70), (lx - 45, ly - 50))
            t.alpha_composite(fr(spg, k, 90, 70), (lx - 45, ly - 50))
        g.append(big(t, z).convert('RGB'))
    g[0].save(REVIEW / '巨蛇吐酸_飞行落地.gif', save_all=True, append_images=g[1:], duration=1000 // 14, loop=0)
    g = []
    for k in range(9 + 6):
        t = dark(dfloor(SPRAY_W, SPRAY_H, 1200, 1700), 70)
        if k < 9:
            t.alpha_composite(fr(spr, k, SPRAY_W, SPRAY_H))
            t.alpha_composite(fr(sprg, k, SPRAY_W, SPRAY_H))
        g.append(big(t, 2).convert('RGB'))
    g[0].save(REVIEW / '巨蛇鼓包喷射.gif', save_all=True, append_images=g[1:], duration=1000 // 12, loop=0)
    print('动图 3 张')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        if cmd == 'sketch':
            sketch(*sys.argv[2:])
        elif cmd == 'gen' and sys.argv[2] in BIG:
            gen_big(*sys.argv[2:])
        elif cmd == 'gen' and sys.argv[2] in SMALL:
            gen_small(*sys.argv[2:])
        elif cmd == 'anim' and sys.argv[2] == 'spray':
            anim_spray(*sys.argv[3:])
        elif cmd == 'anim':
            anim_small(*sys.argv[2:])
        elif cmd == 'gen' and sys.argv[2:3] == ['scar']:
            gen_scar(*sys.argv[3:])
        elif cmd == 'gen' and sys.argv[2:3] == ['shapes']:
            gen_shapes(*sys.argv[3:])
        elif cmd == 'gen' and sys.argv[2:3] == ['bits']:
            gen_bits(*sys.argv[3:])
        elif cmd == 'gen':
            gen(*sys.argv[2:])
        elif cmd == 'check':
            check(*sys.argv[2:])
        elif cmd == 'summary':
            summary()
        elif cmd == 'export':
            {'crack': export_crack, 'debris': export_debris, 'puddle': export_puddle, 'glob': export_glob, 'splash': export_splash, 'spray': export_spray}[sys.argv[2]]()
        else:
            raise SystemExit(__doc__)
    except P.ApiError as e:
        raise SystemExit(str(e))
