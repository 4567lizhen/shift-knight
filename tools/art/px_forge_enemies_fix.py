"""锻造室机械敌人：质检不过的帧逐帧重出（照第一关敌人重做的办法，tools/art/px_enemy_redo.py 的 fix）。

规矩（2026-11-26 Jacky 点头）：小洞 / 散点 / 断块全 0；死法、开炮、喷火里故意飞出去的碎片只拦小洞和散点，断块逐帧列出来；
不过关就重新生成，不在图上补；过质检的旧帧原样留着；挑新帧要剪影贴着原来那帧（IoU ≥ 0.85、高宽变化 ≤ 8%）。

    python tools/art/px_forge_enemies_fix.py audit              每段现在用的版本逐帧质检（不花次数）
    python tools/art/px_forge_enemies_fix.py fix <编号> [每帧最多几次]   只重出坏帧（每次约 1 次、出 4 帧挑一张）

v3 文字动作的第 0 帧是起始姿势（就是角色底图）：循环动作导出时扔掉，单次动作（喷火、开炮、死法）留着。
结果记在 raw/art/pixellab/production/forge_enemies/chosen.json，px_forge_enemies_export.py 导出时用它。
"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import px_export_production as _XP  # noqa: E402

# px_enemy_redo 一 import 就去登记第一关精英的原始文件夹；这个工作区没有第一关的 raw，找不到就当「没有」跳过（它只认 SystemExit）
_af = _XP.anim_folder


def _anim_folder_or_exit(*a, **k):
    try:
        return _af(*a, **k)
    except FileNotFoundError as e:
        raise SystemExit(str(e))


_XP.anim_folder = _anim_folder_or_exit
import px_enemy_redo as R  # noqa: E402

# fix() 只从 px_knight_skel 借一个 b64（图转成接口要的 base64）；那个模块一 import 就读骑士的原始文件夹，这里没有，换个只带 b64 的
import base64 as _b64mod  # noqa: E402
import io as _io  # noqa: E402
import types as _types  # noqa: E402


def _b64(im):
    buf = _io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': _b64mod.b64encode(buf.getvalue()).decode(), 'format': 'png'}


sys.modules.setdefault('px_knight_skel', _types.SimpleNamespace(b64=_b64))
import px_forge_enemies as FE  # noqa: E402
import px_forge_enemies_export as EX  # noqa: E402
import sprite_qc as Q  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = EX.SRC
CHOSEN = EX.CHOSEN
DEBRIS_KINDS = ('death', 'death2', 'fire', 'torch')


def items():
    for eid_list, _label in EX.GROUPS.values():
        for it in eid_list:
            yield it


def item(eid):
    for it in items():
        if it[0] == eid:
            return it
    raise SystemExit(f'没有 {eid}')


def is_v3(key, kind):
    a = FE.ACTIONS.get(key, {}).get(kind)
    return a is None or a.get('mode') == 'v3'      # 死法都是 v3 文字


def debris_ok(img):
    r, _ = Q.check(img)
    return r['small_holes'] == 0 and r['strays'] == 0


def ok_fn(kind):
    return debris_ok if kind in DEBRIS_KINDS else R.qc_folder_one


def source(key, kind, direction):
    """现在用的版本：(相对仓库根的文件夹, 第 0 帧是不是已经扔掉了)"""
    if CHOSEN.exists():
        c = json.loads(CHOSEN.read_text(encoding='utf-8')).get(f'{key}:{kind}:{direction}')
        if c:
            return str((SRC / c['folder']).relative_to(ROOT)).replace('\\', '/'), bool(c.get('dropped'))
    folder = EX.anim_folder(key, kind, direction)
    if folder is None:
        return None, False
    return str((SRC / key / 'anim' / folder).relative_to(ROOT)).replace('\\', '/'), False


def frames_of(eid):
    """导出会用到的帧（循环动作已经扔掉起始姿势）"""
    _eid, key, kind, direction, _fps, loop = item(eid)
    rel, dropped = source(key, kind, direction)
    if rel is None:
        return None, None, False
    fs = sorted((ROOT / rel / direction).glob('*.png'))
    drop = loop and is_v3(key, kind) and not dropped
    return [Image.open(p).convert('RGBA') for p in fs][1 if drop else 0:], rel, drop


def audit():
    for it in items():
        eid, key, kind = it[0], it[1], it[2]
        fr, rel, _ = frames_of(eid)
        if fr is None:
            print(f'{eid:28s} 还没有')
            continue
        okf = ok_fn(kind)
        bad = [i for i, f in enumerate(fr) if not okf(f)]
        parts = [i for i, f in enumerate(fr) if Q.check(f)[0]['parts']] if kind in DEBRIS_KINDS else []
        print(f'{eid:28s} {len(fr)} 帧  坏帧 {bad or "无"}' + (f'  故意的碎片（断块）帧 {parts}' if parts else '') + f'  ← {rel}')


def fix(eid, tries=4):
    _eid, key, kind, direction, _fps, loop = item(eid)
    rel, dropped = source(key, kind, direction)
    drop = loop and is_v3(key, kind) and not dropped
    a = FE.ACTIONS.get(key, {}).get(kind)
    if a and 'template_action' in a:                # 模板走路（焊工）：补帧用 v3，给一句文字走路
        act = 'walking forward at a steady pace, a smooth seamless walk cycle, legs stepping clearly'
    else:
        act = (a or {}).get('action_description') or ('the machine ' + FE.DEATH[kind])
    seed0 = 15000 + (sum(map(ord, eid)) % 300) * 40
    print(eid, '←', rel, '（扔掉起始姿势）' if drop else '', flush=True)
    bad = R.fix('forge_' + key, rel, act, loop=loop, drop_first=drop, tries=int(tries), direction=direction,
                seed0=seed0, cdir=str((SRC / key).relative_to(ROOT)), ok_fn=ok_fn(kind))
    v = {'folder': str((ROOT / (rel + '_fixed')).relative_to(SRC)).replace('\\', '/'), 'dropped': drop or dropped, 'fixed': True, 'bad': bad,
         'score': [not bad, -len(bad)]}
    FE.edit_json(CHOSEN, lambda ch: ch.__setitem__(f'{key}:{kind}:{direction}', v))
    return bad


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'audit':
        audit()
    elif a[0] == 'fix':
        import px_production as PR
        PR.step('forge_enemy_fix_' + a[1], 4, lambda s, *x: {'bad': fix(*x)}, *a[1:])
    else:
        raise SystemExit(__doc__)
