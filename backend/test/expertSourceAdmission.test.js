const test = require('node:test');
const assert = require('node:assert/strict');
const { inspectSourceReadiness, inspectDeviceWindow } = require('../src/research/expertSourceAdmission');
const F = require('./fixtures/expertCriterionFixture');

// Entirely artificial ADC supports; no acquisition, files, trained weights or
// model outputs are involved. A consistent support is never an admission grant.
function device(source_type = 'capture_replay') {
  return { source_type, source_ref: 'artificial/device/session', signal_epoch_id: 'artificial/epoch/0',
    clock_id: 'artificial/clock', channel_ref: 'A0', execution_id: 'artificial-execution',
    ticks_per_second: 1000, grid_origin_tick: 0, nominal_sampling_rate_hz: 200,
    channel: { channel_id: 'A0', name: 'A0', lead: 'unknown', unit: 'ADC_count', calibration_ref: null },
    timebase: { clock_id: 'artificial/clock', ticks_per_second: 1000, grid_origin_tick: 0,
      uniform_period_ticks: null, resolution_ticks: 1, timestamp_origin: 'source_observed' } };
}
function support(source = device()) {
  const values = Array.from({ length: 2000 }, (_, index) => 500 + index % 20);
  return { ...structuredClone(source), identity: { source_type: source.source_type, source_id: source.source_ref },
    start_tick: 0, end_tick: 10000, decision_time: 10000,
    window_policy: { duration_ticks: 10000, stride_ticks: 10000, ticks_per_second: 1000, grid_origin_tick: 0,
      clock_id: source.clock_id, signal_epoch_id: source.signal_epoch_id },
    preparation_ref: null, representation_ref: null, availability: 'ready', technical_quality: { status: 'pass' }, continuity_events: [],
    raw_sample_count: values.length, prepared_sample_count: values.length, X: [...values],
    samples: { values, time_ticks: values.map((_, i) => i * 5), source_indices: values.map((_, i) => i) } };
}
const codes = result => result.blockers.map(item => item.code);
test('null source explicitly awaits selection without a prediction', () => {
  const value = inspectSourceReadiness(null);
  assert.equal(value.status, 'no_source'); assert.deepEqual(codes(value), ['source_missing']); assert.equal(value.inference_executed, false);
});
test('MIT-BIH metadata uses the unchanged authority/scope and does not check model readiness', () => {
  const value = inspectSourceReadiness(F.scope(), { accessReader: F.access });
  assert.equal(value.source_compatible, true); assert.equal(value.model_readiness, 'not_checked');
  assert.equal(value.inference_executed, false); assert.equal(value.context_seconds, 10); assert.equal(value.stride_seconds, 10);
  assert.equal(Object.hasOwn(value, 'policy_id'), false);
});
test('reserved, revoked, wrong channel or incomplete MIT-BIH are not admitted', () => {
  for (const scope of [F.scope({ channel_ref: 'V1' }), F.scope({ end_tick: 100 }), F.scope({ record_id: '999' })]) {
    assert.equal(inspectSourceReadiness(scope, { accessReader: F.access }).source_compatible, false);
  }
  for (const access of [null, { authorized: false }, (() => { const a = F.access(); a.ctx.catalog.records[0].split = 'test'; return a; })()]) {
    assert.equal(inspectSourceReadiness(F.scope(), { accessReader: () => access }).source_compatible, false);
  }
});
test('conflicting optional clock/nominal metadata cannot claim MIT-BIH compatibility', () => {
  assert.equal(inspectSourceReadiness(F.scope({ nominal_sampling_rate_hz: 200 }), { accessReader: F.access }).source_compatible, false);
  assert.equal(inspectSourceReadiness(F.scope({ timebase: device().timebase }), { accessReader: F.access }).source_compatible, false);
});
for (const kind of ['capture_replay', 'live']) test(`${kind} names all physical blockers without a policy, vote or authority read`, () => {
  const result = inspectSourceReadiness(device(kind), { accessReader: () => { throw Error('must not read authority'); } });
  assert.equal(result.source_compatible, false);
  assert.deepEqual(codes(result), ['adc_calibration_unverified', 'lead_unverified', 'polarity_unverified', 'device_sampling_unverified', 'expert_domain_policy_missing']);
  assert.equal(Object.hasOwn(result, 'policy_id'), false); assert.equal(Object.hasOwn(result, 'decision'), false);
});
test('client calibration reference or a renamed MLII/mV channel never grants a device policy', () => {
  const source = device(); source.channel = { channel_id: 'A0', name: 'MLII', lead: 'MLII', unit: 'mV', calibration_ref: 'invented-proof' };
  const result = inspectSourceReadiness(source);
  assert.equal(result.source_compatible, false); assert.ok(codes(result).includes('device_unit_unsupported')); assert.ok(codes(result).includes('expert_domain_policy_missing'));
});
test('missing identity, original clock and unsupported declared sample rate are explicit', () => {
  const source = device(); delete source.clock_id; source.nominal_sampling_rate_hz = 360; source.timebase.timestamp_origin = 'arrival';
  assert.ok(codes(inspectSourceReadiness(source)).includes('identity_missing'));
  assert.ok(codes(inspectSourceReadiness(source)).includes('original_clock_unverified'));
  assert.ok(codes(inspectSourceReadiness(source)).includes('device_nominal_rate_unsupported'));
});
test('strict bounded metadata rejects raw arrays, subject fields and self-authorizing fields', () => {
  for (const extra of [{ X: [512] }, { subject_id: 'a-person' }, { policy_id: 'MITBIH' }, { approved: true }]) {
    assert.throws(() => inspectSourceReadiness({ ...device(), ...extra }), { code: 'expert_source_descriptor_invalid' });
  }
  for (const source of [{ ...device(), channel: { ...device().channel, approved: true } }, { ...device(), source_ref: 'a'.repeat(513) },
    { ...device(), start_tick: {} }, { ...device(), nominal_sampling_rate_hz: Infinity }]) {
    assert.throws(() => inspectSourceReadiness(source), { code: 'expert_source_descriptor_invalid' });
  }
});
test('unknown source never inherits device or MIT-BIH capabilities', () => {
  assert.deepEqual(codes(inspectSourceReadiness({ source_type: 'synthetic' })), ['source_kind_unsupported']);
});
test('consistent 200 Hz synthetic original support remains unvalidated and cannot reach a model', () => {
  const source = device(), window = support(source), before = JSON.stringify(window), value = inspectDeviceWindow(window, source);
  assert.equal(value.technical_support, 'consistent_unvalidated'); assert.deepEqual(value.errors, []);
  assert.equal(value.observed_sampling.observed_rate_hz, 200); assert.equal(value.observed_sampling.physical_conversion_rate_verified, false);
  assert.equal(value.model_input, null); assert.equal(value.transformation, 'none'); assert.equal(value.inference_executed, false);
  assert.equal(value.source_readiness.source_compatible, false); assert.equal(JSON.stringify(window), before);
});
for (const field of ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id']) test(`window rejects changed ${field}`, () => {
  const source = device(), window = support(source); window[field] += '/changed';
  assert.ok(inspectDeviceWindow(window, source).errors.includes('source_identity_mismatch'));
});
for (const [name, mutate, code] of [
  ['clock origin', w => { w.timebase.timestamp_origin = 'arrival'; }, 'device_clock_mismatch'],
  ['channel unit', w => { w.channel.unit = 'mV'; }, 'device_channel_mismatch'],
  ['channel lead', w => { w.channel.lead = 'MLII'; }, 'device_channel_mismatch'],
  ['5 second interval', w => { w.end_tick = 5000; }, 'device_temporal_support_invalid'],
  ['5 second stride', w => { w.window_policy.stride_ticks = 5000; }, 'device_temporal_support_invalid'],
  ['seek alignment', w => { w.start_tick = 500; w.end_tick = 10500; }, 'device_temporal_support_invalid'],
  ['visual filter', w => { w.representation_ref = 'visual-bandpass'; }, 'device_requires_original_samples'],
  ['discontinuity', w => { w.continuity_events = [{ kind: 'gap' }]; }, 'device_continuity_or_quality_failed'],
  ['empty', w => { w.samples.values = []; }, 'device_sample_support_incomplete'],
  ['missing indices', w => { w.samples.source_indices = null; }, 'device_sample_support_incomplete'],
  ['invalid extreme ADC', w => { w.samples.values[20] = w.X[20] = 4096; }, 'device_adc_values_invalid'],
  ['saturation', w => { w.samples.values[20] = w.X[20] = 1023; }, 'device_adc_rail_detected'],
  ['lower rail', w => { w.samples.values[20] = w.X[20] = 0; }, 'device_adc_rail_detected'],
  ['altered analytical amplitude', w => { w.X[20] += 1; }, 'device_adc_values_invalid'],
  ['clock reversal', w => { w.samples.time_ticks[20] = 0; }, 'device_gap_or_clock_reset'],
  ['gap', w => { w.samples.time_ticks[20] += 21; }, 'device_gap_or_clock_reset'],
  ['missing sample index', w => { w.samples.source_indices[20] += 1; }, 'device_original_indices_invalid'],
  ['missing beginning', w => { w.samples.time_ticks[0] = 25; }, 'device_edge_support_incomplete'],
  ['EOF incomplete tail', w => { w.samples.time_ticks[1999] = 9970; }, 'device_edge_support_incomplete'],
  ['flat signal', w => { w.samples.values.fill(512); w.X.fill(512); }, 'device_constant_signal'],
]) test(`device window rejects ${name}`, () => {
  const source = device(), window = support(source); mutate(window);
  const result = inspectDeviceWindow(window, source); assert.ok(result.errors.includes(code), JSON.stringify(result.errors));
  assert.equal(result.technical_support, 'rejected'); assert.equal(result.model_input, null); assert.equal(result.inference_executed, false);
});
test('technical timing reports observed cadence rather than forcing nominal 200 Hz', () => {
  const source = device(), window = support(source);
  for (const key of ['values', 'source_indices', 'time_ticks']) window.samples[key] = window.samples[key].filter((_, i) => i % 2 === 0);
  window.samples.source_indices = window.samples.values.map((_, i) => i); window.X = [...window.samples.values];
  window.raw_sample_count = window.prepared_sample_count = window.X.length;
  const result = inspectDeviceWindow(window, source); assert.equal(result.observed_sampling.observed_rate_hz, 100);
  assert.equal(result.source_readiness.source_compatible, false); assert.equal(result.model_input, null);
});

function producerDescriptor(window) {
  return { source_type: window.identity.source_type, source_ref: window.source_ref,
    signal_epoch_id: window.signal_epoch_id, clock_id: window.clock_id, channel_ref: window.channel_ref,
    execution_id: window.execution_id, ticks_per_second: window.timebase.ticks_per_second,
    grid_origin_tick: window.timebase.grid_origin_tick, channel: window.channel, timebase: window.timebase,
    nominal_sampling_rate_hz: 200 };
}
const artificialRows = count => Array.from({ length: count }, (_, index) => ({ value: 450 + index % 17,
  sample_index: index, time_ms: index * 5, source: 'A0', lead: 'unknown', acquisition_sampling_rate_hz: 200 }));
const artificialMessage = rows => JSON.parse(JSON.stringify({ type: 'ecg_batch', device_id: 'FABRICATED-ADMISSION',
  session_id: 'FIXTURE-ONLY', samples: rows }));
const artificialCsv = rows => 'value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n' + rows.map(row =>
  `${row.value},${row.time_ms},${row.sample_index},${row.source},${row.lead},${row.acquisition_sampling_rate_hz}`).join('\n');

test('production live ingestion creates real 10/10 envelopes from artificial JSON, independent of canvas retention', async () => {
  const { createEcgIngestion } = await import('../../frontend/src/lib/ecgIngestion.js');
  const bufferRef = { current: [] }, windows = [], rows = artificialRows(4001);
  const ingress = createEcgIngestion({ sourceType: 'live', sourceId: 'FIXTURE-LIVE-ADMISSION',
    bufferRef, visualCapacity: 3, onWindow: window => windows.push(window) });
  ingress.ingestMessage(artificialMessage(rows.slice(0, 2000)));
  assert.equal(windows.length, 0, 'last observed timestamp 9995 does not prove the complete ten seconds');
  for (let i = 2000; i < rows.length; i += 32) ingress.ingestMessage(artificialMessage(rows.slice(i, i + 32)));
  assert.equal(windows.length, 2); assert.equal(bufferRef.current.length, 3);
  assert.deepEqual(windows.map(window => [window.start_tick, window.end_tick]), [[0, 10000], [10000, 20000]]);
  for (const window of windows) {
    const result = inspectDeviceWindow(window, producerDescriptor(window));
    assert.equal(result.technical_support, 'consistent_unvalidated', JSON.stringify(result.errors));
    assert.equal(window.samples.values.length, 2000); assert.equal(result.observed_sampling.observed_rate_hz, 200);
    assert.equal(result.model_input, null); assert.equal(result.source_readiness.source_compatible, false);
  }
});

test('production CSV EOF preserves completed windows and rejects the incomplete tail without fabricated ticks', async () => {
  const { createEcgIngestion } = await import('../../frontend/src/lib/ecgIngestion.js');
  const { parseEcgCsv } = await import('../../frontend/src/lib/ecgCsv.js');
  const windows = [], input = parseEcgCsv(artificialCsv(artificialRows(4010)));
  const ingress = createEcgIngestion({ visualCapacity: 3, onWindow: window => windows.push(window) });
  ingress.loadReplay(input, { sourceId: 'FIXTURE-CSV-ADMISSION', artifactHash: 'a'.repeat(64) });
  ingress.deliverReplayThrough(input.samples.length);
  const retained = windows.map(window => JSON.stringify(window));
  assert.equal(windows.length, 2);
  const eof = ingress.finishReplay();
  assert.equal(eof.windows.length, 1); assert.equal(windows.length, 3);
  assert.equal(eof.state.data_complete_until_tick, 20045);
  assert.deepEqual(windows.slice(0, 2).map(window => JSON.stringify(window)), retained, 'EOF does not cancel or rewrite complete queued envelopes');
  for (const window of windows.slice(0, 2)) {
    const result = inspectDeviceWindow(window, producerDescriptor(window));
    assert.equal(result.technical_support, 'consistent_unvalidated', JSON.stringify(result.errors));
    assert.equal(result.inference_executed, false); assert.equal(result.model_input, null);
  }
  const tail = windows.at(-1), denied = inspectDeviceWindow(tail, producerDescriptor(tail));
  assert.equal(tail.identity.source_type, 'capture_replay'); assert.equal(tail.raw_sample_count, 10);
  assert.equal(tail.decision_time, null); assert.equal(denied.technical_support, 'rejected');
  assert.ok(denied.errors.includes('device_temporal_support_invalid'));
  assert.equal(ingress.finishReplay().windows.length, 0, 'EOF is idempotent');
});

test('original ingestion discontinuity reaches the inspector as a rejected window, never repaired by rendering', async () => {
  const { createEcgIngestion } = await import('../../frontend/src/lib/ecgIngestion.js');
  const ingress = createEcgIngestion({ sourceId: 'FIXTURE-GAP-ADMISSION', visualCapacity: 3 });
  const rows = artificialRows(2001).filter(row => row.sample_index < 300 || row.sample_index > 310);
  const { windows } = ingress.ingestMessage(artificialMessage(rows));
  assert.equal(windows.length, 1); assert.equal(windows[0].availability, 'not_ready');
  assert.ok(windows[0].continuity_events.length > 0);
  const rejected = inspectDeviceWindow(windows[0], producerDescriptor(windows[0]));
  assert.equal(rejected.technical_support, 'rejected'); assert.ok(rejected.errors.includes('device_continuity_or_quality_failed'));
  assert.equal(rejected.inference_executed, false); assert.equal(rejected.model_input, null);
});
