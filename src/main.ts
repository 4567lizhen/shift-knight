import Phaser from 'phaser';
import { BootScene } from './game/scenes/BootScene';
import { MapScene } from './game/scenes/MapScene';
import { GameScene } from './game/scenes/GameScene';
import { HudScene } from './game/scenes/HudScene';
import { MenuScene } from './game/scenes/MenuScene';
import { LevelSelectScene } from './game/scenes/LevelSelectScene';
import { ComicScene } from './game/scenes/ComicScene';
import { resetProgress } from './game/progress';
import { PIXEL } from './data/pixel';
import { installBrowserGuard } from './game/browserGuard';
import { hashSeed, mulberry32 } from './rules/replay';

const WIDTH = 1280;
const HEIGHT = 720;

// 回放对照（src/game/replay.ts，只在开发服务器上）：网址带 ?replay=<名字> 时，随机数从一开始就按名字定种子
const REPLAY = import.meta.env.DEV ? new URLSearchParams(window.location.search).get('replay') : null;
if (REPLAY) Math.random = mulberry32(hashSeed(REPLAY));

const game = new Phaser.Game({
  seed: REPLAY ? [REPLAY] : undefined,
  type: Phaser.WEBGL,
  parent: 'game',
  width: WIDTH,
  height: HEIGHT,
  backgroundColor: '#000000',
  // 完美像素（Jacky 2026-11-24）：不用 FIT 的小数倍缩放，由 fitInteger 按整数倍放大，多出来的地方是黑边
  scale: { mode: Phaser.Scale.NONE, autoCenter: Phaser.Scale.NO_CENTER },
  input: { gamepad: true },
  // 全游戏原生像素画（2026-11-23）：最近邻缩放、整像素绘制
  render: { pixelArt: true, powerPreference: 'high-performance' },
  fps: { target: 60 },
  scene: [BootScene, MenuScene, LevelSelectScene, ComicScene, MapScene, GameScene, HudScene],
});

// 别让浏览器抢走游戏（误按 Tab、空格、滚轮翻页，右键菜单，误关网页）：src/game/browserGuard.ts。
// 「游戏进行中」= 正在打一局、还没结算（这时候关网页、刷新先问一句）
installBrowserGuard(game, () => {
  const s = game.scene.getScene('game') as GameScene | null;
  return !!s && s.sys.isActive() && !s.ended;
});

/**
 * 完美像素：1 个美术像素 = 屏幕上整数个物理像素。
 * 美术分辨率 640×360（画布 1280×720 ÷ PIXEL.scale），按窗口算出放得下的最大整数倍 n，
 * 画布显示成 640n × 360n 个物理像素（除以 devicePixelRatio 换成 CSS 像素），放在物理像素的整数位置上，其余是黑边。
 * 窗口比 640×360 还小时也按 1 倍显示（会被裁掉一点）。
 */
function fitInteger(): void {
  if (!game.canvas) return;
  const dpr = window.devicePixelRatio || 1;
  const artW = WIDTH / PIXEL.scale;
  const artH = HEIGHT / PIXEL.scale;
  const n = Math.max(1, Math.floor(Math.min((window.innerWidth * dpr) / artW, (window.innerHeight * dpr) / artH)));
  game.scale.setZoom((n * artW) / dpr / WIDTH);
  const c = game.canvas;
  if (!c) return;
  c.style.position = 'absolute';
  c.style.left = `${Math.max(0, Math.floor((window.innerWidth * dpr - n * artW) / 2)) / dpr}px`;
  c.style.top = `${Math.max(0, Math.floor((window.innerHeight * dpr - n * artH) / 2)) / dpr}px`;
  game.scale.updateBounds();
}
window.addEventListener('resize', fitInteger);
game.events.once(Phaser.Core.Events.READY, fitInteger);
fitInteger();

// 调试接口：开发服务器下可以在控制台用 __SK.game / __SK.scene() 检查状态，
// 用 __SK.run(秒) 手动推进游戏（浏览器标签在后台时 requestAnimationFrame 会停，自动测试靠它）。
if (import.meta.env.DEV) {
  let t = performance.now();
  (window as unknown as { __SK: unknown }).__SK = {
    game,
    scene: () => game.scene.getScene('game') as GameScene,
    /** 清空关卡进度、图鉴、最高分（src/game/progress.ts） */
    resetProgress,
    run(seconds: number, fps = 60) {
      const dt = 1000 / fps;
      const frames = Math.round(seconds * fps);
      const t0 = performance.now();
      for (let i = 0; i < frames; i++) {
        t += dt;
        game.step(t, dt);
      }
      return { frames, msPerFrame: (performance.now() - t0) / frames };
    },
  };
}

if (REPLAY) void import('./game/replay').then((m) => m.startReplay(game, REPLAY));
