"""骑士 v2 动作表（纯 Python，不 import bpy）：每个动作 = 帧数、每秒帧、是否循环、pose(t)。
pose(t) 返回 {骨骼名: (x, y, z) 度}，t 是 0..1（循环动作 t = i / 帧数，不循环 t = i / (帧数 - 1)）。
帧数和每秒帧照游戏里现在的骑士（docs/规范/骑士手工出图规格.md 第 6 节）。

骨骼轴向（glTF 导入后的 Mixamo 骨架，2026-11-26 摆测试姿势量的）：
- 大腿 / 小腿 / 脚 / 上臂 / 脊柱 绕 Z = 前后摆，负 = 往前（大腿抬向前、上身前倾），正 = 往后
- 大腿绕 X：左腿正 = 往外张，右腿负 = 往外张（左右镜像）；上臂绕 X：左臂正 = 往外抬，右臂正 = 往里收
- 前臂绕 Z 负 = 肘往前弯；脊柱绕 X 正 = 上身往人物自己的右边侧弯；绕 Y = 扭
"""
import math

M = 'mixamorig:'


def legs(side, push):
    """一条腿：push = 0 撑地（深蹲、脚在身子下面），1 = 蹬出去（往侧后方伸直）"""
    up_z = -62 + 82 * push
    knee = 92 - 72 * push
    out = 4 + 30 * push
    sx = 1 if side == 'Left' else -1
    return {
        f'{M}{side}UpLeg': (sx * out, 0, up_z),
        f'{M}{side}Leg': (0, 0, knee),
        f'{M}{side}Foot': (0, 0, -(up_z + knee)),   # 脚掌（轮子）保持平贴地面
    }


def skate(t):
    """1–2 档滑行：压低身子，左右腿轮流往侧后方蹬，手臂跟着反向摆（同侧腿蹬出时同侧手往后甩），身体重心压在撑地那条腿上"""
    a = math.sin(2 * math.pi * t)
    pl, pr = max(0.0, a), max(0.0, -a)
    p = {}
    p.update(legs('Left', pl))
    p.update(legs('Right', pr))
    p.update({
        f'{M}Hips': (0, 6 * a, 0),
        f'{M}Spine': (6 * a, 0, -24),
        f'{M}Spine1': (0, 4 * a, -16),
        f'{M}Spine2': (0, 0, -8),
        f'{M}Neck': (0, 0, 20),
        f'{M}Head': (0, -6 * a, 30),        # 前倾 48°，脖子 + 头往回抬 50°：脸一直朝着镜头（旧骑士也是这样）
        f'{M}LeftArm': (-20, 0, 60 * a),
        f'{M}RightArm': (20, 0, -60 * a),
        f'{M}LeftForeArm': (0, 0, -20 - 30 * max(0.0, -a)),
        f'{M}RightForeArm': (0, 0, -20 - 30 * max(0.0, a)),
    })
    return p


MOVES = {
    'skate': {'frames': 12, 'fps': 14, 'loop': True, 'pose': skate},
}
