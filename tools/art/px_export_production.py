"""量产素材导出：从 raw/art/pixellab/production/ 取挑好的原件，锁色板，出游戏用的图，写 manifest。

    python tools/art/px_export_production.py orb <原件名>              例：orb orb_1
    python tools/art/px_export_production.py debris <原件名> [块数]    例：debris debris_1 10
    python tools/art/px_export_production.py gate <原件名>
    python tools/art/px_export_production.py walls <原件名> ...        例：walls wall_a_0 wall_b_0 wall_c_0
    python tools/art/px_export_production.py sheet <输出.png>          把这批导出的图拼一张样张

规则同样板间（px_export_showroom.py）：原生像素、显示 2 倍、"pixelArt": true、锁色板、1 像素墨色外描边。
只读本地文件，不联网、不花次数。
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab_sheet as S  # noqa: E402
import px_export_showroom as X  # noqa: E402
import px_palette as PAL  # noqa: E402

RAW = X.ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'img'
ART = X.ART
SCALE = X.SCALE


def load(name):
    return Image.open(RAW / f'{name}.png').convert('RGBA')


def crop_to_content(im, pad=0):
    x0, y0, x1, y1 = S.bbox_of(im)
    out = Image.new('RGBA', (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), (0, 0, 0, 0))
    out.paste(im.crop((x0, y0, x1, y1)), (pad, pad))
    return out


def export_orb(name):
    """能量球：锁到 energy 色板，3 帧闪烁（原样 → 整体亮一级 → 原样），代码循环播。"""
    base = X.keep_main(PAL.snap(load(name), 'energy'))
    base = crop_to_content(base, pad=1)
    ramp = [PAL.rgb(h) for h in PAL.SPEC['energy']['orb']]
    a = np.asarray(base).copy()
    bright = a.copy()
    for i in range(len(ramp) - 1, 0, -1):          # 每个青色往亮一级挪（墨色描边不动）
        m = np.all(a[..., :3] == ramp[i - 1], axis=-1) & (a[..., 3] > 0)
        bright[m, :3] = ramp[i]
    frames = [base, Image.fromarray(bright, 'RGBA'), base]
    w, h = base.size
    strip = Image.new('RGBA', (w * len(frames), h))
    for i, f in enumerate(frames):
        strip.paste(f, (i * w, 0))
    (ART / 'fx' / 'px').mkdir(parents=True, exist_ok=True)
    strip.save(ART / 'fx' / 'px' / 'orb.png', optimize=True)
    e = {'id': 'orb', 'type': 'spritesheet', 'path': 'art/fx/px/orb.png', 'frameWidth': w, 'frameHeight': h,
         'frames': len(frames), 'fps': 6, 'displayHeight': h * SCALE, 'origin': [0.5, 0.5], 'pixelArt': True,
         'status': 'sample', 'note': f'能量球，球身约 {h - 2} 像素，3 帧闪烁（中间一帧亮一级）。只用青色，场上唯一的青'}
    X.upsert([e])
    return e


def export_debris(name, count=10):
    """击杀碎片：把一张散放的零件图按连通块切开，挑 6–10 像素大的块，每块一帧（12×12，居中）。"""
    im = PAL.snap(load(name), 'enemy')
    a = np.asarray(im)
    mask = (a[..., 3] > 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    pieces = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if 5 <= max(w, h) <= 11 and area >= 18:
            piece = np.zeros((h, w, 4), np.uint8)
            sub = a[y:y + h, x:x + w]
            m = lab[y:y + h, x:x + w] == i
            piece[m] = sub[m]
            pieces.append((area, Image.fromarray(piece, 'RGBA')))
    pieces.sort(key=lambda t: -t[0])
    chosen = [p for _, p in pieces[:count]]
    cell = 12
    strip = Image.new('RGBA', (cell * len(chosen), cell), (0, 0, 0, 0))
    for i, p in enumerate(chosen):
        p = X.ink_ring(p)
        strip.paste(p, (i * cell + (cell - p.width) // 2, (cell - p.height) // 2), p)
    (ART / 'fx' / 'px').mkdir(parents=True, exist_ok=True)
    strip.save(ART / 'fx' / 'px' / 'debris.png', optimize=True)
    sizes = [max(p.size) for p in chosen]
    e = {'id': 'vfx_px_debris', 'type': 'spritesheet', 'path': 'art/fx/px/debris.png', 'frameWidth': cell,
         'frameHeight': cell, 'frames': len(chosen), 'displayHeight': cell * SCALE, 'origin': [0.5, 0.5],
         'pixelArt': True, 'status': 'sample',
         'note': f'击杀碎片 {len(chosen)} 种（螺栓、螺母、小齿轮、铁片、弹簧），每帧一块，{min(sizes)}–{max(sizes)} 像素，'
                 f'冷钢色。代码随机挑帧往外飞，不是动画'}
    X.upsert([e])
    return e


def export_gate(name):
    im = X.keep_main(PAL.snap(load(name), 'prop'))
    im = X.ink_ring(crop_to_content(im))
    (ART / 'props' / 'px').mkdir(parents=True, exist_ok=True)
    im.save(ART / 'props' / 'px' / 'gate.png', optimize=True)
    a = np.asarray(im)
    glow = np.all(a[..., :3] == PAL.rgb(PAL.SPEC['prop_glow']['lamp'][0]), axis=-1) & (a[..., 3] > 0)
    ys, xs = np.where(glow)
    if len(xs):
        gx, gy = int(round(xs.mean() - im.width / 2)), int(round(ys.mean() - im.height))
    else:
        gx, gy = 0, -int(im.height * 0.85)
    e = {'id': 'gate_px', 'type': 'image', 'path': 'art/props/px/gate.png', 'displayHeight': im.height * SCALE,
         'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample',
         'light': {'x': gx, 'y': gy, 'radius': 140, 'color': '#FFB46A'},
         'note': f'出入口门柱，{im.width}×{im.height} 像素，锚点底部中间，顶上一盏警示灯（灯罩中心离锚点 {gx}, {gy}）。'
                 f'门两侧各放一根，右边那根可以代码翻转'}
    X.upsert([e])
    return e


def export_walls(names):
    frames = []
    for n in names:
        im = X.keep_main(PAL.snap(load(n), 'base'))
        frames.append(X.ink_ring(im))
    w = max(f.width for f in frames)
    h = max(f.height for f in frames)
    strip = Image.new('RGBA', (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        bb = S.bbox_of(f)
        # 底边对齐：内容的底贴到格子底
        strip.paste(f, (i * w + (w - f.width) // 2, h - bb[3]), f)
    (ART / 'tiles' / 'px').mkdir(parents=True, exist_ok=True)
    strip.save(ART / 'tiles' / 'px' / 'wall.png', optimize=True)
    e = {'id': 'wall_px_block', 'type': 'spritesheet', 'path': 'art/tiles/px/wall.png', 'frameWidth': w,
         'frameHeight': h, 'frames': len(frames), 'displayHeight': h * SCALE, 'origin': [0.5, 1], 'pixelArt': True,
         'status': 'sample',
         'note': f'围墙段 {len(frames)} 种（每帧一种），{w}×{h}，锚点底部中间。第一版：每段像一根独立的方柱，'
                 f'并排是一排柱子不是连续的墙；底下带一点苔藓'}
    X.upsert([e])
    return e


def export_longwall(name, starts, width=32):
    """连续墙段：从一整条长墙上按竖铁柱切段。每段从一根铁柱的中间切到下一根的中间，
    所以任意两段并排，接缝处正好拼回一根完整的铁柱；各段出自同一条墙，高度、顶面那一行都一致。"""
    src = X.keep_main(PAL.snap(load(name), 'base'))
    a = np.asarray(src)
    cols = slice(min(starts), max(starts) + width)
    ys = np.where((a[:, cols, 3] > 0).any(1))[0]
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    frames = [src.crop((x, y0, x + width, y1)) for x in starts]
    h = y1 - y0
    strip = Image.new('RGBA', (width * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        strip.paste(f, (i * width, 0), f)
    (ART / 'tiles' / 'px').mkdir(parents=True, exist_ok=True)
    strip.save(ART / 'tiles' / 'px' / 'wall.png', optimize=True)
    # 自查：随机排一排，看接缝
    rng = np.random.default_rng(1)
    row = Image.new('RGBA', (width * 12, h), (0, 0, 0, 0))
    for i in range(12):
        f = frames[int(rng.integers(len(frames)))]
        row.paste(f, (i * width, 0), f)
    e = {'id': 'wall_px_block', 'type': 'spritesheet', 'path': 'art/tiles/px/wall.png', 'frameWidth': width,
         'frameHeight': h, 'frames': len(frames), 'displayHeight': h * SCALE, 'origin': [0.5, 1], 'pixelArt': True,
         'status': 'sample',
         'note': f'连续围墙段 {len(frames)} 种（每帧一种），{width}×{h}，锚点底部中间。从一整条长墙上按竖铁柱切开，'
                 f'每段两头各半根铁柱，任意两段并排接缝处是一根完整的铁柱；高度一致。墙比较矮（墙身约 22 像素），底部有一条苔藓'}
    X.upsert([e])
    return e, row


PROD = X.ROOT / 'raw' / 'art' / 'pixellab' / 'production'


def anim_folder(key, kind, direction):
    """按动作名找下载下来的动作文件夹（同一个角色同一种动作重做过的话取最后一次）。"""
    info = json.loads((PROD / key / 'character.json').read_text(encoding='utf-8'))
    hits = [a for a in info['animations'] if (a.get('display_name') or '').startswith(kind) and direction in a['directions']]
    if not hits:
        raise SystemExit(f'{key} 没有 {kind} {direction}')
    return hits[-1]['folder'].split('/', 1)[1]


def export_group(items, label):
    """一组动作（同一个怪的走路 / 冲锋 / 开炮，或两个外观）放进同一帧大小、同一锚点。
    items: [(编号, 角色, 动作, 朝向, fps, 循环), ...]"""
    frames = {}
    for eid, key, kind, direction, fps, loop in items:
        fr = S.anim_frames(PROD / key, anim_folder(key, kind, direction))[direction]
        frames[eid] = fr
    strips, cell, base = X.strip_from(frames, list(frames), 'enemy')
    (ART / 'enemies' / 'px').mkdir(parents=True, exist_ok=True)
    out = []
    for eid, key, kind, direction, fps, loop in items:
        fname = eid.replace('enemy_', '')
        strips[eid].save(ART / 'enemies' / 'px' / f'{fname}.png', optimize=True)
        hs = [S.bbox_of(f)[3] - S.bbox_of(f)[1] for f in frames[eid]]
        face = '朝右' if direction == 'east' else '朝右下（3/4 正面）'
        e = {'id': eid, 'type': 'spritesheet', 'path': f'art/enemies/px/{fname}.png', 'frameWidth': cell,
             'frameHeight': cell, 'frames': len(frames[eid]), 'fps': fps, 'displayHeight': cell * SCALE,
             'origin': [0.5, round(base / cell, 4)], 'pixelArt': True, 'status': 'sample',
             'note': f'{label}：{kind}，{face}，{len(frames[eid])} 帧，身体 {min(hs)}–{max(hs)} 像素高；往左时代码翻转'}
        if not loop:
            e['loop'] = False
        out.append(e)
    X.upsert(out)
    return out


CHARGE_KIND = 'sprint'          # 野猪冲锋：v3 文字动作那版腿几乎不动，换成网站的 full sprinting

GROUPS = {
    'goblin_wild': ([('enemy_goblin_wild', 'goblin_wild', 'walk', 'east', 12, True),
                     ('enemy_goblin_wild_armed', 'goblin_wild_armed', 'walk', 'east', 12, True)], '自然哥布林（两个外观）'),
    'goblin_mod': ([('enemy_rivet_goblin', 'goblin_mod', 'walk', 'east', 12, True)], '改造哥布林'),
    'bat': ([('enemy_steel_bat', 'bat', 'fly', 'south-east', 14, True)], '钢翼蝙蝠'),
    'boar': ([('enemy_iron_boar', 'boar', 'walk', 'east', 10, True),
              ('enemy_iron_boar_charge', 'boar', CHARGE_KIND, 'east', 16, True)], '铁甲野猪'),
    'beetle': ([('enemy_mortar_beetle', 'beetle', 'walk', 'east', 10, True),
                ('enemy_mortar_beetle_fire', 'beetle', 'fire', 'east', 12, False)], '迫击甲虫'),
}


def sheet(out):
    m = {a['id']: a for a in json.loads(X.MANIFEST.read_text(encoding='utf-8'))['assets']}
    ids = ['orb', 'vfx_px_debris', 'gate_px', 'wall_px_block']
    z, pad = 5, 14
    ims = []
    for i in ids:
        if i in m:
            ims.append((i, Image.open(X.ROOT / 'public' / 'assets' / m[i]['path']).convert('RGBA')))
    W = pad + sum(im.width * z + pad for _, im in ims)
    H = 34 + max(im.height for _, im in ims) * z + pad
    sh = Image.new('RGBA', (W, H), (110, 102, 88, 255))
    d = ImageDraw.Draw(sh)
    x = pad
    for name, im in ims:
        d.text((x, 8), name, fill=(240, 236, 226), font=S.font(16))
        b = im.resize((im.width * z, im.height * z), Image.NEAREST)
        sh.paste(b, (x, 34), b)
        x += b.width + pad
    sh.save(out)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'orb':
        print(export_orb(sys.argv[2]))
    elif cmd == 'debris':
        print(export_debris(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 10))
    elif cmd == 'gate':
        print(export_gate(sys.argv[2]))
    elif cmd == 'walls':
        print(export_walls(sys.argv[2:]))
    elif cmd == 'longwall':   # longwall <原件名> <起点...>   例：longwall longwall_1 48 80 112
        e, row = export_longwall(sys.argv[2], [int(v) for v in sys.argv[3:]])
        print(e)
        row.resize((row.width * 4, row.height * 4), Image.NEAREST).save(X.ROOT / 'review' / '美术样张' / '量产' / '墙段_随机拼一排.png')
    elif cmd == 'group':      # group <goblin_wild|goblin_mod|bat|boar|beetle>
        items, label = GROUPS[sys.argv[2]]
        for e in export_group(items, label):
            print(e['id'], e['frameWidth'], e['frames'], e['origin'], e.get('loop', True))
    elif cmd == 'sheet':
        print(sheet(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
