/* Drop a file anywhere in the window and it opens in the right place. */

import { el, showTab, toast } from './core/dom.js';
import { t } from './i18n.js';
import { icon } from './shell.js';

const TABLE = /\.(csv|tsv|xlsx|xlsm)$/i;
const SOURCE = /\.(pdf|docx|txt|md|tex)$/i;
const FIGURE = /\.(svg|figwright)$/i;
const PICTURE = /\.(png|jpe?g|webp|tiff?|bmp|gif)$/i;

/**
 * Where a file belongs, from its name, MIME type, the open tab and (for JSON,
 * which can be a table, a figure or a chart project) its first few kilobytes.
 * Returns the id of the file input that already knows how to open it.
 */
export function routeFile({ name = '', type = '' }, tab = 'draw', head = '') {
  if (/\.json$/i.test(name) || type === 'application/json') {
    if (/"app"\s*:\s*"figwright-chart"/.test(head)) return 'table-file';
    if (/"app"\s*:\s*"figwright"|"nodes"\s*:\s*\[/.test(head)) return 'import-file';
    return 'table-file';
  }
  if (FIGURE.test(name) || type === 'image/svg+xml') return 'import-file';
  if (PICTURE.test(name) || type.startsWith('image/')) return tab === 'image' ? 'lab-file' : 'import-file';
  if (TABLE.test(name)) return 'table-file';
  // On the chart page a .txt is a table; elsewhere it is something to read.
  if (/\.txt$/i.test(name) && tab === 'plot') return 'table-file';
  if (SOURCE.test(name)) return 'source-file';
  return null;
}

const TAB_OF = { 'table-file': 'plot', 'lab-file': 'image', 'import-file': 'draw', 'source-file': 'draw' };

export async function openFile(file) {
  const tab = document.body.dataset.tab;
  const head = /json/i.test(`${file.name} ${file.type}`) ? await file.slice(0, 4096).text() : '';
  const target = routeFile(file, tab, head);
  const input = target && document.getElementById(target);
  if (!input) { toast(t('drop.unknown', { name: file.name }), true); return; }
  if (tab !== TAB_OF[target]) showTab(TAB_OF[target]);
  const list = new DataTransfer();
  list.items.add(file);
  input.files = list.files;
  input.dispatchEvent(new Event('change', { bubbles: true }));
}

export function setupDrops() {
  const rows = [['charts', 'drop.table'], ['draw', 'drop.figure'], ['image', 'drop.picture'], ['open', 'drop.source']];
  const veil = el('div', { id: 'drop-veil', class: 'drop-veil hidden', 'aria-hidden': 'true' });
  document.body.append(veil);
  const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes('Files');
  let depth = 0;
  const show = (on) => {
    if (on && veil.classList.contains('hidden')) {
      veil.replaceChildren(el('div', {}, [
        el('strong', { text: t('drop.title') }),
        el('ul', {}, rows.map(([glyph, key]) => el('li', { html: `${icon(glyph)}<span>${t(key)}</span>` }))),
      ]));
    }
    veil.classList.toggle('hidden', !on);
  };
  window.addEventListener('dragenter', (e) => { if (hasFiles(e)) { depth++; show(true); } });
  window.addEventListener('dragleave', (e) => { if (hasFiles(e) && --depth <= 0) { depth = 0; show(false); } });
  window.addEventListener('dragover', (e) => { if (hasFiles(e)) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; } });
  window.addEventListener('drop', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    e.stopPropagation();
    depth = 0;
    show(false);
    if (document.getElementById('dialog').open) return;
    const file = e.dataTransfer.files[0];
    if (file) openFile(file);
  }, true);
}
