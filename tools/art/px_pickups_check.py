"""掉落物自检：贴到实机截图（1280×720 = 640×360 的 2 倍）的棕色地面上，按游戏里的 2 倍显示；
一半贴「亮处」原色、一半贴「暗处」亮度减半（主光照下面暗处约一半亮），旁边混进击杀碎片 vfx_px_debris。"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SHOT = ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图' / '04_120s.png'
FX = ROOT / 'public' / 'assets' / 'art' / 'fx' / 'px'
OUT = ROOT / 'review' / '美术样张' / '掉落物'


def frames(name, n):
    a = np.asarray(Image.open(FX / name).convert('RGBA'))
    w = a.shape[1] // n
    return [a[:, i * w:(i + 1) * w] for i in range(n)]


def paste(dst, spr, x, y, dim=1.0):
    s = spr.astype(float)
    s[..., :3] *= dim
    im = Image.fromarray(s.clip(0, 255).astype(np.uint8)).resize((spr.shape[1] * 2, spr.shape[0] * 2), Image.NEAREST)
    dst.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))


def main(frame=2):
    shot = Image.open(SHOT).convert('RGBA')
    rng = np.random.default_rng(3)
    small = {k: frames(f'pickup_{k}.png', 4) for k in ('gear', 'nut', 'bolt')}
    core = frames('pickup_core.png', 4)
    deb = frames('debris.png', 10)
    # 找一块 360×220 的地面（截图左下偏中，人工看过是棕色地面）
    x0, y0, W, H = 300, 420, 420, 240
    count = 0
    for i in range(14):
        k = ('gear', 'nut', 'bolt')[i % 3]
        x, y = x0 + 20 + rng.integers(0, W - 40), y0 + 20 + rng.integers(0, H - 40)
        dim = 1.0 if x < x0 + W / 2 else 0.5
        paste(shot, small[k][(frame + i) % 4], x, y, dim)
        count += 1
    for j in range(2):
        paste(shot, core[(frame + j) % 4], x0 + 60 + j * 230, y0 + 120, 1.0 if j == 0 else 0.5)
    for i in range(10):
        x, y = x0 + 20 + rng.integers(0, W - 40), y0 + 20 + rng.integers(0, H - 40)
        paste(shot, deb[i], x, y, 1.0 if x < x0 + W / 2 else 0.5)
    crop = shot.crop((x0, y0, x0 + W, y0 + H))
    d = ImageDraw.Draw(crop)
    d.line([(W / 2, 0), (W / 2, H)], fill=(90, 90, 90, 255))
    crop.convert('RGB').save(OUT / f'自检_地面_游戏大小_f{frame}.png')
    crop.resize((W * 2, H * 2), Image.NEAREST).convert('RGB').save(OUT / f'自检_地面_放大_f{frame}.png')
    print('小零件', count, '颗 + 大零件 2 颗 + 碎片 10 块；左半亮处、右半暗处（亮度减半）')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
