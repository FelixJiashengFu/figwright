/* Partitioned SVG layers, incremental node/edge patching, CVD defs, and rAF frame coalescing for the canvas. */

import { EVENTS, emit } from './core/events.js';
import { drawOverlay } from './canvas-overlay.js';
import { getLang, t } from './i18n.js';
import { drawProps, drawLayers, drawConnect, syncPropsCoords, syncLayerSelection } from './panels.js';
import * as S from './scene.js';

const SVG_NS = 'http://www.w3.org/2000/svg';

export function createCanvasLayers(ed, host) {
  ed.svg = document.createElementNS(SVG_NS, 'svg');
  ed.svg.setAttribute('xmlns', SVG_NS);
  ed.svg.setAttribute('role', 'img');
  ed.svg.setAttribute('aria-label', t('draw.canvas'));
  ed.defsLayer = document.createElementNS(SVG_NS, 'defs');
  ed.defsLayer.setAttribute('data-layer', 'defs');
  ed.bgLayer = document.createElementNS(SVG_NS, 'g');
  ed.bgLayer.setAttribute('data-layer', 'background');
  ed.nodesLayer = document.createElementNS(SVG_NS, 'g');
  ed.nodesLayer.setAttribute('data-layer', 'nodes');
  ed.edgesLayer = document.createElementNS(SVG_NS, 'g');
  ed.edgesLayer.setAttribute('data-layer', 'edges');
  ed.overlayLayer = document.createElementNS(SVG_NS, 'g');
  ed.overlayLayer.setAttribute('data-layer', 'overlay');
  ed.svg.append(ed.defsLayer, ed.bgLayer, ed.nodesLayer, ed.edgesLayer, ed.overlayLayer);
  host.append(ed.svg);
}

export function parseSvgElement(ed, markup) {
  if (!markup) return null;
  if (!ed._svgParser) ed._svgParser = document.createElementNS(SVG_NS, 'svg');
  ed._svgParser.innerHTML = markup;
  return ed._svgParser.firstElementChild;
}

export function patchImageNodeEl(existingEl, node, style) {
  if (!existingEl || existingEl.getAttribute('data-type') !== 'image') return false;
  const href = S.safeHref(node.href);
  if (!href) return false;
  const imgEl = existingEl.querySelector('image');
  if (!imgEl || imgEl.getAttribute('href') !== href) return false;
  const { x, y, w, h } = node;
  existingEl.setAttribute('data-id', node.id);
  if (node.rotation) {
    existingEl.setAttribute('transform', `rotate(${S.fmt(node.rotation)} ${S.fmt(x + w / 2)} ${S.fmt(y + h / 2)})`);
  } else {
    existingEl.removeAttribute('transform');
  }
  if (node.opacity !== undefined && node.opacity !== null && node.opacity < 1) {
    existingEl.setAttribute('opacity', String(node.opacity));
  } else {
    existingEl.removeAttribute('opacity');
  }
  imgEl.setAttribute('x', S.fmt(x));
  imgEl.setAttribute('y', S.fmt(y));
  imgEl.setAttribute('width', S.fmt(w));
  imgEl.setAttribute('height', S.fmt(h));
  imgEl.setAttribute('preserveAspectRatio', 'xMidYMid meet');
  const ns = S.nodeStyle(node, style);
  let borderEl = existingEl.querySelector('rect');
  if (ns.stroke !== 'none' && ns.sw > 0) {
    if (!borderEl) {
      borderEl = document.createElementNS(SVG_NS, 'rect');
      existingEl.append(borderEl);
    }
    borderEl.setAttribute('x', S.fmt(x));
    borderEl.setAttribute('y', S.fmt(y));
    borderEl.setAttribute('width', S.fmt(w));
    borderEl.setAttribute('height', S.fmt(h));
    borderEl.setAttribute('fill', 'none');
    borderEl.setAttribute('stroke', ns.stroke);
    borderEl.setAttribute('stroke-width', S.fmt(ns.sw));
  } else if (borderEl) {
    borderEl.remove();
  }
  return true;
}

export function patchNode(ed, id) {
  const sc = ed.scene;
  const style = sc.style || {};
  const node = ed.nodeById[id];
  const existingEl = ed.nodeEls.get(id);
  if (!node || node.hidden || (node.type === 'note' && !ed.showNotes)) {
    if (existingEl) {
      existingEl.remove();
      ed.nodeEls.delete(id);
    }
    return;
  }
  if (node.type === 'image' && existingEl && patchImageNodeEl(existingEl, node, style)) {
    return;
  }
  const markup = S.renderNode(node, style, ed.showNotes);
  if (!markup) {
    if (existingEl) {
      existingEl.remove();
      ed.nodeEls.delete(id);
    }
    return;
  }
  const newEl = parseSvgElement(ed, markup);
  if (!newEl) return;
  if (existingEl) existingEl.replaceWith(newEl);
  else ed.nodesLayer.append(newEl);
  ed.nodeEls.set(id, newEl);
}

export function patchEdge(ed, id) {
  const sc = ed.scene;
  const edge = ed.edgeById[id];
  const existingEl = ed.edgeEls.get(id);
  if (!edge) {
    if (existingEl) {
      existingEl.remove();
      ed.edgeEls.delete(id);
    }
    return;
  }
  const markup = S.renderEdge(sc, edge, ed.visibleNodesById);
  if (!markup) {
    if (existingEl) {
      existingEl.remove();
      ed.edgeEls.delete(id);
    }
    return;
  }
  const newEl = parseSvgElement(ed, markup);
  if (!newEl) return;
  if (existingEl) existingEl.replaceWith(newEl);
  else ed.edgesLayer.append(newEl);
  ed.edgeEls.set(id, newEl);
}

export function patchDirtyNodes(ed, nodeIds) {
  const dirtyEdges = new Set();
  for (const id of nodeIds) {
    patchNode(ed, id);
    const incident = ed.edgesByNode.get(id);
    if (incident) {
      for (const edge of incident) dirtyEdges.add(edge.id);
    }
  }
  for (const edgeId of dirtyEdges) {
    patchEdge(ed, edgeId);
  }
}

export function cvdFilterInner(mode = '', id = 'fw-cvd') {
  if (!mode) return '';
  // Brettel-style approximations, enough to spot a figure that only works in colour.
  const m = {
    deuteranopia: '0.625 0.375 0 0 0  0.7 0.3 0 0 0  0 0.3 0.7 0 0  0 0 0 1 0',
    protanopia: '0.567 0.433 0 0 0  0.558 0.442 0 0 0  0 0.242 0.758 0 0  0 0 0 1 0',
    tritanopia: '0.95 0.05 0 0 0  0 0.433 0.567 0 0  0 0.475 0.525 0 0  0 0 0 1 0',
  }[mode];
  return m ? `<filter id="${id}" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="${m}"/></filter>` : '';
}

export function cvdFilter(mode = '', id = 'fw-cvd') {
  const inner = cvdFilterInner(mode, id);
  return inner ? `<defs>${inner}</defs>` : '';
}

export function syncDefs(ed) {
  if (ed._renderedCvd !== ed.cvd) {
    ed._renderedCvd = ed.cvd;
    ed.defsLayer.innerHTML = cvdFilterInner(ed.cvd);
  }
  ed.svg.style.filter = ed.cvd ? 'url(#fw-cvd)' : '';
}

export function syncBackground(ed) {
  const sc = ed.scene;
  const bg = sc.background;
  ed.svg.style.background = bg && bg !== 'none' ? bg : '#fff';
  const key = bg && bg !== 'none' ? `${bg}|${S.fmt(sc.width)}|${S.fmt(sc.height)}` : '';
  if (ed._renderedBgKey === key) return;
  ed._renderedBgKey = key;
  ed.bgLayer.innerHTML = key
    ? `<rect data-type="background" x="0" y="0" width="${S.fmt(sc.width)}" height="${S.fmt(sc.height)}" fill="${bg}"/>`
    : '';
}

export function syncViewport(ed) {
  const sc = ed.scene;
  ed.wrap.dataset.empty = !sc.nodes.length && !sc.edges.length;
  const figureTitle = sc.title || t('untitled');
  const title = document.getElementById('canvas-title');
  if (title) title.title = title.textContent = figureTitle;
  const nodeCount = (sc.nodes || []).length;
  const edgeCount = (sc.edges || []).length;
  const svgLabel = getLang() === 'zh'
    ? `${t('draw.canvas')}：${figureTitle}（${nodeCount} 个对象，${edgeCount} 条连线）`
    : `${t('draw.canvas')}: ${figureTitle} (objects: ${nodeCount}, connectors: ${edgeCount})`;
  ed.svg.setAttribute('aria-label', svgLabel);
  ed.svg.setAttribute('width', sc.width * ed.zoom);
  ed.svg.setAttribute('height', sc.height * ed.zoom);
  ed.svg.setAttribute('viewBox', `0 0 ${sc.width} ${sc.height}`);
  ed.svg.setAttribute('font-family', (sc.style && sc.style.fontFamily) || 'Arial, sans-serif');
  ed.svg.style.transform = `translate(${ed.pan.x}px, ${ed.pan.y}px)`;
  const sizeLabel = document.getElementById('size-label');
  if (sizeLabel) sizeLabel.textContent = `${Math.round(sc.width)} × ${Math.round(sc.height)} px`;
  const zoomLabel = document.getElementById('zoom-label');
  if (zoomLabel) zoomLabel.textContent = `${Math.round(ed.zoom * 100)}%`;
  drawConnect(ed);
}

export function syncOverlay(ed) {
  ed.overlayLayer.innerHTML = drawOverlay(ed);
  const selCount = document.getElementById('sel-count');
  if (selCount) selCount.textContent = ed.selection.size ? `${ed.selection.size}` : '';
}

export function reconcileFull(ed) {
  const sc = ed.scene;
  ed.rebuildIndices();
  if (ed.connectFrom && !ed.nodeById[ed.connectFrom.node]) ed.connectFrom = null;
  if (ed.currentTheme !== sc.style.theme) {
    ed.currentTheme = sc.style.theme;
    emit(EVENTS.THEME, ed.currentTheme);
  }
  ed.wrap.dataset.empty = !sc.nodes.length && !sc.edges.length;
  const title = document.getElementById('canvas-title');
  if (title) title.title = title.textContent = sc.title || t('untitled');
  syncViewport(ed);
  syncDefs(ed);
  syncBackground(ed);

  const style = sc.style || {};
  const nextNodeIds = new Set();
  const orderedNodes = [];
  for (const node of sc.nodes || []) {
    if (node.hidden || (node.type === 'note' && !ed.showNotes)) continue;
    const existingEl = ed.nodeEls.get(node.id);
    if (node.type === 'image' && existingEl && patchImageNodeEl(existingEl, node, style)) {
      nextNodeIds.add(node.id);
      orderedNodes.push(existingEl);
      continue;
    }
    const markup = S.renderNode(node, style, ed.showNotes);
    if (!markup) continue;
    const newEl = parseSvgElement(ed, markup);
    if (!newEl) continue;
    if (existingEl) existingEl.replaceWith(newEl);
    ed.nodeEls.set(node.id, newEl);
    nextNodeIds.add(node.id);
    orderedNodes.push(newEl);
  }
  for (const [id, el] of ed.nodeEls) {
    if (!nextNodeIds.has(id)) {
      el.remove();
      ed.nodeEls.delete(id);
    }
  }
  let cursor = ed.nodesLayer.firstElementChild;
  for (const el of orderedNodes) {
    if (el === cursor) cursor = cursor.nextElementSibling;
    else ed.nodesLayer.insertBefore(el, cursor);
  }
  while (cursor) {
    const next = cursor.nextElementSibling;
    cursor.remove();
    cursor = next;
  }

  const nextEdgeIds = new Set();
  const orderedEdges = [];
  for (const edge of sc.edges || []) {
    const markup = S.renderEdge(sc, edge, ed.visibleNodesById);
    if (!markup) continue;
    const existingEl = ed.edgeEls.get(edge.id);
    const newEl = parseSvgElement(ed, markup);
    if (!newEl) continue;
    if (existingEl) existingEl.replaceWith(newEl);
    ed.edgeEls.set(edge.id, newEl);
    nextEdgeIds.add(edge.id);
    orderedEdges.push(newEl);
  }
  for (const [id, el] of ed.edgeEls) {
    if (!nextEdgeIds.has(id)) {
      el.remove();
      ed.edgeEls.delete(id);
    }
  }
  cursor = ed.edgesLayer.firstElementChild;
  for (const el of orderedEdges) {
    if (el === cursor) cursor = cursor.nextElementSibling;
    else ed.edgesLayer.insertBefore(el, cursor);
  }
  while (cursor) {
    const next = cursor.nextElementSibling;
    cursor.remove();
    cursor = next;
  }

  syncOverlay(ed);
}

export function queueDirty(ed, flags) {
  if (!ed._pendingFlags) ed._pendingFlags = {};
  const p = ed._pendingFlags;
  if (flags.full) { p.full = true; return; }
  if (flags.defs) p.defs = true;
  if (flags.background) p.background = true;
  if (flags.viewport) p.viewport = true;
  if (flags.overlay) p.overlay = true;
  if (flags.props) p.props = true;
  if (flags.propsCoords) p.propsCoords = true;
  if (flags.layers) p.layers = true;
  if (flags.layersSelection) p.layersSelection = true;
  if (flags.dirtyNodes) {
    if (!p.dirtyNodes) p.dirtyNodes = new Set();
    for (const id of flags.dirtyNodes) p.dirtyNodes.add(id);
  }
}

export function scheduleFrame(ed, flags) {
  if (flags) queueDirty(ed, flags);
  if (ed._rafId !== null) return;
  const raf = typeof requestAnimationFrame === 'function' ? requestAnimationFrame : (fn) => setTimeout(fn, 0);
  ed._rafId = raf(() => flushFrame(ed));
}

export function cancelFrame(ed) {
  if (ed._rafId !== null) {
    const caf = typeof cancelAnimationFrame === 'function' ? cancelAnimationFrame : clearTimeout;
    caf(ed._rafId);
    ed._rafId = null;
  }
  ed._pendingFlags = null;
  ed._pendingPointer = null;
  ed._pendingWheel = null;
}

export function flushFrame(ed) {
  ed._rafId = null;
  if (ed._pendingWheel) {
    const w = ed._pendingWheel;
    ed._pendingWheel = null;
    ed.setZoom(ed.zoom * w.factor, w.cx, w.cy);
  }
  if (ed._pendingPointer) {
    const ptr = ed._pendingPointer;
    ed._pendingPointer = null;
    if (ptr.kind === 'connect-hover') {
      if (!ed.drag && ed.tool === 'connect') {
        const [x, y] = ed.toScene(ptr.clientX, ptr.clientY);
        const node = ed.pick(x, y, { includeEdges: false });
        if (node !== ed.hover) {
          ed.hover = node;
          queueDirty(ed, { overlay: true });
        }
      }
    } else if (ptr.kind === 'connect-drag') {
      if (ed.drag && ed.drag.kind === 'connect') {
        const [x, y] = ed.toScene(ptr.clientX, ptr.clientY);
        ed.drag.to = [x, y];
        ed.hover = ed.pick(x, y, { includeEdges: false });
        queueDirty(ed, { overlay: true });
      }
    }
  }
  if (ed._pendingFlags) {
    const flags = ed._pendingFlags;
    ed._pendingFlags = null;
    render(ed, flags);
  }
}

export function render(ed, flags) {
  if (!ed.scene) return;
  if (!flags || flags.full) {
    cancelFrame(ed);
    reconcileFull(ed);
    drawProps(ed);
    drawLayers(ed);
    return;
  }
  if (flags.defs) syncDefs(ed);
  if (flags.background) syncBackground(ed);
  if (flags.viewport) syncViewport(ed);
  if (flags.dirtyNodes) {
    const ids = flags.dirtyNodes instanceof Set ? flags.dirtyNodes : new Set(flags.dirtyNodes);
    if (ids.size) patchDirtyNodes(ed, ids);
  }
  if (flags.overlay) syncOverlay(ed);
  if (flags.props) drawProps(ed);
  else if (flags.propsCoords) syncPropsCoords(ed);
  if (flags.layers) drawLayers(ed);
  else if (flags.layersSelection) syncLayerSelection(ed);
}
