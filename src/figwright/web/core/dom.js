/* Shared DOM, dialog, notification, tab, and icon-select helpers. */

import { getLang, name, t } from '../i18n.js';
import { iconLabel } from '../icon-names.js';
import { say } from '../notes.js';
import { EVENTS, emit } from './events.js';
import { state } from './state.js';

const announceTimers = { polite: 0, assertive: 0 };
export function announce(message, priority = 'polite') {
  if (typeof document === 'undefined') return;
  const key = priority === 'assertive' ? 'assertive' : 'polite';
  const region = document.getElementById(key === 'assertive' ? 'sr-assertive' : 'sr-polite');
  const text = say(message);
  if (!region || !text) return;
  clearTimeout(announceTimers[key]);
  announceTimers[key] = 0;
  if (region.textContent === text) {
    region.textContent = '';
    announceTimers[key] = setTimeout(() => {
      announceTimers[key] = 0;
      region.textContent = text;
    }, 30);
  } else {
    region.textContent = text;
  }
}

let busyCancel = null;
export function busy(text, onCancel) {
  busyCancel = onCancel || null;
  if (typeof document === 'undefined') return;
  const box = document.getElementById('busy');
  const cancelBtn = document.getElementById('busy-cancel');
  if (cancelBtn) cancelBtn.classList.toggle('hidden', !onCancel);
  if (!box) return;
  if (!text) { box.classList.add('hidden'); return; }
  const wasHidden = box.classList.contains('hidden');
  const prev = document.getElementById('busy-text')?.textContent;
  box.classList.remove('hidden');
  if (wasHidden || prev !== text) busyText(text);
}

/** Progress on screen. `spoken` is what a screen reader hears; pass '' for a mere change of the clock. */
export function busyText(text, spoken = text) {
  if (typeof document === 'undefined') return;
  const node = document.getElementById('busy-text');
  if (node) node.textContent = say(text) || '';
  if (spoken) announce(spoken, 'polite');
}

export function cancelBusy() {
  if (busyCancel) return busyCancel();
}

let toastTimer = 0;
let toastBad = false;
let toastPaused = false;
let toastWired = false;

function dismissToast() {
  clearTimeout(toastTimer);
  toastTimer = 0;
  toastBad = false;
  toastPaused = false;
  if (typeof document === 'undefined') return;
  const box = document.getElementById('toast');
  if (!box) return;
  box.classList.add('hidden');
  box.classList.remove('bad');
  box.removeAttribute('tabindex');
  box.replaceChildren();
}

/** The status line at the foot of the drawing page can take several lines; the toast stays above it. */
function placeToast() {
  const line = document.getElementById('status')?.getBoundingClientRect?.();
  document.getElementById('toast')?.style?.setProperty('--above-status', `${line?.height ? Math.round(window.innerHeight - line.top + 10) : 0}px`);
}

function scheduleToastHide() {
  clearTimeout(toastTimer);
  toastTimer = 0;
  if (toastBad || toastPaused) return;
  // Long messages stay longer. A Chinese character takes about as long to read as two letters.
  const text = document.getElementById('toast')?.textContent || '';
  const length = [...text].reduce((sum, c) => sum + (c > '\u2e7f' ? 2 : 1), 0);
  toastTimer = setTimeout(dismissToast, Math.min(12000, Math.max(3200, 1200 + 55 * length)));
}

function wireToast(box) {
  if (toastWired || !box || typeof document === 'undefined') return;
  toastWired = true;
  box.addEventListener('pointerenter', () => {
    if (!toastBad) { toastPaused = true; clearTimeout(toastTimer); toastTimer = 0; }
  });
  box.addEventListener('pointerleave', () => {
    if (!toastBad && !box.classList.contains('hidden')) { toastPaused = false; scheduleToastHide(); }
  });
  box.addEventListener('focusin', () => {
    if (!toastBad) { toastPaused = true; clearTimeout(toastTimer); toastTimer = 0; }
  });
  box.addEventListener('focusout', (e) => {
    if (!toastBad && !box.contains(e.relatedTarget) && !box.classList.contains('hidden')) {
      toastPaused = false;
      scheduleToastHide();
    }
  });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || e.isComposing) return;
    if (!toastBad || box.classList.contains('hidden')) return;
    if (document.getElementById('dialog')?.open) return;
    dismissToast();
  });
}

/** One message, or a list of messages that are shown together, each on a line of its own. */
export function toast(message, bad = false) {
  if (typeof document === 'undefined') return;
  const box = document.getElementById('toast');
  if (!box) return;
  wireToast(box);
  const text = [].concat(message).map(say).join('\n');
  if (!text) return;
  toastBad = Boolean(bad);
  toastPaused = false;
  clearTimeout(toastTimer);
  toastTimer = 0;
  box.classList.toggle('bad', toastBad);
  const msg = el('span', { class: 'toast-msg', text });
  if (toastBad) {
    box.removeAttribute('tabindex');
    const closeBtn = el('button', {
      type: 'button',
      class: 'toast-close',
      'data-i': 'close',
      'data-i-label': 'toast.dismiss',
      'aria-label': t('toast.dismiss'),
      text: t('close'),
      onclick: dismissToast,
    });
    box.replaceChildren(msg, closeBtn);
  } else {
    box.tabIndex = 0;
    box.replaceChildren(msg);
  }
  box.classList.remove('hidden');
  placeToast();
  announce(text, toastBad ? 'assertive' : 'polite');
  if (!toastBad) scheduleToastHide();
}

export function fail(err) {
  const isApiError = Boolean(err && err.name === 'ApiError');
  const message = say(isApiError ? err.message : (err && err.message) || String(err));
  toast(/Failed to fetch|NetworkError/i.test(message) ? t('err.network') : message, true);
  if (!isApiError) console.error(err);
}

export function status(text) {
  if (typeof document === 'undefined') return;
  const node = document.getElementById('status');
  if (node) node.textContent = say(text) || '';
  placeToast();
}

export function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k === 'html') node.innerHTML = v;      // only ever called with values this app builds
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v === true ? '' : v);
  }
  for (const c of [].concat(children)) if (c) node.append(c);
  return node;
}

/** Markup for one symbol of icons.svg. */
export function icon(name) {
  return `<svg class="ui-icon" aria-hidden="true" focusable="false"><use href="/static/icons.svg#${name}"></use></svg>`;
}

/** Once a thumbnail has loaded: one taller than wide shows its top part, for the whole would be a sliver. */
export function markTall({ target }) {
  target.closest('.thumb').classList.toggle('tall', target.naturalHeight > target.naturalWidth);
}

let nextControlId = 0;
export function uid(prefix = 'fw') { return `${prefix}-${++nextControlId}`; }

export function labeledField(labelText, control, opts = {}) {
  const id = control.id || uid(opts.idPrefix || 'field');
  if (!control.id) control.id = id;
  if (opts.ariaLabel) control.setAttribute('aria-label', opts.ariaLabel);
  const label = el('label', { for: id, text: labelText, style: opts.labelStyle || null });
  return el('div', { class: opts.rowClass || 'prop' }, [label, control, ...[].concat(opts.extra || [])]);
}

export function fieldGroup(labelText, children, opts = {}) {
  const labelId = uid(opts.idPrefix || 'group');
  const label = el('label', { id: labelId, text: labelText, style: opts.labelStyle || null });
  return el('div', { class: opts.rowClass || 'prop', role: 'group', 'aria-labelledby': labelId }, [label, ...[].concat(children || [])]);
}

export function iconButton(glyph, label, onClick, opts = {}) {
  const { title, ...rest } = opts;
  return el('button', {
    type: 'button',
    text: glyph ?? '',
    'aria-label': label,
    title: title ?? label,
    onclick: onClick,
    ...rest,
  });
}

export function toggleButton(glyph, label, pressed, onClick, opts = {}) {
  return iconButton(glyph, label, onClick, { ...opts, 'aria-pressed': String(Boolean(pressed)) });
}

export function options(select, values, group, current) {
  select.replaceChildren();
  for (const v of values) {
    const value = typeof v === 'string' ? v : v.id;
    const label = typeof v === 'string' ? (group ? name(group, v) : v) : (v.label?.[getLang()] || v.label || value);
    select.append(el('option', { value, text: label, selected: value === current }));
  }
  if (current !== undefined) select.value = current;
}

/** A modal dialog. `build(close)` fills the body; resolves with whatever close() was given. */
export function dialog(build) {
  const box = document.getElementById('dialog');
  if (!box || box.open) return Promise.resolve(undefined);
  const focused = document.activeElement;
  return new Promise((resolve) => {
    let settled = false;
    const cleanup = () => {
      box.removeEventListener('cancel', onCancel);
      box.removeEventListener('close', onClose);
      box.removeEventListener('mousedown', onBackdrop);
      box.removeEventListener('keydown', onKey);
      box.replaceChildren();
      if (typeof HTMLElement !== 'undefined' && focused instanceof HTMLElement && focused.isConnected) focused.focus();
    };
    const close = (value) => {
      if (settled) return;
      settled = true;
      if (box.open && typeof box.close === 'function') box.close();
      cleanup();
      resolve(value);
    };
    const focusable = () => [...box.querySelectorAll(
      'button, input, select, textarea, a[href], summary, [tabindex]:not([tabindex="-1"])',
    )].filter((item) => !item.disabled && item.tabIndex >= 0 && item.getClientRects().length);
    const onCancel = (e) => {
      e.preventDefault();
      close(undefined);
    };
    // The dialog before this one reports its closing late, when this one is already open.
    const onClose = () => { if (!box.open) close(undefined); };
    const onKey = (e) => {
      if (e.key === 'Escape' && !e.isComposing) {
        e.preventDefault();
        e.stopPropagation();
        close(undefined);
        return;
      }
      if (e.key !== 'Tab') return;
      const items = focusable();
      if (!items.length) {
        e.preventDefault();
        box.focus();
        return;
      }
      const edge = e.shiftKey ? items[0] : items.at(-1);
      if (document.activeElement === edge || !items.includes(document.activeElement)) {
        e.preventDefault();
        (e.shiftKey ? items.at(-1) : items[0]).focus();
      }
    };
    const onBackdrop = (e) => {
      if (e.target !== box) return;
      const r = box.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) {
        e.preventDefault();
        close(undefined);
      }
    };
    box.replaceChildren();
    build(box, close);
    const heading = box.querySelector('h2, p');
    if (heading) {
      heading.id = 'dialog-heading';
      box.setAttribute('aria-labelledby', heading.id);
    } else box.removeAttribute('aria-labelledby');
    box.addEventListener('cancel', onCancel);
    box.addEventListener('close', onClose);
    box.addEventListener('mousedown', onBackdrop);
    box.addEventListener('keydown', onKey);
    if (typeof box.showModal === 'function') box.showModal();
    (focusable()[0] || box).focus();
  });
}

/** Ask before going on. `danger` marks a step that cannot be undone. */
export function confirmBox(message, okLabel, danger = false) {
  return dialog((box, close) => {
    box.append(el('p', { text: message }));
    box.append(el('div', { class: 'actions' }, [
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close(false) }),
      el('button', { class: danger ? 'primary danger' : 'primary', text: okLabel || t('ok'), onclick: () => close(true) }),
    ]));
  });
}

export function prompt(message, value, okLabel = t('ok')) {
  return dialog((box, close) => {
    box.append(el('p', { text: message }));
    const input = el('input', { type: 'text', value: value || '', 'aria-label': message });
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.isComposing) close(input.value.trim()); });
    box.append(input);
    box.append(el('div', { class: 'actions' }, [
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close(undefined) }),
      el('button', { class: 'primary', text: okLabel, onclick: () => close(input.value.trim()) }),
    ]));
  });
}

export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = el('a', { href: url, download: filename });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

export function showTab(id) {
  const from = document.body.dataset.tab;
  if (from !== id && !toastBad) dismissToast();
  document.body.dataset.tab = id;
  for (const b of document.querySelectorAll('#tabs button')) {
    const active = b.dataset.go === id;
    b.classList.toggle('on', active);
    if (active) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
  }
  for (const s of document.querySelectorAll('.tab')) s.classList.toggle('on', s.id === `tab-${id}`);
  emit(EVENTS.TAB, id);
  placeToast();
  // The button that led to the canvas may sit on the page just hidden. Keep the keyboard in use.
  if (id !== 'draw' || !from || from === id) return;
  const at = document.activeElement;
  if (!at || at === document.body || !at.getClientRects().length) document.getElementById('canvas-wrap')?.focus({ preventScroll: true });
}

/** Group the icon library by category for a <select>, in the current language. */
export function fillIconSelect(select, current) {
  const meta = state.icons.meta || {};
  const cats = state.icons.categories || {};
  const byCat = new Map();
  for (const n of Object.keys(state.icons.icons || {})) {
    const cat = (meta[n] && meta[n].cat) || 'general';
    if (!byCat.has(cat)) byCat.set(cat, []);
    byCat.get(cat).push(n);
  }
  for (const [cat, names] of byCat) {
    const label = (cats[cat] && (cats[cat][getLang()] || cats[cat].zh)) || cat;
    const group = el('optgroup', { label });
    for (const n of names.sort()) group.append(el('option', { value: n, text: iconLabel(n), selected: n === current }));
    select.append(group);
  }
  if (current) select.value = current;
  return select;
}
