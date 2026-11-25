"""
把骑士用到的全部精灵图逐帧排成一份高清 PDF（每套动作一页，8 个方向各一行，每帧放大 ZOOM 倍、最近邻不糊）。
给 Jacky 检查缺块用。底色是浅灰棋盘格，透明的地方一眼能看出来。
用法：python tools/knight_sheet_pdf.py [输出.pdf]
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ZOOM = 5
DIRS = ['east', 'south_east', 'south', 'south_west', 'west', 'north_west', 'north', 'north_east']
# 游戏里在用的几套（knight_px_run_* 是更早的旧图，代码只在没有滑行图时才用，不放）
SETS = [
    ('knight_px_glide_', '滑行静止 glide'),
    ('knight_px_skate_', '滑行 skate（1–2 档）'),
    ('knight_px_sprint_', '前探 sprint（3 档）'),
    ('knight_px_dash_', '冲刺 dash（4–5 档）'),
    ('knight_px_bank_l_', '压弯 左 bank_l'),
    ('knight_px_bank_r_', '压弯 右 bank_r'),
    ('knight_px_drift_l_', '甩尾 左 drift_l'),
    ('knight_px_drift_r_', '甩尾 右 drift_r'),
    ('knight_px_shift_up1_', '换挡过渡 滑行→前探 shift_up1'),
    ('knight_px_shift_up2_', '换挡过渡 前探→冲刺 shift_up2'),
    ('knight_px_shift_down_', '换挡过渡 降回滑行 shift_down'),
    ('knight_px_slash_', '挥刀 slash'),
    ('knight_px_death_', '倒地 death'),
]
SINGLES = [('knight_px_standup', '开场起身 standup（朝北）')]


def font(size: int) -> ImageFont.ImageFont:
    for f in ['C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf', 'C:/Windows/Fonts/arial.ttf']:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def frames_of(entry: dict) -> list[Image.Image]:
    img = Image.open(ROOT / 'public/assets' / entry['path']).convert('RGBA')
    fw = entry.get('frameWidth', img.width)
    fh = entry.get('frameHeight', img.height)
    n = entry.get('frames') or (img.width // fw) * (img.height // fh)
    cols = img.width // fw
    out = []
    for i in range(n):
        x, y = (i % cols) * fw, (i // cols) * fh
        out.append(img.crop((x, y, x + fw, y + fh)))
    return out


def checker(w: int, h: int, cell: int = 10) -> Image.Image:
    bg = Image.new('RGBA', (w, h), (225, 225, 225, 255))
    d = ImageDraw.Draw(bg)
    for yy in range(0, h, cell):
        for xx in range(0, w, cell):
            if (xx // cell + yy // cell) % 2:
                d.rectangle([xx, yy, xx + cell - 1, yy + cell - 1], fill=(200, 200, 200, 255))
    return bg


def page(title: str, rows: list[tuple[str, list[Image.Image]]]) -> Image.Image:
    f_title, f_lab, f_idx = font(40), font(24), font(16)
    fw = max(fr.width for _, frs in rows for fr in frs) * ZOOM
    fh = max(fr.height for _, frs in rows for fr in frs) * ZOOM
    ncol = max(len(frs) for _, frs in rows)
    label_w, gap, head = 190, 8, 90
    W = label_w + ncol * (fw + gap) + 20
    H = head + len(rows) * (fh + gap + 22) + 20
    pg = Image.new('RGB', (W, H), (255, 255, 255))
    d = ImageDraw.Draw(pg)
    d.text((20, 20), title, fill=(20, 20, 20), font=f_title)
    y = head
    for name, frs in rows:
        d.text((20, y + fh // 2 - 12), name, fill=(40, 40, 40), font=f_lab)
        for i, fr in enumerate(frs):
            x = label_w + i * (fw + gap)
            cell = checker(fw, fh)
            big = fr.resize((fr.width * ZOOM, fr.height * ZOOM), Image.NEAREST)
            cell.alpha_composite(big, ((fw - big.width) // 2, (fh - big.height) // 2))
            pg.paste(cell.convert('RGB'), (x, y))
            d.text((x + 4, y + fh + 2), f'#{i}', fill=(90, 90, 90), font=f_idx)
        y += fh + gap + 22
    return pg


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'docs/调研/骑士动作/骑士全部精灵图.pdf'
    m = json.loads((ROOT / 'public/assets/manifest.art.json').read_text(encoding='utf-8'))
    items = m if isinstance(m, list) else (m.get('entries') or m.get('assets') or m)
    by_id = {e['id']: e for e in (items.values() if isinstance(items, dict) else items)}
    pages = []
    for prefix, title in SETS:
        rows = [(d, frames_of(by_id[prefix + d])) for d in DIRS if prefix + d in by_id]
        if rows:
            pages.append(page(f'{title}    {len(rows)} 个方向 × {max(len(r[1]) for r in rows)} 帧    放大 {ZOOM} 倍', rows))
    for sid, title in SINGLES:
        if sid in by_id:
            pages.append(page(f'{title}    放大 {ZOOM} 倍', [('north', frames_of(by_id[sid]))]))
    out.parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(out, save_all=True, append_images=pages[1:], resolution=150)
    print(out, len(pages), 'pages')


if __name__ == '__main__':
    main()
