"""打碎自检：四种物件摆在实机截图地面上，按游戏里 2 倍、真实节奏（碎裂 15 fps、火球 20 fps 按时间对齐）出 GIF + 一张逐帧条。"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_breakables as BK  # noqa: E402

SHOT = BK.ROOT / 'docs' / '调研' / 'research_notes' / 'Shift Knight 开发学习调研' / '现状截图' / '04_120s.png'


def frames_of(path, fw):
    a = np.asarray(Image.open(path).convert('RGBA'))
    return [Image.fromarray(a[:, i * fw:(i + 1) * fw]) for i in range(a.shape[1] // fw)]


def main():
    bg = Image.open(SHOT).convert('RGBA').resize((640, 360), Image.NEAREST).crop((150, 200, 150 + 300, 200 + 90))
    names = ['crate', 'barrel', 'gearbox', 'boiler']
    brk = {n: frames_of(BK.PROPS / f'{n}_break.png', 64) for n in names}
    ex = frames_of(BK.FX / 'explosion.png', 80)
    objs = {n: Image.fromarray(BK.load_prop(n)) for n in names}
    xs = [40, 110, 180, 250]
    gy = 70                                                      # 物件底边在背景里的 y
    T = 0.9                                                      # 一圈：站着 0.3 秒 → 打碎 → 残渣停 0.2 秒
    gif = []
    strip = []
    for k in range(int(T * 30)):                                 # 30 fps 采样
        t = k / 30 - 0.25
        im = bg.copy()
        for n, x in zip(names, xs):
            if t < 0:
                o = objs[n]
                im.alpha_composite(o, (x - o.width // 2, gy - o.height))
                continue
            i = min(5, int(t * 15))
            im.alpha_composite(brk[n][i], (x - 32, gy - 48))
            if n in ('barrel', 'boiler'):
                j = int(t * 20)
                if j < 7:
                    h = objs[n].height
                    im.alpha_composite(ex[j], (x - 40, gy - h // 2 - 40))
        big = im.resize((im.width * 2, im.height * 2), Image.NEAREST).convert('RGB')
        gif.append(big)
    gif[0].save(BK.REVIEW / '自检_打碎_游戏大小.gif', save_all=True, append_images=gif[1:], duration=33, loop=0)
    # 逐帧条：站着 + 碎裂 6 帧（火球按同一时刻）
    rows = []
    for i in range(-1, 6):
        im = bg.copy()
        for n, x in zip(names, xs):
            if i < 0:
                o = objs[n]
                im.alpha_composite(o, (x - o.width // 2, gy - o.height))
                continue
            im.alpha_composite(brk[n][i], (x - 32, gy - 48))
            if n in ('barrel', 'boiler'):
                j = int(i / 15 * 20)
                if j < 7:
                    h = objs[n].height
                    im.alpha_composite(ex[j], (x - 40, gy - h // 2 - 40))
        rows.append(im.resize((im.width * 2, im.height * 2), Image.NEAREST).convert('RGB'))
    out = Image.new('RGB', (rows[0].width, sum(r.height + 4 for r in rows)), (10, 10, 10))
    y = 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.height + 4
    out.save(BK.REVIEW / '自检_打碎_逐帧.png')
    print('ok')


if __name__ == '__main__':
    main()
