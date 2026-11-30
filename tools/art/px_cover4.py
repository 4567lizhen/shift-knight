"""itch 封面 K1 改一版（2026-11-30 Jacky）：
「剑身火焰的上半部分被一些事情遮挡住了，然后剑柄上的 shift 和四周的黄色的那些圆圆球在打架，把黄色圆球去掉，
然后 shift 改成那种比较古老的……写作的那种形式，那种字体。」

- 火焰被挡：K1 缠火（px_cover3.fire2）的掩码从第 50 行开始，往上不许画，17 列火苗正好在第 50 行切成平顶。
  这次只在剑身上面那片（第 24–53 行、第 82 列往右，避开 KNIGHT 和字边）让 inpaint-v3 把火苗往上接完，下面的火原样不动。
- 黄色圆球 = 换挡表外圈的热量灯那层（hud_px_gauge_arc 第 16 帧，16 盏全亮）：这层不画，外圈只剩表盘本来的暗铆钉孔。
- SHIFT 换古老手写体：几种字体排进表盘给 Jacky 挑（字形用字体排，大图上缩到像素再定色，同 K1 的刻字做法）。

    python tools/art/px_cover4.py prep                 → raw/art/cover/px4/_base.png（不花次数：去热量灯、抹掉表盘里原来的 SHIFT）
    python tools/art/px_cover4.py flame [种子 ...]      → raw/art/cover/px4/flame_<种子>.png（一次约 10 次）
    python tools/art/px_cover4.py fonts <火焰图>        → review/美术样张/itch封面/封面_K1_SHIFT换字体_挑一个.png
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_cover3 as C  # noqa: E402

ROOT = C.ROOT
ASSETS = C.ASSETS
OUT = ROOT / 'raw' / 'art' / 'cover' / 'px4'
REVIEW = ROOT / 'review' / '美术样张' / 'itch封面'
W, H = C.W, C.H
K1 = C.OUT / 'fire2_9881_0.png'
EDGE = (34, 16, 10, 255)


def _layers(arc=None):
    M = {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}

    def fr(k, i=0):
        e = M[k]
        im = Image.open(ASSETS / e['path']).convert('RGBA')
        fw, fh = e.get('frameWidth', im.width), e.get('frameHeight', im.height)
        return im.crop((i * fw, 0, i * fw + fw, fh))
    g = M['hud_px_gauge']
    c = Image.new('RGBA', (160, 90), (0, 0, 0, 0))
    ox, oy = 4, 14
    c.alpha_composite(fr('hud_px_gauge_cog_hot', 0), (ox + g['cog'][0], oy + g['cog'][1]))
    c.alpha_composite(fr('hud_px_gauge'), (ox, oy))
    c.alpha_composite(fr('hud_px_gauge_blade', 0), (ox + g['blade'][0], oy + g['blade'][1]))
    if arc is not None:
        c.alpha_composite(fr('hud_px_gauge_arc', arc), (ox + g['arc'][0], oy + g['arc'][1]))
    c.alpha_composite(fr('hud_px_gauge_glow', 0), (ox, oy))
    return c


def prep():
    OUT.mkdir(parents=True, exist_ok=True)
    k1 = np.asarray(Image.open(K1).convert('RGBA')).copy()
    pre = np.asarray(Image.open(C.OUT / f'{C.LONG}.png').convert('RGBA'))      # 刻字之前那张
    letters = np.load(C.OUT / '_letters.npy')
    xx = np.mgrid[0:H, 0:W][1]
    shift = letters & (xx < 82)
    k1[shift] = pre[shift]                                                      # 表盘里原来的 SHIFT 抹掉（换回刻字前的表盘）
    old, new = _layers(16), _layers(None)
    bb = old.getbbox()
    old, new = np.asarray(old.crop(bb)), np.asarray(new.crop(bb))
    diff = (np.abs(old.astype(int) - new.astype(int)).sum(-1) > 0)
    ax, ay = C.AT2
    h, w = diff.shape
    reg = k1[ay:ay + h, ax:ax + w]
    # 只换「封面上还是原来那层热量灯」的格子（后来重画过的地方不碰）
    same = (np.abs(reg.astype(int) - np.where(old[..., 3:] > 0, old, 0).astype(int))[..., :3].sum(-1) <= 6)
    hit = diff & same
    nn = new.copy()
    nn[nn[..., 3] == 0] = (0, 0, 0, 255)
    reg[hit] = nn[hit]
    k1[ay:ay + h, ax:ax + w] = reg
    Image.fromarray(k1).save(OUT / '_base.png')
    np.save(OUT / '_knight.npy', letters & (xx >= 82))
    print('去热量灯', int(hit.sum()), '格（热量灯那层共', int(diff.sum()), '格）；抹掉 SHIFT', int(shift.sum()), '格 → px4/_base.png')


FLAME_DESC = ('pixel art: the roaring flames wrapped around the long sword keep rising upward into tall flickering pointed tongues of '
              'bright orange and yellow fire with white-hot cores, the tips curling and fading into the pure black background, a few small '
              'embers above them')


def flame(*seeds):
    import px_mach_rig as R
    c = Image.open(OUT / '_base.png').convert('RGBA')
    knight = np.load(OUT / '_knight.npy')
    halo = knight.copy()
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        halo |= np.roll(np.roll(knight, dy, 0), dx, 1)
    m = np.zeros((H, W), bool)
    m[24:54, 82:W] = True                      # 剑身上面那片：火苗原来在第 50 行被切平，往上接
    m &= ~halo
    mk = Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).convert('RGB')
    mk.save(OUT / '_mask_flame.png')
    for seed in seeds or ('9891',):
        body = {'description': FLAME_DESC, 'seed': int(seed), 'crop_to_mask': True, 'no_background': False,
                'inpainting_image': {'image': C.b64(c), 'size': {'width': W, 'height': H}},
                'mask_image': {'image': C.b64(mk), 'size': {'width': W, 'height': H}}}
        before = P.generations_left()
        r = P.call('POST', '/inpaint-v3', body, timeout=300)
        res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
        lr = res.get('last_response') or {}
        imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
        P.log_usage('/inpaint-v3', {'seed': int(seed)}, {'images': len(imgs)}, 'itch 封面火苗往上接完（原来在第 50 行被切平）')
        for img in imgs[:1]:
            data = img.get('base64') if isinstance(img, dict) else img
            o = np.asarray(Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')).copy()
            a = np.asarray(c).copy()
            a[m] = o[m]
            Image.fromarray(a).save(OUT / f'flame_{seed}.png')
        print('火苗往上', seed, len(imgs), '张；余额', before, '→', P.generations_left(), flush=True)


# ───────────────────────── SHIFT 换古老手写体 ─────────────────────────
DIAL = (37, 52, 69, 84)        # 表盘里能放字的地方（x0, y0, x1, y1，不含），表盘中心约 (53, 68)
# 哥特体全大写试过：7 格高、五个字母糊成一串，认不出，不放
FONTS = [
    ('OLDENGL.TTF', 'Shift', '哥特体（中世纪手抄本）'),
    ('ITCBLKAD.TTF', 'Shift', '羽毛笔古体'),
    ('LCALLIG.TTF', 'Shift', '书法斜体'),
    ('MTCORSVA.TTF', 'Shift', '手写斜体（文艺复兴）'),
]


def _render(font, word, maxw, maxh):
    """大字号排好、按面积缩到像素格、二值化；字号从大往小试，宽高都放得进为止。返回布尔字形（紧裁）"""
    path = f'C:/Windows/Fonts/{font}'
    for px in range(40, 6, -1):
        k = 8
        f = ImageFont.truetype(path, px * k)
        bb = f.getbbox(word)
        im = Image.new('L', (bb[2] - bb[0] + 8 * k, bb[3] - bb[1] + 8 * k), 0)
        ImageDraw.Draw(im).text((4 * k - bb[0], 4 * k - bb[1]), word, font=f, fill=255)
        small = im.resize((im.width // k, im.height // k), Image.BOX)
        m = np.asarray(small) >= 100
        ys, xs = np.nonzero(m)
        if not len(ys):
            continue
        m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        if m.shape[1] <= maxw and m.shape[0] <= maxh:
            return m
    return None


def engrave(img, font, word):
    """字形排进表盘正中：每个字母按 K1 的发光色从琥珀烧到橙红，字外一圈暗边"""
    a = np.asarray(img).copy()
    x0, y0, x1, y1 = DIAL
    g = _render(font, word, x1 - x0, y1 - y0 - 6)
    gh, gw = g.shape
    ox = x0 + (x1 - x0 - gw) // 2
    oy = y0 + (y1 - y0 - gh) // 2
    letters = np.zeros((H, W), bool)
    letters[oy:oy + gh, ox:ox + gw] = g
    # 按列从左到右上色（手写体字母连在一起，按列分 5 段 = 5 个字母的颜色）
    cols = [tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in C.GLOW[:5]]
    xs = np.nonzero(letters.any(0))[0]
    edge = np.zeros_like(letters)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
        edge |= np.roll(np.roll(letters, dy, 0), dx, 1)
    edge &= ~letters
    a[edge] = EDGE
    for y, x in zip(*np.nonzero(letters)):
        k = min(4, int((x - xs.min()) * 5 / (xs.max() - xs.min() + 1)))
        a[y, x] = cols[k] + (255,)
    return Image.fromarray(a), gh


def fonts(src='flame_9891'):
    sys.path.insert(0, str(Path(__file__).parent))
    import px_scene_summary as SUM
    base = Image.open(OUT / f'{src}.png').convert('RGBA')
    k1 = Image.open(K1).convert('RGBA')
    S = SUM.Sheet()
    S.text('itch 封面 K1 改一版：SHIFT 换古老手写体（挑一个）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('三处改动：① 表盘外圈的黄色圆球（热量灯）去掉，只剩表盘本来的暗铆钉孔　② 火苗往上长完整（原来在一条横线上被切平）　③ SHIFT 换字体', SUM.F_S, SUM.DIM)
    S.text('每块上面是交图的大小（628×500），下面是 itch 列表里的大小（315×250）；KNIGHT 没动', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    items = [('现在的 K1', k1)]
    for font, word, lab in FONTS:
        im, gh = engrave(base, font, word)
        items.append((f'{len(items)}. {lab}', im))
        im.convert('RGB').resize((W * 4, H * 4), Image.NEAREST).save(OUT / f'cand_{len(items) - 1}.png')
    per = 3
    for r in range(0, len(items), per):
        y = S.y
        for k, (lab, im) in enumerate(items[r:r + per]):
            big = im.convert('RGB').resize((W * 4, H * 4), Image.NEAREST)
            x = SUM.PAD + k * (628 + 40)
            S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD if r + k else SUM.DIM))
            S.items.append(('i', x, y + 56, big))
            S.items.append(('i', x, y + 56 + 500 + 12, big.resize((315, 250), Image.LANCZOS)))
        S.y = y + 56 + 500 + 12 + 250 + 30
    out = S.render()
    p = REVIEW / '封面_K1_SHIFT换字体_挑一个.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)


FINAL = ('MTCORSVA.TTF', 'Shift')      # 2026-11-30 Jacky 挑「4 手写斜体」（Monotype Corsiva）


def final(src='flame_9892'):
    """定稿：火苗往上接完的那张 + 手写斜体 SHIFT → px4/final.png（157×125）+ 交图 628×500（旧 K1 改名留着）+ 新旧对照图"""
    sys.path.insert(0, str(Path(__file__).parent))
    import px_scene_summary as SUM
    im, gh = engrave(Image.open(OUT / f'{src}.png').convert('RGBA'), *FINAL)
    im.save(OUT / 'final.png')
    big = im.convert('RGB').resize((W * 4, H * 4), Image.NEAREST)
    dst = REVIEW / 'itch封面_定稿_628x500.png'
    old = REVIEW / 'itch封面_K1_旧_628x500.png'
    if dst.exists() and not old.exists():
        dst.rename(old)
    big.save(dst)
    S = SUM.Sheet()
    S.text('itch 封面定稿（K1 改一版）：SHIFT 换手写斜体、黄球去掉、整团火重画', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('左：原来的 K1　右：新的（火从没加火的剑身开始整团一次画完，上下没有接缝）。上面是交图大小 628×500，下面是 itch 列表里的大小 315×250', SUM.F_S, SUM.DIM)
    S.gap(8)
    y = S.y
    for k, (lab, img) in enumerate((('原来的 K1', Image.open(old).convert('RGB')), ('新的', big))):
        x = SUM.PAD + k * (628 + 40)
        S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD if k else SUM.DIM))
        S.items.append(('i', x, y + 56, img))
        S.items.append(('i', x, y + 56 + 500 + 12, img.resize((315, 250), Image.LANCZOS)))
    S.y = y + 56 + 500 + 12 + 250 + 20
    out = S.render()
    out.save(REVIEW / '封面_定稿_新旧对照.png', optimize=True)
    print('定稿', gh, '格高 →', dst.relative_to(ROOT), big.size, '；对照 →', (REVIEW / '封面_定稿_新旧对照.png').relative_to(ROOT))


# ───────────────────────── 整团火重画（2026-11-30 Jacky） ─────────────────────────
# 「你实在不行你就重新画一下，你不要画一个新的火焰加上去，永远不要这样，就根本不适配啊」：flame_9892 是在 K1 的火上面往上接一截，
# 上下两截画法对不上、中间一道缝。改成从没加火的剑身（px3/_engraved.png）开始，整团火一次画完；掩码上下留足地方，火苗自己收尖。
FIRE_DESC = ('pixel art: the long ornate steampunk sword blade is wrapped in one big roaring fire: bright orange and yellow flames with '
             'white-hot cores spiral around the blade from the hilt to the tip and rise above it as tall flickering tongues that taper '
             'into sharp curling points, with pure black background above the flame tips, a few small embers floating up; the glowing '
             'engraved letters on the blade stay clearly visible; pure black background')
FIRE_BOX = (82, 12, W, 93)      # x0, y0, x1, y1（不含）：剑身上下都留足，火不碰掩码的边


def prep2():
    """没加火的剑身：px3/_engraved.png（K1 刻好字、没加火那张）→ 去热量灯、抹掉原来的 SHIFT、刻手写斜体 Shift → px4/_nofire.png"""
    OUT.mkdir(parents=True, exist_ok=True)
    a = np.asarray(Image.open(C.OUT / '_engraved.png').convert('RGBA')).copy()
    pre = np.asarray(Image.open(C.OUT / f'{C.LONG}.png').convert('RGBA'))
    letters = np.load(C.OUT / '_letters.npy')
    xx = np.mgrid[0:H, 0:W][1]
    shift = letters & (xx < 82)
    a[shift] = pre[shift]
    old, new = _layers(16), _layers(None)
    bb = old.getbbox()
    old, new = np.asarray(old.crop(bb)), np.asarray(new.crop(bb))
    diff = (np.abs(old.astype(int) - new.astype(int)).sum(-1) > 0)
    ax, ay = C.AT2
    h, w = diff.shape
    reg = a[ay:ay + h, ax:ax + w]
    same = (np.abs(reg.astype(int) - np.where(old[..., 3:] > 0, old, 0).astype(int))[..., :3].sum(-1) <= 6)
    hit = diff & same
    nn = new.copy()
    nn[nn[..., 3] == 0] = (0, 0, 0, 255)
    reg[hit] = nn[hit]
    a[ay:ay + h, ax:ax + w] = reg
    im, gh = engrave(Image.fromarray(a), *FINAL)
    im.save(OUT / '_nofire.png')
    np.save(OUT / '_knight.npy', letters & (xx >= 82))
    print('去热量灯', int(hit.sum()), '格；Shift', gh, '格高 → px4/_nofire.png')


def fire(*seeds):
    import px_mach_rig as R
    c = Image.open(OUT / '_nofire.png').convert('RGBA')
    knight = np.load(OUT / '_knight.npy')
    halo = knight.copy()
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        halo |= np.roll(np.roll(knight, dy, 0), dx, 1)
    x0, y0, x1, y1 = FIRE_BOX
    m = np.zeros((H, W), bool)
    m[y0:y1, x0:x1] = True
    m &= ~halo
    mk = Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).convert('RGB')
    mk.save(OUT / '_mask_fire.png')
    for seed in seeds or ('9901',):
        body = {'description': FIRE_DESC, 'seed': int(seed), 'crop_to_mask': True, 'no_background': False,
                'inpainting_image': {'image': C.b64(c), 'size': {'width': W, 'height': H}},
                'mask_image': {'image': C.b64(mk), 'size': {'width': W, 'height': H}}}
        before = P.generations_left()
        r = P.call('POST', '/inpaint-v3', body, timeout=300)
        res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
        lr = res.get('last_response') or {}
        imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
        P.log_usage('/inpaint-v3', {'seed': int(seed)}, {'images': len(imgs)}, 'itch 封面整团火重画（不在旧火上接）')
        for img in imgs[:1]:
            data = img.get('base64') if isinstance(img, dict) else img
            o = np.asarray(Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')).copy()
            a = np.asarray(c).copy()
            a[m] = o[m]
            Image.fromarray(a).save(OUT / f'fire_{seed}.png')
            # 查火有没有碰到掩码的上沿（碰到 = 又被切平）
            bright = a[..., :3].astype(int).sum(-1) > 150
            tops = [int(np.nonzero(bright[:, x])[0].min()) for x in range(x0, x1) if bright[:, x].any()]
            flat = sum(1 for tt in tops if tt <= y0 + 1)
            print('整团火', seed, '；火顶最高到第', min(tops) if tops else '-', '行，碰到掩码上沿的列', flat, '；余额', before, '→', P.generations_left(), flush=True)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    globals()[cmd](*args)
