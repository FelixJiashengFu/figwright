/* Centralized custom event names and safe dispatch/subscribe helpers. */

export const EVENTS = Object.freeze({
  TAB: 'fw:tab',
  LANG: 'fw:lang',
  THEME: 'fw:theme',
  APPEARANCE: 'fw:appearance',
  SCENE_LOADED: 'fw:scene-loaded',
  CHART_LOADED: 'fw:chart-loaded',
  IMAGE_LOADED: 'fw:image-loaded',
  TEMPLATE_PLOT: 'fw:template-plot',
  SAVED: 'fw:saved',
});

const fallbackTarget = new EventTarget();

function resolveTarget(target) {
  if (target) return target;
  if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') return window;
  return fallbackTarget;
}

export function emit(type, detail, target) {
  const bus = resolveTarget(target);
  const event = detail === undefined
    ? new Event(type)
    : new CustomEvent(type, { detail });
  bus.dispatchEvent(event);
  return event;
}

export function on(type, listener, options, target) {
  const bus = resolveTarget(target);
  bus.addEventListener(type, listener, options);
  return () => bus.removeEventListener(type, listener, options);
}
