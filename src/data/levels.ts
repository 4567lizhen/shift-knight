import type { EnemySpec } from './balance';
import type { FogLook } from './fog';
import { FORGE } from './forge';
import { FORGE_BESTIARY, FORGE_ENEMIES } from './forgeEnemies';
import { STEER_ON_SAND, type SteerColors } from './hud';
import { MAP } from './map';

/**
 * 关卡选择（2026-11-27 Jacky：「关卡选择的界面目前一共有四关。第零关是新手教学。第一就是废弃的地牢。第二关是锻造室。第三关是城堡顶部」）。
 * 每关单独开打（不继承上一关的等级，主线默认，Jacky 没定）。floor：对应 MAP.floors / MAP.difficulty 的第几层（0 = 村庄教学关）。
 * coverId / terrainId：卷轴封面、地形小图（关卡选择美术会话出，没到之前代码画占位）；comicAfter：普通模式通关后播第几组漫画（1 是开场，见 COMICS）。
 * terrain：展开卷轴里「地形」那一格的说明（英文，比赛版只做英文）
 */
export interface LevelDef {
  id: number;
  name: string;
  color: number;
  floor: number;
  tutorial: boolean;
  /** 打完直接接着开哪一关（关卡选择开的局；只有教学关练完接第一关）；不写 = 打完就结算 */
  next?: number;
  /**
   * 封起来了（2026-11-29 Jacky：「把第三关封起来，不要拿第一关的内容放到第三关」）：关卡选择里一直锁着、点不开，
   * 游戏里也不建（没有场地模块，map = null）。有了自己的场地再打开
   */
  sealed: boolean;
  terrain: string;
  coverId: string;
  terrainId: string;
  comicAfter: number | null;
  /** 这一关的 BOSS（图鉴编号；村庄没有） */
  boss: string;
  /**
   * 这一关的场地模块（src/game/levels/，2026-11-28 Jacky：「每一关都应该有自己独立的地图独立的光照独立的敌人……代码层面上应该是完全独立的」）：
   * 开哪一关就只建哪一关的模块，别的关的东西一件都不建。null = 还没有自己的场地（第三关，封着）
   */
  map: LevelMap | null;
  /** 曲子：single = 单轨放（村庄），否则走分层音乐引擎；ambience = 环境音循环（没有就 null） */
  music: { id: string; single: boolean; ambience: string | null };
  /**
   * 打不打暗处那套光照（村庄是白天，不打）、要不要雾和暗角。
   * fog：false = 没有；true = 原来那两层滚动的噪声雾；'fluid' = 贴地的流体雾（2026-11-28，数在 src/data/fog.ts）
   */
  lit: boolean;
  fog: boolean | 'fluid';
  /** 流体雾平时有多浓（乘在 FOG_FLUID.base.amount 那个位置上；不写 = 照 FOG_FLUID）。0 = 平时没有雾，只有这一关自己喷出来的（锻造室的蒸汽陷阱） */
  fogAmount?: number;
  /** 流体雾整套换个样子（锻造室的蒸汽：画在角色上面、有高度、更浓，FORGE.steam.look）；不写 = FOG_FLUID.look */
  fogLook?: Partial<FogLook>;
  vignette: boolean;
  /** 这一关自己的怪（关卡选择列「会出哪些怪」用；游戏里由关卡模块的 Level.enemies 给）；不写 = 第一关那批 ENEMIES */
  enemies?: Readonly<Record<string, EnemySpec>>;
  /**
   * 统一调色（2026-11-29 Jacky 看过美术会话的三关调色对照图点头：「可以，照这个接」「都可以接」；src/game/grade.ts）：
   * lut = 调色表的图编号；场景吃满，骑士、怪、掉落物只吃 actors；界面不调。不写 = 不调色
   */
  grade?: { lut: string; actors: number };
  /** 骑士脚下方向圈换色（地面跟黄铜 / 橙色撞色的关；src/data/hud.ts）。不写 = 照 UI.steerRing */
  steer?: SteerColors;
}

export type LevelMap = 'village' | 'dungeon' | 'forge';

/** 各关自己的场地、曲子、光照（按关卡编号） */
const LEVEL_LOOK: Record<number, Pick<LevelDef, 'map' | 'music' | 'lit' | 'fog' | 'fogAmount' | 'fogLook' | 'vignette' | 'enemies' | 'grade' | 'steer'>> = {
  0: { map: 'village', music: { id: 'music_village', single: true, ambience: 'amb_village' }, lit: false, fog: false, vignette: false, grade: { lut: 'village_lut', actors: 0.35 }, steer: STEER_ON_SAND },
  // 2026-11-28 Jacky 点头：第一关先换成贴地的流体雾（第三关暂时借地牢的场地，跟着一起）；锻造室有自己的蒸汽，先不动
  1: { map: 'dungeon', music: { id: 'music_main', single: false, ambience: null }, lit: true, fog: 'fluid', vignette: true, grade: { lut: 'dungeon_lut', actors: 0.35 } },
  // 2026-11-29 Jacky 定的新设计：雾只从地下升起来的蒸汽陷阱里喷出来（第一关那种流体雾，「一开始没有」）——平时没有雾
  // 2026-11-30：第二关有了自己的战斗曲 music_forge（Jacky 在音频会话三轮小样里挑的 E2，complextro，F 小调接 MK II），原来借第一关的 music_main
  2: { map: 'forge', music: { id: 'music_forge', single: false, ambience: null }, lit: true, fog: 'fluid', fogAmount: 0, fogLook: FORGE.steam.look, vignette: true, enemies: FORGE_ENEMIES, grade: { lut: 'forge_lut', actors: 0.35 } },
  // 第三关封着（sealed）：还没有自己的场地、曲子、调色，不再借地牢的。这几项只是占位，游戏里不会建这一关
  3: { map: null, music: { id: '', single: true, ambience: null }, lit: false, fog: false, vignette: false },
};

export const LEVELS: readonly LevelDef[] = [
  { id: 0, floor: 0, tutorial: true, next: 1, sealed: false, comicAfter: null, terrain: 'A village at the edge of the castle. Training dummies only - learn to shift.' },
  { id: 1, floor: 1, tutorial: false, sealed: false, comicAfter: 2, terrain: 'An abandoned dungeon in the dark. Glowing acid pools burn anyone who wades through.' },
  { id: 2, floor: 2, tutorial: false, sealed: false, comicAfter: 3, terrain: 'The forge: five steel halls over molten iron, falling pillars and floors that sink into it. Only machines here.' },
  { id: 3, floor: 3, tutorial: false, sealed: true, comicAfter: 4, terrain: 'The top of the spire, where Malvex waits. Only the strongest machines remain.' },
].map((l) => ({
  ...l,
  name: MAP.floors[l.floor].name,
  color: MAP.floors[l.floor].color,
  // 每关的 BOSS（图鉴键）：第一关污泥巨蛇、第二关 MK II（2026-11-30 原来还写着 'boss' = 第三关的 Malvex，关卡选择里第二关的 BOSS 卡是 Malvex 的占位）、第三关 Malvex
  boss: ['', 'serpent', 'mk2', 'boss'][l.id],
  ...LEVEL_LOOK[l.id],
  coverId: `ui_lvl_cover_${l.id}`,
  terrainId: `ui_lvl_terrain_${l.id}`,
}));

/**
 * 四格漫画（美术会话出图，`comic_<组>_<格>`，1536×1024，按 16:9 显示）：第 1 组开场（第一次按 START、进关卡选择之前），
 * 第 2–4 组是第 1–3 关普通模式通关后。每格停多久不限，点一下 / 空格 / 回车翻下一格，Esc 或按住跳过整组；
 * fadeSec：换格时黑一下多久；panels：每组几格
 */
/**
 * 漫画（src/game/scenes/ComicScene.ts）。panels：旧的单格图每组几格（comic_<组>_<格>）。
 * 整页（2026-11-28 改版）：comic_page_<组>_<页>，一格格亮——每格亮 panelFadeSec 秒；没亮的格子盖纸色（取页面 paperAt 那一点，
 * 读不到用 paperFallback），往外多盖 coverPad 页面像素连黑框一起盖住；页码小点离屏幕底 pageDotsBottom 美术像素（落在页边的纸上）。数是假设
 */
export const COMICS = {
  /**
   * 2026-11-28 Jacky：「四个漫画先从游戏的里面踢出去。现在四个漫画的画风以及细节完全达不到我的标准」→ 关掉：开场、通关后都不放。
   * 图和播放器都留着（不加载），以后重画了把这里改回 true
   */
  enabled: false,
  opening: 1, panels: 4, fadeSec: 0.25, skipHoldSec: 0.6,
  pagePrefix: 'comic_page_', panelFadeSec: 0.35, coverPad: 8, paperAt: [10, 10] as [number, number], paperFallback: 0xebe5d6, pageDotsBottom: 6,
};

/**
 * 图鉴（英文）：每种敌人的名字和一句话介绍。数值（生命、速度、伤害）从 ENEMIES / BOSS 读。
 * 'boss' = 机械狂人 Malvex
 */
export const BESTIARY: Record<string, { name: string; blurb: string }> = {
  dummy: { name: 'Training Dummy', blurb: 'Straw and planks. It never hits back.' },
  cog_rat: { name: 'Cog Rat', blurb: 'Fast, weak and always in a swarm. Gears where its ribs should be.' },
  goblin_wild: { name: 'Wild Goblin', blurb: 'A goblin Malvex has not rebuilt yet. Clumsy, but it keeps coming.' },
  rivet_goblin: { name: 'Rivet Goblin', blurb: 'Bolted into iron plates. Slow to fall, sways as it walks.' },
  steel_bat: { name: 'Steel Bat', blurb: 'Circles in, then dives. Hard to pin down at low gears.' },
  iron_boar: { name: 'Iron Boar', blurb: 'Stops, aims, then charges in a straight line. Step aside.' },
  mortar_beetle: { name: 'Mortar Beetle', blurb: 'Keeps its distance and lobs shells. Watch the ground for the warning ring.' },
  // 猛犬（2026-12-02 加的；名字和介绍是占位，造型定了再改）
  hound: { name: 'Sludge Hound', blurb: 'Hunts in packs. When you hear the howl, shift up and outrun the sprint.' },
  boss: { name: 'Malvex', blurb: 'The mad tinkerer who rebuilt the beasts. Flame cones, summons, and a brutal charge.' },
  serpent: { name: 'Sludge Serpent', blurb: 'A sewer snake mutated by radiation. Break its body ring by ring, then strike the head.' },
  mk2: { name: 'MK II', blurb: "Malvex's walking war machine. Three phases: guns and missiles on legs, a dashing cockpit, then a spinning laser core." },
  // 第二关锻造室自己的机器（src/data/forgeEnemies.ts）
  ...FORGE_BESTIARY,
};

/**
 * 关卡选择界面的摆法（美术像素，屏幕 640×360；画在 src/game/scenes/LevelSelectScene.ts）。
 * 素材是 Jacky 选的 B 版「铆钉铁板 + 铜管」（关卡选择美术会话 2026-11-28，交付说明 docs/调研/关卡选择/交付.md）；
 * 每张图里的留空区域（卷轴的画面窗口 / 铭牌、铁板的内容区、方块的透明窗口、详情卡的大图框 / 名字 / 说明）写在 manifest 条目里，代码直接读。
 * title：标题牌离屏幕顶；scroll：卷轴离屏幕顶 y、卷轴之间 gap、选中时往上提 lift；back：返回键离左边、离底边；
 * sheet：展开的铁板比屏幕正中往下挪 dy、标题牌压在铁板上沿往上 titleDy、展开用 openSec 秒；tile：敌人方块边长、间距、一排几个。数是假设
 */
export const LEVEL_UI = {
  /**
   * 第几关以内不用先打过前一关就能进。2026-11-28 Jacky 让先开第二关（「我现在第一关打不过去，玩不了第二关」）；
   * 2026-11-30 Jacky 定了比赛版就这样：「开放所有关卡」——打分的人大多打不通第一关，第二关的新东西要让他们直接看得到。
   * 第三关封着（LEVELS[3].sealed，Jacky：「第三关我们不做」），不受这个影响。0 = 照常按通关解锁
   */
  openUpTo: 2,
  dim: 0.55,
  title: { id: 'ui_lvl_title', y: 4 },
  scroll: { id: 'ui_lvl_scroll', y: 52, gap: 24, lift: 4 },
  lockBig: 'ui_lvl_lock_big',
  back: { id: 'ui_lvl_back', x: 8, bottom: 8 },
  sheet: { id: 'ui_lvl_sheet', rollerId: 'ui_lvl_roller', openSec: 0.32, dy: 8, titleDy: -16 },
  terrainFrame: 'ui_lvl_terrain_frame',
  /** selId：悬停 / 选中时换成的亮金框（关卡选择美术会话 2026-11-28 补交，形状和窗口跟 ui_lvl_tile 一样） */
  tile: { id: 'ui_lvl_tile', selId: 'ui_lvl_tile_sel', size: 40, gap: 6, perRow: 6 },
  bossTile: { id: 'ui_lvl_tile_boss' },
  card: { id: 'ui_lvl_card' },
  lock: { id: 'ui_lvl_lock' },
  button: { id: 'ui_menu_button', gap: 8 },
  /**
   * 放不下的说明文字：框外不画、右边一根滚动条（2026-11-28 Jacky，src/game/scrollBox.ts）。美术像素：
   * bar 宽、离字 gap；轨道暗色半透明，滑块黄铜色、悬停 / 拖动时亮金；minThumb 滑块最短；step 滚轮一格滚几格。
   * textInset：详情卡文字区往里收几格（左、上），原来贴着图框和名牌
   */
  scrollBar: { bar: 2, gap: 3, track: 0x140e0c, trackAlpha: 0.9, thumb: 0xc8913a, thumbHot: 0xffd27a, minThumb: 8, step: 8 },
  cardTextInset: [3, 2] as [number, number],
  /** 敌人图鉴用哪张图（默认 enemy_<种类>） */
  enemyTex: { dummy: 'enemy_px_dummy', boss: 'boss_malvex', serpent: 'serpent_head', mk2: 'mk2_walker' } as Record<string, string>,
  /**
   * 图鉴里这一种的「打倒过几只 / 解锁没」记在存档的哪个键下：MK II 的内核被打掉时记在 'boss' 名下（它的部位都是 kind = 'boss' 的敌人，
   * src/game/levels/mk2.ts），以前打倒过的次数照算。第三关的 Malvex 也是 'boss'，第三关封着、不会和它混
   */
  killKey: { mk2: 'boss' } as Record<string, string>,
  ink: 0xf0e2c0, dimInk: 0x8a7a68,
};
