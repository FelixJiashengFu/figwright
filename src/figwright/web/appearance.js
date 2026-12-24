/* The appearance popover: light or dark, the backdrop, and solid panels. */

import { el, icon } from './core/dom.js';
import { EVENTS, emit, on } from './core/events.js';
import { t } from './i18n.js';
import { setupLens } from './lens.js';

const GLYPH = { system: 'auto', light: 'sun', dark: 'moon' };
const look = () => globalThis.fwAppearance;

export function setAppearance(mode) {
  look().set(mode);
  draw();
  emit(EVENTS.APPEARANCE, mode);
}

export function setBackdrop(scheme, id) {
  // Asking for a dark backdrop while the page is light means asking for both.
  if (look().scheme() !== scheme) look().set(scheme);
  look().setBackdrop(scheme, id);
  draw();
  emit(EVENTS.APPEARANCE, look().get());
}

function modes() {
  return el('div', { class: 'lens appearance-modes', role: 'group', 'aria-label': t('appearance.mode') }, look().MODES.map((mode) => el('button', {
    type: 'button', 'data-mode': mode, 'aria-pressed': String(look().get() === mode), html: `${icon(GLYPH[mode])}<span></span>`, onclick: () => setAppearance(mode),
  })));
}

/** The backdrops of the scheme on screen, each painted with its own colours. */
function swatches() {
  const scheme = look().scheme();
  return el('div', { class: 'backdrops', role: 'group', 'aria-label': t('appearance.backdrop') }, look().BACKDROPS[scheme].map((id) => el('button', {
    type: 'button', class: 'backdrop', 'aria-pressed': String(look().backdrop(scheme) === id), onclick: () => setBackdrop(scheme, id),
  }, [el('span', { class: 'backdrop-sample', [`data-${scheme}`]: id }, [el('i')]), el('span', { text: t(`backdrop.${id}`) })])));
}

function draw() {
  const pop = document.getElementById('appearance-pop');
  const scheme = look().scheme();
  if (pop.dataset.scheme !== scheme || pop.lang !== document.documentElement.lang) {
    pop.dataset.scheme = scheme;
    pop.lang = document.documentElement.lang;
    const row = pop.querySelector('.appearance-modes') || modes();
    for (const b of row.children) b.lastChild.textContent = t(`appearance.${b.dataset.mode}`);
    const solid = el('input', { type: 'checkbox', id: 'appearance-solid', onchange: (e) => look().setSolid(e.target.checked) });
    solid.checked = look().solid();
    const fresh = !row.isConnected;
    if (fresh) pop.append(row);
    while (row.nextSibling) row.nextSibling.remove();
    pop.append(el('h3', { text: t('appearance.backdrop') }), swatches(), el('label', { class: 'check' }, [solid, el('span', { text: t('appearance.solid') })]));
    if (fresh) setupLens(row);
  }
  for (const b of pop.querySelectorAll('[data-mode]')) b.setAttribute('aria-pressed', String(b.dataset.mode === look().get()));
  const ids = look().BACKDROPS[scheme];
  pop.querySelectorAll('.backdrop').forEach((b, i) => b.setAttribute('aria-pressed', String(look().backdrop(scheme) === ids[i])));
}

export function setupAppearance() {
  draw();
  on(EVENTS.LANG, draw);
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', draw);
}
