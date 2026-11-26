"""骑士 v2（Jacky 的 Tripo 模型，Mixamo 骨架）在 Blender 里渲染：按游戏大小出 8 个朝向 + 绑骨测试姿势。

    "E:/Blender/blender.exe" -b --factory-startup -P tools/knight_v2_render.py -- \
        --model raw/art/3d/knight_v2/knight_v2_tripo_rigged.glb --out <文件夹> [--poses]

- 游戏大小：每帧 68×68 美术像素，站姿人高 TARGET_H 格，脚底落在 FEET_ROW 行（和现在的骑士帧一样）。
  按 SS 倍（默认 4）渲染、每个小格只取一次样，后处理把 SS×SS 小格平均成一个美术像素
  （直接按 68 渲染时贴图里的铆钉、条纹会变成满身噪点，2026-11-26 实测）。
- 每个朝向出两张：color（贴图 × 两级明暗）和 depth（离相机多远，16 位灰度，后处理画内线用）。
- --poses：另外按 320 像素出几个测试姿势（正面偏右、背面偏左两个角度），并把骨骼的 2D 位置写进 bones.json，
  后处理脚本把骨骼画在图上，看绑骨有没有歪、弯膝弯腰时网格有没有被扯坏。
后处理和拼检查图：tools/knight_v2_sheet.py。
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

R = math.radians
ELEV = 30.0            # 俯视角，和以前的 3D 渲染脚本一致
FRAME = 68             # 游戏里骑士每帧画布（美术像素）
TARGET_H = 46          # 站姿人高（美术像素）
FEET_ROW = 51          # 脚底在这一行的下沿：最低的实心格在第 50 行、描边在 51 行。游戏里骑士帧的落地点 origin y = 0.75 → 第 51 行，
                       # 旧滑行 / 前探帧最低一行在 47–54（2026-11-26 量）
DEPTH_NEAR, DEPTH_FAR = 9.0, 11.0   # 深度图映射范围（相机离脚底 10 个单位）
SUN_DIR = (0.55, 0.45, -0.72)       # 光从画面左上来

# 游戏的 8 个朝向 → 模型绕 Z 转多少度（模型正面朝 −Y = 画面下方 = 南）
DIRS = [('east', 90), ('south_east', 45), ('south', 0), ('south_west', -45),
        ('west', -90), ('north_west', -135), ('north', 180), ('north_east', 135)]

# 测试姿势：骨骼名 → 局部欧拉角（度）。只用来看绑骨，不是正式动作。
# 这套骨架（glTF 导入后）各骨骼：绕局部 Z 转 = 前后摆（正 = 往后），绕 Y = 自转（扭），绕 X = 左右摆
POSES = {
    'rest': {},
    'crouch': {   # 滑行压低：弯膝、弯腰前倾、两臂往后
        'mixamorig:LeftUpLeg': (0, 0, -55), 'mixamorig:RightUpLeg': (0, 0, -55),
        'mixamorig:LeftLeg': (0, 0, 80), 'mixamorig:RightLeg': (0, 0, 80),
        'mixamorig:Spine': (0, 0, -20), 'mixamorig:Spine1': (0, 0, -12),
        'mixamorig:LeftArm': (0, 0, 35), 'mixamorig:RightArm': (0, 0, 35),
    },
    'reach': {    # 两臂往前抬、上身扭、头转：看肩膀和腰的权重
        'mixamorig:LeftArm': (0, 0, -70), 'mixamorig:RightArm': (0, 0, -70),
        'mixamorig:LeftForeArm': (0, 0, -40), 'mixamorig:RightForeArm': (0, 0, -40),
        'mixamorig:Spine1': (0, 25, 0), 'mixamorig:Spine2': (0, 15, 0), 'mixamorig:Head': (0, 35, 0),
    },
    'stride': {   # 大跨步：一条腿前一条腿后，看裆部和背后
        'mixamorig:LeftUpLeg': (0, 0, -50), 'mixamorig:LeftLeg': (0, 0, 40),
        'mixamorig:RightUpLeg': (0, 0, 35), 'mixamorig:RightLeg': (0, 0, 50),
        'mixamorig:Spine': (0, 0, -10),
        'mixamorig:LeftArm': (0, 0, 40), 'mixamorig:RightArm': (0, 0, -40),
    },
}


def setup_scene():
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    try:
        sc.eevee.taa_render_samples = 1      # 不抗锯齿：一格只取一次样
    except AttributeError:
        pass
    sc.render.filter_size = 0.0
    sc.render.film_transparent = True
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    world = bpy.data.worlds.new('w')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[1].default_value = 0.0
    sc.world = world
    cam_d = bpy.data.cameras.new('cam')
    cam_d.type = 'ORTHO'
    cam = bpy.data.objects.new('cam', cam_d)
    sc.collection.objects.link(cam)
    el = R(ELEV)
    fwd = Vector((0, math.cos(el), -math.sin(el)))      # 相机朝向：往 +Y、往下
    cam.rotation_euler = fwd.to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    sun_d = bpy.data.lights.new('sun', 'SUN')
    sun_d.energy = math.pi
    try:
        sun_d.use_shadow = False
    except AttributeError:
        pass
    sun = bpy.data.objects.new('sun', sun_d)
    sc.collection.objects.link(sun)
    sun.rotation_euler = Vector(SUN_DIR).to_track_quat('-Z', 'Y').to_euler()
    return sc, cam, fwd


def find_base_image(mat):
    if not mat or not mat.use_nodes:
        return None
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            link = n.inputs['Base Color'].links
            if link and link[0].from_node.type == 'TEX_IMAGE':
                return link[0].from_node.image
    for n in mat.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            return n.image
    return None


def toon_mat(image, shade=0.62, edge=0.30):
    """贴图底色 × 两级明暗（背光面乘 shade），当自发光输出"""
    m = bpy.data.materials.new('toon')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = image
    diff = nt.nodes.new('ShaderNodeBsdfDiffuse')
    s2r = nt.nodes.new('ShaderNodeShaderToRGB')
    nt.links.new(diff.outputs[0], s2r.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (shade, shade, shade, 1)
    ramp.color_ramp.elements[1].position = edge
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(s2r.outputs[0], ramp.inputs[0])
    mul = nt.nodes.new('ShaderNodeMix')
    mul.data_type = 'RGBA'
    mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1.0
    nt.links.new(tex.outputs['Color'], mul.inputs[6])
    nt.links.new(ramp.outputs[0], mul.inputs[7])
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(mul.outputs[2], em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs[0])
    return m


def depth_mat():
    m = bpy.data.materials.new('depth')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    cd = nt.nodes.new('ShaderNodeCameraData')
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = DEPTH_NEAR
    mr.inputs['From Max'].default_value = DEPTH_FAR
    nt.links.new(cd.outputs['View Z Depth'], mr.inputs['Value'])
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(mr.outputs['Result'], em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs[0])
    return m


def cam_space(cam, pts):
    inv = cam.matrix_world.inverted()
    return [inv @ p for p in pts]


def mesh_points(meshes):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        pts += [mw @ v.co for v in me.vertices]
        ev.to_mesh_clear()
    return pts


def head_flags(meshes):
    """每个顶点是不是头上的（权重最大的骨头是 Head / HeadTop_End）；顺序和 mesh_points 一致"""
    flags = []
    for o in meshes:
        gname = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            best = max(v.groups, key=lambda g: g.weight, default=None)
            flags.append(best is not None and gname[best.group].startswith('mixamorig:Head'))
    return flags


def place_camera(cam, fwd, ortho, res, feet_row):
    """脚底（世界原点）落在 feet_row 行的下沿、画面水平正中"""
    cam.data.ortho_scale = ortho
    px = ortho / res
    up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
    target = -up * ((res / 2 - feet_row) * px)
    cam.location = target - fwd * 10.0


def render(sc, path, raw=False, depth16=False):
    sc.view_settings.view_transform = 'Raw' if raw else 'Standard'
    sc.render.image_settings.color_mode = 'BW' if depth16 else 'RGBA'   # 深度图存 16 位灰度，PIL 能按 16 位读
    sc.render.image_settings.color_depth = '16' if depth16 else '8'
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def prepare(model, tex=None, head_scale=1.0, flat=False):
    """建场景、导入模型、换卡通材质、放大头；返回渲染要用的东西（动作脚本 knight_v2_anim.py 也用这个）"""
    sc, cam, fwd = setup_scene()
    bpy.ops.import_scene.gltf(filepath=str(Path(model).resolve()))
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.polygons) < 200]:
        bpy.data.objects.remove(o, do_unlink=True)   # glTF 导入器给骨骼建的显示小球
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    root = bpy.data.objects.new('root', None)
    sc.collection.objects.link(root)
    for o in [o for o in bpy.data.objects if o.parent is None and o not in (root, cam) and o.type in ('MESH', 'ARMATURE', 'EMPTY')]:
        mw = o.matrix_world.copy()
        o.parent = root
        o.matrix_parent_inverse.identity()
        o.matrix_world = mw
    bpy.context.view_layer.update()

    toon, dep = {}, depth_mat()
    for o in meshes:
        for slot in o.material_slots:
            img = find_base_image(slot.material)
            if tex:
                img = bpy.data.images.load(str(Path(tex).resolve()), check_existing=True)
            key = img.name if img else '_none'
            if key not in toon:
                toon[key] = toon_mat(img, shade=1.0) if flat else toon_mat(img)
            slot.material = toon[key]
    toon_slots = {o.name: [s.material for s in o.material_slots] for o in meshes}

    def use(kind):
        for o in meshes:
            for i, s in enumerate(o.material_slots):
                s.material = dep if kind == 'depth' else toon_slots[o.name][i]

    head = arm.pose.bones['mixamorig:Head']
    head.scale = (head_scale, head_scale, head_scale)
    return {'sc': sc, 'cam': cam, 'fwd': fwd, 'meshes': meshes, 'arm': arm, 'root': root, 'use': use, 'head': head}


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--poses', action='store_true')
    ap.add_argument('--ss', type=int, default=4, help='超采样倍数：每个美术像素渲染成 ss×ss 个小格')
    ap.add_argument('--head', type=float, default=1.0, help='头（连头发、面具）放大倍数；整个人的高度仍按 TARGET_H 缩')
    ap.add_argument('--flat', action='store_true', help='不打光，直接输出贴图颜色（配 UV 块编号贴图用：看画面上每格是哪一块）')
    ap.add_argument('--tex', help='换一张底色贴图（同一套 UV，比如分区重配色后的）；不给就用模型自带的')
    a = ap.parse_args(argv)
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    c = prepare(a.model, a.tex, a.head, a.flat)
    sc, cam, fwd, meshes, arm, root, use, head = (c[k] for k in ('sc', 'cam', 'fwd', 'meshes', 'arm', 'root', 'use', 'head'))

    # 比例按站姿朝南量：人在画面里的竖向跨度 = TARGET_H 格
    root.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    cs = cam_space(cam, mesh_points(meshes))
    span = max(p.y for p in cs) - min(p.y for p in cs)
    ortho = span * FRAME / TARGET_H
    meta = {'frame': FRAME, 'target_h': TARGET_H, 'feet_row': FEET_ROW, 'ortho': ortho, 'elev': ELEV}
    hp = [p for p, f in zip(cs, head_flags(meshes)) if f]
    to_px = FRAME / ortho
    meta['head_px'] = [round((max(p.y for p in hp) - min(p.y for p in hp)) * to_px, 1),
                       round((max(p.x for p in hp) - min(p.x for p in hp)) * to_px, 1)]   # 朝南站姿：头（连头发）高、宽，单位美术像素
    print('ORTHO', ortho, 'HEAD_PX', meta['head_px'], 'OF', TARGET_H)

    place_camera(cam, fwd, ortho, FRAME * a.ss, FEET_ROW * a.ss)
    sc.render.resolution_x = sc.render.resolution_y = FRAME * a.ss
    meta['ss'] = a.ss
    for name, yaw in DIRS:
        root.rotation_euler = (0, 0, R(yaw))
        use('toon')
        render(sc, out / f'{name}_color.png')
        use('depth')
        render(sc, out / f'{name}_depth.png', raw=True, depth16=True)

    if a.poses:
        res = 320
        p_ortho = span * res / (res * 0.80) * 1.15
        place_camera(cam, fwd, p_ortho, res, int(res * 0.90))
        sc.render.resolution_x = sc.render.resolution_y = res
        try:
            sc.eevee.taa_render_samples = 8
        except AttributeError:
            pass
        sc.render.filter_size = 1.5
        use('toon')
        bones = {}
        for pname, pose in POSES.items():
            for pb in arm.pose.bones:
                pb.rotation_mode = 'XYZ'
                pb.rotation_euler = (0, 0, 0)
                pb.location = (0, 0, 0)
            head.scale = (a.head, a.head, a.head)
            for bn, rot in pose.items():
                pb = arm.pose.bones[bn]
                pb.rotation_euler = tuple(R(v) for v in rot)
            for vname, yaw in (('se', 45), ('nw', -135), ('e', 90)):
                root.rotation_euler = (0, 0, R(yaw))
                bpy.context.view_layer.update()
                render(sc, out / f'pose_{pname}_{vname}.png')
                segs = []
                inv = cam.matrix_world.inverted()
                for pb in arm.pose.bones:
                    if any(k in pb.name for k in ('Hand', 'Toe_End', 'HeadTop')) and not pb.name.endswith('Hand'):
                        continue
                    h = inv @ (arm.matrix_world @ pb.head)
                    t = inv @ (arm.matrix_world @ pb.tail)
                    f = lambda p: (res / 2 + p.x / p_ortho * res, res / 2 - p.y / p_ortho * res)
                    segs.append([pb.name, f(h), f(t)])
                bones[f'{pname}_{vname}'] = segs
        meta['pose_res'] = res
        (out / 'bones.json').write_text(json.dumps(bones), encoding='utf-8')
    (out / 'meta.json').write_text(json.dumps(meta), encoding='utf-8')
    print('DONE', flush=True)


if __name__ == '__main__':
    main()
