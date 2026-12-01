import { emptyProgress, sanitizeProgress, type ProgressData } from '../rules/levels';

/**
 * 关卡进度和图鉴的存档（浏览器 localStorage，只在玩家这台电脑上）。规则在 src/rules/levels.ts。
 * 浏览器不让存（隐身模式、关了存储）就只在内存里记，这一次打开有效。
 */
/** 键名还是 v1 的：存档里的 v 字段才是版本，老存档读进来由 sanitizeProgress 补成新版本（src/rules/levels.ts） */
const KEY = 'shiftknight.progress.v1';
let cache: ProgressData | null = null;

export function progress(): ProgressData {
  if (cache) return cache;
  try {
    const raw = localStorage.getItem(KEY);
    cache = raw ? sanitizeProgress(JSON.parse(raw)) : emptyProgress();
  } catch {
    cache = emptyProgress();
  }
  return cache;
}

export function saveProgress(): void {
  if (!cache) return;
  try {
    localStorage.setItem(KEY, JSON.stringify(cache));
  } catch {
    // 存不了就算了
  }
}

/** 改一下存档并马上存 */
export function updateProgress(fn: (p: ProgressData) => void): void {
  fn(progress());
  saveProgress();
}

/** 调试：清空存档（控制台 __SK.resetProgress()） */
export function resetProgress(): void {
  cache = emptyProgress();
  saveProgress();
}
