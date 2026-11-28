"""血瓶在地牢里的样张（拼图，不是游戏截图）：按 480×270 美术像素拼一屏，放大 2 倍。

    python tools/art/potion_scene_preview.py      # → review/美术样张/掉落物/样张_血瓶_地牢.png

光照照 src/data/pixel.ts 的 LIGHTING 近似：地面吃 ambient × ground.ambient（约 25%），东西吃 ambient（约 56%）；
灯是乘法（灯色往白拉一半）+ 一层淡淡的加法光晕。骑士一盏暖橙灯；血瓶脚下一盏小灯（半径 28 美术像素、亮度 0.45，颜色用提议的浅红 #ffb0a0）。
左上角的血条框里的红液按 hud.ts 的 hp.liquid 三色近似画（代码里是会流动的）。
"""
import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
M = {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
OUT = ROOT / 'review' / '美术样张' / '掉落物' / '样张_血瓶_地牢.png'
W, H = 480, 270


def frames(eid):
    e = M[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    w = e.get('frameWidth', im.width)
    h = e.get('frameHeight', im.height)
    return [im.crop((i * w, 0, (i + 1) * w, h)) for i in range(im.width // w)]


def put(layer, im, x, y, origin):
    ox, oy = origin
    layer.alpha_composite(im, (int(round(x - im.width * ox)), int(round(y - im.height * oy))))


def hexrgb(h):
    return np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255]) / 255


AMB = hexrgb(0x8c8ea0)
GROUND = hexrgb(0x70737a)
PALE = 0.5


def light_map(ls, mul=1.0):
    yy, xx = np.mgrid[0:H, 0:W]
    acc = np.zeros((H, W, 3))
    glow = np.zeros((H, W, 3))
    for x, y, r, col, k in ls:
        f = np.clip(1 - np.hypot(xx - x, yy - y) / r, 0, 1) ** 1.5 * k
        c = hexrgb(col)
        acc += f[..., None] * (c + (1 - c) * PALE) * mul
        glow += f[..., None] * c * 0.13
    return acc, glow


def main():
    rnd = random.Random(4)
    fl = frames('tile_px_dungeon_floor')
    ground = Image.new('RGBA', (W, H))
    for row, y in enumerate(range(0, H, 32)):
        off = rnd.randrange(32)
        for x in range(-off, W, 32):
            ground.alpha_composite(fl[rnd.randrange(len(fl))], (x, y))
    objs = Image.new('RGBA', (W, H))
    glow_layer = Image.new('RGBA', (W, H))
    deb = frames('vfx_px_debris')
    for _ in range(14):
        put(objs, deb[rnd.randrange(len(deb))], rnd.randrange(40, W - 40), rnd.randrange(70, H - 20), (0.5, 0.5))
    gear, core = frames('pickup_px_gear')[1], frames('pickup_px_core')[1]
    pot = frames('pickup_potion')
    # 亮处：骑士旁边
    put(objs, pot[0], 196, 176, (0.5, 1))
    put(objs, gear, 172, 196, (0.5, 0.5))
    put(objs, gear, 226, 150, (0.5, 0.5))
    # 暗处：只有血瓶自己那盏小灯
    put(objs, pot[2], 372, 112, (0.5, 1))
    put(objs, core, 400, 104, (0.5, 0.5))
    put(objs, gear, 350, 124, (0.5, 0.5))
    put(objs, gear, 410, 128, (0.5, 0.5))
    # 半明半暗
    put(objs, pot[1], 300, 226, (0.5, 1))
    rat, rat_glow = frames('enemy_cog_rat')[2], frames('enemy_cog_rat_glow')[2]
    for x, y in ((280, 160), (330, 196)):
        put(objs, rat, x, y, (0.5, 0.7))
        put(glow_layer, rat_glow, x, y, (0.5, 0.7))
    kn = frames('knight_px_skate_south')[0]
    put(objs, kn, 150, 168, (0.5, 0.75))
    ls = [(150, 150, 165, 0xff9440, 1.0), (196, 172, 28, 0xffb0a0, 0.45), (372, 108, 28, 0xffb0a0, 0.45), (300, 222, 28, 0xffb0a0, 0.45)]
    lg, gg = light_map(ls, 0.4)
    lo, go = light_map(ls, 1.0)
    g = np.asarray(ground.convert('RGB')) / 255 * np.clip(AMB * GROUND + lg, 0, 1)
    o = np.asarray(objs) / 255
    oc = o[..., :3] * np.clip(AMB + lo, 0, 1)
    a = o[..., 3:4]
    img = g * (1 - a) + oc * a + go
    gl = np.asarray(glow_layer) / 255
    img = img * (1 - gl[..., 3:4]) + gl[..., :3] * gl[..., 3:4]
    scene = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).convert('RGBA')
    # 左上角血条框 + 红液（hp.liquid 三色近似，70% 血）
    hp = M['hud_hp_frame']
    fr = Image.open(ASSETS / hp['path']).convert('RGBA')
    wx, wy, ww, wh = hp['window']
    liq = Image.new('RGBA', fr.size)
    d = ImageDraw.Draw(liq)
    n = int(ww * 0.7)
    d.rectangle((wx, wy, wx + n - 1, wy + wh - 1), fill=(0xd8, 0x20, 0x2a, 255))
    d.rectangle((wx, wy, wx + n - 1, wy + 1), fill=(0xff, 0x7a, 0x64, 255))
    d.rectangle((wx, wy + wh - 2, wx + n - 1, wy + wh - 1), fill=(0x8a, 0x10, 0x18, 255))
    d.rectangle((wx + n - 1, wy, wx + n - 1, wy + wh - 1), fill=(0xff, 0xb0, 0xa0, 255))
    fr.alpha_composite(liq)                    # 红液画在框的玻璃窗上面（游戏里也是框先画、液体后画）
    scene.alpha_composite(fr, (6, 4))
    big = scene.resize((W * 2, H * 2), Image.NEAREST)
    # 右边：4 帧放大（中灰底 / 地牢暗底）
    z = 8
    pw, ph = pot[0].size
    side = Image.new('RGBA', (pw * z * 2 + 36, H * 2), (24, 24, 26, 255))
    sd = ImageDraw.Draw(side)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 16)
    for i, f in enumerate(pot):
        for j, bg in enumerate(((92, 92, 96, 255), (30, 32, 30, 255))):
            cell = Image.new('RGBA', (pw * z, ph * z), bg)
            cell.alpha_composite(f.resize((pw * z, ph * z), Image.NEAREST))
            side.alpha_composite(cell, (12 + j * (pw * z + 12), 30 + i * (ph * z + 6)))
    sd.text((12, 4), '4 帧（放大 8 倍）', font=font, fill=(255, 225, 150))
    out = Image.new('RGBA', (big.width + side.width, big.height + 34), (24, 24, 26, 255))
    od = ImageDraw.Draw(out)
    od.text((10, 6), '血瓶在地牢里（拼图示意，光照照 LIGHTING 近似；不是游戏截图）：骑士旁边 1 瓶、右上暗处 1 瓶、下面半明半暗 1 瓶', font=font, fill=(255, 225, 150))
    out.alpha_composite(big, (0, 34))
    out.alpha_composite(side, (big.width, 34))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.convert('RGB').save(OUT)
    print('→', OUT)


if __name__ == '__main__':
    main()
