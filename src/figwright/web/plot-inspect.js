/* Interactive SVG hit-map inspection: spatial index, O(1) heatmap lookup,
 * polar pie hit-testing, focus ring overlay, floating tooltip, and click-to-pin.
 */

import { announce, el } from './core/dom.js';
import { getLang } from './i18n.js';

const SVG_NS = 'http://www.w3.org/2000/svg';
const GRID_BINS = 24;
const HIT_RADIUS_PT = 12;

const zh = () => getLang() === 'zh';

/** Build a lightweight 24x24 spatial bucket index for fast O(1) point/bar hover. */
export function buildSpatialIndex(hitmap) {
  if (!hitmap || !hitmap.viewBox) return null;
  const [, , vw, vh] = hitmap.viewBox;
  const cw = Math.max(1, vw / GRID_BINS);
  const ch = Math.max(1, vh / GRID_BINS);
  const pointBuckets = new Map();
  const bars = [];
  for (const item of hitmap.items || []) {
    if (item.t === 'bar') {
      bars.push(item);
      continue;
    }
    if (item.t !== 'point') continue;
    const gx = Math.max(0, Math.min(GRID_BINS - 1, Math.floor(item.x / cw)));
    const gy = Math.max(0, Math.min(GRID_BINS - 1, Math.floor(item.y / ch)));
    const key = gy * GRID_BINS + gx;
    let bucket = pointBuckets.get(key);
    if (!bucket) {
      bucket = [];
      pointBuckets.set(key, bucket);
    }
    bucket.push(item);
  }
  return { cw, ch, pointBuckets, bars };
}

/** Constant-time O(1) heatmap cell lookup from axes bbox + row/col counts. */
export function hitTestHeatmap(grid, sx, sy) {
  if (!grid || !grid.bbox || !grid.nrows || !grid.ncols) return null;
  const [bx, by, bw, bh] = grid.bbox;
  if (sx < bx || sx > bx + bw || sy < by || sy > by + bh) return null;
  const cellW = bw / grid.ncols;
  const cellH = bh / grid.nrows;
  const c = Math.max(0, Math.min(grid.ncols - 1, Math.floor((sx - bx) / cellW)));
  const r = Math.max(0, Math.min(grid.nrows - 1, Math.floor((sy - by) / cellH)));
  const rawVal = grid.raw?.[r]?.[c];
  const zVal = grid.zscore?.[r]?.[c];
  const fields = [{ k: 'Column', v: grid.cols[c] }];
  fields.push({ k: 'Value', v: rawVal === null || rawVal === undefined ? 'NaN' : String(rawVal) });
  if (grid.zscore) {
    const zText = zVal === null || zVal === undefined ? 'NaN' : String(Number(Number(zVal).toFixed(3)));
    fields.push({ k: 'Z-score', v: zText });
  }
  return {
    t: 'cell',
    r,
    c,
    bbox: [bx + c * cellW, by + r * cellH, cellW, cellH],
    x: bx + (c + 0.5) * cellW,
    y: by + (r + 0.5) * cellH,
    row: grid.row_indices?.[r] ?? r,
    series: grid.cols[c],
    label: grid.rows[r],
    fields,
  };
}

/** Exact polar coordinate hit-test for pie / donut wedges (including <3% slices). */
export function hitTestPie(items, sx, sy) {
  if (!items?.length) return null;
  const { cx, cy, r_in: rIn, r_out: rOut } = items[0];
  const dx = sx - cx;
  const dy = -(sy - cy); // math y-up
  const dist = Math.hypot(dx, dy);
  if (dist < rIn || dist > rOut) return null;
  let deg = (Math.atan2(dy, dx) * 180) / Math.PI;
  // Normalize into (start_deg - 360, start_deg] where start_deg begins at 90 going clockwise
  if (deg > 90) deg -= 360;
  for (const w of items) {
    if (deg <= w.start_deg + 1e-6 && deg >= w.end_deg - 1e-6) return w;
  }
  return null;
}

/** Map SVG viewBox coordinates (sx, sy) to the closest inspectable mark. */
export function hitTest(hitmap, index, sx, sy, radius = HIT_RADIUS_PT) {
  if (!hitmap) return null;
  if (hitmap.mode === 'heatmap') return hitTestHeatmap(hitmap.grid, sx, sy);
  if (hitmap.mode === 'wedges') return hitTestPie(hitmap.items, sx, sy);
  if (!index) return null;

  // Prefer nearest point within radius
  const gx = Math.max(0, Math.min(GRID_BINS - 1, Math.floor(sx / index.cw)));
  const gy = Math.max(0, Math.min(GRID_BINS - 1, Math.floor(sy / index.ch)));
  let best = null;
  let bestDist2 = radius * radius;
  for (let dy = -1; dy <= 1; dy++) {
    const ny = gy + dy;
    if (ny < 0 || ny >= GRID_BINS) continue;
    for (let dx = -1; dx <= 1; dx++) {
      const nx = gx + dx;
      if (nx < 0 || nx >= GRID_BINS) continue;
      const bucket = index.pointBuckets.get(ny * GRID_BINS + nx);
      if (!bucket) continue;
      for (const pt of bucket) {
        const d2 = (pt.x - sx) ** 2 + (pt.y - sy) ** 2;
        if (d2 <= bestDist2) {
          bestDist2 = d2;
          best = pt;
        }
      }
    }
  }
  if (best) return best;

  // Fall back to bar / box / violin / histogram rectangles
  for (const bar of index.bars) {
    const [bx, by, bw, bh] = bar.bbox;
    if (sx >= bx - 2 && sx <= bx + bw + 2 && sy >= by - 2 && sy <= by + bh + 2) {
      return bar;
    }
  }
  return null;
}

/** Find a chart mark (or heatmap row) corresponding to a 0-based table row index. */
export function findMarkByRow(hitmap, rowIndex) {
  if (!hitmap || rowIndex === null || rowIndex === undefined) return null;
  if (hitmap.mode === 'heatmap' && hitmap.grid) {
    const r = (hitmap.grid.row_indices || []).indexOf(rowIndex);
    if (r < 0) return null;
    const [bx, by, bw, bh] = hitmap.grid.bbox;
    const cellH = bh / hitmap.grid.nrows;
    return {
      t: 'heatmap_row',
      r,
      bbox: [bx, by + r * cellH, bw, cellH],
      x: bx + bw / 2,
      y: by + (r + 0.5) * cellH,
      row: rowIndex,
      label: hitmap.grid.rows[r],
      series: '',
      fields: hitmap.grid.cols.slice(0, 4).map((col, ci) => ({
        k: col,
        v: hitmap.grid.raw?.[r]?.[ci] == null ? 'NaN' : String(hitmap.grid.raw[r][ci]),
      })),
    };
  }
  const items = hitmap.items || [];
  return items.find((it) => it.t === 'point' && it.row === rowIndex)
    || items.find((it) => it.row === rowIndex)
    || null;
}

function svgEl(tag, attrs) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
}

function wedgePath(w) {
  const toRad = (d) => (d * Math.PI) / 180;
  const a0 = toRad(w.start_deg);
  const a1 = toRad(w.end_deg);
  const span = Math.abs(w.start_deg - w.end_deg);
  const large = span > 180 ? 1 : 0;
  const x0o = w.cx + w.r_out * Math.cos(a0);
  const y0o = w.cy - w.r_out * Math.sin(a0);
  const x1o = w.cx + w.r_out * Math.cos(a1);
  const y1o = w.cy - w.r_out * Math.sin(a1);
  const x1i = w.cx + w.r_in * Math.cos(a1);
  const y1i = w.cy - w.r_in * Math.sin(a1);
  const x0i = w.cx + w.r_in * Math.cos(a0);
  const y0i = w.cy - w.r_in * Math.sin(a0);
  return `M ${x0o} ${y0o} A ${w.r_out} ${w.r_out} 0 ${large} 1 ${x1o} ${y1o} L ${x1i} ${y1i} A ${w.r_in} ${w.r_in} 0 ${large} 0 ${x0i} ${y0i} Z`;
}

function formatFieldKey(key) {
  if (!zh()) return key;
  return { Column: '列', Value: '数值', 'Z-score': 'Z-score', Count: '频数', median: '中位数', IQR: '四分位距', '%': '占比' }[key] || key;
}

function markHeader(item) {
  const rowText = item.row !== null && item.row !== undefined
    ? (zh() ? `第 ${item.row + 1} 行` : `Row ${item.row + 1}`)
    : '';
  const lead = item.label || item.series || '';
  if (lead && rowText) return `${lead} · ${rowText}`;
  return lead || rowText || (zh() ? '数据点' : 'Data point');
}

export function createPlotInspector({ stage, overlay, tooltip, zoom, onPin, onClear }) {
  let hitmap = null;
  let index = null;
  let hovered = null;
  let pinned = null;

  function drawOverlay(item, isPinned) {
    overlay.replaceChildren();
    if (!item || !hitmap?.viewBox) return;
    const [, , vw, vh] = hitmap.viewBox;
    overlay.setAttribute('viewBox', `0 0 ${vw} ${vh}`);
    const cls = isPinned ? 'is-pinned' : 'is-hover';
    if (item.t === 'point') {
      if (hitmap.axes && ['line', 'scatter', 'volcano'].includes(hitmap.kind)) {
        overlay.append(svgEl('line', {
          class: `hit-crosshair ${cls}`,
          x1: item.x, x2: item.x,
          y1: item.y, y2: hitmap.axes.y + hitmap.axes.h,
        }));
      }
      overlay.append(svgEl('circle', {
        class: `hit-ring ${cls}`,
        cx: item.x, cy: item.y, r: isPinned ? 7.5 : 6,
      }));
    } else if (item.t === 'bar' || item.t === 'cell' || item.t === 'heatmap_row') {
      const [bx, by, bw, bh] = item.bbox;
      overlay.append(svgEl('rect', {
        class: `hit-rect ${cls}`,
        x: bx, y: by, width: bw, height: bh, rx: item.t === 'bar' ? 2 : 0.5,
      }));
    } else if (item.t === 'wedge') {
      overlay.append(svgEl('path', {
        class: `hit-wedge ${cls}`,
        d: wedgePath(item),
      }));
    }
  }

  function positionTooltip(item) {
    if (!item || !hitmap?.viewBox) {
      tooltip.classList.add('hidden');
      return;
    }
    const pos = zoom.svgToStage(item.x, item.y, hitmap.viewBox);
    if (!pos) {
      tooltip.classList.add('hidden');
      return;
    }
    tooltip.classList.remove('hidden');
    const tw = tooltip.offsetWidth || 160;
    const th = tooltip.offsetHeight || 84;
    const stageRect = stage.getBoundingClientRect();
    const heading = stage.parentElement?.querySelector('.stage-heading');
    const topMin = heading ? Math.max(8, heading.getBoundingClientRect().bottom - stageRect.top + 8) : 8;
    const drawerEl = stage.parentElement?.querySelector('#plot-table-drawer:not(.hidden)');
    const barEl = stage.parentElement?.querySelector('#plot-statusbar:not(.hidden)');
    const bottomEdge = drawerEl ? drawerEl.getBoundingClientRect().top : (barEl ? barEl.getBoundingClientRect().top : stageRect.bottom);
    const topMax = Math.max(topMin, bottomEdge - stageRect.top - th - 8);
    let left = pos.x + 14;
    let top = pos.y - th / 2;
    if (left + tw > pos.stageWidth - 10) left = pos.x - tw - 14;
    left = Math.max(8, Math.min(pos.stageWidth - tw - 8, left));
    top = Math.max(topMin, Math.min(topMax, top));
    tooltip.style.left = `${Math.round(left)}px`;
    tooltip.style.top = `${Math.round(top)}px`;
  }

  function renderActive() {
    const active = hovered || pinned;
    const isPinned = Boolean(pinned && active === pinned);
    drawOverlay(active, isPinned);
    if (!active) {
      tooltip.classList.add('hidden');
      return;
    }
    const rows = [el('div', { class: 'tt-head', text: markHeader(active) })];
    for (const f of active.fields || []) {
      rows.push(el('div', { class: 'tt-row' }, [
        el('span', { class: 'tt-k', text: `${formatFieldKey(f.k)}: ` }),
        el('span', { class: 'tt-v', text: f.v }),
      ]));
    }
    if (isPinned) {
      rows.push(el('div', {
        class: 'tt-pin',
        text: zh() ? '已固定到数据表' : 'Pinned to table',
      }));
    }
    tooltip.replaceChildren(...rows);
    positionTooltip(active);
  }

  function setHitmap(nextHitmap) {
    hitmap = nextHitmap || null;
    index = hitmap ? buildSpatialIndex(hitmap) : null;
    hovered = null;
    pinned = null;
    overlay.replaceChildren();
    tooltip.classList.add('hidden');
    if (hitmap?.viewBox) {
      const [, , vw, vh] = hitmap.viewBox;
      overlay.setAttribute('viewBox', `0 0 ${vw} ${vh}`);
    }
  }

  function pinItem(item, notify = true) {
    pinned = item || null;
    hovered = null;
    renderActive();
    if (pinned) {
      announce(`${markHeader(pinned)} · ${(pinned.fields || []).map((f) => `${formatFieldKey(f.k)} ${f.v}`).join(', ')}`);
      if (notify) onPin?.(pinned);
    } else if (notify) {
      onClear?.();
    }
  }

  function highlightRow(rowIndex) {
    const match = findMarkByRow(hitmap, rowIndex);
    pinItem(match, false);
    return Boolean(match);
  }

  stage.addEventListener('pointermove', (event) => {
    if (!hitmap || stage.classList.contains('is-panning')) return;
    const pt = zoom.clientToSvg(event.clientX, event.clientY, hitmap.viewBox);
    if (!pt) {
      if (hovered) { hovered = null; renderActive(); }
      return;
    }
    const radius = HIT_RADIUS_PT / Math.max(0.5, Math.sqrt(zoom.getZoom()));
    const hit = hitTest(hitmap, index, pt.x, pt.y, radius);
    if (hit !== hovered) {
      hovered = hit;
      stage.classList.toggle('has-hit', Boolean(hit));
      renderActive();
    }
  });

  stage.addEventListener('pointerleave', () => {
    if (hovered) {
      hovered = null;
      stage.classList.remove('has-hit');
      renderActive();
    }
  });

  stage.addEventListener('click', (event) => {
    if (!hitmap || zoom.wasDragged()) return;
    if (!event.target.closest('#chart-viewport')) return;
    const pt = zoom.clientToSvg(event.clientX, event.clientY, hitmap.viewBox);
    if (!pt) return;
    const radius = HIT_RADIUS_PT / Math.max(0.5, Math.sqrt(zoom.getZoom()));
    const hit = hitTest(hitmap, index, pt.x, pt.y, radius);
    if (hit) {
      pinItem(hit, true);
    } else if (pinned) {
      pinItem(null, true);
    }
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && pinned && document.body.dataset.tab === 'plot') {
      pinItem(null, true);
    }
  });

  return {
    setHitmap,
    highlightRow,
    clearPin: () => pinItem(null, false),
    reposition: () => {
      const active = hovered || pinned;
      if (active) positionTooltip(active);
    },
    relocalize: () => renderActive(),
  };
}
