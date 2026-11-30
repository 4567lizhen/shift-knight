"""第二关：铁水海上的平台要不要墙（2026-11-29 Jacky：「既然我们四周都是空荡荡的，那需要墙干什么呢？……我们这是一个沿江海上的平台，请问这样的平台需要墙吗？」）。

同三个位置、三种做法，都是真游戏截图（素材是正式的，摆法和光照是在浏览器里临时做的，代码没动）：
  有墙 = 现在的做法（北墙 + 墙顶上叠一排机器）   raw/art/scene/shots/forge_bgA4_nwall_*.png
  没墙 = 北边也只留护栏，四面都是铁水             raw/art/scene/shots/forge_nowall_*.png
  对岸 = 没墙，机器变成北边隔一道铁水的一座楼     raw/art/scene/shots/forge_across_*.png

    python tools/art/forge_nowall_sheet.py   → review/美术样张/背景/第二关_要不要墙.png
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots'
OUT = ROOT / 'review' / '美术样张' / '背景' / '第二关_要不要墙.png'


def main():
    S = SUM.Sheet()
    S.text('铁水海上的平台要不要墙：同三个位置、三种做法', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「我们这是一个沿江海上的平台，请问这样的平台需要墙吗？」 · 都是真游戏截图；摆法和光照是临时做的，代码没动', SUM.F_S, SUM.DIM)
    S.gap(12)
    w, h = 856, 482
    cols = [('有墙（现在的做法）', 'forge_bgA4_nwall_'), ('没墙：北边也只留护栏', 'forge_nowall_'), ('没墙，机器在对岸（隔一道铁水）', 'forge_across_')]
    rows = [('西翼北边', 'w'), ('北厅北边', 'n'), ('东翼北边 + 拐角', 'ne')]
    y = S.y
    for i, (lab, _) in enumerate(cols):
        S.items.append(('t', SUM.PAD + i * (w + 10), y, lab, SUM.F_L, SUM.GOLD if i == 1 else SUM.INK))
    S.y = y + SUM.F_L.size + 14
    for rlab, key in rows:
        S.text(rlab, SUM.F_S, SUM.DIM, dy=2)
        y = S.y
        for i, (_, pre) in enumerate(cols):
            p = SHOTS / f'{pre}{key}.png'
            if p.exists():
                S.items.append(('i', SUM.PAD + i * (w + 10), y, Image.open(p).convert('RGB').resize((w, h), Image.LANCZOS)))
        S.y = y + h + 12
    for t, c in (
        ('· 没墙那一列：四面都是护栏，护栏外就是铁水，一眼读得出是「海上的平台」，和东、南、西三面现在的样子是一套。', SUM.INK),
        ('· 没墙丢掉的：北墙上的炉口（原来北边最主要的暖光）、靠北墙时镜头往上抬的那一下、墙顶上那排机器。北边现在是被铁水照亮的。', SUM.INK),
        ('· 对岸那一列：楼放在北边 300 像素外，镜头够不着，只看得到它的地基和墩子；要看到楼上的机器，得把楼拉近（隔 100 左右）或者镜头多抬。', SUM.INK),
        ('· 截图里北边的铁水占了画面上面一大片，全屏的橙色比概念图 A 多；铁水上的大件、暗壳还可以再密一点来压。', SUM.INK),
    ):
        S.text(t, SUM.F_S, c, dy=4)
    out = S.render()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)
    print('→', OUT.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
