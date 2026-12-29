/* Scene model and renderer: the JavaScript twin of text.py, geometry.py and render.py.
 *
 * Text wrapping lives in scene-text.js and geometry/routing/hit-testing live in
 * scene-geometry.js; this module paints SVG and re-exports the full public API.
 * Both renderers must agree, because a figure drawn here is exported there.
 * tests/test_parity.py renders the same scenes through both and diffs them.
 */

import { LINE_HEIGHT, textWidth, wrapText } from './scene-text.js';
import { edgeGeometry, fmt, shapePoints } from './scene-geometry.js';

export { LINE_HEIGHT, isWide, charWidth, textWidth, wrapText, textBlockSize } from './scene-text.js';
export {
  GAP, STUB, fmt, center, visualBox, shapePoints, sideInset, sideAnchor, boundaryPoint,
  autoSides, bezierPoint, polylineMidpoint, edgeGeometry, pointInNode, distanceToEdge, sceneBounds,
} from './scene-geometry.js';

export const NOTE_FILL = '#fff6bf';
export const NOTE_STROKE = '#d9bf3d';
export const ICON_BOX = 64;

let ICONS = {};
export function setIcons(icons) { ICONS = icons || {}; }
export function iconNames() { return Object.keys(ICONS); }

/* --------------------------------------------------------------- painting */
export function nodeStyle(node, style) {
  const t = node.type;
  let fill = node.fill;
  let stroke = node.stroke;
  let sw = node.strokeWidth;
  if (t === 'frame') {
    fill = fill || style.panel || '#f4f6fa';
    stroke = stroke || style.mutedColor || '#5b6478';
    sw = sw === undefined || sw === null ? 1.5 : sw;
  } else if (t === 'text') {
    fill = fill || 'none'; stroke = stroke || 'none';
    sw = sw === undefined || sw === null ? 0 : sw;
  } else if (t === 'note') {
    fill = fill || NOTE_FILL; stroke = stroke || NOTE_STROKE;
    sw = sw === undefined || sw === null ? 1.5 : sw;
  } else if (t === 'path') {
    fill = fill || style.fill || '#dbe9f8';
    stroke = stroke || 'none';
    sw = (sw === undefined || sw === null) && stroke === 'none' ? 0 : (sw === undefined || sw === null ? (style.strokeWidth ?? 2) : sw);
  } else if (t === 'image') {
    fill = fill || 'none'; stroke = stroke || 'none';
    sw = sw === undefined || sw === null ? 0 : sw;
  } else {
    fill = fill || style.fill || '#dbe9f8';
    stroke = stroke || style.stroke || '#3b4a66';
    sw = sw === undefined || sw === null ? (style.strokeWidth ?? 2) : sw;
  }
  let accent = node.accent;
  if (!accent) {
    const soft = (style.soft || []).map((c) => String(c).toLowerCase());
    const palette = style.palette || [];
    const i = typeof fill === 'string' ? soft.indexOf(fill.toLowerCase()) : -1;
    accent = i >= 0 && palette.length ? palette[i % palette.length] : (palette[0] || stroke);
  }
  const fs = Number(node.fontSize || (style.fontSize ?? 16) * (t === 'frame' || t === 'note' ? 0.9 : 1));
  const color = node.color || (t === 'frame' ? (style.mutedColor || '#5b6478') : (t === 'note' ? '#4a4215' : (style.textColor || '#1f2a44')));
  const bold = node.fontWeight === 'bold' || (t === 'frame' && !('fontWeight' in node));
  return { fill, stroke, sw: Number(sw), accent, fs, color, bold, italic: node.fontStyle === 'italic' };
}

export function iconLayout(node, style) {
  const { x, y, w, h } = node;
  const ns = nodeStyle(node, style);
  const text = node.text || '';
  if (!text) {
    const size = Math.max(8, Math.min(w, h));
    return { ix: x + (w - size) / 2, iy: y + (h - size) / 2, size, lines: [], ty: y + h };
  }
  const lines = wrapText(text, w, ns.fs, ns.bold);
  const th = lines.length * ns.fs * LINE_HEIGHT;
  const size = Math.max(16, Math.min(w, h - th - 6));
  return { ix: x + (w - size) / 2, iy: y, size, lines, ty: y + size + 5 };
}

export function textArea(node, _style) {
  const { x, y, w, h } = node;
  const t = node.type;
  const al = node.align;
  const va = node.valign;
  const r = (bx, by, bw, bh, a, v) => ({ x: bx, y: by, w: bw, h: bh, align: al || a, valign: va || v });
  if (t === 'text') return r(x, y, w, h, 'center', 'middle');
  if (t === 'frame') return r(x + 12, y + 9, Math.max(10, w - 24), Math.max(10, h - 18), 'left', 'top');
  if (t === 'note') return r(x + 10, y + 8, Math.max(10, w - 20), Math.max(10, h - 16), 'left', 'top');
  if (t === 'ellipse') return r(x + w * 0.14, y + h * 0.12, w * 0.72, h * 0.76, 'center', 'middle');
  if (t === 'diamond') return r(x + w * 0.2, y + h * 0.2, w * 0.6, h * 0.6, 'center', 'middle');
  if (t === 'hexagon') {
    const inset = Math.min(w * 0.25, h * 0.5);
    return r(x + inset * 0.6 + 4, y + 4, Math.max(10, w - inset * 1.2 - 8), h - 8, 'center', 'middle');
  }
  if (t === 'parallelogram') {
    const skew = Math.min(w * 0.2, h * 0.5);
    return r(x + skew * 0.7 + 4, y + 4, Math.max(10, w - skew * 1.4 - 8), h - 8, 'center', 'middle');
  }
  if (t === 'triangle') return r(x + w * 0.25, y + h * 0.42, w * 0.5, h * 0.5, 'center', 'middle');
  if (t === 'cylinder') {
    const ry = Math.min(h * 0.15, 16);
    return r(x + 10, y + ry * 2, Math.max(10, w - 20), Math.max(10, h - ry * 3), 'center', 'middle');
  }
  if (t === 'pill') {
    const pad = Math.min(h * 0.3, w * 0.2);
    return r(x + pad, y + 4, Math.max(10, w - 2 * pad), h - 8, 'center', 'middle');
  }
  return r(x + 10, y + 6, Math.max(10, w - 20), Math.max(10, h - 12), 'center', 'middle');
}

export function textLayout(node, style) {
  const text = node.text;
  if (!text || ['icon', 'image', 'path', 'bilayer'].includes(node.type)) return null;
  const ns = nodeStyle(node, style);
  const a = textArea(node, style);
  const lines = wrapText(text, a.w, ns.fs, ns.bold);
  const lh = ns.fs * LINE_HEIGHT;
  const total = lines.length * lh;
  let top;
  if (a.valign === 'top') top = a.y;
  else if (a.valign === 'bottom') top = a.y + a.h - total;
  else top = a.y + (a.h - total) / 2;
  let tx;
  let anchor;
  if (a.align === 'left') { tx = a.x; anchor = 'start'; }
  else if (a.align === 'right') { tx = a.x + a.w; anchor = 'end'; }
  else { tx = a.x + a.w / 2; anchor = 'middle'; }
  return { lines, x: tx, y: top + lh / 2 + ns.fs * 0.35, lh, anchor, fs: ns.fs, bold: ns.bold, italic: ns.italic, color: ns.color, top, height: total };
}

export function bilayerGeometry(node) {
  const { x, y, w, h } = node;
  const r = Math.max(2, Math.min(h * 0.17, 9));
  const pitch = 2 * r + 2.5;
  const count = Math.max(1, Math.floor(w / pitch));
  const start = x + (w - (count - 1) * pitch) / 2;
  const heads = [];
  const tails = [];
  const mid = y + h / 2;
  for (let i = 0; i < count; i++) {
    const cx = start + i * pitch;
    heads.push([cx, y + r + 1], [cx, y + h - r - 1]);
    tails.push([[cx, y + 2 * r + 1], [cx, mid - 1]], [[cx, y + h - 2 * r - 1], [cx, mid + 1]]);
  }
  return { r, heads, tails };
}

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const attr = (s) => `"${String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')}"`;

function num(v) {
  let s = Number(v).toFixed(2).replace(/0+$/, '').replace(/\.$/, '');
  return s === '' || s === '-0' ? '0' : s;
}

function rolePaint(role, fill, stroke, accent, sw) {
  if (role === 'f') return { fill, stroke, 'stroke-width': num(sw) };
  if (role === 'a') return { fill: accent, stroke: 'none' };
  if (role === 'A') return { fill: accent, stroke, 'stroke-width': num(sw) };
  if (role === 'w') return { fill: '#ffffff', stroke, 'stroke-width': num(sw) };
  if (role === 's') return { fill: stroke, stroke: 'none' };
  if (role === 'la') return { fill: 'none', stroke: accent, 'stroke-width': num(sw * 1.15) };
  return { fill: 'none', stroke, 'stroke-width': num(sw) };
}

export function iconSvg(name, x, y, size, fill, stroke, accent, strokeWidth = 2) {
  const prims = ICONS[name];
  if (!prims) return '';
  const scale = size / ICON_BOX;
  const sw = size <= 0 ? 2 : Math.max(1.2, Math.min(3.6, (strokeWidth * ICON_BOX) / size));
  const parts = [`<g transform="translate(${num(x)} ${num(y)}) scale(${num(scale)})" stroke-linecap="round" stroke-linejoin="round">`];
  for (const prim of prims) {
    const kind = prim[0];
    const role = prim[prim.length - 1];
    const paint = rolePaint(role, fill, stroke, accent, sw);
    const a = Object.entries(paint).map(([k, v]) => `${k}="${v}"`).join(' ');
    if (kind === 'c') parts.push(`<circle cx="${num(prim[1])}" cy="${num(prim[2])}" r="${num(prim[3])}" ${a}/>`);
    else if (kind === 'e') parts.push(`<ellipse cx="${num(prim[1])}" cy="${num(prim[2])}" rx="${num(prim[3])}" ry="${num(prim[4])}" ${a}/>`);
    else if (kind === 'r') {
      const rx = prim[5] ? ` rx="${num(prim[5])}"` : '';
      parts.push(`<rect x="${num(prim[1])}" y="${num(prim[2])}" width="${num(prim[3])}" height="${num(prim[4])}"${rx} ${a}/>`);
    } else if (kind === 'p') {
      const pts = prim[1];
      const coords = [];
      for (let i = 0; i < pts.length; i += 2) coords.push(`${num(pts[i])},${num(pts[i + 1])}`);
      parts.push(`<${prim[2] ? 'polygon' : 'polyline'} points="${coords.join(' ')}" ${a}/>`);
    } else if (kind === 'd') parts.push(`<path d="${esc(prim[1])}" ${a}/>`);
  }
  parts.push('</g>');
  return parts.join('');
}

function textSvg(lines, x, y, lh, anchor, fs, color, bold, italic) {
  if (!lines.length) return '';
  let a = `x="${fmt(x)}" y="${fmt(y)}" font-size="${fmt(fs)}" fill="${color}" text-anchor="${anchor}"`;
  if (bold) a += ' font-weight="bold"';
  if (italic) a += ' font-style="italic"';
  if (lines.length === 1) return `<text ${a}>${esc(lines[0])}</text>`;
  const spans = lines.map((line, i) => `<tspan x="${fmt(x)}" dy="${fmt(i === 0 ? 0 : lh)}">${esc(line) || ' '}</tspan>`).join('');
  return `<text ${a}>${spans}</text>`;
}

function paint(ns, dash, fill) {
  let out = `fill="${fill !== undefined ? fill : ns.fill}"`;
  if (ns.stroke !== 'none' && ns.sw > 0) {
    out += ` stroke="${ns.stroke}" stroke-width="${fmt(ns.sw)}" stroke-linejoin="round"`;
    if (dash) out += ` stroke-dasharray="${fmt(ns.sw * 3.2)} ${fmt(ns.sw * 2.4)}"`;
  } else out += ' stroke="none"';
  return out;
}

export function safeHref(href) {
  const h = String(href || '').trim();
  const low = h.toLowerCase();
  if (low.startsWith('data:image/') && !low.startsWith('data:image/svg')) return h;
  return '';
}

/* A path node's own coordinates mapped into its box (pathutil.path_bbox's twin
 * for the common case: an explicit viewBox, else the extents of the numbers). */
export function pathTransform(node) {
  const d = node.d || '';
  let bx = 0;
  let by = 0;
  let bw;
  let bh;
  if (node.vb) { bw = Number(node.vb[0]); bh = Number(node.vb[1]); }
  else {
    const nums = (d.match(/-?\d*\.?\d+(?:e[-+]?\d+)?/gi) || []).map(Number);
    if (nums.length < 4) return null;
    const xs = [];
    const ys = [];
    for (let i = 0; i + 1 < nums.length; i += 2) { xs.push(nums[i]); ys.push(nums[i + 1]); }
    bx = Math.min(...xs); by = Math.min(...ys);
    bw = Math.max(...xs) - bx; bh = Math.max(...ys) - by;
  }
  if (!(bw > 0) || !(bh > 0)) return null;
  const sx = node.w / bw;
  const sy = node.h / bh;
  return [sx, sy, node.x - bx * sx, node.y - by * sy];
}

export function renderNode(node, style, includeNotes = false) {
  if (node.hidden) return '';
  const t = node.type;
  if (t === 'note' && !includeNotes) return '';
  const { x, y, w, h } = node;
  const ns = nodeStyle(node, style);
  const dash = Boolean(node.dash);
  const body = [];
  if (['rect', 'pill', 'frame', 'note'].includes(t)) {
    let rx;
    if (t === 'pill') rx = h / 2;
    else if (t === 'note') rx = 4;
    else rx = node.rx !== undefined && node.rx !== null ? node.rx : (t === 'rect' ? (style.cornerRadius ?? 10) : 12);
    rx = Math.max(0, Math.min(Number(rx), w / 2, h / 2));
    body.push(`<rect x="${fmt(x)}" y="${fmt(y)}" width="${fmt(w)}" height="${fmt(h)}"${rx ? ` rx="${fmt(rx)}"` : ''} ${paint(ns, dash)}/>`);
    if (t === 'note') {
      const c = Math.min(14, w / 3, h / 3);
      body.push(`<polygon points="${fmt(x + w - c)},${fmt(y + h)} ${fmt(x + w)},${fmt(y + h - c)} ${fmt(x + w - c)},${fmt(y + h - c)}" fill="${NOTE_STROKE}" stroke="none"/>`);
    }
  } else if (t === 'ellipse') {
    body.push(`<ellipse cx="${fmt(x + w / 2)}" cy="${fmt(y + h / 2)}" rx="${fmt(w / 2)}" ry="${fmt(h / 2)}" ${paint(ns, dash)}/>`);
  } else if (['diamond', 'hexagon', 'parallelogram', 'triangle'].includes(t)) {
    const pts = (shapePoints(node) || []).map(([px, py]) => `${fmt(px)},${fmt(py)}`).join(' ');
    body.push(`<polygon points="${pts}" ${paint(ns, dash)}/>`);
  } else if (t === 'cylinder') {
    const ry = Math.min(h * 0.15, 16);
    const rxv = w / 2;
    body.push(`<path d="M${fmt(x)} ${fmt(y + ry)} A${fmt(rxv)} ${fmt(ry)} 0 0 1 ${fmt(x + w)} ${fmt(y + ry)} L${fmt(x + w)} ${fmt(y + h - ry)} A${fmt(rxv)} ${fmt(ry)} 0 0 1 ${fmt(x)} ${fmt(y + h - ry)} Z" ${paint(ns, dash)}/>`);
    body.push(`<path d="M${fmt(x)} ${fmt(y + ry)} A${fmt(rxv)} ${fmt(ry)} 0 0 0 ${fmt(x + w)} ${fmt(y + ry)}" ${paint(ns, dash, 'none')}/>`);
  } else if (t === 'bilayer') {
    const g = bilayerGeometry(node);
    const line = ns.stroke !== 'none' ? ns.stroke : (style.stroke || '#3b4a66');
    const tails = g.tails.map(([a, b]) => `M${fmt(a[0])} ${fmt(a[1])} L${fmt(b[0])} ${fmt(b[1])}`).join(' ');
    body.push(`<path d="${tails}" fill="none" stroke="${line}" stroke-width="${fmt(Math.max(1, ns.sw * 0.6))}" stroke-linecap="round"/>`);
    for (const [hx, hy] of g.heads) {
      body.push(`<circle cx="${fmt(hx)}" cy="${fmt(hy)}" r="${fmt(g.r)}" fill="${ns.fill}" stroke="${line}" stroke-width="${fmt(Math.max(1, ns.sw * 0.6))}"/>`);
    }
  } else if (t === 'icon') {
    const lay = iconLayout(node, style);
    const name = ICONS[node.icon] ? node.icon : 'target';
    body.push(iconSvg(name, lay.ix, lay.iy, lay.size, ns.fill, ns.stroke !== 'none' ? ns.stroke : (style.stroke || '#3b4a66'), ns.accent, ns.sw || 2));
    if (lay.lines.length) {
      const lh = ns.fs * LINE_HEIGHT;
      body.push(textSvg(lay.lines, x + w / 2, lay.ty + lh / 2 + ns.fs * 0.35, lh, 'middle', ns.fs, ns.color, ns.bold, ns.italic));
    }
  } else if (t === 'image') {
    const href = safeHref(node.href);
    if (href) body.push(`<image x="${fmt(x)}" y="${fmt(y)}" width="${fmt(w)}" height="${fmt(h)}" preserveAspectRatio="xMidYMid meet" href=${attr(href)}/>`);
    else body.push(`<rect x="${fmt(x)}" y="${fmt(y)}" width="${fmt(w)}" height="${fmt(h)}" fill="#f1f3f6" stroke="#9aa3b2" stroke-width="1.5" stroke-dasharray="6 4"/>`);
    if (ns.stroke !== 'none' && ns.sw > 0) {
      body.push(`<rect x="${fmt(x)}" y="${fmt(y)}" width="${fmt(w)}" height="${fmt(h)}" fill="none" stroke="${ns.stroke}" stroke-width="${fmt(ns.sw)}"/>`);
    }
  } else if (t === 'path') {
    const tr = pathTransform(node);
    if (tr && node.d) {
      const [sx, sy, tx, ty] = tr;
      const scale = (Math.abs(sx) + Math.abs(sy)) / 2 || 1;
      let p = `fill="${ns.fill}"`;
      if (node.fillRule === 'evenodd') p += ' fill-rule="evenodd"';
      if (ns.stroke !== 'none' && ns.sw > 0) p += ` stroke="${ns.stroke}" stroke-width="${fmt(ns.sw / scale)}" stroke-linejoin="round"`;
      body.push(`<path transform="translate(${fmt(tx)} ${fmt(ty)}) scale(${sx} ${sy})" d=${attr(node.d)} ${p}/>`);
    }
  }
  const tl = textLayout(node, style);
  if (tl) body.push(textSvg(tl.lines, tl.x, tl.y, tl.lh, tl.anchor, tl.fs, tl.color, tl.bold, tl.italic));
  if (!body.length) return '';
  let a = `data-id=${attr(node.id)} data-type="${t}"`;
  if (node.rotation) a += ` transform="rotate(${fmt(node.rotation)} ${fmt(x + w / 2)} ${fmt(y + h / 2)})"`;
  if (node.opacity !== undefined && node.opacity !== null && node.opacity < 1) a += ` opacity="${node.opacity}"`;
  return `<g ${a}>${body.join('')}</g>`;
}

export function renderEdge(scene, edge, nodes) {
  const g = edgeGeometry(scene, edge, nodes);
  if (!g) return '';
  const style = scene.style || {};
  const { color, width } = g;
  const dash = g.dash ? ` stroke-dasharray="${fmt(width * 3.2)} ${fmt(width * 2.6)}"` : '';
  const parts = [`<path d="${g.path}" fill="none" stroke="${color}" stroke-width="${fmt(width)}" stroke-linecap="round" stroke-linejoin="round"${dash}/>`];
  for (const head of g.heads) {
    if (head.kind === 'arrow') {
      const pts = head.points.map(([px, py]) => `${fmt(px)},${fmt(py)}`).join(' ');
      parts.push(`<polygon points="${pts}" fill="${color}" stroke="${color}" stroke-width="${fmt(Math.max(1, width * 0.5))}" stroke-linejoin="round"/>`);
    } else if (head.kind === 'inhibit') {
      const [[ax, ay], [bx, by]] = head.points;
      parts.push(`<path d="M${fmt(ax)} ${fmt(ay)} L${fmt(bx)} ${fmt(by)}" fill="none" stroke="${color}" stroke-width="${fmt(width * 1.4)}" stroke-linecap="round"/>`);
    } else if (head.kind === 'circle') {
      parts.push(`<circle cx="${fmt(head.center[0])}" cy="${fmt(head.center[1])}" r="${fmt(head.r)}" fill="${color}"/>`);
    }
  }
  if (edge.label) {
    const fs = Number(edge.fontSize || (style.fontSize ?? 16) * 0.82);
    const lines = wrapText(String(edge.label), 220, fs);
    const lh = fs * LINE_HEIGHT;
    let tw = 0;
    for (const line of lines) tw = Math.max(tw, textWidth(line, fs));
    const [lx, ly] = g.label;
    const total = lines.length * lh;
    let bg = scene.background || '#ffffff';
    if (bg === 'none') bg = '#ffffff';
    parts.push(`<rect x="${fmt(lx - tw / 2 - 4)}" y="${fmt(ly - total / 2 - 1)}" width="${fmt(tw + 8)}" height="${fmt(total + 2)}" rx="3" fill="${bg}" fill-opacity="0.92"/>`);
    parts.push(textSvg(lines, lx, ly - total / 2 + lh / 2 + fs * 0.35, lh, 'middle', fs, edge.labelColor || style.textColor || '#1f2a44', false, false));
  }
  return `<g data-id=${attr(edge.id)} data-type="edge">${parts.join('')}</g>`;
}

/** The scene's body: everything inside <svg>, without the document wrapper. */
export function renderBody(scene, includeNotes = false) {
  const style = scene.style || {};
  const nodes = Object.create(null);
  for (const n of scene.nodes || []) {
    if (includeNotes || n.type !== 'note') nodes[n.id] = n;
  }
  const out = [];
  const bg = scene.background;
  if (bg && bg !== 'none') out.push(`<rect data-type="background" x="0" y="0" width="${fmt(scene.width)}" height="${fmt(scene.height)}" fill="${bg}"/>`);
  for (const n of scene.nodes || []) out.push(renderNode(n, style, includeNotes));
  for (const e of scene.edges || []) out.push(renderEdge(scene, e, nodes));
  return out.join('');
}

/** A standalone SVG document (without the embedded scene: the server adds that on export). */
export function renderSvg(scene, includeNotes = false) {
  const style = scene.style || {};
  const family = style.fontFamily || 'Arial, sans-serif';
  const title = scene.title ? `<title>${esc(scene.title)}</title>` : '';
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${fmt(scene.width)}" height="${fmt(scene.height)}" viewBox="0 0 ${fmt(scene.width)} ${fmt(scene.height)}" font-family=${attr(family)}>${title}${renderBody(scene, includeNotes)}</svg>`;
}
