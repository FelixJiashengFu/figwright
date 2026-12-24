/* The canvas: an infinite surface you can pan, zoom, select on, drag, resize,
 * rotate, connect and type into. Every change goes through commit(), which
 * redraws, refreshes the panels and pushes an undo step.
 */

import { api } from './core/api.js';
import { announce, status } from './core/dom.js';
import { EVENTS, emit, on } from './core/events.js';
import { state } from './core/state.js';
import { themeById } from './styles.js';
import { getLang, t } from './i18n.js';
import * as S from './scene.js';
import { say } from './notes.js';
import { drawProps, drawLayers, drawConnect, setupConnect, syncPropsCoords, syncLayerSelection } from './panels.js';
import { importFigure } from './projects.js';

const SVG_NS = 'http://www.w3.org/2000/svg';
const HANDLES = [['nw', 0, 0], ['n', 0.5, 0], ['ne', 1, 0], ['e', 1, 0.5], ['se', 1, 1], ['s', 0.5, 1], ['sw', 0, 1], ['w', 0, 0.5]];
const MIN_SIZE = 12;

const uid = (prefix, taken) => {
  let i = 1;
  while (taken.has(`${prefix}${i}`)) i++;
  return `${prefix}${i}`;
};

export class Editor {
  constructor(host, wrap) {
    this.host = host;
    this.wrap = wrap;
    this.scene = null;
    this.selection = new Set();
    this.tool = 'select';
    this.zoom = 1;
    this.pan = { x: 0, y: 0 };
    this.showNotes = true;
    this.cvd = '';
    this.undoStack = [];
    this.redoStack = [];
    this.revision = 0;
    this.nextRevision = 1;
    this.savedRevision = 0;
    this.checkSequence = 0;
    this.needsFit = false;
    this.drag = null;
    this.connectFrom = null;
    this.nodeEls = new Map();
    this.edgeEls = new Map();
    this.nodeById = Object.create(null);
    this.visibleNodesById = Object.create(null);
    this.edgeById = Object.create(null);
    this.edgesByNode = new Map();
    this._renderedCvd = null;
    this._renderedBgKey = null;
    this._svgParser = null;
    this._rafId = null;
    this._pendingFlags = null;
    this._pendingPointer = null;
    this._pendingWheel = null;
    this.svg = document.createElementNS(SVG_NS, 'svg');
    this.svg.setAttribute('xmlns', SVG_NS);
    this.svg.setAttribute('role', 'img');
    this.svg.setAttribute('aria-label', t('draw.canvas'));
    this.defsLayer = document.createElementNS(SVG_NS, 'defs');
    this.defsLayer.setAttribute('data-layer', 'defs');
    this.bgLayer = document.createElementNS(SVG_NS, 'g');
    this.bgLayer.setAttribute('data-layer', 'background');
    this.nodesLayer = document.createElementNS(SVG_NS, 'g');
    this.nodesLayer.setAttribute('data-layer', 'nodes');
    this.edgesLayer = document.createElementNS(SVG_NS, 'g');
    this.edgesLayer.setAttribute('data-layer', 'edges');
    this.overlayLayer = document.createElementNS(SVG_NS, 'g');
    this.overlayLayer.setAttribute('data-layer', 'overlay');
    this.svg.append(this.defsLayer, this.bgLayer, this.nodesLayer, this.edgesLayer, this.overlayLayer);
    host.append(this.svg);
    this.bind();
  }

  /* ------------------------------------------------------------ lifecycle */
  blank() {
    const theme = themeById(state.config.house_style?.theme || this.scene?.style.theme || state.meta.default_theme);
    this.load({
      version: 1, kind: 'illustration', title: '', width: 960, height: 600, background: theme.bg,
      style: structuredClone(theme.style),
      nodes: [], edges: [], meta: {},
    }, { silent: true });
  }

  load(scene, opts = {}) {
    if (!opts.keepSelection) this.selection.clear();
    this.connectFrom = null;
    if (opts.silent || opts.fresh) {
      this.undoStack.length = 0;
      this.redoStack.length = 0;
    } else if (this.scene) {
      this.pushUndo(this.snapshot());
    }
    this.scene = scene;
    this.rebuildIndices();
    this.revision = this.nextRevision++;
    if (opts.silent) this.markSaved();
    for (const id of [...this.selection]) if (!this.byId(id)) this.selection.delete(id);
    this.fit(opts.keepSelection ? null : undefined);
    this.render();
    if (opts.notes && opts.notes.length) status(opts.notes.map(say).join('  ·  '));
    this.setIssues(opts.issues || []);
    this.checkLater(!opts.issues);
    emit(EVENTS.SCENE_LOADED);
  }

  get dirty() { return this.revision !== this.savedRevision; }

  markSaved(revision = this.revision) { this.savedRevision = revision; }

  isCurrent(revision) {
    return this.revision === revision && !this.drag && !document.activeElement?.closest('#editing');
  }

  rebuildIndices() {
    const sc = this.scene;
    const nodeById = Object.create(null);
    const visibleNodesById = Object.create(null);
    const edgeById = Object.create(null);
    const edgesByNode = new Map();
    if (sc) {
      for (const n of sc.nodes || []) {
        nodeById[n.id] = n;
        if (this.showNotes || n.type !== 'note') visibleNodesById[n.id] = n;
      }
      for (const e of sc.edges || []) {
        edgeById[e.id] = e;
        if (typeof e.from === 'string') {
          let set = edgesByNode.get(e.from);
          if (!set) { set = new Set(); edgesByNode.set(e.from, set); }
          set.add(e);
        }
        if (typeof e.to === 'string') {
          let set = edgesByNode.get(e.to);
          if (!set) { set = new Set(); edgesByNode.set(e.to, set); }
          set.add(e);
        }
      }
    }
    this.nodeById = nodeById;
    this.visibleNodesById = visibleNodesById;
    this.edgeById = edgeById;
    this.edgesByNode = edgesByNode;
  }

  byId(id) {
    return this.nodeById[id] || this.edgeById[id] || null;
  }

  isEdge(id) { return Boolean(this.edgeById[id]); }

  snapshot() { return { scene: JSON.stringify(this.scene), revision: this.revision }; }

  pushUndo(before) {
    this.undoStack.push(before);
    if (this.undoStack.length > 80) this.undoStack.shift();
    this.redoStack.length = 0;
  }

  commit(label, renderOpts) {
    this.revision = this.nextRevision++;
    this.render(renderOpts);
    this.checkLater();
    if (label) status(label);
  }

  change(fn, label, renderOpts) {
    const before = this.snapshot();
    fn();
    this.finishChange(before, label, renderOpts);
  }

  finishChange(before, label, renderOpts) {
    if (before.scene === JSON.stringify(this.scene)) return;
    this.pushUndo(before);
    this.commit(label, renderOpts);
  }

  applyHistory(from, to) {
    if (!from.length) return;
    to.push(this.snapshot());
    const previous = from.pop();
    this.scene = JSON.parse(previous.scene);
    this.rebuildIndices();
    this.revision = previous.revision;
    this.selection.clear();
    this.connectFrom = null;
    this.render();
    this.checkLater();
  }

  undo() { this.applyHistory(this.undoStack, this.redoStack); }

  redo() { this.applyHistory(this.redoStack, this.undoStack); }

  /* ------------------------------------------------------------ rendering */
  parseSvgElement(markup) {
    if (!markup) return null;
    if (!this._svgParser) this._svgParser = document.createElementNS(SVG_NS, 'svg');
    this._svgParser.innerHTML = markup;
    return this._svgParser.firstElementChild;
  }

  patchImageNodeEl(existingEl, node, style) {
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

  patchNode(id) {
    const sc = this.scene;
    const style = sc.style || {};
    const node = this.nodeById[id];
    const existingEl = this.nodeEls.get(id);
    if (!node || node.hidden || (node.type === 'note' && !this.showNotes)) {
      if (existingEl) {
        existingEl.remove();
        this.nodeEls.delete(id);
      }
      return;
    }
    if (node.type === 'image' && existingEl && this.patchImageNodeEl(existingEl, node, style)) {
      return;
    }
    const markup = S.renderNode(node, style, this.showNotes);
    if (!markup) {
      if (existingEl) {
        existingEl.remove();
        this.nodeEls.delete(id);
      }
      return;
    }
    const newEl = this.parseSvgElement(markup);
    if (!newEl) return;
    if (existingEl) existingEl.replaceWith(newEl);
    else this.nodesLayer.append(newEl);
    this.nodeEls.set(id, newEl);
  }

  patchEdge(id) {
    const sc = this.scene;
    const edge = this.edgeById[id];
    const existingEl = this.edgeEls.get(id);
    if (!edge) {
      if (existingEl) {
        existingEl.remove();
        this.edgeEls.delete(id);
      }
      return;
    }
    const markup = S.renderEdge(sc, edge, this.visibleNodesById);
    if (!markup) {
      if (existingEl) {
        existingEl.remove();
        this.edgeEls.delete(id);
      }
      return;
    }
    const newEl = this.parseSvgElement(markup);
    if (!newEl) return;
    if (existingEl) existingEl.replaceWith(newEl);
    else this.edgesLayer.append(newEl);
    this.edgeEls.set(id, newEl);
  }

  patchDirtyNodes(nodeIds) {
    const dirtyEdges = new Set();
    for (const id of nodeIds) {
      this.patchNode(id);
      const incident = this.edgesByNode.get(id);
      if (incident) {
        for (const edge of incident) dirtyEdges.add(edge.id);
      }
    }
    for (const edgeId of dirtyEdges) {
      this.patchEdge(edgeId);
    }
  }

  syncDefs() {
    if (this._renderedCvd !== this.cvd) {
      this._renderedCvd = this.cvd;
      this.defsLayer.innerHTML = this.cvdFilterInner();
    }
    this.svg.style.filter = this.cvd ? 'url(#fw-cvd)' : '';
  }

  syncBackground() {
    const sc = this.scene;
    const bg = sc.background;
    this.svg.style.background = bg && bg !== 'none' ? bg : '#fff';
    const key = bg && bg !== 'none' ? `${bg}|${S.fmt(sc.width)}|${S.fmt(sc.height)}` : '';
    if (this._renderedBgKey === key) return;
    this._renderedBgKey = key;
    this.bgLayer.innerHTML = key
      ? `<rect data-type="background" x="0" y="0" width="${S.fmt(sc.width)}" height="${S.fmt(sc.height)}" fill="${bg}"/>`
      : '';
  }

  syncViewport() {
    const sc = this.scene;
    this.wrap.dataset.empty = !sc.nodes.length && !sc.edges.length;
    const figureTitle = sc.title || t('untitled');
    const title = document.getElementById('canvas-title');
    if (title) title.title = title.textContent = figureTitle;
    const nodeCount = (sc.nodes || []).length;
    const edgeCount = (sc.edges || []).length;
    const svgLabel = getLang() === 'zh'
      ? `${t('draw.canvas')}：${figureTitle}（${nodeCount} 个元素，${edgeCount} 条连线）`
      : `${t('draw.canvas')}: ${figureTitle} (${nodeCount} elements, ${edgeCount} connectors)`;
    this.svg.setAttribute('aria-label', svgLabel);
    this.svg.setAttribute('width', sc.width * this.zoom);
    this.svg.setAttribute('height', sc.height * this.zoom);
    this.svg.setAttribute('viewBox', `0 0 ${sc.width} ${sc.height}`);
    this.svg.setAttribute('font-family', (sc.style && sc.style.fontFamily) || 'Arial, sans-serif');
    this.svg.style.transform = `translate(${this.pan.x}px, ${this.pan.y}px)`;
    const sizeLabel = document.getElementById('size-label');
    if (sizeLabel) sizeLabel.textContent = `${Math.round(sc.width)} × ${Math.round(sc.height)} px`;
    const zoomLabel = document.getElementById('zoom-label');
    if (zoomLabel) zoomLabel.textContent = `${Math.round(this.zoom * 100)}%`;
    drawConnect(this);
  }

  syncOverlay() {
    this.overlayLayer.innerHTML = this.overlay();
    const selCount = document.getElementById('sel-count');
    if (selCount) selCount.textContent = this.selection.size ? `${this.selection.size}` : '';
  }

  reconcileFull() {
    const sc = this.scene;
    this.rebuildIndices();
    if (this.connectFrom && !this.nodeById[this.connectFrom.node]) this.connectFrom = null;
    if (this.currentTheme !== sc.style.theme) {
      this.currentTheme = sc.style.theme;
      emit(EVENTS.THEME, this.currentTheme);
    }
    this.wrap.dataset.empty = !sc.nodes.length && !sc.edges.length;
    const title = document.getElementById('canvas-title');
    if (title) title.title = title.textContent = sc.title || t('untitled');
    this.syncViewport();
    this.syncDefs();
    this.syncBackground();

    const style = sc.style || {};
    const nextNodeIds = new Set();
    const orderedNodes = [];
    for (const node of sc.nodes || []) {
      if (node.hidden || (node.type === 'note' && !this.showNotes)) continue;
      const existingEl = this.nodeEls.get(node.id);
      if (node.type === 'image' && existingEl && this.patchImageNodeEl(existingEl, node, style)) {
        nextNodeIds.add(node.id);
        orderedNodes.push(existingEl);
        continue;
      }
      const markup = S.renderNode(node, style, this.showNotes);
      if (!markup) continue;
      const newEl = this.parseSvgElement(markup);
      if (!newEl) continue;
      if (existingEl) existingEl.replaceWith(newEl);
      this.nodeEls.set(node.id, newEl);
      nextNodeIds.add(node.id);
      orderedNodes.push(newEl);
    }
    for (const [id, el] of this.nodeEls) {
      if (!nextNodeIds.has(id)) {
        el.remove();
        this.nodeEls.delete(id);
      }
    }
    let cursor = this.nodesLayer.firstElementChild;
    for (const el of orderedNodes) {
      if (el === cursor) cursor = cursor.nextElementSibling;
      else this.nodesLayer.insertBefore(el, cursor);
    }
    while (cursor) {
      const next = cursor.nextElementSibling;
      cursor.remove();
      cursor = next;
    }

    const nextEdgeIds = new Set();
    const orderedEdges = [];
    for (const edge of sc.edges || []) {
      const markup = S.renderEdge(sc, edge, this.visibleNodesById);
      if (!markup) continue;
      const existingEl = this.edgeEls.get(edge.id);
      const newEl = this.parseSvgElement(markup);
      if (!newEl) continue;
      if (existingEl) existingEl.replaceWith(newEl);
      this.edgeEls.set(edge.id, newEl);
      nextEdgeIds.add(edge.id);
      orderedEdges.push(newEl);
    }
    for (const [id, el] of this.edgeEls) {
      if (!nextEdgeIds.has(id)) {
        el.remove();
        this.edgeEls.delete(id);
      }
    }
    cursor = this.edgesLayer.firstElementChild;
    for (const el of orderedEdges) {
      if (el === cursor) cursor = cursor.nextElementSibling;
      else this.edgesLayer.insertBefore(el, cursor);
    }
    while (cursor) {
      const next = cursor.nextElementSibling;
      cursor.remove();
      cursor = next;
    }

    this.syncOverlay();
  }

  queueDirty(flags) {
    if (!this._pendingFlags) this._pendingFlags = {};
    const p = this._pendingFlags;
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

  scheduleFrame(flags) {
    if (flags) this.queueDirty(flags);
    if (this._rafId !== null) return;
    const raf = typeof requestAnimationFrame === 'function' ? requestAnimationFrame : (fn) => setTimeout(fn, 0);
    this._rafId = raf(() => this.flushFrame());
  }

  cancelFrame() {
    if (this._rafId !== null) {
      const caf = typeof cancelAnimationFrame === 'function' ? cancelAnimationFrame : clearTimeout;
      caf(this._rafId);
      this._rafId = null;
    }
    this._pendingFlags = null;
    this._pendingPointer = null;
    this._pendingWheel = null;
  }

  flushFrame() {
    this._rafId = null;
    if (this._pendingWheel) {
      const w = this._pendingWheel;
      this._pendingWheel = null;
      this.setZoom(this.zoom * w.factor, w.cx, w.cy);
    }
    if (this._pendingPointer) {
      const ptr = this._pendingPointer;
      this._pendingPointer = null;
      if (ptr.kind === 'connect-hover') {
        if (!this.drag && this.tool === 'connect') {
          const [x, y] = this.toScene(ptr.clientX, ptr.clientY);
          const node = this.pick(x, y, { includeEdges: false });
          if (node !== this.hover) {
            this.hover = node;
            this.queueDirty({ overlay: true });
          }
        }
      } else if (ptr.kind === 'connect-drag') {
        if (this.drag && this.drag.kind === 'connect') {
          const [x, y] = this.toScene(ptr.clientX, ptr.clientY);
          this.drag.to = [x, y];
          this.hover = this.pick(x, y, { includeEdges: false });
          this.queueDirty({ overlay: true });
        }
      }
    }
    if (this._pendingFlags) {
      const flags = this._pendingFlags;
      this._pendingFlags = null;
      this.render(flags);
    }
  }

  render(flags) {
    if (!this.scene) return;
    if (!flags || flags.full) {
      this.cancelFrame();
      this.reconcileFull();
      drawProps(this);
      drawLayers(this);
      return;
    }
    if (flags.defs) this.syncDefs();
    if (flags.background) this.syncBackground();
    if (flags.viewport) this.syncViewport();
    if (flags.dirtyNodes) {
      const ids = flags.dirtyNodes instanceof Set ? flags.dirtyNodes : new Set(flags.dirtyNodes);
      if (ids.size) this.patchDirtyNodes(ids);
    }
    if (flags.overlay) this.syncOverlay();
    if (flags.props) drawProps(this);
    else if (flags.propsCoords) syncPropsCoords(this);
    if (flags.layers) drawLayers(this);
    else if (flags.layersSelection) syncLayerSelection(this);
  }

  cvdFilterInner(mode = this.cvd, id = 'fw-cvd') {
    if (!mode) return '';
    // Brettel-style approximations, enough to spot a figure that only works in colour.
    const m = {
      deuteranopia: '0.625 0.375 0 0 0  0.7 0.3 0 0 0  0 0.3 0.7 0 0  0 0 0 1 0',
      protanopia: '0.567 0.433 0 0 0  0.558 0.442 0 0 0  0 0.242 0.758 0 0  0 0 0 1 0',
      tritanopia: '0.95 0.05 0 0 0  0 0.433 0.567 0 0  0 0.475 0.525 0 0  0 0 0 1 0',
    }[mode];
    return m ? `<filter id="${id}" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="${m}"/></filter>` : '';
  }

  cvdFilter(mode = this.cvd, id = 'fw-cvd') {
    const inner = this.cvdFilterInner(mode, id);
    return inner ? `<defs>${inner}</defs>` : '';
  }

  /** Selection outlines, resize handles and connection ports, drawn in scene units. */
  overlay() {
    const parts = [];
    const k = 1 / this.zoom;
    for (const id of this.selection) {
      const node = this.nodeById[id];
      if (node) {
        const rot = node.rotation ? ` transform="rotate(${node.rotation} ${node.x + node.w / 2} ${node.y + node.h / 2})"` : '';
        parts.push(`<rect class="outline" x="${node.x}" y="${node.y}" width="${node.w}" height="${node.h}" stroke-width="${1.5 * k}"${rot}/>`);
        continue;
      }
      const edge = this.edgeById[id];
      if (edge) {
        const g = S.edgeGeometry(this.scene, edge, this.nodeById);
        if (g) parts.push(`<path class="outline" d="${g.path}" stroke-width="${Math.max(3, g.width + 3) * k}" stroke-opacity="0.35" fill="none"/>`);
      }
    }
    if (this.selection.size === 1) {
      const node = this.nodeById[[...this.selection][0]];
      if (node && !node.locked && !node.hidden) {
        const r = 4 * k;
        const hitSize = 24 * k;
        const halfHit = 12 * k;
        const inwardW = Math.min(halfHit, Math.max(r, node.w * 0.25));
        const inwardH = Math.min(halfHit, Math.max(r, node.h * 0.25));
        const rotX = node.x + node.w / 2;
        const rotY = node.y - 22 * k;
        const rot = node.rotation ? ` transform="rotate(${node.rotation} ${node.x + node.w / 2} ${node.y + node.h / 2})"` : '';
        parts.push(`<g${rot}>`);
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
        parts.push(`<circle class="handle rot" data-handle="rotate" cx="${rotX}" cy="${rotY}" r="${r}" stroke-width="${1.5 * k}"/>`);
        parts.push('</g>');
      }
    }
    if (this.tool === 'connect') {
      const portIds = new Set();
      if (this.hover) portIds.add(this.hover);
      if (this.connectFrom?.node) portIds.add(this.connectFrom.node);
      for (const id of this.selection) {
        if (!this.isEdge(id)) portIds.add(id);
      }
      const portR = 5 * k;
      const portHitR = 12 * k;
      for (const id of portIds) {
        const node = this.nodeById[id];
        if (!node || node.hidden) continue;
        for (const side of ['top', 'right', 'bottom', 'left']) {
          const [px, py] = S.sideAnchor(node, side, 0);
          const active = (this.drag && this.drag.node === node.id && this.drag.side === side)
            || (this.connectFrom && this.connectFrom.node === node.id && this.connectFrom.side === side);
          parts.push(`<circle class="port-hit" data-port="${side}" data-node="${node.id}" cx="${px}" cy="${py}" r="${portHitR}"/>`);
          parts.push(`<circle class="port${active ? ' on' : ''}" data-port="${side}" data-node="${node.id}" cx="${px}" cy="${py}" r="${portR}" stroke-width="${1.5 * k}"/>`);
        }
      }
    }
    if (this.drag && this.drag.kind === 'marquee') {
      const { x0, y0, x1, y1 } = this.drag;
      parts.push(`<rect class="marquee-rect" x="${Math.min(x0, x1)}" y="${Math.min(y0, y1)}" width="${Math.abs(x1 - x0)}" height="${Math.abs(y1 - y0)}" stroke-width="${k}"/>`);
    }
    if (this.drag && this.drag.kind === 'connect' && this.drag.to) {
      const [ax, ay] = this.drag.from;
      parts.push(`<path class="outline" d="M${ax} ${ay} L${this.drag.to[0]} ${this.drag.to[1]}" stroke-width="${2 * k}" stroke-dasharray="${6 * k} ${4 * k}"/>`);
    }
    return parts.join('');
  }

  /* ---------------------------------------------------------------- view */
  fit(force) {
    if (force === null) return;
    const box = this.wrap.getBoundingClientRect();
    this.needsFit = !box.width || !box.height;
    if (this.needsFit) return;
    const pad = 36;
    this.zoom = Math.max(0.1, Math.min(2.4, Math.min((box.width - pad * 2) / this.scene.width, (box.height - pad * 2) / this.scene.height)));
    this.pan = {
      x: Math.max(pad / 2, (box.width - this.scene.width * this.zoom) / 2),
      y: Math.max(pad / 2, (box.height - this.scene.height * this.zoom) / 2),
    };
  }

  setZoom(z, cx, cy) {
    const box = this.wrap.getBoundingClientRect();
    const px = cx === undefined ? box.width / 2 : cx;
    const py = cy === undefined ? box.height / 2 : cy;
    const before = this.toScene(px + box.left, py + box.top);
    this.zoom = Math.max(0.08, Math.min(6, z));
    const after = this.toScene(px + box.left, py + box.top);
    this.pan.x += (after[0] - before[0]) * this.zoom;
    this.pan.y += (after[1] - before[1]) * this.zoom;
    this.render({ viewport: true, overlay: true });
  }

  toScene(clientX, clientY) {
    const box = this.wrap.getBoundingClientRect();
    return [(clientX - box.left - this.pan.x) / this.zoom, (clientY - box.top - this.pan.y) / this.zoom];
  }

  setShowNotes(on) { this.showNotes = on; this.render(); }
  setCvd(kind) { this.cvd = kind; this.render({ defs: true }); }

  /* ------------------------------------------------------------ hit test */
  pick(x, y, { includeEdges = true } = {}) {
    const nodes = this.scene.nodes || [];
    for (let i = nodes.length - 1; i >= 0; i--) {
      const n = nodes[i];
      if (n.hidden || n.locked) continue;
      if (n.type === 'note' && !this.showNotes) continue;
      if (S.pointInNode(n, x, y)) return n.id;
    }
    if (!includeEdges) return null;
    for (const e of this.scene.edges || []) {
      const g = S.edgeGeometry(this.scene, e, this.nodeById);
      if (g && S.distanceToEdge(g, x, y) < Math.max(6, g.width + 4)) return e.id;
    }
    return null;
  }

  /* -------------------------------------------------------------- editing */
  select(id, add = false) {
    if (!add) this.selection.clear();
    if (id) { if (add && this.selection.has(id)) this.selection.delete(id); else this.selection.add(id); }
    this.render({ overlay: true, props: true, layersSelection: true });
  }

  selectedNodes() { return (this.scene.nodes || []).filter((n) => this.selection.has(n.id)); }

  addNode(type, at, icon = 'target') {
    const taken = new Set([...this.scene.nodes, ...this.scene.edges].map((n) => n.id));
    const defaults = {
      rect: [150, 60], ellipse: [140, 90], diamond: [160, 90], hexagon: [160, 70], parallelogram: [170, 64],
      cylinder: [130, 90], pill: [140, 48], triangle: [120, 100], text: [180, 36], frame: [280, 200],
      note: [170, 80], icon: [84, 96], bilayer: [260, 34], image: [220, 160],
    }[type] || [150, 60];
    const node = {
      id: uid(type === 'note' ? 'note' : 'n', taken), type,
      x: Math.round((at ? at[0] : this.scene.width / 2) - defaults[0] / 2),
      y: Math.round((at ? at[1] : this.scene.height / 2) - defaults[1] / 2),
      w: defaults[0], h: defaults[1],
      text: type === 'bilayer' || type === 'image' ? '' : (getLang() === 'zh' ? '文字' : 'Text'),
    };
    if (type === 'icon') { node.icon = icon; node.text = ''; }
    this.change(() => {
      this.scene.nodes.push(node);
      this.selection.clear();
      this.selection.add(node.id);
    });
    if (node.text !== undefined && type !== 'icon' && type !== 'image') this.editText(node.id);
    return node;
  }

  addEdge(from, to, fromSide, toSide) {
    if (from === to) return null;
    const taken = new Set([...this.scene.nodes, ...this.scene.edges].map((e) => e.id));
    const edge = { id: uid('e', taken), from, to, head: 'arrow', routing: 'straight' };
    if (fromSide) edge.fromSide = fromSide;
    if (toSide) edge.toSide = toSide;
    this.change(() => {
      this.scene.edges.push(edge);
      this.selection.clear();
      this.selection.add(edge.id);
    });
    return edge;
  }

  remove(ids) {
    const set = new Set(ids);
    if (!set.size) return;
    this.change(() => {
      this.scene.nodes = (this.scene.nodes || []).filter((n) => !set.has(n.id));
      this.scene.edges = (this.scene.edges || []).filter((e) => !set.has(e.id) && !set.has(e.from) && !set.has(e.to));
      this.selection.clear();
    });
  }

  duplicate() {
    const nodes = this.selectedNodes();
    if (!nodes.length) return;
    const taken = new Set([...this.scene.nodes, ...this.scene.edges].map((n) => n.id));
    const takenGroups = new Set(this.scene.nodes.map((n) => n.group));
    const ids = new Map();
    const groups = new Map();
    this.change(() => {
      for (const n of nodes) {
        const copy = { ...structuredClone(n), id: uid('n', taken), x: n.x + 24, y: n.y + 24 };
        if (n.group) {
          if (!groups.has(n.group)) {
            const group = uid('g', takenGroups);
            takenGroups.add(group);
            groups.set(n.group, group);
          }
          copy.group = groups.get(n.group);
        }
        taken.add(copy.id);
        this.scene.nodes.push(copy);
        ids.set(n.id, copy.id);
      }
      const links = this.scene.edges.filter((edge) => ids.has(edge.from) && ids.has(edge.to));
      for (const edge of links) {
        const id = uid('e', taken);
        taken.add(id);
        this.scene.edges.push({ ...structuredClone(edge), id, from: ids.get(edge.from), to: ids.get(edge.to) });
      }
      this.selection = new Set(ids.values());
      this.growCanvas();
    });
  }

  order(delta) {
    const nodes = this.scene.nodes;
    const picked = nodes.filter((n) => this.selection.has(n.id));
    if (!picked.length) return;
    this.change(() => {
      if (!Number.isFinite(delta)) {
        const others = nodes.filter((n) => !this.selection.has(n.id));
        this.scene.nodes = delta > 0 ? [...others, ...picked] : [...picked, ...others];
        return;
      }
      for (const n of (delta > 0 ? picked.reverse() : picked)) {
        const i = nodes.indexOf(n);
        const j = i + delta;
        if (nodes[j] && !this.selection.has(nodes[j].id)) [nodes[i], nodes[j]] = [nodes[j], nodes[i]];
      }
    });
  }

  group() {
    const nodes = this.selectedNodes();
    if (nodes.length < 2) return;
    const tag = uid('g', new Set(this.scene.nodes.map((n) => n.group)));
    this.change(() => { for (const n of nodes) n.group = tag; }, getLang() === 'zh' ? '已编组' : 'Grouped');
  }

  ungroup() {
    const nodes = this.selectedNodes();
    this.change(() => { for (const n of nodes) delete n.group; }, getLang() === 'zh' ? '已取消编组' : 'Ungrouped');
  }

  /** Everything that must move with a node: its own group mates. */
  movingNodes() {
    const groups = new Set(this.selectedNodes().filter((n) => !n.locked && n.group).map((n) => n.group));
    return this.scene.nodes.filter((n) => !n.locked && (this.selection.has(n.id) || groups.has(n.group)));
  }

  align(how) {
    const nodes = this.selectedNodes();
    if (nodes.length < 2) return;
    const left = Math.min(...nodes.map((n) => n.x));
    const right = Math.max(...nodes.map((n) => n.x + n.w));
    const top = Math.min(...nodes.map((n) => n.y));
    const bottom = Math.max(...nodes.map((n) => n.y + n.h));
    this.change(() => {
      for (const n of nodes) {
        if (how === 'left') n.x = left;
        else if (how === 'right') n.x = right - n.w;
        else if (how === 'hcenter') n.x = (left + right) / 2 - n.w / 2;
        else if (how === 'top') n.y = top;
        else if (how === 'bottom') n.y = bottom - n.h;
        else if (how === 'vcenter') n.y = (top + bottom) / 2 - n.h / 2;
      }
      if (how === 'hspread' || how === 'vspread') {
        const key = how === 'hspread' ? 'x' : 'y';
        const span = how === 'hspread' ? 'w' : 'h';
        const sorted = [...nodes].sort((a, b) => a[key] - b[key]);
        const first = sorted[0][key];
        const last = sorted[sorted.length - 1][key] + sorted[sorted.length - 1][span];
        const used = sorted.reduce((s, n) => s + n[span], 0);
        const gap = (last - first - used) / (sorted.length - 1);
        let at = first;
        for (const n of sorted) { n[key] = Math.round(at); at += n[span] + gap; }
      }
    });
  }

  /** Grow the canvas so nothing sits outside it. */
  growCanvas() {
    const b = S.sceneBounds(this.scene);
    if (!b) return;
    const pad = 24;
    let changed = false;
    if (b[2] + pad > this.scene.width) { this.scene.width = Math.ceil(b[2] + pad); changed = true; }
    if (b[3] + pad > this.scene.height) { this.scene.height = Math.ceil(b[3] + pad); changed = true; }
    return changed;
  }

  editText(id) {
    const node = (this.scene.nodes || []).find((n) => n.id === id);
    if (!node || node.locked || ['image', 'bilayer', 'path'].includes(node.type)) return;
    const wrap = document.getElementById('editing');
    const area = wrap.querySelector('textarea');
    const box = S.textArea(node, this.scene.style || {});
    const ns = S.nodeStyle(node, this.scene.style || {});
    wrap.classList.remove('hidden');
    wrap.style.left = `${this.pan.x + box.x * this.zoom}px`;
    wrap.style.top = `${this.pan.y + box.y * this.zoom}px`;
    area.style.width = `${Math.max(60, box.w * this.zoom)}px`;
    area.style.height = `${Math.max(26, box.h * this.zoom)}px`;
    area.style.fontSize = `${ns.fs * this.zoom}px`;
    area.style.textAlign = box.align;
    area.value = node.text || '';
    area.focus();
    area.select();
    const finish = (keep, restoreFocus) => {
      area.removeEventListener('blur', onBlur);
      area.removeEventListener('keydown', onKey);
      wrap.classList.add('hidden');
      if (keep && area.value !== (node.text || '')) this.change(() => { node.text = area.value; });
      if (restoreFocus) this.wrap.focus();
    };
    const onBlur = () => finish(true);
    const onKey = (e) => {
      e.stopPropagation();
      if (e.key === 'Escape') { e.preventDefault(); finish(false, true); }
      if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); finish(true, true); }
    };
    area.addEventListener('blur', onBlur);
    area.addEventListener('keydown', onKey);
  }

  /* --------------------------------------------------------------- checks */
  checkLater(enabled = true) {
    clearTimeout(this.checkTimer);
    const check = ++this.checkSequence;
    if (!enabled) return;
    this.checkTimer = setTimeout(async () => {
      try {
        const { issues } = await api.send('/api/lint', { scene: this.scene });
        if (check === this.checkSequence) this.setIssues(issues);
      } catch { /* offline */ }
    }, 700);
  }

  setIssues(issues) {
    this.issues = (issues || []).filter((i) => i.code !== 'empty');
    const box = document.getElementById('issues');
    const errors = this.issues.filter((i) => i.severity === 'error').length;
    box.classList.toggle('bad', errors > 0);
    if (!this.issues.length) { box.textContent = ''; box.title = ''; return; }
    const label = getLang() === 'zh' ? `版面提示 ${this.issues.length}` : `${this.issues.length} layout notes`;
    box.textContent = label;
    box.title = this.issues.map((i) => say(i.message)).join('\n');
    announce(label, 'polite');
  }

  /* --------------------------------------------------------------- events */
  bind() {
    const wrap = this.wrap;

    wrap.addEventListener('pointerdown', (e) => {
      if (!e.isPrimary || e.target.closest('#editing')) return;
      const capture = () => {
        this.drag.pointerId = e.pointerId;
        wrap.setPointerCapture(e.pointerId);
      };
      if (e.button === 1 || (e.button === 0 && e.altKey)) {
        this.drag = { kind: 'pan', x: e.clientX, y: e.clientY, pan: { ...this.pan } };
        capture();
        wrap.classList.add('dragging');
        e.preventDefault();
        return;
      }
      if (e.button !== 0) return;
      wrap.focus({ focusVisible: false });
      const [x, y] = this.toScene(e.clientX, e.clientY);
      const handle = e.target.dataset ? e.target.dataset.handle : null;
      const port = e.target.dataset ? e.target.dataset.port : null;

      if (port) {
        const from = e.target.dataset.node;
        const [px, py] = S.sideAnchor(this.byId(from), port, 0);
        this.drag = { kind: 'connect', node: from, side: port, from: [px, py], to: [x, y], startClient: [e.clientX, e.clientY], moved: false };
        capture();
        return;
      }
      if (handle && this.selection.size === 1) {
        const node = (this.scene.nodes || []).find((n) => n.id === [...this.selection][0]);
        this.drag = { kind: handle === 'rotate' ? 'rotate' : 'resize', handle, node, start: { ...node }, origin: [x, y], before: this.snapshot() };
        capture();
        return;
      }
      const hit = this.pick(x, y, { includeEdges: this.tool !== 'connect' });
      if (this.tool === 'text' || this.tool === 'note') {
        const type = this.tool;
        this.setTool('select');
        this.addNode(type, [x, y]);
        return;
      }
      if (this.tool === 'connect') {
        if (hit && !this.isEdge(hit)) {
          const node = this.byId(hit);
          this.drag = { kind: 'connect', node: hit, side: null, from: S.center(node), to: [x, y], startClient: [e.clientX, e.clientY], moved: false };
          capture();
        } else if (this.connectFrom) {
          this.connectFrom = null;
          this.render();
        }
        return;
      }
      if (!hit) {
        if (!e.shiftKey) this.selection.clear();
        this.drag = e.pointerType === 'touch'
          ? { kind: 'pan', x: e.clientX, y: e.clientY, pan: { ...this.pan } }
          : { kind: 'marquee', x0: x, y0: y, x1: x, y1: y, add: e.shiftKey };
        capture();
        this.render({ overlay: true, props: true, layersSelection: true });
        return;
      }
      if (e.shiftKey) this.select(hit, true);
      else if (!this.selection.has(hit)) this.select(hit);
      if (this.selection.has(hit) && !this.isEdge(hit)) {
        this.drag = {
          kind: 'move', origin: [x, y], before: this.snapshot(),
          nodes: this.movingNodes().map((n) => ({ node: n, x: n.x, y: n.y })),
        };
        capture();
      }
    });

    window.addEventListener('pointermove', (e) => {
      const d = this.drag;
      if (!d) {
        if (this.tool === 'connect') {
          this._pendingPointer = { kind: 'connect-hover', clientX: e.clientX, clientY: e.clientY };
          this.scheduleFrame();
        }
        return;
      }
      if (d.pointerId !== e.pointerId) return;
      const [x, y] = this.toScene(e.clientX, e.clientY);
      if (d.kind === 'pan') {
        this.pan = { x: d.pan.x + (e.clientX - d.x), y: d.pan.y + (e.clientY - d.y) };
        this.svg.style.transform = `translate(${this.pan.x}px, ${this.pan.y}px)`;
        return;
      }
      if (d.kind === 'move') {
        let dx = x - d.origin[0];
        let dy = y - d.origin[1];
        if (e.shiftKey) { if (Math.abs(dx) > Math.abs(dy)) dy = 0; else dx = 0; }
        const snap = e.ctrlKey || e.metaKey ? 1 : 2;
        dx = Math.round(dx / snap) * snap;
        dy = Math.round(dy / snap) * snap;
        const dirtyNodes = [];
        for (const item of d.nodes) {
          item.node.x = item.x + dx;
          item.node.y = item.y + dy;
          dirtyNodes.push(item.node.id);
        }
        this.scheduleFrame({ dirtyNodes, overlay: true, propsCoords: true });
        return;
      }
      if (d.kind === 'resize') {
        const s = d.start;
        const dx = x - d.origin[0];
        const dy = y - d.origin[1];
        const n = d.node;
        const west = d.handle.includes('w');
        const east = d.handle.includes('e');
        const north = d.handle.includes('n');
        const south = d.handle.includes('s');
        let w = s.w + (east ? dx : 0) - (west ? dx : 0);
        let h = s.h + (south ? dy : 0) - (north ? dy : 0);
        if (e.shiftKey && (east || west) && (north || south)) {
          const k = Math.max(w / s.w, h / s.h);
          w = s.w * k; h = s.h * k;
        }
        w = Math.max(MIN_SIZE, Math.round(w));
        h = Math.max(MIN_SIZE, Math.round(h));
        n.w = w; n.h = h;
        n.x = Math.round(west ? s.x + s.w - w : s.x);
        n.y = Math.round(north ? s.y + s.h - h : s.y);
        this.scheduleFrame({ dirtyNodes: [n.id], overlay: true, propsCoords: true });
        return;
      }
      if (d.kind === 'rotate') {
        const n = d.node;
        const [cx, cy] = S.center(n);
        let deg = (Math.atan2(y - cy, x - cx) * 180) / Math.PI + 90;
        if (e.shiftKey) deg = Math.round(deg / 15) * 15;
        n.rotation = Math.round(((deg % 360) + 360) % 360);
        if (n.rotation === 0) delete n.rotation;
        this.scheduleFrame({ dirtyNodes: [n.id], overlay: true, propsCoords: true });
        return;
      }
      if (d.kind === 'marquee') { d.x1 = x; d.y1 = y; this.scheduleFrame({ overlay: true }); return; }
      if (d.kind === 'connect') {
        if (d.startClient && Math.hypot(e.clientX - d.startClient[0], e.clientY - d.startClient[1]) > 4) d.moved = true;
        this._pendingPointer = { kind: 'connect-drag', clientX: e.clientX, clientY: e.clientY };
        this.scheduleFrame();
      }
    });

    wrap.addEventListener('pointerup', (e) => {
      const d = this.drag;
      if (!d || d.pointerId !== e.pointerId) return;
      const pendingFlags = this._pendingFlags;
      this.cancelFrame();
      this.drag = null;
      wrap.classList.remove('dragging');
      if (d.kind === 'marquee') {
        const [x0, x1] = [Math.min(d.x0, d.x1), Math.max(d.x0, d.x1)];
        const [y0, y1] = [Math.min(d.y0, d.y1), Math.max(d.y0, d.y1)];
        if (!d.add) this.selection.clear();
        if (x1 - x0 > 3 || y1 - y0 > 3) {
          for (const n of this.scene.nodes || []) {
            const b = S.visualBox(n);
            if (b[0] >= x0 && b[1] >= y0 && b[2] <= x1 && b[3] <= y1 && !n.hidden && !n.locked && (n.type !== 'note' || this.showNotes)) this.selection.add(n.id);
          }
        }
        this.render({ overlay: true, props: true, layersSelection: true });
        return;
      }
      if (d.kind === 'connect') {
        const [x, y] = this.toScene(e.clientX, e.clientY);
        const port = document.elementFromPoint(e.clientX, e.clientY)?.dataset;
        const target = port?.port ? port.node : this.pick(x, y, { includeEdges: false });
        const side = port?.port || null;
        this.hover = null;
        if (target && !this.isEdge(target) && target !== d.node) {
          this.connectFrom = null;
          this.addEdge(d.node, target, d.side, side);
        } else if (!d.moved || target === d.node) {
          if (this.connectFrom && this.connectFrom.node !== d.node) {
            const src = this.connectFrom;
            this.connectFrom = null;
            this.addEdge(src.node, d.node, src.side, d.side);
          } else if (this.connectFrom && this.connectFrom.node === d.node) {
            if (d.side && d.side !== this.connectFrom.side) this.connectFrom.side = d.side;
            else this.connectFrom = null;
            this.render({ overlay: true });
          } else {
            this.connectFrom = { node: d.node, side: d.side };
            this.selection.clear();
            this.selection.add(d.node);
            const node = this.byId(d.node);
            const label = (node?.text || '').split('\n')[0] || d.node;
            status(t('connect.pickTarget', { name: label }));
            this.render({ overlay: true, props: true, layersSelection: true });
          }
        } else {
          this.render({ overlay: true });
        }
        return;
      }
      if (d.before && d.before.scene !== JSON.stringify(this.scene)) {
        const grew = this.growCanvas();
        const label = grew && (getLang() === 'zh' ? '画布已自动变大' : 'The canvas grew to fit');
        const dirtyNodes = d.kind === 'move' ? d.nodes.map((item) => item.node.id) : (d.node ? [d.node.id] : []);
        this.finishChange(d.before, label, {
          dirtyNodes, overlay: true, propsCoords: true, viewport: grew, background: grew,
        });
      } else if (pendingFlags) {
        this.render(pendingFlags);
      }
    });

    wrap.addEventListener('lostpointercapture', (e) => {
      const d = this.drag;
      if (!d || d.pointerId !== e.pointerId) return;
      this.cancelFrame();
      this.drag = null;
      this.hover = null;
      wrap.classList.remove('dragging');
      if (d.before) {
        this.scene = JSON.parse(d.before.scene);
        this.rebuildIndices();
      }
      this.render();
    });

    wrap.addEventListener('dblclick', (e) => {
      if (e.target.closest('#editing')) return;
      const [x, y] = this.toScene(e.clientX, e.clientY);
      const hit = this.pick(x, y, { includeEdges: false });
      if (hit && !this.isEdge(hit)) this.editText(hit);
    });

    wrap.addEventListener('wheel', (e) => {
      if (e.target.closest('#editing')) return;
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault();
        const box = this.wrap.getBoundingClientRect();
        const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
        const cx = e.clientX - box.left;
        const cy = e.clientY - box.top;
        if (this._pendingWheel) {
          this._pendingWheel.factor *= factor;
          this._pendingWheel.cx = cx;
          this._pendingWheel.cy = cy;
        } else {
          this._pendingWheel = { factor, cx, cy };
        }
        this.scheduleFrame();
      } else {
        e.preventDefault();
        this.pan.x -= e.deltaX;
        this.pan.y -= e.deltaY;
        this.svg.style.transform = `translate(${this.pan.x}px, ${this.pan.y}px)`;
      }
    }, { passive: false });

    wrap.addEventListener('keydown', (e) => {
      if (e.isComposing || this.drag) return;
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key.toLowerCase() === 'z') { e.preventDefault(); e.shiftKey ? this.redo() : this.undo(); return; }
      if (mod && e.key.toLowerCase() === 'y') { e.preventDefault(); this.redo(); return; }
      if (mod && e.key.toLowerCase() === 'd') { e.preventDefault(); this.duplicate(); return; }
      if (mod && e.key.toLowerCase() === 'a') {
        e.preventDefault();
        for (const n of this.scene.nodes) if (!n.locked && !n.hidden && (n.type !== 'note' || this.showNotes)) this.selection.add(n.id);
        this.render({ overlay: true, props: true, layersSelection: true });
        return;
      }
      if (mod && e.key.toLowerCase() === 'g') { e.preventDefault(); e.shiftKey ? this.ungroup() : this.group(); return; }
      if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); this.remove([...this.selection]); return; }
      if (e.key === 'Escape') { this.connectFrom = null; this.selection.clear(); this.setTool('select'); return; }
      if (e.key === 'Enter' && this.selection.size === 1) { e.preventDefault(); this.editText([...this.selection][0]); return; }
      if (['v', 'c', 't', 'n'].includes(e.key.toLowerCase()) && !mod) {
        this.setTool({ v: 'select', c: 'connect', t: 'text', n: 'note' }[e.key.toLowerCase()]);
        return;
      }
      if (e.key.startsWith('Arrow')) {
        const step = e.shiftKey ? 10 : 1;
        const dx = (e.key === 'ArrowRight' ? step : 0) - (e.key === 'ArrowLeft' ? step : 0);
        const dy = (e.key === 'ArrowDown' ? step : 0) - (e.key === 'ArrowUp' ? step : 0);
        const nodes = this.movingNodes();
        if (!nodes.length) return;
        e.preventDefault();
        this.change(
          () => { for (const n of nodes) { n.x += dx; n.y += dy; } },
          undefined,
          { dirtyNodes: nodes.map((n) => n.id), overlay: true, propsCoords: true },
        );
      }
    });

    for (const b of document.querySelectorAll('#toolbar button[data-tool]')) {
      b.addEventListener('click', () => this.setTool(b.dataset.tool));
    }
    document.getElementById('undo').addEventListener('click', () => this.undo());
    document.getElementById('redo').addEventListener('click', () => this.redo());
    document.getElementById('zoom-in').addEventListener('click', () => this.setZoom(this.zoom * 1.2));
    document.getElementById('zoom-out').addEventListener('click', () => this.setZoom(this.zoom / 1.2));
    document.getElementById('zoom-fit').addEventListener('click', () => { this.fit(); this.render({ viewport: true, overlay: true }); });
    document.getElementById('add-shape').addEventListener('change', (e) => {
      if (e.target.value) this.addNode(e.target.value);
      e.target.value = '';
    });
    document.getElementById('add-icon').addEventListener('change', (e) => {
      if (e.target.value) this.addNode('icon', undefined, e.target.value);
      e.target.value = '';
    });
    document.getElementById('issues').addEventListener('click', () => {
      if (this.issues && this.issues.length) status(this.issues.map((i) => say(i.message)).join('  ·  '));
    });
    window.addEventListener('resize', () => { this.fit(); this.render({ viewport: true, overlay: true }); });
    on(EVENTS.TAB, (e) => { if (e.detail === 'draw' && this.needsFit) { this.fit(); this.render({ viewport: true, overlay: true }); } });
    this.wrap.addEventListener('dragover', (e) => e.preventDefault());
    this.wrap.addEventListener('drop', async (e) => {
      e.preventDefault();
      const file = e.dataTransfer.files[0];
      if (file) await importFigure(file);
    });
    setupConnect(this);
  }

  setTool(tool) {
    this.tool = tool;
    this.hover = null;
    this.connectFrom = null;
    for (const b of document.querySelectorAll('#toolbar button[data-tool]')) {
      b.classList.toggle('on', b.dataset.tool === tool);
      b.setAttribute('aria-pressed', String(b.dataset.tool === tool));
    }
    this.wrap.style.cursor = tool === 'select' ? '' : 'crosshair';
    this.render({ overlay: true, props: true, layersSelection: true });
  }

  /** Put a picture (data URL) on the canvas at its natural size. */
  placeImage(href, width, height, title) {
    const scale = Math.min(1, Math.max(1, this.scene.width - 80) / Math.max(1, width));
    const taken = new Set([...this.scene.nodes, ...this.scene.edges].map((n) => n.id));
    const node = {
      id: uid('img', taken), type: 'image', href,
      w: Math.max(1, Math.round(width * scale)), h: Math.max(1, Math.round(height * scale)),
      x: 40, y: 40, text: '',
    };
    const b = S.sceneBounds(this.scene);
    if (b) node.y = Math.round(b[3] + 30);
    this.change(() => {
      this.scene.nodes.push(node);
      this.growCanvas();
      this.selection.clear();
      this.selection.add(node.id);
    }, title || '');
    this.fit();
    this.render({ viewport: true, overlay: true });
    emit(EVENTS.SCENE_LOADED);
    return node;
  }
}
