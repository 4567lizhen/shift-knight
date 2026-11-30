import { describe, expect, it } from 'vitest';
import artText from '../public/assets/manifest.art.json?raw';
import audioText from '../public/assets/manifest.audio.json?raw';

/**
 * 素材登记表（{ version, assets: [...] }）必须是合法 JSON（2026-11-30：主线从工作区拷一行进提交时少了一个逗号，打包版整个读不出登记表、所有美术图都没加载，
 * 推上 GitHub 后打 itch 包时才发现）。推送前跑 npm test 就能抓到。
 * 登记了的美术图必须真的在 public/assets 下面（抓「登记了图却没拷进来」）。用 Vite 的 ?raw 和 import.meta.glob 读，不用 Node 的 fs
 */
const FILES = new Set(Object.keys(import.meta.glob('../public/assets/art/**/*.png')).map((k) => k.replace('../public/assets/', '')));

describe('素材登记表', () => {
  for (const [name, text] of [['manifest.art.json', artText], ['manifest.audio.json', audioText]] as const) {
    it(`${name} 是合法 JSON，每条都有 id，编号不重复`, () => {
      let data: { assets?: { id?: string }[] } = {};
      expect(() => {
        data = JSON.parse(text) as typeof data;
      }).not.toThrow();
      const list = data.assets ?? [];
      expect(list.length).toBeGreaterThan(0);
      const ids = list.map((a) => a.id);
      for (const id of ids) expect(typeof id).toBe('string');
      expect(new Set(ids).size).toBe(ids.length);
    });
  }

  it('美术登记里每条的图都在 public/assets 下面', () => {
    const list = (JSON.parse(artText) as { assets: { id: string; path?: string }[] }).assets;
    const missing = list.filter((a) => a.path && a.path.endsWith('.png') && !FILES.has(a.path)).map((a) => a.id);
    expect(missing).toEqual([]);
  });
});
