/* The PRISMA 2020 form. Counts only: the arithmetic is done by the server
 * while you type, so a number that does not add up is caught before it is drawn.
 */

import { api } from './core/api.js';
import { dialog, el, labeledField } from './core/dom.js';
import { getLang, t } from './i18n.js';
import { say } from './notes.js';

/** The name key each repeating list uses in the template content. */
const LIST_KEY = { sources: 'name', reasons: 'reason' };

const count = (raw) => {
  const text = String(raw ?? '').trim();
  const n = Number(text);
  return text !== '' && Number.isInteger(n) && n >= 0 ? n : null;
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

function listField(field, rows, changed) {
  const key = LIST_KEY[field.kind];
  const label = field.label[getLang()];
  const nameLabel = t(field.kind === 'sources' ? 'prisma.source' : 'prisma.reason');
  const body = el('div', { class: 'count-rows' });
  const draw = (focus) => {
    body.replaceChildren(...rows.map((row, i) => {
      const name = el('input', { type: 'text', value: row[key] || '', placeholder: nameLabel, 'aria-label': `${label} ${i + 1}` });
      const n = el('input', { type: 'number', min: 0, step: 1, value: row.n ?? '', 'aria-label': `${row[key] || nameLabel} n` });
      name.addEventListener('input', () => { row[key] = name.value; changed(); });
      n.addEventListener('input', () => { row.n = n.value; changed(); });
      return el('div', { class: 'count-row' }, [name, n, el('button', {
        type: 'button', class: 'ghost icon-button', title: t('prisma.remove'), 'aria-label': `${t('prisma.remove')} ${row[key] || i + 1}`, text: '×',
        onclick: () => { rows.splice(i, 1); draw(Math.min(i, rows.length - 1)); changed(); },
      })]);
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
  const values = structuredClone(tpl.content[getLang()] || tpl.content.en || {});
  let timer = 0;
  let turn = 0;
  return dialog((box, close) => {
    const inputs = {};
    const checks = el('div', { class: 'prisma-checks', role: 'status' });
    const check = async () => {
      const mine = ++turn;
      try {
        const { numbers, warnings } = await api.send('/api/prisma/check', { content: prismaContent(fields, values) });
        if (mine !== turn || !box.open) return;
        for (const [id, input] of Object.entries(inputs)) {
          input.placeholder = Number.isInteger(numbers[id]) ? t('prisma.derived', { n: numbers[id] }) : '';
        }
        checks.classList.toggle('bad', warnings.length > 0);
        checks.replaceChildren(...(warnings.length ? warnings.map(say) : [t('prisma.adds')]).map((text) => el('p', { text })));
      } catch { checks.replaceChildren(); }
    };
    const changed = () => { clearTimeout(timer); timer = setTimeout(check, 250); };

    const form = el('div', { class: 'prisma-form' });
    const draw = () => {
      form.replaceChildren(...fields.map((f) => {
        if (LIST_KEY[f.kind]) return listField(f, (values[f.id] ||= []), changed);
        const input = el('input', { type: 'number', min: 0, step: 1, value: values[f.id] ?? '' });
        input.addEventListener('input', () => { values[f.id] = input.value; changed(); });
        inputs[f.id] = input;
        return labeledField(f.label[getLang()] || f.id, input, { idPrefix: `prisma-${f.id}` });
      }));
    };
    draw();
    box.classList.add('wide-dialog');
    box.append(
      el('h2', { text: tpl.label[getLang()] }),
      el('p', { class: 'note', text: t('prisma.hint') }),
      form, checks,
      el('div', { class: 'actions' }, [
        el('button', {
          class: 'ghost push', text: t('prisma.clear'),
          onclick: () => {
            for (const f of fields) values[f.id] = LIST_KEY[f.kind] ? [{ [LIST_KEY[f.kind]]: '', n: '' }] : '';
            draw();
            check();
            form.querySelector('input').focus();
          },
        }),
        el('button', { class: 'ghost', text: t('cancel'), onclick: () => close(undefined) }),
        el('button', { class: 'primary', text: t('prisma.draw'), onclick: () => close(prismaContent(fields, values)) }),
      ]),
    );
    check();
  }).finally(() => { clearTimeout(timer); turn++; document.getElementById('dialog').classList.remove('wide-dialog'); });
}
