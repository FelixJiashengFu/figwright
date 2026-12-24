/* The caption under the chart. Two lines of it are shown, because the chart needs the
 * room; one button opens the rest and another copies all of it as a figure legend.
 */

import { announce, el, fail, icon } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
import { getLang } from './i18n.js';

const words = (cn, en) => (getLang() === 'zh' ? cn : en);
const part = (name) => document.getElementById(`plot-caption${name}`);
let open = false;

function sync() {
  const caption = part('');
  const more = part('-more');
  const text = caption.textContent;
  if (!text) open = false;
  caption.classList.toggle('whole', open);
  // Nothing is hidden when the text fits, so the button would do nothing.
  more.classList.toggle('hidden', !text || (!open && caption.scrollHeight <= caption.clientHeight + 1));
  more.textContent = open ? words('收起', 'Less') : words('展开', 'More');
  more.setAttribute('aria-expanded', String(open));
  more.setAttribute('aria-label', open ? words('收起图注', 'Shorten the caption') : words('展开全部图注', 'Show the whole caption'));
  part('-copy').classList.toggle('hidden', !text);
}

export function showCaption(text) {
  part('').textContent = text || '';
  sync();
}

async function copyCaption() {
  try {
    await navigator.clipboard.writeText(part('').textContent);
    part('-copied').textContent = words('已复制', 'Copied');
    announce(words('图注已复制', 'Caption copied'));
    setTimeout(() => { part('-copied').textContent = ''; }, 2400);
  } catch { fail(new Error(words('浏览器不允许复制。请展开图注后选中文字，再按 Ctrl+C。', 'The browser did not allow copying. Show the whole caption, select it and press Ctrl+C.'))); }
}

export function setupCaption() {
  const caption = part('');
  const copy = el('button', { type: 'button', id: 'plot-caption-copy', class: 'ghost icon-button', html: icon('copy'), onclick: copyCaption });
  caption.after(
    el('button', { type: 'button', id: 'plot-caption-more', class: 'ghost', 'aria-controls': caption.id, onclick: () => { open = !open; sync(); } }),
    copy,
    el('span', { id: 'plot-caption-copied', class: 'muted', 'aria-hidden': 'true' }),
  );
  const localize = () => {
    copy.title = words('复制图注', 'Copy the caption');
    copy.setAttribute('aria-label', copy.title);
    sync();
  };
  localize();
  on(EVENTS.LANG, localize);
  new ResizeObserver(sync).observe(caption);
}
