"""敌人死亡动画按新质检规矩重做（2026-11-26，接 px_enemy_redo.py 的走路重做）。

规矩同 px_enemy_redo.py：小洞 = 散点 = 断块 = 0；不过关的帧重新生成（逐帧补：原姿势重画 / 前后两帧插值），挑的时候还要和旧帧剪影对得上
（IoU ≥ 0.85、高宽变化 ≤ 8%）；不做改像素形状的后处理。所以原来导出时的两道后处理这次都关掉：
  - FLAT：后几帧按行压扁到第 1 种尸体的高度（改形状，禁）
  - _clean_green：删身体外面的绿色特效、删零碎小块（去散点，禁）
保留的只有锁色板、整段平移对齐（SHIFT）、发光件随帧熄灭（换颜色）。
故意飞出去的东西（武器、铁片、炮管碎块、甲片、烟）算设计：这几段的「断块」不拦，散点和小洞照样拦，逐帧列在报告里。

    python tools/art/px_enemy_redo_death.py audit                      # 每段原始帧（导出要用的那几帧）过质检，列坏帧数
    python tools/art/px_enemy_redo_death.py redo <编号> [n...]          # 补帧、导出（帧数 / fps / hold / 锚点不变）、质检 + 剪影对照
"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import px_enemy_death as D  # noqa: E402
import px_enemy_redo as R  # noqa: E402
import sprite_qc as Q  # noqa: E402
import pixellab as P  # noqa: E402

ROOT = R.ROOT
MAN = ROOT / 'public' / 'assets' / 'manifest.art.json'

# 设计上就有东西和身体分开的死法：(基础编号, n)。这些段的「断块」不算错，散点、小洞照样不许
DEBRIS = {
    ('enemy_goblin_wild_armed', 1): '武器飞出去落在旁边',
    ('enemy_goblin_wild_armed', 2): '武器飞到前面',
    ('enemy_rivet_goblin', 1): '铁片崩掉落在旁边',
    ('enemy_rivet_goblin', 2): '背上铁片崩到脚后',
    ('enemy_mortar_beetle', 1): '炮管歪倒、冒一缕烟',
    ('enemy_mortar_beetle', 2): '炮管断下来落在旁边',
    ('enemy_mortar_beetle', 4): '炮管炸成几截、冒烟',
    ('enemy_cog_rat', 5): '背上的机关飞出去落在身后',
    ('enemy_iron_boar', 5): '甲片一片片掉在周围',
}

DESC_FIX = 'dies and falls down, a death animation, then lies still on the ground'


def entry(eid):
    m = json.loads(MAN.read_text(encoding='utf-8'))
    return next((a for a in m['assets'] if a['id'] == eid), None)


def death_id(eid, n):
    return f'{eid}_death' if n == 1 else f'{eid}_death{n}'


def kind_of(eid, n):
    """('skel' | 'interp' | 'text', 动作名)"""
    if n == 1:
        if eid in D.HUMAN:
            return 'skel', None
        u = D.USE.get(eid, 'death')
        return ('interp' if u == 'deathi' else 'text'), u
    v = D.vcfg(eid, n)
    return v['m'], (f'deathi{n}' if v['m'] == 'interp' else f'death{n}')


def src(eid, n):
    """原始帧的文件夹（相对仓库根）、朝向子文件夹（骨架没有）、导出时不用的帧（不查）、角色文件夹。"""
    cfg = D.ENEMIES[eid]
    sd = D.store_dir(cfg)
    m, act = kind_of(eid, n)
    cdir = str(sd.relative_to(ROOT)).replace('\\', '/')
    if m == 'skel':
        d = D.skel_dir(eid, n)
        k = len([p for p in d.glob('*.png') if p.stem.isdigit()])
        return str(d.relative_to(ROOT)).replace('\\', '/'), '', {k - 1}, cdir        # 最后一帧导出时换成倒数第二帧
    fol = D.anim_folder(cfg, act)
    rel = f'{cdir}/anim/{fol}'
    return rel, cfg['dir'], ({0} if m == 'text' else set()), cdir                  # v3 文字：第 0 帧是起始姿势


def debris_ok(img):
    r, _ = Q.check(img)
    return r['small_holes'] == 0 and r['strays'] == 0


def ok_fn_of(eid, n):
    return debris_ok if (D.base_id(eid), n) in DEBRIS else R.qc_folder_one


def raw_frames(eid, n):
    rel, d, skip, _ = src(eid, n)
    folder = ROOT / rel / d if d else ROOT / rel
    fs = sorted(p for p in folder.glob('*.png') if p.stem.isdigit())
    return fs, skip


def audit():
    tot_bad = tot = 0
    rows = []
    for eid in D.ENEMIES:
        for n in range(1, 6):
            if not entry(death_id(eid, n)):
                continue
            fs, skip = raw_frames(eid, n)
            okf = ok_fn_of(eid, n)
            bad = [i for i, p in enumerate(fs) if i not in skip and not okf(Image.open(p).convert('RGBA'))]
            used = len(fs) - len(skip)
            tot += used
            tot_bad += len(bad)
            rows.append((death_id(eid, n), kind_of(eid, n)[0], used, bad))
            print(f'  {death_id(eid, n):<42}{kind_of(eid, n)[0]:<7} 坏 {len(bad)}/{used}  {bad}', flush=True)
    print(f'合计：坏帧 {tot_bad}/{tot}')
    return rows


def patch_entry(eid, **kw):
    """原地改 manifest 里一条的几个字段（不挪位置；写法同 px_export_showroom.upsert）。"""
    m = json.loads(MAN.read_text(encoding='utf-8'))
    for a in m['assets']:
        if a['id'] == eid:
            a.update(kw)
    NL = chr(10)
    text = '{' + NL + '  "version": 1,' + NL + '  "assets": [' + NL + (',' + NL).join('    ' + json.dumps(a, ensure_ascii=False) for a in m['assets']) \
        + NL + '  ]' + NL + '}' + NL
    json.loads(text)
    MAN.write_text(text, encoding='utf-8')


SKEL_WHAT = {   # 骨架摆姿势那几种没有文字描述：补帧时用这几句（plan 名 → 动作）
    'curl': 'The goblin drops to its knees, curls forward into a ball and topples onto its side, lying still.',
    'sitback': 'The goblin falls onto its bottom, then tips over backward onto its back with its knees bent up, lying still.',
    'faceplant': "The goblin's knees buckle, it kneels and pitches forward face-first onto the ground, rear end up, lying still.",
}


def what_of(eid, n):
    if n == 1:
        return D.ENEMIES[eid]['what'] + ' ' + D.PACE
    v = D.vcfg(eid, n)
    if 'what' not in v:
        return SKEL_WHAT.get(v.get('plan'), DESC_FIX) + ' ' + D.VPACE
    return D.vwhat(eid, n)


def _pipe(eid, n, use_fixed, outdir):
    """跑一遍原来的死亡导出流程（放法、对齐、发光件熄灭都一样；FLAT 压扁、去绿关掉），写到 outdir，返回 (帧, 发光帧)。
    use_fixed：读 _fixed 里补好的帧；否则读原始帧（用来和旧图对位置）。"""
    rel, d, skip, cdir = src(eid, n)
    m, act = kind_of(eid, n)
    did = death_id(eid, n)
    e = entry(did)
    ge = entry(did + '_glow')
    fixed = ROOT / (rel + '_fixed')
    orig_anim, orig_skel, orig_h1, orig_clean, orig_vf = D.anim_folder, D.skel_dir, D.corpse_h1, D._clean_green, D.variant_frames
    tot0 = None
    if n != 1:
        # 整段左右平移（第 0 帧对齐走路图）按**原来那段**算：新补的第 0 帧中心差一两格，不能带着整段一起挪（2026-11-26 蝙蝠死法 2 踩过）
        D.variant_frames(eid, n)
        tot0 = D.SHIFT[(eid, n)]

    def anim_folder(cfg, kind):
        f = orig_anim(cfg, kind)
        if cfg is D.ENEMIES[eid] and kind == act and (D.store_dir(cfg) / 'anim' / (f + '_fixed')).exists():
            return f + '_fixed'
        return f

    def skel_dir(e_, n_=1):
        dd = orig_skel(e_, n_)
        if e_ == eid and n_ == n and m == 'skel' and fixed.exists():
            return fixed
        return dd
    def variant_frames(e_, n_):
        """同 px_enemy_death.variant_frames，但平移量固定用原来那段的 tot0；不删绿、不压扁"""
        import numpy as np
        frs, cell, base = D._variant_raw(e_, n_, D.PAD)
        out = []
        for f in frs:
            g = np.roll(f, tot0, axis=1)
            if tot0 > 0:
                g[:, :tot0] = 0
            elif tot0 < 0:
                g[:, tot0:] = 0
            out.append(np.ascontiguousarray(g[D.PAD:D.PAD + cell, D.PAD:D.PAD + cell]))
        return out, cell, base
    def placed(e_, kind, pad=0):
        """同 px_enemy_death.placed，但放进格子的偏移按**原来那段**算：死亡画布和走路不一样大时，原代码按第 0 帧脚底定上下，
        新补的第 0 帧脚底差 1 格就会带着整段上下挪（2026-11-26 蝙蝠死法 2 踩过）"""
        if not (e_ == eid and kind == act):
            return orig_placed(e_, kind, pad)
        import numpy as np
        from PIL import Image as _I
        cfg = D.ENEMIES[e_]
        ent = D.manifest_entry(e_)
        cell = ent['frameWidth']
        base = int(round(ent['origin'][1] * cell))
        walk = D.S.anim_frames(D.store_dir(cfg), orig_anim(cfg, cfg['walk']))[cfg['dir']]
        feet = max(D.S.bbox_of(f)[3] for f in walk)
        cw = walk[0].size[0]
        dx, dy = (cell - cw) // 2, base - feet
        src0 = D.S.anim_frames(D.store_dir(cfg), orig_anim(cfg, kind))[cfg['dir']]
        if src0[0].size[0] != cw:
            dx = (cell - src0[0].size[0]) // 2
            dy = base - D.S.bbox_of(src0[0])[3]
        src_ = D.S.anim_frames(D.store_dir(cfg), anim_folder(cfg, kind))[cfg['dir']]
        out = []
        for f in src_:
            g = D.PAL.snap(f, 'enemy')
            c = _I.new('RGBA', (cell + 2 * pad, cell + 2 * pad), (0, 0, 0, 0))
            c.paste(g, (dx + pad, dy + pad), g)
            out.append(np.asarray(c))
        return out, cell, base
    orig_placed, orig_art = D.placed, D.ART
    if use_fixed:
        D.anim_folder, D.skel_dir, D.placed = anim_folder, skel_dir, placed
    D.ART = outdir
    D.corpse_h1 = lambda _e: None                     # 不压扁
    D._clean_green = lambda frames: frames            # 不删绿 / 不删碎块
    if tot0 is not None:
        D.variant_frames = variant_frames
    D.FLAT.pop((eid, n), None)
    try:
        frames, glow, walk, hs, wh = D.export(eid, manifest=False, fps=e['fps'], hold=tuple(e['hold']), n=n)
    finally:
        D.anim_folder, D.skel_dir, D.corpse_h1, D._clean_green, D.variant_frames = orig_anim, orig_skel, orig_h1, orig_clean, orig_vf
        D.placed, D.ART = orig_placed, orig_art
    return frames, glow


def _shift(a, dx, dy):
    import numpy as np
    out = np.zeros_like(a)
    H, W = a.shape[:2]
    ys, yd = (slice(0, H - dy), slice(dy, H)) if dy >= 0 else (slice(-dy, H), slice(0, H + dy))
    xs, xd = (slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx))
    out[yd, xd] = a[ys, xs]
    return out


def export_fixed(eid, n):
    """以旧图为底，只把补好的那几帧整格换进去（2026-11-26：整段重新渲染会把没动的帧也带偏——甲虫死法 1 当初的位置和现在的流程差 2 格，
    蝙蝠死法 4、5 的旧尸体帧是压扁过的）。换进去的帧放在哪：原始帧走一遍流程、找出和旧图这一格逐像素对上的偏移，用同一个偏移；
    对不上的（旧帧压扁 / 删过绿）用最近一帧对上的偏移。没动的帧一个像素都不变；manifest 不改。"""
    import shutil
    import tempfile
    import numpy as np
    did = death_id(eid, n)
    e = entry(did)
    ge = entry(did + '_glow')
    R.OLD.mkdir(parents=True, exist_ok=True)
    for x in (e, ge):
        if x:
            pth = ROOT / 'public' / 'assets' / x['path']
            if pth.exists() and not (R.OLD / pth.name).exists():
                shutil.copy(pth, R.OLD / pth.name)
    tmp = Path(tempfile.mkdtemp())
    fo, go = _pipe(eid, n, False, tmp / 'o')
    fn, gn = _pipe(eid, n, True, tmp / 'n')
    cell, N = e['frameWidth'], e['frames']
    if len(fn) != N or len(fo) != N:
        raise SystemExit(f'{did}：帧数 {len(fn)} / {len(fo)} ≠ {N}')
    old = np.asarray(Image.open(R.OLD / Path(e['path']).name).convert('RGBA')).copy()
    oldg = np.asarray(Image.open(R.OLD / Path(ge['path']).name).convert('RGBA')).copy() if ge and (R.OLD / Path(ge['path']).name).exists() else None
    offs = {}
    for i in range(N):
        oc = old[:, i * cell:(i + 1) * cell]
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if np.array_equal(_shift(fo[i], dx, dy), oc):
                    offs[i] = (dx, dy)
                    break
            if i in offs:
                break
    replaced = [i for i in range(N) if not np.array_equal(fo[i], fn[i])]
    new, newg = old.copy(), (oldg.copy() if oldg is not None else None)
    used = {}
    for i in replaced:
        if i in offs:
            off = offs[i]
        elif offs:
            off = offs[min(offs, key=lambda j: abs(j - i))]
        else:
            off = (0, 0)
        used[i] = off
        new[:, i * cell:(i + 1) * cell] = _shift(fn[i], *off)
        if newg is not None:
            newg[:, i * cell:(i + 1) * cell] = _shift(gn[i], *off)
    Image.fromarray(new).save(ROOT / 'public' / 'assets' / e['path'])
    if newg is not None:
        Image.fromarray(newg).save(ROOT / 'public' / 'assets' / ge['path'])
    frames = [new[:, i * cell:(i + 1) * cell] for i in range(N)]
    print(f'  {did}：换了 {replaced or "无"}' + (f'（偏移 {used}；旧图里对得上位置的帧 {sorted(offs)}）' if replaced else ''), flush=True)
    if len(frames) != e['frames']:
        raise SystemExit(f'{did}：帧数 {len(frames)} ≠ {e["frames"]}')
    okf = ok_fn_of(eid, n)
    res = []
    for i, f in enumerate(frames):
        r, _ = Q.check(Image.fromarray(f))
        res.append((i, r['small_holes'], r['strays'], r['parts']))
    bad = [i for i, h, st, pa in res if not okf(Image.fromarray(frames[i]))]
    debris = [i for i, h, st, pa in res if pa and i not in bad]
    drift = [(i, round(iou, 2), round(dh, 2), round(dw, 2)) for i, iou, dh, dw, dr in R.ref_rows(did) if dr]
    print(f'  {did}：导出 {len(frames)} 帧，质检不过 {bad or "无"}' + (f'，故意的碎片（断块）帧 {debris}' if debris else '')
          + f'，剪影变了 {drift or "无"}' + (f'，出格 {D.CLIP[(eid, n)]} 格' if (eid, n) in D.CLIP else ''), flush=True)
    return {'id': did, 'bad': bad, 'debris': debris, 'drift': drift}


def redo(eid, ns, tries=3):
    out = []
    for n in ns:
        if not entry(death_id(eid, n)):
            continue
        rel, d, skip, cdir = src(eid, n)
        print(death_id(eid, n), '←', rel, flush=True)
        seed0 = 12000 + (sum(map(ord, eid)) % 200) * 50 + n * 7
        R.fix(death_id(eid, n), rel, what_of(eid, n), loop=False, direction=d, cdir=cdir, skip=skip, ok_fn=ok_fn_of(eid, n),
              seed0=seed0, tries=tries)
        out.append(export_fixed(eid, n))
        import px_redo_gate as G                                # 复查过关才留在 public，不过就退回旧图、新图进 redo_stage
        ok, info = G.gate(death_id(eid, n))
        out[-1]['published'] = ok
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'audit':
        audit()
    elif a[0] == 'reexport':                               # reexport <编号> [n...]：只用已经补好的 _fixed 重新导出 + 过发布关卡（不花次数）
        import px_redo_gate as G
        for n in ([int(x) for x in a[2:]] or [1, 2, 3, 4, 5]):
            rel_, d_, _, _ = src(a[1], n)
            fx = ROOT / (rel_ + '_fixed') / d_ if d_ else ROOT / (rel_ + '_fixed')
            if entry(death_id(a[1], n)) and fx.exists() and any(p.stem.isdigit() for p in fx.glob('*.png')):   # 补到一半被停的：空文件夹，跳过
                export_fixed(a[1], n)
                G.gate(death_id(a[1], n))
    elif a[0] == 'redo':                                   # redo <编号> [n...]
        before = P.generations_left()
        ns = [int(x) for x in a[2:]] or [1, 2, 3, 4, 5]
        res = redo(a[1], ns)
        log = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'redo_death.json'
        allr = json.loads(log.read_text(encoding='utf-8')) if log.exists() else {}
        for r in res:
            allr[r['id']] = r
        log.write_text(json.dumps(allr, ensure_ascii=False, indent=1), encoding='utf-8')
        print('花了', round(before - P.generations_left(), 2), '次（同时跑的别的进程也算在里面）')
    else:
        raise SystemExit(__doc__)
