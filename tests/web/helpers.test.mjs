import test from 'node:test';
import assert from 'node:assert/strict';

import { state } from '../../src/figwright/web/core/state.js';
import { getLang, setLang } from '../../src/figwright/web/i18n.js';
import { themeById, workflowSample } from '../../src/figwright/web/styles.js';
import { sourceLabel } from '../../src/figwright/web/chart-project.js';

const SAMPLE_THEMES = [
  {
    id: 'journal',
    bg: '#ffffff',
    line: '#223344',
    strong: ['#1f4e79', '#2e8b57', '#c0504d'],
    soft: ['#e8f0f8', '#eaf5ee', '#faeaea'],
    style: { cornerRadius: 6, strokeWidth: 1.5, edgeWidth: 1.5 },
  },
  {
    id: 'blueprint',
    bg: '#0d1b2a',
    line: '#e0e1dd',
    strong: ['#415a77', '#778da9', '#00b4d8'],
    soft: ['#1b263b', '#223344', '#16324f'],
    style: { cornerRadius: 4, strokeWidth: 1.2, edgeWidth: 1.2 },
  },
];

test('styles.themeById returns matching theme and falls back to first theme', () => {
  const prevMeta = state.meta;
  state.meta = { themes: SAMPLE_THEMES };
  try {
    assert.equal(themeById('blueprint').id, 'blueprint');
    assert.equal(themeById('missing-id').id, 'journal');
  } finally {
    state.meta = prevMeta;
  }
});

test('styles.workflowSample generates valid SVG preview markup for a theme', () => {
  const svg = workflowSample(SAMPLE_THEMES[0]);
  assert.ok(svg.startsWith('<svg viewBox="0 0 238 70"'));
  assert.ok(svg.includes('stroke="#1f4e79"'));
  assert.ok(svg.includes('rx="6"'));
  assert.ok(svg.endsWith('</svg>'));
});

test('chart-project.sourceLabel resolves project, template, file, and pasted labels', () => {
  const prevLang = getLang();
  try {
    setLang('en');
    assert.equal(
      sourceLabel({ table: { project: { source: 'DOI:10.1000/xyz' } } }),
      'DOI:10.1000/xyz',
    );
    assert.equal(
      sourceLabel({ table: {}, template: { id: 'co2', source: 'NOAA', desc: { en: 'Mauna Loa' } } }),
      'NOAA',
    );
    assert.equal(
      sourceLabel({ table: {}, template: { id: 'bars', desc: { en: 'Replace the numbers with your own' } } }),
      'Figwright sample data (made up)',
    );
    assert.equal(
      sourceLabel({ table: { sheets: ['Sheet1'] }, lastFile: { name: 'data.xlsx' }, sheet: 'Summary' }),
      'data.xlsx · Summary',
    );
    assert.equal(
      sourceLabel({ table: { sheets: [] } }),
      'Pasted data',
    );

    setLang('zh');
    assert.equal(sourceLabel({ table: { sheets: [] } }), '粘贴的数据');
  } finally {
    setLang(prevLang);
  }
});
