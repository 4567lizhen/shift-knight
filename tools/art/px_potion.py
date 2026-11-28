"""血瓶拾取物 pickup_potion（2026-11-28 主线派活；Jacky：「有一些怪会掉血瓶，然后捡到这个血瓶会回血」）。

    python tools/art/px_potion.py gen [种子]          # generate-image-v2 16×16，一次 64 张候选 → raw/art/pixellab/production/potion/gen_<种子>/
    python tools/art/px_potion.py anim <候选png> <种子> # 选中的一张做逐帧待机闪光（animate-pixminimax）
    python tools/art/px_potion.py export [动画目录] [帧号]  # 导出 + 过 QC + 登记 manifest

颜色：瓶里的液体用左上角血条红液同一套深红（src/data/hud.ts 的 hp.liquid：#8a1018 / #d8202a / #ff7a64 / #ffb0a0），
玩家在血条上学会的「这个红 = 血」直接搬过来；这套深红偏紫红、偏暗，和热量的橙红（#FF4A1C）不是一个色相，热量的颜色只长在骑士身上。
瓶身用黄铜盖 + 黄铜箍 + 玻璃高光，靠瓶子的轮廓和地上的火星、碎片分开。
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'potion'
CRIMSON = ['#8a1018', '#d8202a', '#ff7a64', '#ffb0a0']           # 血条红液：暗部 / 本体 / 高光 / 液面
GLASS = ['#96908a', '#b8b1a8', '#ddd5c8']                        # 玻璃反光（iron 亮端）
COLORS = ['#000000'] + PAL.SPEC['base']['ink'] + PAL.SPEC['base']['brass'] + GLASS + CRIMSON

DESC = ('a small round glass potion bottle, a cute game pickup item, standing upright, seen from a low three-quarter top-down view: '
        'round glass flask with bright red potion inside, short neck with a small brass cap, '
        'one small white shine on the upper left of the glass, simple chunky shape, 1-pixel black outline')
DESC2 = ('a small round glass potion bottle, a cute steampunk game pickup item, standing upright, seen from a low three-quarter top-down view: '
         'round glass flask full of bright red potion, the neck is closed by a golden yellow brass screw cap and a thin golden brass ring around the neck, '
         'no cork, one small white shine on the upper left of the glass, simple chunky shape, 1-pixel black outline')


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def unb64(img):
    b = img.get('base64') if isinstance(img, dict) else img
    return Image.open(io.BytesIO(base64.b64decode(b))).convert('RGBA')


def style_image():
    """风格参考：已经在游戏里的大零件（16×16，同样大小的掉落物），只学像素大小、描边、明暗，不学颜色。"""
    m = {a['id']: a for a in json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    e = m['pickup_px_core']
    im = Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA')
    return im.crop((0, 0, e['frameWidth'], e['frameHeight']))


def contact(folder, z=5, cols=8):
    fs = sorted(Path(folder).glob('[0-9][0-9].png'))
    ims = [Image.open(f).convert('RGBA') for f in fs]
    w, h = ims[0].size
    cw, ch = w * z + 8, h * z + 22
    sheet = Image.new('RGBA', (cw * cols, ch * (-(-len(ims) // cols))), (58, 62, 60, 255))
    d = ImageDraw.Draw(sheet)
    for i, im in enumerate(ims):
        x, y = (i % cols) * cw, (i // cols) * ch
        sheet.alpha_composite(im.resize((w * z, h * z), Image.NEAREST), (x + 4, y + 4))
        d.text((x + 4, y + h * z + 6), f'{i:02d}', fill=(255, 225, 150))
    sheet.save(Path(folder) / '_contact.png')


def gen(seed='51', size='16', variant='1'):
    n = int(size)
    st = style_image()
    body = {'description': DESC if variant == '1' else DESC2, 'image_size': {'width': n, 'height': n}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': False, 'shading': True},
            'target_palette': {'colors': COLORS, 'name': 'Shift Knight potion'}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    j = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    res = j.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'size': n, 'job': jid}, {k: v for k, v in res.items() if k != 'images'}, '血瓶候选')
    out = OUT / (f'gen_{seed}_{n}' if variant == '1' else f'gen_{seed}_{n}_v{variant}')
    out.mkdir(parents=True, exist_ok=True)
    imgs = res.get('images') or []
    for i, img in enumerate(imgs):
        unb64(img).save(out / f'{i:02d}.png')
    contact(out)
    print(len(imgs), '张候选 →', out.relative_to(ROOT), '余额差', round(before - P.generations_left(), 2), '用量', json.dumps(res.get('usage')), flush=True)


def block_mode(a, k):
    """按 k×k 一格取出现最多的颜色（含透明）缩回原尺寸：模型放大后画的东西不一定落在整格上，取众数比只取一点稳。"""
    H, W = a.shape[0] // k, a.shape[1] // k
    out = np.zeros((H, W, 4), np.uint8)
    for y in range(H):
        for x in range(W):
            blk = a[y * k:(y + 1) * k, x * k:(x + 1) * k].reshape(-1, 4).copy()
            blk[blk[:, 3] < 128] = 0
            blk[blk[:, 3] >= 128, 3] = 255
            u, c = np.unique(blk, axis=0, return_counts=True)
            out[y, x] = u[c.argmax()]
    return out


def anim(src, seed='61', frames='4', drift='0.1', scale='4'):
    """逐帧待机闪光：瓶子不动，只有玻璃高光和液体里的亮点一闪；第 0 帧是原图（导出时丢掉）。
    先垫到 16×16（底边对齐），scale 倍放大再送（太小的图模型看不清），回来按格取众数缩回。"""
    src_im = Image.open(src).convert('RGBA')
    src_im = src_im.crop(src_im.getbbox())
    pad = Image.new('RGBA', (16, 16), (0, 0, 0, 0))
    pad.alpha_composite(src_im, ((16 - src_im.width) // 2, 16 - src_im.height))
    k = int(scale)
    im = pad.resize((16 * k, 16 * k), Image.NEAREST)
    body = {'first_frame': b64(im), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': float(drift),
            'description': 'idle shimmer: the bottle stays completely still; a small white glint slides across the glass and a few bright sparkles twinkle in the red liquid, then fade',
            'subject_description': 'a small glass potion bottle with red liquid', 'initial_pose': 'standing upright, still',
            'view': 'low top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    P.log_usage('/animate-pixminimax', {kk: v for kk, v in body.items() if kk != 'first_frame'}, r, f'血瓶闪光 {Path(src).stem}')
    res = P.wait_job(r['background_job_id'], quiet=True) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{Path(src).stem}_{seed}_x{k}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        a = np.asarray(unb64(img))
        Image.fromarray(block_mode(a, k) if k > 1 else a).save(out / f'{i:02d}.png')
    contact(out, z=8, cols=len(imgs) or 1)
    print('动画', len(imgs), '帧 →', out.relative_to(ROOT), '余额差', round(before - P.generations_left(), 2), '用量', json.dumps(lr.get('usage')), flush=True)


NOTE = ('血瓶拾取物（2026-11-28；怪偶尔掉、捡到回血）：圆肚玻璃瓶 + 灰白瓶颈 + 瓶塞，瓶里是左上角血条红液同一套深红（hp.liquid），'
        '12×15，锚点在底边中点（瓶底贴地）。4 帧循环：素瓶 → 液体里一道亮痕 → 一颗四角亮星 → 淡掉；瓶子轮廓 4 帧一样，不挪不转。'
        'PixelLab generate-image-v2 16×16 候选里挑的，animate-pixminimax 放大 4 倍做闪光再按格缩回。代码画在主光照下面，脚下那盏小灯建议用浅红 #ffb0a0。')


def export(folder='anim_pick_01_61_x4', frames='0,1,2,3', fps='6'):
    """选中的帧 → public/assets/art/fx/px/pickup_potion.png（锁色板、外圈纯黑、过 sprite_qc），再登记进 manifest（改之前重新读，只动这一行）。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import px_spire_export as X
    fs = [X.black_edge(X.snap(X.keyed(OUT / folder / f'{int(i):02d}.png'), COLORS)) for i in frames.split(',')]
    ys, xs = np.where(np.any([f[..., 3] > 0 for f in fs], axis=0))
    fs = [f[ys.min():ys.max() + 1, xs.min():xs.max() + 1] for f in fs]
    for i, f in enumerate(fs):
        r = X.qc(f)
        if r['small_holes'] or r['strays'] or r['parts'] or r['no_outline']:
            raise SystemExit(f'第 {i} 帧不过关 {r}')
    h, w = fs[0].shape[:2]
    art = ROOT / 'public' / 'assets' / 'art' / 'fx' / 'px'
    Image.fromarray(np.concatenate(fs, axis=1)).save(art / 'pickup_potion.png')
    e = {'id': 'pickup_potion', 'type': 'spritesheet', 'path': 'art/fx/px/pickup_potion.png', 'frameWidth': w, 'frameHeight': h, 'frames': len(fs),
         'fps': int(fps), 'loop': True, 'displayHeight': h * 2, 'origin': [0.5, 1.0], 'pixelArt': True, 'status': 'sample', 'note': NOTE}
    man = ROOT / 'public' / 'assets' / 'manifest.art.json'
    text = man.read_text(encoding='utf-8')
    n0 = len(json.loads(text)['assets'])
    lines = [ln for ln in text.rstrip().split('\n') if '"id": "pickup_potion"' not in ln]
    last = max(i for i, ln in enumerate(lines) if ln.strip().startswith('{'))
    if not lines[last].rstrip().endswith(','):
        lines[last] = lines[last].rstrip() + ','
    lines.insert(last + 1, '    ' + json.dumps(e, ensure_ascii=False))
    out = '\n'.join(lines) + '\n'
    n1 = len(json.loads(out)['assets'])
    man.write_text(out, encoding='utf-8')
    print('pickup_potion', w, '×', h, len(fs), '帧；manifest', n0, '→', n1)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        if cmd == 'gen':
            gen(*sys.argv[2:])
        elif cmd == 'anim':
            anim(*sys.argv[2:])
        elif cmd == 'export':
            export(*sys.argv[2:])
        else:
            raise SystemExit(__doc__)
    except P.ApiError as e:
        raise SystemExit(str(e))
