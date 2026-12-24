/* Where a popover opens. */

/** Put `pop` beside `anchor`, on the side with more room. */
export function placeBeside(pop, anchor) {
  const box = anchor.getBoundingClientRect();
  const { clientWidth, clientHeight } = document.documentElement;
  const above = box.top > clientHeight - box.bottom;
  const left = box.left + box.width / 2 < clientWidth / 2;
  pop.style.cssText = [
    above ? `bottom:${clientHeight - box.top + 6}px` : `top:${box.bottom + 6}px`,
    left ? `left:${Math.max(8, box.left)}px` : `right:${Math.max(8, clientWidth - box.right)}px`,
    `max-height:${Math.max(box.top, clientHeight - box.bottom) - 14}px`,
  ].join(';');
}
