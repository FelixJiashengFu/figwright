import test from 'node:test';
import assert from 'node:assert/strict';

import { getLang, name, setLang, t } from '../../src/figwright/web/i18n.js';
import { say, sayAll } from '../../src/figwright/web/notes.js';

test('i18n setLang, getLang, t, and name handle zh/en switching and fallbacks', () => {
  const prev = getLang();
  try {
    assert.equal(setLang('en'), 'en');
    assert.equal(getLang(), 'en');
    assert.equal(t('tab.draw'), 'Draw');
    assert.equal(t('confirm.delete', { name: 'Figure 1' }), 'Delete "Figure 1"? This cannot be undone.');
    assert.equal(t('nonexistent.key'), 'nonexistent.key');
    assert.equal(name('plotKind', 'box'), 'Box');
    assert.equal(name('unknownGroup', 'raw'), 'raw');

    assert.equal(setLang('zh'), 'zh');
    assert.equal(getLang(), 'zh');
    assert.equal(t('tab.draw'), '画图');
    assert.equal(name('plotKind', 'box'), '箱线图');

    // Non-'en' values normalize to 'zh'
    assert.equal(setLang('fr'), 'zh');
  } finally {
    setLang(prev);
  }
});

test('notes say and sayAll translate known engine messages in zh and pass through in en', () => {
  const prev = getLang();
  try {
    setLang('en');
    assert.equal(say('The figure has no elements.'), 'The figure has no elements.');

    setLang('zh');
    assert.equal(say('The figure has no elements.'), '这张图是空的。');
    assert.equal(
      say('This chart supports up to 12 groups. Found 15.'),
      '此图最多支持 12 个分组，当前有 15 个。请先筛选或汇总数据。',
    );
    assert.equal(say('Unrecognized engine message'), 'Unrecognized engine message');
    assert.equal(say(null), null);
    assert.deepEqual(
      sayAll(['empty margins trimmed', 'custom note']),
      ['裁掉了空白边', 'custom note'],
    );
  } finally {
    setLang(prev);
  }
});
