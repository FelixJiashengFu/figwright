/* Small, local style samples. Only the built-in catalogue is rendered here. */
import { dialog, el, state } from './app.js';
import { getLang, t } from './i18n.js';
import { iconSvg } from './scene.js';

export function themeById(id) {
  return state.meta.themes.find((item) => item.id === id) || state.meta.themes[0];
}

function swatches(theme) {
  return el('span', { class: 'style-strip', 'aria-hidden': 'true' },
    theme.strong.map((color) => el('i', { style: `background:${color}` })));
}

export function styleButton(button, id) {
  const theme = themeById(id);
  const title = theme.label[getLang()];
  button.title = `${t('styles.open')} · ${title}`;
  button.setAttribute('aria-label', button.title);
  button.replaceChildren(swatches(theme), el('span', { text: t('styles.open') }));
}

export function workflowSample(theme) {
  const { strong, soft, line, style } = theme;
  const cards = ['flask', 'dna', 'chart'].map((name, i) => {
    const x = 10 + 82 * i;
    const arrow = i === 2 ? '' : `<path d="M${x+60} 35h16m-5 -5 5 5-5 5" fill="none" stroke="${line}" stroke-width="${style.edgeWidth}"/>`;
    return `<rect x="${x}" y="7" width="54" height="56" rx="${style.cornerRadius}" fill="${soft[i]}" stroke="${strong[i]}" stroke-width="${style.strokeWidth}"/>
      ${iconSvg(name, x+8, 16, 38, theme.bg, line, strong[i], style.strokeWidth)}${arrow}`;
  });
  return `<svg viewBox="0 0 238 70" aria-hidden="true">${cards.join('')}</svg>`;
}

function chartSample(theme) {
  const { strong, line, grid, style } = theme;
  return `<svg viewBox="0 0 238 70" aria-hidden="true" fill="none">
    <path d="M13 4V62H226" stroke="${line}" stroke-width="1.5"/>
    ${grid ? `<path d="M13 24H226M13 44H226${grid === 'both' ? 'M64 4V62M116 4V62M168 4V62' : ''}" stroke="${line}" opacity=".2"/>` : ''}
    <g stroke-width="${style.edgeWidth + 1}" stroke-linejoin="round">
      <path d="M15 50L55 30L97 38L138 13L182 24L224 7" stroke="${strong[0]}"/>
      <path d="M15 29L55 47L97 18L138 36L182 34L224 44" stroke="${strong[1]}"/>
      <path d="M15 56L55 52L97 55L138 49L182 42L224 26" stroke="${strong[2]}"/>
    </g></svg>`;
}

export function chooseStyle(current, plot = false) {
  return dialog((box, close) => {
    const heading = el('div', { class: 'style-heading' }, [
      el('h2', { text: t(plot ? 'styles.plot' : 'field.theme') }),
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close() }),
    ]);
    const gallery = el('div', { class: 'style-grid' });
    for (const item of state.meta.themes) {
      const label = item.label[getLang()];
      const sample = el('div', { class: 'style-sample', 'aria-hidden': 'true' }, [
        el('strong', { text: plot ? 'Signal' : 'Fig. 1' }),
        el('span', { html: plot ? chartSample(item) : workflowSample(item) }),
      ]);
      Object.assign(sample.style, { background: item.bg, color: item.ink, fontFamily: item.style.fontFamily,
        textAlign: item.left ? 'left' : 'center' });
      gallery.append(el('button', {
        class: 'style-option', 'aria-pressed': String(item.id === current), 'data-style': item.id,
        onclick: () => close(item.id),
      }, [sample, el('span', { class: 'style-name', text: label }), swatches(item)]));
    }
    if (plot) {
      gallery.append(el('button', {
        class: 'style-option follow-style', 'aria-pressed': String(!current),
        onclick: () => close(null), text: t('styles.follow'),
      }));
    }
    box.append(heading, el('p', { class: 'note', text: t(plot ? 'styles.plotHint' : 'styles.hint') }), gallery);
  });
}
