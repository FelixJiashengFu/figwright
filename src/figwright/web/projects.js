/* Saved figures and their version history. The editor owns its unsaved scene. */

import { api } from './core/api.js';
import { busy, confirmBox, dialog, el, fail, prompt, showTab, status, toast } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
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

async function confirmReplacement() {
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
      box.append(el('p', { class: 'empty-inline', text: zh() ? '还没有存过项目。画好一张图后，点击画布右上角的「存档」即可在这里管理多个版本。' : 'Nothing saved yet. Draw a figure and press Save in the header to track revisions here.' }));
    }
    for (const p of out.projects) {
      const card = el('div', { class: 'card' });
      const label = `${t('open')} ${p.name || t('untitled')}`;
      card.append(el('button', { class: 'thumb-button', 'aria-label': label, title: label, onclick: () => openProject(p.id) }, [
        el('img', { class: 'thumb', src: `/api/projects/${p.id}/thumb.svg?rev=${p.rev}`, alt: '', loading: 'lazy' }),
      ]));
      card.append(el('div', { class: 'body' }, [
        el('b', { text: p.name || t('untitled') }),
        el('span', { class: 'muted', text: `${when(p.updated)}${zh() ? '，' : ', '}${revision(p.rev)}` }),
      ]));
      card.append(el('div', { class: 'acts' }, [
        el('button', { text: t('open'), onclick: () => openProject(p.id) }),
        el('button', { text: t('duplicate'), onclick: () => projectAction(async () => {
          await api.send(`/api/projects/${p.id}/duplicate`);
          await refresh();
        }) }),
        el('button', { class: 'danger', text: t('delete'), onclick: () => projectAction(async () => {
          if (!(await confirmBox(t('confirm.delete', { name: p.name || t('untitled') }), t('delete')))) return;
          await api.del(`/api/projects/${p.id}`);
          if (state.project?.id === p.id) {
            setProject(null);
            state.editor.markSaved(-1);
          }
          await refresh();
        }) }),
      ]));
      box.append(card);
    }
  } catch (err) { if (request === refreshRequest) fail(err); }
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
    box.append(el('p', { class: 'empty-inline compact', text: zh() ? '打开或保存一个项目后，这里会列出它的每一次存档快照。' : 'Open or save a project to browse its revision snapshots here.' }));
    return;
  }
  try {
    const out = await api.get(`/api/projects/${project.id}/versions`);
    if (request !== versionRequest) return;
    if (!out.versions.length) {
      box.append(el('p', { class: 'note', text: zh() ? '这个项目还没有历史版本。每次存档都会自动留一版。' : 'No history yet. Every save keeps a version.' }));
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
          toast(zh() ? '已载入旧版本，存档后才会覆盖当前版本' : 'Old version loaded. Save to replace the current version.');
        }) }),
      ]));
    }
  } catch (err) { if (request === versionRequest) fail(err); }
}

function finishSave(project, savedRevision) {
  state.editor.markSaved(savedRevision);
  setProject(project);
  status(`${t('saved')} · ${project.name} · ${revision(project.rev)}`);
  toast(t('saved'));
  if (document.body.dataset.tab === 'projects') refresh();
}

async function saveCopy() {
  const ed = state.editor;
  const original = state.project;
  const title = original
    ? `${original.name}${zh() ? '（副本）' : ' (copy)'}`
    : ed.scene.title || '';
  const name = await prompt(zh() ? '给这张图起个名字' : 'Name this figure', title);
  if (name === undefined) return;
  busy(t('draw.save'));
  const savedRevision = ed.revision;
  const out = await api.send('/api/projects', { name: name || ed.scene.title, scene: ed.scene });
  finishSave(out, savedRevision);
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
      if (err.code !== 'conflict') throw err;
      busy(null);
      await conflict(project.id);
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
      el('button', { text: zh() ? '覆盖远程版本' : 'Overwrite server version', onclick: () => close('overwrite') }),
      el('button', { class: 'primary', text: zh() ? '另存项目' : 'Save a copy', onclick: () => close('copy') }),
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

export function importFigure(file) {
  return projectAction(async () => {
    if (!(await confirmReplacement())) return;
    const data = new FormData();
    data.append('file', file);
    data.append('theme', state.editor.scene.style.theme);
    busy(file.name);
    const out = await api.form('/api/import', data);
    setProject(null);
    state.editor.load(out.scene, { notes: out.notes, fresh: true });
    if (!out.editable) toast(zh() ? '这是一张图片，已放到画布上' : 'That is a picture. It is now on the canvas.');
  });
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
