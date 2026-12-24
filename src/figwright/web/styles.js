/* Local style proofs. A selection remains a preview until Apply is pressed. */
import { api, withPlotTable } from './core/api.js';
import { announce, dialog, el, saveBlob } from './core/dom.js';
import { state } from './core/state.js';
import { getLang, name, t } from './i18n.js';
import { say } from './notes.js';
import { iconSvg, renderSvg } from './scene.js';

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

const PIN_KEY = 'fw.style-pins';

function readPins(limit) {
  try {
    const ids = JSON.parse(localStorage.getItem(PIN_KEY));
    if (Array.isArray(ids)) return new Set(ids.filter(id => themeById(id).id === id).slice(0, limit));
  } catch { /* Storage can be disabled. */ }
  return new Set();
}

function sample(theme, chart) {
  const node = el('div', { class: 'style-sample', 'aria-hidden': 'true' }, [
    el('strong', { text: chart ? 'Signal' : 'Fig. 1' }),
    el('span', { html: chart ? chartSample(theme) : workflowSample(theme) }),
  ]);
  Object.assign(node.style, { background: theme.bg, color: theme.ink,
    fontFamily: theme.style.fontFamily, textAlign: theme.left ? 'left' : 'center' });
  return node;
}

// Use an isolated image document for each SVG. Matplotlib reuses ids for
// clipping paths and legend markers across renders.
function proofImage(label) {
  const img = el('img', { alt: label });
  const caption = el('figcaption', { text: label });
  const node = el('figure', {}, [img, caption]);
  let url = '';
  function clear() {
    if (url) URL.revokeObjectURL(url);
    url = '';
    img.removeAttribute('src');
  }
  function show(svg, text) {
    clear();
    url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
    img.src = url;
    img.alt = caption.textContent = text;
  }
  return { node, clear, show };
}

export function chooseStyle(current, chart = false, plot = null) {
  const zh = getLang() === 'zh';
  const ed = state.editor;
  const revision = chart ? plot.renderId : ed.revision;
  const hasWork = chart ? !!plot?.info : Boolean(ed.scene.nodes.length || ed.scene.edges.length);
  const limit = state.meta.limits.proof_themes;
  const pins = readPins(limit);
  const before = proofImage(zh ? '原稿' : 'Original');
  const after = proofImage(zh ? '预览' : 'Preview');
  let pending;
  return dialog((box, close) => {
    let choice = current;
    const apply = el('button', { class: 'primary', id: 'style-apply', text: zh ? '应用风格' : 'Apply style',
      onclick: () => {
        if (revision !== (chart ? plot.renderId : ed.revision)) {
          status.textContent = zh ? '原稿已改变，请重新打开风格面板。' : 'Your work changed. Reopen Styles to preview it.';
          return;
        }
        close(choice);
      } });
    const cancel = el('button', { class: 'ghost', text: t('cancel'), onclick: () => close() });
    const compare = el('button', { id: 'style-compare', 'aria-pressed': 'false', text: zh ? '对照原稿' : 'Compare',
      disabled: !hasWork, onclick: () => {
        const both = proofs.classList.toggle('compare');
        compare.setAttribute('aria-pressed', String(both));
      } });
    const vision = el('select', { id: 'style-vision', 'aria-label': t('field.cvd') },
      ['', 'gray', ...state.meta.cvd_kinds].map(value => el('option', {
        value, text: value === 'gray' ? (zh ? '灰度打印' : 'Greyscale') : name('cvd', value),
      })));
    const filter = el('div', { class: 'proof-filter', 'aria-hidden': 'true' });
    vision.onchange = () => {
      const mode = vision.value;
      const simulate = mode && mode !== 'gray';
      filter.innerHTML = simulate ? `<svg width="0" height="0">${ed.cvdFilter(mode, 'proof-cvd')}</svg>` : '';
      proofs.style.filter = simulate ? 'url(#proof-cvd)' : mode ? 'grayscale(1)' : '';
    };
    const proofs = el('div', { class: 'proof-images' }, [before.node, after.node]);
    const status = el('div', { class: 'proof-status', role: 'status' });
    const caption = el('strong');
    const palette = el('div', { class: 'proof-palette' });
    const stage = el('div', { class: 'proof-stage' }, [proofs, filter, status]);
    const gallery = el('div', { class: 'style-grid' });
    const note = el('p', { class: 'note', role: 'status' });
    const exportBtn = el('button', { id: 'style-download', onclick: downloadPins });
    const pinList = el('div', { class: 'pinned-styles' });
    const heading = el('div', { class: 'style-heading' }, [
      el('h2', { class: 'grow', text: t(chart ? 'styles.plot' : 'field.theme') }),
    ]);
    const review = el('div', { class: 'proof-review' }, [
      el('div', { class: 'proof-controls' }, [caption, vision, compare]), stage, palette,
      el('p', { class: 'note', text: hasWork
        ? t(chart ? 'styles.plotHint' : 'styles.hint')
        : (zh ? '当前为示例。打开图稿或图表后，可以对照原稿、导出多个风格。' : 'Sample preview. Open your work to compare and export variants.') }),
      el('div', { class: 'proof-actions' }, [pinList, exportBtn]), note,
    ]);
    const search = el('input', { type: 'search', placeholder: zh ? '搜索风格或英文名' : 'Find a style',
      'aria-label': zh ? '搜索风格' : 'Find a style' });
    const catalog = el('div', { class: 'proof-catalog' }, [search, gallery]);
    const cards = [];
    const sampled = el('div', { class: 'proof-sample' });
    if (hasWork) {
      before.show(chart ? plot.info.svg : renderSvg(ed.scene, ed.showNotes), zh ? '原稿' : 'Original');
    } else proofs.replaceChildren(sampled);

    function select(id) {
      choice = id;
      for (const card of cards) card.button.setAttribute('aria-pressed', String(card.id === choice));
      const theme = themeById(choice || ed.scene.style.theme);
      const label = theme.label[getLang()];
      caption.textContent = label;
      palette.replaceChildren(...theme.strong.map(color => {
        const swatch = el('span', { text: color });
        swatch.style.borderColor = color;
        return swatch;
      }));
      if (!hasWork) { sampled.replaceChildren(sample(theme, chart)); return; }
      // One active render and at most one queued choice per dialog.
      clearTimeout(pending);
      after.clear();
      apply.disabled = true;
      status.textContent = zh ? '生成预览…' : 'Rendering…';
      pending = setTimeout(() => preview(theme.id, label, id), 110);
    }

    let running = false;
    async function preview(theme, label, id) {
      if (!stage.isConnected || choice !== id) return;
      if (running) {
        pending = setTimeout(() => preview(theme, label, id), 100);
        return;
      }
      running = true;
      try {
        const svg = chart
          ? (await withPlotTable(plot.table, (source) =>
            api.send('/api/plot/render', { ...source, theme,
              spec: { ...plot.spec, palette: 'theme', colors: [] }, lang: getLang() }))).svg
          : renderSvg((await api.send('/api/retheme', { scene: ed.scene, theme })).scene, ed.showNotes);
        if (stage.isConnected && choice === id) {
          after.show(svg, label);
          apply.disabled = false;
          status.textContent = '';
        }
      } catch (err) {
        if (choice === id) status.textContent = say(err.message);
      } finally { running = false; }
    }

    function togglePin(id) {
      if (pins.has(id)) pins.delete(id);
      else if (pins.size < limit) pins.add(id);
      else {
        note.textContent = zh ? `最多收藏 ${limit} 套风格，请先移除一套。` : `Remove a pin first. The limit is ${limit} styles.`;
        return;
      }
      updatePins();
      try { localStorage.setItem(PIN_KEY, JSON.stringify([...pins])); } catch { /* Keep pins in memory. */ }
    }

    let downloading = false;
    function updatePins() {
      for (const card of cards) {
        if (!card.pin) continue;
        const on = pins.has(card.id);
        card.pin.textContent = on ? '★' : '☆';
        card.pin.setAttribute('aria-pressed', String(on));
      }
      exportBtn.textContent = (zh ? '导出 SVG 包' : 'Export SVGs') + ` (${pins.size})`;
      exportBtn.disabled = !pins.size || !hasWork || downloading;
      pinList.replaceChildren(...[...pins].map(id => {
        const item = themeById(id);
        const btn = el('button', { text: item.label[getLang()], onclick: () => select(id) });
        btn.style.borderLeftColor = item.strong[0];
        return btn;
      }));
      if (!pins.size) pinList.textContent = zh ? `点 ☆ 收藏，最多 ${limit} 套` : `Star up to ${limit} styles`;
      note.textContent = pins.size && hasWork
        ? (zh ? 'ZIP 只含收藏风格的原色 SVG 和校验清单，省略批注和工程数据。' : 'ZIP includes the starred SVGs in colour and checksums. Comments and project data are omitted.')
        : '';
    }

    async function downloadPins() {
      if (revision !== (chart ? plot.renderId : ed.revision)) {
        note.textContent = zh ? '原稿已改变，请重新打开风格面板。' : 'Your work changed. Reopen Styles to preview it.';
        return;
      }
      downloading = true;
      updatePins();
      note.textContent = zh ? '正在打包…' : 'Building archive…';
      try {
        const out = chart
          ? await withPlotTable(plot.table, (source) =>
            api.download('/api/styles/proofs', { ...source, spec: plot.spec, themes: [...pins] }))
          : await api.download('/api/styles/proofs', { scene: ed.scene, themes: [...pins] });
        saveBlob(out.blob, out.filename);
        downloading = false;
        updatePins();
      } catch (err) {
        downloading = false;
        updatePins();
        note.textContent = say(err.message);
      }
    }

    if (chart) {
      const button = el('button', { class: 'follow-style', text: t('styles.follow'), onclick: () => select(null) });
      cards.push({ id: null, button });
      catalog.insertBefore(button, gallery);
    }
    for (const item of state.meta.themes) {
      const { id } = item;
      const label = item.label[getLang()];
      const button = el('button', { class: 'style-option', 'data-style': id, onclick: () => select(id) },
        [sample(item, chart), el('span', { class: 'style-name', text: label }), swatches(item)]);
      const pin = el('button', { class: 'style-pin', 'data-pin': id,
        'aria-label': (zh ? '收藏 ' : 'Star ') + label, onclick: () => togglePin(id) });
      const cell = el('div', { class: 'style-cell' }, [button, pin]);
      gallery.append(cell);
      cards.push({ id, button, pin, cell, keywords: [id, item.label.zh, item.label.en].join(' ').toLowerCase() });
    }
    const empty = el('p', { class: 'note hidden', text: zh ? '没有匹配的风格' : 'No matching styles' });
    gallery.append(empty);
    search.oninput = () => {
      const query = search.value.trim().toLowerCase();
      for (const card of cards) if (card.cell) card.cell.classList.toggle('hidden', !card.keywords.includes(query));
      const hasMatches = !!gallery.querySelector('.style-cell:not(.hidden)');
      const wasEmpty = !empty.classList.contains('hidden');
      empty.classList.toggle('hidden', hasMatches);
      if (!hasMatches && !wasEmpty) announce(empty.textContent, 'polite');
    };
    box.append(heading, el('div', { class: 'proof-body' }, [review, catalog]), el('div', { class: 'actions' }, [cancel, apply]));
    updatePins();
    select(current);
    requestAnimationFrame(() => {
      const chosen = catalog.querySelector('[aria-pressed="true"]:not(.style-pin)');
      chosen?.scrollIntoView({ block: 'nearest' });
      chosen?.focus({ preventScroll: true });
    });
  }).finally(() => { clearTimeout(pending); before.clear(); after.clear(); });
}
