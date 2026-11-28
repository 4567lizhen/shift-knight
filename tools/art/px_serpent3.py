"""污泥巨蛇 3 倍重画（2026-11-28 Jacky：「可以就定三倍吧……放大三倍之后，就细节最好画的再细一点……身体的每个体节最好有三个状态，
就是满血、百分之五十血和被打废之后的零血」）。造型照第 2 版定稿，按新尺寸用 PixelLab 原生出（不是把旧图放大）。

    python tools/art/px_serpent3.py gen head|seg|tail [种子]          # generate-image-v2 出候选 → raw/art/serpent3/gen_<名>_<种子>/
    python tools/art/px_serpent3.py edit <源图> "<一句话>" <出名> [种子]  # edit-image-pixen 在一张图上改（张嘴、半血、打废、鼓包）
    python tools/art/px_serpent3.py sample                            # 小样对照图 → review/美术样张/BOSS巨蛇/3倍小样.png

尺寸（美术像素）：蛇头每帧 192×192（头身约 3 倍于旧的 ~41 宽）、身体每节 108×108、尾巴每帧 96×96。
参考图：Codex 高清素材源（raw/art/serpent/src_*.png）+ 旧的定稿图放大 3 倍（只当造型和比例）；画风参考铁甲野猪（不抄它的细节度）；色板锁敌人色板。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_serpent as S  # noqa: E402
import sprite_qc as Q  # noqa: E402

ROOT = S.ROOT
RAW = ROOT / 'raw' / 'art' / 'serpent3'
OLD = S.RAW

DESC = {
    'head': ('the head of a giant mutated sewer serpent boss facing right (east), seen from a low three-quarter top-down game camera, drawn large with fine detail: '
             'a horned bone-white skull with cracks and chips in the bone, two curved horns, both jaws covered by heavy riveted rusty iron plates like a muzzle '
             '(bolts, rust streaks, dents), mouth closed with long fangs crossing, SIX glowing toxic green eyes in two rows of three (three on top, three below, all six clearly visible), '
             'a short neck of olive-brown reptile scales over rotting flesh with a thick riveted iron collar ring; dark near-black 1 pixel outline, no background'),
    'seg': ('one round body segment of a giant mutated sewer serpent, seen from a low three-quarter top-down game camera, drawn large with fine detail: '
            'a ball of overlapping dark olive and brown reptile scales over rotting flesh, one thick rusty iron flange collar with big rivets belted horizontally '
            'around its middle (rust streaks, bolts, seams), thin glowing toxic green cracks between some scales; it looks the same from any direction; '
            'dark near-black 1 pixel outline, no background'),
    'tail': ('the last segment at the end of a giant mutated sewer serpent body (the serpent moves to the right): a small round ball of overlapping olive-brown reptile scales '
             'with a thin rusty riveted iron collar, ending in one short curved bone-white horn that trails to the LEFT, drawn with fine detail; '
             'low three-quarter top-down game camera; dark near-black 1 pixel outline, no background'),
}
GEN_SIZE = {'head': 168, 'seg': 100, 'tail': 84}       # 出图画布（候选张数按 PixelLab 的表：86–170 → 4 张、≤84 → 9 张）
FRAME = {'head': 192, 'seg': 108, 'tail': 96}          # 最后放进去的格子
OLD_REF = {'head': OLD / 'head_closed' / 'east.png', 'seg': OLD / 'clean_seg.png', 'tail': OLD / 'clean_tail.png'}
SRC = {'head': OLD / 'src_head.png', 'seg': OLD / 'src_seg.png', 'tail': OLD / 'src_tail.png'}


def spent_since(before):
    return round(before - P.generations_left(), 2)


def gen(name, seed=31):
    src = Image.open(SRC[name]).convert('RGBA')
    s = min(1.0, 512 / max(src.size))
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    old = Image.open(OLD_REF[name]).convert('RGBA')
    old = old.crop(old.getbbox())
    old = old.resize((old.width * 3, old.height * 3), Image.NEAREST)
    st = S.style_image()
    n = GEN_SIZE[name]
    body = {'description': DESC[name], 'image_size': {'width': n, 'height': n}, 'seed': seed, 'no_background': True,
            'reference_images': [
                {'image': S.b64img(src), 'size': {'width': src.width, 'height': src.height},
                 'usage_description': 'the exact design to draw: all parts, shapes, colors and details'},
                {'image': S.b64img(old), 'size': {'width': old.width, 'height': old.height},
                 'usage_description': 'the approved small game sprite: keep this pose, angle and proportions, but redraw it much larger with much finer detail'}],
            'style_image': {'image': S.b64img(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': False, 'shading': True},
            'target_palette': {'colors': PAL.hexes('enemy'), 'name': 'Shift Knight enemies'}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    j = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    res = j.get('last_response') or {}
    sp = spent_since(before)
    P.log_usage('/generate-image-v2', {'seed': seed, 'size': n, 'job': jid}, {k: v for k, v in res.items() if k not in ('images',)}, f'污泥巨蛇 3 倍 {name} 候选')
    out = RAW / f'gen_{name}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(res.get('images') or []):
        S.unb64(img).save(out / f'{i:02d}.png')
    print(name, len(res.get('images') or []), '张候选 →', out.name, '余额差', sp, flush=True)
    S.contact(out, z=3)
    return out


def edit(src_path, desc, out_name, seed=3, size=None):
    im = Image.open(src_path).convert('RGBA')
    n = size or -(-max(im.size) // 4) * 4
    c = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    c.alpha_composite(im, ((n - im.width) // 2, (n - im.height) // 2))
    body = {'image': S.b64img(c), 'description': desc, 'seed': seed, 'no_background': True}
    before = P.generations_left()
    r = P.call('POST', '/edit-image-pixen', body, timeout=300)
    jid = r.get('background_job_id')
    j = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    res = j.get('last_response') or {}
    sp = spent_since(before)
    P.log_usage('/edit-image-pixen', {'seed': seed, 'src': Path(src_path).name, 'job': jid}, {k: v for k, v in res.items() if k not in ('image', 'images')}, f'污泥巨蛇 3 倍 {out_name}')
    img = res.get('image') or (res.get('images') or [None])[0]
    RAW.mkdir(parents=True, exist_ok=True)
    out = RAW / f'edit_{out_name}_{seed}.png'
    S.unb64(img).save(out)
    r2, _ = Q.check(Image.open(out))
    print(out_name, '→', out.name, '余额差', sp, '质检', {k: r2[k] for k in ('small_holes', 'strays', 'parts', 'no_outline')}, flush=True)
    return out


PICK = {   # 小样挑中的（2026-11-28）
    'head_e_closed': RAW / 'gen_head_32' / '00.png',
    'head_e_open': RAW / 'edit_head_e_fork_16.png',   # 2026-11-28 Jacky：舌头要是分叉的蛇信子（原来 7 号是一条宽平的舌头；3 号喉咙里有个像「$」的图案）
    'seg_full': RAW / 'gen_seg_33' / '00.png',
    'seg_half': RAW / 'edit_seg_half_7.png',   # 8 号顶上鳞片的裂纹像「卍」一类的符号
    'seg_dead': RAW / 'edit_seg_dead_10.png',
}


def place(imgs, cell):
    """一组图锁色板后放进 cell×cell 格子：按第一张的外框中心对齐，后面几张挪同样的量（换图不跳）。"""
    arrs = []
    for im in imgs:
        a = np.asarray(PAL.snap(im.convert('RGBA'), 'enemy'))
        c = np.zeros((cell, cell, 4), np.uint8)
        oy, ox = (cell - a.shape[0]) // 2, (cell - a.shape[1]) // 2
        c[oy:oy + a.shape[0], ox:ox + a.shape[1]] = a
        arrs.append(c)
    ys, xs = np.where(arrs[0][..., 3] > 0)
    dx = round(cell / 2 - (xs.min() + xs.max() + 1) / 2)
    dy = round(cell / 2 - (ys.min() + ys.max() + 1) / 2)
    return [S.shift(a, dx, dy) for a in arrs]


def sample():
    from PIL import ImageDraw, ImageFont
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 22)
    head = place([Image.open(PICK['head_e_closed']), Image.open(PICK['head_e_open'])], FRAME['head'])
    segs = place([Image.open(PICK[k]) for k in ('seg_full', 'seg_half', 'seg_dead')], FRAME['seg'])
    out = RAW / 'sample'
    out.mkdir(parents=True, exist_ok=True)
    names = ['蛇头 东 闭嘴', '蛇头 东 张嘴', '身体 满血', '身体 半血', '身体 打废']
    frames = head + segs
    rows = []
    for nm, a in zip(names, frames):
        Image.fromarray(a).save(out / f'{nm}.png')
        Image.fromarray(S.glow_of(a)).save(out / f'{nm}_glow.png')
        r, _ = Q.check(Image.fromarray(a))
        rows.append((nm, a, r))
        print(nm, a.shape[:2], {k: r[k] for k in ('small_holes', 'strays', 'parts', 'no_outline', 'cuts')}, '发光格', int(S.glow_of(a)[..., 3].astype(bool).sum()))
    # 对照图：上排游戏里的大小（2 倍显示），下排 3 倍放大看细节
    bg = (38, 36, 34, 255)
    W = sum(a.shape[1] * 2 + 24 for _, a, _ in rows) + 24
    H = 40 + 192 * 2 + 40 + 192 * 4 + 60
    o = Image.new('RGBA', (max(W, sum(a.shape[1] * 4 + 24 for _, a, _ in rows) + 24), H), bg)
    d = ImageDraw.Draw(o)
    d.text((24, 6), '游戏里的大小（每个美术像素 = 2 屏幕像素）', font=font, fill=(255, 225, 150))
    x = 24
    for nm, a, _ in rows:
        im = Image.fromarray(a)
        o.alpha_composite(im.resize((im.width * 2, im.height * 2), Image.NEAREST), (x, 40 + (384 - im.height * 2)))
        x += im.width * 2 + 24
    y2 = 40 + 384 + 40
    d.text((24, y2 - 34), '放大 4 倍看细节', font=font, fill=(255, 225, 150))
    x = 24
    for nm, a, r in rows:
        im = Image.fromarray(a)
        o.alpha_composite(im.resize((im.width * 4, im.height * 4), Image.NEAREST), (x, y2 + (768 - im.height * 4)))
        d.text((x, y2 + 768 + 8), nm, font=font, fill=(255, 225, 150))
        x += im.width * 4 + 24
    dst = ROOT / 'review' / '美术样张' / 'BOSS巨蛇' / '3倍小样.png'
    o.convert('RGB').save(dst)
    print('→', dst)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    RAW.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == 'sample':
        sample()
        sys.exit()
    cmd = sys.argv[1]
    if cmd == 'gen':
        gen(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 31)
    elif cmd == 'rotate':                                          # rotate <源图> <出名> <画布> [种子]
        src, name, canvas = Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
        seed = int(sys.argv[5]) if len(sys.argv) > 5 else 11
        im = Image.open(src).convert('RGBA')
        im = im.crop(im.getbbox())
        c = Image.new('RGBA', (canvas, canvas), (0, 0, 0, 0))
        c.alpha_composite(im, ((canvas - im.width) // 2, (canvas - im.height) // 2))
        body = {'first_frame': S.b64img(c), 'first_frame_direction': 'east', 'description': DESC.get(name.split('_')[0]), 'no_background': True, 'seed': seed}
        before = P.generations_left()
        r = P.call('POST', '/generate-8-rotations-v3', body, timeout=300)
        jid = r.get('background_job_id')
        j = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        res = j.get('last_response') or {}
        P.log_usage('/generate-8-rotations-v3', {'seed': seed, 'canvas': canvas, 'job': jid}, {k: v for k, v in res.items() if k != 'images'}, f'污泥巨蛇 3 倍 {name} 8 朝向')
        out = RAW / f'rot_{name}_{seed}'
        out.mkdir(parents=True, exist_ok=True)
        for i, img in enumerate(res.get('images') or []):
            S.unb64(img).save(out / f'idx{i}.png')          # 存「第几张」，真朝向要目测（v3 交回来的顺序不标准，见 px_serpent.py 的 HEAD_FIX）
        print(name, '8 朝向 →', out.name, '余额差', spent_since(before), '用量', json.dumps(res.get('usage')), flush=True)
    elif cmd == 'edit':
        edit(Path(sys.argv[2]), sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 3)
