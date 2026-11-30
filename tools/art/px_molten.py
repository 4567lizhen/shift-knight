"""第二关的铁水面（2026-11-29）。

起因：Jacky 对第二关的要求是「脚下有铁水缓慢流过，就整体的话呈暖色调」；游戏里现在的铁水是代码画的平涂色块
（沉下去的厅 = 一整条暗红色带，槽里 = 橙色条 + 2×2 的亮点），不流、不亮（raw/art/scene/shots/now_forge_molten_sunk.png）。
铁水不管地图外走哪个方向都要：沉下去的厅、槽里、格栅底下、地图外。

做法照第一关的腐蚀液：create-tiles-pro 出一组能互相接的 32×32 俯视地砖（约 10 次），随机铺成一片；
会动的部分交给现成的液面待机着色器（src/game/liquidIdle.ts：只在原有的几档颜色之间换，不挪形状）——所以颜色锁成固定几档。

    python tools/art/px_molten.py gen [种子]      # 出一组地砖 → raw/art/pixellab/production/forge/molten_<种子>/
    python tools/art/px_molten.py sheet <种子>    # 每块放大 + 随机铺一片 → _molten_<种子>.png
"""
import json
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge'
# 代码里铁水现在用的四档（forgeLevel.ts 的 C.molten0–3）+ 更暗的一档结壳。不加发白的：全屏最亮最白要留给骑士的火
PALETTE = ['#4a1206', '#7a1e08', '#c8481a', '#f08a2a', '#ffd27a']

MOLTEN = ('square top-down tiles of the surface of slowly flowing molten iron, seen from straight above, flat, no objects, no borders, no frame, '
          'the pattern runs out to all four tile edges so the tiles join seamlessly with each other: glowing orange liquid metal with soft brighter '
          'yellow-orange swirl streaks, and thin dark red flakes of cooling crust drifting on it: '
          '1). calm glowing orange surface with two faint curved swirl streaks 2). surface with one long bright curved streak '
          '3). surface with a small dark crust flake 4). surface with several thin crust flakes in a line 5). surface with soft ripples '
          '6). a brighter hot spot with a swirl 7). a darker cooler patch with thin glowing cracks 8). plain glowing orange surface')


def gen(seed='9601'):
    before = P.generations_left()
    r = P.create_tiles_pro(MOLTEN, note='锻造室铁水面', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           outline_mode='segmentation', target_palette={'colors': PALETTE, 'name': 'forge_molten'}, seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    t = P.get_tiles_pro(r['tile_id'])
    d = OUT / f'molten_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, d / f'{k}.png')
    (d / 'tiles.json').write_text(json.dumps({k: v for k, v in t.items() if k != 'storage_urls' and 'url' not in k}, ensure_ascii=False, indent=2, default=str),
                                  encoding='utf-8')
    print('铁水', len(urls), '块 →', d.relative_to(ROOT), '；余额', before, '→', P.generations_left(), '（扣次数有延迟，这个差可能偏小）', flush=True)


def tiles(seed):
    d = OUT / f'molten_{seed}'
    out = []
    for p in sorted(d.glob('*.png')):
        im = Image.open(p).convert('RGBA')
        if im.size[0] % 32 == 0 and im.size[1] % 32 == 0 and im.size != (32, 32):      # 有时回来的是一整张图集
            for y in range(0, im.height, 32):
                for x in range(0, im.width, 32):
                    out.append(im.crop((x, y, x + 32, y + 32)))
        else:
            out.append(im)
    return out


def field(ts, cols, rows, seed=3):
    rnd = random.Random(seed)
    im = Image.new('RGBA', (cols * 32, rows * 32), (0, 0, 0, 255))
    for y in range(rows):
        for x in range(cols):
            im.alpha_composite(rnd.choice(ts), (x * 32, y * 32))
    return im


def sheet(seed):
    ts = tiles(seed)
    z = 4
    top = Image.new('RGB', (len(ts) * (32 * z + 6) + 6, 32 * z + 12), (30, 30, 36))
    for i, t in enumerate(ts):
        top.paste(t.convert('RGB').resize((32 * z, 32 * z), Image.NEAREST), (6 + i * (32 * z + 6), 6))
    f = field(ts, 20, 9).convert('RGB').resize((20 * 64, 9 * 64), Image.NEAREST)
    out = Image.new('RGB', (max(top.width, f.width), top.height + f.height + 8), (30, 30, 36))
    out.paste(top, (0, 0))
    out.paste(f, (0, top.height + 8))
    p = OUT / f'_molten_{seed}.png'
    out.save(p)
    cols = sorted({tuple(c) for t in ts for c in np.asarray(t.convert('RGB')).reshape(-1, 3)})
    print('→', p.relative_to(ROOT), out.size, len(ts), '块；用到的颜色', len(cols), '种')


# ───────────────────────── 第二种做法：一整张大的铁水面 ────────────────────────────────────────────────────────────────
# 9601 那组 32×32 的小砖随机铺开以后格子感很重（每块各画各的，旋涡、黑壳一眼看出是一块块拼的）→ 改成出一整张 128×128，
# 流纹尺度大；四边接不上就左右、上下各镜像一次拼成 256×256（只翻不画），再平铺。
# 9612（不带参考图）四张都太花：深色的带太粗太多，镜像平铺以后是一格格的菱形花纹；而且每张四周自带一圈 1–2 格的平色边。
# → 改成「几乎一个颜色，只有稀疏的细亮线和很淡的暗斑，都横着走」，颜色只给四档（去掉最暗的结壳色），平铺时先裁掉边
TEX = ('a top-down texture of the calm surface of molten iron that fills the whole image right up to all four edges, seen from straight above, completely flat. '
       'It is almost one even glowing orange color. On it only a few thin, sparse, slightly brighter yellow-orange streak lines, all running roughly '
       'left to right in long gentle waves, and a few soft slightly darker orange patches stretched in the same direction. Very low contrast, calm, '
       'the same density everywhere. No dark red bands, no black, no vortex, no spiral, no rocks, no crust, no objects, no border, no frame, no outline. '
       'Pixel art, flat colors')
TEX_PAL = ['#a83a14', '#c8481a', '#f08a2a', '#ffd27a']


def tex(seed='9611', size='128', mode=''):
    # mode='noref'：不带概念图当参考（带着的那版连着三次被判 against policy；同样的话走 create-tiles-pro 能过）
    import base64
    import io
    import px_mach_rig as R
    n = int(size)
    ref = Image.open(ROOT / 'review' / '美术样张' / '背景' / '概念_A_铁水湖上的钢平台.png').convert('RGBA').crop((1040, 560, 1200, 720))   # 概念图里一块只有铁水的地方
    body = {'description': TEX, 'image_size': {'width': n, 'height': n}, 'seed': int(seed), 'no_background': False,
            'reference_images': [{'image': R.b64(ref), 'size': {'width': ref.width, 'height': ref.height},
                                  'usage_description': 'the look of the molten iron surface in our concept art: its colors and how the flow streaks curl. '
                                                       'Redraw it as clean pixel art; ignore everything that is not molten iron'}],
            'target_palette': {'colors': TEX_PAL, 'name': 'forge_molten'}}
    if mode == 'noref':
        body.pop('reference_images')
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    d = OUT / f'moltentex_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    (d / '_job.txt').write_text(str(jid), encoding='utf-8')
    res = R.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    imgs = (res.get('last_response') or {}).get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i}.png')
    P.log_usage('/generate-image-v2', {'name': 'moltentex', 'seed': int(seed), 'size': [n, n], 'job': jid}, {'images': len(imgs)}, '锻造室铁水面（整张）')
    print('铁水面', len(imgs), '张 →', d.relative_to(ROOT), '；余额', before, '→', P.generations_left(), '（有延迟）', flush=True)


def snap(im):
    """锁回那五档颜色（出图偶尔带进别的色）。"""
    a = np.asarray(im.convert('RGB')).astype(int)
    pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in sorted(set(PALETTE + TEX_PAL))])
    idx = ((a[:, :, None, :] - pal[None, None]) ** 2).sum(-1).argmin(-1)
    return Image.fromarray(pal[idx].astype(np.uint8), 'RGB')


def mirror(im):
    """左右、上下各镜像一次 → 四边都接得上的一大块。"""
    w, h = im.size
    out = Image.new('RGB', (w * 2, h * 2))
    out.paste(im, (0, 0))
    out.paste(im.transpose(Image.FLIP_LEFT_RIGHT), (w, 0))
    out.paste(im.transpose(Image.FLIP_TOP_BOTTOM), (0, h))
    out.paste(im.transpose(Image.FLIP_LEFT_RIGHT).transpose(Image.FLIP_TOP_BOTTOM), (w, h))
    return out


def wrap(im, margin=4, search=28):
    """不镜像：在上下、左右各找一对最像的行 / 列，裁到这对之间，直接首尾相接（只裁不画）。返回 (图, 接缝处平均差多少)。"""
    a = np.asarray(im.convert('RGB')).astype(int)
    h, w = a.shape[:2]
    best = None
    for y0 in range(margin, margin + search):
        for y1 in range(h - margin - search, h - margin):
            d = np.abs(a[y0, margin:w - margin] - a[y1, margin:w - margin]).sum(-1).mean()
            if best is None or d < best[0]:
                best = (d, y0, y1)
    dy, y0, y1 = best
    a = a[y0:y1]
    best = None
    for x0 in range(margin, margin + search):
        for x1 in range(w - margin - search, w - margin):
            d = np.abs(a[:, x0] - a[:, x1]).sum(-1).mean()
            if best is None or d < best[0]:
                best = (d, x0, x1)
    dx, x0, x1 = best
    return Image.fromarray(a[:, x0:x1].astype(np.uint8), 'RGB'), round(float(dy), 1), round(float(dx), 1)


def texsheet(seed):
    d = OUT / f'moltentex_{seed}'
    ims = [snap(Image.open(p)) for p in sorted(d.glob('[0-9].png'))]
    cells = []
    for i, im in enumerate(ims):
        core = im.crop((4, 4, im.width - 4, im.height - 4))          # 四周自带的平色边裁掉
        w, dy, dx = wrap(im)
        print(i, '直接接：接缝平均色差 上下', dy, '左右', dx, '块', w.size)
        for m in (mirror(core), w):
            f = Image.new('RGB', (640, 360))
            for y in range(0, 360, m.height):
                for x in range(0, 640, m.width):
                    f.paste(m, (x, y))
            cells.append(f.resize((1280, 720), Image.NEAREST))   # 游戏里一屏的大小（素材 2 倍显示）
    out = Image.new('RGB', (1280 * 2 + 8, 728 * len(ims)), (30, 30, 36))
    for i, c in enumerate(cells):
        out.paste(c, ((i % 2) * 1288, (i // 2) * 728))
    p = OUT / f'_moltentex_{seed}.png'
    out.save(p)
    print('→', p.relative_to(ROOT), out.size, len(ims), '张；每行左 = 镜像拼，右 = 直接接')


# ───────────────────────── 导出样张 ────────────────────────────────────────────────────────────────────────────────
PICK = ('moltentex_9613', 1)      # 平静的那批里细亮线最顺的一张；首尾直接相接（上下、左右的接缝逐格一样）


def export():
    """→ public/assets/art/forge/forge_molten.png + manifest 的 forge_px_molten（新编号，样张）。"""
    import px_kit as K
    im = snap(Image.open(OUT / PICK[0] / f'{PICK[1]}.png'))
    t, dy, dx = wrap(im)
    t.save(ROOT / 'public' / 'assets' / 'art' / 'forge' / 'forge_molten.png')
    cols = sorted({'#%02x%02x%02x' % tuple(c) for c in np.asarray(t).reshape(-1, 3)})
    K.set_entries([{'id': 'forge_px_molten', 'type': 'image', 'path': 'art/forge/forge_molten.png', 'width': t.width, 'height': t.height,
                    'displayHeight': t.height * 2, 'origin': [0.0, 0.0], 'pixelArt': True, 'status': 'sample', 'palette': cols,
                    'note': f'{t.width}×{t.height} 像素。第二关的铁水面（样张）：能四方平铺的一块，几乎一个橙色，上面稀疏的细亮线横着走。'
                            f'只有 {len(cols)} 档颜色（palette），留给液面待机着色器在这几档之间换色来做「慢慢流」，不要整层平移。'
                            '用在：地图外（垫在地板烤图下面、跟着镜头慢一点动）、沉下去的厅、槽里、格栅底下。'
                            '最亮一档是 #ffd27a，不发白——全屏最亮最白留给骑士的火。做法见 tools/art/px_molten.py'}])
    print('forge_px_molten', t.size, cols, '接缝色差', dy, dx)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:] or ['gen']
    {'gen': gen, 'sheet': sheet, 'tex': tex, 'texsheet': texsheet, 'export': export}[cmd](*args)
