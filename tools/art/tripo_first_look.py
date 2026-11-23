"""Tripo 骑士的第一张对比图：概念图 A ｜ Tripo 模型的卡通渲染大图；下面是 8 个朝向。

    python tools/art/tripo_first_look.py

输入：raw/art/3d/tripo/static16_big/（1024px，16 个朝向各 1 帧）。
输出：review/美术样张/3D实测/Tripo骑士_第一眼.png
"""
import sys
from pathlib import Path

import numpy as np
from PIL import ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
from knight3d_first_look import INK, OUT, PAPER, ROOT, outlined  # noqa: E402
from make_overview import font  # noqa: E402

BIG = ROOT / 'raw' / 'art' / '3d' / 'tripo' / 'static16_big'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    W, H = 2300, 1560
    sheet = np.zeros((H, W, 3), np.float32)
    sheet[:] = PAPER
    c_rgb, c_a, _ = A.cutout(ROOT / 'raw' / 'art' / 'concept' / 'knight_v3_toon_a.png')
    c_rgb, c_a = A.crop(c_rgb, c_a, A.bbox(c_a), pad=4)
    c_rgb, c_a = A.resize_rgba(c_rgb, c_a, scale=740 / c_a.shape[0])
    A.over(sheet, c_rgb, c_a, 50, 150)
    # 右边两张大图：朝右偏正面、朝右偏背面
    for i, d in enumerate((14, 2)):
        rgb, a = outlined(BIG / f'd{d:02d}_t0.png', 10, 820)
        A.over(sheet, rgb, a, 1030 + i * 640 + (600 - a.shape[1]) // 2, 110)
    x = 30
    for d in range(0, 16, 2):
        rgb, a = outlined(BIG / f'd{d:02d}_t0.png', 5, 400)
        A.over(sheet, rgb, a, x + (280 - a.shape[1]) // 2, 1120 + (410 - a.shape[0]))
        x += 280
    im = A.to_pil(sheet)
    d = ImageDraw.Draw(im)
    d.text((50, 30), '概念图 A（Codex 画的 2D）', font=font(40, True), fill=INK)
    d.text((1030, 30), 'Tripo 生成的 3D 模型 + 卡通渲染和描边', font=font(40, True), fill=INK)
    d.line([(30, 1010), (W - 30, 1010)], fill=INK, width=3)
    d.text((30, 1030), '同一个模型转 8 个朝向（站姿，还没绑骨）', font=font(34, True), fill=INK)
    out = OUT / 'Tripo骑士_第一眼.png'
    im.save(out)
    print(out)


if __name__ == '__main__':
    main()
