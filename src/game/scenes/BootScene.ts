import Phaser from 'phaser';
import { finalizeAssets, preloadManifests, queueAssets } from '../assets';

/** 先读 manifest，再按 manifest 加载素材，缺的画占位，然后开局。 */
export class BootScene extends Phaser.Scene {
  constructor() {
    super('boot');
  }

  preload(): void {
    const { width, height } = this.scale;
    const label = this.add.text(width / 2, height / 2, 'LOADING…', { fontFamily: 'Arial Black, Arial', fontSize: '28px', color: '#ffd23f' }).setOrigin(0.5);
    this.load.on('progress', (p: number) => label.setText(`LOADING… ${Math.round(p * 100)}%`));
    // ?mute：全程静音。自动化预览和后台测试都带上它，免得出声打扰人
    if (new URLSearchParams(window.location.search).has('mute')) this.sound.mute = true;
    preloadManifests(this);
  }

  create(): void {
    const n = queueAssets(this);
    const go = () => {
      finalizeAssets(this);
      // 带调试参数时跳过主菜单直接开局
      const p = new URLSearchParams(window.location.search);
      const debug = ['t', 'stress', 'god', 'gear5', 'seed', 'play'].some((k) => p.has(k));
      this.scene.start(debug ? 'game' : 'menu');
    };
    if (n === 0) {
      go();
      return;
    }
    this.load.once('complete', go);
    this.load.on('loaderror', (file: Phaser.Loader.File) => console.warn(`[assets] 加载失败：${file.key} ${file.url}`));
    this.load.start();
  }
}
