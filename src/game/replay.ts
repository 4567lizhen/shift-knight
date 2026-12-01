import Phaser from 'phaser';
import { REPLAYS } from '../data/replays';
import type { UpgradeBook } from '../rules/upgrades';
import { hashSeed, mulberry32, type Checkpoint, type ReplayEvent, type ReplayResult, type ReplayScript } from '../rules/replay';

/**
 * 回放对照的场景部分（docs/设计/模块化改造方案.md 第 1 步；只在开发服务器上有）。
 *
 * 跑法：开发服务器开着，浏览器打开 `/?mute&replay=<名字>&<脚本的 params>`（脚本在 src/data/replays.ts）。
 * 它会：停掉浏览器自己的帧循环，改成固定每帧 1/60 秒手动推进（浏览器面板在后台也照样跑）；
 * 游戏场景一开始就把 Math.random 和 Phaser 的随机数换成按回放名定种子的；照脚本按 Shift、转方向；
 * 升级弹卡就选第一张，改装台一打开就关；每隔几秒记一个检查点；跑完把结果 POST 给开发服务器，
 * 存成 tests/replays/out/<名字>.json（vite.config.ts 里的 replay-save）。页面上 window.__REPLAY 是进度和结果。
 * 比对：node tools/replay-diff.mjs（拿 out/ 和 baseline/ 比，第一处不同会说是哪一帧哪一项）。
 */

type AnyScene = Phaser.Scene & Record<string, any>;

interface ReplayState {
  name: string;
  phase: 'boot' | 'run' | 'done' | 'error';
  frame: number;
  message?: string;
  result?: ReplayResult;
}

const DT = 1000 / 60;

/**
 * 回放的时钟起点（毫秒）。加载阶段每一步都传这同一个时间（时间不走、只给 delta），游戏场景一建好就从这里一帧帧往后走。
 * 不能用 performance.now()：游戏里有几处拿 time.now 的差去和「正好是整帧数」的间隔比（比如精英挨打的黑剪影每 0.5 秒最多一次 = 30 帧），
 * 起点不同浮点舍入就不同，有时差一帧；黑剪影又会改死亡特效用掉的随机数，后面整局就跟着变了
 * （2026-12-01 查到：同一份代码隔一会儿再跑，第一关在第 72 秒开始对不上）
 */
const T0 = 100000;

/**
 * 推进一帧。浏览器自己的帧循环停着，game.loop.time / delta 不会自己走，但页面一拿到焦点、一切显示 / 隐藏，
 * Phaser 就把它们重设成真实时间；音效按 loop.time 限频（同一个声音太密不放），放了才用随机数挑变体、定音高，
 * 所以真实时间一进来，随机数就跟着变、整局就变了。每帧先把它们拨回回放的时钟
 */
function stepAt(game: Phaser.Game, t: number): void {
  const loop = game.loop as unknown as { time: number; delta: number; rawDelta: number };
  loop.time = t;
  loop.delta = DT;
  loop.rawDelta = DT;
  game.step(t, DT);
}

export function startReplay(game: Phaser.Game, name: string): void {
  const script = REPLAYS[name];
  const state: ReplayState = { name, phase: 'boot', frame: 0 };
  (window as unknown as { __REPLAY: ReplayState }).__REPLAY = state;
  if (!script) {
    state.phase = 'error';
    state.message = `没有叫 ${name} 的回放脚本`;
    return;
  }
  const go = (): void => {
    const gs = game.scene.getScene('game') as AnyScene;
    // 游戏场景一启动（create 之前）就换随机数：开局之前菜单、加载画面用掉多少随机数都不影响
    gs.sys.events.once(Phaser.Scenes.Events.START, () => {
      Math.random = mulberry32(hashSeed(name));
      Phaser.Math.RND.sow([name]);
    });
    game.loop.sleep();
    bootLoop(game, script, state);
  };
  if (game.isBooted) go();
  else game.events.once(Phaser.Core.Events.READY, go);
}

/** 加载阶段：照真实节奏一步步推进（等网络；时钟停在 T0），游戏场景一建好就转到回放 */
function bootLoop(game: Phaser.Game, script: ReplayScript, state: ReplayState): void {
  const timer = setInterval(() => {
    stepAt(game, T0);
    const gs = game.scene.getScene('game') as AnyScene;
    if (gs && gs.sys.isActive() && gs.stats && gs.knight) {
      clearInterval(timer);
      runLoop(game, gs, script, state, T0);
    }
  }, 8);
}

function runLoop(game: Phaser.Game, gs: AnyScene, script: ReplayScript, state: ReplayState, t0: number): void {
  state.phase = 'run';
  const controls = gs.controls as AnyScene;
  // 开局升级（'max' = 满级）
  for (const [id, lv] of Object.entries(script.upgrades ?? {})) {
    const def = (gs.book as UpgradeBook).pool.find((u) => u.id === id);
    if (def) gs.setUpgradeLevel(id, lv === 'max' ? def.levels.length : lv);
  }
  // 升级弹卡：选第一张；改装台：一打开就关
  gs.events.on('levelup', (choices: { id: string }[]) => {
    if (choices.length > 0) gs.chooseUpgrade(choices[0].id);
  });
  gs.events.on('workbench', () => gs.closeWorkbench());

  const events: ReplayEvent[] = [...script.events].sort((a, b) => a.t - b.t);
  let next = 0;
  const total = Math.round(script.seconds * 60);
  const every = Math.max(1, Math.round(script.checkEvery * 60));
  const checkpoints: Checkpoint[] = [];
  let t = t0;
  let frame = 0;
  let endedAt = 'time';

  const apply = (e: ReplayEvent): void => {
    if (e.shift === 'press') controls.press();
    else if (e.shift === 'release') controls.release();
    if (e.aim !== undefined) {
      controls.source = 'mouse';
      controls.aimAlong((e.aim * Math.PI) / 180);
    }
  };

  const chunk = (): void => {
    const until = Math.min(total, frame + 240);
    while (frame < until) {
      const now = frame / 60;
      while (next < events.length && events[next].t <= now) apply(events[next++]);
      t += DT;
      stepAt(game, t);
      frame++;
      if (frame % every === 0) checkpoints.push(snapshot(gs, frame));
      if (!gs.sys.isActive() || gs.ended) {
        endedAt = gs.ended ? 'ended' : 'scene-stopped';
        break;
      }
    }
    state.frame = frame;
    if (frame < total && endedAt === 'time') {
      setTimeout(chunk, 0);
      return;
    }
    checkpoints.push(snapshot(gs, frame));
    const result: ReplayResult = { name: script.name, frames: frame, endedAt, checkpoints };
    state.result = result;
    fetch(`/__replay/save?name=${encodeURIComponent(script.name)}`, { method: 'POST', body: JSON.stringify(result, null, 1) })
      .then((r) => {
        state.phase = r.ok ? 'done' : 'error';
        if (!r.ok) state.message = `保存失败 ${r.status}`;
      })
      .catch((err) => {
        state.phase = 'error';
        state.message = String(err);
      });
  };
  chunk();
}

const r = (v: unknown, digits: number): number => Number((Number(v) || 0).toFixed(digits));

/** 一个检查点：能看出玩法有没有变的数（取整到固定位数） */
function snapshot(gs: AnyScene, frame: number): Checkpoint {
  const active = (gs.active ?? []) as { x: number; y: number; hp: number; active: boolean }[];
  let eh = 0;
  let ep = 0;
  for (const e of active) {
    if (!e.active) continue;
    eh += e.hp;
    ep += e.x + 3 * e.y;
  }
  const kills = Object.values((gs.killKinds ?? {}) as Record<string, number>).reduce((a, b) => a + b, 0);
  const orbs = ((gs.orbs ?? []) as { active: boolean }[]).filter((o) => o.active).length;
  const levels = gs.book?.levels?.() ?? {};
  return {
    f: frame,
    t: r(gs.elapsed, 3),
    gear: r(gs.drive?.gear, 0),
    heat: r(gs.drive?.heat, 2),
    locked: gs.drive?.locked ? 1 : 0,
    hp: r(gs.hp, 2),
    lv: r(gs.progression?.level, 0),
    kills,
    score: r(gs.score?.total, 0),
    combo: r(gs.combo?.count, 0),
    n: active.filter((e) => e.active).length,
    orbs,
    kx: r(gs.kx, 1),
    ky: r(gs.ky, 1),
    heading: r(gs.heading, 3),
    eh: r(eh, 1),
    ep: r(ep, 0),
    up: Object.keys(levels).sort().map((k) => `${k}${levels[k]}`).join(','),
  };
}
