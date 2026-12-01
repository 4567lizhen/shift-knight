"""教学关最后一步：地上箭头上方浮着的「工作台小图标」ui_tut_bench_icon（2026-12-01 主线派活）。
Jacky：「箭头上面带这个工作台的这么一个小的 logo，这样的话玩家才知道这个箭头是要干嘛的。」

工作台本体是 village_px_workbench（52×38，Jacky 选的铁匠工作台）。图标是它的简化版，约 16–20 美术像素宽，游戏里 2 倍显示，
浮在橙色沙地上；单帧，锚点底边中点，1 格纯黑外轮廓。先出三个方向给 Jacky 挑：
    A 彩色小工作台（木台面 + 右端黄铜台钳 + 背后工具板，和改造图标 ui_mod_* 一样的彩色画法）
    B 深色圆章里放小工作台（暗铁圆盘 + 黄铜边，和升级卡徽章 ui_card_glyphs 一套）
    C 奶白工作台图标（奶白身子 + 黑边，和教学关鼠标 / 键帽 ui_tut_* 一套，和地上白粉箭头同色系）

    python tools/art/px_tut_bench.py gen <A|B|C> [种子]      → raw/art/pixellab/production/tut_bench/<方向>_<种子>/NN.png + _contact.png
    python tools/art/px_tut_bench.py pixen <种子...>          → A 方向另一条路：工作台原图缩小当草图，整张重画（只当输入）
    python tools/art/px_tut_bench.py sheet A=.. B=.. C=..    → 候选放到沙地 + 箭头上，按游戏里的 2 倍拼样图

第二轮（Jacky：「把这个工作台的东西和箭头 UI 融合到一块儿，让箭头本身就是工作台的标识就行了」→ 三种摆法里「用 ①」）：
浮动图标不要了，改成白粉箭头的箭杆中间断开、画一个白粉工作台 ui_tut_bench_chalk（贴地、单色、不转、无黑边）。
    python tools/art/px_tut_bench.py merge                   → 三种摆法样图（白粉工作台是拿 A 候选抽出来临时凑的）
    CHALK_V=2|3|4 python tools/art/px_tut_bench.py chalkpx <种子...>  → 白粉工作台 edit-image-pixen（不同输入 / 说法，见函数里）
    python tools/art/px_tut_bench.py chalksheet <名...>      → 候选放进 ① 的箭头里（两个朝向）
    python tools/art/px_tut_bench.py export                  → 定稿 CHALK_PICK：裁外框、锁白粉色、质检、进 public + manifest
"""
import base64
import io
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
PX = ASSETS / 'art' / 'ui' / 'px'
BENCH = ASSETS / 'art' / 'village' / 'px' / 'workbench.png'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'tut_bench'

TAIL = ('Very simple bold shapes and few colours so it reads at a tiny size, a clean 1-pixel pure black outline around the whole icon, '
        'nothing else, transparent background, pixel art')
BENCH_TXT = ('a small blacksmith workbench seen straight from the front and a little from above (not rotated, its long front edge '
             'perfectly horizontal, like the style reference): a thick warm brown wooden tabletop with a brass rivet band, '
             'short sturdy legs, a bright brass vise clamped on its right end, a dark wooden tool board standing along its back edge with a '
             'hammer and tongs hanging on it')
JOBS = {
    'A': ((24, 24), 'bench', 'A tiny game icon of ' + BENCH_TXT + '. ' + TAIL),
    'B': ((24, 24), 'badge', 'A tiny round game icon badge: a dark iron disc with a thin polished brass rim and spikes like the style reference; in '
                             'the middle of the dark disc a very small simple workbench: brown wooden tabletop on two short legs, a bright brass vise '
                             'on its right end, a hammer standing behind it. ' + TAIL),
    # C 第二版：第一版（奶白工作台本身）读成马桶 / 打印机，看不出是工作台 → 改成奶白小牌上放彩色小工作台
    'C2': ((28, 24), 'key', 'A tiny game icon: a small cream-white rounded square sign plate like the keyboard keycap in the style reference '
                            '(cream-white face, darker tan bottom edge), with a 1-pixel pure black outline; on its face a small brown wooden workbench '
                            'seen from the front: tabletop on two short legs, a bright brass vise on its right end, a hammer hanging above it. '
                            'Bold simple shapes, readable at a tiny size, transparent background, pixel art'),
    # B 第二版：升级卡徽章里塞工作台（B_pixen）缩到 32 格里看不出是什么 → 奶白圆牌上放 A 那张彩色小工作台（拿 A 的候选当画法参考）
    'B2': ((28, 28), 'pickA', 'A tiny round game marker icon: a round cream-white plaque with a slightly darker tan rim and a 1-pixel pure black '
                              'outline; in its middle the same small front-view blacksmith workbench as the style reference, filling most of the '
                              'plaque: brown wooden tabletop with a rivet band, short legs, a tool board behind with a hammer, a brass vise on the '
                              'right end. Bold simple shapes, readable at a tiny size, transparent background, pixel art'),
    'C': ((24, 24), 'mouse', 'A tiny cream-white game icon of a blacksmith workbench, drawn like the cream-white computer mouse icon in the style '
                             'reference: cream-white body with light tan shading, seen straight from the front and a little from above, not rotated, its long tabletop horizontal: a thick tabletop on short legs, '
                             'a vise on its right end, a tool board along its back edge with a hammer hanging on it, small warm gold accents on the vise. ' + TAIL),
}


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return base64.b64encode(b.getvalue()).decode()


def style(kind):
    if kind == 'bench':
        return Image.open(BENCH).convert('RGBA')
    if kind == 'pickA':
        im = Image.open(OUT / 'A_9621' / '00.png').convert('RGBA')
        return im.crop(im.getbbox())
    if kind == 'key':
        return Image.open(PX / 'ui_tut_key_w.png').convert('RGBA').crop((0, 0, 15, 20))
    if kind == 'badge':
        return Image.open(PX / 'ui_card_glyphs.png').convert('RGBA').crop((0, 0, 32, 32))
    im = Image.open(PX / 'ui_tut_mouse.png').convert('RGBA')
    return im.crop((0, 0, 21, 19))


def save_all(imgs, d):
    d.mkdir(parents=True, exist_ok=True)
    for i, it in enumerate(imgs):
        data = it.get('base64') if isinstance(it, dict) else it
        if isinstance(data, str) and data.startswith('data:'):
            data = data.split(',', 1)[1]
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(d / f'{i:02d}.png')
    import px_kit as K
    K.contact(d, z=6, cols=8)


def gen(name, seed='9601'):
    (w, h), kind, desc = JOBS[name]
    st = style(kind)
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': {'type': 'base64', 'base64': b64(st)}, 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': True, 'outline': True, 'detail': False, 'shading': True}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('没出成：' + json.dumps(res, ensure_ascii=False)[:400])
    imgs = (res.get('last_response') or {}).get('images') or []
    P.log_usage('/generate-image-v2', {'name': name, 'seed': int(seed), 'size': [w, h], 'job': jid}, {}, f'教学关工作台图标 {name}')
    save_all(imgs, OUT / f'{name}_{seed}')
    print(name, seed, len(imgs), '张，花了', round(before - P.generations_left(), 2), '次，余额', round(P.generations_left(), 1), flush=True)


def sketch_small(width=20, canvas=32):
    """工作台原图缩到 width 宽当草图（只当 PixelLab 的输入，不进游戏）"""
    im = Image.open(BENCH).convert('RGBA')
    im = im.crop(im.getbbox())
    h = round(im.height * width / im.width)
    sm = im.resize((width, h), Image.BOX)
    a = np.asarray(sm).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    c = Image.new('RGBA', (canvas, canvas))
    c.alpha_composite(Image.fromarray(a), ((canvas - width) // 2, canvas - h - 4))
    return c


def pixen(*seeds):
    d = OUT / 'A_pixen'
    d.mkdir(parents=True, exist_ok=True)
    sk = sketch_small()
    sk.save(d / '_sketch.png')
    desc = ('Redraw this as a clean tiny game icon of the same workbench, same front 3/4 view: brown wooden tabletop, short legs, brass vise '
            'on the right end, tool board along the back with a hammer and tongs. Bold simple shapes, few colours, 1-pixel pure black outline, '
            'transparent background, pixel art')
    before = P.generations_left()
    for s in seeds:
        r = P.call('POST', '/edit-image-pixen', {'image': {'type': 'base64', 'base64': b64(sk)}, 'description': desc, 'seed': int(s),
                                                 'no_background': True}, timeout=300)
        j = P.wait_job(r['background_job_id'], quiet=True) if r.get('background_job_id') else {'status': 'completed', 'last_response': r}
        if j.get('status') != 'completed':
            print(s, '失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:200])
            continue
        res = j.get('last_response') or {}
        img = res.get('image') or (res.get('images') or [None])[0]
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(d / f'{s}.png')
        P.log_usage('/edit-image-pixen', {'seed': int(s)}, {}, '教学关工作台图标 A 缩小重画')
    import px_kit as K
    K.contact(d, z=6, cols=8)
    print('pixen', len(seeds), '张，花了', round(before - P.generations_left(), 2), '次，余额', round(P.generations_left(), 1))


BADGE_DESC = ('Replace only the cream-white sword symbol in the dark centre with a small bold front-view blacksmith workbench filling most of '
              'the dark disc: brown wooden tabletop on two short legs, a bright brass vise on its right end, a tool board behind with a hammer. '
              'Keep the round brass badge frame, its spikes, the dark iron disc and the 1-pixel black outline exactly the same. Crisp pixel art')


def badge(*seeds):
    """B 方向：升级卡徽章（ui_card_glyphs 第 0 个）整张给 edit-image-pixen，把剑换成工作台（和攻速 / 路线徽章同一个做法）"""
    d = OUT / 'B_pixen'
    d.mkdir(parents=True, exist_ok=True)
    src = style('badge')
    before = P.generations_left()
    for s in seeds:
        r = P.call('POST', '/edit-image-pixen', {'image': {'type': 'base64', 'base64': b64(src)}, 'description': BADGE_DESC, 'seed': int(s),
                                                 'no_background': True}, timeout=300)
        j = P.wait_job(r['background_job_id'], quiet=True) if r.get('background_job_id') else {'status': 'completed', 'last_response': r}
        if j.get('status') != 'completed':
            print(s, '失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:200])
            continue
        res = j.get('last_response') or {}
        img = res.get('image') or (res.get('images') or [None])[0]
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(d / f'{s}.png')
        P.log_usage('/edit-image-pixen', {'seed': int(s)}, {}, '教学关工作台图标 B 徽章')
    print('badge', len(seeds), '张，花了', round(before - P.generations_left(), 2), '次，余额', round(P.generations_left(), 1))


# ───────────────────────── 放到沙地 + 箭头上看（游戏里的大小） ─────────────────────────
YARD = ASSETS / 'art' / 'village' / 'px' / 'yard.png'
# 箭头的数照 src/data/tutorial.ts 的 benchGuide（屏幕像素）
ARROW = dict(dist=72, len=136, headLen=46, headW=36, shaft=7, squash=0.8, at=0.45, lift=34, chalk=(0xf4, 0xef, 0xe0))


def _bin(im):
    a = np.asarray(im.convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    return Image.fromarray(a)


def black_rim(im):
    """外轮廓锁成纯黑：挨着透明的那一圈里，偏暗的格子（近黑 / 深棕描边）一律换成 #000（只换颜色，不动形状）"""
    a = np.asarray(im.convert('RGBA')).copy()
    op = a[..., 3] > 0
    pad = np.pad(op, 1)
    rim = op & (~pad[:-2, 1:-1] | ~pad[2:, 1:-1] | ~pad[1:-1, :-2] | ~pad[1:-1, 2:])
    lum = a[..., :3].astype(int) @ np.array([299, 587, 114]) // 1000
    m = rim & (lum < 70)
    a[m, :3] = 0
    return Image.fromarray(a)


def scene(icon, scale=2.0, angle=34, crop=(700, 690), size=(170, 124), foot=(74, 116)):
    """练武场地面（yard.png 原图裁一块）放大 2 倍 = 游戏里的样子；骑士站在 foot（屏幕像素），白粉箭头照代码的画法朝 angle 度，
    图标立在箭杆 at 处往上 lift。返回 (画面, 图标外框)"""
    import math
    import random
    S = 2
    g = Image.open(YARD).convert('RGBA').crop((crop[0], crop[1], crop[0] + size[0], crop[1] + size[1]))
    W, H = size[0] * S, size[1] * S
    im = g.resize((W, H), Image.NEAREST)
    A = ARROW
    a = math.radians(angle)
    ux, uy = math.cos(a), math.sin(a)
    kx, ky = foot
    ov = Image.new('RGBA', (W, H))
    px = ov.load()
    rnd = random.Random(3)
    seen = set()

    def put(al, ac):
        if rnd.random() < 0.12:
            return
        x = int(round((kx + ux * al - uy * ac) / S)) * S
        y = int(round((ky + (uy * al + ux * ac) * A['squash']) / S)) * S
        if (x, y) in seen:
            return
        seen.add((x, y))
        for dx in range(S):
            for dy in range(S):
                if 0 <= x + dx < W and 0 <= y + dy < H:
                    px[x + dx, y + dy] = A['chalk'] + (230,)
    neck = A['dist'] + A['len'] - A['headLen']
    al = A['dist']
    while al < neck:
        ac = -A['shaft']
        while ac <= A['shaft']:
            put(al, ac)
            ac += S
        al += S
    al = neck
    while al <= A['dist'] + A['len']:
        w = A['headW'] * (1 - (al - neck) / A['headLen'])
        ac = -w
        while ac <= w:
            put(al, ac)
            ac += S
        al += S
    im.alpha_composite(ov)
    kn = Image.open(ASSETS / 'art' / 'characters' / 'px' / 'knight_px_glide_south_east.png').convert('RGBA').crop((0, 0, 68, 68))
    kn = kn.resize((136, 136), Image.NEAREST)
    im.alpha_composite(kn, (kx - 68, ky - 102))
    al = A['dist'] + A['len'] * A['at']
    ix = kx + ux * al
    gy = ky + uy * al * A['squash']
    ic = icon.resize((round(icon.width * scale), round(icon.height * scale)), Image.NEAREST)
    x0, y0 = int(round(ix - ic.width / 2)), int(round(gy - A['lift'] - ic.height))
    im.alpha_composite(ic, (x0, y0))
    return im, (x0, y0, x0 + ic.width, y0 + ic.height)


def _font(n):
    from PIL import ImageFont
    return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', n)


LABELS = {'A': 'A 彩色小工作台|照原工作台简化：背后工具板、铆钉木台面、右头黄铜台钳；最像原来那张',
          'B': 'B 奶白圆牌 + 彩色小工作台|圆牌把它和沙地隔开，看着更像个标记；比 A 大一圈',
          'C': 'C 奶白小工作台|和教学关键帽、鼠标同一个奶白色，最显眼；但最小，也最不像原来那张'}


def sheet(*picks):
    """picks：方向=文件（相对 OUT），比如 A=A_9621/00.png C=C2_9631/03.png；第一行固定是现在的占位（工作台原图缩一半）"""
    from PIL import ImageDraw
    rows = [('现在的占位|工作台原图缩小一半（代码先拿它顶着）', Image.open(BENCH).convert('RGBA'), 1.0)]
    for pk in picks:
        lab, f = pk.split('=', 1)
        im = black_rim(_bin(Image.open(OUT / f)))
        im = im.crop(im.getbbox())
        rows.append((LABELS.get(lab, lab), im, 2.0))
    Z = 2                                   # 整张再放大 2 倍，好看清
    panels = []
    for lab, im, sc in rows:
        pic, box = scene(im, scale=sc)
        panels.append((lab, im, pic, box))
    pw, ph = panels[0][2].size
    out = Image.new('RGB', (40 + pw * Z + 60 + 260 + 40, 170 + len(panels) * (ph * Z + 120)), (22, 20, 26))
    d = ImageDraw.Draw(out)
    d.text((20, 16), '教学关箭头上的工作台小图标：三个方向', font=_font(40), fill=(245, 232, 200))
    d.text((20, 74), '左边 = 游戏里的样子（练武场沙地原图 + 照代码画的白粉箭头 + 骑士），整张再放大 2 倍；', font=_font(22), fill=(180, 176, 168))
    d.text((20, 104), '右边 = 图标本身放大。浮动、一闪一闪是代码做的，这里是静止的一帧；蓝框 = 图标。', font=_font(22), fill=(180, 176, 168))
    y = 156
    for lab, im, pic, box in panels:
        t1, t2 = lab.split('|')
        d.text((20, y), t1 + f'（{im.width}×{im.height} 美术像素）', font=_font(32), fill=(255, 200, 61))
        d.text((20, y + 44), t2, font=_font(22), fill=(220, 214, 200))
        y += 80
        big = pic.resize((pw * Z, ph * Z), Image.NEAREST).convert('RGB')
        bd = ImageDraw.Draw(big)
        bd.rectangle([box[0] * Z - 6, box[1] * Z - 6, box[2] * Z + 5, box[3] * Z + 5], outline=(80, 200, 255), width=3)
        out.paste(big, (40, y))
        zx = 40 + pw * Z + 60
        zoom = min(10, 260 // im.width)
        bg = Image.new('RGBA', im.size, (214, 140, 64, 255))
        bg.alpha_composite(im)
        out.paste(bg.resize((im.width * zoom, im.height * zoom), Image.NEAREST).convert('RGB'), (zx, y + 20))
        d.text((zx, y + 30 + im.height * zoom), f'放大 {zoom} 倍', font=_font(20), fill=(150, 146, 140))
        y += ph * Z + 44
    dst = ROOT / 'review' / '美术样张' / '教学关' / '工作台小图标_候选.png'
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)


# ───────────────────────── 第二轮：箭头本身就是工作台的标识（布局样图） ─────────────────────────
# 2026-12-01 Jacky 看了三个浮动图标：「把这个工作台的东西和箭头 UI 融合到一块儿，让箭头本身就是工作台的标识就行了。」
# 先拼布局给他挑；样图里的白粉工作台是拿 A 候选（A_9621/01）抽出来的剪影凑的，只看摆法，定了再用 PixelLab 正式画白粉图案。
LAYOUTS = {
    'gap': ('① 箭杆中间画工作台', '整支还是现在的白粉箭头（加长一点），箭杆中间断开，画一个白粉工作台；箭头跟着转，工作台一直正着'),
    'tip': ('② 箭尖换成工作台', '一道白粉杆从骑士脚边引出去，尽头不画三角，画一个白粉工作台'),
    'sign': ('③ 宽箭头里抠出工作台', '箭头加宽、实心白粉，工作台的线条在箭杆里抠出来露出沙地（像路牌）'),
}


def chalk_pic(src='A_9621/01.png'):
    """样图用的白粉工作台：A 候选里不暗的格子 = 白粉，暗线（描边、木纹缝）= 空，露出沙地。返回 (白粉, 暗线) 两张布尔图"""
    a = np.asarray(Image.open(OUT / src).convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    ys, xs = np.nonzero(a[..., 3])
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    lum = a[..., :3].astype(int) @ np.array([299, 587, 114]) // 1000
    op = a[..., 3] > 0
    return op & (lum >= 45), op & (lum < 45)


def merge_scene(layout, angle, foot, size=(170, 156), crop=(690, 640), pic='A_9621/01.png'):
    import math
    import random
    S = 2
    g = Image.open(YARD).convert('RGBA').crop((crop[0], crop[1], crop[0] + size[0], crop[1] + size[1]))
    W, H = size[0] * S, size[1] * S
    im = g.resize((W, H), Image.NEAREST)
    sq = ARROW['squash']
    a = math.radians(angle)
    ux, uy = math.cos(a), math.sin(a)
    kx, ky = foot
    chalk, ink = chalk_pic(pic)
    ph, pw = chalk.shape
    rnd = random.Random(5)
    cells = {}                 # (x, y) 屏幕格 → True 白粉 / False 抠空（抠空优先）
    picc = set()               # 工作台图案占的格子：不随机缺点（缺了就认不出）

    def to_screen(al, ac):
        return (int(round((kx + ux * al - uy * ac) / S)) * S, int(round((ky + (uy * al + ux * ac) * sq) / S)) * S)

    def put(al, ac):
        p = to_screen(al, ac)
        cells.setdefault(p, True)

    def stamp(cx, cy, mode):
        """工作台图案正着贴在地上 (cx, cy) 为中心。mode = 'chalk'：白粉剪影；'cut'：只把暗线抠空"""
        x0, y0 = int(round((cx - pw * S / 2) / S)) * S, int(round((cy - ph * S / 2) / S)) * S
        for j in range(ph):
            for i in range(pw):
                p = (x0 + i * S, y0 + j * S)
                if chalk[j, i] or ink[j, i]:
                    picc.add(p)
                if mode == 'chalk':
                    if chalk[j, i]:
                        cells[p] = True
                    elif ink[j, i] and cells.get(p):
                        cells[p] = False
                else:
                    if ink[j, i]:
                        cells[p] = False
                    elif chalk[j, i]:
                        cells.setdefault(p, True)

    def shaft(al0, al1, half, skip=None):
        al = al0
        while al < al1:
            if not (skip and skip[0] <= al <= skip[1]):
                ac = -half
                while ac <= half:
                    put(al, ac)
                    ac += S
            al += S

    def head(al0, length, half):
        al = al0
        while al <= al0 + length:
            w = half * (1 - (al - al0) / length)
            ac = -w
            while ac <= w:
                put(al, ac)
                ac += S
            al += S
    dist = ARROW['dist']
    if layout == 'gap':
        L, hl, hw, sh = 180, 46, 36, 7
        neck = dist + L - hl
        c = dist + (neck - dist) * 0.5
        gap = max(pw, ph) * S * 0.62
        shaft(dist, neck, sh, skip=(c - gap, c + gap))
        head(neck, hl, hw)
        cx, cy = to_screen(c, 0)
        stamp(cx, cy, 'chalk')
    elif layout == 'tip':
        L, sh = 130, 7
        shaft(dist, dist + L, sh)
        end = dist + L + max(pw, ph) * S * 0.62
        cx, cy = to_screen(end, 0)
        stamp(cx, cy, 'chalk')
    else:
        L, hl, hw, sh = 196, 54, 50, 27
        neck = dist + L - hl
        shaft(dist, neck, sh)
        head(neck, hl, hw)
        c = dist + (neck - dist) * 0.5
        cx, cy = to_screen(c, 0)
        stamp(cx, cy, 'cut')
    ov = Image.new('RGBA', (W, H))
    px = ov.load()
    for (x, y), on in cells.items():
        if not on or (p_ := (x, y)) not in picc and rnd.random() < 0.12:
            continue
        for dx in range(S):
            for dy in range(S):
                if 0 <= x + dx < W and 0 <= y + dy < H:
                    px[x + dx, y + dy] = ARROW['chalk'] + (235,)
    im.alpha_composite(ov)
    kn = Image.open(ASSETS / 'art' / 'characters' / 'px' / 'knight_px_glide_south_east.png').convert('RGBA').crop((0, 0, 68, 68))
    im.alpha_composite(kn.resize((136, 136), Image.NEAREST), (kx - 68, ky - 102))
    return im


# ───────────────────────── 正式画白粉工作台（Jacky：「用 ①」） ─────────────────────────
CHALK_PAL = ['#f4efe0', '#ddd5c2']          # 箭头的白粉色（tutorial.ts marker.chalk）+ 暗一档
CHALK_DESC = ('A simple pictogram of a blacksmith workbench drawn in solid white chalk on the ground, seen from the front: a tool board on the '
              'back with a hammer shape, a thick tabletop, short legs and a vise on its right end, all filled white chalk shapes separated by '
              'thin gaps. Only white chalk, no outline, no other colours, flat, transparent background, pixel art')


def chalk_mock(canvas=32):
    """布局样图里那张临时白粉剪影（A_9621/01 抽出来的）放在 canvas 见方的透明底上，只当 PixelLab 的输入"""
    c, _ = chalk_pic()
    a = np.zeros(c.shape + (4,), np.uint8)
    a[c] = (0xf4, 0xef, 0xe0, 255)
    im = Image.fromarray(a)
    out = Image.new('RGBA', (canvas, canvas))
    out.alpha_composite(im, ((canvas - im.width) // 2, (canvas - im.height) // 2))
    return out


def chalk_v2(seed='9651'):
    st = chalk_mock()
    st = st.crop(st.getbbox())
    body = {'description': CHALK_DESC, 'image_size': {'width': 26, 'height': 26}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': {'type': 'base64', 'base64': b64(st)}, 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': False, 'detail': False, 'shading': False},
            'target_palette': {'colors': CHALK_PAL, 'name': 'chalk'}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('没出成：' + json.dumps(res, ensure_ascii=False)[:400])
    imgs = (res.get('last_response') or {}).get('images') or []
    P.log_usage('/generate-image-v2', {'name': 'chalk', 'seed': int(seed), 'job': jid}, {}, '教学关白粉工作台')
    save_all(imgs, OUT / f'chalk_{seed}')
    print('chalk', seed, len(imgs), '张，花了', round(before - P.generations_left(), 2), '次，余额', round(P.generations_left(), 1), flush=True)


def chalk_pixen(*seeds):
    d = OUT / 'chalk_pixen'
    d.mkdir(parents=True, exist_ok=True)
    sk = chalk_mock()
    sk.save(d / '_input.png')
    desc = ('Redraw this as a clean simple pictogram of the same blacksmith workbench in solid white chalk: tool board on the back with a '
            'hammer, thick tabletop, short legs, vise on the right end; filled white shapes separated by thin gaps, no outline, only white')
    if os.environ.get('CHALK_V') == '4':
        # 第三批 9683 整块连着、工具挂在横梁上，只差台钳那里两个 1 格小洞、横梁上多一颗凸点 → 整张拿去重画，不在原图上补
        sk = Image.open(d / '9683.png').convert('RGBA')
        desc = ('Redraw this same white chalk workbench pictogram: tool rack frame on the tabletop with a hammer and tongs hanging from its '
                'top bar, thick tabletop, two legs, vise on the right end. The tabletop and the vise are one solid filled shape with no tiny '
                'gaps, nothing sticks out above the top bar. No loose pixels, no outline, only white')
    elif os.environ.get('CHALK_V') == '3':
        # 第二批 9676 最干净，但工具架和台面中间空一行、成了两块，还有几颗单点 → 拿它当输入，要连成一整块
        sk = Image.open(d / '9676.png').convert('RGBA')
        desc = ('Redraw this white chalk workbench pictogram as one connected solid shape: the tool rack is a frame whose two side posts '
                'stand directly on the tabletop, a hammer, tongs and a saw hang from its top bar, thick tabletop, two short legs, vise on the '
                'right end. No loose single pixels, no outline, only white')
    elif os.environ.get('CHALK_V') == '2':
        # 第一批 9662 那张（背后一排挂着的工具画成竖条 + 实心台面 + 腿 + 右头台钳）最像工作台 → 往那个方向说
        desc = ('Redraw this as a clean simple pictogram of the same blacksmith workbench in solid white chalk: a row of tools hanging upright '
                'above the tabletop (hammer, tongs, saw, file), a thick solid tabletop, two short legs, a big vise sticking out on the right '
                'end; flat filled white shapes, no outline, only white')
    before = P.generations_left()
    for s in seeds:
        r = P.call('POST', '/edit-image-pixen', {'image': {'type': 'base64', 'base64': b64(sk)}, 'description': desc, 'seed': int(s),
                                                 'no_background': True}, timeout=300)
        j = P.wait_job(r['background_job_id'], quiet=True) if r.get('background_job_id') else {'status': 'completed', 'last_response': r}
        if j.get('status') != 'completed':
            print(s, '失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:200])
            continue
        res = j.get('last_response') or {}
        img = res.get('image') or (res.get('images') or [None])[0]
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(d / f'{s}.png')
        P.log_usage('/edit-image-pixen', {'seed': int(s)}, {}, '教学关白粉工作台 重画')
    print('chalk pixen', len(seeds), '张，花了', round(before - P.generations_left(), 2), '次，余额', round(P.generations_left(), 1))


def chalk_sheet(*names):
    """正式白粉图案候选放进 ① 的箭头里（两个朝向），右边图案本身放大"""
    from PIL import ImageDraw
    Z = 2
    views = [(34, (64, 108)), (112, (236, 106))]
    rows = []
    for n in names:
        f = f'chalk_pixen/{n}.png'
        rows.append((n, [merge_scene('gap', a, ft, pic=f) for a, ft in views], _bin(Image.open(OUT / f))))
    pw_, ph_ = rows[0][1][0].size
    W = 40 + 2 * (pw_ * Z + 30) + 240
    out = Image.new('RGB', (W, 150 + len(rows) * (ph_ * Z + 80)), (22, 20, 26))
    d = ImageDraw.Draw(out)
    d.text((20, 16), '① 箭杆中间画工作台：正式白粉图案的候选', font=_font(40), fill=(245, 232, 200))
    d.text((20, 74), 'PixelLab 画的白粉工作台（背后工具架挂着锤子、钳子，实心台面，两条腿，右头台钳），都过了轮廓质检。', font=_font(22), fill=(180, 176, 168))
    d.text((20, 104), '游戏里的样子再放大 2 倍；箭头缺点、一闪一闪是代码画的，工作台图案本身是完整的。右边 = 图案放大 8 倍。', font=_font(22), fill=(180, 176, 168))
    y = 150
    for k, (n, pics, im) in enumerate(rows):
        im = im.crop(im.getbbox())
        d.text((20, y), f'{"甲乙丙丁"[k]}（{im.width}×{im.height} 美术像素）', font=_font(32), fill=(255, 200, 61))
        y += 50
        for i, pc in enumerate(pics):
            out.paste(pc.resize((pw_ * Z, ph_ * Z), Image.NEAREST).convert('RGB'), (40 + i * (pw_ * Z + 30), y))
        bg = Image.new('RGBA', im.size, (214, 140, 64, 255))
        a = np.asarray(im).copy()
        a[a[..., 3] > 0, :3] = (0xf4, 0xef, 0xe0)
        bg.alpha_composite(Image.fromarray(a))
        out.paste(bg.resize((im.width * 8, im.height * 8), Image.NEAREST).convert('RGB'), (40 + 2 * (pw_ * Z + 30), y + 20))
        y += ph_ * Z + 30
    dst = ROOT / 'review' / '美术样张' / '教学关' / '箭头融合工作台_白粉图案候选.png'
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)


CHALK_PICK = 'chalk_pixen/9701.png'      # 甲：第四批（拿 9683 整张重画），轮廓最干净，三项质检全过


def export_chalk():
    """定稿：只裁外框 + 颜色锁成箭头的白粉色（形状不动），进 public + manifest"""
    import px_kit as K
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    im = _bin(Image.open(OUT / CHALK_PICK))
    im = im.crop(im.getbbox())
    a = np.asarray(im).copy()
    a[a[..., 3] > 0, :3] = ARROW['chalk']
    out = Image.fromarray(a)
    r, _ = Q.check(out)
    bad = {k: r[k] for k in ('small_holes', 'strays', 'parts') if r[k]}
    if bad:
        raise SystemExit(f'质检没过：{bad}')
    dst = PX / 'ui_tut_bench_chalk.png'
    out.save(dst, optimize=True)
    K.set_entries([{
        'id': 'ui_tut_bench_chalk', 'type': 'image', 'path': 'art/ui/px/ui_tut_bench_chalk.png', 'width': out.width, 'height': out.height,
        'displayHeight': out.height * 2, 'pixelArt': True, 'status': 'sample', 'origin': [0.5, 0.5],
        'note': ('教学关最后一步地上白粉箭头里的工作台图案（2026-12-01 Jacky 看了三个浮动图标后：「把这个工作台的东西和箭头 UI 融合到一块儿，'
                 '让箭头本身就是工作台的标识就行了」，三种摆法里「用 ①」= 箭杆中间断开，画这个白粉工作台）。贴地，正着放、不跟箭头转；'
                 '单色白粉（和 tutorial.ts marker.chalk 同色 #f4efe0，代码别再染色，一闪一闪照箭头调 alpha）。图案本身完整不缺点，'
                 '箭头那种随机缺点要的话由代码加。贴地的东西不加黑边。背后工具架（横梁上挂锤子、钳子）+ 实心台面 + 两条腿 + 右头台钳，'
                 '和练武场中间那张工作台 village_px_workbench 同一个布局。锚点 = 中心。'
                 'PixelLab edit-image-pixen 从布局样图的临时剪影一路重画（tools/art/px_tut_bench.py export_chalk）。')}])
    print('→', dst.relative_to(ROOT), out.size, '质检全过')


def merge_sheet():
    from PIL import ImageDraw
    Z = 2
    views = [(34, (64, 108)), (112, (236, 106))]
    pics = {k: [merge_scene(k, a, f) for a, f in views] for k in LAYOUTS}
    pw_, ph_ = pics['gap'][0].size
    W = 40 + 2 * pw_ * Z + 30 + 40
    out = Image.new('RGB', (W, 150 + len(LAYOUTS) * (ph_ * Z + 110)), (22, 20, 26))
    d = ImageDraw.Draw(out)
    d.text((20, 16), '箭头本身就是工作台的标识：三种摆法', font=_font(40), fill=(245, 232, 200))
    d.text((20, 74), '每种画两个朝向（箭头跟着骑士转，工作台图案一直正着）。游戏里的样子再放大 2 倍：练武场沙地原图 + 照代码画的白粉。', font=_font(22), fill=(180, 176, 168))
    d.text((20, 104), '只看摆法：样图里的白粉工作台是拿刚才 A 那张抽出来凑的，你定了摆法再用 PixelLab 正式画白粉图案（会更干净）。', font=_font(22), fill=(180, 176, 168))
    y = 150
    for k, (t1, t2) in LAYOUTS.items():
        d.text((20, y), t1, font=_font(32), fill=(255, 200, 61))
        d.text((20, y + 44), t2, font=_font(22), fill=(220, 214, 200))
        y += 82
        for i, im in enumerate(pics[k]):
            out.paste(im.resize((pw_ * Z, ph_ * Z), Image.NEAREST).convert('RGB'), (40 + i * (pw_ * Z + 30), y))
        y += ph_ * Z + 28
    dst = ROOT / 'review' / '美术样张' / '教学关' / '箭头融合工作台_三种摆法.png'
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'gen':
        gen(*sys.argv[2:])
    elif cmd == 'chalk':
        chalk_v2(*sys.argv[2:])
    elif cmd == 'chalkpx':
        chalk_pixen(*sys.argv[2:])
    elif cmd == 'chalksheet':
        chalk_sheet(*sys.argv[2:])
    elif cmd == 'export':
        export_chalk()
    elif cmd == 'merge':
        merge_sheet()
    elif cmd == 'sheet':
        sheet(*sys.argv[2:])
    elif cmd == 'badge':
        badge(*sys.argv[2:])
    elif cmd == 'pixen':
        pixen(*sys.argv[2:])
    else:
        print(__doc__)
