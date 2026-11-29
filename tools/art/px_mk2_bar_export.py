"""MK II 专属血条导出：raw/art/pixellab/production/mk2/bar/ → public/assets/art/bosses/mk2/mk2_bar_*.png，登记 manifest。

    python tools/art/px_mk2_bar_export.py

挑定的（px_mk2_bar.py 出的，全是 PixelLab 画的；代码只拼、不画）：
  框（双足）  walker_9724 的铜箍偏右，把铜箍那一截（x 128~175）换成 clamp_gone_9761（只在那一截上改「去掉铜箍」，两头爪子不动）
  框（驾驶舱）cockpit_noclamp_9741（9724 去掉铜箍、两头换成圆顶盖）
  框（内核）  core_9712（9724 改成烧红的框 + 左头关着绿内核的圆窗；本来就没有铜箍）
  铜箍        walker_9724 和拼好的双足框逐格比，差出来的就是铜箍（x 147~156）；游戏里按位置摆（双足一个在正中，驾驶舱三个在四分之一处）
  护甲片      plate_9753（在 48 宽的一截窗上改「整截填一块铆钉黄铜板」）、裂了 plate_broken_9773、碎了 plate_broken_9771，取窗那几行
  铭牌        name_9703（空白黄铜牌，MK II 两个字由游戏的像素字体写）
处理：描边是墨色 #1e1517（美术规范）；边上不是墨色的（内核框烧红的外沿）外面补一格；锁 forge_molten 色板；全部过 sprite_qc。
液体那两张框另出一张「前景」：窗里的暗底抠掉，游戏里液体夹在原图（空管子）和前景之间（同巨蛇血条）。
只读本地文件，不联网。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import px_export_showroom as X  # noqa: E402
import px_forge_enemies_export as FX  # noqa: E402
import px_mk2 as M  # noqa: E402
import px_palette as PAL  # noqa: E402

RAW = M.OUT / 'bar'
OUTDIR = X.ART / 'bosses' / 'mk2'
ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT.parents[2] / 'review' / '美术样张' / '锻造室' if (ROOT.parents[2] / 'review').exists() else ROOT / 'review' / '美术样张' / '锻造室'
KIND = 'forge_molten'
WINDOW = {'walker': (22, 11, 212, 18), 'cockpit': (22, 11, 212, 18), 'core': (41, 11, 179, 18)}   # 窗：左、上、宽、高（框图像素）
CLAMP_COLS = (146, 158)     # 铜箍在 walker_9724 里的那几列（量过：147~156）；再宽会把重出那截里稍微变了的绿灯也当成铜箍
PLATE_ROWS = (11, 29)       # 护甲片取 48 宽那截里窗的那几行
KEY_LUM = 45                # 前景：窗里亮度低于这个的（暗底）抠掉


def load(name):
    return Image.open(RAW / f'{name}.png').convert('RGBA')


def finish(im, light=30):
    """边上不是墨色的外面补一格墨（不填洞、不封洞），锁色板"""
    return PAL.snap(FX.outline_light_edges(im, light=light), KIND)


def lum(a):
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def trim(im):
    bb = im.getbbox()
    return im.crop(bb), bb


def main():
    out, layout = {}, {}
    # 框
    walker = load('walker_9724')
    spliced = walker.copy()
    spliced.paste(load('clamp_gone_9761'), (128, 0))
    frames = {'walker': spliced, 'cockpit': load('cockpit_noclamp_9741'), 'core': load('core_9712')}
    for k, im in frames.items():
        out[f'mk2_bar_{k}'] = finish(im)
    # 铜箍：原图和拼好的框比
    a, b = np.asarray(walker).astype(int), np.asarray(spliced).astype(int)
    diff = (np.abs(a - b).sum(-1) > 60)
    diff[:, :CLAMP_COLS[0]] = False
    diff[:, CLAMP_COLS[1]:] = False
    clamp = np.zeros_like(np.asarray(walker))
    clamp[diff] = np.asarray(walker)[diff]
    cim, cbb = trim(Image.fromarray(clamp, 'RGBA'))
    out['mk2_bar_clamp'] = finish(cim)
    layout['clamp'] = {'w': cim.width, 'h': cim.height, 'top': cbb[1]}
    # 护甲片：三种（完好、裂、碎）一条
    tiles = [load(n).crop((0, PLATE_ROWS[0], 48, PLATE_ROWS[1])) for n in ('plate_9753', 'plate_broken_9773', 'plate_broken_9771')]
    strip = Image.new('RGBA', (48 * 3, PLATE_ROWS[1] - PLATE_ROWS[0]), (0, 0, 0, 0))
    for i, t in enumerate(tiles):
        strip.paste(PAL.snap(t, KIND), (48 * i, 0))
    out['mk2_bar_plate'] = strip
    # 铭牌
    nim, _ = trim(load('name_9703'))
    out['mk2_bar_name'] = finish(nim)
    layout['name'] = {'w': nim.width, 'h': nim.height}
    # 前景：窗里的暗底抠掉
    for k in ('walker', 'core'):
        f = np.asarray(out[f'mk2_bar_{k}']).copy()
        x, y, w, h = WINDOW[k]
        win = f[y:y + h, x:x + w]
        dark = (lum(win.astype(int)) < KEY_LUM) & (win[..., 3] > 0)
        win[dark, 3] = 0
        win[dark, :3] = 0
        f[y:y + h, x:x + w] = win
        out[f'mk2_bar_{k}_front'] = Image.fromarray(f, 'RGBA')
        layout[k] = {'window': WINDOW[k], 'keyed': int(dark.sum()), 'of': w * h}
    layout['cockpit'] = {'window': WINDOW['cockpit']}
    # 质检：框、铜箍、铭牌要干净（前景是框挖了窗，窗是大空当，不算小洞）
    bad = []
    for k, im in out.items():
        if k in ('mk2_bar_plate',) or k.endswith('_front'):
            continue
        if not FX.strict_ok(im):
            bad.append(k)
    if bad:
        raise SystemExit(f'没过质检：{bad}')
    OUTDIR.mkdir(parents=True, exist_ok=True)
    entries = []
    notes = {
        'mk2_bar_walker': '第二关 BOSS MK II 专属血条框·阶段一双足（两头机械爪；窗中间摆一个铜箍分成左右两半，左脚右脚各一截橙色铁水）',
        'mk2_bar_walker_front': '双足框的前景（窗里暗底抠掉），叠在铁水上面',
        'mk2_bar_cockpit': 'MK II 血条框·阶段二驾驶舱（两头圆顶盖；窗里四块护甲片，三个铜箍隔开）',
        'mk2_bar_core': 'MK II 血条框·阶段三内核（框烧红、左头圆窗关着绿内核；窗里一整条毒绿液）',
        'mk2_bar_core_front': '内核框的前景（窗里暗底抠掉），叠在绿液上面',
        'mk2_bar_clamp': 'MK II 血条的铜箍，游戏里按位置摆',
        'mk2_bar_plate': 'MK II 血条的护甲片：第 0 帧完好、第 1 帧裂了（正在打的那块掉过一半）、第 2 帧碎了',
        'mk2_bar_name': 'MK II 血条顶上的空白黄铜铭牌，字由游戏写',
    }
    for k, im in out.items():
        im.save(OUTDIR / f'{k}.png', optimize=True)
        e = {'id': k, 'type': 'image', 'path': f'art/bosses/mk2/{k}.png', 'width': im.width, 'height': im.height,
             'displayHeight': im.height * X.SCALE, 'origin': [0, 0], 'pixelArt': True, 'status': 'sample', 'note': notes[k]}
        if k == 'mk2_bar_plate':
            e.update({'type': 'spritesheet', 'frameWidth': 48, 'frameHeight': im.height, 'frames': 3})
        entries.append(e)
    X.upsert(entries)
    print(json.dumps(layout, ensure_ascii=False))
    preview(out, layout)


def preview(out, layout):
    """三种状态拼一张看（液体用平涂色块示意，游戏里是流动的 LiquidFill）"""
    S = 3
    rows = []
    name = out['mk2_bar_name']
    clamp = out['mk2_bar_clamp']
    plate = out['mk2_bar_plate']
    for k in ('walker', 'cockpit', 'core'):
        fr = out[f'mk2_bar_{k}']
        H = fr.height + name.height - 4
        im = Image.new('RGBA', (fr.width, H), (40, 36, 34, 255))
        oy = name.height - 4
        im.alpha_composite(fr, (0, oy))
        x, y, w, h = WINDOW[k]
        if k == 'walker':
            liq = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            arr = np.asarray(liq).copy()
            arr[2:h - 2, 0:w // 2 - 6] = (240, 138, 42, 255)
            arr[2:h - 2, w // 2 + 5:w // 2 + 5 + (w // 2 - 6) // 2] = (240, 138, 42, 255)
            im.alpha_composite(Image.fromarray(arr, 'RGBA'), (x, y + oy))
            im.alpha_composite(out['mk2_bar_walker_front'], (0, oy))
            cx = x + w // 2
            im.alpha_composite(clamp, (round(cx - clamp.width / 2), layout['clamp']['top'] + oy))
        elif k == 'cockpit':
            for i in range(4):
                fi = 0 if i < 2 else (1 if i == 2 else 2)
                c = x + w * (2 * i + 1) / 8
                im.alpha_composite(plate.crop((48 * fi, 0, 48 * fi + 48, plate.height)), (round(c - 24), y + oy))
            for i in range(1, 4):
                c = x + w * i / 4
                im.alpha_composite(clamp, (round(c - clamp.width / 2), layout['clamp']['top'] + oy))
        else:
            arr = np.zeros((h, w, 4), np.uint8)
            arr[2:h - 2, 0:int(w * 0.7)] = (124, 255, 79, 255)
            im.alpha_composite(Image.fromarray(arr, 'RGBA'), (x, y + oy))
            im.alpha_composite(out['mk2_bar_core_front'], (0, oy))
        im.alpha_composite(name, (round(fr.width / 2 - name.width / 2), 0))
        rows.append(im)
    W = max(r.width for r in rows) * S
    Hs = sum(r.height * S + 12 for r in rows)
    sheet = Image.new('RGBA', (W, Hs), (30, 28, 26, 255))
    y = 0
    for r in rows:
        sheet.alpha_composite(r.resize((r.width * S, r.height * S), Image.NEAREST), (0, y))
        y += r.height * S + 12
    REVIEW.mkdir(parents=True, exist_ok=True)
    sheet.save(REVIEW / 'MKII_血条_正式素材_三种状态.png')
    print('预览 →', REVIEW / 'MKII_血条_正式素材_三种状态.png')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
