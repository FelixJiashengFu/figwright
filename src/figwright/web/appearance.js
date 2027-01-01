/* The appearance popover: light or dark, the backdrop, and solid panels. */

import { el, icon } from './core/dom.js';
import { EVENTS, emit, on } from './core/events.js';
import { t } from './i18n.js';
import { setupLens } from './lens.js';

const GLYPH = { system: 'auto', light: 'sun', dark: 'moon' };
const look = () => globalThis.fwAppearance;
export const SINGLE_KEY_SHORTCUTS_KEY = 'fw.singleKeyShortcuts';
const POPOVER_FOCUSABLE = 'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])';

let singleKeyFallback = true;

export function singleKeyShortcutsEnabled() {
  try {
    if (typeof localStorage !== 'undefined') {
      const saved = localStorage.getItem(SINGLE_KEY_SHORTCUTS_KEY);
      if (saved === 'off' || saved === 'false') return false;
      if (saved === 'on' || saved === 'true') return true;
      return true;
    }
  } catch { /* use in-memory fallback */ }
  return singleKeyFallback;
}

export function setSingleKeyShortcuts(enabled) {
  const on = Boolean(enabled);
  singleKeyFallback = on;
  try {
    if (typeof localStorage !== 'undefined') localStorage.setItem(SINGLE_KEY_SHORTCUTS_KEY, on ? 'on' : 'off');
  } catch { /* this visit only */ }
  if (typeof document !== 'undefined') {
    const box = document.getElementById('appearance-single-keys');
    if (box) box.checked = on;
  }
  return on;
}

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
  if (!pop) return;
  const scheme = look().scheme();
  if (pop.dataset.scheme !== scheme || pop.lang !== document.documentElement.lang) {
    pop.dataset.scheme = scheme;
    pop.lang = document.documentElement.lang;
    const row = pop.querySelector('.appearance-modes') || modes();
    for (const b of row.children) b.lastChild.textContent = t(`appearance.${b.dataset.mode}`);
    const solid = el('input', { type: 'checkbox', id: 'appearance-solid', onchange: (e) => look().setSolid(e.target.checked) });
    solid.checked = look().solid();
    const singleKeys = el('input', { type: 'checkbox', id: 'appearance-single-keys', onchange: (e) => setSingleKeyShortcuts(e.target.checked) });
    singleKeys.checked = singleKeyShortcutsEnabled();
    const fresh = !row.isConnected;
    if (fresh) pop.append(row);
    while (row.nextSibling) row.nextSibling.remove();
    pop.append(
      el('h3', { text: t('appearance.backdrop') }),
      swatches(),
      el('div', { class: 'checks' }, [
        el('label', { class: 'check' }, [solid, el('span', { text: t('appearance.solid') })]),
        el('label', { class: 'check' }, [singleKeys, el('span', { text: t('appearance.singleKeyShortcuts') })]),
      ]),
    );
    if (fresh) setupLens(row);
  }
  for (const b of pop.querySelectorAll('[data-mode]')) b.setAttribute('aria-pressed', String(b.dataset.mode === look().get()));
  const ids = look().BACKDROPS[scheme];
  pop.querySelectorAll('.backdrop').forEach((b, i) => b.setAttribute('aria-pressed', String(look().backdrop(scheme) === ids[i])));
  const singleKeys = pop.querySelector('#appearance-single-keys');
  if (singleKeys) singleKeys.checked = singleKeyShortcutsEnabled();
}

export function setupAppearance() {
  draw();
  on(EVENTS.LANG, draw);
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', draw);
  const pop = document.getElementById('appearance-pop');
  if (!pop) return;
  let trigger = null;
  pop.addEventListener('toggle', (e) => {
    if (e.newState === 'open') {
      const active = document.activeElement;
      trigger = active && active !== document.body && !pop.contains(active)
        ? active
        : document.getElementById('appearance');
      const target = pop.querySelector('.appearance-modes button[aria-pressed="true"]') || pop.querySelector(POPOVER_FOCUSABLE);
      target?.focus?.();
    } else if (e.newState === 'closed') {
      const active = document.activeElement;
      if (!active || active === document.body || pop.contains(active)) {
        const back = trigger?.isConnected ? trigger : document.getElementById('appearance');
        back?.focus?.();
      }
      trigger = null;
    }
  });
}
