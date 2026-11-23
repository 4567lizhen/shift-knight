"""把一个现成的 3D 模型（Tripo 出的 GLB / 带骨骼动画的 FBX）按骑士同一套办法渲染成 2D 帧。

    "E:/Blender/blender.exe" -b --factory-startup -P tools/art/blender/toon_from_model.py -- \
        --model raw/art/3d/xxx/model.fbx --out raw/art/3d/xxx/frames \
        [--action run] [--dirs 16] [--frames 8] [--yaw 0] [--res 512] [--inspect]

和 knight3d.py 用同一台相机（正交、俯视 30°、光在画面左上），所以后处理脚本可以通用。
- 上色：模型自带的贴图当底色，再按光照分成明暗两级（卡通），直接当自发光输出。
- 描边：整个网格外面套一层翻转法线的黑壳。
- 朝向：把模型挂到一个空物体上绕 Z 轴转。--yaw 用来把模型的正面对到 +X。
- 动画：--action 按名字找骨骼动画，沿一个循环均匀取 --frames 帧。
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

R = math.radians
RES, ORTHO, ELEV, TARGET_Z = 512, 2.9, 30.0, 0.88     # 和 knight3d.py 一致
HEIGHT = 1.78                                          # 归一化后的人物身高（世界单位）


def lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def col(h):
    h = h.lstrip('#')
    return tuple(lin(int(h[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)


def setup_scene(res):
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.view_settings.view_transform = 'Standard'
    world = bpy.data.worlds.new('w')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[1].default_value = 0.0
    sc.world = world
    cam_d = bpy.data.cameras.new('cam')
    cam_d.type = 'ORTHO'
    cam_d.ortho_scale = ORTHO
    cam = bpy.data.objects.new('cam', cam_d)
    sc.collection.objects.link(cam)
    el = R(ELEV)
    target = Vector((0, 0, TARGET_Z))
    cam.location = target + Vector((0, -math.cos(el), math.sin(el))) * 8.0
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    sun_d = bpy.data.lights.new('sun', 'SUN')
    sun_d.energy = math.pi
    try:
        sun_d.use_shadow = False
    except AttributeError:
        pass
    sun = bpy.data.objects.new('sun', sun_d)
    sc.collection.objects.link(sun)
    sun.rotation_euler = Vector((0.55, 0.45, -0.72)).to_track_quat('-Z', 'Y').to_euler()
    return sc


def import_model(path):
    path = str(path)
    if path.lower().endswith(('.glb', '.gltf')):
        bpy.ops.import_scene.gltf(filepath=path)
    elif hasattr(bpy.ops.wm, 'fbx_import'):
        bpy.ops.wm.fbx_import(filepath=path)
    else:
        bpy.ops.import_scene.fbx(filepath=path)


def find_base_image(mat):
    """找材质里接到「底色」上的贴图。找不到就取材质里第一张图。"""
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


def toon_textured(name, image, shade=0.60, levels=0):
    """贴图 × 明暗两级。levels>0 时先把贴图颜色压成 levels 级（更平、更像卡通）。"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    if image:
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = image
        base = tex.outputs['Color']
    else:
        rgb = nt.nodes.new('ShaderNodeRGB')
        rgb.outputs[0].default_value = col('#B0A898')
        base = rgb.outputs[0]
    if levels:
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(base, sep.inputs[0])
        comb = nt.nodes.new('ShaderNodeCombineColor')
        for i in range(3):
            mul = nt.nodes.new('ShaderNodeMath')
            mul.operation = 'MULTIPLY'
            mul.inputs[1].default_value = levels
            nt.links.new(sep.outputs[i], mul.inputs[0])
            rnd = nt.nodes.new('ShaderNodeMath')
            rnd.operation = 'ROUND'
            nt.links.new(mul.outputs[0], rnd.inputs[0])
            div = nt.nodes.new('ShaderNodeMath')
            div.operation = 'DIVIDE'
            div.inputs[1].default_value = levels
            nt.links.new(rnd.outputs[0], div.inputs[0])
            nt.links.new(div.outputs[0], comb.inputs[i])
        base = comb.outputs[0]
    diff = nt.nodes.new('ShaderNodeBsdfDiffuse')
    s2r = nt.nodes.new('ShaderNodeShaderToRGB')
    nt.links.new(diff.outputs[0], s2r.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (shade, shade, shade, 1)
    ramp.color_ramp.elements[1].position = 0.30
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(s2r.outputs[0], ramp.inputs[0])
    mul = nt.nodes.new('ShaderNodeMix')
    mul.data_type = 'RGBA'
    mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1.0
    nt.links.new(base, mul.inputs[6])
    nt.links.new(ramp.outputs[0], mul.inputs[7])
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(mul.outputs[2], em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs[0])
    return m


def outline_mat():
    m = bpy.data.materials.new('outline')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs[0].default_value = col('#1A1420')
    nt.links.new(em.outputs[0], out.inputs[0])
    m.use_backface_culling = True
    return m


def world_bbox(meshes):
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = Vector((1e9, 1e9, 1e9)), Vector((-1e9, -1e9, -1e9))
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        step = max(1, len(me.vertices) // 4000)
        for i in range(0, len(me.vertices), step):
            w = mw @ me.vertices[i].co
            lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
            hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
        ev.to_mesh_clear()
    return lo, hi


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--action', default='')
    ap.add_argument('--dirs', type=int, default=16)
    ap.add_argument('--frames', type=int, default=8)
    ap.add_argument('--yaw', type=float, default=0.0)
    ap.add_argument('--res', type=int, default=RES)
    ap.add_argument('--outline', type=float, default=0.012, help='黑壳厚度（归一化后的世界单位）')
    ap.add_argument('--levels', type=int, default=0, help='把贴图颜色压成几级，0 = 不压')
    ap.add_argument('--inspect', action='store_true', help='只打印模型里有什么，不渲染')
    a = ap.parse_args(argv)
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sc = setup_scene(a.res)
    import_model(Path(a.model).resolve())
    bpy.context.view_layer.update()
    # glTF 导入器会顺手建一个当骨骼显示用的小球（Icosphere），不是模型的一部分，删掉
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.polygons) < 200]:
        bpy.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    print('MESHES', [(o.name, len(o.data.vertices), len(o.data.polygons)) for o in meshes])
    print('ARMATURES', [(o.name, len(o.data.bones)) for o in arms])
    print('ACTIONS', [(ac.name, tuple(round(x, 1) for x in ac.frame_range)) for ac in bpy.data.actions])
    print('IMAGES', [(im.name, tuple(im.size)) for im in bpy.data.images])
    lo, hi = world_bbox(meshes)
    print('BBOX', tuple(round(x, 3) for x in lo), tuple(round(x, 3) for x in hi))
    if a.inspect:
        return

    # 动画：按名字选一个动作挂到骨架上
    action = None
    if a.action:
        cands = [ac for ac in bpy.data.actions if a.action.lower() in ac.name.lower()]
        if not cands:
            sys.exit(f'没有名字里带「{a.action}」的动作')
        action = cands[0]
        for arm in arms:
            if arm.animation_data is None:
                arm.animation_data_create()
            arm.animation_data.action = action
            try:                                   # Blender 4.4+ 的分槽动作要指定槽位
                if action.slots and arm.animation_data.action_slot is None:
                    arm.animation_data.action_slot = action.slots[0]
            except AttributeError:
                pass
        # 身高和脚底位置按绑骨时的站姿量（上面已经量过），不按动画第一帧量：
        # 跑步时人是弯着腰的，按它量会把人放大

    # 归一化：脚踩 z=0，水平居中，身高缩到 HEIGHT；全部挂到 root 上，转朝向就转 root
    root = bpy.data.objects.new('root', None)
    sc.collection.objects.link(root)
    tops = [o for o in bpy.data.objects if o.parent is None and o not in (root, sc.camera) and o.type not in ('LIGHT', 'CAMERA')]
    s = HEIGHT / max(hi.z - lo.z, 1e-6)
    centre = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    holder = bpy.data.objects.new('holder', None)
    sc.collection.objects.link(holder)
    holder.parent = root
    for o in tops:
        mw = o.matrix_world.copy()
        o.parent = holder
        o.matrix_parent_inverse.identity()
        o.matrix_world = mw
    bpy.context.view_layer.update()
    holder.scale = (s, s, s)
    holder.location = -centre * s
    holder_yaw = bpy.data.objects.new('yaw', None)       # 把模型正面对到 +X
    sc.collection.objects.link(holder_yaw)
    holder_yaw.parent = root
    holder.parent = holder_yaw
    holder_yaw.rotation_euler = (0, 0, R(a.yaw))
    print(f'NORMALISE scale {s:.4f}')

    # 材质：贴图底色 + 两级明暗；外面套黑壳
    ol = outline_mat()
    cache = {}
    for o in meshes:
        for i, slot in enumerate(o.material_slots):
            img = find_base_image(slot.material)
            key = img.name if img else '_none'
            if key not in cache:
                cache[key] = toon_textured(f'toon_{key}', img, levels=a.levels)
            slot.material = cache[key]
        n_slots = len(o.material_slots)
        o.data.materials.append(ol)
        m = o.modifiers.new('ink', 'SOLIDIFY')
        m.thickness = a.outline / s          # 模型被整体缩放过，厚度要按原始单位给
        m.offset = 1.0
        m.use_flip_normals = True
        m.use_rim = False
        m.material_offset = n_slots

    f0, f1 = action.frame_range if action else (1.0, 1.0)
    for d in range(a.dirs):
        root.rotation_euler = (0, 0, R(d * 360.0 / a.dirs))
        for t in range(a.frames):
            fr = f0 + (f1 - f0) * t / a.frames
            sc.frame_set(int(fr), subframe=fr - int(fr))
            sc.render.filepath = str(out / f'd{d:02d}_t{t}.png')
            bpy.ops.render.render(write_still=True)
    print(f'DONE {a.dirs * a.frames} frames', flush=True)


main()
