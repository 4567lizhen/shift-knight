"""样板间素材导出：从 raw/art/pixellab/showroom/ 取挑好的原件，锁色板，出游戏用的图，写 manifest。

    python tools/art/px_export_showroom.py knight <动作文件夹名>
    python tools/art/px_export_showroom.py enemy <rat|goblin>
    python tools/art/px_export_showroom.py props <名字=文件> ...     例：lamp=lamp_0.png crate=crate_1.png
    python tools/art/px_export_showroom.py tiles <编号> ...          例：tile_0 tile_3 tile_5 tile_6
    python tools/art/px_export_showroom.py mock                      拼一张样板间示意（2 倍，不打灯），只给自己看

规则（美术规范「像素版规格」）：原生像素不缩放；显示 2 倍（displayHeight = 帧高 × 2）；"pixelArt": true；
颜色锁到 tools/art/px_palette.json（骑士、道具、地面用 base，敌人用 enemy，灯用 prop）。
只读本地文件，不联网、不花次数。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab_sheet as S  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'art' / 'pixellab' / 'showroom'
ART = ROOT / 'public' / 'assets' / 'art'
MANIFEST = ROOT / 'public' / 'assets' / 'manifest.art.json'
SCALE = 2


def keep_main(img, frac=0.15):
    """去掉和主体不连着的零散像素（比如 Pixen 在路灯旁边画的藤蔓）：只留面积 ≥ 最大块 frac 的连通块。"""
    import cv2
    a = np.asarray(img).copy()
    mask = (a[..., 3] > 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n <= 2:
        return img
    areas = st[1:, cv2.CC_STAT_AREA]
    keep = {i + 1 for i, s in enumerate(areas) if s >= frac * areas.max()}
    drop = ~np.isin(lab, list(keep)) & (mask > 0)
    a[drop] = 0
    return Image.fromarray(a, 'RGBA')


def drop_thin(img):
    """去掉 1 像素宽的细线（缠在灯杆上的藤蔓）：开运算留下粗的主体，再把主体周围 1 像素（描边）还回来。"""
    import cv2
    a = np.asarray(img).copy()
    mask = (a[..., 3] > 0).astype(np.uint8)
    body = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    keep = mask & cv2.dilate(body, np.ones((3, 3), np.uint8))
    a[(mask > 0) & (keep == 0)] = 0
    return keep_main(Image.fromarray(a, 'RGBA'))


def ink_ring(img):
    """描边规则：轮廓最外一圈像素（有上下左右透明邻居的）一律改成色板最深的墨色。"""
    a = np.asarray(img).copy()
    solid = a[..., 3] > 0
    pad = np.pad(solid, 1)
    edge = solid & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
    a[edge, :3] = PAL.rgb(PAL.SPEC['base']['ink'][0])
    return Image.fromarray(a, 'RGBA')


def upsert(entries):
    m = json.loads(MANIFEST.read_text(encoding='utf-8'))
    ids = {e['id'] for e in entries}
    keep = [a for a in m['assets'] if a['id'] not in ids]
    m['assets'] = keep + entries
    # 先在内存里拼好整份、确认能读回来再写：序列化出错（比如混进 numpy 整数）时不会把 manifest 写坏一半（2026-11-25 踩过）
    text = '{\n  "version": 1,\n  "assets": [\n' + ',\n'.join('    ' + json.dumps(a, ensure_ascii=False) for a in m['assets']) + '\n  ]\n}\n'
    json.loads(text)
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        f.write(text)


def strip_from(frames_by_dir, dirs, kind):
    """各朝向的帧放进同一个格子：水平居中，脚底对齐到同一行。返回 {朝向: 横条图}, 格子边长, 脚底行。
    kind：锁哪套色板；也可以是 {朝向或编号: 色板}，各段用各自的（锻造室焊工只有喷火那段多一条铁水橙）"""
    info = {}
    for d in dirs:
        fr = frames_by_dir[d]
        boxes = [S.bbox_of(f) for f in fr]
        info[d] = (fr[0].size, max(b[3] for b in boxes), min(b[1] for b in boxes),
                   min(b[0] for b in boxes), max(b[2] for b in boxes))
    tall = max(feet - top for _, feet, top, _, _ in info.values())
    base = tall + 2
    cell = max([base + 2] + [max(sz) for sz, *_ in info.values()])
    cell = (cell + 3) // 4 * 4
    out = {}
    for d in dirs:
        (cw, ch), feet, top, x0, x1 = info[d]
        dx = (cell - cw) // 2
        dy = base - feet
        sheet = Image.new('RGBA', (cell * len(frames_by_dir[d]), cell), (0, 0, 0, 0))
        k = kind[d] if isinstance(kind, dict) else kind
        for i, f in enumerate(frames_by_dir[d]):
            g = PAL.snap(f, k)
            sheet.paste(g, (i * cell + dx, dy), g)
        out[d] = sheet
    return out, cell, base


def export_knight(folder):
    fr = S.anim_frames(RAW / 'knight', folder)
    missing = [d for d in S.DIRS8 if d not in fr]
    if missing:
        raise SystemExit(f'{folder} 缺朝向 {missing}')
    strips, cell, base = strip_from(fr, S.DIRS8, 'base')
    (ART / 'characters' / 'px').mkdir(parents=True, exist_ok=True)
    entries = []
    for d, im in strips.items():
        name = 'knight_px_run_' + d.replace('-', '_')
        im.save(ART / 'characters' / 'px' / f'{name}.png', optimize=True)
        entries.append({'id': name, 'type': 'spritesheet', 'path': f'art/characters/px/{name}.png',
                        'frameWidth': cell, 'frameHeight': cell, 'frames': len(fr[d]), 'fps': 12,
                        'displayHeight': cell * SCALE, 'origin': [0.5, round(base / cell, 4)], 'pixelArt': True,
                        'status': 'sample', 'note': f'样板间骑士跑步，朝向 {d}，人约 44 像素高。原件 {folder}'})
    upsert(entries)
    return entries


def export_glide():
    """滑行：每个朝向 1 帧（角色状态的朝向图），编号 knight_px_glide_<朝向>。起伏、火焰由代码做。"""
    src = RAW / 'knight_glide' / 'rotations'
    fr = {d: [S.load(src / f'{d}.png')] for d in S.DIRS8}
    strips, cell, base = strip_from(fr, S.DIRS8, 'base')
    (ART / 'characters' / 'px').mkdir(parents=True, exist_ok=True)
    entries = []
    for d, im in strips.items():
        name = 'knight_px_glide_' + d.replace('-', '_')
        im.save(ART / 'characters' / 'px' / f'{name}.png', optimize=True)
        h = S.bbox_of(fr[d][0])
        entries.append({'id': name, 'type': 'spritesheet', 'path': f'art/characters/px/{name}.png',
                        'frameWidth': cell, 'frameHeight': cell, 'frames': 1,
                        'displayHeight': cell * SCALE, 'origin': [0.5, round(base / cell, 4)], 'pixelArt': True,
                        'status': 'sample',
                        'note': f'样板间骑士滑行姿势，朝向 {d}，1 帧，人约 {h[3] - h[1]} 像素高。不画火焰（代码从脚跟喷）'})
    upsert(entries)
    return entries


def export_glide_loop(folder, fps=12, char='knight_glide', overrides=None):
    """滑行循环：8 个朝向各 9 帧（第 0 帧是滑行姿势本身），覆盖 knight_px_glide_<朝向>。
    overrides = {朝向: 另一个动作文件夹}：某个朝向重做过，就从那个文件夹取。"""
    fr = S.anim_frames(RAW / char, folder)
    for d, f2 in (overrides or {}).items():
        if f2.startswith('mirror:'):        # mirror:west = 把朝左那组左右翻过来当这个朝向用
            from PIL import ImageOps
            fr[d] = [ImageOps.mirror(f) for f in fr[f2.split(':', 1)[1]]]
        else:
            fr[d] = S.anim_frames(RAW / char, f2)[d]
    missing = [d for d in S.DIRS8 if d not in fr]
    if missing:
        raise SystemExit(f'{folder} 缺朝向 {missing}')
    strips, cell, base = strip_from(fr, S.DIRS8, 'base')
    entries = []
    for d, im in strips.items():
        name = 'knight_px_glide_' + d.replace('-', '_')
        im.save(ART / 'characters' / 'px' / f'{name}.png', optimize=True)
        hs = [S.bbox_of(f)[3] - S.bbox_of(f)[1] for f in fr[d]]
        entries.append({'id': name, 'type': 'spritesheet', 'path': f'art/characters/px/{name}.png',
                        'frameWidth': cell, 'frameHeight': cell, 'frames': len(fr[d]), 'fps': fps,
                        'displayHeight': cell * SCALE, 'origin': [0.5, round(base / cell, 4)], 'pixelArt': True,
                        'status': 'sample',
                        'note': f'样板间骑士滑行循环，朝向 {d}，{len(fr[d])} 帧 {fps} fps（头发衣角飘、身体自带起伏，代码的 glideBob 请关掉），'
                                f'人 {min(hs)}–{max(hs)} 像素高。不画火焰'})
    upsert(entries)
    return entries


ENEMY_IDS = {'rat': ('enemy_cog_rat', 'cog_rat'), 'goblin': ('enemy_rivet_goblin', 'rivet_goblin')}


def export_enemy(key, direction='east'):
    """导出一个朝向的走路条。direction 用 PixelLab 的名字（east / south-east）；代码按左右翻转。"""
    info = json.loads((RAW / key / 'character.json').read_text(encoding='utf-8'))
    walk = [a for a in info['animations'] if direction in a['directions']]
    if not walk:
        raise SystemExit(f'{key} 没有 {direction} 的动作')
    folder = walk[-1]['folder'].split('/', 1)[1]
    fr = S.anim_frames(RAW / key, folder)
    strips, cell, base = strip_from(fr, [direction], 'enemy')
    eid, fname = ENEMY_IDS[key]
    (ART / 'enemies' / 'px').mkdir(parents=True, exist_ok=True)
    strips[direction].save(ART / 'enemies' / 'px' / f'{fname}.png', optimize=True)
    h = max(S.bbox_of(f)[3] - S.bbox_of(f)[1] for f in fr[direction])
    face = '朝右' if direction == 'east' else '朝右下（3/4 正面）'
    e = {'id': eid, 'type': 'spritesheet', 'path': f'art/enemies/px/{fname}.png', 'frameWidth': cell,
         'frameHeight': cell, 'frames': len(fr[direction]), 'fps': 10, 'displayHeight': cell * SCALE,
         'origin': [0.5, round(base / cell, 4)], 'pixelArt': True, 'status': 'sample',
         'note': f'样板间像素版，{face}走 {len(fr[direction])} 帧，往左走时代码水平翻转。身体约 {h} 像素高'}
    upsert([e])
    return e


def export_props(pairs):
    entries = []
    (ART / 'props' / 'px').mkdir(parents=True, exist_ok=True)
    for pair in pairs:
        name, fname = pair.split('=')
        ring = '+ring' in fname                    # map-objects 出的图没有深色描边，补一圈
        thin = '+thin' in fname                    # 去掉 1 像素宽的细线
        fname = fname.replace('+ring', '').replace('+thin', '')
        kind = 'prop' if name == 'lamp' else 'base'
        im = keep_main(PAL.snap(Image.open(RAW / 'props' / fname), kind))
        if thin:
            im = drop_thin(im)
        if ring:
            im = ink_ring(im)
        bb = S.bbox_of(im)
        im = im.crop(bb)
        pid = f'prop_px_{name}'
        im.save(ART / 'props' / 'px' / f'{name}.png', optimize=True)
        e = {'id': pid, 'type': 'image', 'path': f'art/props/px/{name}.png', 'displayHeight': im.height * SCALE,
             'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample',
             'note': f'样板间道具，{im.width}×{im.height} 像素，锚点在底部中间'}
        if name == 'lamp':
            a = np.asarray(im)
            glow = np.all(a[..., :3] == PAL.rgb(PAL.SPEC['prop_glow']['lamp'][0]), axis=-1) & (a[..., 3] > 0)
            ys, xs = np.where(glow)
            if len(xs):
                gx = int(round(xs.mean() - im.width / 2))
                gy = int(round(ys.mean() - im.height))
            else:
                gx, gy = 0, -int(im.height * 0.8)
            e['light'] = {'x': gx, 'y': gy, 'radius': 160, 'color': '#FFB46A'}
            e['note'] += f'；灯罩中心离锚点 ({gx}, {gy}) 像素，灯罩像素 {len(xs)} 个'
        entries.append(e)
    upsert(entries)
    return entries


GROUT = '#9a917c'          # 石缝：石色里比石板暗一级，不用墨色（#7f7766 试过，格子还是太显）


def soften_seam(tile):
    """PixelLab 的地砖四边各有 1 像素墨色描边，拼起来就是满地粗黑格子。
    去掉墨色那圈；里面 30×30（带一圈稍暗的倒角）放到 (1,1)，右边和下边各补一行（复制倒角，正好是背光面），
    上边和左边留 1 像素石缝。这样任意拼接都只有一条 1 像素的浅缝。"""
    a = np.asarray(tile.convert('RGBA'))
    inner = a[1:31, 1:31]
    out = np.zeros((32, 32, 4), np.uint8)
    out[..., :3] = PAL.rgb(GROUT)
    out[..., 3] = 255
    out[1:31, 1:31] = inner
    out[1:31, 31] = inner[:, -1]
    out[31, 1:31] = inner[-1, :]
    out[31, 31] = inner[-1, -1]
    return Image.fromarray(out, 'RGBA')


def export_tiles(names):
    tiles = [soften_seam(PAL.snap(Image.open(RAW / 'tiles' / f'{n}.png'), 'base')) for n in names]
    for t in tiles:
        if t.size != (32, 32):
            raise SystemExit(f'地砖不是 32×32：{t.size}')
    strip = Image.new('RGBA', (32 * len(tiles), 32))
    for i, t in enumerate(tiles):
        strip.paste(t, (32 * i, 0))
    (ART / 'tiles' / 'px').mkdir(parents=True, exist_ok=True)
    strip.save(ART / 'tiles' / 'px' / 'ground.png', optimize=True)
    e = {'id': 'tile_px_ground', 'type': 'spritesheet', 'path': 'art/tiles/px/ground.png', 'frameWidth': 32,
         'frameHeight': 32, 'frames': len(tiles), 'displayHeight': 32 * SCALE, 'pixelArt': True, 'status': 'sample',
         'note': f'样板间地砖 {len(tiles)} 种变体，每帧一种，随机铺。原件 {",".join(names)}'}
    upsert([e])
    return e


def mock(out):
    """拼一张 2 倍的样板间示意：随机铺地砖、摆道具、骑士和小怪（取第 0 帧）。不打灯。"""
    m = {a['id']: a for a in json.loads(MANIFEST.read_text(encoding='utf-8'))['assets']}
    rng = np.random.default_rng(7)
    W, H = 640, 360                       # 美术像素；放大 2 倍 = 1280×720
    canvas = Image.new('RGBA', (W, H), (30, 26, 24, 255))
    t = m.get('tile_px_ground')
    if t:
        strip = Image.open(ROOT / 'public' / 'assets' / t['path']).convert('RGBA')
        n = strip.width // 32
        for y in range(0, H, 32):
            for x in range(0, W, 32):
                k = int(rng.integers(n))
                canvas.paste(strip.crop((32 * k, 0, 32 * k + 32, 32)), (x, y))

    def put(eid, x, y, frame=0):
        a = m.get(eid)
        if not a:
            return
        im = Image.open(ROOT / 'public' / 'assets' / a['path']).convert('RGBA')
        if a['type'] == 'spritesheet':
            fw = a['frameWidth']
            im = im.crop((fw * frame, 0, fw * frame + fw, a['frameHeight']))
        ox, oy = a.get('origin', [0.5, 0.5])
        canvas.alpha_composite(im, (int(x - ox * im.width), int(y - oy * im.height)))

    props = [k for k in m if k.startswith('prop_px_')]
    spots = [(70, 90), (180, 300), (520, 110), (590, 290), (110, 250), (420, 330), (300, 80), (480, 220)]
    for i, (x, y) in enumerate(spots):
        if props:
            put(props[i % len(props)], x, y)
    put('enemy_cog_rat', 400, 200, 0)
    put('enemy_cog_rat', 430, 230, 3)
    put('enemy_cog_rat', 380, 245, 5)
    put('enemy_rivet_goblin', 470, 170, 2)
    put('knight_px_glide_south_east', 300, 205, 0)
    big = canvas.resize((W * SCALE, H * SCALE), Image.NEAREST)
    big.save(out)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'knight':
        for e in export_knight(sys.argv[2]):
            print(e['id'], e['frameWidth'], e['origin'])
    elif cmd == 'glide':
        for e in export_glide():
            print(e['id'], e['frameWidth'], e['origin'], e['note'])
    elif cmd == 'glide_loop':
        for e in export_glide_loop(sys.argv[2]):
            print(e['id'], e['frameWidth'], e['frames'], e['origin'])
    elif cmd == 'sheath_loop':   # python ... sheath_loop <主文件夹> [朝向=文件夹 ...]
        ov = dict(a.split('=') for a in sys.argv[3:])
        for e in export_glide_loop(sys.argv[2], char='knight_sheath', overrides=ov):
            print(e['id'], e['frameWidth'], e['frames'], e['origin'])
    elif cmd == 'enemy':
        print(export_enemy(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'east'))
    elif cmd == 'props':
        for e in export_props(sys.argv[2:]):
            print(e['id'], e['displayHeight'] // 2, e.get('light'))
    elif cmd == 'tiles':
        print(export_tiles(sys.argv[2:]))
    elif cmd == 'mock':
        print(mock(sys.argv[2] if len(sys.argv) > 2 else str(ROOT / 'review' / '美术样张' / '样板间' / '示意_不打灯.png')))
    else:
        raise SystemExit(__doc__)
