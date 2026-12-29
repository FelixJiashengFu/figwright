/* The drawing shortcuts. Single-character tool keys run only while focus is on the canvas
 * and single-key shortcuts are enabled; modifier shortcuts work across the Draw tab. */

import { singleKeyShortcutsEnabled } from './appearance.js';

const TOOLS = { v: 'select', c: 'connect', t: 'text', n: 'note' };
const ARROWS = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, -1], arrowdown: [0, 1] };
const PAN = 40;   // screen pixels a plain arrow moves the view

const COMMANDS = {
  z: (ed) => ed.undo(), 'shift+z': (ed) => ed.redo(), y: (ed) => ed.redo(),
  d: (ed) => ed.duplicate(), a: selectAll,
  g: (ed) => ed.group(), 'shift+g': (ed) => ed.ungroup(),
};
const HISTORY = ['z', 'shift+z', 'y'];

const WRITING = 'textarea, [contenteditable=true], input:not([type=checkbox], [type=color], [type=range], [type=file])';
/** Controls that use the arrows and letters to change their own value. */
const CHOOSING = 'select, input[type=range]';

function selectAll(ed) {
  for (const n of ed.scene.nodes) if (!n.locked && !n.hidden && (n.type !== 'note' || ed.showNotes)) ed.selection.add(n.id);
  ed.render({ overlay: true, props: true, layersSelection: true });
}

/** A property field with nothing typed since it was drawn has no undo of its own. */
const untouched = (field) => Boolean(field.closest('#props')) && field.value === field.defaultValue;

function nudge(ed, dx, dy) {
  const nodes = ed.movingNodes();
  if (!nodes.length) return false;
  ed.change(
    () => { for (const n of nodes) { n.x += dx; n.y += dy; } },
    undefined,
    { dirtyNodes: nodes.map((n) => n.id), overlay: true, propsCoords: true },
  );
  return true;
}

function onCanvas(ed) {
  const wrap = ed?.wrap || document.getElementById('canvas-wrap');
  const active = document.activeElement;
  return Boolean(wrap && active && (active === wrap || wrap.contains(active)));
}

/** Carry out one key press. True when the key was used up. */
function press(ed, e) {
  const { target } = e;
  const key = e.key.toLowerCase();
  const field = target.closest(WRITING);
  if (e.metaKey || e.ctrlKey) {
    const combo = `${e.shiftKey ? 'shift+' : ''}${key}`;
    if (!COMMANDS[combo] || (field && !(HISTORY.includes(combo) && untouched(field)))) return false;
    COMMANDS[combo](ed);
    return true;
  }
  if (field || target.closest(CHOOSING)) return false;
  if (key === 'delete' || key === 'backspace') {
    ed.remove([...ed.selection]);
    return true;
  }
  if (key === 'escape') {
    ed.selection.clear();
    ed.setTool('select');
    return false;
  }
  // Enter on a button presses that button.
  if (key === 'enter' && ed.selection.size === 1 && (target === ed.wrap || target === document.body)) {
    ed.editText([...ed.selection][0]);
    return true;
  }
  if (TOOLS[key]) {
    if (!singleKeyShortcutsEnabled() || !onCanvas(ed)) return false;
    ed.setTool(TOOLS[key]);
    return true;
  }
  if (!ARROWS[key]) return false;
  const [dx, dy] = ARROWS[key];
  if (ed.selection.size) return nudge(ed, dx * (e.shiftKey ? 10 : 1), dy * (e.shiftKey ? 10 : 1));
  // In a side panel the arrows scroll the panel.
  if (target.closest('.side')) return false;
  const far = PAN * (e.shiftKey ? 5 : 1);
  ed.panBy(-dx * far, -dy * far);
  return true;
}

export function setupKeys(ed) {
  document.addEventListener('keydown', (e) => {
    if (e.defaultPrevented || e.isComposing || e.altKey || ed.drag) return;
    if (document.body.dataset.tab !== 'draw' || document.querySelector('dialog[open], :popover-open')) return;
    if (press(ed, e)) e.preventDefault();
  });
}
