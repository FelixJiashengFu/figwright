/* Collapsible, searchable, paginated table drawer docked at the bottom of the Charts stage. */

import { api, withPlotTable } from './core/api.js';
import { announce, el, fail } from './core/dom.js';
import { getLang } from './i18n.js';

const PAGE_SIZE = 10;
const zh = () => getLang() === 'zh';

export function createPlotTableDrawer({ drawer, toggleBtn, onSelectRow, onClearSelection }) {
  const searchInput = drawer.querySelector('#plot-drawer-search');
  const selectedBadge = drawer.querySelector('#plot-drawer-selected');
  const rangeLabel = drawer.querySelector('#plot-drawer-range');
  const prevBtn = drawer.querySelector('#plot-drawer-prev');
  const nextBtn = drawer.querySelector('#plot-drawer-next');
  const collapseBtn = drawer.querySelector('#plot-drawer-collapse');
  const tableHost = drawer.querySelector('#plot-drawer-table');

  let table = null;
  let open = false;
  let page = 1;
  let query = '';
  let selectedRow = null;
  let lastData = null;
  let fetchId = 0;
  let searchTimer = null;

  function updateChrome() {
    const total = table?.rows || 0;
    const toggleText = zh() ? `数据表（${total} 行）` : `Data table (${total} ${total === 1 ? 'row' : 'rows'})`;
    const span = toggleBtn.querySelector('.toggle-text');
    if (span) span.textContent = toggleText;
    toggleBtn.classList.toggle('hidden', !table);
    toggleBtn.setAttribute('aria-expanded', String(open));
    toggleBtn.classList.toggle('on', open);

    drawer.classList.toggle('hidden', !open || !table);
    drawer.closest('.stage')?.classList.toggle('drawer-open', open && Boolean(table));

    searchInput.placeholder = zh() ? `搜索 ${total} 行…` : `Search ${total} rows...`;
    searchInput.setAttribute('aria-label', zh() ? '搜索数据表行' : 'Search table rows');
    prevBtn.textContent = zh() ? '上一页' : 'Previous';
    nextBtn.textContent = zh() ? '下一页' : 'Next';
    collapseBtn.title = zh() ? '收起数据表' : 'Collapse data table';
    collapseBtn.setAttribute('aria-label', collapseBtn.title);

    if (selectedRow !== null && selectedRow !== undefined) {
      selectedBadge.classList.remove('hidden');
      selectedBadge.textContent = zh() ? `已选第 ${selectedRow + 1} 行` : `Row ${selectedRow + 1} selected`;
      selectedBadge.title = zh() ? '点击取消选中' : 'Click to clear selection';
    } else {
      selectedBadge.classList.add('hidden');
      selectedBadge.textContent = '';
    }

    if (lastData) {
      const { start, end, matched_rows: matched, total_rows: allRows, page: cur, total_pages: pages } = lastData;
      if (matched === 0) {
        rangeLabel.textContent = zh() ? '无匹配行' : 'No matching rows';
      } else if (query) {
        rangeLabel.textContent = zh()
          ? `第 ${start + 1}–${end} / ${matched} 条（共 ${allRows} 行）`
          : `Rows ${start + 1}–${end} of ${matched} (${allRows} total)`;
      } else {
        rangeLabel.textContent = zh()
          ? `第 ${start + 1}–${end} 行，共 ${allRows} 行`
          : `Rows ${start + 1}–${end} of ${allRows}`;
      }
      prevBtn.disabled = cur <= 1;
      nextBtn.disabled = cur >= pages;
    } else {
      rangeLabel.textContent = '';
      prevBtn.disabled = true;
      nextBtn.disabled = true;
    }
  }

  function renderRows(data) {
    lastData = data;
    page = data.page;
    const tbl = el('table', { class: 'drawer-table' });
    const headRow = el('tr', {}, [
      el('th', { scope: 'col', class: 'col-idx', text: zh() ? '行' : 'Row' }),
      ...data.columns.map((c) => el('th', { scope: 'col', text: c })),
    ]);
    tbl.append(el('thead', {}, [headRow]));
    const tbody = el('tbody');
    if (!data.rows.length) {
      tbody.append(el('tr', { class: 'drawer-empty' }, [
        el('td', { colspan: String(data.columns.length + 1), text: zh() ? '没有找到匹配的行。' : 'No rows match this search.' }),
      ]));
    } else {
      for (const r of data.rows) {
        const active = selectedRow === r.index;
        const tr = el('tr', {
          class: active ? 'is-selected' : '',
          tabindex: '0',
          'data-row-index': String(r.index),
          'aria-selected': String(active),
        }, [
          el('td', { class: 'col-idx', text: String(r.index + 1) }),
          ...r.values.map((v) => el('td', { text: v, title: v })),
        ]);
        const pick = () => {
          selectedRow = r.index;
          syncSelectedClass();
          updateChrome();
          onSelectRow?.(r.index);
        };
        tr.addEventListener('click', pick);
        tr.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            pick();
          }
        });
        tbody.append(tr);
      }
    }
    tbl.append(tbody);
    tableHost.replaceChildren(tbl);
    updateChrome();
    if (selectedRow !== null && selectedRow !== undefined) {
      const targetTr = tableHost.querySelector(`tr[data-row-index="${selectedRow}"]`);
      targetTr?.scrollIntoView({ block: 'nearest' });
    }
  }

  function syncSelectedClass() {
    for (const tr of tableHost.querySelectorAll('tbody tr[data-row-index]')) {
      const isSel = Number(tr.dataset.rowIndex) === selectedRow;
      tr.classList.toggle('is-selected', isSel);
      tr.setAttribute('aria-selected', String(isSel));
    }
  }

  async function fetchRows(opts = {}) {
    if (!table) return;
    const id = ++fetchId;
    const body = {
      query: opts.query !== undefined ? opts.query : query,
      page: opts.page ?? page,
      page_size: PAGE_SIZE,
    };
    if (opts.row !== undefined && opts.row !== null) body.row = opts.row;
    try {
      const data = await withPlotTable(table, (source) =>
        api.send('/api/plot/rows', { ...source, ...body }));
      if (id !== fetchId) return;
      renderRows(data);
    } catch (err) {
      if (id === fetchId) fail(err);
    }
  }

  function setOpen(next) {
    open = Boolean(next) && Boolean(table);
    updateChrome();
    if (open && !lastData) fetchRows({ page: 1 });
  }

  function setTable(nextTable) {
    table = nextTable || null;
    page = 1;
    query = '';
    selectedRow = null;
    lastData = null;
    searchInput.value = '';
    if (!table) open = false;
    tableHost.replaceChildren();
    updateChrome();
    if (open && table) fetchRows({ page: 1 });
  }

  async function jumpToRow(rowIndex) {
    if (!table || rowIndex === null || rowIndex === undefined) return;
    selectedRow = rowIndex;
    open = true;
    // Clear active search if needed so the target row is always reachable
    if (query) {
      query = '';
      searchInput.value = '';
    }
    updateChrome();
    await fetchRows({ row: rowIndex });
    announce(zh() ? `已定位到第 ${rowIndex + 1} 行` : `Jumped to row ${rowIndex + 1}`);
  }

  function clearSelection() {
    selectedRow = null;
    syncSelectedClass();
    updateChrome();
  }

  toggleBtn.addEventListener('click', () => setOpen(!open));
  collapseBtn.addEventListener('click', () => setOpen(false));
  prevBtn.addEventListener('click', () => { if (page > 1) fetchRows({ page: page - 1 }); });
  nextBtn.addEventListener('click', () => { if (lastData && page < lastData.total_pages) fetchRows({ page: page + 1 }); });
  selectedBadge.addEventListener('click', () => {
    clearSelection();
    onClearSelection?.();
  });

  searchInput.addEventListener('input', () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      query = searchInput.value.trim();
      page = 1;
      fetchRows({ query, page: 1 });
    }, 160);
  });

  updateChrome();
  return {
    setTable,
    setOpen,
    jumpToRow,
    clearSelection,
    relocalize: () => {
      if (lastData) renderRows(lastData);
      else updateChrome();
    },
  };
}
