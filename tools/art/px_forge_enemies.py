"""第二关锻造室的六种机械敌人（2026-11-28 Jacky：「可以，开做」；方案 docs/调研/锻造室-机械敌人.md，概念图 review/美术样张/锻造室/概念_敌人阵容_带名字.png）。

    python tools/art/px_forge_enemies.py chars [名字 ...]           建角色（8 朝向，只用朝右；每个约 2 次）
    python tools/art/px_forge_enemies.py anim <名字> <动作> [朝向]    给角色加一个动作（一个朝向约 1 次）
    python tools/art/px_forge_enemies.py redo <名字> <动作> <朝向> [种子 ...]   质检不过的动作换种子重出
    python tools/art/px_forge_enemies.py remake <名字> <朝向> [种子 ...]       底图自带洞的角色换种子重建（每个种子约 2 次）
    python tools/art/px_forge_enemies.py elite <名字> [种子]          精英：普通怪放大 1.5 倍当参考建 <名字>_elite（之后 anim / redo 用 <名字>_elite）
    python tools/art/px_forge_enemies.py fetch <名字>                重新下载（不花次数）
    python tools/art/px_forge_enemies.py restyle <名字> [种子 ...]    在现在的角色上改一句（RESTYLE），候选 r<种子>
    python tools/art/px_forge_enemies.py adopt <名字> r<种子>         用改过的候选顶替（原角色和精英挪到 _old/<名字>_striped），之后重出动作、重建精英

角色状态记在 raw/art/pixellab/production/forge_enemies/state.json；记账走 px_production.step。
颜色按方案：身子暖色（暗铁、黄铜、锈棕）好在冷蓝灰钢板地上跳出来；每台只有一点毒绿的灯（眼睛、镜头、核心）。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402

OUT = PR.OUT / 'forge_enemies'
STATE = OUT / 'state.json'

LOOK = ('a machine built in a forge, no flesh at all, warm dark iron, brass and rusty orange-brown riveted plates, '
        'its only light is one small glowing toxic green part, simple readable shapes, flat colors, no cast shadow')

CHARS = {
    'roller': dict(size=32, template='custom', desc=(
        'tiny enemy robot that is a single rolling brass cog wheel standing upright, a small riveted iron body sits in the hub '
        'with one glowing toxic green eye, ' + LOOK)),
    'welder': dict(size=44, template='mannequin', desc=(
        'hunched two-legged worker robot enemy, a boiler-shaped riveted torso, thin jointed iron legs, one arm ends in a welding '
        'torch with a tiny flame tip, a round glowing toxic green visor, ' + LOOK)),
    'drone': dict(size=32, template='custom', desc=(
        'small flying drone robot enemy, a round riveted body with two small spinning brass rotors on top, a magnetic grabber '
        'claw dangling underneath, one glowing toxic green lens, flying, ' + LOOK)),
    'ramcart': dict(size=68, template='custom', desc=(
        'big heavy boxy armored cart robot enemy on thick iron wheels, a huge steel battering ram piston sticking out of its front, '
        'exhaust pipes on top, two glowing toxic green headlights, a riveted rusty iron band along its side, ' + LOOK)),
    'mortar': dict(size=68, template='custom', desc=(
        'big squat tracked turret robot enemy on caterpillar tracks, a short wide mortar barrel pointing up at an angle with glowing '
        'molten slag inside it, one glowing toxic green sensor eye, ' + LOOK)),
    'bomb': dict(size=40, template='custom', desc=(
        'small round pot-bellied boiler robot enemy on two stubby iron legs, a pressure gauge on its side, a little whistle chimney '
        'on top, one glowing toxic green eye, ' + LOOK)),
}

V3 = lambda desc: dict(mode='v3', frame_count=8, action_description=desc)  # noqa: E731
# 死法（2026-11-28）：机器没有血，倒下是散架 / 炸开；最后一帧是躺在地上的残骸（代码把它留一会儿再变灰收走）
ATTACHED = 'every part stays attached to the body, no flying pieces, no sparks, no smoke puffs, no loose particles'
DEATH = {
    'death': 'is destroyed: it shudders, sparks fly out of its joints, then it falls apart and collapses backwards into a pile of broken '
             'parts lying flat on the ground, and stays there as a broken wreck',
    'death2': 'is destroyed: a small burst of sparks and smoke pops out of its body, plates fly off, it tips over sideways and lies '
              'on the ground as a smoking broken wreck',
    # 2026-11-28 质检：上面两种按描述就会画出飞出去的火星、甲片——散点（≤6 格的碎块）质检一律不放，逐帧补也补不掉。
    # 这一种所有零件都连在身上（火光、碎片让代码的倒地特效来出）
    'death3': 'is destroyed: it jolts and shudders, its glowing light flickers and goes dark, then it slumps and collapses onto the '
              'ground as one dented broken heap; every part stays attached to the body, no flying pieces, no sparks, no smoke puffs, '
              'no loose particles',
    # 无人机、炉渣炮倒下时旋翼 / 炮管和身子之间常留 1–2 格的缝（小洞）、或者掉下来成散点：这一种让它整个缩成一坨
    'death4': 'is destroyed: its light goes dark and it sinks down and folds in on itself into one compact solid dented heap pressed '
              'flat against the ground; all of its parts stay pressed tightly together with no gaps between them, nothing falls off, '
              'no flying pieces, no sparks, no smoke',
    # 2026-11-28 Jacky 定了样子，每种补到 5 种死法：都照 death3 / death4 的路子（零件连在身上、不飞碎片），动作各不一样
    'death5': 'is destroyed: its light goes dark and it topples forward onto its front and lies flat face down, dented and still; '
              + ATTACHED,
    'death6': 'is destroyed: it spins halfway around, wobbles, then keels over onto its back and lies still as its light flickers out; '
              + ATTACHED,
    'death7': 'is destroyed: its legs or wheels buckle and it drops straight down, crumpling into a squashed dented heap, its light '
              'goes dark; ' + ATTACHED,
    'death8': 'is destroyed: it shudders hard, rears back, then slumps over sideways and lies on its side, dented and still, its light '
              'goes dark; ' + ATTACHED,
}
ACTIONS = {
    'roller': {'walk': V3('rolling forward fast, the cog wheel turns, the little body in the hub stays upright, a smooth seamless loop')},
    'welder': {'walk': dict(template_action='walking'),
               # 第一版写的「喷一股火」会带出飞散的火星（散点）：改成一整股连在焊枪嘴上的火（2026-11-28）
               'torch': V3('stops and leans forward, the welding torch arm flares into one short solid bright flame jet attached to '
                           'the torch nozzle, the flame is a single connected shape with no loose sparks, then the flame dies and it '
                           'settles back to the starting pose')},
    'drone': {'walk': V3('hovering in the air, the two rotors spinning, the body bobbing gently up and down, the claw swaying, '
                         'a smooth seamless loop')},
    'ramcart': {'walk': V3('driving forward slowly, the thick wheels turning, exhaust puffing, a smooth seamless loop'),
                'charge': V3('charging forward at full speed, wheels spinning fast, the battering ram thrust forward, the cart leaning '
                             'forward, exhaust smoke, a smooth seamless loop'),
                # 收尾（2026-11-28）：第一版冲锋和走路几乎一样。车身整个往前压、撞锤伸得更长，一眼看得出在冲
                'charge2': V3('ramming forward at full speed: the whole cart tilts steeply forward with its nose down and its rear lifted, '
                              'the battering ram piston is pushed far out in front, much longer than when driving, the wheels spin fast '
                              'and the cart shakes; every part stays attached, no smoke puffs, a smooth seamless loop'),
                # charge2 车身还是几乎不动：点名变化最大的两样——撞锤伸出去一倍长、车灯变亮
                'charge3': V3('full-speed ram attack loop: the steel battering ram shoots far out of the front of the cart and stays '
                              'extended at double its normal length, the two headlights blaze bright, the front of the cart dips low, '
                              'the wheels spin fast; every part stays attached, no smoke puffs, a smooth seamless loop')},
    'mortar': {'walk': V3('crawling forward slowly on its caterpillar tracks, the treads turning, a smooth seamless loop'),
               'fire': V3('stands still and fires the mortar once: the barrel kicks down from the recoil and one solid round flash of '
                          'glowing slag appears attached to the muzzle, a single connected shape with no loose particles, then it '
                          'settles back to the starting pose'),
               # 收尾（2026-11-28）：第一版炮口闪白光、炮尾喷绿。炮口喷出一大团亮橙铁水光（色板多给一条铁水橙，同锻造室地图的 MOLTEN）
               'fire2': dict(V3('stands still and fires the mortar once: the barrel kicks down from the recoil and one big round blob of '
                                'glowing bright orange and yellow molten iron bursts out of the muzzle, attached to the muzzle, then it shrinks '
                                'back into the barrel and the mortar settles back to the starting pose; nothing comes out of the back, '
                                'no green, no loose particles'),
                             palette=['#5c1a0c', '#8a2a10', '#c0481a', '#f08a2a', '#ffd27a']),
               # fire2 的闪光跑到了炮管另一头：这台的炮口就是挂着绿镜头的那一头（右端），点名从那一头出
               'fire3': dict(V3('fires once: the green lens at the right end of the cannon barrel slides open and a big round blob of '
                                'glowing bright orange molten iron bursts out of that right end of the barrel, the barrel kicks back, '
                                'then the glow fades and the lens closes again; nothing comes out of the left end, no green flash, '
                                'every part stays attached, no loose particles'),
                             palette=['#5c1a0c', '#8a2a10', '#c0481a', '#f08a2a', '#ffd27a'])},
    'bomb': {'walk': V3('waddling forward on its stubby legs, rocking from side to side, a smooth seamless loop'),
             'fuse': V3('trembling and swelling with pressure, the gauge needle spins, steam whistles out of the chimney, '
                        'the belly glows hotter and hotter, a smooth seamless loop')},
}


def load():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}


def save(st):
    OUT.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding='utf-8')


def edit_json(path, fn):
    """几条出图进程同时跑时，state.json / chosen.json 只许「加锁 → 现读 → 改 → 写」，
    不许开头读一份、跑完再整份写回（2026-11-28 踩过：重建焊工的进程把我改好的滚轮仔编号写回了旧的，后面两段动作出在了错的角色上）"""
    import os
    import time
    lock = Path(str(path) + '.lock')
    for _ in range(600):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if time.time() - lock.stat().st_mtime > 60:      # 别的进程死在锁里
                lock.unlink(missing_ok=True)
            time.sleep(0.1)
    else:
        raise SystemExit(f'{lock} 一直被占着')
    try:
        d = json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).exists() else {}
        out = fn(d)
        d = d if out is None else out
        Path(path).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding='utf-8')
        return d
    finally:
        os.close(fd)
        lock.unlink(missing_ok=True)


def do_chars(s, *keys):
    st = load()
    jobs = {}
    for i, key in enumerate(keys or CHARS):
        c = CHARS[key]
        r = P.create_character(c['desc'], size=c['size'], view='low top-down', seed=7000 + 41 * i,
                               name=f'forge {key}', template_id=c['template'], detail='low detail',
                               outline='single color black outline', note=f'锻造室敌人：{key}')
        edit_json(STATE, lambda d, k=key, v={'id': r['character_id']}: d.__setitem__(k, v))
        jobs[r['background_job_id']] = key
    done = P.wait_jobs(list(jobs))
    got = {}
    for j, key in jobs.items():
        if done[j].get('status') != 'completed':
            print('失败', key, json.dumps(done[j].get('last_response'), ensure_ascii=False)[:300])
            continue
        P.fetch_character(st[key]['id'], OUT / key)
        got[key] = 'ok'
        print('  ', key, 'ok', flush=True)
    return {'chars': got}


def animate_retry(cid, note='', **params):
    """同时在跑的任务满了网站回 429（没接单、不扣次数）：等一会儿再交（2026-11-28 几条出图线一起跑时撞上过，丢了几段）"""
    import time
    for _ in range(40):
        try:
            return P.animate(cid, note=note, **params)
        except Exception as e:  # noqa: BLE001
            if '429' not in str(e):
                raise
            time.sleep(30)
    raise SystemExit('429 等了 20 分钟还是满的')


def base_key(key):
    """精英（<怪>_elite）用普通怪的动作描述"""
    return key[:-len('_elite')] if key.endswith('_elite') else key


def action_params(key, kind):
    """一段动作的接口参数；ACTIONS 里带 palette 的在敌人色板上多加这几个颜色"""
    a = ACTIONS[base_key(key)]
    params = dict(a[kind]) if kind in a else V3('the machine ' + DEATH[kind])
    extra = params.pop('palette', None)
    tp = PAL.target_palette('enemy')
    if extra:
        tp = {'colors': list(dict.fromkeys(tp['colors'] + extra)), 'name': tp['name'] + ' + molten'}
    params['target_palette'] = tp
    return params


def do_anim(s, key, kind, direction='east'):
    st = load()
    cid = st[key]['id']
    params = action_params(key, kind)
    params.update(directions=[direction], animation_name=f'{kind} {direction}')
    r = animate_retry(cid, note=f'锻造室敌人：{key} {kind} {direction}', **params)
    done = P.wait_jobs(r.get('background_job_ids') or [])
    bad = [j for j, v in done.items() if v.get('status') != 'completed']
    for j in bad:
        print('失败', key, kind, json.dumps(done[j].get('last_response'), ensure_ascii=False)[:300])
    P.fetch_character(cid, OUT / key)
    print('  ', key, kind, 'ok' if not bad else 'failed', flush=True)
    return {'anim': f'{key}:{kind}:{direction}', 'failed_jobs': len(bad)}


CHOSEN = OUT / 'chosen.json'


def _qc_folder(folder):
    """原始帧逐帧质检：小洞 / 散点 / 断块都是 0 才算过（死法里故意飞出去的碎片除外，那个另说）"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import sprite_qc as Q  # noqa: E402
    from PIL import Image
    out = []
    for f in sorted(Path(folder).glob('*.png')):
        r, _ = Q.check(Image.open(f))
        out.append(r['small_holes'] == 0 and r['strays'] == 0 and r['parts'] == 0)
    return out


def do_redo(s, key, kind, direction, *seeds):
    """质检不过的动作换种子重出：每个种子一版，下载后对原始帧跑质检，记下最好的那版（整段全过优先、坏帧最少）到 chosen.json，导出时用它"""
    st = load()
    cid = st[key]['id']
    jobs = []
    for sd in seeds or ('8101', '8102', '8103'):
        params = action_params(key, kind)
        params.update(directions=[direction], animation_name=f'{kind}#{sd} {direction}', seed=int(sd))
        r = animate_retry(cid, note=f'锻造室敌人重出：{key} {kind} 种子 {sd}', **params)
        jobs.append((sd, r.get('animation_group_id'), r.get('background_job_ids') or []))
    done = P.wait_jobs([j for _, _, js in jobs for j in js])
    c = P.get_character(cid)
    by_gid = {a.get('animation_group_id'): a for a in (c.get('animations') or [])}
    best = None
    for sd, gid, js in jobs:
        a = by_gid.get(gid)
        if not a or not all(done.get(j, {}).get('status') == 'completed' for j in js):
            print('失败', key, kind, sd)
            continue
        folder = OUT / key / 'redo' / f'{kind}_{sd}'
        for d in a.get('directions') or []:
            if d['direction'] != direction:
                continue
            for i, url in enumerate(d.get('frames') or []):
                P._download(url, folder / direction / f'{i:02d}.png')
        res = _qc_folder(folder / direction)
        n_ok = sum(res)
        print(f'  {key} {kind} 种子 {sd}：{n_ok}/{len(res)} 帧过关' + ('  ← 整段全过' if n_ok == len(res) else ''), flush=True)
        score = (n_ok == len(res), n_ok - len(res))
        if best is None or score > best[0]:
            best = (score, str(folder.relative_to(OUT)), n_ok, len(res))
    if best:
        k = f'{key}:{kind}:{direction}'

        def put(chosen):
            old = chosen.get(k)
            # 旧记录指向的文件夹不在了（角色重建后旧版挪去 _old）就不算数
            if old is None or not (OUT / old['folder']).exists() or tuple(best[0]) > tuple(old.get('score', (False, -99))):
                chosen[k] = {'folder': best[1], 'ok': best[2], 'frames': best[3], 'score': list(best[0])}
        edit_json(CHOSEN, put)
    return {'redo': f'{key}:{kind}', 'best': best[1:] if best else None}


# 重建角色时补的话（2026-11-28 质检：滚轮仔、焊工、无人机的底图自带小洞——齿轮环和轮毂之间、焊枪和火之间、旋翼上的缝；
# 动作从底图长出来，换动作种子修不好，只能换角色）
SOLID = {
    'roller': 'the cog wheel is one solid filled disc with teeth around it, the hub body fills the middle completely, no spokes, '
              'no see-through gaps anywhere inside the wheel',
    'welder': 'the welding torch flame is attached directly to the torch nozzle with no gap',
    'drone': 'the two rotors are drawn as solid filled brass discs, no gaps or see-through slits in the rotors or anywhere in the body',
}


def _base_ok(folder, direction):
    """角色底图（要用的那个朝向）质检：小洞 / 散点 / 断块都是 0 才算过"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import sprite_qc as Q  # noqa: E402
    from PIL import Image
    r, _ = Q.check(Image.open(Path(folder) / 'rotations' / f'{direction}.png'))
    return r['small_holes'], r['strays'], r['parts']


def do_remake(s, key, direction, *seeds):
    """底图有洞的角色换种子重建：每个种子建一个候选（约 2 次），下载后查要用的那个朝向；第一个全过的顶替原角色
    （原角色的文件夹整个挪到 _old/<名字>，chosen.json 里它的记录删掉——旧动作不能跟新角色混用）"""
    import shutil
    st = load()
    c = CHARS[key]
    desc = c['desc'].replace(', ' + LOOK, ', ' + SOLID.get(key, '') + ', ' + LOOK)
    jobs = {}
    for sd in seeds or ('7301', '7302', '7303'):
        r = P.create_character(desc, size=c['size'], view='low top-down', seed=int(sd), name=f'forge {key} {sd}',
                               template_id=c['template'], detail='low detail', outline='single color black outline',
                               note=f'锻造室敌人重建：{key} 种子 {sd}')
        jobs[r['background_job_id']] = (sd, r['character_id'])
    done = P.wait_jobs(list(jobs))
    pick = None
    tried = {}
    for j, (sd, cid) in jobs.items():
        if done[j].get('status') != 'completed':
            print('失败', key, sd)
            continue
        folder = OUT / '_cand' / f'{key}_{sd}'
        P.fetch_character(cid, folder)
        q = _base_ok(folder, direction)
        tried[sd] = q
        print(f'  {key} 种子 {sd}：洞 {q[0]} 散点 {q[1]} 断块 {q[2]}' + ('  ← 过' if q == (0, 0, 0) else ''), flush=True)
        if q == (0, 0, 0) and pick is None:
            pick = (sd, cid, folder)
    if pick:
        sd, cid, folder = pick
        old = OUT / key
        if old.exists():
            dst = OUT / '_old' / key
            if dst.exists():
                shutil.rmtree(dst)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old), str(dst))
        shutil.copytree(folder, old)
        def put(d):
            d.setdefault('_old', {})[key] = d.get(key)
            d[key] = {'id': cid, 'seed': sd}
        edit_json(STATE, put)
        edit_json(CHOSEN, lambda ch: {k: v for k, v in ch.items() if not k.startswith(key + ':')})
    return {'remake': key, 'tried': tried, 'picked': pick[0] if pick else None}


# ---- 精英（2026-11-28 Jacky 定了样子以后：照第一关 tools/art/px_elite.py 的做法，造型和普通怪一模一样，原生 1.5 倍重画）
DIRS = {'roller': 'south-east', 'welder': 'east', 'drone': 'south-east', 'ramcart': 'east', 'mortar': 'east', 'bomb': 'south-east'}
ELITE_SCALE = 1.5


def _b64(im):
    import base64
    import io
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode(), 'format': 'png'}


def _resize(im, desc, direction, note):
    """PixelLab /resize：像素画智能放大到 1.5 倍（画布边长取 4 的倍数）"""
    import base64
    import io
    from PIL import Image
    w, h = im.size
    tw, th = int(round(w * ELITE_SCALE / 4)) * 4, int(round(h * ELITE_SCALE / 4)) * 4
    body = {'description': desc, 'reference_image': _b64(im), 'reference_image_size': {'width': w, 'height': h},
            'target_size': {'width': tw, 'height': th}, 'view': 'low top-down', 'direction': direction, 'no_background': True}
    r = P.call('POST', '/resize', body, timeout=300)
    P.log_usage('/resize', body, r, note)
    img = r.get('image') or {}
    data = img.get('base64') if isinstance(img, dict) else img
    if not data and r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        img = (j.get('last_response') or {}).get('image') or {}
        data = img.get('base64') if isinstance(img, dict) else img
    return Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')


def char_desc(key):
    """建角色用的描述（重建过的三种带上「画实、不留缝」那句）"""
    c = CHARS[key]
    return c['desc'].replace(', ' + LOOK, ', ' + SOLID[key] + ', ' + LOOK) if key in SOLID else c['desc']


def do_elite(s, key, seed='6100'):
    """普通怪的南、要用的那个朝向图 → /resize 放大 1.5 倍 → v3 参考模式建精英角色 <怪>_elite；下载后查要用的朝向底图"""
    from PIL import Image
    desc = char_desc(key)
    direction = DIRS[key]
    ek = key + '_elite'
    ref = OUT / ek / 'ref'
    ref.mkdir(parents=True, exist_ok=True)
    big = {}
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import sprite_qc as Q
    for d in dict.fromkeys(['south', direction]):
        im = Image.open(OUT / key / 'rotations' / f'{d}.png').convert('RGBA')
        # 放大出来的参考图自带小洞，精英会照着画出同一个洞（2026-11-28 去警示条的冲车：两个种子都是 (69, 36) 那两格）：参考图过质检才用，最多放大 4 次
        for _ in range(4):
            big[d] = _resize(im, desc, d, f'锻造室精英 {key} 放大 {d}')
            holes = Q.check(big[d])[0]['small_holes']
            print('  放大', d, im.size, '→', big[d].size, '小洞', holes, flush=True)
            if holes == 0:
                break
        big[d].save(ref / f'{d}.png')
    body = {'description': desc, 'reference_image': _b64(big['south']), 'direction_images': {direction: _b64(big[direction])},
            'n_directions': 8, 'view': 'low top-down', 'template_id': CHARS[key]['template'], 'no_background': True,
            'name': f'forge elite {key}', 'seed': int(seed)}
    r = P.call('POST', '/create-character-v3', body, timeout=300)
    P.log_usage('/create-character-v3', body, r, f'锻造室精英 {key}')
    edit_json(STATE, lambda d: d.__setitem__(ek, {'id': r['character_id'], 'seed': seed}))
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            print('失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
            return {'elite': ek, 'failed': True}
    P.fetch_character(r['character_id'], OUT / ek)
    q = _base_ok(OUT / ek, direction)
    print(f'  {ek} 底图：洞 {q[0]} 散点 {q[1]} 断块 {q[2]}' + ('  ← 过' if q == (0, 0, 0) else ''), flush=True)
    return {'elite': ek, 'base_qc': list(q)}


# ---- 改造型（2026-11-28 Jacky：中世纪的机械改造师不会有黄黑警示条的意识 → 冲车侧面那道黄黑条改成铆钉铁箍，造型不变）
RESTYLE = {
    'ramcart': 'the yellow and black striped band on its side is replaced by a plain riveted rusty iron band, no stripes anywhere, '
               'everything else stays exactly the same',
}


def do_restyle(s, key, *seeds):
    """在现在的角色上改一句（create-character-state），候选下载到 _cand/<名字>_r<种子>，查要用的朝向底图"""
    cid = load()[key]['id']
    res = {}
    for sd in seeds or ('8901', '8902'):
        r = P.create_state(cid, RESTYLE[key], note=f'锻造室敌人 {key} 去警示条 种子 {sd}', seed=int(sd), no_background=True,
                           use_color_palette_from_reference=True)
        if r.get('background_job_id'):
            j = P.wait_job(r['background_job_id'], quiet=True)
            if j.get('status') != 'completed':
                print('失败', key, sd, json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
                continue
        nid = r.get('character_id') or r.get('state_character_id') or r.get('new_character_id')
        folder = OUT / '_cand' / f'{key}_r{sd}'
        P.fetch_character(nid, folder)
        q = _base_ok(folder, DIRS[key])
        res[f'r{sd}'] = {'id': nid, 'qc': list(q)}
        print(f'  {key} 改 种子 {sd}：洞 {q[0]} 散点 {q[1]} 断块 {q[2]}' + ('  ← 过' if q == (0, 0, 0) else ''), flush=True)
    edit_json(STATE, lambda d: d.setdefault('cands', {}).setdefault(key, {}).update(res))
    return {'restyle': key, 'cands': res}


def do_adopt(s, key, cand):
    """用改过的候选顶替：原角色和它的精英整个挪到 _old/<名字>_striped，chosen.json 里它们的记录改名留底（旧动作不能跟新角色混用）"""
    import shutil
    c = load()['cands'][key][cand]
    for k in (key, key + '_elite'):
        old = OUT / k
        if old.exists():
            dst = OUT / '_old' / f'{k}_striped'
            if dst.exists():
                shutil.rmtree(dst)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old), str(dst))
    shutil.copytree(OUT / '_cand' / f'{key}_{cand}', OUT / key)

    def put(d):
        d.setdefault('_old', {})[key + '_striped'] = d.get(key)
        d.setdefault('_old', {})[key + '_elite_striped'] = d.pop(key + '_elite', None)
        d[key] = {'id': c['id'], 'seed': cand}
    edit_json(STATE, put)

    def mv(ch):
        out = {}
        for k2, v in ch.items():
            head, rest = k2.split(':', 1)
            out[(head + '_striped:' + rest) if head in (key, key + '_elite') else k2] = v
        return out
    edit_json(CHOSEN, mv)
    return {'adopt': key, 'cand': cand}


def do_fetch(s, key):
    P.fetch_character(load()[key]['id'], OUT / key)
    return {'fetch': key}


STEPS = {'restyle': (20, do_restyle), 'adopt': (0, do_adopt), 'chars': (20, do_chars), 'anim': (3, do_anim), 'redo': (10, do_redo), 'remake': (8, do_remake), 'elite': (8, do_elite), 'fetch': (0, do_fetch)}

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    name = sys.argv[1] if len(sys.argv) > 1 else ''
    if name not in STEPS:
        raise SystemExit(__doc__)
    cost, fn = STEPS[name]
    args = sys.argv[2:]
    try:
        PR.step('forge_enemy_' + name + ('_' + '_'.join(args) if args else ''), cost, fn, *args)
    except P.ApiError as e:
        raise SystemExit(str(e))
