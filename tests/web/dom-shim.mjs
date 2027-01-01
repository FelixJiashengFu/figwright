/* Just enough of a browser page for the modules that build dialogs, bars and lists. No layout, no parsing. */

const camel = (s) => s.replace(/-(\w)/g, (_, c) => c.toUpperCase());

/** `tag`, `#id`, `.class`, `[attr]` and `[attr=value]`, in lists and with ancestors. */
function matches(node, selector) {
  return selector.split(',').some((one) => {
    const chain = one.trim().split(/\s+/);
    const fits = (n, part) => [...part.replace(/:[\w-]+(\([^)]*\))?/g, '').matchAll(/([#.]?)([\w-]+)|\[([\w-]+)(?:="?([^"\]]*)"?)?\]/g)].every(([, mark, word, attr, value]) => {
      if (attr) return value === undefined ? n.hasAttribute(attr) : n.getAttribute(attr) === value;
      if (mark === '#') return n.id === word;
      return mark === '.' ? n.classList.contains(word) : n.tagName === word.toUpperCase();
    });
    if (!fits(node, chain.pop())) return false;
    let up = node.parentNode;
    while (chain.length) {
      while (up && !fits(up, chain.at(-1))) up = up.parentNode;
      if (!up) return false;
      chain.pop();
      up = up.parentNode;
    }
    return true;
  });
}

export class FakeElement extends EventTarget {
  constructor(tag) {
    super();
    Object.assign(this, { tagName: tag.toUpperCase(), childNodes: [], attributes: new Map(), parentNode: null, dataset: {}, value: '', hidden: false, tabIndex: 0, type: '', checked: false });
    this.style = { setProperty() {} };
    const names = () => (this.getAttribute('class') || '').split(' ').filter(Boolean);
    const write = (list) => this.setAttribute('class', list.join(' '));
    this.classList = {
      contains: (c) => names().includes(c),
      add: (c) => write([...new Set([...names(), c])]),
      remove: (c) => write(names().filter((n) => n !== c)),
      toggle: (c, on = !names().includes(c)) => { this.classList[on ? 'add' : 'remove'](c); return on; },
    };
  }

  get children() { return this.childNodes.filter((n) => n instanceof FakeElement); }

  get firstChild() { return this.childNodes[0]; }

  get nextElementSibling() { const { children } = this.parentNode; return children[children.indexOf(this) + 1] || null; }

  get previousElementSibling() { const { children } = this.parentNode; return children[children.indexOf(this) - 1] || null; }

  get id() { return this.getAttribute('id') || ''; }

  set id(v) { this.setAttribute('id', v); }

  get className() { return this.getAttribute('class') || ''; }

  set className(v) { this.setAttribute('class', v); }

  get textContent() { return this.childNodes.map((n) => (n instanceof FakeElement ? n.textContent : n)).join(''); }

  set textContent(v) { this.replaceChildren(String(v)); }

  get innerHTML() { return this._html ?? ''; }

  set innerHTML(v) { this.replaceChildren(); this._html = String(v); }

  get isConnected() { return this === globalThis.document.body || Boolean(this.parentNode?.isConnected); }

  setAttribute(k, v) { this.attributes.set(k, String(v)); if (k.startsWith('data-')) this.dataset[camel(k.slice(5))] = String(v); if (['value', 'type'].includes(k)) this[k] = String(v); if (k === 'checked') this.checked = true; }

  getAttribute(k) { return this.attributes.get(k) ?? null; }

  hasAttribute(k) { return this.attributes.has(k); }

  removeAttribute(k) { this.attributes.delete(k); }

  append(...nodes) { for (const n of nodes) { if (n instanceof FakeElement) { n.remove(); n.parentNode = this; } this.childNodes.push(n); } }

  after(...nodes) {
    if (!this.parentNode) return;
    for (const n of nodes) { if (n instanceof FakeElement) { n.remove(); n.parentNode = this.parentNode; } }
    this.parentNode.childNodes.splice(this.parentNode.childNodes.indexOf(this) + 1, 0, ...nodes);
  }

  replaceChildren(...nodes) { for (const n of this.children) n.parentNode = null; this.childNodes = []; this.append(...nodes); }

  remove() { if (this.parentNode) this.parentNode.childNodes = this.parentNode.childNodes.filter((n) => n !== this); this.parentNode = null; }

  querySelectorAll(selector) { return this.children.flatMap((n) => [...(matches(n, selector) ? [n] : []), ...n.querySelectorAll(selector)]); }

  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }

  closest(selector) { return matches(this, selector) ? this : this.parentNode?.closest(selector) || null; }

  contains(node) { return node === this || this.children.some((n) => n.contains(node)); }

  getClientRects() { return this.isConnected ? [1] : []; }

  scrollIntoView() {}

  focus() { if (this.isConnected && globalThis.document.activeElement !== this) { globalThis.document.activeElement.blur(); globalThis.document.activeElement = this; } }

  blur() { if (globalThis.document.activeElement !== this) return; globalThis.document.activeElement = globalThis.document.body; this.dispatchEvent(new Event('blur')); }

  click() { this.dispatchEvent(new Event('click')); }

  // A browser reports the closing of a dialog a moment later, as a task of its own.
  showModal() { this.open = true; }

  close() { this.open = false; setTimeout(() => this.dispatchEvent(new Event('close'))); }
}

/** An event with extra fields, such as `key` or `dataTransfer`. */
export const event = (type, fields = {}) => Object.assign(new Event(type, { cancelable: true }), fields);

/** Open a page that holds one element per `tag#id`. */
export function openPage(...parts) {
  const body = new FakeElement('body');
  globalThis.HTMLElement = FakeElement;
  globalThis.window = new EventTarget();
  globalThis.document = Object.assign(new EventTarget(), {
    body, head: new FakeElement('head'), documentElement: new FakeElement('html'), activeElement: body,
    createElement: (tag) => new FakeElement(tag),
    getElementById: (id) => body.querySelector(`#${id}`),
    querySelector: (s) => body.querySelector(s),
    querySelectorAll: (s) => body.querySelectorAll(s),
  });
  globalThis.matchMedia = () => ({ matches: false, addEventListener() {} });
  globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
  for (const part of ['dialog#dialog', 'div#toast', 'p#status', 'div#sr-polite', 'div#sr-assertive', 'div#busy', 'p#busy-text', ...parts]) {
    const [tag, id] = part.split('#');
    const node = new FakeElement(tag);
    node.id = id;
    body.append(node);
  }
  return Object.fromEntries(body.children.map((n) => [n.id, n]));
}

export const wait = (ms = 0) => new Promise((resolve) => { setTimeout(resolve, ms); });

/** Answer the server's paths from `routes`: `{ 'POST /api/x': (body) => [status, json] }`. Returns the calls made. */
export function serve(routes) {
  const calls = [];
  globalThis.fetch = async (path, { method = 'GET', body } = {}) => {
    const sent = typeof body === 'string' ? JSON.parse(body) : body;
    calls.push({ method, path, body: sent });
    const [status, json] = (await routes[`${method} ${path}`]?.(sent)) || [404, { error: { code: 'not_found', message: path } }];
    return new Response(JSON.stringify(json), { status, headers: { 'Content-Type': 'application/json' } });
  };
  return calls;
}

const records = new Map();   // pages open the database once and keep it

/** A small stand-in for the browser's database, emptied. Returns the records of the store, by id. */
export function openDatabase() {
  records.clear();
  const answer = (request, result) => setTimeout(() => { request.result = result; request.onsuccess?.(); });
  const objectStore = () => ({
    put: (r) => { records.set(r.id, structuredClone(r)); return {}; },
    delete: (id) => { records.delete(id); return {}; },
    getAll: () => ({ result: [...records.values()].map((r) => structuredClone(r)) }),
  });
  globalThis.indexedDB = {
    open: () => { const request = {}; answer(request, { transaction: () => { const tx = { objectStore }; setTimeout(() => tx.oncomplete?.()); return tx; } }); return request; },
  };
  return records;
}
