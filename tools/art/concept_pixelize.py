"""概念图压到游戏的像素格：640×360 美术像素、有限颜色，再整数倍放大。出来的图里每样东西像素一样大（完美像素）。

    python tools/art/concept_pixelize.py <原图.png> <输出.png> [颜色数=48] [放大倍数=2]

Codex 出的概念图里，有的东西像素粗、有的细（齿轮、锁链、水渍常常是细的）。这一步把整张图按游戏的分辨率重采样，
所以看到的就是「真放进游戏、全是 2 倍像素」时的样子。只读本地文件，不联网。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_palette as PAL  # noqa: E402

# 玩法信号色（不在色板里，留给代码画的）：热量橙红白、敌人攻击洋红
SIGNAL = ['#ffb238', '#ff4a1c', '#ffffff', '#ff3daa']

W, H = 640, 360


def pixelize(src, colors=48, scale=2):
    im = Image.open(src).convert('RGB')
    # 裁成 16:9（居中），再按面积平均缩到 640×360
    w, h = im.size
    if w * 9 > h * 16:
        nw = h * 16 // 9
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = w * 9 // 16
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    small = im.resize((W, H), Image.BOX)
    # 颜色 = 图里自动挑的 colors 种 + 全套色板（含毒绿、青、腐蚀液绿）+ 信号色；逐像素取 Lab 最近的。
    # 只用自动挑的颜色会把小块的亮色（青球、毒绿、洋红）吃掉。
    auto = small.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = np.array(auto.getpalette()[:colors * 3], np.uint8).reshape(-1, 3)
    fixed = [PAL.rgb(h) for g in ('base', 'enemy', 'prop_glow', 'energy', 'acid') for r in PAL.SPEC[g].values() for h in r]
    fixed += [PAL.rgb(h) for h in SIGNAL]
    pal = np.unique(np.vstack([pal, np.array(fixed, np.uint8)]), axis=0)
    a = np.asarray(small)
    uniq, inv = np.unique(a.reshape(-1, 3), axis=0, return_inverse=True)
    d = ((PAL._lab(uniq)[:, None, :] - PAL._lab(pal)[None, :, :]) ** 2).sum(-1)
    q = Image.fromarray(pal[d.argmin(1)][inv.reshape(-1)].reshape(H, W, 3), 'RGB')
    return q, q.resize((W * scale, H * scale), Image.NEAREST)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    colors = int(sys.argv[3]) if len(sys.argv) > 3 else 48
    scale = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    small, big = pixelize(sys.argv[1], colors, scale)
    big.save(sys.argv[2])
    print(sys.argv[2], big.size, len(small.getcolors(4096)), '色')
