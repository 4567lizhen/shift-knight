"""
左下角档位表「锅炉核心」放大到 1.25 倍（2026-11-27 Jacky 选了布局预览 docs/调研/界面协调/布局_调整后.png：「档位 UI 稍微放大一点」）。
不拉伸原图：现在游戏里那几张精灵表按 1.25 倍放大成起始帧，PixelLab 照原图（参考图）在新尺寸上重画；过渡帧用新关键帧重新补间。
沿用 tools/gauge_boiler.py 的函数，只换目录、画布和参考图。

    python tools/gauge_big.py prep                         起始帧 → docs/调研/换挡表核心样图/放大1.25/起始帧/
    python tools/gauge_big.py px <boiler|blade|digit> <帧,帧,…> <轮次> [seed]    PixelLab 重画一批（≤128 格一次 3 帧，数字一次全出）
    python tools/gauge_big.py pack <锅炉 6 个轮次> <剑身 6 个轮次>   例：pack r1,r1,r1,r2,r2,r2 r3,r3,r3,r4,r4,r4
    python tools/gauge_big.py digits <轮次>                 数字：8 张整的（1–5、两把锁、0）+ 代码拼 4 张滚动帧 → 精灵表
    python tools/gauge_big.py interp <boiler|blade> <a> <b> [seed]   新关键帧之间补过渡帧
    python tools/gauge_big.py pack_trans                    过渡帧拼表（每段 2 张）
    python tools/gauge_big.py coords                        量新图上的坐标（光点座、数字窗……），打出来抄进 src/data/hud.ts

原图先备份在 放大1.25/旧/（公开目录里的会被换掉）。PixelLab 的钥匙只从环境变量读（tools/art/pixellab.py），不打印。
"""
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools' / 'art'))
import gauge_boiler as G  # noqa: E402

F = 1.25
PAD = 4
OLD_BOILER = (76, 80)
OLD_BLADE = (96, 32)
# 锅炉旧帧上面 16 行全空（所有关键帧和过渡帧最高到第 18 行），先裁掉再放大
BOILER_TOP = 16
G.DIR = ROOT / 'docs' / '调研' / '换挡表核心样图' / '放大1.25'
G.INIT = G.DIR / '起始帧'
OLD = G.DIR / '旧'
PUB = G.PUB
BOILER_CANVAS = (round(OLD_BOILER[0] * F) + PAD * 2, round((OLD_BOILER[1] - BOILER_TOP) * F) + PAD * 2)
BLADE_CANVAS = (round(OLD_BLADE[0] * F) + PAD * 2, round(OLD_BLADE[1] * F) + PAD * 2)
G.BOILER_CANVAS = BOILER_CANVAS
G.BLADE_CANVAS = BLADE_CANVAS
G.TRANS = G.DIR / 'pixellab' / 'transition'
G.SHEETS = {'boiler': ('hud_boiler.png', BOILER_CANVAS), 'blade': ('hud_boiler_blade.png', BLADE_CANVAS)}
# 数字：13×17 → 16×21，画布要 ≥ 32 高
DIGIT_OLD = (13, 17)
DIGIT = (round(DIGIT_OLD[0] * F), round(DIGIT_OLD[1] * F))
DIGIT_CANVAS = (32, 32)
# 数字精灵表的 12 帧：1、1→2、2、2→3、3、3→4、4、4→5、5、红锁、白锁、0。整的那 8 张让 PixelLab 画，滚动帧用代码拼
DIGIT_WHOLE = [0, 2, 4, 6, 8, 9, 10, 11]
G.DESC['digit'] = ('Crisp native pixel art of one big chunky cream-yellow number glyph (or a small padlock icon) with a dark brown 1-pixel outline and a darker shadow edge, '
                   'exactly the same shape, style and colors as the input image, just cleaner. Hard pixel edges, no blur, no stray pixels. Transparent background.')

# 参考图：每层用现在游戏里那一层（整张精灵表，≤ 512 宽），照它的画风、颜色重画
REF = {'boiler': OLD / 'hud_boiler.png', 'blade': OLD / 'hud_boiler_blade_ref.png', 'digit': OLD / 'hud_gauge_digit.png'}


_sockets = G.sockets


def sockets(im: Image.Image):
    """同 gauge_boiler.sockets，但剑身左端不一定从第 0 列开始（新画布四周留了边、PixelLab 也会左右挪几格）：先挪到最左那列再量，量完挪回来"""
    bb = im.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox()
    x0 = bb[0] if bb else 0
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
    sh.alpha_composite(im.crop((x0, 0, im.width, im.height)), (0, 0))
    cy, so = _sockets(sh)
    return cy, [(a + x0, b, c + x0, d) for a, b, c, d in so]


G.sockets = sockets


def backup():
    OLD.mkdir(parents=True, exist_ok=True)
    for n in ('hud_boiler.png', 'hud_boiler_blade.png', 'hud_boiler_shift.png', 'hud_boiler_blade_shift.png', 'hud_gauge_digit.png'):
        if not (OLD / n).exists():
            shutil.copy(PUB / n, OLD / n)
    ref = OLD / 'hud_boiler_blade_ref.png'
    if not ref.exists():
        # 剑身表 576 宽超过参考图上限 512：用第 1–5 档那 5 帧
        sh = Image.open(OLD / 'hud_boiler_blade.png')
        sh.crop((OLD_BLADE[0], 0, OLD_BLADE[0] * 6, OLD_BLADE[1])).save(ref)


def frame(sheet: Image.Image, i: int, w: int, h: int) -> Image.Image:
    return sheet.crop((i * w, 0, (i + 1) * w, h))


def up(im: Image.Image, f: float = F) -> Image.Image:
    """放大成起始帧（按面积取色，alpha 过半算实心；只当起始帧，PixelLab 会重画）"""
    return G.shrink(im, f)


def prep():
    backup()
    G.INIT.mkdir(parents=True, exist_ok=True)
    sb = Image.open(OLD / 'hud_boiler.png').convert('RGBA')
    ss = Image.open(OLD / 'hud_boiler_blade.png').convert('RGBA')
    sd = Image.open(OLD / 'hud_gauge_digit.png').convert('RGBA')
    for i in range(6):
        b = frame(sb, i, *OLD_BOILER).crop((0, BOILER_TOP, OLD_BOILER[0], OLD_BOILER[1]))
        c = Image.new('RGBA', BOILER_CANVAS, (0, 0, 0, 0))
        c.alpha_composite(up(b), (PAD, PAD))
        c.save(G.INIT / f'boiler_{i}.png')
        c = Image.new('RGBA', BLADE_CANVAS, (0, 0, 0, 0))
        c.alpha_composite(up(frame(ss, i, *OLD_BLADE)), (PAD, PAD))
        c.save(G.INIT / f'blade_{i}.png')
    for i in DIGIT_WHOLE:
        d = up(frame(sd, i, *DIGIT_OLD))
        c = Image.new('RGBA', DIGIT_CANVAS, (0, 0, 0, 0))
        c.alpha_composite(d, ((DIGIT_CANVAS[0] - d.width) // 2, (DIGIT_CANVAS[1] - d.height) // 2))
        c.save(G.INIT / f'digit_{i}.png')
    print('canvas boiler', BOILER_CANVAS, 'blade', BLADE_CANVAS, 'digit', DIGIT_CANVAS, '→', G.INIT)


def px(layer: str, frames: list[int], rnd: str, seed: int = 7300):
    G.STYLE_REF = REF[layer]
    G.px(layer, frames, rnd, seed=seed)


# 剑身每帧按光点座对齐：第一个座的左边对到 SOCK_AT[0]、5 个座里最高的顶边对到 SOCK_AT[1]（PixelLab 画的座有 4 高也有 5 高，代码统一盖 5×5）
SOCK_AT = (13, 21)


def pack(boiler_src: list[str], blade_src: list[str]):
    G.pack(boiler_src, blade_src)
    sw, sh = BLADE_CANVAS
    S = Image.new('RGBA', (sw * 6, sh), (0, 0, 0, 0))
    socks = []
    for i, rnd in enumerate(blade_src):
        im = Image.open(G.DIR / 'pixellab' / rnd / f'blade_{i}.png').convert('RGBA')
        _, so = sockets(im)
        assert len(so) == 5, (i, so)
        dx, dy = SOCK_AT[0] - so[0][0], SOCK_AT[1] - min(q[1] for q in so)
        fr = Image.new('RGBA', (sw, sh), (0, 0, 0, 0))
        fr.paste(im, (dx, dy), im)
        S.alpha_composite(fr, (i * sw, 0))
        socks.append([[a + dx, b + dy, c + dx, d + dy] for a, b, c, d in so])
        print(f'剑身 {i}（{rnd}）按光点座挪 ({dx}, {dy})：{socks[-1]}')
    S.save(PUB / 'hud_boiler_blade.png')
    (G.DIR / 'sockets.json').write_text(json.dumps(socks), encoding='utf-8')


def digits(rnd: str):
    """整的 8 张（PixelLab）裁成 DIGIT 大小（按字形包围盒居中），滚动帧 = 上半截下一个数字 + 下半截上一个数字（照旧表的做法）"""
    src = G.DIR / 'pixellab' / rnd
    w, h = DIGIT
    whole = {}
    for i in DIGIT_WHOLE:
        im = Image.open(src / f'digit_{i}.png').convert('RGBA')
        bb = im.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox()
        g = im.crop(bb)
        c = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        c.alpha_composite(g, ((w - g.width) // 2, (h - g.height) // 2))
        whole[i] = c
    old = Image.open(OLD / 'hud_gauge_digit.png').convert('RGBA')
    sheet = Image.new('RGBA', (w * 12, h), (0, 0, 0, 0))
    for i in range(12):
        if i in whole:
            im = whole[i]
        else:
            # 旧表的滚动帧：看它上下各留了几行来自哪个数字（按旧帧里中间那条空行分），按比例拼
            prev, nxt = whole[i - 1], whole[i + 1]
            of = frame(old, i, *DIGIT_OLD)
            a = of.split()[3]
            rows = [any(a.getpixel((x, y)) >= 128 for x in range(DIGIT_OLD[0])) for y in range(DIGIT_OLD[1])]
            gap = next((y for y in range(2, DIGIT_OLD[1] - 2) if not rows[y]), DIGIT_OLD[1] // 2)
            cut = round(gap * F)
            im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            # 上面露出下一个数字的下半截，下面露出上一个数字的上半截（往上滚）
            im.alpha_composite(nxt.crop((0, h - cut, w, h)), (0, 0))
            im.alpha_composite(prev.crop((0, 0, w, h - cut - 1)), (0, cut + 1))
        sheet.alpha_composite(im, (i * w, 0))
    sheet.save(PUB / 'hud_gauge_digit.png')
    sheet.resize((sheet.width * 6, h * 6), Image.NEAREST).save(G.DIR / 'digit_x6.png')
    print(PUB / 'hud_gauge_digit.png', sheet.size)


def coords():
    """新图上的坐标：光点座（剑身帧里）、数字窗（锅炉帧里最大的那块深色）、旧坐标换算参考"""
    sb = Image.open(PUB / 'hud_boiler.png').convert('RGBA')
    ss = Image.open(PUB / 'hud_boiler_blade.png').convert('RGBA')
    bw, bh = BOILER_CANVAS
    sw, sh = BLADE_CANVAS
    for i in range(6):
        cy, so = G.sockets(frame(ss, i, sw, sh))
        print('blade', i, 'cy', cy, 'sockets', so)
    old = lambda x, y: (round(x * F + PAD, 1), round((y - BOILER_TOP) * F + PAD, 1))
    print('旧锅炉坐标 → 新（只作参考，新图要实看）：blade', old(65, 39), 'digit', old(37, 35), 'heat top/bottom', old(0, 21)[1], old(0, 80)[1],
          'heat left', old(16, 0)[0], 'chimneys', old(36, 21), old(50, 21), 'steam', old(8, 6), 'lock', old(16, 14),
          'muzzle4', old(146, 44), 'muzzle5', old(147, 39), old(147, 48))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[0] == 'prep':
        prep()
    elif a[0] == 'px':
        px(a[1], [int(v) for v in a[2].split(',')], a[3], *(int(v) for v in a[4:5]))
    elif a[0] == 'pack':
        pack(a[1].split(','), a[2].split(','))
    elif a[0] == 'digits':
        digits(a[1])
    elif a[0] == 'interp':
        G.interp(a[1], int(a[2]), int(a[3]), *(int(v) for v in a[4:6]))
    elif a[0] == 'pack_trans':
        # 例：pack_trans '{"0":"","1":""}' '{"3":"_p96"}'（键 = 第几段，值 = 文件名标签）
        keys = lambda d: {int(k): v for k, v in d.items()}
        G.pack_trans(keys(json.loads(a[1])) if len(a) > 1 else {}, keys(json.loads(a[2])) if len(a) > 2 else {})
    elif a[0] == 'coords':
        coords()
