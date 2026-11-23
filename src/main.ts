import Phaser from 'phaser';
import { BootScene } from './game/scenes/BootScene';
import { GameScene } from './game/scenes/GameScene';
import { HudScene } from './game/scenes/HudScene';
import { MenuScene } from './game/scenes/MenuScene';

const game = new Phaser.Game({
  type: Phaser.WEBGL,
  parent: 'game',
  width: 1280,
  height: 720,
  backgroundColor: '#2b2a22',
  scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH },
  input: { gamepad: true },
  // 全游戏原生像素画（2026-11-23）：最近邻缩放、整像素绘制
  render: { pixelArt: true, powerPreference: 'high-performance' },
  fps: { target: 60 },
  scene: [BootScene, MenuScene, GameScene, HudScene],
});

// 调试接口：开发服务器下可以在控制台用 __SK.game / __SK.scene() 检查状态，
// 用 __SK.run(秒) 手动推进游戏（浏览器标签在后台时 requestAnimationFrame 会停，自动测试靠它）。
if (import.meta.env.DEV) {
  let t = performance.now();
  (window as unknown as { __SK: unknown }).__SK = {
    game,
    scene: () => game.scene.getScene('game') as GameScene,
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
