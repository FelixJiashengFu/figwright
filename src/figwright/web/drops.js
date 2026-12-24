/* Drop a file anywhere in the window and it opens in the right place. */

import { el, icon, showTab, toast } from './core/dom.js';
import { t } from './i18n.js';
import { importFigure } from './projects.js';

const TABLE = /\.(csv|tsv|xlsx|xlsm)$/i;
const SOURCE = /\.(pdf|docx|txt|md|tex)$/i;
const FIGURE = /\.(svg|figwright)$/i;
const READ = 32 * 1024 * 1024;
const PICTURE = /\.(png|jpe?g|webp|tiff?|bmp|gif)$/i;

/** Whether the text of a JSON file is a figure. The rest are tables and chart projects. */
function isFigure(text) {
  try {
    const data = JSON.parse(text);
    if (data?.app) return data.app === 'figwright';
    return Array.isArray(data?.nodes) || Array.isArray(data?.scene?.nodes);
  } catch {
    // Only the start of a very large file is read.
    return /"app"\s*:\s*"figwright"|"nodes"\s*:\s*\[/.test(text) && !/"app"\s*:\s*"figwright-chart"/.test(text);
  }
}

/**
 * Where a file belongs, from its name, MIME type, the open tab and (for JSON,
 * which can be a table, a figure or a chart project) its text.
 * Returns the id of the file input that already knows how to open it.
 */
export function routeFile({ name = '', type = '' }, tab = 'draw', text = '') {
  if (/\.json$/i.test(name) || type === 'application/json') {
    return /\.figwright\.json$/i.test(name) || isFigure(text) ? 'import-file' : 'table-file';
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

/** Resolves to whether the file was passed on to be opened. */
export async function openFile(file) {
  const tab = document.body.dataset.tab;
  const text = /json/i.test(`${file.name} ${file.type}`) ? await file.slice(0, READ).text() : '';
  const target = routeFile(file, tab, text);
  const input = target && document.getElementById(target);
  if (!input) { toast(t('drop.unknown', { name: file.name }), true); return false; }
  if (tab !== TAB_OF[target]) showTab(TAB_OF[target]);
  if (target === 'import-file') return importFigure(file);
  const list = new DataTransfer();
  list.items.add(file);
  input.files = list.files;
  input.dispatchEvent(new Event('change', { bubbles: true }));
  return true;
}

export function setupDrops() {
  const rows = [['charts', 'drop.table'], ['draw', 'drop.figure'], ['image', 'drop.picture'], ['open', 'drop.source']];
  const veil = el('div', { id: 'drop-veil', class: 'drop-veil hidden', 'aria-hidden': 'true' });
  document.body.append(veil);
  // Chrome also calls a thumbnail dragged within the page a file.
  let ours = false;
  window.addEventListener('dragstart', () => { ours = true; }, true);
  window.addEventListener('dragend', () => { ours = false; }, true);
  const carriesFiles = (e) => [...(e.dataTransfer?.types || [])].includes('Files');
  const hasFiles = (e) => !ours && carriesFiles(e);
  const blocked = () => document.getElementById('dialog').open;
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
  window.addEventListener('dragenter', (e) => { if (hasFiles(e)) { depth++; show(!blocked()); } });
  window.addEventListener('dragleave', (e) => { if (hasFiles(e) && --depth <= 0) { depth = 0; show(false); } });
  window.addEventListener('dragover', (e) => { if (hasFiles(e)) { e.preventDefault(); e.dataTransfer.dropEffect = blocked() ? 'none' : 'copy'; } });
  window.addEventListener('drop', async (e) => {
    if (!carriesFiles(e)) return;
    e.preventDefault();
    e.stopPropagation();
    if (ours) return;
    depth = 0;
    show(false);
    const [file, ...more] = e.dataTransfer.files;
    if (!file || blocked()) return;
    const opened = await openFile(file);
    // Last, because changing the page takes the message away and opening a picture has one of its own.
    if (opened && more.length) toast(t('drop.first', { name: file.name }));
  }, true);
}
