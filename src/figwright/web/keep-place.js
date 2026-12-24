/* Rebuild a panel without taking the keyboard, or a click half made, from the person using it. */

let leaving = false;   // a field is committing because the focus is on its way somewhere else
let pressed = false;   // the mouse button is down, so its click is still to come
let watching = false;
const waiting = new Map();

function flush() {
  if (pressed) return;
  const draws = [...waiting.values()];
  waiting.clear();
  for (const draw of draws) draw();
}

function watch() {
  if (watching) return;
  watching = true;
  document.addEventListener('change', (e) => { leaving = e.target !== document.activeElement; }, true);
  document.addEventListener('change', () => { leaving = false; });
  window.addEventListener('pointerdown', () => { pressed = true; }, true);
  // A native menu can swallow the release; the next key shows that it is over.
  for (const type of ['pointerup', 'pointercancel', 'keydown']) {
    window.addEventListener(type, () => { pressed = false; if (waiting.size) setTimeout(flush); }, true);
  }
}

/**
 * Run `draw`, which rebuilds `box`, at once if possible. A field commits its text
 * as the focus leaves it: in the middle of a Tab, or between the press and the
 * release on another control. Rebuilding right then would remove the control
 * about to be used, so the drawing waits until the focus or the click has landed.
 */
export function whenSettled(box, draw) {
  watch();
  if (!leaving) { waiting.delete(box); draw(); return; }
  waiting.set(box, draw);
  if (!pressed) setTimeout(flush);
}

const nameOf = (n) => n.dataset.keep || n.getAttribute('aria-label') || n.labels?.[0]?.textContent || n.textContent;

/**
 * Run `draw`, then give the focus back to the control that had it: the one of the
 * same kind and name. If that control is gone, `fallback` gets the focus.
 */
export function keepFocus(box, draw, fallback) {
  const held = document.activeElement;
  if (!held || !box.contains(held)) { draw(); return; }
  const wanted = nameOf(held);
  const alike = () => [...box.querySelectorAll(held.tagName)].filter((n) => nameOf(n) === wanted);
  const index = alike().indexOf(held);
  const caret = /^text/.test(held.type) ? [held.selectionStart, held.selectionEnd] : null;
  const focusVisible = held.matches(':focus-visible');
  draw();
  const next = alike()[index];
  (next || fallback).focus({ preventScroll: true, focusVisible });
  if (next && caret) next.setSelectionRange(...caret);
  // A number does not tell where its caret was. Selected, as after Tab, it is replaced by what is typed next.
  else if (next?.type === 'number') next.select();
}
