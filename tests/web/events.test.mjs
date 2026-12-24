import test from 'node:test';
import assert from 'node:assert/strict';

import { EVENTS, emit, on } from '../../src/figwright/web/core/events.js';

test('EVENTS exposes all 9 frozen fw:* custom event names', () => {
  assert.ok(Object.isFrozen(EVENTS));
  assert.deepEqual(Object.values(EVENTS).sort(), [
    'fw:appearance',
    'fw:chart-loaded',
    'fw:image-loaded',
    'fw:lang',
    'fw:saved',
    'fw:scene-loaded',
    'fw:tab',
    'fw:template-plot',
    'fw:theme',
  ]);
});

test('emit and on deliver events with and without detail and support unsubscribe', () => {
  const received = [];
  const offTab = on(EVENTS.TAB, (e) => received.push({ type: e.type, detail: e.detail }));
  const offLang = on(EVENTS.LANG, (e) => received.push({ type: e.type, detail: e.detail }));

  emit(EVENTS.TAB, 'plot');
  emit(EVENTS.LANG);
  offTab();
  emit(EVENTS.TAB, 'settings');
  offLang();
  emit(EVENTS.LANG);

  assert.deepEqual(received, [
    { type: 'fw:tab', detail: 'plot' },
    { type: 'fw:lang', detail: undefined },
  ]);
});

test('emit and on respect an explicit EventTarget bus', () => {
  const bus = new EventTarget();
  const seen = [];
  const off = on(EVENTS.THEME, (e) => seen.push(e.detail), undefined, bus);
  emit(EVENTS.THEME, 'blueprint', bus);
  emit(EVENTS.THEME, 'ignored-on-default-bus');
  off();

  assert.deepEqual(seen, ['blueprint']);
});
