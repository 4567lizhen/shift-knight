import Phaser from 'phaser';
import { settings } from './settings';

/** 把总音量设置套到 Phaser 的总音量上（音乐和音效各自的倍率由 MusicEngine / AudioBus 读取） */
export function applyAudioSettings(game: Phaser.Game): void {
  game.sound.volume = settings().master;
}
