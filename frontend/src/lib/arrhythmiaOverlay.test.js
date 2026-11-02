import test from 'node:test';
import assert from 'node:assert/strict';
import { arrhythmiaContextKey, arrhythmiaEntryKey, selectArrhythmiaOverlays,
  projectArrhythmiaOverlays, projectSignalArrhythmiaOverlays } from './arrhythmiaOverlay.js';
import { OWN_V3_ID } from './ownV3Contract.js';

// Manufactured presentation fixtures, shaped like inferenceClient's ACCEPTED
// entries. No real signal, model load, prediction or evaluation occurs here.
const model = Object.freeze({ id: OWN_V3_ID, version: 'manufactured-v3', kind: 'own_experimental',
  hash: 'a'.repeat(64), decision_policy_id: 'manufactured-policy', decision_policy_sha256: 'b'.repeat(64),
  service_revision: 'manufactured-service', preparation_sha256: 'c'.repeat(64),
  manifest_sha256: 'd'.repeat(64), ensemble_sha256: 'a'.repeat(64) });
const policy = Object.fromEntries(Object.entries(model).filter(([key]) =>
  !['id', 'version', 'kind', 'hash'].includes(key)));
const context = Object.freeze({ source_ref: 'manufactured-source', signal_epoch_id: 'epoch-0',
  clock_id: 'original-clock', channel_ref: 'MLII', execution_id: 'execution-0', ticks_per_second: 360,
  window_policy_ref: 'manufactured-window-policy', temporal_policy_ref: 'manufactured-temporal-policy' });
function accepted({ ticks = 360, start = 10, end = 20, predicted = 'AFIB', expected = 'N' } = {}) {
  const { ticks_per_second: _rate, ...bindingContext } = context;
  const binding = { ...bindingContext, window_id: `manufactured-window-${start}`, start_tick: start * ticks, end_tick: end * ticks };
  return { binding, window: { ...binding, ticks_per_second: ticks, availability: 'ready', reason_code: null },
    model_id: model.id, model_version: model.version, model_hash: model.hash, ...policy,
    session_id: 'manufactured-session-0', generation: 5,
    expected: { expected_label: expected, eligible: true, reason: null },
    result: { status: 'available', predicted_class: predicted, scores: [0.70, 0.30], result_kind: 'model',
      result_id: `manufactured-result-${start}`, source_ref: binding.source_ref, signal_epoch_id: binding.signal_epoch_id,
      clock_id: binding.clock_id, channel_ref: binding.channel_ref, execution_id: binding.execution_id,
      window_ref: binding.window_id, interval: { start_tick: binding.start_tick, end_tick: binding.end_tick, ticks_per_second: ticks },
      model_ref: `${model.id}/${model.version}/sha256:${model.hash}`, session_id: 'manufactured-session-0', ...policy } };
}
const select = (results, overrides = {}) => selectArrhythmiaOverlays({ results, context, model, ...overrides });
const viewport = Object.freeze({ startMs: 14000, endMs: 22000, signalStartMs: 14000, signalEndMs: 22000, x: 60, width: 800 });
function deepFreeze(value) {
  if (value && typeof value === 'object') { Object.values(value).forEach(deepFreeze); Object.freeze(value); }
  return value;
}

test('AFIB score 0.30 remains AFIB even with N score 0.70 and reference N; source evidence is unchanged', () => {
  const entry = deepFreeze(accepted()), before = JSON.stringify(entry);
  const overlay = select([entry]);
  assert.equal(overlay.intervals.length, 1);
  assert.deepEqual(overlay.intervals[0], { key: arrhythmiaEntryKey(entry), entry, label: 'Posible AFIB',
    startTick: 3600, endTick: 7200, ticksPerSecond: 360, startMs: 10000, endMs: 20000 });
  assert.equal(overlay.entries[0].located, true);
  assert.equal(overlay.entries[0].reason, null);
  assert.equal(JSON.stringify(entry), before);
});

test('reference AFIB cannot recolor a prediction N, nor can missing or unavailable results create AFIB', () => {
  const n = accepted({ predicted: 'N', expected: 'AFIB' });
  assert.equal(select([n]).entries[0].reasonCode, 'not_afib');
  assert.deepEqual(select([n]).intervals, []);
  assert.deepEqual(select([]).intervals, []);
  for (const status of ['pending', 'unavailable', undefined]) {
    const entry = accepted(); entry.result.status = status;
    const view = select([entry]);
    assert.deepEqual(view.intervals, []);
    assert.equal(view.entries[0].reasonCode, 'not_available');
  }
});

test('technical simulator, fabricated FCN and artificial-source outputs are not real-model detections', () => {
  for (const kind of ['fixture', 'fixture_fcn']) {
    const view = select([accepted()], { model: { ...model, kind } });
    assert.deepEqual(view.intervals, []);
    assert.equal(view.entries[0].reasonCode, 'artificial');
  }
  const fabricated = accepted(); fabricated.result.result_kind = 'artificial_fcn';
  assert.equal(select([fabricated]).entries[0].reasonCode, 'artificial');
  assert.equal(select([accepted()], { artificial: true }).entries[0].reasonCode, 'artificial');
});

for (const ticks of [360, 1000]) test(`original ${ticks} ticks/s maps [10,20) s to [14,20) s, independent of derived360Hz`, () => {
  const entry = accepted({ ticks });
  const { intervals } = select([entry], { context: { ...context, ticks_per_second: ticks } });
  const [projected] = projectArrhythmiaOverlays(intervals, viewport);
  assert.equal(projected.visibleStartMs, 14000);
  assert.equal(projected.visibleEndMs, 20000);
  assert.equal(projected.startMs, 10000);
  assert.equal(projected.endMs, 20000);
  assert.equal(projected.startTick, ticks * 10);
  assert.equal(projected.x, 60);
  assert.equal(projected.width, 600);
  assert.equal(projected.continuesLeft, true);
  assert.equal(projected.continuesRight, false);
});

test('clipping intersects actual signal support and reports clipped boundaries without fabricating samples', () => {
  const { intervals } = select([accepted()]);
  const [part] = projectArrhythmiaOverlays(intervals, { ...viewport, signalStartMs: 14500, signalEndMs: 18500 });
  assert.equal(part.visibleStartMs, 14500);
  assert.equal(part.visibleEndMs, 18500);
  assert.equal(part.x, 110);
  assert.equal(part.width, 400);
  assert.equal(part.continuesLeft, true);
  assert.equal(part.continuesRight, true);
  for (const signal of [undefined, { signalStartMs: undefined, signalEndMs: undefined }, { signalStartMs: 0, signalEndMs: 0 }]) {
    assert.deepEqual(projectArrhythmiaOverlays(intervals, signal ? { ...viewport, ...signal } : {}), []);
  }
});

test('late evidence outside the visible signal remains in the history projection without being moved to now', () => {
  const entry = accepted(), selected = select([entry]);
  const advanced = { ...viewport, startMs: 30000, endMs: 38000, signalStartMs: 30000, signalEndMs: 38000 };
  assert.deepEqual(projectArrhythmiaOverlays(selected.intervals, advanced), []);
  assert.equal(selected.entries[0].entry, entry);
  assert.equal(selected.intervals[0].endMs, 20000);
});

test('contiguous windows stay separate and half-open boundary never produces a touching rectangle', () => {
  const { intervals } = select([accepted({ start: 0, end: 10 }), accepted()]);
  const visible = projectArrhythmiaOverlays(intervals, { startMs: 0, endMs: 20000, signalStartMs: 0, signalEndMs: 20000, x: 0, width: 1000 });
  assert.equal(visible.length, 2);
  assert.equal(visible[0].x + visible[0].width, visible[1].x);
  assert.deepEqual(visible.map(item => item.width), [500, 500]);
  assert.equal(projectArrhythmiaOverlays(intervals, { ...viewport, startMs: 10000 }).length, 1);
  assert.deepEqual(projectArrhythmiaOverlays(intervals, { ...viewport, startMs: 20000 }), []);
});

test('same numeric times in another source, epoch, channel, clock or execution never inherit a mark', () => {
  for (const field of ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id']) {
    const view = select([accepted()], { context: { ...context, [field]: `another-${field}` } });
    assert.deepEqual(view.intervals, [], field);
    assert.equal(view.entries[0].reasonCode, 'context_mismatch', field);
  }
  assert.equal(select([accepted()], { context: { ...context, ticks_per_second: 1000 } }).entries[0].reasonCode, 'context_mismatch');
});

test('missing context metadata retains an identified reason, not an approximate position', () => {
  for (const field of ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id']) {
    const current = { ...context }; delete current[field];
    const view = select([accepted()], { context: current });
    assert.deepEqual(view.intervals, []);
    assert.equal(view.entries[0].reasonCode, 'missing_metadata');
    assert.match(view.entries[0].reason, /No se puede situar/);
  }
  assert.equal(select([accepted()], { model: null }).entries[0].reasonCode, 'missing_metadata');
});

test('selected model version, hash and policy are bound; unavailable service does not invalidate retained evidence', () => {
  for (const key of ['id', 'version', 'hash']) {
    assert.equal(select([accepted()], { model: { ...model, [key]: 'another' } }).entries[0].reasonCode, 'model_mismatch');
  }
  for (const key of Object.keys(policy)) {
    assert.equal(select([accepted()], { model: { ...model, [key]: 'another' } }).entries[0].reasonCode, 'policy_mismatch');
  }
  for (const key of ['temporal_policy_ref', 'window_policy_ref']) {
    assert.equal(select([accepted()], { context: { ...context, [key]: 'another' } }).entries[0].reasonCode, 'policy_mismatch');
  }
  assert.equal(select([accepted()], { model: { ...model, loaded: false, available: false } }).intervals.length, 1);
});

test('older accepted model identities in execution evidence remain usable without weakening model comparison', () => {
  const entry = accepted(); entry.result.execution_evidence = { ...policy };
  for (const key of Object.keys(policy)) { delete entry[key]; delete entry.result[key]; }
  assert.equal(select([entry]).intervals.length, 1);
  entry.result.execution_evidence.manifest_sha256 = 'another-manifest';
  assert.equal(select([entry]).entries[0].reasonCode, 'policy_mismatch');
});

test('accepted result bindings and original tick bounds must match their own window', () => {
  const mutations = [entry => entry.binding.source_ref = 'another', entry => entry.result.channel_ref = 'another',
    entry => entry.result.interval.start_tick++, entry => entry.result.interval.ticks_per_second = 1000,
    entry => entry.result.window_ref = 'another', entry => entry.result.model_ref = 'another',
    entry => entry.binding.window_policy_ref = 'another'];
  for (const mutate of mutations) {
    const entry = accepted(); mutate(entry);
    assert.equal(select([entry]).entries[0].reasonCode, 'binding_mismatch');
  }
  for (const bounds of [{ start_tick: NaN }, { end_tick: 3600 }, { start_tick: 0.5 }, { ticks_per_second: 0 }]) {
    const entry = accepted(); Object.assign(entry.window, bounds);
    assert.equal(select([entry]).entries[0].reasonCode, 'invalid_interval');
  }
});

test('STOP, pause and EOF keep current accepted evidence without requiring ACTIVE session or matching generation', () => {
  const results = [accepted()];
  for (const state of [
    { generation: 5, v3Session: { status: 'ACTIVE', session: { session_id: 'manufactured-session-0' } } },
    { generation: 6, v3Session: { status: 'STOPPED', session: null } },
    { generation: 7, v3Session: { status: 'FINISHED', session: null } }
  ]) {
    assert.equal(selectArrhythmiaOverlays({ ...state, results, context, model, session: state.v3Session.session }).intervals.length, 1);
  }
  const different = select(results, { session: { session_id: 'manufactured-session-1' } });
  assert.deepEqual(different.intervals, []);
  assert.equal(different.entries[0].reasonCode, 'session_mismatch');
  const reset = selectArrhythmiaOverlays({ results: [], previousResults: results, context, model });
  assert.deepEqual(reset.entries, []);
  assert.deepEqual(reset.intervals, []);
});

test('duplicate deliveries deduplicate by full window identity, retaining separate session provenance', () => {
  const first = accepted(), duplicate = structuredClone(first); duplicate.result.result_id = 'other-delivery-id';
  const view = select([first, duplicate]);
  assert.equal(view.entries.length, 1);
  assert.equal(view.intervals.length, 1);
  const anotherSession = structuredClone(first);
  anotherSession.session_id = anotherSession.result.session_id = 'manufactured-session-1';
  assert.notEqual(arrhythmiaEntryKey(first), arrhythmiaEntryKey(anotherSession));
  assert.equal(select([first, anotherSession]).intervals.length, 2);
});

test('resizing changes only projection and frozen original-time viewport stays tied to its samples', () => {
  const intervals = deepFreeze(select([accepted()]).intervals);
  const before = JSON.stringify(intervals), original = projectArrhythmiaOverlays(intervals, viewport);
  const resized = projectArrhythmiaOverlays(intervals, { ...viewport, width: viewport.width * 2 });
  assert.equal(resized[0].width, original[0].width * 2);
  assert.equal(resized[0].visibleStartMs, original[0].visibleStartMs);
  assert.equal(resized[0].visibleEndMs, original[0].visibleEndMs);
  assert.deepEqual(projectArrhythmiaOverlays(intervals, { ...viewport, latestReceivedMs: 90000, replaySpeed: 2 }), original);
  assert.equal(JSON.stringify(intervals), before);
});

test('frozen context key includes signal and model policies but is independent of session/availability bookkeeping', () => {
  const selected = select([accepted()]);
  assert.equal(selected.contextKey, arrhythmiaContextKey(context, model));
  assert.equal(selected.contextKey, arrhythmiaContextKey({ ...context, generation: 10, session_id: 'another' }, { ...model, loaded: false }));
  for (const key of Object.keys(context)) assert.notEqual(selected.contextKey, arrhythmiaContextKey({ ...context, [key]: 'another' }, model));
  for (const key of Object.keys(model)) assert.notEqual(selected.contextKey, arrhythmiaContextKey(context, { ...model, [key]: 'another' }));
});

function displaySamples({ offset = 0, count = 2401, ticks = 1000 } = {}) {
  return Array.from({ length: count }, (_, index) => {
    const sourceMs = 10000 + index * 5;
    return { value: 500, time_ms: sourceMs + offset, source_time_ms: sourceMs,
      ...(ticks === 1000 ? { time_ticks: sourceMs } : {}), time_source: 'recorded', mode: 'replay',
      acquisition_sampling_rate_hz: 200, sample_index: index, device_id: 'manufactured-source', session_id: 'epoch-0' };
  });
}
function signalProjection(samples, overrides = {}) {
  const intervals = select([accepted({ ticks: 1000 })], { context: { ...context, ticks_per_second: 1000 } }).intervals;
  return projectSignalArrhythmiaOverlays(intervals, { ...viewport, samples, ...overrides });
}

test('signal projection uses verified original→display offset while preserving all original window bounds', () => {
  const native = signalProjection(displaySamples());
  const shifted = signalProjection(displaySamples({ offset: 5000 }), { startMs: 19000, endMs: 27000 });
  assert.equal(native.length, 1);
  assert.equal(shifted.length, 1);
  for (const key of ['startMs', 'endMs', 'startTick', 'endTick', 'visibleStartMs', 'visibleEndMs', 'x', 'width'])
    assert.equal(shifted[0][key], native[0][key], key);
  assert.equal(shifted[0].displayStartMs, 19000);
  assert.equal(shifted[0].displayEndMs, 25000);
  assert.equal(shifted[0].visibleStartMs, 14000);
  assert.equal(shifted[0].visibleEndMs, 20000);
});

test('finite-signal runs split at missing values and original timestamp disagreements, never painting unsupported spans', () => {
  for (const invalidate of [sample => sample.value = NaN, sample => sample.source_time_ms++,
    sample => sample.time_ticks = NaN, sample => sample.time_source = 'adjusted']) {
    const samples = displaySamples(); invalidate(samples[1000]); // original 15 s
    const pieces = signalProjection(samples);
    assert.equal(pieces.length, 2);
    assert.equal(pieces[0].visibleEndMs, 14995);
    assert.equal(pieces[1].visibleStartMs, 15005);
    assert.ok(pieces[0].x + pieces[0].width < pieces[1].x);
    assert.notEqual(pieces[0].fragmentKey, pieces[1].fragmentKey);
  }
});

test('the same gaps and dropped indexes that break the trace also break the candidate background', () => {
  for (const variant of ['index', 'gap', 'identity', 'offset']) {
    const samples = displaySamples();
    if (variant === 'index') samples[1000].sample_index += 5;
    if (variant === 'gap') samples.splice(1000, 40);
    if (variant === 'identity') samples[1000].session_id = 'another-epoch';
    if (variant === 'offset') for (const sample of samples.slice(1000)) sample.time_ms += 100;
    const pieces = signalProjection(samples);
    assert.ok(pieces.length >= 2, variant);
    assert.ok(pieces[0].x + pieces[0].width < pieces[1].x, variant);
  }
});

test('generated/unverified replay clocks and absent source-time evidence cannot be guessed from display time', () => {
  for (const timeSource of ['generated', 'unverified', undefined]) {
    const samples = displaySamples().map(({ source_time_ms: _source, time_ticks: _tick, ...sample }) => ({ ...sample, time_source: timeSource }));
    assert.deepEqual(signalProjection(samples), [], String(timeSource));
  }
  const recorded = displaySamples().map(({ source_time_ms: _source, time_ticks: _tick, ...sample }) => sample);
  assert.equal(signalProjection(recorded).length, 1);
  const live = recorded.map(({ time_source: _clock, ...sample }) => ({ ...sample, mode: 'live' }));
  assert.equal(signalProjection(live).length, 1);
});

test('frozen sample slice, emptied buffer and isolated samples cannot gain rectangles from later data', () => {
  const samples = displaySamples();
  assert.deepEqual(signalProjection(samples, { startIndex: 0, endIndex: 1 }), []);
  assert.deepEqual(signalProjection([], { startIndex: 0, endIndex: 0 }), []);
  const first = signalProjection(samples, { endIndex: 1000 });
  assert.equal(first[0].visibleEndMs, 14995);
  assert.equal(first[0].continuesRight, true);
  const snapshot = structuredClone(samples.slice(0, 1000));
  samples.push(...displaySamples({ offset: 20000 }));
  const frozen = signalProjection(snapshot);
  assert.deepEqual(frozen, first);
});
