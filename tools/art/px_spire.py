"""第三关塔顶（C 绿色炉心大厅）的环境素材（2026-11-28 Jacky 看了清单：「可以，先出」——导管以外的部分）。

    python tools/art/px_spire.py floor [种子]              黑铁地砖：tiles-pro 32，一套 16 块（约 10 次）
    python tools/art/px_spire.py objs [名字[@种子] ...]     一批物件：map-objects，一次最多并行 5 个（每件约 1 次）；不写名字 = OBJS 全部
    python tools/art/px_spire.py anim <名字> "<动作>" [帧数]   给一件物件做逐帧动画（animate-pixminimax，约 1 次）

画面方向：概念图 C（docs/规范/美术规范.md「第三关：塔顶」）——黑铁、暗钢、旧黄铜；绿光只来自炉心和导管（Malvex 的机器）；场地下半部压暗。
原件存 raw/art/pixellab/production/spire/（不进仓库）。记账只写 raw/art/pixellab/usage.jsonl（不走 px_production 的 state.json：
锻造室会话踩过两条进程同时写它、互相覆盖）。钥匙只从环境变量读（pixellab.py），不打印、不写盘。
"""
import base64
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'spire'
IMG = OUT / 'img'

B = PAL.SPEC['base']
COLD = PAL.SPEC['enemy']['cold_steel']
# 地面：墨 + 铁的暗段 + 冷钢暗段 + 一点暗黄铜（包边、铆钉）
FLOOR_PAL = B['ink'] + B['iron'][:4] + COLD[:2] + B['brass'][:2]

FLAT = 'flat colors, evenly lit, no cast shadow, no lighting effects'
STYLE = 'dark steampunk villain lair, black iron and dark steel plates with aged brass trims and big rivets'

FLOOR = ('square top-down floor tiles for the floor of a dark round machine hall at the top of a mechanical tower, flat and evenly lit, no shadows, no lighting, '
         'black iron and dark steel floor plates bolted together, small rivets at the plate corners, thin dark seams between plates that run out to the tile edges, '
         'a few aged brass trim strips: '
         '1). one plain dark iron plate with rivets at the corners 2). a plain dark iron plate with faint scratches '
         '3). two half plates side by side 4). a dark iron plate with a thin brass trim strip along one edge '
         '5). a dark iron plate with a small bolted round hatch 6). a dark iron plate with a faint scorch mark '
         '7). a diamond tread dark steel plate 8). a dark iron plate with a narrow slotted vent')

# map-objects：名字: (宽, 高, 视角, 描述)
OBJS = {
    'wall_a': (256, 96, 'high top-down',
               'a long straight tall wall of a dark machine hall seen from the front, black iron riveted plates, '
               'thick aged brass vertical pilasters with big bolts at exactly regular intervals, a thick dark pipe along the top edge, '
               'a dark grimy base strip at the bottom, no doors, no lamps, no windows, no green, ' + FLAT),
    'wall_b': (256, 96, 'high top-down',
               'a long straight tall industrial wall seen from the front, big riveted black iron panels in two rows, '
               'identical vertical brass-capped iron ribs at exactly regular intervals, small round pressure gauges and thin pipes under the top edge, '
               'soot streaks, no doors, no lamps, no windows, no green, ' + FLAT),
    'wall_back': (256, 64, 'high top-down',
                  'a long horizontal band of dark industrial machinery seen from the front, filling the whole image: vertical dark iron pipes '
                  'of different widths side by side, small valve wheels, riveted iron boxes and brackets between them, very dark and low contrast, '
                  'no lights, no green, no empty background, ' + FLAT),
    'wall_low': (256, 48, 'high top-down',
                 'a long low parapet wall made entirely of very dark black iron, seen from the front at a slight top-down angle: short square black iron '
                 'posts with small aged brass caps at exactly regular intervals, joined by thick dark riveted iron plates, no stone, no wood, '
                 'no railing, no doors, no lamps, no green, very dark and low contrast, ' + FLAT),
    'gate_wall': (96, 96, 'high top-down',
                  'a heavy round-topped blast door set in a black iron wall, seen from the front: thick riveted iron door with two sliding halves, '
                  'aged brass frame with big bolts, a small glowing toxic green status lamp above the door, ' + FLAT),
    'gate_floor': (64, 64, 'high top-down',
                   'a round iron elevator hatch set into a dark iron floor, seen from above: a thick riveted brass ring around two closed iron hatch doors, '
                   'a few small toxic green status lights on the ring, ' + FLAT),
    'core': (256, 256, 'high top-down',
             'filling the whole image: an enormous glowing toxic green energy core sphere held inside a cage of four very thick, solid, unbroken black iron girders with big rivets (wide solid bars, no thin lines), standing on a wide round '
             'aged brass and black iron pedestal with a short stepped platform around it and eight thick pipe sockets around its base, '
             'seen from the front at a slight top-down angle, the sphere glows bright toxic green with darker green swirling cracks, '
             + STYLE + ', ' + FLAT),
    'panel_a': (64, 80, 'high top-down',
                'a tall control cabinet of black iron with aged brass trims, seen from the front: several round pressure gauges with needles, '
                'a row of small switches and two levers, a few small pale cream indicator lights, no text, no screens, ' + FLAT),
    'panel_b': (64, 80, 'high top-down',
                'a tall black iron instrument cabinet seen from the front: one big round brass dial, rows of small valve wheels and toggles, '
                'thin pipes going up from its top, a few small pale cream indicator lights, no text, no screens, ' + FLAT),
    'panel_live': (64, 80, 'high top-down',
                   'a tall black iron control cabinet seen from the front: two big round gauges with needles, a column of small round '
                   'indicator lights, aged brass trims and bolts, no text, no screens, ' + FLAT),
    'tank': (48, 96, 'high top-down',
             'a tall glass tank standing upright, seen from the front: aged brass bands and a riveted black iron base and cap, '
             'filled with glowing toxic green liquid with bubbles, pipes from its top, ' + FLAT),
    'pipes': (96, 128, 'high top-down',
              'a big cluster of three thick dark iron pipes going up side by side, all joined together by wide horizontal iron brackets and pipe junctions into one solid piece, with aged brass flanges and a valve wheel, seen from the front, '
              'very dark, no lights, no green, ' + FLAT),
    'lamp_wall': (32, 32, 'high top-down',
                  'a small caged wall lamp seen from the front: a round glass bulb with a pale cream glow inside an iron cage on a brass bracket, ' + FLAT),
    'lamp_post': (32, 48, 'high top-down',
                  'a short iron beacon post standing on the floor seen from the front: a slim black iron post with a caged lamp on top '
                  'glowing pale cream, a riveted brass foot, ' + FLAT),
    'decal_grate_long': (32, 32, 'high top-down',
                         'a long narrow slotted iron floor grate set flush into a dark floor, seen from directly above, dark slots, ' + FLAT),
    'decal_grate_square': (32, 32, 'high top-down',
                           'a small square iron floor grate with a cross pattern set flush into a dark floor, seen from directly above, ' + FLAT),
    'decal_patch': (32, 32, 'high top-down',
                    'a small riveted repair plate bolted flat onto a dark iron floor, seen from directly above, ' + FLAT),
    'decal_scorch': (32, 32, 'high top-down',
                     'a faint dark scorch mark burnt into a dark iron floor, seen from directly above, soft irregular edge, ' + FLAT),
    'decal_bolts': (32, 32, 'high top-down',
                    'a few loose bolts, nuts and a small bent iron plate lying flat on the floor, seen from directly above, ' + FLAT),
    'decal_cable': (32, 32, 'high top-down',
                    'a coiled thick black rubber cable lying flat on the floor, seen from directly above, ' + FLAT),
}


def _b64(path):
    return {'type': 'base64', 'base64': base64.b64encode(Path(path).read_bytes()).decode(), 'format': 'png'}


def _save_tiles(t, d):
    d.mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, d / f'{k}.png')
    (d / 'tiles.json').write_text(json.dumps({k: v for k, v in t.items() if k != 'storage_urls' and 'url' not in k},
                                             ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    return len(urls)


def do_floor(seed='7100'):
    before = P.generations_left()
    r = P.create_tiles_pro(FLOOR, note='塔顶地面', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           outline_mode='segmentation', target_palette={'colors': FLOOR_PAL, 'name': 'spire_floor'}, seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    n = _save_tiles(P.get_tiles_pro(r['tile_id']), OUT / f'floor_{seed}')
    print('  地面', n, '块，余额差', before - P.generations_left(), flush=True)


def do_objs(*names):
    IMG.mkdir(parents=True, exist_ok=True)
    CHUNK = 5
    todo = list(names or OBJS)
    before = P.generations_left()
    while todo:
        batch, todo = todo[:CHUNK], todo[CHUNK:]
        jobs = {}
        for raw in batch:
            n, _, sd = raw.partition('@')
            w, h, view, desc = OBJS[n]
            seed = int(sd) if sd else 7300 + list(OBJS).index(n)
            body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'view': view,
                    'outline': 'single color outline', 'shading': 'medium shading', 'detail': 'high detail', 'seed': seed}
            r = P.call('POST', '/map-objects', body)
            P.log_usage('/map-objects', body, r, f'spire_{n}_{seed}')
            jobs[r['background_job_id']] = f'spire_{n}_{seed}'
            time.sleep(0.5)
        done = P.wait_jobs(list(jobs))
        for j, name in jobs.items():
            res = done.get(j) or {}
            img = (res.get('last_response') or {}).get('image')
            if res.get('status') == 'completed' and isinstance(img, str):
                (IMG / f'{name}.png').write_bytes(base64.b64decode(img))
                print('  ', name, flush=True)
            else:
                print('失败', name, json.dumps(res.get('last_response'), ensure_ascii=False)[:200], flush=True)
    print('物件余额差', before - P.generations_left(), flush=True)


def do_anim(name, desc, frames='8', seed='7900', drift=None):
    """给一件物件做逐帧动画（raw/…/img/<名字>.png 或已经处理过的图）：animate-pixminimax，第 0 帧是原图。"""
    src = Path(name) if Path(name).exists() else IMG / f'{name}.png'
    before = P.generations_left()
    body = {'first_frame': _b64(src), 'description': desc, 'frame_count': int(frames), 'seed': int(seed)}
    if drift is not None:   # 去闪烁：前景颜色离第 0 帧太远的帧往回拉（炉心第一次连铁笼都在转，2026-11-28）
        body['drift_threshold'] = float(drift)
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    P.log_usage('/animate-pixminimax', {k: v for k, v in body.items() if k != 'first_frame'}, r, f'spire_anim_{src.stem}')
    res = P.wait_job(r['background_job_id'], quiet=True) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    d = OUT / f'anim_{src.stem}_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    for i, im in enumerate(imgs):
        b = im.get('base64') if isinstance(im, dict) else im
        (d / f'{i:02d}.png').write_bytes(base64.b64decode(b))
    print('  动画', src.stem, len(imgs), '帧 →', d.name, '余额差', before - P.generations_left(), '用量', json.dumps(lr.get('usage')), flush=True)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        if cmd == 'floor':
            do_floor(*sys.argv[2:])
        elif cmd == 'objs':
            do_objs(*sys.argv[2:])
        elif cmd == 'anim':
            do_anim(*sys.argv[2:])
        else:
            raise SystemExit(__doc__)
    except P.ApiError as e:
        raise SystemExit(str(e))
