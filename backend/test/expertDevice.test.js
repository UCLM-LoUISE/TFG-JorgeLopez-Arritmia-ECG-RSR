const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { EventEmitter } = require('node:events');
const { PassThrough, Writable } = require('node:stream');
const { createDeviceRegistry, devicePolicy } = require('../src/research/expertDeviceRegistry');
const { normalizeDeviceScope, projectDeviceWindow, deviceSupportHash } = require('../src/research/expertDeviceContract');
const { createExpertCriterionService } = require('../src/research/expertCriterionService');
const { createExpertCriterionExecutor } = require('../src/research/expertCriterionExecutor');
const F = require('./fixtures/expertCriterionFixture');
const D = require('./fixtures/expertDeviceFixture');
const { canonical, sha256 } = require('../src/research/artifactRegistry');
const normalized = x => normalizeDeviceScope(x.source, x.authority.resolve(x.source));
const request = (source, start = 0, id = `device-${start}`) => ({ request_id: id, generation: 1, window: D.windowAt(start, source) });
function service(x, run) {
  const executor = D.executor(x.authority, run), journal = F.journal();
  return { executor, journal, api: createExpertCriterionService({ repoRoot: '/tmp', researchDeviceEnabled: true,
    deviceRegistry: x.authority, executor, journal, accessReader: F.access }) };
}
for (const mode of ['capture_replay', 'live']) test(`${mode}: operational service rejects even a configured physical registry before any side effect`, async () => {
  const x = D.registryFixture({ source: D.scope(mode) });
  for (const flag of [undefined, false, 'true', 1]) {
    let registryReads = 0;
    const executor = D.executor(x.authority), journal = F.journal();
    const api = createExpertCriterionService({ repoRoot: '/tmp', executor, journal, accessReader: F.access,
      ...(flag === undefined ? {} : { researchDeviceEnabled: flag }),
      deviceRegistry: { resolve(source) { registryReads++; return x.authority.resolve(source); } } });
    const readiness = api.sourceReadiness(x.source);
    assert.equal(readiness.source_compatible, false); assert.equal(readiness.admission_state, 'research_inactive');
    assert.deepEqual(readiness.blockers.map(item => item.code), ['expert_mitbih_only']);
    assert.equal(readiness.device_admission, undefined);
    assert.equal(api.capabilities().operational_scope, 'mitbih_only');
    await assert.rejects(api.prepare(x.source), { code: 'expert_mitbih_only' });
    await assert.rejects(api.start(x.source), { code: 'expert_mitbih_only' });
    assert.equal(registryReads, 0); assert.deepEqual(executor.loads, []); assert.deepEqual(executor.calls, []);
    assert.deepEqual(journal.events, []); assert.equal(api.capabilities().session, null); api.close();
  }
});
test('operational executor independently blocks device scope before reading policy or starting worker', async () => {
  let reads = 0, spawns = 0;
  const executor = createExpertCriterionExecutor({ repoRoot: '/tmp', policyReader() { reads++; return D.basePolicy(); },
    spawnWorker() { spawns++; throw new Error('worker must not start'); } });
  for (const mode of ['capture_replay', 'live']) {
    const scope = D.scope(mode);
    assert.equal(executor.capabilities(scope).error, 'expert_mitbih_only');
    await assert.rejects(executor.load(scope), { code: 'expert_mitbih_only' });
    await assert.rejects(executor.execute(D.windowAt(0, scope), { scope }), { code: 'expert_mitbih_only' });
  }
  assert.equal(reads, 0); assert.equal(spawns, 0); executor.close();
});
test('device metadata cannot borrow the MIT-BIH policy by changing only the declared source kind', async () => {
  const executor = F.fakeExecutor(), journal = F.journal();
  const api = createExpertCriterionService({ repoRoot: '/tmp', executor, journal, accessReader: F.access });
  for (const mode of ['capture_replay', 'live']) {
    const original = D.scope(mode);
    for (const spoof of [{ ...original, source_type: 'annotated_reference' },
      F.scope({ source_ref: original.source_ref, signal_epoch_id: original.signal_epoch_id, clock_id: original.clock_id })]) {
      assert.equal(api.sourceReadiness(spoof).source_compatible, false);
      await assert.rejects(api.prepare(spoof)); await assert.rejects(api.start(spoof));
    }
  }
  assert.deepEqual(executor.loads, []); assert.deepEqual(executor.calls, []); assert.deepEqual(journal.events, []); api.close();
});
test('rejecting device requests preserves the exact MIT-BIH session, STOP latch and history', async () => {
  const executor = F.fakeExecutor(), journal = F.journal();
  const api = createExpertCriterionService({ repoRoot: '/tmp', executor, journal, accessReader: F.access });
  const started = await api.start(F.scope()), id = started.session.session_id;
  await api.submit(id, { request_id: 'native-result', generation: 1, window: F.windowAt() });
  const before = api.history(id);
  for (const mode of ['capture_replay', 'live']) {
    const source = D.scope(mode);
    await assert.rejects(api.prepare(source), { code: 'expert_mitbih_only' });
    await assert.rejects(api.start(source), { code: 'expert_mitbih_only' });
    assert.throws(() => api.submit(id, request(source)));
    assert.deepEqual(api.history(id), before); assert.equal(api.capabilities().session.session_id, id);
  }
  assert.equal(executor.loads.length, 1); assert.equal(executor.calls.length, 1);
  assert.throws(() => api.stop('f'.repeat(32), 'source_changed'), { code: 'expert_session_unknown' });
  assert.deepEqual(journal.stopped, []);
  assert.equal(api.stop(id, 'source_changed').session.status, 'STOPPED');
  assert.equal(api.history(id).results.length, 1); assert.deepEqual(journal.stopped, [id]);
  assert.throws(() => api.submit(id, { request_id: 'late-native', generation: 1, window: F.windowAt(3600) }), { code: 'expert_session_inactive' });
  const next = await api.start(F.scope({ execution_id: 'returned-mitbih' }));
  assert.notEqual(next.session.session_id, id); assert.equal(api.history(next.session.session_id).results.length, 0);
  assert.equal(api.history(id).results.length, 1); api.close();
});
test('empty registry and artificial profile cannot authorize production data', () => {
  assert.throws(() => createDeviceRegistry({ repoRoot: '/tmp', registryPath: null, registrySha256: null }).resolve(D.scope()), { code: 'e5d_registry_unconfigured' });
  const x = D.registryFixture({ allowFixtures: false });
  assert.throws(() => x.authority.resolve(x.source), { code: 'e5d_artificial_profile_forbidden' });
});
test('server resolves the exact registered source independently of free browser calibration', () => {
  const x = D.registryFixture(), admitted = x.authority.resolve(x.source);
  assert.equal(admitted.admission.state, 'research_admitted'); assert.equal(admitted.profile.fixture, true);
  assert.throws(() => x.authority.resolve({ ...x.source, physical_profile_sha256: 'a'.repeat(64) }), { code: 'e5d_source_profile_mismatch' });
  const spoof = structuredClone(x.source); spoof.channel.unit = 'mV';
  assert.throws(() => normalizeDeviceScope(spoof, x.authority.resolve(spoof)), { code: 'e5d_original_adc_required' });
});
for (const field of ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'source_type']) test(`registry rejects another ${field}`, () => {
  const x = D.registryFixture(); const source = { ...x.source, [field]: 'different' };
  assert.throws(() => x.authority.resolve(source));
});
for (const field of ['device_id', 'device_session_id', 'firmware_build_id', 'capture_sha256']) test(`registry rejects another device ${field}`, () => {
  const x = D.registryFixture(); x.source.device_identity[field] = field === 'capture_sha256' ? 'f'.repeat(64) : 'different';
  assert.throws(() => x.authority.resolve(x.source));
});
for (const [name, mutate] of [
  ['pending calibration', p => { p.state = 'calibration_pending'; }], ['unknown polarity', p => { p.transfer.polarity = 0; }],
  ['missing gain', p => { delete p.transfer.analog_gain_v_per_v; }], ['unknown lead', p => { p.channel.lead = 'unknown'; }],
  ['unmeasured response', p => { p.response.affine_validated = false; }], ['missing uncertainty', p => { delete p.characterization.uncertainty_mv; }],
  ['impossible date', p => { p.characterization.date = '2026-02-30'; }], ['omitted expert', p => { p.research.preparations.pop(); }],
  ['unsafe downsampling', p => { p.quality.max_fs_hz = 500; }], ['negative gain', p => { p.transfer.analog_gain_v_per_v = -1; }],
]) test(`registry fails closed for ${name}`, () => { const x = D.registryFixture({ mutateProfile: mutate }); assert.throws(() => x.authority.resolve(x.source)); });
for (const file of ['registry.json', 'profile.json', 'evidence.txt']) test(`altered pinned ${file} is rejected`, () => {
  const x = D.registryFixture(); x.files[`private/e5d-fixture/${file}`] = Buffer.from('changed');
  assert.throws(() => x.authority.resolve(x.source));
});
test('ambiguous binding, duplicate profile and hardware revision mismatch are rejected', () => {
  for (const mutateRegistry of [r => r.bindings.push(structuredClone(r.bindings[0])), r => r.profiles.push(structuredClone(r.profiles[0])),
    r => { r.bindings[0].hardware_revision = 'other'; }]) {
    const x = D.registryFixture({ mutateRegistry }); assert.throws(() => x.authority.resolve(x.source));
  }
});
test('registry hardened reader rejects symlinks, traversal and permissions outside its private authority', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'e5d-registry-'));
  try {
    fs.mkdirSync(path.join(root, 'private'), { mode: 0o700 }); fs.symlinkSync('/tmp', path.join(root, 'private', 'unsafe'));
    for (const registryPath of ['private/unsafe/authority.json', '../authority.json', '/tmp/authority.json']) {
      assert.throws(() => createDeviceRegistry({ repoRoot: root, registryPath, registrySha256: 'a'.repeat(64) }).resolve(D.scope()));
    }
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
});
test('metadata admission does not load, infer, create sessions or claim generalization', () => {
  const x = D.registryFixture(), s = service(x), r = s.api.sourceReadiness(x.source);
  assert.equal(r.source_compatible, true); assert.equal(r.model_readiness, 'not_checked'); assert.equal(r.inference_executed, false);
  assert.equal(r.device_admission.policy_id, 'e5d-device-native-vote-v1'); assert.equal(r.device_admission.physical_profile_id, x.p.id);
  assert.deepEqual(s.executor.calls, []); assert.deepEqual(s.executor.loads, []); assert.deepEqual(s.journal.events, []);
});
test('scope cannot expand registered support or substitute its original clock', () => {
  const x = D.registryFixture();
  for (const mutation of [s => { s.end_tick++; }, s => { s.grid_origin_tick = 5; }, s => { s.start_tick = -1; },
    s => { s.timebase.timestamp_origin = 'arrival'; }, s => { s.temporal_policy = '5s'; }]) {
    const source = structuredClone(x.source); mutation(source); assert.throws(() => normalizeDeviceScope(source, x.authority.resolve(source)));
  }
  const subset = { ...x.source, start_tick: 10001, end_tick: 30000 }; assert.equal(normalizeDeviceScope(subset, x.authority.resolve(subset)).first_start_tick, 20000);
});
test('device projection preserves RAW and both guards but strips reference and personal sidecars', () => {
  const x = D.registryFixture(), window = D.windowAt(0, x.source), before = canonical(window);
  const projected = projectDeviceWindow(window, normalized(x));
  assert.deepEqual(projected.samples, window.samples); assert.equal(canonical(window), before);
  assert.equal(projected.annotations, undefined); assert.equal(projected.identity.annotations, undefined); assert.equal(projected.identity.subject_id, undefined);
  assert.equal(deviceSupportHash(projected), deviceSupportHash(window)); assert.equal(projected.data_complete_until_tick, 10000);
});
for (const [name, mutate] of [
  ['other session', w => { w.execution_id = 'other'; }], ['different firmware', w => { w.device_identity.firmware_build_id = 'other'; }],
  ['renamed mV', w => { w.channel.unit = 'mV'; }], ['transformed signal', w => { w.preparation_ref = 'zscore'; }],
  ['visual filter', w => { w.representation_ref = 'visual'; }], ['unknown window', w => { w.window_id = 'invented'; }],
  ['five seconds', w => { w.end_tick = 5000; }], ['five-second stride', w => { w.window_policy.stride_ticks = 5000; }],
  ['unclosed EOF', w => { w.data_complete_until_tick = 9995; }], ['extrapolated final samples', w => { w.right_context = null; }],
  ['other guard epoch', w => { w.right_context.signal_epoch_id = 'other'; }], ['guard gap in indices', w => { w.right_context.source_index++; }],
  ['missing raw indices', w => { w.samples.source_indices[100]++; }], ['nonmonotonic clock', w => { w.samples.time_ticks[100] = 0; }],
  ['altered amplitude', w => { w.X[0]++; }], ['nonfinite ADC', w => { w.X[0] = w.samples.values[0] = NaN; }],
  ['empty samples', w => { w.samples.values = []; }], ['discontinuity', w => { w.continuity_events = [{}]; }],
  ['reported lead off', w => { w.lead_off = true; }], ['ambiguous lead off flag', w => { w.lead_off = 'false'; }],
]) test(`device projection rejects ${name} before an executor receives samples`, () => {
  const x = D.registryFixture(), w = D.windowAt(0, x.source); mutate(w); assert.throws(() => projectDeviceWindow(w, normalized(x)));
});
for (const mode of ['capture_replay', 'live']) test(`${mode}: fixed committee lifecycle, original milliseconds, receipt and EOF`, async () => {
  const x = D.registryFixture({ source: D.scope(mode) }), s = service(x); await s.api.prepare(x.source);
  const start = await s.api.start(x.source), id = start.session.session_id;
  assert.equal(start.policy.domain, 'device_research'); assert.equal(start.policy.members.length, 4);
  assert.deepEqual(start.policy.members.map(m => m.weight), D.basePolicy().members.map(m => m.weight));
  const r = await s.api.submit(id, request(x.source)); assert.equal(r.result.interval.ticks_per_second, 1000);
  assert.equal(r.result.generalization, 'not_evaluated'); assert.equal(r.result.independent_reference, 'not_available');
  assert.equal(r.result.physical_adaptation.raw_sha256, deviceSupportHash(s.executor.calls[0].window));
  const reused = await s.api.submit(id, request(x.source, 0, 'same-support')); assert.equal(reused.reused, true); assert.equal(s.executor.calls.length, 1);
  assert.equal((await s.api.eof(id)).session.status, 'COMPLETED'); assert.equal(s.api.history(id).results.length, 1); s.api.close();
});
test('device idempotency includes original time, indices and edge guards, not just ADC amplitudes', async () => {
  const x = D.registryFixture(), s = service(x), { session } = await s.api.start(x.source), id = session.session_id;
  await s.api.submit(id, request(x.source));
  for (const mutate of [w => { w.right_context.value++; }, w => { w.samples.time_ticks[100]++; }]) {
    const r = request(x.source); mutate(r.window); assert.throws(() => s.api.submit(id, r), { code: 'expert_duplicate_support_changed' });
  }
  assert.equal(s.executor.calls.length, 1); s.api.close();
});
test('revocation during an in-flight device result prevents publication', async () => {
  let release; const wait = new Promise(resolve => { release = resolve; }); const x = D.registryFixture();
  const s = service(x, async (w, o, p) => { await wait; return D.output(w, o.session_id, p, o.scope); });
  const { session } = await s.api.start(x.source); const pending = s.api.submit(session.session_id, request(x.source));
  const rejected = assert.rejects(pending); x.files['private/e5d-fixture/evidence.txt'] = Buffer.from('revoked'); release(); await rejected;
  assert.equal(s.api.history(session.session_id).results.length, 0); s.api.close();
});
test('device STOP cancels queued work and preserves late-result suppression', async () => {
  let release; const wait = new Promise(resolve => { release = resolve; }); const x = D.registryFixture();
  const s = service(x, async (w, o, p) => { await wait; return D.output(w, o.session_id, p, o.scope); });
  const { session } = await s.api.start(x.source), id = session.session_id;
  const first = s.api.submit(id, request(x.source)), next = s.api.submit(id, request(x.source, 10000));
  const rejectFirst = assert.rejects(first, { code: 'expert_cancelled' }), rejectNext = assert.rejects(next, { code: 'expert_cancelled' });
  s.api.stop(id, 'source_changed'); release(); await Promise.all([rejectFirst, rejectNext]);
  assert.equal(s.executor.calls.length, 1); assert.equal(s.api.history(id).results.length, 0); s.api.close();
});
test('device policy cannot replace the original MIT-BIH policy or inherit a prior source after STOP', async () => {
  const x = D.registryFixture(), s = service(x); await s.api.prepare(x.source); const device = await s.api.start(x.source);
  s.api.stop(device.session.session_id); const native = await s.api.prepare(F.scope());
  assert.equal(native.policy.id, D.basePolicy().id); assert.equal(s.api.capabilities().policy.id, D.basePolicy().id);
  const next = await s.api.start(F.scope()); assert.equal(next.policy.id, D.basePolicy().id); s.api.close();
});
test('corrupted device conversion or budget receipt cannot be published as a valid class', async () => {
  for (const mutate of [r => { r.execution_receipt.source.raw_sha256 = 'a'.repeat(64); }, r => { r.execution_receipt.source.unit = 'ADC_count'; },
    r => { delete r.execution_receipt.budget_protocol_sha256; }]) {
    const x = D.registryFixture(), s = service(x, async (w, o, p) => { const r = D.output(w, o.session_id, p, o.scope); mutate(r); return r; });
    const { session } = await s.api.start(x.source); await assert.rejects(s.api.submit(session.session_id, request(x.source)));
    assert.equal(s.api.history(session.session_id).results.length, 0); s.api.close();
  }
});
test('executor dispatches device load/predict with independent policy, no historical-policy substitution', async () => {
  const x = D.registryFixture(), scope = normalized(x), p = devicePolicy(D.basePolicy(), x.authority.resolve(scope));
  const messages = [];
  function spawnWorker() {
    const child = new EventEmitter(); child.stdout = new PassThrough(); child.stderr = new PassThrough(); child.kill = () => {};
    child.stdin = new Writable({ write(chunk, _encoding, callback) {
      const r = JSON.parse(chunk); messages.push(r);
      const result = r.op === 'load_device' ? { loaded: true, forwards: 0, policy_id: p.id, policy_sha256: p.sha256, members_loaded: 6 }
        : D.output(r.window, r.session_id, p, scope);
      queueMicrotask(() => child.stdout.write(JSON.stringify({ ok: true, result }) + '\n')); callback();
    } }); return child;
  }
  const e = createExpertCriterionExecutor({ repoRoot: '/tmp', researchDeviceEnabled: true,
    deviceRegistry: x.authority, policyReader: D.basePolicy, spawnWorker });
  await e.load(scope); assert.equal(e.capabilities(scope).loaded, true); assert.equal(e.capabilities().loaded, false);
  await e.execute(projectDeviceWindow(D.windowAt(), scope), { session_id: 'a'.repeat(32), request_id: 'device-rpc', scope });
  assert.deepEqual(messages.map(r => r.op), ['load_device', 'predict_device']);
  assert.equal(messages[0].policy_sha256, D.basePolicy().sha256); assert.equal(messages[0].device_policy_sha256, p.sha256);
  e.close();
});
test('real frontend CSV/live producers satisfy Node original-window contract without canvas samples', async () => {
  const { createEcgIngestion } = await import('../../frontend/src/lib/ecgIngestion.js');
  const { parseEcgCsv } = await import('../../frontend/src/lib/ecgCsv.js');
  const { deviceSourceWithAdmission, deviceScope } = await import('../../frontend/src/lib/expertDeviceCriterion.js');
  const rows = Array.from({ length: 4001 }, (_, i) => ({ value: 450 + i % 41, time_ms: i * 5, sample_index: i,
    source: 'A0', lead: 'unknown', acquisition_sampling_rate_hz: 200, device_id: 'FIXTURE-DEVICE',
    device_session_id: 'FIXTURE-SESSION', firmware_build_id: 'FIXTURE-FW' }));
  const supports = [];
  for (const mode of ['capture_replay', 'live']) {
    const windows = [], visual = { current: [] }, ingress = createEcgIngestion({ sourceType: mode, sourceId: 'ARTIFICIAL-E5D-PRODUCTION',
      bufferRef: visual, visualCapacity: 3, onExpertWindow: w => windows.push(w) });
    if (mode === 'live') {
      for (let i = 0; i < rows.length; i += 31) ingress.ingestMessage({ type: 'ecg_batch', samples: rows.slice(i, i + 31) });
    } else {
      const csv = Object.keys(rows[0]).join(',') + '\n' + rows.map(row => Object.values(row).join(',')).join('\n');
      const parsed = parseEcgCsv(csv); ingress.loadReplay(parsed, { sourceId: 'local-csv-text:sha256:' + sha256(csv), artifactHash: sha256(csv) });
      for (let end = 31; end < rows.length + 31; end += 31) ingress.deliverReplayThrough(Math.min(end, rows.length));
    }
    const { cursor_tick, end_of_source, ...descriptor } = ingress.getExpertSource();
    const source = { ...descriptor, end_tick: 20001 }, x = D.registryFixture({ source }), admitted = normalized(x);
    const s = service(x), readiness = s.api.sourceReadiness(source);
    const clientScope = deviceScope(deviceSourceWithAdmission(source, readiness.device_admission), source.start_tick);
    assert.deepEqual(normalizeDeviceScope(clientScope, x.authority.resolve(clientScope)), admitted,
      'the actual client HTTP scope retains the observed clock and the server-owned physical binding');
    await s.api.prepare(clientScope); const started = await s.api.start(clientScope);
    assert.equal(windows.length, 2); assert.equal(visual.current.length, 3);
    for (const window of windows) {
      const projected = projectDeviceWindow(window, admitted);
      assert.equal(projected.samples.values.length, 2000); assert.ok(projected.right_context);
      supports.push({ samples: projected.samples, left: projected.left_context && [projected.left_context.time_tick, projected.left_context.value],
        right: [projected.right_context.time_tick, projected.right_context.value] });
      const result = await s.api.submit(started.session.session_id, { request_id: `production-${window.start_tick}`, generation: 1, window });
      assert.equal(result.result.interval.ticks_per_second, 1000);
    }
    assert.equal((await s.api.eof(started.session.session_id)).session.status, 'COMPLETED'); s.api.close();
  }
  assert.deepEqual(supports.slice(0, 2), supports.slice(2));
});
