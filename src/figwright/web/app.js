/* Figwright web app: wiring, API client, tabs and dialogs.
 * The drawing itself lives in editor.js, charts in plot.js, pictures in imagelab.js.
 */

import { getLang, name, setLang, t } from './i18n.js';
import { say } from './notes.js';
import * as S from './scene.js';
import { chooseStyle, styleButton, themeById, workflowSample } from './styles.js';
import { Editor } from './editor.js';
import { setupPlot } from './plot.js';
import { setupImageLab } from './imagelab.js';
import { setupIllustrations } from './illustrations.js';
import { setupSettings } from './settings.js';
import { importFigure, setupProjects } from './projects.js';

export const state = {
  meta: null,
  config: null,
  editor: null,
  project: null, // {id, name, rev}
};

/* ------------------------------------------------------------------- api */
const TOKEN_KEY = 'fw.token';

function token() {
  const url = new URL(location.href);
  const q = url.searchParams.get('token');
  if (q) {
    try { sessionStorage.setItem(TOKEN_KEY, q); } catch { /* private window */ }
    url.searchParams.delete('token');
    history.replaceState(null, '', url);
    return q;
  }
  try { return sessionStorage.getItem(TOKEN_KEY) || ''; } catch { return ''; }
}

function headers(extra) {
  const h = { ...(extra || {}) };
  const tk = token();
  if (tk) h['X-Figwright-Token'] = tk;
  return h;
}

export class ApiError extends Error {
  constructor(message, code, status) { super(message); this.code = code; this.status = status; }
}

async function parse(res) {
  if (res.ok) return res;
  let message = `HTTP ${res.status}`;
  let code = 'http';
  try {
    const body = await res.json();
    if (body && body.error) { message = body.error.message || message; code = body.error.code || code; }
  } catch { /* not JSON */ }
  throw new ApiError(message, code, res.status);
}

export const api = {
  async get(path) {
    const res = await parse(await fetch(path, { headers: headers(), credentials: 'same-origin' }));
    return res.json();
  },
  async send(path, body, method = 'POST') {
    const res = await parse(await fetch(path, {
      method, credentials: 'same-origin',
      headers: headers({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(body ?? {}),
    }));
    return res.status === 204 ? null : res.json();
  },
  async form(path, data) {
    const res = await parse(await fetch(path, { method: 'POST', credentials: 'same-origin', headers: headers(), body: data }));
    return res.json();
  },
  async del(path) {
    const res = await parse(await fetch(path, { method: 'DELETE', credentials: 'same-origin', headers: headers() }));
    return res.json();
  },
  /** POST that returns a file; hands back the blob plus the server's notes. */
  async download(path, body) {
    const res = await parse(await fetch(path, {
      method: 'POST', credentials: 'same-origin',
      headers: headers({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(body ?? {}),
    }));
    const read = (h) => { try { return JSON.parse(decodeURIComponent(res.headers.get(h) || '')) ; } catch { return null; } };
    const disp = res.headers.get('Content-Disposition') || '';
    const star = /filename\*=UTF-8''([^;]+)/i.exec(disp);
    const plain = /filename="([^"]+)"/i.exec(disp);
    return {
      blob: await res.blob(),
      filename: star ? decodeURIComponent(star[1]) : (plain ? plain[1] : 'figwright'),
      notes: read('X-Figwright-Notes') || [],
      info: read('X-Figwright-Info'),
    };
  },
};

/** Start a background job and wait for it, showing progress. */
let jobRunning = false;
export async function runJob(start, label) {
  if (jobRunning) {
    toast(getLang() === 'zh' ? '已有任务正在运行' : 'A job is already running', true);
    return null;
  }
  jobRunning = true;
  busy(label || '...');
  try {
    const { job } = await start();
    busy(label || '...', async () => { try { await api.del(`/api/jobs/${job}`); } catch { /* already gone */ } });
    for (let i = 0; ; i++) {
      await new Promise((r) => setTimeout(r, i < 10 ? 220 : 600));
      const view = await api.get(`/api/jobs/${job}`);
      if (view.stage) busyText(`${view.stage}${view.seconds > 2 ? `  ${Math.round(view.seconds)}s` : ''}`);
      if (view.status === 'done') return view.result;
      if (view.status === 'cancelled') return null;
      if (view.status === 'error') throw new ApiError(view.error?.message || 'failed', view.error?.code);
    }
  } finally { jobRunning = false; busy(null); }
}

/* ------------------------------------------------------------------- ui */
const announceTimers = { polite: 0, assertive: 0 };
export function announce(message, priority = 'polite') {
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
  const box = document.getElementById('busy');
  busyCancel = onCancel || null;
  document.getElementById('busy-cancel').classList.toggle('hidden', !onCancel);
  if (!text) { box.classList.add('hidden'); return; }
  const wasHidden = box.classList.contains('hidden');
  const prev = document.getElementById('busy-text').textContent;
  box.classList.remove('hidden');
  if (wasHidden || prev !== text) busyText(text);
}
export function busyText(text) {
  const label = say(text) || '';
  document.getElementById('busy-text').textContent = label;
  if (label) announce(label, 'polite');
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
  const box = document.getElementById('toast');
  if (!box) return;
  box.classList.add('hidden');
  box.classList.remove('bad');
  box.removeAttribute('tabindex');
  box.replaceChildren();
}

function scheduleToastHide() {
  clearTimeout(toastTimer);
  toastTimer = 0;
  if (toastBad || toastPaused) return;
  toastTimer = setTimeout(dismissToast, 3200);
}

function wireToast(box) {
  if (toastWired || !box) return;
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
    const overlay = document.getElementById('overlay');
    if (overlay && !overlay.classList.contains('hidden')) return;
    dismissToast();
  });
}

export function toast(message, bad = false) {
  const box = document.getElementById('toast');
  wireToast(box);
  const text = say(message);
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
  announce(text, toastBad ? 'assertive' : 'polite');
  if (!toastBad) scheduleToastHide();
}

export function fail(err) {
  const message = say(err instanceof ApiError ? err.message : (err && err.message) || String(err));
  toast(/Failed to fetch|NetworkError/i.test(message) ? t('err.network') : message, true);
  if (!(err instanceof ApiError)) console.error(err);
}

export function status(text) { document.getElementById('status').textContent = say(text) || ''; }

function applyDrawResult(out, revision, opts = {}) {
  if (!out) return false;
  const ed = state.editor;
  if (!ed.isCurrent(revision)) {
    toast(getLang() === 'zh' ? '运行期间图稿已改变，结果未应用' : 'The figure changed while this operation ran. Its result was skipped.', true);
    return false;
  }
  ed.load(out.scene, { notes: out.notes, issues: out.issues, ...opts });
  return true;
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
    const input = el('input', { type: 'text', value: value || '' });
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

/* ---------------------------------------------------------------- export */
const RASTER = ['png', 'jpeg', 'tiff', 'webp', 'pdf'];

export async function exportDialog(scene) {
  const sizes = state.meta.sizes[getLang()];
  const pick = { format: 'pptx', size: 'double', dpi: 300, transparent: false, notes: false, embed: true, disclosure: true };
  const formats = [
    ['pptx', 'PowerPoint', getLang() === 'zh' ? '形状和文字都能继续改' : 'editable shapes and text'],
    ['svg', 'SVG', getLang() === 'zh' ? 'Illustrator、Inkscape 都认；再打开还能编辑' : 'opens in Illustrator or Inkscape, and reopens here'],
    ['png', 'PNG', getLang() === 'zh' ? '投稿最常要的位图' : 'the usual bitmap for submission'],
    ['tiff', 'TIFF', getLang() === 'zh' ? '很多期刊点名要' : 'asked for by many journals'],
    ['jpeg', 'JPEG', getLang() === 'zh' ? '有损，给幻灯片用' : 'lossy, fine for slides'],
    ['webp', 'WebP', getLang() === 'zh' ? '网页位图，支持透明' : 'web bitmap with optional transparency'],
    ['pdf', 'PDF', getLang() === 'zh' ? '位图 PDF；要矢量用下面的打印' : 'bitmap PDF; use Print below for vector'],
    ['html', getLang() === 'zh' ? '分享页' : 'Share page', getLang() === 'zh' ? '单个 HTML，发给别人直接看' : 'one HTML file anyone can open'],
    ['record', getLang() === 'zh' ? '制作记录' : 'Provenance record', getLang() === 'zh' ? '这张图是怎么来的' : 'how this figure was made'],
    ['record-json', getLang() === 'zh' ? '制作记录 JSON' : 'Provenance JSON', getLang() === 'zh' ? '供脚本读取的制作记录' : 'machine-readable provenance'],
    ['json', 'JSON', getLang() === 'zh' ? '原始数据，方便脚本处理' : 'the raw scene, for scripts'],
  ];
  await dialog((box, close) => {
    box.append(el('h2', { text: t('export.title') }));
    const fmtWrap = el('div', { class: 'opts' });
    const sizeSet = el('fieldset');
    const embed = el('input', { type: 'checkbox', checked: true });
    embed.addEventListener('change', () => { pick.embed = embed.checked; });
    const embedLabel = el('label', { class: 'check' }, [embed, el('span', {
      text: getLang() === 'zh' ? '嵌入可重新编辑的图稿数据及制作记录' : 'Embed editable scene data and provenance',
    })]);
    const disc = el('input', { type: 'checkbox', checked: true });
    disc.addEventListener('change', () => { pick.disclosure = disc.checked; });
    const disclosureLabel = el('label', { class: 'check' }, [disc, el('span', { text: t('export.disclosure') })]);
    const notes = el('input', { type: 'checkbox' });
    notes.addEventListener('change', () => { pick.notes = notes.checked; });
    const notesLabel = el('label', { class: 'check' }, [notes, el('span', { text: t('export.notes') })]);
    const refresh = () => {
      for (const b of fmtWrap.children) {
        b.classList.toggle('on', b.dataset.v === pick.format);
        b.setAttribute('aria-pressed', String(b.dataset.v === pick.format));
      }
      sizeSet.classList.toggle('hidden', !RASTER.includes(pick.format));
      embedLabel.classList.toggle('hidden', pick.format !== 'svg');
      disclosureLabel.classList.toggle('hidden', pick.format !== 'pptx');
      notesLabel.classList.toggle('hidden', !['pptx', 'svg', 'html'].includes(pick.format));
    };
    for (const [id, label, hint] of formats) {
      fmtWrap.append(el('button', { 'data-v': id, onclick: () => { pick.format = id; refresh(); } }, [
        el('b', { text: label }), el('small', { text: hint }),
      ]));
    }
    box.append(el('fieldset', {}, [el('legend', { text: t('export.format') }), fmtWrap]));

    const sizeSel = el('select');
    for (const s of sizes) sizeSel.append(el('option', { value: s.id, text: `${s.label} — ${s.mm} mm` }));
    sizeSel.value = pick.size;
    sizeSel.addEventListener('change', () => { pick.size = sizeSel.value; });
    const dpiSel = el('select');
    for (const d of [150, 300, 600, 1200]) dpiSel.append(el('option', { value: d, text: `${d} dpi`, selected: d === 300 }));
    dpiSel.addEventListener('change', () => { pick.dpi = Number(dpiSel.value); });
    const tr = el('input', { type: 'checkbox' });
    tr.addEventListener('change', () => { pick.transparent = tr.checked; });
    sizeSet.append(el('legend', { text: t('export.size') }), el('div', { class: 'row' }, [sizeSel, dpiSel]),
      el('label', { class: 'check' }, [tr, el('span', { text: t('export.transparent') })]));
    box.append(sizeSet);

    box.append(el('div', { class: 'row' }, [notesLabel, disclosureLabel, embedLabel]));

    box.append(el('div', { class: 'actions' }, [
      el('button', { class: 'ghost', text: t('export.print'), onclick: () => { close(); printVector(scene); } }),
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close() }),
      el('button', {
        class: 'primary', text: t('export.go'),
        onclick: async () => {
          close();
          const size = sizes.find((s) => s.id === pick.size);
          try {
            busy(t('export.go'));
            const body = {
              scene, format: pick.format, lang: getLang(), include_notes: pick.notes,
              disclosure: pick.disclosure, embed: pick.embed, name: scene.title || 'figure',
            };
            if (RASTER.includes(pick.format)) { body.dpi = pick.dpi; body.width_mm = size?.mm; body.transparent = pick.transparent; }
            const out = await api.download('/api/export', body);
            saveBlob(out.blob, out.filename);
            if (out.info && out.info.width) status(`${out.filename}  ${out.info.width} x ${out.info.height} px`);
            for (const n of out.notes) toast(n);
          } catch (err) { fail(err); } finally { busy(null); }
        },
      }),
    ]));
    refresh();
  });
}

/** Vector PDF without a server round trip: print a page that holds only the figure. */
export function printVector(scene) {
  const root = document.getElementById('print-root');
  root.innerHTML = S.renderSvg(scene, false);
  const mm = (px) => (px / 96) * 25.4;
  const sheet = el('style', { text: `@page { size: ${mm(scene.width).toFixed(1)}mm ${mm(scene.height).toFixed(1)}mm; margin: 0 }` });
  document.head.append(sheet);
  const cleanup = () => { sheet.remove(); root.replaceChildren(); window.removeEventListener('afterprint', cleanup); };
  window.addEventListener('afterprint', cleanup);
  setTimeout(() => window.print(), 60);
}

/* ------------------------------------------------------------------ tabs */
export function showTab(id) {
  document.body.dataset.tab = id;
  for (const b of document.querySelectorAll('#tabs button')) {
    const active = b.dataset.go === id;
    b.classList.toggle('on', active);
    if (active) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
  }
  for (const s of document.querySelectorAll('.tab')) s.classList.toggle('on', s.id === `tab-${id}`);
  window.dispatchEvent(new CustomEvent('fw:tab', { detail: id }));
}

function showPanel(tab, view) {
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

function setupPanels() {
  for (const button of document.querySelectorAll('[data-panel]')) {
    button.addEventListener('click', () => showPanel(button.closest('.tab'), button.dataset.panel));
  }
  for (const button of document.querySelectorAll('[data-pick]')) {
    button.addEventListener('click', () => document.getElementById(button.dataset.pick).click());
  }
  const events = { 'fw:scene-loaded': 'draw', 'fw:chart-loaded': 'plot', 'fw:image-loaded': 'image' };
  for (const [event, id] of Object.entries(events)) {
    window.addEventListener(event, () => {
      if (!matchMedia('(max-width: 980px)').matches) return;
      const tab = document.getElementById(`tab-${id}`);
      const active = document.activeElement;
      const focusMoves = tab.contains(active) && active.closest('.side');
      showPanel(tab, 'canvas');
      if (focusMoves) tab.querySelector('[data-panel="canvas"]').focus();
    });
  }
}

/* ------------------------------------------------------------------ boot */
async function boot() {
  const [meta, icons, config] = await Promise.all([api.get('/api/meta'), api.get('/api/icons'), api.get('/api/config')]);
  state.meta = meta;
  state.config = config;
  S.setIcons(icons.icons);
  state.icons = icons;
  setLang(meta.lang);
  document.getElementById('version').textContent = `v${meta.version}`;
  document.getElementById('offline-flag').classList.toggle('hidden', !meta.offline.text);

  state.editor = new Editor(document.getElementById('canvas'), document.getElementById('canvas-wrap'));
  setupDraw();
  setupIllustrations();
  setupPlot();
  setupImageLab();
  setupSettings();
  setupProjects();
  setupPanels();

  for (const b of document.querySelectorAll('#tabs button')) b.addEventListener('click', () => showTab(b.dataset.go));
  document.getElementById('lang-btn').addEventListener('click', () => {
    const next = setLang(getLang() === 'zh' ? 'en' : 'zh');
    api.send('/api/config', { lang: next }, 'PUT').catch(() => {});
    window.dispatchEvent(new CustomEvent('fw:lang'));
  });
  document.getElementById('busy-cancel').addEventListener('click', () => { if (busyCancel) busyCancel(); });
  window.addEventListener('beforeunload', (e) => {
    if (state.editor && state.editor.dirty) { e.preventDefault(); e.returnValue = ''; }
  });
  state.editor.blank();
}

/* ------------------------------------------------------------- draw tab */
function setupDraw() {
  const meta = state.meta;
  const ed = state.editor;
  const drawControls = [
    ['kind', ['auto', ...meta.kinds], 'kind', 'auto'],
    ['quality', meta.qualities, 'quality', 'balanced'],
    ['redraw-style', meta.image_styles, 'style', 'flat'],
    ['ill-style', meta.image_styles, 'style', 'flat'],
    ['cvd', ['', ...meta.cvd_kinds], 'cvd', ''],
    ['add-shape', ['', ...meta.node_types.filter((n) => !['path', 'image'].includes(n))], 'node', ''],
    ['theme', meta.themes, null, meta.default_theme],
  ];
  const localizeControls = (first = false) => {
    for (const [id, values, group, initial] of drawControls) {
      const select = document.getElementById(id);
      options(select, values, group, first ? initial : select.value);
    }
    document.getElementById('add-shape').firstChild.textContent = t('field.shape') + '…';
    const iconSel = document.getElementById('add-icon');
    const icon = iconSel.value;
    iconSel.replaceChildren(el('option', { value: '', text: t('field.icon') + '…' }));
    fillIconSelect(iconSel, icon);
    document.getElementById('refine-help').textContent = meta.refine_help[getLang()] || meta.refine_help.zh || '';
  };
  localizeControls(true);

  const themeSel = document.getElementById('theme');
  const kindSel = document.getElementById('kind');
  const promptBox = document.getElementById('prompt');
  const sourceNote = document.getElementById('source-note');
  const sourceClear = document.getElementById('source-clear');
  let source = '';
  let sourceRequest = 0;

  sourceClear?.addEventListener('click', () => {
    sourceRequest++;
    source = '';
    sourceNote.textContent = '';
    sourceNote.classList.add('hidden');
    sourceClear.classList.add('hidden');
    document.getElementById('source-file').focus();
  });

  document.getElementById('go').addEventListener('click', async () => {
    const text = promptBox.value.trim();
    if (!text && !source) { promptBox.focus(); return; }
    const revision = ed.revision;
    try {
      const out = await runJob(() => api.send('/api/generate', {
        prompt: text, kind: kindSel.value, theme: themeSel.value,
        quality: document.getElementById('quality').value, source,
      }), getLang() === 'zh' ? '正在画…' : 'Drawing...');
      applyDrawResult(out, revision);
    } catch (err) { fail(err); }
  });

  document.getElementById('example').addEventListener('click', () => {
    const kind = kindSel.value === 'auto' ? meta.kinds[Math.floor(Math.random() * meta.kinds.length)] : kindSel.value;
    const list = (meta.examples[kind] || {})[getLang()] || [];
    if (list.length) { promptBox.value = list[Math.floor(Math.random() * list.length)]; kindSel.value = kind; }
  });

  document.getElementById('source-file').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    e.target.value = '';
    const request = ++sourceRequest;
    try {
      const data = new FormData();
      data.append('file', file);
      busy(file.name);
      const out = await api.form('/api/source', data);
      if (request !== sourceRequest) return;
      source = out.text;
      sourceNote.classList.remove('hidden');
      sourceClear?.classList.remove('hidden');
      const note = `${out.name}: ${out.chars} ${getLang() === 'zh' ? '字' : 'characters'}${out.notes.length ? '  ·  ' + out.notes.map(say).join(' ') : ''}`;
      sourceNote.textContent = note;
      announce(note, 'polite');
    } catch (err) { if (request === sourceRequest) fail(err); } finally { busy(null); }
  });

  document.getElementById('sketch-file').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    e.target.value = '';
    const data = new FormData();
    data.append('file', file);
    data.append('prompt', promptBox.value.trim());
    data.append('theme', themeSel.value);
    const revision = ed.revision;
    try {
      const out = await runJob(() => api.form('/api/sketch', data), getLang() === 'zh' ? '看草图…' : 'Reading the sketch...');
      applyDrawResult(out, revision);
    } catch (err) { fail(err); }
  });

  document.getElementById('import-file').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (file) await importFigure(file);
  });

  document.getElementById('ill-go').addEventListener('click', async () => {
    const text = document.getElementById('ill-prompt').value.trim();
    if (!text) return;
    const data = new FormData();
    data.append('prompt', text);
    data.append('style', document.getElementById('ill-style').value);
    data.append('theme', themeSel.value);
    const revision = ed.revision;
    try {
      const out = await runJob(() => api.form('/api/illustrate', data), getLang() === 'zh' ? '作画…' : 'Painting...');
      applyDrawResult(out, revision);
    } catch (err) { fail(err); }
  });

  document.getElementById('refine').addEventListener('click', async () => {
    const box = document.getElementById('instruct');
    const instruction = box.value.trim();
    if (!instruction) return;
    const revision = ed.revision;
    try {
      const out = await runJob(() => api.send('/api/refine', {
        scene: ed.scene, instruction, selection: [...ed.selection],
      }), getLang() === 'zh' ? '修改中…' : 'Editing...');
      if (applyDrawResult(out, revision, { keepSelection: true })) {
        if (box.value.trim() === instruction) box.value = '';
        if (out.summary) status(out.summary);
      }
    } catch (err) { fail(err); }
  });

  document.getElementById('tidy').addEventListener('click', async () => {
    const revision = ed.revision;
    try {
      busy(t('draw.tidy'));
      const out = await api.send('/api/autofix', { scene: ed.scene, snap: true });
      applyDrawResult(out, revision, { keepSelection: true });
    } catch (err) { fail(err); } finally { busy(null); }
  });

  document.getElementById('polish').addEventListener('click', async () => {
    const revision = ed.revision;
    try {
      const out = await runJob(() => api.send('/api/polish', { scene: ed.scene }), t('draw.polish'));
      applyDrawResult(out, revision, { keepSelection: true });
    } catch (err) { fail(err); }
  });

  const styles = document.getElementById('figure-styles');
  styles.addEventListener('click', async () => {
    const id = await chooseStyle(themeSel.value);
    if (!id || id === themeSel.value) return;
    themeSel.value = id;
    themeSel.dispatchEvent(new Event('change'));
  });
  themeSel.addEventListener('change', async () => {
    const revision = ed.revision;
    styles.disabled = themeSel.disabled = true;
    try {
      const out = await api.send('/api/retheme', { scene: ed.scene, theme: themeSel.value });
      applyDrawResult(out, revision, { keepSelection: true });
    } catch (err) { fail(err); } finally {
      styles.disabled = themeSel.disabled = false;
      themeSel.value = ed.scene.style.theme || meta.default_theme;
    }
  });

  document.getElementById('export').addEventListener('click', () => exportDialog(ed.scene));
  document.getElementById('show-notes').addEventListener('change', (e) => ed.setShowNotes(e.target.checked));
  document.getElementById('cvd').addEventListener('change', (e) => ed.setCvd(e.target.value));
  document.getElementById('lock-style').addEventListener('change', async (e) => {
    const style = e.target.checked ? ed.scene.style : null;
    try {
      await api.send('/api/config', { house_style: style }, 'PUT');
      state.config.house_style = style;
      toast(e.target.checked
        ? (getLang() === 'zh' ? '以后生成的图都沿用这套样式' : 'New figures will follow this style')
        : (getLang() === 'zh' ? '已解除锁定' : 'Unlocked'));
    } catch (err) { e.target.checked = !e.target.checked; fail(err); }
  });

  // Templates gallery
  const gallery = document.getElementById('templates');
  const drawGallery = () => {
    const theme = themeById(themeSel.value);
    styleButton(styles, theme.id);
    const empty = document.getElementById('empty-workflow');
    empty.innerHTML = workflowSample(theme);
    empty.style.background = theme.bg;
    gallery.replaceChildren(...meta.templates.map((tpl, i) => el('button', {
      title: tpl.desc?.[getLang()] || tpl.label[getLang()], onclick: () => useTemplate(tpl),
    }, [
      el('span', { class: 'template-icon', style: `background:${theme.bg}`, html: iconMarkup(tpl.icon, theme, i % theme.strong.length) }),
      el('span', { text: tpl.label[getLang()] }),
    ])));
  };
  window.addEventListener('fw:theme', (e) => {
    themeSel.value = e.detail || meta.default_theme;
    drawGallery();
  });
  document.getElementById('open-workflow').addEventListener('click', () => {
    const workflow = meta.templates.find((tpl) => tpl.kind === 'flowchart');
    if (workflow) useTemplate(workflow);
  });
  window.addEventListener('fw:lang', () => {
    localizeControls();
    if (ed.scene) ed.render();
    drawGallery();
  });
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

function iconMarkup(iconName, theme, index) {
  const body = S.iconSvg(iconName, 0, 0, 26, theme.soft[index], theme.line, theme.strong[index], 2);
  return `<svg viewBox="0 0 26 26" width="26" height="26" aria-hidden="true">${body}</svg>`;
}

async function useTemplate(tpl) {
  const ed = state.editor;
  const theme = document.getElementById('theme').value;
  if (tpl.type === 'illustrate') {
    document.getElementById('ill-prompt').value = tpl.prompt?.[getLang()] || '';
    document.getElementById('ill-style').value = tpl.style || 'flat';
    document.getElementById('ill-go').click();
    return;
  }
  if (tpl.type === 'plot') {
    showTab('plot');
    window.dispatchEvent(new CustomEvent('fw:template-plot', { detail: tpl }));
    return;
  }
  if (tpl.form === 'prisma') {
    const content = await prismaDialog(tpl);
    if (!content) return;
    const revision = ed.revision;
    try {
      busy(tpl.label[getLang()]);
      const out = await api.send('/api/template', { kind: tpl.kind, content, theme });
      applyDrawResult(out, revision);
    } catch (err) { fail(err); } finally { busy(null); }
    return;
  }
  const revision = ed.revision;
  try {
    busy(tpl.label[getLang()]);
    const out = await api.send('/api/template', { kind: tpl.kind, content: tpl.content[getLang()] || tpl.content.en, theme });
    if (applyDrawResult(out, revision)) toast(getLang() === 'zh' ? '模板已放好，直接在画布上改文字' : 'Template ready: edit the text straight on the canvas');
  } catch (err) { fail(err); } finally { busy(null); }
}

/** PRISMA asks for counts, so it gets a small form instead of a canned example. */
function prismaDialog(tpl) {
  const fields = tpl.fields || [];
  const base = tpl.content[getLang()] || tpl.content.en || {};
  return dialog((box, close) => {
    box.append(el('h2', { text: tpl.label[getLang()] }));
    box.append(el('p', { class: 'note', text: getLang() === 'zh' ? '填你自己的数字，留空的行不会画出来。' : 'Put in your own counts; empty rows are left out.' }));
    const inputs = {};
    for (const f of fields) {
      const input = el('input', { type: 'number', min: '0', value: base[f.id] ?? '' });
      inputs[f.id] = input;
      box.append(el('div', { class: 'prop' }, [el('label', { text: f.label[getLang()] || f.id, style: 'width:200px' }), input]));
    }
    box.append(el('div', { class: 'actions' }, [
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close(undefined) }),
      el('button', {
        class: 'primary', text: t('ok'),
        onclick: () => {
          const content = {};
          for (const [k, input] of Object.entries(inputs)) if (input.value !== '') content[k] = Number(input.value);
          close(content);
        },
      }),
    ]));
  });
}

boot().catch((err) => {
  fail(err);
  document.getElementById('status').textContent = String(err);
});
