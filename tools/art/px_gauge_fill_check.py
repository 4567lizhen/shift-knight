"""档位表「填满」前后对比（2026-11-25 Jacky：「过热挡位条的中间镂空部分需要被填满」）。

    python tools/art/px_gauge_fill_check.py     # 出 review/美术样张/档位热量表A/填满_前后.png

上一行 = 改前（raw/art/gauge_before_fill/ 里的备份），下一行 = 现在；三个状态：1 档合拢的剑、4 档剑张开到一半、5 档全张开的枪。
贴在实机截图左下角（离边 4），按游戏里的大小再 ×3 放大看；另附一张品红底的（透的地方一眼看出来）。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SHOT = ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图' / '04_120s.png'
OUT = ROOT / 'review' / '美术样张' / '档位热量表A'
NEW = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px'
OLD = ROOT / 'raw' / 'art' / 'gauge_before_fill'


def load(d, name):
    return np.asarray(Image.open(d / f'{name}.png').convert('RGBA'))


def frame(a, fw, i):
    return np.ascontiguousarray(a[:, i * fw:(i + 1) * fw])


def compose(d, m, blade_t, gear, cog_t=0, bg=None):
    g = m['hud_px_gauge']
    base = load(d, 'hud_gauge')
    H, W = base.shape[:2]
    cv = Image.new('RGBA', (W + 24, H), (0, 0, 0, 0)) if bg is None else Image.new('RGBA', (W + 24, H), bg)
    cog = load(d, 'hud_gauge_cog')
    cv.alpha_composite(Image.fromarray(frame(cog, m['hud_px_gauge_cog']['frameWidth'], cog_t)), tuple(g['cog']))
    cv.alpha_composite(Image.fromarray(base))
    bl = load(d, 'hud_gauge_blade')
    cv.alpha_composite(Image.fromarray(frame(bl, m['hud_px_gauge_blade']['frameWidth'], blade_t)), tuple(g['blade']))
    gears = load(d, 'hud_gauge_gears')
    cv.alpha_composite(Image.fromarray(frame(gears, m['hud_px_gauge_gears']['frameWidth'], gear)), tuple(g['gears']))
    return cv


def main():
    m = {a['id']: a for a in json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    states = [(0, 1), (4, 4), (7, 5)]                           # (剑变枪第几帧, 亮几颗宝石)
    S = 3
    shot = Image.open(SHOT).convert('RGBA').resize((640, 360), Image.NEAREST)
    rows, rows_m = [], []
    for d in (OLD, NEW):
        tiles, tiles_m = [], []
        for bt, gear in states:
            cv = compose(d, m, bt, gear)
            gnd = shot.crop((0, 360 - 4 - cv.height, cv.width, 356)).copy()
            gnd.alpha_composite(cv)
            tiles.append(gnd.resize((gnd.width * S, gnd.height * S), Image.NEAREST))
            cvm = compose(d, m, bt, gear, bg=(200, 40, 200, 255))
            tiles_m.append(cvm.resize((cvm.width * S, cvm.height * S), Image.NEAREST))
        for src, dst in ((tiles, rows), (tiles_m, rows_m)):
            r = Image.new('RGBA', (sum(t.width + 8 for t in src), src[0].height), (12, 12, 12, 255))
            x = 0
            for t in src:
                r.paste(t, (x, 0))
                x += t.width + 8
            dst.append(r)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rr in (('填满_前后.png', rows), ('填满_前后_品红底.png', rows_m)):
        o = Image.new('RGB', (rr[0].width, sum(r.height + 10 for r in rr)), (12, 12, 12))
        y = 0
        for r in rr:
            o.paste(r.convert('RGB'), (0, y))
            y += r.height + 10
        o.save(OUT / name)
        print(OUT / name)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
