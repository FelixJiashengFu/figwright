import test from 'node:test';
import assert from 'node:assert/strict';

import { ApiError, api, runJob } from '../../src/figwright/web/core/api.js';

function jsonResponse(body, status = 200, headers = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
}

async function withMockFetch(handler, fn) {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = handler;
  try {
    return await fn();
  } finally {
    globalThis.fetch = originalFetch;
  }
}

test('ApiError preserves message, code, status, and Error inheritance', () => {
  const err = new ApiError('Bad input', 'invalid_scene', 422);
  assert.ok(err instanceof Error);
  assert.ok(err instanceof ApiError);
  assert.equal(err.name, 'ApiError');
  assert.equal(err.message, 'Bad input');
  assert.equal(err.code, 'invalid_scene');
  assert.equal(err.status, 422);
});

test('api.get and api.send parse JSON responses and handle 204', async () => {
  const calls = [];
  await withMockFetch(async (path, init) => {
    calls.push({ path, init });
    if (path === '/api/health') return jsonResponse({ ok: true });
    if (path === '/api/empty') return new Response(null, { status: 204 });
    return jsonResponse({ saved: true });
  }, async () => {
    assert.deepEqual(await api.get('/api/health'), { ok: true });
    assert.deepEqual(await api.send('/api/config', { lang: 'en' }, 'PUT'), { saved: true });
    assert.equal(await api.send('/api/empty', {}, 'POST'), null);
  });

  assert.equal(calls[0].path, '/api/health');
  assert.equal(calls[1].init.method, 'PUT');
  assert.equal(calls[1].init.headers['Content-Type'], 'application/json');
  assert.equal(calls[1].init.body, JSON.stringify({ lang: 'en' }));
});

test('api throws ApiError with server error payload or HTTP status fallback', async () => {
  await withMockFetch(async (path) => {
    if (path === '/api/json-err') {
      return jsonResponse({ error: { message: 'Missing key', code: 'no_key' } }, 400);
    }
    return new Response('Internal error', { status: 502 });
  }, async () => {
    await assert.rejects(
      () => api.get('/api/json-err'),
      (err) => err instanceof ApiError && err.message === 'Missing key' && err.code === 'no_key' && err.status === 400,
    );
    await assert.rejects(
      () => api.get('/api/text-err'),
      (err) => err instanceof ApiError && err.message === 'HTTP 502' && err.code === 'http' && err.status === 502,
    );
  });
});

test('api.download decodes UTF-8 filename, notes, and info headers', async () => {
  await withMockFetch(async () => new Response('svg-data', {
    status: 200,
    headers: {
      'Content-Disposition': "attachment; filename=\"fallback.svg\"; filename*=UTF-8''figure%201.svg",
      'X-Figwright-Notes': encodeURIComponent(JSON.stringify(['note A'])),
      'X-Figwright-Info': encodeURIComponent(JSON.stringify({ width: 800, height: 600 })),
    },
  }), async () => {
    const out = await api.download('/api/export', { format: 'svg' });
    assert.equal(out.filename, 'figure 1.svg');
    assert.deepEqual(out.notes, ['note A']);
    assert.deepEqual(out.info, { width: 800, height: 600 });
    assert.equal(await out.blob.text(), 'svg-data');
  });
});

test('runJob polls until done and returns result', async () => {
  const states = [
    { status: 'running', stage: 'layout', seconds: 3.4 },
    { status: 'done', result: { scene: { id: 's1' } } },
  ];
  let polls = 0;

  await withMockFetch(async (path) => {
    assert.equal(path, '/api/jobs/job-1');
    return jsonResponse(states[polls++]);
  }, async () => {
    const result = await runJob(async () => ({ job: 'job-1' }), 'Working', { pollInterval: 0 });
    assert.deepEqual(result, { scene: { id: 's1' } });
    assert.equal(polls, 2);
  });
});

test('runJob returns null on cancelled and throws ApiError on error', async () => {
  await withMockFetch(async (path) => {
    if (path === '/api/jobs/job-cancel') return jsonResponse({ status: 'cancelled' });
    return jsonResponse({ status: 'error', error: { message: 'Model failed', code: 'provider_error' } });
  }, async () => {
    const cancelled = await runJob(async () => ({ job: 'job-cancel' }), 'Cancel test', { pollInterval: 0 });
    assert.equal(cancelled, null);

    await assert.rejects(
      () => runJob(async () => ({ job: 'job-err' }), 'Error test', { pollInterval: 0 }),
      (err) => err instanceof ApiError && err.message === 'Model failed' && err.code === 'provider_error',
    );
  });
});

test('runJob rejects concurrent invocation while another job is active', async () => {
  let releaseFirst;
  const gate = new Promise((resolve) => { releaseFirst = resolve; });

  await withMockFetch(async () => {
    await gate;
    return jsonResponse({ status: 'done', result: { ok: true } });
  }, async () => {
    const first = runJob(async () => ({ job: 'job-a' }), 'First', { pollInterval: 0 });
    const second = await runJob(async () => ({ job: 'job-b' }), 'Second', { pollInterval: 0 });
    assert.equal(second, null);
    releaseFirst();
    assert.deepEqual(await first, { ok: true });
  });
});
