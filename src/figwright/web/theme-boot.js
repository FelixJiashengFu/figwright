/* Light, dark, or follow the system. This is a plain script in <head>, so the
 * choice is applied before the first paint.
 *
 * The dark palette lives in ordinary `prefers-color-scheme` rules. Forcing a
 * mode rewrites the condition of those rules instead of keeping a second copy
 * of every colour, which could drift from the first.
 */
(() => {
  if (typeof document === 'undefined') return;
  const KEY = 'fw.appearance';
  const MODES = ['system', 'light', 'dark'];
  const SYSTEM = '(prefers-color-scheme: dark)';
  const rules = [];
  for (const sheet of document.styleSheets) {
    for (const rule of sheet.cssRules) if (rule.media?.mediaText === SYSTEM) rules.push(rule);
  }
  const read = () => {
    try {
      const saved = localStorage.getItem(KEY);
      return MODES.includes(saved) ? saved : 'system';
    } catch { return 'system'; }
  };
  const apply = (mode) => {
    const condition = { system: SYSTEM, dark: 'all', light: 'not all' }[mode];
    for (const rule of rules) rule.media.mediaText = condition;
    document.documentElement.style.colorScheme = mode === 'system' ? '' : mode;
    document.documentElement.dataset.appearance = mode;
  };
  globalThis.fwAppearance = {
    MODES,
    get: read,
    set(mode) {
      const next = MODES.includes(mode) ? mode : 'system';
      try { localStorage.setItem(KEY, next); } catch { /* applies to this visit only */ }
      apply(next);
      return next;
    },
  };
  apply(read());
})();
