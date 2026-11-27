"""
左上角血条 + 右下角经验罐的素材（2026-11-27 Jacky 选样图 A「锅炉管」，罐子要比样图小）。样图在 docs/调研/血条经验条/。
和暂停 / 结算同一套流水线（tools/menu_art.py 的函数，换个目录）：Codex 出空框（玻璃里不画液体、不画零件）→ 缩小 → PixelLab 重画 → 拼进游戏。

    python tools/hud_bars.py prep                 codex_bars.png → 起始帧/（hp_frame、xp_tube）
    python tools/hud_bars.py px <组> [seed]       PixelLab 重画（hp / xp）
    python tools/hud_bars.py pack <hp目录> <xp目录>  拼进 public/assets/art/ui/px/（hud_hp_frame、hud_xp_tube）
    python tools/hud_bars.py small [0.8]          缩小版血条起始帧（2026-11-27 布局调整），再 px hp_s <seed>
    python tools/hud_bars.py pack_small <目录>     挑中的缩小版血条换进 public

液体、零件、玻璃反光都由代码画（src/game/hpBar.ts、src/game/xpTube.ts）。PixelLab 的钥匙只从环境变量读，不打印。
"""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import menu_art as M  # noqa: E402

M.DIR = ROOT / 'docs' / '调研' / '血条经验条' / '正式素材'
M.INIT = M.DIR / '起始帧'
_KEEP = M._KEEP
M.GROUPS = {
    # 画布四周留边（seed 7900 不留边时贴着画布边，底边、左边被裁）
    'hp': {'names': ['hp_frame'], 'canvas': (216, 72), 'desc': 'Crisp native pixel art game HUD frame: a red heart-shaped valve wheel in a brass gear ring joined to a long riveted brass pipe '
           'with curly ornaments and a little vent on top, ending in a bent pipe. The long glass window stays flat dark and EMPTY (no liquid). ' + _KEEP},
    'xp': {'names': ['xp_tube'], 'canvas': (72, 120), 'desc': 'Crisp native pixel art game HUD frame: a tall narrow riveted brass frame with a brass funnel on top, '
           'a glass tube inside that stays flat dark and EMPTY, and a heavy brass base with two small amber lamps. ' + _KEEP},
}
# 罐子：样图里约 86×199 美术像素，Jacky 嫌大 → 56 宽（约六成）；血条 200 宽（样图约 235）
SIZES = [('hp_frame', 200), ('xp_tube', 56)]

# 2026-11-27 Jacky 选了布局预览（docs/调研/界面协调/布局_调整后.png）：血条缩到 0.8 倍（200×55 → 160×44）。
# 不拉伸原图：原图缩成起始帧，PixelLab 照原图（参考图）在新尺寸上重画。原图先存一份在 OLD_HP（之后公开目录里的会被换掉）
OLD_HP = M.DIR / '旧_hud_hp_frame_200.png'
M.GROUPS['hp_s'] = {'names': ['hp_frame_s'], 'canvas': (176, 60), 'ref': OLD_HP, 'desc': M.GROUPS['hp']['desc']}


def small(f: float = 0.8):
    """缩小版血条的起始帧：原图按 f 缩（只当起始帧，PixelLab 会重画）"""
    if not OLD_HP.exists():
        Image.open(M.PUB / 'hud_hp_frame.png').save(OLD_HP)
    im = Image.open(OLD_HP).convert('RGBA')
    sm = M.shrink(im, f)
    sm.save(M.INIT / 'hp_frame_s.png')
    print('hp_frame_s', sm.size)


def pack_small(d: str):
    """挑中的缩小版血条 → public（裁到看得见的部分）"""
    im = Image.open(M.DIR / 'pixellab' / d / 'hp_frame_s.png').convert('RGBA')
    im = im.crop(im.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox())
    im.save(M.PUB / 'hud_hp_frame.png')
    print('hud_hp_frame', im.size)


def prep():
    M.INIT.mkdir(parents=True, exist_ok=True)
    ps = M.pieces(M.DIR / 'codex_bars.png', 4000)
    assert len(ps) >= 2, len(ps)
    for (name, w), (im, box) in zip(SIZES, ps[:2]):
        small = M.fit_w(im, w)
        small.save(M.INIT / f'{name}.png')
        print(f'  {name:10s} {small.size}  （原图 {box}）')


def pack(hp_dir: str, xp_dir: str):
    src = M.DIR / 'pixellab'
    for out, d, n in (('hud_hp_frame', hp_dir, 'hp_frame'), ('hud_xp_tube', xp_dir, 'xp_tube')):
        im = Image.open(src / d / f'{n}.png').convert('RGBA')
        im = im.crop(im.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox())
        im.save(M.PUB / f'{out}.png')
        print(out, im.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[0] == 'prep':
        prep()
    elif a[0] == 'px':
        M.px(a[1], *(int(v) for v in a[2:3]))
    elif a[0] == 'pack':
        pack(a[1], a[2])
    elif a[0] == 'small':
        small(*(float(v) for v in a[1:2]))
    elif a[0] == 'pack_small':
        pack_small(a[1])
