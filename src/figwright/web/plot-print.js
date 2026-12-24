/* The print settings of a chart: its size on paper, lettering, lines and grid.
 *
 * The spec stores inches, like Matplotlib and the command line. Millimetres are
 * for the reader only, so they are converted here and nowhere else.
 */

import { el, toast } from './core/dom.js';
import { state } from './core/state.js';
import { hasOwnFields } from './plot-kinds.js';
import { getLang } from './i18n.js';

const label = (cn, en) => (getLang() === 'zh' ? cn : en);
const mm = (inches) => Number((inches * 25.4).toFixed(2));
const DEFAULT = { width: 6.4, height: 4.4, font_size: null, line_width: null, marker_size: null };

/** `[id, height, font, line, marker]` for the widths the canvas and the exports use too. */
const PRESETS = [['single', 67, 8, 1.2, 3], ['double', 122, 10, 1.6, 4.5], ['slide', 142.875, 14, 2.4, 7]];

/** Ready-made sizes as `{ id, text, patch }`; `sizes` is the server's list of figure widths. */
export function sizePresets(sizes) {
  return PRESETS.flatMap(([id, height, font_size, line_width, marker_size]) => {
    const size = sizes.find((s) => s.id === id);
    return size ? [{ id, text: size.label, patch: { width: size.mm / 25.4, height: height / 25.4, font_size, line_width, marker_size } }] : [];
  });
}

/** Which ready-made size a chart has: a preset, 'default', or '' for one of its own. */
export function currentPreset(spec, presets) {
  const has = (patch) => Object.entries(patch).every(([key, value]) => {
    const now = spec[key] ?? DEFAULT[key];
    return value === null ? now === null : now !== null && Math.abs(now - value) < 0.004;
  });
  return presets.find((p) => has(p.patch))?.id || (has(DEFAULT) ? 'default' : '');
}

export function publicationControls({ spec, kind, row, set, open, dpi, onDpi }) {
  const size = { width: spec.width ?? DEFAULT.width, height: spec.height ?? DEFAULT.height };
  const short = (inches) => Number((inches * 25.4).toFixed(1));
  const panel = el('details', { class: 'inline-help', id: 'plot-print', open }, [
    el('summary', { style: 'padding:6px 0;font-weight:600;color:var(--ink)',
      text: `${label('出版设置', 'Print settings')} · ${short(size.width)} × ${short(size.height)} mm` }),
  ]);
  const pick = (choices, value, change) => el('select', { onchange: (e) => change(e.target.value) },
    choices.map(([key, text]) => el('option', { value: key, text, selected: key === value })));
  const presets = sizePresets(state.meta.sizes[getLang()]);
  const now = currentPreset(spec, presets);
  const choices = [...presets.map((p) => [p.id, p.text]), ['default', label('默认尺寸与字号', 'Default size and text')]];
  if (!now) choices.unshift(['', label('自定义', 'Custom')]);
  panel.append(row('preset', label('版式', 'Preset'), pick(choices, now, (value) => {
    if (value) set({ ...(presets.find((p) => p.id === value)?.patch || DEFAULT) });
  })));
  const number = (key, text, min, max, step) => {
    const dimension = Object.hasOwn(size, key);
    const value = dimension ? mm(size[key]) : spec[key] ?? '';
    const input = el('input', { type: 'number', min, max, step, value, placeholder: label('自动', 'Auto') });
    input.addEventListener('change', () => {
      if (!dimension && input.value === '' && !input.validity.badInput) { set({ [key]: null }); return; }
      if (!Number.isFinite(input.valueAsNumber) || input.valueAsNumber < min || input.valueAsNumber > max) {
        input.value = value;
        toast(`${text} · ${min}–${max}`, true);
        return;
      }
      set({ [key]: dimension ? input.valueAsNumber / 25.4 : input.valueAsNumber });
    });
    panel.append(row(key, text, input));
  };
  number('width', label('宽度（mm）', 'Width (mm)'), 50.8, 508, 0.01);
  number('height', label('高度（mm）', 'Height (mm)'), 38.1, 508, 0.01);
  number('font_size', label('字号（pt）', 'Text size (pt)'), 5, 24, 0.5);
  if (kind !== 'heatmap' && (kind !== 'scatter' || spec.fit)) {
    number('line_width', label('线宽（pt）', 'Line width (pt)'), 0.25, 6, 0.05);
  }
  if (['scatter', 'volcano'].includes(kind) || hasOwnFields(kind) || (['bar', 'line', 'box', 'violin'].includes(kind) && spec.points !== false)) {
    number('marker_size', label('标记大小（pt）', 'Marker size (pt)'), 2, 24, 0.5);
  }
  if (!['pie', 'heatmap'].includes(kind)) {
    panel.append(row('grid', label('网格', 'Grid'), pick([
      ['theme', label('跟随主题', 'Theme')], ['none', label('无', 'None')],
      ['y', label('水平', 'Horizontal')], ['both', label('水平与垂直', 'Both axes')],
    ], spec.grid ?? 'theme', (grid) => set({ grid }))));
  }
  if (['line', 'bar', 'scatter'].includes(kind)) {
    const styles = [['auto', label('自动', 'Auto')], ['contrast', {
      line: label('交替线型', 'Alternate dashes'), bar: label('条纹填充', 'Hatched bars'),
      scatter: label('不同点形', 'Distinct markers'),
    }[kind]]];
    if (kind === 'line') styles.push(['solid', label('实线', 'Solid')]);
    panel.append(row('line_style', label('系列区分', 'Series'), pick(styles, spec.line_style,
      (line_style) => set({ line_style }))));
  }
  const resolution = el('p', { class: 'note', role: 'status' });
  const showPixels = (dots) => {
    const w = size.width * dots, h = size.height * dots;
    const tooBig = w * h > 80000000 || Math.max(w, h) > 16000;
    resolution.textContent = `PNG / TIFF · ${Math.floor(w)} × ${Math.floor(h)} px`
      + (tooBig ? label(' · 超出限制，请降低分辨率或尺寸', ' · Lower the DPI or dimensions to export.') : '');
    resolution.style.color = tooBig ? 'var(--danger)' : '';
  };
  panel.append(row('dpi', label('图片 DPI', 'Image DPI'), pick([150, 300, 600, 1200].map((n) => [n, n]), dpi,
    (value) => { onDpi(Number(value)); showPixels(Number(value)); })), resolution);
  showPixels(dpi);
  return panel;
}
