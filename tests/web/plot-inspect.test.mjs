import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildSpatialIndex,
  findMarkByRow,
  hitTest,
  hitTestHeatmap,
  hitTestPie,
} from '../../src/figwright/web/plot-inspect.js';

test('spatial index locates nearest scatter point and falls back to bar bbox', () => {
  const hitmap = {
    kind: 'bar',
    mode: 'mixed',
    viewBox: [0, 0, 400, 300],
    items: [
      { t: 'point', x: 100, y: 120, row: 4, series: 'A', fields: [] },
      { t: 'point', x: 105, y: 122, row: 5, series: 'A', fields: [] },
      { t: 'bar', bbox: [80, 100, 40, 150], x: 100, y: 100, row: 4, series: 'A', fields: [] },
    ],
  };
  const index = buildSpatialIndex(hitmap);
  const pt = hitTest(hitmap, index, 104, 121, 12);
  assert.equal(pt?.t, 'point');
  assert.equal(pt?.row, 5);

  // Far from points, inside bar bbox -> falls back to bar
  const bar = hitTest(hitmap, index, 95, 220, 12);
  assert.equal(bar?.t, 'bar');
  assert.equal(bar?.row, 4);

  // Outside everything -> null
  assert.equal(hitTest(hitmap, index, 350, 20, 12), null);
});

test('heatmap O(1) lookup returns exact cell, row label, raw value, and z-score', () => {
  const grid = {
    bbox: [50, 20, 200, 100],
    nrows: 50,
    ncols: 20,
    rows: Array.from({ length: 50 }, (_, i) => `Gene_${i + 1}`),
    row_indices: Array.from({ length: 50 }, (_, i) => i),
    cols: Array.from({ length: 20 }, (_, i) => `S${i + 1}`),
    raw: Array.from({ length: 50 }, (_, r) => Array.from({ length: 20 }, (_, c) => r * 100 + c)),
    zscore: Array.from({ length: 50 }, () => Array.from({ length: 20 }, () => 1.25)),
  };
  // Outside bbox
  assert.equal(hitTestHeatmap(grid, 10, 50), null);
  // Row 25 (y = 20 + 25.5 * 2 = 71), Col 10 (x = 50 + 10.5 * 10 = 155)
  const cell = hitTestHeatmap(grid, 155, 71);
  assert.equal(cell?.r, 25);
  assert.equal(cell?.c, 10);
  assert.equal(cell?.label, 'Gene_26');
  assert.equal(cell?.row, 25);
  assert.equal(cell?.fields.find((f) => f.k === 'Value')?.v, '2510');
  assert.equal(cell?.fields.find((f) => f.k === 'Z-score')?.v, '1.25');
});

test('pie polar hit-testing identifies small <3% wedge accurately', () => {
  const items = [
    { t: 'wedge', cx: 200, cy: 150, r_in: 55, r_out: 100, start_deg: 90, end_deg: -252, label: 'Major', pct: 95, row: 0, fields: [] },
    { t: 'wedge', cx: 200, cy: 150, r_in: 55, r_out: 100, start_deg: -252, end_deg: -270, label: 'Tiny', pct: 5, row: 1, fields: [] },
  ];
  // Inside donut hole -> null
  assert.equal(hitTestPie(items, 200, 150), null);
  // Angle -260 deg = +100 deg (just counter-clockwise of top, i.e., x < cx, y < cy)
  const rad = (-260 * Math.PI) / 180;
  const hit = hitTestPie(items, 200 + 75 * Math.cos(rad), 150 - 75 * Math.sin(rad));
  assert.equal(hit?.label, 'Tiny');
  assert.equal(hit?.row, 1);
});

test('findMarkByRow highlights points and heatmap rows bidirectionally', () => {
  const hm = {
    mode: 'heatmap',
    grid: {
      bbox: [10, 10, 100, 50],
      nrows: 5,
      ncols: 2,
      rows: ['G1', 'G2', 'G3', 'G4', 'G5'],
      row_indices: [10, 11, 12, 13, 14],
      cols: ['C1', 'C2'],
      raw: [[1, 2], [3, 4], [5, 6], [7, 8], [9, 10]],
      zscore: null,
    },
  };
  const found = findMarkByRow(hm, 12);
  assert.equal(found?.t, 'heatmap_row');
  assert.equal(found?.r, 2);
  assert.equal(found?.label, 'G3');
  assert.equal(findMarkByRow(hm, 99), null);
});
