/* The words in index.html are what a visitor sees before the scripts run, so they must equal the word table. */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import { STRINGS } from '../../src/figwright/web/i18n.js';

const html = readFileSync(new URL('../../src/figwright/web/index.html', import.meta.url), 'utf8');
const decode = (s) => s.replaceAll('&quot;', '"').replaceAll('&amp;', '&');

test('texts in the page equal the Chinese word table', () => {
  const found = [...html.matchAll(/<[^<>]*\bdata-i="([^"]+)"[^<>]*>([^<]*)<\//g)];
  assert.ok(found.length > 60, `only ${found.length} labelled texts found`);
  for (const [, key, text] of found) assert.equal(decode(text), STRINGS.zh[key], key);
});

test('labels, titles and placeholders in the page equal the Chinese word table', () => {
  let checked = 0;
  for (const [tag] of html.matchAll(/<[a-z][^<>]*\bdata-i-(?:ph|label|ctrl)="[^<>]*>/g)) {
    for (const [attribute, names] of [['data-i-ph', ['placeholder']], ['data-i-label', ['aria-label']], ['data-i-ctrl', ['aria-label', 'title']]]) {
      const key = new RegExp(`\\b${attribute}="([^"]+)"`).exec(tag)?.[1];
      if (!key) continue;
      for (const name of names) {
        const value = new RegExp(`\\s${name}="([^"]*)"`).exec(tag)?.[1];
        if (value === undefined) continue;
        assert.equal(decode(value), STRINGS.zh[key], `${key} in ${name}`);
        checked += 1;
      }
    }
  }
  assert.ok(checked > 40, `only ${checked} labels found`);
});

test('both languages have the same words, and placeholders in them agree', () => {
  assert.deepEqual(Object.keys(STRINGS.zh).sort(), Object.keys(STRINGS.en).sort());
  const slots = (s) => [...new Set(s.match(/\{\w+\}/g) || [])].sort().join();
  for (const key of Object.keys(STRINGS.zh)) assert.equal(slots(STRINGS.en[key]), slots(STRINGS.zh[key]), key);
});
