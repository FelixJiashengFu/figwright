/* Zoom, drag-to-pan, scroll-wheel zoom, and Fit-to-view for the Charts stage. */

const MIN_ZOOM = 0.25;
const MAX_ZOOM = 4.0;
const STEP = 1.25;
const DRAG_THRESHOLD = 4;

export function createPlotZoom({ stage, viewport, outBtn, inBtn, fitBtn, label, onTransform }) {
  let zoom = 1;
  let panX = 0;
  let panY = 0;
  let enabled = false;
  let drag = null;
  let draggedRecently = false;

  const clampZoom = (z) => Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, z));

  function apply() {
    viewport.style.transform = `translate(${panX.toFixed(1)}px, ${panY.toFixed(1)}px) scale(${zoom.toFixed(4)})`;
    if (label) label.textContent = `${Math.round(zoom * 100)}%`;
    stage.classList.toggle('is-zoomed', zoom > 1.001 || Math.abs(panX) > 1 || Math.abs(panY) > 1);
    onTransform?.({ zoom, panX, panY });
  }

  function reset() {
    zoom = 1;
    panX = 0;
    panY = 0;
    apply();
  }

  function setEnabled(ready) {
    enabled = Boolean(ready);
    for (const btn of [outBtn, inBtn, fitBtn]) {
      if (btn) btn.disabled = !enabled;
    }
    if (!enabled) reset();
  }

  function zoomAround(nextZoom, clientX, clientY) {
    const clamped = clampZoom(nextZoom);
    if (Math.abs(clamped - zoom) < 1e-4) return;
    const rect = stage.getBoundingClientRect();
    const cx = (clientX ?? (rect.left + rect.width / 2)) - (rect.left + rect.width / 2);
    const cy = (clientY ?? (rect.top + rect.height / 2)) - (rect.top + rect.height / 2);
    const ratio = clamped / zoom;
    panX = cx - (cx - panX) * ratio;
    panY = cy - (cy - panY) * ratio;
    zoom = clamped;
    apply();
  }

  outBtn?.addEventListener('click', () => { if (enabled) zoomAround(zoom / STEP); });
  inBtn?.addEventListener('click', () => { if (enabled) zoomAround(zoom * STEP); });
  fitBtn?.addEventListener('click', () => { if (enabled) reset(); });

  stage.addEventListener('wheel', (event) => {
    if (!enabled) return;
    if (!event.target.closest('#chart-viewport')) return;
    event.preventDefault();
    const factor = event.deltaY < 0 ? 1.14 : 1 / 1.14;
    zoomAround(zoom * factor, event.clientX, event.clientY);
  }, { passive: false });

  stage.addEventListener('pointerdown', (event) => {
    if (!enabled || event.button !== 0) return;
    if (!event.target.closest('#chart-viewport')) return;
    drag = {
      id: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      originX: panX,
      originY: panY,
      moved: false,
    };
  });

  stage.addEventListener('pointermove', (event) => {
    if (!drag || event.pointerId !== drag.id) return;
    const dx = event.clientX - drag.startX;
    const dy = event.clientY - drag.startY;
    if (!drag.moved && Math.hypot(dx, dy) >= DRAG_THRESHOLD) {
      drag.moved = true;
      stage.classList.add('is-panning');
      try { stage.setPointerCapture(event.pointerId); } catch { /* synthetic event */ }
    }
    if (drag.moved) {
      panX = drag.originX + dx;
      panY = drag.originY + dy;
      apply();
    }
  });

  const endDrag = (event) => {
    if (!drag || (event.pointerId !== undefined && event.pointerId !== drag.id)) return;
    if (drag.moved) {
      draggedRecently = true;
      setTimeout(() => { draggedRecently = false; }, 40);
      stage.classList.remove('is-panning');
      try { stage.releasePointerCapture(event.pointerId); } catch { /* already released */ }
    }
    drag = null;
  };
  stage.addEventListener('pointerup', endDrag);
  stage.addEventListener('pointercancel', endDrag);

  /** Map browser client coordinates to SVG viewBox coordinates at any zoom/pan level. */
  function clientToSvg(clientX, clientY, viewBox) {
    const svg = viewport.querySelector('#chart svg');
    if (!svg || !viewBox) return null;
    const rect = svg.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const [vx, vy, vw, vh] = viewBox;
    return {
      x: vx + ((clientX - rect.left) / rect.width) * vw,
      y: vy + ((clientY - rect.top) / rect.height) * vh,
      rect,
    };
  }

  /** Map SVG viewBox coordinates to stage-relative CSS pixels for tooltip anchoring. */
  function svgToStage(sx, sy, viewBox) {
    const svg = viewport.querySelector('#chart svg');
    if (!svg || !viewBox) return null;
    const svgRect = svg.getBoundingClientRect();
    const stageRect = stage.getBoundingClientRect();
    const [vx, vy, vw, vh] = viewBox;
    return {
      x: (svgRect.left - stageRect.left) + ((sx - vx) / vw) * svgRect.width,
      y: (svgRect.top - stageRect.top) + ((sy - vy) / vh) * svgRect.height,
      stageWidth: stageRect.width,
      stageHeight: stageRect.height,
    };
  }

  setEnabled(false);
  return {
    reset,
    setEnabled,
    zoomIn: () => enabled && zoomAround(zoom * STEP),
    zoomOut: () => enabled && zoomAround(zoom / STEP),
    getZoom: () => zoom,
    wasDragged: () => draggedRecently,
    clientToSvg,
    svgToStage,
  };
}
