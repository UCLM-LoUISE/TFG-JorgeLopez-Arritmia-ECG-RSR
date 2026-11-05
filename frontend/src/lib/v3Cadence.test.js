import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createAnalyticalConsumer, TEMPORAL_POLICY_REF } from './analyticalConsumer.js';
import { createDemoWindows } from './mitbihDemo.js';
import { createLibraryReplay } from './mitbihLibrary.js';
import { ownLibraryWindow } from './ownModelWindow.js';
import { candidateFillRanges } from './arrhythmiaOverlay.js';
import { createInferenceClient, windowBinding } from './inferenceClient.js';
import { OWN_V3_ID, OWN_V3_IDENTITY_FIELDS, v3SessionScope, windowMatchesV3Session, validV3TemporalWindow } from './ownV3Contract.js';
import { eligibleTemporalWindows, temporalPolicy, temporalPolicyAllowed, temporalPolicyForStride,
  V3_DEFAULT_TEMPORAL_REF, V3_TEMPORAL_POLICIES } from './v3TemporalPolicy.js';

// Manufactured CPU fixtures only. These tests never read ECG amplitudes,
// annotations, trained weights, private campaign evidence or a model worker.
const ref10 = temporalPolicyForStride(10).ref, ref5 = temporalPolicyForStride(5).ref;
const ticks = (first, end, step = 1) => Array.from({ length: Math.ceil((end - first) / step) }, (_, i) => first + i * step);
function signal({ device = false, origin = 0 } = {}) {
  return {
    contract_version: 'ecg_signal_inference/1.0.0', fragment_id: 'manufactured-fragment',
    identity: { source_type: device ? 'capture_replay' : 'annotated_reference', source_id: 'manufactured-source',
      record_id: device ? null : '100', capture_id: device ? 'manufactured-capture' : null,
      device_session_id: null, subject_id: null, group_id: null, device_id: null, firmware_build_id: null },
    signal_epoch_id: 'manufactured-epoch', split: 'train',
    channel: { channel_id: device ? 'A0' : 'MLII', index: 0, name: device ? 'A0' : 'MLII',
      lead: device ? 'unknown' : 'MLII', unit: device ? 'ADC_count' : 'mV', calibration_ref: device ? null : 'manufactured-calibration' },
    nominal_sampling_rate_hz: device ? 200 : 360,
    timebase: { clock_id: 'manufactured-clock', ticks_per_second: device ? 1000 : 360,
      grid_origin_tick: origin, uniform_period_ticks: device ? null : 1, resolution_ticks: 1,
      timestamp_origin: device ? 'source_observed' : 'uniform_source_reconstructed' },
    representation: 'raw', processing_ref: null, raw_ref: 'manufactured-input',
    continuity: { policy_ref: device ? 'device_observed_200_v1' : 'reference_uniform_v1', status: 'continuous', events: [] },
    provenance: { adapter_ref: 'manufactured-cpu-fixture', origin_ref: 'manufactured-input',
      dataset_id: null, dataset_version: null, artifact_hashes: {}, identity_mapping: {} },
  };
}
function delivery(source, times, { eof = false, complete = times.at(-1) ?? 0 } = {}) {
  return { signal: { ...source, samples: { values: times.map(t => t % 31 / 31), time_ticks: times,
    source_indices: times.map(t => source.timebase.uniform_period_ticks === 1 ? t : Math.round((t - source.timebase.grid_origin_tick) / 5)) } },
  reader_state: { data_complete_until_tick: complete, end_of_source: eof } };
}
const flush = async () => { for (let i = 0; i < 50; i++) await Promise.resolve(); };

test('one shared contract preserves the historical reference and permits exclusively context 10 and strides 10/5', () => {
  assert.equal(TEMPORAL_POLICY_REF, V3_DEFAULT_TEMPORAL_REF);
  assert.equal(ref10, V3_DEFAULT_TEMPORAL_REF);
  assert.deepEqual(V3_TEMPORAL_POLICIES.map(p => [p.context_seconds, p.stride_seconds]), [[10, 10], [10, 5]]);
  assert.equal(temporalPolicy('unsupported'), null);
  assert.throws(() => createAnalyticalConsumer({ temporalPolicyRef: 'unsupported' }));
  assert.throws(() => createDemoWindows(() => {}, { temporalPolicyRef: 'unsupported' }));
});
for (const [start, end, expected10, expected5] of [[10, 50, 4, 7], [1120, 1160, 4, 7], [450, 550, 10, 19]]) {
  test(`exact budgets retain complete E2 scope [${start},${end})`, () => {
    for (const [ref, count] of [[ref10, expected10], [ref5, expected5]]) {
      const result = eligibleTemporalWindows({ start_tick: start * 360, end_tick: end * 360,
        ticks_per_second: 360, grid_origin_tick: 0, temporal_policy_ref: ref });
      assert.equal(result.count, count); assert.equal(result.first_start_tick, start * 360);
    }
  });
}
test('nonaligned and incomplete scopes preserve the original grid and never round a tail into a full input', () => {
  const scope = { start_tick: 11 * 360, end_tick: 34 * 360, ticks_per_second: 360, grid_origin_tick: 0, temporal_policy_ref: ref5 };
  assert.deepEqual(eligibleTemporalWindows(scope), { first_start_tick: 15 * 360, first_end_tick: 25 * 360,
    context_ticks: 3600, stride_ticks: 1800, count: 2 });
  assert.equal(eligibleTemporalWindows({ ...scope, end_tick: 24 * 360 }).count, 0);
  assert.equal(eligibleTemporalWindows({ ...scope, temporal_policy_ref: 'unsupported' }), null);
});
test('native library producer retains bounded overlap across batches and produces common RAW windows exactly once', () => {
  const source = signal(), a = [], b = [];
  const ten = createDemoWindows(row => a.push(row)), five = createDemoWindows(row => b.push(row), { temporalPolicyRef: ref5 });
  ten.reset(0); five.reset(0);
  for (let first = 0; first < 10800; first += 997) {
    const end = Math.min(10800, first + 997), original = delivery(source, ticks(first, end)).signal;
    ten.feed(original, first, end, () => ({ label: 'unavailable', eligible: false }));
    five.feed(original, first, end, () => ({ label: 'unavailable', eligible: false }));
    assert.ok(five.retained() < 3600);
  }
  assert.deepEqual(a.map(w => [w.start_tick, w.end_tick]), [[0, 3600], [3600, 7200], [7200, 10800]]);
  assert.deepEqual(b.map(w => [w.start_tick, w.end_tick]), [[0, 3600], [1800, 5400], [3600, 7200], [5400, 9000], [7200, 10800]]);
  for (const row of a) assert.deepEqual(row.X, b.find(x => x.start_tick === row.start_tick).X);
  const window = ownLibraryWindow(b[1], source, null);
  assert.equal(window.window_policy.stride_ticks, 1800); assert.equal(window.temporal_policy_ref, ref5);
  assert.equal(window.samples.time_ticks.at(-1), 5399); assert.equal(window.X.length, 3600);
});
test('library producer skips an unaligned crop start and rejects gaps without padding or duplicate output', () => {
  const rows = [], producer = createDemoWindows(w => rows.push(w), { temporalPolicyRef: ref5 });
  producer.reset(11 * 360);
  const source = delivery(signal(), ticks(11 * 360, 25 * 360)).signal;
  producer.feed(source, 11 * 360, 25 * 360, () => ({}));
  assert.deepEqual(rows.map(row => [row.start_tick, row.end_tick]), [[15 * 360, 25 * 360]]);
  producer.feed(source, 11 * 360, 25 * 360, () => ({}));
  assert.equal(rows.length, 1);
});
for (const step of [1, 17, 719, 2000]) {
  test(`analytical overlap is independent of delivery size ${step}`, () => {
    const consumer = createAnalyticalConsumer({ temporalPolicyRef: ref5 }), rows = [], source = signal();
    for (let start = 0; start < 7201; start += step) {
      const list = ticks(start, Math.min(7201, start + step));
      rows.push(...consumer.ingest(delivery(source, list)).windows);
    }
    assert.deepEqual(rows.map(w => [w.start_tick, w.end_tick]), [[0, 3600], [1800, 5400], [3600, 7200]]);
    assert.ok(rows.every(w => w.X.length === 3600 && w.X.at(-1) === (w.end_tick - 1) % 31 / 31));
    assert.ok(consumer.getState().retained_samples <= 3600);
  });
}
test('ADC overlap retains its antecedent and uses the successor only to prove the right edge', () => {
  const source = signal({ device: true, origin: 371 }), consumer = createAnalyticalConsumer({ temporalPolicyRef: ref5 });
  const rows = consumer.ingest(delivery(source, ticks(371, 20372, 5))).windows;
  assert.deepEqual(rows.map(w => [w.start_tick, w.end_tick]), [[371, 10371], [5371, 15371], [10371, 20371]]);
  assert.equal(rows[1].own_preparation_context.antecedent.tick, 5366);
  assert.equal(rows[1].samples.time_ticks[0], 5371);
  assert.equal(rows[1].samples.time_ticks.at(-1), 15366);
  assert.equal(rows[1].X.length, 2000); assert.equal(rows[1].timebase.ticks_per_second, 1000);
  assert.ok(rows.every(w => !w.samples.time_ticks.includes(w.end_tick)));
});
test('common ADC windows preserve identical amplitudes, original support and preparation antecedent across policies', () => {
  const source = signal({ device: true }), input = delivery(source, ticks(0, 30001, 5));
  const ten = createAnalyticalConsumer().ingest(input).windows;
  const five = createAnalyticalConsumer({ temporalPolicyRef: ref5 }).ingest(input).windows;
  for (const reference of ten) {
    const overlapped = five.find(row => row.start_tick === reference.start_tick);
    assert.deepEqual(overlapped.X, reference.X);
    assert.deepEqual(overlapped.samples, reference.samples);
    assert.deepEqual(overlapped.own_preparation_context, reference.own_preparation_context);
  }
});
test('a real observed gap invalidates every overlapping support that intersects it instead of producing N', () => {
  const source = signal({ device: true }), consumer = createAnalyticalConsumer({ temporalPolicyRef: ref5 });
  const list = ticks(0, 20001, 5).filter(t => t !== 7500);
  const rows = consumer.ingest(delivery(source, list)).windows;
  assert.equal(rows[0].availability, 'not_ready'); assert.equal(rows[1].availability, 'not_ready');
  assert.equal(rows[0].X, null); assert.equal(rows[1].X, null);
  assert.equal(rows[2].availability, 'ready');
});
test('EOF emits no fabricated complete tail and preserves the closed windows', () => {
  const consumer = createAnalyticalConsumer({ temporalPolicyRef: ref5 }), source = signal();
  const rows = consumer.ingest(delivery(source, ticks(0, 6000), { eof: true, complete: 6000 })).windows;
  assert.deepEqual(rows.filter(w => w.availability === 'ready').map(w => [w.start_tick, w.end_tick]), [[0, 3600], [1800, 5400]]);
  assert.equal(rows.at(-1).availability, 'not_ready'); assert.equal(rows.at(-1).X, null);
});
test('selecting a cadence emits nothing and preserves the original ADC origin while waiting for the next aligned complete support', () => {
  const rows = [], source = signal({ device: true, origin: 371 });
  const consumer = createAnalyticalConsumer({ onWindow: w => rows.push(w) });
  consumer.ingest(delivery(source, ticks(371, 12372, 5)));
  const before = rows.length; assert.equal(consumer.setTemporalPolicy(ref5), true); assert.equal(rows.length, before);
  consumer.ingest(delivery(source, ticks(12376, 25372, 5)));
  const latest = rows.at(-1); assert.equal(latest.start_tick, 15371); assert.equal(latest.end_tick, 25371);
  assert.equal(latest.window_policy.grid_origin_tick, 371); assert.equal(latest.window_policy.stride_ticks, 5000);
});

const catalog = JSON.parse(await readFile(new URL('../../../backend/src/research/mitbihCatalog.json', import.meta.url), 'utf8'));
function record() { return { ...catalog.records.find(r => r.record_id === '100'), authorized: true, annotations_authorized: false,
  scope: { start_tick: 0, end_tick: 650000, channels: [0], amplitudes: true }, expires_at: null, view_policy: 'mitbih_local_development_view/1.0.0' }; }
function page(q) {
  const r = record(), source = 'mitbih_original/1.0.0/100', list = ticks(q.start_tick, q.start_tick + q.count);
  return { kind: 'library_page', artificial: false, inference_authorized: false, start_tick: q.start_tick,
    end_tick: q.start_tick + q.count, source_end_tick: 650000, scope: r.scope, expires_at: null,
    end_of_scope: q.start_tick + q.count === 650000, end_of_source: q.start_tick + q.count === 650000, annotations: null,
    signal: { ...signal(), identity: { ...signal().identity, source_id: source, group_id: r.group_id },
      signal_epoch_id: source + '/epoch/0', split: r.split, channel: { ...r.channels[0], lead: 'MLII', channel_id: 'MLII' },
      timebase: { ...signal().timebase, clock_id: source + '/clock/source-index' },
      samples: { values: list.map(t => t % 31 / 31), time_ticks: list, source_indices: list } } };
}
for (const speed of [.5, 1, 2]) {
  test(`library Replay ${speed}x preserves source support with 10/5 and bounded pages`, async () => {
    const rows = [], replay = createLibraryReplay({ readPage: async q => page(q), onAnalyticalWindow: w => rows.push(w), temporalPolicyRef: ref5 });
    await replay.load(record(), 0, { start_tick: 3600, end_tick: 18000 }); replay.setSpeed(speed); replay.play();
    for (let i = 0; i < 100 && replay.getState().replayState.status !== 'finished'; i++) { await replay.advance(1000); await flush(); }
    assert.equal(replay.getState().replayState.status, 'finished');
    assert.deepEqual(rows.map(w => w.start_tick), ticks(3600, 14401, 1800));
    assert.ok(replay.getState().diagnostics.maxRetained <= 7200); assert.ok(replay.getState().diagnostics.cachePages <= 2);
    replay.cancel();
  });
}
test('overlap changes only the fill union; gaps remain gaps and inspection identities stay independent', () => {
  const projected = [{ key: 'first', x: 10, width: 20 }, { key: 'second', x: 20, width: 30 }, { key: 'third', x: 60, width: 10 }];
  assert.deepEqual(candidateFillRanges(projected), [{ x: 10, width: 40 }, { x: 60, width: 10 }]);
  assert.deepEqual(projected.map(p => p.key), ['first', 'second', 'third']);
});

const model = { id: OWN_V3_ID, kind: 'own_experimental', version: 'manufactured-v3', hash: 'a'.repeat(64),
  authorized: true, loaded: true, available: true, temporal_runtime_revision: 'manufactured-runtime', temporal_runtime_sha256: 'b'.repeat(64),
  temporal_policies: V3_TEMPORAL_POLICIES, temporal_policy_sources: Object.fromEntries(['annotated_reference', 'capture_replay', 'live'].map(s => [s, [ref10, ref5]])),
  ...Object.fromEntries(OWN_V3_IDENTITY_FIELDS.map(key => [key, 'c'.repeat(64)])) };
const identity = Object.fromEntries(OWN_V3_IDENTITY_FIELDS.map(key => [key, model[key]]));
function nativeWindow(start = 0, ref = ref5) {
  const source = signal(), row = { start_tick: start, end_tick: start + 3600, generation: 1,
    temporal_policy_ref: ref, X: ticks(start, start + 3600).map(t => t % 31 / 31), eligible: true };
  return ownLibraryWindow(row, source, null);
}
function unavailable(request) {
  const window = request.window, binding = windowBinding(window);
  return { request_id: request.request_id, generation: request.generation, session_id: request.session_id,
    model_id: model.id, model_version: model.version, model_hash: model.hash, ...identity, temporal_policy_ref: window.temporal_policy_ref, binding,
    result: { contract_version: window.contract_version, result_id: request.request_id, execution_id: window.execution_id,
      window_ref: window.window_id, source_ref: window.source_ref, signal_epoch_id: window.signal_epoch_id, clock_id: window.clock_id,
      interval: { start_tick: window.start_tick, end_tick: window.end_tick }, decision_time: window.decision_time,
      model_ref: `${model.id}/${model.version}/sha256:${model.hash}`, status: 'unavailable', reason_code: 'gap',
      predicted_class: null, scores: null, technical_label: null, result_kind: 'model', ...identity,
      session_id: request.session_id, execution_evidence: null, temporal_policy_ref: window.temporal_policy_ref } };
}
test('capability gating never enables overlap on an old service or an unsupported source', () => {
  assert.equal(temporalPolicyAllowed({}, 'live', ref10), true); assert.equal(temporalPolicyAllowed({}, 'live', ref5), false);
  assert.equal(temporalPolicyAllowed(model, 'live', ref5), true);
  assert.equal(temporalPolicyAllowed({ ...model, temporal_policy_sources: {} }, 'live', ref5), false);
});
test('new session scope binds policy, original origin and exact overlap budget while historical scope remains interpretable', () => {
  const window = nativeWindow(), scope = v3SessionScope(window, { end_tick: 10800, temporal_policy_ref: ref5 });
  assert.equal(scope.grid_origin_tick, 0); assert.equal(scope.temporal_policy_ref, ref5);
  assert.equal(eligibleTemporalWindows(scope).count, 5);
  assert.equal(windowMatchesV3Session(window, { status: 'ACTIVE', scope }), true);
  assert.equal(windowMatchesV3Session(nativeWindow(0, ref10), { status: 'ACTIVE', scope }), false);
  assert.equal(v3SessionScope(nativeWindow(0, ref10), { end_tick: 10800 }).temporal_policy_ref, undefined);
  assert.throws(() => v3SessionScope(window, { end_tick: 10800, temporal_policy_ref: ref10 }));
});
test('frontend rejects contradictory stride, context, origin and unsupported alignment before sending a new-policy window', () => {
  const valid = nativeWindow(); assert.equal(validV3TemporalWindow(valid, ref5), true);
  for (const mutate of [w => w.window_policy.stride_ticks = 3600, w => w.window_policy.duration_ticks = 1800,
    w => w.window_policy.grid_origin_tick = 1, w => w.timebase.grid_origin_tick = 1,
    w => w.window_policy.temporal_policy_ref = ref10, w => w.start_tick = 1,
    w => w.end_tick = 1800, w => w.window_policy.first_decision_tick = 1800]) {
    const invalid = structuredClone(valid); mutate(invalid); assert.equal(validV3TemporalWindow(invalid, ref5), false);
  }
});
test('new client confirms the exact budget, rejects wrong-policy/duplicate windows and blocks rearming until STOP is acknowledged', async () => {
  const calls = []; let completeStop;
  const client = createInferenceClient({ request: async (path, options) => {
    const body = JSON.parse(options.body); calls.push({ path, body });
    if (path.endsWith('/start')) return { model, session: { session_id: '1'.repeat(32), status: 'ACTIVE',
      scope: { ...body.scope, max_windows: eligibleTemporalWindows(body.scope).count, expires_at_unix_ms: Date.now() + 100000, purpose: 'manual_demo' } } };
    if (path.endsWith('/stop')) return new Promise(resolve => { completeStop = () => resolve({ session: { session_id: body.session_id, status: 'STOPPED' } }); });
    return unavailable(body);
  } });
  client.configure(model); assert.equal(client.armV3Session({ end_tick: 10800, temporal_policy_ref: ref5, source_type: 'annotated_reference' }), true);
  assert.equal(calls.length, 0); assert.equal(client.submitWindow(nativeWindow(0, ref10)), false);
  client.submitWindow(nativeWindow()); await flush();
  assert.equal(client.getState().v3Session.session.scope.max_windows, 5);
  assert.equal(client.submitWindow(nativeWindow()), false);
  client.submitWindow(nativeWindow(1800)); await flush();
  assert.equal(client.getState().results.length, 2); assert.ok(client.getState().results.every(r => r.result.predicted_class === null));
  client.stopV3Session(); assert.equal(client.getState().v3StopPending, true);
  assert.equal(client.armV3Session({ end_tick: 10800, temporal_policy_ref: ref10 }), false);
  await flush(); completeStop(); await flush();
  assert.equal(client.getState().v3StopPending, false);
  assert.equal(client.armV3Session({ end_tick: 10800, temporal_policy_ref: ref10 }), true);
  assert.equal(client.getState().previousResults.length, 2); client.dispose(); await flush();
});
test('a mismatched server budget is rejected before any window RPC', async () => {
  let forwards = 0;
  const client = createInferenceClient({ request: async (path, options) => {
    const body = JSON.parse(options.body);
    if (path.endsWith('/start')) return { model, session: { session_id: '1'.repeat(32), status: 'ACTIVE',
      scope: { ...body.scope, max_windows: 3, expires_at_unix_ms: Date.now() + 100000, purpose: 'manual_demo' } } };
    if (path.endsWith('/windows')) { forwards++; return unavailable(body); }
    return { session: { session_id: body.session_id, status: 'STOPPED' } };
  } });
  client.configure(model); client.armV3Session({ end_tick: 10800, temporal_policy_ref: ref5 });
  client.submitWindow(nativeWindow()); await flush();
  assert.equal(forwards, 0); assert.equal(client.getState().v3Session.status, 'ERROR'); client.dispose(); await flush();
});
