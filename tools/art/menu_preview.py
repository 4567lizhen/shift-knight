"""主菜单拆层预演（只给自己和 Jacky 看效果，不进游戏）：云往右飘、黑烟往外推再退回、齿轮转、毒液流、窗灯分批闪。
python tools/art/menu_preview.py <输出.gif> [帧数=60] [放大=2]
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import menu_layers as ML  # noqa: E402

A = {a['id']: a for a in json.loads(ML.EX.MANIFEST.read_text(encoding='utf-8'))['assets'] if a['path'].startswith('art/menu/layers/')}


def img(k):
    return Image.open(ML.ROOT / 'public' / 'assets' / A[k]['path']).convert('RGBA')


def frame_of(k, i):
    a = A[k]
    im = img(k)
    fw = a['frameWidth']
    i %= a['frames']
    return im.crop((i * fw, 0, (i + 1) * fw, a['frameHeight']))


def alpha_mul(im, f):
    a = np.asarray(im).copy()
    a[..., 3] = (a[..., 3].astype(np.float32) * f).astype(np.uint8)
    return Image.fromarray(a, 'RGBA')


def blit(c, im, x, y):
    x, y = int(x), int(y)
    c.alpha_composite(im, (max(x, 0), max(y, 0)), (max(-x, 0), max(-y, 0)))


def render(t, n):
    W, H = ML.W, ML.H
    c = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    c.alpha_composite(img('menu_sky'))
    for k in sorted(x for x in A if x.startswith('menu_cloud_')):
        x, y = A[k]['pos']
        im = img(k)
        xx = (x + t) % (W + im.width) - (0 if x + t < W + im.width else im.width)
        c.alpha_composite(im, (int(xx), y))
    # 黑烟：往右下推（最多 push 格）再退回，退回时淡到 3/4
    ph = np.sin(2 * np.pi * t / n)
    px, py = A['menu_dark'].get('push', [6, 0])
    dx, dy = int(round(px * max(ph, 0))), int(round(py * max(ph, 0)))
    fade = 1.0 if ph >= 0 else 1.0 + 0.25 * ph
    blit(c, alpha_mul(img('menu_dark'), fade), A['menu_dark']['pos'][0] + dx, A['menu_dark']['pos'][1] + dy)
    blit(c, frame_of('menu_plumes', t) if A['menu_plumes']['type'] == 'spritesheet' else img('menu_plumes'), *A['menu_plumes']['pos'])
    c.alpha_composite(img('menu_scene'))
    for k in ['menu_gear_big', 'menu_gear_small']:
        x, y = A[k]['pos']
        c.alpha_composite(frame_of(k, t), (x, y))
    if 'menu_front' in A:
        c.alpha_composite(img('menu_front'), tuple(A['menu_front']['pos']))
    for j, k in enumerate(['menu_lights_a', 'menu_lights_b', 'menu_lights_c']):
        on = 0.35 + 0.65 * (0.5 + 0.5 * np.cos(2 * np.pi * (t / 20 + j / 3)))
        on = round(on * 4) / 4
        c.alpha_composite(alpha_mul(img(k), on), tuple(A[k]['pos']))
    c.alpha_composite(frame_of('menu_acid', t), tuple(A['menu_acid']['pos']))
    c.alpha_composite(Image.open(ML.OUT / 'menu_logo.png').convert('RGBA'), ML.LOGO_XY)
    return c.convert('RGB')


if __name__ == '__main__':
    out = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    s = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    fr = [render(t, n).resize((ML.W * s, ML.H * s), Image.NEAREST) for t in range(n)]
    fr[0].save(out, save_all=True, append_images=fr[1:], duration=125, loop=0, optimize=False)
    print(out, len(fr), '帧')
