"""主菜单拆层预演（只给自己和 Jacky 看效果，不进游戏）：云往右飘、烟囱冒烟、窗户冒火、毒液流、窗灯分批闪；黑云和齿轮不动（齿轮第 0 帧）。
python tools/art/menu_preview.py <输出.gif> [帧数=48] [放大=2]
python tools/art/menu_preview.py --still <输出.png> [放大=2]      # 静态合成（各层第 0 帧）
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


def render(t, n, drift=True, flicker=True):
    """t = 第几帧（按 8 fps 算：烟囱烟 6 fps、火 8 fps、毒液 8 fps 都按各自帧数循环）。"""
    W, H = ML.W, ML.H
    c = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    c.alpha_composite(img('menu_sky'))
    for k in sorted(x for x in A if x.startswith('menu_cloud_')):
        x, y = A[k]['pos']
        im = img(k)
        xx = x + (t // 2 if drift else 0)                 # 云：每 2 帧往右 1 格
        if xx >= W:
            xx -= W + im.width
        blit(c, im, xx, y)
    if 'menu_dark' in A:
        blit(c, img('menu_dark'), *A['menu_dark']['pos'])  # 黑云：静止
    blit(c, frame_of('menu_plumes', (t * 6) // 8), *A['menu_plumes']['pos'])
    c.alpha_composite(img('menu_scene'))
    for k in ['menu_gear_big', 'menu_gear_small']:
        blit(c, frame_of(k, 0), *A[k]['pos'])            # 齿轮不转
    if 'menu_front' in A:
        blit(c, img('menu_front'), *A['menu_front']['pos'])
    for j, k in enumerate(['menu_lights_a', 'menu_lights_b', 'menu_lights_c']):
        on = 1.0
        if flicker:
            on = 0.35 + 0.65 * (0.5 + 0.5 * np.cos(2 * np.pi * (t / 24 + j / 3)))
            on = round(on * 4) / 4
        blit(c, alpha_mul(img(k), on), *A[k]['pos'])
    blit(c, frame_of('menu_fire', t), *A['menu_fire']['pos'])
    blit(c, frame_of('menu_acid', t), *A['menu_acid']['pos'])
    c.alpha_composite(Image.open(ML.OUT / 'menu_logo.png').convert('RGBA'), ML.LOGO_XY)
    return c.convert('RGB')


if __name__ == '__main__':
    if sys.argv[1] == '--still':
        s = int(sys.argv[3]) if len(sys.argv) > 3 else 2
        render(0, 1, drift=False, flicker=False).resize((ML.W * s, ML.H * s), Image.NEAREST).save(sys.argv[2])
        print(sys.argv[2])
        raise SystemExit(0)
    out = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 48
    s = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    fr = [render(t, n).resize((ML.W * s, ML.H * s), Image.NEAREST) for t in range(n)]
    fr[0].save(out, save_all=True, append_images=fr[1:], duration=125, loop=0, optimize=False)
    print(out, len(fr), '帧')
