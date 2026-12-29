/* The canvas: an infinite surface you can pan, zoom, select on, drag, resize, rotate, connect and type into.
 * Every change goes through commit(), which redraws, refreshes the panels and pushes an undo step. */

import { api } from './core/api.js';
import { status } from './core/dom.js';
import { EVENTS, emit } from './core/events.js';
import { state } from './core/state.js';
import { editText, setupChrome } from './canvas-chrome.js';
import * as Cmd from './canvas-commands.js';
import { setupKeys } from './canvas-keys.js';
import { setupPointer } from './canvas-pointer.js';
import * as Renderer from './canvas-renderer.js';
import { announceIssues, drawIssues, setupIssues } from './issue-list.js';
import { themeById } from './styles.js';
import * as S from './scene.js';
import { say } from './notes.js';
import { setupConnect } from './panels.js';
import { fitView, freeArea } from './view.js';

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
    Renderer.createCanvasLayers(this, host);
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
    for (const id of this.selection) if (!this.byId(id)) this.selection.delete(id);
  }

  byId(id) { return this.nodeById[id] || this.edgeById[id] || null; }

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
    this.connectFrom = null;
    this.render();
    this.checkLater();
  }

  undo() { this.applyHistory(this.undoStack, this.redoStack); }

  redo() { this.applyHistory(this.redoStack, this.undoStack); }

  /* ------------------------------------------------------------ rendering */
  parseSvgElement(markup) { return Renderer.parseSvgElement(this, markup); }
  patchImageNodeEl(existingEl, node, style) { return Renderer.patchImageNodeEl(existingEl, node, style); }
  patchNode(id) { Renderer.patchNode(this, id); }
  patchEdge(id) { Renderer.patchEdge(this, id); }
  patchDirtyNodes(nodeIds) { Renderer.patchDirtyNodes(this, nodeIds); }
  syncDefs() { Renderer.syncDefs(this); }
  syncBackground() { Renderer.syncBackground(this); }
  syncViewport() { Renderer.syncViewport(this); }
  syncOverlay() { Renderer.syncOverlay(this); }
  reconcileFull() { Renderer.reconcileFull(this); }
  queueDirty(flags) { Renderer.queueDirty(this, flags); }
  scheduleFrame(flags) { Renderer.scheduleFrame(this, flags); }
  cancelFrame() { Renderer.cancelFrame(this); }
  flushFrame() { Renderer.flushFrame(this); }
  render(flags) { Renderer.render(this, flags); }
  cvdFilterInner(mode = this.cvd, id = 'fw-cvd') { return Renderer.cvdFilterInner(mode, id); }
  cvdFilter(mode = this.cvd, id = 'fw-cvd') { return Renderer.cvdFilter(mode, id); }

  /* ---------------------------------------------------------------- view */
  fit(force) {
    if (force === null) return;
    const area = freeArea(this.wrap);
    this.needsFit = area.width <= 0 || area.height <= 0;
    if (this.needsFit) return;
    Object.assign(this, fitView(this.scene, area));
    this.fittedAt = this.viewKey;
  }

  get viewKey() { return `${this.zoom} ${this.pan.x} ${this.pan.y}`; }
  get fitted() { return this.fittedAt === this.viewKey; }

  setZoom(z, cx, cy) {
    const box = this.wrap.getBoundingClientRect();
    const free = freeArea(this.wrap);
    const px = cx ?? free.left + free.width / 2;
    const py = cy ?? free.top + free.height / 2;
    const before = this.toScene(px + box.left, py + box.top);
    this.zoom = Math.max(0.08, Math.min(6, z));
    const after = this.toScene(px + box.left, py + box.top);
    this.pan.x += (after[0] - before[0]) * this.zoom;
    this.pan.y += (after[1] - before[1]) * this.zoom;
    this.render({ viewport: true, overlay: true });
  }

  panBy(dx, dy) {
    this.pan = { x: this.pan.x + dx, y: this.pan.y + dy };
    this.svg.style.transform = `translate(${this.pan.x}px, ${this.pan.y}px)`;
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

  /** Everything that must move with a node: its own group mates. */
  movingNodes() {
    const groups = new Set(this.selectedNodes().filter((n) => !n.locked && n.group).map((n) => n.group));
    return this.scene.nodes.filter((n) => !n.locked && (this.selection.has(n.id) || groups.has(n.group)));
  }

  addNode(type, at, icon = 'target') { return Cmd.addNode(this, type, at, icon); }
  addEdge(from, to, fromSide, toSide) { return Cmd.addEdge(this, from, to, fromSide, toSide); }
  remove(ids) { Cmd.remove(this, ids); }
  duplicate() { Cmd.duplicate(this); }
  order(delta) { Cmd.order(this, delta); }
  group() { Cmd.group(this); }
  ungroup() { Cmd.ungroup(this); }
  align(how) { Cmd.align(this, how); }
  growCanvas() { return Cmd.growCanvas(this); }
  placeImage(href, width, height, title) { return Cmd.placeImage(this, href, width, height, title); }
  editText(id) { editText(this, id); }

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
    drawIssues(this);
    announceIssues(this);
  }

  /* --------------------------------------------------------------- events */
  bind() {
    setupPointer(this);
    setupKeys(this);
    setupIssues(this);
    setupChrome(this);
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
}
