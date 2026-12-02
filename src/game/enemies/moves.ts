import Phaser from 'phaser';
import { CHARGER, ELITE, HOUND, MORTAR_SHELL, ORBIT_WALL, RANGED, SHELL_FLIGHT, type EnemyMove } from '../../data/balance';
import { FEEL } from '../../data/feel';
import { ENEMY_ACTIONS } from '../../data/sprites';
import { inwardNormal } from '../../rules/arenaShape';
import { houndStep } from '../../rules/rush';
import { keepOffWall, shouldFlipOrbit, wallAllowance } from '../../rules/wallKeep';
import type { Enemy, GameScene } from '../scenes/GameScene';

/**
 * 普通怪的动法（EnemySpec.move → 这里的一个函数；原来是 GameScene.updateEnemies 里一个 switch）。
 * 加一种动法 = 在这里写一个函数、在 ENEMY_MOVES 登记一行，再在 src/data/balance.ts 的 EnemyMove 里加上它的名字；
 * 某一关自己的怪用 'level'，交给关卡模块的 moveEnemy（锻造室的滚轮、焊工、无人机、锅炉）。
 * 参数：t 游戏时间；toK 朝骑士（或拐角）的方向；d 到骑士的直线距离；sees 看得到骑士（没被拐角挡住）；绕路时 detour = true。
 * 结果写进 out（每帧几百只，不每次新建对象）。
 */
export interface MoveArgs {
  g: GameScene;
  e: Enemy;
  dt: number;
  t: number;
  toK: number;
  d: number;
  /** 看得到骑士（锻造室隔着拐角时 false） */
  sees: boolean;
  /** 正在绕路去拐角（锻造室的流场） */
  detour: boolean;
}

export type MoveFn = (a: MoveArgs, out: { vx: number; vy: number }) => void;

const chase: MoveFn = ({ e, toK }, out) => {
  out.vx = Math.cos(toK) * e.speed;
  out.vy = Math.sin(toK) * e.speed;
};

const wobble: MoveFn = ({ e, t, toK }, out) => {
  const a = toK + Math.sin(t * 3 + e.phase) * 0.6;
  out.vx = Math.cos(a) * e.speed;
  out.vy = Math.sin(a) * e.speed;
};

const orbit: MoveFn = ({ g, e, t, toK, d, detour }, out) => {
  // 锻造室绕路时（看不到骑士）不侧着绕圈，免得被侧偏推进墙里
  let off = detour ? 0 : Phaser.Math.Clamp((d - 60) / 300, 0, 1) * 1.2 * (e.phase > Math.PI ? 1 : -1) * (e.orbitFlip ? -1 : 1);
  // 离墙保持距离（ORBIT_WALL）：原来绕圈的那一偏把蝙蝠推进墙里，一只只贴在墙上蹭。
  // 进了离墙那一圈：这一偏正往墙里带就换个方向绕（之后一直反着绕），再把朝墙的速度去掉、往里推一把
  const allow = wallAllowance(ORBIT_WALL, d);
  const clear = allow > 0 ? g.arena.clearance(e.x, e.y) : Infinity;
  const wn = clear < allow ? inwardNormal(g.arena, e.x, e.y) : null;
  if (wn && shouldFlipOrbit(toK, off, wn.nx, wn.ny)) {
    e.orbitFlip = !e.orbitFlip;
    off = -off;
  }
  const a = toK + off;
  const s = e.speed * (0.7 + 0.5 * Math.sin(t * 4 + e.phase));
  // 忽快忽慢：扇翅膀的快慢跟着飞行速度
  e.sprite.anims.timeScale = s / e.speed;
  out.vx = Math.cos(a) * s;
  out.vy = Math.sin(a) * s;
  if (wn) {
    const v = keepOffWall(out.vx, out.vy, clear, wn.nx, wn.ny, allow, e.speed, ORBIT_WALL.push);
    out.vx = v.vx;
    out.vy = v.vy;
  }
};

const charger: MoveFn = ({ g, e, dt, toK, d, sees }, out) => {
  e.stateT -= dt;
  if (e.state === 'walk') {
    out.vx = Math.cos(toK) * e.speed;
    out.vy = Math.sin(toK) * e.speed;
    if (d < CHARGER.triggerRange && sees) {
      e.state = 'aim';
      e.stateT = CHARGER.aimSec;
      e.dir = toK;
    }
  } else if (e.state === 'aim') {
    e.dir = toK; // 瞄准期间一直跟着转，冲锋那一刻锁定
    if (e.stateT <= 0) {
      e.state = 'charge';
      e.stateT = CHARGER.chargeSec;
      g.enemyAction(e, ENEMY_ACTIONS.charge, CHARGER.chargeSec);
      g.audio.sfx('sfx_boar_charge');
    }
  } else if (e.state === 'charge') {
    out.vx = Math.cos(e.dir) * CHARGER.chargeSpeed;
    out.vy = Math.sin(e.dir) * CHARGER.chargeSpeed;
    // 冲锋烟尘：从后脚往身后散
    e.dustT += FEEL.chargeDust.perSec * dt;
    const puffs = Math.floor(e.dustT);
    e.dustT -= puffs;
    if (puffs > 0) g.feel.chargeDust(e.x - Math.cos(e.dir) * e.r * 0.6, e.y + e.r * 0.3, e.dir, puffs);
    if (e.stateT <= 0) {
      e.state = 'recover';
      e.stateT = CHARGER.recoverSec;
    }
  } else if (e.stateT <= 0) {
    e.state = 'walk';
  }
};

const still: MoveFn = () => {};

/** 猛犬（群袭，src/rules/rush.ts houndStep）：冲刺几秒、转弯慢，跑累了变慢变成普通追兵。每只的速度浮动按 phase 定（刷出来时随机） */
const hound: MoveFn = ({ e, dt, toK }, out) => {
  const v = houndStep(e, HOUND, dt, toK, Math.sin(e.phase));
  e.speed = v.speed;
  // 跑累了腿也慢下来（有跑步动画的图才看得出来）
  e.sprite.anims.timeScale = v.speed / HOUND.sprintSpeed;
  out.vx = v.vx;
  out.vy = v.vy;
};

/** 这一关自己的动法（锻造室的滚轮、焊工、无人机、锅炉） */
const level: MoveFn = ({ g, e, dt, toK, d, sees }, out) => {
  const v = g.level.moveEnemy?.(e, dt, toK, d, sees) ?? { vx: 0, vy: 0 };
  out.vx = v.vx;
  out.vy = v.vy;
};

const ranged: MoveFn = ({ g, e, dt, toK, d }, out) => {
  const want = d > RANGED.keepDistance + 40 ? 1 : d < RANGED.keepDistance - 40 ? -1 : 0;
  const side = toK + Math.PI / 2;
  out.vx = Math.cos(toK) * e.speed * want + Math.cos(side) * e.speed * 0.4;
  out.vy = Math.sin(toK) * e.speed * want + Math.sin(side) * e.speed * 0.4;
  e.fireT -= dt;
  // 开炮动画提前开始，炮弹在动画最亮的那一帧出膛
  if (e.fireT <= ENEMY_ACTIONS.fireLeadSec && e.fireT + dt > ENEMY_ACTIONS.fireLeadSec && d < 700) g.enemyAction(e, ENEMY_ACTIONS.fire);
  if (e.fireT <= 0 && d < 700) {
    e.fireT = RANGED.fireEverySec;
    // 有炮弹图的（MORTAR_SHELL）从炮口打出去：图朝右，骑士在左边时整只翻过来，炮口也跟着到左边
    const look = MORTAR_SHELL[e.kind];
    const mz = !look ? [0, 0] : !e.elite ? look.muzzle : (look.eliteMuzzle ?? [look.muzzle[0] * ELITE.scale, look.muzzle[1] * ELITE.scale]);
    const mx = mz[0] * (g.kx < e.x ? -1 : 1);
    g.hazards.push({
      kind: 'shell', x: g.kx, y: g.ky, r: RANGED.blastRadius, t: RANGED.telegraphSec, life: RANGED.telegraphSec, damage: RANGED.blastDamage * (g.floorDiff?.dmgMul ?? 1), from: e.kind,
      ...(look ? { ox: e.x + mx, oy: e.y, lift: -mz[1], arc: SHELL_FLIGHT.arc } : {}),
    });
    g.audio.sfx('sfx_mortar_fire');
    if (e.actionT <= 0) g.enemyAction(e, ENEMY_ACTIONS.fire);
  }
};

/** 动法注册表 */
export const ENEMY_MOVES: Record<EnemyMove, MoveFn> = { chase, wobble, orbit, charger, still, level, ranged, hound };
