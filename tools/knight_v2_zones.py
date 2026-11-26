"""骑士 v2：导出「每个三角面属于身体哪一块」，给 tools/knight_v2_recolor.py 按部位重新配色用。

    "E:/Blender/blender.exe" -b --factory-startup -P tools/knight_v2_zones.py -- <模型.glb> <输出.json>

每个三角面记三样：
- 部位：按顶点权重加起来最大的骨头归类（头 / 躯干 / 手臂 / 手 / 腿 / 脚）
- UV 块编号：贴图上连在一起的一块（头发一缕一块、面具一块……），重配色时按块判断是头发还是面具
- 三个角的 UV 坐标
"""
import json
import sys

import bpy
from bpy_extras import mesh_utils

REGIONS = ['head', 'torso', 'arm', 'hand', 'leg', 'foot']


def region_of(bone):
    b = bone.replace('mixamorig:', '')
    if b.startswith('Head'):
        return 0
    if 'Hand' in b or any(f in b for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky')):
        return 3
    if 'Arm' in b:
        return 2
    if 'UpLeg' in b or b.endswith('Leg'):
        return 4
    if 'Foot' in b or 'Toe' in b:
        return 5
    return 1


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    model, out = argv[0], argv[1]
    bpy.ops.import_scene.gltf(filepath=model)
    tris = []
    island_base = 0
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.polygons) >= 200]:
        me = o.data
        me.calc_loop_triangles()
        gname = {g.index: g.name for g in o.vertex_groups}
        vreg = []
        for v in me.vertices:
            acc = [0.0] * len(REGIONS)
            for g in v.groups:
                acc[region_of(gname[g.group])] += g.weight
            vreg.append(acc)
        poly_island = {}
        islands = mesh_utils.mesh_linked_uv_islands(me)
        for k, polys in enumerate(islands):
            for p in polys:
                poly_island[p] = island_base + k
        island_base += len(islands)
        uv = me.uv_layers.active.data
        for t in me.loop_triangles:
            acc = [sum(vreg[vi][r] for vi in t.vertices) for r in range(len(REGIONS))]
            r = max(range(len(REGIONS)), key=lambda k: acc[k])
            tris.append([r, poly_island[t.polygon_index]] + [c for li in t.loops for c in uv[li].uv])
    with open(out, 'w', encoding='utf-8') as f:
        json.dump({'regions': REGIONS, 'islands': island_base, 'tris': tris}, f)
    print('TRIS', len(tris), 'ISLANDS', island_base)


main()
