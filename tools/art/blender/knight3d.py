"""骑士 A 的 3D 粗模 + 卡通渲染（3 渲 2 实测）。在 Blender 里跑，不是普通 Python。

    "E:/Blender/blender.exe" -b --factory-startup -P tools/art/blender/knight3d.py -- \
        --out raw/art/3d/still --gears 1 --dirs 1 --frames 1 --res 1024 [--pose stand|run] [--theta 0]
    或者 --jobs jobs.json：[{"name": "a", "gear": 1.5, "theta": 315, "phase": 0.25}, ...] 逐条渲染

- 模型全部用脚本搭（基本体 + 曲线），部件各自独立，挂在一组「关节」空物体上，摆姿势就是转关节。
- 卡通上色：漫反射 → Shader to RGB → 两级色阶，直接当自发光输出，所以颜色就是色板里的颜色。
- 部件之间的黑线：每个部件加一层翻转法线的外壳（Solidify）。整个人最外面那圈粗描边留给 2D 后处理补。
- 朝向：人物朝 +X，相机固定在 −Y 上方俯视；转朝向就是把整个人绕 Z 轴转，灯光不动（光永远在画面左上）。
- 档位形态（Jacky 2026-11-10 定）：1 档护目镜在额头；2 档护目镜戴到眼睛上；3 档加头盔；4 档全身装甲发光。
  背包随档位越来越卖力：这里用烟囱喷的火苗大小示意（我的理解，游戏里更适合用代码粒子）。
- 档位是连续量：gear=1.5 就是护目镜落到一半，所以换挡的过渡帧也能直接渲。
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

R = math.radians
OUTLINE_T = 0.017          # 部件黑边的粗细（世界单位；人高约 1.8）
GLOW_NODES = []            # 所有「会发光」材质里的强度节点，摆姿势时统一设


# ---------------------------------------------------------------- 颜色与材质
def lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def col(h):
    h = h.lstrip('#')
    return tuple(lin(int(h[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)


def rgb_node(nt, c):
    n = nt.nodes.new('ShaderNodeRGB')
    n.outputs[0].default_value = col(c)
    return n.outputs[0]


def mix(nt, fac, a, b):
    """颜色混合：fac=0 取 a，fac=1 取 b。fac 可以是数或插口。"""
    n = nt.nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    if isinstance(fac, (int, float)):
        n.inputs[0].default_value = fac
    else:
        nt.links.new(fac, n.inputs[0])
    nt.links.new(a, n.inputs[6])
    nt.links.new(b, n.inputs[7])
    return n.outputs[2]


def step(nt, value, threshold):
    """硬边二值化：value > threshold → 1。"""
    r = nt.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.interpolation = 'CONSTANT'
    r.color_ramp.elements[0].position = 0.0
    r.color_ramp.elements[0].color = (0, 0, 0, 1)
    r.color_ramp.elements[1].position = threshold
    r.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(value, r.inputs[0])
    return r.outputs[0]


def toon(name, base, shade, spec=False, rust=None, glow=None, glow_amt=0.0, flat=False):
    """两级卡通材质。rust=(锈色, 锈暗色)：按噪声混进锈斑。glow：把颜色往发光色推（4 档装甲发光）。"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    base_s, shade_s = rgb_node(nt, base), rgb_node(nt, shade)
    if rust:
        noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 7.0
        noise.inputs['Detail'].default_value = 1.5
        tc = nt.nodes.new('ShaderNodeTexCoord')
        nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
        patch = step(nt, noise.outputs[0], 0.56)
        base_s = mix(nt, patch, base_s, rgb_node(nt, rust[0]))
        shade_s = mix(nt, patch, shade_s, rgb_node(nt, rust[1]))
    fac = None
    if flat:
        colour = base_s
    else:
        diff = nt.nodes.new('ShaderNodeBsdfDiffuse')
        s2r = nt.nodes.new('ShaderNodeShaderToRGB')
        nt.links.new(diff.outputs[0], s2r.inputs[0])
        fac = step(nt, s2r.outputs[0], 0.30)
        colour = mix(nt, fac, shade_s, base_s)
        if spec:
            gl = nt.nodes.new('ShaderNodeBsdfGlossy')
            gl.inputs['Roughness'].default_value = 0.28
            s2 = nt.nodes.new('ShaderNodeShaderToRGB')
            nt.links.new(gl.outputs[0], s2.inputs[0])
            colour = mix(nt, step(nt, s2.outputs[0], 0.75), colour, rgb_node(nt, '#FFFFFF'))
    if glow:
        v = nt.nodes.new('ShaderNodeValue')
        v.outputs[0].default_value = glow_amt
        GLOW_NODES.append(v)
        hot = rgb_node(nt, glow) if fac is None else mix(nt, fac, rgb_node(nt, '#C93A12'), rgb_node(nt, glow))
        colour = mix(nt, v.outputs[0], colour, hot)
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(colour, em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs[0])
    return m


def make_materials():
    GLOW_NODES.clear()
    g = dict(glow='#FFB238', glow_amt=0.0)
    M = dict(
        outline=toon('outline', '#1A1420', '#1A1420', flat=True),
        skin=toon('skin', '#F0B48A', '#C98660'),
        hair=toon('hair', '#FBF8F0', '#C9C3B6'),
        leather=toon('leather', '#8A5433', '#5E3722'),
        leather_dark=toon('leather_dark', '#5E3722', '#402516'),
        trousers=toon('trousers', '#6B3F2A', '#48291B'),
        shirt=toon('shirt', '#F0E2C4', '#C4B290'),
        steel=toon('steel', '#B4BAC4', '#757C8A', spec=True, **g),
        iron=toon('iron', '#6A5D58', '#463C38', rust=('#9A5630', '#6B3A20'), **g),
        iron_dark=toon('iron_dark', '#4A403C', '#2E2725', **g),
        pipe=toon('pipe', '#6E4A36', '#4A3024', **g),
        hose=toon('hose', '#8E8A86', '#5C5956'),
        brass=toon('brass', '#D1A93F', '#8F6E22', spec=True),
        verdigris=toon('verdigris', '#6FA898', '#477466'),
        glass=toon('glass', '#241C2C', '#1A1420', spec=True),
        gauge=toon('gauge', '#F0E8D4', '#C4BBA4'),
        rubber=toon('rubber', '#2E2A30', '#1E1A22'),
        blade=toon('blade', '#E4E8EE', '#9AA3AE', spec=True),
        flame=toon('flame', '#FFD23F', '#FFD23F', flat=True),
        flame_core=toon('flame_core', '#FFF6D0', '#FFF6D0', flat=True),
        dark=toon('dark', '#1A1420', '#1A1420', flat=True),
    )
    M['outline'].use_backface_culling = True
    return M


# ---------------------------------------------------------------- 建模小工具
class Builder:
    def __init__(self, mats):
        self.M = mats
        self.pivots = {}

    def pivot(self, name, loc, parent=None):
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.05
        bpy.context.collection.objects.link(e)
        e.location = loc
        if parent:
            p = self.pivots[parent]
            e.parent = p
            e.location = Vector(loc) - self.world_pos(parent)
        self.pivots[name] = e
        self._world = getattr(self, '_world', {})
        self._world[name] = Vector(loc)
        return e

    def world_pos(self, name):
        return self._world[name]

    def finish(self, obj, mat, parent, smooth=False, bevel=0.0, outline=True, thick=None):
        if hasattr(obj.data, 'materials'):
            obj.data.materials.append(self.M[mat])
            obj.data.materials.append(self.M['outline'])
        if smooth and obj.type == 'MESH':
            for p in obj.data.polygons:
                p.use_smooth = True
        if bevel and obj.type == 'MESH':
            b = obj.modifiers.new('bevel', 'BEVEL')
            b.width = bevel
            b.segments = 2
        if outline:
            s = obj.modifiers.new('ink', 'SOLIDIFY')
            s.thickness = thick or OUTLINE_T
            s.offset = 1.0
            s.use_flip_normals = True
            s.use_rim = False
            s.material_offset = 1
        if parent:
            p = self.pivots[parent]
            bpy.context.view_layer.update()
            obj.parent = p
            obj.matrix_parent_inverse = p.matrix_world.inverted()
        return obj

    def _apply_scale(self, obj):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    def box(self, name, loc, size, mat, parent, rot=(0, 0, 0), bevel=0.012, **kw):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
        o = bpy.context.object
        o.name = name
        o.scale = size
        self._apply_scale(o)
        return self.finish(o, mat, parent, bevel=bevel, **kw)

    def ball(self, name, loc, radii, mat, parent, rot=(0, 0, 0), **kw):
        if isinstance(radii, (int, float)):
            radii = (radii, radii, radii)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=24, ring_count=14, location=loc, rotation=rot)
        o = bpy.context.object
        o.name = name
        o.scale = radii
        self._apply_scale(o)
        return self.finish(o, mat, parent, smooth=True, **kw)

    def cyl(self, name, loc, r, depth, mat, parent, rot=(0, 0, 0), r2=None, verts=20, **kw):
        if r2 is None:
            bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=verts, location=loc, rotation=rot)
        else:
            bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=depth, vertices=verts, location=loc, rotation=rot)
        o = bpy.context.object
        o.name = name
        self.finish(o, mat, parent, **kw)
        for p in o.data.polygons:
            p.use_smooth = len(p.vertices) == 4
        return o

    def torus(self, name, loc, major, minor, mat, parent, rot=(0, 0, 0), **kw):
        bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=28, minor_segments=10,
                                         location=loc, rotation=rot)
        o = bpy.context.object
        o.name = name
        return self.finish(o, mat, parent, smooth=True, **kw)

    def tube(self, name, points, radius, mat, parent, **kw):
        """沿若干点的贝塞尔管子（自动手柄）。points 是世界坐标。"""
        cu = bpy.data.curves.new(name, 'CURVE')
        cu.dimensions = '3D'
        cu.bevel_depth = radius
        cu.bevel_resolution = 4
        cu.resolution_u = 10
        cu.use_fill_caps = True
        sp = cu.splines.new('BEZIER')
        sp.bezier_points.add(len(points) - 1)
        for bp, p in zip(sp.bezier_points, points):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = 'AUTO'
        o = bpy.data.objects.new(name, cu)
        bpy.context.collection.objects.link(o)
        return self.finish(o, mat, parent, **kw)


def set_tube(obj, points):
    for bp, p in zip(obj.data.splines[0].bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'AUTO'


def aim_rot(direction):
    """让物体的 +Z 轴对准 direction 的欧拉角。"""
    return Vector(direction).normalized().to_track_quat('Z', 'Y').to_euler()


# ---------------------------------------------------------------- 骑士
HIP_Y, SH_Y = 0.125, 0.255        # 站姿半宽、肩半宽
HEAD_Z = 1.50                     # 头的中心高度


def build_knight():
    M = make_materials()
    B = Builder(M)
    P = B.pivot
    # 关节（站立姿势下的世界坐标）。人物朝 +X，左手边是 +Y。
    P('root', (0, 0, 0))
    P('hips', (0, 0, 0.88), 'root')
    P('spine', (0, 0, 0.95), 'hips')
    P('head', (0, 0, 1.26), 'spine')
    P('goggles', (0, 0, HEAD_Z), 'head')
    P('helmet', (0, 0, HEAD_Z), 'head')
    for s, y in (('L', 1), ('R', -1)):
        P(f'shoulder.{s}', (0, SH_Y * y, 1.17), 'spine')
        P(f'elbow.{s}', (0, (SH_Y + 0.01) * y, 0.94), f'shoulder.{s}')
        P(f'hip.{s}', (0, HIP_Y * y, 0.86), 'hips')
        P(f'knee.{s}', (0, HIP_Y * y, 0.60), f'hip.{s}')

    # ---- 腰、腰带、腰包
    B.cyl('pelvis', (0, 0, 0.885), 0.19, 0.14, 'trousers', 'hips')
    B.cyl('belt', (0, 0, 0.94), 0.205, 0.06, 'leather_dark', 'hips')
    B.box('buckle', (0.20, 0, 0.94), (0.03, 0.085, 0.07), 'brass', 'hips')
    B.box('pouch', (0.10, -0.19, 0.885), (0.11, 0.08, 0.12), 'leather', 'hips', bevel=0.025)
    B.box('pouch_flap', (0.10, -0.235, 0.92), (0.115, 0.02, 0.055), 'leather_dark', 'hips', outline=False)
    B.ball('pouch_stud', (0.10, -0.25, 0.895), 0.016, 'brass', 'hips', outline=False)

    # ---- 躯干：皮甲 + 交叉皮带 + 护颈
    B.box('torso', (0, 0, 1.085), (0.235, 0.40, 0.29), 'leather', 'spine', bevel=0.06)
    B.box('skirt', (0.0, 0, 0.955), (0.245, 0.41, 0.10), 'leather', 'spine', bevel=0.025)
    for i, sgn in enumerate((1, -1)):
        B.box(f'strap{i}', (0.118, 0, 1.09), (0.022, 0.46, 0.055), 'leather_dark', 'spine',
              rot=(R(46 * sgn), 0, 0), bevel=0.004, outline=False)
    B.box('strap_buckle', (0.132, 0, 1.09), (0.02, 0.08, 0.08), 'brass', 'spine', rot=(R(45), 0, 0), bevel=0.006)
    for z, y in ((1.17, 0.14), (1.17, -0.14), (1.00, 0.15), (1.00, -0.15)):
        B.ball('stud', (0.118, y, z), 0.016, 'brass', 'spine', outline=False)
    B.cyl('gorget', (0, 0, 1.25), 0.155, 0.085, 'steel', 'spine', r2=0.115)
    B.torus('gorget_rim', (0, 0, 1.21), 0.158, 0.02, 'steel', 'spine')

    # ---- 头（卡通：头大、眼睛大）
    B.ball('skull', (0.005, 0, HEAD_Z), (0.212, 0.208, 0.225), 'skin', 'head')
    for y in (0.205, -0.205):
        B.ball('ear', (-0.01, y, HEAD_Z - 0.02), (0.035, 0.026, 0.05), 'skin', 'head', outline=False)
    B.ball('nose', (0.215, 0, HEAD_Z - 0.045), (0.034, 0.03, 0.03), 'skin', 'head', outline=False)
    for y in (0.085, -0.085):
        # 卡通眼：白眼球 + 黑瞳仁 + 高光，眉毛压低一点显得有把握
        B.ball('eye_white', (0.185, y, HEAD_Z - 0.005), (0.030, 0.050, 0.062), 'gauge', 'head', thick=0.008)
        B.ball('eye', (0.206, y - 0.006 * (1 if y > 0 else -1), HEAD_Z - 0.010), (0.016, 0.028, 0.040), 'dark', 'head', outline=False)
        B.ball('eye_glint', (0.220, y + 0.008, HEAD_Z + 0.008), (0.006, 0.010, 0.012), 'gauge', 'head', outline=False)
        B.box('brow', (0.208, y, HEAD_Z + 0.072), (0.022, 0.10, 0.022), 'hair', 'head',
              rot=(R(-20 if y > 0 else 20), 0, 0), bevel=0.004, thick=0.008)
    B.box('mouth', (0.203, -0.025, HEAD_Z - 0.118), (0.02, 0.085, 0.012), 'dark', 'head', rot=(R(-16), 0, 0), bevel=0, outline=False)
    B.box('mouth_corner', (0.198, -0.072, HEAD_Z - 0.103), (0.02, 0.012, 0.03), 'dark', 'head', rot=(R(-16), 0, 0), bevel=0, outline=False)

    hair = [B.ball('hair_cap', (-0.05, 0, HEAD_Z + 0.105), (0.205, 0.218, 0.150), 'hair', 'head'),
            B.ball('hair_back', (-0.13, 0, HEAD_Z + 0.01), (0.125, 0.185, 0.165), 'hair', 'head', outline=False)]
    # 往后梳的几大撮：(位置, 朝向, 长度, 粗细)
    tufts = [((0.10, 0.0, HEAD_Z + 0.21), (0.45, 0.0, 1.0), 0.20, 0.085),
             ((0.03, 0.11, HEAD_Z + 0.20), (-0.1, 0.5, 1.0), 0.20, 0.08), ((0.03, -0.11, HEAD_Z + 0.20), (-0.1, -0.5, 1.0), 0.20, 0.08),
             ((-0.08, 0.0, HEAD_Z + 0.24), (-0.6, 0.0, 1.0), 0.26, 0.095),
             ((-0.17, 0.10, HEAD_Z + 0.15), (-1.0, 0.45, 0.6), 0.24, 0.085), ((-0.17, -0.10, HEAD_Z + 0.15), (-1.0, -0.45, 0.6), 0.24, 0.085),
             ((-0.23, 0.0, HEAD_Z + 0.06), (-1.0, 0.0, 0.25), 0.24, 0.09)]
    for i, (loc, d, h, r) in enumerate(tufts):
        hair.append(B.cyl(f'tuft{i}', loc, r, h, 'hair', 'head', rot=aim_rot(d), r2=0.004, verts=8))

    # ---- 护目镜（挂在 goggles 关节上：1 档推到额头，2 档起戴到眼睛上）
    B.torus('goggle_strap', (0.0, 0, HEAD_Z), 0.218, 0.022, 'leather_dark', 'goggles', outline=False)
    for y in (0.086, -0.086):
        B.cyl('goggle_cup', (0.205, y, HEAD_Z), 0.084, 0.085, 'brass', 'goggles', rot=(0, R(90), 0))
        B.cyl('goggle_lens', (0.250, y, HEAD_Z), 0.066, 0.012, 'glass', 'goggles', rot=(0, R(90), 0), outline=False)
        B.ball('goggle_glint', (0.256, y + 0.02, HEAD_Z + 0.022), (0.006, 0.02, 0.016), 'gauge', 'goggles', outline=False)
    B.box('goggle_bridge', (0.225, 0, HEAD_Z), (0.03, 0.03, 0.03), 'brass', 'goggles', bevel=0.004, outline=False)

    # ---- 头盔（3 档起）：钢盔 + 黄铜冠脊 + 护颊。总是建出来，由 gear 决定显不显示、落到哪
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=28, ring_count=16, location=(-0.01, 0, HEAD_Z + 0.03))
    h = bpy.context.object
    h.name = 'helmet'
    h.scale = (0.25, 0.245, 0.25)
    B._apply_scale(h)
    bm = bmesh.new()
    bm.from_mesh(h.data)
    # 保留头顶和后脑：脸前面、眉毛以下的部分切掉
    kill = [v for v in bm.verts if v.co.z < 0.06 and v.co.x > -0.04]
    kill += [v for v in bm.verts if v.co.z < -0.12]
    bmesh.ops.delete(bm, geom=list(set(kill)), context='VERTS')
    bm.to_mesh(h.data)
    bm.free()
    B.helmet = [B.finish(h, 'steel', 'helmet', smooth=True),
                B.box('helmet_crest', (-0.02, 0, HEAD_Z + 0.285), (0.36, 0.035, 0.06), 'brass', 'helmet', bevel=0.012),
                B.box('helmet_brow', (0.215, 0, HEAD_Z + 0.10), (0.045, 0.36, 0.04), 'steel', 'helmet', bevel=0.01)]
    for y in (0.225, -0.225):
        B.helmet.append(B.box('helmet_cheek', (0.03, y, HEAD_Z - 0.06), (0.15, 0.03, 0.18), 'steel', 'helmet', bevel=0.025))
        B.helmet.append(B.ball('helmet_rivet', (0.04, y * 1.08, HEAD_Z + 0.06), 0.022, 'brass', 'helmet', outline=False))
    B.hair = hair

    # ---- 手臂
    for s, y in (('L', 1), ('R', -1)):
        ey = (SH_Y + 0.01) * y
        B.ball(f'shoulder_ball.{s}', (0, SH_Y * y, 1.17), 0.095, 'shirt', f'shoulder.{s}')
        B.cyl(f'upperarm.{s}', (0, (SH_Y + 0.005) * y, 1.055), 0.088, 0.21, 'shirt', f'shoulder.{s}')
        B.ball(f'elbow_ball.{s}', (0, ey, 0.94), 0.088, 'shirt', f'elbow.{s}')
        B.cyl(f'forearm.{s}', (0, ey, 0.845), 0.084, 0.17, 'shirt', f'elbow.{s}', r2=0.074)
    ly, ry = SH_Y + 0.01, -(SH_Y + 0.01)
    # 左臂：三片叠起来的钢肩甲 + 机械手套 + 表盘护腕
    for i, (z, r, out) in enumerate(((1.265, 0.115, 0.0), (1.215, 0.140, 0.02), (1.155, 0.155, 0.035))):
        B.ball(f'pauldron{i}', (0, SH_Y + 0.01 + out, z), (r, r, 0.062), 'steel', 'shoulder.L')
    B.ball('pauldron_rivet', (0.12, SH_Y + 0.05, 1.20), 0.022, 'verdigris', 'shoulder.L', outline=False)
    B.cyl('bracer.L', (0, ly, 0.815), 0.10, 0.13, 'steel', 'elbow.L')
    B.cyl('wrist_gauge', (0.0, ly + 0.09, 0.815), 0.062, 0.04, 'brass', 'elbow.L', rot=(R(90), 0, 0))
    B.cyl('wrist_gauge_face', (0.0, ly + 0.113, 0.815), 0.046, 0.008, 'gauge', 'elbow.L', rot=(R(90), 0, 0), outline=False)
    B.box('gauntlet', (0.01, ly, 0.69), (0.155, 0.145, 0.15), 'steel', 'elbow.L', bevel=0.04)
    B.box('gauntlet_knuckle', (0.08, ly, 0.665), (0.055, 0.155, 0.07), 'iron_dark', 'elbow.L', bevel=0.018)
    # 右臂：皮手套 + 单手剑（剑尖朝后下方拖着）
    B.cyl('cuff.R', (0, ry, 0.785), 0.09, 0.065, 'leather_dark', 'elbow.R')
    B.ball('glove.R', (0, ry, 0.70), (0.085, 0.078, 0.09), 'leather', 'elbow.R')
    sd = Vector((-0.94, 0.0, -0.34)).normalized()            # 剑刃方向
    hand = Vector((0, ry, 0.70))
    B.cyl('sword_grip', hand + sd * -0.05, 0.024, 0.22, 'leather_dark', 'elbow.R', rot=aim_rot(sd))
    B.ball('sword_pommel', hand + sd * -0.175, 0.038, 'brass', 'elbow.R')
    B.box('sword_guard', hand + sd * 0.095, (0.04, 0.04, 0.25), 'brass', 'elbow.R',
          rot=Vector((0, 1, 0)).to_track_quat('Z', 'Y').to_euler(), bevel=0.012)
    bpy.ops.mesh.primitive_cone_add(radius1=0.075, radius2=0.012, depth=0.68, vertices=4, location=hand + sd * 0.45)
    blade = bpy.context.object
    blade.name = 'sword_blade'
    blade.scale = (1.0, 0.30, 1.0)
    B._apply_scale(blade)
    blade.rotation_euler = aim_rot(sd)
    B.finish(blade, 'blade', 'elbow.R')

    # ---- 动力背包：锈铁箱 + 压力表 + 散热格栅 + 两根烟囱
    px = -0.245
    B.box('pack', (px, 0, 1.10), (0.22, 0.36, 0.32), 'iron', 'spine', bevel=0.035)
    B.box('pack_frame', (px, 0, 0.95), (0.24, 0.38, 0.045), 'iron_dark', 'spine', bevel=0.008)
    B.box('pack_frame_top', (px, 0, 1.26), (0.24, 0.38, 0.04), 'iron_dark', 'spine', bevel=0.008)
    for i in range(4):
        B.box('pack_vent', (px - 0.113, 0.07, 1.03 + i * 0.038), (0.012, 0.15, 0.016), 'dark', 'spine', bevel=0, outline=False)
    B.cyl('pack_gauge', (px - 0.115, -0.085, 1.14), 0.07, 0.03, 'brass', 'spine', rot=(0, R(90), 0))
    B.cyl('pack_gauge_face', (px - 0.133, -0.085, 1.14), 0.052, 0.008, 'gauge', 'spine', rot=(0, R(90), 0), outline=False)
    B.box('pack_needle', (px - 0.139, -0.076, 1.15), (0.004, 0.009, 0.048), 'dark', 'spine', rot=(R(-35), 0, 0), bevel=0, outline=False)
    for sy in (1, -1):
        B.cyl('pack_gauge_side', (px, 0.187 * sy, 1.15), 0.064, 0.03, 'brass', 'spine', rot=(R(90), 0, 0))
        B.cyl('pack_gauge_side_face', (px, 0.205 * sy, 1.15), 0.047, 0.008, 'gauge', 'spine', rot=(R(90), 0, 0), outline=False)
    for y in (0.135, -0.135):
        for z in (0.99, 1.21):
            B.ball('pack_rivet', (px - 0.108, y, z), 0.02, 'verdigris', 'spine', outline=False)
    stacks = []
    for y in (0.09, -0.09):
        B.cyl('stack', (px - 0.01, y, 1.345), 0.056, 0.14, 'pipe', 'spine')
        B.cyl('stack_lip', (px - 0.01, y, 1.425), 0.066, 0.035, 'pipe', 'spine', r2=0.074)
        B.cyl('stack_hole', (px - 0.01, y, 1.445), 0.052, 0.006, 'dark', 'spine', outline=False)
        stacks.append(Vector((px - 0.01, y, 1.445)))
    for y in (0.125, -0.125):
        B.box('pack_strap', (0.0, y, 1.235), (0.30, 0.05, 0.02), 'leather_dark', 'spine', bevel=0.004, outline=False)

    # ---- 腿：棕色裤子 + 一体的锈铁长靴
    hose_ends = {}
    for s, y in (('L', 1), ('R', -1)):
        yy = HIP_Y * y
        hip, knee = f'hip.{s}', f'knee.{s}'
        B.ball(f'hip_ball.{s}', (0, yy, 0.86), 0.108, 'trousers', hip)
        B.cyl(f'thigh.{s}', (0, yy, 0.73), 0.105, 0.24, 'trousers', hip)
        B.ball(f'knee_ball.{s}', (0, yy, 0.60), 0.105, 'trousers', knee)
        # 小腿甲（上细下粗的铁筒）+ 护膝 + 脚 + 鞋跟舱 + 藏在鞋跟里的小轮
        B.cyl(f'shin.{s}', (0.0, yy, 0.385), 0.135, 0.47, 'iron', knee, r2=0.115)
        B.torus(f'shin_rim.{s}', (0.0, yy, 0.615), 0.118, 0.024, 'iron_dark', knee)
        B.box(f'knee_plate.{s}', (0.115, yy, 0.585), (0.075, 0.19, 0.17), 'iron', knee, rot=(0, R(-14), 0), bevel=0.035)
        B.box(f'foot.{s}', (0.11, yy, 0.09), (0.34, 0.225, 0.12), 'iron', knee, bevel=0.035)
        B.box(f'toe.{s}', (0.245, yy, 0.11), (0.17, 0.23, 0.15), 'iron_dark', knee, bevel=0.065)
        B.box(f'heel.{s}', (-0.095, yy, 0.125), (0.19, 0.25, 0.19), 'iron_dark', knee, bevel=0.035)
        B.cyl(f'wheel.{s}', (-0.095, yy, 0.05), 0.05, 0.07, 'rubber', knee, rot=(R(90), 0, 0))
        for dx, dz in ((0.06, 0.20), (0.22, 0.15), (-0.02, 0.50)):
            B.ball('boot_rivet', (dx, yy + 0.125 * y, dz), 0.02, 'verdigris', knee, outline=False)
        # 小腿后面一长排散热鳍片
        for i in range(8):
            B.box('fin', (-0.145, yy, 0.235 + i * 0.047), (0.09, 0.20 - i * 0.006, 0.017), 'iron_dark', knee, bevel=0, thick=0.010)
        # 三根外翻的排气管，从鞋跟外侧往后上方甩，呈扇形
        for i, (back, up) in enumerate(((0.27, 0.13), (0.22, 0.26), (0.14, 0.36))):
            y0 = yy + 0.150 * y
            p0 = Vector((-0.06 - i * 0.02, y0, 0.11 + i * 0.05))
            p1 = Vector((-0.06 - back * 0.65, y0 + 0.015 * y, 0.11 + i * 0.05 + up * 0.22))
            p2 = Vector((-0.06 - back, y0 + 0.04 * y, 0.12 + up))
            B.tube(f'exhaust{i}.{s}', [p0, p1, p2], 0.032, 'pipe', knee)
            d = (p2 - p1).normalized()
            B.cyl(f'exhaust_flare{i}.{s}', p2 + d * 0.025, 0.032, 0.075, 'pipe', knee, rot=aim_rot(d), r2=0.058)
            B.cyl(f'exhaust_hole{i}.{s}', p2 + d * 0.064, 0.045, 0.004, 'dark', knee, rot=aim_rot(d), outline=False)
        B.box(f'exhaust_clamp.{s}', (-0.11, yy + 0.165 * y, 0.20), (0.05, 0.03, 0.22), 'verdigris', knee, rot=(0, R(-25), 0), bevel=0.006, outline=False)
        # 背包接到鞋的软管：两端各挂一个空物体，摆完姿势后重算管子形状
        a = P(f'hose_top.{s}', (px, 0.10 * y, 0.95), 'spine')
        b = P(f'hose_mid.{s}', (-0.17, 0.15 * y, 0.74), hip)
        c = P(f'hose_end.{s}', (-0.115, 0.125 * y, 0.53), knee)
        hose = B.tube(f'hose.{s}', [a.location, b.location, c.location], 0.032, 'hose', None)
        hose_ends[s] = (hose, a, b, c)

    # ---- 背包「卖力程度」：烟囱火苗随档位变大（示意）。按大小 1 建，摆姿势时缩放
    B.flames, B.flame_objs = [], []
    for i, p in enumerate(stacks):
        fp = P(f'flame{i}', p, 'spine')
        B.flames.append(fp)
        B.flame_objs.append(B.cyl('flame', p + Vector((0, 0, 0.10)), 0.056, 0.22, 'flame', f'flame{i}', r2=0.003, verts=10))
        B.flame_objs.append(B.cyl('flame_core', p + Vector((0, 0, 0.06)), 0.03, 0.12, 'flame_core', f'flame{i}',
                                  r2=0.002, verts=10, outline=False))
    return B, hose_ends


# ---------------------------------------------------------------- 姿势
def clamp01(x):
    return max(0.0, min(1.0, x))


def ease(t):
    return t * t * (3 - 2 * t)


def pose(B, hoses, gear, kind, phase, theta_deg):
    pv = B.pivots
    for e in pv.values():
        e.rotation_euler = (0, 0, 0)
    pv['root'].location = (0, 0, 0)
    pv['root'].rotation_euler = (0, 0, R(theta_deg))
    # 1→2 档：护目镜从额头落到眼睛上
    gt = ease(clamp01(gear - 1.0))
    pv['goggles'].rotation_euler = (0, R(-47) * (1 - gt), 0)
    pv['goggles'].location = (-0.03 * (1 - gt), 0, HEAD_Z - 1.26 + 0.03 * (1 - gt))
    # 2→3 档：头盔从头顶上方扣下来，盖住头发
    h_raw = clamp01(gear - 2.0)
    pv['helmet'].location = (0, 0, HEAD_Z - 1.26 + (1 - ease(h_raw)) * 0.55)
    for o in B.helmet:
        o.hide_render = h_raw <= 0.01
    for o in B.hair:
        o.hide_render = h_raw >= 0.75
    # 3→4 档：全身铁甲、钢甲发光
    for v in GLOW_NODES:
        v.outputs[0].default_value = 0.72 * clamp01(gear - 3.0)
    # 背包越来越卖力：烟囱火苗 1 档没有，2/3/4 档越来越大，并带一点抖动
    g = max(1.0, min(4.0, gear))
    size = [0.0, 0.6, 1.0, 1.45][int(g) - 1]
    if g < 4.0:
        size += ([0.6, 1.0, 1.45, 1.45][int(g) - 1] - size) * (g - int(g))
    flick = 1.0 + 0.16 * math.sin(2 * math.pi * phase * 3)
    for fp in B.flames:
        fp.scale = (size, size, size * flick)
    for o in B.flame_objs:
        o.hide_render = size < 0.05
    if kind == 'stand':
        pv['shoulder.L'].rotation_euler = (R(-8), R(-6), 0)
        pv['shoulder.R'].rotation_euler = (R(8), R(10), 0)
        pv['elbow.L'].rotation_euler = (0, R(-22), 0)
        pv['elbow.R'].rotation_euler = (0, R(-8), 0)
    else:
        f = 2 * math.pi * phase
        pv['hips'].rotation_euler = (0, R(11), R(5) * math.sin(f))
        pv['spine'].rotation_euler = (0, R(7), R(-9) * math.sin(f))
        pv['head'].rotation_euler = (0, R(-12), R(4) * math.sin(f))
        for s, ph in (('L', f), ('R', f + math.pi)):
            swing = 38 * math.sin(ph) + 6                 # 大腿前后摆（前为正）
            flex = 10 + 56 * max(0.0, math.cos(ph)) ** 1.2  # 膝盖弯曲：摆动相最大
            pv[f'hip.{s}'].rotation_euler = (0, R(-swing), 0)
            pv[f'knee.{s}'].rotation_euler = (0, R(flex), 0)
        # 左臂和左腿反向摆；右臂拖着剑，只小幅摆
        pv['shoulder.L'].rotation_euler = (R(-10), R(34 * math.sin(f)) + R(-4), 0)
        pv['elbow.L'].rotation_euler = (0, R(-78), 0)
        pv['shoulder.R'].rotation_euler = (R(10), R(26 - 9 * math.sin(f)), 0)
        pv['elbow.R'].rotation_euler = (0, R(-18), 0)
    bpy.context.view_layer.update()
    # 贴地：把两只鞋的最低点放到 z = 0
    low = 1e9
    for o in bpy.data.objects:
        if o.name.startswith(('foot.', 'toe.', 'wheel.', 'heel.')) and o.type == 'MESH':
            for c in o.bound_box:
                low = min(low, (o.matrix_world @ Vector(c)).z)
    pv['root'].location.z = -low
    bpy.context.view_layer.update()
    for hose, a, b, c in hoses.values():
        set_tube(hose, [a.matrix_world.translation, b.matrix_world.translation, c.matrix_world.translation])


# ---------------------------------------------------------------- 场景
def setup_scene(res, elev_deg=30.0):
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
    try:
        sc.view_settings.look = 'None'
    except TypeError:
        pass
    try:
        sc.eevee.taa_render_samples = 16
    except AttributeError:
        pass
    world = bpy.data.worlds.new('w')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[1].default_value = 0.0
    sc.world = world
    cam_d = bpy.data.cameras.new('cam')
    cam_d.type = 'ORTHO'
    cam_d.ortho_scale = 2.9
    cam = bpy.data.objects.new('cam', cam_d)
    sc.collection.objects.link(cam)
    el = R(elev_deg)
    target = Vector((0, 0, 0.88))
    cam.location = target + Vector((0, -math.cos(el), math.sin(el))) * 8.0
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    sun_d = bpy.data.lights.new('sun', 'SUN')
    sun_d.energy = math.pi                       # 让「漫反射亮度」正好等于 cos(入射角)
    sun_d.angle = R(1.0)
    try:
        sun_d.use_shadow = False                 # 只要明暗两级，不要部件之间互相投影
    except AttributeError:
        pass
    sun = bpy.data.objects.new('sun', sun_d)
    sc.collection.objects.link(sun)
    sun.rotation_euler = Vector((0.55, 0.45, -0.72)).to_track_quat('-Z', 'Y').to_euler()   # 光从画面左上前方来
    return sc


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--gears', default='1', help='逗号分隔，可以是小数（过渡帧）')
    ap.add_argument('--dirs', type=int, default=1)
    ap.add_argument('--frames', type=int, default=1)
    ap.add_argument('--pose', default='run')
    ap.add_argument('--res', type=int, default=512)
    ap.add_argument('--theta', type=float, default=0.0, help='dirs=1 时的朝向角度')
    ap.add_argument('--phase', type=float, default=0.0, help='frames=1 时的跑步相位 0–1')
    ap.add_argument('--jobs', help='任务表 JSON：[{name, gear, theta, phase, pose?}, ...]')
    a = ap.parse_args(argv)
    out = Path(a.out).resolve()        # 必须给绝对路径：Blender 会把相对路径接到盘符根目录上
    out.mkdir(parents=True, exist_ok=True)
    if a.jobs:
        jobs = json.loads(Path(a.jobs).read_text(encoding='utf8'))
    else:
        jobs = []
        for gear in [float(x) for x in a.gears.split(',')]:
            for d in range(a.dirs):
                theta = a.theta if a.dirs == 1 else d * 360.0 / a.dirs
                for t in range(a.frames):
                    ph = a.phase if a.frames == 1 else t / a.frames
                    jobs.append(dict(name=f'g{int(round(gear * 100)):03d}_d{d:02d}_t{t:02d}', gear=gear, theta=theta, phase=ph))
    sc = setup_scene(a.res)
    B, hoses = build_knight()
    for i, j in enumerate(jobs):
        pose(B, hoses, j['gear'], j.get('pose', a.pose), j['phase'], j['theta'])
        sc.render.filepath = str(out / (j['name'] + '.png'))
        bpy.ops.render.render(write_still=True)
        if i % 40 == 0:
            print(f'PROGRESS {i + 1}/{len(jobs)}', flush=True)
    print(f'DONE {len(jobs)} frames', flush=True)


main()
