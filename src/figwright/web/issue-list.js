/* The layout notes behind the badge in the status bar: one row per note, which selects what it is about. */

import { announce, el } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
import { t } from './i18n.js';
import { keepFocus } from './keep-place.js';
import { say } from './notes.js';
import { objectName } from './object-names.js';
import { placeBeside } from './popover.js';

const KNOWN = ['off_canvas', 'text_overflow', 'tiny_text', 'overlap', 'edge_through_node'];

/** One note as a sentence about things by the names they show, not by their ids. */
export function issueText(scene, issue) {
  if (!KNOWN.includes(issue.code)) return say(issue.message);
  const [a, b] = issue.ids.map((id) => objectName(scene, id));
  return t(`issue.${issue.code}`, { a, b });
}

const badge = () => document.getElementById('issues');
let list = null;

function select(ed, ids) {
  ed.selection = new Set(ids.filter((id) => ed.byId(id)));
  ed.render({ overlay: true, props: true, layersSelection: true });
}

function fill(ed) {
  list.setAttribute('aria-label', t('issue.title'));
  list.replaceChildren(el('ul', {}, ed.issues.map((issue, i) => el('li', {}, [el('button', {
    type: 'button', class: issue.severity === 'error' ? 'bad' : '', autofocus: i === 0,
    text: issueText(ed.scene, issue), onclick: () => select(ed, issue.ids),
  })]))));
}

/** Show how many notes there are, and bring an open list up to date. */
export function drawIssues(ed) {
  const n = ed.issues.length;
  badge().classList.toggle('bad', ed.issues.some((i) => i.severity === 'error'));
  badge().textContent = n ? t(n === 1 ? 'issue.one' : 'issue.count', { n }) : '';
  if (!n) list.hidePopover();
  else if (list.matches(':popover-open')) keepFocus(list, () => fill(ed), badge());
}

export function setupIssues(ed) {
  list = el('div', { id: 'issue-list', class: 'issue-pop glass', popover: 'auto', role: 'dialog' });
  document.body.append(list);
  badge().setAttribute('popovertarget', list.id);
  badge().setAttribute('aria-haspopup', 'dialog');
  list.addEventListener('beforetoggle', (e) => {
    if (e.newState !== 'open') return;
    fill(ed);
    placeBeside(list, badge());
  });
  on(EVENTS.LANG, () => { if (ed.issues) drawIssues(ed); });
}

export function announceIssues(ed) { if (ed.issues.length) announce(badge().textContent, 'polite'); }
