"""3 渲 2 的第一张半成品：概念图 A 和 3D 粗模渲染并排，下面是 8 个朝向。

    python tools/art/knight3d_first_look.py

输入：raw/art/3d/hero/（一张大图）、raw/art/3d/dirs8/（8 个朝向）。
输出：review/美术样张/3D实测/3D粗模_第一眼.png
"""
import glob
import sys
from pathlib import Path

import numpy as np
from PIL import ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
from make_overview import font  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
R3 = ROOT / 'raw' / 'art' / '3d'
OUT = ROOT / 'review' / '美术样张' / '3D实测'
PAPER = np.array((214, 208, 200), np.float32)
INK = (26, 20, 32)


def outlined(path, outline_px, height):
    """渲染图 → 补一圈外描边 → 缩到指定高度。outline_px 是缩放后的描边粗细。"""
    rgb, alpha = A.load_rgba(path)
    rgb, alpha = A.crop(rgb, alpha, A.bbox(alpha), pad=2)
    s = height / alpha.shape[0]
    extra = outline_px / s
    p = int(extra) + 6
    rgb, alpha = A.pad(rgb, alpha, p)
    rgb, alpha = A.add_outline(rgb, alpha, extra)
    rgb, alpha = A.crop(rgb, alpha, A.bbox(alpha))
    return A.resize_rgba(rgb, alpha, scale=height / alpha.shape[0])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    W, H = 2200, 1500
    sheet = np.zeros((H, W, 3), np.float32)
    sheet[:] = PAPER
    # 左：概念图 A
    c_rgb, c_a, _ = A.cutout(ROOT / 'raw' / 'art' / 'concept' / 'knight_v3_toon_a.png')
    c_rgb, c_a = A.crop(c_rgb, c_a, A.bbox(c_a), pad=4)
    c_rgb, c_a = A.resize_rgba(c_rgb, c_a, scale=760 / c_a.shape[0])
    A.over(sheet, c_rgb, c_a, 60, 130)
    # 右：3D 粗模大图
    hero = sorted(glob.glob(str(R3 / 'hero' / '*.png')))[0]
    h_rgb, h_a = outlined(hero, 10, 800)
    A.over(sheet, h_rgb, h_a, 1240 + (860 - h_a.shape[1]) // 2, 110)
    # 下：8 个朝向
    x = 40
    for f in sorted(glob.glob(str(R3 / 'dirs8' / '*.png'))):
        rgb, a = outlined(f, 5, 330)
        A.over(sheet, rgb, a, x + (265 - a.shape[1]) // 2, 1110 + (340 - a.shape[0]))
        x += 265
    im = A.to_pil(sheet)
    d = ImageDraw.Draw(im)
    d.text((60, 30), '概念图 A（Codex 画的 2D）', font=font(40, True), fill=INK)
    d.text((1240, 30), '3D 粗模渲染（Blender 脚本搭的，卡通上色 + 描边）', font=font(40, True), fill=INK)
    d.text((40, 1010), '同一个模型转 8 个朝向（跑步姿势的同一帧）。每个朝向都是同一个人，不会走样。', font=font(34, True), fill=INK)
    d.line([(40, 990), (W - 40, 990)], fill=INK, width=3)
    out = OUT / '3D粗模_第一眼.png'
    im.save(out)
    print(out)


if __name__ == '__main__':
    main()
