/* Portable chart projects contain all the rows. Nothing is stored between visits. */
import { api, withPlotTable } from './core/api.js';
import { busy, el, fail, saveBlob } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
import { getLang } from './i18n.js';
import { styleButton } from './styles.js';

const zh = () => getLang() === 'zh';

export function sourceLabel(plot) {
  const { table, sheet, template, lastFile } = plot;
  if (table.project) return table.project.source;
  // Never the description: it is advice to the user, not a statement of origin.
  if (template) return template.source || (zh() ? 'Figwright 示例数据（虚构）' : 'Figwright sample data (made up)');
  if (lastFile) return [lastFile.name, sheet || table.sheets[0]].filter(Boolean).join(' · ');
  return zh() ? '粘贴的数据' : 'Pasted data';
}

// Run only when a new table has loaded. A language switch must preserve user edits.
export function restoreChartProject(plot) {
  const project = plot.table.project;
  if (project) {
    plot.theme = project.theme;
    plot.spec = project.spec;
    plot.lastFile = null;
    styleButton(document.getElementById('plot-styles'), plot.theme);
  }
  document.getElementById('plot-source').value = sourceLabel(plot);
  document.getElementById('plot-source-row').classList.remove('hidden');
  document.getElementById('plot-project-version').textContent = project ? 'Figwright ' + project.version : '';
}

export function setupChartProject(plot, chartTheme) {
  const file = document.getElementById('table-file');
  const source = el('input', { id: 'plot-source', type: 'text', maxlength: 1024, class: 'grow' });
  const label = el('label', { for: source.id });
  const version = el('span', { id: 'plot-project-version', class: 'muted' });
  const open = el('button', { id: 'plot-project-open', class: 'ghost', onclick: () => file.click() });
  const note = el('p', { id: 'plot-project-note', class: 'note' });
  const save = el('button', {
    id: 'plot-project-save', 'data-chart-action': '', 'aria-describedby': note.id, disabled: true,
    onclick: async () => {
      if (!plot.info) return;
      try {
        busy(save.textContent);
        const out = await withPlotTable(plot.table, (tableSource) =>
          api.download('/api/plot/export', {
            format: 'project', ...tableSource, spec: plot.info.spec, theme: chartTheme(), source: source.value,
          }));
        saveBlob(out.blob, out.filename);
      } catch (err) { fail(err); } finally { busy(null); }
    },
  });
  const localize = () => {
    open.textContent = zh() ? '打开图表工程' : 'Open chart';
    save.textContent = zh() ? '保存图表工程' : 'Save chart';
    label.textContent = zh() ? '数据来源' : 'Source';
    source.placeholder = zh() ? '文件名、DOI 或来源说明' : 'Filename, DOI or credit';
    note.textContent = zh() ? '工程文件含完整导入表格（含未绘制列）和来源。分享前请检查。'
      : 'The file holds the full imported table, unused columns included, and the source. Review it before sharing.';
    open.title = save.title = 'Figwright · .fwchart.json';
  };
  localize();
  on(EVENTS.LANG, localize);
  document.getElementById('table-preview').after(
    el('div', { class: 'hidden', id: 'plot-source-row' }, [
      el('div', { class: 'row' }, [label, version]),
      source,
    ]),
    el('div', { class: 'row small' }, [open, save]), note,
  );
}
