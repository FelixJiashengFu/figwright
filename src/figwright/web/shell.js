/* The frame around the tools: appearance, collapsible panels, shortcut sheet. */

import { dialog, el } from './core/dom.js';
import { EVENTS, emit, on } from './core/events.js';
import { getLang, t } from './i18n.js';

const CLOSED_KEY = 'fw.closed-panels';
const GLYPH = { system: 'auto', light: 'sun', dark: 'moon' };

export function icon(name) {
  return `<svg class="ui-icon" aria-hidden="true" focusable="false"><use href="/static/icons.svg#${name}"></use></svg>`;
}

/* ----------------------------------------------------------- appearance */
function drawAppearance() {
  const mode = globalThis.fwAppearance?.get() || 'system';
  const button = document.getElementById('appearance');
  button.innerHTML = icon(GLYPH[mode]);
  const label = t('appearance.now', { mode: t(`appearance.${mode}`) });
  button.title = label;
  button.setAttribute('aria-label', label);
}

export function setAppearance(mode) {
  globalThis.fwAppearance?.set(mode);
  drawAppearance();
  emit(EVENTS.APPEARANCE, mode);
}

/* ---------------------------------------------------- collapsible panels */
function readClosed() {
  try {
    const saved = JSON.parse(localStorage.getItem(CLOSED_KEY));
    return new Set(Array.isArray(saved) ? saved : ['connect', 'illustrate']);
  } catch { return new Set(); }
}

/** Turn the heading of every `[data-panel-id]` pane into a disclosure button. */
function setupPanes() {
  const closed = readClosed();
  for (const pane of document.querySelectorAll('.pane[data-panel-id]')) {
    const id = pane.dataset.panelId;
    const heading = pane.querySelector('.pane-head h2');
    const button = el('button', { type: 'button', class: 'pane-toggle' });
    button.append(...heading.childNodes);
    button.insertAdjacentHTML('beforeend', icon('chevron'));
    heading.append(button);
    const show = (open) => {
      pane.classList.toggle('closed', !open);
      button.setAttribute('aria-expanded', String(open));
    };
    show(!closed.has(id));
    button.addEventListener('click', () => {
      const open = pane.classList.contains('closed');
      show(open);
      if (open) closed.delete(id); else closed.add(id);
      try { localStorage.setItem(CLOSED_KEY, JSON.stringify([...closed])); } catch { /* this visit only */ }
    });
  }
}

/* -------------------------------------------------------- shortcut sheet */
const SHORTCUTS = [
  ['keys.general', [
    ['Ctrl K', 'keys.palette'], ['?', 'keys.sheet'], ['Ctrl S', 'keys.save'], ['Ctrl E', 'keys.export'],
  ]],
  ['keys.canvas', [
    ['V', 'keys.select'], ['C', 'keys.connect'], ['T', 'keys.text'], ['N', 'keys.note'],
    ['Enter', 'keys.edit'], ['Shift R', 'keys.rulers'],
  ]],
  ['keys.objects', [
    ['Ctrl Z', 'keys.undo'], ['Ctrl Shift Z', 'keys.redo'], ['Ctrl D', 'keys.duplicate'], ['Ctrl A', 'keys.all'],
    ['Ctrl G', 'keys.group'], ['Ctrl Shift G', 'keys.ungroup'], ['Del', 'keys.delete'], ['← ↑ → ↓', 'keys.nudge'],
  ]],
  ['keys.view', [['Ctrl + wheel', 'keys.zoom'], ['Alt + drag', 'keys.pan']]],
];

const isMac = () => /mac/i.test(navigator.platform || '');

export function shortcutSheet() {
  const mac = isMac();
  const keycaps = (combo) => {
    const parts = combo === '← ↑ → ↓' ? combo.split(' ') : combo.split(/ \+ | /);
    return el('span', { class: 'keys' }, parts.map((k) => el('kbd', {
      text: { Ctrl: mac ? '⌘' : 'Ctrl', Alt: mac ? '⌥' : 'Alt', wheel: t('keys.wheel'), drag: t('keys.drag') }[k] || k,
    })));
  };
  return dialog((box, close) => {
    box.append(el('h2', { text: t('keys.title') }));
    box.append(el('div', { class: 'shortcut-groups' }, SHORTCUTS.map(([heading, rows]) => el('section', {}, [
      el('h3', { text: t(heading) }),
      el('dl', {}, rows.flatMap(([combo, label]) => [el('dt', { text: t(label) }), el('dd', {}, [keycaps(combo)])])),
    ]))));
    box.append(el('div', { class: 'actions' }, [el('button', { class: 'primary', text: t('close'), onclick: () => close() })]));
  });
}

export function setupShell() {
  setupPanes();
  drawAppearance();
  document.getElementById('appearance').addEventListener('click', () => {
    const modes = globalThis.fwAppearance?.MODES || ['system'];
    const now = globalThis.fwAppearance?.get() || 'system';
    setAppearance(modes[(modes.indexOf(now) + 1) % modes.length]);
  });
  document.getElementById('shortcuts').addEventListener('click', () => shortcutSheet());
  on(EVENTS.LANG, drawAppearance);
  // Mac users see ⌘ where the written label says Ctrl.
  if (isMac()) for (const key of document.querySelectorAll('[data-ctrl]')) key.textContent = '⌘';
  document.documentElement.lang = getLang();
}
