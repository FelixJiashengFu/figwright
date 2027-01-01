/* The frame around the tools: icons, sliders, tooltips and the shortcut sheet. */

import { dialog, el } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
import { setupAppearance } from './appearance.js';
import { getLang, t } from './i18n.js';
import { setupPanes } from './panes.js';

/* -------------------------------------------------------- shortcut sheet */
const SHORTCUTS = [
  ['keys.general', [
    ['Ctrl K', 'keys.palette'], ['Ctrl /', 'keys.sheet'], ['Ctrl S', 'keys.save'], ['Ctrl E', 'keys.export'],
  ]],
  ['keys.canvas', [
    ['V', 'keys.select'], ['C', 'keys.connect'], ['T', 'keys.text'], ['N', 'keys.note'],
    ['Enter', 'keys.edit'], ['Shift R', 'keys.rulers'], ['Ctrl \\', 'keys.panels'],
  ]],
  ['keys.objects', [
    ['Ctrl Z', 'keys.undo'], ['Ctrl Shift Z', 'keys.redo'], ['Ctrl D', 'keys.duplicate'], ['Ctrl A', 'keys.all'],
    ['Ctrl G', 'keys.group'], ['Ctrl Shift G', 'keys.ungroup'], ['Del', 'keys.delete'], ['← ↑ → ↓', 'keys.nudge'],
  ]],
  ['keys.view', [['Ctrl + wheel', 'keys.zoom'], ['Alt + drag', 'keys.pan'], ['← ↑ → ↓', 'keys.panArrows']]],
];

const isMac = () => /mac/i.test(navigator.platform || '');

/** One key as it is written on this computer's keyboard. */
export function keyName(key, mac = isMac()) {
  return (mac && { Ctrl: '⌘', Alt: '⌥', Shift: '⇧' }[key]) || { wheel: t('keys.wheel'), drag: t('keys.drag') }[key] || key;
}

/** A label such as "Undo (Ctrl+Z)", as a Mac writes it. */
export function macLabel(text) {
  return text.replace(/(?:(?:Ctrl|Alt|Shift)\+)+/g, (keys) => ['Alt', 'Shift', 'Ctrl'].filter((key) => keys.includes(key)).map((key) => keyName(key, true)).join(''));
}

export function keycaps(combo) {
  const parts = combo === '← ↑ → ↓' ? combo.split(' ') : combo.split(/ \+ | /);
  return el('span', { class: 'keys' }, parts.map((key) => el('kbd', { text: keyName(key) })));
}

export function shortcutSheet() {
  return dialog((box, close) => {
    box.append(el('h2', { text: t('keys.title') }));
    box.append(el('div', { class: 'shortcut-groups' }, SHORTCUTS.map(([heading, rows]) => el('section', {}, [
      el('h3', { text: t(heading) }),
      el('dl', {}, rows.flatMap(([combo, label]) => [el('dt', { text: t(label) }), el('dd', {}, [keycaps(combo)])])),
    ]))));
    box.append(el('div', { class: 'actions' }, [el('button', { class: 'primary', text: t('close'), onclick: () => close() })]));
  });
}

/** Mac users see ⌘ where the written labels say Ctrl. */
function setupMacLabels() {
  for (const key of document.querySelectorAll('[data-ctrl]')) key.textContent = '⌘';
  const rewrite = () => {
    for (const node of document.querySelectorAll('[data-i-ctrl]')) {
      for (const name of ['title', 'aria-label']) node.setAttribute(name, macLabel(node.getAttribute(name) || ''));
    }
  };
  rewrite();
  on(EVENTS.LANG, rewrite);
}

/** Fill a slider's track up to its thumb. Sliders come and go, so this listens on the page. */
function setupSliders() {
  const fill = (input) => {
    const [min, max] = [Number(input.min || 0), Number(input.max || 100)];
    input.style.setProperty('--fill', `${((input.value - min) / (max - min || 1)) * 100}%`);
  };
  const all = (root) => root.querySelectorAll('input[type=range]').forEach(fill);
  document.addEventListener('input', (e) => { if (e.target.type === 'range') fill(e.target); });
  new MutationObserver(() => all(document.getElementById('lab-controls'))).observe(document.getElementById('lab-controls'), { childList: true });
  all(document);
}

export function setupShell() {
  setupPanes();
  setupAppearance();
  setupSliders();
  document.getElementById('shortcuts').addEventListener('click', () => shortcutSheet());
  if (isMac()) setupMacLabels();
  document.documentElement.lang = getLang();
}
