import test from 'node:test';
import assert from 'node:assert/strict';
import { createPulseEvidenceTracker } from './pulseEvidence.js';
import { createEcgIngestion } from './ecgIngestion.js';
import { resolveObservationPulse, OBSERVATION_SCHEMA } from './signalObservation.js';
import { estimateExperimentalPulse } from './ecgPulse.js';

const rows = (n, offset = 0) => Array.from({ length: n }, (_, j) => {
  const i = j + offset;
  return { source: 'A0', unit: 'ADC_count', device_id: 'artificial', session_id: 'fixture',
    sample_index: i, time_ms: i * 5, acquisition_sampling_rate_hz: 200,
    value: 500 + 200 * Math.exp(-(((i % 160 - 60) / 4) ** 2)) };
});
const make = () => createEcgIngestion({ sourceType: 'capture_replay', sourceId: 'fixed-artificial', visualCapacity: 3 });
const estimate = i => resolveObservationPulse(i.observation.getState(), { hasRaw: true, estimate: estimateExperimentalPulse });

test('four independently timed events yield exactly three linked 800ms intervals and 75 with original RAW', () => {
  const ingress = make(), input = rows(590), copy = structuredClone(input);
  ingress.ingestRows(input);
  const p = estimate(ingress);
  assert.equal(p.pulseBpm, 75); assert.equal(p.events.length, 4);
  assert.equal(p.fcSupport.interval_ids.length, 3);
  assert.deepEqual(p.events.map(e => e.time_ms), [300, 1100, 1900, 2700]);
  assert.equal(p.fcSupport.start_time_ms, 300); assert.equal(p.fcSupport.end_time_ms, 2700);
  assert.equal(p.fcSupport.mean_rr_ms, 800); assert.equal(p.instantaneousBpm, 75);
  for (const [k, interval] of p.rrIntervals.entries()) {
    assert.equal(interval.start_event_id, p.events[k].event_id);
    assert.equal(interval.end_event_id, p.events[k + 1].event_id);
    assert.equal(interval.interval_ms, 800); assert.equal(interval.revision, p.revision);
  }
  for (const e of p.events) {
    assert.equal(e.value, input[e.sample_index].value);
    assert.equal(e.t_event, input[e.sample_index].time_ms);
    assert.equal(e.status, 'algorithm_accepted'); assert.equal(e.finality, 'provisional');
    assert.equal(e.fiducial_kind, 'historical_positive_maximum');
    assert.ok(e.available_time_ms >= e.t_event);
  }
  assert.deepEqual(input, copy);
});

test('batch grouping, visual eviction and visual clearing cannot change evidence IDs, support or FC', () => {
  const input = rows(1600); let reference;
  for (const size of [1, 10, 32, input.length]) {
    const ingress = make();
    for (let i = 0; i < input.length; i += size) ingress.ingestRows(input.slice(i, i + size));
    const p = estimate(ingress);
    const semantic = { events: p.events, intervals: p.rrIntervals, support: p.fcSupport, bpm: p.pulseBpm };
    if (!reference) reference = semantic; else assert.deepEqual(semantic, reference);
    ingress.observation.clearVisual();
    assert.equal(estimate(ingress), p, 'same revision returns same immutable evidence snapshot');
  }
});

test('window reanalysis is explicit, previously published snapshots are never mutated', () => {
  const ingress = make(); ingress.ingestRows(rows(1600)); const before = estimate(ingress);
  const copy = structuredClone(before);
  const artifact = rows(1, 1600); artifact[0].value = 1023;
  ingress.ingestRows(artifact); const after = estimate(ingress);
  assert.equal(after.pulseBpm, null); assert.equal(after.events.length, 0);
  assert.ok(after.diagnostics.events.some(e => e.status === 'rejected' && e.previous_revision === before.revision));
  assert.deepEqual(before, copy);
});

test('source changes and actual gaps cannot join intervals or preserve old support', () => {
  const ingress = make(); ingress.ingestRows(rows(1600)); const old = estimate(ingress);
  ingress.ingestRows(rows(1, 1800)); const gap = estimate(ingress);
  assert.equal(gap.pulseBpm, null); assert.deepEqual(gap.fcSupport.interval_ids, []);
  ingress.ingestRows(rows(600).map(r => ({ ...r, session_id: 'other' })));
  const next = estimate(ingress);
  assert.equal(next.pulseBpm, 75);
  assert.ok(next.events.every(e => !old.events.some(a => a.event_id === e.event_id)));
});

test('three-interval mean is separately traceable from last interval and instantaneous rate', () => {
  const tracker = createPulseEvidenceTracker();
  const times = [0, 600, 1400, 2400];
  const peaks = times.map((time_ms, sample_index) => ({ time_ms, sample_index, value: 700 }));
  const rrIntervals = times.slice(1).map((t, j) => ({ start_sample_index: j, end_sample_index: j + 1,
    start_time_ms: times[j], end_time_ms: t, interval_ms: t - times[j], accepted: true }));
  const result = tracker.update({ pulseBpm: 75, intervalsUsed: 3, peaks, rrIntervals },
    { sourceKey: 'artificial', segmentId: 0, revision: 1, lastTime: 2600, firstTime: 0 });
  assert.equal(result.latestIntervalMs, 1000); assert.equal(result.instantaneousBpm, 60);
  assert.equal(result.pulseBpm, 75); assert.equal(result.fcSupport.mean_rr_ms, 800);
});

test('inconsistent aggregate support fails visibly rather than showing unsupported FC', () => {
  const tracker = createPulseEvidenceTracker();
  const result = tracker.update({ pulseBpm: 75, intervalsUsed: 3, peaks: [], rrIntervals: [] },
    { sourceKey: 'artificial', segmentId: 0, revision: 1 });
  assert.equal(result.pulseBpm, null); assert.equal(result.integrationStatus, 'error');
  assert.equal(result.availability.state, 'integration_error');
  assert.equal(result.latestIntervalMs, null); assert.equal(result.instantaneousBpm, null);
});

test('revision and withdrawn-event diagnostics have bounded memory', () => {
  const tracker = createPulseEvidenceTracker(); let result;
  for (let revision = 0; revision < 500; revision++) result = tracker.update({ pulseBpm: null,
    peaks: [{ sample_index: revision, time_ms: revision * 5, value: 700 }], rrIntervals: [] },
  { sourceKey: 'artificial', segmentId: 0, revision, lastTime: revision * 5 + 100, firstTime: 0 });
  assert.equal(result.diagnostics.revisions.length, 16); assert.equal(result.diagnostics.events.length, 32);
  assert.equal(result.diagnostics.counters.snapshots, 500);
});

test('old HMR schema and stale snapshot are rejected, not hidden as absent signal', () => {
  const ingress = make(); ingress.ingestRows(rows(600)); const old = ingress.observation.getState();
  assert.equal(OBSERVATION_SCHEMA, 'signal_observation/2.0.0');
  const incompatible = resolveObservationPulse({ ...old, schema: 'signal_observation/1.0.0' },
    { hasRaw: true, estimate: () => assert.fail('old contract must not calculate') });
  assert.equal(incompatible.integrationStatus, 'error');
  ingress.ingestRows(rows(10, 600));
  const stale = resolveObservationPulse(old, { hasRaw: true, estimate: estimateExperimentalPulse });
  assert.equal(stale.integrationStatus, 'error'); assert.equal(stale.pulseBpm, null);
});

test('identical duplicate rows with explicit original epoch preserve FC; a conflict invalidates it', () => {
  const ingress = make();
  const original = r => ({ ...r, signal_epoch_id: 'original-fixture-epoch', clock_id: 'fixture-clock', grid_origin_tick: 0 });
  const input = rows(1600).map(original); ingress.ingestRows(input);
  const before = estimate(ingress), raw = structuredClone(ingress.observation.pulseBufferRef.current);
  ingress.ingestRows(input.slice(-32));
  assert.equal(estimate(ingress), before);
  assert.deepEqual(ingress.observation.pulseBufferRef.current, raw);
  assert.equal(ingress.observation.getState().duplicateRows, 32);
  ingress.ingestRows([{ ...input.at(-1), value: 800 }]);
  assert.equal(estimate(ingress).pulseBpm, null);
  assert.equal(estimate(ingress).integrationStatus, 'input_unavailable');
  ingress.ingestRows(rows(1, 1600).map(original));
  assert.equal(ingress.observation.pulseBufferRef.current.length, 1);
  assert.equal(estimate(ingress).pulseBpm, null);
});

test('regression without original epoch remains ambiguous and cannot bridge an observed restart', () => {
  const ingress = make(); const input = rows(1600); ingress.ingestRows(input);
  const before = estimate(ingress);
  ingress.ingestRows(input.slice(-32));
  const after = estimate(ingress);
  assert.equal(after.pulseBpm, null);
  assert.notEqual(ingress.observation.getState().sourceKey, before.events[0].source_key);
});
