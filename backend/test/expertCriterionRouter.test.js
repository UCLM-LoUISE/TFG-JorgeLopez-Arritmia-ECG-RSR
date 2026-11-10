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
  return { executor, journal, service, router, server, call, url };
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
  assert.equal(r.status, 422); assert.equal(r.body.code, 'expert_mitbih_only');
  assert.match(r.body.error, /únicamente para MIT-BIH/); assert.equal(x.executor.loads.length, 0);
});
test('source readiness is metadata-only, source-bound, and cannot load or execute a model', async t => {
  const x = await fixture(t);
  const allowed = await x.call('/source-readiness', { source: F.scope() });
  assert.equal(allowed.status, 200); assert.equal(allowed.body.source_compatible, true); assert.equal(allowed.body.model_readiness, 'not_checked');
  for (const source_type of ['capture_replay', 'live']) {
    const denied = await x.call('/source-readiness', { source: { source_type } });
    assert.equal(denied.status, 200); assert.equal(denied.body.source_compatible, false);
    assert.deepEqual(denied.body.blockers.map(item => item.code), ['expert_mitbih_only']);
    assert.equal(denied.body.admission_state, 'research_inactive');
    assert.equal(denied.body.inference_executed, false);
  }
  const invalid = await x.call('/source-readiness', { source: { source_type: 'live', X: [512] } });
  assert.equal(invalid.status, 400);
  const missing = await x.call('/source-readiness', { source: null }); assert.equal(missing.body.status, 'no_source');
  assert.equal(x.executor.loads.length, 0); assert.equal(x.executor.calls.length, 0); assert.equal(x.journal.events.length, 0);
});
test('original device window inspection rejects incomplete support and never creates sessions or receipts', async t => {
  const x = await fixture(t), source = { source_type: 'live' };
  const r = await x.call('/source-window-inspection', { source, window: { samples: { values: [] } } });
  assert.equal(r.status, 200); assert.equal(r.body.technical_support, 'rejected');
  assert.ok(r.body.errors.includes('device_sample_support_incomplete')); assert.equal(r.body.model_input, null);
  assert.equal(r.body.inference_executed, false); assert.equal(Object.hasOwn(r.body, 'samples'), false);
  const rejected = await x.call('/source-window-inspection', { source: F.scope(), window: F.windowAt() }); assert.equal(rejected.status, 400);
  const crossSite = await x.call('/source-readiness', { source }, 'POST', { origin: 'https://evil.example' }); assert.equal(crossSite.status, 403);
  assert.equal(x.executor.loads.length, 0); assert.equal(x.executor.calls.length, 0); assert.equal(x.journal.events.length, 0);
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
test('browser close during pending START stops the newly created exact session after load resolves', async t => {
  const x = await fixture(t);
  let release, begin;
  const loading = new Promise(resolve => { release = resolve; });
  const entered = new Promise(resolve => { begin = resolve; });
  const originalLoad = x.executor.load;
  x.executor.load = async scope => { begin(); await loading; return originalLoad(scope); };
  const disconnected = new Promise(resolve => x.server.once('request', (_req, res) => res.once('close', resolve)));
  const controller = new AbortController();
  const response = fetch(`${x.url}/sessions`, { method: 'POST',
    headers: { 'content-type': 'application/json' }, signal: controller.signal,
    body: JSON.stringify({ scope: F.scope() }) });
  const rejected = assert.rejects(response, error => error.name === 'AbortError');
  await entered; controller.abort(); await rejected; await disconnected;
  release();
  for (let i = 0; i < 100 && !x.journal.stopped.length; i++) await new Promise(resolve => setTimeout(resolve, 5));
  const created = x.journal.events.find(event => event[0] === 'create');
  assert.ok(created, 'The pending START completed and generated its own session identity');
  assert.deepEqual(x.journal.stopped, [created[1]]);
  assert.equal(x.service.history(created[1]).session.status, 'STOPPED');
  assert.equal(x.service.history(created[1]).session.reason, 'client_disconnected');
  assert.equal(x.executor.calls.length, 0);
});
test('public causes explain failure without disclosing private paths', () => {
  assert.match(publicError('e5c_budget_exhausted'), /presupuesto/);
  assert.match(publicError('ENOENT'), /archivos locales/);
  assert.match(publicError('expert_queue_full'), /operación en curso/);
  assert.match(publicError('expert_worker_timeout'), /tiempo de espera/);
});
