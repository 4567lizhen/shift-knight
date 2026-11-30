"""第二关锻造室「地图边缘和地图外面」的整屏概念图（2026-11-29 Jacky：「可以，出概念图」；只出概念图，不拆素材）。

    python tools/art/forge_bg_concepts.py A B C     # → review/美术样张/背景/概念_<方向>_<名>.png（1280×720，裁成 16:9）

A 铁水湖上的钢平台（镜头靠东边）/ B 四面被机器围住、铁水渠从脚下过（镜头在东北角）/ C 吊在高炉竖井里的工作台（镜头靠南边）。
三张都把镜头放在地图边上，大约三分之一的画面在场地外面——要解决的就是「边缘怎么收、外面是什么」。
参考图：之前定过的锻造室概念图 1（北墙一排机器、暖光从四周来）+ 地牢目标画面 A3（画风、镜头、骑士和怪的大小）。
他这次的原话：「第二关的那种整体的基调是那种很混乱……周围全都是机器，然后脚下有铁水缓慢流过，就整体的话呈暖色调……氛围的话就需要背景前景去衬托」。
出图走 ~/.claude/scripts/codex-image.py --model gpt-6-astra（Codex 内置 image_gen，扣 ChatGPT 套餐额度）；失败不改走 API。
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'review' / '美术样张' / '背景'
CODEX = Path.home() / '.claude' / 'scripts' / 'codex-image.py'
REFS = [ROOT / 'review' / '美术样张' / '锻造室' / '概念_1_冷钢地热四周.png',
        ROOT / 'review' / '美术样张' / '目标画面' / '地牢A3_1_全像素.png']

COMMON = """Concept screenshot for level 2, THE FORGE, of "Shift Knight", a 2D top-down pixel-art survivor-style action game. Landscape 16:9.
Attached image 1 is the concept of this level that was approved earlier; attached image 2 is our approved in-game target screenshot of level 1 (the dungeon).
Keep EXACTLY their pixel-art style (chunky pixels, 1-pixel black outlines), camera (low three-quarter top-down view: the floor is seen from above, objects show their top and their front), character scale and crowd density: the white-haired knight with the brass mechanical mask (his face is never visible) and the glowing orange boiler backpack, slashing with a fiery blade, surrounded by a crowd of small MACHINE enemies: spiked roller wheels with one green eye, squat welder automatons with a torch arm, small hovering hook drones, ram carts. Only machines: no goblins, no animals. A few cyan energy orbs lie on the floor.

What this picture must solve: in the real game the walkable floor simply stops and everything outside it is flat black. This concept shows HOW THE EDGE OF THE MAP AND THE SPACE BEYOND IT LOOK. The camera is placed near an edge of the arena so that roughly one third of the picture lies outside the walkable floor. The knight fights on the floor part, not in the middle of the picture.

Mood of the level: chaotic, overwhelming heavy industry. Machines everywhere around the arena. Molten iron flows slowly under and around the floor. The whole picture reads WARM (deep reds, oranges, amber haze) and there is NO pure black area anywhere: the darkest shadows are deep red-brown.
Readability rule: the walkable floor itself stays the darkest, most neutral surface (dark blue-grey riveted steel plates), so that the knight, the enemies and the effects stand out on it; the knight's fire is the brightest, whitest-hot thing on screen. The surroundings are warm but lower in contrast and detail than the characters.
Depth, from far to near: (1) molten iron beyond or below the floor, slowly flowing; (2) a lower level of dim giant machinery lit only from the molten side; (3) the visible side face of the floor's edge with a glowing rim line at its bottom; (4) the walkable steel floor, with a few iron grates and open channels through which molten iron is visible underfoot; (5) an edge band of railings, low machines and steam vents standing along the edge, so the edge is never a clean straight line; (6) a few very dark foreground silhouettes (chains, beams, pipes) only in the corners of the frame, never covering the middle. Floating embers and heat haze.
World: the forge of a medieval mad mechanic: hand-forged iron, rivets, brass, brick furnaces, chains, cogwheels, bellows, crucibles. No modern industrial elements: NO yellow-and-black hazard stripes anywhere, no signs, no electric lamps, no screens.
No text, no letters, no numbers, no UI, no health bars, no frame."""

VARIANT = {
    'A': ('铁水湖上的钢平台', """VARIANT A - STEEL PLATFORM OVER A LAKE OF MOLTEN IRON: the arena is a big riveted steel platform standing on iron piers in a wide lake of slowly flowing molten iron. The camera is near the EAST edge: the right third of the picture is outside the platform. There we look past an iron railing and down the platform's riveted side face onto the glowing molten surface, out of which rise half-sunk giant cogwheels, girders and thick pipes, dim and lit only from below. Smaller satellite platforms out in the lake carry a boiler and a hanging crucible, joined to the main platform by pipes and narrow catwalks. Along the platform edge: railings, stubby furnaces, steam vents. In the top-left corner of the frame a dark foreground chain hangs across."""),
    'B': ('被机器围住_铁水渠过脚下', """VARIANT B - WALLED IN BY MACHINERY, MOLTEN CHANNELS UNDERFOOT: there is no open space outside. The arena is a pit completely surrounded by towering, crowded machinery built in tiers one above the other: brick furnaces with open glowing mouths, giant pistons, boilers, gear trains, bellows, pipes, cranes, all packed tight and receding upward into red-orange smoke. The camera is at the NORTH-EAST corner: the top third and the right quarter of the picture are these machine walls. Open channels cut across the steel floor and carry slow molten iron that pours in from spouts in the machine wall and drains away through iron grates; the molten iron is clearly visible underfoot. In the bottom-right corner a dark foreground pipe elbow intrudes into the frame."""),
    'C': ('吊在竖井里的工作台', """VARIANT C - A WORK DECK HANGING IN A BLAST-FURNACE SHAFT: the arena is a steel deck suspended by enormous chains inside a vast vertical shaft. The camera is near the SOUTH edge: the bottom third of the picture is beyond the deck. Past a broken railing we look straight down the shaft to a slow river of molten iron far below, crossed by lower catwalks, slowly turning giant cogwheels and hanging crucibles at several depths, each deeper layer dimmer and redder. Thick chains and a crane hook hang in the near foreground at the left and right edges of the frame as dark silhouettes. Sparks and embers rise from below. The north wall at the top of the picture is a row of furnaces and machines as in attached image 1."""),
}


def run(v, tag=''):
    name, body = VARIANT[v]
    text = COMMON + '\n\n' + body
    OUT.mkdir(parents=True, exist_ok=True)
    stem = f'概念_{v}_{name}{tag}'
    (OUT / f'{stem}.prompt.txt').write_text(text, encoding='utf-8')
    cmd = [sys.executable, str(CODEX), '--prompt', text, '--out-dir', str(OUT), '--name', f'{stem}_原图', '--size', '1536x1024', '--model', 'gpt-6-astra']
    for r in REFS:
        cmd += ['--ref', str(r)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    print(v, r.returncode, (r.stdout + r.stderr).strip()[-200:], flush=True)
    src = OUT / f'{stem}_原图.png'
    if src.exists():
        im = Image.open(src).convert('RGB')
        h = round(im.width * 9 / 16)
        top = (im.height - h) // 2
        im.crop((0, top, im.width, top + h)).resize((1280, 720), Image.LANCZOS).save(OUT / f'{stem}.png')
        print('→', (OUT / f'{stem}.png').relative_to(ROOT), flush=True)


def sheet():
    """三张概念图 + 现在的游戏截图拼成一张给 Jacky 挑（量过的数写在图上）。"""
    sys.path.insert(0, str(Path(__file__).parent))
    import px_scene_summary as SUM
    shots = ROOT / 'raw' / 'art' / 'scene' / 'shots'
    S = SUM.Sheet()
    S.text('第二关「地图边缘和地图外面」概念图：三个方向', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「可以，出概念图」 · 概念图只用来定氛围，不是游戏素材；三张都把镜头放在地图边上，约三分之一的画面在场地外', SUM.F_S, SUM.DIM)
    S.gap(14)
    xr = SUM.PAD + 1280 + SUM.GAP

    def img(v):
        return Image.open(OUT / f'概念_{v}_{VARIANT[v][0]}.png').convert('RGB')
    y = S.y
    S.text('A 铁水湖上的钢平台（镜头靠东边）', SUM.F_H, SUM.GOLD)
    S.y = y
    S.text('B 四面被机器围住，铁水渠从脚下过（镜头在东北角）', SUM.F_H, SUM.GOLD, x=xr)
    S.image(img('A'), SUM.PAD, advance=False)
    S.image(img('B'), xr)
    y = S.y
    for t in ('外面是一整片铁水，里面泡着大齿轮和粗管，远处有小平台吊着坩埚。',
              '边缘：护栏、小炉子、蒸汽口，平台的侧面往下露出来。',
              '一套东西就能管住所有的边；和「地板沉进铁水」的机关对得上。',
              '近黑 5%　暖色面积 54%'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    y2 = S.y
    S.y = y
    for t in ('外面没有空地：机器一层层往上堆，炉口、活塞、齿轮挤在一起。',
              '铁水从墙上的槽口流进地上的渠，再从格栅漏下去。',
              '三张里最乱、最挤；要画的机器也最多（四周全是）。',
              '近黑 6%　暖色面积 46%'):
        S.text(t, SUM.F_S, SUM.INK, x=xr, dy=4)
    S.y = max(S.y, y2) + 16

    y = S.y
    S.text('C 吊在高炉竖井里的工作台（镜头靠南边）', SUM.F_H, SUM.GOLD)
    S.y = y
    S.text('现在游戏里（真截图）：东边、南边', SUM.F_H, SUM.DIM, x=xr)
    y = S.y
    S.image(img('C'), SUM.PAD, advance=False)
    for i, fn in enumerate(('now_edge_forge_e.png', 'now_edge_forge_s.png')):
        S.image(Image.open(shots / fn).convert('RGB').resize((633, 356), Image.LANCZOS), xr + i * 647, advance=False)
    S.y = y + 356 + 14
    for t, f, c in (
        ('近黑 40% / 30%　暖色面积 13% / 11%　整屏亮度中位 7–8%（三张概念图是 25%）', SUM.F_S, SUM.DIM),
        ('', SUM.F_S, SUM.INK),
        ('三张都做到了的', SUM.F_L, SUM.INK),
        ('地图外没有纯黑；边线被一圈东西压住；前景只在画面边角；', SUM.F_S, SUM.INK),
        ('地板是全屏最暗最中性的，骑士的火最亮；脚下看得到铁水；没有黄黑警示条。', SUM.F_S, SUM.INK),
        ('', SUM.F_S, SUM.INK),
        ('要知道的', SUM.F_L, SUM.GOLD),
        ('· 概念图的镜头比游戏里斜（A、B 的边是斜着走的）。游戏里地图的边横平竖直，', SUM.F_S, SUM.GOLD),
        ('  落地时要按游戏的镜头重画；照的是氛围、层次和颜色。', SUM.F_S, SUM.GOLD),
        ('· 概念图整体比游戏里亮三倍多。要做到这样，光照不能再把地图外压黑，要主线配合。', SUM.F_S, SUM.GOLD),
        ('· C 里混进了三只蝙蝠，是出图把钩子无人机画错了，和场景无关。', SUM.F_S, SUM.DIM),
    ):
        S.text(t, f, c, x=xr, dy=4)
    S.y = max(S.y, y + 720 + 14)
    for t in ('场地吊在竖井里，南边断掉的栏杆外往下看：远处一条铁水河、栈桥、慢慢转的大齿轮、吊着的坩埚，一层比一层暗。',
              '三张里纵深最强；前景的吊钩和铁链也最重。北墙还是一排机器。　近黑 10%　暖色面积 49%'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    p = OUT / '第二关_概念图_三个方向.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:] == ['sheet']:
        sheet()
        raise SystemExit(0)
    args = sys.argv[1:]
    tag = ''
    if args and args[-1].startswith('_'):
        tag = args.pop()
    for v in args:
        run(v, tag)
