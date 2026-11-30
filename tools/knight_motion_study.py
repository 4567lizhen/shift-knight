"""骑士动作体检（2026-11-29 夜里的调研，docs/调研/骑士动作与打光/）：按游戏里逐帧记下来的「这一帧显示哪张图的第几帧」，
离线把每一帧实际显示的图拼出来，量画面到底怎么在跳。

    python tools/knight_motion_study.py <记录.json> [名字] [--sheets 目录=替换图的目录]

记录 = [[图编号去掉 knight_px_, 帧号, 精灵相对骑士位置的 dx, dy（屏幕像素）], ...]，一帧一条（60 帧 / 秒）。
转向脚本固定（见 SEGMENTS）：直行、缓弯、掉头、左右摆、连续直角弯、反向绕圈。

量的东西（都按美术像素）：
- 换图：显示的图变了（换了帧或者换了一套图）。每秒几次。
- 跳变率：这次换图前后，两张图不透明像素的并集里有多少像素变了。≥ 60% 记一次「大跳」。
- 轮廓挪动：换图前后不透明像素重心挪了多少格。
- 每一段转向里各自的数。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
MAN = {a['id']: a for a in json.loads((ROOT / 'public/assets/manifest.art.json').read_text(encoding='utf-8'))['assets']}
SEGMENTS = [('直行', 0, 3), ('缓弯', 3, 7), ('直行2', 7, 8), ('掉头后直行', 8, 11), ('左右摆', 11, 15), ('连续直角弯', 15, 16), ('反向绕圈', 16, 20)]
C = 128          # 拼图画布
OX, OY = 64, 96  # 锚点落在画布的这里
_cache = {}


def frame_img(key, idx, alt=None):
    k = (key, idx)
    if k in _cache:
        return _cache[k]
    if key.startswith('knight_try_'):
        # 试用套（?knightset=<名字>）：--sheets 指到 public/assets/art/characters/px_try/<名字>
        d = key[len('knight_try_'):]
        q = Path(alt) / f'knight_px_{Path(alt).name}_{d}.png'
        sheet = Image.open(q).convert('RGBA')
        n = sheet.width // 68
        f = np.asarray(sheet.crop(((idx % n) * 68, 0, (idx % n + 1) * 68, 68)))
        _cache[k] = (f, 34, 51)
        return _cache[k]
    a = MAN['knight_px_' + key]
    p = None
    if alt:
        q = Path(alt) / f'knight_px_{key}.png'
        if q.exists():
            p = q
    p = p or ROOT / 'public/assets' / a['path']
    sheet = Image.open(p).convert('RGBA')
    fw, fh = a['frameWidth'], a['frameHeight']
    n = sheet.width // fw
    f = np.asarray(sheet.crop(((idx % n) * fw, 0, (idx % n + 1) * fw, fh)))
    ox, oy = a.get('origin', [0.5, 0.5])
    _cache[k] = (f, int(round(fw * ox)), int(round(fh * oy)))
    return _cache[k]


def shown(entry, alt=None):
    key, idx, dx, dy = entry
    f, ax, ay = frame_img(key, idx, alt)
    c = np.zeros((C, C, 4), np.uint8)
    # dx / dy 是「精灵位置 − 骑士的小数位置」，里面主要是取整的零头（±1 屏幕像素），不算进画面变化
    x0 = OX - ax
    y0 = OY - ay
    h, w = f.shape[:2]
    c[y0:y0 + h, x0:x0 + w] = f
    return c


def family(key):
    if key.startswith('knight_try_'):
        return 'try'
    for fam in ('stride', 'standup', 'stand', 'skate', 'sprint', 'dash', 'bank', 'drift', 'shift_up1', 'shift_up2', 'shift_down', 'glide', 'slash'):
        if key.startswith(fam):
            return fam
    return key


def detail(a, b, rows=16, reach=3):
    """细节抖动：人最上面 rows 行（头、面具、肩），先按最合适的整体平移（±reach 格）对齐，再看还有多少像素不一样。
    正常动作里头是整块平移的，对齐以后应该接近 0；每帧重画的图对齐以后还是一片不一样。"""
    al = a[..., 3] > 0
    top = int(np.where(al.any(1))[0].min())
    A = a[top:top + rows]
    best = 1.0
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            y0 = top + dy
            if y0 < 0:
                continue
            B = np.roll(b, -dx, axis=1)[y0:y0 + rows]
            if B.shape != A.shape:
                continue
            u = (A[..., 3] > 0) | (B[..., 3] > 0)
            best = min(best, float(((A != B).any(-1) & u).sum() / max(1, u.sum())))
    return best


def study(log, alt=None):
    log = [e for e in log if isinstance(e, list)]
    rows = []
    prev = shown(log[0], alt)
    for i in range(1, len(log)):
        cur = shown(log[i], alt)
        if log[i][:2] != log[i - 1][:2]:
            ua = (prev[..., 3] > 0) | (cur[..., 3] > 0)
            ch = float((((prev != cur).any(-1)) & ua).sum() / max(1, ua.sum()))
            pa, ca = prev[..., 3] > 0, cur[..., 3] > 0
            cp = np.array([np.where(pa)[1].mean(), np.where(pa)[0].mean()])
            cc = np.array([np.where(ca)[1].mean(), np.where(ca)[0].mean()])
            hp = np.where(pa.any(1))[0]
            hc = np.where(ca.any(1))[0]
            rows.append({'t': i / 60, 'ch': ch, 'shift': float(np.hypot(*(cc - cp))), 'tex': log[i][0] != log[i - 1][0],
                         'fam': family(log[i][0]) != family(log[i - 1][0]), 'dh': abs(int(hp.max() - hp.min()) - int(hc.max() - hc.min())),
                         'detail': detail(prev, cur)})
        prev = cur
    secs = len(log) / 60

    def stats(rs, dur):
        if not rs:
            return {'换图每秒': 0, '跳变率中位': 0, '大跳每秒': 0, '轮廓挪动中位': 0, '轮廓挪动最大': 0, '换一套图每秒': 0, '换姿势每秒': 0, '身高跳≥6格每秒': 0, '同一套里细节抖动中位': 0}
        ch = np.array([r['ch'] for r in rs])
        sh = np.array([r['shift'] for r in rs])
        same = [r['detail'] for r in rs if not r['tex']]
        return {'换图每秒': round(len(rs) / dur, 1), '跳变率中位': round(float(np.median(ch)) * 100), '大跳每秒': round(float((ch >= 0.6).sum()) / dur, 1),
                '轮廓挪动中位': round(float(np.median(sh)), 1), '轮廓挪动最大': round(float(sh.max()), 1),
                '换一套图每秒': round(sum(r['tex'] for r in rs) / dur, 1), '换姿势每秒': round(sum(r['fam'] for r in rs) / dur, 1),
                '身高跳≥6格每秒': round(sum(r['dh'] >= 6 for r in rs) / dur, 1),
                '同一套里细节抖动中位': round(float(np.median(same)) * 100) if same else 0}
    out = {'整段': stats(rows, secs)}
    for name, a, b in SEGMENTS:
        out[name] = stats([r for r in rows if a <= r['t'] < b], b - a)
    share = {}
    for e in log:
        share[family(e[0])] = share.get(family(e[0]), 0) + 1
    out['各套图占比'] = {k: round(v / len(log) * 100) for k, v in sorted(share.items(), key=lambda kv: -kv[1])}
    return out


if __name__ == '__main__':
    args = sys.argv[1:]
    alt = None
    if '--sheets' in args:
        i = args.index('--sheets')
        alt = args[i + 1]
        del args[i:i + 2]
    data = json.loads(Path(args[0]).read_text(encoding='utf-8'))
    name = args[1] if len(args) > 1 else Path(args[0]).stem
    res = study(data, alt)
    print(name)
    for k, v in res.items():
        print(' ', k, json.dumps(v, ensure_ascii=False))
