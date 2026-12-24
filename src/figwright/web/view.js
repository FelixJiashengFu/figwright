/* Where the figure sits in the window. The canvas runs under the floating
 * panels, so fitting and zooming aim at the part of it they leave free. */

const PAD = 36;          // room for the rulers and the resize handles
const MAX_FIT = 2.4;

/** The canvas area no panel covers, in the canvas element's own pixels. */
export function freeArea(wrap) {
  const css = getComputedStyle(wrap);
  const [top, right, bottom, left] = ['Top', 'Right', 'Bottom', 'Left'].map((side) => parseFloat(css[`padding${side}`]) || 0);
  const box = wrap.getBoundingClientRect();
  return { left, top, width: box.width - left - right, height: box.height - top - bottom };
}

/** The zoom and pan that centre the whole scene in `area`. */
export function fitView(scene, area) {
  const zoom = Math.max(0.1, Math.min(MAX_FIT, (area.width - PAD * 2) / scene.width, (area.height - PAD * 2) / scene.height));
  const centred = (from, room, size) => from + Math.max(PAD / 2, (room - size * zoom) / 2);
  return { zoom, pan: { x: centred(area.left, area.width, scene.width), y: centred(area.top, area.height, scene.height) } };
}
