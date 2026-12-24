/* The right-hand panels: properties of whatever is selected, and the layer list. */

import { colorField } from './color-field.js';
import { el, fieldGroup, fillIconSelect, iconButton, labeledField, toggleButton } from './core/dom.js';
import { state } from './core/state.js';
import { getLang, name, t } from './i18n.js';
import { glyph } from './inspector-glyphs.js';
import { keepFocus, whenSettled } from './keep-place.js';
import { choiceNames, edgeLabel, nodeLabel } from './object-names.js';
import * as S from './scene.js';

function field(label, control, opts) {
  return labeledField(label, control, opts);
}

function numberInput(value, onChange, step = 1, ariaLabel = null) {
  const input = el('input', { type: 'number', value: Number(value) || 0, step, 'aria-label': ariaLabel });
  input.addEventListener('change', () => {
    if (Number.isFinite(input.valueAsNumber)) onChange(input.valueAsNumber);
    else input.value = input.defaultValue;
  });
  return input;
}

/** A button of the inspector that shows a drawn icon and says what it does. */
function glyphToggle(shape, label, pressed, onClick) {
  return toggleButton('', label, pressed, onClick, { html: glyph(shape), class: pressed ? 'on' : '' });
}

/** One choice of three, each drawn. `group` is where the names are in i18n.js. */
function segmented(label, group, values, current, onPick) {
  const buttons = values.map((v) => glyphToggle(v, t(`${group}.${v}`), v === current, () => onPick(v)));
  return fieldGroup(label, el('div', { class: 'seg' }, buttons), { idPrefix: 'seg' });
}

function selectField(label, values, group, current, onPick) {
  const sel = el('select');
  for (const v of values) sel.append(el('option', { value: v, text: group ? name(group, v) : v, selected: v === current }));
  sel.addEventListener('change', () => onPick(sel.value));
  return field(label, sel);
}

/** Where a connector may meet an object; '' lets the router choose. */
const SIDES = ['', 'top', 'right', 'bottom', 'left'];
const sideName = (s) => t(`connect.side.${s || 'auto'}`);

export function drawProps(ed) {
  const box = document.getElementById('props');
  if (box) whenSettled(box, () => keepFocus(box, () => fillProps(ed, box), ed.wrap));
}

function fillProps(ed, box) {
  ed._propInputs = null;
  box.replaceChildren();
  const zh = getLang() === 'zh';
  const ids = [...ed.selection];
  if (!ids.length) { drawSceneProps(ed, box); return; }

  const nodes = ed.selectedNodes();
  const edges = (ed.scene.edges || []).filter((e) => ed.selection.has(e.id));

  if (nodes.length === 1 && !edges.length) drawNodeProps(ed, box, nodes[0]);
  else if (edges.length === 1 && !nodes.length) drawEdgeProps(ed, box, edges[0]);
  else if (nodes.length > 1) {
    box.append(el('p', { class: 'note', text: zh ? `选中 ${nodes.length} 个对象` : `${nodes.length} objects selected` }));
    const grid = el('div', { class: 'grid align-grid', role: 'group', 'aria-label': zh ? '对齐与分布' : 'Align and space' });
    for (const [how, label] of [['left', zh ? '左对齐' : 'Left'], ['hcenter', zh ? '水平居中' : 'Centre'], ['right', zh ? '右对齐' : 'Right'],
      ['top', zh ? '顶对齐' : 'Top'], ['vcenter', zh ? '垂直居中' : 'Middle'], ['bottom', zh ? '底对齐' : 'Bottom'],
      ['hspread', zh ? '横向等距' : 'Space across'], ['vspread', zh ? '纵向等距' : 'Space down']]) {
      grid.append(el('button', { text: label, onclick: () => ed.align(how) }));
    }
    box.append(grid);
    box.append(el('div', { class: 'row' }, [
      el('button', { class: 'grow', text: zh ? '编组' : 'Group', onclick: () => ed.group() }),
      el('button', { class: 'grow', text: zh ? '取消编组' : 'Ungroup', onclick: () => ed.ungroup() }),
    ]));
    box.append(...commonPaint(ed, nodes));
  }
  if (ids.length) {
    box.append(el('div', { class: 'row' }, [
      el('button', { class: 'grow', text: zh ? '复制一份' : 'Duplicate', onclick: () => ed.duplicate() }),
      el('button', { class: 'grow danger', text: t('delete'), onclick: () => ed.remove([...ed.selection]) }),
    ]));
  }
}

function commonPaint(ed, nodes) {
  const zh = getLang() === 'zh';
  const shown = S.nodeStyle(nodes[0], ed.scene.style || {}); // what is drawn, theme defaults included
  const paint = (key) => (v) => ed.change(() => { for (const n of nodes) n[key] = v; });
  return [
    colorField(zh ? '填充' : 'Fill', shown.fill, paint('fill'), true),
    colorField(zh ? '边框' : 'Outline', shown.stroke, paint('stroke'), true),
    colorField(zh ? '文字颜色' : 'Text colour', shown.color, paint('color')),
  ];
}

function drawNodeProps(ed, box, node) {
  const zh = getLang() === 'zh';
  const meta = state.meta;
  const set = (patch, label) => ed.change(() => Object.assign(node, patch), label);

  box.append(selectField(zh ? '形状' : 'Shape', meta.node_types, 'node', node.type, (v) => set({ type: v })));

  if (node.type === 'icon') {
    const sel = fillIconSelect(el('select'), node.icon || 'target');
    sel.addEventListener('change', () => set({ icon: sel.value }));
    box.append(field(zh ? '图标' : 'Icon', sel));
  }

  if (!['image', 'bilayer', 'path'].includes(node.type)) {
    const area = el('textarea', { rows: 2, text: node.text || '' });
    area.addEventListener('change', () => set({ text: area.value }));
    box.append(field(zh ? '文字' : 'Text', area));
    box.append(segmented(zh ? '对齐' : 'Align', 'align', ['left', 'center', 'right'], node.align || 'center', (v) => set({ align: v })));
    box.append(segmented(zh ? '纵向' : 'Vertical', 'valign', ['top', 'middle', 'bottom'], node.valign || 'middle', (v) => set({ valign: v })));
    const fs = numberInput(+S.nodeStyle(node, ed.scene.style || {}).fs.toFixed(1), (v) => set({ fontSize: Math.max(6, v) }));
    const isBold = S.nodeStyle(node, ed.scene.style || {}).bold;
    const isItalic = node.fontStyle === 'italic';
    const bold = glyphToggle('bold', t('prop.bold'), isBold, () => set({ fontWeight: isBold ? 'normal' : 'bold' }));
    const italic = glyphToggle('italic', t('prop.italic'), isItalic, () => set({ fontStyle: isItalic ? 'normal' : 'italic' }));
    box.append(field(zh ? '字号' : 'Font size', fs, { extra: [el('div', { class: 'seg' }, [bold, italic])] }));
  }

  box.append(...commonPaint(ed, [node]));
  const dash = el('input', { type: 'checkbox', checked: Boolean(node.dash) });
  dash.addEventListener('change', () => set({ dash: dash.checked }));
  const sw = numberInput(S.nodeStyle(node, ed.scene.style || {}).sw, (v) => set({ strokeWidth: Math.max(0, v) }));
  box.append(field(zh ? '线宽' : 'Line', sw, {
    extra: [el('label', { class: 'check' }, [dash, el('span', { text: zh ? '虚线' : 'Dashed' })])],
  }));

  const xInput = numberInput(node.x, (v) => set({ x: v }), 1, t('prop.x'));
  const yInput = numberInput(node.y, (v) => set({ y: v }), 1, t('prop.y'));
  const wInput = numberInput(node.w, (v) => set({ w: Math.max(8, v) }), 1, t('prop.w'));
  const hInput = numberInput(node.h, (v) => set({ h: Math.max(8, v) }), 1, t('prop.h'));
  const rotInput = numberInput(node.rotation || 0, (v) => set({ rotation: ((v % 360) + 360) % 360 }), 5);
  ed._propInputs = { nodeId: node.id, x: xInput, y: yInput, w: wInput, h: hInput, rotation: rotInput };

  const geo = fieldGroup(zh ? '位置' : 'Position', [xInput, yInput]);
  const size = fieldGroup(zh ? '大小' : 'Size', [wInput, hInput]);
  box.append(geo, size);
  box.append(field(zh ? '旋转' : 'Rotate', rotInput, {
    extra: [iconButton('', t('prop.rotateReset'), () => set({ rotation: 0 }), { html: glyph('unrotate'), class: 'icon-button' })],
  }));

  const order = el('div', { class: 'row order' }, [
    el('button', { class: 'grow', text: zh ? '置顶' : 'Front', onclick: () => ed.order(Infinity) }),
    el('button', { class: 'grow', text: zh ? '上移' : 'Up', onclick: () => ed.order(1) }),
    el('button', { class: 'grow', text: zh ? '下移' : 'Down', onclick: () => ed.order(-1) }),
    el('button', { class: 'grow', text: zh ? '置底' : 'Back', onclick: () => ed.order(-Infinity) }),
  ]);
  box.append(order);
}

function drawEdgeProps(ed, box, edge) {
  const zh = getLang() === 'zh';
  const meta = state.meta;
  const set = (patch) => ed.change(() => Object.assign(edge, patch));
  box.append(selectField(zh ? '箭头' : 'Head', meta.edge_heads, 'head', edge.head || 'arrow', (v) => set({ head: v })));
  box.append(selectField(zh ? '走线' : 'Route', meta.edge_routings, 'routing', edge.routing || 'straight', (v) => set({ routing: v })));
  const from = el('select', { 'aria-label': t('prop.fromSide') });
  const to = el('select', { 'aria-label': t('prop.toSide') });
  for (const s of SIDES) {
    from.append(el('option', { value: s, text: sideName(s), selected: (edge.fromSide || '') === s }));
    to.append(el('option', { value: s, text: sideName(s), selected: (edge.toSide || '') === s }));
  }
  from.addEventListener('change', () => set({ fromSide: from.value || null }));
  to.addEventListener('change', () => set({ toSide: to.value || null }));
  box.append(fieldGroup(zh ? '起止边' : 'Sides', [from, to]));

  const label = el('input', { type: 'text', value: edge.label || '' });
  label.addEventListener('change', () => set({ label: label.value }));
  box.append(field(zh ? '标注' : 'Label', label));
  box.append(colorField(zh ? '颜色' : 'Colour', edge.color || ed.scene.style.edgeColor || '#3b4a66', (v) => set({ color: v })));
  const dash = el('input', { type: 'checkbox', checked: Boolean(edge.dash) });
  dash.addEventListener('change', () => set({ dash: dash.checked }));
  const ew = numberInput(edge.width || ed.scene.style.edgeWidth || 2, (v) => set({ width: Math.max(0.5, v) }));
  box.append(field(zh ? '线宽' : 'Width', ew, {
    extra: [el('label', { class: 'check' }, [dash, el('span', { text: zh ? '虚线' : 'Dashed' })])],
  }));
  box.append(el('div', { class: 'row' }, [el('button', {
    class: 'grow', text: zh ? '调换方向' : 'Swap direction',
    onclick: () => set({ from: edge.to, to: edge.from, fromSide: edge.toSide || null, toSide: edge.fromSide || null }),
  })]));
}

/** Shrink or grow the canvas to what is on it, with an even margin. */
export function cropToContents(ed) {
  const { scene } = ed;
  const b = S.sceneBounds(scene);
  if (!b) return;
  const pad = 24;
  ed.change(() => {
    for (const n of scene.nodes) { n.x -= b[0] - pad; n.y -= b[1] - pad; }
    scene.width = Math.ceil(b[2] - b[0] + pad * 2);
    scene.height = Math.ceil(b[3] - b[1] + pad * 2);
  });
  ed.fit();
  ed.render();
}

function drawSceneProps(ed, box) {
  const zh = getLang() === 'zh';
  const scene = ed.scene;
  const set = (patch) => ed.change(() => Object.assign(scene, patch));
  box.append(el('p', { class: 'note', text: zh ? '未选中对象时，这里是整张图的设置。' : 'Nothing selected, so these are the settings for the whole figure.' }));
  const title = el('input', { type: 'text', value: scene.title || '' });
  title.addEventListener('change', () => set({ title: title.value }));
  box.append(field(zh ? '标题' : 'Title', title));
  box.append(fieldGroup(zh ? '画布' : 'Canvas', [
    numberInput(scene.width, (v) => set({ width: Math.max(80, v) }), 1, t('prop.canvasWidth')),
    numberInput(scene.height, (v) => set({ height: Math.max(80, v) }), 1, t('prop.canvasHeight')),
  ]));
  box.append(colorField(zh ? '背景' : 'Background', scene.background, (v) => set({ background: v }), true));
  box.append(el('div', { class: 'row' }, [el('button', {
    class: 'grow', text: zh ? '裁到内容大小' : 'Crop to contents',
    onclick: () => cropToContents(ed),
  })]));
  const [objects, links] = [scene.nodes, scene.edges].map((list) => (list || []).length);
  const counts = zh ? `${objects} 个对象，${links} 条连线` : `${objects} ${objects === 1 ? 'object' : 'objects'}, ${links} ${links === 1 ? 'connector' : 'connectors'}`;
  box.append(el('p', { class: 'note', text: counts }));
  const prov = (scene.meta && scene.meta.provenance) || [];
  if (prov.length) {
    const last = prov[prov.length - 1];
    const by = { local: '', mock: t('provider.offline') }[last.provider] ?? [last.provider, last.model].filter(Boolean).join(' ');
    box.append(el('p', { class: 'note', text: `${zh ? '最近一步：' : 'Last step: '}${name('action', last.action)}${by ? `${zh ? '，' : ', '}${by}` : ''}` }));
  }
}

export function syncPropsCoords(ed) {
  const refs = ed._propInputs;
  if (!refs || ed.selection.size !== 1 || !ed.selection.has(refs.nodeId)) return;
  const node = (ed.nodeById && ed.nodeById[refs.nodeId]) || ed.byId(refs.nodeId);
  if (!node) return;
  const active = typeof document !== 'undefined' ? document.activeElement : null;
  const update = (input, val) => {
    if (!input || active === input) return;
    const str = String(Number(val) || 0);
    if (input.value !== str) input.value = str;
    input.defaultValue = str;
  };
  update(refs.x, node.x);
  update(refs.y, node.y);
  update(refs.w, node.w);
  update(refs.h, node.h);
  update(refs.rotation, node.rotation || 0);
}

export function syncLayerSelection(ed) {
  if (!ed._layerRows) { drawLayers(ed); return; }
  for (const [id, row] of ed._layerRows) {
    const selected = ed.selection.has(id);
    row.classList.toggle('on', selected);
    const selectBtn = row.querySelector?.('.layer-select');
    if (selectBtn) selectBtn.setAttribute('aria-pressed', String(selected));
  }
}

export function drawLayers(ed) {
  const box = document.getElementById('layers');
  if (box) whenSettled(box, () => fillLayers(ed, box));
}

function fillLayers(ed, box) {
  const active = document.activeElement;
  const restore = active && box.contains(active) && active.dataset?.layerId
    ? { id: active.dataset.layerId, act: active.dataset.layerAct || 'select', row: [...box.querySelectorAll('.layer')].findIndex((row) => row.contains(active)) }
    : null;
  box.replaceChildren();
  const rows = new Map();
  ed._layerRows = rows;
  const zh = getLang() === 'zh';
  const nodes = [...(ed.scene.nodes || [])].reverse();
  const edges = ed.scene.edges || [];
  if (!nodes.length && !edges.length) {
    box.append(el('p', { class: 'note', text: zh ? '画布上还没有对象。请在「开始」里描述图稿，或选一个模板。' : 'No objects yet. Describe a figure or pick a template under Start.' }));
    if (restore) ed.wrap.focus();
    return;
  }

  const list = el('ul', { class: 'layer-list' });
  const moveRow = (row, delta, act) => {
    const rows = [...list.children];
    const next = rows[rows.indexOf(row) + delta];
    if (!next) return;
    const target = next.querySelector(`button[data-layer-act="${act}"]`) || next.querySelector('.layer-select');
    if (target) target.focus();
  };
  const onRowKey = (row, act, id) => (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); moveRow(row, 1, act); return; }
    if (e.key === 'ArrowUp') { e.preventDefault(); moveRow(row, -1, act); return; }
    if (act === 'select' && e.shiftKey && (e.key === 'Enter' || e.key === ' ')) {
      e.preventDefault();
      ed.select(id, true);
    }
  };

  const pick = (e, id) => {
    ed.select(id, e.shiftKey);
    // After a click with the mouse the arrows move the object, as they do on the canvas.
    if (e.detail > 0) ed.wrap.focus({ focusVisible: false });
  };

  for (const n of nodes) {
    const label = nodeLabel(ed.scene, n);
    const selected = ed.selection.has(n.id);
    const row = el('li', { class: `layer${selected ? ' on' : ''}` });
    const selectBtn = el('button', {
      type: 'button', class: 'layer-select',
      'aria-pressed': String(selected),
      'data-layer-id': n.id, 'data-layer-act': 'select',
      onclick: (e) => pick(e, n.id),
      onkeydown: onRowKey(row, 'select', n.id),
    }, [
      el('span', { class: 't', text: label }),
      el('span', { class: 'kind', text: name('node', n.type) }),
    ]);
    const eyeSvg = n.hidden
      ? '<svg class="layer-glyph" viewBox="0 0 16 16" aria-hidden="true"><path d="M2.2 8s2.2-3.8 5.8-3.8c1.1 0 2 .3 2.8.8M13.8 8s-2.2 3.8-5.8 3.8c-1.1 0-2-.3-2.8-.8M2.5 2.5l11 11" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/></svg>'
      : '<svg class="layer-glyph" viewBox="0 0 16 16" aria-hidden="true"><path d="M1.8 8S4.2 3.8 8 3.8 14.2 8 14.2 8 11.8 12.2 8 12.2 1.8 8 1.8 8z" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linejoin="round"/><circle cx="8" cy="8" r="1.8" fill="currentColor"/></svg>';
    const hideLabel = t('layer.hide', { name: label });
    const hideBtn = el('button', {
      type: 'button', class: 'layer-act',
      html: eyeSvg,
      'aria-pressed': String(Boolean(n.hidden)),
      'aria-label': hideLabel, title: hideLabel,
      'data-layer-id': n.id, 'data-layer-act': 'hide',
      onclick: () => ed.change(() => { n.hidden = !n.hidden; }),
      onkeydown: onRowKey(row, 'hide', n.id),
    });
    const lockSvg = n.locked
      ? '<svg class="layer-glyph" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.2" rx="1.4" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.35"/><path d="M5.5 7V5.1a2.5 2.5 0 0 1 5 0V7" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/></svg>'
      : '<svg class="layer-glyph" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7.2" width="9" height="6" rx="1.4" fill="none" stroke="currentColor" stroke-width="1.35"/><path d="M5.5 7.2V5a2.5 2.5 0 0 1 4.6-1.3" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/></svg>';
    const lockLabel = t('layer.lock', { name: label });
    const lockBtn = el('button', {
      type: 'button', class: 'layer-act',
      html: lockSvg,
      'aria-pressed': String(Boolean(n.locked)),
      'aria-label': lockLabel, title: lockLabel,
      'data-layer-id': n.id, 'data-layer-act': 'lock',
      onclick: () => ed.change(() => { n.locked = !n.locked; }),
      onkeydown: onRowKey(row, 'lock', n.id),
    });
    row.append(selectBtn, hideBtn, lockBtn);
    rows.set(n.id, row);
    list.append(row);
  }
  for (const e of edges) {
    const label = edgeLabel(ed.scene, e);
    const selected = ed.selection.has(e.id);
    const row = el('li', { class: `layer${selected ? ' on' : ''}` });
    const selectBtn = el('button', {
      type: 'button', class: 'layer-select',
      'aria-pressed': String(selected),
      'data-layer-id': e.id, 'data-layer-act': 'select',
      onclick: (ev) => pick(ev, e.id),
      onkeydown: onRowKey(row, 'select', e.id),
    }, [
      el('span', { class: 't', text: label }),
      el('span', { class: 'kind', text: t('layer.edge') }),
    ]);
    row.append(selectBtn);
    rows.set(e.id, row);
    list.append(row);
  }
  box.append(list);

  if (restore) {
    const match = [...box.querySelectorAll('button[data-layer-id]')].find(
      (btn) => btn.dataset.layerId === restore.id && btn.dataset.layerAct === restore.act,
    );
    // The object may be gone: stay at its place in the list.
    const near = list.children[Math.min(restore.row, list.children.length - 1)];
    (match || near.querySelector('.layer-select')).focus();
  }
}

function updateConnectState() {
  const from = document.getElementById('connect-from');
  const to = document.getElementById('connect-to');
  const go = document.getElementById('connect-go');
  if (!from || !to || !go) return;
  go.disabled = !from.value || !to.value || from.value === to.value;
}

export function setupConnect(ed) {
  const from = document.getElementById('connect-from');
  const to = document.getElementById('connect-to');
  const fromSide = document.getElementById('connect-from-side');
  const toSide = document.getElementById('connect-to-side');
  const go = document.getElementById('connect-go');
  if (!from || !to || !fromSide || !toSide || !go) return;
  from.addEventListener('change', updateConnectState);
  to.addEventListener('change', updateConnectState);
  go.addEventListener('click', () => {
    if (!from.value || !to.value || from.value === to.value) return;
    ed.addEdge(from.value, to.value, fromSide.value || null, toSide.value || null);
  });
}

export function drawConnect(ed) {
  const from = document.getElementById('connect-from');
  const to = document.getElementById('connect-to');
  const fromSide = document.getElementById('connect-from-side');
  const toSide = document.getElementById('connect-to-side');
  const go = document.getElementById('connect-go');
  if (!from || !to || !fromSide || !toSide || !go) return;

  const nodes = ed.scene.nodes || [];
  const ids = new Set(nodes.map((n) => n.id));
  const prevFrom = ids.has(from.value) ? from.value : '';
  const prevTo = ids.has(to.value) ? to.value : '';
  const prevFromSide = fromSide.value || '';
  const prevToSide = toSide.value || '';

  const names = choiceNames(ed.scene);
  for (const sel of [from, to]) sel.replaceChildren(...nodes.map((n, i) => el('option', { value: n.id, text: names[i] })));

  if (nodes.length) {
    const selectedNode = nodes.find((n) => ed.selection.has(n.id));
    from.value = prevFrom || selectedNode?.id || nodes[0].id;
    const alt = nodes.find((n) => n.id !== from.value);
    to.value = (prevTo && prevTo !== from.value) ? prevTo : (alt ? alt.id : nodes[0].id);
  }

  const fillSides = (sel, current) => {
    sel.replaceChildren();
    for (const s of SIDES) sel.append(el('option', { value: s, text: sideName(s), selected: s === current }));
    sel.value = current;
  };
  fillSides(fromSide, prevFromSide);
  fillSides(toSide, prevToSide);

  const disabled = nodes.length < 2;
  from.disabled = disabled;
  to.disabled = disabled;
  fromSide.disabled = disabled;
  toSide.disabled = disabled;
  updateConnectState();
}
