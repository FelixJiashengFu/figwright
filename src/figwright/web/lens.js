/* The sliding highlight behind the chosen item of a tab row or tool rail.
 * CSS draws and animates it; this only tells CSS where the chosen item is. */

const CHOSEN = '.on, [aria-pressed="true"], [aria-selected="true"], [aria-checked="true"]';

export function setupLens(host) {
  let settled = false;
  const place = () => {
    const item = [...host.querySelectorAll(CHOSEN)].find((node) => node.offsetWidth);
    host.classList.toggle('lens-live', Boolean(item));
    if (!item) { settled = false; return; }
    const a = host.getBoundingClientRect();
    const b = item.getBoundingClientRect();
    host.style.setProperty('--lens-x', `${b.left - a.left - host.clientLeft + host.scrollLeft}px`);
    host.style.setProperty('--lens-y', `${b.top - a.top - host.clientTop + host.scrollTop}px`);
    host.style.setProperty('--lens-w', `${b.width}px`);
    host.style.setProperty('--lens-h', `${b.height}px`);
    // The first placement is where it starts, not a move.
    if (settled) host.classList.add('lens-moves');
    settled = true;
  };
  const jump = () => { host.classList.remove('lens-moves'); settled = false; place(); };
  // Placing the lens changes the host's own class, which must not count as news.
  new MutationObserver((news) => { if (news.some((n) => n.target !== host)) place(); }).observe(host, {
    subtree: true, attributes: true, attributeFilter: ['class', 'aria-pressed', 'aria-selected', 'aria-checked'],
  });
  const sizes = new ResizeObserver(jump);
  sizes.observe(host);
  for (const item of host.querySelectorAll('button')) sizes.observe(item);
  place();
}
