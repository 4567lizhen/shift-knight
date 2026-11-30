import Phaser from 'phaser';

/**
 * 别让浏览器抢走游戏（2026-11-30 Jacky：「玩家在游玩的时候有可能会误触到其他按键比如 Tab，从而触发网页的一些操作……
 * 像 Tab 这样会翻页的按键就会导致玩家在翻页后无法通过鼠标回到游戏的界面……想办法解决一下」）。
 * 网页游戏的老问题（itch 上游戏嵌在一个很长的页面里更明显）：
 * - 键盘：Tab 换焦点（焦点跑到 itch 页面上的链接，页面跟着滚走）；空格、方向键、PageUp / PageDown、Home / End 翻页；
 *   Backspace 老浏览器会后退；火狐的 / 和 ' 弹出页内查找；F1 帮助、F3 查找、F6 跳到地址栏、F7 光标浏览、F10 和单按 Alt 跳到浏览器菜单；菜单键弹右键菜单
 * - 鼠标：滚轮滚到头会接着滚外面的 itch 页面；右键菜单；中键按下去是自动滚动；拖着鼠标会选中文字、拖出图片
 * - 不小心按到 F5、Ctrl+W 关掉网页，一局白打
 * 做法：
 * - 上面这些按键只拦浏览器的默认动作，游戏照样收得到（Phaser 收按键时会跳过已经被拦过的事件，所以这里的监听要在 Phaser 之后挂：
 *   等游戏 READY 再挂到同一个 window 上，同一阶段按挂的先后执行）。和 Ctrl / Cmd 一起按的不拦（复制、刷新这些浏览器快捷键照旧），
 *   F5、F11、F12、Esc 不拦（Esc 是游戏的暂停，也是浏览器放开鼠标的键）
 * - 滚轮、右键菜单、中键在游戏页面里一律拦掉（游戏自己的滚轮照样收得到：Phaser 的滚轮挂在画布上，先于这里）
 * - 游戏进行中（running）关网页、刷新先问一句（浏览器自己的「确定要离开吗」，文字不能改）
 * - 失焦自动暂停在 HudScene（窗口失焦和鼠标被浏览器放开同一个处理）
 */
const BLOCK_KEYS = new Set(['Tab', ' ', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown', 'Home', 'End', 'Backspace', '/', "'", 'F1', 'F3', 'F6', 'F7', 'F10', 'Alt', 'ContextMenu']);

export function installBrowserGuard(game: Phaser.Game, running: () => boolean): void {
  if (typeof window === 'undefined') return;
  const keyGuard = (e: KeyboardEvent): void => {
    if (e.ctrlKey || e.metaKey) return;
    if (BLOCK_KEYS.has(e.key)) e.preventDefault();
  };
  // Phaser 的键盘在游戏启动时挂到 window 上；等它挂好再挂这个，保证游戏先收到按键
  game.events.once(Phaser.Core.Events.READY, () => {
    window.addEventListener('keydown', keyGuard);
    // 单按 Alt 松开时浏览器才去聚焦菜单，keyup 也要拦
    window.addEventListener('keyup', (e) => {
      if (e.key === 'Alt' || e.key === 'F10') e.preventDefault();
    });
    // 画布能拿焦点：一点画面就把键盘焦点拉回游戏（嵌在 itch 页面里时，点过页面别处再点回来）
    const canvas = game.canvas;
    if (canvas) {
      canvas.tabIndex = 0;
      canvas.addEventListener('pointerdown', () => canvas.focus({ preventScroll: true }));
    }
  });
  window.addEventListener('wheel', (e) => e.preventDefault(), { passive: false });
  window.addEventListener('contextmenu', (e) => e.preventDefault());
  window.addEventListener('mousedown', (e) => {
    if (e.button === 1) e.preventDefault();
  });
  window.addEventListener('dragstart', (e) => e.preventDefault());
  window.addEventListener('beforeunload', (e) => {
    if (!running()) return;
    e.preventDefault();
    // 老浏览器要设 returnValue 才弹
    e.returnValue = '';
  });
}
