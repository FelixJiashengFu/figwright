/* How big things are on paper. The canvas works in pixels; a journal works in
 * millimetres and points. Everything here is arithmetic, with no DOM.
 */

import { nodeStyle } from './scene.js';

const PT_PER_MM = 72 / 25.4;
const CSS_PX_PER_MM = 96 / 25.4;

/** Most journals ask for lettering of at least 5 pt at the printed size. */
export const MIN_PT = 5;

/** The tallest a figure can be and still leave a journal page its margins. */
export const MAX_MM = 247;

/** Two text columns with the gutter a 183 mm page leaves between them. */
const COLUMN_MM = 89;
const PAGE_MM = 183;

export function printHeight(scene, widthMm) {
  return (scene.height * widthMm) / scene.width;
}

export function toPoints(px, scene, widthMm) {
  return px * (widthMm / scene.width) * PT_PER_MM;
}

/** Zoom at which one millimetre of the figure is one CSS millimetre on screen. */
export function printZoom(scene, widthMm) {
  return (widthMm * CSS_PX_PER_MM) / scene.width;
}

/** Every piece of visible lettering as `{ id, px }`. Notes are never printed. */
export function lettering(scene) {
  const style = scene.style || {};
  const out = [];
  for (const n of scene.nodes || []) {
    if (n.hidden || !(n.text || '').trim() || ['note', 'image', 'path', 'bilayer'].includes(n.type)) continue;
    out.push({ id: n.id, px: nodeStyle(n, style).fs });
  }
  for (const e of scene.edges || []) {
    if (e.label) out.push({ id: e.id, px: Number(e.fontSize || (style.fontSize ?? 16) * 0.82) });
  }
  return out;
}

/** The smallest lettering at this width, and everything that prints below the limit. */
export function legibility(scene, widthMm, limit = MIN_PT) {
  const items = lettering(scene).map(({ id, px }) => ({ id, pt: toPoints(px, scene, widthMm) }));
  if (!items.length) return { min: null, small: [] };
  return {
    min: Math.min(...items.map((i) => i.pt)),
    // A hair of tolerance, so that 5 pt written as 4.999 is not reported.
    small: items.filter((i) => i.pt < limit - 0.005).map((i) => i.id),
  };
}

/** Tick spacing for a ruler: fine marks at least 5 px apart, numbers at least 46 px. */
export function tickSteps(pxPerMm) {
  const pick = (steps, gap) => steps.find((s) => s * pxPerMm >= gap) || steps.at(-1);
  const major = pick([5, 10, 20, 50, 100, 200, 500], 46);
  const minor = pick([1, 2, 5, 10, 20, 50, 100].filter((s) => major % s === 0), 5);
  return { minor, major };
}

/** The journal text columns a figure of this width covers, as `[from, to]` in mm. */
export function columnSpans(widthMm) {
  if (widthMm > PAGE_MM + 1) return [];
  if (widthMm <= COLUMN_MM + 0.5) return [[0, widthMm]];
  return [[0, COLUMN_MM], [PAGE_MM - COLUMN_MM, widthMm]].filter(([a, b]) => b - a > 1);
}
