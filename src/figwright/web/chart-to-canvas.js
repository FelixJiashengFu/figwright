/* A chart as a picture on the canvas, sharp enough to print and as large as it was made to be. */

import { placeChart } from './chart-picture.js';
import { api, withPlotTable } from './core/api.js';
import { busy, dialog, el, fail, showTab, toast } from './core/dom.js';
import { EVENTS, emit } from './core/events.js';
import { state } from './core/state.js';
import { getLang } from './i18n.js';

const words = (cn, en) => (getLang() === 'zh' ? cn : en);

/** 600 dpi, or less for a chart so large that the server would refuse the picture. */
export function pictureDpi({ width, height }) {
  return Math.floor(Math.min(600, 16000 / Math.max(width, height), Math.sqrt(80e6 / (width * height))));
}

/** The smallest lettering of a chart in points: its SVG counts in points, whatever its size on screen. */
function smallestText(svg) {
  const sizes = [...svg.querySelectorAll('text')].map((text) => {
    // An exponent is small on purpose, so each label counts with the size of its main part.
    const parts = [text, ...text.querySelectorAll('tspan')].filter((part) => [...part.childNodes].some((n) => n.nodeType === 3 && n.data.trim()));
    return Math.max(...parts.map((part) => parseFloat(getComputedStyle(part).fontSize)));
  }).filter((size) => size > 0);
  return sizes.length ? Math.min(...sizes) : null;
}

const asDataUrl = (blob) => new Promise((resolve, reject) => {
  const reader = new FileReader();
  reader.addEventListener('load', () => resolve(reader.result), { once: true });
  reader.addEventListener('error', () => reject(reader.error), { once: true });
  reader.readAsDataURL(blob);
});

/** The picture made from this table in this visit, if it is still on the canvas as it was placed. */
let placed = null;
const stillThere = (scene, table) => (placed?.table === table && scene.nodes.find((n) => n.id === placed.id && n.href === placed.href)) || null;

/**
 * What a placed picture becomes: the new chart at the scale the user gave the old one.
 * `made` is the size in mm that a chart was drawn for, before and now.
 */
export function updatedPicture(node, was, { href, made, pt, text }) {
  const scale = node.w / was.w;
  return { href, text, print: pt ? { ...made, pt } : undefined, w: Math.round(made.w * scale), h: Math.round(made.h * scale) };
}

function askWhere() {
  return dialog((box, close) => {
    box.append(
      el('h2', { text: words('画布上已经有这张图表', 'This chart is already on the canvas') }),
      el('p', { text: words('更新会换成现在的图表，位置和缩放不变。', 'Updating puts the current chart in its place, with the same position and scale.') }),
      el('div', { class: 'actions' }, [
        el('button', { class: 'ghost push', text: words('取消', 'Cancel'), onclick: () => close(undefined) }),
        el('button', { class: 'ghost', text: words('另放一张', 'Add another'), onclick: () => close('add') }),
        el('button', { class: 'primary', text: words('更新图表', 'Update it'), onclick: () => close('update') }),
      ]),
    );
  });
}

/** Put the chart on the canvas. `spec` is the one that was drawn and `title` names the layer. */
export async function chartToCanvas({ table, spec, theme, title }) {
  const ed = state.editor;
  const choice = stillThere(ed.scene, table) ? await askWhere() : 'add';
  if (!choice) return;
  try {
    busy(words('生成图片', 'Making the picture'));
    const { blob } = await withPlotTable(table, (source) =>
      api.download('/api/plot/export', { ...source, spec, theme, format: 'png', dpi: pictureDpi(spec) }));
    const href = await asDataUrl(blob);
    const made = { w: spec.width * 25.4, h: spec.height * 25.4 };
    const pt = smallestText(document.querySelector('#chart svg'));
    let node = choice === 'update' && stillThere(ed.scene, table);
    if (node) {
      ed.change(() => { Object.assign(node, updatedPicture(node, placed.made, { href, made, pt, text: title })); ed.growCanvas(); });
      ed.selection.clear();
      ed.selection.add(node.id);
      emit(EVENTS.SCENE_LOADED);
    } else {
      node = placeChart(ed, { image: href, width: spec.width * 96, height: spec.height * 96, title, smallest_pt: pt });
      node.text = title;
    }
    placed = { table, id: node.id, href, made };
    showTab('draw');
    ed.render();
    toast(choice === 'update' ? words('画布上的图表已更新', 'The chart on the canvas is up to date')
      : words('图表已放到画布上，可以和别的面板拼在一起', 'The chart is on the canvas, ready to be combined into a panel figure'));
  } catch (err) { fail(err); } finally { busy(null); }
}
