import type { UpgradeDef } from '../upgrades';

/**
 * 背包（局外成长「背包更换」，docs/设计/模块化改造方案.md 第 2 步）：背包决定核心机制、升级路线、机械改造、各档出招。
 * 6 项共用属性（伤害、范围、攻速、血量、拾取、回血）所有背包都有，在 upgrades.ts 的 BASE_UPGRADES。
 *
 * 加一个背包 = 在 src/rules/backpack/ 新建一个文件写它的 BackpackDef，在 index.ts 的 BACKPACKS 登记一行；
 * 界面上的样子（名字、各路线的颜色、类别名、徽章）在 src/data/backpacks.ts 的 BACKPACK_LOOK 加一项。
 */
export interface BackpackDef<S extends object = object> {
  /** 编号（存档、网址、界面都用它） */
  id: string;
  /**
   * 这个背包的升级路线（锅炉：变速箱 / 冷却 / 爆破），route 是路线编号。
   * 普通升级卡从「路线 + 共用属性」里抽，路线排在前面（抽卡按这个顺序，改顺序会改掉同一个种子抽出来的卡）
   */
  routes: readonly UpgradeDef[];
  /** 这个背包的机械改造（route = 'mod'），每升几级出一次改造卡，只从这里抽 */
  mods: readonly UpgradeDef[];
  /** 这个背包自己的属性（没拿任何升级时的值）；升级的 apply 在这上面改 */
  stats: () => S;
}
