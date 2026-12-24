/* Unsaved work survives a closed tab, a crash or a restart.
 *
 * Each open tab keeps its own draft in IndexedDB, on this computer only. A tab
 * holds a named lock while it is alive, so a second window never offers to
 * "recover" the figure you are still drawing in the first one. Browsers give
 * locks to secure pages only; over plain http the tabs ask each other instead.
 */

import { announce, el, status } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
import { state } from './core/state.js';
import { getLang, t } from './i18n.js';
import { confirmReplacement } from './projects.js';

const DB = 'figwright';
const STORE = 'drafts';
const TAB_KEY = 'fw.tab-id';
const SAVED_KEY = 'fw.saved-at';
const LOCK = 'fw-draft-';
const EVERY = 2500;
const ANSWER_MS = 250;
const KEEP_DAYS = 14;
const KEEP_COUNT = 6;

/** Which stored drafts to offer and which to throw away. Newest first. `saved` is this tab's last save to a project. */
export function sortDrafts(drafts, liveIds, now = Date.now(), saved = {}) {
  const live = new Set(liveIds);
  // A page reloaded right after a save may not have had time to delete its draft.
  const inProject = (d) => d.id === saved.id && d.savedAt <= saved.at;
  const idle = drafts.filter((d) => !live.has(d.id)).sort((a, b) => b.savedAt - a.savedAt);
  const fresh = (d, i) => i < KEEP_COUNT && now - d.savedAt < KEEP_DAYS * 86400e3 && d.scene?.nodes?.length && !inProject(d);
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

/** Ask the other tabs who they are, and wait a moment for the answers. */
function askTabs() {
  return new Promise((resolve) => {
    const ids = [];
    const line = new globalThis.BroadcastChannel(LOCK);
    line.onmessage = (e) => { if (e.data?.id) ids.push(e.data.id); };
    line.postMessage('who');
    // In steps, because a page that is busy loading would find the whole time gone before it has read an answer.
    let steps = 5;
    const step = () => {
      if (steps--) { setTimeout(step, ANSWER_MS / 5); return; }
      line.close();
      resolve(ids);
    };
    step();
  });
}

function answerTabs(id) {
  const line = new globalThis.BroadcastChannel(LOCK);
  line.onmessage = (e) => { if (e.data === 'who') line.postMessage({ id }); };
}

/** Name this tab for as long as the page lives. Resolves to its id and the ids of the other open tabs. */
export async function claimTab() {
  let id = '';
  try { id = sessionStorage.getItem(TAB_KEY) || ''; } catch { /* a new id each visit */ }
  const fresh = () => Array.from(crypto.getRandomValues(new Uint32Array(2)), (n) => n.toString(36)).join('');
  let others;
  // A duplicated tab starts with its twin's session storage, id included.
  if (navigator.locks) {
    const hold = (name) => new Promise((resolve) => {
      navigator.locks.request(LOCK + name, { ifAvailable: true }, (lock) => {
        resolve(Boolean(lock));
        return lock ? new Promise(() => {}) : undefined;
      });
    });
    if (!id || !(await hold(id))) { id = fresh(); await hold(id); }
    const { held } = await navigator.locks.query();
    others = held.filter((l) => l.name.startsWith(LOCK)).map((l) => l.name.slice(LOCK.length)).filter((other) => other !== id);
  } else {
    others = await askTabs();
    if (!id || others.includes(id)) id = fresh();
    answerTabs(id);
  }
  try { sessionStorage.setItem(TAB_KEY, id); } catch { /* fine */ }
  return { id, others };
}

/** Show the bar for one draft. `restore` resolves to false when the user thinks better of it. */
function offer(draft, restore, discard) {
  const bar = document.getElementById('draft-bar');
  const found = () => t('draft.found', {
    title: draft.scene.title || draft.project?.name || t('untitled'), when: ago(Date.now() - draft.savedAt, getLang()),
  });
  const draw = () => bar.replaceChildren(
    el('span', { class: 'grow', text: found() }),
    el('button', { class: 'primary', id: 'draft-restore', text: t('draft.restore'), onclick: restore }),
    el('button', { id: 'draft-discard', text: t('draft.discard'), onclick: discard }),
  );
  draw();
  bar.classList.remove('hidden');
  announce(found());
  const stop = on(EVENTS.LANG, draw);
  return () => { stop(); bar.classList.add('hidden'); bar.replaceChildren(); };
}

export async function setupDraft() {
  const ed = state.editor;
  if (typeof indexedDB === 'undefined') return;
  let id;
  let waiting = [];      // drafts on offer, not yet restored or discarded, newest first
  let written = null;    // the revision in the store

  const save = async () => {
    const work = ed.dirty && (ed.scene.nodes.length || ed.scene.edges.length);
    if (work && written !== ed.revision && !ed.drag) {
      // This tab may still be offering its own earlier draft: keep that one aside.
      const earlier = waiting.find((d) => d.id === id);
      if (earlier) { earlier.id = `${id}-${earlier.savedAt}`; await put(earlier); }
      const revision = ed.revision;
      await put({ id, scene: ed.scene, project: state.project, savedAt: Date.now() });
      written = revision;
    } else if (!work && written !== null) {
      written = null;
      await drop(id);
    }
  };
  const quietly = () => { save().catch(() => { /* storage full or blocked: saving to a project still works */ }); };

  const showNext = () => {
    const [draft] = waiting;
    if (!draft) return;
    const hide = offer(draft, async () => {
      if (!(await confirmReplacement())) return;
      hide();
      waiting.shift();
      state.project = draft.project || null;
      ed.load(draft.scene, { fresh: true });
      status(t('draft.restored'));
      const from = draft.id;
      save().then(() => (from === id ? undefined : drop(from))).catch(() => {});
      showNext();
      ed.wrap.focus();
    }, () => {
      hide();
      waiting.shift();
      drop(draft.id).catch(() => {});
      showNext();
      const box = document.getElementById('prompt');
      (document.getElementById('draft-discard') || (box.offsetParent ? box : ed.wrap)).focus();
    });
  };

  try {
    const tab = await claimTab();
    id = tab.id;
    let at = 0;
    try { at = Number(sessionStorage.getItem(SAVED_KEY)); } catch { /* nothing was noted */ }
    const { offer: found, drop: stale } = sortDrafts(await all(), tab.others, Date.now(), { id, at });
    for (const old of stale) await drop(old);
    if (found.length && !ed.dirty) {
      waiting = found;
      showNext();
    }
  } catch { return; }
  on(EVENTS.SAVED, () => {
    // This tab's stored draft may still be the one on offer, which this save has nothing to do with.
    if (ed.dirty || waiting.some((d) => d.id === id)) return;
    try { sessionStorage.setItem(SAVED_KEY, String(Date.now())); } catch { /* the draft goes a little later */ }
    written = null;
    drop(id).catch(() => {});
  });
  setInterval(quietly, EVERY);
  document.addEventListener('visibilitychange', () => { if (document.hidden) quietly(); });
  window.addEventListener('pagehide', quietly);
}
