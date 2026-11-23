"""把 PixelLab 下载下来的一个动作导出成游戏用的精灵条：每个朝向一张横条，原生像素（不放大）。

    python tools/art/pixellab_export.py <角色目录> <动作文件夹名> <编号前缀> [帧边长] [脚底行]

例：python tools/art/pixellab_export.py raw/art/pixellab/knight_t1/base run_text__5a1a5df3 knight_px_run
    → public/assets/art/characters/px/knight_px_run_<朝向>.png（8 张）
    并打印 8 条 manifest 条目（JSON），由 build 步骤写进 manifest.art.json。

对齐规则：
- PixelLab 每个朝向的帧画布可能不一样大（88 或 92），统一放进 帧边长×帧边长（默认 96）的格子，水平居中。
- 竖直方向按脚底对齐：每个朝向取所有帧里最低的那一行，放到「脚底行」（默认 84），所以 origin 的 y = 脚底行 / 帧边长。
- 不缩放、不改色：像素原样搬过去。
只读本地文件，不联网、不花次数。
"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab_sheet as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUTDIR = ROOT / 'public' / 'assets' / 'art' / 'characters' / 'px'


def export(cdir, folder, prefix, cell=96, base=84, fps=12, scale=2, note=''):
    fr = S.anim_frames(cdir, folder)
    if len(fr) != 8:
        raise SystemExit(f'{folder} 只有 {len(fr)} 个朝向')
    OUTDIR.mkdir(parents=True, exist_ok=True)
    entries = []
    for d in S.DIRS8:
        frames = fr[d]
        c_w, c_h = frames[0].size
        feet = max(S.bbox_of(f)[3] for f in frames)
        tops = min(S.bbox_of(f)[1] for f in frames)
        dx = (cell - c_w) // 2
        dy = base - feet
        if tops + dy < 0 or dx < 0:
            raise SystemExit(f'{d}：格子 {cell} 放不下（画布 {c_w}×{c_h}，最高 {tops}，脚底 {feet}）')
        strip = Image.new('RGBA', (cell * len(frames), cell), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            strip.paste(f, (i * cell + dx, dy), f)
        name = f'{prefix}_{d.replace("-", "_")}'
        strip.save(OUTDIR / f'{name}.png', optimize=True)
        entries.append({
            'id': name, 'type': 'spritesheet', 'path': f'art/characters/px/{name}.png',
            'frameWidth': cell, 'frameHeight': cell, 'frames': len(frames), 'fps': fps,
            'displayHeight': cell * scale, 'origin': [0.5, round(base / cell, 4)],
            'pixelArt': True, 'status': 'sample',
            'note': f'朝向 {d}。' + note,
        })
    return entries


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    cell = int(sys.argv[4]) if len(sys.argv) > 4 else 96
    base = int(sys.argv[5]) if len(sys.argv) > 5 else 84
    for e in export(sys.argv[1], sys.argv[2], sys.argv[3], cell, base):
        print(json.dumps(e, ensure_ascii=False))
