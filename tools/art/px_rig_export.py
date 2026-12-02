"""机位草图那套做法出的怪（px_rig_gen.py：不建角色、直接从一张图出动作）→ 游戏用的图 + manifest。

    python tools/art/px_rig_export.py goblins            三种哥布林：走路 + 5 种倒下（编号和老的一样，游戏代码不用改）
    python tools/art/px_rig_export.py goblins --dry      只算格子、质检，不写文件
    python tools/art/px_rig_export.py hound [--dry]      猛犬：跑 + 5 种倒下（2026-12-02）

挑哪段、哪几帧写在 PICKS 里（只能整帧挑，不改像素）。补过帧的段用 <段>_fixed 文件夹（px_rig_gen.py fixrig）。
同一只怪的所有动作出自同一张 64 画布、同一个落脚点：走路和倒下用同一个裁切窗口，倒下时不会跳位置
（px_export_showroom.strip_from 是每段各自按最低点对齐，倒下躺平的最低点和站着不一样，这里不用它）。
只读本地文件，不联网、不花次数。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import px_export_showroom as X  # noqa: E402
import px_palette as PAL  # noqa: E402
import sprite_qc as Q  # noqa: E402

RIG = X.ROOT / 'raw' / 'art' / 'pixellab' / 'production' / '_rig'
ART = X.ART / 'enemies' / 'px'
SCALE = X.SCALE

DEATH_DESC = {
    1: '往后倒、仰面躺下',
    2: '往前扑、脸朝下趴着',
    3: '跪下、蜷成一团侧躺',
    4: '一屁股坐地上、再往后仰躺，膝盖弓着',
    5: '膝盖一软跪下、往前栽、脸着地撅着',
}

# 怪 → {'walk' | 1..5: (段文件夹, [帧号 | 补帧候选文件])}。走路扔第 0 帧（输入原图，循环接回去会重复一帧）。
# 倒下只能整帧挑：带小洞的帧抽掉；最后一帧（尸体）有洞补不上时，停在前面已经躺平、干净的那帧。
# 字符串 = 补帧（px_rig_gen.py fixrig）出过的候选：过了质检，但和原帧剪影差得多一点（IoU < 0.85）没被自动换上，
# 倒下动作还没人认可过，衔接自然就拿来当中间帧（2026-11-29）。
_A = 'anim_goblin_{}_base_mm_{}_d0'
PICKS = {
    'goblin_wild': {
        'walk': (_A.format('wild', 'gwalk_8003') + '_fixed_fixed', list(range(1, 9))),
        1: (_A.format('wild', 'gdeath1_8211') + '_fixed', [0, 3, 4, 6, _A.format('wild', 'gdeath1_8211') + '_fixcand/05_fwd_10002_3.png', 7,
                                                           _A.format('wild', 'gdeath1_8211') + '_fixcand/08_back_10061_1.png']),
        2: (_A.format('wild', 'gdeath2_8122'), [0, 2, 3, 4, 5, 6, 7, 8]),
        3: (_A.format('wild', 'gdeath3_8233') + '_fixed', [0, 2, 3, 4, 5, 6]),
        4: (_A.format('wild', 'gdeath4_8244'), [0, 3, 4, 5, 6, 7, 8]),
        5: (_A.format('wild', 'gdeath5_8255') + '_fixed', [0, 2, 3, 4, 6, 7]),
    },
    'goblin_wild_armed': {
        'walk': (_A.format('wild_armed', 'gwalk_8003') + '_fixed', list(range(1, 9))),
        1: (_A.format('wild_armed', 'gdeath1_8111'), [0, 1, 3, 4, 5, 6, 8]),
        2: (_A.format('wild_armed', 'gdeath2_8122'), [0, 2, 3, 4, 5, 7, 8]),
        3: (_A.format('wild_armed', 'gdeath3_8133') + '_fixed', [0, 2, 3, 4, 5, 6, 7, 8]),
        4: (_A.format('wild_armed', 'gdeath4_8244'), [0, 1, 3, 5, 7, 8]),
        5: (_A.format('wild_armed', 'gdeath5_8155') + '_fixed', [0, _A.format('wild_armed', 'gdeath5_8155') + '_fixcand/03_fwd_9962_2.png',
                                                                 4, 5, 6, 7, 8]),
    },
    'goblin_mod': {
        'walk': (_A.format('mod', 'gwalk_8001') + '_fixed', list(range(1, 9))),
        1: (_A.format('mod', 'gdeath1_8211'), [0, 2, 3, 4, 6, 7, 8]),
        2: (_A.format('mod', 'gdeath2_8322') + '_fixed', [0, 2, 3, 4, 5, 7, 8]),
        3: (_A.format('mod', 'gdeath3_8333'), list(range(0, 9))),
        4: (_A.format('mod', 'gdeath4_8144'), list(range(0, 9))),
        5: (_A.format('mod', 'gdeath5_8255'), [0, 1, 2, 4, 5, 6, 7, 8]),
    },
    # 精英：底图是普通版 /resize 放大（px_rig_gen.py big），96 画布
    'goblin_wild_elite': {
        'walk': (_A.format('wild_elite', 'gwalk_8502') + '_fixed', list(range(1, 9))),
        1: (_A.format('wild_elite', 'gdeath1_8511'), [0, 3, 4, 5, 6, 7]),
        2: (_A.format('wild_elite', 'gdeath2_8522'), [0, 1, 2, 4, 5, 6, 7, 8]),
        3: (_A.format('wild_elite', 'gdeath3_8533'), [0, 1, 3, 4, 6, 7, 8]),
        4: (_A.format('wild_elite', 'gdeath4_8544'), [0, 2, 3, 4, 5, 6]),
        5: (_A.format('wild_elite', 'gdeath5_8555'), [0, 1, 4, 5, 6, 8]),
    },
    'goblin_wild_armed_elite': {
        'walk': (_A.format('wild_armed_elite', 'gwalk_8501') + '_fixed', list(range(1, 9))),
        1: (_A.format('wild_armed_elite', 'gdeath1_8511'), [0, 1, 3, 4, 5, 6, 7, 8]),
        2: (_A.format('wild_armed_elite', 'gdeath2_8522'), list(range(0, 9))),
        3: (_A.format('wild_armed_elite', 'gdeath3_8533'), [0, 1, 2, 4, 5, 6]),
        4: (_A.format('wild_armed_elite', 'gdeath4_8544'), [0, 2, 3, 4, 5, 6, 7]),
        5: (_A.format('wild_armed_elite', 'gdeath5_8555'), [0, 3, 4, 5, 6, 7, 8]),
    },
    'goblin_mod_elite': {
        'walk': (_A.format('mod_elite', 'gwalk_8501') + '_fixed', list(range(1, 9))),
        1: (_A.format('mod_elite', 'gdeath1_8511') + '_fixed', [0, 2, 3, 5, 6, 7, 8]),
        2: (_A.format('mod_elite', 'gdeath2_8522'), [0, 2, 3, 4, 6, 8]),
        3: (_A.format('mod_elite', 'gdeath3_8533'), [0, _A.format('mod_elite', 'gdeath3_8533') + '_fixcand/03_interp_9560_1.png', 4, 5, 6, 7, 8]),
        4: (_A.format('mod_elite', 'gdeath4_8544'), [0, _A.format('mod_elite', 'gdeath4_8544') + '_fixcand/03_interp_9560_1.png', 4, 5, 6,
                                                     _A.format('mod_elite', 'gdeath4_8544') + '_fixcand/08_back_9661_1.png']),
        5: (_A.format('mod_elite', 'gdeath5_8555'), [0, 2, 3, 5, 6, 7, 8]),
    },
}

GOBLINS = {
    # 怪（px_rig_gen 的 JOBS 名） → (游戏编号, 中文名, 走路 fps)
    'goblin_wild': ('enemy_goblin_wild', '自然哥布林', 12),
    'goblin_wild_armed': ('enemy_goblin_wild_armed', '背刀的自然哥布林', 12),
    'goblin_mod': ('enemy_rivet_goblin', '改造哥布林', 12),
    # 精英（2026-11-29）：普通版底图 /resize 原生放大（px_rig_gen.py big），同样走路 + 5 种倒下
    'goblin_wild_elite': ('enemy_goblin_wild_elite', '精英自然哥布林', 12),
    'goblin_wild_armed_elite': ('enemy_goblin_wild_armed_elite', '精英背刀的自然哥布林', 12),
    'goblin_mod_elite': ('enemy_rivet_goblin_elite', '精英改造哥布林', 12),
}

# 猛犬（第一关，2026-12-02 主线派活；Jacky 看了两个候选：「用乙」）：跑 + 5 种倒下，不出精英（狗群不出精英）。
# 跑：pixminimax 出了 20 多段，几乎每段都有腿交叉夹出来的 1–3 格小缝；12154 只要 4 帧、第 5 帧接回原图正好一圈，
# 唯一的坏帧（第 2 帧，尾根和后胯之间 1 格缝）补帧补上了。_loop5 文件夹 = 原段第 0–4 帧 + 第 0 帧再放一份当第 5 帧（循环接回原图），导出用第 1–5 帧。
_H = 'anim_hound_base_mm_{}_d0'
PICKS['hound'] = {
    'walk': ('anim_hound_run_12154_loop5_fixed', [1, 2, 3, 4, 5]),
    1: (_H.format('hdeath1_12601'), [0, 2, 4, 6, 7]),
    2: (_H.format('hdeath2b_12642'), [0, 2, 4, 6, 8]),
    3: (_H.format('hdeath3_12613'), [0, 2, 3, 4, 7]),
    4: (_H.format('hdeath4_12604'), [0, 2, 3, 4, 6, 7, 8]),
    5: (_H.format('hdeath5_12605'), [0, 2, 3, 5, 6, 7, 8]),
}
OTHERS = {'hound': ('enemy_hound', '猛犬', 12)}
DEATH_DESCS = {'hound': {
    1: '绊一下、往前翻滚、侧躺',
    2: '腿一软、收着腿趴下，下巴贴地',
    3: '甩头哀嚎一声、往侧面倒下、蜷着腿躺',
    4: '瘫倒侧躺',
    5: '翻过去四脚朝天',
}}
WALK_NOTE = {'hound': ('猛犬（第一关，被下水道辐射变异的野狗，跟污泥巨蛇一路）：跑步循环，按骑士的俯角做（2026-12-02，机位草图 → 出图 → 直接出动作），'
                       '3/4 朝右前，{n} 帧，身体 {h0}–{h1} 像素高；往左时代码翻转；跑累了代码把播放速度降到约 0.45 倍')}

# 发光层（规矩照 px_enemy_death.py）：毒绿 #7CFF4F 抠成 <编号>_glow，叠在本体上、不受环境光压暗。
# 走路一直亮；倒下：前两帧亮、第 3 帧灭、第 4 帧暗亮一下、之后灭，灭了以后本体上的毒绿也压暗（「熄火」）。
GLOW = np.array(PAL.rgb('#7cff4f'), np.uint8)
GLOW_DIM = np.array(PAL.rgb('#3d8f2a'), np.uint8)
DEAD_GLOW = np.array(PAL.rgb('#2b5e22'), np.uint8)
GLOW_ON = [1.0, 1.0, 0.0, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]


def glow_split(frames, dying):
    """返回 (改过的本体帧, 发光帧 | None)。只换颜色，不动形状。"""
    body, glow, has = [], [], False
    for i, f in enumerate(frames):
        a = np.asarray(f).copy()
        m = (a[..., :3] == GLOW).all(-1) & (a[..., 3] > 0)
        g = np.zeros_like(a)
        k = (GLOW_ON[i] if i < len(GLOW_ON) else 0.0) if dying else 1.0
        if m.any():
            has = True
            if k >= 1.0:
                g[m] = list(GLOW) + [255]
            elif k > 0:
                g[m] = list(GLOW_DIM) + [255]
            if k < 1.0:
                a[m] = list(DEAD_GLOW) + [255]
        body.append(Image.fromarray(a, 'RGBA'))
        glow.append(Image.fromarray(g, 'RGBA'))
    return body, (glow if has else None)


def load(folder, idx):
    d = RIG / folder
    fs = sorted(d.glob('*.png'))
    return [PAL.snap(Image.open(RIG / i if isinstance(i, str) else fs[i]).convert('RGBA'), 'enemy') for i in idx]


def bbox(im):
    a = np.asarray(im)[..., 3] > 0
    ys, xs = np.where(a)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def land_of(frames):
    """砸地那帧：身子高度第一次落到「最后一帧（尸体）高度 + 2」以内的那帧"""
    hs = [bbox(f)[3] - bbox(f)[1] for f in frames]
    end = hs[-1]
    for i, h in enumerate(hs):
        if i > 0 and h <= end + 2:
            return i
    return len(frames) - 1


def export(key, dry=False):
    eid, label, fps = {**GOBLINS, **OTHERS}[key]
    dd = DEATH_DESCS.get(key, DEATH_DESC)
    picks = PICKS[key]
    anims = {k: load(*v) for k, v in picks.items()}
    walk = anims['walk']
    allf = [f for fr in anims.values() for f in fr]
    boxes = [bbox(f) for f in allf]
    ux0, uy0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    ux1, uy1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    wb = [bbox(f) for f in walk]
    cx = round(sum((b[0] + b[2]) / 2 for b in wb) / len(wb))      # 走路时身子的中线 = 锚点 x
    feet = max(b[3] for b in wb)                                    # 走路时的脚底 = 锚点 y
    half = max(cx - ux0, ux1 - cx) + 1
    cell = max(2 * half, uy1 - uy0 + 2)
    cell = (cell + 3) // 4 * 4
    top = uy0 - 1                                                   # 最高的那帧顶上留 1 格；cell ≥ 总高 + 2，底下也装得下
    left = cx - cell // 2
    base = feet - top
    out = []
    report = []
    glows = []
    for k, frames in anims.items():
        sid = eid if k == 'walk' else (f'{eid}_death' if k == 1 else f'{eid}_death{k}')
        frames, gl = glow_split(frames, k != 'walk')
        strip = Image.new('RGBA', (cell * len(frames), cell), (0, 0, 0, 0))
        gstrip = Image.new('RGBA', strip.size, (0, 0, 0, 0)) if gl else None
        for i, f in enumerate(frames):
            c = f.crop((left, top, left + cell, top + cell))
            assert (np.asarray(c)[..., 3] > 0).sum() == (np.asarray(f)[..., 3] > 0).sum(), f'{sid} 第 {i} 帧被格子切到了'
            strip.paste(c, (i * cell, 0), c)
            if gl:
                gc = gl[i].crop((left, top, left + cell, top + cell))
                gstrip.paste(gc, (i * cell, 0), gc)
            r, _ = Q.check(c)
            bad = {n: r[n] for n in ('small_holes', 'strays', 'parts') if r[n]}
            if bad:
                report.append((sid, i, bad))
        glows.append((sid, gstrip))
        hs = [bbox(f)[3] - bbox(f)[1] for f in frames]
        if k == 'walk':
            e = {'id': sid, 'type': 'spritesheet', 'path': f'art/enemies/px/{sid.replace("enemy_", "")}.png', 'frameWidth': cell,
                 'frameHeight': cell, 'frames': len(frames), 'fps': fps, 'displayHeight': cell * SCALE,
                 'origin': [0.5, round(base / cell, 4)], 'pixelArt': True, 'status': 'sample',
                 'note': (WALK_NOTE[key].format(n=len(frames), h0=min(hs), h1=max(hs)) if key in WALK_NOTE else
                          f'{label}：走路，按骑士的俯角重画（2026-11-29，机位草图 → 出图 → 直接出动作），3/4 朝右前，{len(frames)} 帧，'
                          f'身体 {min(hs)}–{max(hs)} 像素高；往左时代码翻转')}
        else:
            land = land_of(frames)
            e = {'id': sid, 'type': 'spritesheet', 'path': f'art/enemies/px/{sid.replace("enemy_", "")}.png', 'frameWidth': cell,
                 'frameHeight': cell, 'frames': len(frames), 'fps': 14, 'hold': [2] + [1] * (len(frames) - 2) + [2], 'loop': False,
                 'displayHeight': cell * SCALE, 'origin': [0.5, round(base / cell, 4)], 'pixelArt': True, 'status': 'sample',
                 'note': f'{eid} 的第 {k} 种死法：{dd[k]}（按骑士俯角{"做" if key in OTHERS else "重画"}；最后一帧是尸体）。{len(frames)} 帧，'
                         f'高 {hs[0]}→{hs[-1]}（{"跑" if key in OTHERS else "走路"}最高 {max(bbox(f)[3] - bbox(f)[1] for f in walk)}），第 {land} 帧砸地。'
                         f'帧大小、锚点和走路图一样。',
                 'land': land}
        out.append((e, strip))
    gouts, stale = [], []
    for (e, _), (sid, gstrip) in zip(out, glows):
        if gstrip is None:
            stale.append(sid + '_glow')         # 旧图有发光层、新图没有毒绿：旧的得拿掉，不然叠在新身子上
            continue
        ge = {k2: v for k2, v in e.items() if k2 not in ('note', 'status')}
        ge.update({'id': sid + '_glow', 'path': e['path'].replace('.png', '_glow.png'), 'status': 'sample',
                   'note': f'{sid} 的发光件（毒绿），和本体同帧同尺寸同锚点，叠在本体上、不受环境光压暗。'
                           + ('前两帧亮、第 3 帧灭、第 4 帧暗亮一下、之后灭（本体上的毒绿同时压暗）。' if sid != eid else '')})
        gouts.append((ge, gstrip))
    print(key, '格子', cell, '锚点', (0.5, round(base / cell, 4)), '段数', len(out), '发光层', len(gouts), '坏帧', report or '无')
    if not dry:
        ART.mkdir(parents=True, exist_ok=True)
        for e, strip in out + gouts:
            strip.save(X.ROOT / 'public' / 'assets' / e['path'], optimize=True)
        X.upsert([e for e, _ in out + gouts])
        import json
        m = json.loads(X.MANIFEST.read_text(encoding='utf-8'))
        gone = [a for a in m['assets'] if a['id'] in stale]
        if gone:
            for a in gone:
                (X.ROOT / 'public' / 'assets' / a['path']).unlink(missing_ok=True)
            keep = {a['id'] for a in gone}
            m['assets'] = [a for a in m['assets'] if a['id'] not in keep]
            X.MANIFEST.write_text(json.dumps(m, ensure_ascii=False), encoding='utf-8')
            X.upsert([])
            print('  拿掉旧的发光层：', ', '.join(sorted(keep)))
    return out, report


# ───────────────────────── 铁人（第二关新怪，2026-11-29）─────────────────────────
# 编号照锻造室关卡会话代码里的（d3f17f0）：enemy_iron_man（走）/ _punch / _slam / _death，各段同格子同锚点。
# 先锁回铁人底图自己的颜色（倒下那段的裂缝出成刺眼的纯红，红 / 橙 / 白是骑士热量的颜色；锁回去就是底图上那种暗红），再贴游戏的敌人色板（毒绿眼睛才抠得出发光层）。
IRON = {
    'key': 'ironman', 'eid': 'enemy_iron_man', 'label': '铁人',
    'segs': {
        'walk': ('anim_ironman_base_mm_iwalk_9953_d0', list(range(1, 9)), 8, True),    # 9951–9953（mm、v3）走到中间身子都会侧过去一点再转回来；9953 mm 个子不缩，先用它
        'punch': ('anim_ironman_base_mm_ipunch_9952_d0', list(range(0, 9)), 12, False),   # 出拳那两帧身子侧过去（压肩），收回后回原姿势
        'slam': ('anim_ironman_base_mm_islam_9951_d0', list(range(0, 9)), 10, False),
        'death': ('anim_ironman_base_mm_ideath_9951_d0', list(range(0, 9)), 12, False),
    },
    'desc': {'walk': '走（慢、沉，一步一顿），循环', 'punch': '出拳：拳头往后收、整个身子压上去往前打一拳、收回',
             'slam': '双拳砸地：抬拳 → 砸下去 → 蹲着落地（最后一帧停在蹲姿；砸地的洋红预警圈、铁水溅一圈、小火坑由代码 / 特效做）',
             'death': '倒下：眼睛灭、裂开、塌成一堆冷铁块，裂缝的暗红光灭掉；最后一帧是尸体'},
}


def _lock_to(im, base):
    a = np.asarray(im.convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    pal = np.unique(base[base[..., 3] > 0][:, :3], axis=0).astype(int)
    m = a[..., 3] > 0
    px = a[m][:, :3].astype(int)
    d = ((px[:, None, :] - pal[None, :, :]) ** 2).sum(-1)
    a[..., :3][m] = pal[d.argmin(1)].astype(np.uint8)
    return Image.fromarray(a, 'RGBA')


def export_iron(dry=False):
    import px_village as V
    cfg = IRON
    eid = cfg['eid']
    base = np.asarray(Image.open(RIG / f"{cfg['key']}_base.png").convert('RGBA'))
    anims = {}
    for k, (folder, idx, fps, loop) in cfg['segs'].items():
        fs = sorted((RIG / folder).glob('*.png'))
        frames = []
        for i in idx:
            im = PAL.snap(_lock_to(Image.open(fs[i]), base), 'enemy')
            a = np.asarray(im).copy()
            lab, n = V._label8(a[..., 3] > 0)                  # 去掉 ≤3 格的散点（锁色以后剩下的小红点）
            for j in range(1, n + 1):
                if (lab == j).sum() <= 3:
                    a[lab == j] = 0
            frames.append(Image.fromarray(a, 'RGBA'))
        anims[k] = frames
    walk = anims['walk']
    boxes = [bbox(f) for fr in anims.values() for f in fr]
    ux0, uy0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    ux1, uy1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    wb = [bbox(f) for f in walk]
    cx = round(sum((b[0] + b[2]) / 2 for b in wb) / len(wb))
    feet = max(b[3] for b in wb)
    half = max(cx - ux0, ux1 - cx) + 1
    cell = (max(2 * half, uy1 - uy0 + 2) + 3) // 4 * 4
    top = uy0 - 1
    left = cx - cell // 2
    base_y = feet - top
    out, report = [], []
    wh = max(bbox(f)[3] - bbox(f)[1] for f in walk)
    for k, frames in anims.items():
        sid = eid if k == 'walk' else f'{eid}_{k}'
        frames, gl = glow_split(frames, k == 'death')
        strip = Image.new('RGBA', (cell * len(frames), cell), (0, 0, 0, 0))
        gstrip = Image.new('RGBA', strip.size, (0, 0, 0, 0)) if gl else None
        for i, f in enumerate(frames):
            c = f.crop((left, top, left + cell, top + cell))
            assert (np.asarray(c)[..., 3] > 0).sum() == (np.asarray(f)[..., 3] > 0).sum(), f'{sid} 第 {i} 帧被格子切到了'
            strip.paste(c, (i * cell, 0), c)
            if gl:
                gc = gl[i].crop((left, top, left + cell, top + cell))
                gstrip.paste(gc, (i * cell, 0), gc)
            r, _ = Q.check(c)
            bad = {n: r[n] for n in ('small_holes', 'strays', 'parts') if r[n]}
            if bad:
                report.append((sid, i, bad))
        _, _, fps, loop = cfg['segs'][k]
        hs = [bbox(f)[3] - bbox(f)[1] for f in frames]
        e = {'id': sid, 'type': 'spritesheet', 'path': f'art/enemies/px/{sid.replace("enemy_", "")}.png', 'frameWidth': cell,
             'frameHeight': cell, 'frames': len(frames), 'fps': fps, 'loop': loop, 'displayHeight': cell * SCALE,
             'origin': [0.5, round(base_y / cell, 4)], 'pixelArt': True, 'status': 'sample',
             'note': f"{cfg['label']}（第二关制造仓造出来的精英，2026-11-29 Jacky 定：刚浇出来、还没凉透的铸铁人）：{cfg['desc'][k]}。"
                     f'按骑士的俯角做（机位草图 → 出图 → 直接出动作，3/4 朝右前，往左时代码翻转），{len(frames)} 帧，身体 {min(hs)}–{max(hs)} 像素高'
                     f'（走路最高 {wh}，骑士 44）。各段帧大小、锚点一样。做法见 tools/art/px_rig_gen.py、px_rig_export.py'}
        if k == 'death':
            e['hold'] = [2] + [1] * (len(frames) - 2) + [2]
            e['land'] = land_of(frames)
        if k == 'slam':
            e['land'] = land_of(frames)
        out.append((e, strip, gstrip))
    print('铁人 格子', cell, '锚点', (0.5, round(base_y / cell, 4)), '坏帧', report or '无')
    if not dry:
        ART.mkdir(parents=True, exist_ok=True)
        ents = []
        for e, strip, gstrip in out:
            strip.save(X.ROOT / 'public' / 'assets' / e['path'], optimize=True)
            ents.append(e)
            if gstrip is not None:
                ge = {k2: v for k2, v in e.items() if k2 != 'note'}
                ge.update({'id': e['id'] + '_glow', 'path': e['path'].replace('.png', '_glow.png'),
                           'note': f"{e['id']} 的发光件（毒绿眼睛），和本体同帧同尺寸同锚点，叠在本体上、不受环境光压暗。"
                                   + ('前两帧亮、第 3 帧灭、第 4 帧暗亮一下、之后灭。' if e['id'].endswith('_death') else '')})
                gstrip.save(X.ROOT / 'public' / 'assets' / ge['path'], optimize=True)
                ents.append(ge)
        X.upsert(ents)
    return out, report


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'iron':
        export_iron(dry='--dry' in a)
    elif a and a[0] in OTHERS:
        export(a[0], dry='--dry' in a)
    elif a and a[0] == 'goblins':
        for k in GOBLINS:
            if k in PICKS:
                export(k, dry='--dry' in a)
    else:
        raise SystemExit(__doc__)
