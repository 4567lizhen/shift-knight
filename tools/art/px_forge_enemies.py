"""第二关锻造室的六种机械敌人（2026-11-28 Jacky：「可以，开做」；方案 docs/调研/锻造室-机械敌人.md，概念图 review/美术样张/锻造室/概念_敌人阵容_带名字.png）。

    python tools/art/px_forge_enemies.py chars [名字 ...]           建角色（8 朝向，只用朝右；每个约 2 次）
    python tools/art/px_forge_enemies.py anim <名字> <动作> [朝向]    给角色加一个动作（一个朝向约 1 次）
    python tools/art/px_forge_enemies.py fetch <名字>                重新下载（不花次数）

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
        'exhaust pipes on top, two glowing toxic green headlights, a yellow and black hazard stripe on its side, ' + LOOK)),
    'mortar': dict(size=68, template='custom', desc=(
        'big squat tracked turret robot enemy on caterpillar tracks, a short wide mortar barrel pointing up at an angle with glowing '
        'molten slag inside it, one glowing toxic green sensor eye, ' + LOOK)),
    'bomb': dict(size=40, template='custom', desc=(
        'small round pot-bellied boiler robot enemy on two stubby iron legs, a pressure gauge on its side, a little whistle chimney '
        'on top, one glowing toxic green eye, ' + LOOK)),
}

V3 = lambda desc: dict(mode='v3', frame_count=8, action_description=desc)  # noqa: E731
# 死法（2026-11-28）：机器没有血，倒下是散架 / 炸开；最后一帧是躺在地上的残骸（代码把它留一会儿再变灰收走）
DEATH = {
    'death': 'is destroyed: it shudders, sparks fly out of its joints, then it falls apart and collapses backwards into a pile of broken '
             'parts lying flat on the ground, and stays there as a broken wreck',
    'death2': 'is destroyed: a small burst of sparks and smoke pops out of its body, plates fly off, it tips over sideways and lies '
              'on the ground as a smoking broken wreck',
}
ACTIONS = {
    'roller': {'walk': V3('rolling forward fast, the cog wheel turns, the little body in the hub stays upright, a smooth seamless loop')},
    'welder': {'walk': dict(template_action='walking'),
               'torch': V3('stops and leans forward, the welding torch arm flares into a short bright flame jet in front of it, '
                           'then the flame dies and it settles back to the starting pose')},
    'drone': {'walk': V3('hovering in the air, the two rotors spinning, the body bobbing gently up and down, the claw swaying, '
                         'a smooth seamless loop')},
    'ramcart': {'walk': V3('driving forward slowly, the thick wheels turning, exhaust puffing, a smooth seamless loop'),
                'charge': V3('charging forward at full speed, wheels spinning fast, the battering ram thrust forward, the cart leaning '
                             'forward, exhaust smoke, a smooth seamless loop')},
    'mortar': {'walk': V3('crawling forward slowly on its caterpillar tracks, the treads turning, a smooth seamless loop'),
               'fire': V3('stands still and fires the mortar once: the barrel kicks down from the recoil and a burst of glowing slag '
                          'flashes at the muzzle, then it settles back to the starting pose')},
    'bomb': {'walk': V3('waddling forward on its stubby legs, rocking from side to side, a smooth seamless loop'),
             'fuse': V3('trembling and swelling with pressure, the gauge needle spins, steam whistles out of the chimney, '
                        'the belly glows hotter and hotter, a smooth seamless loop')},
}


def load():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}


def save(st):
    OUT.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding='utf-8')


def do_chars(s, *keys):
    st = load()
    jobs = {}
    for i, key in enumerate(keys or CHARS):
        c = CHARS[key]
        r = P.create_character(c['desc'], size=c['size'], view='low top-down', seed=7000 + 41 * i,
                               name=f'forge {key}', template_id=c['template'], detail='low detail',
                               outline='single color black outline', note=f'锻造室敌人：{key}')
        st[key] = {'id': r['character_id']}
        save(st)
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


def do_anim(s, key, kind, direction='east'):
    st = load()
    cid = st[key]['id']
    params = dict(ACTIONS[key][kind]) if kind in ACTIONS[key] else V3('the machine ' + DEATH[kind])
    params.update(directions=[direction], animation_name=f'{kind} {direction}', target_palette=PAL.target_palette('enemy'))
    r = P.animate(cid, note=f'锻造室敌人：{key} {kind} {direction}', **params)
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
        params = dict(ACTIONS[key][kind]) if kind in ACTIONS[key] else V3('the machine ' + DEATH[kind])
        params.update(directions=[direction], animation_name=f'{kind}#{sd} {direction}', target_palette=PAL.target_palette('enemy'), seed=int(sd))
        r = P.animate(cid, note=f'锻造室敌人重出：{key} {kind} 种子 {sd}', **params)
        jobs.append((sd, r.get('animation_group_id'), r.get('background_job_ids') or []))
    done = P.wait_jobs([j for _, _, js in jobs for j in js])
    c = P.get_character(cid)
    by_gid = {a.get('animation_group_id'): a for a in (c.get('animations') or [])}
    chosen = json.loads(CHOSEN.read_text(encoding='utf-8')) if CHOSEN.exists() else {}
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
        old = chosen.get(k)
        if old is None or tuple(best[0]) > tuple(old.get('score', (False, -99))):
            chosen[k] = {'folder': best[1], 'ok': best[2], 'frames': best[3], 'score': list(best[0])}
            CHOSEN.write_text(json.dumps(chosen, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'redo': f'{key}:{kind}', 'best': best[1:] if best else None}


def do_fetch(s, key):
    P.fetch_character(load()[key]['id'], OUT / key)
    return {'fetch': key}


STEPS = {'chars': (20, do_chars), 'anim': (3, do_anim), 'redo': (10, do_redo), 'fetch': (0, do_fetch)}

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
