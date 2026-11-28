"""第二关锻造室的地图素材（2026-11-28 Jacky 看了素材清单：「出吧」——第一批 1–8 项，约 60–70 次）。

    python tools/art/px_forge.py floor [种子]          冷钢地砖：tiles-pro 32，一套 16 块（约 10 次）
    python tools/art/px_forge.py trough [种子]         空熔炼槽：tiles-pro 32 roads，18 种接法（约 25 次）
    python tools/art/px_forge.py objs [名字 ...]       一批物件：map-objects，并行提交（每件约 1 次）；不写名字 = OBJS 全部
    python tools/art/px_forge.py anim <名字> <描述> [帧数]   给一件导出过的物件做逐帧动画（animate-pixminimax，约 1–2 次）

画面方向：概念图 1「冷钢地、热四周」（docs/规范/美术规范.md「第二关：锻造室」）——地面蓝灰铆接钢板，铁水只在墙后。
记账和上限走 px_production.step（本 worktree 自己一本账，开始时余额 191.75）。原件存 raw/art/pixellab/production/forge/。
钥匙只从环境变量读（pixellab.py），不打印、不写盘。
"""
import base64
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402

OUT = PR.OUT / 'forge'
IMG = OUT / 'img'

B = PAL.SPEC['base']
COLD = PAL.SPEC['enemy']['cold_steel']
# 地面：墨 + 冷钢（蓝灰）+ 铁的暗段
FLOOR_PAL = B['ink'] + COLD + B['iron'][:4]
# 物件：墨 + 铁 + 冷钢 + 黄铜（铆钉、警示条、拉杆）+ 一点锈
OBJ_PAL = B['ink'] + B['iron'] + COLD + B['brass'] + B['rust'][:2]
# 熔炉口里的火（只在墙后、熔炉口里用；场地中间不放橙色）
MOLTEN = ['#5c1a0c', '#8a2a10', '#c0481a', '#f08a2a', '#ffd27a']

FLAT = 'flat colors, evenly lit, no cast shadow, no lighting effects'

FLOOR = ('square top-down floor tiles for the steel floor of a forge hall, flat and evenly lit, no shadows, no lighting, '
         'cold blue-grey heavy steel floor plates bolted together, a small rivet at each plate corner, thin dark seams between plates, '
         'the seams run out to the tile edges: '
         '1). one plain steel plate with rivets at the corners 2). a steel plate with a faint dark oil stain '
         '3). a steel plate with a faint scorch mark 4). two half plates side by side 5). a steel plate with a few scattered metal shavings '
         '6). a steel plate with a small dent and fine scratches 7). a steel plate with a small bolted square hatch '
         '8). a diamond tread steel plate')

TROUGH = ('a narrow empty casting channel sunk into a cold blue-grey riveted steel floor, seen from above: '
          'thick light steel lips on both sides, a dark sooty empty channel bed inside, no liquid, cold, flat colors')

# map-objects：名字: (宽, 高, 视角, 描述)
OBJS = {
    'wall_a': (256, 96, 'high top-down',
               'a long straight tall steel wall of a forge hall seen from the front, cold blue-grey riveted steel plates, '
               'thick vertical steel pilasters with big bolts at exactly regular intervals, a thick horizontal steel pipe along the top edge, '
               'a dark grimy base strip at the bottom, no doors, no lamps, no windows, ' + FLAT),
    'wall_b': (256, 96, 'high top-down',
               'a long straight tall industrial steel wall seen from the front, big riveted cold grey steel panels in two rows, '
               'identical vertical steel ribs at exactly regular intervals, thin pipes running along under the top edge held by brackets, '
               'soot streaks, no doors, no lamps, no windows, ' + FLAT),
    'furnace': (96, 96, 'high top-down',
                'a forge furnace mouth built into a riveted steel wall, seen from the front: a heavy arched steel frame with big bolts, '
                'a black iron grate across the opening, glowing molten orange fire and hot coals inside, soot streaks above the arch, '
                'nothing else, no creatures, ' + FLAT),
    'cap': (256, 32, 'high top-down',
            'the flat top of a thick steel wall seen from above, a long straight strip of dark riveted steel cap plates, '
            'a yellow and black hazard stripe along the lower edge, bolts at regular intervals, ' + FLAT),
    # 第一次的墙顶只出了一条 6 像素高的警示条（太薄）：写明是一整块厚墙顶、占满画面高度
    'cap2': (256, 48, 'high top-down',
             'the wide flat top surface of a very thick steel wall seen straight from above, a long band of heavy dark riveted steel plates '
             'that fills the whole height of the image, plate seams and bolts at regular intervals, a narrow yellow and black hazard stripe '
             'along the bottom edge only, ' + FLAT),
    'belt_h': (128, 64, 'high top-down',
               'a straight horizontal industrial conveyor belt seen from above, a dark rubber belt with evenly spaced steel slats across it, '
               'steel side rails along the top and bottom with yellow and black hazard edges, the belt runs straight off both ends, ' + FLAT),
    'belt_v': (64, 128, 'high top-down',
               'a straight vertical industrial conveyor belt seen from above, running from the top to the bottom of the image, '
               'a dark rubber belt with evenly spaced horizontal steel slats, steel side rails on the left and right with yellow and black '
               'hazard edges, the belt runs straight off both ends, ' + FLAT),
    'hammer': (96, 80, 'high top-down',
               'a massive steel forge drop hammer head hanging in the air, a heavy rectangular steel block with bolted side plates '
               'and a yellow and black hazard stripe band, a flat striking face at the bottom, a short thick piston rod stub on top, '
               'seen from the front, nothing else, ' + FLAT),
    # 第一次的锤头整块是铜棕色：写明冷钢灰、不要铜和棕
    'hammer2': (96, 80, 'high top-down',
                'a massive forge drop hammer head made of cold blue-grey steel (not copper, not brown, not wood), a heavy rectangular '
                'grey steel block with bolted grey steel side plates, one yellow and black hazard stripe band across the middle, '
                'a flat striking face at the bottom, a short thick grey piston rod stub on top, seen from the front, nothing else, ' + FLAT),
    'rod': (32, 128, 'high top-down',
            'one tall thick vertical polished steel piston rod with a riveted steel collar at the bottom end, '
            'seen from the front, nothing else, ' + FLAT),
    'anvil': (96, 64, 'high top-down',
              'a heavy square steel anvil plate set flush into a steel floor, seen from above, a scuffed and dented striking surface, '
              'thick bolts at the four corners, a yellow and black hazard stripe border, ' + FLAT),
    'vent': (64, 64, 'high top-down',
             'a steam vent hanging from a factory ceiling: a round riveted steel nozzle hood on two short pipes with a small valve wheel, '
             'a few small wisps of white steam leaking from its seams, seen from below at an angle, nothing else, ' + FLAT),
    # ---- 第二批（2026-11-28 Jacky：「出吧」）：墙后重型机器 5 件（从北墙顶上露出来）、地面零碎、沉降地板的警示钢边
    'press': (112, 144, 'high top-down',
              'a huge industrial drop press machine seen from the front: two thick riveted cold blue-grey steel columns, a heavy steel '
              'crosshead on top with a big hydraulic ram raised up in the middle, a stamping die block at the bottom, thick pipes, '
              'yellow and black hazard stripes, nothing else, ' + FLAT),
    'tower': (112, 176, 'high top-down',
              'a tall blast furnace tower seen from the front: a riveted cold blue-grey steel cylinder with brass bands, a small round '
              'furnace door near the bottom glowing orange, pipes running up its side, a short chimney stack on top, nothing else, ' + FLAT),
    'crucible': (128, 144, 'high top-down',
                 'a forge crucible on a crane seen from the front: a heavy steel gantry frame with two chains holding a big tilted steel '
                 'crucible that pours a thin stream of glowing molten orange metal down into a square mould on the ground, nothing else, ' + FLAT),
    'rack': (112, 112, 'high top-down',
             'a tall steel storage rack seen from the front, full of freshly made mechanical monster parts: robotic legs, curved armor '
             'plates, gears, and glass jars with glowing toxic green cores, nothing else, ' + FLAT),
    'pump': (96, 144, 'high top-down',
             'a big steam piston pump machine seen from the front: a riveted cold blue-grey steel cylinder at the bottom, a thick polished '
             'piston rod going up into a heavy crank housing with a pressure gauge, brass pipe fittings, nothing else, ' + FLAT),
    'rim': (256, 32, 'high top-down',
            'a long straight steel floor edge trim seen from above, a strip of heavy riveted steel with diagonal yellow and black '
            'hazard stripes, bolts at regular intervals, ' + FLAT),
    'decal_oil': (32, 32, 'high top-down', 'a flat dark oil stain puddle on a steel floor seen from above, irregular shape, thin, ' + FLAT),
    'decal_scorch': (32, 32, 'high top-down', 'a flat black scorch mark burnt onto a steel floor seen from above, irregular, thin, ' + FLAT),
    'decal_shavings': (32, 32, 'high top-down', 'a few small scattered metal shavings, two bolts and a nut lying flat on the ground, seen from above, ' + FLAT),
    'decal_grate': (32, 32, 'high top-down', 'a small square steel floor vent grate set flush into a steel floor, dark slots, seen from above, ' + FLAT),
    'decal_patch': (32, 32, 'high top-down', 'a small bolted steel repair patch plate on a steel floor, four bolts, seen from above, ' + FLAT),
    # 传送带两头的收口（2026-11-28 主线：收尾）：滚筒端盖，横带一个、竖带一个
    'belt_end_h': (32, 48, 'high top-down',
                   'the end of a horizontal industrial conveyor belt seen from above: a heavy bolted steel roller drum housing that the belt '
                   'runs into from the left, rounded end on the right, a yellow and black hazard stripe, nothing else, ' + FLAT),
    'belt_end_v': (64, 32, 'high top-down',
                   'the end of a vertical industrial conveyor belt seen from above: a heavy bolted steel roller drum housing lying across, '
                   'the belt runs into it from the top, rounded end at the bottom, a yellow and black hazard stripe, nothing else, ' + FLAT),
    # 端盖第一次单独出，画风尺寸都对不上：拿用上的传送带原图当起始图，画同一条带子、两头加滚筒罩，再从两头切
    'belt_cap_h': (128, 64, 'high top-down',
                   'the same straight horizontal conveyor belt, but now both its left end and its right end are capped by a heavy rounded '
                   'steel roller housing with bolts, ' + FLAT, 'forge_belt_h_6304'),
    'belt_cap_v': (64, 128, 'high top-down',
                   'the same straight vertical conveyor belt, but now both its top end and its bottom end are capped by a heavy rounded '
                   'steel roller housing with bolts, ' + FLAT, 'forge_belt_v_6305'),
    # 第三次：不画「带子的尽头」，只要一根横跨带子的滚筒（像素尺寸对准带宽：横带 37、竖带 50）
    'roller_v': (32, 48, 'high top-down',
                 'one short thick steel roller drum seen from above, standing vertically from the very top of the image to the very bottom, '
                 'a rounded metal cylinder with a bolted dark steel bracket cap at its top end and at its bottom end, '
                 'yellow and black hazard paint on the brackets, nothing else, ' + FLAT),
    'roller_h': (64, 32, 'high top-down',
                 'one short thick steel roller drum seen from above, lying horizontally from the very left of the image to the very right, '
                 'a rounded metal cylinder with a bolted dark steel bracket cap at its left end and at its right end, '
                 'yellow and black hazard paint on the brackets, nothing else, ' + FLAT),
    'lever': (48, 64, 'high top-down',
              'a big industrial floor lever: a small riveted steel base box with a long brass handle tilted upward and a round brass knob '
              'on its end, seen from the front at a slight top-down angle, nothing else, ' + FLAT),
}


def _save_tiles(t, d):
    d.mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, d / f'{k}.png')
    (d / 'tiles.json').write_text(json.dumps({k: v for k, v in t.items() if k != 'storage_urls' and 'url' not in k},
                                             ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    return len(urls)


def do_floor(s, seed='6100'):
    r = P.create_tiles_pro(FLOOR, note='锻造室地面', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           outline_mode='segmentation', target_palette={'colors': FLOOR_PAL, 'name': 'forge_floor'},
                           seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    n = _save_tiles(P.get_tiles_pro(r['tile_id']), OUT / f'floor_{seed}')
    print('  地面', n, '块', flush=True)
    return {'floor': f'{seed}:{n}'}


def do_trough(s, seed='6200'):
    r = P.create_tiles_pro(TROUGH, note='锻造室熔炼槽', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           tile_feature='roads', outline_mode='segmentation',
                           target_palette={'colors': FLOOR_PAL + B['iron'][4:], 'name': 'forge_trough'}, seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    n = _save_tiles(P.get_tiles_pro(r['tile_id']), OUT / f'trough_{seed}')
    print('  熔炼槽', n, '块', flush=True)
    return {'trough': f'{seed}:{n}'}


def _mapobj_body(desc, w, h, view, seed, init=None, strength=300):
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'view': view,
            'outline': 'single color outline', 'shading': 'medium shading', 'detail': 'high detail', 'seed': seed}
    if init:   # 起始图：拿已经用上的原图（raw/…/img/<名字>.png）当底，画风和尺寸跟它对得上
        body['init_image'] = _b64(IMG / f'{init}.png')
        body['init_image_strength'] = strength
    return body


def do_objs(s, *names):
    """一批 map-objects 一起提交、一起等（每件 1 次左右）。名字后面可以带 @种子，比如 wall_a@6311"""
    IMG.mkdir(parents=True, exist_ok=True)
    # Tier 1 最多同时 8 个后台任务（2026-11-28 第一次一口气交 11 个撞了 429）：一批最多 CHUNK 个，交完等完再交下一批
    CHUNK = 5
    todo = list(names or OBJS)
    jobs = {}
    done = {}
    while todo:
        batch, todo = todo[:CHUNK], todo[CHUNK:]
        ids = []
        for raw in batch:
            n, _, sd = raw.partition('@')
            w, h, view, desc, *rest = OBJS[n]
            seed = int(sd) if sd else 6300 + list(OBJS).index(n)
            body = _mapobj_body(desc, w, h, view, seed, init=rest[0] if rest else None)
            r = P.call('POST', '/map-objects', body)
            P.log_usage('/map-objects', body, r, f'forge_{n}_{seed}')
            jobs[r['background_job_id']] = f'forge_{n}_{seed}'
            ids.append(r['background_job_id'])
            time.sleep(0.5)
        done.update(P.wait_jobs(ids))
        _save_done(done, jobs)
    got = {}
    for j, name in jobs.items():
        res = done[j]
        img = (res.get('last_response') or {}).get('image')
        if res.get('status') != 'completed' or not isinstance(img, str):
            print('失败', name, json.dumps(res.get('last_response'), ensure_ascii=False)[:200])
            got[name] = None
            continue
        p = IMG / f'{name}.png'
        p.write_bytes(base64.b64decode(img))
        got[name] = p.name
        print('  ', name, flush=True)
    return {'objs': got}


def _save_done(done, jobs):
    """每批等完就先存（2026-11-28 第二批：第 6 件参数不对报错，前 5 件没存，只好从记账日志取回）"""
    for j, res in done.items():
        img = (res.get('last_response') or {}).get('image')
        p = IMG / f'{jobs[j]}.png'
        if res.get('status') == 'completed' and isinstance(img, str) and not p.exists():
            p.write_bytes(base64.b64decode(img))


def _b64(path):
    return {'type': 'base64', 'base64': base64.b64encode(Path(path).read_bytes()).decode(), 'format': 'png'}


def do_anim(s, name, desc, frames='8'):
    """给一件物件（raw 里的 png，名字不带后缀）做逐帧动画：animate-pixminimax，首帧不变，返回 帧数 + 1 张。"""
    src = IMG / f'{name}.png'
    body = {'first_frame': _b64(src), 'description': desc, 'frame_count': int(frames), 'seed': 6900}
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    P.log_usage('/animate-pixminimax', {k: v for k, v in body.items() if k != 'first_frame'}, r, f'forge_anim_{name}')
    res = P.wait_job(r['background_job_id'], quiet=True) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    d = OUT / f'anim_{name}'
    d.mkdir(parents=True, exist_ok=True)
    for i, im in enumerate(imgs):
        b = im.get('base64') if isinstance(im, dict) else im
        (d / f'{i:02d}.png').write_bytes(base64.b64decode(b))
    print('  动画', name, len(imgs), '帧 →', d, flush=True)
    if not imgs:
        print('  回答里的键：', list(lr.keys())[:12])
    return {'anim': f'{name}:{len(imgs)}'}


STEPS = {'floor': (14, do_floor), 'trough': (30, do_trough), 'objs': (16, do_objs), 'anim': (4, do_anim)}

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    name = sys.argv[1] if len(sys.argv) > 1 else ''
    if name not in STEPS:
        raise SystemExit(__doc__)
    cost, fn = STEPS[name]
    args = sys.argv[2:]
    try:
        PR.step('forge_' + name + ('_' + '_'.join(a.replace(' ', '-')[:20] for a in args) if args else ''), cost, fn, *args)
    except P.ApiError as e:
        raise SystemExit(str(e))
