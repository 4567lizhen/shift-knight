"""菜单鼠标指针：用 PixelLab 出（2026-11-26 Jacky：「用 pixel lab 吧，你以后再也不许自己画了」）。

    python tools/px_cursor.py gen <轮次名> [宽 高]      # 一次 /generate-image-v2，出一大批候选（≤32 像素一次 64 张）
    python tools/px_cursor.py sheet <轮次名>            # 候选拼成一张放大的总览图（编号在左上角）
    python tools/px_cursor.py init <轮次名> <强度,强度,…> [每个强度几张]
                                                       # 样图当起始帧（bitforge init_image），PixelLab 在它上面重画（2026-11-26 Jacky 定）
    python tools/px_cursor.py reinit <轮次名> <起始帧 png> <强度,强度,…> [每个强度几张]
                                                       # 拿上一轮挑中的那张当起始帧、开 PixelLab 的黑色描边重画（画布四边多留 1 格给描边）

第一轮（gen r1）把样图当「参考图」，PixelLab 只照大概重画：64 张都朝右上、尾巴成了钝的剑柄，Jacky 一张都不要（「这就不能做到一模一样吗」）。
所以改成「起始帧」：样图按它自己的格子（约 16 像素一格）取成原生大小、暗底抠透明，放进 20×24 画布，
不给风格图，init_image_strength 越大越贴近起始帧。

- 参考图（形状、配色）：docs/调研/鼠标样图/参考_样图C指针.png（Jacky 认定的样子：样图 C 的指针）。
- 风格图（像素大小、描边、明暗）：游戏里 PixelLab 出的改造卡图标 public/assets/art/ui/px/ui_mod_slash_1.png。
- 出的图存 docs/调研/鼠标样图/pixellab/<轮次名>/NN.png；扣多少次按出图前后的余额算，记在 meta.json。
钥匙只从环境变量 PIXELLAB_API_KEY 读（tools/art/pixellab.py），不打印、不写盘。
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools' / 'art'))
import pixellab as P  # noqa: E402

DIR = ROOT / 'docs' / '调研' / '鼠标样图'
REF = DIR / '参考_样图C指针.png'
STYLE = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px' / 'ui_mod_slash_1.png'
DESC = ('a mouse cursor pointer icon for a steampunk game menu, an arrow pointer whose sharp tip points to the top-left corner and whose tail ends in a sharp point at the bottom-right. '
        'The upper half (the tip) is glowing orange-hot metal with bright yellow highlight streaks and a slightly serrated right edge. '
        'A thin brass bar crosses the middle with one round gold rivet on it. '
        'The lower half is dark iron shaped like a swallow tail: a V-shaped notch at the bottom, the right point longer than the left, '
        'with a light grey bevel on its right edge. Brass outline around the whole pointer and a thin dark outer edge. '
        'Single object, centered, crisp pixel art, transparent background, no shadow, no text.')


def b64png(path):
    im = Image.open(path).convert('RGBA')
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return im.size, base64.b64encode(buf.getvalue()).decode('ascii')


def gen(name, w=20, h=24):
    out = DIR / 'pixellab' / name
    out.mkdir(parents=True, exist_ok=True)
    (rw, rh), rb = b64png(REF)
    (sw, sh), sb = b64png(STYLE)
    body = {
        'description': DESC,
        'image_size': {'width': w, 'height': h},
        'no_background': True,
        'reference_images': [{'image': {'type': 'base64', 'base64': rb, 'format': 'png'}, 'size': {'width': rw, 'height': rh},
                              'usage_description': 'Exact shape and colours of the pointer to draw (orange-hot tip, brass bar with a gold rivet, dark iron swallow tail).'}],
        'style_image': {'image': {'type': 'base64', 'base64': sb, 'format': 'png'}, 'size': {'width': sw, 'height': sh}},
        'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
    }
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    P.log_usage('/generate-image-v2', {k: v for k, v in body.items() if k not in ('reference_images', 'style_image')}, r, f'cursor {name}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'没出成：{json.dumps(res, ensure_ascii=False)[:500]}')
    imgs = (res.get('last_response') or {}).get('images') or []
    for i, it in enumerate(imgs):
        data = it.get('base64') if isinstance(it, dict) else it
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    after = P.balance()['subscription']['generations']
    meta = {'endpoint': '/generate-image-v2', 'size': [w, h], 'count': len(imgs), 'spent': before - after, 'balance_after': after, 'desc': DESC}
    (out / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'出了 {len(imgs)} 张，扣 {before - after} 次，剩 {after}')


def init_frame(w=20, h=24):
    """样图 → 起始帧：每 16×16 一格取中间的平均色，暗底（亮度 < 0.16）抠成透明，裁到人物、放进 w×h 画布中间偏左上"""
    import colorsys
    im = Image.open(REF).convert('RGB')
    B = 16
    cols, rows = im.width // B, im.height // B
    cells = {}
    for y in range(rows):
        for x in range(cols):
            box = im.crop((x * B + 4, y * B + 4, x * B + 12, y * B + 12))
            px = list(box.getdata())
            c = tuple(sum(p[i] for p in px) // len(px) for i in range(3))
            if colorsys.rgb_to_hsv(*[v / 255 for v in c])[2] >= 0.16:
                cells[(x, y)] = c
    xs = [x for x, _ in cells]
    ys = [y for _, y in cells]
    x0, y0 = min(xs), min(ys)
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    for (x, y), c in cells.items():
        if x - x0 + 1 < w and y - y0 + 1 < h:
            out.putpixel((x - x0 + 1, y - y0 + 1), c + (255,))
    return out


def init(name, strengths, per=2, w=20, h=24):
    out = DIR / 'pixellab' / name
    out.mkdir(parents=True, exist_ok=True)
    f0 = init_frame(w, h)
    f0.save(out / '起始帧.png')
    buf = io.BytesIO()
    f0.save(buf, 'PNG')
    ib = base64.b64encode(buf.getvalue()).decode('ascii')
    before = P.balance()['subscription']['generations']
    k = 0
    for st in strengths:
        for j in range(per):
            body = {
                'description': DESC,
                'image_size': {'width': w, 'height': h},
                'no_background': True,
                'init_image': {'type': 'base64', 'base64': ib, 'format': 'png'},
                'init_image_strength': st,
                'seed': 4100 + k,
            }
            r = P.call('POST', '/create-image-bitforge', body, timeout=300)
            P.log_usage('/create-image-bitforge', {kk: vv for kk, vv in body.items() if kk != 'init_image'}, {kk: vv for kk, vv in r.items() if kk != 'image'}, f'cursor {name} init {st}')
            data = (r.get('image') or {}).get('base64')
            if data:
                Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{k:02d}_s{st}.png')
            k += 1
    after = P.balance()['subscription']['generations']
    meta = {'endpoint': '/create-image-bitforge', 'size': [w, h], 'strengths': strengths, 'per': per, 'spent': before - after, 'balance_after': after, 'desc': DESC}
    (out / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'出了 {k} 张，扣 {before - after} 次，剩 {after}')


def reinit(name, src, strengths, per=2, ring=False):
    """上一轮挑中的图当起始帧，outline = single color black outline 重画。
    2026-11-26 Jacky：起始帧那轮「其实我更喜欢第一个（00 号），但是这个指针需要有一个黑色的边缘……现在没有描边」。
    规矩是重新生成、不在原图上补，所以描边让 PixelLab 画。"""
    out = DIR / 'pixellab' / name
    out.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert('RGBA')
    bb = im.getbbox()
    im = im.crop(bb)
    w, h = im.width + 4, im.height + 4
    f0 = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    f0.alpha_composite(im, (2, 2))
    if ring:
        # 第三轮光开 outline 选项没用（起始帧强度 400–700 时 PixelLab 照原样保留了没有黑边的轮廓）：
        # 起始帧外面先套一圈黑（只是喂给 PixelLab 的起始帧，成品还是它重画的，不在成品上改）
        a = f0.split()[3].point(lambda v: 255 if v >= 128 else 0)
        from PIL import ImageFilter
        grown = a.filter(ImageFilter.MaxFilter(3))
        ringmask = Image.eval(Image.merge('RGB', (grown, a, a)).split()[0], lambda v: v)
        black = Image.new('RGBA', (w, h), (16, 10, 8, 255))
        ring_only = Image.composite(black, Image.new('RGBA', (w, h), (0, 0, 0, 0)), grown)
        ring_only.alpha_composite(f0)
        f0 = ring_only
    f0.save(out / '起始帧.png')
    buf = io.BytesIO()
    f0.save(buf, 'PNG')
    ib = base64.b64encode(buf.getvalue()).decode('ascii')
    before = P.balance()['subscription']['generations']
    k = 0
    for st in strengths:
        for j in range(per):
            body = {
                'description': DESC + ' Thick solid black outline around the whole pointer so it stands out on any background.',
                'image_size': {'width': w, 'height': h},
                'no_background': True,
                'outline': 'single color black outline',
                'init_image': {'type': 'base64', 'base64': ib, 'format': 'png'},
                'init_image_strength': st,
                'seed': 5100 + k,
            }
            r = P.call('POST', '/create-image-bitforge', body, timeout=300)
            P.log_usage('/create-image-bitforge', {kk: vv for kk, vv in body.items() if kk != 'init_image'}, {kk: vv for kk, vv in r.items() if kk != 'image'}, f'cursor {name} reinit {st}')
            data = (r.get('image') or {}).get('base64')
            if data:
                Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{k:02d}_s{st}.png')
            k += 1
    after = P.balance()['subscription']['generations']
    meta = {'endpoint': '/create-image-bitforge', 'src': str(src), 'size': [w, h], 'outline': 'single color black outline',
            'strengths': strengths, 'per': per, 'spent': before - after, 'balance_after': after}
    (out / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'出了 {k} 张，扣 {before - after} 次，剩 {after}')


def sheet(name, z=6):
    src = DIR / 'pixellab' / name
    files = sorted(src.glob('[0-9][0-9]*.png'))
    ims = [Image.open(f).convert('RGBA') for f in files]
    w = max(i.width for i in ims) * z + 8
    h = max(i.height for i in ims) * z + 8
    cols = 8
    S = Image.new('RGBA', (cols * w, ((len(ims) + cols - 1) // cols) * h), (24, 18, 16, 255))
    d = ImageDraw.Draw(S)
    for k, (f, im) in enumerate(zip(files, ims)):
        x, y = (k % cols) * w, (k // cols) * h
        S.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x + 4, y + 4))
        d.text((x + 3, y + 1), f.stem, fill=(120, 200, 255))
    S.convert('RGB').save(DIR / 'pixellab' / f'{name}_总览.png')
    print(DIR / 'pixellab' / f'{name}_总览.png')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[0] == 'gen':
        gen(a[1], *(int(v) for v in a[2:4]))
    elif a[0] == 'sheet':
        sheet(a[1])
    elif a[0] == 'reinit':
        reinit(a[1], Path(a[2]), [int(v) for v in a[3].split(',')], *(int(v) for v in a[4:5] if v != '--ring'), ring='--ring' in a)
    elif a[0] == 'init':
        init(a[1], [int(v) for v in a[2].split(',')], *(int(v) for v in a[3:4]))
