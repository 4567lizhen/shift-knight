"""档位表 A 剑格自检：按 manifest 的位置把各层叠起来，拼四个状态（1 档凉 / 3 档中热 / 5 档快过热 / 过热锁死），
出放大图，再贴到 640×360 实机截图左下角（离边 4）按 2 倍看。火由代码画，这里只在火口画一个示意的小火苗（不交付）。"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_gauge_a as GA  # noqa: E402

SHOTS = GA.ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图'


def sheet_frames(name):
    a = np.asarray(Image.open(GA.OUT / f'{name}.png').convert('RGBA'))
    return a


def frames(name, fw):
    a = sheet_frames(name)
    return [a[:, i * fw:(i + 1) * fw] for i in range(a.shape[1] // fw)]


def fake_fire(h):
    """自检用的示意火：底宽 9、高 h 的一簇（白芯黄身橙边），不交付。"""
    f = np.zeros((h, 13, 4), np.uint8)
    for y in range(h):
        k = y / max(1, h - 1)                                     # 0 = 顶，1 = 底
        w = int(1 + 5 * k)
        for x in range(6 - w, 7 + w):
            d = abs(x - 6) / max(1, w)
            c = GA.WHITE if (d < 0.35 and k > 0.5) else (GA.AMBER if d < 0.7 else GA.ORANGE)
            if k < 0.25 and (x + y) % 2:
                continue
            f[y, x] = c
    return f


def compose(pos, L, gear, heat, unlocked=4, white=False, glow=False, steam=None, lock=None, digit=None, cog=0, fire=0):
    base = L['base']
    pad = 30
    H, W = base.shape[:2]
    cv = Image.new('RGBA', (W + 2 * pad, H + 2 * pad), (0, 0, 0, 0))

    def put(img, xy):
        cv.alpha_composite(Image.fromarray(img), (pad + int(xy[0]), pad + int(xy[1])))
    put(L['cog'][cog], pos['cog'])
    if fire:
        ff = fake_fire(fire)
        put(ff, (pos['vent'][0] - 6, pos['vent'][1] - fire + 2))
    put(base, (0, 0))
    put(L['arc'][heat + (17 if white else 0)], pos['arc'])
    put(L['digit'][digit if digit is not None else (gear - 1) * 2], pos['digit'])
    put(L['gears'][gear], pos['gears'])
    for i in range(unlocked, 5):
        put(L['plugs'][i], pos['gears'])
    if glow:
        put(L['glow'][0], pos['glow'])
    if steam is not None:
        put(L['steam'][steam], pos['steam'])
    if lock is not None:
        put(L['lock'][lock], pos['lock'])
    return cv, pad


def main():
    base, parts, pos = GA.build(manifest='--manifest' in sys.argv)
    L = dict(parts, base=base)
    states = [
        ('gear 1 cold', dict(gear=1, heat=2, unlocked=4, cog=0)),
        ('gear 3 warm', dict(gear=3, heat=9, unlocked=4, cog=5, fire=8)),
        ('gear 5 near overheat', dict(gear=5, heat=15, unlocked=5, glow=True, steam=2, cog=11, fire=18)),
        ('overheat lock', dict(gear=5, heat=16, unlocked=5, white=True, glow=True, steam=4, lock=2, digit=9, cog=11, fire=22)),
    ]
    GA.REVIEW.mkdir(parents=True, exist_ok=True)
    S = 4
    tiles = []
    for label, st in states:
        cv, pad = compose(pos, L, **st)
        bg = Image.new('RGBA', cv.size, (34, 28, 26, 255))
        bg.alpha_composite(cv)
        z = bg.resize((cv.width * S, cv.height * S), Image.NEAREST).convert('RGB')
        ImageDraw.Draw(z).text((4, 4), label, fill=(255, 220, 120))
        tiles.append(z)
    out = Image.new('RGB', (tiles[0].width * 2 + 8, tiles[0].height * 2 + 8), (12, 12, 12))
    for i, t in enumerate(tiles):
        out.paste(t, ((i % 2) * (t.width + 8), (i // 2) * (t.height + 8)))
    out.save(GA.REVIEW / '剑格_四个状态_4倍.png')
    # 游戏大小：贴实机截图左下角（离边 4），2 倍
    shots = ['04_120s.png', '11_330s_dense.png', '07_topgear_hot.png', '07_topgear_hot.png']
    crops = []
    for (label, st), sh in zip(states, shots):
        shot = Image.open(SHOTS / sh).convert('RGBA').resize((640, 360), Image.NEAREST)
        cv, pad = compose(pos, L, **st)
        shot.alpha_composite(cv, (4 - pad, 360 - 4 - base.shape[0] - pad))
        if label == 'gear 3 warm':
            shot.resize((1280, 720), Image.NEAREST).convert('RGB').save(GA.REVIEW / '剑格_全屏_3档.png')
        crops.append(shot.crop((0, 360 - 120, 220, 360)).resize((440, 240), Image.NEAREST).convert('RGB'))
    out2 = Image.new('RGB', (440 * 2 + 8, 240 * 2 + 8), (12, 12, 12))
    for i, c in enumerate(crops):
        out2.paste(c, ((i % 2) * 448, (i // 2) * 248))
    out2.save(GA.REVIEW / '剑格_游戏大小.png')
    # 齿轮 24 帧放大条
    cg = parts['cog']
    strip = np.concatenate(cg[:12], axis=1)
    bg = Image.new('RGBA', (strip.shape[1], strip.shape[0]), (34, 28, 26, 255))
    bg.alpha_composite(Image.fromarray(strip))
    bg.resize((strip.shape[1] * 6, strip.shape[0] * 6), Image.NEAREST).convert('RGB').save(GA.REVIEW / '齿轮_前12帧_6倍.png')
    print('ok', base.shape, pos)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
