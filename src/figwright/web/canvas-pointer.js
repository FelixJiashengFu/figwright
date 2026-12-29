/* Canvas pointer, wheel, and double-click interactions: pan, move, resize, rotate, marquee, connect, and zoom. */

import { status } from './core/dom.js';
import { rotateSpot } from './canvas-overlay.js';
import { getLang, t } from './i18n.js';
import { endName } from './object-names.js';
import * as S from './scene.js';

const MIN_SIZE = 12;

export function setupPointer(ed) {
  const wrap = ed.wrap;

  wrap.addEventListener('pointerdown', (e) => {
    if (!e.isPrimary || e.target?.closest?.('#editing')) return;
    const capture = () => {
      ed.drag.pointerId = e.pointerId;
      wrap.setPointerCapture?.(e.pointerId);
    };
    if (e.button === 1 || (e.button === 0 && e.altKey)) {
      ed.drag = { kind: 'pan', x: e.clientX, y: e.clientY, pan: { ...ed.pan } };
      capture();
      wrap.classList?.add('dragging');
      e.preventDefault?.();
      return;
    }
    if (e.button !== 0) return;
    wrap.focus?.({ focusVisible: false });
    const [x, y] = ed.toScene(e.clientX, e.clientY);
    const handle = e.target?.dataset ? e.target.dataset.handle : null;
    const port = e.target?.dataset ? e.target.dataset.port : null;

    if (port) {
      const from = e.target.dataset.node;
      const [px, py] = S.sideAnchor(ed.byId(from), port, 0);
      ed.drag = { kind: 'connect', node: from, side: port, from: [px, py], to: [x, y], startClient: [e.clientX, e.clientY], moved: false };
      capture();
      return;
    }
    if (handle && ed.selection.size === 1) {
      const node = (ed.scene.nodes || []).find((n) => n.id === [...ed.selection][0]);
      const spot = rotateSpot(ed.scene, node, ed.zoom);
      ed.drag = { kind: handle === 'rotate' ? 'rotate' : 'resize', handle, node, spot, start: { ...node }, origin: [x, y], before: ed.snapshot() };
      capture();
      return;
    }
    const hit = ed.pick(x, y, { includeEdges: ed.tool !== 'connect' });
    if (ed.tool === 'text' || ed.tool === 'note') {
      const type = ed.tool;
      ed.setTool('select');
      ed.addNode(type, [x, y]);
      return;
    }
    if (ed.tool === 'connect') {
      if (hit && !ed.isEdge(hit)) {
        const node = ed.byId(hit);
        ed.drag = { kind: 'connect', node: hit, side: null, from: S.center(node), to: [x, y], startClient: [e.clientX, e.clientY], moved: false };
        capture();
      } else if (ed.connectFrom) {
        ed.connectFrom = null;
        ed.render();
      }
      return;
    }
    if (!hit) {
      if (!e.shiftKey) ed.selection.clear();
      ed.drag = e.pointerType === 'touch'
        ? { kind: 'pan', x: e.clientX, y: e.clientY, pan: { ...ed.pan } }
        : { kind: 'marquee', x0: x, y0: y, x1: x, y1: y, add: e.shiftKey };
      capture();
      ed.render({ overlay: true, props: true, layersSelection: true });
      return;
    }
    if (e.shiftKey) ed.select(hit, true);
    else if (!ed.selection.has(hit)) ed.select(hit);
    if (ed.selection.has(hit) && !ed.isEdge(hit)) {
      ed.drag = {
        kind: 'move', origin: [x, y], before: ed.snapshot(),
        nodes: ed.movingNodes().map((n) => ({ node: n, x: n.x, y: n.y })),
      };
      capture();
    }
  });

  window.addEventListener('pointermove', (e) => {
    const d = ed.drag;
    if (!d) {
      if (ed.tool === 'connect') {
        ed._pendingPointer = { kind: 'connect-hover', clientX: e.clientX, clientY: e.clientY };
        ed.scheduleFrame();
      }
      return;
    }
    if (d.pointerId !== e.pointerId) return;
    const [x, y] = ed.toScene(e.clientX, e.clientY);
    if (d.kind === 'pan') {
      ed.pan = { x: d.pan.x + (e.clientX - d.x), y: d.pan.y + (e.clientY - d.y) };
      ed.svg.style.transform = `translate(${ed.pan.x}px, ${ed.pan.y}px)`;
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
      ed.scheduleFrame({ dirtyNodes, overlay: true, propsCoords: true });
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
      ed.scheduleFrame({ dirtyNodes: [n.id], overlay: true, propsCoords: true });
      return;
    }
    if (d.kind === 'rotate') {
      const n = d.node;
      const [cx, cy] = S.center(n);
      // The handle can be above or below the object, so count from where it was taken.
      const swept = Math.atan2(y - cy, x - cx) - Math.atan2(d.origin[1] - cy, d.origin[0] - cx);
      let deg = (d.start.rotation || 0) + (swept * 180) / Math.PI;
      if (e.shiftKey) deg = Math.round(deg / 15) * 15;
      n.rotation = Math.round(((deg % 360) + 360) % 360);
      if (n.rotation === 0) delete n.rotation;
      ed.scheduleFrame({ dirtyNodes: [n.id], overlay: true, propsCoords: true });
      return;
    }
    if (d.kind === 'marquee') { d.x1 = x; d.y1 = y; ed.scheduleFrame({ overlay: true }); return; }
    if (d.kind === 'connect') {
      if (d.startClient && Math.hypot(e.clientX - d.startClient[0], e.clientY - d.startClient[1]) > 4) d.moved = true;
      ed._pendingPointer = { kind: 'connect-drag', clientX: e.clientX, clientY: e.clientY };
      ed.scheduleFrame();
    }
  });

  wrap.addEventListener('pointerup', (e) => {
    const d = ed.drag;
    if (!d || d.pointerId !== e.pointerId) return;
    const pendingFlags = ed._pendingFlags;
    ed.cancelFrame();
    ed.drag = null;
    wrap.classList?.remove('dragging');
    if (d.kind === 'marquee') {
      const [x0, x1] = [Math.min(d.x0, d.x1), Math.max(d.x0, d.x1)];
      const [y0, y1] = [Math.min(d.y0, d.y1), Math.max(d.y0, d.y1)];
      if (!d.add) ed.selection.clear();
      if (x1 - x0 > 3 || y1 - y0 > 3) {
        for (const n of ed.scene.nodes || []) {
          const b = S.visualBox(n);
          if (b[0] >= x0 && b[1] >= y0 && b[2] <= x1 && b[3] <= y1 && !n.hidden && !n.locked && (n.type !== 'note' || ed.showNotes)) ed.selection.add(n.id);
        }
      }
      ed.render({ overlay: true, props: true, layersSelection: true });
      return;
    }
    if (d.kind === 'connect') {
      const [x, y] = ed.toScene(e.clientX, e.clientY);
      const port = document.elementFromPoint?.(e.clientX, e.clientY)?.dataset;
      const target = port?.port ? port.node : ed.pick(x, y, { includeEdges: false });
      const side = port?.port || null;
      ed.hover = null;
      if (target && !ed.isEdge(target) && target !== d.node) {
        ed.connectFrom = null;
        ed.addEdge(d.node, target, d.side, side);
      } else if (!d.moved || target === d.node) {
        if (ed.connectFrom && ed.connectFrom.node !== d.node) {
          const src = ed.connectFrom;
          ed.connectFrom = null;
          ed.addEdge(src.node, d.node, src.side, d.side);
        } else if (ed.connectFrom && ed.connectFrom.node === d.node) {
          if (d.side && d.side !== ed.connectFrom.side) ed.connectFrom.side = d.side;
          else ed.connectFrom = null;
          ed.render({ overlay: true });
        } else {
          ed.connectFrom = { node: d.node, side: d.side };
          ed.selection.clear();
          ed.selection.add(d.node);
          status(t('connect.pickTarget', { name: endName(ed.scene, d.node) }));
          ed.render({ overlay: true, props: true, layersSelection: true });
        }
      } else {
        ed.render({ overlay: true });
      }
      return;
    }
    if (d.before && d.before.scene !== JSON.stringify(ed.scene)) {
      const grew = ed.growCanvas();
      const label = grew && (getLang() === 'zh' ? '画布已自动变大' : 'The canvas grew to fit');
      const dirtyNodes = d.kind === 'move' ? d.nodes.map((item) => item.node.id) : (d.node ? [d.node.id] : []);
      ed.finishChange(d.before, label, {
        dirtyNodes, overlay: true, propsCoords: true, viewport: grew, background: grew,
      });
    } else if (pendingFlags) {
      ed.render(pendingFlags);
    }
  });

  wrap.addEventListener('lostpointercapture', (e) => {
    const d = ed.drag;
    if (!d || d.pointerId !== e.pointerId) return;
    ed.cancelFrame();
    ed.drag = null;
    ed.hover = null;
    wrap.classList?.remove('dragging');
    if (d.before) {
      ed.scene = JSON.parse(d.before.scene);
      ed.rebuildIndices();
    }
    ed.render();
  });

  wrap.addEventListener('dblclick', (e) => {
    if (e.target?.closest?.('#editing')) return;
    const [x, y] = ed.toScene(e.clientX, e.clientY);
    const hit = ed.pick(x, y, { includeEdges: false });
    if (hit && !ed.isEdge(hit)) ed.editText(hit);
  });

  wrap.addEventListener('wheel', (e) => {
    if (e.target?.closest?.('#editing')) return;
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      const box = ed.wrap.getBoundingClientRect();
      const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
      const cx = e.clientX - box.left;
      const cy = e.clientY - box.top;
      if (ed._pendingWheel) {
        ed._pendingWheel.factor *= factor;
        ed._pendingWheel.cx = cx;
        ed._pendingWheel.cy = cy;
      } else {
        ed._pendingWheel = { factor, cx, cy };
      }
      ed.scheduleFrame();
    } else {
      e.preventDefault();
      ed.panBy(-e.deltaX, -e.deltaY);
    }
  }, { passive: false });
}
