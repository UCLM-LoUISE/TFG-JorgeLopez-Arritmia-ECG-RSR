import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { createFcSnapshot } from './fcVisualRetention.js';

// Productive hook body with a controlled CPU hook scheduler and browser clock
// doubles. This proves lifecycle contracts, not React DOM/browser geometry.
const KEY = '__e3FcVisualHookFixture';
const moduleUrl = source => `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`;
const react = moduleUrl(['useRef', 'useState', 'useLayoutEffect'].map(name =>
  `export const ${name}=(...args)=>globalThis.${KEY}.current.${name}(...args);`).join('\n'));
const hookPath = new URL('../hooks/useFcVisualRetention.js', import.meta.url);
const source = (await readFile(hookPath, 'utf8')).replace(/from\s+(["'])([^"']+)\1/g,
  (_match, _quote, specifier) => `from ${JSON.stringify(specifier === 'react' ? react : new URL(specifier, hookPath).href)}`);
const { useFcVisualRetention } = await import(moduleUrl(source));
function RetentionFixture(currentInput, cadence) {
  return useFcVisualRetention(currentInput, cadence, Date.now());
}
const WALL = 100000;
function input(value, revision = 1, overrides = {}) {
  const result = { contextKey: 'ARTIFICIAL-E3-HOOK-CONTEXT', dataSourceMode: 'replay', referenceProfile: false,
    connection: { websocketConnected: true, mqttConnected: true },
    monitorStats: { lastReceivedAt: new Date(WALL).toISOString() },
    lastSample: { time_ms: revision * 100, time_source: 'recorded' },
    pulseEstimate: { pulseBpm: value, revision, quality: { sufficient: true } }, ...overrides };
  result.snapshot = createFcSnapshot(result); return result;
}
const equalDeps = (a, b) => Array.isArray(a) && Array.isArray(b) && a.length === b.length && a.every((v, i) => Object.is(v, b[i]));
function platform() {
  const saved = new Map(), savedNow = Date.now;
  const set = (name, value) => {
    saved.set(name, Object.getOwnPropertyDescriptor(globalThis, name));
    Object.defineProperty(globalThis, name, { value, writable: true, configurable: true });
  };
  let time = 0, id = 0;
  const timers = new Map(), allCallbacks = [], listeners = new Set();
  set(KEY, { current: null });
  set('performance', { now: () => time }); Date.now = () => WALL + time;
  set('setTimeout', (fn, delay) => { const key = ++id; timers.set(key, { at: time + delay, fn }); allCallbacks.push(fn); return key; });
  set('clearTimeout', key => timers.delete(key));
  set('document', { hidden: false,
    addEventListener(type, fn) { assert.equal(type, 'visibilitychange'); listeners.add(fn); },
    removeEventListener(type, fn) { assert.equal(type, 'visibilitychange'); listeners.delete(fn); } });
  return { timers, allCallbacks, listeners,
    advance(target) {
      assert.ok(target >= time);
      let n = 0;
      while (true) {
        const next = [...timers.entries()].filter(([, t]) => t.at <= target).sort((a, b) => a[1].at - b[1].at)[0];
        if (!next) break;
        assert.ok(n++ < 100); time = next[1].at; timers.delete(next[0]); next[1].fn();
      }
      time = target;
    },
    jump(target) { time = target; },
    visible(visible) { document.hidden = !visible; [...listeners].forEach(fn => fn()); },
    restore() {
      Date.now = savedNow;
      for (const [name, descriptor] of saved) {
        if (descriptor) Object.defineProperty(globalThis, name, descriptor); else delete globalThis[name];
      }
    }
  };
}
function harness(initialInput, period = 1000) {
  const slots = [], renders = [];
  let currentInput = initialInput, cadence = period, cursor = 0, dirty = true, effects = [], mounted = true;
  const h = { value: null, writesAfterUnmount: 0, renders,
    useRef(initial) { const i = cursor++; slots[i] ||= { current: initial }; return slots[i]; },
    useState(initial) {
      const i = cursor++;
      if (!slots[i]) slots[i] = { value: typeof initial === 'function' ? initial() : initial,
        set(next) {
          if (!mounted) { h.writesAfterUnmount++; return; }
          const value = typeof next === 'function' ? next(slots[i].value) : next;
          if (!Object.is(value, slots[i].value)) { slots[i].value = value; dirty = true; }
        } };
      return [slots[i].value, slots[i].set];
    },
    useLayoutEffect(effect, deps) {
      const i = cursor++;
      if (!slots[i] || !equalDeps(slots[i].deps, deps)) {
        const old = slots[i]; slots[i] = { effect, deps: deps?.slice(), cleanup: null };
        effects.push(() => { old?.cleanup?.(); slots[i].cleanup = effect(); });
      }
    },
    render() {
      dirty = false; cursor = 0; effects = []; globalThis[KEY].current = h;
      try { h.value = RetentionFixture(currentInput, cadence); }
      finally { globalThis[KEY].current = null; }
      renders.push(h.value.snapshot); return h.value;
    },
    flush() {
      let iterations = 0;
      while (dirty) {
        assert.ok(iterations++ < 20, 'hook layout effects settle');
        h.render(); effects.forEach(effect => effect());
      }
      return h.value;
    },
    setInput(next, nextPeriod = cadence) { currentInput = next; cadence = nextPeriod; dirty = true; return h.flush(); },
    renderBeforeLayout(next) { currentInput = next; return h.render(); },
    replayEffects() {
      // Models StrictMode effect cleanup/setup with existing refs/state.
      slots.forEach(slot => slot?.cleanup?.());
      slots.forEach(slot => { if (slot?.effect) slot.cleanup = slot.effect(); });
      return h.flush();
    },
    unmount() { slots.forEach(slot => slot?.cleanup?.()); mounted = false; }
  };
  h.flush(); return h;
}

for (const period of [1000, 500]) test(`E3 hook ${period} ms publishes the latest input at deadline without a new arrival`, () => {
  const p = platform(), h = harness(input(118), period);
  try {
    assert.equal(h.value.snapshot.value, 118);
    for (const [at, value] of [[period / 4, 120], [period / 2, 117], [period * .75, 119]]) {
      p.advance(at); h.setInput(input(value, at)); assert.equal(h.value.snapshot.value, 118);
    }
    p.advance(period); h.flush(); assert.equal(h.value.snapshot.value, 119);
  } finally { h.unmount(); p.restore(); }
});

test('E3 hook guards profile and new execution during render before layout effects', () => {
  const p = platform(), h = harness(input(118));
  try {
    assert.equal(h.renderBeforeLayout(input(118, 2, { referenceProfile: true })).snapshot, null);
    const fresh = input(150, 3, { contextKey: 'SAME-FILE-NEW-EXECUTION' });
    assert.equal(h.renderBeforeLayout(fresh).snapshot, fresh.snapshot);
    assert.equal(h.renders.at(-1).value, 150);
    assert.equal(h.renderBeforeLayout(input(150, 4, { pulseEstimate: { pulseBpm: 150, quality: { sufficient: false } } })).snapshot, null);
  } finally { h.unmount(); p.restore(); }
});

test('E3 hook retires live FC on expiry with no render from acquisition', () => {
  const p = platform(), h = harness(input(118, 1, { dataSourceMode: 'live' }));
  try {
    p.advance(2200); h.flush(); assert.equal(h.value.snapshot.value, 118);
    p.advance(2201); h.flush(); assert.equal(h.value.snapshot, null);
  } finally { h.unmount(); p.restore(); }
});

test('E3 hook visibility return invalidates expired live FC before any overdue timer publishes', () => {
  const p = platform(), h = harness(input(118, 1, { dataSourceMode: 'live' }));
  try {
    p.advance(200); h.setInput(input(150, 2, { dataSourceMode: 'live' }));
    p.visible(false); p.jump(10000); p.visible(true); h.flush();
    assert.equal(h.value.snapshot, null); assert.equal(p.timers.size, 0);
    p.allCallbacks.forEach(fn => fn()); h.flush(); assert.equal(h.value.snapshot, null);
  } finally { h.unmount(); p.restore(); }
});

test('E3 hook StrictMode effect replay has one subscription and disposes obsolete scheduled work', () => {
  const p = platform(), h = harness(input(118));
  try {
    p.advance(200); h.setInput(input(119, 2)); assert.equal(p.timers.size, 1);
    const previousCallbacks = [...p.allCallbacks];
    h.replayEffects();
    assert.equal(p.listeners.size, 1); assert.ok(p.timers.size <= 1);
    const before = h.value.snapshot;
    previousCallbacks.forEach(fn => fn()); h.flush(); assert.equal(h.value.snapshot, before);
    p.advance(400); h.setInput(input(150, 3));
    h.unmount(); assert.equal(p.listeners.size, 0); assert.equal(p.timers.size, 0);
    p.allCallbacks.forEach(fn => fn());
    assert.equal(h.writesAfterUnmount, 0);
  } finally { h.unmount(); p.restore(); }
});

test('E3 hook render frequency may exceed publication frequency without changing the number', () => {
  const p = platform(), first = input(118), h = harness(first);
  try {
    for (let t = 10; t <= 990; t += 10) {
      p.advance(t); h.setInput(input(118 + t / 100, t));
      assert.equal(h.value.snapshot, first.snapshot);
    }
    assert.ok(h.renders.length >= 100, 'presentation retention does not claim to throttle React itself');
    p.advance(1000); h.flush(); assert.equal(h.value.snapshot.value, 127.9);
  } finally { h.unmount(); p.restore(); }
});

test('E3 hook settings, Replay pause/EOF and analysis STOP do not reset the visual cycle', () => {
  const p = platform(), first = input(118), h = harness(first);
  try {
    p.advance(100); const latest = input(150, 2); h.setInput(latest);
    for (const speed of [.5, 1, 2]) for (const windowSeconds of [5, 8, 10, 20]) {
      h.setInput({ ...latest, replayState: { status: 'paused', speed }, windowSeconds, theme: 'light', iaSession: 'STOPPED' });
      assert.equal(h.value.snapshot, first.snapshot);
    }
    p.advance(200); h.setInput({ ...latest, replayState: { status: 'finished', speed: 2 } }, 500);
    p.advance(499); h.flush(); assert.equal(h.value.snapshot, first.snapshot);
    p.advance(500); h.flush(); assert.equal(h.value.snapshot, latest.snapshot);
    p.advance(60000); h.flush(); assert.equal(h.value.snapshot, latest.snapshot);
  } finally { h.unmount(); p.restore(); }
});
