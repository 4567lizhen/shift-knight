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


def ref_metrics(cand, old):
    """和 sprite_qc --ref 一样的量法：不透明（alpha ≥ 128）剪影的 IoU，高、宽的变化比例。"""
    import numpy as np
    a = np.asarray(cand.convert('RGBA'))[..., 3] >= Q.ALPHA
    b = np.asarray(old.convert('RGBA'))[..., 3] >= Q.ALPHA
    iou = (a & b).sum() / max(1, (a | b).sum())

    def hw(m):
        ys, xs = np.where(m)
        return (ys.max() - ys.min() + 1, xs.max() - xs.min() + 1) if len(ys) else (0, 0)
    (hn, wn), (ho, wo) = hw(a), hw(b)
    return float(iou), abs(hn - ho) / max(1, ho), abs(wn - wo) / max(1, wo)


def ref_ok(cand, old):
    """姿势（剪影）和样子（颜色，2026-11-26 精英野猪尾巴变白骨以后主线加的）都要和旧帧对得上，门槛同 sprite_qc --ref。"""
    iou, dh, dw = ref_metrics(cand, old)
    if not (iou >= Q.REF_IOU and dh <= Q.REF_SIZE and dw <= Q.REF_SIZE):
        return False
    return Q.color_drift(old.convert('RGBA'), cand.convert('RGBA')) <= Q.REF_COLOR


def _shifted(img, dx, dy):
    """整帧挪 (dx, dy)；会切到内容就返回 None。"""
    out = Image.new('RGBA', img.size, (0, 0, 0, 0))
    out.paste(img, (dx, dy))
    if out.getchannel('A').histogram()[0] != img.getchannel('A').histogram()[0]:
        return None
    return out


def align_to(cand, old, r=2):
    """重出的帧整帧挪 ≤ r 格，对上旧帧的位置（只是对齐，不改像素形状）。"""
    best = (ref_metrics(cand, old)[0], 0, 0, cand)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx == 0 and dy == 0:
                continue
            s = _shifted(cand, dx, dy)
            if s is None:
                continue
            iou = ref_metrics(s, old)[0]
            if iou > best[0] + 1e-9:
                best = (iou, dx, dy, s)
    return best[3], (best[1], best[2])


HOLD_DESC = ('stays exactly in this pose without moving: identical pose, identical size and identical position, '
             'crisp clean pixel art with a closed dark outline and no gaps')

def animate_retry(cid, note='', **params):
    """同时最多 8 个任务：满了网站回 429（没接单、不扣次数），等一会儿再交。"""
    for k in range(60):
        try:
            return P.animate(cid, note=note, **params)
        except P.ApiError as e:
            if '429' not in str(e) and getattr(e, 'code', None) != 429:
                raise
            time.sleep(20)
    raise SystemExit('429 等了 20 分钟还是满的')


STRAT_ORDER = ['hold', 'interp', 'bridge', 'fwd', 'bridge', 'back', 'bridge', 'interp', 'bridge']

# 小洞都出在两个部件快挨上的地方（角色的基础造型图本身就带）：出图时点名那个位置，让它画实
SOLID = ' Solid closed silhouette: every part joins the body fully, no tiny see-through gaps or pinholes anywhere inside the outline.'
HINT = {
    'iron_boar': ' The curved steel tusk is pressed solidly against the snout and cheek with no gap between them; the legs and armor plates touch with no gaps.',
    'goblin_wild_armed': ' The weapon carried on its back lies flat and pressed solidly against its back and arm with no gaps between weapon and body.',
    'steel_bat': ' The ears, head and wing roots are joined solidly to the body with no gaps between them.',
    'cog_rat': ' The legs, tail and the mechanical parts are joined solidly to the body with no gaps.',
    'mortar_beetle': ' The legs and the mortar barrel are joined solidly to the shell with no gaps.',
    'rivet_goblin': ' The riveted iron plates are fixed solidly to the body with no gaps.',
    'goblin_wild': ' Arms and legs join the body solidly with no gaps.',
}


def hint_of(key):
    for k, v in HINT.items():
        if k in key:
            return v + SOLID
    return SOLID


def fix(key, src_rel, act, loop=True, drop_first=False, tries=6, direction='east', seed0=9500, cdir=None, skip=(), ok_fn=None,
        order=None, only=None):
    """一段里不过关的帧，用前后两帧当起止帧让 v3 插 4 帧，挑一张换上（重新生成，不在原图上补）。
    挑的条件（2026-11-26 Jacky 退回野猪以后加了第二条）：① 过质检；② 和原来那帧比剪影 IoU ≥ 0.85、高宽变化 ≤ 8%（同 sprite_qc --ref），
    整帧挪 ≤ 2 格对齐旧帧的位置算对齐；都满足的里面挑最像的。过质检的旧帧原样保留。
    skip：不查、原样保留的帧（v3 第 0 帧起始姿势、骨架最后一帧这类导出时扔掉的）。ok_fn：换一种「过关」判断（故意飞出去的碎片）。
    direction 为空：帧直接放在文件夹里（骨架那种）。结果写到 <src>_fixed/<朝向>/ + fix_log.json。"""
    import px_knight_skel as KS
    ok_fn = ok_fn or qc_folder_one
    cid = json.loads((ROOT / cdir / 'character.json').read_text(encoding='utf-8'))['id'] if cdir else char_id(key)
    src = ROOT / src_rel / direction if direction else ROOT / src_rel
    fs = sorted(p for p in src.glob('*.png') if p.stem.isdigit())
    if drop_first:
        fs = fs[1:]
    orig = [Image.open(p).convert('RGBA') for p in fs]
    frames = list(orig)
    n = len(frames)
    oks = [i in skip or ok_fn(f) for i, f in enumerate(frames)]
    out_dir = ROOT / (src_rel + '_fixed') / direction if direction else ROOT / (src_rel + '_fixed')
    out_dir.mkdir(parents=True, exist_ok=True)
    candd = ROOT / (src_rel + '_fixcand')
    gen_dir = direction or 'east'
    log = []
    for i in range(n):
        if oks[i] or (only is not None and i not in only):
            continue
        prev = frames[(i - 1) % n] if (loop or i > 0) else None
        nxt = frames[(i + 1) % n] if (loop or i < n - 1) else None
        best, used = None, 0

        def judge(paths):
            picks = []
            for pth in paths:
                cd = fit_canvas(Image.open(pth).convert('RGBA'), orig[i].size)
                if cd is None or not ok_fn(cd):
                    continue
                cd2, sh = align_to(cd, orig[i])
                if ok_fn(cd2) and ref_ok(cd2, orig[i]):
                    picks.append((cd2, sh, pth.name))
            return max(picks, key=lambda p: _sim(p[0], orig[i])) if picks else None

        old_c = sorted(candd.glob(f'{i:02d}_*.png'))              # 以前出过的（不花次数）先挑一遍
        best = judge(old_c) if old_c else None
        # 新出（每种花 1 次左右、出 4 帧）：hold = 起止帧都是这帧本身，原姿势重画；fwd = 从这帧走到下一帧；back = 从上一帧走到这帧；
        # interp = 前后两帧插值。hold 最贴旧剪影但常把小洞原样画回来；interp 最自由但姿势容易变；fwd / back 在中间
        hows = [h for h in (order or STRAT_ORDER) if not (h == 'fwd' and nxt is None) and not (h == 'back' and prev is None)]

        def free_best():
            """已经出过的候选里，过质检（剪影还不够像）的、和旧帧最像的一张：桥接的终点"""
            fr = []
            for pth in sorted(candd.glob(f'{i:02d}_*.png')):
                cd = fit_canvas(Image.open(pth).convert('RGBA'), orig[i].size)
                if cd is not None and ok_fn(cd):
                    cd2, _ = align_to(cd, orig[i])
                    fr.append((ref_metrics(cd2, orig[i])[0], cd2))
            return max(fr, key=lambda x: x[0])[1] if fr else None
        spent, t = 0, 0
        while best is None and spent < tries and t < len(hows) * 2:
            how = hows[t % len(hows)]
            sd_t = seed0 + 1000 + i * 20 + t
            t += 1
            tag = f'{i:02d}_{ {"hold": "h", "interp": "n", "fwd": "f", "back": "b", "bridge": "g"}[how]}s{sd_t}'   # s = 带「画实」提示
            cached = sorted(candd.glob(f'{tag}_*.png'))
            if not cached:
                # bridge = 起始帧是旧帧、结束帧是一张已经没洞但姿势略偏的候选：中间那几帧常常既没洞、又贴着旧剪影
                end_free = free_best() if how == 'bridge' else None
                if how == 'bridge' and end_free is None:
                    continue                                     # 还没有没洞的候选，跳过（不花次数）
                if how in ('hold', 'bridge'):
                    params = dict(action_description=HOLD_DESC + hint_of(key), custom_start_frame=KS.b64(orig[i]),
                                  end_frame=KS.b64(orig[i] if how == 'hold' else end_free))
                else:
                    params = dict(ACT[act]) if act in ACT else dict(action_description=act)
                    params['action_description'] = params['action_description'] + hint_of(key)
                    st, en = {'fwd': (orig[i], nxt), 'back': (prev, orig[i]), 'interp': (prev or frames[i], nxt)}[how]
                    params['custom_start_frame'] = KS.b64(st)
                    if en is not None:
                        params['end_frame'] = KS.b64(en)
                params.update(mode='v3', frame_count=4, directions=[gen_dir], animation_name=f'fix {how} {i} {sd_t}',
                              target_palette=PAL.target_palette('enemy'), seed=sd_t, keep_first_frame=False)
                r = animate_retry(cid, note=f'重做质检（补帧重出 {how}）：{key} 第 {i} 帧 种子 {sd_t}', **params)
                spent += 1
                P.wait_jobs(r.get('background_job_ids') or [])
                c = P.get_character(cid)
                a = next((x for x in (c.get('animations') or []) if x.get('animation_group_id') == r.get('animation_group_id')), None)
                for d in (a or {}).get('directions') or []:
                    if d['direction'] == gen_dir:
                        for k, url in enumerate(d.get('frames') or []):
                            P._download(url, candd / f'{tag}_{k}.png')
                cached = sorted(candd.glob(f'{tag}_*.png'))
            best = judge(cached)
            if best is not None:
                used = spent
        if best is not None:
            frames[i] = best[0]
            oks[i] = True
            iou, dh, dw = ref_metrics(best[0], orig[i])
            log.append({'frame': i, 'ok': True, 'tries': used, 'cand': best[2], 'shift': best[1], 'iou': round(iou, 3),
                        'dh': round(dh, 3), 'dw': round(dw, 3)})
            print(f'  第 {i} 帧：重出过关（IoU {iou:.2f}，挪 {best[1]}）', flush=True)
        else:
            log.append({'frame': i, 'ok': False, 'tries': tries})
            print(f'  第 {i} 帧：没出来过关的（质检 + 剪影）', flush=True)
    for k, f in enumerate(frames):
        f.save(out_dir / f'{k:02d}.png')
    (ROOT / (src_rel + '_fixed') / 'fix_log.json').write_text(json.dumps({'src': src_rel, 'drop_first': drop_first, 'skip': list(skip),
                                                                        'log': log}, ensure_ascii=False, indent=1), encoding='utf-8')
    bad = [i for i in range(n) if not oks[i]]
    print('  结果：', n - len(bad), '/', n, '帧过关', flush=True)
    return bad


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


def export(eid, folder_rel, drop_first=False, direction='east', feet_src=None, dry=False):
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
    feet_fs = fs                                               # 脚底线按原来那段算（补帧的新帧不能把整段顶上去 / 压下来）
    if feet_src:
        feet_fs = sorted((ROOT / feet_src / direction).glob('*.png'))[1 if drop_first else 0:]
    feet = max(Image.open(p).convert('RGBA').getbbox()[3] for p in feet_fs)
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
    if dry:
        return sheet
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
    drift = [i for i, *_ in ref_rows(eid) if _[-1]]
    print(f'  {eid}：导出 {nfr} 帧，质检不过的帧 {bad or "无"}，剪影变了的帧 {drift or "无"}' + (f'，出格裁掉 {clipped} 格' if clipped else ''))
    return bad, clipped


def ref_rows(eid, new_path=None):
    """成品和 redo_old 里的旧图逐帧比剪影（同 sprite_qc --ref）：[(帧, IoU, 高变化, 宽变化, 变了没)]。"""
    m = json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))
    e = next(a for a in m['assets'] if a['id'] == eid)
    cw, ch, n = e['frameWidth'], e['frameHeight'], e['frames']
    old_p = OLD / Path(e['path']).name
    if not old_p.exists():
        return []
    o = Image.open(old_p).convert('RGBA')
    nw = Image.open(new_path or ROOT / 'public' / 'assets' / e['path']).convert('RGBA')
    rows = []
    for i in range(n):
        box = (i * cw, 0, (i + 1) * cw, ch)
        iou, dh, dw = ref_metrics(nw.crop(box), o.crop(box))
        cd = Q.color_drift(o.crop(box), nw.crop(box))
        rows.append((i, iou, dh, dw, iou < Q.REF_IOU or dh > Q.REF_SIZE or dw > Q.REF_SIZE or cd > Q.REF_COLOR))
    return rows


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


W_DESC = 'walking forward at a steady pace, a smooth seamless walk cycle'
FAMILY = {   # 编号: (角色文件夹, 原始动画文件夹（不含朝向）, 朝向, 动作描述, 循环)
    'enemy_steel_bat': ('raw/art/pixellab/production/bat', 'raw/art/pixellab/production/bat/anim/fly_south-east__f08bb1ab', 'south-east',
                        'flying in place, flapping its steel wings up and down, a smooth seamless flight cycle', True),
    'enemy_cog_rat': ('raw/art/pixellab/showroom/rat', None, 'east', W_DESC, True),
    'enemy_goblin_wild_armed': ('raw/art/pixellab/production/goblin_wild_armed', 'raw/art/pixellab/production/goblin_wild_armed/anim/walk_east__dc0c530e', 'east', W_DESC, True),
    'enemy_mortar_beetle': ('raw/art/pixellab/production/beetle', 'raw/art/pixellab/production/beetle/anim/walk_east__d8cf6fc9', 'east', W_DESC, True),
    'enemy_rivet_goblin': ('raw/art/pixellab/production/goblin_mod', 'raw/art/pixellab/production/goblin_mod/anim/walk_east__7281dada', 'east', W_DESC, True),
    'enemy_goblin_wild': ('raw/art/pixellab/production/goblin_wild', 'raw/art/pixellab/production/goblin_wild/anim/walk_east__29508180', 'east', W_DESC, True),
    'enemy_mortar_beetle_fire': ('raw/art/pixellab/production/beetle', 'raw/art/pixellab/production/beetle/anim/fire_east__f551e987', 'east',
                                 'standing still, the mortar on its back fires once: the barrel kicks down from the recoil, then it settles back', False),
}


FAMILY['enemy_iron_boar'] = ('raw/art/pixellab/production/boar', 'raw/art/pixellab/production/boar/anim/walk_east__a74ec569', 'east', W_DESC, True)
FAMILY['enemy_iron_boar_charge'] = ('raw/art/pixellab/production/boar', 'raw/art/pixellab/production/boar/anim/sprint_east__5e691518', 'east',
                                    ACT['v3_sprint_from']['action_description'], True)   # 2026-11-26 整段重出被 Jacky 退回（像站起来跑）→ 也改逐帧补

DESC_BY_KIND = {'walk': W_DESC, 'fly': FAMILY['enemy_steel_bat'][3], 'sprint': ACT['v3_sprint_from']['action_description'],
                'fire': FAMILY['enemy_mortar_beetle_fire'][3]}


def _add_elites():
    import px_elite as EL
    import px_export_production as XP
    for key, (_, _, _, _, acts) in EL.ELITES.items():
        ek = f'{key}_elite'
        for eid, kind, direction, fps, loop in acts:
            try:
                fol = XP.anim_folder(ek, kind, direction)
            except SystemExit:
                continue
            FAMILY[eid] = (f'raw/art/pixellab/production/{ek}', f'raw/art/pixellab/production/{ek}/anim/{fol}', direction, DESC_BY_KIND[kind], loop)


_add_elites()


def src_of(eid):
    cdir, src, direction, desc, loop = FAMILY[eid]
    if src is None:                                              # 样板间那只鼠：取最后一个这个朝向的动作
        info = json.loads((ROOT / cdir / 'character.json').read_text(encoding='utf-8'))
        a = [x for x in info['animations'] if direction in x['directions']][-1]
        src = f"{cdir}/{a['folder']}"
    return cdir, src, direction, desc, loop


def redo(eid):
    cdir, src, direction, desc, loop = src_of(eid)
    print(eid, '←', src, flush=True)
    fix(eid, src, desc, loop=loop, direction=direction, cdir=cdir, seed0=9600 + (sum(map(ord, eid)) % 300) * 10)
    bad, clipped = export(eid, src + '_fixed', direction=direction, feet_src=src)
    import px_redo_gate as G                                    # 复查过关才留在 public，不过就退回旧图、新图进 redo_stage
    G.gate(eid)
    return bad, clipped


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
    elif a[0] == 'redo':                                  # redo <编号...>：按清单补帧、导出、质检
        before = P.generations_left()
        for eid in a[1:]:
            redo(eid)
        print('花了', round(before - P.generations_left(), 2), '次')
    elif a[0] == 'report':
        report()
    else:
        raise SystemExit(__doc__)
