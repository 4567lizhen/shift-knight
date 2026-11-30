"""骑士整套动作的另一条路（2026-11-29 夜里调研）：用 PixelLab 里存着的骑士角色（黄铜面具那个，showroom/state.json 的 knight_mask），
走 /characters/animations 的 skeleton-v3 + 动作描述：一句话先写成一段 3D 动作，八个朝向都照这一段画，朝向之间动得一样。
2–4 次 / 朝向。

    python tools/art/px_knight_char.py new <名字> <帧数> "<动作描述>" <朝向,朝向…> [种子]   # 新开一个动作
    python tools/art/px_knight_char.py add <名字> <朝向,朝向…>                              # 给已有动作补朝向（动作不变）
    python tools/art/px_knight_char.py fetch                                               # 把结果下载到 raw/…/knight_char/

记录在 raw/art/pixellab/production/knight_char/state.json（动作名 → 组号、帧数、描述）。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

OUT = P.ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'knight_char'
STATE = OUT / 'state.json'
CHAR = json.loads((P.ROOT / 'raw/art/pixellab/showroom/state.json').read_text(encoding='utf-8'))['chars']['knight_mask']['id']


def load():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}


def save(s):
    OUT.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding='utf-8')


def run(name, dirs, body):
    r = P.animate(CHAR, note=f'骑士角色动作 {name} {dirs}', **body)
    jobs = r.get('background_job_ids') or ([r['background_job_id']] if r.get('background_job_id') else [])
    print('组号', str(r.get('animation_group_id'))[:8], '任务', len(jobs), '用量', r.get('usage'))
    done = P.wait_jobs(jobs) if jobs else {}
    for j, res in done.items():
        if res.get('status') != 'completed':
            print('失败', json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    return r


def new(name, frames, action, dirs, seed='5151'):
    s = load()
    d = dirs.split(',')
    r = run(name, d, {'mode': 'skeleton-v3', 'action_description': action, 'animation_name': name, 'frame_count': int(frames),
                      'directions': d, 'seed': int(seed)})
    s[name] = {'group': r.get('animation_group_id'), 'frames': int(frames), 'action': action, 'seed': int(seed), 'dirs': d}
    save(s)


def template(name, template_id, dirs, stride='1.3', arm='1.2', leg_ext='0.6', seed='5454'):
    """用网站的模板动作（比如 running-8-frames），画在骑士自己的骨架上；滑块调步幅、摆臂、蹬直。"""
    s = load()
    d = dirs.split(',')
    r = run(name, d, {'mode': 'skeleton-v3', 'template_animation_id': template_id, 'animation_name': name, 'directions': d, 'seed': int(seed),
                      'motion_adjustments': {'stride': float(stride), 'arm_swing': float(arm), 'leg_extension': float(leg_ext), 'posture': 0.0}})
    s[name] = {'group': r.get('animation_group_id'), 'template': template_id, 'seed': int(seed), 'dirs': d,
               'sliders': {'stride': float(stride), 'arm_swing': float(arm), 'leg_extension': float(leg_ext)}}
    save(s)


def add(name, dirs):
    s = load()
    a = s[name]
    d = [x for x in dirs.split(',') if x not in a['dirs']]
    for i in range(0, len(d), 3):                      # 一次排太多会被拒
        body = {'mode': 'skeleton-v3', 'animation_group_id': a['group'], 'animation_name': name, 'directions': d[i:i + 3]}
        if a.get('template'):
            body['template_animation_id'] = a['template']
            body['motion_adjustments'] = dict(a['sliders'], posture=0.0)
        else:
            # 补朝向也要带上动作描述（不带会被拒）；动作本身沿用这一组已经写好的那一段
            body['action_description'] = a['action']
            body['frame_count'] = a['frames']
        run(name, d[i:i + 3], body)
        a['dirs'] += d[i:i + 3]
        save(s)


def fetch():
    info = P.fetch_character(CHAR, OUT)
    print([(a['display_name'], a['directions']) for a in info['animations']])


if __name__ == '__main__':
    cmd, *rest = sys.argv[1:]
    {'new': new, 'template': template, 'add': add, 'fetch': fetch}[cmd](*rest)
