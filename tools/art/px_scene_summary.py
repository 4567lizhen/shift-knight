"""场景套件「一图看完」汇总（2026-11-29 Jacky 定的规矩：要他看两三张以上的图就拼成一张能放大的大图，
每块中文大字标清楚、游戏截图里要看的地方框出来在旁边放大、新旧对照放同一行）。

    python tools/art/px_scene_summary.py        # → review/美术样张/场景套件/场景套件_汇总.png，另附 地牢_小动件.gif

实机截图在 raw/art/scene/shots/（浏览器面板里 ?mute&god&seed=1&level=1，__SK.run 推到同一帧截的；之前 = 换回旧地面截的）。
只读本地文件，不联网，不花生成次数。
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_kit as K  # noqa: E402
import px_scene_mock as MOCK  # noqa: E402

ROOT = K.ROOT
ASSETS = K.ASSETS
TILES = ASSETS / 'art' / 'tiles' / 'px'
SCENE = ROOT / 'raw' / 'art' / 'scene'
SHOTS = SCENE / 'shots'
OUT = ROOT / 'review' / '美术样张' / '场景套件'

BG, INK, DIM, GOLD = (24, 22, 28), (240, 232, 214), (150, 146, 140), (255, 200, 61)
PAD, GAP = 28, 28
W = PAD * 2 + 1280 * 2 + GAP
WORLD_C, C = 4100, 1440            # 场地圆心：世界像素 / 地面图上的美术像素


def font(size, bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc', size)


F_TITLE, F_H, F_L, F_S = font(64, True), font(42, True), font(32, True), font(27)


class Sheet:
    """从上往下一块块叠：先都记下来，最后一次画。"""

    def __init__(self):
        self.items = []
        self.y = PAD

    def text(self, s, f=F_S, fill=INK, x=PAD, dy=8):
        self.items.append(('t', x, self.y, s, f, fill))
        self.y += f.size + dy + 6

    def image(self, im, x=PAD, advance=True):
        self.items.append(('i', x, self.y, im))
        if advance:
            self.y += im.height + 14
        return x + im.width

    def gap(self, n=24):
        self.y += n

    def render(self):
        im = Image.new('RGB', (W, self.y + PAD), BG)
        d = ImageDraw.Draw(im)
        for it in self.items:
            if it[0] == 't':
                d.text((it[1], it[2]), it[3], font=it[4], fill=it[5])
            else:
                im.paste(it[3].convert('RGB'), (it[1], it[2]))
        return im


def boxed(im, boxes, names):
    im = im.convert('RGB').copy()
    d = ImageDraw.Draw(im)
    for (x0, y0, x1, y1), n in zip(boxes, names):
        d.rectangle((x0, y0, x1, y1), outline=GOLD, width=3)
        d.rectangle((x0, y0 - 40, x0 + 38, y0), fill=GOLD)
        d.text((x0 + 8, y0 - 43), n, font=F_L, fill=(20, 18, 16))
    return im


def zoom(im, box, z, label):
    c = im.convert('RGB').crop(box)
    c = c.resize((c.width * z, c.height * z), Image.NEAREST)
    out = Image.new('RGB', (c.width + 6, c.height + 6 + 46), BG)
    d = ImageDraw.Draw(out)
    d.text((2, 0), label, font=F_L, fill=GOLD)
    out.paste(c, (3, 49))
    d.rectangle((0, 46, out.width - 1, out.height - 1), outline=GOLD, width=3)
    return out


HUD = [(0, 0, 350, 120), (1040, 0, 1280, 220), (0, 550, 330, 720), (1140, 480, 1280, 720), (560, 0, 720, 60)]


def pick_boxes(pieces, scroll, knight, n=2, bw=212, bh=128):
    """这一屏里挑 n 个不重叠的框：框里的摆件越多、离骑士的灯越近（看得清）越好；避开界面。"""
    rects = []
    for (x, y, w, h) in pieces:
        sx = (x - w / 2 - C) * 2 + WORLD_C - scroll[0]
        sy = (y - h - C) * 2 + WORLD_C - scroll[1]
        if -40 < sx < 1300 and -40 < sy < 740:
            rects.append((sx, sy, sx + w * 2, sy + h * 2))
    best = []
    for _ in range(n):
        top = (-1, None)
        for y0 in range(70, 720 - bh - 20, 12):
            for x0 in range(40, 1280 - bw - 40, 12):
                b = (x0, y0, x0 + bw, y0 + bh)
                if any(b[0] < h[2] and b[2] > h[0] and b[1] < h[3] and b[3] > h[1] for h in HUD + best):
                    continue
                sc = 0
                for r in rects:
                    if r[0] >= b[0] and r[2] <= b[2] and r[1] >= b[1] and r[3] <= b[3]:
                        cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
                        sc += max(0.0, 1 - np.hypot(cx - knight[0], cy - knight[1]) / 330) * (1 + (r[2] - r[0]) * (r[3] - r[1]) / 2500)
                if sc > top[0]:
                    top = (sc, b)
        best.append(top[1])
    return best


def unlit_pair(lay, M, cx, cy):
    """没打光的前后对照：同一块地面，之前 / 之后（之后那张把固定的小件也摆上）。640×360 美术像素，放大 2 倍。"""
    x0, y0 = int(min(max(cx - 320, 0), 2880 - 640)), int(min(max(cy - 180, 0), 2880 - 360))
    box = (x0, y0, x0 + 640, y0 + 360)
    acid = Image.open(TILES / 'acid_full.png').convert('RGBA').crop(box)
    out = []
    for i, src in enumerate((SCENE / 'floor_full_base.png', TILES / 'floor_full.png')):
        c = Image.open(src).convert('RGBA').crop(box)
        c.alpha_composite(acid)
        if i == 1:
            for f in sorted(lay['fixtures'], key=lambda f: f['dy']):
                e = M['dungeon_px_' + ('moonpatch' if f['id'] == 'moon' else f['id'])]
                fx, fy = C + f['dx'] - x0, C + f['dy'] - y0
                if not (-40 < fx < 680 and -40 < fy < 420):
                    continue
                t = Image.open(ASSETS / e['path']).convert('RGBA')
                t = t.crop((0, 0, e.get('frameWidth', t.width), e.get('frameHeight', t.height)))
                if f['id'] == 'moon':
                    t.putalpha(t.getchannel('A').point(lambda v: int(v * 0.3)))
                layer = Image.new('RGBA', c.size)
                layer.paste(t, (int(fx - t.width * e['origin'][0]), int(fy - t.height * e['origin'][1])))
                c.alpha_composite(layer)
        out.append(c.convert('RGB').resize((1280, 720), Image.NEAREST))
    return out


def strip(e, z, glow=False, bg=(84, 79, 70)):
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    w, h, n = e.get('frameWidth', im.width), e.get('frameHeight', im.height), e.get('frames', 1)
    out = Image.new('RGBA', (n * (w * z + 6) + 6, h * z + 12), (12, 12, 14, 255) if glow else bg + (255,))
    for i in range(n):
        f = im.crop((i * w, 0, (i + 1) * w, h)).resize((w * z, h * z), Image.NEAREST)
        out.alpha_composite(f, (6 + i * (w * z + 6), 6))
    return out


def gif(M, names, path, z=4):
    """七件小动件并排的动图（8 帧 / 秒；蒸汽口、滴水各 12 帧，播完停一会儿）。"""
    fr = {}
    for n in names:
        e = M['dungeon_px_' + n]
        im = Image.open(ASSETS / e['path']).convert('RGBA')
        w, h = e['frameWidth'], e['frameHeight']
        fr[n] = [im.crop((i * w, 0, (i + 1) * w, h)) for i in range(e['frames'])]
    H = max(f[0].height for f in fr.values()) + 8
    Wd = sum(f[0].width + 14 for f in fr.values()) + 14
    frames = []
    for t in range(48):
        c = Image.new('RGBA', (Wd, H), (64, 60, 54, 255))
        x = 14
        for n in names:
            fs = fr[n]
            i = t % len(fs) if len(fs) == 8 else (t % 24 if t % 24 < len(fs) else 0)
            c.alpha_composite(fs[i], (x, H - 4 - fs[i].height))
            x += fs[i].width + 14
        frames.append(c.convert('RGB').resize((Wd * z, H * z), Image.NEAREST))
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=125, loop=0)


def main():
    M = K.manifest()
    lay = json.loads((SCENE / 'dress_dungeon.json').read_text(encoding='utf-8'))
    ps, _ = K.pieces('dungeon')
    size = {pid: (b.shape[1], b.shape[0]) for pid, cat, b in ps}
    placed = [(p['x'], p['y'], *size[p['id']]) for p in lay['pieces'] if p['id'] in size]
    n_p, n_kind, n_fix = len(lay['pieces']), len({p['id'] for p in lay['pieces']}), len(lay['fixtures'])
    S = Sheet()
    S.text('场景套件：地牢和锻造室，一图看完', F_TITLE, INK, dy=10)
    S.text(f'美术会话 · 2026-11-29 · 没提交 · 地牢地面（{n_p} 件小摆件、{n_kind} 种）和锻造室地面零碎（58 帧）已经在游戏里；'
           '小灯、小动件、月光斑、调色的素材已备好，要主线接代码才出现', F_S, DIM)
    S.gap(18)

    # ① 实机前后
    S.text('① 游戏里实拍（地牢）：左 = 之前，右 = 之后。同一位置、同一帧，原图 1280×720；黄框在下面放大 3 倍', F_H, GOLD)
    for name, key, scroll, knight in (('北墙脚（墙根堆碎石，夹骨头和蘑菇）', 'wall', (1718, 1692), (640, 462)),
                                      ('毒液岸边（骨头、蘑菇、锈铁沿着岸）', 'acid', (5392, 3764), (640, 394)),
                                      ('开局位置（空地上一小撮一小撮）', 'start', (3460, 3262), (640, 395))):
        before, after = Image.open(SHOTS / f'before_{key}.png'), Image.open(SHOTS / f'after_{key}.png')
        boxes = pick_boxes(placed, scroll, knight)
        S.text(name, F_L, INK)
        S.image(boxed(before, boxes, 'AB'), PAD, advance=False)
        S.image(boxed(after, boxes, 'AB'), PAD + 1280 + GAP)
        x = PAD
        for b, n in zip(boxes, 'AB'):
            for im, lab in ((before, f'{n} 之前'), (after, f'{n} 之后')):
                zi = zoom(im, b, 3, lab)
                S.image(zi, x, advance=False)
                x += zi.width + 10
        S.y += 128 * 3 + 6 + 46 + 30
    S.text('暗处的摆件几乎看不见，只有骑士灯圈里的看得清——所以下面 ② 的固定小灯很关键。', F_S, DIM)
    S.gap()

    # ② 目标画面
    b0, a0, a1, nf = MOCK.main()
    S.text('② 目标画面（拼图，不是游戏截图；光照是近似的）：小灯、月光斑、调色接进游戏以后大概的样子', F_H, GOLD)
    up = lambda im: im.convert('RGB').resize((1280, 720), Image.NEAREST)  # noqa: E731
    S.text('现在：只有骑士的灯和毒液的光', F_L, INK, x=PAD, dy=-38)
    S.text(f'加上小摆件 + 固定的小灯（这一屏 {nf} 处）+ 月光斑，还没调色', F_L, INK, x=PAD + 1280 + GAP)
    S.image(up(b0), PAD, advance=False)
    S.image(up(a0), PAD + 1280 + GAP)
    S.text('再加调色：暗处偏青蓝、亮处偏琥珀；骑士和怪只吃 35%  ← 这个方向要你点头', F_L, GOLD, x=PAD, dy=-38)
    S.text('放大 3 倍：左 = 没调色，右 = 调了色', F_L, INK, x=PAD + 1280 + GAP)
    y0 = S.y
    S.image(up(a1), PAD)
    zb = (190, 110, 400, 340)
    S.y = y0
    x = PAD + 1280 + GAP
    for im in (a0, a1):
        c = im.convert('RGB').crop(zb).resize(((zb[2] - zb[0]) * 3, (zb[3] - zb[1]) * 3), Image.NEAREST)
        S.image(c, x, advance=False)
        x += c.width + 10
    S.y = y0 + 720 + 14
    S.gap()

    # ③ 小动件
    S.text('③ 7 种逐帧小动件 + 月光斑（已登记，要主线接）：每行一种，从左往右播，放大 4 倍；黑底那条是发光层（暗处也亮着）', F_H, GOLD)
    kn = K.manifest()['knight_px_skate_south']
    ki = Image.open(ASSETS / kn['path']).convert('RGBA').crop((0, 0, kn['frameWidth'], kn['frameHeight']))
    rows = [('火盆', 'brazier'), ('一撮蜡烛', 'candles'), ('落地火把', 'torch'), ('方炉栅（平贴地上）', 'ember_grate'), ('圆炉栅（平贴地上）', 'ember_ring'),
            ('蒸汽口（播一遍停几秒）', 'steam_vent'), ('滴水（播一遍停几秒）', 'drip')]
    for name, n in rows:
        e = M['dungeon_px_' + n]
        st = strip(e, 4)
        L = e.get('light')
        note = f'{e["frameWidth"]}×{e["frameHeight"]}，{e["frames"]} 帧' + (f'；灯：半径 {L["radius"]} 格、亮度 {L["intensity"]}（提议）' if L else '；不发光')
        S.text(f'{name}    {note}', F_L, INK)
        y0 = S.y
        rh = max(st.height, ki.height * 4 + 12)
        kc = Image.new('RGBA', (ki.width * 4 + 12, rh), (84, 79, 70, 255))
        kc.alpha_composite(ki.resize((ki.width * 4, ki.height * 4), Image.NEAREST), (6, rh - 6 - ki.height * 4))
        x = S.image(kc, PAD, advance=False) + 10
        S.y = y0 + rh - st.height                         # 素材条和骑士脚底对齐
        x = S.image(st, x, advance=False) + 10
        hh = rh
        if L:
            g = strip(M['dungeon_px_' + n + '_glow'], 4, glow=True)
            if x + g.width <= W - PAD:
                S.image(g, x, advance=False)
            else:
                S.y = y0 + rh + 8
                S.image(g, PAD + kc.width + 10, advance=False)
                hh = rh + g.height + 8
        S.y = y0 + hh + 18
    S.text('最左边是骑士（比大小）。火苗、蒸汽、水纹没有描黑边（发光的东西描了会小一圈），本体照常 1 格纯黑；质检 8 张图 65 帧，有问题的帧 0。', F_S, DIM)
    e = M['dungeon_px_moonpatch']
    mp = Image.open(ASSETS / e['path']).convert('RGBA')
    cell = Image.new('RGBA', (mp.width * 4 + 24, mp.height * 4 + 24), (40, 44, 58, 255))
    tint = Image.new('RGBA', mp.size, (154, 184, 224, 255))
    tint.putalpha(mp.getchannel('A'))
    cell.alpha_composite(tint.resize((mp.width * 4, mp.height * 4), Image.NEAREST), (12, 12))
    S.text('月光斑（带形状的光）：天花板圆铁栅漏下来的一格格冷光，平贴在地上按加亮叠；37×32', F_L, INK)
    S.image(cell)
    S.gap()

    # ④ 没打光的前后
    S.text('④ 没打光的前后对照（看素材本身）：左 = 之前，右 = 之后。一屏 640×360 原图放大 2 倍；之后那张把 ③ 的小件也摆上了', F_H, GOLD)
    pts = [(p['x'], p['y']) for p in lay['pieces'] if p['zone'] == 'acid']
    best = max(pts, key=lambda c: sum(abs(x - c[0]) < 300 and abs(y - c[1]) < 170 for x, y in pts))
    for name, (cx, cy) in (('毒液岸边', best), ('北墙脚（实机里上面那条压顶石被墙盖住）', (C - 300, C - 1403 + 150)), ('东边压顶石', (C + 1403 - 290, C))):
        bf, af = unlit_pair(lay, M, cx, cy)
        S.text(name, F_L, INK)
        S.image(bf, PAD, advance=False)
        S.image(af, PAD + 1280 + GAP)
    S.gap()

    # ⑤ 这一套有哪些件
    S.text(f'⑤ 地牢这一套的全部小摆件（{len(ps)} 件，放大 2 倍；都是同一批、同一张风格参考、同一份色板出的）', F_H, GOLD)
    names = {'rubble_low': '碎石（矮）', 'rubble_heap': '碎石堆', 'rubble_moss': '长苔的碎石', 'bone': '骨头', 'scrap': '锈铁、朽木', 'fungus': '蘑菇', 'weed': '杂草',
             'bit_stone': '小石子', 'bit_bone': '小骨头', 'bit_wood': '碎木', 'bit_misc': '零碎'}
    by = defaultdict(list)
    for pid, cat, b in ps:
        by[cat].append(b)
    for cat, label in names.items():
        if not by[cat]:
            continue
        S.text(f'{label}  {len(by[cat])} 件', F_L, INK, dy=0)
        rows_, row, x = [], [], 0
        for b in by[cat]:
            if x + b.shape[1] * 2 + 10 > W - PAD * 2:
                rows_.append(row)
                row, x = [], 0
            row.append(b)
            x += b.shape[1] * 2 + 10
        rows_.append(row)
        for row in rows_:
            hmax = max(b.shape[0] for b in row) * 2 + 12
            band = Image.new('RGBA', (W - PAD * 2, hmax), (84, 79, 70, 255))
            x = 6
            for b in row:
                t = Image.fromarray(b)
                band.alpha_composite(t.resize((t.width * 2, t.height * 2), Image.NEAREST), (x, hmax - 6 - t.height * 2))
                x += t.width * 2 + 10
            S.image(band)
    S.gap()

    # ⑥ 锻造室
    S.text('⑥ 锻造室：地面零碎从 4 帧加到 58 帧（已经在游戏里）。左 = 实拍原图，黄框放大 3 倍；右 = 全部 58 帧', F_H, GOLD)
    fs = Image.open(SHOTS / 'forge_start.png')
    fb = (150, 188, 362, 316)
    y0 = S.y
    S.image(boxed(fs, [fb], 'A'), PAD, advance=False)
    e = M['forge_px_decal']
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    n = e['frames']
    cols, z = 12, 3
    grid = Image.new('RGBA', (cols * 34 * z, -(-n // cols) * 34 * z), (74, 79, 96, 255))
    for i in range(n):
        c = sh.crop((i * 32, 0, i * 32 + 32, 32)).resize((32 * z, 32 * z), Image.NEAREST)
        grid.alpha_composite(c, ((i % cols) * 34 * z + z, (i // cols) * 34 * z + z))
    S.image(grid, PAD + 1280 + GAP, advance=False)
    S.y = y0 + grid.height + 14
    zf = zoom(fs, fb, 3, 'A 放大 3 倍（新零碎：锈铁条）')
    S.image(zf, PAD + 1280 + GAP, advance=False)
    S.y = max(y0 + 720, y0 + grid.height + 14 + zf.height) + 16
    S.text('前 4 帧是原来的（油污、焦痕、地格栅、补丁板）。现在全场只撒 90 张，一屏不到一件，所以实拍里只看得到一处；要主线把数量加到 300 以上。', F_S, DIM)
    S.gap()

    # ⑦ 没做的
    S.text('⑦ 没做、没验证', F_H, GOLD)
    for t in ('· 固定小灯、小动件、月光斑、调色在游戏里都没验证过（要等主线接）；灯的半径和亮度是提议的数。',
              '· ② 是拼图：没有雾、没有会动的影子、没有像素台阶光，只能看个大概。',
              '· 北墙脚那条线还露着：墙画在地面上面，烤进地面的碎石堆盖不住它。',
              '· 尖塔、村庄的套件没做；锻造室没做发光小件和调色表。'):
        S.text(t, F_S, INK)
    im = S.render()
    OUT.mkdir(parents=True, exist_ok=True)
    im.save(OUT / '场景套件_汇总.png', optimize=True)
    gif(M, [n for _, n in rows], OUT / '地牢_小动件.gif')
    print('→', (OUT / '场景套件_汇总.png').relative_to(ROOT), im.size, (OUT / '场景套件_汇总.png').stat().st_size // 1024, 'KB')


def grades():
    """三关调色对照：左 = 现在（实机，不带界面），右 = 整张过一遍这一关的调色表；黄框放大 3 倍。"""
    S = Sheet()
    S.text('每一关的调色：三关对照，一图看完', F_TITLE, INK, dy=10)
    S.text('美术会话 · 2026-11-29 · 没提交 · 调色表已登记（dungeon_lut / forge_lut / village_lut），都要主线接代码才生效；实机没验证', F_S, DIM)
    S.gap(18)
    rows = [('dungeon', 'world_dungeon_wall', (560, 400, 772, 528), '① 地牢：暗处偏青蓝、亮处偏琥珀 —— 你 11-29 已点头（「可以，照这个接」）'),
            ('forge', 'world_forge', (520, 372, 732, 500), '② 锻造室：冷钢更冷、火光更橙 —— 你 11-29 已点头（「都可以接」）'),
            ('village', 'world_village', (560, 300, 772, 428), '③ 村庄：影子偏蓝紫、太阳地偏暖，只动一点点 —— 你 11-29 已点头（「都可以接」）')]
    for lv, shot, box, title in rows:
        G = MOCK.GRADES[lv]
        im = Image.open(SHOTS / f'{shot}.png').convert('RGB')
        g = Image.fromarray((MOCK.grade(np.asarray(im) / 255, 1.0, G) * 255 + 0.5).astype(np.uint8))
        S.text(title, F_H, GOLD)
        S.text('左 = 现在（游戏里实拍，没画界面）', F_L, INK, x=PAD, dy=-38)
        S.text(f'右 = 过一遍调色表（对比 ×{G["con"]}、饱和 ×{G["sat"]}）', F_L, INK, x=PAD + 1280 + GAP)
        S.image(boxed(im, [box], 'A'), PAD, advance=False)
        S.image(boxed(g, [box], 'A'), PAD + 1280 + GAP)
        za, zb = zoom(im, box, 3, 'A 现在（放大 3 倍）'), zoom(g, box, 3, 'A 调色后（放大 3 倍）')
        S.image(za, PAD, advance=False)
        S.image(zb, PAD + za.width + 16, advance=False)
        lut = Image.open(ASSETS / MOCK.LUT_PATH[lv]).convert('RGB').resize((1024, 64), Image.NEAREST)
        S.items.append(('t', PAD + za.width * 2 + 48, S.y, '这一关的调色表（放大 4 倍）', F_L, INK))
        S.items.append(('i', PAD + za.width * 2 + 48, S.y + 50, lut))
        S.y += za.height + 30
    S.text('怎么看这张图', F_H, GOLD)
    for t in ('· 右边是把整张截图过了一遍调色表：骑士和怪也吃满了。接进游戏后他们只吃 35%（场景吃满），颜色会更接近左边，所以更跳得出来。界面不调。',
              '· 地牢这张截图里已经有新摆的小摆件，但还没有固定小灯；灯接进去以后亮处会更多，琥珀色的地方也更多。',
              '· 三张调色表的方向你都点头了，但都还没在游戏里验证过；接进去以后的实机样子要再给你看一次。'):
        S.text(t, F_S, INK)
    im = S.render()
    im.save(OUT / '调色_三关_汇总.png', optimize=True)
    print('→', (OUT / '调色_三关_汇总.png').relative_to(ROOT), im.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:] == ['grades']:
        grades()
    else:
        main()
