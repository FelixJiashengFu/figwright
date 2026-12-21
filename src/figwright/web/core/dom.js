/* Shared DOM, dialog, notification, tab, and icon-select helpers. */

import { getLang, name, t } from '../i18n.js';
import { say } from '../notes.js';
import { EVENTS, emit } from './events.js';
import { state } from './state.js';

let busyCancel = null;
export function busy(text, onCancel) {
  busyCancel = onCancel || null;
  if (typeof document === 'undefined') return;
  const box = document.getElementById('busy');
  const cancelBtn = document.getElementById('busy-cancel');
  if (cancelBtn) cancelBtn.classList.toggle('hidden', !onCancel);
  if (!box) return;
  if (!text) { box.classList.add('hidden'); return; }
  busyText(text);
  box.classList.remove('hidden');
}

export function busyText(text) {
  if (typeof document === 'undefined') return;
  const node = document.getElementById('busy-text');
  if (node) node.textContent = text;
}

export function cancelBusy() {
  if (busyCancel) return busyCancel();
}

let toastTimer = 0;
export function toast(message, bad = false) {
  if (typeof document === 'undefined') return;
  const node = document.getElementById('toast');
  if (!node) return;
  node.textContent = say(message);
  node.classList.toggle('bad', Boolean(bad));
  node.classList.remove('hidden');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.add('hidden'), bad ? 6500 : 3200);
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
  const overlay = document.getElementById('overlay');
  const box = document.getElementById('dialog');
  if (!overlay.classList.contains('hidden')) return Promise.resolve(undefined);
  const focused = document.activeElement;
  const main = document.getElementById('main');
  return new Promise((resolve) => {
    const close = (value) => {
      overlay.classList.add('hidden');
      if (main) main.inert = false;
      box.replaceChildren();
      document.removeEventListener('keydown', onKey);
      overlay.removeEventListener('mousedown', onBackdrop);
      if (focused instanceof HTMLElement && focused.isConnected) focused.focus();
      resolve(value);
    };
    const focusable = () => [...box.querySelectorAll('button, input, select, textarea, a[href]')]
      .filter((item) => !item.disabled && item.tabIndex >= 0 && item.getClientRects().length);
    const onKey = (e) => {
      if (e.key === 'Escape' && !e.isComposing) { e.stopPropagation(); close(undefined); }
      if (e.key !== 'Tab') return;
      const items = focusable();
      const edge = e.shiftKey ? items[0] : items.at(-1);
      if (document.activeElement === edge || !items.includes(document.activeElement)) {
        e.preventDefault();
        (e.shiftKey ? items.at(-1) || box : items[0] || box).focus();
      }
    };
    const onBackdrop = (e) => { if (e.target === overlay) close(undefined); };
    box.replaceChildren();
    build(box, close);
    const heading = box.querySelector('h2, p');
    if (heading) {
      heading.id = 'dialog-heading';
      box.setAttribute('aria-labelledby', heading.id);
    } else box.removeAttribute('aria-labelledby');
    overlay.classList.remove('hidden');
    if (main) main.inert = true;
    document.addEventListener('keydown', onKey);
    overlay.addEventListener('mousedown', onBackdrop);
    (focusable()[0] || box).focus();
  });
}

export function confirmBox(message, okLabel) {
  return dialog((box, close) => {
    box.append(el('p', { text: message }));
    box.append(el('div', { class: 'actions' }, [
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close(false) }),
      el('button', { class: 'primary', text: okLabel || t('ok'), onclick: () => close(true) }),
    ]));
  });
}

export function prompt(message, value) {
  return dialog((box, close) => {
    box.append(el('p', { text: message }));
    const input = el('input', { type: 'text', value: value || '', 'aria-label': message });
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') close(input.value.trim()); });
    box.append(input);
    box.append(el('div', { class: 'actions' }, [
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close(undefined) }),
      el('button', { class: 'primary', text: t('ok'), onclick: () => close(input.value.trim()) }),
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
  document.body.dataset.tab = id;
  for (const b of document.querySelectorAll('#tabs button')) {
    const active = b.dataset.go === id;
    b.classList.toggle('on', active);
    if (active) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
  }
  for (const s of document.querySelectorAll('.tab')) s.classList.toggle('on', s.id === `tab-${id}`);
  emit(EVENTS.TAB, id);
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
    for (const n of names.sort()) {
      group.append(el('option', { value: n, text: getLang() === 'zh' ? ((meta[n] && meta[n].zh) || n) : n, selected: n === current }));
    }
    select.append(group);
  }
  if (current) select.value = current;
  return select;
}
