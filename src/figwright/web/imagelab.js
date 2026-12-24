/* The image lab: clean up a photo or scan, trace it to vector, or redraw a region. */

import { api, runJob } from './core/api.js';
import { busy, el, fail, labeledField, options, saveBlob, showTab, toast } from './core/dom.js';
import { EVENTS, emit } from './core/events.js';
import { state } from './core/state.js';
import { sayAll } from './notes.js';
import { getLang, t } from './i18n.js';
import { narrow, reveal } from './panes.js';

const lab = {
  file: null,      // the current source for repeatable enhancement
  original: null,  // uploaded file and browser preview
  full: null,      // bytes to download or trace
  current: null,   // browser-readable preview
  box: null,       // selected region in image pixels
  natural: [0, 0],
  revision: 0,
};

const zh = () => getLang() === 'zh';

const CONTROLS = [
  { id: 'whiten', kind: 'check', zh: '压平光照、把纸压白', en: 'Flatten lighting, whiten the paper' },
  { id: 'denoise', kind: 'range', zh: '去噪', en: 'Denoise' },
  { id: 'contrast', kind: 'range', zh: '局部对比度', en: 'Local contrast' },
  { id: 'sharpen', kind: 'range', zh: '锐化', en: 'Sharpen' },
  { id: 'remove_bg', kind: 'check', zh: '去掉背景（透明）', en: 'Remove the background' },
  { id: 'bg_tolerance', kind: 'range', zh: '去背景容差', en: 'Background tolerance', when: 'remove_bg' },
  { id: 'trim', kind: 'check', zh: '裁掉空白边', en: 'Trim empty margins' },
  { id: 'grayscale', kind: 'check', zh: '转灰度', en: 'Convert to greyscale' },
  { id: 'upscale', kind: 'range', zh: '放大倍数', en: 'Upscale', min: 1, max: 4, step: 0.5, value: 1, unit: '×' },
  { id: 'width_mm', kind: 'number', zh: '印刷宽度（mm）', en: 'Print width (mm)' },
  { id: 'dpi', kind: 'number', zh: '分辨率（dpi）', en: 'Resolution (dpi)' },
];

/** The number beside each slider, as the clean-up report writes it. */
function showValues() {
  for (const c of CONTROLS) {
    if (c.kind !== 'range') continue;
    document.getElementById(`lab-${c.id}-v`).textContent = Number(document.getElementById(`lab-${c.id}`).value) + (c.unit || '');
  }
}

function readOptions() {
  const out = {};
  for (const c of CONTROLS) {
    const input = document.getElementById(`lab-${c.id}`);
    if (!input) continue;
    if (c.kind === 'check') { if (input.checked) out[c.id] = true; }
    else {
      const v = Number(input.value);
      if (v && !(c.id === 'upscale' && v === 1)) out[c.id] = v;
    }
  }
  const fmt = document.getElementById('lab-format');
  if (fmt) out.format = fmt.value;
  const cvd = document.getElementById('lab-cvd');
  if (cvd && cvd.value) out.cvd = cvd.value;
  return out;
}

function previewAlt() {
  const fileName = lab.file?.name || '';
  return fileName
    ? (zh() ? `图片工坊预览：${fileName}` : `Image lab preview: ${fileName}`)
    : (zh() ? '图片工坊预览' : 'Image lab preview');
}

const MIN_REGION = 8;

function regionControls() {
  return {
    x: document.getElementById('redraw-x'),
    y: document.getElementById('redraw-y'),
    w: document.getElementById('redraw-w'),
    h: document.getElementById('redraw-h'),
    full: document.getElementById('redraw-full'),
    center: document.getElementById('redraw-center'),
    clear: document.getElementById('redraw-clear'),
  };
}

function syncRegionInputs() {
  const c = regionControls();
  if (!c.x) return;
  const [natW, natH] = lab.natural;
  const hasImage = natW > 0 && natH > 0;
  for (const el of [c.x, c.y, c.w, c.h, c.full, c.center, c.clear]) {
    if (el) el.disabled = !hasImage;
  }
  if (hasImage) {
    c.x.max = String(Math.max(0, natW - MIN_REGION));
    c.y.max = String(Math.max(0, natH - MIN_REGION));
    c.w.max = String(natW);
    c.h.max = String(natH);
  }
  if (hasImage && lab.box) {
    const [x0, y0, x1, y1] = lab.box;
    c.x.value = String(x0);
    c.y.value = String(y0);
    c.w.value = String(x1 - x0);
    c.h.value = String(y1 - y0);
  } else {
    c.x.value = '';
    c.y.value = '';
    c.w.value = '';
    c.h.value = '';
  }
}

function clampBox(box) {
  const [natW, natH] = lab.natural;
  if (!box || natW < MIN_REGION || natH < MIN_REGION) return null;
  let [x0, y0, x1, y1] = box.map((v) => Math.round(Number(v)));
  if (![x0, y0, x1, y1].every(Number.isFinite)) return null;
  x0 = Math.max(0, Math.min(natW - MIN_REGION, x0));
  y0 = Math.max(0, Math.min(natH - MIN_REGION, y0));
  x1 = Math.max(x0 + MIN_REGION, Math.min(natW, x1));
  y1 = Math.max(y0 + MIN_REGION, Math.min(natH, y1));
  if (x1 - x0 < MIN_REGION || y1 - y0 < MIN_REGION) return null;
  return [x0, y0, x1, y1];
}

function setBox(box, { sync = true } = {}) {
  lab.box = clampBox(box);
  drawBox();
  if (sync) syncRegionInputs();
}

function applyRegionInputs(commit = false) {
  const c = regionControls();
  const [natW, natH] = lab.natural;
  if (!c.x || natW < MIN_REGION || natH < MIN_REGION) return;
  const raw = [c.x.value, c.y.value, c.w.value, c.h.value];
  if (raw.every((v) => v === '')) {
    setBox(null, { sync: commit });
    return;
  }
  const rx = c.x.value === '' ? 0 : Number(c.x.value);
  const ry = c.y.value === '' ? 0 : Number(c.y.value);
  const rw = Number(c.w.value);
  const rh = Number(c.h.value);
  if (!Number.isFinite(rx) || !Number.isFinite(ry) || !Number.isFinite(rw) || !Number.isFinite(rh)) {
    if (commit) syncRegionInputs();
    return;
  }
  if (!commit && (c.w.value === '' || c.h.value === '' || rw < MIN_REGION || rh < MIN_REGION)) return;
  const x0 = Math.max(0, Math.min(natW - MIN_REGION, Math.round(rx)));
  const y0 = Math.max(0, Math.min(natH - MIN_REGION, Math.round(ry)));
  const w = Math.max(MIN_REGION, Math.min(natW - x0, Math.round(rw)));
  const h = Math.max(MIN_REGION, Math.min(natH - y0, Math.round(rh)));
  setBox([x0, y0, x0 + w, y0 + h], { sync: commit });
}

function show(dataUrl) {
  lab.box = null;
  lab.natural = [0, 0];
  lab.current = dataUrl;
  syncRegionInputs();
  const view = document.getElementById('lab-view');
  view.replaceChildren();
  const hasImage = Boolean(dataUrl);
  const toCanvasBtn = document.getElementById('lab-to-canvas');
  const dlBtn = document.getElementById('lab-download');
  if (toCanvasBtn) toCanvasBtn.disabled = !hasImage;
  if (dlBtn) dlBtn.disabled = !hasImage;
  if (!dataUrl) return;
  const img = el('img', { src: dataUrl, alt: previewAlt() });
  img.addEventListener('load', () => {
    if (lab.current === dataUrl) {
      lab.natural = [img.naturalWidth, img.naturalHeight];
      syncRegionInputs();
    }
  });
  img.addEventListener('error', () => {
    if (lab.current === dataUrl) toast(zh() ? '无法预览此图片' : 'This image could not be previewed', true);
  });
  view.append(img);
}

function drawBox() {
  const view = document.getElementById('lab-view');
  const img = view.querySelector('img');
  const old = view.querySelector('.marquee');
  if (old) old.remove();
  if (!lab.box || !img || !lab.natural[0]) return;
  const rect = img.getBoundingClientRect();
  const parent = view.getBoundingClientRect();
  const kx = rect.width / lab.natural[0];
  const ky = rect.height / lab.natural[1];
  const [x0, y0, x1, y1] = lab.box;
  view.append(el('div', {
    class: 'marquee',
    style: `left:${rect.left - parent.left + x0 * kx}px; top:${rect.top - parent.top + y0 * ky}px; width:${(x1 - x0) * kx}px; height:${(y1 - y0) * ky}px`,
  }));
}

async function apply() {
  if (!lab.file) { toast(zh() ? '先打开一张图片' : 'Open a picture first', true); return; }
  const revision = ++lab.revision;
  const data = new FormData();
  data.append('file', lab.file);
  data.append('options', JSON.stringify(readOptions()));
  try {
    busy(zh() ? '处理中' : 'Working');
    const out = await api.form('/api/image/enhance', data);
    if (revision !== lab.revision) return;
    show(out.preview || out.image);
    lab.full = out.image;
    document.getElementById('lab-info').textContent =
      `${out.info.width} × ${out.info.height} px` + (out.info.mm ? `  ·  ${out.info.mm[0]} × ${out.info.mm[1]} mm @ ${out.info.dpi} dpi` : '');
    document.getElementById('lab-status').textContent = sayAll(out.info.steps).join('  ·  ');
    for (const n of out.info.notes || []) toast(n);
  } catch (err) { if (revision === lab.revision) fail(err); } finally { busy(null); }
}

async function trace() {
  if (!lab.full) { toast(zh() ? '先打开一张图片' : 'Open a picture first', true); return; }
  const editorRevision = state.editor.revision;
  const revision = lab.revision;
  try {
    busy(zh() ? '描图中' : 'Tracing');
    const data = new FormData();
    data.append('file', dataUrlToFile(lab.full, lab.file.name));
    data.append('colors', document.getElementById('vec-colors').value);
    data.append('detail', document.getElementById('vec-detail').value);
    data.append('split', document.getElementById('vec-split').checked ? 'true' : 'false');
    data.append('theme', document.getElementById('theme').value);
    const out = await api.form('/api/image/vectorize', data);
    if (revision !== lab.revision || !state.editor.isCurrent(editorRevision)) {
      toast(zh() ? '运行期间工作区已改变，结果未应用' : 'The workspace changed while tracing. The result was skipped.', true);
      return;
    }
    state.editor.load(out.scene, { notes: out.info.notes });
    showTab('draw');
    toast(zh()
      ? `描成了 ${out.info.layers} 层、${out.info.points} 个点，现在每块颜色都能单独改`
      : `${out.info.layers} layers and ${out.info.points} points: every patch is now its own editable shape`);
  } catch (err) { fail(err); } finally { busy(null); }
}

async function redraw() {
  if (!lab.current) { toast(zh() ? '先打开一张图片' : 'Open a picture first', true); return; }
  if (!lab.box) { toast(t('image.region.need'), true); return; }
  const prompt = document.getElementById('redraw-prompt').value.trim();
  if (!prompt) return;
  const revision = lab.revision;
  try {
    const out = await runJob(() => api.send('/api/redraw', {
      image: lab.full || lab.current, box: lab.box, prompt, style: document.getElementById('redraw-style').value,
    }), zh() ? '重绘中…' : 'Redrawing...');
    if (!out || revision !== lab.revision) return;
    const file = dataUrlToFile(out.image, 'redrawn.png');
    lab.revision++;
    lab.file = file;
    lab.full = out.image;
    show(out.image);
    document.getElementById('lab-info').textContent = file.name;
    document.getElementById('lab-status').textContent = '';
    for (const n of out.info.notes || []) toast(n);
  } catch (err) { fail(err); }
}

function dataUrlToFile(dataUrl, name) {
  const prefix = /^data:([^;,]*);base64,/i.exec(dataUrl);
  if (!prefix) throw new Error(zh() ? '图片数据无效' : 'Invalid image data');
  const payload = dataUrl.slice(prefix[0].length);
  const bytes = Uint8Array.fromBase64 ? Uint8Array.fromBase64(payload) : Uint8Array.from(atob(payload), (char) => char.charCodeAt(0));
  return new File([bytes], name, { type: prefix[1] });
}

function setOriginal({ file, full, preview }) {
  lab.file = file;
  lab.full = full;
  show(preview);
  document.getElementById('lab-info').textContent = file.name;
  document.getElementById('lab-status').textContent = '';
}

function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener('load', () => resolve(reader.result), { once: true });
    reader.addEventListener('error', () => reject(reader.error), { once: true });
    reader.readAsDataURL(file);
  });
}

export function setupImageLab() {
  const box = document.getElementById('lab-controls');
  const localizedLabels = [];
  for (const c of CONTROLS) {
    const id = `lab-${c.id}`;
    let input;
    if (c.kind === 'check') input = el('input', { type: 'checkbox', id });
    else if (c.kind === 'range') input = el('input', { type: 'range', id, min: c.min ?? 0, max: c.max ?? 1, step: c.step ?? 0.05, value: c.value ?? 0 });
    else input = el('input', { type: 'number', id, min: 0, placeholder: '—' });
    if (c.kind === 'check') {
      const text = el('span', { text: zh() ? c.zh : c.en });
      localizedLabels.push([text, c.zh, c.en]);
      box.append(el('label', { class: 'check', style: 'display:flex;margin:4px 0' }, [input, text]));
    } else {
      const extra = c.kind === 'range' ? el('output', { id: `${id}-v`, for: id }) : [];
      if (c.kind === 'range') input.addEventListener('input', showValues);
      const row = labeledField(zh() ? c.zh : c.en, input, { extra });
      localizedLabels.push([row.querySelector('label'), c.zh, c.en]);
      box.append(row);
    }
  }
  const fmt = el('select', { id: 'lab-format' });
  options(fmt, ['png', 'jpeg', 'tiff', 'webp'], null, 'png');
  const fmtRow = labeledField(zh() ? '保存为' : 'Save as', fmt);
  localizedLabels.push([fmtRow.querySelector('label'), '保存为', 'Save as']);
  box.append(fmtRow);
  const cvd = el('select', { id: 'lab-cvd' });
  options(cvd, ['', ...state.meta.cvd_kinds], 'cvd', '');
  const cvdRow = labeledField(zh() ? '色觉模拟' : 'Colour vision', cvd);
  localizedLabels.push([cvdRow.querySelector('label'), '色觉模拟', 'Colour vision']);
  box.append(cvdRow);
  showValues();
  const vecDetail = document.getElementById('vec-detail');
  options(vecDetail, state.meta.vector_details, 'detail', 'medium');
  window.addEventListener('fw:lang', () => {
    for (const [node, zhText, enText] of localizedLabels) node.textContent = zh() ? zhText : enText;
    options(cvd, ['', ...state.meta.cvd_kinds], 'cvd', cvd.value);
    options(vecDetail, state.meta.vector_details, 'detail', vecDetail.value);
  });

  const colors = document.getElementById('vec-colors');
  colors.addEventListener('input', () => { document.getElementById('vec-colors-v').textContent = colors.value; });

  document.getElementById('lab-file').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    const revision = ++lab.revision;
    try {
      const full = await readFile(file);
      let preview = full;
      if (file.type === 'image/tiff' || /\.tiff?$/i.test(file.name)) {
        const data = new FormData();
        data.append('file', file);
        preview = (await api.form('/api/image/enhance', data)).image;
      }
      if (revision !== lab.revision) return;
      lab.original = { file, full, preview };
      setOriginal(lab.original);
      emit(EVENTS.IMAGE_LOADED);
    } catch (err) { if (revision === lab.revision) fail(err); }
  });

  document.getElementById('lab-apply').addEventListener('click', apply);
  document.getElementById('lab-reset').addEventListener('click', () => {
    lab.revision++;
    if (lab.original) setOriginal(lab.original);
    for (const c of CONTROLS) {
      const input = document.getElementById(`lab-${c.id}`);
      if (!input) continue;
      if (c.kind === 'check') input.checked = false;
      else input.value = c.value ?? (c.kind === 'range' ? 0 : '');
      input.dispatchEvent(new Event('input', { bubbles: true }));   // moves the coloured part of a slider, and its number
    }
    fmt.value = 'png';
    cvd.value = '';
  });
  document.getElementById('vec-go').addEventListener('click', trace);
  document.getElementById('redraw-go').addEventListener('click', redraw);

  document.getElementById('lab-download').addEventListener('click', () => {
    if (!lab.full) return;
    const filename = lab.file.name;
    try {
      const blob = dataUrlToFile(lab.full, filename);
      const ext = { 'image/jpeg': 'jpg', 'image/tiff': 'tif', 'image/webp': 'webp', 'image/png': 'png' }[blob.type];
      saveBlob(blob, ext ? `${filename.replace(/\.[^.]+$/, '')}.${ext}` : filename);
    } catch (err) { fail(err); }
  });

  document.getElementById('lab-to-canvas').addEventListener('click', () => {
    if (!lab.natural[0]) return;
    state.editor.placeImage(lab.current, ...lab.natural, '');
    showTab('draw');
  });

  // Structured region controls and presets for local redraw.
  const rc = regionControls();
  for (const input of [rc.x, rc.y, rc.w, rc.h]) {
    if (!input) continue;
    input.addEventListener('input', () => applyRegionInputs(false));
    input.addEventListener('change', () => applyRegionInputs(true));
  }
  rc.full?.addEventListener('click', () => {
    if (!lab.natural[0]) return;
    setBox([0, 0, lab.natural[0], lab.natural[1]]);
  });
  rc.center?.addEventListener('click', () => {
    const [w, h] = lab.natural;
    if (!w || !h) return;
    const bw = Math.max(MIN_REGION, Math.round(w * 0.5));
    const bh = Math.max(MIN_REGION, Math.round(h * 0.5));
    const x0 = Math.round((w - bw) / 2);
    const y0 = Math.round((h - bh) / 2);
    setBox([x0, y0, x0 + bw, y0 + bh]);
  });
  rc.clear?.addEventListener('click', () => setBox(null));
  syncRegionInputs();

  // Drag a region for the local redraw.
  const view = document.getElementById('lab-view');
  let start = null;
  function position(e) {
    const img = view.querySelector('img');
    if (!img || !lab.natural[0]) return null;
    const rect = img.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const unit = (value) => Math.max(0, Math.min(1, value));
    return [unit((e.clientX - rect.left) / rect.width) * lab.natural[0], unit((e.clientY - rect.top) / rect.height) * lab.natural[1]];
  }
  view.addEventListener('pointerdown', (e) => {
    if (!e.isPrimary || e.button !== 0 || e.target.tagName !== 'IMG') return;
    const point = position(e);
    if (!point) return;
    start = { point, id: e.pointerId, revision: lab.revision };
    lab.box = null;
    drawBox();
    syncRegionInputs();
    view.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  function selectRegion(e) {
    if (!start || e.pointerId !== start.id || start.revision !== lab.revision) return;
    const now = position(e);
    if (!now) return;
    const [x, y] = start.point;
    lab.box = [Math.min(x, now[0]), Math.min(y, now[1]), Math.max(x, now[0]), Math.max(y, now[1])].map(Math.round);
    drawBox();
    syncRegionInputs();
  }
  view.addEventListener('pointermove', selectRegion);
  view.addEventListener('pointerup', (e) => {
    if (!start || e.pointerId !== start.id) return;
    selectRegion(e);
    start = null;
    if (lab.box && (lab.box[2] - lab.box[0] < MIN_REGION || lab.box[3] - lab.box[1] < MIN_REGION)) {
      lab.box = null;
      drawBox();
    }
    syncRegionInputs();
    // A region only matters for the redraw, so show what to do with it.
    if (lab.box && !narrow()) reveal(document.getElementById('redraw-region'));
  });
  view.addEventListener('lostpointercapture', () => {
    if (!start) return;
    start = null;
    lab.box = null;
    drawBox();
    syncRegionInputs();
  });
  view.addEventListener('keydown', (e) => {
    if (!lab.natural[0] || !lab.natural[1]) return;
    if (e.key === 'Escape' && lab.box) {
      e.preventDefault();
      setBox(null);
      return;
    }
    if (!e.key.startsWith('Arrow') || !lab.box) return;
    e.preventDefault();
    const step = e.shiftKey ? 10 : 1;
    const dx = (e.key === 'ArrowRight' ? step : 0) - (e.key === 'ArrowLeft' ? step : 0);
    const dy = (e.key === 'ArrowDown' ? step : 0) - (e.key === 'ArrowUp' ? step : 0);
    const [x0, y0, x1, y1] = lab.box;
    const bw = x1 - x0;
    const bh = y1 - y0;
    const nx0 = Math.max(0, Math.min(lab.natural[0] - bw, x0 + dx));
    const ny0 = Math.max(0, Math.min(lab.natural[1] - bh, y0 + dy));
    setBox([nx0, ny0, nx0 + bw, ny0 + bh]);
  });
  new ResizeObserver(drawBox).observe(view);
  window.addEventListener('fw:lang', () => {
    const img = view.querySelector('img');
    if (img) img.alt = previewAlt();
  });
}
