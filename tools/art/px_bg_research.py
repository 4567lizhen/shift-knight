"""地图边缘和地图外面：现状 + 提议的层次（一张图，给 Jacky 定方向用）。

2026-11-29 Jacky：「目前现在最大的问题就是说我们这个背景做的实在是太差了，包括第一关的背景其实做的也非常的差。我不知道该怎么去平滑的处理
这个地图边缘，以及……没有地图呢后面的这个东西该怎么处理？要不然去帮我去查查看看别人怎么处理的。」
上半张是真游戏截图（raw/art/scene/shots/now_edge_*.png）；下半张是示意图（色块，不是成品）。别的游戏的截图不放进来（版权），在回复里给链接。

用法：python tools/art/px_bg_research.py   → review/美术样张/背景/地图边缘和地图外面_现状和提议.png
"""
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots'
OUT = ROOT / 'review' / '美术样张' / '背景' / '地图边缘和地图外面_现状和提议.png'
RED = (255, 96, 80)

NOW = [  # 文件, 标题, 近黑占比, 框（640×360 里的坐标）
    ('now_edge_forge_n.png', '第二关 · 北边', 25, []),
    ('now_edge_forge_s.png', '第二关 · 南边', 30, [(0, 296, 640, 359)]),
    ('now_edge_forge_e.png', '第二关 · 东边', 40, [(424, 0, 639, 359)]),
    ('now_edge_forge_corner.png', '第二关 · 拐角', 34, []),
    ('now_edge_dungeon_n.png', '第一关 · 北边', 38, []),
    ('now_edge_dungeon_e.png', '第一关 · 东边', 41, [(548, 0, 639, 359)]),
    ('now_edge_dungeon_s.png', '第一关 · 南边', 46, [(0, 318, 640, 359)]),
]


def tag(d, x, y, s, fill=SUM.GOLD, f=None):
    f = f or SUM.F_S
    w = d.textlength(s, font=f)
    d.rectangle((x - 6, y - 2, x + w + 6, y + f.size + 8), fill=(16, 14, 18))
    d.text((x, y), s, font=f, fill=fill)


def schematic():
    """第二关一屏的层次示意（色块）：从远到近 1 铁水 2 下层机器 3 平台侧面 4 地板 5 边缘带 6 前景。"""
    rnd = random.Random(7)
    W, H = 1280, 720
    im = Image.new('RGB', (W, H), (150, 60, 20))
    d = ImageDraw.Draw(im)
    for _ in range(90):                                    # 1 铁水：整屏铺满，亮暗的流纹
        x, y, w = rnd.randrange(-100, W), rnd.randrange(0, H), rnd.randrange(120, 420)
        d.rounded_rectangle((x, y, x + w, y + rnd.randrange(6, 16)), 6, fill=rnd.choice([(214, 96, 28), (236, 132, 40), (176, 70, 22), (250, 176, 70)]))
    dark, dark2 = (58, 28, 22), (82, 40, 26)
    for x, y, r in ((120, 150, 110), (1130, 590, 130), (1160, 110, 70)):     # 2 下层机器：大齿轮、横梁、管道，暗、带暖边
        d.ellipse((x - r, y - r, x + r, y + r), fill=dark, outline=dark2, width=6)
        d.ellipse((x - r // 3, y - r // 3, x + r // 3, y + r // 3), fill=dark2)
    for x0, y0, x1, y1 in ((0, 330, 260, 372), (980, 300, 1280, 338), (300, 640, 900, 676), (40, 520, 86, 720), (1010, 0, 1050, 250)):
        d.rectangle((x0, y0, x1, y1), fill=dark, outline=dark2, width=4)
    plat = [(250, 110), (980, 110), (1040, 170), (1040, 520), (980, 580), (250, 580), (190, 520), (190, 170)]
    side = [(190, 520), (250, 580), (980, 580), (1040, 520), (1040, 566), (980, 626), (250, 626), (190, 566)]
    d.polygon(side, fill=(44, 40, 50))                                       # 3 平台侧面
    d.line([(190, 566), (250, 626), (980, 626), (1040, 566)], fill=(255, 190, 90), width=4)   # 底边被铁水照亮的一条亮线
    d.polygon(plat, fill=(70, 74, 90))                                       # 4 地板：中性偏暗
    for gx in range(250, 1000, 64):
        d.line((gx, 112, gx, 578), fill=(58, 62, 76), width=2)
    for gy in range(110, 580, 64):
        d.line((192, gy, 1038, gy), fill=(58, 62, 76), width=2)
    for x0, y0 in ((380, 220), (760, 400)):                                  # 地板上的格栅：看得到下面的铁水
        d.rectangle((x0, y0, x0 + 128, y0 + 96), fill=(120, 50, 20), outline=(34, 34, 42), width=5)
        for k in range(1, 6):
            d.line((x0 + k * 21, y0 + 4, x0 + k * 21, y0 + 92), fill=(34, 34, 42), width=6)
    d.rectangle((600, 110, 628, 580), fill=(236, 132, 40), outline=(34, 34, 42), width=5)      # 铁水槽
    edge = (30, 30, 38)
    d.line(plat + [plat[0]], fill=edge, width=10)                            # 5 边缘带：护栏
    for x0, y0, x1, y1 in ((262, 92, 352, 150), (700, 84, 830, 150), (880, 96, 950, 150), (196, 250, 240, 340), (996, 300, 1046, 420),
                           (300, 548, 420, 600), (820, 540, 930, 604)):
        d.rectangle((x0, y0, x1, y1), fill=(48, 44, 52), outline=(255, 150, 70), width=3)
    d.ellipse((606, 320, 646, 372), fill=(230, 224, 210))                    # 骑士（一个点）
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))                             # 6 前景：只压画面边角
    o = ImageDraw.Draw(ov)
    o.polygon([(0, 0), (330, 0), (150, 70), (0, 190)], fill=(12, 8, 10, 235))
    o.polygon([(1280, 720), (860, 720), (1090, 640), (1280, 500)], fill=(12, 8, 10, 235))
    for x in (1210, 1236):
        o.line((x, 0, x, 250), fill=(12, 8, 10, 235), width=10)
    o.rectangle((1196, 250, 1250, 300), fill=(12, 8, 10, 235))
    im = Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')
    d = ImageDraw.Draw(im)
    for (x, y), s in (((470, 664), '1 铁水：整屏铺满，慢慢流'), ((20, 286), '2 下层的机器：暗、带暖边'), ((330, 592), '3 平台侧面 + 底边一条亮线'),
                      ((430, 150), '4 地板：中性偏暗，角色才跳得出来'), ((660, 500), '格栅：看得到脚下的铁水'), ((690, 40), '5 边缘带：护栏和矮机器压住边线'),
                      ((40, 30), '6 前景：只压边角'), ((900, 668), '6 前景')):
        tag(d, x, y, s)
    tag(d, 20, 664, '示意图（色块），不是成品', SUM.INK, SUM.F_L)
    return im


def main():
    S = SUM.Sheet()
    S.text('地图边缘和地图外面：现状 / 别人的做法 / 提议', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「我不知道该怎么去平滑的处理这个地图边缘，以及……没有地图呢后面的这个东西该怎么处理？要不然去帮我去查查看看别人怎么处理的」', SUM.F_S, SUM.DIM)
    S.gap(14)

    S.text('一、我们现在（真游戏截图）：墙外就是一块纯黑', SUM.F_H, SUM.GOLD)
    S.text('每张下面的数 = 这一屏里近乎纯黑（亮度低于 6%）的面积。红框 = 纯黑、边是硬切的地方。', SUM.F_S, SUM.DIM)
    for row in (NOW[:4], NOW[4:]):
        y = S.y
        for i, (fn, title, pct, boxes) in enumerate(row):
            im = Image.open(SHOTS / fn).convert('RGB').resize((640, 360), Image.LANCZOS)
            d = ImageDraw.Draw(im)
            for b in boxes:
                d.rectangle(b, outline=RED, width=4)
            tag(d, 8, 8, f'{title} · 近黑 {pct}%', SUM.INK)
            S.y = y
            S.image(im, SUM.PAD + i * 649)
    for t in ('· 地图外没有东西：一出墙就是纯黑，黑和地图之间是一条直线。第二关东边墙外那几台机器站在一块暗地板上，再往外又是一刀切的黑。',
              '· 没有前后层次：整屏只有「地板 + 墙」一层，前面没有任何压住画面的东西，后面也没有更远的东西。',
              '· 第二关是冷的：地板整片蓝灰钢板，铁水槽平时是空的；暖色只有炉口和骑士自己的灯。和你说的「四周全是机器、脚下铁水在流、整体暖色」正相反。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    S.gap(14)

    S.text('二、别人怎么做（我看了实际画面的五款；截图链接在回复里）', SUM.F_H, SUM.GOLD)
    rows = [
        ('做法', '谁在用', '看什么'),
        ('A 地图外是一整片有颜色的东西', 'Hades 熔岩关、Wizard of Legend 熔岩房', '岛外面铺满岩浆，没有一块黑；地板反而是全屏最暗最中性的，角色站上去很清楚'),
        ('B 场地悬着，下面还有一层', 'Ember Knights 工厂关、Hyper Light Drifter', '平台外看得到下一层：被暖光照着的钢架、管道、齿轮；机器站在平台外面的小台子上'),
        ('C 边线用一圈东西压住', 'Hades、Ember Knights、Wizard of Legend', '一圈石块 / 路牙 / 护栏 + 往下的侧面，侧面底下一条被岩浆照亮的亮线'),
        ('D 没有硬边，往暗里化', 'Children of Morta', '边界是一丛丛石头，底部沉进带颜色的暗部（深蓝 / 深红，不是纯黑）'),
        ('E 前景只压边角', 'Hyper Light Drifter、Hades', '画面上下沿、角落的深色剪影；中间打架的地方是空的'),
    ]
    xs = [SUM.PAD, SUM.PAD + 560, SUM.PAD + 1230]
    for k, r in enumerate(rows):
        y = S.y
        for x, cell in zip(xs, r):
            S.y = y
            S.text(cell, SUM.F_L if k == 0 else SUM.F_S, SUM.DIM if k == 0 else SUM.INK, x=x, dy=4)
    S.gap(14)

    S.text('三、提议：第二关按「悬在铁水上的平台」来搭，一屏六层', SUM.F_H, SUM.GOLD)
    y = S.y
    S.image(schematic(), SUM.PAD, advance=False)
    xr = SUM.PAD + 1280 + SUM.GAP
    for t, f, c in (
        ('从远到近', SUM.F_L, SUM.INK),
        ('1 铁水：铺满地图外面，逐帧慢慢流。跟着镜头动得比地板慢。', SUM.F_S, SUM.INK),
        ('2 下层的机器：大齿轮、横梁、管道，很暗，只有朝铁水的一边亮。', SUM.F_S, SUM.INK),
        ('3 平台侧面：地板边缘往下一截钢结构，底边一条亮线。', SUM.F_S, SUM.INK),
        ('4 地板：保持中性偏暗；加格栅和铁水槽，让脚下看得到铁水。', SUM.F_S, SUM.INK),
        ('5 边缘带：护栏、矮机器、蒸汽口，把边线压住，不再是一条直线。', SUM.F_S, SUM.INK),
        ('6 前景：吊链、横梁的深色剪影，只压画面边角；加火星和热气。', SUM.F_S, SUM.INK),
        ('', SUM.F_S, SUM.INK),
        ('颜色怎么分', SUM.F_L, SUM.INK),
        ('暖色放在四周和脚下，地板不变暖——整屏是暖的，', SUM.F_S, SUM.INK),
        ('但最亮、最饱和的还是骑士和特效。', SUM.F_S, SUM.INK),
        ('', SUM.F_S, SUM.INK),
        ('第一关用同一套层次，换内容', SUM.F_L, SUM.INK),
        ('墙外是更低一层的下水道：酸液在流、大齿轮在暗处；', SUM.F_S, SUM.INK),
        ('边缘用碎石和断墙压住；前景是管道和吊链。', SUM.F_S, SUM.INK),
        ('', SUM.F_S, SUM.INK),
        ('要先定的', SUM.F_L, SUM.GOLD),
        ('先出整屏概念图给你挑氛围，定了再拆成素材。', SUM.F_S, SUM.GOLD),
        ('这会动到规范里「暖色只给热量、锻造室地板是冷色」那条。', SUM.F_S, SUM.GOLD),
        ('分层、视差、不被压黑，要主线改代码。', SUM.F_S, SUM.GOLD),
    ):
        S.text(t, f, c, x=xr, dy=4)
    S.y = max(S.y, y + 720 + 14)
    out = S.render()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)
    print('→', OUT.relative_to(ROOT), out.size)


if __name__ == '__main__':
    main()
