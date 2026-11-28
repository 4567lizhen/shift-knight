// 素材还没到时画的占位块。颜色遵守美术规范的颜色编码：
// 青色只给能量，洋红只给敌人攻击，橙红白只给热量。
export interface PlaceholderSpec {
  shape: 'circle' | 'rect' | 'diamond' | 'tri';
  color: number;
  /** 显示尺寸 px（直径或边长） */
  size: number;
}

export const PLACEHOLDERS: Record<string, PlaceholderSpec> = {
  knight: { shape: 'circle', color: 0xe8a93a, size: 44 },
  enemy_cog_rat: { shape: 'circle', color: 0x9aa3ae, size: 28 },
  enemy_goblin_wild: { shape: 'rect', color: 0x6e7352, size: 40 },
  enemy_rivet_goblin: { shape: 'rect', color: 0x6b7280, size: 44 },
  enemy_steel_bat: { shape: 'diamond', color: 0xb8c0cc, size: 30 },
  enemy_iron_boar: { shape: 'rect', color: 0x5a6170, size: 64 },
  enemy_mortar_beetle: { shape: 'circle', color: 0x4d5562, size: 66 },
  // 第二关锻造室的机器（暖色铁 / 黄铜，好在冷钢地上分得出来）
  enemy_cog_roller: { shape: 'circle', color: 0xb8873a, size: 26 },
  enemy_welder: { shape: 'rect', color: 0x8a5a30, size: 42 },
  enemy_hook_drone: { shape: 'diamond', color: 0xa8743a, size: 30 },
  enemy_ram_cart: { shape: 'rect', color: 0x7a5530, size: 64 },
  enemy_boiler_bomb: { shape: 'circle', color: 0x9a4a28, size: 36 },
  enemy_slag_mortar: { shape: 'circle', color: 0x5a4030, size: 64 },
  boss_malvex: { shape: 'circle', color: 0x3a3f4a, size: 180 },
  serpent_head: { shape: 'diamond', color: 0x5a6a2a, size: 76 },
  serpent_seg: { shape: 'circle', color: 0x4a5426, size: 52 },
  orb: { shape: 'diamond', color: 0x2ef2d0, size: 14 },
  tile_ground_stone: { shape: 'rect', color: 0x4a4535, size: 128 },
};

/** 敌人编号 → 贴图编号。给数组时是同一种怪的几个外观，生成时随机挑一个（缺图的跳过） */
export const ENEMY_TEXTURE: Record<string, string | readonly string[]> = {
  cog_rat: 'enemy_cog_rat',
  goblin_wild: ['enemy_goblin_wild', 'enemy_goblin_wild_armed'],
  rivet_goblin: 'enemy_rivet_goblin',
  steel_bat: 'enemy_steel_bat',
  iron_boar: 'enemy_iron_boar',
  mortar_beetle: 'enemy_mortar_beetle',
  cog_roller: 'enemy_cog_roller',
  welder: 'enemy_welder',
  hook_drone: 'enemy_hook_drone',
  ram_cart: 'enemy_ram_cart',
  boiler_bomb: 'enemy_boiler_bomb',
  slag_mortar: 'enemy_slag_mortar',
  /** 木头人：美术的图到了用 enemy_px_dummy；没到前代码画一个（GameScene.ensureDummyTexture） */
  dummy: 'enemy_px_dummy',
};

export const COLORS = {
  /** 场外的地面；镜头看到世界边界以外时也用这个颜色，免得露出一块亮的 */
  outside: 0x1b1915,
  outline: 0x1a1420,
  heat0: 0xffb238,
  heat1: 0xff4a1c,
  heat2: 0xffffff,
  energy: 0x2ef2d0,
  danger: 0xff3daa,
  toxic: 0x7cff4f,
  comicYellow: 0xffd23f,
  comicRed: 0xe63946,
  knight: 0xe8a93a,
};
