"""教学关目标头顶上下跳的箭头 ui_tut_target_arrow（2026-12-01 主线派活）。
Jacky：教学关只告诉玩家在教什么、没告诉他们要做什么，很多人不知道要去碰旗、去砍稻草人 → 木牌直接写要做的事 + 场地里的目标头上加一个上下跳的箭头
（转向那一步在现在要去的红旗上方，攻击那一步在每个还站着的稻草人头上）。

朝下的箭头，箭尖朝目标；浮在空中的 UI，1 格纯黑外轮廓；约 9–13 宽、12–16 高，游戏里 2 倍；单帧（上下跳是代码做的）；
锚点 = 底边中点 = 箭尖。先出几种颜色放到沙地 + 红旗 / 稻草人上给 Jacky 挑。

    python tools/art/px_tut_arrow.py gen <色> [种子]     → raw/art/pixellab/production/tut_arrow/<色>_<种子>/NN.png + _contact.png
    python tools/art/px_tut_arrow.py sheet 色=文件 ...    → 候选放到红旗、稻草人头上（游戏大小 ×2）拼样图
    python tools/art/px_tut_arrow.py export <文件>        → 定稿：裁外框、锁纯黑描边、质检、进 public + manifest
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_tut_bench as TB  # noqa: E402

ROOT = TB.ROOT
ASSETS = TB.ASSETS
PX = TB.PX
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'tut_arrow'

SHAPE = ('A small bold game UI arrow pointing straight down, used as a bouncing marker above a target: a wide triangular arrow head with '
         'its sharp tip at the bottom centre and a short thick square shaft on top, perfectly symmetric left and right, ')
TAIL = ('a clean 1-pixel pure black outline around the whole arrow, simple flat shading with one highlight edge on the upper left. '
        'Nothing else, transparent background, pixel art')
# 颜色：和木牌、白粉、键帽一套的暖色。红旗是红的、沙地是橙的、稻草人是草黄，三样上都要跳出来
COLORS = {
    'cream': ('cream-white like the keyboard keycap in the style reference, with light tan shading and a pale highlight, ',
              ['#000000', '#fbf3dc', '#efe3c8', '#e2d0a6', '#c9b38a']),
    'gold': ('bright warm gold like polished brass, with a pale yellow highlight and darker amber shading, ',
             ['#000000', '#fff1b8', '#ffd878', '#f4b446', '#b07a2e']),
    'duo': ('a cream-white body with a bright warm gold inner rim along its edges just inside the black outline, ',
            ['#000000', '#fbf3dc', '#efe3c8', '#e2d0a6', '#ffd878', '#d99a3a']),
}


def gen(color, seed='9801'):
    desc_c, pal = COLORS[color]
    st = Image.open(PX / 'ui_tut_key_w.png').convert('RGBA').crop((0, 0, 15, 20))
    body = {'description': SHAPE + desc_c + TAIL, 'image_size': {'width': 16, 'height': 16}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': {'type': 'base64', 'base64': TB.b64(st)}, 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': False, 'shading': True},
            'target_palette': {'colors': pal, 'name': color}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('没出成：' + json.dumps(res, ensure_ascii=False)[:400])
    imgs = (res.get('last_response') or {}).get('images') or []
    P.log_usage('/generate-image-v2', {'name': color, 'seed': int(seed), 'job': jid}, {}, '教学关目标箭头')
    TB.save_all(imgs, OUT / f'{color}_{seed}')
    print(color, seed, len(imgs), '张，花了', round(before - P.generations_left(), 2), '次，余额', round(P.generations_left(), 1), flush=True)


def qc_folder(folder):
    """一批候选逐张质检 + 量尺寸、看左右对不对称，列出过关的"""
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    ok = []
    for f in sorted((OUT / folder).glob('[0-9][0-9].png')):
        im = TB.black_rim(TB._bin(Image.open(f)))
        bb = im.getbbox()
        if not bb:
            continue
        im = im.crop(bb)
        r, _ = Q.check(im)
        a = np.asarray(im)[..., 3] > 0
        sym = (a == a[:, ::-1]).mean()
        good = not (r['small_holes'] or r['strays'] or r['parts'] or r['no_outline']) and sym > 0.97 and im.width <= 13
        if good:
            ok.append((f.stem, im.size, round(float(sym), 3)))
    print(folder, '过关', len(ok), ok[:20])
    return ok


def _sprite(eid, frame=0):
    e = TB.json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))
    e = next(x for x in e['assets'] if x['id'] == eid)
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    w, h = e['frameWidth'], e['frameHeight']
    im = sh.crop((frame * w, 0, frame * w + w, h))
    s = e['displayHeight'] / h
    return im.resize((round(w * s), round(h * s)), Image.NEAREST), e['origin']


def _top(im):
    """贴图框顶到实际最上面一格有多远（屏幕像素）：稻草人框顶上空 48、红旗空 14，代码现在按框顶算，箭头会飘得太高"""
    a = np.asarray(im)[..., 3] > 0
    return int(np.nonzero(a.any(1))[0].min())


def scene(arrow, size=(200, 110), crop=(560, 760)):
    """练武场沙地原图裁一块放大 2 倍；左边一面红旗、右边两个稻草人，照代码的算法把箭头放在贴图框顶上 gap 处（不跳的那一帧）"""
    S = 2
    g = Image.open(TB.YARD).convert('RGBA').crop((crop[0], crop[1], crop[0] + size[0], crop[1] + size[1]))
    W, H = size[0] * S, size[1] * S
    im = g.resize((W, H), Image.NEAREST)
    gap = 6
    ar = arrow.resize((arrow.width * S, arrow.height * S), Image.NEAREST)
    cx = (arrow.width - 1) // 2
    spots = []
    flag, fo = _sprite('village_px_tut_flag', 2)
    for (x, y) in ((86, 180),):
        x0, y0 = round(x - flag.width * fo[0]), round(y - flag.height * fo[1])
        im.alpha_composite(flag, (x0, y0))
        spots.append((x, y0 + _top(flag)))
    dummy, do = _sprite('enemy_px_dummy', 0)
    for (x, y) in ((236, 196), (330, 186)):
        x0, y0 = round(x - dummy.width * do[0]), round(y - dummy.height * do[1])
        im.alpha_composite(dummy, (x0, y0))
        spots.append((x, y0 + _top(dummy)))
    for x, top in spots:
        tip = top - gap
        im.alpha_composite(ar, (x - cx * S, tip - ar.height))
    return im


def sheet(*picks):
    from PIL import ImageDraw
    labels = {'A': 'A 奶白箭头（和键帽、白粉同色，边上一点金）', 'B': 'B 亮金箭头（和木牌、键帽亮起来的黄铜同色）', 'C': 'C 亮金双 V（两道折角往下指）'}
    rows = []
    for pk in picks:
        lab, f = pk.split('=', 1)
        a = TB.black_rim(TB._bin(Image.open(OUT / f)))
        a = a.crop(a.getbbox())
        rows.append((labels.get(lab, lab), a))
    Z = 2
    pics = [scene(a) for _, a in rows]
    pw, ph = pics[0].size
    W = 40 + pw * Z + 50 + 200
    out = Image.new('RGB', (W, 150 + len(rows) * (ph * Z + 80)), (22, 20, 26))
    d = ImageDraw.Draw(out)
    F = TB._font
    d.text((20, 16), '教学关目标头顶上下跳的箭头：三个样子', font=F(40), fill=(245, 232, 200))
    d.text((20, 74), '左 = 红旗（转向那一步），右 = 稻草人（攻击那一步）；练武场沙地原图，游戏里的大小再放大 2 倍。', font=F(22), fill=(180, 176, 168))
    d.text((20, 104), '箭尖放在实际头顶上 6 像素（会请主线照这个改）；上下跳是代码做的，这是不跳的一帧。右边放大 10 倍。', font=F(22), fill=(180, 176, 168))
    y = 150
    for (lab, a), pc in zip(rows, pics):
        d.text((20, y), f'{lab}（{a.width}×{a.height} 美术像素）', font=F(32), fill=(255, 200, 61))
        y += 50
        out.paste(pc.resize((pw * Z, ph * Z), Image.NEAREST).convert('RGB'), (40, y))
        bg = Image.new('RGBA', a.size, (214, 140, 64, 255))
        bg.alpha_composite(a)
        out.paste(bg.resize((a.width * 10, a.height * 10), Image.NEAREST).convert('RGB'), (40 + pw * Z + 50, y + 20))
        y += ph * Z + 30
    dst = ROOT / 'review' / '美术样张' / '教学关' / '目标箭头_三个样子.png'
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)


PICK = 'gold_9801/24.png'     # Jacky 看了三个样子说「B」= 亮金箭头


def export(pick=PICK):
    """定稿：裁外框 + 外圈近黑锁成纯黑（只换颜色、不动形状），质检，进 public + manifest。锚点底边中点 = 箭尖"""
    import px_kit as K
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    im = TB.black_rim(TB._bin(Image.open(OUT / pick)))
    im = im.crop(im.getbbox())
    r, _ = Q.check(im)
    bad = {k: r[k] for k in ('small_holes', 'strays', 'parts', 'no_outline') if r[k]}
    if bad:
        raise SystemExit(f'质检没过：{bad}')
    a = np.asarray(im)[..., 3] > 0
    if not (a == a[:, ::-1]).all():
        raise SystemExit('左右不对称')
    tip = np.nonzero(a[-1])[0]
    dst = PX / 'ui_tut_target_arrow.png'
    im.save(dst, optimize=True)
    K.set_entries([{
        'id': 'ui_tut_target_arrow', 'type': 'image', 'path': 'art/ui/px/ui_tut_target_arrow.png', 'width': im.width, 'height': im.height,
        'displayHeight': im.height * 2, 'pixelArt': True, 'status': 'sample', 'origin': [0.5, 1],
        'note': ('教学关目标头顶上下跳的箭头（2026-12-01；Jacky：教学关只告诉玩家在教什么、没告诉要做什么 → 目标头上加跳的箭头；'
                 '三个样子里选「B」= 亮金箭头）。朝下，亮金（和木牌、键帽亮起来的黄铜同色），1 格纯黑外轮廓，左右对称；'
                 f'箭尖是最底下一行正中的 {len(tip)} 格，锚点 = 底边中点 = 箭尖。单帧，上下跳是代码做的。'
                 'PixelLab generate-image-v2（键帽当画法参考、锁黄铜色板），tools/art/px_tut_arrow.py。')}])
    print('→', dst.relative_to(ROOT), im.size, '箭尖', tip.tolist(), '质检全过')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'gen':
        gen(*sys.argv[2:])
    elif cmd == 'qc':
        qc_folder(sys.argv[2])
    elif cmd == 'export':
        export(*sys.argv[2:])
    elif cmd == 'sheet':
        sheet(*sys.argv[2:])
    else:
        print(__doc__)
