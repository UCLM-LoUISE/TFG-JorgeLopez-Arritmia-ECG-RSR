import assert from 'node:assert/strict';
import test from 'node:test';
import { createFcVisualRetention, createFcSnapshot, resolveFcValidity, fcPresentationContext, isFcReplayGap,
  DEFAULT_FC_VISUAL_PERIOD_MS, FC_VISUAL_PERIODS } from './fcVisualRetention.js';
import { createPulseEvidenceTracker } from './pulseEvidence.js';
import { createEcgIngestion } from './ecgIngestion.js';
import { resolveObservationPulse } from './signalObservation.js';
import { estimateExperimentalPulse } from './ecgPulse.js';
import { heartRatePresentation } from './heartRatePresentation.js';

// All inputs here are labelled artificial technical fixtures. No classifier,
// recorded human signal, transport service or clinical performance is involved.
const WALL = 100000;
function input(value, revision = 1, overrides = {}) {
  const result = { contextKey: 'artificial-context', dataSourceMode: 'replay', referenceProfile: false,
    connection: { websocketConnected: true, mqttConnected: true },
    lastSample: { time_source: 'recorded', time_ms: revision * 100, value: 500 },
    monitorStats: { lastReceivedAt: new Date(WALL + revision).toISOString() },
    pulseEstimate: { pulseBpm: value, revision, quality: { sufficient: true } }, ...overrides };
  result.snapshot = createFcSnapshot(result);
  return result;
}
function clock() {
  let time = 0, wallOffset = WALL, sequence = 0;
  const timers = new Map(), callbacks = [], changes = [];
  const controller = createFcVisualRetention({ now: () => time, wallNow: () => time + wallOffset,
    setTimer(fn, delay) { const id = ++sequence; timers.set(id, { at: time + delay, fn }); callbacks.push(fn); return id; },
    clearTimer(id) { timers.delete(id); },
    onChange(snapshot) { changes.push({ at: time, snapshot }); } });
  return { controller, timers, callbacks, changes,
    get time() { return time; },
    advance(target) {
      assert.ok(target >= time);
      let turns = 0;
      while (true) {
        const next = [...timers.entries()].filter(([, t]) => t.at <= target).sort((a, b) => a[1].at - b[1].at)[0];
        if (!next) break;
        assert.ok(turns++ < 100, 'bounded timer processing');
        time = next[1].at; timers.delete(next[0]); next[1].fn();
      }
      time = target;
    },
    jump(target) { time = target; },
    setWallOffset(offset) { wallOffset = offset; }
  };
}

test('E3 default and alternative are exactly one second and half a second', () => {
  assert.equal(DEFAULT_FC_VISUAL_PERIOD_MS, 1000);
  assert.deepEqual(FC_VISUAL_PERIODS, [1000, 500]);
});

for (const period of [1000, 500]) test(`E3 ${period} ms: 118 → 120 → 117 → 119 publishes first and latest only`, () => {
  const c = clock();
  c.controller.update(input(118), period);
  assert.equal(c.controller.getSnapshot().value, 118);
  for (const [fraction, value, revision] of [[.25, 120, 2], [.5, 117, 3], [.75, 119, 4]]) {
    c.advance(period * fraction); c.controller.update(input(value, revision), period);
    assert.equal(c.controller.getSnapshot().value, 118);
    assert.equal(c.timers.size, 1);
  }
  c.advance(period);
  assert.deepEqual(c.changes.map(({ at, snapshot }) => [at, snapshot.value]), [[0, 118], [period, 119]]);
  assert.equal(c.timers.size, 0, 'no periodic wakeups without a new Replay estimate');
});

for (const period of [1000, 500]) test(`E3 ${period} ms: continuous 100 Hz input cannot debounce indefinitely or build a queue`, () => {
  const c = clock(); c.controller.update(input(118, 0), period);
  let maximumTimers = 0;
  for (let time = 10; time <= 4000; time += 10) {
    c.advance(time); c.controller.update(input(80 + time / 100, time), period);
    maximumTimers = Math.max(maximumTimers, c.timers.size);
  }
  assert.equal(maximumTimers, 1);
  assert.equal(c.changes.length, 1 + 4000 / period);
  for (let i = 1; i < c.changes.length; i++) {
    assert.equal(c.changes[i].at - c.changes[i - 1].at, period);
    assert.equal(c.changes[i].snapshot.value, 80 + (c.changes[i].at - 10) / 100);
  }
});

test('E3 same input never renews receipt, source time or publication provenance', () => {
  const c = clock(), original = input(118, 1);
  c.controller.update(original);
  for (const time of [250, 1000, 10000]) {
    c.advance(time); c.controller.update(original);
    assert.equal(c.controller.getSnapshot(), original.snapshot);
  }
  assert.equal(c.changes.length, 1); assert.equal(c.timers.size, 0);
  assert.equal(c.controller.getSnapshot().sourceTimeMs, 100);
  assert.equal(c.controller.getSnapshot().receivedAt, original.monitorStats.lastReceivedAt);
});

test('E3 same number with new support remains a new estimate at the next publication', () => {
  const c = clock(), first = input(118, 1), second = input(118, 2);
  c.controller.update(first); c.advance(250); c.controller.update(second);
  assert.equal(c.controller.getSnapshot(), first.snapshot);
  c.advance(1000);
  assert.equal(c.controller.getSnapshot(), second.snapshot);
  assert.equal(c.controller.getSnapshot().revision, 2);
  assert.equal(c.controller.getSnapshot().sourceTimeMs, 200);
  assert.deepEqual(c.changes.map(change => change.snapshot.value), [118, 118]);
});

test('E3 bounded snapshot retains coherent support, independent of later mutable inputs', () => {
  const times = [0, 600, 1400, 2400];
  const pulse = createPulseEvidenceTracker().update({ pulseBpm: 75, intervalsUsed: 3, quality: { sufficient: true },
    peaks: times.map((time_ms, sample_index) => ({ time_ms, sample_index, value: 700 })),
    rrIntervals: times.slice(1).map((end_time_ms, i) => ({ start_time_ms: times[i], end_time_ms,
      start_sample_index: i, end_sample_index: i + 1, interval_ms: end_time_ms - times[i], accepted: true })) },
  { sourceKey: 'artificial-original', segmentId: 0, revision: 1, firstTime: 0, lastTime: 2600 });
  const current = input(75, 1, { pulseEstimate: pulse, lastSample: { time_ms: 2600, time_source: 'recorded' } });
  assert.equal(current.snapshot.support.intervals.length, 3);
  assert.equal(current.snapshot.support.event_ids.length, 4);
  assert.equal(current.snapshot.value, 60000 / current.snapshot.support.mean_rr_ms);
  assert.equal(pulse.latestIntervalMs, 1000); assert.equal(pulse.instantaneousBpm, 60);
  const saved = structuredClone(current.snapshot);
  pulse.fcSupport.mean_rr_ms = 1; pulse.rrIntervals[0].interval_ms = 2; pulse.peaks[0].value = 123;
  current.lastSample.time_ms = 9999;
  assert.deepEqual(current.snapshot, saved);
  assert.ok(Object.isFrozen(current.snapshot));
  assert.ok(Object.isFrozen(current.snapshot.support.intervals[0].start));
  assert.equal(Object.hasOwn(current.snapshot, 'pulseBufferRef'), false);
});

test('E3 retained number controls colour even when the latest number crosses a boundary', () => {
  const c = clock(); c.controller.update(input(99)); c.advance(200); c.controller.update(input(120, 2));
  assert.equal(heartRatePresentation(c.controller.getSnapshot().value, { profile: true }).tone, 'green');
  c.advance(1000);
  assert.equal(heartRatePresentation(c.controller.getSnapshot().value, { profile: true }).tone, 'orange');
});

test('the 200 Hz capture cursor uses elapsed recording time and distinguishes 15 from 16 ms without samples', () => {
  const previewSample = { acquisition_sampling_rate_hz: 200, time_ms: 1184945 };
  const state = { previewSample, currentTimeMs: 324, lastSamplePositionMs: 309 };
  assert.equal(isFcReplayGap(state), false);
  assert.equal(isFcReplayGap({ ...state, currentTimeMs: 325 }), true);
  assert.equal(isFcReplayGap({ ...state, currentTimeMs: 329, lastSamplePositionMs: 329 }), false);
  assert.equal(isFcReplayGap(undefined), false);
  assert.equal(isFcReplayGap({ ...state, lastSamplePositionMs: null }), false);
  const partialMetadata = { ...state, previewSample: { time_ms: 1184945 }, currentTimeMs: 325 };
  assert.equal(isFcReplayGap(partialMetadata, 200), true);
  assert.equal(isFcReplayGap(partialMetadata, 100), false);
});

for (const [name, override] of [
  ['quality insufficient', { pulseEstimate: { pulseBpm: 118, quality: { sufficient: false, reason: 'artificial rejected quality' } } }],
  ['integration error', { pulseEstimate: { pulseBpm: 118, quality: { sufficient: true, reason: 'artificial integration error' }, integrationStatus: 'error' } }],
  ['unverified clock', { lastSample: { time_source: 'unverified' } }],
  ['advancing cursor inside a recorded gap', { replayGap: true }],
  ['reference MLII', { referenceProfile: true }],
  ['empty source', { pulseEstimate: null, lastSample: null }],
  ['missing events', { pulseEstimate: { pulseBpm: null, quality: { sufficient: true }, availability: { state: 'no_events' } } }],
  ['nonfinite', { pulseEstimate: { pulseBpm: NaN, quality: { sufficient: true } } }],
  ['disconnected WS', { dataSourceMode: 'live', connection: { websocketConnected: false, mqttConnected: true } }],
  ['backlogged live receipt', { dataSourceMode: 'live', monitorStats: { lastReceivedAt: new Date(WALL).toISOString(), liveBacklog: true } }],
  ['disconnected MQTT', { dataSourceMode: 'live', connection: { websocketConnected: true, mqttConnected: false } }]
]) test(`E3 immediately invalidates ${name} without waiting for numerical cadence`, () => {
  const c = clock(); c.controller.update(input(118)); c.advance(50); c.controller.update(input(119, 2));
  const staleTimer = c.callbacks.at(-1);
  c.advance(100); c.controller.update(input(118, 3, override));
  assert.equal(c.controller.getSnapshot(), null); assert.equal(c.timers.size, 0);
  staleTimer(); assert.equal(c.controller.getSnapshot(), null);
  c.controller.update(input(120, 4));
  assert.equal(c.controller.getSnapshot().value, 120, 'first recovered valid estimate is immediate');
});

test('E3 live receipt expiry retains the exact old >2200 ms boundary and clears with no new input', () => {
  const c = clock(), latest = input(118, 1, { dataSourceMode: 'live',
    monitorStats: { lastReceivedAt: new Date(WALL).toISOString() } });
  c.controller.update(latest); c.advance(2200);
  assert.equal(c.controller.getSnapshot().value, 118);
  assert.equal(resolveFcValidity(latest, WALL + 2200).valid, true);
  c.advance(2201);
  assert.equal(c.controller.getSnapshot(), null);
  assert.equal(resolveFcValidity(latest, WALL + 2201).valid, false);
});

test('E3 wall and monotonic clocks remain distinct when the wall clock changes', () => {
  const c = clock(); c.controller.update(input(118)); c.advance(250); c.controller.update(input(119, 2));
  c.setWallOffset(WALL + 1000000); c.controller.revalidate();
  assert.equal(c.controller.getSnapshot().value, 118, 'Replay cadence uses monotonic time, not wall clock');
  c.advance(1000); assert.equal(c.controller.getSnapshot().value, 119);
});

for (const status of ['paused', 'finished']) test(`E3 ${status} Replay preserves historical FC without inventing receipt freshness`, () => {
  const c = clock(), current = input(118, 1, { replayState: { status },
    connection: { websocketConnected: false, mqttConnected: false }, monitorStats: { lastReceivedAt: new Date(0).toISOString() } });
  c.controller.update(current); c.advance(60000); c.controller.revalidate();
  assert.equal(c.controller.getSnapshot(), current.snapshot); assert.equal(c.changes.length, 1);
  assert.equal(c.controller.getSnapshot().receivedAt, new Date(0).toISOString());
});

test('E3 context changes distinguish source, clock, channel, execution and segment, not names or values', () => {
  const context = { mode: 'replay', referenceProfile: false, observation: { sourceKey: 'original-source' },
    analyticalState: { source_ref: 'artifact-hash', execution_id: 'execution-a', signal_epoch_id: 'epoch-a', clock_id: 'clock-a', channel_ref: 'A0' },
    pulseEstimate: { peaks: [{ segment_id: 'segment-a' }] } };
  const key = fcPresentationContext(context);
  const variants = [
    { ...context, mode: 'live' }, { ...context, referenceProfile: true },
    { ...context, observation: { sourceKey: 'new-source-same-filename' } },
    ...['source_ref', 'execution_id', 'signal_epoch_id', 'clock_id', 'channel_ref'].map(field => ({ ...context,
      analyticalState: { ...context.analyticalState, [field]: 'changed' } })),
    { ...context, pulseEstimate: { peaks: [{ segment_id: 'segment-b' }] } }
  ];
  for (const next of variants) {
    const newKey = fcPresentationContext(next); assert.notEqual(newKey, key);
    const c = clock(); c.controller.update(input(118, 1, { contextKey: key }));
    c.advance(100); c.controller.update(input(119, 2, { contextKey: key }));
    const obsolete = c.callbacks.at(-1);
    c.advance(200); const fresh = input(118, 3, { contextKey: newKey }); c.controller.update(fresh);
    assert.equal(c.controller.getSnapshot(), fresh.snapshot);
    obsolete(); assert.equal(c.controller.getSnapshot(), fresh.snapshot);
  }
  assert.equal(fcPresentationContext({ ...context, speed: 2, theme: 'light', windowSeconds: 20 }), key);
});

test('E3 cadence change does not reset context and invalid periods use the default', () => {
  const c = clock(); c.controller.update(input(118)); c.advance(200); const latest = input(119, 2); c.controller.update(latest);
  c.advance(250); c.controller.update(latest, 500);
  assert.equal(c.controller.getSnapshot().value, 118); c.advance(500);
  assert.equal(c.controller.getSnapshot().value, 119);
  c.advance(600); c.controller.update(input(120, 3), 42); c.advance(1499);
  assert.equal(c.controller.getSnapshot().value, 119); c.advance(1500);
  assert.equal(c.controller.getSnapshot().value, 120);
});

test('E3 delayed timer revalidation publishes one latest estimate, never an overdue burst', () => {
  const c = clock(); c.controller.update(input(118)); c.advance(200); c.controller.update(input(119, 2));
  c.jump(10000); c.controller.revalidate();
  assert.deepEqual(c.changes.map(change => change.snapshot.value), [118, 119]);
  assert.equal(c.timers.size, 0);
  c.callbacks.forEach(callback => callback());
  assert.equal(c.changes.length, 2);
});

test('E3 disposal cancels all work, ignores obsolete callbacks and accepts no updates', () => {
  const c = clock(); c.controller.update(input(118)); c.advance(200); c.controller.update(input(119, 2));
  c.controller.dispose(); assert.equal(c.timers.size, 0);
  c.callbacks.forEach(callback => callback()); c.controller.update(input(150, 3)); c.controller.revalidate();
  assert.equal(c.controller.getSnapshot(), null); assert.equal(c.changes.length, 1);
});

test('E3 presentation consumes identical analytical calls without altering samples, events, intervals or windows', () => {
  const rows = Array.from({ length: 2600 }, (_, i) => ({ source: 'A0', unit: 'ADC_count', device_id: 'ARTIFICIAL-E3',
    session_id: 'ARTIFICIAL-E3-SESSION', sample_index: i, time_ms: 5000 + i * 5, acquisition_sampling_rate_hz: 200,
    value: 500 + 200 * Math.exp(-(((i % 100 - 40) / 4) ** 2)) }));
  const original = structuredClone(rows), leftWindows = [], rightWindows = [];
  const make = windows => createEcgIngestion({ sourceType: 'capture_replay', sourceId: 'ARTIFICIAL-E3-PARITY',
    onWindow: window => windows.push(window) });
  const left = make(leftWindows), right = make(rightWindows), c = clock();
  const semanticWindow = ({ execution_id: _execution, ...window }) => window;
  try {
    for (let i = 0; i < rows.length; i += 50) {
      const batch = rows.slice(i, i + 50); left.ingestRows(batch); right.ingestRows(batch);
      const resolve = ingress => resolveObservationPulse(ingress.observation.getState(), { hasRaw: true, estimate: estimateExperimentalPulse });
      const baseline = resolve(left), candidate = resolve(right);
      c.advance(i);
      c.controller.update(input(candidate.pulseBpm, candidate.revision, { pulseEstimate: candidate,
        lastSample: right.observation.getState().lastSample, replayState: { speed: [.5, 1, 2][i % 3] },
        windowSeconds: [5, 8, 10, 20][i % 4], colorMode: i % 2 ? 'light' : 'dark' }), i % 100 ? 500 : 1000);
      assert.deepEqual(candidate, baseline);
      assert.deepEqual(right.observation.pulseBufferRef.current, left.observation.pulseBufferRef.current);
      assert.deepEqual(rightWindows.map(semanticWindow), leftWindows.map(semanticWindow));
    }
    assert.deepEqual(rows, original);
    assert.ok(rightWindows.length > 0, 'original analytical window production was exercised without classification');
  } finally { c.controller.dispose(); left.dispose(); right.dispose(); }
});
