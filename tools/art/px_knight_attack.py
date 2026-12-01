"""骑士出刀时身上的短动作（2026-11-30 Jacky：「做短的」）。11-26 取消过挥刀动作（那套是旧造型的 6 帧挥刀，和现在的滑行对不上）；
这次照新滑行重出，每次出刀只换 2–3 帧（出手、收势，不要起手的预备帧：玩家自己的攻击加预备帧像按键有延迟），刀和刀之间回到滑行。

和转弯、倒地一样从新滑行的基准姿势起步（tools/art/px_knight_glide_moves.py 的 base），用 PixelLab 视频模型 /animate-pixminimax，
首尾都给基准姿势（8 帧，第 0、7 帧 = 滑行基准），中间是挥出去再收回来；装进游戏时只挑挥出去之后的几帧。

三种：
- slash_a：横砍，剑从骑士自己的右手边横扫到左手边（正手）
- slash_b：横砍，从左手边扫回右手边（反手）。刀光是左右交替挥的（GameScene 的 slashSide），身体跟着交替
- thrust：往前刺（4–5 档的突刺）

    python tools/art/px_knight_attack.py try <slash_a|slash_b|thrust> <朝向,…> [种子]
    python tools/art/px_knight_attack.py export      # 按 PICK 写进游戏用的精灵表（不花次数）
输出 raw/…/knight_char/moves/<朝向>/<动作>_<种子>/NN.png，每个夹子里有 request.json。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_knight_glide_moves as M  # noqa: E402

KEEP = ('the feet stay planted in the same wide gliding stance and do not step; the white hair streams back in the wind; '
        'at the end the sword is back in its sheath on the hip and the knight is gliding in the starting pose again. '
        # 2026-11-30 Jacky：「面具细节和本体差别太大」。西北、东北露出整块面具侧板，北、东北头画成白头盔：加这句重出
        'The head, the white hair and the brass mask keep exactly the same shape, size and details as in the first frame, '
        'and the head does not turn; only the arm and the sword move. ')


def desc(kind, d):
    _, r_where = M.side_words(d, 'r')
    _, l_where = M.side_words(d, 'l')
    if kind == 'slash_a':
        act = (f'the knight snaps its sword out with its right hand and slashes it in one fast, wide horizontal arc in front of its body, '
               f'from its own right side ({r_where}) across to its own left side ({l_where}); the blade stays in front of the knight and '
               f'the sword tip points the way the knight is facing; ')
    elif kind == 'slash_b':
        act = (f'the knight snaps its sword out with its right hand and swings it in one fast backhand horizontal arc in front of its body, '
               f'from its own left side ({l_where}) across to its own right side ({r_where}); the blade stays in front of the knight and '
               f'the sword tip points the way the knight is facing; ')
    elif kind == 'cut':
        # 第二版（2026-11-30）：第一版写 slash / arc / fast，模型在帧里自己画了白色的大刀光月牙（游戏的刀光是代码画的，会叠两层），
        # 而且挥成了举过头顶。这版只写剑经过哪几个位置，不写挥砍、弧线、快
        act = (f'the knight pulls its sword out of the sheath with its right hand and holds the blade level, pointing forward the way it '
               f'is facing at waist height; then it moves the level blade sideways across the front of its body over to its own left side '
               f'({l_where}), the blade still level at waist height; then it puts the sword back in the sheath; ')
    elif kind == 'stab':
        act = ('the knight pulls its sword out of the sheath with its right hand and pushes it straight forward the way it is facing at '
               'chest height until the arm is fully extended, holds it there for a moment, then lowers it and puts it back in the sheath; ')
    elif kind == 'thrust_back':
        # 朝北：写「往前刺」模型总把人转过来、往左刺（试了 5 个种子）。这版写「背对镜头、往画面上方刺」
        act = ('seen from behind with its back to the camera, the knight snaps its sword out with its right hand and thrusts it straight '
               'toward the top of the image, away from the camera, the arm and blade reaching up and forward in one stab, then pulls it back; '
               'its back and backpack stay toward the camera the whole time; ')
    else:
        act = ('the knight snaps its sword out with its right hand and thrusts it straight forward the way it is facing, arm and blade '
               'fully extended in one fast stab, then pulls it back; ')
    return act + KEEP + M.stay(d)


def try_(kind, dirs, seed='8101'):
    before = P.generations_left()
    for d in dirs.split(','):
        b = M.base(d)
        M.go(d, f'{kind}_{seed}', M.common(d, b, desc(kind, d), 8, seed, last=b, pose=M.GLIDE_POSE), f'骑士出刀 {kind} {d}')
    print('余额', before, '→', P.generations_left())


# ───────────────────────── 装进游戏 ─────────────────────────
# 每个朝向用哪一段、挑哪几帧（2026-11-30 挑的）。只要挥出去之后的帧：不要起手（从鞘里拔剑那几帧）
#   横砍：剑在身前 → 横过身前 → 到自己的左手边，三帧（正手 cut_f）；倒过来放就是反手（cut_b），刀光是左右交替的
#   突刺：刺到底那一帧放两拍 → 收回一帧（stab）
# 模型常把人转过来（北面露出面具）、或者把剑挥到身后：那几段不用，换种子；还不行就用对面朝向的左右翻过来（'mirror:<朝向>'）。
# 翻过来以后正手变反手（左右对调了），所以横砍翻过来的要倒序才还是正手
PICK = {
    'cut': {
        'east': ('cut_8202', (2, 3, 4)),
        'south-east': ('cut_8301', (4, 5, 6)),
        'south': ('cut_8502', (2, 3, 5)),           # 2026-11-30 重出（8301 头转过去、面具变形）
        'south-west': ('cut_8302', (3, 4, 5)),
        'west': ('cut_8303', (1, 3, 5)),
        'north-west': ('cut_8501', (4, 6, 7)),      # 2026-11-30 重出（8302 露出整块面具侧板）
        'north': ('cut_8302', (3, 4, 5)),
        'north-east': 'mirror:north-west',
    },
    'thrust': {
        'east': ('thrust_8102', (2, 2, 7)),
        'south-east': ('thrust_8302', (2, 3, 4)),
        'south': ('thrust_8301', (4, 4, 6)),
        'south-west': ('thrust_8301', (3, 3, 7)),
        'west': ('thrust_8301', (3, 3, 8)),
        'north-west': ('thrust_8502', (2, 3, 6)),   # 2026-11-30 重出（8302 露出面具侧板）
        'north': ('thrust_back_8503', (4, 5, 6)),     # 朝北写「往前刺」5 个种子都把人转过来往左刺；换「背对镜头往画面上方刺」；2026-11-30 加了保持头和面具重出（8402 头像白头盔）
        'north-east': 'mirror:north-west',            # 重出的 8501/8502 头上多了面具的眼圈，用西北的翻过来
    },
}
CELL, FOOT_X, FOOT_ROW = 112, 56, 74      # 脚中心第 56 列、脚底第 74 行（锚点在脚底，和滑行对得上）。80 格时刺出去的剑尖出格（西南 92 格），96 格还出 8 格
FPS = 24                                   # 一帧约 42 毫秒，三帧 0.125 秒：比最快的出刀间隔（约 0.2 秒）短。假设
WHY = '2026-11-30 Jacky：「做短的」（11-26 取消过旧造型的 6 帧挥刀）'


def export():
    """写 knight_px_cut_f_ / cut_b_ / stab_<朝向> 三套精灵表（缺朝向的跳过），清单条目写到 raw/…/knight_char/attack_manifest_lines.json。
    每一段按选出来那几帧的脚（中位）摆到画框的脚位：模型出的人会在画面里挪几格，按滑行基准摆的话出刀那一下人会横跳"""
    import json
    import numpy as np
    import px_knight_sets as KS
    lines = []
    out_px = M.PX
    for kind, per in PICK.items():
        for d, pick in per.items():
            mirrored = isinstance(pick, str)
            src = pick.split(':')[1] if mirrored else d
            tag, idx = per[src] if mirrored else pick
            frs = M.frames_in(src, tag)
            sel = [frs[i] for i in idx]
            if mirrored:
                sel = [np.ascontiguousarray(a[:, ::-1]) for a in sel]
                if kind == 'cut':
                    sel = sel[::-1]
            f = [KS.feet(a) for a in sel]
            dx = int(round(FOOT_X - np.median([x[1] for x in f])))
            dy = int(FOOT_ROW - np.median([x[0] for x in f]))
            cells, lost = M.place_all(sel, dx, dy, CELL)
            u = d.replace('-', '_')
            sets = [('stab', cells, '突刺：刺到底（两拍）→ 收回')] if kind == 'thrust' else [
                ('cut_f', cells, '横砍正手：剑在身前 → 横过身前 → 到自己的左手边'),
                ('cut_b', cells[::-1], '横砍反手：正手那三帧倒过来，从左手边横回身前')]
            for name, cs, what in sets:
                i = f'knight_px_{name}_{u}'
                M.sheet(cs, out_px / f'{i}.png')
                lines.append(M.entry(i, len(cs), CELL, FPS, False, [0.5, FOOT_ROW / CELL],
                                     f'骑士出刀的短动作（{d}）：{what}，播一遍回到滑行。{WHY}；PixelLab 视频模型从新滑行的基准姿势出'
                                     f'（首尾都是基准姿势，只挑挥出去之后的帧，不要起手），tools/art/px_knight_attack.py，'
                                     f'原帧 raw/…/knight_char/moves/{src}/{tag} 第 {",".join(map(str, idx))} 帧'
                                     + (f'（{src} 那段左右翻过来）' if mirrored else '') + '；按这几帧的脚摆进 112 格，没改像素。'))
            print(kind, d, ('翻 ' + src) if mirrored else '', tag, idx, '出格像素', lost)
    (KS.BASE / 'attack_manifest_lines.json').write_text(json.dumps(lines, ensure_ascii=False, indent=1), encoding='utf-8')
    print('清单条目', len(lines))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    {'try': try_, 'export': export}[cmd](*args)
