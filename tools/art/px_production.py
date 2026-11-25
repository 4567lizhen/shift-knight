"""像素素材量产（2026-11-23 起，Jacky：「开始量产」）：三种怪、BOSS、能量球、击杀碎片、墙段、门柱。

    python tools/art/px_production.py <步骤> [参数]
    python tools/art/px_production.py spent

额度上限 BUDGET（本轮总账 = 开始时余额 − 现在余额）。超过前拒绝执行，要先问 Jacky。
清单和规格：docs/规范/美术规范.md「量产清单」。原件存 raw/art/pixellab/production/。
新角色（怪、BOSS）的造型要 Jacky 点头后才跑对应步骤。
"""
import base64
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402

OUT = P.ROOT / 'raw' / 'art' / 'pixellab' / 'production'
STATE = OUT / 'state.json'
BUDGET = 100000           # 2026-11-25 Jacky：「次数上限可以进行提升，如果需要充值的话，我会额外充值」→ 上限取消，照常记账、每批报次数
FLAT = 'simple readable shapes, flat bright colors, minimal shading, no cast shadow'


# ---------------------------------------------------------------- 记账（几步可以同时跑）
def load():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {'steps': []}


def save(s):
    OUT.mkdir(parents=True, exist_ok=True)
    lock = OUT / 'state.lock'
    fd = None
    for _ in range(200):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            time.sleep(0.05)
    try:
        cur = load()
        for k, v in s.items():
            if k == 'chars':
                for ck, cv in v.items():
                    m = dict(cur.setdefault('chars', {}).get(ck, {}))
                    anims = dict(m.get('anims', {}))
                    anims.update(cv.get('anims', {}))
                    m.update(cv)
                    m['anims'] = anims
                    cur['chars'][ck] = m
            elif k == 'steps':
                seen = {(x['step'], x['time']) for x in cur.get('steps', [])}
                cur.setdefault('steps', []).extend(x for x in v if (x['step'], x['time']) not in seen)
            elif k == 'baseline':
                cur.setdefault('baseline', v)
            else:
                cur[k] = v
        STATE.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding='utf-8')
    finally:
        if fd is not None:
            os.close(fd)
            os.remove(lock)


def step(name, max_cost, fn, *args):
    s = load()
    before = P.generations_left()
    if 'baseline' not in s:
        s['baseline'] = before
        save(s)
        s = load()
    done = s['baseline'] - before
    if done + max_cost > BUDGET:
        raise SystemExit(f'[{name}] 最多要 {max_cost} 次，已花 {done:g}，会超过上限 {BUDGET}，没做。先问 Jacky。')
    t0 = time.time()
    extra = fn(s, *args) or {}
    after = P.generations_left()
    s = load()
    rec = {'step': name, 'spent': before - after, 'seconds': int(time.time() - t0), 'left': after,
           'time': time.strftime('%Y-%m-%d %H:%M:%S')}
    rec.update(extra)
    s['steps'].append(rec)
    save(s)
    print(f'[{name}] 花了 {rec["spent"]:g} 次（并行时不准），{rec["seconds"]} 秒；本轮共 {s["baseline"] - after:g}/{BUDGET}，'
          f'余额 {after:g}', flush=True)


# ---------------------------------------------------------------- 单张图（Pixen，同步）、地图道具（异步，1 次）
def pixen(name, desc, w, h, seed, **extra):
    r = P.create_image_pixen(desc, w, h, note=name, no_background=True, seed=seed, **extra)
    p = OUT / 'img' / f'{name}.png'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(base64.b64decode(r['image']['base64']))
    print('  ', name, '→', p.name, flush=True)
    return p


def mapobj(name, desc, w, h, seed, view='low top-down'):
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'view': view,
            'outline': 'single color outline', 'shading': 'basic shading', 'seed': seed}
    r = P.call('POST', '/map-objects', body)
    P.log_usage('/map-objects', body, r, name)
    j = P.wait_job(r['background_job_id'], quiet=True)
    img = (j.get('last_response') or {}).get('image')
    if j.get('status') != 'completed' or not isinstance(img, str):
        print('失败', name, json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        return None
    p = OUT / 'img' / f'{name}.png'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(base64.b64decode(img))
    print('  ', name, '→', p.name, flush=True)
    return p


def _next(name):
    d = OUT / 'img'
    return len(list(d.glob(f'{name}_*.png'))) if d.exists() else 0


# ---------------------------------------------------------------- 能量球、碎片、墙、门柱（不用问造型）
def do_orb(s, n='2'):
    got = []
    for i in range(int(n)):
        k = _next('orb')
        got.append(pixen(f'orb_{k}', 'a tiny glowing cyan energy orb, round gem of pure energy with a pale cyan highlight, '
                         'game pickup, no white, ' + FLAT, 16, 16, seed=3100 + k,
                         outline='single color black outline').name)
    return {'files': got}


def do_debris(s, n='2'):
    got = []
    for i in range(int(n)):
        k = _next('debris')
        got.append(pixen(f'debris_{k}', 'a sheet of small separate scrap metal pieces scattered with empty space between '
                         'them: hex bolts, nuts, tiny cog gears, bent iron shards, springs, rivets, cold gray steel, '
                         'each piece isolated and not touching, top-down, ' + FLAT, 64, 64, seed=3200 + k,
                         outline='single color black outline', view='high top-down').name)
    return {'files': got}


WALL = ('a short straight segment of an old ruined stone wall with rusty riveted iron bands, seen from a 3/4 top-down view '
        'so both the flat top surface and the front face are visible, fills the whole width, no ground, no grass, ')
WALLS = {
    'wall_a': WALL + 'plain worn stone blocks',
    'wall_b': WALL + 'with a vertical rusty iron pipe running down the front face',
    'wall_c': WALL + 'with a small cracked section and a riveted iron plate patch',
}


def do_walls(s, *names):
    got = {}
    for i, n in enumerate(names or WALLS):
        k = _next(n)
        p = mapobj(f'{n}_{k}', WALLS[n] + ', ' + FLAT, 32, 48, seed=3300 + 7 * i + k)
        if p:
            got[n] = p.name
    return {'files': got}


def do_gate(s, n='1'):
    got = []
    for i in range(int(n)):
        k = _next('gate')
        p = mapobj(f'gate_{k}', 'a tall riveted iron gate pillar of an arena entrance, heavy stone base, a round warning '
                   'lamp on top with pale yellow glass, rusty steampunk, no ground, no grass, ' + FLAT,
                   32, 64, seed=3400 + k)
        if p:
            got.append(p.name)
    return {'files': got}


LONGWALL = ('a long straight continuous section of an old ruined arena wall made of large weathered stone blocks with '
            'horizontal rusty riveted iron bands, seen from a 3/4 top-down view so the flat top and the front face are both '
            'visible, the wall runs from the left edge to the right edge of the image at one uniform height, '
            'no towers, no gaps, no ground, no grass, ')


def do_longwall(s, n='2'):
    got = []
    for i in range(int(n)):
        k = _next('longwall')
        p = mapobj(f'longwall_{k}', LONGWALL + FLAT, 192, 48, seed=3500 + 11 * k)
        if p:
            got.append(p.name)
    return {'files': got}


# ---------------------------------------------------------------- 新角色（Jacky 2026-11-23 给的造型描述）
GLOW = 'a few small glowing toxic green lights on the mechanical parts'
CHARS = {
    # 自然哥布林：上身光着，下身破布短裙；有的背着武器。不带改造件，不发光
    'goblin_wild': dict(size=40, template='mannequin', desc=(
        'wild goblin enemy, natural and unmodified, olive green skin, bare chest with no clothes on the upper body, '
        'a plain ragged torn cloth skirt, pointy ears, hunched, barefoot, ' + FLAT)),
    'goblin_wild_armed': dict(size=40, template='mannequin', desc=(
        'wild goblin enemy, natural and unmodified, olive green skin, bare chest with no clothes on the upper body, '
        'a plain ragged torn cloth skirt, pointy ears, hunched, barefoot, a crude rusty cleaver strapped on his back, '
        + FLAT)),
    # 改造哥布林：半边头被铁皮盖住、铆钉接缝明显，身上有拼接痕迹
    'goblin_mod': dict(size=44, template='mannequin', desc=(
        'mechanically modified goblin enemy, olive green skin, half of his head is covered by a riveted iron plate with '
        'clearly visible rivet seams, the eye on the iron half glows toxic green, crude stitched and patched seams across '
        'his body where metal pieces are grafted on, ragged cloth skirt, hunched, ' + FLAT)),
    # 钢翼蝙蝠：身体是肉，双翼变成钢铁
    'bat': dict(size=32, template='custom', desc=(
        'mechanically modified bat enemy, the body is still a real furry dark bat, but both wings are made of riveted '
        'steel plates like a folding fan, ' + GLOW + ', wings spread, flying, ' + FLAT)),
    # 铁甲野猪：獠牙和四肢被钢铁取代
    'boar': dict(size=68, template='bear', desc=(
        'big mechanically modified wild boar enemy, brown bristly fur body, its tusks and all four legs have been replaced '
        'by heavy riveted steel, ' + GLOW + ' at the steel joints, low and heavy, ' + FLAT)),
    # 迫击甲虫：巨大甲虫，头和甲壳完全改装为钢铁，钢铁中伸出一挺迫击炮
    'beetle': dict(size=68, template='custom', desc=(
        'giant mechanically modified beetle enemy, its head and its whole shell have been completely rebuilt in riveted '
        'steel, a short mortar cannon barrel sticks up out of the steel shell, the mortar muzzle glows toxic green, '
        'six insect legs, ' + FLAT)),
}


def do_char(s, *keys):
    """生成新角色的 8 朝向站姿（每个约 2 次）。先给 Jacky 看造型，点头后再做动作。"""
    got = {}
    for i, key in enumerate(keys):
        c = CHARS[key]
        r = P.create_character(c['desc'], size=c['size'], view='low top-down', seed=4000 + 37 * i,
                               name=f'prod {key}', template_id=c['template'], detail='low detail',
                               outline='single color black outline', note=f'量产：{key}')
        s.setdefault('chars', {})[key] = {'id': r['character_id'], 'job': r['background_job_id']}
        save(s)
    for key in keys:
        j = P.wait_job(s['chars'][key]['job'], quiet=True)
        if j.get('status') != 'completed':
            print('失败', key, json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
            continue
        P.fetch_character(s['chars'][key]['id'], OUT / key)
        got[key] = 'ok'
        print('  ', key, 'ok', flush=True)
    return {'chars': got}


# 动作：kind → 接口参数。walk 用网站的 walking 模板动作（pixminimax，8 帧）；其余用 v3 文字动作，8 帧。
ACTIONS = {
    'walk': dict(template_action='walking'),
    'sprint': dict(template_action='full sprinting'),
    'fly': dict(mode='v3', frame_count=8, action_description=(
        'hovering in the air and flapping its steel wings up and down, body stays in place, seamless loop')),
    'charge': dict(mode='v3', frame_count=8, action_description=(
        'charging forward at full speed with its head lowered and steel tusks forward, steel legs galloping, '
        'seamless loop')),
    'fire': dict(mode='v3', frame_count=8, action_description=(
        'standing still, the mortar on its back fires once: the barrel kicks down from the recoil and a small toxic '
        'green flash at the muzzle, then it settles back to the starting pose')),
}


def do_anim(s, key, kind, direction='east'):
    """给角色加一个动作（一个朝向，约 1 次）。"""
    cid = s['chars'][key]['id']
    params = dict(ACTIONS[kind])
    params.update(directions=[direction], animation_name=f'{kind} {direction}',
                  target_palette=PAL.target_palette('enemy'))
    r = P.animate(cid, note=f'量产：{key} {kind} {direction}', **params)
    s['chars'][key].setdefault('anims', {})[f'{kind}_{direction}'] = r.get('animation_group_id')
    save(s)
    done = P.wait_jobs(r.get('background_job_ids') or [])
    bad = [j for j, v in done.items() if v.get('status') != 'completed']
    for j in bad:
        print('失败', key, kind, json.dumps(done[j].get('last_response'), ensure_ascii=False)[:400])
    P.fetch_character(cid, OUT / key)
    return {'anim': f'{key}:{kind}:{direction}', 'failed_jobs': len(bad)}


STEPS = {'orb': (3, do_orb), 'debris': (3, do_debris), 'walls': (4, do_walls), 'gate': (2, do_gate), 'longwall': (2, do_longwall), 'char': (3, do_char), 'anim': (2, do_anim)}

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    name = sys.argv[1] if len(sys.argv) > 1 else ''
    if name == 'spent':
        st = load()
        for x in st['steps']:
            print(f'{x["time"]} {x["step"]:22s} {x["spent"]:g}')
        print(f'合计 {st.get("baseline", P.generations_left()) - P.generations_left():g}/{BUDGET}（按余额算）')
        raise SystemExit(0)
    if name not in STEPS:
        raise SystemExit(__doc__)
    cost, fn = STEPS[name]
    args = sys.argv[2:]
    if name in ('orb', 'debris', 'gate', 'longwall'):
        cost = int(args[0]) if args else cost
    if name == 'walls':
        cost = len(args) or len(WALLS)
    if name == 'char':
        cost = 3 * len(args)
    try:
        step(name + ('_' + '_'.join(args) if args else ''), cost, fn, *args)
    except P.ApiError as e:
        raise SystemExit(str(e))
