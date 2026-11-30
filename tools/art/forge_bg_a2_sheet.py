"""第二关地图外「A 为主，北墙用 B」第二步：平台的边（南边侧面 + 护栏、东西边护栏、墩子、转角柱）+ 铁水上的暗壳。

截图都是真游戏里截的（raw/art/scene/shots/forge_bgA2_*.png）：素材是正式导出的，摆法和光照是在浏览器里临时做的，代码没动。

    python tools/art/forge_bg_a2_sheet.py   → review/美术样张/背景/第二关_地图外A_第二步_平台的边.png
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots'
OUT = ROOT / 'review' / '美术样张' / '背景' / '第二关_地图外A_第二步_平台的边.png'
EDGE = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge_edge'


def main():
    S = SUM.Sheet()
    S.text('第二关地图外第二步：平台的边', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「A 为主，北墙用 B」「可以，接着出」 · 都是真游戏截图；素材是正式的，摆法和光照是临时做的，代码还没动', SUM.F_S, SUM.DIM)
    S.gap(14)
    xr = SUM.PAD + 1280 + SUM.GAP
    for la, lb, fa, fb in (('现在：南边', '加了平台的边：南边（同一个位置）', 'now_edge_forge_s.png', 'forge_bgA2_edge_s.png'),
                           ('加了平台的边：东南角', '加了平台的边：厅和厅之间围出来的铁水湾', 'forge_bgA2_edge_se.png', 'forge_bgA2_edge_inner.png')):
        y = S.y
        S.text(la, SUM.F_L, SUM.DIM if la.startswith('现在') else SUM.GOLD)
        S.y = y
        S.text(lb, SUM.F_L, SUM.GOLD, x=xr)
        S.image(Image.open(SHOTS / fa).convert('RGB'), SUM.PAD, advance=False)
        S.image(Image.open(SHOTS / fb).convert('RGB'), xr)
        S.gap(6)

    S.text('这一步出的素材（不打光，放大 3 倍）', SUM.F_H, SUM.GOLD)
    y = S.y
    sc = Image.open(EDGE / '_scene.png').convert('RGB')
    S.image(sc, SUM.PAD, advance=False)
    xt = SUM.PAD + sc.width + SUM.GAP
    for t, f, c in (
        ('南边', SUM.F_L, SUM.INK),
        ('· 平台往下露出来的侧面：压条 + 钢板 + 暗铁钢梁，底边一条被铁水照亮的亮线。', SUM.F_S, SUM.INK),
        ('· 护栏：暗铁方柱带小铜帽，上下两道横栏。', SUM.F_S, SUM.INK),
        ('· 墩子：插进铁水的铁柱，脚下一圈亮的涟漪。', SUM.F_S, SUM.INK),
        ('东、西边', SUM.F_L, SUM.INK),
        ('· 一条窄压条 + 竖着走的护栏。从上面看不到侧面，所以很细。', SUM.F_S, SUM.INK),
        ('转角柱：护栏拐弯的地方，一个大铜球。', SUM.F_S, SUM.INK),
        ('铁水上的暗壳：8 种，散着漂，用来打破铁水面的重复。', SUM.F_S, SUM.INK),
        ('', SUM.F_S, SUM.INK),
        ('要知道的', SUM.F_L, SUM.GOLD),
        ('· 东西边那条护栏不是单独出的图：单独出的四张都画成了钢板，没法用；', SUM.F_S, SUM.GOLD),
        ('  现在这条是从南边的侧面和护栏上切下来、转 90° 拼的（只切只转，没有画）。', SUM.F_S, SUM.GOLD),
        ('· 截图里地板还是旧的小方砖；新的大钢板在分支上，合进来以后地板会是左图那样。', SUM.F_S, SUM.GOLD),
        ('· 还没有：泡在铁水里的大件（正在出）、北墙的机器、前景、火星热气；铁水还不会动。', SUM.F_S, SUM.GOLD),
        ('· 东南西三面原来那条墙顶要换成这一套，要改代码；摆法写在交接里了。', SUM.F_S, SUM.GOLD),
    ):
        S.text(t, f, c, x=xt, dy=4)
    S.y = max(S.y, y + sc.height + 14)
    out = S.render()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)
    print('→', OUT.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
