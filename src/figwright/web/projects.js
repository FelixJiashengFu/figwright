/* Saved figures and their version history. The editor owns its unsaved scene. */

import { api } from './core/api.js';
import { busy, confirmBox, dialog, el, fail, markTall, prompt, showTab, status, toast } from './core/dom.js';
import { EVENTS, emit, on } from './core/events.js';
import { state } from './core/state.js';
import { getLang, t } from './i18n.js';

const zh = () => getLang() === 'zh';
let refreshRequest = 0;
let versionRequest = 0;
let workInProgress = false;

function when(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso || '';
  return d.toLocaleString(zh() ? 'zh-CN' : 'en-GB', { dateStyle: 'medium', timeStyle: 'short' });
}

function revision(rev) { return zh() ? `第 ${rev} 版` : `rev ${rev}`; }

/** May the figure on the canvas be replaced? Asks only when it holds unsaved work. */
export async function confirmReplacement() {
  if (!state.editor.dirty) return true;
  return confirmBox(
    zh() ? '当前图稿有未保存的修改。要继续替换它吗？' : 'This figure has unsaved changes. Replace it?',
    zh() ? '替换图稿' : 'Replace figure',
  );
}

// Project actions, including their confirmation dialogs, run one at a time.
async function projectAction(action) {
  if (workInProgress) return;
  workInProgress = true;
  try { await action(); } catch (err) { fail(err); }
  finally { busy(null); workInProgress = false; }
}

export async function refresh() {
  const request = ++refreshRequest;
  try {
    const out = await api.get('/api/projects');
    if (request !== refreshRequest) return;
    const box = document.getElementById('project-list');
    box.replaceChildren();
    if (!out.projects.length) {
      box.append(el('p', { class: 'empty-inline', text: zh() ? '还没有项目。画好图后点画布上方的「保存」。' : 'No projects yet. Draw a figure, then press Save above the canvas.' }));
    }
    for (const p of out.projects) {
      const card = el('div', { class: 'card', 'data-project': p.id });
      const label = `${t('open')} ${p.name || t('untitled')}`;
      card.append(el('button', { class: 'thumb-button', 'aria-label': label, title: label, onclick: () => openProject(p.id) }, [
        el('img', { class: 'thumb', src: `/api/projects/${p.id}/thumb.svg?rev=${p.rev}`, alt: '', loading: 'lazy', onload: markTall }),
      ]));
      card.append(el('div', { class: 'body' }, [
        el('b', { text: p.name || t('untitled') }),
        el('span', { class: 'muted', text: `${when(p.updated)}${zh() ? '，' : ', '}${revision(p.rev)}` }),
      ]));
      card.append(el('div', { class: 'acts' }, [
        el('button', { text: t('open'), onclick: () => openProject(p.id) }),
        el('button', { text: t('duplicate'), onclick: () => projectAction(async () => {
          const copy = await api.send(`/api/projects/${p.id}/duplicate`, { name: zh() ? `${p.name || t('untitled')}（副本）` : `${p.name || t('untitled')} (copy)` });
          await refresh();
          focusCard(copy.id);
          toast(zh() ? `已复制「${p.name || t('untitled')}」` : `Duplicated "${p.name || t('untitled')}"`);
        }) }),
        el('button', { class: 'danger', text: t('delete'), onclick: () => projectAction(async () => {
          if (!(await confirmBox(t('confirm.delete', { name: p.name || t('untitled') }), t('delete'), true))) return;
          const next = (card.nextElementSibling || card.previousElementSibling)?.dataset.project;
          await api.del(`/api/projects/${p.id}`);
          if (state.project?.id === p.id) {
            setProject(null);
            state.editor.markSaved(-1);
          }
          await refresh();
          focusCard(next);
          toast(zh() ? `已删除「${p.name || t('untitled')}」` : `Deleted "${p.name || t('untitled')}"`);
        }) }),
      ]));
      box.append(card);
    }
  } catch (err) { if (request === refreshRequest) fail(err); }
}

/** The list is drawn afresh after a change, so put the keyboard back where the change happened. */
function focusCard(id) {
  const card = [...document.querySelectorAll('#project-list .card')].find((node) => node.dataset.project === id);
  (card?.querySelector('button') || document.getElementById('proj-refresh')).focus();
}

function setProject(project) {
  state.project = project ? { id: project.id, name: project.name, rev: project.rev } : null;
  return versions();
}

async function loadProject(id) {
  busy(zh() ? '打开' : 'Opening');
  const out = await api.get(`/api/projects/${id}`);
  setProject(out);
  state.editor.load(out.scene, { silent: true });
  showTab('draw');
  status(`${out.name} · ${revision(out.rev)}`);
}

function openProject(id) {
  return projectAction(async () => { if (await confirmReplacement()) await loadProject(id); });
}

async function versions() {
  const request = ++versionRequest;
  const project = state.project;
  document.getElementById('proj-current').textContent = project?.name || '';
  const box = document.getElementById('version-list');
  box.replaceChildren();
  if (!project) {
    box.append(el('p', { class: 'empty-inline compact', text: zh() ? '打开或保存一个项目后，这里会列出它的旧版本。' : 'Open or save a project to see its older versions here.' }));
    return;
  }
  try {
    const out = await api.get(`/api/projects/${project.id}/versions`);
    if (request !== versionRequest) return;
    if (!out.versions.length) {
      box.append(el('p', { class: 'note', text: zh() ? '再次保存后，旧版本会列在这里。' : 'Older versions appear here after you save again.' }));
    }
    for (const v of out.versions) {
      box.append(el('div', { class: 'v' }, [
        el('span', { class: 'grow', text: `${revision(v.rev)} · ${when(v.at)}${v.label ? ' · ' + v.label : ''}` }),
        el('button', { text: t('restore'), onclick: () => projectAction(async () => {
          if (state.project?.id !== project.id || !(await confirmReplacement())) return;
          busy(t('restore'));
          const query = v.version_id ? `?version_id=${encodeURIComponent(v.version_id)}` : '';
          const got = await api.get(`/api/projects/${project.id}/versions/${v.index}${query}`);
          state.editor.load(got.scene);
          showTab('draw');
          toast(zh() ? '已载入旧版本，保存后才会覆盖当前版本' : 'Old version loaded. Save to replace the current version.');
        }) }),
      ]));
    }
  } catch (err) { if (request === versionRequest) fail(err); }
}

function finishSave(project, savedRevision) {
  state.editor.markSaved(savedRevision);
  setProject(project);
  emit(EVENTS.SAVED);
  status(`${t('saved')} · ${project.name} · ${revision(project.rev)}`);
  toast(t('saved'));
  if (document.body.dataset.tab === 'projects') refresh();
}

async function saveCopy(question = zh() ? '给这张图起个名字' : 'Name this figure', title = suggestedName()) {
  const ed = state.editor;
  const name = await prompt(question, title, t('cmd.save'));
  if (name === undefined) return;
  busy(t('draw.save'));
  const savedRevision = ed.revision;
  const out = await api.send('/api/projects', { name: name || ed.scene.title, scene: ed.scene });
  finishSave(out, savedRevision);
}

function suggestedName() {
  const original = state.project;
  return original ? `${original.name}${zh() ? '（副本）' : ' (copy)'}` : state.editor.scene.title || '';
}

export function saveProject(copy = false) {
  return projectAction(async () => {
    const ed = state.editor;
    if (copy || !state.project) { await saveCopy(); return; }
    if (!ed.dirty) { toast(t('saved')); return; }
    const savedRevision = ed.revision;
    const project = state.project;
    busy(t('draw.save'));
    try {
      const out = await api.send(`/api/projects/${project.id}`, {
        scene: ed.scene, base_rev: project.rev, snapshot: true,
      }, 'PUT');
      finishSave(out, savedRevision);
    } catch (err) {
      busy(null);
      if (err.code === 'conflict') await conflict(project.id);
      else if (err.code === 'not_found') {
        await saveCopy(zh() ? `项目「${project.name}」已被删除。起个名字，把这张图保存成新项目。`
          : `The project "${project.name}" was deleted. Name this figure to save it as a new project.`, project.name);
      } else throw err;
    }
  });
}

/** A divergent revision can be reloaded, copied, or explicitly replaced. */
async function conflict(id) {
  const choice = await dialog((box, close) => {
    box.append(el('h2', { text: zh() ? '版本冲突' : 'Version conflict' }));
    box.append(el('p', { text: t('conflict') }));
    box.append(el('div', { class: 'actions' }, [
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close() }),
      el('button', { text: t('conflict.reload'), onclick: () => close('reload') }),
      el('button', { text: t('conflict.overwrite'), onclick: () => close('overwrite') }),
      el('button', { class: 'primary', text: t('draw.saveCopy'), onclick: () => close('copy') }),
    ]));
  });
  if (choice === 'copy') await saveCopy();
  if (choice === 'reload' && await confirmReplacement()) await loadProject(id);
  if (choice === 'overwrite') {
    busy(t('draw.save'));
    const fresh = await api.get(`/api/projects/${id}`);
    const savedRevision = state.editor.revision;
    const out = await api.send(`/api/projects/${id}`, {
      scene: state.editor.scene, base_rev: fresh.rev, snapshot: true,
    }, 'PUT');
    finishSave(out, savedRevision);
  }
}

/** Open a file as the figure on the canvas. Resolves to whether that happened. */
export async function importFigure(file) {
  let opened = false;
  await projectAction(async () => {
    if (!(await confirmReplacement())) return;
    const data = new FormData();
    data.append('file', file);
    data.append('theme', state.editor.scene.style.theme);
    busy(file.name);
    const out = await api.form('/api/import', data);
    setProject(null);
    state.editor.load(out.scene, { notes: out.notes, fresh: true });
    if (!out.editable) toast(zh() ? '这是一张图片，已放到画布上' : 'That is a picture. It is now on the canvas.');
    opened = true;
  });
  return opened;
}

export function setupProjects() {
  document.getElementById('proj-refresh').addEventListener('click', () => { refresh(); versions(); });
  document.getElementById('save-project').addEventListener('click', () => saveProject());
  document.getElementById('save-project-copy')?.addEventListener('click', () => saveProject(true));
  document.getElementById('new-figure')?.addEventListener('click', () => projectAction(async () => {
    if (!(await confirmReplacement())) return;
    setProject(null);
    state.editor.blank();
    status('');
  }));
  on(EVENTS.TAB, (e) => { if (e.detail === 'projects') { refresh(); versions(); } });
  on(EVENTS.LANG, () => {
    if (document.body.dataset.tab === 'projects') { refresh(); versions(); }
  });
}
