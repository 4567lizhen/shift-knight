"""锻造室五台机器搬进场地后「不融」：原因和办法（一张图说清楚，给 Jacky 定方向用）。

2026-11-29 Jacky：「现在这个视觉效果呈现的特别差，想个办法把它们融进地图里面」。
底图都是真游戏截图（raw/art/scene/shots/forge_inmap_*.png）：在浏览器里把 level.f.machines 临时挪到北墙内侧
（底边 = 墙脚 + 60，按脚底排前后），没改代码；_in_e 那张另外在脚下加了椭圆影子。

用法：python tools/art/px_mach_blend.py        → review/美术样张/俯角普查/机器融进场地_原因和办法.png
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots'
OUT = ROOT / 'review' / '美术样张' / '俯角普查' / '机器融进场地_原因和办法.png'
RED, GREEN = (255, 96, 80), (120, 230, 140)

# 量出来的（屏幕像素，素材 2 倍显示）：墙面 142、墙顶 50；贴墙站（底边 = 墙脚 + 60）以后每台够到墙脚以上多高
WALL_FACE, CAP = 142, 50
REACH = [('零件架', 198 - 60), ('冲压机', 256 - 60), ('坩埚', 256 - 60), ('蒸汽泵', 272 - 60), ('锅炉塔', 294 - 60)]


def dashed(d, box, fill, width=3, dash=14, gap=9):
    x0, y0, x1, y1 = box
    for a, b, horiz in ((x0, x1, True), (y0, y1, False)):
        p = a
        while p < b:
            q = min(p + dash, b)
            if horiz:
                d.line((p, y0, q, y0), fill=fill, width=width)
                d.line((p, y1, q, y1), fill=fill, width=width)
            else:
                d.line((x0, p, x0, q), fill=fill, width=width)
                d.line((x1, p, x1, q), fill=fill, width=width)
            p += dash + gap


def tag(d, x, y, s, fill=SUM.GOLD, f=None):
    f = f or SUM.F_S
    w = d.textlength(s, font=f)
    d.rectangle((x - 6, y - 2, x + w + 6, y + f.size + 8), fill=(16, 14, 18))
    d.text((x, y), s, font=f, fill=fill)


def schematic():
    """办法的线框示意：画在一张没有机器的真截图上（墙脚 y=208，墙面顶 66，墙顶 16–66，炉口在 x≈565）。"""
    im = Image.open(SHOTS / 'forge_inmap_clean_e.png').convert('RGB')
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    foot, face_top, cap_top = 208, 66, 16
    mods = ((130, 360, '锅炉'), (700, 900, '坩埚'))
    for x0, x1, name in mods:
        d.rectangle((x0, face_top, x1, foot), fill=(255, 200, 61, 46))                 # 机身：嵌在墙面里
        d.rectangle((x0 - 14, foot, x1 + 14, foot + 46), fill=(120, 230, 140, 52))     # 底座：伸到地上一小截
        d.ellipse((x0 - 30, foot + 30, x1 + 30, foot + 62), fill=(0, 0, 0, 90))        # 接触影
    im = Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')
    d = ImageDraw.Draw(im)
    for x0, x1, name in mods:
        dashed(d, (x0, face_top, x1, foot), SUM.GOLD)
        dashed(d, (x0 - 14, foot, x1 + 14, foot + 46), GREEN)
        d.rectangle(((x0 + x1) // 2 - 12, cap_top - 14, (x0 + x1) // 2 + 12, face_top), outline=SUM.GOLD, width=3)   # 只有烟囱 / 细管可以冒出墙顶
        tag(d, x0 + 10, face_top + 44, name + '：机身嵌在墙面里')
        tag(d, x0 - 10, foot + 70, '底座伸到地上 + 接触影', GREEN)
    # 沿墙顶走的管：把机器和炉口连起来
    y = 40
    d.line((245, y, 520, y), fill=RED, width=5)
    d.line((612, y, 800, y), fill=RED, width=5)
    for x in (520, 612):
        d.line((x, y, x, 74), fill=RED, width=5)
    tag(d, 300, y + 8, '沿墙顶走管，接到炉口', RED)
    # 坩埚对着铁水槽
    d.line((800, foot + 46, 800, foot + 150), fill=RED, width=5)
    tag(d, 816, foot + 112, '坩埚对着铁水槽的源头', RED)
    tag(d, 20, 660, '线框示意，不是成品', SUM.INK, SUM.F_L)
    return im


def main():
    a = Image.open(SHOTS / 'forge_inmap_in_w.png').convert('RGB')
    b = Image.open(SHOTS / 'forge_inmap_in_e.png').convert('RGB')
    S = SUM.Sheet()
    S.text('机器搬进场地为什么不融：原因和办法', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「现在这个视觉效果呈现的特别差，想个办法把它们融进地图里面」', SUM.F_S, SUM.DIM)
    S.gap(14)

    S.text('一、直接搬进来是什么样', SUM.F_H, SUM.GOLD)
    S.text('两张都是真游戏截图：机器是在浏览器里临时挪到北墙内侧的（没改代码），打光、调色都是游戏里真实的。', SUM.F_S, SUM.DIM)
    y = S.y
    S.text('直接搬进来（西翼）', SUM.F_L, SUM.INK)
    S.y = y
    S.text('再补上脚下的影子（东翼）——不出新图，最多就到这样', SUM.F_L, SUM.INK, x=SUM.PAD + 1280 + SUM.GAP)
    boxes = [(952, 218, 1086, 332), (198, 436, 392, 528), (478, 436, 692, 528), (778, 302, 928, 468)]
    S.image(SUM.boxed(a, boxes, ['1', '2', '3', '4']), SUM.PAD, advance=False)
    S.image(b, SUM.PAD + 1280 + SUM.GAP)
    S.gap(10)

    S.text('二、为什么不融（左图里框出来的四处，放大）', SUM.F_H, SUM.GOLD)
    zs = [SUM.zoom(a, boxes[0], 3, '1 比墙还高'), SUM.zoom(a, boxes[1], 3, '2 斜着站'),
          SUM.zoom(a, boxes[2], 3, '3 没落地'), SUM.zoom(a, boxes[3], 2, '4 对照：炉口是融的')]
    x = SUM.PAD
    h = max(z.height for z in zs)
    for z in zs:
        S.image(z, x, advance=False)
        x += z.width + SUM.GAP
    S.y += h + 18
    reach = '、'.join('%s %d' % r for r in REACH)
    for t, c in (
        ('1 比墙还高。墙面 %d + 墙顶 %d = %d 像素；贴墙站以后够到的高度：%s。' % (WALL_FACE, CAP, WALL_FACE + CAP, reach), SUM.INK),
        ('   四台盖过了墙顶，头伸进墙外的黑里，墙反而像一道矮栏杆。唯一比墙面矮的零件架，也是五台里最不突兀的。', SUM.DIM),
        ('2 斜着站。这几台当初是按「墙后露个头」画的，朝向斜着（底座是菱形、斜线）；', SUM.INK),
        ('   可场地里的墙、炉口、地砖全是正对着的横平竖直——一个房间里两种朝向。圆的锅炉塔不吃这个亏，方的冲压机、坩埚最明显。', SUM.DIM),
        ('3 没落地。脚下没有地基、影子、油渍，地砖缝直接从底座下面穿过去。补了影子（右上那张）好一些，但 1 和 2 还在。', SUM.INK),
        ('4 没连上。等距排成一排，跟墙、炉口、蒸汽口、铁水槽都没关系，看不出它们是干什么的。', SUM.INK),
        ('对照：炉口为什么融——正对着、不高过墙、用的就是墙上的铁箍和砖、火光照在地上。它是「墙的一部分」。', SUM.GOLD),
    ):
        S.text(t, SUM.F_S, c, dy=4)
    S.gap(16)

    S.text('三、办法：把机器做成「墙的一部分」，照炉口的做法', SUM.F_H, SUM.GOLD)
    y = S.y
    S.image(schematic(), SUM.PAD, advance=False)
    xr = SUM.PAD + 1280 + SUM.GAP
    for t, f, c in (
        ('① 重画成正对着、嵌进北墙', SUM.F_L, SUM.INK),
        ('机身装在墙面里，不高过墙顶；只有烟囱、细管可以冒出去。', SUM.F_S, SUM.INK),
        ('用墙和炉口的图当画风参考，铁箍、砖、铆钉是同一套。', SUM.F_S, SUM.DIM),
        ('② 落地', SUM.F_L, SUM.INK),
        ('底座伸到地上一小截（铁板地基），带接触影；', SUM.F_S, SUM.INK),
        ('周围的油渍、煤堆直接烤进地板。', SUM.F_S, SUM.INK),
        ('③ 连起来', SUM.F_L, SUM.INK),
        ('沿墙顶走管，把机器接到旁边的炉口；', SUM.F_S, SUM.INK),
        ('坩埚对着铁水槽的源头，蒸汽泵接蒸汽口——机器有了用处。', SUM.F_S, SUM.INK),
        ('④ 不等距', SUM.F_L, SUM.INK),
        ('两个炉口之间放一组，配上已有的煤堆、箱子、铁砧。', SUM.F_S, SUM.INK),
        ('', SUM.F_S, SUM.INK),
        ('要花的：PixelLab 大约 150–250 次（现在余 4843）；', SUM.F_S, SUM.GOLD),
        ('摆位、管道怎么走要主线改代码。', SUM.F_S, SUM.GOLD),
        ('这等于把你之前选的「甲：斜着站」换成正对的画法，', SUM.F_S, SUM.GOLD),
        ('所以先问你，你点头再出图。', SUM.F_S, SUM.GOLD),
        ('', SUM.F_S, SUM.INK),
        ('不重画的话：只加影子和地基，便宜，', SUM.F_S, SUM.DIM),
        ('但「比墙高」和「斜着站」改不掉（右上那张的样子）。', SUM.F_S, SUM.DIM),
    ):
        S.text(t, f, c, x=xr, dy=4)
    S.y = max(S.y, y + 720 + 14)
    im = S.render()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    im.save(OUT, optimize=True)
    print('→', OUT.relative_to(ROOT), im.size)


if __name__ == '__main__':
    main()
