"""骑士每一帧两只靴子在哪（2026-11-30 Jacky：「能不能让骑士脚下的火花的痕迹从它的鞋上冒出，而不是在永远固定位置出现」）。

单靠像素找最下面的两团不可靠（贴地甩尾时撑地的手也在最下面，正面两只脚常连成一团），所以：
1. 每一帧送 PixelLab /estimate-skeleton（0.1 次 / 帧），拿左右脚踝；
2. 脚踝往下找这只脚最下面那一格不透明像素，当靴底（火从靴底冒）；
3. 结果写进 src/data/knightBoots.ts（编号 → 每帧 [左靴 x, y, 右靴 x, y]，帧内美术像素坐标；估不出来的帧写 null，游戏里退回原来的固定位置）。

    python tools/art/px_knight_boots.py test <编号> <帧号,帧号…>   # 试几帧，画十字看准不准（raw/art/pixellab/production/knight_boots/）
    python tools/art/px_knight_boots.py run [编号正则]              # 估全部（已经估过的跳过），再生成 knightBoots.ts
    python tools/art/px_knight_boots.py write                      # 只按已有结果重新生成 knightBoots.ts
"""
import base64
import io
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = P.ROOT
PX = ROOT / 'public' / 'assets' / 'art' / 'characters' / 'px'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'knight_boots'
CACHE = OUT / 'keypoints.json'
TS = ROOT / 'src' / 'data' / 'knightBoots.ts'
MAN = {a['id']: a for a in json.loads((ROOT / 'public/assets/manifest.art.json').read_text(encoding='utf-8'))['assets']}
# 骑士在地上滑的那几套：直行、缓转、急转（开场、死亡、零档站姿不喷火）
DEFAULT = r'^knight_px_(stride|bank_[lr]|drift_[lr]|cut_[fb]|stab)_'   # 2026-11-30 加了出刀的短动作；write 只写对得上这个的，单独跑新的一套会把别的冲掉
REACH = 8


def frames_of(sid):
    a = MAN[sid]
    im = np.asarray(Image.open(ROOT / 'public/assets' / a['path']).convert('RGBA'))
    fw, fh = a['frameWidth'], a['frameHeight']
    return [im[:fh, k * fw:(k + 1) * fw] for k in range(im.shape[1] // fw)]


def png64(arr):
    b = io.BytesIO()
    Image.fromarray(arr).save(b, 'PNG')
    return base64.b64encode(b.getvalue()).decode()


def estimate(arr, note):
    body = {'image': {'type': 'base64', 'base64': png64(arr), 'format': 'png'}}
    r = P.call('POST', '/estimate-skeleton', body)
    P.log_usage('/estimate-skeleton', body, r, note)
    return r.get('keypoints') or []


def sole(arr, x, y):
    """从脚踝 (x, y)（帧内像素）往下：这只脚所在的几列里最下面那格不透明像素，算靴底"""
    # 只认实心像素（图里有很淡的半透明边，算进去靴底会落到身子外面），最多往下找 REACH 格
    al = arr[..., 3] >= 128
    h, w = al.shape
    xi = int(round(x))
    y0 = int(max(0, y - 2))
    best = None
    for dx in range(-3, 4):
        cx = xi + dx
        if cx < 0 or cx >= w:
            continue
        ys = np.where(al[y0:min(h, int(y) + REACH), cx])[0]
        if len(ys):
            # 只往下找到第一段连着的实心像素的底（不跳到下面别的东西上）
            col = al[:, cx]
            yy = y0 + int(ys[0])
            while yy + 1 < min(h, int(y) + REACH) and col[yy + 1]:
                yy += 1
            if best is None or yy > best[1]:
                best = (cx + 0.5, yy + 1)
    return best or (x, y)


def boots(arr, kps):
    """keypoints → [左靴 x, y, 右靴 x, y]（帧内像素）；找不到脚踝 → None"""
    h, w = arr.shape[:2]
    pts = {}
    for k in kps:
        lab = str(k.get('label', '')).upper()
        # PixelLab 的 18 个关节里脚踝叫 LEFT LEG / RIGHT LEG（手腕叫 ARM）
        if lab.endswith(' LEG') or 'ANKLE' in lab:
            side = 'L' if 'LEFT' in lab else 'R' if 'RIGHT' in lab else None
            if side:
                pts[side] = (float(k['x']) * w, float(k['y']) * h)
    if 'L' not in pts or 'R' not in pts:
        return None
    lx, ly = sole(arr, *pts['L'])
    rx, ry = sole(arr, *pts['R'])
    return [round(lx, 1), round(ly, 1), round(rx, 1), round(ry, 1)]


def load():
    return json.loads(CACHE.read_text(encoding='utf-8')) if CACHE.exists() else {}


def save(c):
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8')


def overlay(sid, idxs, c, name):
    frs = frames_of(sid)
    S = 5
    fh, fw = frs[0].shape[:2]
    o = Image.new('RGB', (len(idxs) * (fw * S + 6) + 6, fh * S + 12), (60, 56, 64))
    d = ImageDraw.Draw(o)
    for j, i in enumerate(idxs):
        f = Image.fromarray(frs[i]).resize((fw * S, fh * S), Image.NEAREST)
        x0 = 6 + j * (fw * S + 6)
        o.paste(f, (x0, 6), f)
        b = boots(frs[i], c.get(f'{sid}:{i}', []))
        for k in c.get(f'{sid}:{i}', []):
            lab = str(k.get('label', '')).upper()
            if lab.endswith(' LEG') or 'KNEE' in lab or lab.endswith(' ARM'):
                px, py = x0 + k['x'] * fw * S, 6 + k['y'] * fh * S
                d.ellipse((px - 4, py - 4, px + 4, py + 4), outline=(255, 120, 0) if lab.endswith(' ARM') else (255, 255, 0))
        if b:
            for (bx, by), col in (((b[0], b[1]), (0, 255, 255)), ((b[2], b[3]), (255, 0, 255))):
                cx, cy = x0 + bx * S, 6 + by * S
                d.line((cx - 12, cy, cx + 12, cy), fill=col, width=3)
                d.line((cx, cy - 12, cx, cy + 12), fill=col, width=3)
    o.save(OUT / name)
    return OUT / name


def test(sid, idx):
    c = load()
    idxs = [int(x) for x in idx.split(',')]
    frs = frames_of(sid)
    for i in idxs:
        key = f'{sid}:{i}'
        if key not in c:
            c[key] = estimate(frs[i], f'骑士靴底 {key}')
            save(c)
    print('图', overlay(sid, idxs, c, f'test_{sid}.png'))
    print(json.dumps({f'{sid}:{i}': [k.get('label') for k in c[f'{sid}:{i}']] for i in idxs[:1]}, ensure_ascii=False))


def run(pattern=DEFAULT):
    c = load()
    ids = sorted(i for i in MAN if re.search(pattern, i) and not i.endswith('_glow'))
    todo = [(sid, k) for sid in ids for k in range(len(frames_of(sid))) if f'{sid}:{k}' not in c]
    print('要估', len(todo), '帧（每帧 0.1 次）')
    for n, (sid, k) in enumerate(todo):
        c[f'{sid}:{k}'] = estimate(frames_of(sid)[k], f'骑士靴底 {sid}:{k}')
        if n % 10 == 9:
            save(c)
            print(' ', n + 1, '/', len(todo), flush=True)
        time.sleep(0.3)
    save(c)
    write(pattern)


def write(pattern=DEFAULT):
    c = load()
    ids = sorted(i for i in MAN if re.search(pattern, i) and not i.endswith('_glow'))
    lines = []
    miss = 0
    for sid in ids:
        frs = frames_of(sid)
        row = []
        for k, f in enumerate(frs):
            kp = c.get(f'{sid}:{k}')
            b = boots(f, kp) if kp is not None else None
            if b is None:
                miss += 1
            row.append('null' if b is None else '[' + ', '.join(f'{v:g}' for v in b) + ']')
        lines.append(f"  {sid}: [{', '.join(row)}],")
    TS.write_text(
        '/**\n'
        ' * 骑士每一帧两只靴底在哪（帧内美术像素，[左靴 x, y, 右靴 x, y]；null = 这一帧估不出来，用原来的固定位置）。\n'
        ' * 脚下的火带和喷火从这两点冒（2026-11-30 Jacky：「让骑士脚下的火花的痕迹从它的鞋上冒出，而不是在永远固定位置出现」）。\n'
        ' * 生成的文件，别手改：python tools/art/px_knight_boots.py run（PixelLab 估骨架拿脚踝，再往下找靴底）\n'
        ' */\n'
        'export const KNIGHT_BOOTS: Record<string, readonly (readonly [number, number, number, number] | null)[]> = {\n'
        + '\n'.join(lines) + '\n};\n', encoding='utf-8')
    print('写好', TS, len(ids), '张，估不出来的帧', miss)


if __name__ == '__main__':
    cmd, *rest = sys.argv[1:]
    {'test': test, 'run': run, 'write': write}[cmd](*rest)
