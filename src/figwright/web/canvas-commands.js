/* Scene mutation commands: add, connect, remove, duplicate, reorder, group, align, grow canvas, and place images. */

import { EVENTS, emit } from './core/events.js';
import { getLang } from './i18n.js';
import * as S from './scene.js';

const uid = (prefix, taken) => {
  let i = 1;
  while (taken.has(`${prefix}${i}`)) i++;
  return `${prefix}${i}`;
};

export function addNode(ed, type, at, icon = 'target') {
  const taken = new Set([...ed.scene.nodes, ...ed.scene.edges].map((n) => n.id));
  const defaults = {
    rect: [150, 60], ellipse: [140, 90], diamond: [160, 90], hexagon: [160, 70], parallelogram: [170, 64],
    cylinder: [130, 90], pill: [140, 48], triangle: [120, 100], text: [180, 36], frame: [280, 200],
    note: [170, 80], icon: [84, 96], bilayer: [260, 34], image: [220, 160],
  }[type] || [150, 60];
  const node = {
    id: uid(type === 'note' ? 'note' : 'n', taken), type,
    x: Math.round((at ? at[0] : ed.scene.width / 2) - defaults[0] / 2),
    y: Math.round((at ? at[1] : ed.scene.height / 2) - defaults[1] / 2),
    w: defaults[0], h: defaults[1],
    text: type === 'bilayer' || type === 'image' ? '' : (getLang() === 'zh' ? '文字' : 'Text'),
  };
  if (type === 'icon') { node.icon = icon; node.text = ''; }
  ed.change(() => {
    ed.scene.nodes.push(node);
    ed.selection.clear();
    ed.selection.add(node.id);
  });
  if (node.text !== undefined && type !== 'icon' && type !== 'image') ed.editText(node.id);
  return node;
}

export function addEdge(ed, from, to, fromSide, toSide) {
  if (from === to) return null;
  const taken = new Set([...ed.scene.nodes, ...ed.scene.edges].map((e) => e.id));
  const edge = { id: uid('e', taken), from, to, head: 'arrow', routing: 'straight' };
  if (fromSide) edge.fromSide = fromSide;
  if (toSide) edge.toSide = toSide;
  ed.change(() => {
    ed.scene.edges.push(edge);
    ed.selection.clear();
    ed.selection.add(edge.id);
  });
  return edge;
}

export function remove(ed, ids) {
  const set = new Set(ids);
  if (!set.size) return;
  ed.change(() => {
    ed.scene.nodes = (ed.scene.nodes || []).filter((n) => !set.has(n.id));
    ed.scene.edges = (ed.scene.edges || []).filter((e) => !set.has(e.id) && !set.has(e.from) && !set.has(e.to));
    ed.selection.clear();
  });
}

export function duplicate(ed) {
  const nodes = ed.selectedNodes();
  if (!nodes.length) return;
  const taken = new Set([...ed.scene.nodes, ...ed.scene.edges].map((n) => n.id));
  const takenGroups = new Set(ed.scene.nodes.map((n) => n.group));
  const ids = new Map();
  const groups = new Map();
  ed.change(() => {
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
      ed.scene.nodes.push(copy);
      ids.set(n.id, copy.id);
    }
    const links = ed.scene.edges.filter((edge) => ids.has(edge.from) && ids.has(edge.to));
    for (const edge of links) {
      const id = uid('e', taken);
      taken.add(id);
      ed.scene.edges.push({ ...structuredClone(edge), id, from: ids.get(edge.from), to: ids.get(edge.to) });
    }
    ed.selection = new Set(ids.values());
    growCanvas(ed);
  });
}

export function order(ed, delta) {
  const nodes = ed.scene.nodes;
  const picked = nodes.filter((n) => ed.selection.has(n.id));
  if (!picked.length) return;
  ed.change(() => {
    if (!Number.isFinite(delta)) {
      const others = nodes.filter((n) => !ed.selection.has(n.id));
      ed.scene.nodes = delta > 0 ? [...others, ...picked] : [...picked, ...others];
      return;
    }
    for (const n of (delta > 0 ? picked.reverse() : picked)) {
      const i = nodes.indexOf(n);
      const j = i + delta;
      if (nodes[j] && !ed.selection.has(nodes[j].id)) [nodes[i], nodes[j]] = [nodes[j], nodes[i]];
    }
  });
}

export function group(ed) {
  const nodes = ed.selectedNodes();
  if (nodes.length < 2) return;
  const tag = uid('g', new Set(ed.scene.nodes.map((n) => n.group)));
  ed.change(() => { for (const n of nodes) n.group = tag; }, getLang() === 'zh' ? '已编组' : 'Grouped');
}

export function ungroup(ed) {
  const nodes = ed.selectedNodes();
  ed.change(() => { for (const n of nodes) delete n.group; }, getLang() === 'zh' ? '已取消编组' : 'Ungrouped');
}

export function align(ed, how) {
  const nodes = ed.selectedNodes();
  if (nodes.length < 2) return;
  const left = Math.min(...nodes.map((n) => n.x));
  const right = Math.max(...nodes.map((n) => n.x + n.w));
  const top = Math.min(...nodes.map((n) => n.y));
  const bottom = Math.max(...nodes.map((n) => n.y + n.h));
  ed.change(() => {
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
export function growCanvas(ed) {
  const b = S.sceneBounds(ed.scene);
  if (!b) return;
  const pad = 24;
  let changed = false;
  if (b[2] + pad > ed.scene.width) { ed.scene.width = Math.ceil(b[2] + pad); changed = true; }
  if (b[3] + pad > ed.scene.height) { ed.scene.height = Math.ceil(b[3] + pad); changed = true; }
  return changed;
}

/** Put a picture (data URL) on the canvas at its natural size. */
export function placeImage(ed, href, width, height, title) {
  const scale = Math.min(1, Math.max(1, ed.scene.width - 80) / Math.max(1, width));
  const taken = new Set([...ed.scene.nodes, ...ed.scene.edges].map((n) => n.id));
  const node = {
    id: uid('img', taken), type: 'image', href,
    w: Math.max(1, Math.round(width * scale)), h: Math.max(1, Math.round(height * scale)),
    x: 40, y: 40, text: '',
  };
  const b = S.sceneBounds(ed.scene);
  if (b) node.y = Math.round(b[3] + 30);
  ed.change(() => {
    ed.scene.nodes.push(node);
    growCanvas(ed);
    ed.selection.clear();
    ed.selection.add(node.id);
  }, title || '');
  ed.fit();
  ed.render({ viewport: true, overlay: true });
  emit(EVENTS.SCENE_LOADED);
  return node;
}
