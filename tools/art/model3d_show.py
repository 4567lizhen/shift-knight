"""把 toon_from_model.py 渲出来的帧（任意模型，16 朝向 × 8 帧）做后处理并出给人看的图和动图。

    python tools/art/model3d_show.py <帧目录> <输出名前缀> "<标题>" [显示高度]

例：python tools/art/model3d_show.py raw/art/3d/ref_farmer/frames Tripo流程示范_农夫 "…" 96
输出到 review/美术样张/3D实测/<前缀>_十六朝向.png、<前缀>_跑圈.gif、<前缀>_跑圈_静帧.png。
后处理和骑士粗模用的是同一套：补外描边到显示 4px、统一缩放、脚下锚点对齐。
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
import knight3d_post as K  # noqa: E402
from make_overview import ground  # noqa: E402


def scale_for(frames_dir, display_h, frames):
    hs = []
    for t in range(frames):
        _, a = A.load_rgba(frames_dir / f'd00_t{t}.png')
        b = A.bbox(a, 0.5)
        hs.append(b[3] - b[1])
    target = display_h * A.SRC_SCALE
    want = A.OUTLINE_DISPLAY_PX * A.SRC_SCALE
    s = target / max(hs)
    for _ in range(3):
        s = target / (max(hs) + 2 * want / s)
    return s


def main(frames_dir, prefix, title, display_h=96, dirs=16, frames=None, have_outline=2.0):
    frames_dir = Path(frames_dir)
    if frames is None:                       # 每个朝向有几帧：数一下文件（静态模型只有 1 帧）
        frames = len(list(frames_dir.glob('d00_t*.png')))
    pick = min(2, frames - 1)
    K.REVIEW.mkdir(parents=True, exist_ok=True)
    s = scale_for(frames_dir, display_h, frames)
    C = K.CELL
    sheet_rgb = np.zeros((C * dirs, C * frames, 3), np.float32)
    sheet_a = np.zeros((C * dirs, C * frames), np.float32)
    for d in range(dirs):
        for t in range(frames):
            rgb, a = K.cook(frames_dir / f'd{d:02d}_t{t}.png', s, have_outline=have_outline)
            sheet_rgb[d * C:(d + 1) * C, t * C:(t + 1) * C] = rgb
            sheet_a[d * C:(d + 1) * C, t * C:(t + 1) * C] = a
    sheet = (sheet_rgb, sheet_a)
    A.save_rgba(frames_dir.parent / f'{prefix}_sheet.png', sheet_rgb, sheet_a)

    # 16 个朝向：上排实际大小，下面两排放大 2 倍
    cv = ground(1500, 640, 'mix', seed=41)
    for d in range(dirs):
        K.put(cv, K.cell(sheet, d, pick), 60 + d * 92, 150, 1.0)
        K.put(cv, K.cell(sheet, d, pick), 110 + (d % 8) * 182, 400 + (d // 8) * 215, 2.0)
    im = A.to_pil(cv)
    K.text_bar(im, f'{title} · 16 个朝向 · 上排是游戏里的实际大小，下面两排放大 2 倍')
    im.save(K.REVIEW / f'{prefix}_十六朝向.png')

    if frames < 2:                           # 静态模型没有动画，不出跑圈动图
        print('ok', prefix, 'static, scale', round(s, 4))
        return
    # 跑圈动图
    Z, VW, VH, N = 2, 420, 300, 64
    bg = ground(VW * Z, VH * Z, 'mix', seed=42, scale=0.5 * Z)
    out = []
    for k in range(N):
        th = 360.0 * k / N
        d = int(round(th / (360.0 / dirs))) % dirs
        r = math.radians(th)
        x = VW / 2 + 105 * math.sin(r)
        y = VH / 2 + 62 + 0.5 * 105 * math.cos(r)
        cv = bg.copy()
        K.put(cv, K.cell(sheet, d, k % frames), x * Z, y * Z, 1.0 * Z)
        im = A.to_pil(cv)
        K.text_bar(im, f'{title} · 跑一圈（放大 2 倍）', 18)
        out.append(im)
    K.save_gif(out, K.REVIEW / f'{prefix}_跑圈.gif', 16)
    out[8].save(K.REVIEW / f'{prefix}_跑圈_静帧.png')
    print('ok', prefix, 'scale', round(s, 4))


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], a[1], a[2], int(a[3]) if len(a) > 3 else 96)
