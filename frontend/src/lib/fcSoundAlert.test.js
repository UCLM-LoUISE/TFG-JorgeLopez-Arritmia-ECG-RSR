import assert from 'node:assert/strict';
import test from 'node:test';
import { createFcSoundAlert, createFcSoundMonitor } from './fcSoundAlert.js';
import { resolveFcValidity } from './fcVisualRetention.js';

const limits = { lower: 50, upper: 120 };
const reading = (timeMs, bpm, eventId = `event-${timeMs}`) => ({ timeMs, bpm, eventId });

for (const [side, bpm] of [['low', 49.99], ['high', 120.01]]) {
  test(`one ${side} episode requires three distinct estimates and five seconds of original signal time`, () => {
    const tracker = createFcSoundAlert();
    const at = timeMs => tracker.update(reading(timeMs, bpm), limits);
    assert.equal(at(0), null);
    assert.equal(at(2000), null);
    assert.equal(at(3500), null);
    assert.equal(at(4699), null);
    assert.deepEqual(at(5000), { kind: 'initial', side, startedAtMs: 0, confirmedAtMs: 5000, bpm });
    assert.equal(tracker.getConfirmedSide(), side);
    for (const time of [6000, 7000, 8500]) assert.equal(at(time), null);
    // The detector can withdraw its newest peak and publish an older support.
    assert.equal(tracker.update(reading(7000, 85), limits), null);
    assert.equal(tracker.getConfirmedSide(), null);
  });
}

test('a held estimate, duplicate event or late observation cannot advance persistence', () => {
  const tracker = createFcSoundAlert();
  const at = (timeMs, eventId) => tracker.update(reading(timeMs, 125, eventId), limits);
  assert.equal(at(0, 'a'), null);
  assert.equal(at(2000, 'b'), null);
  assert.equal(at(2000, 'b'), null);
  assert.equal(at(9000, 'b'), null); // A repeating identifier cannot advance the clock.
  assert.equal(at(0, 'a'), null);
  assert.equal(at(2000, 'c'), null); // A second ID at the same time is not a later estimate.
  assert.equal(at(4000, 'd'), null);
  assert.equal(at(5050, 'e')?.confirmedAtMs, 5050);
});

test('both limits are inclusive and allow another episode after returning inside', () => {
  const tracker = createFcSoundAlert();
  const at = (timeMs, bpm) => tracker.update(reading(timeMs, bpm), limits);
  assert.equal(at(0, 35), null);
  assert.equal(at(2000, 35), null);
  assert.equal(at(5000, 50), null);
  assert.equal(at(6000, 50), null);
  assert.equal(at(7000, 125), null);
  assert.equal(at(9000, 125), null);
  assert.equal(at(11000, 125), null);
  assert.equal(at(12000, 125)?.side, 'high');
  assert.equal(at(12500, 120), null);
  assert.equal(tracker.getConfirmedSide(), 'high');
  assert.equal(at(13000, 50), null);
  assert.equal(at(13500, 120), null);
  assert.equal(tracker.getConfirmedSide(), null);
  assert.equal(at(14000, 125), null);
  assert.equal(at(15000, 125), null);
  assert.equal(at(16900, 125), null);
  assert.equal(at(18000, 125), null);
  assert.equal(at(19000, 125)?.startedAtMs, 14000);
});

test('opposite sides cannot share confirmations', () => {
  const tracker = createFcSoundAlert();
  const at = (timeMs, bpm) => tracker.update(reading(timeMs, bpm), limits);
  assert.equal(at(0, 40), null);
  assert.equal(at(1500, 40), null);
  assert.equal(at(3300, 130), null);
  assert.equal(at(5000, 130), null);
  assert.equal(at(6000, 130), null);
  assert.equal(at(8000, 130), null);
  assert.equal(at(8300, 130)?.side, 'high');
});

test('changing either limit starts qualification anew without counting the held estimate', () => {
  const tracker = createFcSoundAlert();
  const at = (timeMs, range) => tracker.update(reading(timeMs, 130), range);
  const changed = { lower: 50, upper: 125 };
  assert.equal(at(0, limits), null);
  assert.equal(at(2000, limits), null);
  assert.equal(at(2000, changed), null);
  assert.equal(at(3500, changed), null);
  assert.equal(at(5000, changed), null);
  assert.equal(at(7000, changed), null);
  assert.equal(at(8500, changed)?.startedAtMs, 3500);
});

test('unusable input breaks the pending run, and an explicit reset accepts a new source clock', () => {
  const tracker = createFcSoundAlert();
  for (const invalid of [null, reading(4000, NaN), reading(4000, 0), reading(4000, 150, ''),
    reading(NaN, 150), reading(-1, 150)]) {
    tracker.reset();
    assert.equal(tracker.update(reading(0, 150), limits), null);
    assert.equal(tracker.update(reading(2000, 150), limits), null);
    assert.equal(tracker.update(reading(3000, 150), limits), null);
    assert.equal(tracker.update(invalid, limits), null);
    assert.equal(tracker.update(reading(5000, 150), limits), null);
    assert.equal(tracker.update(reading(7000, 150), limits), null);
    assert.equal(tracker.update(reading(9000, 150), limits), null);
    assert.equal(tracker.update(reading(10000, 150), limits)?.startedAtMs, 5000);
    assert.equal(tracker.getConfirmedSide(), 'high');
    tracker.reset();
    assert.equal(tracker.getConfirmedSide(), null);
  }
});

test('an unobserved period greater than 2200 ms discards both pending and confirmed episodes', () => {
  const tracker = createFcSoundAlert();
  const at = timeMs => tracker.update(reading(timeMs, 130), limits);
  for (const time of [0, 2200, 4401, 6401, 8601]) assert.equal(at(time), null);
  assert.equal(at(9401)?.startedAtMs, 4401);
  assert.equal(at(11602), null);
  assert.equal(tracker.getConfirmedSide(), null);
});

test('revising the current estimate can end an episode but cannot accumulate evidence', () => {
  const tracker = createFcSoundAlert();
  const at = (timeMs, bpm) => tracker.update(reading(timeMs, bpm), limits);
  for (const time of [0, 2000, 4000]) assert.equal(at(time, 135), null);
  assert.equal(at(5000, 135)?.side, 'high');
  assert.equal(at(5000, 132), null);
  assert.equal(tracker.getConfirmedSide(), 'high');
  assert.equal(at(5000, 43), null);
  assert.equal(tracker.getConfirmedSide(), null);
  for (const time of [5000, 6000, 8000, 10000]) assert.equal(at(time, 43), null);
  assert.equal(at(11000, 43)?.startedAtMs, 6000);
});

test('reminders require new evidence, respect real elapsed time and discard missed reminders', () => {
  const tracker = createFcSoundAlert();
  for (const bpm of [45, 130]) {
    tracker.reset();
    const at = (time, real, id) => tracker.update(reading(time, bpm, id), limits, real)?.kind ?? null;
    for (const time of [0, 1500, 3000, 4500]) assert.equal(at(time, time / 2), null);
    assert.equal(at(5000, 2500), 'initial');
    // At 2× the source has advanced 30 s by the first 15 s wall-clock reminder.
    for (let time = 6000; time < 35000; time += 1000) assert.equal(at(time, time / 2), null);
    assert.equal(at(34000, 17500), null); // Frozen support is still silent at the deadline.
    assert.equal(at(35000, 17500), 'reminder');
    assert.equal(at(36000, 32499), null);
    assert.equal(at(37000, 80000), 'reminder'); // No queued reminders on a stalled consumer.
    assert.equal(at(37000, 80000), null);
    assert.equal(at(38000, 80001), null);
    assert.equal(at(39000, 94999), null);
    assert.equal(at(40000, 95000), 'reminder');
  }
});

test('normal readings suspend reminders and require three new consecutive in range to resolve', () => {
  const tracker = createFcSoundAlert();
  const at = (time, bpm, real = time) => tracker.update(reading(time, bpm), limits, real);
  for (let time = 0; time <= 5000; time += 1000) at(time, 130);
  assert.equal(at(6000, 120, 20000), null);
  assert.equal(at(6000, 120, 40000), null);
  assert.equal(tracker.getRecoveryCount(), 1);
  assert.equal(at(7000, 50, 41000), null);
  assert.equal(tracker.getRecoveryCount(), 2);
  assert.equal(at(8000, 121, 42000)?.kind, 'reminder');
  assert.equal(tracker.getRecoveryCount(), 0);
  for (const time of [9000, 10000, 11000]) assert.equal(at(time, 70, 44000 + time), null);
  assert.equal(tracker.getRecoveryCount(), 0);
  assert.equal(tracker.getConfirmedSide(), null);
});

test('source, availability and range changes qualify only evidence after the new cursor', () => {
  const monitor = createFcSoundMonitor();
  let context = 'file1', reference = limits;
  const at = (time, monitoring = true) => monitor.update({ context, reference, monitoring,
    snapshot: { value: 129, sourceTimeMs: time + 100, support: { end_time_ms: time, event_ids: [`event-${time}`] } }
  }, time)?.kind ?? null;
  for (const time of [0, 1000, 2000, 3000, 4000, 5000]) assert.equal(at(time), null);
  assert.equal(at(6000), 'initial');
  reference = { lower: 54, upper: 100 };
  assert.equal(at(6000), null);
  for (const time of [7000, 8000, 9000, 10000, 11000]) assert.equal(at(time), null);
  assert.equal(at(12000), 'initial');
  assert.equal(at(13000, false), null);
  assert.equal(monitor.getConfirmedSide(), null);
  for (const time of [14000, 15000, 16000, 17000, 18000, 19000]) assert.equal(at(time), null);
  assert.equal(at(20000), 'initial');
  context = 'file2';
  assert.equal(at(0), null);
  assert.equal(monitor.getConfirmedSide(), null);
  for (const time of [1000, 2000, 3000, 4000, 5000]) assert.equal(at(time), null);
  assert.equal(at(6000), 'initial');
});

test('a stalled tab cannot use one new sample to deliver an overdue reminder', () => {
  const monitor = createFcSoundMonitor();
  const at = (time, real) => monitor.update({ context: 'directo', reference: limits, monitoring: true,
    snapshot: { value: 130, sourceTimeMs: time + 100, support: { end_time_ms: time, event_ids: [`e-${time}`] } }
  }, real)?.kind ?? null;
  for (let time = 0; time < 6000; time += 1000) assert.equal(at(time, time), null);
  assert.equal(at(6000, 6000), 'initial');
  assert.equal(at(6000, 23000), null);
  assert.equal(monitor.getConfirmedSide(), null);
  for (let time = 7000; time < 12000; time += 1000) assert.equal(at(time, time + 17000), null);
  assert.equal(at(12000, 29000), 'initial');
  // The first callback after a second stall already contains a new sample.
  assert.equal(at(13000, 50000), null);
  for (let time = 14000; time < 19000; time += 1000) assert.equal(at(time, time + 37000), null);
  assert.equal(at(19000, 56000), 'initial');
});

test('el aviso de FC descarta la ráfaga atrasada y exige evidencia nueva tras recuperar el directo', () => {
  const monitor = createFcSoundMonitor();
  const at = (time, liveBacklog) => {
    const monitoring = resolveFcValidity({ dataSourceMode: 'live',
      connection: { websocketConnected: true, mqttConnected: true },
      monitorStats: { lastReceivedAt: new Date(time).toISOString(), liveBacklog },
      pulseEstimate: { quality: { sufficient: true }, pulseBpm: 130 } }, time).usable;
    return monitor.update({ context: 'live', reference: limits, monitoring,
      snapshot: { value: 130, sourceTimeMs: time, support: { end_time_ms: time, event_ids: [`e-${time}`] } } }, time);
  };
  for (let time = 0; time < 6000; time += 1000) assert.equal(at(time, false), null);
  assert.equal(at(6000, false)?.kind, 'initial');
  for (let time = 7000; time <= 15000; time += 1000) assert.equal(at(time, true), null);
  assert.equal(monitor.getConfirmedSide(), null);
  for (let time = 16000; time < 22000; time += 1000) assert.equal(at(time, false), null);
  assert.equal(at(22000, false)?.kind, 'initial');
});

test('revisions of a provisional maximum followed by its withdrawal cannot resolve an alert', () => {
  const tracker = createFcSoundAlert();
  const at = (time, bpm, predecessorId) => tracker.update({ ...reading(time, bpm), predecessorId }, limits, time);
  for (let time = 0; time <= 5000; time += 1000) at(time, 130, `p-${time}`);
  assert.equal(tracker.getConfirmedSide(), 'high');
  at(6000, 125, 'previous');
  for (const time of [6250, 6270, 6290]) {
    assert.equal(at(time, 110, 'changing'), null);
    assert.equal(tracker.getConfirmedSide(), 'high');
    assert.equal(tracker.getRecoveryCount(), 0);
  }
  at(6000, 125, 'previous');
  at(6800, 130, 'event-6000');
  at(6850, 129, 'event-6000');
  assert.equal(tracker.getConfirmedSide(), 'high');
  assert.equal(tracker.getRecoveryCount(), 0);
});

test('three successive in-range events resolve an excursion even when their peaks are revised', () => {
  const tracker = createFcSoundAlert();
  const at = (time, bpm, predecessorId) => tracker.update({ ...reading(time, bpm), predecessorId }, limits, time);
  for (let time = 0; time <= 5000; time += 1000) at(time, 130, `p-${time}`);
  assert.equal(tracker.getConfirmedSide(), 'high');
  // A revision can pass the 300 ms spacing guard while keeping the same predecessor.
  for (const time of [6000, 6100, 6310, 6350]) at(time, 90, 'first');
  assert.equal(tracker.getRecoveryCount(), 1);
  for (const time of [7000, 7100, 7200, 7100]) at(time, 95, 'next');
  assert.equal(tracker.getRecoveryCount(), 2);
  assert.equal(tracker.getConfirmedSide(), 'high');
  at(8000, 100, 'third');
  assert.equal(tracker.getConfirmedSide(), null);
});

test('replacing the first pending peak postpones the five-second origin and cannot emit an overdue reminder', () => {
  const tracker = createFcSoundAlert();
  const at = (time, predecessorId, real = time) => tracker.update({ ...reading(time, 130), predecessorId }, limits, real);
  assert.equal(at(1000, 'p0'), null);
  assert.equal(at(800, 'other'), null); // Removed from the current support.
  for (const time of [1800, 3000, 4200, 5400, 6000]) assert.equal(at(time, `p-${time}`), null);
  assert.equal(at(6800, 'p5400')?.startedAtMs, 1800);
  assert.equal(at(7140, 'p5400', 23000), null); // Same interval end drifting by >300 ms.
  assert.equal(at(7500, 'event-7140', 24000)?.kind, 'reminder');

  tracker.reset();
  assert.equal(at(1000, 'start'), null);
  assert.equal(at(1100, 'start'), null);
  for (const time of [2000, 3500, 5400, 6000]) assert.equal(at(time, `q-${time}`), null);
  assert.equal(at(6400, 'q-6400')?.startedAtMs, 1100);
});
