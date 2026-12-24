/* What a person would call the things on the canvas. Ids such as "n25" are ours alone. */

import { getLang, name, t } from './i18n.js';
import { iconLabel } from './icon-names.js';
import { center, pointInNode } from './scene.js';

const LONGEST = 24;

const clip = (text) => (text.length > LONGEST ? `${text.slice(0, LONGEST).trimEnd()}…` : text);

const firstLine = (n) => (n.text || '').split('\n')[0].trim();

/** The topmost text drawn inside a shape, which reads as its heading. */
function headingIn(scene, shape) {
  let heading = null;
  for (const n of scene.nodes) {
    if (n.type === 'text' && n !== shape && !n.hidden && firstLine(n) && !(heading?.y <= n.y) && pointInNode(shape, ...center(n))) heading = n;
  }
  return heading ? firstLine(heading) : '';
}

const labelOf = (scene, n) => firstLine(n) || (n.type === 'icon' ? iconLabel(n.icon) : headingIn(scene, n));

/** Its text, its icon or the text drawn in it, or that it has none of them. */
export function nodeLabel(scene, n) {
  return labelOf(scene, n) || t('layer.empty');
}

/** The same as one end of a connector: without any of them, its kind has to do. */
export function endName(scene, id) {
  const node = scene.nodes.find((n) => n.id === id);
  return node ? labelOf(scene, node) || name('node', node.type) : '?';
}

/** What a connector joins, with its own label after it. */
export function edgeLabel(scene, e) {
  return [`${endName(scene, e.from)} → ${endName(scene, e.to)}`, e.label].filter(Boolean).join(getLang() === 'zh' ? '：' : ': ');
}

/** Kind and label together, for a sentence about it: Box "Quality check". */
export function objectName(scene, id) {
  const quote = (kind, label) => (getLang() === 'zh' ? `${kind}「${clip(label)}」` : `${kind} "${clip(label)}"`);
  const node = scene.nodes.find((n) => n.id === id);
  if (node) {
    const label = labelOf(scene, node);
    return label ? quote(name('node', node.type), label) : name('node', node.type);
  }
  const edge = (scene.edges || []).find((e) => e.id === id);
  return edge ? quote(t('layer.edge'), edgeLabel(scene, edge)) : id;
}

/** A name for each object to choose it by in a list. Those that would read the same are numbered. */
export function choiceNames(scene) {
  const used = new Map();
  return scene.nodes.map((n) => {
    const label = clip(labelOf(scene, n));
    const kind = name('node', n.type);
    const plain = label ? (getLang() === 'zh' ? `${label}（${kind}）` : `${label} (${kind})`) : kind;
    const count = (used.get(plain) || 0) + 1;
    used.set(plain, count);
    return count > 1 ? `${plain} ${count}` : plain;
  });
}
