const { test, before } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const http = require('node:http');
const express = require('express');
const { createResearchService, adcExample, DEVELOPMENT_RECORDS } = require('../src/research/researchService');
const { createResearchRouter } = require('../src/research/researchRouter');
const { CONTRACT, TEMPORAL_POLICY, FIXTURE_MODEL, canonical, sha256, validateArtifact, predictFixture } = require('../src/research/artifactRegistry');
const repoRoot = path.resolve(__dirname, '../..');
let service, bundle, windows, consumerFactory;
before(async () => {
  consumerFactory = (await import('../../frontend/src/lib/analyticalConsumer.js')).createAnalyticalConsumer;
  service = createResearchService({ repoRoot, isolated: true });
  bundle = await service.example('reference-201');
  const consumer = consumerFactory();
  windows = bundle.fragments.flatMap(chunk => consumer.ingest(chunk, { annotations: bundle.annotations }).windows);
});
const request = (window = windows[0], model_id = 'fixture-v1') => ({ request_id: 'artificial-request', generation: 1, model_id, window: structuredClone(window) });

test('same service reports transport operational, fixture ready, real model blocked separately', () => {
  const caps = service.capabilities();
  assert.equal(caps.status, 'operational');
  assert.equal(caps.models[0].authorized, true);
  assert.equal(caps.models[1].authorized, false);
  assert.deepEqual(caps.development.blockers, ['ISOLATED_FIXTURE_ONLY']);
});
test('authentic #125 -> #141 preserves two complete windows and partial EOF', () => {
  assert.equal(bundle.descriptor.provenance.adapter_ref, 'mitbih_replay_adapter/1.0.0');
  assert.deepEqual(windows.map(w => [w.start_tick, w.end_tick, w.availability]), [[0,3600,'ready'],[3600,7200,'ready'],[7200,10800,'not_ready']]);
  assert.equal(windows[2].reason_code, 'insufficient_data');
});
test('fixture predictor uses only X and returns neutral labels, never clinical classes/scores', async () => {
  const a = await service.infer(request());
  const b = await service.infer(request(windows[1]));
  assert.equal(a.result.technical_label, 'FIXTURE_A');
  assert.equal(b.result.technical_label, 'FIXTURE_B');
  assert.equal(a.result.predicted_class, 'FIXTURE_A'); assert.equal(a.result.scores, null);
  assert.equal(a.result.status, 'available'); assert.equal(a.binding.window_id, windows[0].window_id);
});
test('changed annotations/expected with identical X do not change output', async () => {
  const req = request(); req.window.expected = 'AFIB'; req.window.annotations = { anything: 'not a feature' };
  assert.deepEqual((await service.infer(req)).result, (await service.infer(request())).result);
});
test('replaceable engine receives only an owned vector, never target or source metadata', async () => {
  let received;
  const local = createResearchService({ repoRoot, isolated: true, bridge: async () => structuredClone(bundle),
    fixtureEngine: (...args) => { received = args; return predictFixture(args[0]); } });
  const req = request(); await local.infer(req);
  assert.equal(received.length, 1); assert.ok(Array.isArray(received[0]));
  assert.deepEqual(received[0], req.window.X); assert.notEqual(received[0], req.window.X);
  assert.equal(Object.keys(received[0]).length, 3600);
});
test('blocked FCN never falls back to technical fixture', async () => {
  const output = await service.infer(request(windows[0], 'fcn-wang-seed42'));
  assert.equal(output.result.status, 'unavailable');
  assert.equal(output.result.detail_code, 'model_not_authorized');
  assert.equal(output.result.technical_label, null);
});
test('incomplete support preserved as unavailable, not normal', async () => {
  const result = (await service.infer(request(windows[2]))).result;
  assert.equal(result.reason_code, 'insufficient_data'); assert.equal(result.scores, null);
});
test('forged isFixture and source identity cannot enable a real input', async () => {
  const req = request(); req.isFixture = true; req.window.X[10] = 99;
  await assert.rejects(service.infer(req), /fixture_samples_mismatch/);
});
test('unknown clinical source cannot be promoted by isFixture boolean', async () => {
  const req = request(); req.isFixture = true; req.window.identity.record_id = '100';
  await assert.rejects(service.infer(req), /fixture_source_not_registered/);
});
for (const field of ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref']) {
  test(`mismatched ${field} is rejected`, async () => {
    const req = request(); req.window[field] = 'forged';
    await assert.rejects(service.infer(req));
  });
}
test('tampered policy hash is rejected', async () => {
  const req = request(); req.window.window_policy.duration_ticks = 1800;
  await assert.rejects(service.infer(req), /window_policy_hash_mismatch/);
});
test('X values, raw values, original indices and ticks must all match registry', async () => {
  for (const [field, value] of [['values', 99], ['source_indices', 999], ['time_ticks', 999]]) {
    const req = request(); req.window.samples[field][0] = value;
    await assert.rejects(service.infer(req), /fixture_samples_mismatch/);
  }
});
test('nonfinite X is rejected before predictor', async () => {
  const req = request(); req.window.X[0] = NaN;
  await assert.rejects(service.infer(req), /fixture_samples_mismatch/);
});
test('raw provenance hash is not trusted from the browser', async () => {
  const req = request(); req.window.raw_ref = 'sha256:' + '0'.repeat(64);
  await assert.rejects(service.infer(req), /fixture_provenance_mismatch/);
});
test('window id, support refs and group envelope must match the registered artificial source', async () => {
  for (const change of [w => { w.window_id = 'invented'; }, w => { w.raw_support_refs[0] = 'invented'; },
    w => { w.identity.group_id = 'invented'; }]) {
    const req = request(); change(req.window);
    await assert.rejects(service.infer(req), /fixture_support_mismatch/);
  }
});
test('201/202 share group but have independent clocks, epochs and windows', async () => {
  const other = await service.example('reference-202');
  assert.equal(bundle.descriptor.identity.group_id, other.descriptor.identity.group_id);
  assert.notEqual(bundle.descriptor.timebase.clock_id, other.descriptor.timebase.clock_id);
  assert.notEqual(bundle.descriptor.signal_epoch_id, other.descriptor.signal_epoch_id);
  const consumer = consumerFactory();
  const window = consumer.ingest(other.fragments[0]).windows[0];
  assert.notEqual(window.window_id, windows[0].window_id);
  assert.equal((await service.infer(request(window))).result.status, 'available');
});
test('hot cache avoids repeat Python/record reads; expiry invalidates', async () => {
  let clock = 0, calls = 0;
  const cached = createResearchService({ repoRoot, isolated: true, now: () => clock,
    bridge: async () => { calls += 1; return structuredClone(bundle); } });
  await cached.example('reference-201'); await cached.example('reference-201');
  assert.equal(calls, 1); assert.equal(cached.diagnostics().cache_hits, 1);
  clock = 60001; await cached.example('reference-201'); assert.equal(calls, 2);
  await assert.rejects(cached.example('../../private'), /unknown_example/);
});
test('cache value returned to caller cannot poison next request', async () => {
  const first = await service.example('reference-201'); first.fragments[0].signal.samples.values[0] = 999;
  assert.notEqual((await service.example('reference-201')).fragments[0].signal.samples.values[0], 999);
});
test('ADC examples deterministic with missing clocks/gaps preserved', () => {
  for (const id of ['adc-clean', 'adc-gap', 'adc-no-clock']) {
    assert.deepEqual(adcExample(id), adcExample(id));
    assert.equal(sha256(adcExample(id).csv), adcExample(id).manifest.csv_sha256);
  }
  assert.equal(adcExample('adc-gap').manifest.sample_count, 4990);
  assert.match(adcExample('adc-no-clock').csv.split('\n')[1], /,0,,200,/);
});
test('ADC parser/consumer remains visual and service abstains', async () => {
  const { parseEcgCsv } = await import('../../frontend/src/lib/ecgCsv.js');
  const { createEcgIngestion } = await import('../../frontend/src/lib/ecgIngestion.js');
  const parsed = parseEcgCsv(adcExample('adc-clean').csv);
  const output = [];
  const ingestion = createEcgIngestion({ bufferRef: { current: [] }, sourceType: 'capture_replay', onWindow: w => output.push(w) });
  ingestion.loadReplay(parsed, { sourceId: 'artificial-adc', artifactHash: sha256(adcExample('adc-clean').csv) });
  ingestion.deliverReplayThrough(parsed.samples.length);
  ingestion.finishReplay();
  assert.ok(output.length > 0);
  const result = (await service.infer(request(output[0]))).result;
  assert.equal(result.status, 'unavailable'); assert.equal(result.reason_code, 'incompatible_input');
});
test('reserved-test and arbitrary-path requests rejected before bridge', async () => {
  const isolated = createResearchService({ repoRoot, isolated: true, bridge: () => { throw new Error('MUST_NOT_READ'); } });
  await assert.rejects(isolated.development('test', { split: 'test', count: 1, start_tick: 0 }), /not_authorized/);
  await assert.rejects(isolated.development('../../model', { split: 'train', count: 1, start_tick: 0 }), /not_authorized/);
});
test('grant revocation on warm context cannot be bypassed; catalog denies reserved membership', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'issue142-grant-fixture-'));
  const previous = process.env.ECG_REPLAY_AUTHORIZATION;
  try {
    process.env.ECG_REPLAY_AUTHORIZATION = path.join(dir, 'grant.json');
    const local = createResearchService({ repoRoot, bridge: () => { throw new Error('MUST_NOT_READ'); } });
    const grant = { approved: true, operation: 'replay_development', author: 'FIXTURE', authorization_id: 'FIXTURE',
      expires_at: '2099-01-01T00:00:00Z', build_sha256: '22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607',
      records: [{ record_id: '201', split: 'train', start_tick: 0, end_tick: 9000 }] };
    fs.writeFileSync(process.env.ECG_REPLAY_AUTHORIZATION, JSON.stringify(grant));
    assert.equal(local.developmentCatalog().authorized, true);
    grant.approved = false; fs.writeFileSync(process.env.ECG_REPLAY_AUTHORIZATION, JSON.stringify(grant));
    assert.equal(local.developmentCatalog().authorized, false);
    grant.approved = true; grant.records[0].split = 'test';
    fs.writeFileSync(process.env.ECG_REPLAY_AUTHORIZATION, JSON.stringify(grant));
    assert.equal(local.developmentCatalog().authorized, false);
  } finally { previous === undefined ? delete process.env.ECG_REPLAY_AUTHORIZATION : process.env.ECG_REPLAY_AUTHORIZATION = previous; fs.rmSync(dir, { recursive: true }); }
});
test('development membership matches immutable producer source without reading test data', () => {
  const source = fs.readFileSync(path.join(repoRoot, 'ml/src/rhythm/evaluation_guards.py'), 'utf8');
  for (const [split, records] of Object.entries(DEVELOPMENT_RECORDS)) {
    const match = source.match(new RegExp(`"${split}": frozenset\\("([0-9 ]+)"\\.split`));
    assert.deepEqual([...records], match[1].split(' '));
  }
});
test('development transport enforces approved intervals and rechecks permission after worker', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'issue142-scope-fixture-'));
  const previous = process.env.ECG_REPLAY_AUTHORIZATION;
  try {
    const location = path.join(dir, 'grant.json'); process.env.ECG_REPLAY_AUTHORIZATION = location;
    const grant = { approved: true, operation: 'replay_development', author: 'FIXTURE', authorization_id: 'FIXTURE',
      expires_at: '2099-01-01T00:00:00Z', build_sha256: '22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607',
      records: [{ record_id: '201', split: 'train', start_tick: 0, end_tick: 3600 }] };
    fs.writeFileSync(location, JSON.stringify(grant));
    let calls = 0;
    const local = createResearchService({ repoRoot, bridge: async () => { calls += 1; return { artificial: true }; } });
    await assert.rejects(local.development('201', { split: 'train', start_tick: 0, count: 3601 }), /scope_rejected/);
    await assert.rejects(local.development('201', { split: 'train', start_tick: Number.MAX_SAFE_INTEGER, count: 1 }), /scope_rejected/);
    await assert.rejects(local.development('201', { split: 'train', start_tick: 0, count: 10, path: '../private' }), /scope_rejected/);
    assert.equal(calls, 0);
    assert.deepEqual(await local.development('201', { split: 'train', start_tick: 0, count: 10 }), { artificial: true });
    const revoked = createResearchService({ repoRoot, bridge: async () => {
      fs.writeFileSync(location, JSON.stringify({ ...grant, approved: false })); return { artificial: true };
    } });
    await assert.rejects(revoked.development('201', { split: 'train', start_tick: 0, count: 10 }), /authorization_changed/);
  } finally { previous === undefined ? delete process.env.ECG_REPLAY_AUTHORIZATION : process.env.ECG_REPLAY_AUTHORIZATION = previous; fs.rmSync(dir, { recursive: true }); }
});
function artifactFixture() {
  const blobs = { checkpoint: Buffer.from('NON_EXECUTABLE_FIXTURE'), transform: Buffer.from('{}'), executed_config: Buffer.from('{}') };
  const manifest = { approved: true, kind: 'fixture', contract_version: CONTRACT, id: 'artificial-model', version: '1',
    channel: 'MLII', unit: 'mV', fs_hz: 360, shape: [1,3600,1], class_order: ['N','AFIB'],
    temporal_policy_ref: TEMPORAL_POLICY, hashes: Object.fromEntries(Object.entries(blobs).map(([k,v]) => [k,sha256(v)])) };
  const authority = { approved: true, operation: 'load_model', model_id: manifest.id, model_version: '1', manifest_sha256: sha256(canonical(manifest)) };
  return { blobs, manifest, authority };
}
test('artifact loader validates fixture bytes without executable deserialization', () => {
  const { manifest, blobs, authority } = artifactFixture();
  const verified = validateArtifact(manifest, blobs, authority);
  assert.equal(verified.reload, 'NOT_PERFORMED');
  assert.notEqual(verified.manifest_sha256, verified.checkpoint_sha256);
});
test('artifact permission, hashes, class ordering, shape and profile reject mismatches', () => {
  for (const mutate of [f => { f.authority.approved = false; }, f => { f.blobs.checkpoint = Buffer.from('tampered'); },
    f => { f.manifest.class_order.reverse(); }, f => { f.manifest.shape = [1,1800,1]; }, f => { f.manifest.unit = 'ADC_count'; },
    f => { f.manifest.kind = 'real'; }]) {
    const fixture = artifactFixture(); mutate(fixture);
    fixture.authority.manifest_sha256 = sha256(canonical(fixture.manifest));
    assert.throws(() => validateArtifact(fixture.manifest, fixture.blobs, fixture.authority));
  }
});
test('ordinary router HTTP covers capabilities, examples, authentic adapter and inference', async () => {
  const app = express(); app.use(express.json({ limit: '4mb' })); app.use('/api', createResearchRouter({ repoRoot, isolated: true }));
  const server = http.createServer(app); await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const url = `http://127.0.0.1:${server.address().port}`;
  try {
    assert.equal((await (await fetch(url + '/api/inference/capabilities')).json()).models[0].hash, FIXTURE_MODEL.hash);
    assert.equal((await (await fetch(url + '/api/replay/examples')).json()).examples.length, 5);
    const loaded = await (await fetch(url + '/api/replay/examples/reference-201')).json();
    const c = consumerFactory(); const w = c.ingest(loaded.fragments[0]).windows[0];
    const response = await fetch(url + '/api/inference/windows', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(request(w)) });
    assert.equal(response.status, 200); assert.equal((await response.json()).result.technical_label, 'FIXTURE_A');
    assert.equal((await fetch(url + '/api/replay/development/201', { method:'POST', headers:{'content-type':'application/json'}, body:JSON.stringify({split:'train',start_tick:0,count:1}) })).status, 403);
  } finally { server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); }
});
