/* Ctrl+K: every action, template, style, shape and icon behind one search box. */

import { setAppearance, setBackdrop, setSingleKeyShortcuts, singleKeyShortcutsEnabled } from './appearance.js';
import { dialog, el, icon, showTab, toast } from './core/dom.js';
import { state } from './core/state.js';
import { getLang, name, otherWording, t } from './i18n.js';
import { iconLabel } from './icon-names.js';
import { cropToContents } from './panels.js';
import { narrow, reveal, showPanel, togglePanels } from './panes.js';
import { setPrintWidth, showAtPrintSize, toggleRulers } from './rulers.js';
import { keycaps, shortcutSheet } from './shell.js';

const LIMIT = 40;

/**
 * How well `query` matches an entry; 0 means not at all. Every word has to be
 * found. The start of the label beats the start of a word, which beats the middle.
 */
export function score(query, { label, words = '' }) {
  const title = label.toLowerCase();
  const rest = words.toLowerCase();
  let total = 0;
  for (const word of query.toLowerCase().split(/\s+/).filter(Boolean)) {
    const at = title.indexOf(word);
    if (at === 0) total += 100;
    else if (at > 0) total += /[\s(（:：]/.test(title[at - 1]) ? 70 : 45;
    else if (rest.includes(word)) total += 20;
    else return 0;
  }
  // Among equal matches the shorter label is the closer one.
  return total + 10 / (title.length + 1);
}

export function rank(query, entries, limit = LIMIT) {
  if (!query.trim()) return entries.filter((e) => e.first).slice(0, limit);
  return entries.map((entry, i) => ({ entry, i, s: score(query, entry) }))
    .filter((x) => x.s > 0)
    .sort((a, b) => b.s - a.s || a.i - b.i)
    .slice(0, limit)
    .map((x) => x.entry);
}

const pressNode = (button) => {
  if (!button || button.disabled) toast(t('cmd.unavailable'), true);
  else button.click();
};
const press = (id) => () => pressNode(document.getElementById(id));

/** Run a command on the drawing page with the canvas in view, and leave the keyboard there unless it moved on. */
const onDraw = (run) => () => {
  showTab('draw');
  if (narrow()) showPanel(document.getElementById('tab-draw'), 'canvas');
  run();
  const { activeElement } = document;
  if (!activeElement?.getClientRects().length || activeElement === document.body) state.editor.wrap.focus();
};
/** Something new is on the canvas and selected: the arrow keys and Delete should act on it. */
const adding = (run) => onDraw(() => { state.editor.wrap.focus(); run(); });
const pickFile = (id) => () => document.getElementById(id).click();

function entries(useTemplate) {
  const lang = getLang();
  const other = lang === 'zh' ? 'en' : 'zh';
  const { meta, icons, editor } = state;
  const list = [];
  const add = (group, glyph, label, run, extra = {}) => list.push({ group, glyph, label, run, ...extra, words: `${extra.words || ''} ${otherWording(label)}` });

  const act = t('cmd.actions');
  add(act, 'spark', t('cmd.describe'), onDraw(() => reveal(document.getElementById('prompt')).focus()), { first: true, words: 'prompt generate ai 生成' });
  add(act, 'new', t('draw.new'), onDraw(press('new-figure')), { first: true, words: 'new blank 空白' });
  add(act, 'open', t('cmd.openFigure'), onDraw(pickFile('import-file')), { first: true, words: 'open import svg json 导入' });
  add(act, 'charts', t('cmd.openTable'), () => { showTab('plot'); pickFile('table-file')(); }, { first: true, words: 'csv excel table 表格' });
  add(act, 'save', t('cmd.save'), onDraw(press('save-project')), { first: true, words: 'save 保存', keys: 'Ctrl S' });
  add(act, 'export', t('cmd.export'), onDraw(press('export')), { first: true, words: 'export pptx svg png pdf tiff 导出', keys: 'Ctrl E' });
  add(act, 'tidy', t('draw.tidy'), onDraw(press('tidy')), { first: true, words: 'tidy align 对齐' });
  add(act, 'crop', t('cmd.crop'), onDraw(() => cropToContents(editor)), { words: 'crop trim 裁' });
  add(act, 'fit', t('tool.fit'), onDraw(press('zoom-fit')), { words: 'fit zoom 缩放' });
  add(act, 'ruler', t('cmd.actual'), onDraw(showAtPrintSize), { first: true, words: 'actual print size 100% 实际 印刷' });
  add(act, 'ruler', t('cmd.rulers'), onDraw(toggleRulers), { words: 'ruler mm 标尺 毫米' });
  add(act, 'sidebar', t('cmd.panels'), togglePanels, { words: 'panels sidebar focus zen hide 面板 侧栏 专注', keys: 'Ctrl \\' });
  add(act, 'keyboard', t('keys.title'), () => shortcutSheet(), { first: true, words: 'keyboard shortcut help 快捷键 帮助', keys: 'Ctrl /' });

  for (const id of ['draw', 'plot', 'image', 'projects', 'settings']) {
    add(t('cmd.go'), { plot: 'charts' }[id] || id, t(`tab.${id}`), () => showTab(id), { first: true, words: id });
  }
  for (const tpl of meta.templates) {
    add(t('draw.templates'), 'templates', tpl.label[lang], onDraw(() => useTemplate(tpl)), { words: `${tpl.label[other]} ${tpl.id} ${tpl.desc?.[lang] || ''}` });
  }
  for (const size of meta.sizes[lang]) {
    add(t('print.width'), 'ruler', size.label, onDraw(() => setPrintWidth(size.id)), { words: `print width journal 印刷宽度 ${size.id}` });
  }
  for (const theme of meta.themes) {
    add(t('field.theme'), 'image', theme.label[lang], onDraw(() => {
      const select = document.getElementById('theme');
      select.value = theme.id;
      select.dispatchEvent(new Event('change'));
    }), { words: `${theme.label[other]} ${theme.id} theme style 风格` });
  }
  for (const type of meta.node_types.filter((n) => !['path', 'image'].includes(n))) {
    add(t('field.shape'), 'canvas', name('node', type), adding(() => editor.addNode(type)), { words: `${type} shape 形状` });
  }
  for (const [id, info] of Object.entries(icons.meta || {})) {
    add(t('field.icon'), 'spark', iconLabel(id), adding(() => editor.addNode('icon', undefined, id)), { words: `${id} ${info.zh || ''} icon 图标`, art: id });
  }
  for (const mode of ['system', 'light', 'dark']) {
    add(t('cmd.appearance'), { system: 'auto', light: 'sun', dark: 'moon' }[mode], t(`appearance.${mode}`), () => setAppearance(mode), { words: `${mode} theme appearance 外观 深色 浅色` });
  }
  for (const [scheme, ids] of Object.entries(globalThis.fwAppearance.BACKDROPS)) {
    for (const id of ids) {
      add(t('appearance.backdrop'), { light: 'sun', dark: 'moon' }[scheme], t(`backdrop.${id}`), () => setBackdrop(scheme, id), { words: `${id} ${scheme} backdrop theme 背景 主题 ${t(`appearance.${scheme}`)}` });
    }
  }
  add(t('cmd.appearance'), 'keyboard', t('appearance.singleKeyShortcuts'), () => {
    const next = setSingleKeyShortcuts(!singleKeyShortcutsEnabled());
    toast(t(next ? 'appearance.singleKeyShortcuts.on' : 'appearance.singleKeyShortcuts.off'));
  }, { words: 'single key shortcuts keyboard accessibility voice speech 单键 快捷键 语音 无障碍' });
  add(t('cmd.appearance'), 'text', lang === 'zh' ? 'English' : '中文', press('lang-btn'), { words: 'language 语言 中文 english' });
  return list;
}

export async function openPalette(useTemplate) {
  if (document.getElementById('dialog').open) return;
  const all = entries(useTemplate);
  const chosen = await dialog((box, close) => {
    box.classList.add('palette');
    const input = el('input', {
      type: 'text', id: 'palette-input', placeholder: t('cmd.placeholder'), 'aria-label': t('cmd.placeholder'),
      role: 'combobox', 'aria-expanded': 'true', 'aria-controls': 'palette-list', 'aria-autocomplete': 'list', autocomplete: 'off', spellcheck: 'false',
    });
    const list = el('div', { id: 'palette-list', role: 'listbox', 'aria-label': t('cmd.title') });
    const news = el('p', { role: 'status' });
    let shown = [];
    let at = 0;
    const mark = (next) => {
      at = Math.max(0, Math.min(shown.length - 1, next));
      const options = list.querySelectorAll('[role=option]');
      options.forEach((o, i) => o.setAttribute('aria-selected', String(i === at)));
      if (options[at]) {
        input.setAttribute('aria-activedescendant', options[at].id);
        options[at].scrollIntoView({ block: 'nearest' });
      } else input.removeAttribute('aria-activedescendant');
    };
    const draw = () => {
      shown = rank(input.value, all);
      list.replaceChildren();
      list.hidden = !shown.length;
      input.setAttribute('aria-expanded', String(shown.length > 0));
      // The number of results is only spoken; that there are none is shown too.
      news.className = shown.length ? 'sr-only' : 'note palette-none';
      news.textContent = shown.length ? t('cmd.count', { n: shown.length }) : t('cmd.none');
      // Browsing shows headings; search results are ordered by match instead.
      const browsing = !input.value.trim();
      let group = '';
      let host = list;
      shown.forEach((entry, i) => {
        if (browsing && entry.group !== group) {
          group = entry.group;
          host = el('div', { role: 'group', 'aria-label': group }, [el('p', { class: 'palette-group', 'aria-hidden': 'true', text: group })]);
          list.append(host);
        }
        host.append(el('div', {
          id: `palette-${i}`, role: 'option', class: 'palette-option',
          onclick: () => close(entry), onpointermove: () => { if (at !== i) mark(i); },
        }, [
          el('span', { class: 'palette-icon', html: icon(entry.glyph) }),
          el('span', { class: 'grow', text: entry.label }),
          browsing ? null : el('span', { class: 'muted', text: entry.group }),
          entry.keys ? keycaps(entry.keys) : null,
        ]));
      });
      mark(0);
    };
    input.addEventListener('input', draw);
    input.addEventListener('keydown', (e) => {
      if (e.isComposing) return;
      const step = { ArrowDown: 1, ArrowUp: -1, PageDown: 8, PageUp: -8 }[e.key];
      if (step) { e.preventDefault(); mark(at + step); }
      if (e.key === 'Enter' && shown[at]) { e.preventDefault(); close(shown[at]); }
    });
    box.append(el('h2', { class: 'sr-only', text: t('cmd.title') }), input, list, news);
    draw();
  });
  document.getElementById('dialog').classList.remove('palette');
  chosen?.run();
}

const typing = (node) => Boolean(node?.closest?.('input, textarea, select, [contenteditable=true]'));

/**
 * A field hands over its value when the keyboard leaves it, so leave the one
 * being typed in and come back. The change draws the properties afresh a moment
 * later. Returns whether a field was open.
 */
export async function commitField() {
  const field = document.activeElement;
  if (!typing(field)) return false;
  field.blur();
  field.focus();
  await new Promise((r) => { setTimeout(r); });
  if (document.activeElement === document.body && document.body.dataset.tab === 'draw') state.editor.wrap.focus();
  return true;
}

/** What the save and export keys press on each page that has something to save or export. */
const KEY_BUTTONS = {
  draw: { s: '#save-project', e: '#export' },
  plot: { s: '#plot-project-save', e: '#plot-toolbar [data-chart-action].primary' },
};

async function saveOrExport(key) {
  const tab = document.body.dataset.tab;
  if (!KEY_BUTTONS[tab]) { toast(t('cmd.unavailable')); return; }
  const committed = await commitField();
  const button = () => document.querySelector(KEY_BUTTONS[tab][key]);
  // A chart whose setting has just changed is being drawn again; its buttons wait for that.
  const drawing = () => document.getElementById('chart').hasAttribute('data-drawing');
  for (let i = 0; tab === 'plot' && committed && drawing() && i < 60; i++) await new Promise((r) => { setTimeout(r, 50); });
  pressNode(button());
}

export function setupPalette(useTemplate) {
  const open = () => openPalette(useTemplate);
  document.getElementById('open-palette').addEventListener('click', open);
  window.addEventListener('keydown', (e) => {
    if (e.isComposing) return;
    const inDialog = document.getElementById('dialog').open;
    const mod = e.ctrlKey || e.metaKey;
    const key = e.key.toLowerCase();
    if (mod && !e.shiftKey && !e.altKey && ['k', 's', 'e'].includes(key)) {
      // The browser's own Save would download the page; ours saves the figure.
      e.preventDefault();
      if (inDialog) return;
      if (key === 'k') open();
      else saveOrExport(key);
      return;
    }
    if (inDialog) return;
    if (mod && e.key === '\\') { e.preventDefault(); togglePanels(); return; }
    if (mod && !e.altKey && (e.key === '/' || e.key === '?')) { e.preventDefault(); shortcutSheet(); return; }
    if (mod || typing(e.target)) return;
    if (e.key === '?') {
      if (!singleKeyShortcutsEnabled()) return;
      e.preventDefault();
      shortcutSheet();
      return;
    }
    if (e.key === 'R' && document.body.dataset.tab === 'draw') {
      const wrap = document.getElementById('canvas-wrap');
      const active = document.activeElement;
      if (!singleKeyShortcutsEnabled() || !wrap || !active || (active !== wrap && !wrap.contains(active))) return;
      e.preventDefault();
      toggleRulers();
    }
  });
}
