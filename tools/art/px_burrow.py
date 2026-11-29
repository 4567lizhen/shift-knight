"""巨蛇破土的洞 + 裂纹 + 碎砖土块（2026-11-29 主线派活；Jacky：「巨蛇的破土出场需要增加特效以及一个在地上的洞，不然现在的蛇是完完全全从地里面
硬生生一个一个闪现出来的」，方案他点头了：「可以，开始做」）。

要交的：
  dungeon_px_burrow_back   洞底、内壁 + 洞沿（画在蛇下面）
  dungeon_px_burrow_front  靠镜头那半圈洞沿（画在蛇上面，挡住蛇刚出洞的下半截）
  dungeon_px_burrow_crack  裂纹 4 帧（从中心裂到洞口轮廓），平贴地面；缝里的毒绿光单出 _glow
  fx_px_debris             碎砖土块 16 帧，每帧 12×12：前 8 帧砖石、后 8 帧土块
三张洞图同一张画布、同一个锚点（洞口椭圆的中心），manifest 的 ground = [cx, cy, rx, ry] 是洞口内沿椭圆（图里的像素坐标）。

    python tools/art/px_burrow.py sketch                 # 洞和裂纹的草图（不花次数）
    python tools/art/px_burrow.py gen hole|crack [种子]   # generate-image-v2，最长边 170 一次 4 张
    python tools/art/px_burrow.py check hole|crack
    python tools/art/px_burrow.py export                  # 按 PICK 拆层、出裂纹帧、出碎块，过质检，登记 manifest
    python tools/art/px_burrow.py summary                 # 一图看完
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
import px_kit as K  # noqa: E402
import px_mach_rig as MR  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'burrow'
W, H = 170, 116
CX, CY, RX, RY = 85, 52, 65, 36          # 洞口内沿椭圆（草图里的；导出时按实际出来的图重新量）
B = PAL.SPEC['base']
SOIL = ['#33231f', '#4a3229', '#5c2f22', '#6b4430', '#8a5a3b']
PALETTE = list(dict.fromkeys(['#000000'] + B['ink'] + B['stone'] + B['iron'][:5] + B['moss'] + SOIL))
TOXIC = ['#3d8f2a', '#5fd13a', '#7cff4f', '#c8ff9e']
STONE, STONE_T, STONE_D, DIRT, DIRT_T = (101, 95, 82, 255), (154, 145, 124, 255), (78, 74, 64, 255), (74, 50, 41, 255), (107, 68, 48, 255)


def hole_sketch():
    """洞的块面草图：黑的椭圆洞口；靠里那一侧看得到内壁（一层碎石板、一层土）；一圈被顶翻的石板和土堆，靠镜头这边的立起来、挡住洞口下沿。"""
    rnd = random.Random(7)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # 靠后半圈洞沿：矮的碎石板
    for i in range(22):
        a = math.pi + i / 21 * math.pi                       # 上半圈
        x, y = CX + math.cos(a) * (RX + 7), CY + math.sin(a) * (RY + 6)
        w, h = rnd.randint(9, 15), rnd.randint(5, 9)
        d.rectangle((x - w / 2, y - h / 2, x + w / 2, y + h / 2), fill=STONE_T if i % 3 else DIRT_T, outline=(0, 0, 0, 255))
    # 洞口 + 内壁
    d.ellipse((CX - RX, CY - RY, CX + RX, CY + RY), fill=STONE_D, outline=(0, 0, 0, 255))
    d.ellipse((CX - RX + 3, CY - RY + 9, CX + RX - 3, CY + RY), fill=DIRT, outline=(0, 0, 0, 255))
    d.ellipse((CX - RX + 6, CY - RY + 20, CX + RX - 6, CY + RY), fill=(0, 0, 0, 255))
    # 靠镜头半圈洞沿：立起来的大石板和土堆，往上盖住洞口下沿 14–20 格
    for i in range(13):
        a = i / 12 * math.pi                                 # 下半圈
        x, y = CX + math.cos(a) * (RX + 4), CY + math.sin(a) * (RY + 4)
        w, h = rnd.randint(14, 22), rnd.randint(14, 24)
        top = y - h * (0.75 if 0.2 < a / math.pi < 0.8 else 0.5)
        col, colt = (STONE, STONE_T) if i % 3 else (DIRT, DIRT_T)
        d.polygon([(x - w / 2, y + h * 0.3), (x - w / 2 + 2, top + 4), (x + w / 2 - 3, top), (x + w / 2, y + h * 0.3)], fill=col, outline=(0, 0, 0, 255))
        d.polygon([(x - w / 2 + 2, top + 4), (x + w / 2 - 3, top), (x + w / 2 - 5, top + 5), (x - w / 2 + 4, top + 8)], fill=colt, outline=(0, 0, 0, 255))
    return im


def crack_sketch():
    """裂纹草图：从中心往外的几条锯齿缝，外面连成一圈破椭圆（和洞口内沿一样大）。"""
    rnd = random.Random(11)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ring = []
    for i in range(40):
        a = i / 40 * math.tau
        k = 1 + rnd.uniform(-0.08, 0.08)
        ring.append((CX + math.cos(a) * RX * k, CY + math.sin(a) * RY * k))
    d.line(ring + [ring[0]], fill=(0, 0, 0, 255), width=3)
    for i in range(9):
        a = i / 9 * math.tau + rnd.uniform(-0.2, 0.2)
        pts = [(CX, CY)]
        for t in (0.3, 0.55, 0.8, 1.0):
            a2 = a + rnd.uniform(-0.25, 0.25)
            pts.append((CX + math.cos(a2) * RX * t, CY + math.sin(a2) * RY * t))
        d.line(pts, fill=(0, 0, 0, 255), width=3)
        d.line(pts, fill=(124, 255, 79, 255), width=1)
    return im


DESC = {
    'hole': ('a big ragged hole smashed open from below in a dungeon flagstone floor, seen from above at a 45 degree camera angle exactly like the shape '
             'reference: a wide oval pit that is pitch black inside; on the far side we look at the inner wall of the pit going down, first a layer of '
             'broken grey flagstones and under it dark brown packed soil with small stones; all around the rim, flagstone slabs are cracked, pushed up '
             'and tilted outward with heaps of dark brown soil and rubble between them; on the near side the upturned slabs and soil heaps stand up tall '
             'in front of the pit and hide its lower edge; dull grey-brown dungeon stone and dark brown earth, medieval, nothing glowing, '
             'clean flat shading with big simple shapes, 1-pixel black outline'),
    'crack': ('wide dark cracks splitting open a stone floor, seen straight from above, completely flat: jagged black fissures radiating from the '
              'centre and joining into one broken oval ring exactly like the shape reference, bright toxic green light glowing from deep inside the '
              'cracks, only the cracks themselves with thin crumbled stone edges, nothing else, no floor, no outline around the image'),
}


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def sketch():
    OUT.mkdir(parents=True, exist_ok=True)
    a, c = hole_sketch(), crack_sketch()
    a.save(OUT / 'hole_sketch.png')
    c.save(OUT / 'crack_sketch.png')
    sh = Image.new('RGBA', (W * 6 + 30, H * 3 + 20), (84, 79, 70, 255))
    sh.alpha_composite(a.resize((W * 3, H * 3), Image.NEAREST), (10, 10))
    sh.alpha_composite(c.resize((W * 3, H * 3), Image.NEAREST), (W * 3 + 20, 10))
    sh.convert('RGB').save(OUT / '_sketch.png')
    print('→', (OUT / '_sketch.png').relative_to(ROOT))


def gen_clods(seed='9203'):
    """土块：16×16 一次 64 张候选（现成的小摆件里没有土块，只有石子、骨头、木片）。→ burrow/clods_<种子>/NN.png"""
    ps, _ = K.pieces('dungeon')
    st = Image.fromarray(next(b for pid, cat, b in ps if pid == 'debris_s_15_03'))
    body = {'description': ('one small clod of dark brown earth that has just been thrown up from the ground, a lump of packed soil with a few tiny stones in it, '
                            'seen from a 3/4 top-down view, small simple chunky shape, dull dark brown, 1-pixel black outline, no shadow, no floor, no grass'),
            'image_size': {'width': 16, 'height': 16}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': False, 'shading': True},
            'target_palette': {'colors': ['#000000'] + B['ink'] + SOIL + B['stone'][:3], 'name': 'soil'}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'clods {seed} {jid}\n')
    res = MR.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    imgs = (res.get('last_response') or {}).get('images') or []
    d = OUT / f'clods_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'name': 'clods', 'seed': int(seed), 'size': [16, 16], 'job': jid}, {'cost': cost, 'images': len(imgs)}, '巨蛇破土 土块')
    if imgs:
        K.contact(d)
    print('土块', len(imgs), '张，花了', cost, '次（并行时不准），余额', P.generations_left(), flush=True)


def gen(name, seed='9201'):
    if name == 'clods':
        return gen_clods(seed)
    M = MR.manifest()
    sk = hole_sketch() if name == 'hole' else crack_sketch()
    st = None
    ps, _ = K.pieces('dungeon')
    st = Image.fromarray(next(b for pid, cat, b in ps if pid == 'rubble_11_00'))      # 画法参考：这一套里的碎石堆
    body = {'description': DESC[name], 'image_size': {'width': W, 'height': H}, 'seed': int(seed), 'no_background': True,
            'reference_images': [{'image': b64(sk), 'size': {'width': W, 'height': H},
                                  'usage_description': ('the exact silhouette, proportions and camera angle: the black oval is the pit, the brown and grey '
                                                        'band inside its far edge is the inner wall, the blocks around it are the upturned slabs'
                                                        if name == 'hole' else 'the exact layout and size of the cracks: an oval ring with cracks radiating from the centre')}],
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': name == 'hole', 'detail': True, 'shading': True},
            'target_palette': {'colors': PALETTE + (TOXIC if name == 'crack' else []), 'name': 'dungeon burrow'}}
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
    P.log_usage('/generate-image-v2', {'name': name, 'seed': int(seed), 'size': [W, H], 'job': jid}, {'cost': cost, 'images': len(imgs)}, f'巨蛇破土 {name}')
    print(name, len(imgs), '张，花了', cost, '次（并行时不准），余额', P.generations_left(), flush=True)


def check(name):
    fs = sorted(OUT.glob(f'gen_{name}_*.png'))
    z = 3
    sh = Image.new('RGBA', ((W * z + 12) * min(4, len(fs)) + 12, (H * z + 30) * (-(-len(fs) // 4))), (84, 79, 70, 255))
    d = ImageDraw.Draw(sh)
    for i, f in enumerate(fs):
        im = Image.open(f).convert('RGBA')
        x, y = 12 + (i % 4) * (W * z + 12), (i // 4) * (H * z + 30)
        sh.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x, y + 4))
        d.text((x, y + H * z + 10), f.stem.replace(f'gen_{name}_', ''), fill=(255, 225, 150))
        print(f.name, im.size)
    sh.convert('RGB').save(OUT / f'_check_{name}.png')
    print('→', (OUT / f'_check_{name}.png').relative_to(ROOT), sh.size)


# ───────────────────────── 导出 ─────────────────────────
PICK = dict(hole='gen_hole_9201_3.png', crack='gen_crack_9202_3.png')
# 洞口内沿椭圆（选中那张图里的像素坐标，对着放大图量的：内壁上沿 y≈23、洞口下沿 y≈85、左右 x≈28 / 146）
ELL = (87, 54, 59, 31)
CRACK_STEPS = (0.34, 0.6, 0.86, 9.0)     # 裂纹 4 帧各露到椭圆的几成（最后一帧全露）
ART = ASSETS / 'art' / 'dungeon'


def _load(name):
    a = np.asarray(Image.open(OUT / name).convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    return a


def _comps(a):
    import px_village as V
    lab, k = V._label8(a[..., 3] > 0)
    order = sorted(range(1, k + 1), key=lambda j: -(lab == j).sum())
    return lab, order


def layers():
    """洞拆两层。back = 整个主体（洞底、内壁、整圈洞沿、地上的裂缝）；front = 靠镜头那半圈洞沿（洞口中线以下、不是洞里那片黑的格子）。
    front 的像素和 back 同一位置的一模一样，叠上去不会漏缝；蛇画在两层中间。散在外面的小石子不算进洞里（拿去当碎块）。"""
    import px_spire_export as X
    a = _load(PICK['hole'])
    lab, order = _comps(a)
    main = a.copy()
    main[lab != order[0]] = 0
    main = X.black_edge(main)                                  # 外圈纯黑（整张一起描，拆层以后切口上不会多出一条黑线）
    cx, cy, rx, ry = ELL
    yy, xx = np.mgrid[0:main.shape[0], 0:main.shape[1]]
    inside = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    black = (main[..., 3] > 0) & (main[..., :3].astype(int).sum(-1) < 40)
    front = main.copy()
    front[~((main[..., 3] > 0) & (yy > cy) & ~(black & inside))] = 0
    lab2, order2 = _comps(front)                               # 只留连成一片的那半圈（切出来的零星小块不要）
    for j in order2[1:]:
        if (lab2 == j).sum() < 12:
            front[lab2 == j] = 0
    loose = [X.black_edge(X.crop(np.where((lab == j)[..., None], a, 0))) for j in order[1:] if (lab == j).sum() >= 10]
    return main, front, loose


def crack_frames():
    """裂纹 4 帧：同一张 PixelLab 画的裂纹，从中心往外一圈圈露出来（按椭圆比例裁，不改像素）；对到洞口椭圆的中心。绿的像素另出发光层。"""
    c = _load(PICK['crack'])
    lab, order = _comps(c)
    loose = [np.where((lab == j)[..., None], c, 0) for j in order[1:] if (lab == j).sum() >= 10]
    keep = c.copy()
    for j in order[1:]:
        if (lab == j).sum() <= 3:                              # 零星的 1–3 格散点去掉
            keep[lab == j] = 0
    ys, xs = np.where(lab == order[0])
    ccx, ccy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    crx, cry = (xs.max() - xs.min()) / 2, (ys.max() - ys.min()) / 2
    cx, cy, rx, ry = ELL
    dx, dy = int(round(cx - ccx)), int(round(cy - ccy))
    canvas = np.zeros_like(keep)
    H_, W_ = keep.shape[:2]
    src = keep[max(0, -dy):H_ - max(0, dy), max(0, -dx):W_ - max(0, dx)]
    canvas[max(0, dy):max(0, dy) + src.shape[0], max(0, dx):max(0, dx) + src.shape[1]] = src
    yy, xx = np.mgrid[0:H_, 0:W_]
    rr = np.sqrt(((xx - cx) / crx) ** 2 + ((yy - cy) / cry) ** 2)
    frames, glows = [], []
    for t in CRACK_STEPS:
        f = canvas.copy()
        f[rr > t] = 0
        r, g, b = [f[..., i].astype(int) for i in range(3)]
        green = (f[..., 3] > 0) & (g > 120) & (g - r > 50) & (g - b > 50)
        gl = np.zeros_like(f)
        gl[green] = f[green]
        frames.append(f)
        glows.append(gl)
    print('裂纹圈', round(crx * 2), '×', round(cry * 2), '挪', (dx, dy))
    return frames, glows, loose


def debris(loose_hole, loose_crack):
    """碎砖土块 16 帧，每帧 12×12：前 8 帧砖石（这一套小摆件里的小石子 + 洞边散出来的石子），后 8 帧土块（裂纹那张图里散在圈外的土块）。"""
    import px_spire_export as X
    ps, _ = K.pieces('dungeon')
    stones = [b for pid, cat, b in ps if cat == 'bit_stone' and max(b.shape[:2]) <= 12]
    stones += [b for b in loose_hole if max(b.shape[:2]) <= 12]
    clods = []
    for b in loose_crack:
        b = X.black_edge(X.crop(b))
        r, g, bl = [b[..., i][b[..., 3] > 0].astype(int).mean() for i in range(3)]
        if max(b.shape[:2]) <= 12 and r - bl > 12:             # 偏棕的才算土块
            clods.append(b)

    def ok(b):
        q = X.qc(b)
        return not (q['small_holes'] or q['strays'] or q['parts'] or q['no_outline'])
    stones = sorted([b for b in stones if ok(b)], key=lambda b: -(b[..., 3] > 0).sum())
    clods = sorted([b for b in clods if ok(b)], key=lambda b: -(b[..., 3] > 0).sum())
    print('过关的：砖石', len(stones), '土块', len(clods))

    def spread(lst, n):                                        # 大中小都要：按大小排好，均匀取 n 个
        if len(lst) <= n:
            return lst
        return [lst[int(round(i * (len(lst) - 1) / (n - 1)))] for i in range(n)]
    pick = spread(stones, 8) + spread(clods, 8)
    cells = []
    for b in pick:
        c = np.zeros((12, 12, 4), np.uint8)
        h, w = b.shape[:2]
        c[(12 - h) // 2:(12 - h) // 2 + h, (12 - w) // 2:(12 - w) // 2 + w] = b
        cells.append(c)
    return cells, len(spread(stones, 8)), len(spread(clods, 8))


def export():
    import px_spire_export as X
    ART.mkdir(parents=True, exist_ok=True)
    back, front, loose_h = layers()
    frames, glows, loose_c = crack_frames()
    cells, n_stone, n_clod = debris(loose_h, loose_c)
    cx, cy, rx, ry = ELL
    Image.fromarray(back).save(ART / 'burrow_back.png')
    Image.fromarray(front).save(ART / 'burrow_front.png')
    Image.fromarray(np.concatenate(frames, axis=1)).save(ART / 'burrow_crack.png')
    Image.fromarray(np.concatenate(glows, axis=1)).save(ART / 'burrow_crack_glow.png')
    (ASSETS / 'art' / 'fx' / 'px').mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.concatenate(cells, axis=1)).save(ASSETS / 'art' / 'fx' / 'px' / 'fx_debris.png')
    qb, qf = X.qc(back), X.qc(front)
    print('back 质检', qb, '；front 质检', qf)
    origin = [round(cx / W, 4), round(cy / H, 4)]
    base = {'displayHeight': H * 2, 'origin': origin, 'pixelArt': True, 'status': 'sample', 'ground': [cx, cy, rx, ry], 'flat': True}
    tail = (f'画布 {W}×{H}，三张洞图同一张画布、同一个锚点（洞口椭圆的中心）；ground = 洞口内沿椭圆 [cx, cy, rx, ry]（图里的像素坐标），'
            f'洞口约 {rx * 2}×{ry * 2}。2026-11-29 巨蛇破土用，PixelLab 按 45° 草图出的一张图拆的层')
    entries = [
        {'id': 'dungeon_px_burrow_back', 'type': 'image', 'path': 'art/dungeon/burrow_back.png', 'width': W, 'height': H, **base,
         'note': '巨蛇破土的洞，后层：洞底（黑）、靠里的内壁（一层碎石板、一层土）、整圈洞沿和地上往外裂的缝。画在蛇下面。' + tail},
        {'id': 'dungeon_px_burrow_front', 'type': 'image', 'path': 'art/dungeon/burrow_front.png', 'width': W, 'height': H, **base,
         'note': '巨蛇破土的洞，前层：靠镜头那半圈洞沿（顶翻的石板、土堆），画在蛇上面，挡住蛇刚出洞的下半截；立起来的石板比洞口下沿高出约 14–20 格。'
                 '像素和后层同一位置的一模一样，叠上去不漏缝。' + tail},
        {'id': 'dungeon_px_burrow_crack', 'type': 'spritesheet', 'path': 'art/dungeon/burrow_crack.png', 'frameWidth': W, 'frameHeight': H, 'frames': 4,
         'fps': 6, 'loop': False, **base,
         'note': '破土前地上的裂纹，4 帧：从中心往外一圈圈裂开，最后一帧外圈和洞口轮廓差不多大；平贴地面、不描边。fps 是提议，预警多长由代码定。'
                 '缝里的毒绿另有 dungeon_px_burrow_crack_glow。' + tail},
        {'id': 'dungeon_px_burrow_crack_glow', 'type': 'spritesheet', 'path': 'art/dungeon/burrow_crack_glow.png', 'frameWidth': W, 'frameHeight': H,
         'frames': 4, 'fps': 6, 'loop': False, **base,
         'note': 'dungeon_px_burrow_crack 的发光层：同帧大小、帧数、锚点，只有缝里毒绿的像素；画在光照图上面。'},
        {'id': 'fx_px_debris', 'type': 'spritesheet', 'path': 'art/fx/px/fx_debris.png', 'frameWidth': 12, 'frameHeight': 12, 'frames': len(cells),
         'displayHeight': 24, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
         'note': f'碎砖土块 {len(cells)} 帧，每帧 12×12、居中、1 格黑描边：第 0–{n_stone - 1} 帧是砖石碎块（从大到小），第 {n_stone}–{len(cells) - 1} 帧是土块（从大到小）。'
                 '砖石取自地牢那一套小摆件和洞边散出来的石子，土块取自裂纹那张图里散在圈外的土块，没有另外出图。破土、落石用'},
    ]
    K.set_entries(entries)
    for e in entries:
        print(e['id'], e.get('frames', 1), '帧')


def summary():
    """一图看完：洞的两层和叠起来的样子（中间夹蛇头）、裂纹 4 帧、碎砖土块、摆在地牢地面上的拼图、说明。"""
    import px_scene_summary as SUM
    M = MR.manifest()
    S = SUM.Sheet()
    cx, cy, rx, ry = ELL
    back = Image.open(ART / 'burrow_back.png').convert('RGBA')
    front = Image.open(ART / 'burrow_front.png').convert('RGBA')
    crack = Image.open(ART / 'burrow_crack.png').convert('RGBA')
    glow = Image.open(ART / 'burrow_crack_glow.png').convert('RGBA')
    deb = Image.open(ASSETS / 'art' / 'fx' / 'px' / 'fx_debris.png').convert('RGBA')
    e = M['serpent_head']
    hs = Image.open(ASSETS / e['path']).convert('RGBA')
    head = hs.crop((0, 0, e['frameWidth'], e['frameHeight']))
    floor = Image.open(ASSETS / 'art' / 'tiles' / 'px' / 'floor_full.png').convert('RGBA')
    FLOOR = (84, 79, 70, 255)

    def cell(layers_, z=3, bg=FLOOR, ell=False, size=(W, H), off=(0, 0)):
        c = Image.new('RGBA', size, bg)
        for im, pos in layers_:
            c.alpha_composite(im, (pos[0] + off[0], pos[1] + off[1]))
        c = c.resize((size[0] * z, size[1] * z), Image.NEAREST)
        if ell:
            d = ImageDraw.Draw(c)
            ox, oy = off
            d.ellipse(((cx - rx + ox) * z, (cy - ry + oy) * z, (cx + rx + ox) * z, (cy + ry + oy) * z), outline=(255, 0, 255, 255), width=2)
            d.line(((cx - 4 + ox) * z, (cy + oy) * z, (cx + 4 + ox) * z, (cy + oy) * z), fill=(255, 0, 255, 255), width=2)
            d.line(((cx + ox) * z, (cy - 4 + oy) * z, (cx + ox) * z, (cy + 4 + oy) * z), fill=(255, 0, 255, 255), width=2)
        return c

    S.text('巨蛇破土：地上的洞、裂纹、碎砖土块，一图看完', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · 没提交 · 已登记 manifest，代码那边接上就自动换掉占位图 · 还没在游戏里看过动起来的样子', SUM.F_S, SUM.DIM)
    S.gap(18)
    S.text('① 洞拆成两层（放大 3 倍）：左 = 后层（画在蛇下面）｜中 = 前层（画在蛇上面）｜右 = 叠起来，中间夹着蛇头（拼图）', SUM.F_H, SUM.GOLD)
    S.text(f'洋红圈 = 洞口内沿椭圆（manifest 的 ground，约 {rx * 2}×{ry * 2} 格），十字 = 锚点。前层的石板比洞口下沿高出 14–20 格，蛇刚出洞时下半截被它挡住', SUM.F_S, SUM.DIM)
    y0 = S.y
    a = cell([(back, (0, 0))], ell=True)
    b = cell([(front, (0, 0))])
    hp = (cx - head.width // 2, cy - head.height // 2 - 34)
    PADY = 70
    c = cell([(back, (0, 0)), (head, hp), (front, (0, 0))], size=(W + 30, H + PADY), off=(15, PADY))
    S.image(a, SUM.PAD, advance=False)
    S.image(b, SUM.PAD + a.width + 16, advance=False)
    S.image(c, SUM.PAD + a.width + b.width + 32, advance=False)
    S.y = y0 + max(a.height, c.height) + 24
    S.text('② 裂纹 4 帧（放大 3 倍，从左往右播）：从中心往外裂，最后一帧外圈和洞沿差不多大。下面一行黑底的是发光层（缝里的毒绿）', SUM.F_H, SUM.GOLD)
    x = SUM.PAD
    y0 = S.y
    for i in range(4):
        f = crack.crop((i * W, 0, (i + 1) * W, H))
        g = glow.crop((i * W, 0, (i + 1) * W, H))
        ca = cell([(f, (0, 0))])
        cb = cell([(g, (0, 0))], bg=(12, 12, 14, 255))
        S.items.append(('i', x, y0, ca))
        S.items.append(('i', x, y0 + ca.height + 8, cb))
        x += ca.width + 12
    S.y = y0 + H * 3 * 2 + 30
    S.text('③ 碎砖土块 fx_px_debris：16 帧，每帧 12×12（放大 8 倍）。前 8 帧砖石、后 8 帧土块，都从大到小', SUM.F_H, SUM.GOLD)
    S.image(cell([(deb, (0, 0))], z=8, size=deb.size))
    S.gap(10)
    S.text('④ 摆在地牢地面上（拼图，没打光；放大 3 倍）：左 = 裂纹最后一帧｜中 = 洞｜右 = 蛇头出洞', SUM.F_H, SUM.GOLD)
    fx0, fy0 = 1500, 1560
    fl = floor.crop((fx0, fy0, fx0 + W + 60, fy0 + H + 90))
    tiles = []
    for layers_ in ([(crack.crop((3 * W, 0, 4 * W, H)), (0, 0))], [(back, (0, 0))], [(back, (0, 0)), (head, hp), (front, (0, 0))]):
        t = fl.copy()
        for im, pos in layers_:
            t.alpha_composite(im, (pos[0] + 30, pos[1] + 70))
        tiles.append(t.resize((t.width * 3, t.height * 3), Image.NEAREST))
    x = SUM.PAD
    y0 = S.y
    for t in tiles:
        S.items.append(('i', x, y0, t))
        x += t.width + 16
    S.y = y0 + tiles[0].height + 24
    S.text('⑤ 说明、没做好的', SUM.F_H, SUM.GOLD)
    for t in (f'· 洞口实际约 {rx * 2}×{ry * 2} 格，比要的 130×72 小一圈（这一档出图最长边只能到 170，再大一次只回 1 张）。蛇头画出来宽 122，出洞时两边会比洞口宽出几格。',
              '· 质检：后层有 5 处「小洞」，都是地上裂缝围出来的一小块地面，不是缺像素；前层是从后层切下来的半圈，按单张图质检会报洞和切口，按设计如此。裂纹是贴地的散线，不描边。',
              '· 土块是平涂的两三个色，比砖石简单；想要更细的土块要另出一批（约 30 次）。',
              '· 洞、裂纹各出了 1 批 4 张（各约 10 次）；碎块没另外出图。还没在游戏里看过。'):
        S.text(t, SUM.F_S, SUM.INK)
    im = S.render()
    out = ROOT / 'review' / '美术样张' / '场景套件' / '巨蛇破土_洞和碎块_汇总.png'
    im.save(out, optimize=True)
    print('→', out.relative_to(ROOT), im.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        if cmd == 'sketch':
            sketch()
        elif cmd == 'summary':
            summary()
        elif cmd == 'gen':
            gen(*sys.argv[2:])
        elif cmd == 'export':
            export()
        elif cmd == 'check':
            check(*sys.argv[2:])
        else:
            raise SystemExit(__doc__)
    except P.ApiError as e:
        raise SystemExit(str(e))
