"""蒸汽朋克界面样图的「会动的地方」标注（2026-11-26）。只读压过像素的样图，另存一份 _标注版，不改样图本身。

    python tools/art/hud_steampunk_annotate.py

坐标按 Codex 原图（1672×941）量的，画的时候换算到压像素后的 1280×720。
标注：转的东西 = 带箭头的弧线（标转向）；上下抽 / 来回推 = 双箭头；冒汽、火口、指针、炉排、5 颗灯 = 引线 + 小字。
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / 'review' / '美术样张' / '蒸汽朋克界面样图'
K = 1280 / 1672
FONT = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 15)
FONT_T = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 20)
CYAN = (64, 232, 255)
FIRE = (255, 150, 60)

# (类型, 目标点 x, y, [半径 / 长度], 方向, 标签, 标签位置 x, y)；类型：cw / ccw = 转圈，ud = 上下，lr = 左右，pt = 只点一下
SPEC = {
    '方向1_锅炉剑': dict(
        title='方向 1「锅炉剑」：剑格上装一台小锅炉，侧面双活塞带飞轮；连击是一台蒸汽锤砸铁砧',
        motion='动法：两根活塞交替上下抽、带着飞轮顺时针转（档位越高越快）；压力表指针随热量抖；炉排透火越热越亮；快过热时安全阀喷汽。连击每加一，汽锤砸一下铁砧、溅火星。',
        marks=[
            ('ud', 130, 655, 28, 0, '双活塞交替上下抽', 20, 545),
            ('ud', 190, 655, 28, 0, None, 0, 0),
            ('cw', 145, 755, 52, 0, '飞轮顺时针转（曲柄连着活塞），档位越高越快', 10, 905),
            ('pt', 330, 532, 0, 0, '火口：留给代码画火', 395, 498),
            ('pt', 232, 512, 0, 0, '安全阀：快过热时喷汽', 80, 470),
            ('pt', 455, 690, 0, 0, '压力表指针 = 热量（会抖）', 520, 640),
            ('pt', 345, 772, 0, 0, '炉排透火：越热越亮、火苗跳', 520, 730),
            ('pt', 450, 850, 0, 0, '5 颗档位灯（一条直线）', 560, 905),
            ('ud', 1440, 168, 22, 0, '汽锤：每次命中往下砸一下铁砧', 1120, 330),
            ('cw', 1512, 100, 26, 0, '齿轮咬合转', 1560, 20),
            ('pt', 1300, 80, 0, 0, '阀门喷汽', 1130, 60),
        ]),
    '方向2_横梁蒸汽机': dict(
        title='方向 2「横梁蒸汽机」：一根横梁在立柱上来回摆，一头接汽缸、一头带飞轮，顶上飞球调速器；连击是黄铜压力罐 + 汽笛',
        motion='动法：汽缸活塞上下推，横梁像跷跷板来回摆，连杆带飞轮转；顶上调速器档位越高转越快、两颗球越张开；热量 = 数字上面那圈灯。连击时两侧活塞来回推，到 25 / 50 / 100… 汽笛鸣一声、喷一大团汽。',
        marks=[
            ('ud', 170, 640, 26, 0, '横梁两头一上一下来回摆', 20, 545),
            ('ud', 505, 700, 26, 0, None, 0, 0),
            ('ud', 178, 735, 22, 0, '汽缸活塞上下推', 215, 905),
            ('cw', 348, 600, 40, 0, '飞球调速器：档位越高转越快、球越张开', 250, 488),
            ('cw', 512, 790, 70, 0, '飞轮转（横梁连杆带动）', 600, 700),
            ('pt', 268, 760, 0, 0, '热量灯一圈：亮几颗 = 多热', 20, 690),
            ('pt', 85, 705, 0, 0, '火口：留给代码画火', 20, 620),
            ('pt', 95, 855, 0, 0, '炉膛透火', 10, 905),
            ('pt', 480, 848, 0, 0, '5 颗档位灯（一条直线）', 470, 905),
            ('pt', 690, 805, 0, 0, '排汽口喷汽', 700, 760),
            ('lr', 1300, 185, 22, 0, '两侧活塞来回推', 1100, 250),
            ('lr', 1600, 185, 22, 0, None, 0, 0),
            ('pt', 1440, 45, 0, 0, '汽笛：连击到 25 / 50 / 100… 鸣一声喷汽', 1040, 20),
        ]),
    '方向3_熔炉火车头': dict(
        title='方向 3「熔炉火车头」：一台矮胖小机车，烟箱门上是数字，活塞杆带两只大驱动轮；连击是齿轮带着转的数字滚筒',
        motion='动法：活塞杆来回推、连杆带两只驱动轮逆时针转（档位越高越快），汽缸每推一下噗一团汽；压力表指针 = 热量；炉膛透火。连击每加一，数字滚筒往上翻一格（逐帧画的滚动），齿轮跟着跳一齿，两侧喷汽。',
        marks=[
            ('ccw', 385, 862, 42, 0, '驱动轮逆时针转，档位越高越快', 300, 905),
            ('ccw', 485, 862, 42, 0, None, 0, 0),
            ('lr', 575, 868, 26, 0, '活塞杆来回推，带连杆', 610, 905),
            ('pt', 590, 805, 0, 0, '汽缸：每推一下噗一团汽', 600, 760),
            ('pt', 188, 632, 0, 0, '火口：留给代码画火', 20, 590),
            ('pt', 430, 712, 0, 0, '压力表指针 = 热量（会抖）', 480, 640),
            ('pt', 75, 845, 0, 0, '炉膛透火', 10, 905),
            ('pt', 230, 890, 0, 0, '5 颗档位灯（一条直线）', 20, 860),
            ('pt', 1490, 135, 0, 0, '数字滚筒：加一就往上翻一格', 1070, 250),
            ('cw', 1345, 72, 28, 0, '齿轮跟着跳一齿', 1080, 20),
            ('lr', 1330, 152, 20, 0, '小活塞推一下', 1090, 190),
            ('pt', 1640, 128, 0, 0, '两侧喷汽', 1520, 300),
        ]),
}


def arrow_head(d, x, y, ang, size=8, col=CYAN):
    a1, a2 = ang + math.radians(150), ang - math.radians(150)
    d.polygon([(x, y), (x + size * math.cos(a1), y + size * math.sin(a1)), (x + size * math.cos(a2), y + size * math.sin(a2))], fill=col)


def line(d, pts, col=CYAN, w=2):
    d.line(pts, fill=(10, 10, 10), width=w + 2)
    d.line(pts, fill=col, width=w)


def draw_mark(d, kind, x, y, r):
    if kind in ('cw', 'ccw'):
        sgn = 1 if kind == 'cw' else -1
        a0, a1 = -60, 220
        pts = [(x + r * math.cos(math.radians(a0 + (a1 - a0) * t / 40) * 1), y + r * math.sin(math.radians(a0 + (a1 - a0) * t / 40))) for t in range(41)]
        if sgn < 0:
            pts = pts[::-1]
        line(d, pts)
        (xa, ya), (xb, yb) = pts[-2], pts[-1]
        arrow_head(d, xb, yb, math.atan2(yb - ya, xb - xa), 9)
    elif kind in ('ud', 'lr'):
        dx, dy = (0, r) if kind == 'ud' else (r, 0)
        line(d, [(x - dx, y - dy), (x + dx, y + dy)])
        arrow_head(d, x + dx, y + dy, math.atan2(dy, dx), 9)
        arrow_head(d, x - dx, y - dy, math.atan2(-dy, -dx), 9)
    else:
        d.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(10, 10, 10), width=4)
        d.ellipse([x - 5, y - 5, x + 5, y + 5], outline=CYAN, width=2)


def label(d, text, x, y, target=None):
    tb = d.textbbox((x, y), text, font=FONT)
    box = (tb[0] - 5, tb[1] - 3, tb[2] + 5, tb[3] + 3)
    if target is not None:
        cx = min(max(target[0], box[0]), box[2])
        cy = min(max(target[1], box[1]), box[3])
        line(d, [(cx, cy), target], w=1)
    d.rounded_rectangle(box, 4, fill=(12, 12, 16, 215), outline=CYAN)
    d.text((x, y), text, font=FONT, fill=(255, 255, 255))


def main():
    for name, sp in SPEC.items():
        im = Image.open(R / f'{name}.png').convert('RGBA')
        ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        for kind, x, y, r, _, text, lx, ly in sp['marks']:
            X, Y, Rr = x * K, y * K, r * K
            draw_mark(d, kind, X, Y, Rr)
            if text:
                label(d, text, lx * K, ly * K, (X, Y))
        im.alpha_composite(ov)
        # 顶上一条：这个方向是什么、怎么动
        W = im.width
        tmp = ImageDraw.Draw(Image.new('RGB', (10, 10)))
        lines, cur = [], ''
        for ch in sp['motion']:                                  # 按宽度逐字换行
            if tmp.textlength(cur + ch, font=FONT) > W - 24:
                lines.append(cur)
                cur = ''
            cur += ch
        lines.append(cur)
        bh = 40 + 21 * len(lines) + 6
        bar = Image.new('RGBA', (W, bh), (12, 12, 16, 235))
        bd = ImageDraw.Draw(bar)
        bd.text((12, 6), sp['title'], font=FONT_T, fill=(255, 230, 170))
        for i, ln in enumerate(lines):
            bd.text((12, 40 + 21 * i), ln, font=FONT, fill=(230, 230, 230))
        out = Image.new('RGBA', (W, im.height + bh), (0, 0, 0, 255))
        out.paste(bar, (0, 0))
        out.paste(im, (0, bh))
        out.convert('RGB').save(R / f'{name}_标注版.png')
        print(name)


if __name__ == '__main__':
    main()
