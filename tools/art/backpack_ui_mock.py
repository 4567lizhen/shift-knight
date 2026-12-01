"""背包界面样图：用做好的真素材按主线的布局（src/data/backpacks.ts 的 BACKPACK_PAGE）拼 640×360，放大 2 倍；
右边另附关卡选择左下返回键 / 右下 BACKPACK 入口的对照。字用游戏里的 m5x7 / alagard 字体，只是示意，游戏里由代码写。

    python tools/art/backpack_ui_mock.py   → review/美术样张/背包界面/背包界面_正式素材样图.png
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'public' / 'assets'
PX = A / 'art' / 'ui' / 'px'
MAN = {a['id']: a for a in json.loads((A / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
OUT = ROOT / 'review' / '美术样张' / '背包界面'


def img(name):
    return Image.open(PX / f'{name}.png').convert('RGBA')


def frame(eid, i):
    e = MAN[eid]
    sh = Image.open(A / e['path']).convert('RGBA')
    w, h = e['frameWidth'], e['frameHeight']
    return sh.crop((i * w, 0, i * w + w, h))


def main():
    W, H = 640, 360
    sc = Image.new('RGBA', (W, H), (14, 12, 16, 255))
    m5 = ImageFont.truetype(str(A / 'fonts' / 'm5x7.ttf'), 16)
    ala = ImageFont.truetype(str(A / 'fonts' / 'alagard.ttf'), 16)
    d = ImageDraw.Draw(sc)
    sheet = img('ui_lvl_sheet')
    sx, sy = (W - sheet.width) // 2, 44
    sc.alpha_composite(sheet, (sx, sy))
    cx0, cy0 = sx + MAN['ui_lvl_sheet']['content'][0], sy + MAN['ui_lvl_sheet']['content'][1]
    title = img('ui_lvl_title')
    tx, ty = (W - title.width) // 2, sy - 22
    sc.alpha_composite(title, (tx, ty))
    t = MAN['ui_lvl_title']['text']
    d.text((tx + t[0] + t[2] // 2, ty + t[1] + t[3] // 2), 'BACKPACKS', font=m5, fill=(240, 226, 192), anchor='mm')
    # 左边列表
    row = MAN['ui_bp_row']
    rw, rh = row['frameWidth'], row['frameHeight']
    ic, tb = row['icon'], row['text']
    entries = [('BOILER', 'EQUIPPED', 1, 'ui_bp_pack_boiler_s', (255, 210, 90)), ('BACKPACK II', 'CLEAR LEVEL 1', 2, 'ui_bp_pack_locked_s', (138, 122, 104)),
               ('', '', 2, 'ui_bp_pack_locked_s', (138, 122, 104))]
    for i, (name, state, fr, pic, col) in enumerate(entries):
        x, y = cx0, cy0 + 6 + i * (rh + 6)
        p = img(pic)
        sc.alpha_composite(p, (x + ic[0] + (ic[2] - p.width) // 2, y + ic[1] + (ic[3] - p.height) // 2))
        sc.alpha_composite(frame('ui_bp_row', fr), (x, y))
        if name:
            d.text((x + tb[0] + 4, y + tb[1] + 3), name, font=m5, fill=(240, 226, 192) if fr != 2 else (150, 136, 118))
            d.text((x + tb[0] + 4, y + tb[1] + 18), state, font=m5, fill=col)
    # 右边：大舷窗 + 名字 + 介绍 + EQUIP
    port = img('ui_bp_porthole')
    win = MAN['ui_bp_porthole']['window']
    px_, py_ = cx0 + 184 - win[0], cy0 + 6 - win[1] + 2
    big = img('ui_bp_pack_boiler')
    sc.alpha_composite(big, (px_ + win[0] + (win[2] - big.width) // 2, py_ + win[1] + (win[3] - big.height) // 2))
    sc.alpha_composite(port, (px_, py_))
    nx = px_ + port.width + 8
    d.text((nx, cy0 + 10), 'BOILER', font=ala, fill=(240, 226, 192))
    for k, line in enumerate(('Shifting up builds heat. Run hot,', 'hit harder, and blow up when', 'it overheats.')):
        d.text((nx, cy0 + 34 + k * 11), line, font=m5, fill=(230, 225, 216))
    btn = frame('ui_menu_button', 1)
    bx, by = nx, cy0 + 74
    sc.alpha_composite(btn, (bx, by))
    d.text((bx + btn.width // 2, by + btn.height // 2), 'EQUIP', font=m5, fill=(40, 24, 12), anchor='mm')
    # 下面：PACK UPGRADES
    uy = cy0 + 116
    d.text((cx0 + 184, uy), 'PACK UPGRADES', font=m5, fill=(138, 122, 104))
    slot, lamp_on, lamp_off = img('ui_bp_slot'), frame('ui_bp_lamp', 1), frame('ui_bp_lamp', 0)
    for k in range(5):
        x = cx0 + 184 + k * (slot.width + 14)
        y = uy + 16
        sc.alpha_composite(slot, (x, y))
        lit = 2 if k == 0 else 1 if k == 1 else 0
        for j in range(3):
            l = lamp_on if j < lit else lamp_off
            sc.alpha_composite(l, (x + slot.width // 2 - 19 + j * 13, y + slot.height + 2))
    back = img('ui_lvl_back')
    sc.alpha_composite(back, (6, H - 24))
    big2 = sc.resize((W * 2, H * 2), Image.NEAREST)
    # 右边对照：关卡选择左下返回键 / 右下入口（平常、悬停），放大 6 倍
    F = lambda n: ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', n)   # noqa: E731
    side = Image.new('RGBA', (430, H * 2), (22, 20, 26, 255))
    sd = ImageDraw.Draw(side)
    sd.text((16, 14), '关卡选择的两个角（放大 6 倍）', font=F(28), fill=(255, 200, 61))
    y = 70
    for lab, im in (('左下：返回键（原来的）', back), ('右下：BACKPACK 入口 平常', frame('ui_bp_entry', 0)), ('右下：BACKPACK 入口 悬停', frame('ui_bp_entry', 1))):
        sd.text((16, y), lab, font=F(22), fill=(230, 226, 214))
        bg = Image.new('RGBA', im.size, (40, 52, 32, 255))
        bg.alpha_composite(im)
        side.alpha_composite(bg.resize((im.width * 6, im.height * 6), Image.NEAREST), (16, y + 34))
        y += im.height * 6 + 60
    out = Image.new('RGB', (W * 2 + side.width + 24, H * 2 + 150), (22, 20, 26))
    od = ImageDraw.Draw(out)
    od.text((16, 12), '背包界面：A 舷窗铭牌，正式素材拼的样图（游戏里的大小 ×2）', font=F(40), fill=(245, 232, 200))
    od.text((16, 62), '钢板、标题牌、返回键、EQUIP 按钮是原来的；新的：左边行框（平常 / 选中 / 没解锁）、大舷窗、锅炉大小图、没解锁剪影、升级槽 + 等级灯、右下入口按钮。', font=F(22), fill=(180, 176, 168))
    od.text((16, 92), '字只是示意（游戏里由代码写）；升级槽下面那三颗灯怎么摆、几颗，由代码按升级定。', font=F(22), fill=(180, 176, 168))
    out.paste(big2.convert('RGB'), (12, 130))
    out.paste(side.convert('RGB'), (W * 2 + 24, 130))
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / '背包界面_正式素材样图.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
