/* The PRISMA 2020 form. Counts only: the arithmetic is done by the server
 * while you type, so a number that does not add up is caught before it is drawn.
 */

import { api } from './core/api.js';
import { dialog, el, icon, labeledField } from './core/dom.js';
import { getLang, t } from './i18n.js';
import { say } from './notes.js';

/** The name key each repeating list uses in the template content. */
const LIST_KEY = { sources: 'name', reasons: 'reason' };

/** What was typed, kept for this visit: a closed form must not cost a review's worth of counts. */
let kept = null;

const blank = (raw) => String(raw ?? '').trim() === '';
const count = (raw) => {
  const n = Number(String(raw ?? '').trim());
  return !blank(raw) && Number.isInteger(n) && n >= 0 ? n : null;
};

/** Form values to template content: empty numbers are left out, empty rows dropped. */
export function prismaContent(fields, values) {
  const content = {};
  for (const { id, kind } of fields) {
    const value = values[id];
    if (LIST_KEY[kind]) {
      const key = LIST_KEY[kind];
      const rows = (value || []).map((row) => ({ [key]: String(row[key] || '').trim(), n: count(row.n) }))
        .filter((row) => row[key])
        .map((row) => (row.n === null ? { [key]: row[key] } : row));
      if (rows.length) content[id] = rows;
    } else if (count(value) !== null) content[id] = count(value);
  }
  return content;
}

/**
 * Entries that `prismaContent` would have to leave out, as `{ at, text }`. `at` names
 * the control: the field's id, or `id:row:name` and `id:row:n` in a list.
 */
export function prismaProblems(fields, values) {
  const out = [];
  for (const { id, kind, label } of fields) {
    const what = label?.[getLang()] || id;
    const wrong = (raw) => !blank(raw) && count(raw) === null;
    if (!LIST_KEY[kind]) {
      if (wrong(values[id])) out.push({ at: id, text: t('prisma.badCount', { name: what }) });
      continue;
    }
    for (const [i, row] of (values[id] || []).entries()) {
      const rowName = String(row[LIST_KEY[kind]] || '').trim();
      if (wrong(row.n)) out.push({ at: `${id}:${i}:n`, text: t('prisma.badCount', { name: rowName || what }) });
      else if (!rowName && !blank(row.n)) out.push({ at: `${id}:${i}:name`, text: t('prisma.noName', { name: what, n: row.n }) });
    }
  }
  return out;
}

/** The field a server warning is about: it starts with the field's own English name. */
export function warnedField(fields, warning) {
  const named = fields.find((f) => f.label?.en && warning.startsWith(`${f.label.en}:`));
  return named?.id || (/^(Included|Studies included):/.test(warning) ? 'included_studies' : null);
}

/** What stands in a number field; text that is no number must not pass as an empty field. */
const typed = (input) => (input.validity.badInput ? '?' : input.value);

function listField(field, rows, controls, changed) {
  const key = LIST_KEY[field.kind];
  const label = field.label[getLang()];
  const nameLabel = t(field.kind === 'sources' ? 'prisma.source' : 'prisma.reason');
  const body = el('div', { class: 'count-rows' });
  const draw = (focus) => {
    for (const at of Object.keys(controls)) if (at.startsWith(`${field.id}:`)) delete controls[at];
    body.replaceChildren(...rows.map((row, i) => {
      const name = el('input', { type: 'text', value: row[key] || '', placeholder: nameLabel, 'aria-label': `${label} ${i + 1}` });
      const n = el('input', { type: 'number', min: 0, step: 1, value: row.n ?? '' });
      const remove = el('button', {
        type: 'button', class: 'ghost icon-button', title: t('prisma.remove'), html: icon('close'),
        onclick: () => { rows.splice(i, 1); draw(Math.min(i, rows.length - 1)); changed(); },
      });
      const rename = () => {
        const called = String(row[key] || '').trim() || `${nameLabel} ${i + 1}`;
        n.setAttribute('aria-label', t('prisma.countOf', { name: called }));
        remove.setAttribute('aria-label', `${t('prisma.remove')} ${called}`);
      };
      rename();
      name.addEventListener('input', () => { row[key] = name.value; rename(); changed(); });
      n.addEventListener('input', () => { row.n = typed(n); changed(); });
      controls[`${field.id}:${i}:name`] = name;
      controls[`${field.id}:${i}:n`] = n;
      return el('div', { class: 'count-row' }, [name, n, remove]);
    }), el('button', {
      type: 'button', class: 'ghost', text: t(field.kind === 'sources' ? 'prisma.addSource' : 'prisma.addReason'),
      onclick: () => { rows.push({ [key]: '', n: '' }); draw(rows.length - 1); },
    }));
    if (focus !== undefined) (body.children[Math.max(0, focus)].querySelector('input') || body.lastChild).focus();
  };
  draw();
  return el('fieldset', { class: 'count-list' }, [el('legend', { text: label }), body]);
}

export function prismaDialog(tpl) {
  const fields = tpl.fields || [];
  const example = () => structuredClone(tpl.content[getLang()] || tpl.content.en || {});
  let values = kept || example();
  let timer = 0;
  let turn = 0;
  let edited = false;
  const host = document.getElementById('dialog');
  // A stray click beside the form closes a dialog. Once there is something to lose, it does not.
  const stay = (e) => { if (e.target === host && edited) e.stopImmediatePropagation(); };
  host.addEventListener('mousedown', stay, true);
  return dialog((box, close) => {
    const controls = {};
    const checks = el('div', { class: 'prisma-checks', id: 'prisma-checks', role: 'status' });
    /** Messages, and the controls they are about; without `at` they are no complaint. */
    const show = (messages, at) => {
      for (const [name, input] of Object.entries(controls)) {
        for (const [attribute, value] of [['aria-invalid', 'true'], ['aria-describedby', checks.id]]) {
          if (at?.includes(name)) input.setAttribute(attribute, value);
          else input.removeAttribute(attribute);
        }
      }
      checks.classList.toggle('bad', Boolean(at));
      checks.replaceChildren(...messages.map((text) => el('p', { text })));
    };
    const check = async () => {
      const mine = ++turn;
      const problems = prismaProblems(fields, values);
      if (problems.length) { show(problems.map((p) => p.text), problems.map((p) => p.at)); return; }
      try {
        const { numbers, warnings, checked } = await api.send('/api/prisma/check', { content: prismaContent(fields, values) });
        if (mine !== turn || !box.open) return;
        for (const { id } of fields) {
          if (controls[id]) controls[id].placeholder = Number.isInteger(numbers[id]) ? t('prisma.derived', { n: numbers[id] }) : '';
        }
        // "The numbers add up" is only true when there was a sum to compare.
        if (warnings.length) show(warnings.map(say), warnings.map((w) => warnedField(fields, w)));
        else show(checked ? [t('prisma.adds')] : []);
      } catch { show([]); }
    };
    const changed = () => { edited = true; kept = values; clearTimeout(timer); timer = setTimeout(check, 250); };

    const form = el('div', { class: 'prisma-form' });
    const draw = () => {
      for (const at of Object.keys(controls)) delete controls[at];
      form.replaceChildren(...fields.map((f) => {
        if (LIST_KEY[f.kind]) return listField(f, (values[f.id] ||= []), controls, changed);
        const input = el('input', { type: 'number', min: 0, step: 1, value: values[f.id] ?? '' });
        input.addEventListener('input', () => { values[f.id] = typed(input); changed(); });
        controls[f.id] = input;
        return labeledField(f.label[getLang()] || f.id, input, { idPrefix: `prisma-${f.id}` });
      }));
    };
    const refill = (next, mine) => {
      values = next;
      kept = mine ? next : null;
      edited = mine;
      draw();
      check();
      form.querySelector('input').focus();
    };
    const finish = () => {
      const [first] = prismaProblems(fields, values);
      if (first) { check(); controls[first.at].focus(); return; }
      close(prismaContent(fields, values));
    };
    draw();
    box.classList.add('wide-dialog');
    box.append(
      el('h2', { text: tpl.label[getLang()] }),
      el('p', { class: 'note', text: t('prisma.hint') }),
      form,
      el('div', { class: 'prisma-foot' }, [checks, el('div', { class: 'actions' }, [
        el('button', {
          class: 'ghost push', text: t('prisma.clear'),
          onclick: () => refill(Object.fromEntries(fields.map((f) => [f.id, LIST_KEY[f.kind] ? [{ [LIST_KEY[f.kind]]: '', n: '' }] : ''])), true),
        }),
        el('button', { class: 'ghost', text: t('prisma.example'), onclick: () => refill(example(), false) }),
        el('button', { class: 'ghost', text: t('cancel'), onclick: () => close(undefined) }),
        el('button', { class: 'primary', text: t('prisma.draw'), onclick: finish }),
      ])]),
    );
    check();
  }).finally(() => {
    clearTimeout(timer);
    turn++;
    host.removeEventListener('mousedown', stay, true);
    host.classList.remove('wide-dialog');
  });
}
