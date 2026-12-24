/* Light, dark, or follow the system, and the backdrop for each. This is a plain
 * script in <head>, so the choice is applied before the first paint.
 *
 * Both palettes live in ordinary `prefers-color-scheme` rules. Choosing a mode
 * rewrites the condition of those rules instead of keeping a second copy of
 * every colour, which could drift from the first.
 */
(() => {
  if (typeof document === 'undefined') return;
  const KEY = 'fw.appearance';
  const MODES = ['system', 'light', 'dark'];
  const BACKDROPS = {
    dark: ['space', 'graphite', 'abyss', 'starry', 'nebula', 'blueprint', 'sunset'],
    light: ['lab', 'rice', 'sand', 'mist', 'mountain', 'salt', 'dawn'],
  };
  const DARK = '(prefers-color-scheme: dark)';
  const LIGHT = '(prefers-color-scheme: light)';
  const root = document.documentElement;
  const rules = { [DARK]: [], [LIGHT]: [] };
  for (const sheet of document.styleSheets) {
    for (const rule of sheet.cssRules) rules[rule.media?.mediaText]?.push(rule);
  }
  const load = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
  const keep = (key, value) => { try { localStorage.setItem(key, value); } catch { /* this visit only */ } };
  const readMode = () => { const saved = load(KEY); return MODES.includes(saved) ? saved : 'dark'; };
  const readBackdrop = (scheme) => {
    const saved = load(`fw.backdrop-${scheme}`);
    return BACKDROPS[scheme].includes(saved) ? saved : BACKDROPS[scheme][0];
  };
  const apply = (mode) => {
    const when = (own, scheme) => ({ system: scheme, [own]: 'all' }[mode] || 'not all');
    for (const rule of rules[DARK]) rule.media.mediaText = when('dark', DARK);
    for (const rule of rules[LIGHT]) rule.media.mediaText = when('light', LIGHT);
    root.style.colorScheme = mode === 'system' ? 'light dark' : mode;
    root.dataset.appearance = mode;
  };
  const dress = () => {
    for (const scheme of ['dark', 'light']) root.dataset[scheme] = readBackdrop(scheme);
    root.classList.toggle('solid', load('fw.solid') === 'on');
  };
  globalThis.fwAppearance = {
    MODES,
    BACKDROPS,
    get: readMode,
    set(mode) {
      const next = MODES.includes(mode) ? mode : 'dark';
      keep(KEY, next);
      apply(next);
      return next;
    },
    /** The scheme on screen now, with "system" resolved. */
    scheme() {
      const mode = root.dataset.appearance;
      return mode === 'system' ? (matchMedia(DARK).matches ? 'dark' : 'light') : mode;
    },
    backdrop: (scheme) => root.dataset[scheme],
    setBackdrop(scheme, id) {
      if (!BACKDROPS[scheme]?.includes(id)) return;
      keep(`fw.backdrop-${scheme}`, id);
      root.dataset[scheme] = id;
    },
    solid: () => root.classList.contains('solid'),
    setSolid(on) { keep('fw.solid', on ? 'on' : 'off'); root.classList.toggle('solid', on); },
  };
  apply(readMode());
  dress();
})();
