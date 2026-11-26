"""敌人按新质检规矩重做（2026-11-26，Jacky 点头；主线派活）。

规矩：tools/sprite_qc.py 小洞 = 0、散点 = 0、断块 = 0（死亡 / 挨打里故意飞出去的碎片除外，逐帧列出来）；
不过关就换种子重新生成，不在图上补；不做任何改像素形状的后处理（去散点、补洞、贴头、拼腰、压扁），只允许锁色板；
编号、帧大小、帧数、fps、锚点、ground 都不变。

    python tools/art/px_enemy_redo.py trial <角色> <方式名> <种子...>   # 在原角色上出几版动画（每版 1 次左右），下载、对原始帧跑质检
    python tools/art/px_enemy_redo.py report                          # 汇总所有试过的版本：每种方式的单帧过关率、整段全过的比例

方式（ACT）：pm_walk = pixminimax 模板动作 walking（原来的走路）；v3_walk = v3 文字走路；pm_sprint = full sprinting（原来的冲锋）；v3_charge = v3 文字冲锋 ……
"""
import json
import sys
import time
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import sprite_qc as Q  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PROD = ROOT / 'raw' / 'art' / 'pixellab' / 'production'
TRIALS = PROD / 'redo_trials.json'

ACT = {
    'pm_walk': dict(template_action='walking'),
    'v3_walk': dict(mode='v3', frame_count=8, action_description='walking forward at a steady pace, a smooth seamless walk cycle, legs stepping clearly'),
    'pm_sprint': dict(template_action='full sprinting'),
    'v3_charge': dict(mode='v3', frame_count=8, action_description='charging forward at full speed with its head lowered and steel tusks forward, steel legs galloping, seamless loop'),
    'v3_sprint_from': dict(mode='v3', frame_count=8, action_description=(
        'continues sprinting at full speed in exactly this side-on galloping pose: a fast seamless gallop cycle, front legs reaching far forward '
        'and hind legs pushing far back, then gathering under the body, head low with the steel tusks forward, same size and same view')),
    'v3_gallop': dict(mode='v3', frame_count=8, action_description=(
        'full-speed gallop, a fast seamless gallop cycle: the front legs reach far forward while the hind legs push far back so the body '
        'stretches out long, then all four legs gather under the body, head held low with the steel tusks pointing forward, '
        'body bobbing with each stride')),
}


def char_id(key):
    return json.loads((PROD / key / 'character.json').read_text(encoding='utf-8'))['id']


def load_trials():
    return json.loads(TRIALS.read_text(encoding='utf-8')) if TRIALS.exists() else []


def save_trials(t):
    TRIALS.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding='utf-8')


def qc_folder(folder):
    out = []
    for p in sorted(Path(folder).glob('*.png')):
        r, _ = Q.check(Image.open(p))
        out.append({'frame': p.stem, 'small_holes': r['small_holes'], 'strays': r['strays'], 'parts': r['parts'],
                    'ok': r['small_holes'] == 0 and r['strays'] == 0 and r['parts'] == 0})
    return out


START = {   # 方式名: 起始帧（相对 PROD；v3 从这一帧接着动，8 帧全部新生成）——让动作沿用现有那段的样子
    'v3_sprint_from': 'boar/anim/sprint_east__5e691518/east/02.png',
}


def trial(key, act, seeds, direction='east'):
    import px_knight_skel as KS
    cid = char_id(key)
    jobs = []
    for sd in seeds:
        params = dict(ACT[act])
        if act in START:
            params.update(custom_start_frame=KS.b64(Image.open(PROD / START[act]).convert('RGBA')), keep_first_frame=False)
        params.update(directions=[direction], animation_name=f'redo {act} {sd}', target_palette=PAL.target_palette('enemy'), seed=int(sd))
        r = P.animate(cid, note=f'重做质检：{key} {act} 种子 {sd}', **params)
        jobs.append((sd, r.get('animation_group_id'), r.get('background_job_ids') or []))
        time.sleep(0.5)
    allj = [j for _, _, js in jobs for j in js]
    done = P.wait_jobs(allj)
    c = P.get_character(cid)
    by_gid = {a.get('animation_group_id'): a for a in (c.get('animations') or [])}
    t = load_trials()
    for sd, gid, js in jobs:
        a = by_gid.get(gid)
        ok_jobs = all(done.get(j, {}).get('status') == 'completed' for j in js)
        if not a or not ok_jobs:
            print('失败', key, act, sd)
            continue
        folder = PROD / key / 'redo' / f'{act}_{sd}'
        for d in a.get('directions') or []:
            if d['direction'] != direction:
                continue
            for i, url in enumerate(d.get('frames') or []):
                P._download(url, folder / direction / f'{i:02d}.png')
        res = qc_folder(folder / direction)
        n_ok = sum(r['ok'] for r in res)
        t.append({'key': key, 'act': act, 'seed': sd, 'gid': gid, 'folder': str(folder.relative_to(ROOT)), 'frames': len(res), 'ok': n_ok,
                  'all_ok': n_ok == len(res), 'detail': res})
        print(f'  {key} {act} 种子 {sd}：{n_ok}/{len(res)} 帧过关' + ('  ← 整段全过' if n_ok == len(res) else ''), flush=True)
    save_trials(t)


def _sim(a, b):
    """两帧有多像：不透明区域的 IoU（姿势）减去颜色差的一点点。"""
    import numpy as np
    A, B = np.asarray(a.convert('RGBA')), np.asarray(b.convert('RGBA'))
    ma, mb = A[..., 3] > 127, B[..., 3] > 127
    iou = (ma & mb).sum() / max(1, (ma | mb).sum())
    both = ma & mb
    cd = np.abs(A[..., :3].astype(int) - B[..., :3].astype(int))[both].mean() / 255 if both.any() else 1
    return iou - 0.3 * cd


def fix(key, src_rel, act, loop=True, drop_first=False, tries=3, direction='east', seed0=9500):
    """一段里不过关的帧，用前后两帧当起止帧让 v3 插 4 帧，挑过质检、和原来那帧姿势最像的一张换上（重新生成，不在原图上补）。
    结果写到 <src>_fixed/<朝向>/，记录哪几帧是重出的。"""
    import px_knight_skel as KS
    import shutil
    cid = char_id(key)
    src = ROOT / src_rel / direction
    fs = sorted(src.glob('*.png'))
    if drop_first:
        fs = fs[1:]
    frames = [Image.open(p).convert('RGBA') for p in fs]
    n = len(frames)
    oks = [qc_folder_one(f) for f in frames]
    out_dir = ROOT / (src_rel + '_fixed') / direction
    out_dir.mkdir(parents=True, exist_ok=True)
    log = []
    sd = seed0
    for i in range(n):
        if oks[i]:
            continue
        prev = frames[(i - 1) % n] if (loop or i > 0) else None
        nxt = frames[(i + 1) % n] if (loop or i < n - 1) else None
        best = None
        for t in range(tries):
            cached = sorted((ROOT / (src_rel + '_fixcand')).glob(f'{i:02d}_{sd}_*.png'))
            if cached:                                           # 之前已经出过（中途被打断）：直接用，不再花次数
                cands = [fit_canvas(Image.open(pth).convert('RGBA'), frames[i].size) for pth in cached]
                cands = [cd for cd in cands if cd is not None]
                sd += 1
                good = [cd for cd in cands if qc_folder_one(cd)]
                if good:
                    best = max(good, key=lambda cd: _sim(cd, frames[i]))
                    break
                continue
            params = dict(ACT[act])
            params.update(mode='v3', frame_count=4, directions=[direction], animation_name=f'fix {act} {i} {sd}', target_palette=PAL.target_palette('enemy'),
                          seed=sd, keep_first_frame=False, custom_start_frame=KS.b64(prev or frames[i]))
            if nxt is not None:
                params['end_frame'] = KS.b64(nxt)
            r = P.animate(cid, note=f'重做质检（补帧重出）：{key} {act} 第 {i} 帧 种子 {sd}', **params)
            sd += 1
            done = P.wait_jobs(r.get('background_job_ids') or [])
            c = P.get_character(cid)
            a = next((x for x in (c.get('animations') or []) if x.get('animation_group_id') == r.get('animation_group_id')), None)
            cands = []
            if a:
                for d in a.get('directions') or []:
                    if d['direction'] == direction:
                        for k, url in enumerate(d.get('frames') or []):
                            pth = ROOT / (src_rel + '_fixcand') / f'{i:02d}_{sd - 1}_{k}.png'
                            P._download(url, pth)
                            cd = fit_canvas(Image.open(pth).convert('RGBA'), frames[i].size)
                            if cd is not None:
                                cands.append(cd)
            good = [cd for cd in cands if qc_folder_one(cd)]
            if good:
                best = max(good, key=lambda cd: _sim(cd, frames[i]))
                break
        if best is not None:
            frames[i] = best
            oks[i] = True
            log.append({'frame': i, 'ok': True, 'tries': t + 1})
        else:
            log.append({'frame': i, 'ok': False, 'tries': tries})
        print(f'  第 {i} 帧：' + ('重出过关' if best is not None else '没出来过关的'), flush=True)
    for k, f in enumerate(frames):
        f.save(out_dir / f'{k:02d}.png')
    (ROOT / (src_rel + '_fixed') / 'fix_log.json').write_text(json.dumps({'src': src_rel, 'drop_first': drop_first, 'log': log}, ensure_ascii=False, indent=1), encoding='utf-8')
    res = qc_folder(out_dir)
    print('  结果：', sum(r['ok'] for r in res), '/', len(res), '帧过关')
    return res


def fit_canvas(c, size):
    """补帧出来的画布有时比原来宽几格（PixelLab 居中放）：居中裁 / 垫回原尺寸（对齐，不动像素）。切到角色就返回 None。"""
    import numpy as np
    W, H = size
    if c.size == size:
        return c
    out = Image.new('RGBA', size, (0, 0, 0, 0))
    ox, oy = (W - c.width) // 2, (H - c.height) // 2
    out.paste(c, (ox, oy))
    if (np.asarray(out)[..., 3] > 0).sum() != (np.asarray(c)[..., 3] > 0).sum():
        return None
    return out


def qc_folder_one(img):
    r, _ = Q.check(img)
    return r['small_holes'] == 0 and r['strays'] == 0 and r['parts'] == 0


OLD = PROD / 'redo_old'
REVIEW = ROOT / 'review' / '美术样张' / '敌人重做'
GLOW = (124, 255, 79)


def export(eid, folder_rel, drop_first=False, direction='east'):
    """新帧 → 锁色板（enemy）→ 按现有的帧大小、脚底线放回去（编号、帧数、fps、锚点、ground 都不动）；重算发光层；成品再过一遍质检。
    只做锁色板和对齐，不改像素形状。"""
    import numpy as np
    import shutil
    m = json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))
    E = {e['id']: e for e in m['assets']}
    e = E[eid]
    cell, nfr = e['frameWidth'], e['frames']
    base = round(e['origin'][1] * e['frameHeight'])
    fs = sorted((ROOT / folder_rel / direction).glob('*.png'))
    if drop_first:
        fs = fs[1:]
    frames = [PAL.snap(Image.open(p).convert('RGBA'), 'enemy') for p in fs]
    if len(frames) != nfr:
        raise SystemExit(f'{eid}：帧数 {len(frames)} ≠ 现有 {nfr}')
    boxes = [f.getbbox() for f in frames]
    feet = max(b[3] for b in boxes)
    sheet = Image.new('RGBA', (cell * nfr, e['frameHeight']), (0, 0, 0, 0))
    clipped = 0
    for i, f in enumerate(frames):
        dx = (cell - f.width) // 2
        dy = base - feet
        cellim = Image.new('RGBA', (cell, e['frameHeight']), (0, 0, 0, 0))
        cellim.paste(f, (dx, dy), f)
        clipped += int((np.asarray(f)[..., 3] > 0).sum() - (np.asarray(cellim)[..., 3] > 0).sum())
        sheet.paste(cellim, (i * cell, 0))
    out = ROOT / 'public' / 'assets' / e['path']
    OLD.mkdir(parents=True, exist_ok=True)
    if not (OLD / out.name).exists():
        shutil.copy(out, OLD / out.name)
    sheet.save(out, optimize=True)
    # 发光层（同帧同尺寸）
    ge = E.get(eid + '_glow')
    if ge:
        a = np.asarray(sheet)
        gm = (a[..., :3] == np.array(GLOW)).all(-1) & (a[..., 3] > 0)
        g = np.zeros_like(a)
        g[gm] = list(GLOW) + [255]
        gp = ROOT / 'public' / 'assets' / ge['path']
        if not (OLD / gp.name).exists():
            shutil.copy(gp, OLD / gp.name)
        Image.fromarray(g, 'RGBA').save(gp, optimize=True)
    res = []
    for i in range(nfr):
        r, _ = Q.check(sheet.crop((i * cell, 0, (i + 1) * cell, e['frameHeight'])))
        res.append((r['small_holes'], r['strays'], r['parts']))
    bad = [i for i, r in enumerate(res) if any(r)]
    print(f'  {eid}：导出 {nfr} 帧，质检不过的帧 {bad or "无"}' + (f'，出格裁掉 {clipped} 格' if clipped else ''))
    return bad, clipped


def before_after(eids, name):
    """前后对比：每个编号两行（上 = 旧、下 = 新），质检标记叠在上面，4 倍。"""
    m = json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))
    E = {e['id']: e for e in m['assets']}
    rows = []
    for eid in eids:
        e = E[eid]
        cw, ch, n = e['frameWidth'], e['frameHeight'], e['frames']
        for tag, path in (('旧', OLD / Path(e['path']).name), ('新', ROOT / 'public' / 'assets' / e['path'])):
            sh = Image.open(path).convert('RGBA')
            tiles = []
            for i in range(n):
                f = sh.crop((i * cw, 0, (i + 1) * cw, ch))
                r, mk = Q.check(f)
                tiles.append(Q.overlay(f, mk, zoom=3))
            W = sum(t.width for t in tiles)
            row = Image.new('RGBA', (W + 60, tiles[0].height), (40, 36, 34, 255))
            from PIL import ImageDraw
            ImageDraw.Draw(row).text((6, 6), f'{tag}', fill=(255, 255, 255), font=Q.font(18))
            x = 60
            for t in tiles:
                row.alpha_composite(t, (x, 0))
                x += t.width
            rows.append((eid, row))
    W = max(r.width for _, r in rows)
    H = sum(r.height + 28 for _, r in rows)
    out = Image.new('RGBA', (W, H), (24, 22, 20, 255))
    from PIL import ImageDraw
    d = ImageDraw.Draw(out)
    y = 0
    for i, (eid, r) in enumerate(rows):
        if i % 2 == 0:
            d.text((6, y + 4), eid, fill=(255, 220, 160), font=Q.font(18))
            y += 28
        out.alpha_composite(r, (0, y))
        y += r.height
    REVIEW.mkdir(parents=True, exist_ok=True)
    out.convert('RGB').save(REVIEW / f'{name}_前后对比.png')


def report():
    t = load_trials()
    from collections import defaultdict
    agg = defaultdict(lambda: [0, 0, 0, 0])
    for x in t:
        a = agg[(x['key'], x['act'])]
        a[0] += x['frames']
        a[1] += x['ok']
        a[2] += 1
        a[3] += x['all_ok']
    for (k, act), (n, ok, runs, allok) in sorted(agg.items()):
        print(f'{k:<18}{act:<12} 单帧过关 {ok}/{n}（{100 * ok / max(1, n):.0f}%）  整段全过 {allok}/{runs}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'trial':
        before = P.generations_left()
        trial(a[1], a[2], a[3:])
        print('花了', round(before - P.generations_left(), 2), '次')
    elif a[0] == 'fix':                                   # fix <角色> <段的文件夹（相对仓库根，不含朝向）> <方式名> [loop|once] [drop_first]
        before = P.generations_left()
        fix(a[1], a[2], a[3], loop=('once' not in a), drop_first=('drop_first' in a))
        print('花了', round(before - P.generations_left(), 2), '次')
    elif a[0] == 'export':                                # export <编号> <文件夹（相对仓库根，不含朝向）> [drop_first]
        export(a[1], a[2], drop_first=('drop_first' in a))
    elif a[0] == 'compare':                               # compare <名字> <编号...>
        before_after(a[2:], a[1])
    elif a[0] == 'report':
        report()
    else:
        raise SystemExit(__doc__)
