"""骑士 v2 动作：把 tools/knight_v2_anim.py 渲染的帧缩成游戏用的像素帧，拼成和现在骑士一样的横条图。

    python tools/knight_v2_export.py <动作渲染文件夹> <输出文件夹> [--palette <色板 png>] [--save-palette <png>]

后处理和静态检查图一样（tools/knight_v2_sheet.py）：投票缩小 → 内线 → 统一色板 → 清孤点 → 外描边。
- 色板：一个动作里所有朝向、所有帧共用一套；--palette 给了就用那套（所有动作共用同一套，换动作时颜色不跳），
  没给就从这个动作算一套，--save-palette 存下来给别的动作用。
输出：
- knight_px_<动作>_<朝向>.png：68 × 68 一帧、横排，和 public/assets/art/characters/px 里现在的骑士同格式
- frames/<朝向>/<帧号>.png：单帧，给 tools/sprite_qc.py --raw 质检
- 预览_<动作>.gif：8 个朝向并排、放大 3 倍、按游戏帧率动；预览_<动作>.png：全部帧放大 4 倍
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import knight_v2_sheet as K   # noqa: E402

FRAME = 68


def hi_palette_anim(src, dirs, n):
    rng = np.random.default_rng(0)
    px = []
    for d in dirs:
        for i in range(n):
            c = np.asarray(Image.open(src / d / f'{i:02d}_color.png').convert('RGBA'))
            p = c[c[..., 3] >= 128][:, :3]
            px.append(p[rng.choice(len(p), min(len(p), 4000), replace=False)] if len(p) else p)
    strip = Image.fromarray(np.concatenate(px).reshape(1, -1, 3), 'RGB')
    return strip.quantize(colors=K.HI_PALETTE_N, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE)


def palette_from_png(p):
    im = Image.open(p).convert('RGB')
    cols = np.asarray(im).reshape(-1, 3)
    strip = Image.fromarray(cols.reshape(1, -1, 3), 'RGB')
    return strip.quantize(colors=len(cols), method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def save_palette(pal, p):
    cols = np.asarray(pal.getpalette()[:3 * K.PALETTE_N], np.uint8).reshape(1, -1, 3)
    Image.fromarray(cols, 'RGB').save(p)


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    meta = json.loads((src / 'meta.json').read_text(encoding='utf-8'))
    name, n, fps, ss = meta['anim'], meta['frames'], meta['fps'], meta['ss']
    dirs = [d for d in K.DIRS if (src / d).is_dir()]
    pal_hi = hi_palette_anim(src, dirs, n)
    raw = {d: [K.downsample_vote(src / d / f'{i:02d}_color.png', src / d / f'{i:02d}_depth.png', ss, pal_hi) for i in range(n)] for d in dirs}
    lined = {d: [(K.inner_lines(*f), f[2]) for f in raw[d]] for d in dirs}
    pal = palette_from_png(arg('--palette')) if arg('--palette') else K.make_palette([f for d in dirs for f in lined[d]])
    if arg('--save-palette'):
        save_palette(pal, arg('--save-palette'))
    dst.mkdir(parents=True, exist_ok=True)
    out = {}
    for d in dirs:
        frames = [K.finish(K.clean_strays(K.apply_palette(rgb, solid, pal), solid), solid) for rgb, solid in lined[d]]
        out[d] = frames
        strip = Image.new('RGBA', (FRAME * n, FRAME), (0, 0, 0, 0))
        (dst / 'frames' / d).mkdir(parents=True, exist_ok=True)
        for i, f in enumerate(frames):
            strip.alpha_composite(f, (i * FRAME, 0))
            f.save(dst / 'frames' / d / f'{i:02d}.png')
        strip.save(dst / f'knight_px_{name}_{d}.png')

    # 预览：GIF（8 个朝向一排，放大 3 倍，草地色底）+ 全帧 4 倍大图
    z = 3
    gifs = []
    for i in range(n):
        g = Image.new('RGBA', (FRAME * z * len(dirs), FRAME * z), (92, 120, 64, 255))
        for k, d in enumerate(dirs):
            g.alpha_composite(out[d][i].resize((FRAME * z, FRAME * z), Image.NEAREST), (k * FRAME * z, 0))
        gifs.append(g.convert('RGB'))
    gifs[0].save(dst / f'预览_{name}.gif', save_all=True, append_images=gifs[1:], duration=round(1000 / max(1, fps)), loop=0)
    z = 4
    sheet = Image.new('RGBA', (FRAME * z * n, (FRAME * z + 24) * len(dirs)), (34, 34, 38, 255))
    dr = ImageDraw.Draw(sheet)
    fnt = K.font(18)
    for r, d in enumerate(dirs):
        y = r * (FRAME * z + 24)
        dr.text((6, y + 2), f'{K.DIR_CN[d]}', fill=(255, 220, 120), font=fnt)
        for i, f in enumerate(out[d]):
            sheet.alpha_composite(K.tile(f, z, (150, 150, 150, 255)), (i * FRAME * z, y + 24))
    sheet.convert('RGB').save(dst / f'预览_{name}.png')
    print('导出', name, n, '帧 ×', len(dirs), '朝向 →', dst)


if __name__ == '__main__':
    main()
