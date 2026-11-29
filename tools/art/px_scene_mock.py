"""地牢「目标画面」前后对比（拼图，不是游戏截图）：同一屏，上 = 现在，下 = 小摆件 + 固定的小灯 + 月光斑 + 调色都上了以后。

    python tools/art/px_scene_mock.py [第几盏灯当画面中心=自动]     # → review/美术样张/场景套件/地牢_目标画面_前后.png
    python tools/art/px_scene_mock.py lut                           # 只出调色表 public/assets/art/dungeon/lut.png 并登记
    python tools/art/px_scene_mock.py moon                          # 只出月光斑 public/assets/art/dungeon/moonpatch.png 并登记

光照照 src/data/pixel.ts 的 LIGHTING 近似（地面吃 ambient × ground.ambient、灯只吃四成；站着的东西吃 ambient；灯色往白拉一半 + 一层淡光晕），
没有雾、没有会动的影子、没有像素台阶光，所以只能看个大概：实机要等主线把灯和调色接进去。
调色（GRADE）：暗处往青蓝推、亮处往琥珀推、对比和饱和各加一点；场景吃满，骑士、怪、掉落物只吃 CHAR_TAKE（星之海是 25–78%）。
只读本地文件，不联网，不花生成次数。
"""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_kit as K  # noqa: E402

ROOT = K.ROOT
ASSETS = K.ASSETS
TILES = ASSETS / 'art' / 'tiles' / 'px'
SCENE = ROOT / 'raw' / 'art' / 'scene'
OUT = ROOT / 'review' / '美术样张' / '场景套件'
W, H, C = 640, 360, 1440

AMB = np.array([0x8c, 0x8e, 0xa0]) / 255
GROUND = np.array([0x70, 0x73, 0x7a]) / 255
PALE, GLOW, GROUND_LIGHT = 0.5, 0.13, 0.4

# 调色：暗处 / 亮处各乘一个颜色，中间按亮度过渡；con = 对比（绕 pivot 拉开），sat = 饱和
GRADE = dict(shadow=(0.84, 0.98, 1.16), light=(1.10, 1.00, 0.86), pivot=0.22, con=1.12, sat=1.14)
# 各关一份（2026-11-29 Jacky：「每一关统一调色要做」）。knee = 亮度到多少算「亮处」（白天的村庄整体亮，要调高）。
# 地牢这份 Jacky 11-29 点头了（「可以，照这个接」）；锻造室、村庄照同一个思路出的，他看过三关对照图后也点头了（「都可以接」）
GRADES = {
    'dungeon': dict(GRADE, knee=0.55, name='地牢', mood='暗处偏青蓝、亮处偏琥珀'),
    'forge': dict(shadow=(0.90, 0.97, 1.10), light=(1.14, 1.00, 0.80), pivot=0.22, con=1.14, sat=1.16, knee=0.5, name='锻造室', mood='冷钢更冷、火光更橙'),
    'village': dict(shadow=(0.90, 0.95, 1.12), light=(1.02, 1.01, 0.97), pivot=0.5, con=1.06, sat=1.0, knee=0.8, name='村庄', mood='影子偏蓝紫、太阳地偏暖，只动一点点'),
}
LUT_PATH = {'dungeon': 'art/dungeon/lut.png', 'forge': 'art/forge/lut.png', 'village': 'art/village/lut.png'}
CHAR_TAKE = 0.35
MOON = '#9AB8E0'


def hexrgb(h):
    if isinstance(h, str):
        h = int(h.lstrip('#'), 16)
    return np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255]) / 255


def grade(img, k=1.0, G=GRADE):
    """img: float RGB 0..1。返回调过色的（k = 吃几成）。"""
    lum = img @ np.array([0.299, 0.587, 0.114])
    t = np.clip(lum / G.get('knee', 0.55), 0, 1)
    t = t * t * (3 - 2 * t)
    out = img * (np.array(G['shadow']) * (1 - t[..., None]) + np.array(G['light']) * t[..., None])
    out = (out - G['pivot']) * G['con'] + G['pivot']
    l2 = out @ np.array([0.299, 0.587, 0.114])
    out = l2[..., None] + (out - l2[..., None]) * G['sat']
    return np.clip(img + (np.clip(out, 0, 1) - img) * k, 0, 1)


def lut(level='dungeon'):
    """调色表：16×16×16，排成 256×16 一条（第 b 块里 x = 红、y = 绿）。主线拿它做后期（或者照 GRADES 的几个数用内置的颜色矩阵近似）。"""
    G = GRADES[level]
    n = 16
    a = np.zeros((n, n * n, 3))
    for b in range(n):
        for g in range(n):
            for r in range(n):
                a[g, b * n + r] = (r / (n - 1), g / (n - 1), b / (n - 1))
    out = (grade(a, 1.0, G) * 255 + 0.5).astype(np.uint8)
    path = ASSETS / LUT_PATH[level]
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(path)
    seen = 'Jacky 2026-11-29 点头了（「可以，照这个接」）' if level == 'dungeon' else 'Jacky 2026-11-29 看过三关对照图后点头了（「都可以接」）'
    K.set_entries([{'id': f'{level}_lut', 'type': 'image', 'path': LUT_PATH[level], 'width': 256, 'height': 16, 'status': 'sample',
                    'note': f'{G["name"]}的调色表（后期用，不是画面素材）：16×16×16 排成 256×16，第 b 块里 x = 红、y = 绿。{G["mood"]}，对比 ×{G["con"]}、饱和 ×{G["sat"]}；'
                            f'场景吃满，骑士 / 怪 / 掉落物建议只吃 35%，界面不调。数在 tools/art/px_scene_mock.py 的 GRADES。{seen}。还没接进游戏'}])
    print(level, 'lut →', LUT_PATH[level])


def moon():
    """月光斑：天花板圆铁栅漏下来的一块冷光。形状从圆炉栅那张图取：栅条之间的空格 = 亮（只取圈里面的），放大 2 倍、斜着拉一下。"""
    import px_village as V
    g = np.asarray(Image.open(ASSETS / 'art' / 'dungeon' / 'ember_ring.png').convert('RGBA'))[:, :28]
    r, gg, b = [g[..., i].astype(int) for i in range(3)]
    lum = (r + gg + b) / 3
    open_ = (g[..., 3] > 0) & (((r - b > 60) & (r > 110)) | (lum < 46))          # 栅条之间：炭火或者黑的
    yy, xx = np.mgrid[0:28, 0:28]
    open_ &= np.hypot(xx - 13.5, yy - 13.5) <= 9.6                             # 只要铁圈里面的
    lab, k = V._label8(open_)
    for j in range(1, k + 1):
        if (lab == j).sum() < 3:
            open_[lab == j] = False
    big = np.kron(open_, np.ones((2, 2), bool))
    hh, ww = big.shape
    shear = 0.45
    out = np.zeros((hh, ww + int(hh * shear) + 2), bool)
    for y in range(hh):
        o = int((hh - 1 - y) * shear)
        out[y, o:o + ww] |= big[y]
    a = np.zeros(out.shape + (4,), np.uint8)
    a[out] = (255, 255, 255, 255)
    ys, xs = np.where(out)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    d = ASSETS / 'art' / 'dungeon'
    Image.fromarray(a).save(d / 'moonpatch.png')
    K.set_entries([{'id': 'dungeon_px_moonpatch', 'type': 'image', 'path': 'art/dungeon/moonpatch.png', 'width': a.shape[1], 'height': a.shape[0],
                    'displayHeight': a.shape[0] * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample', 'flat': True,
                    'light': {'x': 0, 'y': 0, 'radius': 90, 'color': MOON, 'intensity': 0.5},
                    'note': f'月光斑：天花板圆铁栅漏下来的一块冷光（一格格的亮块），{a.shape[1]}×{a.shape[0]}，白色、只有形状。平贴在地上，按加亮叠在地面上（颜色 {MOON}，不透明度约 0.3，提议），'
                            '中心再加一盏同色的小灯。形状取自圆炉栅的栅格，代码算的，没花生成次数。还没接进游戏'}])
    print('moonpatch', a.shape[1], '×', a.shape[0])


def frames(M, eid):
    e = M[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    w, h = e.get('frameWidth', im.width), e.get('frameHeight', im.height)
    return [im.crop((i * w, 0, (i + 1) * w, h)) for i in range(im.width // w)]


def put(layer, im, x, y, origin):
    layer.alpha_composite(im, (int(round(x - im.width * origin[0])), int(round(y - im.height * origin[1]))))


def light_maps(ls):
    yy, xx = np.mgrid[0:H, 0:W]
    acc = np.zeros((H, W, 3))
    glow = np.zeros((H, W, 3))
    for x, y, r, col, k in ls:
        f = np.clip(1 - np.hypot(xx - x, yy - y) / r, 0, 1) ** 1.5 * k
        c = hexrgb(col)
        acc += f[..., None] * (c + (1 - c) * PALE)
        glow += f[..., None] * c * GLOW
    return acc, glow


def render(floor, acid, env, chars, lit_glow, lights, do_grade, patches=()):
    """floor / acid：地面层；env：站着的场景物（箱子、火盆本体）；chars：骑士、怪、掉落物；lit_glow：发光层（不受光照）。"""
    acc, glow = light_maps(lights)
    g = np.asarray(floor.convert('RGB')) / 255 * np.clip(AMB * GROUND + acc * GROUND_LIGHT, 0, 1)
    for im, (px_, py_), col, al in patches:                               # 月光斑：加亮叠在地面上
        m = np.zeros((H, W))
        a = np.asarray(im)[..., 3] / 255
        x0, y0 = int(px_ - im.width / 2), int(py_ - im.height / 2)
        ys, xs = slice(max(0, y0), min(H, y0 + im.height)), slice(max(0, x0), min(W, x0 + im.width))
        m[ys, xs] = a[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
        g = g + m[..., None] * hexrgb(col) * al
    ac = np.asarray(acid) / 255
    g = g * (1 - ac[..., 3:4]) + ac[..., :3] * ac[..., 3:4] * 0.85

    def lit(layer):
        o = np.asarray(layer) / 255
        return o[..., :3] * np.clip(AMB + acc, 0, 1), o[..., 3:4]
    ec, ea = lit(env)
    cc, ca = lit(chars)
    scene = g * (1 - ea) + ec * ea + glow
    if do_grade:
        scene = grade(np.clip(scene, 0, 1))
        cc = grade(np.clip(cc + glow, 0, 1), CHAR_TAKE)
    else:
        cc = np.clip(cc + glow, 0, 1)
    img = scene * (1 - ca) + cc * ca
    gl = np.asarray(lit_glow) / 255
    img = img * (1 - gl[..., 3:4]) + gl[..., :3] * gl[..., 3:4]
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))


def main(pick=None):
    M = K.manifest()
    lay = json.loads((SCENE / 'dress_dungeon.json').read_text(encoding='utf-8'))
    fx = lay['fixtures']
    # 画面中心：挑周围一屏里灯最多、又有月光斑的那一盏
    def score(f):
        near = [g for g in fx if abs(g['dx'] - f['dx']) < 290 and abs(g['dy'] - f['dy']) < 150]
        if math.hypot(f['dx'], f['dy']) > 1000:          # 不挑场边：这张拼图没画北墙，场边那几屏和实机差得多
            return -1
        return len({g['id'] for g in near}) * 3 + len(near) + (4 if any(g['id'] == 'moon' for g in near) else 0)
    c = fx[int(pick)] if pick is not None else max(fx, key=score)
    x0, y0 = int(C + c['dx'] - W / 2), int(C + c['dy'] - H / 2)
    box = (x0, y0, x0 + W, y0 + H)
    before_floor = Image.open(SCENE / 'floor_full_base.png').convert('RGBA').crop(box)
    after_floor = Image.open(TILES / 'floor_full.png').convert('RGBA').crop(box)
    acid = Image.open(TILES / 'acid_full.png').convert('RGBA').crop(box)
    rnd = random.Random(3)
    kx, ky = W / 2 - 40, H / 2 + 30
    knight = frames(M, 'knight_px_skate_south')[0]

    def cast(with_fix):
        env = Image.new('RGBA', (W, H))
        chars = Image.new('RGBA', (W, H))
        glow = Image.new('RGBA', (W, H))
        lights = [(kx, ky - 15, 165, 0xff9440, 1.0)]
        patches = []
        things = []
        r2 = random.Random(7)
        for eid in ('prop_px_crate', 'prop_px_barrel', 'prop_px_crate', 'prop_px_boiler'):
            things.append((r2.randrange(40, W - 40), r2.randrange(60, H - 20), 'env', frames(M, eid)[0], (0.5, 1.0), None))
        if with_fix:
            for f in fx:
                x, y = C + f['dx'] - x0, C + f['dy'] - y0
                if not (-60 < x < W + 60 and -60 < y < H + 60):
                    continue
                if f['id'] == 'moon':
                    e = M['dungeon_px_moonpatch']
                    patches.append((Image.open(ASSETS / e['path']).convert('RGBA'), (x, y), MOON, 0.3))
                    lights.append((x, y, e['light']['radius'], e['light']['color'], e['light']['intensity']))
                    continue
                e = M['dungeon_px_' + f['id']]
                L = e.get('light')
                if L:
                    lights.append((x + L['x'], y + L['y'], L['radius'], L['color'], L['intensity']))
                fr = (int(x) + int(y)) % e['frames']
                things.append((x, y, 'flat' if e.get('flat') else 'env', frames(M, e['id'])[fr], tuple(e['origin']), frames(M, e['id'] + '_glow')[fr] if L else None))
        r2 = random.Random(11)                           # 怪和零件的位置两张图一样
        for i in range(7):
            ex, ey = r2.randrange(60, W - 60), r2.randrange(70, H - 30)
            eid = r2.choice(['enemy_cog_rat', 'enemy_cog_rat', 'enemy_goblin_wild', 'enemy_rivet_goblin'])
            if eid in M:
                things.append((ex, ey, 'char', frames(M, eid)[i % 3], (0.5, 0.85), None))
        things.append((kx, ky, 'char', knight, (0.5, 0.75), None))
        for i in range(5):
            things.append((r2.randrange(80, W - 80), r2.randrange(80, H - 40), 'char', frames(M, 'pickup_px_gear')[1], (0.5, 0.5), None))
        flat = Image.new('RGBA', (W, H))
        for x, y, kind, im, org, gl in sorted(things, key=lambda t: t[1]):
            put(flat if kind == 'flat' else env if kind == 'env' else chars, im, x, y, org)
            if gl is not None:
                put(glow, gl, x, y, org)
        return flat, env, chars, glow, lights, patches

    flat, env, chars, glow, lights, patches = cast(False)
    before = render(before_floor, acid, env, chars, glow, lights, False)
    flat, env, chars, glow, lights, patches = cast(True)
    af = after_floor.copy()
    af.alpha_composite(flat)
    after = render(af, acid, env, chars, glow, lights, True, patches)
    after_nograde = render(af, acid, env, chars, glow, lights, False, patches)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 18)
    sheet = Image.new('RGB', (W * 2, (H * 2 + 34) * 3), (24, 24, 26))
    d = ImageDraw.Draw(sheet)
    n_fix = len(lights) - 1
    for i, (im, label) in enumerate(((before, '现在：只有骑士的灯和毒液的光'),
                                     (after_nograde, f'加上小摆件 + 固定的小灯（这一屏 {n_fix} 盏）+ 月光斑，还没调色'),
                                     (after, f'再加调色：暗处偏青蓝、亮处偏琥珀；骑士和怪只吃 {int(CHAR_TAKE * 100)}%'))):
        d.text((10, i * (H * 2 + 34) + 5), label + '    （拼图示意，光照是近似的，不是游戏截图）', font=font, fill=(255, 225, 150))
        sheet.paste(im.resize((W * 2, H * 2), Image.NEAREST), (0, i * (H * 2 + 34) + 34))
    OUT.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT / '地牢_目标画面_前后.png')
    print('→', (OUT / '地牢_目标画面_前后.png').relative_to(ROOT), '画面中心', c, '这一屏', n_fix, '盏灯')
    return before, after_nograde, after, n_fix


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'lut':
        for lv in (a[1:] or list(GRADES)):
            lut(lv)
    elif a and a[0] == 'moon':
        moon()
    else:
        main(*a)
