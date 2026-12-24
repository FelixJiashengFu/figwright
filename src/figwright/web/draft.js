/* Unsaved work survives a closed tab, a crash or a restart.
 *
 * Each open tab keeps its own draft in IndexedDB, on this computer only. A tab
 * holds a named lock while it is alive, so a second window never offers to
 * "recover" the figure you are still drawing in the first one.
 */

import { el, status } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
import { state } from './core/state.js';
import { getLang, t } from './i18n.js';

const DB = 'figwright';
const STORE = 'drafts';
const TAB_KEY = 'fw.tab-id';
const LOCK = 'fw-draft-';
const EVERY = 2500;
const KEEP_DAYS = 14;
const KEEP_COUNT = 6;

/** Which stored drafts to offer and which to throw away. Newest first. */
export function sortDrafts(drafts, liveIds, now = Date.now()) {
  const live = new Set(liveIds);
  const idle = drafts.filter((d) => !live.has(d.id)).sort((a, b) => b.savedAt - a.savedAt);
  const fresh = (d, i) => i < KEEP_COUNT && now - d.savedAt < KEEP_DAYS * 86400e3 && d.scene?.nodes?.length;
  return { offer: idle.filter(fresh), drop: idle.filter((d, i) => !fresh(d, i)).map((d) => d.id) };
}

/** "3 minutes ago", in the interface language. */
export function ago(ms, lang) {
  const f = new Intl.RelativeTimeFormat(lang === 'zh' ? 'zh-CN' : 'en', { numeric: 'auto' });
  const minutes = Math.round(ms / 60e3);
  if (minutes < 1) return lang === 'zh' ? '刚刚' : 'just now';
  if (minutes < 60) return f.format(-minutes, 'minute');
  if (minutes < 48 * 60) return f.format(-Math.round(minutes / 60), 'hour');
  return f.format(-Math.round(minutes / 1440), 'day');
}

let opening = null;
function open() {
  opening ||= new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: 'id' });
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
  return opening;
}

async function store(mode, run) {
  const db = await open();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, mode);
    const req = run(tx.objectStore(STORE));
    tx.oncomplete = () => resolve(req.result);
    tx.onerror = tx.onabort = () => reject(tx.error);
  });
}

const put = (draft) => store('readwrite', (s) => s.put(draft));
const drop = (id) => store('readwrite', (s) => s.delete(id));
const all = () => store('readonly', (s) => s.getAll());

/** Take this tab's lock for as long as the page lives. Resolves to its id. */
async function claimTab() {
  let id = '';
  try { id = sessionStorage.getItem(TAB_KEY) || ''; } catch { /* a new id each visit */ }
  const hold = (name) => new Promise((resolve) => {
    navigator.locks.request(LOCK + name, { ifAvailable: true }, (lock) => {
      resolve(Boolean(lock));
      return lock ? new Promise(() => {}) : undefined;
    });
  });
  // A duplicated tab starts with its twin's session storage, lock included.
  const fresh = () => Array.from(crypto.getRandomValues(new Uint32Array(2)), (n) => n.toString(36)).join('');
  if (!id || (navigator.locks && !(await hold(id)))) {
    id = fresh();
    if (navigator.locks) await hold(id);
  }
  try { sessionStorage.setItem(TAB_KEY, id); } catch { /* fine */ }
  return id;
}

async function liveTabs(own) {
  if (!navigator.locks) return [];
  const { held } = await navigator.locks.query();
  return held.filter((l) => l.name.startsWith(LOCK)).map((l) => l.name.slice(LOCK.length)).filter((id) => id !== own);
}

function offer(draft, restore, discard) {
  const bar = document.getElementById('draft-bar');
  const hide = () => { bar.classList.add('hidden'); bar.replaceChildren(); };
  const draw = () => {
    const title = draft.scene.title || draft.project?.name || t('untitled');
    bar.replaceChildren(
      el('span', { class: 'grow', text: t('draft.found', { title, when: ago(Date.now() - draft.savedAt, getLang()) }) }),
      el('button', { class: 'primary', id: 'draft-restore', text: t('draft.restore'), onclick: () => { hide(); restore(); } }),
      el('button', { id: 'draft-discard', text: t('draft.discard'), onclick: () => { hide(); discard(); } }),
    );
  };
  draw();
  bar.classList.remove('hidden');
  const stop = on(EVENTS.LANG, () => (bar.classList.contains('hidden') ? stop() : draw()));
}

export async function setupDraft() {
  const ed = state.editor;
  if (typeof indexedDB === 'undefined') return;
  let id;
  let waiting = null;    // a draft on offer, not yet restored or discarded
  let written = null;    // the revision in the store

  const save = async () => {
    const work = ed.dirty && (ed.scene.nodes.length || ed.scene.edges.length);
    if (work && written !== ed.revision && !ed.drag) {
      // This tab may still be offering its own earlier draft: keep that one aside.
      if (waiting?.id === id) { waiting = { ...waiting, id: `${id}-earlier` }; await put(waiting); }
      const revision = ed.revision;
      await put({ id, scene: ed.scene, project: state.project, savedAt: Date.now() });
      written = revision;
    } else if (!work && written !== null) {
      written = null;
      await drop(id);
    }
  };
  const quietly = () => { save().catch(() => { /* storage full or blocked: saving to a project still works */ }); };

  try {
    id = await claimTab();
    const { offer: found, drop: stale } = sortDrafts(await all(), await liveTabs(id));
    for (const old of stale) await drop(old);
    if (found.length && !ed.dirty) {
      waiting = found[0];
      offer(waiting, () => {
        const { id: from, scene, project } = waiting;
        waiting = null;
        state.project = project || null;
        ed.load(scene, { fresh: true });
        status(t('draft.restored'));
        save().then(() => (from === id ? undefined : drop(from))).catch(() => {});
      }, () => { const { id: from } = waiting; waiting = null; drop(from).catch(() => {}); });
    }
  } catch { return; }
  setInterval(quietly, EVERY);
  document.addEventListener('visibilitychange', () => { if (document.hidden) quietly(); });
  window.addEventListener('pagehide', quietly);
}
