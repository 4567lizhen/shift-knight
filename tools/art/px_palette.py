"""像素版色板：读 px_palette.json，把图锁到色板上（Lab 最近色），出色板样张。

    python tools/art/px_palette.py swatch <输出.png>
    python tools/art/px_palette.py check <图.png> [base|enemy|prop]   # 报告有多少颜色不在色板里

只读本地文件，不联网。
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / 'px_palette.json').read_text(encoding='utf-8'))


def hexes(kind='base'):
    """kind: base（骑士、道具、地面）| enemy（base + 敌人专用）| prop（base + 灯光道具）| energy（只给能量球：墨 + 青）
    | acid（只给地上的腐蚀液：墨 + 绿）"""
    out = [c for ramp in SPEC['base'].values() for c in ramp]
    if kind == 'enemy':
        out += [c for ramp in SPEC['enemy'].values() for c in ramp]
    if kind == 'prop':
        out += [c for ramp in SPEC['prop_glow'].values() for c in ramp]
    if kind == 'energy':
        out = SPEC['base']['ink'][:1] + [c for ramp in SPEC['energy'].values() for c in ramp]
    if kind == 'acid':  # 地上的腐蚀液：墨 + 一条从深到亮的绿（含毒绿）
        out = SPEC['base']['ink'][:1] + [c for ramp in SPEC['acid'].values() for c in ramp]
    if kind == 'scene':  # 带绿光的场景件（下水道口）：base + 敌人色 + 腐蚀液绿
        out += [c for ramp in SPEC['enemy'].values() for c in ramp] + [c for ramp in SPEC['acid'].values() for c in ramp]
    return list(dict.fromkeys(out))  # 去重（毒绿在 enemy 和 acid 里各有一份，网站不收重复色）


def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def target_palette(kind='base', max_colors=None):
    p = {'colors': hexes(kind), 'name': SPEC['name']}
    if max_colors:
        p['max_colors'] = max_colors
    return p


def _lab(arr):
    a = (np.asarray(arr, np.float32).reshape(-1, 1, 3) / 255.0).astype(np.float32)
    return cv2.cvtColor(a, cv2.COLOR_RGB2LAB).reshape(-1, 3)


def snap(img, kind='base'):
    """把不透明像素换成色板里 Lab 最近的颜色；透明度一刀切（>=128 不透明）。返回新图。"""
    img = img.convert('RGBA')
    a = np.asarray(img).copy()
    pal = np.array([rgb(h) for h in hexes(kind)], np.uint8)
    pl = _lab(pal)
    solid = a[..., 3] >= 128
    px = a[solid][:, :3]
    if len(px):
        uniq, inv = np.unique(px.reshape(-1, 3), axis=0, return_inverse=True)
        d = ((_lab(uniq)[:, None, :] - pl[None, :, :]) ** 2).sum(-1)
        a[solid, :3] = pal[d.argmin(1)][inv.reshape(-1)]
    a[..., 3] = np.where(solid, 255, 0)
    a[~solid, :3] = 0
    return Image.fromarray(a, 'RGBA')


def off_palette(img, kind='base'):
    a = np.asarray(img.convert('RGBA'))
    pal = {rgb(h) for h in hexes(kind)}
    cols = {tuple(c) for c in a[a[..., 3] > 0][:, :3]}
    return len(cols), len(cols - pal)


def swatch(out):
    groups = [(g, n, ramp) for g in ('base', 'enemy', 'prop_glow', 'energy', 'acid') for n, ramp in SPEC[g].items()]
    cell, pad = 36, 8
    W = 170 + max(len(r) for _, _, r in groups) * cell + pad
    H = pad + len(groups) * (cell + 4) + pad
    im = Image.new('RGB', (W, H), (40, 36, 34))
    d = ImageDraw.Draw(im)
    for i, (g, n, ramp) in enumerate(groups):
        y = pad + i * (cell + 4)
        d.text((pad, y + 12), f'{g}/{n}', fill=(230, 225, 215))
        for j, h in enumerate(ramp):
            d.rectangle([170 + j * cell, y, 170 + j * cell + cell - 2, y + cell - 2], fill=rgb(h))
    im.save(out)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1] == 'swatch':
        print(swatch(sys.argv[2]), len(hexes('base')), '+', len(hexes('enemy')) - len(hexes('base')), '+',
              len(hexes('prop')) - len(hexes('base')), '色')
    elif sys.argv[1] == 'check':
        n, off = off_palette(Image.open(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else 'base')
        print(f'{n} 种颜色，{off} 种不在色板里')
