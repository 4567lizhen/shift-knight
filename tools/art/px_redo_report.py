"""敌人重做汇总（2026-11-26）：每个素材现在 public 里的样子 vs 重做前的原图（redo_old；没备份的 = 没动过）。

    python tools/art/px_redo_report.py        # 打印 + 写 review/美术样张/敌人重做/汇总.md

每个素材一行：换了哪几帧（新出的）、还不过质检的帧（「没修好」= 原样留着的旧帧）、设计好的碎片帧、有没有试过（预算停了没轮到的标出来）。
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sprite_qc as Q  # noqa: E402
import px_enemy_death as D  # noqa: E402
import px_enemy_redo as R  # noqa: E402
import px_enemy_redo_death as RD  # noqa: E402
import px_redo_gate as G  # noqa: E402

ROOT = R.ROOT
OUT = ROOT / 'review' / '美术样张' / '敌人重做' / '汇总.md'


def ids():
    loops = list(R.FAMILY) + ['enemy_steel_bat']
    deaths = [RD.death_id(e, n) for e in D.ENEMIES for n in range(1, 6) if RD.entry(RD.death_id(e, n))]
    dummy = ['enemy_px_dummy', 'enemy_px_dummy_hit', 'enemy_px_dummy_death']
    seen, out = set(), []
    for x in loops + deaths + dummy:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def tried(aid):
    """补帧试过没有：死亡看 _fixcand / _fixed；循环同理"""
    d = G.death_of(aid)
    if aid.startswith('enemy_px_dummy'):
        return True
    if d and d[0] in D.ENEMIES:
        rel = RD.src(d[0], d[1])[0]
    elif aid in R.FAMILY or aid == 'enemy_steel_bat':
        rel = R.src_of(aid)[1]
    else:
        return False
    fx = ROOT / (rel + '_fixed')
    done = fx.exists() and any(q.stem.isdigit() for q in fx.rglob('*.png'))
    if done:
        return True
    return 'half' if (ROOT / (rel + '_fixcand')).exists() else False


def row(aid):
    m = json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))
    e = next(a for a in m['assets'] if a['id'] == aid)
    cur = Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA')
    old_p = R.OLD / Path(e['path']).name
    old = Image.open(old_p).convert('RGBA') if old_p.exists() else cur
    cw, ch, n = e['frameWidth'], e['frameHeight'], e['frames']
    d = G.death_of(aid)
    debris_rule = aid in G.DUMMY_DEBRIS or (d and d[0] in D.ENEMIES and (D.base_id(d[0]), d[1]) in RD.DEBRIS)
    changed, still_bad, debris = [], [], []
    for i in range(n):
        box = (i * cw, 0, (i + 1) * cw, ch)
        fo, fn = old.crop(box), cur.crop(box)
        if not (np.asarray(fo) == np.asarray(fn)).all():
            changed.append(i)
        r, _ = Q.check(fn)
        if r['small_holes'] or r['strays'] or r['parts']:
            if debris_rule and not r['small_holes'] and (aid in G.DUMMY_DEBRIS or not r['strays']):
                debris.append(i)
            else:
                still_bad.append(i)
    gate = json.loads(G.REPORT.read_text(encoding='utf-8')).get(aid, {}) if G.REPORT.exists() else {}
    staged = gate and not gate.get('published')
    if not still_bad:
        state = '过关' if changed or not old_p.exists() else '过关（本来就没问题）'
    elif aid == 'enemy_steel_bat':
        state = 'Jacky 定：保留旧图'
    elif tried(aid) == 'half':
        state = '补到一半预算到了'
    elif not tried(aid):
        state = '没轮到（预算到了）'
    elif staged:
        state = '新图没过对照、退回旧图'
    else:
        state = '部分没修好'
    return {'id': aid, 'frames': n, 'changed': changed, 'not_fixed': still_bad, 'debris': debris, 'state': state}


def main():
    rows = [row(a) for a in ids()]
    lines = ['# 敌人重做汇总（2026-11-26）', '',
             '「换了」= 这几帧是重新生成的（质检全 0、和旧帧剪影 IoU ≥ 0.85、高宽 ≤ 8%、新颜色 ≤ 40 格）；'
             '「没修好」= 补不出过关的，原样留着旧帧（还带洞 / 散点 / 断块）；「碎片」= 设计上飞出去的东西（武器、铁片、炮管、甲片、草屑）。', '',
             '| 素材 | 帧 | 状态 | 换了 | 没修好 | 碎片 |', '|---|---|---|---|---|---|']
    for r in rows:
        lines.append(f"| {r['id']} | {r['frames']} | {r['state']} | {r['changed'] or ''} | {r['not_fixed'] or ''} | {r['debris'] or ''} |")
    from collections import Counter
    c = Counter(r['state'] for r in rows)
    tot_bad = sum(len(r['not_fixed']) for r in rows)
    tot_fr = sum(r['frames'] for r in rows)
    tot_ch = sum(len(r['changed']) for r in rows)
    lines += ['', f'合计 {len(rows)} 段 {tot_fr} 帧：换了 {tot_ch} 帧；还不过质检的 {tot_bad} 帧。按状态：' +
              '，'.join(f'{k} {v}' for k, v in c.items())]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
