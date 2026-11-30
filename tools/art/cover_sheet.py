"""itch 封面草稿：给 Jacky 挑的一张大图（四张原图 + itch 列表里实际大小）。

    python tools/art/cover_sheet.py [轮]   → review/美术样张/itch封面/封面草稿_第一轮.png / 第二轮.png
"""
import shutil
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
RAW = ROOT / 'raw' / 'art' / 'cover'
OUTD = ROOT / 'review' / '美术样张' / 'itch封面'
ROUNDS = {
    '1': ('第一轮', (('coverA_1', 'A1 地牢'), ('coverA_2', 'A2 地牢'), ('coverB_1', 'B1 锻造室'), ('coverB_2', 'B2 锻造室')),
          '按 Jacky 给的构图出的第一版'),
    '2': ('第二轮', (('coverC_1', 'C1 红底亮圆'), ('coverC_2', 'C2 红底亮圆'), ('coverD_1', 'D1 黑底'), ('coverD_2', 'D2 黑底')),
          'Jacky：「AI 味有点太浓了」「这是封面图，所以元素要少，突出重点，做出能抓人眼球的封面设计」→ 墨线平涂、只有骑士一个焦点、敌人只留五个、背景几乎不画'),
}


def main(rnd='1'):
    title, DRAFTS, why = ROUNDS[rnd]
    OUTD.mkdir(parents=True, exist_ok=True)
    S = SUM.Sheet()
    S.text(f'itch 封面草稿（{title}，四选一）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('Jacky：「封面图采用粗线条手绘风格，构图为右半边前景是骑士的背影，左手持剑，半蹲，脚下的火箭靴正在蓄势待发。左侧的后景是游戏中的各种敌人正在冲向骑士的方向」', SUM.F_S, SUM.DIM)
    S.text(why, SUM.F_S, SUM.DIM, dy=2)
    S.text('Codex 出的（不是像素画），每张 1402×1122（5:4，itch 建议 630×500）。还没放游戏名（放不放等你定）', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    w = (SUM.W - 2 * SUM.PAD - 28) // 2
    h = int(w * 1122 / 1402)
    for row in range(2):
        y = S.y
        for col in range(2):
            name, lab = DRAFTS[row * 2 + col]
            im = Image.open(RAW / f'{name}.png').convert('RGB').resize((w, h), Image.LANCZOS)
            x = SUM.PAD + col * (w + 28)
            S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD))
            S.items.append(('i', x, y + 56, im))
            shutil.copy(RAW / f'{name}.png', OUTD / f'封面草稿_{lab.replace(" ", "_")}.png')
        S.y = y + 56 + h + 24
    S.text('itch 游戏列表里实际显示的大小（315×250，原大）', SUM.F_H, SUM.GOLD)
    y = S.y
    for k, (name, lab) in enumerate(DRAFTS):
        im = Image.open(RAW / f'{name}.png').convert('RGB').resize((315, 252), Image.LANCZOS)
        x = SUM.PAD + k * (315 * 2 + 30)
        S.items.append(('t', x, y, lab, SUM.F_L, SUM.INK))
        S.items.append(('i', x, y + 44, im))
        S.items.append(('i', x + 315 + 8, y + 44, Image.open(RAW / f'{name}.png').convert('RGB').resize((158, 126), Image.LANCZOS)))
    S.y = y + 44 + 252 + 16
    S.text('（每张右边那个小的是一半大，手机上大概这么大）', SUM.F_S, SUM.DIM, dy=2)
    out = S.render()
    p = OUTD / f'封面草稿_{title}.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(*sys.argv[1:])
