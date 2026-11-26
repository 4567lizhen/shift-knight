"""骑士：从 PixelLab 原图重新导出，只挪位置、不改像素（2026-11-26 Jacky：3D 转像素不走了，回去修原来的图；先「重新导出」这一步）。

    python tools/knight_reexport.py <输出文件夹> [--keep-legs] [--cell 80]

    --cell 80：画框用 80×80（默认 68）。PixelLab 原图是 80×80，放进 68 格时伸出去的剑尖、脚尖会被裁掉（倒地朝东一帧最多 40 格、挥刀 7 帧）。
               80 格 = 68 格四边各多 6 格空白，人物像素一格不缩放、位置不变（脚底行 51 → 57，origin y 57/80）。

    --keep-legs：留着「擦腿上的残影」（peel_legs）。实测滑行这步是有用的：不擦的话脚边留一圈 AI 画的残影，坏帧 19% → 41%。

为什么：普查骑士帧坏了 43%，而 PixelLab 原图（raw/art/pixellab/production/knight_skel_v2/）坏得少得多
（冲刺原图 45 帧坏 4 帧，导出后 72 帧坏 61 帧）。坏帧大多是导出时的后期改像素造成的：
每帧把第 0 帧的头整块贴回去（paste_head_r）、冲刺拉头发成旗（hair_streak / hair3）、擦腿上的残影（peel_legs）、
甩尾循环用发梢 / 颤动合成出来的 3 帧（hair3 / tremble）。

做法：照原来的导出脚本跑（tools/art/px_knight_v2.py、px_knight_trans.py、px_knight_p5.py、px_knight_skel.mirror8），
在运行时把上面这几个改像素的函数换成「原样返回」，其余照旧：
- 留着：锁色板（只换颜色）、去碎点（只去掉不和身体连着、少于 12 格的碎屑）、放进 68 格子、脚底 / 按头对齐（整帧平移）、西边三个朝向左右翻。
- 不写 manifest（帧数、fps、loopFrom 都不变），不碰 public：图写到 <输出文件夹>，看过再决定换不换进游戏。
- 甩尾的循环段原来是同一张「压低」图合成出的发梢飘动，不合成后这 4 帧是同一张（停住不动）。
- 滑行静止图（knight_px_glide_*，旧身子贴新头）和 knight_px_run_* 不在这次里。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools' / 'art'))

import px_knight_moves as KM        # noqa: E402
import px_knight_skel as KS         # noqa: E402
import px_knight_v2 as V            # noqa: E402
import px_knight_trans as T         # noqa: E402
import px_knight_p5 as P5           # noqa: E402
import px_export_showroom as EX     # noqa: E402

GEN5 = ['east', 'south-east', 'south', 'north-east', 'north']


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if '--cell' in sys.argv:
        cell = int(sys.argv[sys.argv.index('--cell') + 1])
        KM.FOOT += (cell - KM.CELL) // 2
        KM.CELL = cell
    KM.ART = out                                    # 导出和「读已导出的第 0 帧」都走这个文件夹
    EX.upsert = lambda ents: None                   # 不写 manifest
    KS.paste_head_r = lambda dst, src, r=3: dst.copy()
    if '--keep-legs' not in sys.argv:
        KS.peel_legs = lambda f: f
    KS.hair3 = lambda f, phase, view: f.copy()
    KS.hair_streak = lambda f, t, n=3, base=10: f.copy()
    KS.tremble = lambda f: f.copy()
    for d in GEN5:
        V.build(d, export=True)
        print('循环 / 转弯', d, flush=True)
    KS.mirror8(export=True)
    T.build(GEN5, export=True)
    print('换挡 / 挥刀', flush=True)
    P5.build(export=True)
    print('倒地 / 起身', flush=True)
    print('写到', out)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
