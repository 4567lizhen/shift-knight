"""死亡动画自检：每种怪摆三个瞬间（第 0 帧中招 / 第 3 帧倒下 / 最后一帧尸体），一半左右翻，贴实机截图按 2 倍看。"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SHOT = ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图' / '04_120s.png'
OUT = ROOT / 'review' / '美术样张' / '死亡动画'
IDS0 = ['enemy_cog_rat', 'enemy_goblin_wild', 'enemy_goblin_wild_armed', 'enemy_rivet_goblin', 'enemy_steel_bat',
       'enemy_iron_boar', 'enemy_mortar_beetle']
IDS = [i + '_elite' for i in IDS0] if 'elite' in sys.argv else IDS0


def main():
    m = {a['id']: a for a in json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    shot = Image.open(SHOT).convert('RGBA').resize((640, 360), Image.NEAREST)
    x = 30
    for i, eid in enumerate(IDS):
        e = m[eid + '_death']
        a = np.asarray(Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA'))
        cell = e['frameWidth']
        n = e['frames']
        fr = [a[:, k * cell:(k + 1) * cell] for k in range(n)]
        ox, oy = e['origin']
        for j, k in enumerate((0, 3, n - 1)):
            f = fr[k][:, ::-1] if (i + j) % 2 else fr[k]
            gx = x + j * (cell * 0.75)
            gy = 150 + (i % 2) * 110 + (j % 2) * 8
            shot.alpha_composite(Image.fromarray(f), (int(gx - cell * ox), int(gy - cell * oy)))
        x += int(cell * 1.9 * (0.75 if 'elite' in sys.argv else 1))
        if x > 560:
            x = 30
    name = '自检_游戏大小_精英.png' if 'elite' in sys.argv else '自检_游戏大小.png'
    shot.resize((1280, 720), Image.NEAREST).convert('RGB').save(OUT / name)
    print(OUT / name)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
