import { describe, expect, it } from 'vitest';
import { audioLoads, extOf, pickFile } from '../src/rules/audioFiles';

describe('声音加载哪些文件（网页包合并声音，2026-11-29）', () => {
  it('普通音效：一个键，ogg 和 m4a 两个候选', () => {
    expect(audioLoads({ id: 'sfx_a', files: ['audio/sfx/a.ogg', 'audio/sfx/a.m4a'] })).toEqual([
      { key: 'sfx_a', files: ['audio/sfx/a.ogg', 'audio/sfx/a.m4a'], stem: false },
    ]);
  });

  it('有变体：每个变体一个键，自动补两种后缀', () => {
    const l = audioLoads({ id: 'sfx_hit', variants: ['audio/sfx/hit1', 'audio/sfx/hit2'] });
    expect(l.map((x) => x.key)).toEqual(['sfx_hit#0', 'sfx_hit#1']);
    expect(l[1].files).toEqual(['audio/sfx/hit2.ogg', 'audio/sfx/hit2.m4a']);
  });

  it('有分轨的曲子：只加载分轨，不加载整曲', () => {
    const l = audioLoads({ id: 'music_main', files: ['audio/music/main.ogg', 'audio/music/main.m4a'], stems: { drums: 'audio/music/main_drums', bass: 'audio/music/main_bass' } });
    expect(l.map((x) => x.key)).toEqual(['music_main:drums', 'music_main:bass']);
    expect(l.every((x) => x.stem)).toBe(true);
    expect(l.flatMap((x) => x.files)).not.toContain('audio/music/main.ogg');
  });

  it('包里挑哪个文件：有这个格式就用，没有就用唯一的那个', () => {
    expect(pickFile(['a.ogg', 'a.m4a'], 'm4a')).toBe('a.m4a');
    expect(pickFile(['a.wav'], 'ogg')).toBe('a.wav');
    expect(extOf('audio/x/Y.OGG')).toBe('ogg');
  });
});
