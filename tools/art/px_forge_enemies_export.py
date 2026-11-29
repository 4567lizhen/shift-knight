"""锻造室机械敌人导出：raw 里 PixelLab 的动作帧 → public/assets/art/enemies/px/，登记 manifest（编号 enemy_<种类>[_elite][_<动作>]）。

    python tools/art/px_forge_enemies_export.py walk [怪 ...]          普通怪：走路 + 动作 + 死法（同一个怪的几段放进同一帧大小、同一锚点）
    python tools/art/px_forge_enemies_export.py elite [怪 ...]         精英（1.5 倍原生，角色文件夹 <怪>_elite）
    python tools/art/px_forge_enemies_export.py glow                   发光层：毒绿灯（和炉渣炮开炮的铁水）抠成 <编号>_glow，叠在本体上、不受压暗

和第一关一样：怪只出一个朝向（朝右或朝右下），往左时代码水平翻转；锁敌人色板（含毒绿）。只读本地文件，不联网。
死法：按 DEATH_KINDS 的先后挑「整段过质检」的，最多 5 种，依次放进 _death、_death2 … _death5（游戏有哪张用哪张）；
没填满的空位把以前的旧图和 manifest 记录拿掉。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab_sheet as S  # noqa: E402
import px_export_showroom as X  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge_enemies'
ART = X.ART
SCALE = X.SCALE
CHOSEN = SRC / 'chosen.json'

# 怪: (编号前缀, 朝向, 走路 fps, [(动作后缀, 候选动作（先找前面的）, fps, 循环)], 名字)
ENEMY = {
    'roller': ('enemy_cog_roller', 'south-east', 14, [], '滚轮仔'),
    # 焊工按机位草图重画（RIG）：喷火 7 帧放 8 fps，火柱在 0.375–0.75 秒，正好盖住游戏里 aim 0.5 秒之后那 0.25 秒的喷火
    'welder': ('enemy_welder', 'east', 12, [('torch', ('torch',), 8, False)], '焊工'),
    'drone': ('enemy_hook_drone', 'south-east', 14, [], '钩爪无人机'),
    # charge2 / fire2：2026-11-28 收尾重出的版本（冲锋要和走路看得出差别、开炮要像铁水），没有就用第一版
    'ramcart': ('enemy_ram_cart', 'east', 10, [('charge', ('charge3', 'charge2', 'charge'), 16, True)], '冲车'),
    'mortar': ('enemy_slag_mortar', 'east', 10, [('fire', ('fire3', 'fire2', 'fire'), 12, False)], '炉渣炮'),
    'bomb': ('enemy_boiler_bomb', 'south-east', 12, [('fuse', ('fuse',), 16, True)], '锅炉炸弹'),
}
# 死法候选（描述在 px_forge_enemies.py 的 DEATH）：death / death2 的火星、甲片常被散点质检拦下，death3 以后的零件都连在身上
DEATH_KINDS = ('death', 'death2', 'death3', 'death4', 'death5', 'death6', 'death7', 'death8')
MAX_DEATHS = 5
# 导出时补一圈纯黑外描边（亮的边外面补一格、暗的边改纯黑）：无人机旋翼尖是亮黄铜、原图没描边（2026-11-28 质检缺描边 12.9%）
OUTLINE = {'drone'}
# 色板多带一条铁水橙（和锻造室地图的 MOLTEN 一样）：炉渣炮开炮的炮口要像铁水，敌人色板里没有橙
MOLTEN = ['#5c1a0c', '#8a2a10', '#c0481a', '#f08a2a', '#ffd27a']
MOLTEN_GROUPS = {'mortar'}
# 只有这一段多带铁水橙：焊工的喷火（不带的话火柱被锁成毒绿和锈棕；整只怪都带的话身上几格锈色会变成铁水暗红）
MOLTEN_KINDS = {('welder', 'torch')}


def palette_for(key, kind):
    return 'forge_molten' if key in MOLTEN_GROUPS or (key, kind) in MOLTEN_KINDS else 'enemy'

_hexes = PAL.hexes


def _forge_hexes(kind='base'):
    if kind == 'forge_molten':
        return list(dict.fromkeys(_hexes('enemy') + MOLTEN))
    return _hexes(kind)


PAL.hexes = _forge_hexes                     # 只在这个脚本里多认一种色板，不动共用的 px_palette


def base_key(ck):
    return ck[:-len('_elite')] if ck.endswith('_elite') else ck


def anim_folder(ck, kind, direction):
    p = SRC / ck / 'character.json'
    if not p.exists():
        return None
    info = json.loads(p.read_text(encoding='utf-8'))
    # 动作名是「<动作> <朝向>」；整名精确匹配（death 不能匹配到 death2）
    hits = [a for a in info['animations'] if (a.get('display_name') or '') == f'{kind} {direction}' and direction in a['directions']]
    if not hits:
        return None
    return hits[-1]['folder'].split('/', 1)[1]


def _chosen(ck, kind, direction):
    if not CHOSEN.exists():
        return None
    return json.loads(CHOSEN.read_text(encoding='utf-8')).get(f'{ck}:{kind}:{direction}')


def _is_v3(ck, kind):
    """v3 文字动作（死法也是）：第 0 帧是起始姿势（角色底图）。模板动作（焊工的走路）不是"""
    import px_forge_enemies as FE
    a = FE.ACTIONS.get(base_key(ck), {}).get(kind)
    return a is None or a.get('mode') == 'v3'


def frames_of(ck, kind, direction, loop):
    """导出会用到的帧（见 _raw_frames）；要补描边的怪（OUTLINE）在这里就补上，后面挑「过不过质检」看的是补完的样子"""
    fr = _raw_frames(ck, kind, direction, loop)
    if fr is None:
        return None
    if base_key(ck) in OUTLINE:
        fr = [outline_light_edges(f) for f in fr]
    # 质检看的是进游戏的样子：锁过色板的
    return [PAL.snap(f, palette_for(base_key(ck), kind)) for f in fr]


def outline_light_edges(im, light=110):
    """只在「亮的外轮廓」外面补一格纯黑（原图缺描边的地方）。不改原来的任何像素、不填洞：
    补的那一格要是会把一个缺口封成透明小洞，那格就不补（同第一关木头人 px_dummy.unseal 的做法）。
    light：轮廓格亮度到多少算「亮」要补（质检 sprite_qc 的 LIGHT = 110；MK II 护甲片用 72 = 质检的 DARK：不是深色描边的都补）"""
    from collections import deque
    a = np.asarray(im.convert('RGBA')).copy()
    a = np.pad(a, ((1, 1), (1, 1), (0, 0)))
    op = a[..., 3] >= 128
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    nb = np.zeros_like(op)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb |= np.roll(np.roll(~op, dy, 0), dx, 1)
    light_edge = op & nb & (lum >= light)
    add = np.zeros_like(op)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        add |= np.roll(np.roll(light_edge, dy, 0), dx, 1)
    add &= ~op

    def holes(opq):
        h, w = opq.shape
        seen = np.zeros_like(opq)
        q = deque((y, x) for y in range(h) for x in (0, w - 1) if not opq[y, x])
        q.extend((y, x) for x in range(w) for y in (0, h - 1) if not opq[y, x])
        for y, x in q:
            seen[y, x] = True
        while q:
            y, x = q.popleft()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and not opq[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        return ~opq & ~seen

    def small_parts(mask, limit=8):
        """mask 里四连通、不超过 limit 格的小块"""
        h, w = mask.shape
        seen = np.zeros_like(mask)
        out = np.zeros_like(mask)
        for y0, x0 in zip(*np.nonzero(mask)):
            if seen[y0, x0]:
                continue
            seen[y0, x0] = True
            q, comp = deque([(y0, x0)]), [(y0, x0)]
            while q:
                y, x = q.popleft()
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
                        comp.append((ny, nx))
            if len(comp) <= limit:
                for y, x in comp:
                    out[y, x] = True
        return out

    before = holes(op)
    small_before = small_parts(before)
    # 新洞两种：本来能走到外面的空当被封住；本来是一个大空当（腿和身子之间），补边把它切出一个小洞（MK II 踩踏抬起的腿）。
    # 撤掉封口的格子后，缺口可能还被外面一圈补边封着，一直撤到没有新洞为止
    for _ in range(64):
        after = holes(op | add)
        new = (after & ~before) | (small_parts(after) & ~small_before)
        if not new.any():
            break
        near = np.zeros_like(op)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            near |= np.roll(np.roll(new, dy, 0), dx, 1)
        add &= ~near                                     # 挨着新封出来的洞的补边格不补
    a[add, :3] = 0
    a[add, 3] = 255
    return Image.fromarray(a, 'RGBA')


# 按机位草图重画的怪（2026-11-28 Jacky：俯角要和骑士一样；tools/art/px_rig_gen.py）：只认 px_rig_gen.py adopt 登记的段
# （文件夹 <怪>_rig/…），不回落到老角色（老的是 low top-down 侧面），免得新身子配老死法
RIG = {'welder'}


def _raw_frames(ck, kind, direction, loop):
    """导出会用到的帧：质检重出挑中的那版（chosen.json）优先，没有就用角色上的那段；循环动作扔掉起始姿势。没有返回 None"""
    c = _chosen(ck, kind, direction)
    if base_key(ck) in RIG and not (c and c['folder'].startswith(f'{ck}_rig/')):
        return None
    if c:
        d = SRC / c['folder'] / direction
        fr, dropped = [Image.open(f).convert('RGBA') for f in sorted(d.glob('*.png'))], bool(c.get('dropped'))
    else:
        folder = anim_folder(ck, kind, direction)
        if folder is None:
            return None
        fr, dropped = S.anim_frames(SRC / ck, folder)[direction], False
    # 循环动作扔掉起始姿势那帧（不然每圈在底图上顿一下）；单次动作（喷火、开炮、死法）从底图起手，留着
    return fr[1:] if (loop and _is_v3(ck, kind) and not dropped) else fr


def debris_ok(img):
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    r, _ = Q.check(img)
    return r['small_holes'] == 0 and r['strays'] == 0


def strict_ok(img):
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    r, _ = Q.check(img)
    return r['small_holes'] == 0 and r['strays'] == 0 and r['parts'] == 0


def _drop_from_manifest(ids, why):
    """从 public 和 manifest 里拿掉这几段（连发光层）"""
    m = json.loads(X.MANIFEST.read_text(encoding='utf-8'))
    drop = set(ids) | {e + '_glow' for e in ids}
    hit = [a for a in m['assets'] if a['id'] in drop]
    if not hit:
        return
    for a in hit:
        (ROOT / 'public' / 'assets' / a['path']).unlink(missing_ok=True)
    m['assets'] = [a for a in m['assets'] if a['id'] not in drop]
    X.MANIFEST.write_text(json.dumps(m, ensure_ascii=False), encoding='utf-8')
    X.upsert([])                                           # 按 manifest 原来的排版（一行一条）重写一遍
    print(f'  {why}：', ', '.join(a['id'] for a in hit))


def export_enemy(key, elite=False):
    prefix, direction, wfps, acts, label = ENEMY[key]
    ck = key + ('_elite' if elite else '')
    pid = prefix + ('_elite' if elite else '')
    if not (SRC / ck / 'character.json').exists():
        print('  还没有角色', ck)
        return []
    frames, info = {}, {}
    need_fix = []
    for eid, kinds, fps, loop in [(pid, ('walk',), wfps, True)] + [(f'{pid}_{suf}', ks, fps, lp) for suf, ks, fps, lp in acts]:
        # 候选里先挑整段过质检的（走路全 0；喷火、开炮、冲锋按死法那样放过故意的断块），都不过才用排最前、已经有的那个
        got = [(kind, fr) for kind in kinds if (fr := frames_of(ck, kind, direction, loop)) is not None]
        ok = [(k, fr) for k, fr in got if all((debris_ok(f) if k.startswith(('fire', 'torch')) else strict_ok(f)) for f in fr)]
        if ok or got:
            kind, fr = (ok or got)[0]
            frames[eid], info[eid] = fr, (kind, fps, loop)
            if not ok:
                need_fix.append(f'{kind}')
                print('  没有整段过质检的版本，先用', ck, kind)
        else:
            print('  还没有', ck, kinds)
    slots = [f'{pid}_death'] + [f'{pid}_death{i}' for i in range(2, MAX_DEATHS + 1)]
    # 精英：走路、动作都整段过质检，而且至少有一种死法过，才发布原生大图；差一样就整套不发布（游戏里退回普通图放大 ELITE.scale）
    elite_ok = not elite or (len(frames) == 1 + len(acts) and not need_fix)
    passing, failed = [], []
    for kind in DEATH_KINDS:
        if len(passing) == MAX_DEATHS:
            break
        fr = frames_of(ck, kind, direction, False)
        if fr is None:
            continue
        (passing if all(debris_ok(f) for f in fr) else failed).append((kind, fr))
    for slot, (kind, fr) in zip(slots, passing):
        frames[slot], info[slot] = fr, (kind, 12, False)
    if failed:
        print('  死法不过质检、不用：', ', '.join(k for k, _ in failed))
    if elite and not (elite_ok and passing):
        _drop_from_manifest([pid] + [f'{pid}_{suf}' for suf, *_ in acts] + slots,
                            f'精英还不够格（没过质检：{", ".join(need_fix) or "无"}；过关死法 {len(passing)} 种），整套不发布')
        return []
    _drop_from_manifest(slots[len(passing):], '死法空位，拿掉旧图')
    if not frames:
        return []
    strips, cell, base = X.strip_from(frames, list(frames), {eid: palette_for(key, info[eid][0]) for eid in frames})
    (ART / 'enemies' / 'px').mkdir(parents=True, exist_ok=True)
    out = []
    face = '朝右' if direction == 'east' else '朝右下（3/4 正面）'
    for eid, fr in frames.items():
        kind, fps, loop = info[eid]
        fname = eid.replace('enemy_', '')
        strips[eid].save(ART / 'enemies' / 'px' / f'{fname}.png', optimize=True)
        hs = [S.bbox_of(f)[3] - S.bbox_of(f)[1] for f in fr]
        e = {'id': eid, 'type': 'spritesheet', 'path': f'art/enemies/px/{fname}.png', 'frameWidth': cell, 'frameHeight': cell,
             'frames': len(fr), 'fps': fps, 'displayHeight': cell * SCALE, 'origin': [0.5, round(base / cell, 4)],
             'pixelArt': True, 'status': 'sample',
             'note': f'锻造室机械敌人 {label}{"（精英，1.5 倍原生）" if elite else ""}：{kind}，{face}，{len(fr)} 帧，'
                     f'身体 {min(hs)}–{max(hs)} 像素高；往左时代码翻转'}
        if not loop:
            e['loop'] = False
        if kind.startswith('death'):
            # 倒下：最后一帧是残骸，多停一下（和第一关的死亡图一样）
            e['hold'] = [1] * (len(fr) - 1) + [2]
        out.append(e)
    X.upsert(out)
    print(label + ('（精英）' if elite else ''), [(e['id'], e['frames'], e['frameWidth']) for e in out])
    return out


# 发光层：毒绿 #7CFF4F 原样抠出来；炉渣炮开炮的铁水亮橙 / 亮黄也发光。
# 无人机的镜头锁色板后是暗绿 #3D8F2A（身上别处没有这个绿），按毒绿发光（2026-11-28 收尾：无人机要有发光层）
GLOW_KEEP = ['#7cff4f', '#f08a2a', '#ffd27a']
GLOW_AS_GREEN = {'enemy_hook_drone': ['#3d8f2a']}


def export_glow(prefixes=tuple(v[0] for v in ENEMY.values())):
    man = json.loads(X.MANIFEST.read_text(encoding='utf-8'))
    green = np.array(PAL.rgb('#7cff4f'), np.uint8)
    add, stale = [], []
    for a in man['assets']:
        if not a['id'].startswith(prefixes) or a['id'].endswith('_glow'):
            continue
        im = np.asarray(Image.open(ROOT / 'public' / 'assets' / a['path']).convert('RGBA'))
        solid = im[..., 3] > 0
        out = np.zeros_like(im)
        n = 0
        for h in GLOW_KEEP:
            m = (im[..., :3] == np.array(PAL.rgb(h), np.uint8)).all(-1) & solid
            out[m] = im[m]
            n += int(m.sum())
        for pre, cols in GLOW_AS_GREEN.items():
            if a['id'].startswith(pre):
                for h in cols:
                    m = (im[..., :3] == np.array(PAL.rgb(h), np.uint8)).all(-1) & solid
                    out[m] = list(green) + [255]
                    n += int(m.sum())
        if n == 0:
            print('  没有发光像素', a['id'])
            stale.append(a['id'] + '_glow')            # 以前那版有发光层、这版没有：旧的得拿掉，不然叠在新身子上
            continue
        rel = a['path'].replace('.png', '_glow.png')
        Image.fromarray(out, 'RGBA').save(ROOT / 'public' / 'assets' / rel)
        e = {k: v for k, v in a.items() if k not in ('note', 'status')}
        e.update({'id': a['id'] + '_glow', 'path': rel, 'status': 'sample',
                  'note': f'{a["id"]} 的发光件（毒绿灯 / 铁水），和本体同帧同尺寸同锚点，叠在本体上、不受环境光压暗。'})
        add.append(e)
        print(e['id'], n, '像素')
    X.upsert(add)
    ids = {a['id'] for a in man['assets']}
    stale = [s for s in stale if s in ids]
    if stale:
        m = json.loads(X.MANIFEST.read_text(encoding='utf-8'))
        for a in m['assets']:
            if a['id'] in stale:
                (ROOT / 'public' / 'assets' / a['path']).unlink(missing_ok=True)
        m['assets'] = [a for a in m['assets'] if a['id'] not in stale]
        X.MANIFEST.write_text(json.dumps(m, ensure_ascii=False), encoding='utf-8')
        X.upsert([])
        print('  拿掉旧的发光层：', ', '.join(stale))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd in ('walk', 'elite'):
        for k in (sys.argv[2:] or ENEMY):
            export_enemy(k, elite=cmd == 'elite')
    elif cmd == 'glow':
        export_glow()
    else:
        raise SystemExit(__doc__)
