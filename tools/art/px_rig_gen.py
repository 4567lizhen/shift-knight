"""按机位草图出图（generate-image-v2）：草图管机位、剪影、比例、姿势；角色自己的正面图管造型和材质；骑士那一帧管像素画法和细节。

    python tools/art/px_rig_gen.py welder [种子]     → raw/art/pixellab/production/_rig/gen_welder_<种子>_<i>.png（一次 16 张）
    python tools/art/px_rig_gen.py anim <图> <v3|mm> <动作> [种子] [帧数]   一张图直接出动作（约 1 次）→ _rig/anim_…/NN.png

为什么这么做见 px_camera_rig.py 文件头。钥匙只从环境变量读（pixellab.py）；每次花次数记进 usage.jsonl。
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_camera_rig as RIG  # noqa: E402

OUT = RIG.OUT
MAIN_ASSETS = Path('D:/GameDev/Shift Knight/public/assets')  # 骑士的图在主仓库和本分支一样，从主仓库读（manifest 跟着读）


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def on_canvas(im, size):
    im = im.crop(im.getbbox())
    c = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    c.alpha_composite(im, ((size - im.width) // 2, size - im.height - 2))
    return c


def knight_frame(dir_='east'):
    man = {a['id']: a for a in json.loads((MAIN_ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    e = man[f'knight_px_glide_{dir_}']
    return Image.open(MAIN_ASSETS / e['path']).convert('RGBA').crop((0, 0, e['frameWidth'], e['frameHeight']))


JOBS = {
    'welder': dict(
        sketch=lambda: RIG.welder_east(),
        design=ROOT / 'raw/art/pixellab/production/forge_enemies/welder/rotations/south.png',
        desc=('a hunched two-legged worker robot enemy walking to the right, seen from high above at the same camera angle as the shape '
              'reference: the top of its round iron helmet and the top lid of its boiler-shaped body are clearly visible from above, its head '
              'leans forward in front of the boiler lid, a round glowing toxic green visor on the right side of the helmet, small brass shoulder '
              'joints, thin jointed iron legs that look short because we look down on them, the near arm holds a welding torch forward with a '
              'tiny orange flame attached to the nozzle, two small exhaust pipes on the back of the boiler lid, warm dark iron, brass and rusty '
              'orange-brown riveted plates, single color black outline'),
    ),
}


def gen(name, seed='7701', size=64):
    j = JOBS[name]
    sketch = on_canvas(j['sketch'](), size)
    sketch.save(OUT / f'{name}_sketch_sent.png')
    refs = [
        {'image': b64(sketch), 'size': {'width': size, 'height': size},
         'usage_description': 'the exact camera angle, silhouette, proportions and pose. The camera looks down at 45 degrees; the lighter areas '
                              'are surfaces that face up (tops of the helmet, the boiler lid, the shoulders, the feet) and must stay visible'},
        {'image': b64(on_canvas(Image.open(j['design']).convert('RGBA'), size)), 'size': {'width': size, 'height': size},
         'usage_description': 'design only: the materials, colors, parts and details of this robot (shown from the front). Ignore its camera angle'},
    ]
    st = on_canvas(knight_frame(), size)
    body = {'description': j['desc'], 'image_size': {'width': size, 'height': size}, 'seed': int(seed), 'no_background': True,
            'reference_images': refs, 'style_image': {'image': b64(st), 'size': {'width': size, 'height': size}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'size': [size, size], 'job': jid}, {k: v for k, v in out.items() if k != 'images'}, f'机位草图出图 {name}')
    imgs = out.get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, len(imgs), '张，花了', round(before - P.generations_left(), 2), '余额', P.generations_left(), flush=True)


SUBJECT = {'welder': 'a hunched two-legged boiler-shaped worker robot holding a welding torch'}
SUBJECT_OFF = {'welder': 'a hunched two-legged boiler-shaped worker robot holding a plain switched-off iron tool'}
MOTION = {
    'walk': ('walking forward to the right with short heavy steps, the body bobbing slightly, the boiler and helmet keep their shape, '
             'a smooth seamless walk loop'),
    # 下面这些照 px_forge_enemies.py 的 ACTIONS / DEATH：零件都连在身上，不飞火星、不冒烟（散点过不了质检）
    'torch': ('stops and leans forward, the welding torch ignites and one short solid bright orange flame jet bursts straight out of the '
              'torch nozzle, the flame stays attached to the nozzle as a single connected shape with no loose sparks, then the flame '
              'goes out and it settles back to the starting pose'),
    'death3': ('is destroyed: it jolts and shudders, its green visor flickers and goes dark, then it slumps and collapses onto the ground '
               'as one dented broken heap; every part stays attached, no flying pieces, no sparks, no smoke'),
    'death5': ('is destroyed: its green visor goes dark and it topples forward onto its front and lies flat face down, dented and still; '
               'every part stays attached, no flying pieces, no sparks, no smoke'),
    'death7': ('is destroyed: its legs buckle and it drops straight down, crumpling into a squashed dented heap, its green visor goes dark; '
               'every part stays attached, no flying pieces, no sparks, no smoke'),
    'death8': ('is destroyed: it shudders hard, rears back, then slumps over sideways and lies on its side, dented and still, its green '
               'visor goes dark; every part stays attached, no flying pieces, no sparks, no smoke'),
}


def anim(src, mode='v3', motion='walk', seed='7711', frames='8', drift=None):
    """一张图直接出动作（不建角色：建角色会把机位拉回 low top-down）。
    mode v3 = /animate-with-text-v3（64×64×8 帧 1 次），mm = /animate-pixminimax（64px 8 帧 1 次，第 0 帧是原图）。
    → _rig/anim_<图名>_<mode>_<motion>_<种子>/NN.png"""
    src = Path(src) if Path(src).exists() else OUT / f'{src}.png'
    name = src.stem.split('_')[1] if src.stem.startswith('gen_') else src.stem
    im = Image.open(src).convert('RGBA')
    desc = MOTION.get(motion, motion)
    # 熄火的底图：除了喷火那段，主体只说「拿着一件关着的铁工具」——说「焊枪」模型就往枪嘴加蓝电弧、火星（2026-11-28 走路 7811–7813）。
    # 描述里也别写「不要火星、不要火」：写了反而全段冒火（走路 7911–7914）
    subject = SUBJECT.get(name, name)
    if 'unlit' in src.stem and not motion.startswith('torch'):
        subject = SUBJECT_OFF.get(name, subject)
        desc = desc.replace(', no sparks, no smoke', '').replace(', no flying pieces', '')
    if mode == 'v3':
        path = '/animate-with-text-v3'
        body = {'first_frame': b64(im), 'action': desc, 'frame_count': int(frames), 'seed': int(seed), 'no_background': True}
    else:
        path = '/animate-pixminimax'
        body = {'first_frame': b64(im), 'description': desc, 'frame_count': int(frames), 'seed': int(seed), 'no_background': True,
                'subject_description': subject, 'initial_pose': 'walking to the right, mid-stride',
                'view': 'high top-down', 'direction': 'east'}
    if drift is not None:
        body['drift_threshold'] = float(drift)
    before = P.generations_left()
    r = P.call('POST', path, body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    P.log_usage(path, {k: v for k, v in body.items() if k != 'first_frame'}, {k: v for k, v in out.items() if k != 'images'},
                f'机位草图出动作 {src.stem} {motion}')
    d = OUT / (f'anim_{src.stem}_{mode}_{motion}_{seed}' + (f'_d{drift}' if drift is not None else ''))
    d.mkdir(parents=True, exist_ok=True)
    imgs = out.get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(d / f'{i:02d}.png')
    print(src.stem, mode, motion, len(imgs), '帧 →', d.name, '花了', round(before - P.generations_left(), 2), '余额', P.generations_left(), flush=True)


EDITS = {
    # 焊枪嘴那点常亮的小火苗，出动作时会跳开 1–2 格（散点）、倒下时烧成一团火星：平时熄火，喷火那段才点火（2026-11-28）
    'unlit': 'the welding torch is switched off: remove the small flame at the torch nozzle, the nozzle is plain dark metal, '
             'everything else stays exactly the same',
}


def edit(src, what='unlit', *seeds):
    """在选中的图上改一句（edit-image-pixen，64×64 一次约 1 次）→ _rig/<图名>_<what>_<种子>.png"""
    src = Path(src) if Path(src).exists() else OUT / f'{src}.png'
    im = Image.open(src).convert('RGBA')
    for sd in seeds or ('7791',):
        before = P.generations_left()
        body = {'image': b64(im), 'description': EDITS[what], 'seed': int(sd), 'no_background': True}
        r = P.call('POST', '/edit-image-pixen', body, timeout=300)
        jid = r.get('background_job_id')
        res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
        if res.get('status') != 'completed':
            print('失败', sd, json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
            continue
        out = res.get('last_response') or {}
        P.log_usage('/edit-image-pixen', {'seed': int(sd), 'src': src.name, 'what': what}, {k: v for k, v in out.items() if k not in ('image', 'images')},
                    f'机位草图改图 {src.stem} {what}')
        img = out.get('image') or (out.get('images') or [None])[0]
        data = img['base64'] if isinstance(img, dict) else img
        p = OUT / f'{src.stem}_{what}_{sd}.png'
        Image.open(io.BytesIO(base64.b64decode(data))).save(p)
        print(p.name, '花了', round(before - P.generations_left(), 2), '余额', P.generations_left(), flush=True)


def adopt(anim_dir, key, kind, frames='0-8', direction='east'):
    """选中的一段 → raw/…/forge_enemies/<怪>_rig/<动作>_<种子>/<朝向>/NN.png，并在 chosen.json 记 <怪>:<动作>:<朝向>。
    导出脚本（px_forge_enemies_export.py 的 RIG）对这种怪只认这里登记的段，不再回落到老角色上的动作。
    frames：'1-8'（循环动作扔掉第 0 帧原图）或 '0,1,2,…'"""
    import px_forge_enemies as FE
    d = OUT / anim_dir if (OUT / anim_dir).exists() else Path(anim_dir)
    src = sorted(d.glob('*.png'))
    if '-' in frames:
        a, b = (int(v) for v in frames.split('-'))
        idx = list(range(a, b + 1))
    else:
        idx = [int(v) for v in frames.split(',')]
    seed = d.name.rsplit('_', 1)[-1]
    rel = f'{key}_rig/{kind}_{seed}'
    dst = FE.OUT / rel / direction
    dst.mkdir(parents=True, exist_ok=True)
    for old in dst.glob('*.png'):
        old.unlink()
    for j, i in enumerate(idx):
        Image.open(src[i]).save(dst / f'{j:02d}.png')
    FE.edit_json(FE.OUT / 'chosen.json', lambda c: {**c, f'{key}:{kind}:{direction}': {'folder': rel, 'dropped': True, 'from': d.name, 'frames': idx}})
    print(key, kind, '←', d.name, idx)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'anim':
        anim(*a[1:])
    elif a and a[0] == 'adopt':
        adopt(*a[1:])
    elif a and a[0] == 'edit':
        edit(*a[1:])
    elif a and a[0] in JOBS:
        gen(*a)
    else:
        raise SystemExit(__doc__)
