const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const express = require('express');
const { createExpertCriterionRouter, publicError } = require('../src/research/expertCriterionRouter');
const { createExpertCriterionService } = require('../src/research/expertCriterionService');
const F = require('./fixtures/expertCriterionFixture');
async function fixture(t, options = {}) {
  const executor = F.fakeExecutor(options), journal = F.journal();
  const service = createExpertCriterionService({ repoRoot: '/tmp', executor, journal, accessReader: F.access });
  const router = createExpertCriterionRouter({ service }), app = express(); app.use('/api/research/expert-criterion', router);
  const server = http.createServer(app); await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(async () => { router.close(); server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); });
  const url = `http://127.0.0.1:${server.address().port}/api/research/expert-criterion`;
  const call = async (route, body, method = 'POST', headers = {}) => {
    const response = await fetch(url + route, { method, headers: { 'content-type': 'application/json', ...headers }, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
    return { status: response.status, body: await response.json(), headers: response.headers };
  };
  return { executor, journal, service, router, call, url };
}
test('loopback HTTP prepares/starts/executes/history/EOF through one fixed contract', async t => {
  const x = await fixture(t);
  let r = await x.call('/capabilities', undefined, 'GET'); assert.equal(r.status, 200); assert.equal(r.headers.get('cache-control'), 'no-store');
  assert.equal(r.body.policy.context_seconds, 10); assert.equal(x.executor.calls.length, 0);
  r = await x.call('/prepare', { scope: F.scope() }); assert.equal(r.status, 200);
  r = await x.call('/sessions', { scope: F.scope() }); const id = r.body.session.session_id;
  r = await x.call(`/sessions/${id}/windows`, { request_id: 'r1', generation: 3, window: F.windowAt() });
  assert.equal(r.status, 200); assert.equal(r.body.result.decision, 'N'); assert.equal(r.body.generation, 3);
  r = await x.call(`/sessions/${id}/history`, undefined, 'GET'); assert.equal(r.body.results.length, 1);
  r = await x.call(`/sessions/${id}/eof`, {}); assert.equal(r.body.session.status, 'COMPLETED');
  assert.equal(x.executor.loads.length, 1); assert.equal(x.executor.calls.length, 1);
});
test('unsupported ADC is explicit and cannot load, even via direct HTTP', async t => {
  const x = await fixture(t), r = await x.call('/prepare', { scope: F.scope({ source_type: 'capture_replay' }) });
  assert.equal(r.status, 422); assert.match(r.body.error, /únicamente Replay MIT-BIH/); assert.equal(x.executor.loads.length, 0);
});
test('client-supplied ensemble/policy/path/weights cannot reach load', async t => {
  const x = await fixture(t);
  for (const extra of [{ weights: [1] }, { policy_path: '/tmp/alternate' }, { model_id: 'V3' }]) {
    const r = await x.call('/sessions', { scope: F.scope(), ...extra }); assert.equal(r.status, 400);
  }
  assert.equal(x.executor.loads.length, 0);
});
test('cross-site origin and proxy headers cannot invoke models', async t => {
  const x = await fixture(t);
  for (const headers of [{ origin: 'https://evil.example' }, { 'x-forwarded-for': '127.0.0.1' }, { 'sec-fetch-site': 'cross-site' }]) {
    const r = await x.call('/sessions', { scope: F.scope() }, 'POST', headers); assert.equal(r.status, 403);
  }
  assert.equal(x.executor.loads.length, 0);
});
test('normal DELETE stops exact session; stale/unknown requests cannot publish', async t => {
  const x = await fixture(t), start = await x.call('/sessions', { scope: F.scope() }), id = start.body.session.session_id;
  const stopped = await x.call(`/sessions/${id}`, { reason: 'stop' }, 'DELETE'); assert.equal(stopped.body.session.status, 'STOPPED');
  const denied = await x.call(`/sessions/${id}/windows`, { request_id: 'r1', generation: 1, window: F.windowAt() }); assert.equal(denied.status, 409);
  const unknown = await x.call('/sessions/not-an-id/history', undefined, 'GET'); assert.equal(unknown.status, 404); assert.equal(x.executor.calls.length, 0);
});
test('broken HTTP connection cancels session and late result is not published', async t => {
  let release, begin; const started = new Promise(r => { begin = r; }), wait = new Promise(r => { release = r; });
  const x = await fixture(t, { run: async (w, opts, p) => { begin(); await wait; return F.output(w, opts.session_id, p); } });
  const start = await x.call('/sessions', { scope: F.scope() }), id = start.body.session.session_id, controller = new AbortController();
  const response = fetch(`${x.url}/sessions/${id}/windows`, { method: 'POST', headers: { 'content-type': 'application/json' }, signal: controller.signal,
    body: JSON.stringify({ request_id: 'r1', generation: 1, window: F.windowAt() }) });
  const rejected = assert.rejects(response, e => e.name === 'AbortError'); await started; controller.abort(); await rejected;
  for (let i = 0; i < 100 && !x.journal.stopped.length; i++) await new Promise(resolve => setTimeout(resolve, 5));
  assert.equal(x.journal.stopped.length, 1); release();
  await new Promise(resolve => setTimeout(resolve, 10)); assert.equal(x.service.history(id).results.length, 0);
});
test('public causes explain failure without disclosing private paths', () => {
  assert.match(publicError('e5c_budget_exhausted'), /presupuesto/);
  assert.match(publicError('ENOENT'), /archivos locales/);
  assert.match(publicError('expert_queue_full'), /operación en curso/);
  assert.match(publicError('expert_worker_timeout'), /tiempo de espera/);
});
