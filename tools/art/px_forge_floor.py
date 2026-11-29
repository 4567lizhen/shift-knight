"""锻造室整张地面的构件（2026-11-29 Jacky 看了方案：「可以，做样板」）。

为什么重做、查到的做法、方案：docs/调研/锻造室-地板.md。
做法和怪的「机位草图 → 出图」一样：代码只画**布局草图**（哪里是板、缝、铆钉排、边框、格栅），
像素由 PixelLab generate-image-v2 画；草图管布局，概念图 1 里裁的一小块地板管材质，已经在游戏里的铁柱管像素画法。

    python tools/art/px_forge_floor.py sketch                 所有草图拼一张看（不花次数）
    python tools/art/px_forge_floor.py gen <构件> [种子]       出一批候选 → raw/.../forge_floor/gen_<构件>_<种子>_<i>.png
    python tools/art/px_forge_floor.py sheet <构件|all>        候选拼一张看（放大 3 倍，带编号）

一格（bay）= 4×3 个玩法格 = 128×96 美术像素（屏幕 256×192）。每块嵌板四边自带半根压条（铆接边框），
两块挨着就是一根铁梁，所以不用单独出梁，块与块的接缝也被压条盖住。
钥匙只从环境变量读（pixellab.py），不打印、不写盘。
"""
import base64
import io
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = P.ROOT
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge_floor'
OUT.mkdir(parents=True, exist_ok=True)
ART = ROOT / 'public' / 'assets' / 'art' / 'forge'
CONCEPT = Path('D:/GameDev/Shift Knight/review/美术样张/锻造室/概念_1_冷钢地热四周.png')

BW, BH = 128, 96          # 一格嵌板
FL = 4                    # 四边压条宽
# 草图用的平色（只是占位，告诉模型哪块是什么）
C_PLATE = [(92, 99, 114), (84, 91, 106), (100, 107, 122)]
C_SEAM, C_HI, C_FLANGE, C_RIVET, C_PIT, C_BAR = (28, 30, 38), (128, 136, 150), (66, 71, 84), (170, 176, 188), (16, 14, 18), (58, 62, 74)


def b64(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}


def _plate(d, box, tone=0, rivets=True, step=10):
    """一块钢板：平色 + 左上亮边 + 右下暗缝 + 沿边一排铆钉"""
    x0, y0, x1, y1 = box
    d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=C_PLATE[tone % 3])
    d.line((x0, y0, x1 - 1, y0), fill=C_HI)
    d.line((x0, y0, x0, y1 - 1), fill=C_HI)
    d.line((x0, y1 - 1, x1 - 1, y1 - 1), fill=C_SEAM)
    d.line((x1 - 1, y0, x1 - 1, y1 - 1), fill=C_SEAM)
    if rivets and x1 - x0 > 14 and y1 - y0 > 14:
        n = max(2, (x1 - x0 - 8) // step + 1)
        for i in range(n):
            x = x0 + 4 + round(i * (x1 - x0 - 9) / (n - 1))
            for y in (y0 + 3, y1 - 5):
                d.point((x, y), fill=C_RIVET)
                d.point((x, y + 1), fill=C_SEAM)


def _flange(d, w=BW, h=BH):
    """四边的压条（半根铁梁）：暗一档的带子 + 一排铆钉"""
    for box in ((0, 0, w, FL), (0, h - FL, w, h), (0, 0, FL, h), (w - FL, 0, w, h)):
        d.rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=C_FLANGE)
    d.rectangle((0, 0, w - 1, h - 1), outline=C_SEAM)
    d.rectangle((FL, FL, w - FL - 1, h - FL - 1), outline=C_SEAM)
    for x in range(8, w - 4, 8):
        d.point((x, 1), fill=C_RIVET)
        d.point((x, h - 3), fill=C_RIVET)
    for y in range(8, h - 4, 8):
        d.point((1, y), fill=C_RIVET)
        d.point((w - 3, y), fill=C_RIVET)


def _grate(d, box, gap=4):
    x0, y0, x1, y1 = box
    d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=C_PIT)
    for x in range(x0 + 1, x1 - 1, gap):
        d.line((x, y0, x, y1 - 1), fill=C_BAR)
        d.line((x + 1, y0, x + 1, y1 - 1), fill=C_HI if (x // gap) % 3 == 0 else C_BAR)
    for y in range(y0 + 10, y1 - 4, 14):
        d.rectangle((x0, y, x1 - 1, y + 1), fill=C_FLANGE)
    d.rectangle((x0, y0, x1 - 1, y1 - 1), outline=C_SEAM)


def bay(kind, flange=True):
    """一格嵌板的布局草图（128×96）"""
    im = Image.new('RGB', (BW, BH), C_SEAM)
    d = ImageDraw.Draw(im)
    a = FL if flange else 0
    x0, y0, x1, y1 = a, a, BW - a, BH - a
    if kind == 'one':
        _plate(d, (x0, y0, x1, y1))
    elif kind == 'vsplit':
        _plate(d, (x0, y0, x0 + 72, y1), 0)
        _plate(d, (x0 + 72, y0, x1, y1), 1)
    elif kind == 'hsplit':
        _plate(d, (x0, y0, x1, y0 + 34), 1)
        _plate(d, (x0, y0 + 34, x1, y1), 0)
    elif kind == 'ell':
        _plate(d, (x0, y0, x0 + 84, y0 + 56), 0)
        _plate(d, (x0 + 84, y0, x1, y1), 2)
        _plate(d, (x0, y0 + 56, x0 + 84, y1), 1)
    elif kind == 'patch':
        _plate(d, (x0, y0, x0 + 46, y0 + 40), 1)
        _plate(d, (x0 + 46, y0, x1, y0 + 28), 0)
        _plate(d, (x0 + 46, y0 + 28, x1, y1), 2)
        _plate(d, (x0, y0 + 40, x0 + 46, y1), 0)
        _plate(d, (x0 + 62, y0 + 44, x0 + 92, y0 + 68), 1, step=8)      # 补丁板
    elif kind == 'hatch':
        _plate(d, (x0, y0, x1, y1), 0)
        hx, hy = x0 + 70, y0 + 26
        d.rectangle((hx - 2, hy - 2, hx + 31, hy + 31), fill=C_FLANGE, outline=C_SEAM)
        _plate(d, (hx + 2, hy + 2, hx + 28, hy + 28), 2, step=8)
        d.rectangle((hx + 12, hy + 13, hx + 17, hy + 15), fill=C_SEAM)   # 拉环
    elif kind == 'grate':
        _plate(d, (x0, y0, x1, y1), 0, rivets=False)
        _grate(d, (x0 + 6, y0 + 6, x1 - 6, y1 - 6))
    elif kind == 'gratehalf':
        _plate(d, (x0, y0, x0 + 66, y1), 0)
        _plate(d, (x0 + 66, y0, x1, y1), 1, rivets=False)
        _grate(d, (x0 + 72, y0 + 6, x1 - 6, y1 - 6))
    else:
        raise SystemExit('没有这种嵌板：' + kind)
    if flange:
        _flange(d)
    return im


SW, SH = 96, 64          # 井口（3×2 个玩法格）：四周一圈框，里面是对开盖板
S_OPEN = (10, 6, 86, 58)  # 井口里面那个洞（盖板盖住的范围）；铁柱顶面 72×49 正好塞进去


def socket_sketch():
    """井口盖着的样子：粗铁框（一圈大铜螺栓）+ 两扇对开的钢盖板"""
    im = Image.new('RGB', (SW, SH), C_SEAM)
    d = ImageDraw.Draw(im)
    d.rectangle((1, 1, SW - 2, SH - 2), fill=(70, 66, 60))
    d.rectangle((1, 1, SW - 2, 2), fill=(104, 98, 88))
    x0, y0, x1, y1 = S_OPEN
    d.rectangle((x0 - 1, y0 - 1, x1, y1), fill=C_SEAM)
    mid = (x0 + x1) // 2
    _plate(d, (x0, y0, mid, y1), 0, step=9)
    _plate(d, (mid, y0, x1, y1), 2, step=9)
    for hx in (mid - 9, mid + 5):
        d.rectangle((hx, (y0 + y1) // 2 - 4, hx + 3, (y0 + y1) // 2 + 4), fill=C_SEAM)   # 拉手
    brass = (196, 160, 84)
    for bx in range(5, SW - 3, 12):
        for by in (2, SH - 5):
            d.rectangle((bx, by, bx + 1, by + 1), fill=brass)
    for by in range(14, SH - 10, 12):
        for bx in (3, SW - 6):
            d.rectangle((bx, by, bx + 1, by + 1), fill=brass)
    return im


_STEEL = ('seen from directly above (straight top-down, 90 degrees), flat on the ground, fills the whole image edge to edge. '
          'Cold dark blue-grey forged steel, hand-hammered by a medieval mad mechanic: subtle mottled hammer marks and fine scratches on every plate, '
          'a thin light edge on the top and left of each plate and a dark seam on the bottom and right, rows of small round dome rivets along the plate edges, '
          'a little soot and a few small dark oil stains, no rust red, no orange, no glow, no characters, no objects, evenly lit, no cast shadows')
_FRAME = ' The panel has a darker riveted steel frame strip along all four edges of the image.'
BAYS = {
    'one': 'one huge heavy steel floor plate ' + _STEEL,
    'vsplit': 'two heavy steel floor plates side by side, the left one wider, ' + _STEEL,
    'hsplit': 'two heavy steel floor plates, a narrow one above a wide one, ' + _STEEL,
    'ell': 'three heavy steel floor plates of different sizes fitted together, ' + _STEEL,
    'patch': 'a patchwork of four heavy steel floor plates of different sizes with one small bolted repair plate on top, ' + _STEEL,
    'hatch': 'one huge heavy steel floor plate with a small square bolted inspection hatch with a pull ring, ' + _STEEL,
    'grate': 'a heavy wrought iron floor grating of thick parallel bars over a pitch black pit, set into a steel floor plate, ' + _STEEL,
    'gratehalf': 'a heavy steel floor plate on the left and a wrought iron floor grating of thick parallel bars over a pitch black pit on the right, ' + _STEEL,
}


SOCKET = ('a heavy rectangular hatch set into a steel floor, seen from directly above (straight top-down, 90 degrees), fills the whole image edge to edge: '
          'a thick dark forged iron frame collar all around with big round brass bolts, closed by two riveted cold blue-grey steel sliding door leaves '
          'that meet at a vertical seam in the middle, a small iron pull handle on each leaf next to the seam, hand-hammered worn steel with fine scratches and soot, '
          'a thin light edge on the top and left of each part and a dark seam on the bottom and right, no rust red, no orange, no glow, no characters, evenly lit, no cast shadows')
# 构件：名字 → (宽, 高, 草图, 描述)
JOBS = {k: (BW, BH, (lambda k=k: bay(k)), v + _FRAME) for k, v in BAYS.items()}
JOBS['socket'] = (SW, SH, socket_sketch, SOCKET)
# 第一次出井口被网站判「违反政策」（误判，同一句描述别的种子能过）：换个说法再备一份
SOCKET2 = ('a heavy rectangular steel floor panel seen from directly above (straight top-down, 90 degrees), fills the whole image edge to edge: '
           'a thick dark forged iron border frame with big round brass rivets all around it, and inside the frame two riveted cold blue-grey steel plates '
           'side by side that meet at a straight vertical seam in the middle, each plate has a small iron grip bar next to the seam, '
           'hand-hammered worn steel with fine scratches and soot, a thin light edge on the top and left of each part and a dark seam on the bottom and right, '
           'no rust red, no orange, no glow, no characters, evenly lit, no cast shadows')
JOBS['socketb'] = (SW, SH, socket_sketch, SOCKET2)


def _concept_patch():
    """概念图 1 里一小块干净的地板（概念图是 2 倍放大的，缩回 1 倍）"""
    c = Image.open(CONCEPT).convert('RGB').crop((572, 432, 700, 528))
    return c.resize((64, 48), Image.BOX)


def _style():
    """已经在游戏里、Jacky 认过的铁柱：管像素画法（铆钉、锻打痕、脏）"""
    p = Image.open(ART / 'forge_pillar.png').convert('RGBA')
    im = Image.new('RGBA', (144, 144), (0, 0, 0, 0))
    im.alpha_composite(p, ((144 - p.width) // 2, 1))
    return im


def gen(kind, seed='8101'):
    w, h, fn, desc = JOBS[kind]
    sk = fn()
    tag = kind
    sk.save(OUT / f'sketch_{tag}.png')
    cp = _concept_patch()
    st = _style()
    refs = [
        {'image': b64(sk), 'size': {'width': w, 'height': h},
         'usage_description': 'the exact layout: where every steel plate, seam, rivet row, frame strip, bolt and grating is. '
                              'Its flat colors are only placeholders: paint real worn forged steel in their place, keep every edge where it is'},
        {'image': b64(cp), 'size': {'width': cp.width, 'height': cp.height},
         'usage_description': 'material and color only: this is how the steel floor plates look (dark cold blue-grey, mottled, riveted, oil stained)'},
    ]
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed),
            'no_background': False, 'reference_images': refs,
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': False, 'detail': True, 'shading': True}}
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'{tag} 失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:200])
    out = res.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'size': [w, h], 'job': jid}, {k: v for k, v in out.items() if k != 'images'}, f'锻造室地板 {tag}')
    imgs = out.get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{tag}_{seed}_{i}.png')
    print(tag, len(imgs), '张，余额', P.generations_left(), flush=True)


SOCKET_PICK = 'socketb_8116_4'
OPENING = ('the two steel plates inside the frame slide apart sideways, the left plate slides to the left and the right plate slides to the right, '
           'both disappear under the frame, opening a deep pitch black square shaft in the floor with a faint dim dark red glow deep down inside; '
           'the iron frame with its brass rivets stays perfectly still and unchanged; crisp pixel art, no motion blur, no smoke, no sparks')


def anim(seed='8201', frames='8', drift='0'):
    """井口盖板滑开的逐帧动画（animate-pixminimax，第 0 帧 = 挑中的那张盖着的井口）→ anim_socket_<种子>/NN.png"""
    im = Image.open(OUT / f'gen_{SOCKET_PICK}.png').convert('RGBA')
    body = {'first_frame': b64(im), 'description': OPENING, 'frame_count': int(frames), 'seed': int(seed), 'no_background': False,
            'subject_description': 'a heavy rectangular steel floor panel: two riveted steel plates side by side inside a thick iron frame with brass rivets, seen from directly above',
            'initial_pose': 'closed, the two plates meet in the middle', 'view': 'high top-down', 'direction': 'south',
            'drift_threshold': float(drift)}
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('动画失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:200])
    out = res.get('last_response') or {}
    P.log_usage('/animate-pixminimax', {k: v for k, v in body.items() if k != 'first_frame'}, {k: v for k, v in out.items() if k != 'images'}, f'井口盖板滑开 {seed}')
    d = OUT / f'anim_socket_{seed}'
    d.mkdir(exist_ok=True)
    imgs = out.get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i:02d}.png')
    strip = Image.new('RGB', ((SW * 4 + 6) * len(imgs), SH * 4), (20, 20, 24))
    for i in range(len(imgs)):
        f = Image.open(d / f'{i:02d}.png').convert('RGB')
        strip.paste(f.resize((f.width * 4, f.height * 4), Image.NEAREST), (i * (SW * 4 + 6), 0))
    strip.save(OUT / f'anim_socket_{seed}.png')
    print('井口动画', seed, len(imgs), '帧，余额', P.generations_left(), flush=True)


def sketch():
    ks = list(BAYS)
    im = Image.new('RGB', ((BW + 4) * 4 * 3, (BH + 4) * 2 * 3), (20, 20, 24))
    for i, k in enumerate(ks):
        s = bay(k).resize((BW * 3, BH * 3), Image.NEAREST)
        im.paste(s, ((i % 4) * (BW + 4) * 3, (i // 4) * (BH + 4) * 3))
    im.save(OUT / 'sketch_all.png')
    print(OUT / 'sketch_all.png')


def sheet(kind='all'):
    fs = sorted(OUT.glob('gen_*.png' if kind == 'all' else f'gen_{kind}_*.png'))
    if not fs:
        raise SystemExit('没有候选')
    cols = 4
    rows = (len(fs) + cols - 1) // cols
    im = Image.new('RGB', (cols * (BW * 3 + 8), rows * (BH * 3 + 26)), (20, 20, 24))
    d = ImageDraw.Draw(im)
    for i, f in enumerate(fs):
        s = Image.open(f).convert('RGB')
        s = s.resize((s.width * 3, s.height * 3), Image.NEAREST)
        x, y = (i % cols) * (BW * 3 + 8), (i // cols) * (BH * 3 + 26)
        im.paste(s, (x, y + 22))
        d.text((x + 2, y + 4), f.stem.replace('gen_', ''), fill=(255, 230, 150))
    out = OUT / f'sheet_{kind}.png'
    im.save(out)
    print(out, len(fs))


# ───────── 导出：统一色调、锁色板、拼成精灵条 ─────────
# 地面色板：墨 + 冷钢往暗处接了四档（地面比怪身上的冷钢暗）+ 铁的暗段（脏、油）+ 黄铜（井口螺栓）
FLOOR_PAL = ['#14151b', '#1c1e26', '#262933', '#313541', '#3c4150', '#4b5160', '#5a6170', '#69707f', '#8c94a2',
             '#1e1517', '#33231f', '#4a3229', '#3d3a3a', '#575250', '#75706b', '#6e5528', '#97773a', '#c19d52']
TARGET_L = 33.0     # 钢板主色调对到 #4b5160 附近（Lab 的 L）


def tone(im, target=TARGET_L, pal=FLOOR_PAL):
    """整块的中位亮度拉到 target（块里各板之间的深浅差留着），再锁到地面色板"""
    import cv2
    import numpy as np
    a = np.asarray(im.convert('RGB'), np.float32) / 255.0
    lab = cv2.cvtColor(a, cv2.COLOR_RGB2LAB)
    # 格栅的黑坑不算进去（不然整块被提亮）：只拿不太黑的像素量中位亮度
    L = lab[..., 0]
    if target is not None:
        lab[..., 0] = np.clip(L + (target - np.median(L[L > 14])), 0, 100)
    prgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in pal], np.uint8)
    pl = cv2.cvtColor((prgb[None].astype(np.float32) / 255.0), cv2.COLOR_RGB2LAB)[0]
    d = ((lab[:, :, None, :] - pl[None, None]) ** 2).sum(-1)
    return Image.fromarray(prgb[d.argmin(-1)], 'RGB')


# 挑中的候选（gen_<名字>.png）。大黑墨团（one_8102_1 / _2）、中间一道黑爪痕（one_8102_0）不要：一块砖里有抢眼的大图案，铺开一眼看出重复；
# 四块拼板中间都有同一块补丁板，只留两块
PLATES = ['vsplit_8101_0', 'hsplit_8104_0', 'one_8102_3', 'patch_8103_0', 'vsplit_8101_1', 'hsplit_8104_1',
          'vsplit_8101_2', 'hsplit_8104_2', 'patch_8103_2', 'vsplit_8101_3', 'hsplit_8104_3']
GRATES = ['grate_8101_0', 'grate_8101_2', 'grate_8101_1']


def _picked():
    return ([tone(Image.open(OUT / f'gen_{n}.png')) for n in PLATES], [tone(Image.open(OUT / f'gen_{n}.png')) for n in GRATES])


def mock(seed='3'):
    """拿挑中的嵌板拼一屏看（640×360 美术像素，放大 2 倍）：一行行错开半格，像砌砖"""
    rnd = random.Random(int(seed))
    plates, grates = _picked()
    W, H = 640, 360
    im = Image.new('RGB', (W, H))
    last = None
    for r in range(-1, H // BH + 1):
        shift = (r % 2) * (BW // 2)
        for c in range(-1, W // BW + 2):
            pool = grates if grates and rnd.random() < 0.06 else plates
            t = rnd.choice(pool)
            while t is last and len(pool) > 1:
                t = rnd.choice(pool)
            last = t
            im.paste(t, (c * BW - shift, r * BH + 24))
    out = OUT / f'mock_{seed}.png'
    im.resize((W * 2, H * 2), Image.NEAREST).save(out)
    print(out, len(plates), len(grates))


def export():
    """挑中的嵌板 → public/assets/art/forge/forge_deck.png（每帧一块，钢板在前、格栅在后），登记 manifest"""
    import px_export_showroom as EX
    plates, grates = _picked()
    fr = plates + grates
    strip = Image.new('RGB', (BW * len(fr), BH))
    for i, f in enumerate(fr):
        strip.paste(f, (i * BW, 0))
    strip.save(ART / 'forge_deck.png')
    EX.upsert([{
        'id': 'forge_px_deck', 'type': 'spritesheet', 'path': 'art/forge/forge_deck.png', 'frameWidth': BW, 'frameHeight': BH,
        'frames': len(fr), 'displayHeight': BH * 2, 'pixelArt': True, 'status': 'sample',
        'grates': list(range(len(plates), len(fr))),
        'note': f'锻造室整张钢板地面的嵌板，每帧一块 {BW}×{BH}（屏幕 {BW * 2}×{BH * 2} = 4×3 个玩法格）：前 {len(plates)} 帧是钢板（整板、竖分、横分、拼板），'
                'grates 那几帧是铁格栅。每块四边自带半根铆接压条，两块挨着就是一根铁梁；代码一行行铺、隔行错开半块。不能翻转（亮边在上和左）。'
                'PixelLab generate-image-v2 按布局草图出的（tools/art/px_forge_floor.py），整块中位亮度对齐后锁地面色板。',
    }])
    print('forge_px_deck', len(plates), '块钢板 +', len(grates), '块格栅')


SOCKET_ANIM = 'anim_socket_8201'


def export_socket():
    """井口：盖板滑开的逐帧 → public/assets/art/forge/forge_socket.png（第 0 帧盖着、最后一帧全开），登记 manifest。
    铁框只用第 0 帧的（每帧都换成第 0 帧的框，框一格都不跳）；洞的位置从最后一帧量出来写进 manifest 的 open"""
    import numpy as np
    import px_export_showroom as EX
    fs = sorted((OUT / SOCKET_ANIM).glob('*.png'))
    frames = [np.asarray(tone(Image.open(f), target=None)) for f in fs]
    # 洞 = 盖着和全开两帧差得多的那一块（盖板变成了黑井）
    diff = np.abs(frames[0].astype(int) - frames[-1].astype(int)).sum(-1) > 90
    cols = np.where(diff.mean(0) > 0.5)[0]
    rows = np.where(diff.mean(1) > 0.5)[0]
    x0, x1, y0, y1 = int(cols.min()), int(cols.max()) + 1, int(rows.min()), int(rows.max()) + 1
    dark = diff
    inside = np.zeros(dark.shape, bool)
    inside[y0:y1, x0:x1] = True
    strip = Image.new('RGB', (SW * len(frames), SH))
    for i, f in enumerate(frames):
        g = frames[0].copy()
        g[inside] = f[inside]
        strip.paste(Image.fromarray(g, 'RGB'), (i * SW, 0))
    strip.save(ART / 'forge_socket.png')
    EX.upsert([{
        'id': 'forge_px_socket', 'type': 'spritesheet', 'path': 'art/forge/forge_socket.png', 'frameWidth': SW, 'frameHeight': SH,
        'frames': len(frames), 'displayHeight': SH * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
        'open': [x0, y0, x1, y1],
        'note': f'锻造室的机关井口 {SW}×{SH}（屏幕 {SW * 2}×{SH * 2} = 3×2 个玩法格），平贴在地上：一圈带铜铆钉的铁框 + 两扇对开的钢盖板。'
                f'{len(frames)} 帧 = 盖板滑开（第 0 帧盖着，最后一帧全开、露出井），合上倒着播；代码按进度挑帧。open = 井口那个洞在图里的位置（美术像素），'
                '机关从这个洞里升起来。PixelLab generate-image-v2 按布局草图出盖着的那张，animate-pixminimax 出滑开的逐帧；铁框每帧都用第 0 帧的。',
    }])
    print('forge_px_socket', len(frames), '帧，洞', [x0, y0, x1, y1])


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'sketch'
    {'sketch': sketch, 'gen': gen, 'sheet': sheet, 'mock': mock, 'export': export, 'anim': anim, 'export_socket': export_socket}[cmd](*sys.argv[2:])
