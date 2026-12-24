/* HTTP API client, error class, and background job polling. */

import { getLang, t } from '../i18n.js';
import { busy, busyText, toast } from './dom.js';

const TOKEN_KEY = 'fw.token';

function token() {
  if (typeof location !== 'undefined' && location?.href) {
    try {
      const url = new URL(location.href);
      const q = url.searchParams.get('token');
      if (q) {
        try { globalThis.sessionStorage?.setItem(TOKEN_KEY, q); } catch { /* private window */ }
        url.searchParams.delete('token');
        if (typeof history !== 'undefined' && history?.replaceState) {
          history.replaceState(null, '', url);
        }
        return q;
      }
    } catch { /* non-URL location */ }
  }
  try { return globalThis.sessionStorage?.getItem(TOKEN_KEY) || ''; } catch { return ''; }
}

function headers(extra) {
  const h = { ...(extra || {}) };
  const tk = token();
  if (tk) h['X-Figwright-Token'] = tk;
  return h;
}

export class ApiError extends Error {
  constructor(message, code, status) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
  }
}

async function parse(res) {
  if (res.ok) return res;
  let message = `HTTP ${res.status}`;
  let code = 'http';
  try {
    const body = await res.json();
    if (body && body.error) { message = body.error.message || message; code = body.error.code || code; }
  } catch { /* not JSON */ }
  throw new ApiError(message, code, res.status);
}

export const api = {
  async get(path) {
    const res = await parse(await fetch(path, { headers: headers(), credentials: 'same-origin' }));
    return res.json();
  },
  async send(path, body, method = 'POST') {
    const res = await parse(await fetch(path, {
      method, credentials: 'same-origin',
      headers: headers({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(body ?? {}),
    }));
    return res.status === 204 ? null : res.json();
  },
  async form(path, data) {
    const res = await parse(await fetch(path, { method: 'POST', credentials: 'same-origin', headers: headers(), body: data }));
    return res.json();
  },
  async del(path) {
    const res = await parse(await fetch(path, { method: 'DELETE', credentials: 'same-origin', headers: headers() }));
    return res.json();
  },
  /** POST that returns a file; hands back the blob plus the server's notes. */
  async download(path, body) {
    const res = await parse(await fetch(path, {
      method: 'POST', credentials: 'same-origin',
      headers: headers({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(body ?? {}),
    }));
    const read = (h) => { try { return JSON.parse(decodeURIComponent(res.headers.get(h) || '')); } catch { return null; } };
    const disp = res.headers.get('Content-Disposition') || '';
    const star = /filename\*=UTF-8''([^;]+)/i.exec(disp);
    const plain = /filename="([^"]+)"/i.exec(disp);
    return {
      blob: await res.blob(),
      filename: star ? decodeURIComponent(star[1]) : (plain ? plain[1] : 'figwright'),
      notes: read('X-Figwright-Notes') || [],
      info: read('X-Figwright-Info'),
    };
  },
};

const tableRefresh = new WeakMap();

async function refreshPlotTable(table) {
  let inflight = tableRefresh.get(table);
  if (!inflight) {
    const form = new FormData();
    form.append('file', new Blob([table.csv], { type: 'text/csv' }), 'table.csv');
    inflight = api.form('/api/plot/table', form)
      .then((fresh) => {
        table.table_id = fresh.table_id;
        return fresh.table_id;
      })
      .finally(() => { tableRefresh.delete(table); });
    tableRefresh.set(table, inflight);
  }
  return inflight;
}

/** Run a Plot API call using table_id, transparently re-registering table.csv once if the handle expired. */
export async function withPlotTable(table, request) {
  const sentId = table?.table_id || null;
  const source = () => (table?.table_id ? { table_id: table.table_id } : { csv: table?.csv });
  try {
    return await request(source());
  } catch (err) {
    if (!(err instanceof ApiError) || err.code !== 'table_expired' || !table?.csv) throw err;
    if (!table.table_id || table.table_id === sentId) {
      await refreshPlotTable(table);
    }
    return request(source());
  }
}

/** The server's word for a step, as something to read. An unknown word keeps the job's own label. */
export function stageText(stage, fallback) {
  const key = `stage.${stage}`;
  const text = t(key);
  return text === key ? fallback : text;
}

/** Start a background job and wait for it, showing progress. */
let jobRunning = false;
export async function runJob(start, label, opts = {}) {
  if (jobRunning) {
    toast(getLang() === 'zh' ? '已有任务正在运行' : 'A job is already running', true);
    return null;
  }
  jobRunning = true;
  busy(label || '...');
  const pollInterval = opts.pollInterval;
  try {
    const { job } = await start();
    busy(label || '...', async () => { try { await api.del(`/api/jobs/${job}`); } catch { /* already gone */ } });
    let said = '';
    for (let i = 0; ; i++) {
      const wait = typeof pollInterval === 'function'
        ? pollInterval(i)
        : (pollInterval ?? (i < 10 ? 220 : 600));
      await new Promise((r) => setTimeout(r, wait));
      const view = await api.get(`/api/jobs/${job}`);
      if (view.stage) {
        const stage = stageText(view.stage, label || '...');
        busyText(view.seconds > 2 ? t('stage.time', { stage, n: Math.round(view.seconds) }) : stage, stage === said ? '' : stage);
        said = stage;
      }
      if (view.status === 'done') return view.result;
      if (view.status === 'cancelled') return null;
      if (view.status === 'error') throw new ApiError(view.error?.message || 'failed', view.error?.code);
    }
  } finally { jobRunning = false; busy(null); }
}
