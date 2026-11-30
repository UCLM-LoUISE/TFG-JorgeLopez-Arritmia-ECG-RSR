import test from 'node:test';
import assert from 'node:assert/strict';
import { summarizeArrhythmiaVisibility, visibilitySignature } from './arrhythmiaVisibility.js';
import { projectArrhythmiaOverlays } from './arrhythmiaOverlay.js';

// Manufactured geometry only. No patient signal, model inference or new label.
const context = Object.freeze({ contextKey: 'manufactured-context', windowSeconds: 8 });
const summarize = (parts, overrides = {}) => summarizeArrhythmiaVisibility(parts, { ...context, ...overrides });
function part(key = 'window-a', startMs = 10000, endMs = 20000,
  visibleStartMs = startMs, visibleEndMs = endMs) {
  return { key, startMs, endMs, visibleStartMs, visibleEndMs };
}
function deepFreeze(value) {
  if (value && typeof value === 'object') {
    Object.values(value).forEach(deepFreeze);
    Object.freeze(value);
  }
  return value;
}

for (const seconds of [5, 8, 10, 20]) test(`${seconds} s viewport summarizes exact projected original support`, () => {
  const interval = { key: 'window-a', startMs: 10000, endMs: 20000 };
  const endMs = 22000, startMs = endMs - seconds * 1000;
  const projected = projectArrhythmiaOverlays([interval], {
    startMs, endMs, signalStartMs: startMs, signalEndMs: endMs, x: 60, width: 800,
  });
  const snapshot = summarize(projected, { windowSeconds: seconds });
  const first = Math.max(startMs, interval.startMs);
  assert.deepEqual(snapshot, { ...context, windowSeconds: seconds, keys: ['window-a'],
    partialKeys: seconds === 20 ? [] : ['window-a'],
    coverage: [{ ...interval, visibleDurationMs: 20000 - first, fragments: [{ startMs: first, endMs: 20000 }] }],
  });
});

test('adjacent original windows retain separate identities and chronological order', () => {
  const snapshot = summarize([
    part('c', 20000, 30000, 20000, 25000),
    part('b', 10000, 20000), part('a', 0, 10000, 8000, 10000),
  ], { windowSeconds: 20 });
  assert.deepEqual(snapshot.keys, ['a', 'b', 'c']);
  assert.deepEqual(snapshot.partialKeys, ['a', 'c']);
  assert.deepEqual(snapshot.coverage.map(item => item.visibleDurationMs), [2000, 10000, 5000]);
  assert.deepEqual(snapshot.coverage.map(item => item.fragments), [
    [{ startMs: 8000, endMs: 10000 }], [{ startMs: 10000, endMs: 20000 }], [{ startMs: 20000, endMs: 25000 }],
  ]);
});

test('union deduplicates repeated/overlapping/adjacent fragments, with no input mutation', () => {
  const parts = deepFreeze([
    part('a', 10000, 20000, 15000, 19000), part('a', 10000, 20000, 12000, 16000),
    part('a', 10000, 20000, 19000, 21000), part('a', 10000, 20000, 12000, 16000),
    part('a', 10000, 20000, 9000, 12000),
  ]);
  const before = JSON.stringify(parts);
  const snapshot = summarize(parts);
  assert.equal(JSON.stringify(parts), before);
  assert.deepEqual(snapshot.coverage, [{ key: 'a', startMs: 10000, endMs: 20000,
    visibleDurationMs: 10000, fragments: [{ startMs: 10000, endMs: 20000 }] }]);
  assert.deepEqual(snapshot.partialKeys, []);
  snapshot.coverage[0].fragments[0].startMs = -123;
  assert.equal(JSON.stringify(parts), before);
});

test('small discontinuities remain gaps; duration is union support, not outer envelope', () => {
  const snapshot = summarize([
    part('a', 10000, 20000, 15000.01, 20000), part('a', 10000, 20000, 10000, 15000),
  ]);
  assert.deepEqual(snapshot.partialKeys, ['a']);
  assert.equal(snapshot.coverage[0].visibleDurationMs, 15000 - 10000 + 20000 - 15000.01);
  assert.deepEqual(snapshot.coverage[0].fragments,
    [{ startMs: 10000, endMs: 15000 }, { startMs: 15000.01, endMs: 20000 }]);
});

test('geometry stays in its original clock regardless of decision arrival or display offsets', () => {
  const projection = { ...part('a', 10000, 20000, 15000, 18000),
    displayStartMs: 5015000, displayEndMs: 5018000, arrivalTimeMs: 99000000,
    x: 900, width: 400, continuesLeft: false, continuesRight: false };
  Object.defineProperty(projection, 'scores', { get() { throw new Error('Must not interpret scores'); } });
  Object.defineProperty(projection, 'predicted_class', { get() { throw new Error('Must not classify'); } });
  assert.deepEqual(summarize([projection]).coverage, [{ key: 'a', startMs: 10000, endMs: 20000,
    visibleDurationMs: 3000, fragments: [{ startMs: 15000, endMs: 18000 }] }]);
});

test('conflicting original bounds poison the whole identity in either input order', () => {
  const a = part('a'), conflict = part('a', 10000, 21000, 30000, 31000), valid = part('b', 30000, 40000);
  for (const rows of [[a, conflict, valid], [conflict, a, valid]]) {
    assert.deepEqual(summarize(rows).keys, ['b']);
  }
  assert.deepEqual(summarize([a, { ...a, startMs: NaN }]).keys, []);
  assert.deepEqual(summarize([{ ...a, startMs: NaN }, a]).keys, []);
});

test('invalid, zero-width and out-of-bounds visible supports cannot produce coverage', () => {
  const invalid = [null, {}, part('', 0, 1000), part(1, 0, 1000),
    part('nan', 0, NaN), part('reverse', 20, 10), part('zero', 20, 20),
    part('overflow', -Number.MAX_VALUE, Number.MAX_VALUE), part('string', '0', 1000),
    part('badvisible', 0, 1000, NaN, 900), part('infinite', 0, 1000, 0, Infinity),
    part('reversevisible', 0, 1000, 800, 200), part('zerovisible', 0, 1000, 200, 200),
    part('outside', 0, 1000, 1000, 2000)];
  assert.deepEqual(summarize(invalid), { ...context, keys: [], partialKeys: [], coverage: [] });
  assert.deepEqual(summarize([part('clipped', 0, 1000, -200, 2000)]).coverage[0],
    { key: 'clipped', startMs: 0, endMs: 1000, visibleDurationMs: 1000,
      fragments: [{ startMs: 0, endMs: 1000 }] });
});

test('empty or missing context/scale returns a stable empty snapshot', () => {
  assert.deepEqual(summarize(null), { ...context, keys: [], partialKeys: [], coverage: [] });
  assert.deepEqual(summarizeArrhythmiaVisibility([part()]),
    { contextKey: null, windowSeconds: null, keys: [], partialKeys: [], coverage: [] });
  for (const seconds of [0, -1, NaN, Infinity, '8']) {
    const snapshot = summarize([part()], { windowSeconds: seconds });
    assert.equal(snapshot.windowSeconds, null);
    assert.deepEqual(snapshot.coverage, []);
  }
  for (const key of ['', ' ', null, 23]) assert.deepEqual(summarize([part()], { contextKey: key }).keys, []);
  assert.doesNotThrow(() => visibilitySignature(null));
});

test('same-start ordering and duplicate input permutations yield the same snapshot/signature', () => {
  const rows = [part('z', 0, 10000), part('a', 0, 10000), part('short', 0, 5000), part('a', 0, 10000)];
  const first = summarize(rows), second = summarize(rows.toReversed());
  assert.deepEqual(first.keys, ['short', 'a', 'z']);
  assert.deepEqual(first, second);
  assert.equal(visibilitySignature(first), visibilitySignature(second));
});

test('signature batches small motion while snapshot retains exact fragment times', () => {
  const initial = summarize([part('a', 10000, 20000, 11010.125, 17010.375)]);
  const smallMove = summarize([part('a', 10000, 20000, 11030.125, 17030.375)]);
  const crossedBucket = summarize([part('a', 10000, 20000, 11060.125, 17060.375)]);
  assert.equal(visibilitySignature(initial), visibilitySignature(smallMove));
  assert.notEqual(visibilitySignature(initial), visibilitySignature(crossedBucket));
  assert.deepEqual(smallMove.coverage[0].fragments, [{ startMs: 11030.125, endMs: 17030.375 }]);
  assert.equal(smallMove.coverage[0].visibleDurationMs, 6000.25);
});

test('signature changes immediately for context, scale, identity or original bounds', () => {
  const initial = summarize([part('a')]);
  const initialSignature = visibilitySignature(initial);
  assert.notEqual(initialSignature, visibilitySignature(summarize([part('a')], { contextKey: 'other' })));
  for (const seconds of [5, 10, 20]) {
    assert.notEqual(initialSignature, visibilitySignature(summarize([part('a')], { windowSeconds: seconds })));
  }
  assert.notEqual(initialSignature, visibilitySignature(summarize([part('b')])));
  assert.notEqual(initialSignature, visibilitySignature(summarize([part('a', 9999.99, 20000)])));
});

test('first/last tiny fragments remain in signature even when both ends round together', () => {
  const middle = part('a', 10000, 20000, 14000, 16000);
  const first = part('a', 10000, 20000, 10000, 10000.1);
  const last = part('a', 10000, 20000, 19999.9, 20000);
  const middleSignature = visibilitySignature(summarize([middle]));
  assert.notEqual(middleSignature, visibilitySignature(summarize([first, middle])));
  assert.notEqual(middleSignature, visibilitySignature(summarize([middle, last])));
  assert.notEqual(visibilitySignature(summarize([])), visibilitySignature(summarize([first])));
  assert.notEqual(visibilitySignature(summarize([])), visibilitySignature(summarize([last])));
  assert.deepEqual(summarize([first, middle, last]).coverage[0].fragments,
    [{ startMs: 10000, endMs: 10000.1 }, { startMs: 14000, endMs: 16000 }, { startMs: 19999.9, endMs: 20000 }]);
});

test('small gaps and exact boundary contact changes cannot be hidden by quantization', () => {
  const full = summarize([part('a')]);
  const gapped = summarize([part('a', 10000, 20000, 10000, 15000), part('a', 10000, 20000, 15000.01, 20000)]);
  assert.notEqual(visibilitySignature(full), visibilitySignature(gapped));
  const firstEdgeMoved = summarize([part('a', 10000, 20000, 10000.01, 15000), part('a', 10000, 20000, 15000.01, 20000)]);
  const lastEdgeMoved = summarize([part('a', 10000, 20000, 10000, 15000), part('a', 10000, 20000, 15000.01, 19999.99)]);
  assert.notEqual(visibilitySignature(gapped), visibilitySignature(firstEdgeMoved));
  assert.notEqual(visibilitySignature(gapped), visibilitySignature(lastEdgeMoved));
});
