"""MK II 弹药和爆炸的汇总（给 Jacky 看）：游戏里的大小拼一张场景 + 每样逐帧 + 两张动图。读 public/assets/art/bosses/mk2/mk2_fx_*。

    python tools/art/mk2_ammo_summary.py   → review/美术样张/锻造室/MKII_弹药_汇总.png + MKII_导弹落地.gif + MKII_火箭8向.gif
"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mk2_ammo_samples as SMP  # noqa: E402
import px_scene_summary as SUM  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
OUT = ROOT / 'review' / '美术样张' / '锻造室'
MAN = {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}


def frames(eid, glow=True):
    e = MAN[eid]
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    g = Image.open(ASSETS / MAN[eid + '_glow']['path']).convert('RGBA') if glow and eid + '_glow' in MAN else None
    w, h = e['frameWidth'], e['frameHeight']
    out = []
    for i in range(e['frames']):
        f = sh.crop((i * w, 0, i * w + w, h))
        if g:
            f.alpha_composite(g.crop((i * w, 0, i * w + w, h)))
        out.append(f)
    return out, e['origin']


def put(sc, im, origin, x, y):
    sc.alpha_composite(im, (int(round(x - origin[0] * im.width)), int(round(y - origin[1] * im.height))))


def main():
    W, H = 640, 260
    sc = SMP.deck(W, H)
    walker = SMP.frame('mk2_walker')
    knight = SMP.frame('knight_px_run_south_east')
    sc.alpha_composite(walker, (95 - walker.width // 2, 248 - walker.height))
    sc.alpha_composite(knight, (330 - knight.width // 2, 225 - knight.height))
    mb, mbo = frames('mk2_fx_missile_blast')
    rb, rbo = frames('mk2_fx_rocket_blast')
    md, mdo = frames('mk2_fx_missile_down')
    mu, muo = frames('mk2_fx_missile_up')
    rk, rko = frames('mk2_fx_rocket')
    bl, blo = frames('mk2_fx_bullet')
    sm, smo = frames('mk2_fx_rocket_smoke', glow=False)
    sp, spo = frames('mk2_fx_hit_spark')
    lm, lmo = frames('mk2_fx_laser_muzzle')
    le, leo = frames('mk2_fx_laser_end')
    put(sc, mb[3], mbo, 540, 230)
    put(sc, rb[3], rbo, 440, 120)
    put(sc, md[0], mdo, 380, 150)
    put(sc, md[1], mdo, 470, 60)
    put(sc, mu[0], muo, 60, 40)
    put(sc, mu[2], muo, 85, 20)
    for k, (x, y) in enumerate(((300, 60), (320, 66), (338, 74))):
        put(sc, sm[min(5, 1 + k * 2)], smo, x, y)
    put(sc, rk[4 * 7], rko, 370, 90)                           # 东北
    for x, y in ((190, 160), (215, 170), (240, 180)):
        put(sc, bl[0], blo, x, y)
    put(sc, sp[1], spo, 318, 200)
    S = SUM.Sheet()
    S.text('MK II 的弹药和爆炸：做好的（颜色 = 铁水橙，激光 = 反应罐的绿）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-30 · 两批都进了 manifest、没提交、还没进游戏看（锻造室在接）。动图另附', SUM.F_S, SUM.DIM)
    S.gap(10)
    S.text('① 游戏里的大小（放大 2 倍 = 屏幕上的样子，拼图）：MK II、骑士、导弹升空 / 落下、火箭 + 尾烟、子弹打中的火花、两种爆炸', SUM.F_H, SUM.GOLD)
    S.image(sc.resize((W * 2, H * 2), Image.NEAREST))
    S.gap(6)

    def strip(title, fs, z, cols=None):
        S.text(title, SUM.F_L, SUM.GOLD)
        w, h = fs[0].size
        cols = cols or len(fs)
        y0 = S.y
        for i, f in enumerate(fs):
            b = Image.new('RGBA', f.size, (44, 48, 60, 255))
            b.alpha_composite(f)
            b = b.resize((w * z, h * z), Image.NEAREST)
            S.items.append(('i', SUM.PAD + (i % cols) * (w * z + 8), y0 + (i // cols) * (h * z + 8), b))
        S.y = y0 + (-(-len(fs) // cols)) * (h * z + 8) + 10
    strip('② 导弹爆炸（7 帧，放大 2 倍）：火星 → 闪光 → 火球 + 黑烟 + 地上一圈尘土 → 烧下去、烟缩成几团', mb, 2)
    strip('③ 火箭爆炸（7 帧，放大 2 倍），同一种画法小一号', rb, 2)
    strip('④ 火箭 8 个方向（每个方向第 1 帧，放大 5 倍）：东、东南、南、西南、西、西北、北、东北；每个方向 4 帧尾焰循环', [rk[4 * k] for k in range(8)], 5)
    strip('⑤ 导弹升空 / 落下（各 4 帧尾焰循环，放大 5 倍）', mu + md, 5)
    strip('⑥ 子弹（3 帧）、尾烟（6 帧）、子弹打中的火花（3 帧），放大 6 倍', bl + sm + sp, 6)
    strip('⑦ 激光枪口、激光打到的地方（各 4 帧循环，放大 6 倍）；光束本身代码按 8 格横截面一格格画，三种亮度轮着换', lm + le, 6)
    import px_impact_fx as FX
    cr, _ = frames('mk2_fx_stomp_crack')
    du, _ = frames('mk2_fx_stomp_dust', glow=False)
    st = []
    for i in range(4):
        t = FX.floor_bg(150, 150, frame=4, x=40, y=20)
        t.alpha_composite(cr[i])
        t.alpha_composite(du[i])
        st.append(t)
    strip('⑧ 踩踏（4 帧，放大 2 倍，垫钢板地面）：三道爪印往外裂开 + 一圈灰尘往外推、散成一团团（裂纹和灰尘都在半径 65 格以内 = 伤害圈）', st, 2)
    lb, _ = frames('mk2_fx_leg_blast')
    strip('⑨ 跪下炸腿（7 帧，放大 2 倍）：两条腿各放一团、错开几帧；半径 260 那圈冲击波代码画（我给了每帧的配色）', lb, 2)
    pf, _ = frames('mk2_fx_pulse_flash')
    strip('⑩ 内核脉冲中心的爆闪（6 帧，放大 3 倍）：小绿光球炸开再缩回；往外推的那圈代码画（我给了每帧的配色）', pf, 3)
    S.text('没做好的、没验证的', SUM.F_H, SUM.GOLD)
    for t in ('· 火箭只有 8 个方向（PixelLab 一次最多出 8 个），没有 16 个。',
              '· 子弹打中的火花只有 3 帧（要 4–5 帧）：补帧补出来的其余几帧散成了黑点，没要。',
              '· 两种爆炸最后两帧，地上那圈尘土在原图里散成一圈点线（落地溅开被你说粗糙的那种），剪掉了，所以最后只剩火球和烟。',
              '· 踩踏的缝原图最远伸到 81 格，比伤害圈大，最后一帧只露到 66 格以内；灰尘圈原动画后面几帧散成小点，只用前 4 帧。',
              '· 跪下炸腿最后两帧，地上那圈散成一根细线，剪掉了（火球两边贴地还剩一两根细火丝）。',
              '· 都还没进游戏看。PixelLab：样图约 200 次，两批全套约 340 次（余额约 1933）。'):
        S.text(t, SUM.F_S, SUM.INK)
    im = S.render()
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / 'MKII_弹药_汇总.png'
    im.save(p, optimize=True)
    print('→', p.relative_to(ROOT), im.size)
    # 动图：导弹落下 → 爆炸（地板上，放大 3 倍）
    g = []
    base = SMP.deck(160, 140)
    for k in range(10):
        t = base.copy()
        put(t, md[k % 4], mdo, 80, 30 + k * 10)
        g.append(t.resize((480, 420), Image.NEAREST).convert('RGB'))
    for k in range(len(mb) + 4):
        t = base.copy()
        if k < len(mb):
            put(t, mb[k], mbo, 80, 125)
        g.append(t.resize((480, 420), Image.NEAREST).convert('RGB'))
    g[0].save(OUT / 'MKII_导弹落地.gif', save_all=True, append_images=g[1:], duration=70, loop=0)
    g = []
    for k in range(32):
        t = SMP.deck(80, 70)
        put(t, rk[k], rko, 40, 35)
        g.append(t.resize((320, 280), Image.NEAREST).convert('RGB'))
    g[0].save(OUT / 'MKII_火箭8向.gif', save_all=True, append_images=g[1:], duration=120, loop=0)
    print('动图 2 张')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
