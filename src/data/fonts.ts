// 字体（2026-11-25 Jacky：「把所有的字体改的就是稍微好看一点儿……要符合我们这个游戏的主题」，同意下载 Alagard 和 m5x7）。
// 授权和出处见 public/assets/fonts/CREDITS.txt（两款都免费、要署名）。
// 两款都是像素字体：按原生字号画成位图字，每个点 = 1 个美术像素（完美像素）。读不到字体就退回自己画的 5×7 字。

export type TtfKind = 'title' | 'body';

export const FONTS: Record<TtfKind, { key: string; family: string; url: string; px: number; lineGap: number }> = {
  /** 中世纪哥特风的像素字体：标题、菜单按钮、卡名等大字 */
  title: { key: 'font_title', family: 'Alagard', url: 'assets/fonts/alagard.ttf', px: 16, lineGap: 3 },
  /** 小字：计时、数值、设置项、说明 */
  body: { key: 'font_body', family: 'm5x7', url: 'assets/fonts/m5x7.ttf', px: 16, lineGap: 2 },
};

/**
 * 老代码按 5×7 字的点数给字号（size = 1 个点放大几个美术像素）。换了字体以后按大写字母高度换算，看起来一样大：
 * 新字号 = round(7 × size ÷ 新字体的大写字母高度)，至少 1。size ≥ autoTitleFrom 的默认用标题字体，其余用小字体。
 */
export const FONT_AUTO = { oldCap: 7, autoTitleFrom: 2 };
