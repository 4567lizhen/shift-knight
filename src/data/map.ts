// 世界地图和关卡（2026-11-25 Jacky：「添加世界地图：起点为机械城堡边缘的一个中世纪风格的村庄，玩家点击选择下一步的关卡，
// 机械城堡占据地图大部分，分成多层（目前是三层），从地下室一直到塔顶。机械城堡的整体地图的美术设计和分区参考游戏哈迪斯」）。
// 规则在 src/rules/runMap.ts，画在 src/game/scenes/MapScene.ts。屏幕像素（1280×720）。数都是假设。

export const MAP = {
  /**
   * 2026-11-25 Jacky：「游戏形式应该是给玩家十分钟的发育时间，然后十分钟结束，BOSS 出现，玩家要打 BOSS，玩家打得过这一层的 BOSS 就能进入下一层」。
   * 所以：三层（地下室、熔炉、塔顶），每层一关，左右两个选一个（普通 / 精英）；每层从 0 计时，floorSec 秒时这一层的 BOSS 进场、刷怪停；
   * 打赢 BOSS 清场回地图进下一层，打赢第三层通关。等级、改造、生命带到下一层。（原来是一局 10 分钟切成四个 2 分钟小关 + 塔顶 BOSS，理解错了）
   * 每层有 eliteChance 的概率其中一个是精英关
   */
  // 2026-11-27 Jacky 取消了世界地图（按顺序一层层打），没法再左右选，精英关一起拿掉：eliteChance 0.7 → 0
  plan: { floors: [1, 1, 1] as readonly number[], eliteChance: 0 },
  /**
   * 每一关开打后第几秒 BOSS 进场、刷怪停。2026-11-28 Jacky 先改成两分钟（原来 600），
   * 试玩后又改成五分钟：「把这个游戏时间改成五分钟吧，我发现两分钟确实发育时间太短了」
   */
  floorSec: 300,
  /**
   * 出怪时间线原来按一关 10 分钟写（怪表的 appearAt / fadeFrom / fadeTo、各层 timeOffset 都是这条线上的秒数）。
   * 2026-11-28 Jacky：普通模式 BOSS 提前进场，出怪顺序按比例压进 floorSec（「为了让其他玩家和评委尽快能玩到游戏的核心内容」），
   * 即出场时间 × floorSec / timelineSec（五分钟 = 1/2）；刷怪密度和精英间隔照真实时间不压。
   * 无尽模式的节奏不动：关卡选择直接开的无尽照原来的时间线；打完 BOSS 接着打无尽，从这条线的第 timelineSec 秒接上（和改之前一样）
   */
  timelineSec: 600,
  /**
   * 每层多难（下标 = 第几层 − 1）：刷怪时间线从 timeOffset 秒起（后面的层开局就有后期的怪种、刷得更快），小怪生命 × hpMul，
   * BOSS 生命 × bossHpMul（这一层自己的 BOSS：第一关污泥巨蛇、第二关 MK II；机械狂人也吃它）。数都是假设
   * dmgMul：这一层小怪打骑士的伤害倍数（撞人、甲虫炮弹；BOSS 的招不算）。
   * 2026-11-29 Jacky：「增加第一关的敌人伤害和boss血量」→ 第一关 dmgMul 1 → 1.4、bossHpMul 0.5 → 1.5
   * （巨蛇原来按小怪的 hpMul 算血、等于 ×1，现在改按 bossHpMul，所以实际是 1560 → 2340 血，多五成；0.5 是巨蛇之前给机械狂人定的，第一关已经没有机械狂人）。假设
   * 同一天 Jacky 又说：「所有boss的生命值翻倍」→ 三层的 bossHpMul 都 × 2（1.5 → 3、0.8 → 1.6、1.2 → 2.4）：巨蛇 4680、MK II 和机械狂人都翻倍
   */
  // rateMul：普通模式这一层刷怪速度的倍数（SPAWN.normal，2026-11-28 每关都从低速起刷，后面的层整体快一点）
  difficulty: [
    { timeOffset: 0, hpMul: 1, bossHpMul: 3, rateMul: 1, dmgMul: 1.4 },
    { timeOffset: 180, hpMul: 1.8, bossHpMul: 1.6, rateMul: 1.25, dmgMul: 1 },
    { timeOffset: 300, hpMul: 3, bossHpMul: 2.4, rateMul: 1.5, dmgMul: 1 },
  ] as readonly { timeOffset: number; hpMul: number; bossHpMul: number; rateMul: number; dmgMul: number }[],
  /**
   * 每层的 BOSS（下标 = 第几层，0 是村庄没有）：2026-11-27 Jacky 定第一关是污泥巨蛇（SERPENT），第二、三关还没设计，先照旧是机械狂人
   */
  bosses: ['', 'serpent', 'malvex', 'malvex'] as readonly string[],
  /** 精英关：刷出来的怪每只有 eliteRate 的概率变精英；打完多升一级 */
  elite: { eliteRate: 0.06, bonusLevels: 1 },
  /** 每层的名字和代表色（地图上画分区、关卡开头报幕用） */
  floors: [
    { name: 'THE VILLAGE', color: 0xe8a93a },
    { name: 'THE UNDERWORKS', color: 0x7cff4f },
    { name: 'THE FORGE', color: 0xff7a2a },
    { name: 'THE SPIRE', color: 0xd0302a },
  ] as readonly { name: string; color: number }[],
  /** 地图背景图（美术到了就用图；manifest 编号）。没到前代码画城堡剖面 */
  bgId: 'map_bg',
  /** 节点位置：左右两条路离中线多远；每层竖直范围（上、下），村庄和 BOSS 的 y */
  layout: { laneDx: 190, bands: [[0, 0], [470, 600], [250, 380], [70, 170]] as readonly [number, number][], villageY: 660, bossY: 120 },
  /** 打赢这一层的 BOSS 后：多久后回地图（秒，世界时间） */
  clearSec: 2.6,
  /** 进场：骑士在地上躺着 → 站起来 → 起跑（有 knight_px_standup 的图就播图；没有就用代码的占位：暗着亮起来、冒烟、点火冲出去） */
  intro: { id: 'knight_px_standup', riseSec: 1.1, dashAt: 1.3, endSec: 1.6, puff: 10 },
  /**
   * BOSS 试打（网址 ?bossonly，2026-11-29 Jacky：「给我一个特殊的通道，让我进去三秒钟之后，boss 直接从地上面上钻出来，
   * 不要有任何其他小怪，只有 boss。然后我默认开局，我拥有所有的这个武装和升级」）：
   * 骑士站起来能操作以后 afterSec 秒，BOSS 出场（巨蛇 = 破土那一下；破土前的地面震照正式流程，算在这几秒里）
   */
  bossTest: { afterSec: 3 },
} as const;
