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
  terrain: string;
  coverId: string;
  terrainId: string;
  comicAfter: number | null;
  /** 这一关的 BOSS（图鉴编号；村庄没有） */
  boss: string;
}

export const LEVELS: readonly LevelDef[] = [
  { id: 0, floor: 0, tutorial: true, comicAfter: null, terrain: 'A village at the edge of the castle. Training dummies only - learn to shift.' },
  { id: 1, floor: 1, tutorial: false, comicAfter: 2, terrain: 'An abandoned dungeon in the dark. Glowing acid pools burn anyone who wades through.' },
  { id: 2, floor: 2, tutorial: false, comicAfter: 3, terrain: 'The forge: five steel halls on belts, drop hammers and floors that sink into molten iron. Only machines here.' },
  { id: 3, floor: 3, tutorial: false, comicAfter: 4, terrain: 'The top of the spire, where Malvex waits. Only the strongest machines remain.' },
].map((l) => ({
  ...l,
  name: MAP.floors[l.floor].name,
  color: MAP.floors[l.floor].color,
  boss: ['', 'serpent', 'boss', 'boss'][l.id],
  coverId: `ui_lvl_cover_${l.id}`,
  terrainId: `ui_lvl_terrain_${l.id}`,
}));

/**
 * 四格漫画（美术会话出图，`comic_<组>_<格>`，1536×1024，按 16:9 显示）：第 1 组开场（第一次按 START、进关卡选择之前），
 * 第 2–4 组是第 1–3 关普通模式通关后。每格停多久不限，点一下 / 空格 / 回车翻下一格，Esc 或按住跳过整组；
 * fadeSec：换格时黑一下多久；panels：每组几格
 */
export const COMICS = { opening: 1, panels: 4, fadeSec: 0.25, skipHoldSec: 0.6 };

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
  cog_roller: { name: 'Cog Roller', blurb: 'A brass cog with a grudge. Fast and heavy, it overshoots every turn.' },
  welder: { name: 'Welder Bot', blurb: 'Stops close, its torch flares, then a short jet of fire. Watch for the magenta cone.' },
  hook_drone: { name: 'Hook Drone', blurb: 'Steals the parts you leave on the floor. Shoot it down and they come back with interest.' },
  ram_cart: { name: 'Ram Cart', blurb: 'Aims, then rams in a straight line. Lure it under a hammer or onto a sinking floor.' },
  boiler_bomb: { name: 'Boiler Bomb', blurb: 'Builds up pressure and bursts. Break it first and the blast only hurts its friends.' },
  slag_mortar: { name: 'Slag Mortar', blurb: 'Lobs molten slag from afar. The puddles burn for a while.' },
  boss: { name: 'Malvex', blurb: 'The mad tinkerer who rebuilt the beasts. Flame cones, summons, and a brutal charge.' },
  serpent: { name: 'Sludge Serpent', blurb: 'A sewer snake mutated by radiation. Break its body ring by ring, then strike the head.' },
};

/**
 * 关卡选择界面的摆法（美术像素，屏幕 640×360；画在 src/game/scenes/LevelSelectScene.ts）。
 * 素材由「关卡选择界面美术」会话出（ui_lvl_*，交付说明 docs/调研/关卡选择/交付.md）；没到之前代码画占位，尺寸照这里。
 * scroll：收起的卷轴（paint = 封面画的位置、plate = 名字铭牌，都相对卷轴左上角）；gap 卷轴之间；lift 选中时往上提几格。
 * sheet：展开的卷轴（content = 能排内容的区域）；openSec 展开多久。tile / bossTile：敌人小方块边长（框里透明那块 = inner）。
 * card：点开敌人的详情卡。dim：背景压暗。数是假设，素材到了按交付说明改
 */
export const LEVEL_UI = {
  dim: 0.55,
  titleY: 16,
  scroll: { id: 'ui_lvl_scroll', w: 116, h: 264, y: 34, gap: 30, lift: 4, paint: [8, 22, 100, 210] as const, plate: [12, 234, 92, 20] as const },
  sheet: { id: 'ui_lvl_sheet', w: 560, h: 300, openSec: 0.28, content: [36, 18, 488, 264] as const },
  tile: { id: 'ui_lvl_tile', selId: 'ui_lvl_tile_sel', size: 32, inner: 26, gap: 6 },
  bossTile: { id: 'ui_lvl_tile_boss', size: 48, inner: 40 },
  card: { id: 'ui_lvl_card', w: 200, h: 150 },
  lock: { id: 'ui_lvl_lock', fallbackId: 'hud_px_gauge_digit', fallbackFrame: 9 },
  button: { id: 'ui_menu_button', gap: 10 },
  /** 敌人图鉴用哪张图（默认 enemy_<种类>） */
  enemyTex: { dummy: 'enemy_px_dummy', boss: 'boss_malvex', serpent: 'serpent_head' } as Record<string, string>,
  /** 占位配色 */
  wood: 0x6a4020, brass: 0xc8913a, parchment: 0x2a1e1a, ink: 0xf0e2c0, dimInk: 0x8a7a68,
};
