"""主菜单背景（2026-11-25，Jacky：「用样图 1」）。

    python tools/art/menu_layers.py bg      # 第一步：整图 menu_bg（640×360 美术像素）+ 标题 menu_logo（透明底）

样图 1 = review/美术样张/主菜单/主菜单样图_1.png（1280×720，每 2×2 一个美术像素）。
只读本地文件，不联网，不花额度。
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_export_showroom as EX  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'review' / '美术样张' / '主菜单' / '主菜单样图_1.png'
OUT = ROOT / 'public' / 'assets' / 'art' / 'menu'
W, H = 640, 360


def native():
    """样图 1 → 640×360 美术像素（检查每 2×2 一致，不一致就报错）。"""
    a = np.asarray(Image.open(SRC).convert('RGB'))
    b = a.reshape(H, 2, W, 2, 3)
    if not (b == b[:, :1, :, :1]).all():
        raise SystemExit('样图 1 不是严格 2×2 像素格')
    return a[::2, ::2].copy()


def logo_mask(a):
    """标题 SHIFT KNIGHT（连齿轮、管子、剑）的像素。标题在左上，底下是冷色的暗烟。
    字身亮或偏暖 → 连起来、填洞 → 往外扩 1 像素带上深色描边；只留和字身连着的大块，塔的烟囱不要。"""
    r, g, b = (a[..., i].astype(int) for i in range(3))
    L = 0.2126 * r + 0.7152 * g + 0.0722 * b
    box = np.zeros((H, W), bool)
    box[4:150, 4:236] = True
    core = box & ((L > 34) | ((r - b) > 22) & (L > 14))
    k3 = np.ones((3, 3), np.uint8)
    core = cv2.morphologyEx(core.astype(np.uint8), cv2.MORPH_CLOSE, k3) > 0
    core = fill_holes(core)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(core.astype(np.uint8), connectivity=8)
    keep = np.zeros_like(core)
    for i in range(1, n):
        x, y, w, h, s = stats[i]
        if s >= 40 and not (x > 192 and y > 100):   # 烟囱在标题右下外面
            keep |= lab == i
    # 描边：扩 1 像素，只收偏暗的像素（描边是黑褐色）
    ring = (cv2.dilate(keep.astype(np.uint8), k3) > 0) & ~keep & (L < 40)
    return keep | ring


def fill_holes(m):
    """从图边灌水，灌不到的背景就是洞。"""
    ff = (~m).astype(np.uint8)
    pad = np.pad(ff, 1, constant_values=1)
    mask = np.zeros((pad.shape[0] + 2, pad.shape[1] + 2), np.uint8)
    cv2.floodFill(pad, mask, (0, 0), 2)
    return m | (pad[1:-1, 1:-1] == 1)


def cmd_bg():
    OUT.mkdir(parents=True, exist_ok=True)
    a = native()
    Image.fromarray(a, 'RGB').save(OUT / 'menu_bg.png')
    m = logo_mask(a)
    ys, xs = np.where(m)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    rgba = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
    rgba[..., :3] = a[y0:y1, x0:x1]
    rgba[..., 3] = m[y0:y1, x0:x1] * 255
    Image.fromarray(rgba, 'RGBA').save(OUT / 'menu_logo.png')
    EX.upsert([
        {'id': 'menu_bg', 'type': 'image', 'path': 'art/menu/menu_bg.png', 'displayHeight': 720,
         'origin': [0, 0], 'pixelArt': True, 'status': 'sample',
         'note': '主菜单背景整图（Jacky 2026-11-25 定「用样图 1」），640×360 美术像素，按 2 倍铺满 1280×720。'
                 '标题 SHIFT KNIGHT 已画在图里（左上）；要单独用标题就用 menu_logo，叠在原位置正好盖住。'
                 '左下 x≈45–260、y≈200–320 美术像素（屏幕 x≈90–520、y≈400–640）是按钮区，暗、没有会动的东西。'
                 '拆层（天、云、黑烟、塔和齿轮、灯、毒液、地面）在做，做完之前用这张。'},
        {'id': 'menu_logo', 'type': 'image', 'path': 'art/menu/menu_logo.png', 'displayHeight': int(2 * (y1 - y0)),
         'origin': [0, 0], 'pixelArt': True, 'status': 'sample',
         'note': f'主菜单标题 SHIFT KNIGHT（连齿轮、管子、剑），从 menu_bg 里抠出来的，透明底，'
                 f'{x1 - x0}×{y1 - y0} 美术像素。原位置：左上角在 menu_bg 的美术像素 ({x0}, {y0})，'
                 f'屏幕像素 ({2 * x0}, {2 * y0})；origin [0,0] 放在这一点就和整图严丝合缝。'},
    ])
    print('menu_bg', a.shape[1], a.shape[0], '| menu_logo', x1 - x0, y1 - y0, '左上', (int(x0), int(y0)))
    return a, m, (x0, y0, x1, y1)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'bg':
        cmd_bg()
    else:
        raise SystemExit(__doc__)
