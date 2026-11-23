"""把 PixelLab 下载下来的角色拼成样张：朝向图一排、动作的 8 朝向动图和逐帧表。

    python tools/art/pixellab_sheet.py rotations <角色目录> <输出.png> [放大倍数]
    python tools/art/pixellab_sheet.py anim <角色目录> <动作文件夹名> <输出前缀> [放大倍数] [帧率]
    python tools/art/pixellab_sheet.py stats <角色目录>

角色目录是 pixellab.fetch_character 存的那个（里面有 character.json、rotations/、anim/）。
放大一律用最近邻，不糊像素。只读本地文件，不联网、不花次数、不用显卡。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

DIRS8 = ['south', 'south-east', 'east', 'north-east', 'north', 'north-west', 'west', 'south-west']
ZH = {'south': '朝下（正面）', 'south-east': '右下', 'east': '朝右', 'north-east': '右上',
      'north': '朝上（背面）', 'north-west': '左上', 'west': '朝左', 'south-west': '左下'}
BG = (58, 54, 50)          # 深灰褐底，接近游戏地面的明度
BG2 = (176, 150, 112)      # 土色底，看在亮地面上的样子
INK = (235, 230, 220)


def font(size):
    for name in ('msyh.ttc', 'msyhbd.ttc', 'simhei.ttf'):
        p = Path('C:/Windows/Fonts') / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def load(path):
    return Image.open(path).convert('RGBA')


def up(img, z):
    return img.resize((img.width * z, img.height * z), Image.NEAREST)


def bbox_of(img):
    a = np.asarray(img)[..., 3]
    ys, xs = np.where(a > 0)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def rotations_sheet(cdir, out, z=8):
    cdir = Path(cdir)
    imgs = [(d, load(cdir / 'rotations' / f'{d}.png')) for d in DIRS8 if (cdir / 'rotations' / f'{d}.png').exists()]
    w, h = imgs[0][1].size
    pad, label = 16, 34
    W = pad + len(imgs) * (w * z + pad)
    H = pad + label + h * z + pad + label + h * 2 + pad
    sheet = Image.new('RGB', (W, H), BG)
    dr = ImageDraw.Draw(sheet)
    f = font(20)
    for i, (d, im) in enumerate(imgs):
        x = pad + i * (w * z + pad)
        dr.text((x, pad), ZH[d], fill=INK, font=f)
        big = up(im, z)
        sheet.paste(big, (x, pad + label), big)
    y2 = pad + label + h * z + pad
    dr.text((pad, y2), f'游戏里的大小（放大 2 倍显示，画布 {w}×{h}）', fill=INK, font=f)
    # 下排：一半深底一半土色底
    half = W // 2
    dr.rectangle([half, y2 + label - 4, W, H], fill=BG2)
    for i, (d, im) in enumerate(imgs):
        small = up(im, 2)
        x = pad + i * (w * z + pad) + (w * z - w * 2) // 2
        sheet.paste(small, (x, y2 + label), small)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def anim_frames(cdir, folder):
    base = Path(cdir) / 'anim' / folder
    out = {}
    for d in DIRS8:
        fs = sorted((base / d).glob('*.png')) if (base / d).exists() else []
        if fs:
            out[d] = [load(p) for p in fs]
    return out


def anim_sheet(cdir, folder, out_prefix, z=4, fps=10):
    """出两个文件：<前缀>.gif（8 朝向一起播）和 <前缀>_逐帧.png（每个朝向一行，所有帧摊开）。"""
    fr = anim_frames(cdir, folder)
    if not fr:
        raise SystemExit(f'{folder} 里没有帧')
    dirs = [d for d in DIRS8 if d in fr]
    # 文字动作每个朝向的画布可能不一样大（88 或 92），统一垫到最大的那个，居中
    w = max(f.width for v in fr.values() for f in v)
    h = max(f.height for v in fr.values() for f in v)

    def fit(im):
        if im.size == (w, h):
            return im
        c = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        c.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
        return c
    fr = {d: [fit(f) for f in v] for d, v in fr.items()}
    n = max(len(v) for v in fr.values())
    pad, label = 12, 30
    f = font(18)
    # 动图：4 列
    cols = 4
    rows = (len(dirs) + cols - 1) // cols
    W = pad + cols * (w * z + pad)
    H = pad + rows * (label + h * z + pad)
    frames = []
    for t in range(n):
        im = Image.new('RGB', (W, H), BG)
        dr = ImageDraw.Draw(im)
        for i, d in enumerate(dirs):
            x = pad + (i % cols) * (w * z + pad)
            y = pad + (i // cols) * (label + h * z + pad)
            dr.text((x, y), ZH[d], fill=INK, font=f)
            big = up(fr[d][t % len(fr[d])], z)
            im.paste(big, (x, y + label), big)
        frames.append(im)
    out_prefix = Path(out_prefix)
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    gif = out_prefix.with_suffix('.gif')
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=int(1000 / fps), loop=0, disposal=2)
    # 逐帧表
    z2 = max(2, z - 1)
    lw = 150
    W2 = pad + lw + n * (w * z2 + 4) + pad
    H2 = pad + len(dirs) * (h * z2 + 6) + pad
    sheet = Image.new('RGB', (W2, H2), BG)
    dr = ImageDraw.Draw(sheet)
    for r, d in enumerate(dirs):
        y = pad + r * (h * z2 + 6)
        dr.text((pad, y + h * z2 // 2 - 10), ZH[d], fill=INK, font=f)
        for t, im in enumerate(fr[d]):
            big = up(im, z2)
            sheet.paste(big, (pad + lw + t * (w * z2 + 4), y), big)
    png = out_prefix.parent / (out_prefix.name + '_逐帧.png')
    sheet.save(png)
    return gif, png


def stats(cdir):
    """量几样：每张朝向图里人占多高多宽、用了多少种颜色、有没有半透明像素。"""
    cdir = Path(cdir)
    rows = []
    for d in DIRS8:
        p = cdir / 'rotations' / f'{d}.png'
        if not p.exists():
            continue
        im = load(p)
        a = np.asarray(im)
        bb = bbox_of(im)
        solid = a[a[..., 3] > 0]
        colors = len({tuple(c) for c in solid[:, :3]})
        semi = int(((a[..., 3] > 0) & (a[..., 3] < 255)).sum())
        rows.append((d, im.size, (bb[2] - bb[0], bb[3] - bb[1]) if bb else None, colors, semi))
    return rows


def _hist(img, bits=3):
    a = np.asarray(img)
    px = a[a[..., 3] > 0][:, :3].astype(np.int32) >> (8 - bits)
    idx = (px[:, 0] << (2 * bits)) | (px[:, 1] << bits) | px[:, 2]
    h = np.bincount(idx, minlength=1 << (3 * bits)).astype(np.float64)
    return h / max(1.0, h.sum())


def _stray(img):
    """不和身体连在一起的零散像素有多少个（8 邻接，最大那块算身体）。"""
    import cv2
    mask = (np.asarray(img)[..., 3] > 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n <= 2:
        return 0
    areas = st[1:, cv2.CC_STAT_AREA]
    return int(areas.sum() - areas.max())


def drift(cdir, folder):
    """量动作帧和朝向图差多少。每个朝向一行：
    颜色相似度（和朝向图的颜色分布重合多少，1 = 一样）、面积比（人的像素数 ÷ 朝向图的）、每帧零散像素数。"""
    cdir = Path(cdir)
    fr = anim_frames(cdir, folder)
    rows = []
    for d in DIRS8:
        if d not in fr:
            continue
        rot = load(cdir / 'rotations' / f'{d}.png')
        h0 = _hist(rot)
        a0 = float((np.asarray(rot)[..., 3] > 0).sum())
        sims = [float(np.minimum(h0, _hist(f)).sum()) for f in fr[d]]
        areas = [float((np.asarray(f)[..., 3] > 0).sum()) / a0 for f in fr[d]]
        strays = [_stray(f) for f in fr[d]]
        rows.append((d, len(fr[d]), fr[d][0].size, float(np.mean(sims)), float(np.mean(areas)),
                     float(np.mean(strays)), int(max(strays))))
    return rows


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) > 3 and sys.argv[1] == 'drift':
        rows = drift(sys.argv[2], sys.argv[3])
        for d, n, size, sim, area, st, stmax in rows:
            print(f'{d:11s} {n} 帧 画布 {size}  颜色相似 {sim:.2f}  面积比 {area:.2f}  零散像素 平均 {st:.1f} 最多 {stmax}')
        print(f'{"平均":11s} 颜色相似 {np.mean([r[3] for r in rows]):.2f}  面积比 {np.mean([r[4] for r in rows]):.2f}  '
              f'零散像素 {np.mean([r[5] for r in rows]):.1f}')
        raise SystemExit(0)
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'rotations':
        z = int(sys.argv[4]) if len(sys.argv) > 4 else 8
        print(rotations_sheet(sys.argv[2], sys.argv[3], z))
    elif cmd == 'anim':
        z = int(sys.argv[5]) if len(sys.argv) > 5 else 4
        fps = int(sys.argv[6]) if len(sys.argv) > 6 else 10
        print(*anim_sheet(sys.argv[2], sys.argv[3], sys.argv[4], z, fps))
    elif cmd == 'stats':
        for d, size, wh, colors, semi in stats(sys.argv[2]):
            print(f'{d:11s} 画布 {size}  人占 {wh}  颜色 {colors}  半透明像素 {semi}')
        info = json.loads((Path(sys.argv[2]) / 'character.json').read_text(encoding='utf-8'))
        print('动作：', [(a['folder'], a['directions']) for a in info.get('animations', [])])
    else:
        raise SystemExit(__doc__)
