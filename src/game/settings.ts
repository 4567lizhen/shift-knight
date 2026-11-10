/** 玩家设置：存在浏览器本地（读写失败就用默认值，不影响游戏）。 */
export interface Settings {
  master: number;
  music: number;
  sfx: number;
  /** 震屏强度 0..1 */
  shake: number;
  /** 全屏闪光（光敏玩家可以关） */
  flashes: boolean;
}

const KEY = 'shift-knight.settings.v1';
const DEFAULTS: Settings = { master: 0.8, music: 0.8, sfx: 0.9, shake: 1, flashes: true };

let current: Settings = load();

function load(): Settings {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return { ...DEFAULTS };
    return { ...DEFAULTS, ...(JSON.parse(raw) as Partial<Settings>) };
  } catch {
    return { ...DEFAULTS };
  }
}

export function settings(): Readonly<Settings> {
  return current;
}

export function updateSettings(patch: Partial<Settings>): Settings {
  current = { ...current, ...patch };
  try {
    localStorage.setItem(KEY, JSON.stringify(current));
  } catch {
    /* 隐私模式等读写失败：只在本次会话生效 */
  }
  return current;
}

/** 设置面板里的一行 */
export interface SettingRow {
  key: keyof Settings;
  label: string;
  kind: 'slider' | 'toggle';
}

export const SETTING_ROWS: SettingRow[] = [
  { key: 'master', label: 'MASTER VOLUME', kind: 'slider' },
  { key: 'music', label: 'MUSIC', kind: 'slider' },
  { key: 'sfx', label: 'SOUND EFFECTS', kind: 'slider' },
  { key: 'shake', label: 'SCREEN SHAKE', kind: 'slider' },
  { key: 'flashes', label: 'SCREEN FLASHES', kind: 'toggle' },
];
