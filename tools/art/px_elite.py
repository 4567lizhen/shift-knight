"""精英怪（2026-11-24，Jacky：精英怪的大图可以开始做了；脚下不放任何提示）：造型和普通怪一模一样，按 1.5 倍原生重画。

    python tools/art/px_elite.py make <怪>        # 普通怪的南、东（蝙蝠加东南）朝向图 → /resize 放大 1.5 倍 → v3 参考模式建角色
    python tools/art/px_elite.py anim <怪>        # 给精英角色补上和普通怪一样的动作
    python tools/art/px_elite.py export <怪>      # 导出 <普通编号>_elite[_动作]，同一帧大小、同一锚点；发光图另跑 px_export_dungeon.py glow
    怪：rat goblin_wild goblin_wild_armed goblin_mod bat boar beetle

和量产共用一本账、一个上限（px_production.BUDGET）。
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_production as PR  # noqa: E402
import px_showroom as SR  # noqa: E402

PROD = PR.OUT
SHOW = P.ROOT / 'raw' / 'art' / 'pixellab' / 'showroom'
SCALE = 1.5

# 怪: (原角色文件夹, 描述, 骨架模板, 要的朝向, [(精英编号, 动作 kind, 朝向, fps, 循环)])
ELITES = {
    'rat': (SHOW / 'rat', SR.ENEMIES['rat']['desc'], 'cat', ['east'],
            [('enemy_cog_rat_elite', 'walk', 'east', 12, True)]),
    'goblin_wild': (PROD / 'goblin_wild', PR.CHARS['goblin_wild']['desc'], 'mannequin', ['east'],
                    [('enemy_goblin_wild_elite', 'walk', 'east', 12, True)]),
    'goblin_wild_armed': (PROD / 'goblin_wild_armed', PR.CHARS['goblin_wild_armed']['desc'], 'mannequin', ['east'],
                          [('enemy_goblin_wild_armed_elite', 'walk', 'east', 12, True)]),
    'goblin_mod': (PROD / 'goblin_mod', PR.CHARS['goblin_mod']['desc'], 'mannequin', ['east'],
                   [('enemy_rivet_goblin_elite', 'walk', 'east', 12, True)]),
    'bat': (PROD / 'bat', PR.CHARS['bat']['desc'], 'custom', ['east', 'south-east'],
            [('enemy_steel_bat_elite', 'fly', 'south-east', 14, True)]),
    'boar': (PROD / 'boar', PR.CHARS['boar']['desc'], 'bear', ['east'],
             [('enemy_iron_boar_elite', 'walk', 'east', 10, True), ('enemy_iron_boar_elite_charge', 'sprint', 'east', 16, True)]),
    'beetle': (PROD / 'beetle', PR.CHARS['beetle']['desc'], 'custom', ['east'],
               [('enemy_mortar_beetle_elite', 'walk', 'east', 10, True), ('enemy_mortar_beetle_elite_fire', 'fire', 'east', 12, False)]),
}


def b64(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode(), 'format': 'png'}


def resize15(im, desc, direction, note):
    """PixelLab /resize：像素画智能放大到 1.5 倍（画布边长取 4 的倍数）。返回放大后的图。"""
    w, h = im.size
    tw, th = int(round(w * SCALE / 4)) * 4, int(round(h * SCALE / 4)) * 4
    body = {'description': desc, 'reference_image': b64(im), 'reference_image_size': {'width': w, 'height': h},
            'target_size': {'width': tw, 'height': th}, 'view': 'low top-down', 'direction': direction,
            'no_background': True}
    r = P.call('POST', '/resize', body, timeout=300)
    P.log_usage('/resize', body, r, note)
    img = r.get('image') or {}
    data = img.get('base64') if isinstance(img, dict) else img
    if not data and r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        img = (j.get('last_response') or {}).get('image') or {}
        data = img.get('base64') if isinstance(img, dict) else img
    return Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')


def do_make(s, key):
    src, desc, template, dirs, _ = ELITES[key]
    ek = f'{key}_elite'
    out = PROD / ek / 'ref'
    out.mkdir(parents=True, exist_ok=True)
    big = {}
    for d in ['south'] + dirs:
        im = Image.open(src / 'rotations' / f'{d}.png').convert('RGBA')
        big[d] = resize15(im, desc, d, f'精英 {key} 放大 {d}')
        big[d].save(out / f'{d}.png')
        print('  放大', d, im.size, '→', big[d].size, flush=True)
    body = {'description': desc, 'reference_image': b64(big['south']),
            'direction_images': {d: b64(big[d]) for d in dirs}, 'n_directions': 8, 'view': 'low top-down',
            'template_id': template, 'no_background': True, 'name': f'elite {key}', 'seed': 6000}
    r = P.call('POST', '/create-character-v3', body, timeout=300)
    P.log_usage('/create-character-v3', body, r, f'精英 {key}')
    s.setdefault('chars', {})[ek] = {'id': r['character_id'], 'job': r.get('background_job_id')}
    PR.save(s)
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            print('失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
            return {'make': ek, 'failed': True}
    P.fetch_character(r['character_id'], PROD / ek)
    return {'make': ek}


def do_anim(s, key):
    _, _, _, _, acts = ELITES[key]
    ek = f'{key}_elite'
    done = []
    for eid, kind, direction, fps, loop in acts:
        PR.do_anim(s, ek, kind, direction)
        s = PR.load()
        done.append(f'{kind}_{direction}')
    return {'anim': ek, 'acts': done}


def do_export(key):
    import px_export_production as PE
    _, _, _, _, acts = ELITES[key]
    ek = f'{key}_elite'
    items = [(eid, ek, kind, direction, fps, loop) for eid, kind, direction, fps, loop in acts]
    return PE.export_group(items, f'精英 {key}（1.5 倍原生）')


STEPS = {'make': (8, do_make), 'anim': (8, do_anim)}

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if len(a) < 2 or a[1] not in ELITES:
        raise SystemExit(__doc__)
    if a[0] == 'export':
        for e in do_export(a[1]):
            print(e['id'], e['frameWidth'], e['frames'])
        raise SystemExit(0)
    cost, fn = STEPS[a[0]]
    try:
        PR.step(f'elite_{a[0]}_{a[1]}', cost, fn, a[1])
    except P.ApiError as e:
        raise SystemExit(str(e))
