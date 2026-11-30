import Phaser from 'phaser';
import { assetSizes, audioPackPlan, finalizeAssets, preloadManifests, queueArt, queueAudio, queueAudioPack, releaseAudioPack, unpackAudio } from '../assets';
import { PxText, loadTtfFonts } from '../pixelFont';
import { LoadingScreen } from '../loadingScreen';
import { LOADING } from '../../data/hud';
import { RUN, newRun } from '../runState';
import { initCursors, setCursorMode } from '../cursor';

/**
 * 服务器不给总大小的下载也记下已下了多少（2026-11-30 Jacky：「我的加载卡在这里好几秒没动」）。
 * itch 把 24 MB 的声音包压缩着发（content-encoding: gzip），浏览器的下载进度就不知道总量（lengthComputable = false），
 * Phaser 碰到这种直接不记，声音包从开始下到下完进度条一格不动，下完一下跳满。浏览器其实一直在报已收到多少（解压后的字节，
 * 和 sizes.json 里记的大小同一个口径），总量用 sizes.json 的，所以这里照样把已收到多少记进 bytesLoaded。
 * 必须在 load.start() 之前换：Phaser 开始下载时才把 onProgress 绑到 XHR 上
 */
function countUncomputable(f: Phaser.Loader.File): void {
  const orig = f.onProgress.bind(f);
  f.onProgress = (e: ProgressEvent): void => {
    if (!e.lengthComputable && e.loaded > 0) f.bytesLoaded = e.loaded;
    orig(e);
  };
}

/** 先读 manifest，再按 manifest 加载素材，缺的画占位，然后开局。 */
export class BootScene extends Phaser.Scene {
  /** 开机加载画面（LOADING）：manifest 读完、骑士那张图到了以后才有 */
  private screen: LoadingScreen | null = null;
  /** 这一轮下载的文件（按字节算进度用）和下完了的 */
  private tracked: Phaser.Loader.File[] = [];
  private readonly done = new Set<Phaser.Loader.File>();

  constructor() {
    super('boot');
  }

  preload(): void {
    const { width, height } = this.scale;
    // manifest 和骑士那张图都很小，这一段只写个 LOADING
    const label = new PxText(this, width / 2, height / 2, 'LOADING', { size: 2, color: 0xe8a93a, origin: [0.5, 0.5], edge: true });
    this.events.once('create', () => label.setVisible(false));
    // ?mute：全程静音。自动化预览和后台测试都带上它，免得出声打扰人
    if (new URLSearchParams(window.location.search).has('mute')) this.sound.mute = true;
    preloadManifests(this);
    // 加载画面上跑的骑士：正式滑行图朝东那张，单独一个编号先加载（LOADING.knightKey）
    this.load.spritesheet(LOADING.knightKey, LOADING.knightPath, { frameWidth: LOADING.knightCell, frameHeight: LOADING.knightCell });
  }

  override update(_t: number, dtMs: number): void {
    if (!this.screen) return;
    if (this.tracked.length > 0) this.reportDownload();
    this.screen.update(dtMs / 1000);
  }

  /**
   * 下载进度：打包版按字节（assets/sizes.json 里查每个文件多大，下完的算全，正在下的算已下的那部分）；
   * 开发服务器没有大小表，按下完几个文件算
   */
  private reportDownload(): void {
    const sizes = assetSizes(this);
    if (!sizes) {
      this.screen!.setDownload(this.load.progress, null);
      return;
    }
    let total = 0;
    let loaded = 0;
    for (const f of this.tracked) {
      const size = sizes[String(f.url).replace(/^\.\//, '')] ?? f.bytesTotal ?? 0;
      total += size;
      loaded += this.done.has(f) ? size : Math.min(size, f.bytesLoaded || 0);
    }
    this.screen!.setDownload(total > 0 ? loaded / total : this.load.progress, total > 0 ? { loaded, total } : null);
  }

  create(): void {
    this.screen = new LoadingScreen(this);
    this.load.on('load', (f: Phaser.Loader.File) => this.done.add(f));
    const fonts = loadTtfFonts();
    const go = () => fonts.then(() => this.goNext());
    this.load.on('loaderror', (file: Phaser.Loader.File) => console.warn(`[assets] 加载失败：${file.key} ${file.url}`));
    // 打包版：声音合成了一个大文件（src/rules/audioFiles.ts），和图一起下载；下完切开再加载（解码）声音。开发服务器照旧一起排
    const plan = audioPackPlan(this);
    let n = queueArt(this);
    if (plan) queueAudioPack(this, plan);
    else n += queueAudio(this);
    // 记下这一轮要下载的文件（按字节算进度）
    this.tracked = [...(this.load.list as unknown as { entries: Phaser.Loader.File[] }).entries];
    for (const f of this.tracked) countUncomputable(f);
    const audioThen = (): void => {
      // 下载完了：后面那段是把声音切开、解码，加载画面换成「PREPARING SOUND」
      this.tracked = [];
      this.screen?.setSound();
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
