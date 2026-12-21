/* Local artwork and a prompt draft for the two image-model tools. No model is
 * called here. Only the existing Draw / Redraw actions submit a request. */
import { dialog, el } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
import { state } from './core/state.js';
import { getLang, name, t } from './i18n.js';
import { themeById } from './styles.js';

const tr = (zh, en) => getLang() === 'zh' ? zh : en;

// The same motifs in different treatments make the differences easy to see.
// Keep user text out of SVG. Each style appears once, in the single dialog.
function leaf(id) {
  const outline = 'M39 72C32 20 93 19 139 11C117 44 112 93 39 72Z';
  const ribs = 'M25 84Q55 54 125 20M51 62Q54 47 63 34M51 62Q70 66 83 63M74 48L86 27M74 48Q93 51 104 47M97 35L107 23M97 35L116 33';
  const veins = (c, w) => `<path d="${ribs}" fill="none" stroke="${c}" stroke-width="${w}"/>`;
  if (id === 'line') return `<path d="${outline}" fill="none" stroke="#203544" stroke-width="2.2"/>${veins('#203544', 1.8)}`;
  if (id === 'engraving') {
    const hatch = Array.from({ length: 30 }, (_, i) =>
      `<path transform="translate(${i * 3.6} ${-i * 2})" d="M31 76q1 -18 18 -36M31 79q25 4 44 -1"/>`).join('');
    return `<defs><clipPath id="engraved-leaf"><path d="${outline}"/></clipPath></defs>
      <path d="${outline}" stroke="#43392b" fill="#fff9e9" stroke-width="1.8"/>
      <g clip-path="url(#engraved-leaf)" fill="none" stroke="#43392b" stroke-width=".85">${hatch}</g>
      ${veins('#fff9e9', 4)}${veins('#43392b', 1.5)}`;
  }
  if (id === 'collage') return `<circle cx="106" cy="43" r="33" fill="#fb926b"/>
    <path d="${outline}" transform="translate(2 4)" fill="#362c4f" opacity=".18"/>
    <path d="${outline}" fill="#35326f"/><path d="M39 72L139 11C117 44 112 93 39 72" fill="#6e71b4"/>
    <path d="M39 73L98 36L21 90" fill="#fff0ce"/>`;
  if (id === 'watercolor') return `<defs><linearGradient id="wash" x2="1" y2=".6">
      <stop stop-color="#25798d"/><stop offset=".54" stop-color="#6bc693"/><stop offset="1" stop-color="#efd078"/>
    </linearGradient></defs>
    <g fill="url(#wash)" opacity=".68"><path d="${outline}"/>
      <path d="${outline}" transform="rotate(-6 102 37)" opacity=".5"/>
      <path d="M37 72Q98 29 144 9Q90 84 37 72" opacity=".8"/></g>
    ${veins('#456755', 1)}
    <g fill="#248478" opacity=".5"><circle cx="34" cy="45" r="2"/><circle cx="25" cy="53" r="3"/><circle cx="40" cy="37" r="1"/></g>`;
  return `<path d="${outline}" fill="#7fd3b7"/><path d="M39 72Q74 45 139 11C117 44 112 93 39 72" fill="#239a90"/>
    ${veins('#154f5c', 2.6)}<circle cx="43" cy="24" r="7" fill="#f5b256"/>`;
}

function assembly(id) {
  const exploded = id === 'exploded';
  const blueprint = id === 'blueprint';
  const edge = blueprint ? '#9ee8ff' : '#254655';
  const grid = `<defs><pattern id="iso-grid" width="11" height="11" patternUnits="userSpaceOnUse">
    <path d="M0 11V0H11" fill="none" stroke="#73c7fd" opacity=".28"/></pattern></defs>
    <rect width="176" height="96" fill="url(#iso-grid)"/>`;
  const layer = (y, top, left, right) => `<g transform="translate(88 ${y})" stroke="${edge}" stroke-width="1.2">
    <path d="M-51 0L0 -23L51 0L0 23Z" fill="${blueprint ? '#0e3053' : top}"/>
    <path d="M-51 0v8L0 31v-8Z" fill="${blueprint ? 'none' : left}"/>
    <path d="M51 0v8L0 31v-8Z" fill="${blueprint ? 'none' : right}"/></g>`;
  return `${blueprint ? grid : '<path d="M38 68L87 91L142 67L91 44Z" fill="#d9e1e5"/>'}
    ${exploded ? '<path d="M37 26v35M139 26v35M88 25v46" stroke="#445567" stroke-dasharray="3 3"/>' : ''}
    ${layer(60, '#bfe6de', '#6bc1b6', '#379d9c')}
    ${layer(exploded ? 42 : 50, '#ffe6b3', '#efb357', '#d28a3f')}
    ${layer(exploded ? 25 : 40, '#def4ef', '#91d7cd', '#4da8aa')}
    <ellipse cx="88" cy="${exploded ? 25 : 40}" rx="21" ry="9" stroke="${edge}" fill="${blueprint ? 'none' : '#ffffff'}" stroke-width="1.3"/>
    ${blueprint ? '<path d="M26 27v52M20 40h12M20 68h12M88 6v70M43 40h90" stroke="white" stroke-dasharray="4 3" fill="none"/>' : ''}`;
}

function spheres() {
  const ball = (x, y, r, id, color, shadow) => `
    <defs><radialGradient id="ball-${id}" cx=".33" cy=".24" r=".81">
      <stop stop-color="#fff"/><stop offset=".54" stop-color="${color}"/><stop offset="1" stop-color="${shadow}"/>
    </radialGradient></defs><circle cx="${x}" cy="${y}" r="${r}" fill="url(#ball-${id})"/>`;
  return `<ellipse cx="89" cy="79" rx="50" ry="7" fill="#475a7a" opacity=".13"/>
    ${ball(61, 43, 30, 'a', '#5ed3c3', '#147288')}${ball(109, 40, 22, 'b', '#ffcc91', '#d96867')}
    ${ball(87, 62, 21, 'c', '#a2b8f3', '#4545a1')}${ball(137, 23, 9, 'd', '#ad9ede', '#6357ac')}`;
}

function wireframe() {
  // Painter's order hides the far side of a raised surface.
  const coords = (u, v) => {
    const z = 34 * Math.exp(-(u * u + v * v) / 14);
    return `${88 + 5 * (u - v)},${54 + 2.5 * (u + v) - z}`;
  };
  const patches = [];
  for (let i = -7; i < 7; i++) {
    for (let j = -7; j < 7; j++) {
      const points = [coords(i, j), coords(i + 1, j), coords(i + 1, j + 1), coords(i, j + 1)];
      patches.push(`<polygon points="${points.join(' ')}"/>`);
    }
  }
  return `<g stroke="#434593" fill="#f7faff" stroke-width=".75">${patches.join('')}</g>`;
}

function sample(id) {
  let bg = '#f7fafc';
  let art;
  if (['isometric', 'exploded', 'blueprint'].includes(id)) {
    if (id === 'blueprint') bg = '#11243f';
    art = assembly(id);
  } else if (id === '3d') {
    bg = '#ebf0fa';
    art = spheres();
  } else if (id === 'molecular') {
    art = `<path d="M40 66L88 31L136 66" stroke="#576b82" fill="none" stroke-width="10"/>
      <path d="M40 64L88 29L136 64" stroke="#acbfcb" fill="none" stroke-width="4"/>
      <circle cx="88" cy="31" r="23" fill="#dd4b43"/>
      <g stroke="#8297ad" stroke-width="1.4" fill="#e0eaf0"><circle cx="40" cy="66" r="15"/><circle cx="136" cy="66" r="15"/></g>
      <g fill="white" opacity=".6"><circle cx="81" cy="24" r="6"/><circle cx="36" cy="61" r="4"/><circle cx="132" cy="61" r="4"/></g>`;
  } else if (id === 'medical') {
    art = `<defs><radialGradient id="cell-shade" cx=".38" cy=".32" r=".7"><stop stop-color="#ffece1"/><stop offset="1" stop-color="#df938a"/></radialGradient></defs>
      <g transform="rotate(-17 88 48)">
      <ellipse cx="88" cy="48" rx="60" ry="37" fill="url(#cell-shade)" stroke="#b35758" stroke-width="2.5"/>
      <ellipse cx="88" cy="48" rx="56" ry="33" fill="none" stroke="#ffefdf" stroke-width="2"/>
      <circle cx="76" cy="45" r="20" fill="#a691b6" stroke="#765279" stroke-width="2"/>
      <circle cx="80" cy="47" r="9" fill="#765279"/>
      <path d="M110 30q21 11 10 30M105 34q17 10 10 24M101 39q13 6 8 17" fill="none" stroke="#b96556" stroke-width="2.5"/>
      <g fill="#ac5e5b"><circle cx="58" cy="62" r="2"/><circle cx="49" cy="59" r="2"/><circle cx="98" cy="28" r="2"/>
      <ellipse cx="99" cy="68" rx="11" ry="4"/><ellipse cx="48" cy="41" rx="4" ry="9"/></g></g>`;
  } else if (id === 'cutaway') {
    art = `<path d="M88 48V7A41 41 0 1 0 129 48Z" fill="#2c9192"/>
      <path d="M88 48V7A41 41 0 0 1 129 48Z" fill="#f3b26b"/>
      <path d="M88 48V15A33 33 0 0 1 121 48Z" fill="#bf5553"/>
      <path d="M88 48V27A21 21 0 0 1 109 48Z" fill="#ffdf86"/>
      <path d="M88 7V48H129" stroke="white" stroke-width="2" fill="none"/>
      <path d="M49 51Q91 61 128 51M59 20Q51 75 105 83" stroke="#c3f7ef" stroke-width="1.4" fill="none"/>`;
  } else if (id === 'fluorescence') {
    bg = '#0e1a31';
    art = [[38, 35, 18], [93, 24, -26], [133, 59, -38], [75, 70, 45]].map(([x, y, angle]) =>
      `<g transform="translate(${x} ${y}) rotate(${angle})"><ellipse rx="26" ry="15" fill="#154053" stroke="#63f5e3" stroke-width="2"/>
      <path d="M-23 0Q0 22 23 0M-18 1Q-4 -17 18 -5" stroke="#2ba9a6" fill="none"/>
      <circle r="9" fill="#dc579f" opacity=".35"/><circle r="6" fill="#fc92d7"/>
      <g fill="#c8fff2"><circle cx="-11" cy="3" r="1.6"/><circle cx="14" cy="-5" r="1.7"/></g></g>`).join('');
  } else if (id === 'wireframe') {
    art = wireframe();
  } else if (id === 'silhouette') {
    art = `<path fill="#162033" d="M85 76L58 79L60 71L29 49L39 46L32 29L53 35L57 26L72 44L64 14L77 20L88 3L99 20L112 14L104 44L119 26L123 35L144 29L137 46L147 49L116 71L118 79L91 76L90 92H86Z"/>`;
  } else if (id === 'contour') {
    bg = '#dcece9';
    art = ['#b3dbd5', '#80c2b6', '#65ae9b', '#b3ce8f', '#e4d083', '#efac69', '#ce7150'].map((fill, i) =>
      `<path transform="translate(87 47) scale(${1.47 - i * .2}) translate(-87 -47)" fill="${fill}" stroke="#365763" stroke-width=".75"
        d="M32 36C40 4 86 21 109 13S173 61 129 67S82 98 59 76S25 68 32 36Z"/>`).join('');
  } else {
    if (id === 'collage' || id === 'engraving') bg = '#fcf4de';
    art = leaf(id);
  }
  return `<svg viewBox="0 0 176 96" aria-hidden="true" stroke-linecap="round" stroke-linejoin="round">
    <rect width="176" height="96" fill="${bg}"/>${art}</svg>`;
}

function chooser(mode, field, select) {
  const redraw = mode === 'redraw';
  const theme = themeById(document.getElementById('theme').value);
  const styles = state.meta.image_styles;
  const filters = [
    [tr('全部', 'All'), styles],
    [tr('图文摘要', 'Abstracts'), ['flat', '3d', 'collage', 'contour', 'fluorescence']],
    [tr('结构与装置', 'Structures'), ['line', 'isometric', 'blueprint', 'cutaway', 'exploded', 'molecular', 'wireframe']],
    [tr('生命科学', 'Life sciences'), ['medical', 'engraving', 'cutaway', 'watercolor', 'fluorescence']],
    [tr('黑白印刷', 'Monochrome'), ['line', 'engraving', 'silhouette']],
  ];
  return dialog((box, close) => {
    let choice = select.value;
    const draft = el('textarea', { id: 'ill-draft', rows: 3, placeholder: field.placeholder });
    draft.value = field.value;
    const generated = el('textarea', { id: 'ill-text', rows: 8, readonly: true, spellcheck: 'false', lang: 'en' });
    const preview = el('span', { class: 'ill-current', 'aria-live': 'polite' });
    const feedback = el('span', { class: 'note', role: 'status' });
    const copy = el('button', { text: tr('复制提示词', 'Copy prompt'), onclick: async () => {
      try {
        await navigator.clipboard.writeText(generated.value);
        feedback.textContent = t('copied');
      } catch {
        generated.focus();
        generated.select();
        feedback.textContent = tr('已选中，请手动复制。', 'Text selected. Copy it manually.');
      }
    } });
    const colors = theme.strong.slice(0, 3);
    const palette = `Use ${colors.join(', ')} as accent colours.`;
    const insert = el('button', { class: 'ill-palette', onclick: () => {
      draft.value = `${draft.value.trim()}\n${palette}`.trim();
      update();
      draft.focus();
    } }, [
      ...colors.map((c) => el('i', { style: `background:${c}`, 'aria-hidden': 'true' })),
      el('span', { text: tr(`加入${theme.label.zh}配色`, `Add ${theme.label.en} colours`) }),
    ]);
    function update() {
      preview.textContent = name('style', choice);
      generated.value = state.meta.image_prompt_prefixes[choice][mode] + draft.value.trim();
      generated.scrollTop = 0;
      insert.disabled = draft.value.includes(palette);
      feedback.textContent = '';
    }
    draft.addEventListener('input', update);
    const gallery = el('div', { class: 'ill-grid' });
    for (const id of styles) {
      gallery.append(el('button', {
        class: 'ill-tile', 'data-illustration': id, 'aria-pressed': String(choice === id),
        onclick: () => {
          choice = id;
          for (const tile of gallery.children) tile.setAttribute('aria-pressed', String(tile.dataset.illustration === choice));
          update();
        },
      }, [el('span', { html: sample(id) }), el('span', { text: name('style', id) })]));
    }
    const filterBar = el('div', { class: 'ill-filters', role: 'group', 'aria-label': tr('按用途筛选', 'Filter by use') });
    for (const [label, matches] of filters) {
      const button = el('button', { text: label, 'aria-pressed': String(matches === styles), onclick: () => {
        for (const item of filterBar.children) item.setAttribute('aria-pressed', String(item === button));
        for (const tile of gallery.children) tile.hidden = !matches.includes(tile.dataset.illustration);
      } });
      filterBar.append(button);
    }

    const heading = el('div', { class: 'ill-heading' }, [
      el('h2', { text: redraw ? tr('局部重绘风格', 'Redraw styles') : tr('插画风格', 'Illustration styles') }),
      el('button', { class: 'ghost', text: t('cancel'), onclick: () => close() }),
    ]);
    const guide = el('p', { class: 'note', text: tr(
      '缩略图是本地绘制的风格示意。浏览和编辑不会调用模型。',
      'These are local style samples. Browsing and editing make no model calls.',
    ) });
    const details = el('div', { class: 'ill-details' }, [
      el('div', { class: 'ill-heading' }, [
        el('label', { for: draft.id, text: redraw ? t('field.redraw') : t('field.illustration') }), preview,
      ]),
      draft,
      redraw ? el('p', { class: 'note', text: tr(
        '重绘时还会将所选区域作为参考图交给图像模型。',
        'Redraw also gives the selected crop to the image model as a reference.',
      ) }) : insert,
      el('label', { for: generated.id, text: tr('完整提示词', 'Full image prompt') }),
      generated,
      el('div', { class: 'ill-copy' }, [copy, feedback]),
    ]);
    const footer = el('div', { class: 'ill-footer' }, [
      el('span', { class: 'note', text: tr('应用后可回到面板继续编辑。', 'Apply to keep editing in the panel.') }),
      el('button', { class: 'primary', text: tr('应用', 'Apply'), onclick: () => close({ choice, text: draft.value }) }),
    ]);
    box.append(heading, guide, el('div', { class: 'ill-body' }, [
      el('div', { class: 'ill-catalogue' }, [filterBar, gallery]), details,
    ]), footer);
    update();
  });
}

export function setupIllustrations() {
  for (const mode of ['ill', 'redraw']) {
    const select = document.getElementById(`${mode}-style`);
    const field = document.getElementById(`${mode}-prompt`);
    const label = el('span');
    const button = el('button', { id: `${mode}-browse`, class: 'ill-browse', 'aria-haspopup': 'dialog', onclick: async () => {
      const result = await chooser(mode, field, select);
      if (!result) return;
      field.value = result.text;
      select.value = result.choice;
    } }, [
      el('span', { html: '<svg class="ui-icon" aria-hidden="true" viewBox="0 0 20 20"><rect width="8" height="8" rx="2"/><rect x="11" width="8" height="8" rx="2"/><rect y="11" width="8" height="8" rx="2"/><rect x="11" y="11" width="8" height="8" rx="2"/></svg>' }),
      label,
    ]);
    const localize = () => { label.textContent = tr('浏览风格与提示词', 'Browse styles & prompts'); };
    localize();
    on(EVENTS.LANG, localize);
    select.closest('.row').after(button);
  }
}
