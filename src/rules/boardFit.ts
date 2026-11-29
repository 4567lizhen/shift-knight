/**
 * 木牌（美术图）放不下一行字时拉长几段（2026-11-29 Jacky：教学木牌「Start your adventure」去掉箭头、字放正中，「如果有需要的话，可以把这文本框拉长一下」）。
 * 拉长 = 在牌子中间的木板两边各插 n 段一样宽的木板（按铆钉间距整段复制，花纹接得上）。
 * contentW：要放的东西多宽；slotW：原来的空位多宽；pad：两边至少留多少；periodW：一段多宽（都是屏幕像素）。返回每边插几段
 */
export function stretchPeriods(contentW: number, slotW: number, pad: number, periodW: number): number {
  const over = contentW + 2 * pad - slotW;
  return over > 0 ? Math.ceil(over / (2 * periodW)) : 0;
}
