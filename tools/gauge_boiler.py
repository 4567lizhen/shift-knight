"""换挡表「锅炉核心」正式素材（2026-11-27 Jacky 定稿：概念图 docs/调研/换挡表核心样图/样图C1_大数字.png，「定了，开始出」）。

三层：剑在最后（随档位变长、4–5 档开膛伸炮），锅炉压在剑的左半截上面（随档位变形），锅炉正面的大数字窗里叠现在那套数字图。
流程（全部像素画由 PixelLab 出；这里只做起始帧和拼表）：
  1. Codex 照定稿概念图出两张分层图（纯绿底）：正式素材/分层_boiler.png（3×2 格）、分层_sword_rows.png（6 行）
  2. python tools/gauge_boiler.py prep      抠绿、切格、按锚点对齐、缩到游戏像素大小 → 正式素材/起始帧/
  3. python tools/gauge_boiler.py px ...    PixelLab edit-images-v2 把起始帧一批重画成原生像素画（一批里的几张画风一致、位置不动）
  4. 质检（tools/sprite_qc.py --raw）、拼精灵表、写 manifest

钥匙只从环境变量 PIXELLAB_API_KEY 读（tools/art/pixellab.py），不打印、不写盘。
"""
import base64
import io
import json
import sys
from collections import deque
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools' / 'art'))
DIR = ROOT / 'docs' / '调研' / '换挡表核心样图' / '正式素材'
INIT = DIR / '起始帧'


def key_green(im: Image.Image) -> Image.Image:
    """纯绿底抠透明：绿明显压过红和蓝的格子都算底（包括和描边糊在一起的绿边）"""
    im = im.convert('RGBA')
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, _ = px[x, y]
            if g > 90 and g > r + 45 and g > b + 45:
                px[x, y] = (0, 0, 0, 0)
    return im


def keep_main(im: Image.Image, min_px: int = 400) -> Image.Image:
    """只留大块（八连通 ≥ min_px 格），去掉格子分隔线、绿边残渣"""
    w, h = im.size
    a = im.split()[3].load()
    seen = [[False] * w for _ in range(h)]
    keep = Image.new('L', (w, h), 0)
    kp = keep.load()
    for y0 in range(h):
        for x0 in range(w):
            if seen[y0][x0] or a[x0, y0] < 128:
                continue
            q = deque([(x0, y0)])
            seen[y0][x0] = True
            comp = []
            while q:
                x, y = q.popleft()
                comp.append((x, y))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and a[nx, ny] >= 128:
                            seen[ny][nx] = True
                            q.append((nx, ny))
            if len(comp) >= min_px:
                for x, y in comp:
                    kp[x, y] = 255
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    out.paste(im, (0, 0), keep)
    return out


def panels(path: Path, cols: int, rows: int, inset: int = 10):
    im = Image.open(path).convert('RGB')
    W, H = im.size
    pw, ph = W / cols, H / rows
    res = []
    for r in range(rows):
        for c in range(cols):
            box = (round(c * pw) + inset, round(r * ph) + inset, round((c + 1) * pw) - inset, round((r + 1) * ph) - inset)
            res.append(keep_main(key_green(im.crop(box))))
    return res


def shrink(im: Image.Image, f: float) -> Image.Image:
    """按面积缩小（预乘 alpha，免得透明边把颜色拉黑），alpha 过半算实心"""
    w, h = round(im.width * f), round(im.height * f)
    r, g, b, a = im.split()
    pre = Image.merge('RGB', [Image.composite(ch, Image.new('L', im.size, 0), a) for ch in (r, g, b)])
    pre = pre.resize((w, h), Image.BOX)
    al = a.resize((w, h), Image.BOX)
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    pp, ap, op = pre.load(), al.load(), out.load()
    for y in range(h):
        for x in range(w):
            av = ap[x, y]
            if av >= 128:
                op[x, y] = tuple(min(255, round(v * 255 / av)) for v in pp[x, y]) + (255,)
    return out


def bbox_info(im: Image.Image):
    bb = im.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox()
    return bb


def components(im: Image.Image, min_px: int = 200):
    """八连通的大块：[(格数, 掩码图, bbox)]，按上下排"""
    w, h = im.size
    a = im.split()[3].load()
    seen = [[False] * w for _ in range(h)]
    res = []
    for y0 in range(h):
        for x0 in range(w):
            if seen[y0][x0] or a[x0, y0] < 128:
                continue
            q = deque([(x0, y0)])
            seen[y0][x0] = True
            pts = []
            while q:
                x, y = q.popleft()
                pts.append((x, y))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and a[nx, ny] >= 128:
                            seen[ny][nx] = True
                            q.append((nx, ny))
            if len(pts) >= min_px:
                m = Image.new('L', (w, h), 0)
                mp = m.load()
                for x, y in pts:
                    mp[x, y] = 255
                res.append((len(pts), m, m.getbbox()))
    return sorted(res, key=lambda c: c[2][1])


# 几何（游戏像素；2026-11-27 按定稿概念图的比例：锅炉宽 ≈ 剑身高的 6 倍，剑横穿锅炉下半截、和 3–5 档的活塞同一高度）
F_BOILER = 0.22      # 分层_boiler.png → 游戏像素（锅炉 56 宽、57 高，数字窗里面约 22×17，放得下现在那套 13×17 的数字）
F_SWORD = 0.15       # 分层_sword_rows.png → 游戏像素（剑身 10–11 高，光点座 3–4 格、间距 6；0.125 时光点太小，看不清）
BOILER_CANVAS = (76, 80)
BOILER_SHIFT = 12    # 锅炉画在 64 宽的格子正中，整体往右挪 12 给左边露出来的剑柄头
SWORD_Y = 55         # 剑的中线在锅炉图里的高度（3–5 档两侧活塞那一排）
POMMEL_SRC = 150     # 剑柄头 + 一截握把（原图像素，从剑柄最左边算），握把那头藏在锅炉后面
BLADE_SRC = 221      # 剑身层从护手右边开始切（原图像素，从剑柄最左边算），往右 6 格才是第一个光点座
BLADE_CANVAS = (96, 32)
BLADE_X = 65         # 剑身层左边在锅炉图里的 x（左边几格藏在锅炉后面；3–5 档活塞伸到 71，第一个光点座在 72 以后）


def prep():
    INIT.mkdir(parents=True, exist_ok=True)
    info = {}
    # 剑：6 行，每行一把，剑柄最左边都在同一列；中线 = 剑柄头上下的正中
    im = Image.open(DIR / '分层_sword_rows.png').convert('RGBA')
    swords = [c for c in components(im, 3000) if c[2][3] - c[2][1] < 400]
    assert len(swords) == 6, f'剑应该是 6 把，找到 {len(swords)}'
    pieces = []
    for i, (_, m, bb) in enumerate(swords):
        one = Image.new('RGBA', im.size, (0, 0, 0, 0))
        one.paste(im, (0, 0), m)
        knob = one.crop((bb[0], bb[1], bb[0] + 70, bb[3])).getbbox()
        cy = bb[1] + (knob[1] + knob[3]) / 2
        pieces.append((one, bb, cy))
        info[f'sword_{i}'] = {'bbox_src': bb, 'center_y_src': cy}
    # 剑柄头：取第 0 档那把（6 把一样）
    one, bb, cy = pieces[0]
    pommel = shrink(one.crop((bb[0], round(cy - 48), bb[0] + POMMEL_SRC, round(cy + 48))), F_SWORD)
    # 剑身：6 档各一张，中线放在画布正中
    bw, bh = BLADE_CANVAS
    for i, (one, bb, cy) in enumerate(pieces):
        piece = one.crop((bb[0] + BLADE_SRC, round(cy - 128), bb[2] + 2, round(cy + 128)))
        s = shrink(piece, F_SWORD)
        c = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
        c.alpha_composite(s, (0, round(bh / 2 - s.height / 2)))
        assert s.getbbox()[2] <= bw, f'第 {i} 档剑身太长：{s.getbbox()}'
        c.save(INIT / f'blade_{i}.png')
        info[f'blade_{i}'] = {'bbox_px': c.getbbox()}
    # 锅炉：3×2 格，锚点 = 外形底边正中（锅底那只碗每档都一样）；剑柄头垫在后面
    bs = panels(DIR / '分层_boiler.png', 3, 2)
    cw, ch = BOILER_CANVAS
    for i, p in enumerate(bs):
        bb = bbox_info(p)
        ax, ay = (bb[0] + bb[2]) / 2, bb[3]
        s = shrink(p, F_BOILER)
        ox = round(32 + BOILER_SHIFT - ax * F_BOILER)
        oy = round(ch - 2 - ay * F_BOILER)
        c = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
        c.alpha_composite(pommel, (1, round(SWORD_Y - pommel.height / 2)))
        c.alpha_composite(s, (ox, oy))
        c.save(INIT / f'boiler_{i}.png')
        info[f'boiler_{i}'] = {'bbox_src': bb, 'bbox_px': c.getbbox()}
    (INIT / 'prep.json').write_text(json.dumps(info, indent=1), encoding='utf-8')
    print(json.dumps({k: v.get('bbox_px') for k, v in info.items()}, indent=0))


def mock(out: Path, src: Path = INIT, z: int = 4):
    """拼起来看：剑身层 → 锅炉层，0–5 档一排（只是给人看的预览，不进游戏）"""
    frames = []
    bx = BLADE_X
    for i in range(6):
        b = Image.open(src / f'boiler_{i}.png').convert('RGBA')
        bl = Image.open(src / f'blade_{i}.png').convert('RGBA')
        c = Image.new('RGBA', (bx + bl.width + 2, b.height), (0, 0, 0, 0))
        c.alpha_composite(bl, (bx, round(SWORD_Y - bl.height / 2)))
        c.alpha_composite(b, (0, 0))
        frames.append(c)
    w = max(f.width for f in frames) * z + 12
    h = frames[0].height * z + 12
    S = Image.new('RGBA', (3 * w, 2 * h), (24, 18, 16, 255))
    for i, f in enumerate(frames):
        S.alpha_composite(f.resize((f.width * z, f.height * z), Image.NEAREST), ((i % 3) * w + 6, (i // 3) * h + 6))
    S.convert('RGB').save(out)
    print(out)


def sheet(files, out, z=4, cols=6, label=True):
    ims = [Image.open(f).convert('RGBA') for f in files]
    w = max(i.width for i in ims) * z + 8
    h = max(i.height for i in ims) * z + 8
    rows = (len(ims) + cols - 1) // cols
    S = Image.new('RGBA', (cols * w, rows * h), (24, 18, 16, 255))
    d = ImageDraw.Draw(S)
    for k, (f, im) in enumerate(zip(files, ims)):
        x, y = (k % cols) * w, (k // cols) * h
        S.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x + 4, y + 4))
        if label:
            d.text((x + 3, y + 1), Path(f).stem, fill=(120, 200, 255))
    S.convert('RGB').save(out)
    print(out)


STYLE_REF = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px' / 'hud_gauge.png'   # 现在那只表（PixelLab 出的原生像素），只当画风参考
DESC = {
    'boiler': ('Crisp native pixel art of a small riveted steampunk boiler (brass, bronze and dark iron, warm orange glow), '
               'with a large EMPTY dark number window in the upper half of its front and a fire door below it; a brass sword pommel knob peeks out from behind its left side. '
               'Keep every shape, part and position exactly as in the input image; only clean it up: hard pixel edges, a dark 1-pixel outline around the whole object, '
               'clear shading, no blur, no stray pixels, no holes. Transparent background. No text, no digits.'),
    'blade': ('Crisp native pixel art of the right half of a steampunk sword pointing right (warm grey steel blade with brass edges), '
              'with exactly five small round dark empty light sockets in a row near its left end and NO other sockets anywhere. '
              'Keep every shape and position exactly as in the input image; only clean it up: hard pixel edges, a dark 1-pixel outline, clear shading, '
              'no blur, no stray pixels, no holes. Transparent background. No glow, no text.'),
}


def b64(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return base64.b64encode(buf.getvalue()).decode('ascii')


def px(layer: str, frames: list[int], rnd: str, method: str = 'edit_with_reference', seed: int = 7100, width: int = 0, extra: str = ''):
    """PixelLab edit-images-v2：一批起始帧一起重画成原生像素画（一批里画风一致、位置不动）"""
    import pixellab as P
    out = DIR / 'pixellab' / rnd
    out.mkdir(parents=True, exist_ok=True)
    ims = [Image.open(INIT / f'{layer}_{i}.png').convert('RGBA') for i in frames]
    if width:
        # 画布收窄到刚好装下：画布太宽时 PixelLab 会把剑身拉长到画布边（2026-11-27 第 2、3 轮的 2 档剑身都长过了 3 档）
        ims = [im.crop((0, 0, width, im.height)) for im in ims]
    w, h = ims[0].size
    body = {
        'method': method,
        'edit_images': [{'image': {'type': 'base64', 'base64': b64(im), 'format': 'png'}, 'width': w, 'height': h} for im in ims],
        'image_size': {'width': w, 'height': h},
        'no_background': True,
        'seed': seed,
    }
    if method == 'edit_with_reference':
        ref = Image.open(STYLE_REF).convert('RGBA')
        body['reference_image'] = {'image': {'type': 'base64', 'base64': b64(ref), 'format': 'png'}, 'width': ref.width, 'height': ref.height}
        body['description'] = DESC[layer] + extra
    else:
        body['description'] = DESC[layer] + extra
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/edit-images-v2', body, timeout=300)
    P.log_usage('/edit-images-v2', {k: v for k, v in body.items() if k not in ('edit_images', 'reference_image')}, r, f'gauge {layer} {rnd}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'没出成：{json.dumps(res, ensure_ascii=False)[:800]}')
    imgs = (res.get('last_response') or {}).get('images') or []
    for i, it in zip(frames, imgs):
        data = it.get('base64') if isinstance(it, dict) else it
        got = Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')
        if width:
            full = Image.new('RGBA', BLADE_CANVAS if layer == 'blade' else BOILER_CANVAS, (0, 0, 0, 0))
            full.alpha_composite(got, (0, 0))
            got = full
        got.save(out / f'{layer}_{i}.png')
    after = P.balance()['subscription']['generations']
    meta = {'endpoint': '/edit-images-v2', 'method': method, 'layer': layer, 'frames': frames, 'size': [w, h], 'seed': seed,
            'count': len(imgs), 'spent': before - after, 'balance_after': after, 'desc': body['description']}
    (out / f'meta_{layer}.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{layer} {frames}：出了 {len(imgs)} 张，扣 {before - after} 次，剩 {after}')


def sockets(im: Image.Image):
    """剑身上 5 个光点座的中心（深色十字，亮度 < 60），按 x 排；还有剑身中线 y"""
    im = im.convert('RGBA')
    p = im.load()
    w, h = im.size
    ys = [y for y in range(h) for x in range(0, 6) if p[x, y][3] >= 128]
    cy = (min(ys) + max(ys)) / 2
    dark = [(x, y) for y in range(int(cy) - 3, int(cy) + 4) for x in range(w)
            if p[x, y][3] >= 128 and 0.299 * p[x, y][0] + 0.587 * p[x, y][1] + 0.114 * p[x, y][2] < 60]
    groups = []
    for x in sorted(set(x for x, _ in dark)):
        if groups and x - groups[-1][-1] <= 1:
            groups[-1].append(x)
        else:
            groups.append([x])
    res = []
    for g in groups[:5]:
        pts = [(x, y) for x, y in dark if x in g]
        res.append((min(x for x, _ in pts), min(y for _, y in pts), max(x for x, _ in pts) + 1, max(y for _, y in pts) + 1))
    return cy, res


PUB = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px'


def pack(boiler_src: list[str], blade_src: list[str]):
    """挑好的 6 张锅炉、6 张剑身拼成两张精灵表放进游戏；剑身按第一个光点座对齐（只挪位置，不改像素）"""
    bw, bh = BOILER_CANVAS
    B = Image.new('RGBA', (bw * 6, bh), (0, 0, 0, 0))
    for i, rnd in enumerate(boiler_src):
        B.alpha_composite(Image.open(DIR / 'pixellab' / rnd / f'boiler_{i}.png').convert('RGBA'), (i * bw, 0))
    sw, sh = BLADE_CANVAS
    S = Image.new('RGBA', (sw * 6, sh), (0, 0, 0, 0))
    ref = None
    socks = []
    for i, rnd in enumerate(blade_src):
        im = Image.open(DIR / 'pixellab' / rnd / f'blade_{i}.png').convert('RGBA')
        cy, so = sockets(im)
        assert len(so) == 5, f'第 {i} 档剑身光点座不是 5 个：{so}'
        if ref is None:
            ref = (so[0][0], round(cy))
        dx, dy = ref[0] - so[0][0], ref[1] - round(cy)
        frame = Image.new('RGBA', (sw, sh), (0, 0, 0, 0))
        frame.alpha_composite(im, (0, 0)) if dx == 0 and dy == 0 else frame.paste(im, (dx, dy), im)
        S.alpha_composite(frame, (i * sw, 0))
        socks.append([[a + dx, b + dy, c + dx, d + dy] for a, b, c, d in so])
        print(f'剑身 {i}（{rnd}）挪了 ({dx}, {dy})，光点座 {socks[-1]}')
    B.save(PUB / 'hud_boiler.png')
    S.save(PUB / 'hud_boiler_blade.png')
    print(PUB / 'hud_boiler.png', PUB / 'hud_boiler_blade.png')
    return socks


TRANS = DIR / 'pixellab' / 'transition'
SHEETS = {'boiler': ('hud_boiler.png', BOILER_CANVAS), 'blade': ('hud_boiler_blade.png', BLADE_CANVAS)}
ACTION = {
    'boiler': 'the steampunk boiler mechanically transforms: plates slide, parts extend or retract, glow changes; it stays in place at the same size',
    'blade': 'the sword blade mechanically transforms: it extends, splits open and a cannon barrel slides out; the hilt on the left stays fixed',
}
# 每一段换挡具体在变什么（照定稿概念图）；没写的用上面那句通用的
STEP = {
    'boiler': {
        (0, 1): 'the cold boiler warms up: the fire door grille starts glowing orange',
        (1, 2): 'two small pressure valves pop up on top of the boiler and its seams start to glow',
        (2, 3): 'two short chimney stubs slide up out of the top and two small pistons slide out of the sides',
        (4, 5): 'overdrive: the boiler plates crack open revealing molten orange glow; no flying sparks, nothing outside the boiler outline',
    },
    'blade': {
        (0, 1): 'the short blade slides outward and grows a little longer to the right',
        (1, 2): 'the sword blade slides outward and grows longer to the right',
        (2, 3): 'the long sword grows into a wider, longer greatsword, the tip moving to the right',
        (3, 4): 'the front half of the greatsword splits open into upper and lower jaws and a brass cannon barrel slides out forward between them',
        (4, 5): 'the single cannon barrel splits into two stacked cannon barrels, a twin cannon',
    },
}


def interp(layer: str, a: int, b: int, seed: int = 9100, pad: int = 0):
    """PixelLab interpolation-v2：游戏里那张精灵表的第 a、b 帧当首尾关键帧，出中间的过渡帧（>64 格只给 2 张，10 点一次）。
    pad：关键帧上下补透明补到这么高再送（剑身 96×32 太扁，2026-11-27 第一次 3→4 出来是几根断线）；回来再裁回原高"""
    import pixellab as P
    TRANS.mkdir(parents=True, exist_ok=True)
    name, (fw, fh) = SHEETS[layer]
    sheet = Image.open(PUB / name).convert('RGBA')
    ph = max(fh, pad)
    top = (ph - fh) // 2

    def key(i):
        im = Image.new('RGBA', (fw, ph), (0, 0, 0, 0))
        im.alpha_composite(sheet.crop((i * fw, 0, (i + 1) * fw, fh)), (0, top))
        return im
    kf = lambda im: {'image': {'type': 'base64', 'base64': b64(im), 'format': 'png'}, 'size': {'width': fw, 'height': ph}}
    action = STEP[layer].get((a, b), ACTION[layer])
    body = {'start_image': kf(key(a)), 'end_image': kf(key(b)), 'action': action,
            'image_size': {'width': fw, 'height': ph}, 'no_background': True, 'seed': seed}
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/interpolation-v2', body, timeout=300)
    P.log_usage('/interpolation-v2', {k: v for k, v in body.items() if k not in ('start_image', 'end_image')}, r, f'gauge {layer} {a}->{b}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job, quiet=True) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'没出成：{json.dumps(res, ensure_ascii=False)[:800]}')
    imgs = (res.get('last_response') or {}).get('images') or []
    files = []
    tag = f'_p{pad}' if pad else ''
    for k, it in enumerate(imgs):
        data = it.get('base64') if isinstance(it, dict) else it
        if isinstance(data, str) and data.startswith('data:'):
            data = data.split(',', 1)[1]
        got = Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')
        if pad and got.size == (fw, ph):
            got = got.crop((0, top, fw, top + fh))
        f = TRANS / f'{layer}_{a}_{b}{tag}_{k}.png'
        got.save(f)
        files.append(f)
    after = P.balance()['subscription']['generations']
    print(f'{layer} {a}→{b}{tag}：出了 {len(imgs)} 张 {[Image.open(f).size for f in files]}，扣 {before - after} 次，剩 {after}')
    return files


def pack_trans(boiler: dict, blade: dict, per: int = 2):
    """过渡帧拼成两张精灵表：第 k 段（k → k+1 档）占第 k·per 起的 per 帧。
    boiler / blade：{k: 文件名标签}，比如 {3: ''} 用 transition/boiler_3_4_0.png、_1.png；{3: '_p96'} 用 blade_3_4_p96_*.png。
    没给的段用首尾两张关键帧顶（等于半路直接换，不新画）。剑身按第一个光点座对齐（只挪位置）"""
    out = {}
    for layer, picks, name in (('boiler', boiler, 'hud_boiler_shift.png'), ('blade', blade, 'hud_boiler_blade_shift.png')):
        src_name, (fw, fh) = SHEETS[layer]
        sheet = Image.open(PUB / src_name).convert('RGBA')
        key = lambda i: sheet.crop((i * fw, 0, (i + 1) * fw, fh))
        S = Image.new('RGBA', (fw * per * 5, fh), (0, 0, 0, 0))
        ref = sockets(key(0))[1][0] if layer == 'blade' else None
        for k in range(5):
            for j in range(per):
                if k in picks:
                    im = Image.open(TRANS / f'{layer}_{k}_{k + 1}{picks[k]}_{j}.png').convert('RGBA')
                else:
                    im = key(k if j < per / 2 else k + 1)
                if layer == 'blade' and k in picks:
                    cy, so = sockets(im)
                    # 只在认全 5 个座时才对齐（中间帧有时把座画成灰的 / 白的，认不出来就原样放，代码会在座上画深色十字）
                    if len(so) == 5:
                        dx, dy = ref[0] - so[0][0], ref[1] - so[0][1]
                        if dx or dy:
                            fr = Image.new('RGBA', (fw, fh), (0, 0, 0, 0))
                            fr.paste(im, (dx, dy), im)
                            im = fr
                            print(f'{layer} {k}→{k + 1} 第 {j} 张挪了 ({dx}, {dy})')
                S.alpha_composite(im, ((k * per + j) * fw, 0))
        S.save(PUB / name)
        out[layer] = PUB / name
        print(PUB / name, S.size)
    return out


def bf(layer: str, frame: int, rnd: str, style_from: str, strengths: list[int], per: int = 3, seed: int = 8100):
    """单张用 bitforge 起始帧重画（起始帧强度高 = 长短形状贴住起始帧）；风格图、色板取同一批里已经出好的一张，保证画风一致。
    2026-11-27：edit-images-v2 每次都把 2 档剑身拉长到画布边（67 → 91 格，比 3 档还长），画布收窄又被画成一把带护手的短刀。"""
    import pixellab as P
    out = DIR / 'pixellab' / rnd
    out.mkdir(parents=True, exist_ok=True)
    init = Image.open(INIT / f'{layer}_{frame}.png').convert('RGBA')
    sty = Image.open(DIR / 'pixellab' / style_from).convert('RGBA')
    w, h = init.size
    before = P.balance()['subscription']['generations']
    k = 0
    for st in strengths:
        for j in range(per):
            body = {
                'description': DESC[layer],
                'image_size': {'width': w, 'height': h},
                'no_background': True,
                'init_image': {'type': 'base64', 'base64': b64(init), 'format': 'png'},
                'init_image_strength': st,
                'style_image': {'type': 'base64', 'base64': b64(sty), 'format': 'png'},
                'color_image': {'type': 'base64', 'base64': b64(sty), 'format': 'png'},
                'seed': seed + k,
            }
            r = P.call('POST', '/create-image-bitforge', body, timeout=300)
            P.log_usage('/create-image-bitforge', {kk: vv for kk, vv in body.items() if kk not in ('init_image', 'style_image', 'color_image')},
                        {kk: vv for kk, vv in r.items() if kk != 'image'}, f'gauge {layer}_{frame} {rnd} bf {st}')
            data = (r.get('image') or {}).get('base64')
            if data:
                Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{layer}_{frame}_s{st}_{j}.png')
            k += 1
    after = P.balance()['subscription']['generations']
    print(f'{layer}_{frame} bitforge：出了 {k} 张，扣 {before - after} 次，剩 {after}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[0] == 'prep':
        prep()
        mock(INIT / '起始帧_拼起来.png')
    elif a[0] == 'mock':
        mock(Path(a[2]), Path(a[1]))
    elif a[0] == 'pack':
        # python tools/gauge_boiler.py pack r3,r3,r4,r4,r3,r3 r3,r3,r4,r2,r2,r2
        print(pack(a[1].split(','), a[2].split(',')))
    elif a[0] == 'bf':
        # python tools/gauge_boiler.py bf blade 2 r5 r3/blade_1.png 500,700 [每个强度几张]
        bf(a[1], int(a[2]), a[3], a[4], [int(v) for v in a[5].split(',')], *(int(v) for v in a[6:7]))
    elif a[0] == 'px':
        # python tools/gauge_boiler.py px boiler 0,1,2,3,4,5 r1 [edit_with_reference|edit_with_text] [seed]
        # 可选第 6 个参数：画布收窄到多宽
        px(a[1], [int(v) for v in a[2].split(',')], a[3], *(a[4:5] or []), *(int(v) for v in a[5:7]))
    elif a[0] == 'pack_trans':
        # python tools/gauge_boiler.py pack_trans 0,1,2,3,4 3:_p96  （锅炉哪几段用新出的；剑身 段:标签）
        bo = {int(v): '' for v in a[1].split(',') if v}
        bl = dict((int(v.split(':')[0]), v.split(':')[1] if ':' in v else '') for v in (a[2].split(',') if len(a) > 2 and a[2] else []))
        pack_trans(bo, bl)
    elif a[0] == 'interp':
        # python tools/gauge_boiler.py interp boiler 3 4 [seed]：出 3→4 档的过渡帧
        # 可选：seed、补高到多少（剑身用 96 补成方的）
        interp(a[1], int(a[2]), int(a[3]), *(int(v) for v in a[4:6]))
