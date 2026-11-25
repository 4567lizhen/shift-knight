"""物件接地自检：按游戏打光的样子把物件贴进实机截图（每处受光系数 = 截图地面颜色 ÷ 地面贴图原图颜色，按通道），
亮处、暗处各一组，调整前 / 后并排，按游戏大小（2 倍）看。"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图'
NAMES = ['crate', 'barrel', 'gearbox', 'boiler']
OUT = ROOT / 'review' / '美术样张' / '物件接地'


def floor_rgb():
    a = np.asarray(Image.open(ROOT / 'public' / 'assets' / 'art' / 'tiles' / 'px' / 'dungeon_floor.png').convert('RGBA')).astype(float)
    m = a[..., 3] > 0
    return np.median(a[m][:, :3], 0)


def scene(shot_name, spots, version):
    shot = Image.open(SHOTS / shot_name).convert('RGBA').resize((640, 360), Image.NEAREST)
    s = np.asarray(shot).astype(float)
    fr = floor_rgb()
    for n, (x, y) in zip(NAMES, spots):
        p = ROOT / ('raw/art/props_orig' if version == 'before' else 'public/assets/art/props/px') / f'{n}.png'
        a = np.asarray(Image.open(p).convert('RGBA')).astype(float)
        h, w = a.shape[:2]
        patch = s[max(0, y - 18):y + 4, max(0, x - 18):x + 18, :3].reshape(-1, 3)
        k = np.median(patch, 0) / fr                                   # 这一处的受光（按通道）
        a[..., :3] = (a[..., :3] * k).clip(0, 255)
        im = Image.fromarray(a.astype(np.uint8))
        shot.alpha_composite(im, (x - w // 2, y - h))                  # 锚点：底边中点
    return shot


def main():
    lit = [(262, 178), (300, 196), (352, 182), (392, 196)]          # 骑士光圈边上（开局截图中间最亮）
    dark = [(430, 312), (470, 308), (512, 314), (552, 310)]
    out = []
    for ver in ('before', 'after'):
        shot = Image.open(SHOTS / '04_120s.png').convert('RGBA').resize((640, 360), Image.NEAREST)
        a = scene('01_start_4s.png', lit, ver)
        b = scene('01_start_4s.png', dark, ver)
        c = a.crop((230, 130, 410, 200))
        d = b.crop((400, 262, 580, 332))
        pair = Image.new('RGBA', (360, 70))
        pair.paste(c, (0, 0))
        pair.paste(d, (180, 0))
        out.append(pair.resize((720 * 2, 140 * 2), Image.NEAREST).convert('RGB'))
    img = Image.new('RGB', (out[0].width, out[0].height * 2 + 30), (12, 12, 12))
    dr = ImageDraw.Draw(img)
    img.paste(out[0], (0, 15))
    img.paste(out[1], (0, 30 + out[0].height))
    dr.text((4, 2), 'before (left: lit floor, right: dark floor)', fill=(255, 220, 120))
    dr.text((4, 17 + out[0].height), 'after', fill=(255, 220, 120))
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / '自检_实机_前后.png')
    print(OUT / '自检_实机_前后.png')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
