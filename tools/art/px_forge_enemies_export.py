"""锻造室机械敌人导出：raw 里 PixelLab 的动作帧 → public/assets/art/enemies/px/，登记 manifest（编号 enemy_<种类>[_<动作>]）。

    python tools/art/px_forge_enemies_export.py walk           走路 + 动作（同一个怪的几段放进同一帧大小、同一锚点）
    python tools/art/px_forge_enemies_export.py glow           发光层：本体里最亮的毒绿像素抠成 <编号>_glow（叠在本体上、不受压暗）

和第一关一样：怪只出一个朝向（朝右或朝右下），往左时代码水平翻转；锁敌人色板（含毒绿）。只读本地文件，不联网。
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

# 一组 = 同一个怪的几段：(编号, 角色, 动作, 朝向, fps, 循环)
GROUPS = {
    'roller': ([('enemy_cog_roller', 'roller', 'walk', 'south-east', 14, True),
                ('enemy_cog_roller_death', 'roller', 'death', 'south-east', 12, False), ('enemy_cog_roller_death2', 'roller', 'death2', 'south-east', 12, False),
                ('enemy_cog_roller_death3', 'roller', 'death3', 'south-east', 12, False)], '滚轮仔'),
    'welder': ([('enemy_welder', 'welder', 'walk', 'east', 12, True),
                ('enemy_welder_torch', 'welder', 'torch', 'east', 12, False),
                ('enemy_welder_death', 'welder', 'death', 'east', 12, False), ('enemy_welder_death2', 'welder', 'death2', 'east', 12, False),
                ('enemy_welder_death3', 'welder', 'death3', 'east', 12, False)], '焊工'),
    'drone': ([('enemy_hook_drone', 'drone', 'walk', 'south-east', 14, True),
                ('enemy_hook_drone_death', 'drone', 'death', 'south-east', 12, False), ('enemy_hook_drone_death2', 'drone', 'death2', 'south-east', 12, False),
                ('enemy_hook_drone_death3', 'drone', 'death3', 'south-east', 12, False),
                ('enemy_hook_drone_death4', 'drone', 'death4', 'south-east', 12, False)], '钩爪无人机'),
    'ramcart': ([('enemy_ram_cart', 'ramcart', 'walk', 'east', 10, True),
                 ('enemy_ram_cart_charge', 'ramcart', 'charge', 'east', 16, True),
                ('enemy_ram_cart_death', 'ramcart', 'death', 'east', 12, False), ('enemy_ram_cart_death2', 'ramcart', 'death2', 'east', 12, False),
                ('enemy_ram_cart_death3', 'ramcart', 'death3', 'east', 12, False)], '冲车'),
    'mortar': ([('enemy_slag_mortar', 'mortar', 'walk', 'east', 10, True),
                ('enemy_slag_mortar_fire', 'mortar', 'fire', 'east', 12, False),
                ('enemy_slag_mortar_death', 'mortar', 'death', 'east', 12, False), ('enemy_slag_mortar_death2', 'mortar', 'death2', 'east', 12, False),
                ('enemy_slag_mortar_death3', 'mortar', 'death3', 'east', 12, False),
                ('enemy_slag_mortar_death4', 'mortar', 'death4', 'east', 12, False)], '炉渣炮'),
    'bomb': ([('enemy_boiler_bomb', 'bomb', 'walk', 'south-east', 12, True),
              ('enemy_boiler_bomb_fuse', 'bomb', 'fuse', 'south-east', 16, True),
                ('enemy_boiler_bomb_death', 'bomb', 'death', 'south-east', 12, False), ('enemy_boiler_bomb_death2', 'bomb', 'death2', 'south-east', 12, False)], '锅炉炸弹'),
}


def anim_folder(key, kind, direction):
    info = json.loads((SRC / key / 'character.json').read_text(encoding='utf-8'))
    # 动作名是「<动作> <朝向>」；整名精确匹配（death 不能匹配到 death2）
    hits = [a for a in info['animations'] if (a.get('display_name') or '') == f'{kind} {direction}' and direction in a['directions']]
    if not hits:
        return None
    return hits[-1]['folder'].split('/', 1)[1]


CHOSEN = SRC / 'chosen.json'


def _chosen_frames(key, kind, direction):
    """质检重出挑中的那版（px_forge_enemies.py redo / px_forge_enemies_fix.py fix 记在 chosen.json）：(帧, 起始姿势是不是已经扔了)；没有就 None"""
    if not CHOSEN.exists():
        return None
    c = json.loads(CHOSEN.read_text(encoding='utf-8')).get(f'{key}:{kind}:{direction}')
    if not c:
        return None
    d = SRC / c['folder'] / direction
    return [Image.open(f).convert('RGBA') for f in sorted(d.glob('*.png'))], bool(c.get('dropped'))


def _is_v3(key, kind):
    """v3 文字动作（死法也是）：第 0 帧是起始姿势（角色底图）。模板动作（焊工原来的走路）不是"""
    import px_forge_enemies as FE
    a = FE.ACTIONS.get(key, {}).get(kind)
    return a is None or a.get('mode') == 'v3'


def _debris_ok(img):
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    r, _ = Q.check(img)
    return r['small_holes'] == 0 and r['strays'] == 0


def _unpublish(eids):
    """从 public 和 manifest 里拿掉这几段（连发光层）"""
    if not eids:
        return
    m = json.loads(X.MANIFEST.read_text(encoding='utf-8'))
    drop = set(eids) | {e + '_glow' for e in eids}
    for a in m['assets']:
        if a['id'] in drop:
            (ROOT / 'public' / 'assets' / a['path']).unlink(missing_ok=True)
    m['assets'] = [a for a in m['assets'] if a['id'] not in drop]
    X.MANIFEST.write_text(json.dumps(m, ensure_ascii=False), encoding='utf-8')
    X.upsert([])                                           # 按 manifest 原来的排版（一行一条）重写一遍
    print('  不过质检、不发布：', ', '.join(eids))


def export_group(items, label):
    frames = {}
    for eid, key, kind, direction, fps, loop in items:
        ch = _chosen_frames(key, kind, direction)
        if ch:
            fr, dropped = ch
        else:
            folder = anim_folder(key, kind, direction)
            if folder is None:
                print('  还没有', key, kind, direction)
                continue
            fr, dropped = S.anim_frames(SRC / key, folder)[direction], False
        # 循环动作扔掉起始姿势那帧（不然每圈在底图上顿一下）；单次动作（喷火、开炮、死法）从底图起手，留着
        frames[eid] = fr[1:] if (loop and _is_v3(key, kind) and not dropped) else fr
    # 死法是可选的（游戏按 _death、_death2 … 有哪张用哪张，缺的跳过）：有一帧过不了质检（小洞 / 散点；断块是故意飞出去的碎片，放行）
    # 就整段不发布，public 里同名的旧图和 manifest 记录一起删掉（2026-11-28：规矩是不过关不进游戏，不在图上补）
    gone = [eid for eid, key, kind, *_ in items if eid in frames and kind.startswith('death') and not all(_debris_ok(f) for f in frames[eid])]
    for eid in gone:
        del frames[eid]
    _unpublish(gone)
    if not frames:
        return []
    strips, cell, base = X.strip_from(frames, list(frames), 'enemy')
    (ART / 'enemies' / 'px').mkdir(parents=True, exist_ok=True)
    out = []
    for eid, key, kind, direction, fps, loop in items:
        if eid not in frames:
            continue
        fname = eid.replace('enemy_', '')
        strips[eid].save(ART / 'enemies' / 'px' / f'{fname}.png', optimize=True)
        hs = [S.bbox_of(f)[3] - S.bbox_of(f)[1] for f in frames[eid]]
        face = '朝右' if direction == 'east' else '朝右下（3/4 正面）'
        e = {'id': eid, 'type': 'spritesheet', 'path': f'art/enemies/px/{fname}.png', 'frameWidth': cell, 'frameHeight': cell,
             'frames': len(frames[eid]), 'fps': fps, 'displayHeight': cell * SCALE, 'origin': [0.5, round(base / cell, 4)],
             'pixelArt': True, 'status': 'sample',
             'note': f'锻造室机械敌人 {label}：{kind}，{face}，{len(frames[eid])} 帧，身体 {min(hs)}–{max(hs)} 像素高；往左时代码翻转'}
        if not loop:
            e['loop'] = False
        if kind.startswith('death'):
            # 倒下：最后一帧是残骸，多停一下（和第一关的死亡图一样）
            e['hold'] = [1] * (len(frames[eid]) - 1) + [2]
        out.append(e)
    X.upsert(out)
    print(label, [(e['id'], e['frames'], e['frameWidth']) for e in out])
    return out


def export_glow(prefixes=('enemy_cog_roller', 'enemy_welder', 'enemy_hook_drone', 'enemy_ram_cart', 'enemy_slag_mortar', 'enemy_boiler_bomb')):
    """本体里的毒绿发光件（锁色板后最亮的毒绿 #7CFF4F）抠成同帧同尺寸同锚点的 <编号>_glow"""
    man = json.loads(X.MANIFEST.read_text(encoding='utf-8'))
    glow = np.array(PAL.rgb('#7cff4f'), np.uint8)
    add = []
    stale = []
    for a in man['assets']:
        if not a['id'].startswith(prefixes) or a['id'].endswith('_glow'):
            continue
        im = np.asarray(Image.open(ROOT / 'public' / 'assets' / a['path']).convert('RGBA'))
        m = (im[..., :3] == glow).all(-1) & (im[..., 3] > 0)
        if not m.any():
            print('  没有发光像素', a['id'])
            stale.append(a['id'])                      # 以前那版有发光层、这版没有：旧的发光层得拿掉，不然叠在新身子上
            continue
        out = np.zeros_like(im)
        out[m] = list(glow) + [255]
        rel = a['path'].replace('.png', '_glow.png')
        Image.fromarray(out, 'RGBA').save(ROOT / 'public' / 'assets' / rel)
        e = {k: v for k, v in a.items() if k not in ('note', 'status')}
        e.update({'id': a['id'] + '_glow', 'path': rel, 'status': 'sample',
                  'note': f'{a["id"]} 的发光件（毒绿），和本体同帧同尺寸同锚点，叠在本体上、不受环境光压暗。'})
        add.append(e)
        print(e['id'], int(m.sum()), '像素')
    X.upsert(add)
    ids = {a['id'] for a in man['assets']}
    _unpublish_glow([s + '_glow' for s in stale if s + '_glow' in ids])


def _unpublish_glow(gids):
    if not gids:
        return
    m = json.loads(X.MANIFEST.read_text(encoding='utf-8'))
    for a in m['assets']:
        if a['id'] in gids:
            (ROOT / 'public' / 'assets' / a['path']).unlink(missing_ok=True)
    m['assets'] = [a for a in m['assets'] if a['id'] not in gids]
    X.MANIFEST.write_text(json.dumps(m, ensure_ascii=False), encoding='utf-8')
    X.upsert([])
    print('  拿掉旧的发光层：', ', '.join(gids))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'walk':
        for k in (sys.argv[2:] or GROUPS):
            export_group(*GROUPS[k])
    elif cmd == 'glow':
        export_glow()
    else:
        raise SystemExit(__doc__)
