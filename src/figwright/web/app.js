/* Browser entry point for the Figwright web client. */

import { boot } from './boot.js';
import { fail } from './core/dom.js';

boot().catch((err) => {
  fail(err);
  const node = document.getElementById('status');
  if (node) node.textContent = String(err);
});
