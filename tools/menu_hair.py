"""
主菜单骑士的头发被风吹（2026-11-27 Jacky：「主角的头发需要有被风吹动的效果」）。按规矩逐帧画、用 PixelLab，不整块挪 / 转：
1. 从主菜单场景层（menu_scene.png）裁出骑士头部那一块（后面是天空，场景层里那块透明）；
2. PixelLab edit-images-v2：同一张头部出几张「头发被风往右后方吹起」的版本，挑一张当「吹到最远」；
3. PixelLab interpolation-v2：原样 → 吹到最远，补中间帧；
4. 合成：每一帧只从 PixelLab 的图里拿头发的格子（白灰、亮的那些，还有新长出来的发梢），别的格子（护目镜、脸、肩甲）用原图，脸不会跟着闪。

    python tools/menu_hair.py crop                 裁头部 → docs/调研/主菜单改版/头发/head.png
    python tools/menu_hair.py blow [seed]          出 3 张吹起来的版本 → 头发/blow_<seed>_<i>.png
    python tools/menu_hair.py interp <吹起来那张> [seed]   原样 → 那张，中间帧 → 头发/mid_<seed>_<i>.png
    python tools/menu_hair.py pack <吹起来那张> <中间帧1> <中间帧2>   合成 → public/assets/art/menu/layers/menu_hair.png（帧条）
    python tools/menu_hair.py pack_seq <帧1> <帧2> …   按给的顺序合成（2026-11-27 用的：mid_8200_0 … mid_8200_13 blow_8100_2）

PixelLab 的钥匙只从环境变量读（tools/art/pixellab.py），不打印。
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools' / 'art'))
DIR = ROOT / 'docs' / '调研' / '主菜单改版' / '头发'
SCENE = ROOT / 'public' / 'assets' / 'art' / 'menu' / 'layers' / 'menu_scene.png'
OUT = ROOT / 'public' / 'assets' / 'art' / 'menu' / 'layers' / 'menu_hair.png'
# 头部那一块（美术像素，场景层坐标）：头发往右后方能吹出去的地方都留着（全是天空）
BOX = (532, 92, 596, 148)

DESC = ('Crisp native pixel art: the same knight seen from behind, his messy white-grey hair is blown hard to the right by a strong wind, '
        'strands streaming and lifted to the right and slightly up. Keep the goggles, face, ear, helmet strap, armor, every color and the position '
        'exactly the same; only the hair moves. Hard pixel edges, no blur. Transparent background.')


def b64(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return base64.b64encode(buf.getvalue()).decode('ascii')


def head() -> Image.Image:
    return Image.open(DIR / 'head.png').convert('RGBA')


def crop():
    DIR.mkdir(parents=True, exist_ok=True)
    im = Image.open(SCENE).convert('RGBA').crop(BOX)
    im.save(DIR / 'head.png')
    print('head', im.size)


def _images(res):
    out = []
    for it in (res.get('last_response') or {}).get('images') or []:
        data = it.get('base64') if isinstance(it, dict) else it
        if isinstance(data, str) and data.startswith('data:'):
            data = data.split(',', 1)[1]
        out.append(Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA'))
    return out


def blow(seed: int = 8100):
    import pixellab as P
    h = head()
    w, hh = h.size
    body = {
        'method': 'edit_with_reference',
        'edit_images': [{'image': {'type': 'base64', 'base64': b64(h), 'format': 'png'}, 'width': w, 'height': hh} for _ in range(3)],
        'image_size': {'width': w, 'height': hh},
        'no_background': True,
        'seed': seed,
        'reference_image': {'image': {'type': 'base64', 'base64': b64(h), 'format': 'png'}, 'width': w, 'height': hh},
        'description': DESC,
    }
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/edit-images-v2', body, timeout=300)
    P.log_usage('/edit-images-v2', {k: v for k, v in body.items() if k not in ('edit_images', 'reference_image')}, r, f'menu hair blow {seed}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job, quiet=True) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'没出成：{json.dumps(res, ensure_ascii=False)[:600]}')
    for i, im in enumerate(_images(res)):
        im.save(DIR / f'blow_{seed}_{i}.png')
    after = P.balance()['subscription']['generations']
    print(f'blow {seed}：扣 {before - after} 次，剩 {after}')


def interp(end_name: str, seed: int = 8200):
    import pixellab as P
    a = head()
    b = Image.open(DIR / end_name).convert('RGBA')
    w, h = a.size
    n = max(w, h)
    # 补成方的再送（太扁的图补间会出断线，2026-11-27 锅炉表踩过）
    pa = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    pb = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    oy = (n - h) // 2
    ox = (n - w) // 2
    pa.alpha_composite(a, (ox, oy))
    pb.alpha_composite(b, (ox, oy))
    kf = lambda im: {'image': {'type': 'base64', 'base64': b64(im), 'format': 'png'}, 'size': {'width': n, 'height': n}}
    body = {'start_image': kf(pa), 'end_image': kf(pb), 'action': 'hair blowing in the wind', 'image_size': {'width': n, 'height': n}, 'no_background': True, 'seed': seed}
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/interpolation-v2', body, timeout=300)
    P.log_usage('/interpolation-v2', {k: v for k, v in body.items() if k not in ('start_image', 'end_image')}, r, f'menu hair interp {seed}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job, quiet=True) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'没出成：{json.dumps(res, ensure_ascii=False)[:600]}')
    for i, im in enumerate(_images(res)):
        im.crop((ox, oy, ox + w, oy + h)).save(DIR / f'mid_{seed}_{i}.png')
    after = P.balance()['subscription']['generations']
    print(f'interp {seed}：扣 {before - after} 次，剩 {after}')


def is_hair(p) -> bool:
    """头发的格子：亮、偏灰白（不是肤色、不是护目镜的青、不是皮带的棕）"""
    r, g, b, a = p
    if a < 128:
        return False
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return lum > 120 and max(r, g, b) - min(r, g, b) < 60


def compose(gen: Image.Image) -> Image.Image:
    """一帧：头发的格子拿 PixelLab 的，别的拿原图；原图是头发、新图不是头发的格子 → 新图那格（头发吹走了，露出新图画的东西或天空）"""
    base = head()
    w, h = base.size
    out = base.copy()
    bp, gp, op = base.load(), gen.load(), out.load()
    for y in range(h):
        for x in range(w):
            if is_hair(gp[x, y]) or is_hair(bp[x, y]):
                op[x, y] = gp[x, y]
            # 发梢的深色描边：挨着新头发、新图里是深色的格子也拿新图的
            elif gp[x, y][3] >= 128 and bp[x, y][3] < 128:
                near = any(is_hair(gp[nx, ny]) for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if 0 <= nx < w and 0 <= ny < h)
                if near:
                    op[x, y] = gp[x, y]
    return out


def pack(blow_name: str, mid1: str, mid2: str):
    """帧条：0 原样、1 中间、2 中间、3 吹到最远（游戏里按 0 1 2 3 2 1 来回播，风一阵阵的）"""
    frames = [head()] + [compose(Image.open(DIR / n).convert('RGBA')) for n in (mid1, mid2, blow_name)]
    w, h = frames[0].size
    sheet = Image.new('RGBA', (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (i * w, 0))
    sheet.save(OUT)
    sheet.resize((sheet.width * 4, h * 4), Image.NEAREST).save(DIR / 'menu_hair_x4.png')
    print(OUT, sheet.size, 'box', BOX)


def pack_seq(names: list):
    """帧条（2026-11-27 定：interpolation 一次给了 14 张中间帧，全用上）：第 0 帧原样，往后一张张吹开，最后一帧吹到最远。
    游戏里一阵风 = 0 → 最后 → 0 来回播（menuBackdrop）"""
    frames = [head()] + [compose(Image.open(DIR / n).convert('RGBA')) for n in names]
    w, h = frames[0].size
    sheet = Image.new('RGBA', (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (i * w, 0))
    sheet.save(OUT)
    print(OUT, sheet.size, len(frames), 'frames, box', BOX)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[0] == 'crop':
        crop()
    elif a[0] == 'blow':
        blow(*(int(v) for v in a[1:2]))
    elif a[0] == 'interp':
        interp(a[1], *(int(v) for v in a[2:3]))
    elif a[0] == 'pack':
        pack(a[1], a[2], a[3])
    elif a[0] == 'pack_seq':
        pack_seq(a[1:])
