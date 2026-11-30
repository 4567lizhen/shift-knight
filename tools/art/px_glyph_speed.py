"""升级卡小徽章第 6 个 = 攻速（2026-11-30 主线派活；Jacky：「给人物加一个技能升级选项，就是升那个攻速，然后每一级升百分之十五的攻速」，
升级卡 Swift Blade / Attack speed +15%）。接在 ui_card_glyphs 后面（第 5 号帧，从 0 数）。

做法：拿第 0 个徽章（伤害 = 剑）整张给 PixelLab edit-image-pixen，一句话把符号换掉、花边圆章照原样画法——整张一次重画，不是在旧图上贴符号。

    python tools/art/px_glyph_speed.py gen <种子...>     → raw/art/pixellab/production/glyph_speed/pixen_<种子>.png
    python tools/art/px_glyph_speed.py sheet            → 候选和原来 5 个排一行看
    python tools/art/px_glyph_speed.py export <候选>     → 拼成第 6 帧，登记 frames = 6
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
SHEET = ASSETS / 'art' / 'ui' / 'px' / 'ui_card_glyphs.png'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'glyph_speed'
DESC = ('Replace only the cream-white sword symbol in the dark centre with a new bold cream-white symbol meaning "fast attack": two curved '
        'sweeping blade slash arcs, one behind the other, with three short straight speed lines trailing behind them. Keep the round brass '
        'badge frame, its spikes, the dark iron disc and the 1-pixel black outline exactly the same style and colours. Crisp pixel art')


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def frame(i):
    return Image.open(SHEET).convert('RGBA').crop((i * 32, 0, i * 32 + 32, 32))


DESCS = {
    'arcs': DESC,
    # 第一批（arcs）6 张都画成三道斜爪痕，读不出「快」，有两张花边多长了尖刺
    'wing': ('Replace only the cream-white sword symbol in the dark centre with a new bold cream-white symbol: a short straight dagger pointing up '
             'to the right with one small swept-back feathered wing on its hilt, meaning a swift blade. Keep the round brass badge frame, its spikes, '
             'the dark iron disc and the 1-pixel black outline exactly the same style and colours. Crisp pixel art'),
    'flurry': ('Replace only the cream-white sword symbol in the dark centre with a new bold cream-white symbol: three thin curved crescent blade '
               'slashes stacked one after another like a fast flurry of cuts, the first one biggest. Not claw marks. Keep the round brass badge '
               'frame, its spikes, the dark iron disc and the 1-pixel black outline exactly the same style and colours. Crisp pixel art'),
    # 三条升级路线（2026-11-30 Jacky 看了升级卡：「不如直接把背包去掉，然后只展示他们这些升级对应的这个标识」，三条路线「也换成徽章」）
    'gearbox': ('Replace only the cream-white sword symbol in the dark centre with a new bold symbol: two interlocking toothed gears, one bigger and '
                'one smaller, meshing together, in bright gold and amber (#e8a93a) with darker gold shading. No gear stick, no lever. Keep the round brass badge frame, its spikes, the dark iron disc and the 1-pixel black outline exactly the same style and colours. Medieval mad-mechanic style, no modern symbols. Crisp pixel art'),
    'cooler': ('Replace only the cream-white sword symbol in the dark centre with a new bold symbol: a block of four parallel iron cooling fins like '
               'a radiator grille, in cold light blue (#5fb8ff) with darker blue shading and a few pale blue frost glints. Keep the round brass badge frame, its spikes, the dark iron disc and the 1-pixel black outline exactly the same style and colours. Medieval mad-mechanic style, no modern symbols. Crisp pixel art'),
    'blast': ('Replace only the cream-white sword symbol in the dark centre with a new bold symbol: a small iron pressure valve with a short '
              'chimney blowing out a jagged burst of fire, in fiery red (#ff4a1c) and orange with a pale yellow core. Keep the round brass badge frame, its spikes, the dark iron disc and the 1-pixel black outline exactly the same style and colours. Medieval mad-mechanic style, no modern symbols. Crisp pixel art'),
}


def gen(*seeds, kind='arcs'):
    OUT.mkdir(parents=True, exist_ok=True)
    before = P.generations_left()
    for s in seeds:
        body = {'image': b64(frame(0)), 'description': DESCS[kind], 'seed': int(s), 'no_background': True}
        r = P.call('POST', '/edit-image-pixen', body, timeout=300)
        j = P.wait_job(r['background_job_id'], quiet=True) if r.get('background_job_id') else {'status': 'completed', 'last_response': r}
        if j.get('status') != 'completed':
            print(s, '失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:200])
            continue
        res = j.get('last_response') or {}
        img = res.get('image') or (res.get('images') or [None])[0]
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(OUT / (f'pixen_{s}.png' if kind == 'arcs' else f'pixen_{kind}_{s}.png'))
        P.log_usage('/edit-image-pixen', {'seed': int(s)}, {}, '升级卡 攻速徽章')
    print('出了', len(seeds), '张，花了', round(before - P.generations_left(), 2), '次，余额', round(P.generations_left(), 1))


def sheet():
    import px_spire_export as X
    fs = sorted(OUT.glob('pixen_*_*.png'))
    z = 8
    row = [frame(i) for i in range(5)]
    s = Image.new('RGBA', ((32 * z + 10) * max(5, len(fs)), (32 * z + 30) * 2), (70, 66, 72, 255))
    d = ImageDraw.Draw(s)
    for i, f in enumerate(row):
        s.alpha_composite(f.resize((32 * z, 32 * z), Image.NEAREST), (i * (32 * z + 10), 0))
    for i, p in enumerate(fs):
        a = np.asarray(Image.open(p).convert('RGBA')).copy()
        a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
        a[a[..., 3] == 0] = 0
        q = X.qc(a)
        s.alpha_composite(Image.fromarray(a).resize((32 * z, 32 * z), Image.NEAREST), (i * (32 * z + 10), 32 * z + 30))
        d.text((i * (32 * z + 10) + 4, 32 * z * 2 + 34), f'{p.stem} 洞{q["small_holes"]} 散{q["strays"]} 断{q["parts"]}', fill=(255, 255, 255))
    s.convert('RGB').save(OUT / '_sheet.png')
    print('→', (OUT / '_sheet.png').relative_to(ROOT), s.size)


def export(name):
    import px_kit as K
    a = np.asarray(Image.open(OUT / f'{name}.png').convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    sh = Image.open(SHEET).convert('RGBA')
    out = Image.new('RGBA', (32 * 6, 32))
    out.alpha_composite(sh.crop((0, 0, 32 * 5, 32)))
    out.alpha_composite(Image.fromarray(a), (32 * 5, 0))
    out.save(SHEET, optimize=True)
    man = json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))
    e = next(x for x in man['assets'] if x['id'] == 'ui_card_glyphs')
    e = dict(e, frames=6, note=e['note'].rstrip('。') + '。5 = 攻速（Swift Blade：两道刀光弧 + 速度线；2026-11-30 拿第 0 个整张给 PixelLab edit-image-pixen 换符号重画，'
                                                            f'{name}，tools/art/px_glyph_speed.py）。')
    K.set_entries([e])
    print('第 6 帧 ←', name)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    {'gen': lambda: gen(*sys.argv[2:]), 'wing': lambda: gen(*sys.argv[2:], kind='wing'), 'flurry': lambda: gen(*sys.argv[2:], kind='flurry'), 'gearbox': lambda: gen(*sys.argv[2:], kind='gearbox'), 'cooler': lambda: gen(*sys.argv[2:], kind='cooler'), 'blast': lambda: gen(*sys.argv[2:], kind='blast'), 'sheet': sheet, 'export': lambda: export(sys.argv[2])}.get(cmd, lambda: print(__doc__))()
