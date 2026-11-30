"""第二关（锻造室）美术汇总：现有素材一张图看完，每件标状态。能重跑——素材、manifest 变了再跑一遍就是最新的。

2026-11-29 Jacky：「另一个对话正在处理第二关的美术，它一会会把他的任务交给你，你完整地做一个第二关的美术汇总然后接着开发」。

    python tools/art/forge_art_summary.py      → review/美术样张/锻造室/第二关_美术汇总.png + 屏幕上打一份数量统计

状态（每件右下角的色块）：
  在用   = 游戏里现在就在用
  待提交 = 在用，但美术这边有一版改过的图还没提交（去警示条那批）
  没合并 = 锻造室会话交过来的，在它的分支上（Jacky 认了样板），还没合进主仓库
  待接   = 素材导出了、在真游戏里临时摆过，等代码接
  停用   = 游戏里还在用，但 Jacky 定了不要（第二关不要墙），等代码拿掉
  待看   = 样板 / 概念图，Jacky 还没看或还没挑
  没接   = 导出登记了，游戏里没用到
  没通过 = Jacky 看过，没通过
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
ASSETS = ROOT / 'public' / 'assets'
WT = ROOT / '.claude' / 'worktrees' / 'forge-level-230b23'          # 锻造室会话的分支（没合并）：新地板样板在这里
OUT = ROOT / 'review' / '美术样张' / '锻造室' / '第二关_美术汇总.png'
CHIP = {'在用': (70, 150, 90), '待接': (60, 160, 170), '待提交': (200, 160, 50), '没合并': (140, 90, 190), '待看': (70, 120, 200), '没接': (110, 110, 118), '停用': (150, 100, 60), '没通过': (200, 70, 60)}
PANEL = (44, 42, 52)


def load(man_path):
    return {a['id']: a for a in json.loads(Path(man_path).read_text(encoding='utf-8'))['assets']}


def frame(M, eid, base=ASSETS, i=0, strip=1):
    """manifest 里的一条 → 第 i 帧（strip > 1 = 连着取几帧拼一排）。"""
    e = M[eid]
    im = Image.open(Path(base) / e['path']).convert('RGBA')
    w, h = e.get('frameWidth', im.width), e.get('frameHeight', im.height)
    n = max(1, im.width // w)
    fs = [im.crop((k * w, 0, k * w + w, h)) for k in range(i, min(n, i + strip))]
    out = Image.new('RGBA', (sum(f.width for f in fs) + 2 * (len(fs) - 1), h), (0, 0, 0, 0))
    x = 0
    for f in fs:
        out.alpha_composite(f, (x, 0))
        x += f.width + 2
    return out, n


def cell(im, label, status, z=2, sub=''):
    im = im.resize((im.width * z, im.height * z), Image.NEAREST) if z != 1 else im
    f, fs = SUM.font(24, True), SUM.font(20)
    d0 = ImageDraw.Draw(Image.new('RGB', (4, 4)))
    w = max(im.width + 20, int(d0.textlength(label, font=f)) + 20, int(d0.textlength(sub, font=fs)) + 90)
    c = Image.new('RGB', (w, im.height + 78), PANEL)
    c.paste(im.convert('RGB'), ((w - im.width) // 2, 8), im if im.mode == 'RGBA' else None)
    d = ImageDraw.Draw(c)
    d.text((10, im.height + 14), label, font=f, fill=SUM.INK)
    d.text((10, im.height + 46), sub, font=fs, fill=SUM.DIM)
    tw = int(d.textlength(status, font=fs))
    d.rectangle((w - tw - 18, im.height + 44, w - 6, im.height + 72), fill=CHIP[status])
    d.text((w - tw - 12, im.height + 46), status, font=fs, fill=(250, 250, 250))
    return c


def rows(S, cells, gap=10):
    """一排排往下放，放不下就换行；同一行底对齐。"""
    line, x = [], SUM.PAD
    lines = []
    for c in cells:
        if x + c.width > SUM.W - SUM.PAD and line:
            lines.append(line)
            line, x = [], SUM.PAD
        line.append(c)
        x += c.width + gap
    if line:
        lines.append(line)
    for line in lines:
        h = max(c.height for c in line)
        x = SUM.PAD
        y = S.y
        for c in line:
            S.items.append(('i', x, y + h - c.height, c))
            x += c.width + gap
        S.y = y + h + gap


def main():
    M = load(ASSETS / 'manifest.art.json')
    S = SUM.Sheet()
    cnt = {k: 0 for k in CHIP}

    def add(cells, eid, label, status, z=2, sub=None, base=ASSETS, MM=None, strip=1):
        MM = MM or M
        if eid not in MM:
            return
        im, n = frame(MM, eid, base, strip=strip)
        cells.append(cell(im, label, status, z, sub if sub is not None else (f'{n} 帧' if n > 1 else '')))
        cnt[status] += 1

    S.text('第二关（锻造室）美术汇总', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · 每件右下角的色块是状态：在用 / 待接（素材好了等代码）/ 待提交 / 待看 / 没接 / 停用（定了不要、等代码拿掉）/ 没通过', SUM.F_S, SUM.DIM)
    S.gap(10)

    S.text('一、场地：地面和墙', SUM.F_H, SUM.GOLD)
    c = []
    add(c, 'forge_px_floor', '钢板地砖（旧）', '停用', 2, '换成新地板了', strip=6)
    add(c, 'forge_px_decal', '地面零碎（旧）', '在用', 2, '58 种；新地板不撒它', strip=8)
    add(c, 'forge_px_wall', '北墙墙面', '停用', 2, '不要墙了', strip=2)
    add(c, 'forge_px_cap', '墙顶', '停用', 2, '换成平台的边')
    add(c, 'forge_px_furnace', '炉口', '停用', 2, '墙上的，墙没了')
    add(c, 'forge_px_rim', '沉降地板的收边', '在用', 3, '和新地板不是一套')
    rows(S, c)
    if True:
        MW = M
        WA = ASSETS
        S.text('新地板和机关井口（锻造室会话做的，2026-11-29 交还给美术；已合进主仓库）', SUM.F_L, SUM.INK)
        S.text('Jacky 对它说：「现在地板完全不合格，要做出复杂的地面……金属材质的地板」；样板他认了，后来让主线「合进来」。', SUM.F_S, SUM.DIM)
        c = []
        add(c, 'forge_px_deck', '大钢板', '在用', 1, '16 种，一块 128×96', base=WA, MM=MW, strip=5)
        if 'forge_px_deck' in MW:
            e = MW['forge_px_deck']
            g0 = (e.get('grates') or [16])[0]
            im = Image.open(WA / e['path']).convert('RGBA')
            gr = im.crop((g0 * 128, 0, min(im.width, (g0 + 3) * 128), 96))
            c.append(cell(gr, '铁格栅', '在用', 1, '3 种，底下一盏暗红小灯'))
            cnt['在用'] += 1
        add(c, 'forge_px_socket', '机关井口（盖板滑开）', '在用', 1, '9 帧；机关从洞里升起来', base=WA, MM=MW, strip=5)
        rows(S, c)
        c = []
        add(c, 'forge_px_trough', '铁水槽（带铁框）', '在用', 2, '14 种接法', base=WA, MM=MW, strip=7)
        add(c, 'forge_px_frame', '通用铁框件', '在用', 4, '九宫格', base=WA, MM=MW, strip=9)
        rv0 = ROOT / 'review' / '美术样张' / '锻造室'
        for fn, lab, sub in (('地板_现状_开局.png', '游戏里：旧地板', '现在主仓库里的样子'), ('地板_新_开局.png', '游戏里：新地板', '现在的样子'),
                             ('新框_打光_铁水灌进槽.png', '游戏里：铁水灌进新槽', 'BOSS 战')):
            if (rv0 / fn).exists():
                c.append(cell(Image.open(rv0 / fn).convert('RGB').resize((560, 315), Image.LANCZOS), lab, '停用' if '旧' in lab else '在用', 1, sub))
        rows(S, c)

    S.text('二、场地：机关', SUM.F_H, SUM.GOLD)
    c = []
    
    add(c, 'forge_px_belt_h', '横传送带', '在用', 2, '8 帧一圈', strip=4)
    add(c, 'forge_px_belt_v', '竖传送带', '在用', 2, '11 帧一圈', strip=2)
    add(c, 'forge_px_roller_h', '竖带的滚筒', '在用', 2)
    add(c, 'forge_px_roller_v', '横带的滚筒', '在用', 2)
    add(c, 'forge_px_lever', '拉杆', '在用', 2, '5 帧', strip=5)
    add(c, 'forge_px_vent', '蒸汽口', '在用', 2)
    add(c, 'forge_px_pillar', '落下来的铁柱', '在用', 1)
    add(c, 'forge_px_rod', '锤杆', '没接', 1, '固定锤已去掉')
    add(c, 'forge_px_hammer', '落锤', '没接', 2, '固定锤已去掉；去了警示条')
    add(c, 'forge_px_anvil', '砧板', '没接', 2, '固定锤已去掉；去了警示条')
    rows(S, c)

    mp = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'now_forge_molten_sunk.png'
    if mp.exists():
        S.text('铁水现在的样子（真游戏截图，北厅沉下去的时候）：一条平涂的暗红色带，不流、不亮', SUM.F_L, SUM.INK)
        rows(S, [cell(Image.open(mp).convert('RGB').resize((960, 540), Image.LANCZOS), '沉进铁水的北厅', '在用', 1, '代码画的色块，没有美术素材')])
        cnt['在用'] += 1

    S.text('地图外：铁水海上的钢平台（2026-11-29 Jacky：「A 为主，北墙用 B」，后来又定「对，不要墙」）', SUM.F_H, SUM.GOLD)
    S.text('素材都导出了，在真游戏里临时摆过（截图在 review/美术样张/背景/），等代码接', SUM.F_S, SUM.DIM)
    c = []
    add(c, 'forge_px_molten', '铁水面', '待接', 3, '能平铺，3 档颜色')
    add(c, 'forge_px_crust', '漂着的暗壳', '待接', 2, '8 种', strip=4)
    add(c, 'forge_px_edge_s', '平台南边的侧面', '待接', 2, '横着平铺')
    add(c, 'forge_px_rail_s', '护栏（南边、北边）', '待接', 2, '横着平铺')
    add(c, 'forge_px_rail_e', '东边护栏', '待接', 3, '竖着平铺')
    add(c, 'forge_px_pier', '铁墩', '待接', 2)
    add(c, 'forge_px_post', '转角柱', '待接', 3)
    rows(S, c)
    c = []
    for k in ('gear_big', 'gear_big_b', 'pipe_arc', 'girder', 'islet_boiler', 'islet_crucible', 'gear_small', 'pipe_end', 'chain_post', 'block'):
        add(c, f'forge_px_sunk_{k}', {'gear_big': '大齿轮', 'gear_big_b': '大齿轮 b', 'pipe_arc': '拱形粗管', 'girder': '钢梁', 'islet_boiler': '锅炉小平台',
                                       'islet_crucible': '坩埚小平台', 'gear_small': '小齿轮', 'pipe_end': '断管', 'chain_post': '系缆桩', 'block': '模块'}[k], '待接', 1)
    S.text('泡在铁水里的大件（一共 21 件，这里每种放一张）', SUM.F_S, SUM.DIM)
    rows(S, c)
    c = []
    for k in ('furnace', 'pistons', 'boilers', 'gears', 'bellows'):
        add(c, f'forge_px_nwall_{k}', {'furnace': '砖炉', 'pistons': '活塞', 'boilers': '锅炉', 'gears': '齿轮组', 'bellows': '风箱坩埚'}[k], '没接', 1)
    add(c, 'forge_px_nwall_far', '远景剪影', '没接', 1)
    S.text('北墙机器墙（做完以后 Jacky 定了不要墙，这一层没地方放，先留着）', SUM.F_S, SUM.DIM)
    rows(S, c)

    S.text('二·五、第二关新设计（2026-11-29 Jacky 逐条定的「定稿」）：开局浇铁水、圆池、机关、铁人、漂尸', SUM.F_H, SUM.GOLD)
    S.text('素材都导出了、manifest 登记了，等锻造室关卡会话接（交接笔记在共享笔记里）', SUM.F_S, SUM.DIM)
    c = []
    add(c, 'forge_px_ladle_tilt', '铁水桶：倾斜', '待接', 2, '9 帧', strip=3)
    add(c, 'forge_px_ladle_pour', '铁水桶：一直在浇', '待接', 2, '8 帧循环', strip=3)
    add(c, 'forge_px_ladle_back', '铁水桶：回正、空了', '待接', 2, '8 帧', strip=3)
    add(c, 'forge_px_ladle_splash', '落点溅火星', '待接', 3, '8 帧循环', strip=3)
    add(c, 'forge_px_spill', '往下流的细铁水', '待接', 4, '竖着平铺')
    add(c, 'forge_px_pool', '中厅圆池（空的）', '待接', 1, '铁水由代码画')
    rows(S, c)
    c = []
    add(c, 'ui_px_warn_pulse', '机关警示图标', '待接', 3, '弹出 / 闪 / 缩回', strip=4)
    add(c, 'forge_px_trap', '蒸汽陷阱', '待接', 3)
    add(c, 'forge_px_trap_charge', '蒸汽陷阱：蓄压', '待接', 2, strip=4)
    add(c, 'forge_px_trap_spray', '蒸汽陷阱：喷', '待接', 2, strip=4)
    add(c, 'forge_px_trap_broken', '蒸汽陷阱：打坏', '待接', 3)
    add(c, 'enemy_forge_fab', '制造仓', '待接', 2)
    add(c, 'enemy_forge_fab_open', '制造仓：开门', '待接', 2, strip=4)
    add(c, 'enemy_forge_fab_burst', '制造仓：炸开', '待接', 2, strip=4)
    rows(S, c)
    c = []
    for k, n in (('', '铁人：走'), ('_punch', '铁人：出拳'), ('_slam', '铁人：双拳砸地'), ('_death', '铁人：碎成冷铁块')):
        add(c, f'enemy_iron_man{k}', n, '待接', 3, strip=4)
    for k, n in (('iron_half', '半成品铁人'), ('iron_fist', '铁人断拳'), ('welder', '焊工残骸'), ('roller', '滚轮残骸'), ('ramcart', '翻倒的冲撞车'),
                 ('mk2_leg', 'MK II 断腿'), ('mk2_plate', 'MK II 护甲片')):
        add(c, f'forge_px_float_{k}', n, '待接', 2, '两帧上下浮', strip=2)
    rows(S, c)

    S.text('三、机器', SUM.F_H, SUM.GOLD)
    S.text('上排 = 游戏里摆在墙外的五台（停用）；下排 = 重画成嵌墙的五台和管道（Jacky：「还是很难看呀」）。第二关现在不要墙，这些都不用了', SUM.F_S, SUM.DIM)
    c = []
    for k, n in (('press', '冲压机'), ('pump', '蒸汽泵'), ('tower', '锅炉塔'), ('rack', '零件架'), ('crucible', '坩埚')):
        add(c, f'forge_px_mach_{k}', n, '停用', 1)
    rows(S, c)
    c = []
    for k, n in (('boiler', '嵌墙锅炉'), ('press', '嵌墙冲压机'), ('crucible', '嵌墙坩埚'), ('rack', '嵌墙零件架'), ('pump', '嵌墙蒸汽泵')):
        add(c, f'forge_px_wm_{k}', n, '没通过', 2)
    for k, n in (('l', '管道左弯'), ('h', '管道横段'), ('r', '管道右弯')):
        add(c, f'forge_px_pipe_{k}', n, '没通过', 2)
    rows(S, c)

    S.text('四、敌人（六种，全是机器）', SUM.F_H, SUM.GOLD)
    c = []
    for k, n in (('cog_roller', '滚轮'), ('welder', '焊工'), ('hook_drone', '钩子无人机'), ('boiler_bomb', '锅炉炸弹'), ('slag_mortar', '熔渣迫击炮'), ('ram_cart', '冲撞车')):
        anims = [i for i in M if i.startswith(f'enemy_{k}') and not i.endswith('_glow') and '_elite' not in i]
        st = '待提交' if k == 'ram_cart' else '在用'
        add(c, f'enemy_{k}', n, st, 2, f'{len(anims)} 套动作' + ('；去了警示条' if k == 'ram_cart' else ''))
        if f'enemy_{k}_elite' in M:
            el = [i for i in M if i.startswith(f'enemy_{k}_elite') and not i.endswith('_glow')]
            add(c, f'enemy_{k}_elite', n + '·精英', st, 2, f'{len(el)} 套动作')
    rows(S, c)

    c = []
    add(c, 'fx_px_mortar_shell', '甲虫的炮弹', '在用', 4, '小号（Jacky：「用小的」），翻滚', strip=4)
    add(c, 'fx_px_mortar_blast', '炮弹落地爆炸', '在用', 1, '9 帧，毒绿', strip=5)
    S.text('迫击甲虫的炮弹和爆炸（Jacky：「它没有发射的炮弹……」）：主线已接进游戏（01d0a53）。甲虫本身是第一关的怪；第二关的熔渣迫击炮还是只有预警圈、没有炮弹图', SUM.F_S, SUM.DIM)
    rows(S, c)

    S.text('五、BOSS：MK II', SUM.F_H, SUM.GOLD)
    c = []
    for k, n, st, sub in (('mk2_walker', '步行机甲', '待提交', '走 / 跺 / 扫 / 导弹 / 机枪 / 跪；去了警示条'), ('mk2_cockpit', '驾驶舱', '在用', '本体 / 冲刺 / 开火 + 四层护甲'),
                          ('mk2_core', '炉心', '在用', '本体 / 开火')):
        add(c, k, n, st, 1, sub)
    for k, n in (('mk2_bar_walker', '血条·机甲'), ('mk2_bar_cockpit', '血条·驾驶舱'), ('mk2_bar_core', '血条·炉心')):
        add(c, k, n, '在用', 1)
    rows(S, c)

    S.text('六、概念图', SUM.F_H, SUM.GOLD)
    c = []
    rv = ROOT / 'review' / '美术样张'
    for p, n, st, sub in ((rv / '锻造室' / '概念_1_冷钢地热四周.png', '早先定的概念图', '在用', '北墙一排机器、暖光从四周来'),
                          (rv / '背景' / '概念_A_铁水湖上的钢平台.png', '地图外 A：铁水湖', '在用', 'Jacky 选的（A 为主）'),
                          (rv / '背景' / '概念_B_被机器围住_铁水渠过脚下.png', '地图外 B：机器围墙', '停用', '北墙用过，后来不要墙'),
                          (rv / '背景' / '概念_C_吊在竖井里的工作台.png', '地图外 C：竖井吊台', '没通过', '没选')):
        if p.exists():
            c.append(cell(Image.open(p).convert('RGB').resize((600, 338), Image.LANCZOS), n, st, 1, sub))
            cnt[st] += 1
    rows(S, c)
    S.gap(6)

    S.text('七、Jacky 对第二关说过的（原话）', SUM.F_H, SUM.GOLD)
    for t in ('· 基调：「第二关的那种整体的基调是那种很混乱……周围全都是机器，然后脚下有铁水缓慢流过，就整体的话呈暖色调。然后人物在各种机械敌人的包围中进攻」',
              '· 背景：「目前现在最大的问题就是说我们这个背景做的实在是太差了」「我不知道该怎么去平滑的处理这个地图边缘，以及……没有地图呢后面的这个东西」',
              '· 地板（对锻造室会话）：「现在地板完全不合格，要做出复杂的地面……金属材质的地板」',
              '· 机关（对锻造室会话）：「我以后会在这个游戏的场景中设计很多从地面上升起的这个机械和机关……和地面的材质不冲突，并且美观」',
              '· 机器：「不要把这些机械放到地图外面，先把这些机械放到地图里」；世界观里不放黄黑警示条这类现代工业的东西。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    S.gap(6)
    S.text('八、还没定的', SUM.F_H, SUM.GOLD)
    for t in ('1 圆池：已按 Jacky 定的布局重出（框直径约 508、铁水面 396），锻造室已接进 main。',
              '1b 铁人个头：Jacky 11-29「就这样，不用放大」（和骑士一样高、宽一倍）。走路中间身子会侧过去一点，他还没说。',
              '2 地图外这一整套（不要墙）由锻造室关卡会话接进代码（主线 11-29 转过去了）。',
              '3 机关升起现在是整张图往上挪（代码）；嫌硬的话要出逐帧。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    S.gap(6)
    S.text('九、还没做的美术活', SUM.F_H, SUM.GOLD)
    for t in ('· 护栏边上的小件（小炉子、阀门、桩头）、前景剪影（吊链、管道弯头、横梁），在出。',
              '· 铁水和暗壳不会动：要接上第一关毒液那个液面效果（代码）；火星、热气还没做。',
              '· 工段交界的铆钉边（forge_px_rim）换成和新地板一套的。',
              '· 钢板再加种类：16 种缩小看还认得出重复。',
              '· 新地板上的地面零碎：烟灰、铁屑、油污的大片痕迹。',
              '· 别的尺寸的机关井口：现在只有 96×64 一种。',
              '· 去警示条那批（冲撞车、精英冲撞车、MK II 步行机甲、落锤、砧板）还没提交。',
              '· 熔渣迫击炮（第二关）发射时只有预警圈，没有炮弹图（主线 11-29 发现，还没人提要不要做）。',
              '· 俯角普查里第二关还剩的：滚轮是平视；另有几件存疑。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)
    print('→', OUT.relative_to(ROOT), out.size)
    print('件数', cnt)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
