"""塔顶素材的场地样张（不是游戏截图）：按 640×390 美术像素拼一屏，放大 2 倍；光照是近似的（环境压暗 + 几盏彩色点光）。

    python tools/art/spire_scene_preview.py      # → review/美术样张/塔顶/样张_第一批_场地里.png

上半：北边——后墙暗带、高墙、墙后的仪表柜和电解罐、墙上的闸门和灯、炉心、场边信标灯、地上的升降舱口、贴地零碎，骑士比大小。
下半：南边——矮墙一排、升降舱口。
"""
import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'public' / 'assets'
M = {a['id']: a for a in json.loads((ART / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
OUT = ROOT / 'review' / '美术样张' / '塔顶' / '样张_第一批_场地里.png'


def frames(eid):
    e = M[eid]
    im = Image.open(ART / e['path']).convert('RGBA')
    w = e.get('frameWidth', im.width)
    h = e.get('frameHeight', im.height)
    return [im.crop((i * w, 0, (i + 1) * w, h)) for i in range(im.width // w)]


def put(canvas, im, x, y, origin):
    ox, oy = origin
    canvas.alpha_composite(im, (int(round(x - im.width * ox)), int(round(y - im.height * oy))))


def lights(base, ls, ambient=0.42):
    a = np.asarray(base.convert('RGB')).astype(float) / 255
    H, W = a.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    acc = np.full((H, W, 3), ambient)
    for x, y, r, col, k in ls:
        d = np.sqrt((xx - x) ** 2 + (yy - y) ** 2) / r
        f = np.clip(1 - d, 0, 1) ** 1.6 * k
        acc += f[..., None] * np.array(col) / 255
    out = np.clip(a * acc, 0, 1)
    return Image.fromarray((out * 255).astype(np.uint8)).convert('RGBA')


def floor(W, H, seed):
    fl = frames('spire_px_floor')
    plain = M['spire_px_floor'].get('plainFrames', 3)
    rnd = random.Random(seed)
    c = Image.new('RGBA', (W, H))
    for y in range(0, H, 32):
        for x in range(0, W, 32):
            k = rnd.randrange(plain) if rnd.random() < 0.75 else rnd.randrange(len(fl))
            c.alpha_composite(fl[k], (x, y))
    dec = frames('spire_px_decal')
    for _ in range(9):
        x, y = rnd.randrange(20, W - 20), rnd.randrange(164, H - 20) if H > 200 else rnd.randrange(10, H - 50)
        if abs(x - 320) < 110 and y < 304:
            continue
        d = rnd.choice(dec)
        if rnd.random() < 0.5:
            d = d.transpose(Image.FLIP_LEFT_RIGHT)
        put(c, d, x, y, (0.5, 0.5))
    return c


def north():
    W, H, T = 640, 390, 34                       # T：整体往下挪，让墙后的机器露全
    c = floor(W, H, 3)
    back = frames('spire_px_wall_back')[0]
    for x in range(0, W, back.width):
        put(c, back, x, 44 + T, (0, 1))
    c.alpha_composite(Image.new('RGBA', (W, 44 + T - back.height), (10, 8, 9, 255)), (0, 0))
    # 墙后机器（站在墙顶后沿，底边 = 墙顶）
    for eid, x in (('spire_px_mach_panel_a', 40), ('spire_px_mach_tank', 150), ('spire_px_mach_panel_live', 470), ('spire_px_mach_panel_b', 600)):
        put(c, frames(eid)[0], x, 46 + T, (0.5, 1))
    hw = frames('spire_px_wall_high')
    rnd = random.Random(5)
    for x in range(0, W, hw[0].width):
        put(c, rnd.choice(hw), x, 112 + T, (0, 1))
    gate = frames('spire_px_gate_wall')[0]
    for x in (110, 530):
        put(c, gate, x, 112 + T, (0.5, 1))
    lamp = frames('spire_px_lamp_wall')[0]
    for x in (200, 440):
        put(c, lamp, x, 74 + T, (0.5, 0.5))
    put(c, frames('spire_px_gate_floor')[0], 110, 300 + T, (0.5, 0.5))
    post = frames('spire_px_lamp_post')[0]
    for x in (190, 450):
        put(c, post, x, 262 + T, (0.5, 1))
    put(c, frames('spire_px_core')[2], 320, 246 + T, (0.5, 1))
    kn = M.get('knight_px_skate_south') or M.get('knight_px_glide_south')
    if kn:
        k = frames(kn['id'])[0]
        put(c, k, 262, 330 + T, tuple(kn.get('origin', (0.5, 0.75))))
    ls = [(x, y + T, r, col, k) for x, y, r, col, k in [(320, 140, 300, (124, 255, 79), 0.75), (200, 74, 90, (247, 226, 160), 0.55), (440, 74, 90, (247, 226, 160), 0.55),
          (190, 228, 110, (247, 226, 160), 0.5), (450, 228, 110, (247, 226, 160), 0.5), (110, 60, 70, (124, 255, 79), 0.35),
          (530, 60, 70, (124, 255, 79), 0.35), (150, 20, 60, (124, 255, 79), 0.3), (262, 310, 90, (255, 178, 56), 0.35)]]
    return lights(c, ls)


def south():
    W, H = 640, 120
    c = floor(W, H + 40, 9).crop((0, 40, W, H + 40))
    lw = frames('spire_px_wall_low')
    rnd = random.Random(2)
    for x in range(0, W, lw[0].width):
        put(c, rnd.choice(lw), x, H, (0, 1))
    put(c, frames('spire_px_gate_floor')[0], 320, 50, (0.5, 0.5))
    return lights(c, [(320, 50, 90, (124, 255, 79), 0.4)], ambient=0.38)


if __name__ == '__main__':
    n, s = north(), south()
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 22)
    o = Image.new('RGBA', (1280, 780 + 240 + 90), (24, 24, 26, 255))
    d = ImageDraw.Draw(o)
    d.text((10, 6), '北边（拼图示意，光照是近似的；不是游戏截图）', font=font, fill=(255, 225, 150))
    o.alpha_composite(n.resize((1280, 780), Image.NEAREST), (0, 40))
    d.text((10, 830), '南边：矮墙 + 地上的升降舱口', font=font, fill=(255, 225, 150))
    o.alpha_composite(s.resize((1280, 240), Image.NEAREST), (0, 866))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    o.convert('RGB').save(OUT)
    print('→', OUT)
