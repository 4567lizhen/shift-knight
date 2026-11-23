"""PixelLab 第一轮实测：8 朝向骑士 → 跑步（两种做法）→ 「戴上护目镜」的状态。

    python tools/art/pixellab_knight_test.py create        # 生成 8 朝向骑士（64px，约 2 次）
    python tools/art/pixellab_knight_test.py probe         # 问网站有哪些动作模板（故意给个错名字，不花次数）
    python tools/art/pixellab_knight_test.py run_template  # 跑步：动作模板（每个朝向 1 次）
    python tools/art/pixellab_knight_test.py run_text      # 跑步：网站的「running」文字动作（每个朝向 1 次）
    python tools/art/pixellab_knight_test.py state         # 状态：护目镜拉下来戴在眼睛上
    python tools/art/pixellab_knight_test.py fetch         # 把基础角色和状态角色的图都下载下来（不花次数）

每一步前后各查一次余额，把实际花的次数打印出来并记进 state.json。
造型说明：照 Jacky 定过的骑士设定写的提示词，只为验证这个网站能做到什么，不是定稿造型。
产物：raw/art/pixellab/knight_t1/
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

OUT = P.ROOT / 'raw' / 'art' / 'pixellab' / 'knight_t1'
STATE = OUT / 'state.json'

# 照 Jacky 定的设定：白短发、头上护目镜、皮革 + 机械上身、整只金属鞋、鞋跟一个小轮、
# 夸张的排气管、散热鳍片、锈迹、铜锈铆钉、动力背包、层次多的机械朋克盔甲、偏卡通；手里一把剑。
DESCRIPTION = (
    'steampunk knight with short white hair and brass goggles pushed up on his forehead, '
    'brown leather vest with patina rivets and layered steel armor plates, steel pauldron on the left shoulder, '
    'bulky mechanical power backpack with two short smokestacks, '
    'heavy rusty iron mechanical boots up to the knees with cooling fins and big flared exhaust pipes on the sides, '
    'a small wheel on each heel, holding a one-handed sword, chunky cartoon proportions'
)
SEED = 1107
SIZE = 64
VIEW = 'low top-down'
STATE_EDIT = 'brass goggles pulled down over his eyes, covering both eyes, instead of resting on the forehead'


def load():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {'steps': []}


def save(s):
    OUT.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding='utf-8')


def step(name, fn):
    """跑一步：前后查余额，记下实际花了几次、用了多久。"""
    s = load()
    before = P.generations_left()
    t0 = time.time()
    extra = fn(s) or {}
    after = P.generations_left()
    rec = {'step': name, 'spent': before - after, 'seconds': int(time.time() - t0),
           'left': after, 'time': time.strftime('%Y-%m-%d %H:%M:%S')}
    rec.update(extra)
    s['steps'].append(rec)
    save(s)
    print(f'[{name}] 花了 {rec["spent"]:g} 次，用时 {rec["seconds"]} 秒，剩 {after:g} 次', flush=True)


def do_create(s):
    r = P.create_character(DESCRIPTION, size=SIZE, view=VIEW, seed=SEED, name='knight test 1',
                           note='第一轮实测：8 朝向骑士')
    s['character_id'] = r['character_id']
    save(s)
    print('角色号', r['character_id'], '接口报的费用', r.get('usage'), flush=True)
    j = P.wait_job(r['background_job_id'])
    print('任务', j.get('status'), flush=True)
    if j.get('status') != 'completed':
        print(json.dumps(j.get('last_response'), ensure_ascii=False)[:800])
        return {'failed': True}
    P.fetch_character(s['character_id'], OUT / 'base')
    return {'api_usage': r.get('usage')}


def do_probe(s):
    try:
        r = P.call('POST', '/characters/animations', {
            'character_id': s['character_id'], 'mode': 'template',
            'template_animation_id': 'zz-not-a-template', 'directions': ['south']})
        print('意外：网站接受了错名字', json.dumps(r, ensure_ascii=False)[:600])
    except P.ApiError as e:
        print(e.code, e.detail)
    return {}


def _animate(s, key, note, **params):
    r = P.animate(s['character_id'], note=note, **params)
    s.setdefault('animations', {})[key] = {'animation_group_id': r.get('animation_group_id'),
                                           'directions': r.get('directions'),
                                           'jobs': r.get('background_job_ids')}
    save(s)
    print('动作组', r.get('animation_group_id'), '朝向', r.get('directions'), flush=True)
    done = P.wait_jobs(r.get('background_job_ids') or [])
    failed = [j for j, v in done.items() if v.get('status') != 'completed']
    for j in failed:
        print('失败', j[:8], json.dumps(done[j].get('last_response'), ensure_ascii=False)[:500])
    usages = [v.get('usage') for v in done.values()]
    P.fetch_character(s['character_id'], OUT / 'base')
    return {'failed_jobs': len(failed), 'job_usages': usages}


def do_run_template(s):
    return _animate(s, 'run_template', '跑步：动作模板 running-8-frames',
                    mode='template', template_animation_id=s.get('run_template_id', 'running-8-frames'),
                    animation_name='run template', directions=P.DIRS8)


def do_run_text(s):
    return _animate(s, 'run_text', '跑步：template_action running',
                    template_action='running', animation_name='run text', directions=P.DIRS8)


def do_state(s):
    r = P.create_state(s['character_id'], STATE_EDIT, state_name='goggles on',
                       use_color_palette_from_reference=True, seed=SEED,
                       note='状态：护目镜戴到眼睛上')
    s['state_character_id'] = r['character_id']
    save(s)
    print('状态角色号', r['character_id'], '接口报的费用', r.get('usage'), flush=True)
    j = P.wait_job(r['background_job_id'])
    print('任务', j.get('status'), flush=True)
    if j.get('status') != 'completed':
        print(json.dumps(j.get('last_response'), ensure_ascii=False)[:800])
        return {'failed': True}
    P.fetch_character(s['state_character_id'], OUT / 'state_goggles')
    return {'api_usage': r.get('usage')}


def do_fetch(s):
    a = P.fetch_character(s['character_id'], OUT / 'base')
    print('基础：朝向图', len(a['rotations']), '动作', [(x['display_name'], x['directions']) for x in a['animations']])
    if s.get('state_character_id'):
        b = P.fetch_character(s['state_character_id'], OUT / 'state_goggles')
        print('状态：朝向图', len(b['rotations']), '动作', len(b['animations']))
    return {}


STEPS = {'create': do_create, 'probe': do_probe, 'run_template': do_run_template,
         'run_text': do_run_text, 'state': do_state, 'fetch': do_fetch}

if __name__ == '__main__':
    name = sys.argv[1] if len(sys.argv) > 1 else ''
    if name not in STEPS:
        raise SystemExit('用法：python tools/art/pixellab_knight_test.py ' + ' | '.join(STEPS))
    if len(sys.argv) > 2 and name == 'run_template':
        st = load()
        st['run_template_id'] = sys.argv[2]
        save(st)
    try:
        step(name, STEPS[name])
    except P.ApiError as e:
        raise SystemExit(str(e))
