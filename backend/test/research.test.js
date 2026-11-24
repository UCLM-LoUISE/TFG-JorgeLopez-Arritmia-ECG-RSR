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
test('explicit model load is blocked before executor without authority and refuses browser paths', async () => {
  let loads = 0;
  const local = createResearchService({ repoRoot, isolated: true, fcnExecutor: {
    capabilities: () => ({ authorized: false }), load: () => { loads++; }, close: () => {} } });
  await assert.rejects(local.loadModel({ model_id: 'fcn-wang-seed42' }), /model_not_authorized/);
  await assert.rejects(local.loadModel({ model_id: 'fcn-wang-seed42', path: '../private' }), /invalid_model_load_request/);
  assert.equal(loads, 0);
});
test('real branch validates causal support and quality before the injected fixture executor', async () => {
  let calls = 0, stopSignals = 0;
  const local = createResearchService({ repoRoot, isolated: true, fcnExecutor: {
    capabilities: () => ({ authorized: true, loaded: true }), execute: () => { calls++; }, close: () => {},
    stopForProtocolError: () => { stopSignals++; } } });
  for (const tamper of [w => { w.decision_time = -1; }, w => { w.samples.time_ticks[0] = 999; },
    w => { w.technical_quality = { status: 'fail' }; }, w => { w.samples.values[0] += 1; },
    w => { w.raw_support_refs[0] = 'forged'; }, w => { w.provenance = { forged: true }; }]) {
    const req = request(windows[0], 'fcn-wang-seed42'); tamper(req.window);
    await assert.rejects(local.infer(req));
  }
  assert.equal(calls, 0);
  assert.equal(stopSignals, 6);
});
// These service fixtures explicitly activate a manufactured campaign. They do
// not approve FCN or read development ECG; the executor remains injected.
async function activatedFixtureOptions(t, fake) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'issue142-service-active-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const directory = 'private/artificial'; fs.mkdirSync(path.join(root, directory), { recursive: true, mode: 0o700 });
  const otherBundle = await service.example('reference-202');
  const otherConsumer = consumerFactory();
  const all = [...windows.filter(w => w.availability === 'ready'), ...otherBundle.fragments.flatMap(c => otherConsumer.ingest(c).windows).filter(w => w.availability === 'ready')];
  const { inputHash, PROFILE } = require('../src/research/fcnExecutor');
  const prepared = all.map(w => {
    const tensor = Buffer.alloc(14400); w.X.forEach((x, i) => tensor.writeFloatLE(x, i * 4));
    return { window_id:w.window_id,record_id:w.identity.record_id,split:'train',source_ref:w.source_ref,clock_id:w.clock_id,signal_epoch_id:w.signal_epoch_id,
      start_tick:w.start_tick,end_tick:w.end_tick,x_sha256:inputHash(w.X),tensor_sha256:sha256(tensor),X:w.X.slice(),shape:PROFILE.shape,
      dtype:'float64',tensor_dtype:'float32',time_ticks:w.samples.time_ticks.slice(),source_indices:w.samples.source_indices.slice() };
  });
  fake.campaignDescriptor = () => ({ schema:'issue142_campaign_descriptor/1.0.0',kind:'fixture',model_id:'manufactured-fcn',model_version:'service-test',
    authorization_sha256:'a'.repeat(64),manifest_sha256:'b'.repeat(64),artifact_hashes:{checkpoint:'c'.repeat(64),transform:'d'.repeat(64)},
    windows:prepared.map(({X,shape,dtype,tensor_dtype,time_ticks,source_indices,...binding}) => binding) });
  fake.campaignStatus = () => ({status:'PENDING',forwards_reserved:0,completed_pairs:0});
  fake.stopForProtocolError ||= () => false;
  const sources=Buffer.from(JSON.stringify([bundle,otherBundle]));fs.writeFileSync(path.join(root,directory,'sources.json'),sources,{mode:0o600});
  fs.writeFileSync(path.join(root,directory,'manifest.json'),JSON.stringify({source_payloads_path:`${directory}/sources.json`,source_payloads_sha256:sha256(sources)}),{mode:0o600});
  fs.writeFileSync(path.join(root,directory,'config.json'),JSON.stringify({manifest_path:`${directory}/manifest.json`}),{mode:0o600});
  return {repoRoot:root,isolated:true,fcnExecutor:fake,equivalenceOptions:{artificialDirectory:directory,executorFactory:()=>fake,
    inputs:async()=>({windows:structuredClone(prepared)})}};
}
test('a busy second client does not stop the authorized first client through the service', async t => {
  let stopSignals = 0;
  const local = createResearchService(await activatedFixtureOptions(t, {
    capabilities: () => ({ authorized:true, loaded:true }),
    execute: () => { throw Object.assign(new Error('busy'), { code:'fcn_campaign_locked', statusCode:429 }); },
    stopForProtocolError: () => { stopSignals++; }, close: () => {} }));
  await local.startComparison({mode:'artificial'});
  await assert.rejects(local.infer(request(windows[0], 'manufactured-fcn')), /busy/);
  assert.equal(stopSignals,0);
});
test('service can display an authorized conserved result without loading the injected model', async t => {
  const local = createResearchService(await activatedFixtureOptions(t, {
    capabilities: () => ({ authorized:true, loaded:false, available:false }),
    execute: () => ({ reused:true, predicted_class:'N', scores:[.5,.5] }),
    load: () => { throw new Error('MUST_NOT_LOAD'); }, close: () => {} }));
  await local.startComparison({mode:'artificial'});
  const output = await local.infer(request(windows[0], 'manufactured-fcn'));
  assert.equal(output.result.detail_code,'conserved_comparison_result');
  assert.equal(output.result.display_notice,'Resultado conservado de la comprobación');
  assert.equal(output.result.technical_label,null);
});
test('HTTP cancellation reaches the explicitly injected FCN executor without loading a model', async t => {
  let called, cancelled;
  const started = new Promise(resolve => { called = resolve; });
  const aborted = new Promise(resolve => { cancelled = resolve; });
  const fakeExecutor = { capabilities: () => ({ implemented: true, authorized: true, loaded: true }),
    execute: ({ signal, window }) => new Promise((resolve, reject) => {
      assert.equal(window.window_id, windows[0].window_id);
      assert.ok(signal instanceof AbortSignal); called();
      signal.addEventListener('abort', () => { cancelled(); reject(Object.assign(new Error('cancelled'), { statusCode: 499 })); }, { once: true });
    }), load: () => { throw new Error('MUST_NOT_LOAD'); }, close: () => {} };
  const app = express(); app.use(express.json({ limit: '4mb' }));
  app.use('/api', createResearchRouter(await activatedFixtureOptions(t, fakeExecutor)));
  const server = http.createServer(app);
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  try {
    const activation=await fetch(`http://127.0.0.1:${server.address().port}/api/inference/equivalence/start`, {method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({mode:'artificial'})});
    assert.equal(activation.status,200);
    const controller = new AbortController();
    const pending = fetch(`http://127.0.0.1:${server.address().port}/api/inference/windows`, {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify(request(windows[0], 'manufactured-fcn')), signal: controller.signal
    }).catch(error => error.name);
    await started; controller.abort();
    assert.equal(await pending, 'AbortError');
    await Promise.race([aborted, new Promise((_, reject) => setTimeout(() => reject(new Error('HTTP cancellation lost')), 1000))]);
  } finally { server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); }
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
  for (const id of ['adc-clean', 'adc-gap', 'adc-no-clock', 'adc-pulse']) {
    const sample = adcExample(id);
    assert.deepEqual(sample, adcExample(id), id);
    assert.equal(sha256(sample.csv), sample.manifest.csv_sha256);
    const [header, ...lines] = sample.csv.trimEnd().split('\n');
    const fields = header.split(',');
    const rows = lines.map(line => line.split(','));
    const column = name => rows.map(row => row[fields.indexOf(name)]);
    assert.equal(rows.length, id === 'adc-gap' ? 4990 : 5000);
    assert.equal(sample.manifest.sample_count, rows.length);
    const indices = column('sample_index').map(Number);
    const times = column('time_ms');
    for (let row = 0; row < rows.length; row += 1) {
      const expectedIndex = id === 'adc-gap' && row >= 2000 ? row + 10 : row;
      assert.equal(indices[row], expectedIndex);
      assert.equal(times[row], id === 'adc-no-clock' ? '' : String(expectedIndex * 5));
    }
    const values = column('value').map(Number);
    if (id === 'adc-pulse') {
      // A 160-sample period at 200 Hz. Both peaks and the intervening trough must exist.
      assert.deepEqual([values[60], values[140], values[220]], [700, 500, 700]);
    } else {
      assert.deepEqual([values[0], values[79], values[80]], [472, 551, 472]);
    }
  }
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
    fs.mkdirSync(path.join(dir, 'private'), { mode: 0o700 });
    fs.mkdirSync(path.join(dir, 'private/issue142'), { mode: 0o700 });
    process.env.ECG_REPLAY_AUTHORIZATION = path.join(dir, 'private/issue142/grant.json');
    const now = () => Date.parse('2026-10-26T12:00:00Z');
    const local = createResearchService({ repoRoot: dir, now, bridge: () => { throw new Error('MUST_NOT_READ'); } });
    const grant = { approved: true, operation: 'replay_development', author: 'FIXTURE', authorization_id: 'FIXTURE',
      issued_at: '2026-10-26T12:00:00Z', expires_at: '2026-10-27T12:00:00Z', revoked: false,
      build_sha256: '22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607',
      records: [['100', 'train'], ['203', 'validation']].map(([record_id, split]) => ({ record_id, split,
        start_tick: 0, end_tick: 7201, visible_end_tick: 7200, auxiliary_purpose: 'causal_boundary' })) };
    fs.writeFileSync(process.env.ECG_REPLAY_AUTHORIZATION, JSON.stringify(grant), { mode: 0o600 });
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
    fs.mkdirSync(path.join(dir, 'private'), { mode: 0o700 });
    fs.mkdirSync(path.join(dir, 'private/issue142'), { mode: 0o700 });
    const location = path.join(dir, 'private/issue142/grant.json'); process.env.ECG_REPLAY_AUTHORIZATION = location;
    const now = () => Date.parse('2026-10-26T12:00:00Z');
    const grant = { approved: true, operation: 'replay_development', author: 'FIXTURE', authorization_id: 'FIXTURE',
      issued_at: '2026-10-26T12:00:00Z', expires_at: '2026-10-27T12:00:00Z', revoked: false,
      build_sha256: '22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607',
      records: [['100', 'train'], ['203', 'validation']].map(([record_id, split]) => ({ record_id, split,
        start_tick: 0, end_tick: 7201, visible_end_tick: 7200, auxiliary_purpose: 'causal_boundary' })) };
    fs.writeFileSync(location, JSON.stringify(grant), { mode: 0o600 });
    let calls = 0;
    const local = createResearchService({ repoRoot: dir, now, bridge: async input => {
      calls += 1; assert.equal(input.count, 7201); return { artificial: true };
    } });
    await assert.rejects(local.development('100', { split: 'train', start_tick: 0, count: 7201 }), /scope_rejected/);
    await assert.rejects(local.development('100', { split: 'train', start_tick: Number.MAX_SAFE_INTEGER, count: 1 }), /scope_rejected/);
    await assert.rejects(local.development('100', { split: 'train', start_tick: 0, count: 7200, path: '../private' }), /scope_rejected/);
    assert.equal(calls, 0);
    assert.deepEqual(await local.development('100', { split: 'train', start_tick: 0, count: 7200 }), { artificial: true });
    const revoked = createResearchService({ repoRoot: dir, now, bridge: async () => {
      fs.writeFileSync(location, JSON.stringify({ ...grant, approved: false })); return { artificial: true };
    } });
    await assert.rejects(revoked.development('100', { split: 'train', start_tick: 0, count: 7200 }), /authorization_changed/);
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
    assert.deepEqual((await (await fetch(url + '/api/replay/examples')).json()).examples.map(x => x.id),
      ['reference-201', 'reference-202', 'adc-pulse', 'adc-clean', 'adc-gap', 'adc-no-clock']);
    const loaded = await (await fetch(url + '/api/replay/examples/reference-201')).json();
    const c = consumerFactory(); const w = c.ingest(loaded.fragments[0]).windows[0];
    const response = await fetch(url + '/api/inference/windows', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(request(w)) });
    assert.equal(response.status, 200); assert.equal((await response.json()).result.technical_label, 'FIXTURE_A');
    assert.equal((await fetch(url + '/api/replay/development/201', { method:'POST', headers:{'content-type':'application/json'}, body:JSON.stringify({split:'train',start_tick:0,count:1}) })).status, 403);
  } finally { server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); }
});
