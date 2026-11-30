import { describe, expect, it } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

/**
 * 素材登记表（{ version, assets: [...] }）必须是合法 JSON（2026-11-30：主线从工作区拷一行进提交时少了一个逗号，打包版整个读不出登记表、所有美术图都没加载，
 * 推上 GitHub 后打 itch 包时才发现）。推送前跑 npm test 就能抓到。
 * 提交里登记的图必须真的在仓库里：git 只看已跟踪的文件，所以这里查磁盘上有没有，抓「登记了图却没拷进来」这种
 */
const ASSETS = join(__dirname, '..', 'public', 'assets');

describe('素材登记表', () => {
  for (const name of ['manifest.art.json', 'manifest.audio.json']) {
    it(`${name} 是合法 JSON，每条都有 id，编号不重复`, () => {
      const text = readFileSync(join(ASSETS, name), 'utf-8');
      let data: unknown;
      expect(() => {
        data = JSON.parse(text);
      }).not.toThrow();
      const list = ((data as { assets?: { id?: string }[] }).assets ?? []);
      expect(list.length).toBeGreaterThan(0);
      const ids = list.map((a) => a.id);
      for (const id of ids) expect(typeof id).toBe('string');
      expect(new Set(ids).size).toBe(ids.length);
    });
  }

  it('美术登记里每条的图都在 public/assets 下面', () => {
    const list = (JSON.parse(readFileSync(join(ASSETS, 'manifest.art.json'), 'utf-8')) as { assets: { id: string; path?: string }[] }).assets;
    const missing = list.filter((a) => a.path && !existsSync(join(ASSETS, a.path))).map((a) => a.id);
    expect(missing).toEqual([]);
  });
});
