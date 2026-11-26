"""骑士 v2 动作：按 tools/knight_v2_moves.py 里写的关键姿势逐帧摆骨骼，每帧渲染 8 个朝向（游戏大小，后处理同静态图）。

    "E:/Blender/blender.exe" -b --factory-startup -P tools/knight_v2_anim.py -- \\
        --model raw/art/3d/knight_v2/knight_v2_tripo_rigged.glb --tex <分区配色贴图> --head 2.1 \\
        --anim skate --out <文件夹> [--dirs east,south] [--preview] [--probe "骨骼=x,y,z;骨骼=x,y,z|下一个姿势"]

- 输出 <out>/<朝向>/<帧号>_color.png、_depth.png（ss 倍大，后处理 tools/knight_v2_sheet.py 的 pixelate_anim 缩成 68×68）。
- 比例和静态检查图一样：按站姿朝南的人高定相机大小，所有动作、所有帧共用，人不会忽大忽小。
- 落地：每帧摆完姿势后，把整个人往下挪到最低的顶点贴地（脚底 / 轮子永远踩在 FEET_ROW）。
- --preview：不出游戏帧，只按 320 像素出东、东南两个角度的大图，看动作对不对。
- --probe：不用动作表，直接摆命令行给的姿势（试骨骼轴向用）。
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import knight_v2_render as KR   # noqa: E402
import knight_v2_moves as MV    # noqa: E402

R = math.radians


def apply_pose(arm, head, head_scale, pose):
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
    head.scale = (head_scale, head_scale, head_scale)
    for bn, rot in pose.items():
        arm.pose.bones[bn].rotation_euler = tuple(R(v) for v in rot)


def ground(root, meshes):
    root.location = (0, 0, 0)
    bpy.context.view_layer.update()
    low = min(p.z for p in KR.mesh_points(meshes))
    root.location = (0, 0, -low)
    bpy.context.view_layer.update()


def parse_probe(text):
    poses = []
    for chunk in text.split('|'):
        pose = {}
        for item in filter(None, chunk.split(';')):
            bn, v = item.split('=')
            bn = bn if bn.startswith('mixamorig:') else 'mixamorig:' + bn
            pose[bn] = tuple(float(x) for x in v.split(','))
        poses.append(pose)
    return poses


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--tex')
    ap.add_argument('--head', type=float, default=1.0)
    ap.add_argument('--ss', type=int, default=4)
    ap.add_argument('--anim')
    ap.add_argument('--dirs', help='只出这些朝向（逗号分开），默认 8 个')
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--probe')
    a = ap.parse_args(argv)
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    c = KR.prepare(a.model, a.tex, a.head)
    sc, cam, fwd, meshes, arm, root, use, head = (c[k] for k in ('sc', 'cam', 'fwd', 'meshes', 'arm', 'root', 'use', 'head'))

    # 相机大小：站姿朝南的人高 = TARGET_H（和 knight_v2_render.py 一样）
    root.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    cs = KR.cam_space(cam, KR.mesh_points(meshes))
    span = max(p.y for p in cs) - min(p.y for p in cs)
    ortho = span * KR.FRAME / KR.TARGET_H

    if a.probe:
        poses, name, fps, loop = parse_probe(a.probe), 'probe', 0, False
    else:
        mv = MV.MOVES[a.anim]
        poses = [mv['pose'](i / mv['frames'] if mv['loop'] else i / max(1, mv['frames'] - 1)) for i in range(mv['frames'])]
        name, fps, loop = a.anim, mv['fps'], mv['loop']

    dirs = [d for d in KR.DIRS if not a.dirs or d[0] in a.dirs.split(',')]
    if a.preview or a.probe:
        res = 320
        KR.place_camera(cam, fwd, ortho, res, int(res * KR.FEET_ROW / KR.FRAME))   # 和游戏帧同样的取景，只是更清楚
        sc.render.resolution_x = sc.render.resolution_y = res
        try:
            sc.eevee.taa_render_samples = 8
        except AttributeError:
            pass
        sc.render.filter_size = 1.5
        views = [('e', 90), ('se', 45), ('s', 0)]
        use('toon')
        for i, pose in enumerate(poses):
            apply_pose(arm, head, a.head, pose)
            ground(root, meshes)
            for vn, yaw in views:
                root.rotation_euler = (0, 0, R(yaw))
                KR.render(sc, out / f'preview_{vn}_{i:02d}.png')
        print('PREVIEW', len(poses), flush=True)
        return

    KR.place_camera(cam, fwd, ortho, KR.FRAME * a.ss, KR.FEET_ROW * a.ss)
    sc.render.resolution_x = sc.render.resolution_y = KR.FRAME * a.ss
    for i, pose in enumerate(poses):
        apply_pose(arm, head, a.head, pose)
        ground(root, meshes)
        for dn, yaw in dirs:
            root.rotation_euler = (0, 0, R(yaw))
            (out / dn).mkdir(exist_ok=True)
            use('toon')
            KR.render(sc, out / dn / f'{i:02d}_color.png')
            use('depth')
            KR.render(sc, out / dn / f'{i:02d}_depth.png', raw=True, depth16=True)
        print('FRAME', i, flush=True)
    meta = {'anim': name, 'frames': len(poses), 'fps': fps, 'loop': loop, 'frame': KR.FRAME, 'ss': a.ss,
            'feet_row': KR.FEET_ROW, 'ortho': ortho, 'head': a.head, 'dirs': [d for d, _ in dirs]}
    (out / 'meta.json').write_text(json.dumps(meta), encoding='utf-8')
    print('DONE', flush=True)


main()
