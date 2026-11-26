"""重做的发布关卡（2026-11-26 主线：public 是游戏直接读的，只有复查过关的才许留在 public）。

对 public/assets/art/enemies/px 里和 git HEAD 不一样的每张图（主图；_glow 跟着主图走）：
  - 逐帧和 HEAD 的旧图比（同 sprite_qc --ref：剪影 IoU ≥ 0.85、高宽变化 ≤ 8%、新颜色 ≤ 40 格）——有一帧变了就不过；
  - 质检（小洞 / 散点 / 断块）不过的帧，只许是「原样保留的旧帧」（补不出来、按约定留旧帧标「没修好」），
    或者死亡动画里设计上飞出去的碎片（只拦小洞和散点）；
过关：留在 public。不过关：新图挪到 raw/art/pixellab/production/redo_stage/，public 退回 HEAD 的旧图，manifest 里改过的 land 也退回。

    python tools/art/px_redo_gate.py            # 扫一遍，打印每张的结论
"""
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sprite_qc as Q  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PX = 'public/assets/art/enemies/px'
MAN = ROOT / 'public' / 'assets' / 'manifest.art.json'
STAGE = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'redo_stage'
REPORT = STAGE / 'gate.json'
DUMMY_DEBRIS = {'enemy_px_dummy_hit', 'enemy_px_dummy_death'}


def head_bytes(rel):
    return subprocess.run(['git', 'show', f'HEAD:{rel}'], cwd=ROOT, capture_output=True).stdout


def manifest():
    return json.loads(MAN.read_text(encoding='utf-8'))


def death_of(aid):
    """enemy_x_death → (enemy_x, 1)；enemy_x_death3 → (enemy_x, 3)；不是死亡动画 → None"""
    import re
    m = re.match(r'^(enemy_.+?)_death(\d?)$', aid)
    if not m:
        return None
    return m.group(1), int(m.group(2) or 1)


def ref(o, n):
    a = np.asarray(n)[..., 3] >= Q.ALPHA
    b = np.asarray(o)[..., 3] >= Q.ALPHA
    iou = (a & b).sum() / max(1, (a | b).sum())

    def hw(m):
        ys, xs = np.where(m)
        return (ys.max() - ys.min() + 1, xs.max() - xs.min() + 1) if len(ys) else (0, 0)
    (hn, wn), (ho, wo) = hw(a), hw(b)
    return float(iou), abs(hn - ho) / max(1, ho), abs(wn - wo) / max(1, wo)


def judge(e):
    """返回 (过不过, 详情)"""
    rel = f'public/assets/{e["path"]}'
    hb = head_bytes(rel)
    new = Image.open(ROOT / rel).convert('RGBA')
    if not hb:
        return True, {'id': e['id'], 'note': 'HEAD 里没有（新图）'}
    old = Image.open(io.BytesIO(hb)).convert('RGBA')
    cw, ch, n = e['frameWidth'], e['frameHeight'], e['frames']
    d = death_of(e['id'])
    debris = False
    strays_ok = e['id'] in DUMMY_DEBRIS                         # 木人挨打 / 碎掉：草屑木屑都是 1–6 格的小碎点，散点也算设计
    if strays_ok:
        debris = True
    elif d:
        import px_enemy_redo_death as RD
        import px_enemy_death as D
        debris = (D.base_id(d[0]), d[1]) in RD.DEBRIS
    drift, kept_bad, new_bad, debris_frames, rows = [], [], [], [], []
    for i in range(n):
        box = (i * cw, 0, (i + 1) * cw, ch)
        fo, fn = old.crop(box), new.crop(box)
        iou, dh, dw = ref(fo, fn)
        cd = Q.color_drift(fo, fn)
        r, _ = Q.check(fn)
        same = (np.asarray(fo) == np.asarray(fn)).all()
        bad = r['small_holes'] or r['strays'] or r['parts']
        rows.append({'frame': i, 'iou': round(iou, 3), 'dh': round(dh, 3), 'dw': round(dw, 3), 'color': cd, 'holes': r['small_holes'],
                     'strays': r['strays'], 'parts': r['parts'], 'same_as_old': bool(same)})
        if iou < Q.REF_IOU or dh > Q.REF_SIZE or dw > Q.REF_SIZE or cd > Q.REF_COLOR:
            drift.append(i)
        if bad:
            if debris and not r['small_holes'] and (strays_ok or not r['strays']):
                debris_frames.append(i)                         # 设计好的碎片（先判这个：旧帧原样留着、但只是带碎片的，不算「没修好」）
            elif same:
                kept_bad.append(i)
            else:
                new_bad.append(i)
    ok = not drift and not new_bad
    return ok, {'id': e['id'], 'drift': drift, 'not_fixed': kept_bad, 'new_bad': new_bad, 'debris': debris_frames, 'frames': rows}


def gate(aid, quiet=False):
    m = manifest()
    E = {a['id']: a for a in m['assets']}
    e = E[aid]
    ok, info = judge(e)
    info['published'] = ok
    if not ok:
        STAGE.mkdir(parents=True, exist_ok=True)
        for x in (e, E.get(aid + '_glow')):
            if not x:
                continue
            rel = f'public/assets/{x["path"]}'
            shutil.copy(ROOT / rel, STAGE / Path(rel).name)
            hb = head_bytes(rel)
            if hb:
                (ROOT / rel).write_bytes(hb)
        # manifest 里这条改过（死亡动画的 land）就退回 HEAD
        hm = json.loads(head_bytes('public/assets/manifest.art.json').decode('utf-8'))
        he = next((a for a in hm['assets'] if a['id'] == aid), None)
        if he and he.get('land') != e.get('land'):
            import px_enemy_redo_death as RD
            RD.patch_entry(aid, land=he.get('land'))
            info['land_reverted'] = True
    allr = json.loads(REPORT.read_text(encoding='utf-8')) if REPORT.exists() else {}
    allr[aid] = info
    STAGE.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(allr, ensure_ascii=False, indent=1), encoding='utf-8')
    if not quiet:
        print(line(info), flush=True)
    return ok, info


def line(info):
    s = f"  {info['id']:<40} {'进 public' if info['published'] else '没过，退回旧图（新图在 redo_stage）'}"
    if info.get('drift'):
        s += f"  姿势 / 样子变了 {info['drift']}"
    if info.get('new_bad'):
        s += f"  新帧质检不过 {info['new_bad']}"
    if info.get('not_fixed'):
        s += f"  没修好（留旧帧） {info['not_fixed']}"
    if info.get('debris'):
        s += f"  故意的碎片 {info['debris']}"
    return s


def sweep():
    out = subprocess.run(['git', 'diff', '--name-only', '--', PX], cwd=ROOT, capture_output=True, text=True).stdout.split()
    m = manifest()
    by_path = {f"public/assets/{a['path']}": a for a in m['assets']}
    for rel in out:
        e = by_path.get(rel)
        if not e or e['id'].endswith('_glow'):
            continue
        gate(e['id'])


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sweep()
