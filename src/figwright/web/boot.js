/* Figwright web app bootstrap, draw tab wiring, panels, and export dialogs.
 * No top-level execution on import so modules can be imported in Node.js.
 */

import { api, runJob } from './core/api.js';
import { announce, busy, cancelBusy, dialog, el, fail, fillIconSelect, markTall, options, saveBlob, showTab, status, toast } from './core/dom.js';
import { EVENTS, emit, on } from './core/events.js';
import { state } from './core/state.js';
import { getLang, setLang, t } from './i18n.js';
import { say } from './notes.js';
import * as S from './scene.js';
import { chooseStyle, styleButton, themeById, workflowSample } from './styles.js';
import { Editor } from './editor.js';
import { setupPlot } from './plot.js';
import { setupImageLab } from './imagelab.js';
import { setupIllustrations } from './illustrations.js';
import { setupSettings } from './settings.js';
import { importFigure, setupProjects } from './projects.js';
import { setupDraft } from './draft.js';
import { setupDrops } from './drops.js';
import { setupPalette } from './palette.js';
import { narrow, reveal, showPanel } from './panes.js';
import { printHeight } from './print-size.js';
import { prismaDialog } from './prisma-form.js';
import { letteringNote, printWidth, setupRulers } from './rulers.js';
import { setupShell } from './shell.js';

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

/* ---------------------------------------------------------------- export */
const RASTER = ['png', 'jpeg', 'tiff', 'webp', 'pdf'];
const EDITABLE = ['pptx', 'svg'];   // these take the printed width too, but have no dots to count

export async function exportDialog(scene) {
  const sizes = state.meta.sizes[getLang()];
  const pick = { format: 'pptx', size: printWidth().id, dpi: 300, transparent: false, notes: false, embed: true, disclosure: true };
  const formats = [
    ['pptx', 'PowerPoint', getLang() === 'zh' ? '形状和文字都能继续改' : 'editable shapes and text'],
    ['svg', 'SVG', getLang() === 'zh' ? 'Illustrator、Inkscape 可以打开，在这里也能继续编辑' : 'opens in Illustrator or Inkscape, and reopens here'],
    ['png', 'PNG', getLang() === 'zh' ? '投稿最常要的位图' : 'the usual bitmap for submission'],
    ['tiff', 'TIFF', getLang() === 'zh' ? '许多期刊要求的格式' : 'asked for by many journals'],
    ['jpeg', 'JPEG', getLang() === 'zh' ? '有损，给幻灯片用' : 'lossy, fine for slides'],
    ['webp', 'WebP', getLang() === 'zh' ? '网页位图，支持透明' : 'web bitmap with optional transparency'],
    ['pdf', 'PDF', getLang() === 'zh' ? '位图 PDF；要矢量用下面的打印' : 'bitmap PDF; use Print below for vector'],
    ['html', getLang() === 'zh' ? '分享页' : 'Share page', getLang() === 'zh' ? '单个 HTML 文件，用浏览器就能打开' : 'one HTML file anyone can open'],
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
      sizeSet.classList.toggle('hidden', ![...RASTER, ...EDITABLE].includes(pick.format));
      dpiSel.classList.toggle('hidden', !RASTER.includes(pick.format));
      transparentLabel.classList.toggle('hidden', !RASTER.includes(pick.format));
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

    const sizeSel = el('select', { 'aria-label': t('export.size') });
    for (const s of sizes) sizeSel.append(el('option', { value: s.id, text: s.label }));
    sizeSel.value = pick.size;
    // What the chosen width does to the lettering, before the file is made.
    const lettering = el('p', { class: 'export-size-note', role: 'status' });
    const chosenMm = () => sizes.find((s) => s.id === pick.size).mm;
    const measure = () => {
      const { small, text, hint } = letteringNote(scene, chosenMm());
      lettering.classList.toggle('low', small.length > 0);
      lettering.textContent = small.length ? hint : text;
    };
    sizeSel.addEventListener('change', () => { pick.size = sizeSel.value; measure(); });
    measure();
    const dpiSel = el('select', { 'aria-label': t('export.dpi') });
    for (const d of [150, 300, 600, 1200]) dpiSel.append(el('option', { value: d, text: `${d} dpi`, selected: d === 300 }));
    dpiSel.addEventListener('change', () => { pick.dpi = Number(dpiSel.value); });
    const tr = el('input', { type: 'checkbox' });
    tr.addEventListener('change', () => { pick.transparent = tr.checked; });
    const transparentLabel = el('label', { class: 'check' }, [tr, el('span', { text: t('export.transparent') })]);
    sizeSet.append(el('legend', { text: t('export.size') }), el('div', { class: 'row' }, [sizeSel, dpiSel]), lettering, transparentLabel);
    box.append(sizeSet);

    box.append(el('div', { class: 'row' }, [notesLabel, disclosureLabel, embedLabel]));

    box.append(el('div', { class: 'actions' }, [
      el('button', { class: 'ghost', text: t('export.print'), onclick: () => { close(); printVector(scene, chosenMm()); } }),
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close() }),
      el('button', {
        class: 'primary', text: t('export.go'),
        onclick: async () => {
          close();
          try {
            busy(t('export.go'));
            const body = {
              scene, format: pick.format, lang: getLang(), include_notes: pick.notes,
              disclosure: pick.disclosure, embed: pick.embed, name: scene.title || 'figure',
            };
            if (RASTER.includes(pick.format)) { body.dpi = pick.dpi; body.width_mm = chosenMm(); body.transparent = pick.transparent; }
            if (EDITABLE.includes(pick.format)) body.print_width_mm = chosenMm();
            const out = await api.download('/api/export', body);
            saveBlob(out.blob, out.filename);
            if (out.info && out.info.width) status(`${out.filename}  ${out.info.width} × ${out.info.height} px`);
            for (const n of out.notes) toast(n);
          } catch (err) { fail(err); } finally { busy(null); }
        },
      }),
    ]));
    refresh();
  });
}

/** Vector PDF without a server round trip: print a page that holds only the figure. */
export function printVector(scene, widthMm) {
  const root = document.getElementById('print-root');
  root.innerHTML = S.renderSvg(scene, false);
  const sheet = el('style', { text: `@page { size: ${widthMm.toFixed(1)}mm ${printHeight(scene, widthMm).toFixed(1)}mm; margin: 0 }` });
  document.head.append(sheet);
  const cleanup = () => { sheet.remove(); root.replaceChildren(); window.removeEventListener('afterprint', cleanup); };
  window.addEventListener('afterprint', cleanup);
  setTimeout(() => window.print(), 60);
}

/* ---------------------------------------------------------------- panels */
export function setupPanels() {
  for (const button of document.querySelectorAll('[data-panel]')) {
    button.addEventListener('click', () => showPanel(button.closest('.tab'), button.dataset.panel));
  }
  for (const button of document.querySelectorAll('[data-pick]')) {
    button.addEventListener('click', () => document.getElementById(button.dataset.pick).click());
  }
  const events = { [EVENTS.SCENE_LOADED]: 'draw', [EVENTS.CHART_LOADED]: 'plot', [EVENTS.IMAGE_LOADED]: 'image' };
  for (const [event, id] of Object.entries(events)) {
    on(event, () => {
      if (!narrow()) return;
      const tab = document.getElementById(`tab-${id}`);
      const active = document.activeElement;
      const focusMoves = tab.contains(active) && active.closest('.side');
      showPanel(tab, 'canvas');
      if (focusMoves) tab.querySelector('[data-panel="canvas"]').focus();
    });
  }
}

/** The example request for a kind of figure; for "auto", that of any kind. */
export function exampleFor(meta, chosen, lang, random = Math.random) {
  const kinds = meta.kinds.filter((kind) => meta.examples[kind]?.[lang]);
  const kind = chosen === 'auto' ? kinds[Math.floor(random() * kinds.length)] : chosen;
  return { kind, text: meta.examples[kind]?.[lang] || '' };
}

/* ------------------------------------------------------------------ boot */
/** Until somebody presses the language button, the browser says which language to open in. */
export function firstLang({ lang, lang_chosen: chosen }, browser) {
  if (chosen !== false) return lang;
  return /^zh\b/i.test(browser || '') ? 'zh' : 'en';
}

export async function boot() {
  const [meta, icons, config] = await Promise.all([api.get('/api/meta'), api.get('/api/icons'), api.get('/api/config')]);
  state.meta = meta;
  state.config = config;
  S.setIcons(icons.icons);
  state.icons = icons;
  setLang(firstLang(meta, navigator.language));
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
  setupShell();

  for (const b of document.querySelectorAll('#tabs button')) b.addEventListener('click', () => showTab(b.dataset.go));
  document.getElementById('lang-btn').addEventListener('click', () => {
    const next = setLang(getLang() === 'zh' ? 'en' : 'zh');
    api.send('/api/config', { lang: next }, 'PUT').catch(() => {});
    emit(EVENTS.LANG);
  });
  document.getElementById('busy-cancel').addEventListener('click', () => { cancelBusy(); });
  window.addEventListener('beforeunload', (e) => {
    if (state.editor && state.editor.dirty) { e.preventDefault(); e.returnValue = ''; }
  });
  state.editor.blank();
  setupRulers();
  setupDrops();
  setupPalette(useTemplate);
  await setupDraft();
}

/* ------------------------------------------------------------- draw tab */
export function setupDraw() {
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
    if (!text && !source) { reveal(promptBox).focus(); return; }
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
    const { kind, text } = exampleFor(meta, kindSel.value, getLang());
    if (text) { promptBox.value = text; kindSel.value = kind; }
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
      const out = await runJob(() => api.form('/api/sketch', data), getLang() === 'zh' ? '正在识别草图…' : 'Reading the sketch...');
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
      const out = await runJob(() => api.form('/api/illustrate', data), getLang() === 'zh' ? '正在生成插画…' : 'Generating the illustration...');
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
    const focused = document.activeElement; // a control that is switched off loses the keyboard
    styles.disabled = themeSel.disabled = true;
    try {
      const out = await api.send('/api/retheme', { scene: ed.scene, theme: themeSel.value });
      applyDrawResult(out, revision, { keepSelection: true });
    } catch (err) { fail(err); } finally {
      styles.disabled = themeSel.disabled = false;
      if (document.activeElement === document.body) focused.focus();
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
    gallery.replaceChildren(...meta.templates.map((tpl) => templateButton(tpl, theme)));
    document.getElementById('chart-samples').replaceChildren(
      ...meta.templates.filter((tpl) => tpl.type === 'plot').map((tpl) => templateButton(tpl, theme)));
  };
  on(EVENTS.THEME, (e) => {
    themeSel.value = e.detail || meta.default_theme;
    drawGallery();
  });
  document.getElementById('open-workflow').addEventListener('click', () => {
    const workflow = meta.templates.find((tpl) => tpl.kind === 'flowchart');
    if (workflow) useTemplate(workflow);
  });
  on(EVENTS.LANG, () => {
    localizeControls();
    if (ed.scene) ed.render();
    drawGallery();
  });
}

/** A template shown as the figure it makes, in the current style and language. */
function templateButton(tpl, theme) {
  const thumb = el('span', { class: 'thumb', style: `background:${theme.bg}` });
  if (tpl.type === 'illustrate') thumb.innerHTML = iconMarkup(tpl.icon, theme);
  else {
    const query = new URLSearchParams({ theme: theme.id, lang: getLang(), v: state.meta.version });
    const done = (e) => { thumb.classList.remove('waiting'); markTall(e); };
    thumb.classList.add('waiting');
    thumb.append(el('img', { src: `/api/templates/${tpl.id}/preview.svg?${query}`, alt: '', loading: 'lazy', decoding: 'async', onload: done, onerror: done }));
  }
  return el('button', { type: 'button', class: 'template', title: tpl.desc?.[getLang()] || null, onclick: () => useTemplate(tpl) },
    [thumb, el('span', { text: tpl.label[getLang()] })]);
}

function iconMarkup(iconName, theme) {
  const body = S.iconSvg(iconName, 0, 0, 26, theme.soft[0], theme.line, theme.strong[0], 2);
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
    emit(EVENTS.TEMPLATE_PLOT, tpl);
    return;
  }
  if (tpl.form === 'prisma') {
    const content = await prismaDialog(tpl);
    if (!content) return;
    const revision = ed.revision;
    try {
      busy(tpl.label[getLang()]);
      const out = await api.send('/api/template', { kind: tpl.kind, content: { ...content, lang: getLang() }, theme });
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
