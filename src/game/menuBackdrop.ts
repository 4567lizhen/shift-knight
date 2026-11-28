import Phaser from 'phaser';
import { MENU_BACKDROP } from '../data/menu';
import { PIXEL } from '../data/pixel';
import { ART, displayScale } from './assets';
import { PixelLayer } from './pixelLayer';

interface Puff {
  x: number;
  y: number;
  t: number;
}

/**
 * 主菜单的分层背景（样图 1 拆成的 13 层，data/menu.ts 的 MENU_BACKDROP）。
 * 从下到上：天空 → 云（往右飘）→ 黑烟（慢慢往外推又退回）→ 烟囱的烟（代码画的像素烟团）→ 塔和地面 →
 * 齿轮（逐帧转）→ 挡齿轮的石檐 → 窗灯（三批各自明灭）→ 毒液（往下流）→ 标题。
 * 所有位置按美术像素取整，不缩放、不旋转（完美像素）。缺任何一层就返回 null，菜单退回整张 menu_bg。
 */
export class MenuBackdrop {
  private t = 0;
  private readonly clouds: { img: Phaser.GameObjects.Image; x0: number; y: number; w: number; speed: number }[] = [];
  private readonly dark: Phaser.GameObjects.Image;
  /** 黑烟层的原位（美术像素；美术把它往左上多画了一圈，原位是负的） */
  private readonly darkPos: [number, number];
  private readonly lights: { img: Phaser.GameObjects.Image; until: number; on: boolean; pending: number }[] = [];
  private readonly chimneys: { x: number; y: number; next: number }[] = [];
  private readonly puffs: Puff[] = [];
  private readonly smokeG: Phaser.GameObjects.Graphics;
  private readonly smokeLayer: PixelLayer;
  /** 头发（MENU_BACKDROP.hair）：要播的帧序列、播到第几个、这一帧还剩几秒 */
  private hair: Phaser.GameObjects.Image | null = null;
  private hairSeq: number[] = [];
  private hairI = 0;
  private hairWait = 0;

  static create(scene: Phaser.Scene): MenuBackdrop | null {
    const B = MENU_BACKDROP;
    const need = ['menu_sky', B.sceneId, B.dark.id, ...B.clouds.map((c) => c.id), ...B.gears, B.front, ...B.lights.ids, B.acid, B.logo];
    if (!need.every((id) => scene.textures.exists(id))) return null;
    return new MenuBackdrop(scene);
  }

  private constructor(scene: Phaser.Scene) {
    const B = MENU_BACKDROP;
    const s = PIXEL.scale;
    const place = (id: string, depth: number): Phaser.GameObjects.Image => {
      const [x, y] = ART.get(id)?.pos ?? [0, 0];
      return scene.add.image(x * s, y * s, id).setOrigin(0).setScale(displayScale(scene, id)).setDepth(depth);
    };
    const play = (id: string, depth: number, animate = true): Phaser.GameObjects.Sprite => {
      const [x, y] = ART.get(id)?.pos ?? [0, 0];
      const sp = scene.add.sprite(x * s, y * s, id, 0).setOrigin(0).setScale(displayScale(scene, id)).setDepth(depth);
      if (animate && scene.anims.exists(`${id}:loop`)) sp.play(`${id}:loop`);
      return sp;
    };

    place('menu_sky', -20);
    for (const c of B.clouds) {
      const img = place(c.id, -19);
      const [x, y] = ART.get(c.id)?.pos ?? [0, 0];
      this.clouds.push({ img, x0: x, y, w: img.width, speed: c.speed });
    }
    this.dark = place(B.dark.id, -18).setVisible(B.dark.show);
    this.darkPos = ART.get(B.dark.id)?.pos ?? [0, 0];
    // 烟囱的烟：有逐帧动画就播，没有就摆原画的静态烟层；代码画的烟团默认关
    if (!B.codePuffs && scene.textures.exists(B.plumesId)) {
      const anim = scene.anims.exists(`${B.plumesId}:loop`);
      if (anim) play(B.plumesId, -17);
      else place(B.plumesId, -17);
    }
    this.smokeG = scene.add.graphics();
    this.smokeLayer = new PixelLayer(scene, this.smokeG, -17);
    // 场景层：有头发帧条时，头部那一块先清空（由帧条画回去，头发吹开时露出后面的天空，不留原画的头发）
    const hairArt = scene.textures.exists(B.hair.id) ? ART.get(B.hair.id) : undefined;
    if (hairArt?.pos && hairArt.frameWidth && hairArt.frameHeight) {
      const key = `${B.sceneId}_nohair`;
      if (!scene.textures.exists(key)) {
        const src = scene.textures.get(B.sceneId).getSourceImage() as HTMLImageElement | HTMLCanvasElement;
        const tex = scene.textures.createCanvas(key, src.width, src.height);
        if (tex) {
          const ctx = tex.getContext();
          ctx.drawImage(src, 0, 0);
          ctx.clearRect(hairArt.pos[0], hairArt.pos[1], hairArt.frameWidth, hairArt.frameHeight);
          tex.refresh();
          tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
        }
      }
      const [sx, sy] = ART.get(B.sceneId)?.pos ?? [0, 0];
      scene.add.image(sx * s, sy * s, scene.textures.exists(key) ? key : B.sceneId).setOrigin(0).setScale(displayScale(scene, B.sceneId)).setDepth(-16);
      this.hair = scene.add.image(hairArt.pos[0] * s, hairArt.pos[1] * s, B.hair.id, 0).setOrigin(0).setScale(displayScale(scene, B.hair.id)).setDepth(-15.97);
      this.hairWait = Phaser.Math.FloatBetween(...B.hair.restSec);
    } else {
      place(B.sceneId, -16);
    }
    for (const id of B.gears) play(id, -15, B.gearsTurn);
    place(B.front, -14);
    for (const id of B.lights.ids) this.lights.push({ img: place(id, -13), until: 0, on: true, pending: 0 });
    if (scene.textures.exists(B.fire)) play(B.fire, -12.5);
    play(B.acid, -12);
    place(B.logo, -11);

    if (B.codePuffs) for (const [x, y] of ART.get(B.sceneId)?.chimneys ?? []) this.chimneys.push({ x, y, next: Math.random() * B.smoke.everySec[1] });
    // 先把烟跑满一轮，开场就是一直在冒的样子
    for (let i = 0; i < 200; i++) this.stepSmoke(1 / 60);
    for (const l of this.lights) l.until = Phaser.Math.FloatBetween(...B.lights.onSec);
  }

  update(dt: number): void {
    this.t += dt;
    const B = MENU_BACKDROP;
    const s = PIXEL.scale;

    // 云：往右飘，出了右边从左边绕回（按整格走）
    for (const c of this.clouds) {
      const span = 640 + c.w;
      const x = (((c.x0 + Math.floor(this.t * c.speed) + c.w) % span) + span) % span - c.w;
      c.img.setPosition(x * s, c.y * s);
    }

    // 黑暗笼罩：慢慢往右下推出去再退回（0 → 最大 → 0），按整格
    const u = B.dark.enabled ? (1 - Math.cos((this.t / B.dark.periodSec) * Math.PI * 2)) / 2 : 0;
    this.dark.setPosition((this.darkPos[0] + Math.round(u * B.dark.dx)) * s, (this.darkPos[1] + Math.round(u * B.dark.dy)) * s);

    // 窗灯：三批各自亮一阵、灭一下，偶尔连闪两下
    for (const l of this.lights) {
      if (this.t < l.until) continue;
      if (l.on) {
        l.on = false;
        l.until = this.t + Phaser.Math.FloatBetween(...B.lights.offSec);
        if (Math.random() < B.lights.doubleChance) l.pending = 1;
      } else if (l.pending > 0) {
        l.pending--;
        l.on = true;
        l.until = this.t + 0.08;
      } else {
        l.on = true;
        l.until = this.t + Phaser.Math.FloatBetween(...B.lights.onSec);
      }
      l.img.setVisible(l.on);
    }

    this.stepSmoke(dt);
    this.drawSmoke();
    this.stepHair(dt);
  }

  /** 头发：停一会儿 → 一阵风吹开（0 → 最后一帧）→ 在最开处抖几下 → 落回原样，再停一会儿 */
  private stepHair(dt: number): void {
    if (!this.hair) return;
    const H = MENU_BACKDROP.hair;
    this.hairWait -= dt;
    if (this.hairWait > 0) return;
    if (this.hairI >= this.hairSeq.length) {
      // 一阵风播完：排下一阵（帧号 + 每帧多久）
      const n = this.hair.texture.frameTotal - 1;
      const last = n - 1;
      const out = Array.from({ length: last + 1 }, (_, i) => i);
      const flutter: number[] = [];
      for (let k = 0; k < H.flutterTimes; k++) for (let i = 1; i <= H.flutterBack; i++) flutter.push(last - i);
      for (let k = 0; k < H.flutterTimes; k++) for (let i = H.flutterBack - 1; i >= 0; i--) flutter.push(last - i);
      const back = Array.from({ length: last }, (_, i) => last - 1 - i);
      this.hairSeq = [...out, ...flutter, ...back];
      this.hairI = 0;
      this.hair.setFrame(0);
      this.hairWait = Phaser.Math.FloatBetween(...H.restSec);
      return;
    }
    const f = this.hairSeq[this.hairI++];
    this.hair.setFrame(f);
    const backing = this.hairI > this.hairSeq.length - (this.hair.texture.frameTotal - 2);
    this.hairWait = 1 / (backing ? H.fpsBack : H.fpsOut);
  }

  /** 烟囱冒烟团：每团升起、往右飘、分档长大，到时消失 */
  private stepSmoke(dt: number): void {
    const S = MENU_BACKDROP.smoke;
    for (const c of this.chimneys) {
      c.next -= dt;
      if (c.next <= 0) {
        c.next = Phaser.Math.FloatBetween(...S.everySec);
        this.puffs.push({ x: c.x, y: c.y, t: 0 });
      }
    }
    for (let i = this.puffs.length - 1; i >= 0; i--) {
      this.puffs[i].t += dt;
      if (this.puffs[i].t >= S.lifeSec) this.puffs.splice(i, 1);
    }
  }

  private drawSmoke(): void {
    const S = MENU_BACKDROP.smoke;
    const s = PIXEL.scale;
    const g = this.smokeG;
    g.clear();
    // 老的先画，新的盖在上面（烟柱底部最浓）
    const sorted = [...this.puffs].sort((a, b) => b.t - a.t);
    for (const p of sorted) {
      const u = p.t / S.lifeSec;
      // 半径分 4 档长大（不连续缩放），位置往上、往右，按整格
      const r = Math.round(S.r0 + (S.r1 - S.r0) * Math.floor(Math.min(1, u * 1.3) * 4) / 4);
      const x = Math.round(p.x + S.drift * u * u) * s;
      const y = Math.round(p.y - S.rise * Math.sqrt(u)) * s;
      const fading = u > 0.75;
      g.fillStyle(fading ? S.colors.fade : S.colors.dark, 1).fillCircle(x, y, r * s);
      if (!fading) g.fillStyle(S.colors.lit, 1).fillCircle(x + Math.round(r * 0.35) * s, y - Math.round(r * 0.35) * s, Math.max(1, Math.round(r * 0.45)) * s);
    }
    this.smokeLayer.render();
  }
}
