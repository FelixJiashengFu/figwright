/* Millimetre rulers along the sheet and the print-size readout below it.
 *
 * The rulers show the figure at its printed width, not in pixels. The red bars
 * are the journal's text columns, so a figure that spans one and a half of
 * them looks like it.
 */

import { announce, el, status } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
import { state } from './core/state.js';
import { getLang, t } from './i18n.js';
import { columnSpans, legibility, MAX_MM, MIN_PT, printHeight, printZoom, tickSteps } from './print-size.js';
import { visualBox } from './scene.js';
import { freeArea } from './view.js';

const WIDTH_KEY = 'fw.print-width';
const SHOW_KEY = 'fw.rulers';
const THICK = 22;
const GAP = 6;

let widthId = 'double';
let frame = 0;

const load = (key, fallback) => { try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; } };
const keep = (key, value) => { try { localStorage.setItem(key, value); } catch { /* this visit only */ } };

function sizes() { return state.meta.sizes[getLang()]; }

/** The width the figure is being prepared for: `{ id, mm, label }`. */
export function printWidth() { return sizes().find((s) => s.id === widthId) || sizes()[0]; }

function selectionBox(ed) {
  const nodes = ed.selectedNodes();
  if (!nodes.length) return null;
  const boxes = nodes.map(visualBox);
  return [0, 1, 2, 3].map((i) => (i < 2 ? Math.min : Math.max)(...boxes.map((b) => b[i])));
}

/**
 * Lay one ruler along the sheet's edge. It is a strip exactly as long as the
 * sheet; when that edge is off screen it stays at the border of the free area.
 */
function place(plate, ed, across, free) {
  const { scene, zoom, pan } = ed;
  const [from, size] = across ? [pan.x, scene.width * zoom] : [pan.y, scene.height * zoom];
  const [near, room] = across ? [free.left, free.width] : [free.top, free.height];
  // Keep clear of the other ruler, which may be holding the same corner.
  const start = Math.max(near + THICK + GAP * 2, from);
  const length = Math.max(0, Math.min(near + room, from + size) - start);
  const beside = (across ? pan.y : pan.x) - THICK - GAP;
  const least = (across ? free.top : free.left) + GAP;
  const off = Math.max(least, beside);
  plate.classList.toggle('stuck', beside < least);
  plate.style.cssText = across
    ? `left:${start}px;top:${off}px;width:${length}px;height:${THICK}px`
    : `left:${off}px;top:${start}px;width:${THICK}px;height:${length}px`;
  return { start, length, origin: from - start };
}

function paint(plate, ed, across, free) {
  const { length, origin } = place(plate, ed, across, free);
  if (length < 1) return;
  const canvas = plate.firstElementChild;
  const css = getComputedStyle(plate);
  const pick = (token) => css.getPropertyValue(token).trim();
  const dpr = window.devicePixelRatio || 1;
  const [w, h] = across ? [length, THICK] : [THICK, length];
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);
  const g = canvas.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  // Draw both rulers along x; the vertical one is the same drawing, turned.
  if (!across) { g.translate(0, length); g.rotate(-Math.PI / 2); }
  const at = across ? (v) => v : (v) => length - v;

  const { scene, zoom } = ed;
  const mm = printWidth().mm;
  const pxPerMm = (zoom * scene.width) / mm;
  const band = (from, to, y, thick) => {
    const [a, b] = [at(from), at(to)].sort((p, q) => p - q);
    g.fillRect(a, y, b - a, thick);
  };

  const box = selectionBox(ed);
  if (box) {
    g.fillStyle = pick('--accent');
    g.globalAlpha = 0.3;
    band(origin + box[across ? 0 : 1] * zoom, origin + box[across ? 2 : 3] * zoom, 0, THICK);
    g.globalAlpha = 1;
  }

  const { minor, major } = tickSteps(pxPerMm);
  const total = across ? mm : printHeight(scene, mm);
  const first = Math.max(0, Math.floor(-origin / pxPerMm / minor));
  const last = Math.min(Math.floor(total / minor + 1e-6), Math.ceil((length - origin) / pxPerMm / minor));
  g.font = `10px ${css.fontFamily}`;
  g.textBaseline = 'top';
  g.lineWidth = 1;
  g.strokeStyle = g.fillStyle = pick('--ink-soft');
  for (let i = first; i <= last; i++) {
    const value = i * minor;
    const isMajor = value % major === 0;
    const isHalf = !isMajor && value % (major / 2) === 0;
    const x = Math.round(at(origin + value * pxPerMm)) + 0.5;
    g.beginPath();
    g.moveTo(x, THICK);
    g.lineTo(x, THICK - (isMajor ? 9 : isHalf ? 6 : 4));
    g.stroke();
    const label = value ? String(value) : '0 mm';
    // The last number would run off the end of the strip.
    const wide = g.measureText(label).width + 4;
    if (isMajor && x + wide < length && (across || x > 0)) g.fillText(label, x + 3, 2);
  }
  if (across) {
    g.fillStyle = pick('--proof');
    for (const [a, b] of columnSpans(mm)) band(origin + a * pxPerMm, origin + b * pxPerMm, THICK - 3, 3);
  }
}

const strips = () => [document.getElementById('strip-x'), document.getElementById('strip-y')];

function draw() {
  frame = 0;
  const ed = state.editor;
  if (!ed?.scene || !ed.wrap.clientWidth || document.getElementById('draw-frame').classList.contains('no-rulers')) return;
  const free = freeArea(ed.wrap);
  strips().forEach((plate, i) => paint(plate, ed, i === 0, free));
}

export function redrawRulers() { if (!frame) frame = requestAnimationFrame(draw); }

/* ------------------------------------------------------- readout and picker */
let lastWarning = '';
function readout() {
  const ed = state.editor;
  if (!ed?.scene) return;
  const { mm } = printWidth();
  const tall = Math.round(printHeight(ed.scene, mm));
  const height = document.getElementById('print-height');
  height.textContent = `× ${tall} mm`;
  height.classList.toggle('tall', tall > MAX_MM);
  height.title = tall > MAX_MM ? t('print.tall', { limit: MAX_MM }) : '';
  const button = document.getElementById('print-min');
  const { min, small } = legibility(ed.scene, mm);
  button.classList.toggle('hidden', min === null);
  button.classList.toggle('low', small.length > 0);
  if (min === null) { lastWarning = ''; return; }
  const pt = (Math.round(min * 10) / 10).toFixed(1);
  button.textContent = t(small.length ? 'print.low' : 'print.min', { pt });
  button.title = t(small.length ? 'print.lowHint' : 'print.minHint', { n: small.length, limit: MIN_PT });
  const warning = small.length ? button.title : '';
  if (warning && warning !== lastWarning) announce(warning, 'polite');
  lastWarning = warning;
}

function fillWidths() {
  const select = document.getElementById('print-width');
  select.replaceChildren(...sizes().map((s) => el('option', { value: s.id, text: s.label })));
  select.value = printWidth().id;
}

export function setPrintWidth(id) {
  if (!sizes().some((s) => s.id === id)) return;
  widthId = id;
  keep(WIDTH_KEY, id);
  document.getElementById('print-width').value = id;
  readout();
  redrawRulers();
}

export function showAtPrintSize() {
  const ed = state.editor;
  ed.setZoom(printZoom(ed.scene, printWidth().mm));
  status(t('print.actual.done'));
}

function setRulers(shown) {
  document.getElementById('draw-frame').classList.toggle('no-rulers', !shown);
  document.getElementById('show-rulers').checked = shown;
  keep(SHOW_KEY, shown ? 'on' : 'off');
  redrawRulers();
}

export function toggleRulers() { setRulers(document.getElementById('draw-frame').classList.contains('no-rulers')); }

export function setupRulers() {
  const ed = state.editor;
  widthId = load(WIDTH_KEY, 'double');
  fillWidths();
  setRulers(load(SHOW_KEY, 'on') !== 'off');
  document.getElementById('print-width').addEventListener('change', (e) => setPrintWidth(e.target.value));
  document.getElementById('zoom-print').addEventListener('click', showAtPrintSize);
  document.getElementById('show-rulers').addEventListener('change', (e) => setRulers(e.target.checked));
  document.getElementById('print-min').addEventListener('click', () => {
    const { small } = legibility(ed.scene, printWidth().mm);
    if (!small.length) return;
    ed.selection = new Set(small);
    ed.render({ overlay: true, props: true, layersSelection: true });
    status(t('print.lowHint', { n: small.length, limit: MIN_PT }));
  });

  // Every zoom, pan and edit ends up in the canvas element, so watching it
  // keeps the rulers right without a hook in each editor action.
  new MutationObserver(redrawRulers).observe(ed.svg, { attributes: true, attributeFilter: ['style', 'width', 'height'] });
  new MutationObserver(redrawRulers).observe(ed.overlayLayer, { childList: true });
  let queued = 0;
  const later = () => { if (!queued) queued = setTimeout(() => { queued = 0; readout(); }, 120); };
  for (const layer of [ed.nodesLayer, ed.edgesLayer]) new MutationObserver(later).observe(layer, { childList: true });
  new MutationObserver(later).observe(ed.svg, { attributes: true, attributeFilter: ['viewBox'] });
  new ResizeObserver(redrawRulers).observe(document.getElementById('draw-frame'));

  ed.wrap.addEventListener('pointermove', (e) => {
    strips().forEach((plate, i) => {
      const box = plate.getBoundingClientRect();
      const at = i ? e.clientY - box.top : e.clientX - box.left;
      const mark = plate.lastElementChild;
      mark.hidden = at < 0 || at > (i ? box.height : box.width);
      mark.style.translate = i ? `0 ${at}px` : `${at}px 0`;
    });
  }, { passive: true });

  on(EVENTS.LANG, () => { fillWidths(); readout(); });
  on(EVENTS.APPEARANCE, redrawRulers);
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redrawRulers);
  readout();
}
