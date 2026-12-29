import test from 'node:test';
import assert from 'node:assert/strict';

const NON_LAUNCHER_MODULES = [
  '../../src/figwright/web/core/state.js',
  '../../src/figwright/web/core/events.js',
  '../../src/figwright/web/core/dom.js',
  '../../src/figwright/web/core/api.js',
  '../../src/figwright/web/i18n.js',
  '../../src/figwright/web/notes.js',
  '../../src/figwright/web/scene.js',
  '../../src/figwright/web/scene-text.js',
  '../../src/figwright/web/scene-geometry.js',
  '../../src/figwright/web/styles.js',
  '../../src/figwright/web/panels.js',
  '../../src/figwright/web/projects.js',
  '../../src/figwright/web/settings.js',
  '../../src/figwright/web/imagelab.js',
  '../../src/figwright/web/illustrations.js',
  '../../src/figwright/web/chart-project.js',
  '../../src/figwright/web/editor.js',
  '../../src/figwright/web/canvas-renderer.js',
  '../../src/figwright/web/canvas-pointer.js',
  '../../src/figwright/web/canvas-commands.js',
  '../../src/figwright/web/canvas-chrome.js',
  '../../src/figwright/web/plot.js',
  '../../src/figwright/web/boot.js',
  '../../src/figwright/web/shell.js',
  '../../src/figwright/web/rulers.js',
  '../../src/figwright/web/print-size.js',
  '../../src/figwright/web/draft.js',
  '../../src/figwright/web/drops.js',
  '../../src/figwright/web/palette.js',
  '../../src/figwright/web/prisma-form.js',
  '../../src/figwright/web/theme-boot.js',
  '../../src/figwright/web/plot-kinds.js',
  '../../src/figwright/web/plot-stats.js',
  '../../src/figwright/web/notes-bio.js',
  '../../src/figwright/web/notes-engine.js',
  '../../src/figwright/web/notes-ai.js',
  '../../src/figwright/web/plot-filters.js',
  '../../src/figwright/web/plot-start.js',
  '../../src/figwright/web/plot-print.js',
  '../../src/figwright/web/chart-caption.js',
  '../../src/figwright/web/chart-picture.js',
  '../../src/figwright/web/chart-to-canvas.js',
];

test('every non-launcher web module imports cleanly in Node.js without browser globals', async () => {
  assert.equal(typeof globalThis.document, 'undefined');
  assert.equal(typeof globalThis.window, 'undefined');

  for (const specifier of NON_LAUNCHER_MODULES) {
    const mod = await import(specifier);
    assert.ok(mod && typeof mod === 'object', `expected module exports from ${specifier}`);
  }
});

test('boot.js exports boot and setup helpers without executing on import', async () => {
  const bootMod = await import('../../src/figwright/web/boot.js');
  assert.equal(typeof bootMod.boot, 'function');
  assert.equal(typeof bootMod.setupDraw, 'function');
  assert.equal(typeof bootMod.setupPanels, 'function');
  assert.equal(typeof bootMod.exportDialog, 'function');
  assert.equal(typeof bootMod.printVector, 'function');
});
