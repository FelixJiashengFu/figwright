/* One colour setting as a single control: a button that shows the colour and
 * opens the figure's palette, a way to have no colour, and a free choice. */

import { el, icon, iconButton, labeledField, uid } from './core/dom.js';
import { state } from './core/state.js';
import { t } from './i18n.js';
import { placeBeside } from './popover.js';

const COLUMNS = 6;   // themes come as six soft colours and the six strong ones they belong to

function palette(label, value, choose) {
  const { soft = [], palette: strong = [] } = state.editor.scene.style || {};
  const colors = [...soft.slice(0, COLUMNS), ...strong.slice(0, COLUMNS)];
  const current = colors.findIndex((c) => c.toLowerCase() === String(value).toLowerCase());
  const at = Math.max(0, current);
  const buttons = colors.map((c, i) => iconButton('', t('color.swatch', { label, color: c }), () => choose(c), {
    style: `background:${c}`, title: c, 'aria-pressed': String(i === current), tabindex: i === at ? 0 : -1, autofocus: i === at,
  }));
  return el('div', {
    class: 'swatches', role: 'group', 'aria-label': t('color.theme'),
    // One Tab stop; the arrows go from colour to colour.
    onkeydown: (e) => {
      const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -COLUMNS, ArrowDown: COLUMNS }[e.key];
      if (!step) return;
      e.preventDefault();
      const next = buttons[buttons.indexOf(e.target) + step];
      if (!next) return;
      e.target.tabIndex = -1;
      next.tabIndex = 0;
      next.focus();
    },
  }, buttons);
}

export function colorField(label, value, onChange, allowNone) {
  const none = value === 'none';
  const chip = el('i', { class: none ? 'color-chip none' : 'color-chip', style: none ? null : `background:${value}` });
  const open = el('button', { type: 'button', class: 'color-open', 'aria-haspopup': 'dialog', 'data-keep': `color ${label}` }, [
    chip, el('span', { class: 'grow', text: none ? t('color.none') : String(value).toUpperCase() }), el('span', { html: icon('chevron') }),
  ]);
  const pop = el('div', { id: uid('palette'), class: 'color-pop glass', popover: 'auto', role: 'dialog', 'aria-label': label });
  open.setAttribute('popovertarget', pop.id);

  const choose = (color) => { pop.hidePopover(); onChange(color); };
  // The panel under it can scroll; the palette would stay where it was.
  const follow = (e) => { if (e.target.contains(open)) pop.hidePopover(); };
  pop.addEventListener('beforetoggle', (e) => {
    if (e.newState !== 'open') { document.removeEventListener('scroll', follow, true); return; }
    document.addEventListener('scroll', follow, true);
    const own = el('input', { type: 'color', value: /^#[0-9a-f]{6}$/i.test(value) ? value : '#ffffff', onchange: () => choose(own.value) });
    pop.replaceChildren(palette(label, value, choose), el('div', { class: 'color-more' }, [
      el('label', { class: 'check' }, [own, el('span', { text: t('color.other') })]),
      allowNone && el('button', { type: 'button', text: t('color.none'), 'aria-pressed': String(none), onclick: () => choose('none') }),
    ]));
    placeBeside(pop, open);
  });

  const row = labeledField(label, open, { idPrefix: 'color', extra: [pop] });
  const caption = row.firstElementChild;
  caption.id = uid('color-label');
  open.setAttribute('aria-labelledby', `${caption.id} ${open.id}`);
  return row;
}
