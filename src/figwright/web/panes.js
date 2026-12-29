/* The floating side panels: their tabs, hiding them, and bringing the panel
 * that holds a control into view before the control is used. */

import { state } from './core/state.js';
import { setupLens } from './lens.js';

const PANES_KEY = 'fw.panes';
const SIDES_KEY = 'fw.sides';
const NARROW = '(max-width: 980px)';

const load = (key) => { try { return JSON.parse(localStorage.getItem(key)) || {}; } catch { return {}; } };
const keep = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* this visit only */ } };

export const narrow = () => matchMedia(NARROW).matches;

/** Run `change`, and keep the figure fitted if it was fitted before. */
export function keepFit(change) {
  const ed = state.editor;
  const fitted = ed?.scene && ed.fitted;
  change();
  if (fitted) { ed.fit(); ed.render({ viewport: true, overlay: true }); }
}

/* ---------------------------------------------------------------- tabs */
function choose(tab) {
  for (const other of tab.closest('[role=tablist]').querySelectorAll('[role=tab]')) {
    const on = other === tab;
    other.classList.toggle('on', on);
    other.setAttribute('aria-selected', String(on));
    other.tabIndex = on ? 0 : -1;
    document.getElementById(other.getAttribute('aria-controls')).hidden = !on;
  }
}

function setupTabs() {
  const chosen = load(PANES_KEY);
  document.querySelectorAll('.side [role=tablist]').forEach((list, i) => {
    const tabs = [...list.querySelectorAll('[role=tab]')];
    const pick = (tab) => { choose(tab); chosen[i] = tab.id; keep(PANES_KEY, chosen); };
    const saved = tabs.find((tab) => tab.id === chosen[i]);
    if (saved) choose(saved);
    for (const tab of tabs) tab.addEventListener('click', () => pick(tab));
    list.addEventListener('keydown', (e) => {
      const at = tabs.indexOf(document.activeElement);
      const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (to === undefined || at < 0) return;
      e.preventDefault();
      const next = tabs[(to + tabs.length) % tabs.length];
      pick(next);
      next.focus();
    });
  });
}

/* --------------------------------------------------------------- sides */
const hiddenSides = load(SIDES_KEY);

function setSide(side, shown) {
  keepFit(() => {
    document.body.classList.toggle(`no-${side}`, !shown);
    document.getElementById(`toggle-${side}`).setAttribute('aria-pressed', String(shown));
  });
  hiddenSides[side] = shown ? undefined : 'off';
  keep(SIDES_KEY, hiddenSides);
}

const sideShown = (side) => !document.body.classList.contains(`no-${side}`);

/** Both panels away for a clear view of the figure, or both back. */
export function togglePanels() {
  const show = !(sideShown('left') || sideShown('right'));
  setSide('left', show);
  setSide('right', show);
}

/** On a narrow screen a tab shows one of its panels at a time. */
export function showPanel(tab, view) {
  if (tab.dataset.view === view) return;
  tab.dataset.view = view;
  for (const b of tab.querySelectorAll('[data-panel]')) {
    b.setAttribute('aria-pressed', String(b.dataset.panel === view));
  }
  const editor = state.editor;
  if (tab.id === 'tab-draw' && view === 'canvas' && editor?.needsFit && editor.wrap.clientWidth) {
    editor.fit();
    editor.render();
  }
}

/** Open whatever hides `node`: its panel tab, its side, or its narrow view. */
export function reveal(node) {
  const group = node.closest('.pane-group');
  if (group) choose(document.getElementById(`${group.id}-tab`));
  const side = node.closest('.side');
  if (!side) return node;
  const name = side.classList.contains('left') ? 'left' : 'right';
  if (narrow()) showPanel(side.closest('.tab'), name === 'left' ? 'tools' : 'inspect');
  else if (!sideShown(name)) setSide(name, true);
  return node;
}

/* --------------------------------------------------------------- docks */
/** Tell CSS how wide the two top docks are, and whether the title dock fits between them. */
function measureDocks() {
  const [left, right] = ['.dock-left', '.dock-right'].map((s) => document.querySelector(s));
  const update = () => {
    if (narrow()) { document.body.classList.remove('two-rows'); return; }
    const root = document.documentElement;
    root.style.setProperty('--dock-left', `${left.offsetWidth}px`);
    root.style.setProperty('--dock-right', `${right.offsetWidth}px`);
    const heading = document.querySelector('.tab.on .stage-heading');
    const actions = heading?.querySelector('.stage-actions');
    if (!actions) return;
    const need = actions.scrollWidth + 150;
    const room = window.innerWidth - left.offsetWidth - right.offsetWidth - 64;
    keepFit(() => document.body.classList.toggle('two-rows', room < need));
  };
  const sizes = new ResizeObserver(update);
  for (const node of [left, right, document.body, ...document.querySelectorAll('.stage-actions')]) sizes.observe(node);
  update();
}

/* ------------------------------------------------------------- toolbar */
const TOOLBAR_ITEM = 'button, select';

export function setupToolbar() {
  const toolbar = document.getElementById('toolbar');
  if (!toolbar) return;
  const media = matchMedia(NARROW);
  const syncOrientation = () => {
    toolbar.setAttribute('aria-orientation', media.matches ? 'horizontal' : 'vertical');
  };
  syncOrientation();
  media.addEventListener?.('change', syncOrientation);

  const allItems = () => [...toolbar.querySelectorAll(TOOLBAR_ITEM)];
  const enabledItems = () => allItems().filter((node) => !node.disabled && !node.hidden);
  const setCurrent = (target) => {
    const enabled = enabledItems();
    const current = enabled.includes(target)
      ? target
      : (toolbar.querySelector('button.on:not(:disabled), button[aria-pressed="true"]:not(:disabled)') || enabled[0] || null);
    for (const node of allItems()) node.tabIndex = node === current ? 0 : -1;
  };

  setCurrent(null);
  toolbar.addEventListener('focusin', (e) => {
    if (enabledItems().includes(e.target)) setCurrent(e.target);
  });
  if (typeof MutationObserver === 'function') {
    new MutationObserver(() => {
      const enabled = enabledItems();
      if (enabled.length && !enabled.some((node) => node.tabIndex === 0)) setCurrent(null);
    }).observe(toolbar, { subtree: true, attributes: true, attributeFilter: ['disabled', 'hidden'] });
  }
  toolbar.addEventListener('keydown', (e) => {
    if (e.isComposing || e.altKey || e.ctrlKey || e.metaKey) return;
    const list = enabledItems();
    const at = list.indexOf(document.activeElement);
    if (at < 0) return;
    const horizontal = toolbar.getAttribute('aria-orientation') === 'horizontal';
    const nextMap = horizontal
      ? { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: list.length - 1 }
      : { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: list.length - 1 };
    const to = nextMap[e.key];
    if (to === undefined) return;
    e.preventDefault();
    const next = list[(to + list.length) % list.length];
    setCurrent(next);
    next.focus();
  });
}

export function setupPanes() {
  setupTabs();
  setupToolbar();
  for (const side of ['left', 'right']) {
    if (hiddenSides[side] === 'off') setSide(side, false);
    document.getElementById(`toggle-${side}`).addEventListener('click', () => setSide(side, !sideShown(side)));
  }
  for (const host of document.querySelectorAll('.lens')) setupLens(host);
  measureDocks();
}
