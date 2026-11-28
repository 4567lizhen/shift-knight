"""锻造室机械敌人：质检不过的帧逐帧重出（照第一关敌人重做的办法，tools/art/px_enemy_redo.py 的 fix）。

规矩（2026-11-26 Jacky 点头）：小洞 / 散点 / 断块全 0；死法、开炮、喷火里故意飞出去的碎片只拦小洞和散点，断块逐帧列出来；
不过关就重新生成，不在图上补；过质检的旧帧原样留着；挑新帧要剪影贴着原来那帧（IoU ≥ 0.85、高宽变化 ≤ 8%）。

    python tools/art/px_forge_enemies_fix.py audit [怪 ...]               每段现在用的版本逐帧质检（不花次数；怪可以是 roller_elite）
    python tools/art/px_forge_enemies_fix.py fix <怪> <动作> [每帧最多几次]   只重出坏帧（每次约 1 次、出 4 帧挑一张）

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
def debris_kind(kind):
    """死法、开炮、喷火里故意飞出去的东西（断块）放行，只拦小洞和散点"""
    return kind.startswith(('death', 'fire', 'torch'))


def is_v3(ck, kind):
    return EX._is_v3(ck, kind)


def debris_ok(img):
    r, _ = Q.check(img)
    return r['small_holes'] == 0 and r['strays'] == 0


def ok_fn(kind):
    return debris_ok if debris_kind(kind) else R.qc_folder_one


def kinds_of(ck):
    """这只怪（或精英 <怪>_elite）要的所有动作：(动作, 循环)"""
    _prefix, _d, _fps, acts, _label = EX.ENEMY[EX.base_key(ck)]
    out = [('walk', True)] + [(k, lp) for _suf, ks, _f, lp in acts for k in ks] + [(k, False) for k in EX.DEATH_KINDS]
    return out


def loop_of(ck, kind):
    return dict(kinds_of(ck)).get(kind, False)


def source(ck, kind, direction):
    """现在用的版本：(相对仓库根的文件夹, 第 0 帧是不是已经扔掉了)"""
    c = EX._chosen(ck, kind, direction)
    if c:
        return str((SRC / c['folder']).relative_to(ROOT)).replace(chr(92), '/'), bool(c.get('dropped'))
    folder = EX.anim_folder(ck, kind, direction)
    if folder is None:
        return None, False
    return str((SRC / ck / 'anim' / folder).relative_to(ROOT)).replace(chr(92), '/'), False


def audit(cks=None):
    for ck in cks or [k for k in list(EX.ENEMY) + [k + '_elite' for k in EX.ENEMY] if (SRC / k / 'character.json').exists()]:
        direction = EX.ENEMY[EX.base_key(ck)][1]
        for kind, loop in kinds_of(ck):
            fr = EX.frames_of(ck, kind, direction, loop)
            if fr is None:
                continue
            okf = ok_fn(kind)
            bad = [i for i, f in enumerate(fr) if not okf(f)]
            parts = [i for i, f in enumerate(fr) if Q.check(f)[0]['parts']] if debris_kind(kind) else []
            print(f'{ck:16s} {kind:8s} {len(fr)} 帧  坏帧 {bad or "无"}' + (f'  断块帧 {parts}' if parts else '') + f'  ← {source(ck, kind, direction)[0]}')


def fix(ck, kind, tries=4):
    direction = EX.ENEMY[EX.base_key(ck)][1]
    loop = loop_of(ck, kind)
    rel, dropped = source(ck, kind, direction)
    if rel is None:
        raise SystemExit(f'{ck} 还没有 {kind}')
    drop = loop and is_v3(ck, kind) and not dropped
    a = FE.ACTIONS.get(EX.base_key(ck), {}).get(kind)
    if a and 'template_action' in a:                # 模板走路（焊工）：补帧用 v3，给一句文字走路
        act = 'walking forward at a steady pace, a smooth seamless walk cycle, legs stepping clearly'
    else:
        act = (a or {}).get('action_description') or ('the machine ' + FE.DEATH[kind])
    # 已经补过一轮的（文件夹带 _fixed）再补要换一批种子：同一帧、同一种子网站多半出一样的结果
    seed0 = 15000 + (sum(map(ord, ck + kind)) % 300) * 40 + rel.count('_fixed') * 3001
    print(ck, kind, '←', rel, '（扔掉起始姿势）' if drop else '', flush=True)
    bad = R.fix('forge_' + EX.base_key(ck), rel, act, loop=loop, drop_first=drop, tries=int(tries), direction=direction,
                seed0=seed0, cdir=str((SRC / ck).relative_to(ROOT)), ok_fn=ok_fn(kind))
    v = {'folder': str((ROOT / (rel + '_fixed')).relative_to(SRC)).replace(chr(92), '/'), 'dropped': drop or dropped, 'fixed': True, 'bad': bad,
         'score': [not bad, -len(bad)]}
    FE.edit_json(CHOSEN, lambda ch: ch.__setitem__(f'{ck}:{kind}:{direction}', v))
    return bad


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'audit':
        audit(a[1:] or None)
    elif a[0] == 'fix':
        import px_production as PR
        PR.step('forge_enemy_fix_' + '_'.join(a[1:3]), 4, lambda s, *x: {'bad': fix(*x)}, *a[1:])
    else:
        raise SystemExit(__doc__)
