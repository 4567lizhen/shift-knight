import Phaser from 'phaser';
import { audioPackPlan, finalizeAssets, preloadManifests, queueArt, queueAudio, queueAudioPack, releaseAudioPack, unpackAudio } from '../assets';
import { PxText, loadTtfFonts } from '../pixelFont';
import { RUN, newRun } from '../runState';
import { initCursors, setCursorMode } from '../cursor';

/** 先读 manifest，再按 manifest 加载素材，缺的画占位，然后开局。 */
export class BootScene extends Phaser.Scene {
  constructor() {
    super('boot');
  }

  preload(): void {
    const { width, height } = this.scale;
    const label = new PxText(this, width / 2, height / 2, 'LOADING', { size: 2, color: 0xe8a93a, origin: [0.5, 0.5], edge: true });
    this.load.on('progress', (p: number) => label.set(`LOADING ${Math.round(p * 100)}%`));
    // ?mute：全程静音。自动化预览和后台测试都带上它，免得出声打扰人
    if (new URLSearchParams(window.location.search).has('mute')) this.sound.mute = true;
    preloadManifests(this);
  }

  create(): void {
    const fonts = loadTtfFonts();
    const go = () => fonts.then(() => this.goNext());
    this.load.on('loaderror', (file: Phaser.Loader.File) => console.warn(`[assets] 加载失败：${file.key} ${file.url}`));
    // 打包版：声音合成了一个大文件（src/rules/audioFiles.ts），和图一起下载；下完切开再加载（解码）声音。开发服务器照旧一起排
    const plan = audioPackPlan(this);
    let n = queueArt(this);
    if (plan) queueAudioPack(this, plan);
    else n += queueAudio(this);
    const audioThen = (): void => {
      if (!plan) {
        go();
        return;
      }
      const urls = unpackAudio(this, plan);
      if (queueAudio(this, { format: plan.format, urls }) === 0) {
        go();
        return;
      }
      this.load.once('complete', () => {
        releaseAudioPack(this);
        go();
      });
      this.load.start();
    };
    if (n === 0 && !plan) {
      go();
      return;
    }
    this.load.once('complete', audioThen);
    this.load.start();
  }

  /** 素材和字体都读完：带调试参数时跳过主菜单直接开局 */
  private goNext(): void {
    finalizeAssets(this);
    // 鼠标指针：菜单里用机械朋克像素指针（素材加载完才有图），游戏进行中藏起来（GameScene 管）
    initCursors(this);
    setCursorMode(this, 'menu');
    const p = new URLSearchParams(window.location.search);
    const debug = ['t', 'stress', 'god', 'gear5', 'seed', 'play', 'view'].some((k) => p.has(k));
    // ?bossonly（?bossonly=2 = 第二关）：BOSS 试打，直接开那一关（不刷小怪、几秒后 BOSS 出场、升级全满，见 GameScene 的 DEBUG.bossOnly）
    if (p.has('bossonly')) {
      this.scene.start('game', { level: Number(p.get('bossonly')) || 1, mode: 'normal' });
      return;
    }
    // ?level=1（可加 &endless）：直接开关卡选择里的第几关（跳过主菜单）；配 ?boss 一开打就到 BOSS
    if (p.has('level')) {
      this.scene.start('game', { level: Number(p.get('level')) || 0, mode: p.has('endless') ? 'endless' : 'normal' });
      return;
    }
    // ?map：直接开一局走地图的（跳过主菜单）
    if (p.has('map')) {
      newRun(Number(p.get('map')) || Date.now());
      this.scene.start('map');
      return;
    }
    // ?tutorial：直接进村庄教学关
    if (p.has('tutorial')) {
      newRun(Date.now());
      this.scene.start('game', { node: RUN.nodes.find((n) => n.kind === 'start') });
      return;
    }
    this.scene.start(debug ? 'game' : 'menu');
  }
}
