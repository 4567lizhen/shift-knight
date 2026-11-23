"""PixelLab（pixellab.ai）的客户端：查余额、生成 8 朝向角色、加动作、做角色状态、把结果下载到本地。

    python tools/art/pixellab.py balance                 # 查余额（不花生成次数）
    python tools/art/pixellab.py fetch <角色ID> <目录>    # 把一个角色的朝向图和动画帧下载下来（不花生成次数）

钥匙只从 Windows 用户环境变量 PIXELLAB_API_KEY 读（见 keys.py），不打印、不写盘。
接口文档：https://api.pixellab.ai/v2/llms.txt ，完整参数在 https://api.pixellab.ai/v2/openapi.json

每一次会花生成次数的调用都记一行到 raw/art/pixellab/usage.jsonl（时间、接口、参数、花了几次）。
下载下来的图只存文件，不存网址：网站给的图片网址里带账号 ID，不留在硬盘上的记录里。

状态（2026-11-21）：balance、角色、动作、状态几个接口都用真钥匙调通过。
"""
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from keys import get_key  # noqa: E402

BASE = 'https://api.pixellab.ai/v2'
KEY_NAME = 'PIXELLAB_API_KEY'
ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / 'raw' / 'art' / 'pixellab' / 'usage.jsonl'
DIRS8 = ['south', 'south-east', 'east', 'north-east', 'north', 'north-west', 'west', 'south-west']


class ApiError(Exception):
    def __init__(self, code, detail):
        super().__init__(f'PixelLab 返回 {code}：{detail}')
        self.code = code
        self.detail = detail


def call(method, path, body=None, timeout=180, tries=4):
    """发一个请求，返回解析好的 JSON。出错时抛 ApiError，里面是网站给的原因（没有钥匙）。"""
    data = None if body is None else json.dumps(body).encode('utf-8')
    for attempt in range(tries):
        req = urllib.request.Request(BASE + path, data=data, method=method, headers={
            'Authorization': 'Bearer ' + get_key(KEY_NAME),
            'Content-Type': 'application/json',
            'User-Agent': 'pixellab-script',
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            detail = e.read().decode('utf-8', 'replace')[:1500]
            # 只有查询类的请求才自动重试；会扣次数的 POST 不重试，免得重复生成
            if method == 'GET' and e.code in (429, 500, 502, 503, 504) and attempt < tries - 1:
                time.sleep(4 * (attempt + 1))
                continue
            raise ApiError(e.code, detail)
        except (urllib.error.URLError, TimeoutError) as e:
            if method == 'GET' and attempt < tries - 1:
                time.sleep(4 * (attempt + 1))
                continue
            raise ApiError(0, f'网络错误：{e}')


def log_usage(endpoint, body, resp, note=''):
    """记一笔：调了什么、花了几次。参数里的图片数据不记（太长）。"""
    def slim(v):
        if isinstance(v, dict):
            return {k: ('<图片>' if k == 'base64' else slim(x)) for k, x in v.items()}
        if isinstance(v, list):
            return [slim(x) for x in v]
        return v
    keep = {k: resp.get(k) for k in ('usage', 'enhance_usage', 'character_id', 'background_job_id',
                                     'background_job_ids', 'animation_group_id', 'directions', 'status')
            if k in resp}
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(json.dumps({'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'endpoint': endpoint,
                            'note': note, 'request': slim(body), 'response': keep},
                           ensure_ascii=False) + '\n')


def balance():
    return call('GET', '/balance')


def generations_left():
    return balance()['subscription']['generations']


def wait_job(job_id, every=6, limit=1500, quiet=False):
    """等一个后台任务做完。大多数生成接口先返回任务号，要这样轮询。"""
    t0 = time.time()
    while True:
        r = call('GET', f'/background-jobs/{job_id}')
        if r.get('status') in ('completed', 'failed'):
            return r
        if time.time() - t0 > limit:
            raise ApiError(0, f'任务 {job_id} 等了 {limit} 秒还没好')
        if not quiet:
            lr = r.get('last_response') or {}
            print(f'  … {job_id[:8]} {r.get("status")} 排队 {lr.get("queue_position")} '
                  f'预计 {lr.get("estimated_wait_seconds")} 秒', flush=True)
        time.sleep(every)


def wait_jobs(job_ids, every=8, limit=2400):
    """等一批任务（一个动作的每个朝向是一个任务）。返回 {任务号: 结果}。"""
    t0 = time.time()
    done = {}
    while len(done) < len(job_ids):
        for j in job_ids:
            if j in done:
                continue
            r = call('GET', f'/background-jobs/{j}')
            if r.get('status') in ('completed', 'failed'):
                done[j] = r
                print(f'  任务 {j[:8]} {r.get("status")}（{len(done)}/{len(job_ids)}，'
                      f'{int(time.time() - t0)} 秒）', flush=True)
        if len(done) < len(job_ids):
            if time.time() - t0 > limit:
                raise ApiError(0, f'等了 {limit} 秒还有 {len(job_ids) - len(done)} 个任务没好')
            time.sleep(every)
    return done


# ---------------------------------------------------------------- 生成（会花次数）
def create_character(description, size=64, view='low top-down', note='', **extra):
    """从文字生成一个 8 朝向角色。64px 花 2 次。返回接口的原始回答（含 character_id、background_job_id）。"""
    body = {'description': description, 'image_size': {'width': size, 'height': size}, 'view': view}
    body.update(extra)
    r = call('POST', '/create-character-v3', body)
    log_usage('/create-character-v3', body, r, note)
    return r


def animate(character_id, note='', **params):
    """给角色加一个动作。params 直接是接口参数（mode、template_animation_id、template_action、directions …）。"""
    body = {'character_id': character_id}
    body.update(params)
    r = call('POST', '/characters/animations', body)
    log_usage('/characters/animations', body, r, note)
    return r


def create_state(character_id, edit_description, note='', **extra):
    """在已有角色上用一句话改造型，8 个朝向一起改，存成同一个角色的另一个「状态」。"""
    body = {'character_id': character_id, 'edit_description': edit_description}
    body.update(extra)
    r = call('POST', '/create-character-state', body)
    log_usage('/create-character-state', body, r, note)
    return r


def create_image_pixen(description, width, height, note='', **extra):
    """单张图（Pixen 模型），1 次。同步返回：{'image': {'base64': ...}, ...}。"""
    body = {'description': description, 'image_size': {'width': width, 'height': height}}
    body.update(extra)
    r = call('POST', '/create-image-pixen', body, timeout=300)
    log_usage('/create-image-pixen', body, {k: v for k, v in r.items() if k != 'image'}, note)
    return r


def create_tiles_pro(description, note='', **extra):
    """一组独立地砖（最多 16 块），约 10 次。返回 tile_id 和 background_job_id。"""
    body = {'description': description}
    body.update(extra)
    r = call('POST', '/create-tiles-pro', body)
    log_usage('/create-tiles-pro', body, r, note)
    return r


def get_tiles_pro(tile_id):
    return call('GET', f'/tiles-pro/{tile_id}')


def download(url, path):
    _download(url, Path(path))


# ---------------------------------------------------------------- 取结果（不花次数）
def get_character(character_id):
    return call('GET', f'/characters/{character_id}')


def _download(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={'User-Agent': 'pixellab-script'})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                path.write_bytes(r.read())
            return
        except (urllib.error.URLError, TimeoutError):
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))


def fetch_character(character_id, outdir):
    """把角色的 8 张朝向图和所有动画帧下载到 outdir，并写一份不带网址的 character.json。

    outdir/rotations/<朝向>.png
    outdir/anim/<动作名>__<组号前 8 位>/<朝向>/<帧号>.png
    """
    outdir = Path(outdir)
    c = get_character(character_id)
    info = {k: c.get(k) for k in ('id', 'name', 'state_name', 'prompt', 'size', 'directions', 'view',
                                  'template_id', 'status', 'group_id', 'created_at')}
    info['rotations'] = {}
    for d, url in (c.get('rotation_urls') or {}).items():
        if url:
            _download(url, outdir / 'rotations' / f'{d}.png')
            info['rotations'][d] = f'rotations/{d}.png'
    info['animations'] = []
    for a in c.get('animations') or []:
        gid = a.get('animation_group_id') or 'nogroup'
        name = (a.get('display_name') or a.get('animation_type') or 'anim')
        safe = ''.join(ch if ch.isalnum() or ch in '-_' else '_' for ch in name)[:40]
        folder = f'{safe}__{gid[:8]}'
        entry = {'animation_type': a.get('animation_type'), 'display_name': a.get('display_name'),
                 'animation_group_id': gid, 'folder': f'anim/{folder}', 'directions': {}}
        for d in a.get('directions') or []:
            for i, url in enumerate(d.get('frames') or []):
                _download(url, outdir / 'anim' / folder / d['direction'] / f'{i:02d}.png')
            entry['directions'][d['direction']] = d.get('frame_count')
        info['animations'].append(entry)
    (outdir / 'character.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    return info


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'balance'
    try:
        if cmd == 'balance':
            print(json.dumps(balance(), ensure_ascii=False, indent=2))
        elif cmd == 'fetch' and len(sys.argv) == 4:
            info = fetch_character(sys.argv[2], sys.argv[3])
            print(f'朝向图 {len(info["rotations"])} 张，动作 {len(info["animations"])} 个 → {sys.argv[3]}')
        else:
            raise SystemExit('用法：python tools/art/pixellab.py balance | fetch <角色ID> <目录>')
    except ApiError as e:
        raise SystemExit(str(e))
