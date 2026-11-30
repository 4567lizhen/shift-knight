"""第二关地图外「A 为主，北墙用 B」：第一步（铁水垫底）在真游戏里的样子 + 接下来的素材清单。

2026-11-29 Jacky：「A 为主，北墙用 B」。
截图都是真游戏里截的（raw/art/scene/shots/forge_bgA_*.png、now_edge_forge_*.png）：铁水面是临时载进去的贴图，
光照是临时改的（地图外不压黑、边上加一排暖光），代码没动。做法写在共享笔记 `美术-2026-11-29-地图外铁水-交接.md`。

    python tools/art/forge_bg_a_sheet.py   → review/美术样张/背景/第二关_地图外A_第一步.png
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots'
OUT = ROOT / 'review' / '美术样张' / '背景' / '第二关_地图外A_第一步.png'

LIST = [  # 做的顺序, 内容, 大约的次数
    ('1 铁水面', '样张已出（上面截图里的就是）。再补几块暗壳、亮斑的散件，打破重复', 40),
    ('2 平台的边', '东、南、西三面，换掉现在那条墙顶：南边露出往下的侧面 + 底边亮线，三面的护栏，内外拐角，插进铁水的墩子', 120),
    ('3 泡在铁水里的大件', '半沉的大齿轮、粗管道、钢梁栈桥、带锅炉和吊坩埚的小平台，约 9 件；暗、只有朝铁水的一面亮，跟着镜头动得慢', 200),
    ('4 边上的小件', '小炉子、阀门、桩头，4–6 件，站在护栏边上把边线打碎', 30),
    ('5 北墙的机器墙（B）', '墙面一层 + 墙顶上面再叠一层挤满的机器（炉口、活塞、齿轮、锅炉）+ 最远一层暗红的剪影', 250),
    ('6 前景剪影', '吊链、管道弯头、横梁，只压画面边角', 60),
]


def main():
    S = SUM.Sheet()
    S.text('第二关地图外：第一步「铁水垫底」在真游戏里的样子', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「A 为主，北墙用 B」 · 都是真游戏截图；铁水是临时贴进去的、光照是临时改的，代码还没动', SUM.F_S, SUM.DIM)
    S.gap(14)
    xr = SUM.PAD + 1280 + SUM.GAP
    for la, lb, fa, fb in (('现在：东边', '垫上铁水以后：东边（同一个位置）', 'now_edge_forge_e.png', 'forge_bgA_A_step3_e.png'),
                           ('现在：南边', '垫上铁水以后：南边（同一个位置）', 'now_edge_forge_s.png', 'forge_bgA_A_step3_s.png')):
        y = S.y
        S.text(la, SUM.F_L, SUM.DIM)
        S.y = y
        S.text(lb, SUM.F_L, SUM.GOLD, x=xr)
        S.image(Image.open(SHOTS / fa).convert('RGB'), SUM.PAD, advance=False)
        S.image(Image.open(SHOTS / fb).convert('RGB'), xr)
        S.gap(6)
    y = S.y
    S.text('垫上铁水以后：东南角', SUM.F_L, SUM.GOLD)
    S.y = y
    S.text('这一步做了什么', SUM.F_L, SUM.INK, x=xr)
    y = S.y
    S.image(Image.open(SHOTS / 'forge_bgA_A_step3_corner.png').convert('RGB'), SUM.PAD, advance=False)
    for t, f, c in (
        ('1 铁水面垫在地板下面，跟着镜头动得比地板慢一点。', SUM.F_S, SUM.INK),
        ('2 地图外不让光照压黑（压到七成、偏暖）。', SUM.F_S, SUM.INK),
        ('3 沿东、南、西三面的边加一排暖光，地板靠边的地方被照暖了。', SUM.F_S, SUM.INK),
        ('地板本身没动，还是冷色的钢板——暖色在四周，骑士的灯还是最亮的。', SUM.F_S, SUM.INK),
        ('', SUM.F_S, SUM.INK),
        ('这几张图里还没有的', SUM.F_L, SUM.INK),
        ('· 平台的侧面和护栏：现在铁水和墙顶之间还是一条直线。', SUM.F_S, SUM.INK),
        ('· 泡在铁水里的大齿轮、管道、小平台：现在外面是空的一片。', SUM.F_S, SUM.INK),
        ('· 北墙的机器、前景的吊链、火星和热气。', SUM.F_S, SUM.INK),
        ('· 铁水还不会动（要接上第一关毒液用的那个液面着色器）。', SUM.F_S, SUM.INK),
        ('· 铁水面铺开看得出重复（每隔两百多像素一个暗斑），', SUM.F_S, SUM.INK),
        ('  等上面压了大件、加了散件再看够不够。', SUM.F_S, SUM.INK),
        ('', SUM.F_S, SUM.INK),
        ('要代码配合的', SUM.F_L, SUM.GOLD),
        ('这三步现在都是在浏览器里临时做的。要进游戏，', SUM.F_S, SUM.GOLD),
        ('得锻造室关卡会话 / 主线改代码；做法我写成交接了。', SUM.F_S, SUM.GOLD),
        ('墙外原来那圈暗地板和五台旧机器要去掉。', SUM.F_S, SUM.GOLD),
    ):
        S.text(t, f, c, x=xr, dy=4)
    S.y = max(S.y, y + 720 + 14)
    S.gap(8)

    S.text('接下来要出的素材（按做的顺序）', SUM.F_H, SUM.GOLD)
    for name, what, n in LIST:
        y = S.y
        S.text(name, SUM.F_L, SUM.INK)
        S.y = y
        S.text(what, SUM.F_S, SUM.INK, x=SUM.PAD + 470, dy=14)
        S.y = y
        S.text(f'约 {n} 次', SUM.F_S, SUM.DIM, x=SUM.W - SUM.PAD - 130, dy=14)
    S.text(f'合计约 {sum(n for *_, n in LIST)} 次 PixelLab（现在余 4608）。每做完一类先在真游戏里摆上看，过了自查再给你看。', SUM.F_S, SUM.GOLD)
    out = S.render()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)
    print('→', OUT.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
