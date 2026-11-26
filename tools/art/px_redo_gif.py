"""重做的「旧 | 新」并排动图（2026-11-26 主线：每一族交之前自己逐帧看、播一遍动画）。

    python tools/art/px_redo_gif.py <编号...>      # 每个编号一张 review/美术样张/敌人重做/动图/<编号>.gif

旧 = raw/art/pixellab/production/redo_old 里的备份（重做前的原图）；新 = public 里的（没过关卡的就用 redo_stage 里的，标「未进游戏」）。
3 倍、灰底、帧率和 hold 照 manifest，左右两格下面画脚底线。
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OLD = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'redo_old'
STAGE = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'redo_stage'
OUT = ROOT / 'review' / '美术样张' / '敌人重做' / '动图'
FONT = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 14)


def gif(eid):
    m = json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))
    e = next(a for a in m['assets'] if a['id'] == eid)
    name = Path(e['path']).name
    old_p = OLD / name
    if not old_p.exists():
        return None
    new_p, tag = ROOT / 'public' / 'assets' / e['path'], '新'
    gate = STAGE / 'gate.json'
    if gate.exists():
        g = json.loads(gate.read_text(encoding='utf-8')).get(eid)
        if g and not g.get('published') and (STAGE / name).exists():
            new_p, tag = STAGE / name, '新（未进游戏）'
    old, new = Image.open(old_p).convert('RGBA'), Image.open(new_p).convert('RGBA')
    cw, ch, n = e['frameWidth'], e['frameHeight'], e['frames']
    z = 3 if cw <= 96 else 2
    base = round(e['origin'][1] * ch)
    hold = e.get('hold') or [1] * n
    frames, durs = [], []
    for i in range(n):
        canvas = Image.new('RGB', (cw * z * 2 + 30, ch * z + 26), (46, 44, 42))
        d = ImageDraw.Draw(canvas)
        for k, (im, lab) in enumerate(((old, '旧'), (new, tag))):
            bg = Image.new('RGBA', (cw, ch), (150, 146, 140, 255))
            bg.alpha_composite(im.crop((i * cw, 0, (i + 1) * cw, ch)))
            x = 10 + k * (cw * z + 10)
            canvas.paste(bg.resize((cw * z, ch * z), Image.NEAREST).convert('RGB'), (x, 22))
            d.line([(x, 22 + base * z), (x + cw * z, 22 + base * z)], fill=(90, 200, 90))
            d.text((x, 2), f'{lab}  第 {i} 帧', font=FONT, fill=(255, 225, 150))
        frames.append(canvas)
        durs.append(int(1000 / e.get('fps', 10) * hold[i]))
    if not e.get('loop', True):                      # 不循环的（死亡、开火）：最后一帧多停一下再重播
        durs[-1] += 800
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f'{eid}.gif'
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=durs, loop=0, disposal=1)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for eid in sys.argv[1:]:
        print(eid, gif(eid))
