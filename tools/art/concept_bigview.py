"""把卡通版骑士的原图放大并排摆在纸色底上，只看长相，不放场景、不放小怪。

    python tools/art/concept_bigview.py

输出 review/美术样张/概念图/骑士卡通_大图.png。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
from make_overview import font  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'art' / 'concept'
REVIEW = ROOT / 'review' / '美术样张' / '概念图'
PAPER = (214, 208, 200)
ITEMS = [('A', 'knight_v3_toon_a.png'), ('B', 'knight_v3_toon_b.png')]
H = 1000


def main():
    figs = []
    for tag, name in ITEMS:
        rgb, alpha, _ = A.cutout(RAW / name)
        rgb, alpha = A.crop(rgb, alpha, A.bbox(alpha), pad=4)
        rgb, alpha = A.resize_rgba(rgb, alpha, scale=H / alpha.shape[0])
        figs.append((tag, rgb, alpha))
    gap = 90
    W = sum(a.shape[1] for _, _, a in figs) + gap * (len(figs) + 1)
    sheet = np.zeros((H + 150, W, 3), np.float32)
    sheet[:] = PAPER
    x = gap
    marks = []
    for tag, rgb, alpha in figs:
        A.over(sheet, rgb, alpha, x, 110)
        marks.append((x, tag))
        x += alpha.shape[1] + gap
    im = A.to_pil(sheet)
    d = ImageDraw.Draw(im)
    for mx, tag in marks:
        d.text((mx, 22), tag, font=font(64, True), fill=(26, 20, 32))
    REVIEW.mkdir(parents=True, exist_ok=True)
    out = REVIEW / '骑士卡通_大图.png'
    im.save(out)
    print(out, im.size)


if __name__ == '__main__':
    main()
