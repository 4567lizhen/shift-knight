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


# ───────── 熔炼槽（14 种接法）和通用边框件：都用井口那种「暗铁框 + 铜铆钉」 ─────────
C_IRON, C_IRON_HI, C_BRASS, C_BED = (70, 66, 60), (104, 98, 88), (196, 160, 84), (22, 20, 22)
T = 32                       # 槽的一格（一个玩法格）
T_FR, T_BED = (6, 26), (11, 21)   # 槽在格子里占的范围：铁框 6..26，槽底 11..21（manifest 的 bed，铁水只灌这一条）
# 两张图里每一格的接法（N=1 E=2 S=4 W=8，0 = 空地）：两张加起来 1–14 都有
TROUGH_SHEETS = {
    'trougha': [[6, 10, 14, 12], [5, 0, 5, 5], [3, 10, 11, 9]],
    'troughb': [[4, 0, 0, 4], [7, 10, 10, 13], [1, 2, 8, 1]],
}


def _trough_regions(mask):
    """一格里铁框、槽底各占哪些像素（按接法）：中间一个方块 + 往有接头的方向各伸一条"""
    import numpy as np
    fr = np.zeros((T, T), bool)
    bed = np.zeros((T, T), bool)
    for reg, (a, b) in ((fr, T_FR), (bed, T_BED)):
        reg[a:b, a:b] = True
        if mask & 1:
            reg[0:b, a:b] = True
        if mask & 4:
            reg[a:T, a:b] = True
        if mask & 8:
            reg[a:b, 0:b] = True
        if mask & 2:
            reg[a:b, a:T] = True
    return fr, bed


def trough_sketch(name):
    import numpy as np
    grid = TROUGH_SHEETS[name]
    im = Image.new('RGB', (BW, BH), C_PLATE[0])
    d = ImageDraw.Draw(im)
    # 底下垫几块钢板的缝，告诉模型周围是地板
    for x in (0, 64):
        for y in (0, 48):
            d.rectangle((x, y, x + 63, y + 47), outline=C_SEAM)
    for r, row in enumerate(grid):
        for c, m in enumerate(row):
            if not m:
                continue
            fr, bed = _trough_regions(m)
            pf = np.pad(fr, 1, constant_values=False)
            pb = np.pad(bed, 1, constant_values=False)
            # 框的外沿（挨着不是框的像素；格子边上接出去的那一侧不算）和贴着槽底的内沿画暗线
            ox, oy = c * T, r * T
            for y in range(T):
                for x in range(T):
                    if bed[y, x]:
                        im.putpixel((ox + x, oy + y), C_BED)
                    elif fr[y, x]:
                        nb = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
                        outer = any(0 <= nx < T and 0 <= ny < T and not fr[ny, nx] for nx, ny in nb)
                        inner = any(pb[ny + 1, nx + 1] for nx, ny in nb)
                        im.putpixel((ox + x, oy + y), C_SEAM if outer or inner else C_IRON)
            # 铜铆钉：框条中线上每 16 格一颗
            for k in (8, 24):
                for (x, y) in ((k, 8), (k, 23), (8, k), (23, k)):
                    if fr[y, x] and not bed[y, x] and pf[y + 1, x] and pf[y + 1, x + 2] and pf[y, x + 1] and pf[y + 2, x + 1]:
                        im.putpixel((ox + x, oy + y), C_BRASS)
    return im


KW, KH, K_TH, K_PER = 100, 64, 8, 12     # 边框件：四周 8 格厚的框，铆钉每 12 格一颗


def frame_sketch():
    im = Image.new('RGB', (KW, KH), C_SEAM)
    d = ImageDraw.Draw(im)
    d.rectangle((1, 1, KW - 2, KH - 2), fill=C_IRON)
    d.rectangle((1, 1, KW - 2, 2), fill=C_IRON_HI)
    d.rectangle((1, 1, 2, KH - 2), fill=C_IRON_HI)
    d.rectangle((K_TH - 1, K_TH - 1, KW - K_TH, KH - K_TH), fill=C_SEAM)
    _plate(d, (K_TH, K_TH, KW - K_TH, KH - K_TH), 1, rivets=False)
    for x in range(K_TH + 5, KW - K_TH, K_PER):
        for y in (3, KH - 5):
            d.rectangle((x, y, x + 1, y + 1), fill=C_BRASS)
    for y in range(K_TH + 5, KH - K_TH, K_PER):
        for x in (3, KW - 5):
            d.rectangle((x, y, x + 1, y + 1), fill=C_BRASS)
    for (x, y) in ((3, 3), (KW - 5, 3), (3, KH - 5), (KW - 5, KH - 5)):
        d.rectangle((x, y, x + 1, y + 1), fill=C_BRASS)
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
SOCKET_PICK = 'socketb_8116_4'
# 构件：名字 → (宽, 高, 草图, 描述[, 材质参考：concept（默认）/ socket])
JOBS = {k: (BW, BH, (lambda k=k: bay(k)), v + _FRAME) for k, v in BAYS.items()}
# 安静的大整板（第一批整板里三张带抢眼的大墨团 / 爪痕，没法用）：只写「均匀磨旧、只有细划痕和淡淡的烟灰」，不写油污
_QUIET = _STEEL.replace('a little soot and a few small dark oil stains, ', 'evenly worn all over with only fine scratches and faint soot, ')
JOBS['oneq'] = (BW, BH, lambda: bay('one'), 'one huge heavy steel floor plate ' + _QUIET + _FRAME)
JOBS['vsplitq'] = (BW, BH, lambda: bay('vsplit'), 'two heavy steel floor plates side by side, the left one wider, ' + _QUIET + _FRAME)
JOBS['socket'] = (SW, SH, socket_sketch, SOCKET)
# 第一次出井口被网站判「违反政策」（误判，同一句描述别的种子能过）：换个说法再备一份
SOCKET2 = ('a heavy rectangular steel floor panel seen from directly above (straight top-down, 90 degrees), fills the whole image edge to edge: '
           'a thick dark forged iron border frame with big round brass rivets all around it, and inside the frame two riveted cold blue-grey steel plates '
           'side by side that meet at a straight vertical seam in the middle, each plate has a small iron grip bar next to the seam, '
           'hand-hammered worn steel with fine scratches and soot, a thin light edge on the top and left of each part and a dark seam on the bottom and right, '
           'no rust red, no orange, no glow, no characters, evenly lit, no cast shadows')
JOBS['socketb'] = (SW, SH, socket_sketch, SOCKET2)
TROUGH = ('narrow empty casting channels sunk into a riveted steel floor, seen from directly above (straight top-down, 90 degrees), fills the whole image edge to edge: '
          'each channel is a dark sooty empty trough bed running between two dark forged iron frame strips with small round brass rivets, '
          'square corners, T junctions and closed square ends exactly as in the layout; around the channels the floor is cold dark blue-grey riveted steel plates; '
          'hand-hammered worn iron with fine scratches and soot, no liquid, no rust red, no orange, no glow, no characters, evenly lit, no cast shadows')
JOBS['trougha'] = (BW, BH, lambda: trough_sketch('trougha'), TROUGH, 'socket')
JOBS['troughb'] = (BW, BH, lambda: trough_sketch('troughb'), TROUGH, 'socket')
FRAME_KIT = ('a heavy rectangular steel floor panel seen from directly above (straight top-down, 90 degrees), fills the whole image edge to edge: '
             'a thick dark forged iron border frame of even width all around with big round brass rivets at regular intervals, and inside the frame one plain flat '
             'cold blue-grey steel plate, hand-hammered worn iron with fine scratches and soot, a thin light edge on the top and left and a dark seam on the bottom and right, '
             'no rust red, no orange, no glow, no characters, evenly lit, no cast shadows')
JOBS['frame'] = (KW, KH, frame_sketch, FRAME_KIT, 'socket')


def _concept_patch():
    """概念图 1 里一小块干净的地板（概念图是 2 倍放大的，缩回 1 倍）"""
    c = Image.open(CONCEPT).convert('RGB').crop((572, 432, 700, 528))
    return c.resize((64, 48), Image.BOX)


def _style(which='deck'):
    """管像素画法的那张图。第一轮用的是游戏里的铁柱（Jacky 认过的），但它身上是血和碳渍，
    后来连着八九批被网站判「违反政策」（出到两成就停）——换成已经过了样板的钢板 / 井口，不带血"""
    if which == 'pillar':
        p = Image.open(ART / 'forge_pillar.png').convert('RGBA')
        im = Image.new('RGBA', (144, 144), (0, 0, 0, 0))
        im.alpha_composite(p, ((144 - p.width) // 2, 1))
        return im
    if which == 'socket':
        return Image.open(OUT / f'gen_{SOCKET_PICK}.png').convert('RGBA')
    im = Image.new('RGBA', (BW, BH * 2), (0, 0, 0, 255))
    im.paste(Image.open(OUT / 'gen_vsplit_8101_2.png').convert('RGBA'), (0, 0))
    im.paste(Image.open(OUT / 'gen_hsplit_8104_0.png').convert('RGBA'), (0, BH))
    return im


def gen(kind, seed='8101'):
    w, h, fn, desc = JOBS[kind][:4]
    mat = JOBS[kind][4] if len(JOBS[kind]) > 4 else 'concept'
    sk = fn()
    tag = kind
    sk.save(OUT / f'sketch_{tag}.png')
    cp = _concept_patch()
    st = _style('socket' if mat == 'socket' else 'deck')
    refs = [
        {'image': b64(sk), 'size': {'width': w, 'height': h},
         'usage_description': 'the exact layout: where every steel plate, seam, rivet row, frame strip, bolt and grating is. '
                              'Its flat colors are only placeholders: paint real worn forged steel in their place, keep every edge where it is'},
        {'image': b64(cp), 'size': {'width': cp.width, 'height': cp.height},
         'usage_description': 'material and color only: this is how the steel floor plates look (dark cold blue-grey, mottled, riveted, oil stained)'},
    ]
    if mat == 'socket':
        # 槽、边框件：框的材质照已经定下来的井口（暗铁框 + 铜铆钉）
        so = Image.open(OUT / f'gen_{SOCKET_PICK}.png').convert('RGB')
        refs[1] = {'image': b64(so), 'size': {'width': so.width, 'height': so.height},
                   'usage_description': 'material and color only: the dark iron frame with brass rivets around this panel is exactly how every iron frame strip must look; '
                                        'the grey steel plates show the floor steel'}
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
PLATES = ['vsplit_8101_0', 'hsplit_8104_0', 'oneq_8170_1', 'patch_8103_0', 'vsplit_8101_1', 'ell_8190_3', 'hsplit_8104_1', 'one_8102_3',
          'vsplit_8101_2', 'hsplit_8104_2', 'oneq_8170_2', 'patch_8103_2', 'ell_8190_1', 'vsplit_8101_3', 'patch_8231_1', 'hsplit_8104_3']
# 第二轮（8170 起）拿过了样板的两块钢板当风格图：出来的图会连那两块板的拼法和污渍位置一起学过去（一批里一半像 hsplit_8104_0），
# 只挑了不像的；以后再加种类，风格图别用带具体拼法的板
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


# ───────── 导出：通用边框件、熔炼槽 ─────────
# 熔炼槽每种接法用哪张候选的哪一格：接法 → (候选名, 列, 行[, 逆时针转几个 90°])，或者 ('join', 接法甲, 接法乙, 'tb' | 'lr')。
# 全部出自同一张候选（trougha_8131_0：框条细、铆钉小、最干净）——别的候选框条粗细不一样，混着用接头处会跳：
# - 三通 7 / 13：同一张里的 14（东南西三通）转 90°。
# - 四个槽头：第二张草图（troughb）里画了，但出来的槽头比草图短一截、框条也更粗，接不上；
#   改成拿同一张里的两个拐角各取一半对起来（比如只接东的槽头 = 「东 + 南」拐角的上半 + 「北 + 东」拐角的下半），接缝落在槽底和同一根框条上，看不出来
TROUGH_PICK = {
    6: ('trougha_8131_0', 0, 0), 10: ('trougha_8131_0', 1, 0), 14: ('trougha_8131_0', 2, 0), 12: ('trougha_8131_0', 3, 0),
    5: ('trougha_8131_0', 3, 1), 3: ('trougha_8131_0', 0, 2), 11: ('trougha_8131_0', 2, 2), 9: ('trougha_8131_0', 3, 2),
    7: ('trougha_8131_0', 2, 0, 1), 13: ('trougha_8131_0', 2, 0, 3),
    2: ('join', 6, 3, 'tb'), 8: ('join', 12, 9, 'tb'), 4: ('join', 6, 12, 'lr'), 1: ('join', 3, 9, 'lr'),
}
# 边框件从井口第 0 帧上切：左、上、右、下四条框各多厚（美术像素），铆钉每 12 格一颗
K_THICK = (10, 6, 9, 5)


def export_frame():
    """通用边框件 → forge_frame.png：直接从定下来的井口铁框上切（保证是同一种框，不另出图）。
    9 帧 12×12（左上角、上边、右上角、左边、右边、左下角、下边、右下角、框里垫的钢板），每件贴着格子左上角放"""
    import px_export_showroom as EX
    im = Image.open(ART / 'forge_socket.png').convert('RGBA').crop((0, 0, SW, SH))
    L, Tp, R, B = K_THICK
    pieces = [
        im.crop((0, 0, L, Tp)), im.crop((11, 0, 23, Tp)), im.crop((SW - R, 0, SW, Tp)),
        im.crop((0, 8, L, 20)), im.crop((SW - R, 8, SW, 20)),
        im.crop((0, SH - B, L, SH)), im.crop((11, SH - B, 23, SH)), im.crop((SW - R, SH - B, SW, SH)),
        im.crop((58, 10, 70, 22)),
    ]
    strip = Image.new('RGBA', (12 * len(pieces), 12), (0, 0, 0, 0))
    for i, pc in enumerate(pieces):
        strip.alpha_composite(pc, (i * 12, 0))
    strip.save(ART / 'forge_frame.png')
    EX.upsert([{
        'id': 'forge_px_frame', 'type': 'spritesheet', 'path': 'art/forge/forge_frame.png', 'frameWidth': 12, 'frameHeight': 12,
        'frames': len(pieces), 'displayHeight': 24, 'pixelArt': True, 'status': 'sample', 'thick': list(K_THICK), 'period': 12,
        'note': '锻造室地上固定机关的铁框：从机关井口（forge_px_socket 第 0 帧）的铁框上切下来的九宫格件，所以和井口是同一种暗铁框 + 铜铆钉。'
                '每帧 12×12、件贴着格子左上角：0 左上角、1 上边、2 右上角、3 左边、4 右边、5 左下角、6 下边、7 右下角、8 框里垫的钢板（12×12 平铺）。'
                'thick = 左、上、右、下四条框各多厚（美术像素），边按 period（12，一个铆钉周期）平铺。代码拿它给传送带围一圈、给拉杆垫一块带框的板。',
    }])
    print('forge_px_frame', len(pieces), '件')


def trough_cells(name):
    """把槽的候选图按格子切开拼一张带编号的图，方便挑（每格上面写 接法:列,行）"""
    fs = sorted(OUT.glob(f'gen_{name}_*.png'))
    grid = TROUGH_SHEETS[name]
    im = Image.new('RGB', (len(fs) * (BW * 4 + 16), BH * 4 + 24), (20, 20, 24))
    d = ImageDraw.Draw(im)
    for i, f in enumerate(fs):
        s = Image.open(f).convert('RGB').resize((BW * 4, BH * 4), Image.NEAREST)
        x = i * (BW * 4 + 16)
        im.paste(s, (x, 24))
        d.text((x + 2, 4), f.stem[4:], fill=(255, 230, 150))
        for r, row in enumerate(grid):
            for c, m in enumerate(row):
                d.rectangle((x + c * 128, 24 + r * 128, x + c * 128 + 127, 24 + r * 128 + 127), outline=(255, 64, 160))
                d.text((x + c * 128 + 4, 24 + r * 128 + 4), str(m), fill=(255, 255, 0))
    out = OUT / f'cells_{name}.png'
    im.save(out)
    print(out, len(fs))


def _trough_tile(m, cache):
    """一种接法的那一格（RGBA，槽和框以外透明）。透明不照草图一刀切（出来的槽比草图宽窄差一两格）：
    草图里槽的范围往外放 1 格以内，偏蓝的亮像素（= 周围的钢板）挖掉，剩下的黑槽底、暗铁框、铜铆钉留着；再去掉零星的碎点"""
    import cv2
    import numpy as np
    if m in cache:
        return cache[m]
    pick = TROUGH_PICK[m]
    if pick[0] == 'join':
        ta, tb = np.asarray(_trough_tile(pick[1], cache)), np.asarray(_trough_tile(pick[2], cache))
        out = ta.copy()
        if pick[3] == 'tb':
            out[T // 2:] = tb[T // 2:]
        else:
            out[:, T // 2:] = tb[:, T // 2:]
        cache[m] = Image.fromarray(out, 'RGBA')
        return cache[m]
    name, c, r = pick[:3]
    rot = pick[3] if len(pick) > 3 else 0
    base = (TROUGH_SHEETS[name.split('_')[0]][r][c])
    box = (c * T, r * T, c * T + T, r * T + T)
    raw = Image.open(OUT / f'gen_{name}.png').convert('RGB')
    cell = np.asarray(tone(raw, target=None).convert('RGBA').crop(box)).copy()
    fr, _ = _trough_regions(base)
    near = cv2.dilate(fr.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    # 钢板 = 明显偏蓝、不太暗（拿锁色板之前的原色判断：铁框是偏黄的暗灰，锁了色板就分不出来了）
    lab = cv2.cvtColor(np.asarray(raw.crop(box)).astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
    plate = (lab[..., 2] < -4) & (lab[..., 0] > 30)
    # 草图范围以外放出去的那 1 格只收不太黑、不偏蓝的（框的边）；黑的、偏蓝的是周围钢板的缝戳进来的小茬，不要
    keep = (fr | (near & (lab[..., 0] > 16) & (lab[..., 2] > -1.5))) & ~plate
    # 去掉和槽不连着的碎点
    n, lbl, stats, _ = cv2.connectedComponentsWithStats(keep.astype(np.uint8), connectivity=4)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 12:
            keep[lbl == i] = False
    cell[~keep, 3] = 0
    cell[~keep, :3] = 0
    tile = Image.fromarray(cell, 'RGBA')
    if rot:
        tile = tile.rotate(90 * rot)
    cache[m] = tile
    return tile


def export_trough():
    """熔炼槽 → forge_trough.png：每种接法一帧 32×32（槽和框以外透明，叠在地板上），manifest 的 connections 写每帧的接法、bed 写槽底那几行"""
    import px_export_showroom as EX
    masks = sorted(TROUGH_PICK)
    cache = {}
    strip = Image.new('RGBA', (T * len(masks), T), (0, 0, 0, 0))
    for i, m in enumerate(masks):
        strip.alpha_composite(_trough_tile(m, cache), (i * T, 0))
    strip.save(ART / 'forge_trough.png')
    EX.upsert([{
        'id': 'forge_px_trough', 'type': 'spritesheet', 'path': 'art/forge/forge_trough.png', 'frameWidth': T, 'frameHeight': T,
        'frames': len(masks), 'displayHeight': T * 2, 'pixelArt': True, 'status': 'sample', 'connections': masks, 'bed': list(T_BED),
        'note': '锻造室空的熔炼槽，每帧 32×32，叠在地板上（槽和框以外透明）。connections = 每帧接哪几个方向（N=1 E=2 S=4 W=8 相加），代码按相邻的格子挑帧。'
                f'槽底是第 {T_BED[0]}–{T_BED[1] - 1} 行 / 列（bed），铁水只灌这一条；两边各一条暗铁框 + 铜铆钉（和机关井口同一种框，2026-11-29 重出，'
                '原来是米白色的槽沿）。PixelLab generate-image-v2 按布局草图出的一张图按格子切开；三通 7 / 13 是 14 转 90°，四个槽头是两个拐角各取一半对起来的。',
    }])
    print('forge_px_trough', len(masks), '种接法', masks)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'sketch'
    {'sketch': sketch, 'gen': gen, 'sheet': sheet, 'mock': mock, 'export': export, 'anim': anim, 'export_socket': export_socket, 'export_frame': export_frame, 'export_trough': export_trough, 'trough_cells': trough_cells}[cmd](*sys.argv[2:])
