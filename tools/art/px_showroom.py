"""样板间素材（2026-11-23）：骑士 8 朝向跑步、齿轮鼠和铆钉哥布林朝右走、地砖、道具。

    python tools/art/px_showroom.py <步骤> [参数]

步骤（每步前后查余额，实际花费记进 state.json；超过总上限 BUDGET 的步骤直接拒绝）：
    knight                 生成 48px 骑士（8 朝向站姿），约 2 次
    knight_runtest         只做朝下（south）的跑步：skeleton-v3 一份 + pixminimax 一份，比一比，约 3–5 次
    knight_run <做法>       其余 7 个朝向，做法 = skeleton | pixminimax，7–28 次
    enemy <rat|goblin>     生成小怪（8 朝向站姿）+ 朝右走路 8 帧，约 3 次
    props [名字...]         道具，每个 1 次（Pixen 单张图）
    tiles                  地砖一组（最多 16 块），约 10 次
    fetch                  把所有角色重新下载一遍（不花次数）
    spent                  看已经花了多少

造型照已定的设定写，不加新设定；画得亮、平（代码会压暗再打灯）。
不拿任何现成游戏的图当参考图。原件存 raw/art/pixellab/showroom/。
"""
import base64
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402

OUT = P.ROOT / 'raw' / 'art' / 'pixellab' / 'showroom'
STATE = OUT / 'state.json'
BUDGET = 80                       # Jacky 批的上限（主线转告，2026-11-23）
FLAT = 'simple readable shapes, flat bright colors, minimal shading, no cast shadow'

KNIGHT = ('cartoon steampunk knight hero, about 3 heads tall, short white hair, brass goggles pushed up on his forehead, '
          'brown leather armor with a few riveted steel plates, steel shoulder pad on the left shoulder, '
          'small boxy power backpack with two short smokestacks, heavy rusty iron boots up to the knees '
          'with a small wheel on each heel and short exhaust pipes on the sides, holding a one-handed sword, ' + FLAT)

ENEMIES = {
    'rat': dict(size=32, template='cat', desc=(
        'small mechanical rat enemy, dark gray fur, a big rusty gear mounted on its back, segmented metal tail, '
        'small steel plates on its body, one glowing toxic green eye and a glowing green tube on its side, ' + FLAT)),
    'goblin': dict(size=44, template='mannequin', desc=(
        'hunched goblin enemy with olive green skin, riveted steel shoulder and chest plates, '
        'a heavy steel piston cannon in place of the right arm, ragged brown loincloth, '
        'a small metal tank on its back with a glowing green tube, one glowing toxic green eye, ' + FLAT)),
}

# 道具：编号 → (宽, 高, 描述)。尺寸按骑士 46 像素高来配。
PROPS = {
    'pipe':    (48, 32, 'a rusty iron pipe segment lying on the ground with a round valve wheel and a flange'),
    'gearbox': (32, 32, 'a broken gearbox with a dull dark brown rusty iron casing and a few exposed dull brass gears, no red, no glow'),
    'crate':   (32, 32, 'a wooden crate reinforced with riveted iron bands and corners'),
    'barrel':  (32, 32, 'an old rusty oil barrel with dents, standing upright'),
    'lamp':    (32, 64, 'an old iron street lamp post with a glass lantern on top glowing warm pale yellow'),
    'boiler':  (48, 48, 'a small upright old steam boiler tank with riveted iron plates, a round pressure gauge and a short chimney pipe on top'),
}

TILES = ('square top-down floor tiles for an old ruined plaza, warm worn stone slabs, light and flat, low contrast: '
         '1). plain worn stone slab 2). stone slab with a thin crack 3). stone slab with a little moss in a corner '
         '4). slightly chipped stone slab 5). stone slab with a few small pebbles 6). weathered stone slab with faint stains '
         '7). plain stone slab, lighter 8). stone slab with a tiny rusty rivet')


# ---------------------------------------------------------------- 记账
def load():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {'steps': []}


def save(s):
    """几个步骤可能同时在跑：写之前加锁、和文件里现有的内容合并，不互相覆盖。"""
    import os
    OUT.mkdir(parents=True, exist_ok=True)
    lock = OUT / 'state.lock'
    for _ in range(200):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            time.sleep(0.05)
    else:
        fd = None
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


def spent(s=None):
    return sum(x['spent'] for x in (s or load())['steps'])


def step(name, max_cost, fn, *args):
    """可以几步同时跑：总花费按「本轮开始时的余额 − 现在的余额」算，每步自己的 spent 在并行时只是参考。"""
    s = load()
    before = P.generations_left()
    if 'baseline' not in s:
        s['baseline'] = before
        save(s)
    done = s['baseline'] - before
    if done + max_cost > BUDGET:
        raise SystemExit(f'[{name}] 最多要 {max_cost} 次，已花 {done:g}，会超过上限 {BUDGET}，没做。')
    t0 = time.time()
    extra = fn(s, *args) or {}
    after = P.generations_left()
    s = load()
    rec = {'step': name, 'spent': before - after, 'seconds': int(time.time() - t0), 'left': after,
           'time': time.strftime('%Y-%m-%d %H:%M:%S')}
    rec.update(extra)
    s['steps'].append(rec)
    save(s)
    print(f'[{name}] 花了 {rec["spent"]:g} 次，用时 {rec["seconds"]} 秒；本轮共 {s["baseline"] - after:g}/{BUDGET}，余额 {after:g}',
          flush=True)


# ---------------------------------------------------------------- 角色
def _make_character(s, key, desc, size, template, seed):
    r = P.create_character(desc, size=size, view='low top-down', seed=seed, name=f'showroom {key}',
                           template_id=template, detail='low detail', outline='single color black outline',
                           note=f'样板间：{key}')
    s.setdefault('chars', {})[key] = {'id': r['character_id']}
    save(s)
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        print('失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:600])
        return {'failed': True}
    P.fetch_character(r['character_id'], OUT / key)
    return {}


def _animate(s, key, anim_key, note, **params):
    cid = s['chars'][key]['id']
    gid = s['chars'][key].get('anims', {}).get(anim_key)
    if gid:
        params['animation_group_id'] = gid
    r = P.animate(cid, note=note, **params)
    s['chars'][key].setdefault('anims', {})[anim_key] = r.get('animation_group_id')
    save(s)
    done = P.wait_jobs(r.get('background_job_ids') or [])
    bad = [j for j, v in done.items() if v.get('status') != 'completed']
    for j in bad:
        print('失败', j[:8], json.dumps(done[j].get('last_response'), ensure_ascii=False)[:500])
    P.fetch_character(cid, OUT / key)
    return {'failed_jobs': len(bad), 'anim': anim_key, 'directions': r.get('directions')}


def do_knight(s):
    return _make_character(s, 'knight', KNIGHT, 48, 'mannequin', 2311)


def do_knight_runtest(s):
    a = _animate(s, 'knight', 'run_skel', '骑士跑步 skeleton-v3 试 south', mode='skeleton-v3',
                 template_animation_id='running-8-frames', directions=['south'],
                 target_palette=PAL.target_palette('base'))
    b = _animate(s, 'knight', 'run_pmm', '骑士跑步 pixminimax 试 south', template_action='running',
                 directions=['south'], target_palette=PAL.target_palette('base'))
    return {'skel': a, 'pmm': b}


def do_knight_run(s, how):
    rest = [d for d in P.DIRS8 if d != 'south']
    if how == 'skeleton':
        return _animate(s, 'knight', 'run_skel', '骑士跑步 skeleton-v3 其余 7 向', mode='skeleton-v3',
                        template_animation_id='running-8-frames', directions=rest,
                        target_palette=PAL.target_palette('base'))
    return _animate(s, 'knight', 'run_pmm', '骑士跑步 pixminimax 其余 7 向', template_action='running',
                    directions=rest, target_palette=PAL.target_palette('base'))


def do_enemy(s, key):
    e = ENEMIES[key]
    if key not in s.get('chars', {}):
        r = _make_character(s, key, e['desc'], e['size'], e['template'], 2312 if key == 'rat' else 2313)
        if r.get('failed'):
            return r
        s = load()
    return _animate(s, key, 'walk', f'{key} 朝右走', template_action='walking', directions=['east'],
                    target_palette=PAL.target_palette('enemy'))


# ---------------------------------------------------------------- 道具、地砖
def do_props(s, *names):
    names = names or tuple(PROPS)
    got = {}
    for i, n in enumerate(names):
        w, h, d = PROPS[n]
        k = len([x for x in (OUT / 'props').glob(f'{n}_*.png')]) if (OUT / 'props').exists() else 0
        r = P.create_image_pixen(f'{d}, single game prop, no ground, no grass, no base platform, {FLAT}', w, h, note=f'道具 {n}', view='low top-down',
                                 outline='single color black outline', no_background=True, seed=2400 + 17 * i + k)
        (OUT / 'props').mkdir(parents=True, exist_ok=True)
        p = OUT / 'props' / f'{n}_{k}.png'
        p.write_bytes(base64.b64decode(r['image']['base64']))
        got[n] = p.name
        print('  ', n, '→', p.name, flush=True)
    return {'props': got}


def do_tiles(s):
    r = P.create_tiles_pro(TILES, note='地砖', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           outline_mode='outline', target_palette=PAL.target_palette('base'), seed=2500)
    s['tiles_id'] = r['tile_id']
    save(s)
    P.wait_job(r['background_job_id'], quiet=True)
    t = P.get_tiles_pro(r['tile_id'])
    (OUT / 'tiles').mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, OUT / 'tiles' / f'{k}.png')
    return {'tiles': len(urls)}


def do_fetch(s):
    for key, c in s.get('chars', {}).items():
        info = P.fetch_character(c['id'], OUT / key)
        print(key, len(info['rotations']), [(a['folder'], a['directions']) for a in info['animations']])
    return {}


def do_mapobj(s, *names):
    """用 /map-objects 出道具（专给地图道具的接口，透明底）。价格文档没写，靠前后余额量。"""
    got = {}
    for i, n in enumerate(names):
        w, h, d = PROPS[n]
        k = len(list((OUT / 'props').glob(f'{n}_*.png')))
        body = {'description': f'{d}, single object, no ground, no grass', 'image_size': {'width': w, 'height': h},
                'view': 'low top-down', 'outline': 'single color outline', 'shading': 'basic shading',
                'seed': 2600 + 13 * i + k}
        r = P.call('POST', '/map-objects', body)
        P.log_usage('/map-objects', body, r, f'道具 {n}（map-objects）')
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            print('失败', n, json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
            continue
        img = (j.get('last_response') or {}).get('image')   # 实测：base64 字符串，1 次
        if not isinstance(img, str) or not img:
            print('没找到图', n)
            continue
        p = OUT / 'props' / f'{n}_{k}.png'
        p.write_bytes(base64.b64decode(img))
        got[n] = p.name
        print('  ', n, '→', p.name, flush=True)
    return {'props': got}


MOTION = {'stride': 1.4, 'arm_swing': 1.25, 'leg_extension': 0.6, 'posture': 0.0}


def do_knight_skel2(s, *dirs):
    """skeleton-v3，加大步幅和摆臂，新开一个动作组（run_skel2）。不给朝向就只做 south。"""
    dirs = list(dirs) or ['south']
    return _animate(s, 'knight', 'run_skel2', f'骑士跑步 skeleton-v3 加大步幅 {dirs}', mode='skeleton-v3',
                    template_animation_id='running-8-frames', directions=dirs, motion_adjustments=MOTION,
                    target_palette=PAL.target_palette('base'))


def do_enemy_dir(s, key, direction):
    """给小怪的走路动作补一个朝向（同一组）。"""
    return _animate(s, key, 'walk', f'{key} 走路补 {direction}', template_action='walking', directions=[direction],
                    target_palette=PAL.target_palette('enemy'))


GLIDE = ('gliding forward on the small wheels in the heels of his metal boots, not walking, both feet side by side and still '
         'on the ground, knees slightly bent, body leaning forward, sword held low at his side, '
         'hair and backpack steady, a gentle up and down bob, seamless loop')


def do_knight_glide(s, *dirs):
    """滑行：skeleton-v3 + 文字动作，一套 3D 动作给所有朝向用（同步）。不给朝向就只做 east。"""
    dirs = list(dirs) or ['east']
    return _animate(s, 'knight', 'glide', f'骑士滑行 skeleton-v3 {dirs}', mode='skeleton-v3',
                    action_description=GLIDE, animation_name='glide', frame_count=6, directions=dirs,
                    target_palette=PAL.target_palette('base'))


GLIDE_STATE = ('change only his pose to a fast gliding stance: rolling forward on the small wheels in his boot heels, '
               'one foot slightly ahead of the other, knees bent, upper body clearly leaning forward into the motion, '
               'sword held low and pointing back, short white hair swept back by the wind. '
               'Keep the same outfit, backpack and colors. No fire, no smoke, no motion lines.')


def do_knight_glide_state(s):
    """滑行姿势做成角色状态：一次改 8 个朝向，每个朝向 1 帧。48px 约 10 次。"""
    cid = s['chars']['knight']['id']
    r = P.create_state(cid, GLIDE_STATE, state_name='glide', use_color_palette_from_reference=True, seed=2700,
                       note='骑士滑行姿势（状态）')
    s.setdefault('chars', {})['knight_glide'] = {'id': r['character_id']}
    save(s)
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        print('失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:600])
        return {'failed': True}
    P.fetch_character(r['character_id'], OUT / 'knight_glide')
    return {}


GLIDE_LOOP = ('gliding forward on the small wheels in his boot heels, holding the same crouched gliding pose, '
              'legs and feet do not move, short white hair and the leather coat tails flutter in the wind, '
              'backpack straps sway a little, body gently bobs up and down, no fire, seamless loop')


def do_glide_loop(s, mode='v3', *dirs):
    """滑行循环：在滑行姿势那个角色（knight_glide）上做动作。mode = v3 | pixminimax。不给朝向就只做 east。"""
    dirs = list(dirs) or ['east']
    params = dict(action_description=GLIDE_LOOP, animation_name=f'glide loop {mode}', frame_count=8,
                  directions=dirs, target_palette=PAL.target_palette('base'))
    params['mode'] = mode
    return _animate(s, 'knight_glide', f'glide_loop_{mode}', f'骑士滑行循环 {mode} {dirs}', **params)


SHEATH_STATE = ('his sword is now sheathed in a brown leather scabbard hanging at his left hip, '
                'he holds no sword and nothing in his hands, both hands are empty fists, '
                'there is exactly one sword and it stays in the scabbard. '
                'Keep the same gliding pose, outfit, backpack, hair and colors. No fire, no smoke.')

SHEATH_LOOP = ('gliding forward on the small wheels in his boot heels, holding the same crouched gliding pose, '
               'legs and feet do not move, the sword stays in the scabbard at his hip, hands stay empty, '
               'short white hair and the leather coat tails flutter in the wind, body gently bobs up and down, '
               'no fire, seamless loop')


def do_sheath_state(s):
    """在滑行姿势那个角色上改：剑收进左腰的剑鞘、手里不拿东西。一次改 8 个朝向，约 10 次。"""
    cid = s['chars']['knight_glide']['id']
    r = P.create_state(cid, SHEATH_STATE, state_name='glide sheathed', use_color_palette_from_reference=True,
                       seed=2800, note='骑士滑行：剑收进腰间剑鞘（状态）')
    s.setdefault('chars', {})['knight_sheath'] = {'id': r['character_id']}
    save(s)
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        print('失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:600])
        return {'failed': True}
    P.fetch_character(r['character_id'], OUT / 'knight_sheath')
    return {}


def do_sheath_loop(s, *dirs):
    """剑入鞘版的滑行循环（v3，8 帧，每个朝向约 1 次）。"""
    dirs = list(dirs) or ['east']
    return _animate(s, 'knight_sheath', 'glide_loop_v3', f'骑士滑行循环（剑入鞘） {dirs}', mode='v3',
                    action_description=SHEATH_LOOP, animation_name='glide loop sheathed', frame_count=8,
                    directions=dirs, target_palette=PAL.target_palette('base'))


def do_sheath_loop_redo(s, direction, tag='r2'):
    """单独重做一个朝向（新开一个动作组），剑鞘贴紧不甩。"""
    text = SHEATH_LOOP.replace('the sword stays in the scabbard at his hip',
                               'the scabbard stays still and tight against his hip and never swings out')
    return _animate(s, 'knight_sheath', f'glide_loop_{tag}_{direction}', f'骑士滑行循环（剑入鞘）重做 {direction}',
                    mode='v3', action_description=text, animation_name=f'glide loop sheathed {tag}',
                    frame_count=8, directions=[direction], seed=2900, target_palette=PAL.target_palette('base'))


STEPS = {'knight': (3, do_knight), 'knight_runtest': (6, do_knight_runtest), 'knight_run': (28, do_knight_run),
         'enemy': (4, do_enemy), 'props': (6, do_props), 'tiles': (15, do_tiles), 'mapobj': (6, do_mapobj), 'knight_skel2': (4, do_knight_skel2), 'enemy_dir': (2, do_enemy_dir), 'knight_glide': (4, do_knight_glide), 'knight_glide_state': (15, do_knight_glide_state), 'glide_loop': (2, do_glide_loop), 'sheath_state': (11, do_sheath_state), 'sheath_loop': (1, do_sheath_loop), 'sheath_redo': (1, do_sheath_loop_redo), 'fetch': (0, do_fetch)}

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    name = sys.argv[1] if len(sys.argv) > 1 else ''
    if name == 'spent':
        st = load()
        for x in st['steps']:
            print(f'{x["time"]} {x["step"]:15s} {x["spent"]:g}')
        print(f'合计 {st.get("baseline", 0) - P.generations_left():g}/{BUDGET}（按余额算）')
        raise SystemExit(0)
    if name not in STEPS:
        raise SystemExit(__doc__)
    cost, fn = STEPS[name]
    args = sys.argv[2:]
    if name == 'knight_run':
        cost = 7 if args and args[0] == 'pixminimax' else 28
    if name == 'props':
        cost = len(args) or len(PROPS)
    if name == 'mapobj':
        cost = 5 * len(args)
    if name == 'glide_loop':
        cost = max(1, len(args) - 1)
    if name == 'sheath_loop':
        cost = max(1, len(args))
    if name in ('knight_skel2', 'knight_glide'):
        cost = 4 * max(1, len(args))
    try:
        step(name + ('_' + '_'.join(args) if args else ''), cost, fn, *args)
    except P.ApiError as e:
        raise SystemExit(str(e))
