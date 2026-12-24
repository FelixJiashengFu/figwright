/* A chart on the canvas: placed at its true size on paper, which stays written on the node. */

import { trueSize } from './print-size.js';
import { printWidth } from './rulers.js';

const MM_PER_PX = 25.4 / 96;

/**
 * Put the picture of a chart on the canvas. It gets the width it was made
 * for, unless the figure is narrower than that. `out.smallest_pt` is its smallest
 * lettering; without it the status bar says that the picture was not checked.
 */
export function placeChart(ed, out) {
  const made = { w: out.width * MM_PER_PX, h: out.height * MM_PER_PX };
  const { w, h } = trueSize(ed.scene, printWidth().mm, made);
  const node = ed.placeImage(out.image, w, h, out.title);
  if (out.smallest_pt) node.print = { ...made, pt: out.smallest_pt };
  return node;
}
