"""菜单鼠标指针：用 PixelLab 出（2026-11-26 Jacky：「用 pixel lab 吧，你以后再也不许自己画了」）。

    python tools/px_cursor.py gen <轮次名> [宽 高]      # 一次 /generate-image-v2，出一大批候选（≤32 像素一次 64 张）
    python tools/px_cursor.py sheet <轮次名>            # 候选拼成一张放大的总览图（编号在左上角）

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
DESC = ('a mouse cursor pointer icon for a steampunk game menu, an arrow pointer whose sharp tip points to the top-left corner. '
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


def sheet(name, z=6):
    src = DIR / 'pixellab' / name
    files = sorted(src.glob('[0-9][0-9].png'))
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
