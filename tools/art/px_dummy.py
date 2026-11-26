"""村庄教学关的木头人（2026-11-25，主线派活；造型 = 木头人样图 ①：木桩 + 带铁箍的横木手臂 + 绳扎草袋（红补丁）+ 倒扣的破铁桶，桩脚一圈石头）。

    python tools/art/px_dummy.py convert idle_hit|death   # 切 Codex 帧表 → 按桩脚石圈对齐、统一缩放 → 拼一张 → PixelLab image-to-pixelart 整张转（1 次）
    python tools/art/px_dummy.py build [--manifest]       # 切帧、抠底、按石圈对齐到同一锚点 → enemy_px_dummy / _hit / _death + 自检图

做法：Codex 按格子出整张帧表（同一个木头人、同一张图里画所有帧，造型一致）→ 本地切格、按桩脚那圈石头对齐、按石圈宽度统一缩放
→ 拼成一张 → PixelLab 整张转原生像素（所有帧一起转，画法和用色一致）→ 本地每格抠白底、再按石圈对齐到同一个锚点。
帧都是 Codex 一帧帧画出来的（歪、弹回、炸开、木桩断、铁桶飞），本地没有旋转或挪动任何部件。
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402
import px_village as V  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'raw' / 'art' / 'concept' / 'village' / 'dummy'
RAW = PR.OUT / 'village' / 'dummy'
ART = ROOT / 'public' / 'assets' / 'art' / 'enemies' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '村庄教学关' / '素材'

SHEETS = {  # 名字: (Codex 图, 列, 行, 用到的帧（按阅读顺序的格子号）, 转像素时每格边长)
    'idle_hit': ('sheet_idle_hit.png', 5, 2, [0, 1, 2, 3, 5, 6, 7, 8, 9], 64),
    'death': ('sheet_death.png', 4, 2, [0, 1, 2, 3, 4, 5, 6, 7], 80),
}
FOOT = {64: (32, 58), 80: (34, 72)}     # 桩脚（石圈最底下一行的中点）在格子里的位置；80 格偏左一点：碎掉后残骸往右躺（右边最远 42）
FRAME = 80                               # 交出去的帧都是 80×80，锚点一样
STAND_H = 46                             # 站着时从石圈底到桶顶多高（美术像素；骑士约 44）


def grid_lines(a):
    al = a[..., 3]
    rgb = a[..., :3].astype(int)
    grey = (al > 120) & (np.ptp(rgb, -1) < 14) & (rgb[..., 0] > 140) & (rgb[..., 0] < 240)
    H, W = al.shape

    def runs(v, n):
        idx = [i for i in range(n) if v[i] > 0.45]
        out, cur = [], []
        for i in idx:
            if cur and i != cur[-1] + 1:
                out.append(cur)
                cur = []
            cur.append(i)
        if cur:
            out.append(cur)
        return [(r[0], r[-1]) for r in out]
    return runs(grey.mean(0), W), runs(grey.mean(1), H)


def cells(name):
    fn, nc, nr, use, C = SHEETS[name]
    a = np.asarray(Image.open(SRC / fn).convert('RGBA'))
    H, W = a.shape[:2]
    gx, gy = grid_lines(a)
    xs = sorted({0, W} | {r[0] for r in gx} | {r[1] + 1 for r in gx})
    ys = sorted({0, H} | {r[0] for r in gy} | {r[1] + 1 for r in gy})
    # 只要比较宽的间隔（格子本身），线宽那几像素丢掉
    xb = [(xs[i], xs[i + 1]) for i in range(len(xs) - 1) if xs[i + 1] - xs[i] > W / nc * 0.6]
    yb = [(ys[i], ys[i + 1]) for i in range(len(ys) - 1) if ys[i + 1] - ys[i] > H / nr * 0.6]
    assert len(xb) == nc and len(yb) == nr, (name, xb, yb)
    out = []
    for k in use:
        r, c = divmod(k, nc)
        (x0, x1), (y0, y1) = xb[c], yb[r]
        sub = a[y0 + 4:y1 - 4, x0 + 4:x1 - 4].copy()
        out.append(clean(sub))
    return out


def clean(sub):
    """格子里：透明度 ≥200 的算东西；去掉碰到格子边的、红色毛边、孤零零的白点。"""
    rgb = sub[..., :3].astype(int)
    m = sub[..., 3] >= 200
    red = (rgb[..., 0] > 170) & (rgb[..., 1] < 90) & (rgb[..., 2] < 90)
    m &= ~red
    sm = m[::2, ::2]
    lab, k = V._label8(sm)
    H, W = sm.shape
    keep = np.zeros_like(sm)
    for i in range(1, k + 1):
        mm = lab == i
        ys, xs = np.where(mm)
        if ys.min() == 0 or xs.min() == 0 or ys.max() == H - 1 or xs.max() == W - 1:
            continue
        col = rgb[::2, ::2][mm]
        if len(ys) < 6 and (col.min(1) > 200).mean() > 0.5:
            continue
        keep |= mm
    big = np.repeat(np.repeat(keep, 2, 0), 2, 1)[:sub.shape[0], :sub.shape[1]]
    out = sub.copy()
    out[~(m & big)] = 0
    out[m & big, 3] = 255
    return out


def stones(a, band=None):
    """桩脚那圈石头：最底下一段里灰色、不带色的点。返回 (中点 x, 最底行 y, 石圈宽)。"""
    rgb = a[..., :3].astype(int)
    al = a[..., 3] > 0
    L = rgb.mean(-1)
    mx = rgb.max(-1).clip(1)
    grey = al & ((np.ptp(rgb, -1) / mx) < 0.3) & (L > 60) & (L < 235)      # 石头是偏暖的灰（相对饱和度低）；草袋、草、木头都不算
    ys = np.where(grey.any(1))[0]
    yb = ys.max()
    band = band or max(8, int(a.shape[0] * 0.10))
    sel = grey & (np.arange(a.shape[0])[:, None] > yb - band)
    xs = np.where(sel.any(0))[0]
    # 只要最大的那一段（石圈），防止旁边躺着的铁桶混进来
    segs, cur = [], [xs[0]]
    for x in xs[1:]:
        if x - cur[-1] > 6:
            segs.append(cur)
            cur = []
        cur.append(x)
    segs.append(cur)
    seg = max(segs, key=len)
    return (seg[0] + seg[-1]) / 2, yb, seg[-1] - seg[0] + 1


def top_of(a):
    return int(np.where((a[..., 3] > 0).any(1))[0].min())


def b64(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}


def scale_ref():
    """缩放基准：站着那帧（idle 第 1 帧）石圈底到桶顶 = STAND_H；碎掉那张按石圈宽和它对齐。"""
    idle = cells('idle_hit')[0]
    fx, fy, w0 = stones(idle)
    s_idle = STAND_H / (fy - top_of(idle))
    d0 = cells('death')[0]
    _, _, w1 = stones(d0)
    return {'idle_hit': s_idle, 'death': s_idle * w0 / w1}


def compose(name, k=4):
    """切好的帧 → 统一缩放、按石圈对齐 → 拼成一张（每格 C×k，白底），给 PixelLab 整张转。"""
    fn, nc, nr, use, C = SHEETS[name]
    s = scale_ref()[name] * k
    fr = cells(name)
    cols = nc
    rows = (len(fr) + cols - 1) // cols if name == 'death' else 2
    sheet = Image.new('RGBA', (cols * C * k, rows * C * k), (255, 255, 255, 255))
    pos = list(range(len(fr))) if name == 'death' else [0, 1, 2, 3, 5, 6, 7, 8, 9]
    fxo, fyo = FOOT[C]
    for f, p in zip(fr, pos):
        fx, fy, _ = stones(f)
        im = Image.fromarray(f).resize((max(1, round(f.shape[1] * s)), max(1, round(f.shape[0] * s))), Image.LANCZOS)
        r, c = divmod(p, cols)
        X = c * C * k + fxo * k - fx * s
        Y = r * C * k + fyo * k - fy * s
        cell = Image.new('RGBA', (C * k, C * k), (0, 0, 0, 0))
        cell.alpha_composite(im, (int(round(X - c * C * k)), int(round(Y - r * C * k))))   # 超出格子的裁掉，不压到隔壁
        sheet.alpha_composite(cell, (c * C * k, r * C * k))
    return sheet.convert('RGB'), (cols, rows, C)


def convert(name, strength=400, seed=41):
    sheet, (cols, rows, C) = compose(name)
    RAW.mkdir(parents=True, exist_ok=True)
    sheet.save(RAW / f'{name}_input.png')
    body = {'image': b64(sheet), 'image_size': {'width': sheet.width, 'height': sheet.height},
            'output_size': {'width': cols * C, 'height': rows * C}, 'fixer': True, 'init_image_strength': strength, 'seed': seed}
    r = P.call('POST', '/image-to-pixelart', body, timeout=300)
    P.log_usage('/image-to-pixelart', {'strength': strength, 'out': [cols * C, rows * C]}, {k: v for k, v in r.items() if k != 'image'},
                f'木头人 {name} 帧表原生像素')
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        r = j.get('last_response') or {}
    img = r.get('image') or (r.get('images') or [None])[0]
    data = img.get('base64') if isinstance(img, dict) else img
    out = RAW / f'{name}_px_s{strength}_{seed}.png'
    Image.open(io.BytesIO(base64.b64decode(data))).save(out)
    print('  ', name, '→', out.name, flush=True)
    return {name: out.name}


# ───────────────────────── 切帧、抠底、对齐、登记 ─────────────────────────
PICK = {'idle_hit': 'idle_hit_px_s400_41.png', 'death': 'death_px_s400_41.png'}
INK = np.array(PAL.rgb(V.WOOD['ink']), np.uint8)


def px_cells(name):
    fn, nc, nr, use, C = SHEETS[name]
    a = np.asarray(Image.open(RAW / PICK[name]).convert('RGBA'))
    pos = list(range(len(use))) if name == 'death' else [0, 1, 2, 3, 5, 6, 7, 8, 9]
    out = []
    for p in pos:
        r, c = divmod(p, nc)
        cell = a[r * C:(r + 1) * C, c * C:(c + 1) * C].copy()
        out.append(key_cell(cell))
    return out


def key_cell(cell):
    """白底：从格子四边往里灌；再把贴着透明的浅灰白点剥两层；≤2 像素的孤岛（草屑除外：黄色的留着）去掉。"""
    rgb = cell[..., :3]
    bg = V.white_bg(rgb, lo=205, sat=40)
    cell[bg] = 0
    for _ in range(2):
        m = cell[..., 3] > 0
        P_ = np.pad(m, 1)
        H, W = m.shape
        edge = m & ~(P_[0:H, 1:W + 1] & P_[2:H + 2, 1:W + 1] & P_[1:H + 1, 0:W] & P_[1:H + 1, 2:W + 2])
        c = cell[..., :3].astype(int)
        light = (c.min(-1) > 170) & (np.ptp(c, -1) < 45)
        cell[edge & light] = 0
    lab, k = V._label8(cell[..., 3] > 0)
    c = cell[..., :3].astype(int)
    for i in range(1, k + 1):
        mm = lab == i
        if mm.sum() < 6:                                  # 小碎点：草色（黄 / 橙）留着当草屑，别的（灰白、发绿的毛边）去掉
            col = c[mm].mean(0)
            straw = col[0] > 140 and col[0] > col[2] + 50 and col[0] >= col[1] - 10
            if not straw:
                cell[mm] = 0
    return cell


def outline_all(frames):
    """外轮廓补一圈墨线：第一帧墨线不够（<50%）就每一帧都补，保持一致。"""
    if V.has_outline(frames[0]) >= 0.5:
        return frames
    out = []
    for f in frames:
        f = f.copy()
        m = f[..., 3] > 0
        lab, k = V._label8(m)
        big = np.zeros_like(m)
        for i in range(1, k + 1):
            if (lab == i).sum() >= 25:                    # 只给大块（木头人本体、铁桶、断桩、倒下的上半截）描墨线；草屑、木屑不描（描了像一个个小圈）
                big |= lab == i
        f[V.ring_out_(big) & ~m] = list(INK) + [255]
        # 小碎块（草屑、木屑）：只在下边和右边垫一格深棕（背光那一侧），整圈描像一个个小圈、不描又在橘色土上看不见
        small = m & ~big
        sh = np.zeros_like(small)
        sh[1:, :] |= small[:-1, :]
        sh[:, 1:] |= small[:, :-1]
        sh &= ~(f[..., 3] > 0)
        f[sh] = list(np.array(PAL.rgb('#8b6144'), np.uint8)) + [255]
        out.append(unseal(f, (f[..., 3] > 0) & ~m))
    return out


def unseal(f, added, small=4):
    """2026-11-26 质检：外扩的墨线 / 碎块垫的阴影会把 1 格宽的缝围成「小洞」（转出来的原图本身没有洞）。
    哪格加上去的像素把一块 ≤ small 格的透明区封死了，那格就不加——只是少描几格，原图的像素一格不动、不补洞。"""
    from collections import deque
    f = f.copy()
    added = added.copy()
    H, W = added.shape
    for _ in range(8):
        t = f[..., 3] < 128
        seen = np.zeros_like(t)
        drop = np.zeros_like(t)
        for y0, x0 in zip(*np.where(t)):
            if seen[y0, x0]:
                continue
            q, comp, edge = deque([(y0, x0)]), [], False
            seen[y0, x0] = True
            while q:
                y, x = q.popleft()
                comp.append((y, x))
                edge |= y in (0, H - 1) or x in (0, W - 1)
                for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= yy < H and 0 <= xx < W and t[yy, xx] and not seen[yy, xx]:
                        seen[yy, xx] = True
                        q.append((yy, xx))
            if edge or len(comp) > small:
                continue
            for y, x in comp:
                drop[max(0, y - 1):y + 2, max(0, x - 1):x + 2] |= added[max(0, y - 1):y + 2, max(0, x - 1):x + 2]
        if not drop.any():
            break
        f[drop] = 0
        added &= ~drop
    return f


def to_frame(cell, C):
    """格子（C 见方）→ 80×80 帧：按石圈把桩脚放到 FOOT[80]。"""
    # 输入那张已经按石圈对准了（桩脚在 FOOT[C]），转完直接按格子挪到 FOOT[FRAME]，不再量（残骸旁边躺着的铁桶会被认成石圈）
    dx, dy = FOOT[FRAME][0] - FOOT[C][0], FOOT[FRAME][1] - FOOT[C][1]
    f = np.zeros((FRAME, FRAME, 4), np.uint8)
    H, W = cell.shape[:2]
    ys, xs = np.where(cell[..., 3] > 0)
    for y, x in zip(ys, xs):
        Y, X = y + dy, x + dx
        if 0 <= Y < FRAME and 0 <= X < FRAME:
            f[Y, X] = cell[y, x]
    return f, (dx, dy)


def build(manifest=False):
    import px_export_showroom as EX
    ih = outline_all(px_cells('idle_hit'))
    de = outline_all(px_cells('death'))
    fr_ih = [to_frame(c, 64) for c in ih]
    fr_de = [to_frame(c, 80) for c in de]
    print('对齐位移', [d for _, d in fr_ih], [d for _, d in fr_de])
    idle = [f for f, _ in fr_ih[:4]]
    hit = [f for f, _ in fr_ih[4:]]
    death = [f for f, _ in fr_de]
    ART.mkdir(parents=True, exist_ok=True)
    for nm, fr in (('dummy', idle), ('dummy_hit', hit), ('dummy_death', death)):
        Image.fromarray(np.concatenate(fr, axis=1)).save(ART / f'{nm}.png')
    ox, oy = FOOT[FRAME][0] + 0.5, FOOT[FRAME][1] + 1
    org = [round(ox / FRAME, 4), round(oy / FRAME, 4)]
    hts = [int(FOOT[FRAME][1] + 1 - np.where((f[..., 3] > 0).any(1))[0].min()) for f in idle]
    base = {'type': 'spritesheet', 'frameWidth': FRAME, 'frameHeight': FRAME, 'displayHeight': FRAME * 2, 'origin': org,
            'pixelArt': True, 'status': 'sample', 'ground': [FOOT[FRAME][0] + 0.5, FOOT[FRAME][1] - 2.5, 9, 4]}
    ents = [
        dict(base, id='enemy_px_dummy', path='art/enemies/px/dummy.png', frames=len(idle), fps=4, loop=True,
             note=f'村庄教学关的木头人（造型 = 木头人样图 ①：木桩 + 带铁箍的横木手臂 + 绳扎草袋、红补丁 + 倒扣的破铁桶，桩脚一圈石头），'
                  f'站着的循环 {len(idle)} 帧：正 → 微微往左歪 → 正 → 微微往右歪（风吹着晃，铁桶和草梢跟着动）。高约 {max(hts)}（骑士约 44）。'
                  '帧 80×80，三套（站着 / 挨打 / 碎掉）帧大小和锚点一样；锚点 = 桩脚（石圈最底下一行的中点），在帧里偏左一点，因为碎掉后残骸往右躺。'
                  'ground = 桩脚那块。Codex 按格子出整张帧表 → 本地按石圈对齐、统一缩放 → PixelLab 整张转原生像素 → 抠底、补墨线。'),
        dict(base, id='enemy_px_dummy_hit', path='art/enemies/px/dummy_hit.png', frames=len(hit), fps=14, loop=False,
             note=f'木头人挨打 {len(hit)} 帧（从左边挨打）：一震往右歪约 20°、草屑从草袋里喷出来、铁桶被打歪还在响（旁边几道动线）→ 歪到最大约 28°、铁桶歪向另一边 '
                  '→ 弹回来过了头往左约 10° → 往右晃一下 → 回正、铁桶还有点歪。桩脚始终不动。从右边挨打就水平翻转（翻转时锚点 x 也要跟着翻：1 − origin[0]）。'
                  '打完接回站着的循环。'),
        dict(base, id='enemy_px_dummy_death', path='art/enemies/px/dummy_death.png', frames=len(death), fps=12, loop=False,
             hold=[1, 1, 1, 1, 1, 1, 1, 3],
             note=f'木头人被打碎 {len(death)} 帧（从左边挨的重击）：草袋炸开、草往外喷、铁桶被掀飞 → 木桩从中间折断、木屑飞、铁桶在空中翻 → 上半截（横木 + 破草袋）往右倒、'
                  '铁桶到最高 → 上半截砸在地上 → 铁桶落地弹起 → 铁桶侧躺着滚 → 最后几根草飘下来 → **最后一帧是残骸**：断木桩茬还插在地上（桩脚不动）、'
                  '破草袋和横木平躺在右边、铁桶侧躺、草和木屑散了一地（都贴地、矮）。代码在最后一帧停住，残骸留在地上。'),
    ]
    if manifest:
        EX.upsert(ents)
    return idle, hit, death


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'convert':
        nm = a[1]
        PR.step(f'dummy_{nm}', 3, lambda s_: convert(nm))
    elif a[0] == 'build':
        build(manifest='--manifest' in a)
    elif a[0] == 'compose':
        for nm in SHEETS:
            sh, _ = compose(nm)
            sh.save(RAW / f'{nm}_input.png')
            print(nm, sh.size)
    else:
        raise SystemExit(__doc__)
