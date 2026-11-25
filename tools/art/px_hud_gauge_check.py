"""档位热量表自检：按代码的摆法把零件叠到底板上，出三种状态的放大图，再贴到实机截图（640×360）左下角、按游戏里 2 倍看。"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_hud_gauge as G  # noqa: E402

ROOT = G.ROOT
SHOT = ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图'


def compose(base, parts, gear, heat, white=False, lock=None, unlocked=4, steam=None, digit=None):
    """在一张比底板高一圈的画布上叠：底板、热量灯、滚筒、亮格、未解锁盖板、卡扣、蒸汽。"""
    pad_top = 16
    cv = Image.new('RGBA', (G.W, G.H + pad_top), (0, 0, 0, 0))
    ox, oy = 0, pad_top
    cv.alpha_composite(Image.fromarray(base), (ox, oy))
    cv.alpha_composite(Image.fromarray(parts['arc'][heat + (17 if white else 0)]), (ox + G.ARC_XY[0], oy + G.ARC_XY[1]))
    di = parts['digit'][digit if digit is not None else (gear - 1) * 2]
    cv.alpha_composite(Image.fromarray(di), (ox + G.DIGIT_XY[0], oy + G.DIGIT_XY[1]))
    gx, gy = G.GEARS_XY
    cv.alpha_composite(Image.fromarray(parts['gears'][gear]), (ox + gx, oy + gy))
    for i in range(unlocked, 5):
        cv.alpha_composite(Image.fromarray(parts['plugs'][i]), (ox + gx, oy + gy))
    if lock is not None:
        cv.alpha_composite(Image.fromarray(parts['lock'][lock]), (ox + G.LOCK_XY[0], oy + G.LOCK_XY[1]))
    if steam is not None:
        cv.alpha_composite(Image.fromarray(parts['steam'][steam]), (ox + G.STEAM_XY[0], oy + G.STEAM_XY[1]))
    return cv, (ox, oy)


def main():
    base, parts = G.build()
    states = [
        dict(gear=2, heat=5, unlocked=4, label='2 gear, heat 5/16, gear 5 locked'),
        dict(gear=4, heat=12, unlocked=5, steam=2, label='4 gear, heat 12/16, steam'),
        dict(gear=5, heat=16, unlocked=5, white=True, lock=2, steam=4, digit=9, label='overheat: white + lock'),
    ]
    S = 6
    tiles = []
    for st in states:
        label = st.pop('label')
        cv, _ = compose(base, parts, **st)
        bg = Image.new('RGBA', cv.size, (34, 30, 28, 255))
        bg.alpha_composite(cv)
        z = bg.resize((cv.width * S, cv.height * S), Image.NEAREST).convert('RGB')
        ImageDraw.Draw(z).text((4, 4), label, fill=(255, 255, 0))
        tiles.append(z)
    out = Image.new('RGB', (tiles[0].width, sum(t.height + 8 for t in tiles)), (20, 20, 20))
    y = 0
    for t in tiles:
        out.paste(t, (0, y))
        y += t.height + 8
    G.REVIEW.mkdir(parents=True, exist_ok=True)
    out.save(G.REVIEW / '档位热量表_放大.png')
    # 实机截图左下角，离边 6
    for name, st in (('04_120s.png', dict(gear=2, heat=5, unlocked=4)), ('07_topgear_hot.png', dict(gear=5, heat=16, unlocked=5, white=True, lock=2, steam=4, digit=9)),
                     ('11_330s_dense.png', dict(gear=3, heat=11, unlocked=5, steam=1))):
        shot = Image.open(SHOT / name).convert('RGBA').resize((640, 360), Image.NEAREST)
        cv, (ox, oy) = compose(base, parts, **st)
        shot.alpha_composite(cv, (6 - ox, 360 - 6 - G.H - oy))
        shot.resize((1280, 720), Image.NEAREST).convert('RGB').save(G.REVIEW / f'自检_{name}')
        shot.crop((0, 360 - 90, 200, 360)).resize((800, 360), Image.NEAREST).convert('RGB').save(G.REVIEW / f'自检_左下_{name}')
    print('ok')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
