/* Shape geometry, connector routing, and hit testing: the JavaScript twin of geometry.py.
 *
 * Kept in lockstep with src/figwright/geometry.py so browser rendering and
 * Python exports produce byte-identical paths and coordinates.
 */

export const GAP = 3.0;
export const STUB = 18.0;

const NORMALS = { top: [0, -1], right: [1, 0], bottom: [0, 1], left: [-1, 0] };

export function fmt(v) {
  // Matches Python's "%.1f" byte for byte, so a figure drawn in the browser and
  // exported on the server come out the same. The two disagree only on an exact
  // half, which Python rounds to even and toFixed rounds away from zero; at one
  // decimal the only exact halves a double can hold are .25 and .75.
  const n = Number(v);
  const a = Math.abs(n);
  let s;
  if (a < 1e15) {
    const t = a.toFixed(20);
    const frac = t.slice(t.indexOf('.') + 1);
    if ((frac.startsWith('25') || frac.startsWith('75')) && !/[1-9]/.test(frac.slice(2))) {
      const down = Math.floor(a * 10) / 10;            // .25 -> .2,  .75 -> .7
      const half = frac.startsWith('75') ? down + 0.1 : down;  // .75 -> .8 (round half to even)
      s = (n < 0 ? -half : half).toFixed(1);
    }
  }
  if (s === undefined) s = n.toFixed(1);
  if (s.endsWith('.0')) s = s.slice(0, -2);
  return s === '-0' ? '0' : s;
}

const dist = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);

export function center(n) { return [n.x + n.w / 2, n.y + n.h / 2]; }

export function visualBox(n) {
  const rot = Number(n.rotation || 0);
  if (!rot) return [n.x, n.y, n.x + n.w, n.y + n.h];
  const a = (rot * Math.PI) / 180;
  const ca = Math.abs(Math.cos(a));
  const sa = Math.abs(Math.sin(a));
  const bw = n.w * ca + n.h * sa;
  const bh = n.w * sa + n.h * ca;
  const [cx, cy] = center(n);
  return [cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2];
}

export function shapePoints(n) {
  const { x, y, w, h } = n;
  const cx = x + w / 2;
  const cy = y + h / 2;
  if (n.type === 'diamond') return [[cx, y], [x + w, cy], [cx, y + h], [x, cy]];
  if (n.type === 'hexagon') {
    const i = Math.min(w * 0.25, h * 0.5);
    return [[x + i, y], [x + w - i, y], [x + w, cy], [x + w - i, y + h], [x + i, y + h], [x, cy]];
  }
  if (n.type === 'parallelogram') {
    const s = Math.min(w * 0.2, h * 0.5);
    return [[x + s, y], [x + w, y], [x + w - s, y + h], [x, y + h]];
  }
  if (n.type === 'triangle') return [[cx, y], [x + w, y + h], [x, y + h]];
  return null;
}

export function sideInset(n) {
  if (n.type === 'triangle') return n.w / 4;
  if (n.type === 'parallelogram') return Math.min(n.w * 0.2, n.h * 0.5) / 2;
  return 0;
}

export function sideAnchor(n, side, gap = GAP) {
  const [cx, cy] = center(n);
  if (n.rotation) {
    const [ux, uy] = NORMALS[side];
    return boundaryPoint(n, [cx + ux, cy + uy], gap);
  }
  if (side === 'top') return [cx, n.y - gap];
  if (side === 'bottom') return [cx, n.y + n.h + gap];
  const inset = sideInset(n);
  if (side === 'left') return [n.x + inset - gap, cy];
  return [n.x + n.w - inset + gap, cy];
}

export function boundaryPoint(n, toward, gap = GAP) {
  const [cx, cy] = center(n);
  const vx = toward[0] - cx;
  const vy = toward[1] - cy;
  const d = Math.hypot(vx, vy);
  if (d < 1e-6) return [cx, cy];
  let dx = vx;
  let dy = vy;
  if (n.rotation) {
    const a = (-n.rotation * Math.PI) / 180;
    const ca = Math.cos(a);
    const sa = Math.sin(a);
    dx = vx * ca - vy * sa;
    dy = vx * sa + vy * ca;
  }
  const hw = Math.max(n.w / 2, 0.5);
  const hh = Math.max(n.h / 2, 0.5);
  const poly = ['hexagon', 'parallelogram', 'triangle'].includes(n.type) ? shapePoints(n) : null;
  let t;
  if (n.type === 'ellipse') t = 1 / Math.sqrt((dx / hw) ** 2 + (dy / hh) ** 2);
  else if (n.type === 'diamond') t = 1 / (Math.abs(dx) / hw + Math.abs(dy) / hh);
  else if (poly) {
    t = 0;
    for (let i = 0; i < poly.length; i++) {
      const a = poly[i];
      const b = poly[(i + 1) % poly.length];
      const ex = b[0] - a[0];
      const ey = b[1] - a[1];
      const den = dx * ey - dy * ex;
      if (Math.abs(den) < 1e-9) continue;
      const tt = ((a[0] - cx) * ey - (a[1] - cy) * ex) / den;
      const uu = ((a[0] - cx) * dy - (a[1] - cy) * dx) / den;
      if (tt > 0 && uu >= -1e-6 && uu <= 1 + 1e-6) t = Math.max(t, tt);
    }
    if (t <= 0) {
      t = Math.min(Math.abs(dx) > 1e-9 ? hw / Math.abs(dx) : Infinity, Math.abs(dy) > 1e-9 ? hh / Math.abs(dy) : Infinity);
    }
  } else {
    t = Math.min(Math.abs(dx) > 1e-9 ? hw / Math.abs(dx) : Infinity, Math.abs(dy) > 1e-9 ? hh / Math.abs(dy) : Infinity);
  }
  return [cx + vx * t + (vx / d) * gap, cy + vy * t + (vy / d) * gap];
}

export function autoSides(a, b) {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  if (Math.abs(dx) >= Math.abs(dy)) return dx >= 0 ? ['right', 'left'] : ['left', 'right'];
  return dy >= 0 ? ['bottom', 'top'] : ['top', 'bottom'];
}

function elbowSimple(p0, p3, sa, sb) {
  const ha = sa === 'left' || sa === 'right';
  const hb = sb === 'left' || sb === 'right';
  if (ha && hb) {
    if (sa === sb) {
      const out = sa === 'right' ? Math.max(p0[0], p3[0]) + 28 : Math.min(p0[0], p3[0]) - 28;
      return [p0, [out, p0[1]], [out, p3[1]], p3];
    }
    if (Math.abs(p0[1] - p3[1]) < 0.5) return [p0, p3];
    const mx = (p0[0] + p3[0]) / 2;
    return [p0, [mx, p0[1]], [mx, p3[1]], p3];
  }
  if (!ha && !hb) {
    if (sa === sb) {
      const out = sa === 'bottom' ? Math.max(p0[1], p3[1]) + 28 : Math.min(p0[1], p3[1]) - 28;
      return [p0, [p0[0], out], [p3[0], out], p3];
    }
    if (Math.abs(p0[0] - p3[0]) < 0.5) return [p0, p3];
    const my = (p0[1] + p3[1]) / 2;
    return [p0, [p0[0], my], [p3[0], my], p3];
  }
  if (ha) return [p0, [p3[0], p0[1]], p3];
  return [p0, [p0[0], p3[1]], p3];
}

function step(a, b) {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  if (Math.abs(dx) < 0.01 && Math.abs(dy) < 0.01) return [0, 0];
  if (Math.abs(dy) < 0.01) return [dx > 0 ? 1 : -1, 0];
  if (Math.abs(dx) < 0.01) return [0, dy > 0 ? 1 : -1];
  return [2, 2];
}

function cleanRoute(points) {
  const out = [points[0]];
  let last = null;
  for (const p of points.slice(1)) {
    const d = step(out[out.length - 1], p);
    if (d[0] === 0 && d[1] === 0) continue;
    if (d[0] === 2) return null;
    if (last) {
      if (d[0] === last[0] && d[1] === last[1]) { out[out.length - 1] = p; continue; }
      if (d[0] === -last[0] && d[1] === -last[1]) return null;
    }
    out.push(p);
    last = d;
  }
  return out.length >= 2 ? out : null;
}

function crosses(a, b, box) {
  const [x0, y0, x1, y1] = [box[0] + 1, box[1] + 1, box[2] - 1, box[3] - 1];
  return Math.max(a[0], b[0]) > x0 && Math.min(a[0], b[0]) < x1 && Math.max(a[1], b[1]) > y0 && Math.min(a[1], b[1]) < y1;
}

function routeAround(p0, p3, sa, sb, boxes) {
  const na = NORMALS[sa];
  const nb = NORMALS[sb];
  const s = [p0[0] + na[0] * STUB, p0[1] + na[1] * STUB];
  const e = [p3[0] + nb[0] * STUB, p3[1] + nb[1] * STUB];
  const xs = [p0[0], p3[0], s[0], e[0]];
  const ys = [p0[1], p3[1], s[1], e[1]];
  for (const b of boxes) { xs.push(b[0], b[2]); ys.push(b[1], b[3]); }
  const loX = Math.min(...xs) - STUB;
  const hiX = Math.max(...xs) + STUB;
  const loY = Math.min(...ys) - STUB;
  const hiY = Math.max(...ys) + STUB;
  const mx = (s[0] + e[0]) / 2;
  const my = (s[1] + e[1]) / 2;
  const options = [
    [], [[e[0], s[1]]], [[s[0], e[1]]],
    [[mx, s[1]], [mx, e[1]]], [[s[0], my], [e[0], my]],
    [[s[0], loY], [e[0], loY]], [[s[0], hiY], [e[0], hiY]],
    [[loX, s[1]], [loX, e[1]]], [[hiX, s[1]], [hiX, e[1]]],
  ];
  let best = null;
  let bestCost = Infinity;
  for (const mid of options) {
    const route = cleanRoute([p0, s, ...mid, e, p3]);
    if (!route) continue;
    let cost = 30 * (route.length - 2);
    for (let i = 0; i < route.length - 1; i++) cost += dist(route[i], route[i + 1]);
    for (let i = 1; i < route.length - 2; i++) {
      for (const b of boxes) if (crosses(route[i], route[i + 1], b)) cost += 1000;
    }
    if (cost < bestCost - 1e-6) { best = route; bestCost = cost; }
  }
  return best;
}

function elbow(p0, p3, sa, sb, boxes) {
  const simple = elbowSimple(p0, p3, sa, sb);
  const na = NORMALS[sa];
  const nb = NORMALS[sb];
  const first = step(simple[0], simple[1]);
  const last = step(simple[simple.length - 2], simple[simple.length - 1]);
  if (first[0] === na[0] && first[1] === na[1] && last[0] === -nb[0] && last[1] === -nb[1] && cleanRoute(simple)) return simple;
  return routeAround(p0, p3, sa, sb, boxes || []) || simple;
}

export function bezierPoint(p0, c1, c2, p3, t) {
  const u = 1 - t;
  return [
    u ** 3 * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * p3[0],
    u ** 3 * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * p3[1],
  ];
}

export function polylineMidpoint(points) {
  let total = 0;
  for (let i = 0; i < points.length - 1; i++) total += dist(points[i], points[i + 1]);
  if (total <= 0) return points[0];
  let run = 0;
  for (let i = 0; i < points.length - 1; i++) {
    const seg = dist(points[i], points[i + 1]);
    if (run + seg >= total / 2 && seg > 0) {
      const t = (total / 2 - run) / seg;
      return [points[i][0] + (points[i + 1][0] - points[i][0]) * t, points[i][1] + (points[i + 1][1] - points[i][1]) * t];
    }
    run += seg;
  }
  return points[points.length - 1];
}

function unit(a, b) {
  const d = dist(a, b);
  if (d < 1e-9) return [1, 0];
  return [(b[0] - a[0]) / d, (b[1] - a[1]) / d];
}

function headShape(kind, tip, direction, size) {
  const [ux, uy] = direction;
  const px = -uy;
  const py = ux;
  if (kind === 'inhibit') {
    const half = size * 0.62;
    return [{ kind: 'inhibit', points: [[tip[0] + px * half, tip[1] + py * half], [tip[0] - px * half, tip[1] - py * half]] }, 0];
  }
  if (kind === 'circle') {
    const r = size * 0.32;
    return [{ kind: 'circle', center: [tip[0] - ux * r, tip[1] - uy * r], r }, 2 * r];
  }
  const base = [tip[0] - ux * size, tip[1] - uy * size];
  const half = size * 0.42;
  return [{ kind: 'arrow', points: [tip, [base[0] + px * half, base[1] + py * half], [base[0] - px * half, base[1] - py * half]] }, size * 0.85];
}

function resolveEnd(end, nodes) {
  if (typeof end === 'string') {
    const n = nodes[end];
    if (!n || n.hidden) return [null, null];
    return [n, center(n)];
  }
  if (Array.isArray(end) && end.length === 2) return [null, [Number(end[0]), Number(end[1])]];
  return [null, null];
}

export function edgeGeometry(scene, edge, nodes) {
  if (edge.hidden) return null;
  if (!nodes) { nodes = {}; for (const n of scene.nodes || []) nodes[n.id] = n; }
  const style = scene.style || {};
  const [na, ca] = resolveEnd(edge.from, nodes);
  const [nb, cb] = resolveEnd(edge.to, nodes);
  if (!ca || !cb) return null;
  const width = Number(edge.width || style.edgeWidth || 2);
  const head = edge.head === undefined ? 'arrow' : edge.head;
  const routing = edge.routing || 'straight';
  const gapEnd = GAP + (head === 'inhibit' ? 2 : 0);

  let bez = null;
  let pts;
  if (routing === 'straight' && !edge.fromSide && !edge.toSide) {
    pts = [na ? boundaryPoint(na, cb, GAP) : ca, nb ? boundaryPoint(nb, ca, gapEnd) : cb];
  } else {
    const [saAuto, sbAuto] = autoSides(ca, cb);
    const sa = edge.fromSide || saAuto;
    const sb = edge.toSide || sbAuto;
    const p0 = na ? sideAnchor(na, sa, GAP) : ca;
    const p3 = nb ? sideAnchor(nb, sb, gapEnd) : cb;
    if (routing === 'curve') {
      const span = dist(p0, p3);
      let k = Math.max(30, span * 0.4);
      if (sa === sb) k = Math.min(120, Math.max(46, span * 0.6));
      const n1 = NORMALS[sa];
      const n2 = NORMALS[sb];
      const c1 = [p0[0] + n1[0] * k, p0[1] + n1[1] * k];
      const c2 = [p3[0] + n2[0] * k, p3[1] + n2[1] * k];
      bez = [p0, c1, c2, p3];
      pts = [];
      for (let i = 0; i <= 20; i++) pts.push(bezierPoint(p0, c1, c2, p3, i / 20));
    } else if (routing === 'elbow') {
      const boxes = [na, nb].filter(Boolean).map(visualBox);
      pts = elbow(p0, p3, sa, sb, boxes);
    } else pts = [p0, p3];
  }
  const deduped = [];
  for (const p of pts) if (!deduped.length || dist(deduped[deduped.length - 1], p) > 0.01) deduped.push(p);
  pts = deduped;
  if (pts.length < 2) return null;

  const size = Number(style.arrowSize || 9) + width * 1.5;
  const heads = [];
  const label = bez ? bezierPoint(bez[0], bez[1], bez[2], bez[3], 0.5) : polylineMidpoint(pts);
  const rawPts = pts.map((p) => [...p]);
  pts = pts.map((p) => [...p]);

  const trim = (points, atEnd, amount) => {
    if (amount <= 0) return;
    const i = atEnd ? points.length - 1 : 0;
    const j = atEnd ? points.length - 2 : 1;
    const seg = dist(points[i], points[j]);
    const take = Math.min(amount, seg * 0.9);
    const [ux, uy] = unit(points[j], points[i]);
    points[i] = [points[i][0] - ux * take, points[i][1] - uy * take];
  };

  if (['arrow', 'inhibit', 'circle', 'both'].includes(head)) {
    const kind = head === 'both' ? 'arrow' : head;
    const direction = bez && dist(bez[2], bez[3]) > 1e-6 ? unit(bez[2], bez[3]) : unit(pts[pts.length - 2], pts[pts.length - 1]);
    const [shape, pullRaw] = headShape(kind, pts[pts.length - 1], direction, size);
    heads.push(shape);
    let pull = pullRaw;
    if (bez) {
      if (dist(bez[2], bez[3]) > 1e-6) pull = Math.min(pull, dist(bez[2], bez[3]) * 0.9);
      bez[3] = [bez[3][0] - direction[0] * pull, bez[3][1] - direction[1] * pull];
    }
    trim(pts, true, pull);
  }
  if (head === 'both') {
    const direction = bez && dist(bez[1], bez[0]) > 1e-6 ? unit(bez[1], bez[0]) : unit(pts[1], pts[0]);
    const [shape, pull] = headShape('arrow', pts[0], direction, size);
    heads.push(shape);
    if (bez) bez[0] = [bez[0][0] - direction[0] * pull, bez[0][1] - direction[1] * pull];
    trim(pts, false, pull);
  }

  const d = bez
    ? `M${fmt(bez[0][0])} ${fmt(bez[0][1])} C${fmt(bez[1][0])} ${fmt(bez[1][1])} ${fmt(bez[2][0])} ${fmt(bez[2][1])} ${fmt(bez[3][0])} ${fmt(bez[3][1])}`
    : 'M' + pts.map(([x, y]) => `${fmt(x)} ${fmt(y)}`).join(' L');
  return {
    path: d, points: rawPts, bezier: bez, heads, label, width,
    color: edge.color || style.edgeColor || '#3b4a66',
    dash: Boolean(edge.dash), size,
  };
}

/* ------------------------------------------------------------ hit testing */
export function pointInNode(node, px, py) {
  const [cx, cy] = center(node);
  let x = px;
  let y = py;
  if (node.rotation) {
    const a = (-node.rotation * Math.PI) / 180;
    const dx = px - cx;
    const dy = py - cy;
    x = cx + dx * Math.cos(a) - dy * Math.sin(a);
    y = cy + dx * Math.sin(a) + dy * Math.cos(a);
  }
  if (x < node.x || x > node.x + node.w || y < node.y || y > node.y + node.h) return false;
  if (node.type === 'ellipse') return ((x - cx) / (node.w / 2)) ** 2 + ((y - cy) / (node.h / 2)) ** 2 <= 1;
  const poly = shapePoints(node);
  if (poly) {
    let inside = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, yi] = poly[i];
      const [xj, yj] = poly[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
    }
    return inside;
  }
  return true;
}

export function distanceToEdge(geo, px, py) {
  let best = Infinity;
  const pts = geo.bezier
    ? Array.from({ length: 25 }, (_, i) => bezierPoint(geo.bezier[0], geo.bezier[1], geo.bezier[2], geo.bezier[3], i / 24))
    : geo.points;
  for (let i = 0; i < pts.length - 1; i++) {
    const [ax, ay] = pts[i];
    const [bx, by] = pts[i + 1];
    const dx = bx - ax;
    const dy = by - ay;
    const len2 = dx * dx + dy * dy;
    const t = len2 ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2)) : 0;
    best = Math.min(best, Math.hypot(px - (ax + dx * t), py - (ay + dy * t)));
  }
  return best;
}

export function sceneBounds(scene) {
  let x0 = Infinity;
  let y0 = Infinity;
  let x1 = -Infinity;
  let y1 = -Infinity;
  for (const n of scene.nodes || []) {
    if (n.hidden) continue;
    const b = visualBox(n);
    x0 = Math.min(x0, b[0]); y0 = Math.min(y0, b[1]);
    x1 = Math.max(x1, b[2]); y1 = Math.max(y1, b[3]);
  }
  return Number.isFinite(x0) ? [x0, y0, x1, y1] : null;
}
