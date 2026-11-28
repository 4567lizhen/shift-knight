"""第二关 BOSS MK II 的像素图（方案 docs/调研/锻造室-MKII.md 第二版，Jacky：「可以，就这么做」；造型照 review/美术样张/锻造室/概念_MKII_设定.png、概念_MKII_阶段1-3.png）。
2026-11-28 主线：阶段一步行机、阶段三内核、阶段二球体本身可以出；阶段二的 4 片护甲先别出（叠图还是整套重出等 Jacky）。

    python tools/art/px_mk2.py chars <名字> [种子 ...]      建角色候选（每个种子一个），下载后查要用的朝向底图；记在 state.json 的 cands
    python tools/art/px_mk2.py pick <名字> <种子>           定用哪个候选（之后 anim 都出在它身上）
    python tools/art/px_mk2.py anim <名字> <动作>           给定下来的角色加一个动作（v3 文字，一个朝向）
    python tools/art/px_mk2.py redo <名字> <动作> [种子 ...]  换种子重出一段，挑质检最好的记在 chosen.json

    python tools/art/px_mk2.py restyle <名字> [种子 ...]           在定下来的角色上改一句（RESTYLE，比如去掉警示条），候选 r<种子>，再 pick <名字> r<种子>
    python tools/art/px_mk2.py plates [种子 ...]             阶段二的 4 片护甲（2026-11-28 Jacky：「叠图」）：在球体角色上改一版「加 4 片铆钉护甲」，
                                                          只下载朝右下那张到 cockpit/plates_<种子>/；导出时和不带护甲的底图比，差出来的就是护甲片

名字：walker（阶段一双足，192）、cockpit（阶段二球体，112）、core（阶段三内核，96）。一律朝右下（3/4 正面：看得到胸口炉心窗和两只脚），往左代码翻转。
记账走 px_production.step；出图前后报 PixelLab 次数。钥匙只从环境变量读（pixellab.py）。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_forge_enemies as FE  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402

OUT = PR.OUT / 'mk2'
STATE = OUT / 'state.json'
CHOSEN = OUT / 'chosen.json'
DIRECTION = 'south-east'

# 第一轮候选都偏冷灰钢色（会和锻造室的冷钢地糊在一起）：点明暖色锈红、不要灰
LOOK = ('warm reddish-brown rusty iron and polished brass riveted armor plates, warm colors only, not grey, not blue steel, '
        'its only lights are glowing toxic green, simple readable shapes, flat colors, no cast shadow, no smoke, no steam')

CHARS = {
    'walker': dict(size=192, template='custom', desc=(
        'huge two-legged combat walker robot boss, thick bent legs with big piston knees and very wide clawed feet planted apart, '
        'a barrel-shaped boiler torso with a big round furnace core window glowing toxic green in the middle of the chest, '
        'the right arm ends in a giant blocky forge hammer head instead of a hand, the left arm is a short wide mortar cannon with glowing orange molten slag in its mouth, '
        'two chimney stacks on the back, a thick riveted rusty iron band around the hip, ' + LOOK)),
    'cockpit': dict(size=112, template='custom', desc=(
        'round armored cockpit sphere of a war machine whose big legs were blown off, a big round glowing toxic green core window '
        'in the middle, standing low on six short stubby mechanical insect legs, all six legs clearly visible, ' + LOOK)),
    'core': dict(size=96, template='custom', desc=(
        'the naked reactor core of a destroyed war machine: a big glowing toxic green reactor orb wrapped in a cage of scorched '
        'red-hot metal ribs that lie tightly flat on the orb surface with no gaps between ribs and orb, all armor plates gone, '
        'sitting low on crumpled stubby metal legs, ' + LOOK)),
}

V3 = lambda d: dict(mode='v3', frame_count=8, action_description=d)  # noqa: E731
ATTACHED = 'every part stays attached to the body, no flying pieces, no loose particles'
ACTIONS = {
    'walker': {
        # 去警示条重出时（9401）走到一半两只拳头变成别的形状：点明拳头、手臂不变形
        'walk': V3('stomping forward slowly and heavily, the huge legs lift and plant one after the other, the torso sways, '
                   'the two blocky fists and the arms keep exactly the same shape and size the whole time, a smooth seamless loop'),
        # 第一版画成了抬锤子：点明抬的是脚、膝盖往上提，手臂不动
        'stomp': V3('keeps both arms still and raises its right leg, the knee bending up high and the big clawed foot lifted well off the ground, '
                    'then stamps the foot down hard and settles back to the starting pose; the green core window stays a round glowing green window '
                    'the whole time; ' + ATTACHED),
        'sweep': V3('swings the giant forge hammer arm in a wide horizontal sweep in front of it, then brings it back to the starting pose; ' + ATTACHED),
        # 第一版齐射崩出一大片火星（散点过不了质检）：只画舱门开合和身子后仰
        'missile': V3('hatch covers on its shoulders swing open, it leans back for a moment as if launching, then the hatches close and it settles '
                      'back to the starting pose; no fire, no smoke, no sparks; ' + ATTACHED),
        # 去警示条重出时（9601）开火那几帧整台机器变成橙白色：点明只有枪口亮、身上颜色不变
        'gun': V3('plants its feet and a gatling gun in its chest spins and fires with small bright muzzle flashes at the gun barrel only, '
                  'the body keeps exactly the same colors the whole time, a smooth seamless loop; ' + ATTACHED),
        'kneel': V3('its legs buckle and it drops down onto its knees, the torso sags forward and the core window flickers; ' + ATTACHED),
    },
    'cockpit': {
        'crawl': V3('scuttles forward on its six short insect legs, the sphere bobbing slightly, a smooth seamless loop'),
        'dash': V3('charges forward at full speed on its six legs, the sphere leaning forward, legs a blur, a smooth seamless loop; ' + ATTACHED),
        'fire': V3('stops, small hatch covers on top swing open, it recoils once, then the hatches close and it settles back; '
                   'no smoke, no sparks; ' + ATTACHED),
    },
    'core': {
        # 第一版待机把绿球变成橙色再变黑；第二版点明「一直是毒绿、明暗起伏」，三个种子还是绿 → 橙白 → 全黑（只要提亮暗它就当成充能、烧坏）。
        # 第三版只写动作、一个光的词都不提：笼子轻轻晃、小脚倒重心
        'idle': V3('idle stance: shifts its weight from one stubby leg to the other and the round cage rocks gently side to side, '
                   'every color stays exactly the same in every frame, a smooth seamless loop'),
        'fire': V3('the reactor orb charges up brighter and brighter and flares with blinding green light, then dims back; ' + ATTACHED),
        'death': V3('the reactor orb overloads, cracks spread over it, it flares and goes dark, the cage sags and slumps down into a heap; '
                    'no smoke, no sparks; ' + ATTACHED),
    },
}


def load():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}


def do_chars(s, key, *seeds):
    """建 key 的候选，每个种子一个；查底图（朝右下）有没有小洞、散点、断块"""
    c = CHARS[key]
    jobs = {}
    for sd in seeds or ('9101', '9102'):
        r = P.create_character(c['desc'], size=c['size'], view='low top-down', seed=int(sd), name=f'mk2 {key} {sd}',
                               template_id=c['template'], detail='medium detail', outline='single color black outline',
                               note=f'MK II {key} 种子 {sd}')
        jobs[r['background_job_id']] = (sd, r['character_id'])
    done = P.wait_jobs(list(jobs))
    res = {}
    for j, (sd, cid) in jobs.items():
        if done[j].get('status') != 'completed':
            print('失败', key, sd, json.dumps(done[j].get('last_response'), ensure_ascii=False)[:300])
            continue
        folder = OUT / '_cand' / f'{key}_{sd}'
        P.fetch_character(cid, folder)
        q = FE._base_ok(folder, DIRECTION)
        res[sd] = {'id': cid, 'qc': list(q)}
        print(f'  {key} 种子 {sd}：洞 {q[0]} 散点 {q[1]} 断块 {q[2]}' + ('  ← 过' if q == (0, 0, 0) else ''), flush=True)
    FE.edit_json(STATE, lambda d: d.setdefault('cands', {}).setdefault(key, {}).update(res))
    return {'chars': key, 'cands': res}


# 2026-11-28 Jacky：中世纪的机械改造师不会有黄黑警示条的意识 → 步行机腰上那圈黄黑条改成铆钉铁箍（在原角色上改，造型不变）
RESTYLE = {
    'walker': 'the yellow and black striped band around the hip is replaced by a plain thick riveted rusty iron band, no stripes anywhere, '
              'everything else stays exactly the same',
}


def do_restyle(s, key, *seeds):
    """在定下来的角色上改一句（create-character-state），候选记在 cands[key]['r<种子>']，之后 pick 用它"""
    cid = load()[key]['id']
    res = {}
    for sd in seeds or ('9801', '9802'):
        r = P.create_state(cid, RESTYLE[key], note=f'MK II {key} 去警示条 种子 {sd}', seed=int(sd), no_background=True,
                           use_color_palette_from_reference=True)
        if r.get('background_job_id'):
            j = P.wait_job(r['background_job_id'], quiet=True)
            if j.get('status') != 'completed':
                print('失败', key, sd, json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
                continue
        nid = r.get('character_id') or r.get('state_character_id') or r.get('new_character_id')
        folder = OUT / '_cand' / f'{key}_r{sd}'
        P.fetch_character(nid, folder)
        q = FE._base_ok(folder, DIRECTION)
        res[f'r{sd}'] = {'id': nid, 'qc': list(q)}
        print(f'  {key} 改 种子 {sd}：洞 {q[0]} 散点 {q[1]} 断块 {q[2]}' + ('  ← 过' if q == (0, 0, 0) else ''), flush=True)
    FE.edit_json(STATE, lambda d: d.setdefault('cands', {}).setdefault(key, {}).update(res))
    return {'restyle': key, 'cands': res}


def do_pick(s, key, seed):
    import shutil
    st = load()
    cand = st['cands'][key][seed]
    src = OUT / '_cand' / f'{key}_{seed}'
    dst = OUT / key
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    FE.edit_json(STATE, lambda d: d.__setitem__(key, {'id': cand['id'], 'seed': seed}))
    return {'pick': key, 'seed': seed}


def params_of(key, kind):
    p = dict(ACTIONS[key][kind])
    p['target_palette'] = {'colors': list(dict.fromkeys(PAL.hexes('enemy') + ['#5c1a0c', '#8a2a10', '#c0481a', '#f08a2a', '#ffd27a'])),
                           'name': 'Shift Knight warm rust + molten'}
    return p


def do_anim(s, key, kind):
    cid = load()[key]['id']
    params = params_of(key, kind)
    params.update(directions=[DIRECTION], animation_name=f'{kind} {DIRECTION}')
    r = FE.animate_retry(cid, note=f'MK II {key} {kind}', **params)
    done = P.wait_jobs(r.get('background_job_ids') or [])
    bad = [j for j, v in done.items() if v.get('status') != 'completed']
    P.fetch_character(cid, OUT / key)
    print('  ', key, kind, 'ok' if not bad else 'failed', flush=True)
    return {'anim': f'{key}:{kind}', 'failed_jobs': len(bad)}


def do_redo(s, key, kind, *seeds):
    cid = load()[key]['id']
    jobs = []
    for sd in seeds or ('9201', '9202'):
        params = params_of(key, kind)
        params.update(directions=[DIRECTION], animation_name=f'{kind}#{sd} {DIRECTION}', seed=int(sd))
        r = FE.animate_retry(cid, note=f'MK II 重出 {key} {kind} 种子 {sd}', **params)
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
            if d['direction'] == DIRECTION:
                for i, url in enumerate(d.get('frames') or []):
                    P._download(url, folder / DIRECTION / f'{i:02d}.png')
        res = FE._qc_folder(folder / DIRECTION)
        n_ok = sum(res)
        print(f'  {key} {kind} 种子 {sd}：{n_ok}/{len(res)} 帧过关', flush=True)
        score = (n_ok == len(res), n_ok - len(res))
        if best is None or score > best[0]:
            best = (score, str(folder.relative_to(OUT)), n_ok, len(res))
    if best:
        k = f'{key}:{kind}:{DIRECTION}'

        def put(ch):
            old = ch.get(k)
            if old is None or not (OUT / old['folder']).exists() or tuple(best[0]) > tuple(old.get('score', (False, -99))):
                ch[k] = {'folder': best[1], 'ok': best[2], 'frames': best[3], 'score': list(best[0])}
        FE.edit_json(CHOSEN, put)
    return {'redo': f'{key}:{kind}', 'best': best[1:] if best else None}


LOOPS = {'walk', 'gun', 'crawl', 'dash', 'idle'}
# 招式里故意飞出去的东西（锤扫的刀光、开火、跪下、倒下）：只拦小洞和散点
LOOSE = {'stomp', 'sweep', 'missile', 'gun', 'fire', 'kneel', 'death'}


def do_fix(s, key, kind, tries='4'):
    """一段里不过质检的帧逐帧重出（同机械敌人 px_forge_enemies_fix.py：第一关敌人重做的办法）"""
    import px_forge_enemies_fix as FF  # noqa: E402  （它把 px_enemy_redo 接好了）
    R = FF.R
    root = Path(__file__).resolve().parents[2]
    c = json.loads(CHOSEN.read_text(encoding='utf-8')).get(f'{key}:{kind}:{DIRECTION}') if CHOSEN.exists() else None
    if c:
        rel = str((OUT / c['folder']).relative_to(root)).replace(chr(92), '/')
        dropped = bool(c.get('dropped'))
    else:
        info = json.loads((OUT / key / 'character.json').read_text(encoding='utf-8'))
        hit = [a for a in info['animations'] if (a.get('display_name') or '') == f'{kind} {DIRECTION}'][-1]
        rel = str((OUT / key / hit['folder']).relative_to(root)).replace(chr(92), '/')
        dropped = False
    loop = kind in LOOPS
    drop = loop and not dropped
    seed0 = 21000 + (sum(map(ord, key + kind)) % 300) * 40 + rel.count('_fixed') * 3001
    bad = R.fix('mk2_' + key, rel, ACTIONS[key][kind]['action_description'], loop=loop, drop_first=drop, tries=int(tries),
                direction=DIRECTION, seed0=seed0, cdir=str((OUT / key).relative_to(root)),
                ok_fn=FF.debris_ok if kind in LOOSE else R.qc_folder_one)
    v = {'folder': str((root / (rel + '_fixed')).relative_to(OUT)).replace(chr(92), '/'), 'dropped': drop or dropped, 'fixed': True,
         'bad': bad, 'score': [not bad, -len(bad)]}
    FE.edit_json(CHOSEN, lambda ch: ch.__setitem__(f'{key}:{kind}:{DIRECTION}', v))
    return {'fix': f'{key}:{kind}', 'bad': bad}


PLATES_EDIT = ('four separate thick riveted polished brass armor plates are bolted onto the outside of the round sphere hull around the green core window, '
               'one on the top, one on the left side, one on the lower front and one on the right side, with clear gaps of bare hull between the plates; '
               'each plate has a dark outline; the green core window, the six legs, the colors and the pose stay exactly the same')


def do_plates(s, *seeds):
    """球体加 4 片护甲（create-character-state，同一个角色的另一个状态），只要朝右下那张"""
    from PIL import Image
    cid = load()['cockpit']['id']
    out = []
    for sd in seeds or ('9601', '9602'):
        r = P.create_state(cid, PLATES_EDIT, note=f'MK II 护甲片 种子 {sd}', seed=int(sd), no_background=True, use_color_palette_from_reference=True)
        if r.get('background_job_id'):
            j = P.wait_job(r['background_job_id'], quiet=True)
            if j.get('status') != 'completed':
                print('失败', sd, json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
                continue
        nid = r.get('character_id') or r.get('state_character_id') or r.get('new_character_id')
        tmp = OUT / 'cockpit' / f'_fetch_plates_{sd}'
        P.fetch_character(nid, tmp)
        src = tmp / 'rotations' / f'{DIRECTION}.png'
        if not src.exists():
            print('没有朝右下那张', sd)
            continue
        dst = OUT / 'cockpit' / f'plates_{sd}'
        dst.mkdir(parents=True, exist_ok=True)
        Image.open(src).convert('RGBA').save(dst / f'{DIRECTION}.png')
        out.append(sd)
        print('  护甲', sd, '→', dst, flush=True)
    return {'plates': out}


STEPS = {'restyle': (60, do_restyle), 'chars': (30, do_chars), 'pick': (0, do_pick), 'anim': (10, do_anim), 'redo': (20, do_redo), 'fix': (10, do_fix), 'plates': (20, do_plates)}

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    name = sys.argv[1] if len(sys.argv) > 1 else ''
    if name not in STEPS:
        raise SystemExit(__doc__)
    cost, fn = STEPS[name]
    args = sys.argv[2:]
    try:
        PR.step('mk2_' + name + ('_' + '_'.join(args) if args else ''), cost, fn, *args)
    except P.ApiError as e:
        raise SystemExit(str(e))
