/* What the canvas draws over the figure, in scene units: selection outlines, handles, connection ports and the marquee. */

import * as S from './scene.js';

const HANDLES = [['nw', 0, 0], ['n', 0.5, 0], ['ne', 1, 0], ['e', 1, 0.5], ['se', 1, 1], ['s', 0.5, 1], ['sw', 0, 1], ['w', 0, 0.5]];
const ROTATE_GAP = 22;

/** Where the rotate handle can be: above the object, below it, or just inside its top edge. */
const ROTATE_SPOTS = [(n, gap) => n.y - gap, (n, gap) => n.y + n.h + gap, (n, gap) => n.y + gap];

/** The first of those places on the paper. Nothing past the edge of the paper is drawn, handles included. */
export function rotateSpot(scene, node, zoom) {
  const [cx, cy] = S.center(node);
  const turn = ((node.rotation || 0) * Math.PI) / 180;
  const r = 5 / zoom;
  const fits = (spot) => {
    const along = spot(node, ROTATE_GAP / zoom) - cy;
    const [x, y] = [cx - along * Math.sin(turn), cy + along * Math.cos(turn)];
    return x >= r && y >= r && x <= scene.width - r && y <= scene.height - r;
  };
  return Math.max(0, ROTATE_SPOTS.findIndex(fits));
}

const turned = (node) => (node.rotation ? ` transform="rotate(${node.rotation} ${node.x + node.w / 2} ${node.y + node.h / 2})"` : '');

function handles(ed, node, k) {
  const parts = [`<g${turned(node)}>`];
  const r = 4 * k;
  const hitSize = 24 * k;
  const halfHit = 12 * k;
  const inwardW = Math.min(halfHit, Math.max(r, node.w * 0.25));
  const inwardH = Math.min(halfHit, Math.max(r, node.h * 0.25));
  // While it is being dragged the handle keeps its side of the object.
  const spot = ed.drag?.kind === 'rotate' ? ed.drag.spot : rotateSpot(ed.scene, node, ed.zoom);
  const rotX = node.x + node.w / 2;
  const rotY = ROTATE_SPOTS[spot](node, ROTATE_GAP * k);
  for (const [kind, fx, fy] of HANDLES) {
    const hx = node.x + node.w * fx;
    const hy = node.y + node.h * fy;
    const hitX = fx === 0 ? hx + inwardW - hitSize : (fx === 1 ? hx - inwardW : hx - halfHit);
    const hitY = fy === 0 ? hy + inwardH - hitSize : (fy === 1 ? hy - inwardH : hy - halfHit);
    parts.push(`<rect class="handle-hit ${kind}" data-handle="${kind}" x="${hitX}" y="${hitY}" width="${hitSize}" height="${hitSize}"/>`);
  }
  parts.push(`<circle class="handle-hit rot" data-handle="rotate" cx="${rotX}" cy="${rotY}" r="${halfHit}"/>`);
  for (const [kind, fx, fy] of HANDLES) {
    parts.push(`<rect class="handle ${kind}" data-handle="${kind}" x="${node.x + node.w * fx - r}" y="${node.y + node.h * fy - r}" width="${2 * r}" height="${2 * r}" rx="${r * 0.4}" stroke-width="${1.5 * k}"/>`);
  }
  parts.push(`<circle class="handle rot" data-handle="rotate" cx="${rotX}" cy="${rotY}" r="${r}" stroke-width="${1.5 * k}"/>`, '</g>');
  return parts;
}

function ports(ed, k) {
  const parts = [];
  const ids = new Set([ed.hover, ed.connectFrom?.node, ...ed.selection]);
  for (const id of ids) {
    const node = ed.nodeById[id];
    if (!node || node.hidden) continue;
    for (const side of ['top', 'right', 'bottom', 'left']) {
      const [px, py] = S.sideAnchor(node, side, 0);
      const active = (ed.drag && ed.drag.node === node.id && ed.drag.side === side)
        || (ed.connectFrom && ed.connectFrom.node === node.id && ed.connectFrom.side === side);
      parts.push(`<circle class="port-hit" data-port="${side}" data-node="${node.id}" cx="${px}" cy="${py}" r="${12 * k}"/>`);
      parts.push(`<circle class="port${active ? ' on' : ''}" data-port="${side}" data-node="${node.id}" cx="${px}" cy="${py}" r="${5 * k}" stroke-width="${1.5 * k}"/>`);
    }
  }
  return parts;
}

export function drawOverlay(ed) {
  const parts = [];
  const k = 1 / ed.zoom;
  for (const id of ed.selection) {
    const node = ed.nodeById[id];
    if (node) {
      parts.push(`<rect class="outline" x="${node.x}" y="${node.y}" width="${node.w}" height="${node.h}" stroke-width="${1.5 * k}"${turned(node)}/>`);
      continue;
    }
    const edge = ed.edgeById[id];
    const g = edge && S.edgeGeometry(ed.scene, edge, ed.nodeById);
    if (g) parts.push(`<path class="outline" d="${g.path}" stroke-width="${Math.max(3, g.width + 3) * k}" stroke-opacity="0.35" fill="none"/>`);
  }
  if (ed.selection.size === 1) {
    const node = ed.nodeById[[...ed.selection][0]];
    if (node && !node.locked && !node.hidden) parts.push(...handles(ed, node, k));
  }
  if (ed.tool === 'connect') parts.push(...ports(ed, k));
  if (ed.drag && ed.drag.kind === 'marquee') {
    const { x0, y0, x1, y1 } = ed.drag;
    parts.push(`<rect class="marquee-rect" x="${Math.min(x0, x1)}" y="${Math.min(y0, y1)}" width="${Math.abs(x1 - x0)}" height="${Math.abs(y1 - y0)}" stroke-width="${k}"/>`);
  }
  if (ed.drag && ed.drag.kind === 'connect' && ed.drag.to) {
    const [ax, ay] = ed.drag.from;
    parts.push(`<path class="outline" d="M${ax} ${ay} L${ed.drag.to[0]} ${ed.drag.to[1]}" stroke-width="${2 * k}" stroke-dasharray="${6 * k} ${4 * k}"/>`);
  }
  return parts.join('');
}
