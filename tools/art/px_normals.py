"""精灵的法线贴图（2026-11-29 Jacky：「主要的问题出现在人物身上打光上了……给人物上像素的法线贴图……区分出人物身上的阴影结构，增加立体感」）。

用 PixelLab 的 /normal-map：一整条动画一起送，形状只规划一次再套到每一帧，所以光照不会每帧乱跳。
lite 0.1 次、pro 0.5 次（只在交图时扣）。

    python tools/art/px_normals.py get <精灵表.png> <帧数> <lite|pro> [输出.png]   # 要法线图
    python tools/art/px_normals.py preview <精灵表.png> <法线表.png> <帧数> <输出目录>  # 离线打光对比（不花次数）

法线图约定 opengl：R = 朝右，G = 朝上，B = 朝镜头；透明的地方 alpha = 0。
"""
import base64
import io
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402


def b64(path):
    return {'type': 'base64', 'base64': base64.b64encode(Path(path).read_bytes()).decode(), 'format': 'png'}


def get(sheet, frames, mode='lite', out=None):
    body = {'image': b64(sheet), 'frames': int(frames), 'mode': mode, 'kind': 'character', 'convention': 'opengl'}
    r = P.call('POST', '/normal-map', body, timeout=120)
    P.log_usage('/normal-map', {'sheet': Path(sheet).name, 'frames': int(frames), 'mode': mode}, r, f'法线图 {Path(sheet).name}（{mode}）')
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:400])
    lr = j.get('last_response') or {}
    img = lr.get('image')
    data = img.get('base64') if isinstance(img, dict) else img
    out = out or str(Path(sheet).with_name(Path(sheet).stem + f'_normal_{mode}.png'))
    Image.open(io.BytesIO(base64.b64decode(data))).save(out)
    print('法线图', out, '参数', json.dumps(lr.get('look'), ensure_ascii=False))


# ───────────────────────── 离线打光（不花次数） ─────────────────────────
def light(albedo, normal, lights, ambient, bands=0, flat=False):
    """albedo、normal：H×W×4。lights：[(x, y, 高度, 半径, 颜色 rgb 0–1, 强度)]（像素坐标，y 朝下）。
    flat=True：不看法线，和游戏现在一样只按距离变暗。bands>0：亮度分几档（像素画的硬阴影）。"""
    H, W = albedo.shape[:2]
    a = albedo[..., :3].astype(float) / 255
    n = normal[..., :3].astype(float) / 255 * 2 - 1
    n /= np.maximum(1e-6, np.linalg.norm(n, axis=-1, keepdims=True))
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    tot = np.zeros((H, W, 3)) + np.array(ambient)
    for lx, ly, lz, rad, col, inten in lights:
        dx, dy = lx - xx, -(ly - yy)                # 法线的 G 朝上，屏幕 y 朝下
        L = np.stack([dx, dy, np.full_like(dx, lz)], -1)
        d = np.linalg.norm(L, axis=-1, keepdims=True)
        L /= np.maximum(1e-6, d)
        att = np.clip(1 - d[..., 0] / rad, 0, 1) ** 1.5
        k = att if flat else att * np.clip((n * L).sum(-1), 0, 1)
        if bands > 0:
            k = np.floor(k * bands + 0.5) / bands
        tot += k[..., None] * np.array(col) * inten
    rgb = np.clip(a * tot, 0, 1)
    out = np.zeros_like(albedo)
    out[..., :3] = (rgb * 255).astype(np.uint8)
    out[..., 3] = albedo[..., 3]
    return out


ROOT = P.ROOT
NORMAL_DIR = ROOT / 'public' / 'assets' / 'art' / 'characters' / 'px' / 'normal'
LIST_TS = ROOT / 'src' / 'data' / 'normalMaps.ts'
# 骑士在游戏里会用到的几套（滑行、前探、冲刺、压弯、漂移、换挡过渡、挥刀、倒地、起身）
KNIGHT_SETS = r'^knight_px_(glide|skate|sprint|dash|bank_l|bank_r|drift_l|drift_r|shift_up1|shift_up2|shift_down|death|standup|slash)(_|$)'


def batch(pattern=KNIGHT_SETS, mode='lite', chunk='3', gap='3'):
    """manifest 里编号对得上的精灵表一张张要法线图（每批 chunk 个同时跑），存到 NORMAL_DIR/<编号>.png，再写一份清单给游戏读。已经有的跳过。"""
    import re
    man = json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))
    todo = []
    for a in man['assets']:
        if not re.match(pattern, a['id']):
            continue
        src = ROOT / 'public' / 'assets' / a['path']
        w, _ = Image.open(src).size
        todo.append((a['id'], src, max(1, w // a['frameWidth']) if a.get('frameWidth') else 1))
    NORMAL_DIR.mkdir(parents=True, exist_ok=True)
    left = [t for t in todo if not (NORMAL_DIR / f'{t[0]}.png').exists()]
    print(f'{len(todo)} 张，要出 {len(left)} 张（{mode}）')
    n = int(chunk)
    for i in range(0, len(left), n):
        jobs = {}
        for aid, src, frames in left[i:i + n]:
            body = {'image': b64(src), 'frames': int(frames), 'mode': mode, 'kind': 'character', 'convention': 'opengl'}
            r = P.call('POST', '/normal-map', body, timeout=120)
            P.log_usage('/normal-map', {'id': aid, 'frames': frames, 'mode': mode}, r, f'法线图 {aid}（{mode}）')
            jobs[r['background_job_id']] = aid
            time.sleep(float(gap))          # 一次送太多会被拒（3003「生成之间要等久一点」）；被拒的不扣次数
        done = P.wait_jobs(list(jobs))
        for jid, res in done.items():
            if res.get('status') != 'completed':
                print('失败', jobs[jid], json.dumps(res.get('last_response'), ensure_ascii=False)[:200])
                continue
            img = (res.get('last_response') or {}).get('image')
            data = img.get('base64') if isinstance(img, dict) else img
            Image.open(io.BytesIO(base64.b64decode(data))).save(NORMAL_DIR / f'{jobs[jid]}.png')
    write_list()


def write_list():
    ids = sorted(p.stem for p in NORMAL_DIR.glob('*.png'))
    LIST_TS.write_text(
        '/**\n * 有法线图的精灵（编号 → assets/art/characters/px/normal/<编号>.png）。tools/art/px_normals.py batch 生成，别手改。\n'
        ' * 加载时和原图一起装进同一张贴图（Phaser 的 normalMap），人物法线打光（src/game/normalLight.ts）读它\n */\n'
        'export const NORMAL_MAP_DIR = \'assets/art/characters/px/normal/\';\n'
        f'export const NORMAL_MAPS: ReadonlySet<string> = new Set([\n' + ''.join(f"  '{i}',\n" for i in ids) + ']);\n',
        encoding='utf-8')
    print('清单', LIST_TS, len(ids), '张')


if __name__ == '__main__':
    cmd, *rest = sys.argv[1:]
    {'get': get, 'batch': batch, 'list': write_list}[cmd](*rest)
