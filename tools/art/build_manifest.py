"""按 raw/art/_processed.json 生成 public/assets/manifest.art.json，并核对每个文件的尺寸。

    python tools/art/build_manifest.py

第一批全部是样张（status = sample）。编号规则见 docs/规范/资产交接.md。
显示缩放 = displayHeight ÷ 帧高，所以 displayHeight 一律写「画布高 ÷ 2」，保证源图 = 显示 ×2。
"""
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
META = ROOT / 'raw' / 'art' / '_processed.json'

# 编号 → (处理记录里的键, 备注)
ENTRIES = [
    ('knight_run', 'knight_run', '骑士方案 A 的 6 帧跑步条，朝右。4/5/6 帧基本是 1/2/3 帧的重复。胸口核心是白色，着色用 knight_run_core'),
    ('knight_run_core', 'knight_run:core', '只有动力核心白圆片，帧和 knight_run 一一对应。盖在骑士上面、setTint 成热量色即可'),
    ('knight_pose_a', 'knight_pose_a', '骑士候选 A「重装活塞」关键姿势，朝右。等 Jacky 选定后只留一个'),
    ('knight_pose_a_core', 'knight_pose_a:core', '候选 A 的核心蒙版'),
    ('knight_pose_b', 'knight_pose_b', '骑士候选 B「竞速」关键姿势，朝右'),
    ('knight_pose_b_core', 'knight_pose_b:core', '候选 B 的核心蒙版'),
    ('knight_pose_c', 'knight_pose_c', '骑士候选 C「变速箱」关键姿势，朝右'),
    ('knight_pose_c_core', 'knight_pose_c:core', '候选 C 的核心蒙版'),
    ('enemy_cog_rat', 'enemy_cog_rat', '齿轮鼠，单帧，朝右。走动靠代码弹跳'),
    ('enemy_rivet_goblin', 'enemy_rivet_goblin', '铆钉哥布林，单帧，朝右。走动靠代码弹跳 + 左右摇摆'),
    ('tile_ground_stone', 'tile_ground_stone', '一块里有 2×2 四块石板（其中一块是铁板 + 铜管），四边都是石板缝，可直接 tileSprite 平铺'),
    ('tile_ground_slab_a', 'tile_ground_slab_a', '单块石板，可与 slab_b / slab_c / plate_pipe 随机混铺（纯石板可以随机转 90°）'),
    ('tile_ground_slab_b', 'tile_ground_slab_b', '单块石板'),
    ('tile_ground_slab_c', 'tile_ground_slab_c', '单块石板'),
    ('tile_ground_plate_pipe', 'tile_ground_plate_pipe', '铁板 + 铜管，建议只占 5–8%'),
    ('vfx_slash_sweep', 'vfx_slash_sweep', '横扫刀光 4 帧，播一遍不循环。朝右（0°），原点 = 扇形圆心（骑士位置），按攻击方向旋转。白 + 浅灰，可 setTint 染色。按半径 115、150° 画'),
    ('vfx_slash_sweep_key', 'vfx_slash_sweep_key', '横扫刀光单张关键帧（带碎片），版式同上。想用代码做缩放淡出时用这张'),
]


def main():
    meta = json.loads(META.read_text(encoding='utf8'))
    assets, problems = [], []
    for aid, key, note in ENTRIES:
        base, _, sub = key.partition(':')
        m = meta[base]
        if sub == 'core':
            path = m['core_path'] if 'core_path' in m else m['core']['path']
        else:
            path = m['path']
        f = ASSETS / path
        if not f.exists():
            problems.append(f'{aid}: 文件不存在 {path}')
            continue
        w, h = Image.open(f).size
        e = dict(id=aid)
        if 'frames' in m:
            fw, fh, n = m['frameWidth'], m['frameHeight'], m['frames']
            if (w, h) != (fw * n, fh):
                problems.append(f'{aid}: 图 {w}x{h} ≠ {n} 帧 × {fw}x{fh}')
            e.update(type='spritesheet', path=path, frameWidth=fw, frameHeight=fh, frames=n, fps=m['fps'])
        else:
            e.update(type='image', path=path)
            fh = h
        if fh % 2:
            problems.append(f'{aid}: 高度 {fh} 不是偶数')
        e['displayHeight'] = fh // 2
        if 'origin' in m:
            e['origin'] = m['origin']
        e['status'] = 'sample'
        e['note'] = note
        assets.append(e)
    ids = [a['id'] for a in assets]
    if len(ids) != len(set(ids)):
        problems.append('编号有重复')
    if problems:
        sys.exit('manifest 没写，先解决：\n' + '\n'.join(problems))
    out = ASSETS / 'manifest.art.json'
    lines = ['{', '  "version": 1,', '  "assets": [']
    lines += ['    ' + json.dumps(a, ensure_ascii=False) + (',' if i < len(assets) - 1 else '') for i, a in enumerate(assets)]
    lines += ['  ]', '}', '']
    out.write_text('\n'.join(lines), encoding='utf8')
    json.loads(out.read_text(encoding='utf8'))
    print(f'写了 {len(assets)} 条 → {out.relative_to(ROOT)}')
    for a in assets:
        print(f'  {a["id"]:26s} {a["type"]:11s} {a["path"]:38s} 显示高 {a["displayHeight"]}')


if __name__ == '__main__':
    main()
