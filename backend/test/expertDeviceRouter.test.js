// Loopback HTTP with artificial physical authority and simulated model outputs.
// Does not read captures, load checkpoints or acquire an ECG.
const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const express = require('express');
const { createExpertCriterionService } = require('../src/research/expertCriterionService');
const { createExpertCriterionRouter } = require('../src/research/expertCriterionRouter');
const D = require('./fixtures/expertDeviceFixture');
const F = require('./fixtures/expertCriterionFixture');
async function fixture(t, mode, researchDeviceEnabled = true) {
  const x = D.registryFixture({ source: D.scope(mode) }), executor = D.executor(x.authority), journal = F.journal();
  const service = createExpertCriterionService({ repoRoot: '/tmp', researchDeviceEnabled,
    deviceRegistry: x.authority, executor, journal, accessReader: F.access });
  const router = createExpertCriterionRouter({ service }), app = express(); app.use('/criterion', router);
  const server = http.createServer(app); await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(async () => { router.close(); server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); });
  const call = async (route, body, method = 'POST', headers = {}) => {
    const res = await fetch(`http://127.0.0.1:${server.address().port}/criterion${route}`, { method,
      headers: { 'content-type': 'application/json', ...headers }, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
    return { status: res.status, body: await res.json() };
  };
  return { ...x, executor, service, journal, call };
}
for (const mode of ['capture_replay', 'live']) test(`${mode}: operational HTTP rejects device readiness/prepare/START and cannot enable research in a body`, async t => {
  const x = await fixture(t, mode, false);
  const capability = await x.call('/capabilities', undefined, 'GET');
  assert.equal(capability.body.operational_scope, 'mitbih_only'); assert.equal(capability.body.device_admission, 'research_inactive');
  const admission = await x.call('/source-readiness', { source: x.source });
  assert.equal(admission.status, 200); assert.equal(admission.body.source_compatible, false);
  assert.equal(admission.body.admission_state, 'research_inactive'); assert.equal(admission.body.device_admission, undefined);
  for (const route of ['/prepare', '/sessions']) {
    for (const scope of [x.source, { ...x.source, researchDeviceEnabled: true }]) {
      const rejected = await x.call(route, { scope });
      assert.equal(rejected.status, 422); assert.equal(rejected.body.code, 'expert_mitbih_only');
      assert.match(rejected.body.error, /únicamente para MIT-BIH/);
    }
    assert.equal((await x.call(route, { scope: x.source, researchDeviceEnabled: true })).status, 400);
  }
  assert.equal((await x.call('/source-readiness', { source: x.source, researchDeviceEnabled: true })).status, 400);
  assert.deepEqual(x.executor.loads, []); assert.deepEqual(x.executor.calls, []); assert.deepEqual(x.journal.events, []);
  assert.equal(x.service.capabilities().session, null);
});
for (const mode of ['capture_replay', 'live']) test(`${mode}: HTTP resolves physical identity, loads and drains original support with simulated executor`, async t => {
  const x = await fixture(t, mode), admission = await x.call('/source-readiness', { source: x.source });
  assert.equal(admission.status, 200); assert.equal(admission.body.device_admission.state, 'research_admitted');
  assert.equal(x.executor.loads.length, 0); assert.equal(x.executor.calls.length, 0);
  assert.equal((await x.call('/prepare', { scope: x.source })).status, 200);
  const started = await x.call('/sessions', { scope: x.source }), id = started.body.session.session_id;
  assert.equal(started.status, 200); assert.equal(started.body.policy.domain, 'device_research');
  const r = await x.call(`/sessions/${id}/windows`, { request_id: 'artificial-http', generation: 5, window: D.windowAt(0, x.source) });
  assert.equal(r.status, 200); assert.equal(r.body.generation, 5); assert.equal(r.body.result.interval.ticks_per_second, 1000);
  assert.equal(r.body.result.physical_adaptation.unit, 'mV'); assert.equal(JSON.stringify(r.body).includes('MUST-BE-STRIPPED'), false);
  assert.equal(Object.hasOwn(r.body.result, 'samples'), false); assert.equal(Object.hasOwn(r.body.result, 'X'), false);
  const ended = await x.call(`/sessions/${id}/eof`, {}); assert.equal(ended.body.session.status, 'COMPLETED');
  const history = await x.call(`/sessions/${id}/history`, undefined, 'GET'); assert.equal(history.body.results.length, 1);
  assert.equal(x.executor.calls.length, 1);
});
test('HTTP cannot authorize another profile, physical source, cadence or cross-site caller', async t => {
  const x = await fixture(t, 'capture_replay');
  for (const scope of [{ ...x.source, physical_profile_sha256: 'f'.repeat(64) }, { ...x.source, source_ref: 'foreign' },
    { ...x.source, stride_seconds: 5 }, { ...x.source, approved: true }]) {
    assert.ok((await x.call('/prepare', { scope })).status >= 400);
  }
  assert.equal((await x.call('/prepare', { scope: x.source, weights: [1] })).status, 400);
  assert.equal((await x.call('/prepare', { scope: x.source }, 'POST', { origin: 'https://foreign.example' })).status, 403);
  assert.equal(x.executor.loads.length, 0); assert.equal(x.executor.calls.length, 0);
});
test('HTTP STOP of the exact device session prevents subsequent requests and never stops an unknown id', async t => {
  const x = await fixture(t, 'live'), start = await x.call('/sessions', { scope: x.source }), id = start.body.session.session_id;
  assert.equal((await x.call('/sessions/' + 'f'.repeat(32), { reason: 'stop' }, 'DELETE')).status, 404);
  assert.equal(x.journal.stopped.length, 0);
  assert.equal((await x.call(`/sessions/${id}`, { reason: 'stop' }, 'DELETE')).body.session.status, 'STOPPED');
  const rejected = await x.call(`/sessions/${id}/windows`, { request_id: 'after-stop', generation: 0, window: D.windowAt(0, x.source) });
  assert.equal(rejected.status, 409); assert.equal(x.executor.calls.length, 0); assert.deepEqual(x.journal.stopped, [id]);
});
