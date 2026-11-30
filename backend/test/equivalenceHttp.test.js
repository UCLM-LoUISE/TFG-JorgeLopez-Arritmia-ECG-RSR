// Full artificial chain: original NumPy bundle, #125 adapter, #141 consumer,
// browser client, HTTP router/coordinator, manufactured FCN Python worker.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const { randomUUID } = require('node:crypto');
const express = require('express');
const { createResearchRouter } = require('../src/research/researchRouter');
const root = path.resolve(__dirname, '../..');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function server(directory, now) {
  const app = express(); app.use(express.json({ limit: '4mb' }));
  const router = createResearchRouter({ repoRoot: root, isolated: true, equivalenceOptions: { artificialDirectory: directory, now } });
  app.use('/api', router);
  const http = await new Promise(resolve => { const server = app.listen(0, '127.0.0.1', () => resolve(server)); });
  const api = `http://127.0.0.1:${http.address().port}`;
  return { api, close: async () => { router.close(); http.closeAllConnections(); await new Promise(resolve => http.close(resolve)); },
    async request(url, options = {}) {
      const response = await fetch(api + url, { ...options, headers: { 'Content-Type': 'application/json' } });
      const body = await response.json();
      if (!response.ok) throw Object.assign(new Error(body.code), { code: body.code, status: response.status });
      return body;
    } };
}
test('four independent exact pairs through original inputs, productive Replay, client, HTTP and manufactured FCN', { timeout: 90000 }, async t => {
  const directory = `private/issue142/artificial-${randomUUID()}`;
  // Consecutive reads cross a millisecond boundary during grant creation.
  let clock = Date.now();
  const now = () => clock++;
  let service = await server(directory, now);
  t.after(async () => { await service.close(); fs.rmSync(path.join(root, directory), { recursive: true, force: true }); });
  const post = (url, body) => service.request(url, { method: 'POST', body: JSON.stringify(body) });
  assert.equal((await service.request('/api/inference/equivalence/status')).activated, false);
  await assert.rejects(post('/api/inference/equivalence/start', { mode: 'real' }), /not_authorized/);
  const prepared = await post('/api/inference/equivalence/start', { mode: 'artificial' });
  assert.equal(Date.parse(prepared.descriptor.expires_at) - Date.parse(prepared.descriptor.created_at), 86400000);
  assert.equal(prepared.sources.length, 2); assert.equal(prepared.descriptor.windows.length, 4);
  assert.equal(prepared.model.loaded, false); assert.equal(prepared.campaign.forwards_reserved, 0);
  await assert.rejects(post('/api/inference/equivalence/offline', {}), /explicit_load/);
  const loaded = await post('/api/inference/model/load', { model_id: 'manufactured-fcn' });
  assert.equal(loaded.model.loaded, true); assert.equal(loaded.campaign.forwards_reserved, 0);
  const offline = await post('/api/inference/equivalence/offline', {});
  assert.equal(offline.campaign.forwards_reserved, 4); assert.equal(offline.campaign.completed_pairs, 0);
  assert.equal(offline.campaign.status, 'PENDING');
  const { createReferenceReplay } = await import('../../frontend/src/lib/referenceReplay.js');
  const { createInferenceClient } = await import('../../frontend/src/lib/inferenceClient.js');
  const protocolErrors = [], responses = [], originalWindows = [];
  const client = createInferenceClient({ request: async (...args) => {
    const body = await service.request(...args); responses.push(body); return body;
  }, onProtocolError: code => { protocolErrors.push(code); }, timeoutMs: 20000 });
  client.configure(loaded.model); client.setCampaign(offline);
  for (const source of prepared.sources) {
    assert.equal(source.manifest.artificial, true); assert.equal(source.manifest.clinical_data, false);
    client.reset('source_changed'); client.setExample(source);
    const replay = createReferenceReplay({ onWindow: w => { originalWindows.push(w); client.submitWindow(w); } });
    replay.load(source); replay.advanceTo(20000);
    const deadline = Date.now() + 20000;
    while ((client.getState().pending || client.getState().inFlight) && Date.now() < deadline) await delay(20);
    assert.equal(client.getState().results.length, 2);
    assert.ok(client.getState().results.every(row => row.result.status === 'available'), JSON.stringify(client.getState().results.map(x => x.result)));
  }
  assert.equal(protocolErrors.length, 0);
  const complete = await service.request('/api/inference/equivalence/status');
  assert.equal(complete.campaign.status, 'COMPLETED'); assert.equal(complete.campaign.completed_pairs, 4);
  assert.equal(complete.campaign.forwards_reserved, 8);
  assert.ok(complete.campaign.pairs.every(pair => pair.status === 'PASS' && pair.max_scores_difference === 0 && pair.max_logits_difference === 0));
  assert.equal(responses.length, 4); assert.ok(responses.every(r => r.result.execution_evidence.reused === false));
  // Annotation labels never alter X or repeat a conserved forward.
  const repeated = structuredClone(originalWindows[0]); repeated.annotations = { fabricated_label: 'AFIB' };
  const response = await post('/api/inference/windows', { request_id: 'repeat-after-eight', generation: 22, model_id: loaded.model.id, window: repeated });
  assert.equal(response.result.execution_evidence.reused, true);
  assert.equal((await service.request('/api/inference/equivalence/status')).campaign.forwards_reserved, 8);
  client.dispose();
  await service.close(); service = await server(directory, now);
  const restarted = await post('/api/inference/equivalence/start', { mode: 'artificial' });
  assert.equal(restarted.model.loaded, false); assert.equal(restarted.campaign.forwards_reserved, 8);
  const conserved = await post('/api/inference/windows', { request_id: 'restart-reuse', generation: 25, model_id: loaded.model.id, window: originalWindows[0] });
  assert.equal(conserved.result.execution_evidence.reused, true);
  assert.equal((await service.request('/api/inference/equivalence/status')).campaign.status, 'COMPLETED');
});
