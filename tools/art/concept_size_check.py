"""把概念图里的人物抠出来，缩到游戏里的大小摆在地面上，看颜色和细节还剩多少。

    python tools/art/concept_size_check.py knight_v2

只是给人看的检查图（review/美术样张/概念图/<名字>_缩到游戏大小.png），不产出游戏素材。
概念图是平视角度，游戏是俯视 3/4，所以这张只能看「颜色会不会和地面混」「缩小后还认不认得出」，
不能当作最终效果。
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
from make_overview import draw_at, font, ground, scaled, sprite  # noqa: E402
from process_samples import META, ROOT  # noqa: E402

RAW = ROOT / 'raw' / 'art' / 'concept'
REVIEW = ROOT / 'review' / '美术样张' / '概念图'


def cut_figures(path, n=2):
    """按纸色把背景抠掉，返回从左到右最大的 n 个人物 (rgb, alpha)。"""
    rgb = A.load_rgb(path)
    h, w, _ = rgb.shape
    paper = np.median(np.concatenate([rgb[:6].reshape(-1, 3), rgb[-6:].reshape(-1, 3)]), axis=0)
    diff = np.abs(rgb - paper).max(-1)
    near = (diff < 26).astype(np.uint8)
    # 只去掉和画面边缘连通的纸色，人物内部的浅色（衬衣、白发）不会被误抠
    mask = np.zeros((h + 2, w + 2), np.uint8)
    bg = near.copy()
    for seed in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1)]:
        if bg[seed[1], seed[0]] == 1:
            cv2.floodFill(bg, mask, seed, 2)
    removed = bg == 2
    # 被人物围住的纸色（两腿之间、胳膊和身体之间）也要去掉：面积够大的纸色块都算背景；
    # 脚下的接触阴影是比纸色深一点的灰，一并去掉
    shadow = (np.abs(rgb - (paper - 38)).max(-1) < 22) & (rgb.std(-1) < 8)
    cand = ((near == 1) | shadow).astype(np.uint8)
    n_p, lab_p, st_p, _ = cv2.connectedComponentsWithStats(cand, connectivity=4)
    for i in range(1, n_p):
        if st_p[i, cv2.CC_STAT_AREA] > 0.0004 * h * w:
            removed |= lab_p == i
    alpha = (~removed).astype(np.float32)
    alpha = cv2.GaussianBlur(alpha, (0, 0), 0.7)
    n_cc, lab, stats, _ = cv2.connectedComponentsWithStats((alpha > 0.5).astype(np.uint8), connectivity=8)
    big = sorted(range(1, n_cc), key=lambda i: -stats[i, cv2.CC_STAT_AREA])[:n + 1]
    big = sorted(big, key=lambda i: stats[i, cv2.CC_STAT_LEFT])[:n]
    out = []
    for i in big:
        x, y, bw, bh = stats[i, :4]
        a = alpha * (lab == i)
        out.append((rgb[y:y + bh, x:x + bw].copy(), a[y:y + bh, x:x + bw].copy()))
    return out


def main(name):
    figs = cut_figures(RAW / f'{name}.png')
    meta = json.loads(META.read_text(encoding='utf8'))
    W, H = 1280, 420
    cv = ground(W, H, 'mix', seed=13)
    # 左半：实际大小（骑士显示高 96、128 两档），旁边放齿轮鼠和哥布林样张当参照
    x = 70
    for disp_h in (96, 128):
        for rgb, a in figs:
            s = disp_h / a.shape[0]
            r2, a2 = A.resize_rgba(rgb, a, scale=s)
            A.over(cv, r2, a2, x, 250 - a2.shape[0])
            x += a2.shape[1] + 26
        x += 30
    for key in ('enemy_cog_rat', 'enemy_rivet_goblin'):
        rgb, a, m = sprite(key, meta)
        rgb, a = scaled(rgb, a, 0.5)
        draw_at(cv, rgb, a, m, x + a.shape[1] / 2, 250 - 8)
        x += a.shape[1] + 24
    # 右半：同样的 96px 版本放大 3 倍，看细节还剩多少
    bx = 800
    for rgb, a in figs:
        r2, a2 = A.resize_rgba(rgb, a, scale=96 / a.shape[0])
        r3 = cv2.resize(r2, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        a3 = cv2.resize(a2, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        g3 = cv[40:40 + 1, 0:1]  # 占位，下面直接叠
        A.over(cv, r3, a3, bx, 350 - a3.shape[0])
        bx += a3.shape[1] + 30
    im = A.to_pil(cv)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 34], fill=(26, 20, 32))
    d.text((12, 5), f'{name} 缩到游戏里的大小（左：实际像素，高 96 和 128；右：高 96 的放大 3 倍）· 概念图是平视，只看颜色和辨认度',
           font=font(17, True), fill=(255, 210, 63))
    d.text((70, 262), '高 96px', font=font(15), fill=(240, 240, 240))
    REVIEW.mkdir(parents=True, exist_ok=True)
    out = REVIEW / f'{name}_缩到游戏大小.png'
    im.save(out)
    print(out)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'knight_v2')
