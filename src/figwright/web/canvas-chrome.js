/* Canvas chrome: inline #editing text box, toolbar button/select bindings, viewport resize/tab sync, and file drop. */

import { EVENTS, on } from './core/events.js';
import { importFigure } from './projects.js';
import * as S from './scene.js';

export function editText(ed, id) {
  const node = (ed.scene?.nodes || []).find((n) => n.id === id);
  if (!node || node.locked || ['image', 'bilayer', 'path'].includes(node.type)) return;
  const wrap = document.getElementById('editing');
  const area = wrap?.querySelector('textarea');
  if (!wrap || !area) return;
  const box = S.textArea(node, ed.scene.style || {});
  const ns = S.nodeStyle(node, ed.scene.style || {});
  wrap.classList.remove('hidden');
  wrap.style.left = `${ed.pan.x + box.x * ed.zoom}px`;
  wrap.style.top = `${ed.pan.y + box.y * ed.zoom}px`;
  area.style.width = `${Math.max(60, box.w * ed.zoom)}px`;
  area.style.height = `${Math.max(26, box.h * ed.zoom)}px`;
  area.style.fontSize = `${ns.fs * ed.zoom}px`;
  Object.assign(area.style, { textAlign: box.align, fontWeight: ns.bold ? '700' : '400', fontStyle: ns.italic ? 'italic' : '' });
  area.value = node.text || '';
  area.focus();
  area.select();
  const finish = (keep, restoreFocus) => {
    area.removeEventListener('blur', onBlur);
    area.removeEventListener('keydown', onKey);
    wrap.classList.add('hidden');
    if (keep && area.value !== (node.text || '')) ed.change(() => { node.text = area.value; });
    if (restoreFocus) ed.wrap.focus?.();
  };
  const onBlur = () => finish(true);
  const onKey = (e) => {
    // Save, export and the command search are the app's own: keep the text, then let them through.
    const ours = (e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && ['s', 'e', 'k'].includes(e.key.toLowerCase());
    if (ours && !e.isComposing) { finish(true, true); return; }
    e.stopPropagation();
    if (e.key === 'Escape') { e.preventDefault(); finish(false, true); }
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); finish(true, true); }
  };
  area.addEventListener('blur', onBlur);
  area.addEventListener('keydown', onKey);
}

export function setupChrome(ed, { importFile = importFigure } = {}) {
  for (const b of document.querySelectorAll?.('#toolbar button[data-tool]') || []) {
    b.addEventListener('click', () => ed.setTool(b.dataset.tool));
  }
  document.getElementById('undo')?.addEventListener('click', () => ed.undo());
  document.getElementById('redo')?.addEventListener('click', () => ed.redo());
  document.getElementById('zoom-in')?.addEventListener('click', () => ed.setZoom(ed.zoom * 1.2));
  document.getElementById('zoom-out')?.addEventListener('click', () => ed.setZoom(ed.zoom / 1.2));
  document.getElementById('zoom-fit')?.addEventListener('click', () => { ed.fit(); ed.render({ viewport: true, overlay: true }); });
  const addFrom = (id, add) => document.getElementById(id)?.addEventListener('change', (e) => {
    const { value } = e.target;
    e.target.value = '';
    if (!value) return;
    ed.wrap.focus?.();   // the next keys are for the new object, not for the menu
    add(value);
  });
  addFrom('add-shape', (type) => ed.addNode(type));
  addFrom('add-icon', (icon) => ed.addNode('icon', undefined, icon));
  window.addEventListener('resize', () => { if (ed.fitted) ed.fit(); ed.render({ viewport: true, overlay: true }); });
  on(EVENTS.TAB, (e) => { if (e.detail === 'draw' && ed.needsFit) { ed.fit(); ed.render({ viewport: true, overlay: true }); } });
  ed.wrap.addEventListener('dragover', (e) => e.preventDefault());
  ed.wrap.addEventListener('drop', async (e) => {
    e.preventDefault();
    const file = e.dataTransfer?.files?.[0];
    if (file) await importFile(file);
  });
}
