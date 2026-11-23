"""把卡通版骑士概念图抠出来，按游戏里的大小摆进有小怪的场景，给 Jacky 看「站在场上」的样子。

    python tools/art/concept_in_scene.py

只出给人看的图（review/美术样张/概念图/），不往 public/assets 里放东西：骑士还没定稿。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
import process_samples as P  # noqa: E402
from make_overview import draw_at, font, ground, mock, scaled, sprite  # noqa: E402

ROOT = P.ROOT
RAW = ROOT / 'raw' / 'art' / 'concept'
REVIEW = ROOT / 'review' / '美术样张' / '概念图'
YELLOW = (255, 210, 63)

VARIANTS = [('A', 'knight_v3_toon_a.png', 'A：中等卡通（约 4 头身）'),
            ('B', 'knight_v3_toon_b.png', 'B：更矮壮（约 3 头身，鞋更大）')]


def knight_sprite(raw_path, display_h=96):
    """抠图 → 补描边到显示 4px → 缩到 显示高度×2 → 锚点摆到画布中线。不套色板（新设定的色板还没定）。"""
    rgb, alpha, how = A.cutout(raw_path)
    r, a, info = A.fit_sprite(rgb, alpha, display_h)
    c_rgb, c_a, _, origin = P.anchored_canvas(r, a)
    return c_rgb, c_a, dict(origin=origin), how


def label(im, xy, text, size=20):
    d = ImageDraw.Draw(im)
    x, y = xy
    w = d.textlength(text, font=font(size, True))
    d.rectangle([x - 6, y - 4, x + w + 6, y + size + 8], fill=(26, 20, 32))
    d.text((x, y), text, font=font(size, True), fill=YELLOW)


def main():
    REVIEW.mkdir(parents=True, exist_ok=True)
    meta = json.loads(P.META.read_text(encoding='utf8'))
    sprites, crops = {}, []
    for tag, raw_name, title in VARIANTS:
        spr = knight_sprite(RAW / raw_name)
        sprites[tag] = spr
        scene = mock(meta, custom=spr[:3], slash=False)
        im = A.to_pil(scene)
        label(im, (14, 12), f'骑士卡通版 {title} · 1280×720 实际像素 · 用概念图拼的示意，不是游戏截图')
        im.save(REVIEW / f'骑士卡通_{tag}_场上.png')
        crops.append(scene[400 - 210:400 + 150, 610 - 320:610 + 320])
        A.save_rgba(REVIEW / f'骑士卡通_{tag}_单张.png', spr[0], spr[1])
        print(tag, raw_name, spr[3], f'{spr[1].shape[1]}x{spr[1].shape[0]}', 'origin', spr[2]['origin'])

    # 对比图：上排两张场上局部（实际像素），下排放大 3 倍和小怪站一排
    W = 1300
    top = np.zeros((360, W, 3), np.float32)
    top[:] = (26, 20, 32)
    top[:, :640] = crops[0]
    top[:, 660:1300] = crops[1]
    zoom = ground(W, 330, 'mix', seed=6, scale=1.25)
    x = 50
    for tag in ('A', 'B'):
        rgb, a, m, _ = sprites[tag]
        rgb, a = scaled(rgb, a, 1.25)
        draw_at(zoom, rgb, a, m, x + a.shape[1] / 2, 295)
        x += a.shape[1] + 30
    for key in ('enemy_rivet_goblin', 'enemy_cog_rat'):
        rgb, a, m = sprite(key, meta)
        rgb, a = scaled(rgb, a, 1.25)
        draw_at(zoom, rgb, a, m, x + a.shape[1] / 2, 295)
        x += a.shape[1] + 30
    sheet = np.vstack([top, np.full((10, W, 3), 26, np.float32), zoom])
    im = A.to_pil(sheet)
    label(im, (10, 8), VARIANTS[0][2] + ' · 场上，实际像素')
    label(im, (670, 8), VARIANTS[1][2] + ' · 场上，实际像素')
    label(im, (10, 378), '放大 2.5 倍和小怪站一排：骑士 A、骑士 B、铆钉哥布林、齿轮鼠')
    im.save(REVIEW / '骑士卡通_对比.png')
    print(REVIEW / '骑士卡通_对比.png')


if __name__ == '__main__':
    main()
