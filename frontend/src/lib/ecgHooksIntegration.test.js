import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transformSync } from "rolldown/utils";
import { MAX_BUFFER_SIZE } from "./ecgStream.js";
import { isFcReplayGap } from "./fcVisualRetention.js";

// Technical CPU fixtures only. These tests execute production hook/component
// bodies; this minimal hook scheduler is not React DOM or a browser E2E test.
// Loader changes are limited to module bindings, Vite's env binding and JSX
// compilation using the transform already installed by the frontend toolchain.
const HARNESS_KEY = "__issue141ArtificialHookHarness";
const dataModule = (source) => `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const reactFixtureUrl = dataModule(["useRef", "useState", "useMemo", "useCallback", "useEffect"]
  .map((name) => `export const ${name} = (...args) => globalThis.${HARNESS_KEY}.current.${name}(...args);`).join("\n"));

async function loadProduction(relativePath, { jsx = false } = {}) {
  const url = new URL(relativePath, import.meta.url);
  let source = await readFile(url, "utf8");
  if (jsx) {
    const transformed = transformSync(url.pathname, source, {
      lang: "jsx", jsx: { runtime: "classic", pragma: "fixtureJsx" }
    });
    assert.deepEqual(transformed.errors, []);
    source = `const fixtureJsx = (...args) => globalThis.${HARNESS_KEY}.current.jsx(...args);\n${transformed.code}`;
  }
  source = source.replace(/from\s+(["'])([^"']+)\1/g, (_match, _quote, specifier) => {
    if (specifier === "react") return `from ${JSON.stringify(reactFixtureUrl)}`;
    if (specifier.startsWith(".")) {
      const target = new URL(specifier.endsWith(".js") ? specifier : `${specifier}.js`, url);
      return `from ${JSON.stringify(target.href)}`;
    }
    throw new Error(`Unexpected production import in fixture loader: ${specifier}`);
  });
  return import(dataModule(`import.meta.env = {};\n${source}\n//# sourceURL=${url.href}?artificial-hook-fixture`));
}

const { useEcgReplay } = await loadProduction("../hooks/useEcgReplay.js");
const { useEcgWebSocket } = await loadProduction("../hooks/useEcgWebSocket.js");
const { EcgMonitor } = await loadProduction("../components/EcgMonitor.jsx", { jsx: true });
const equalDeps = (a, b) => Array.isArray(a) && Array.isArray(b) && a.length === b.length &&
  a.every((value, index) => Object.is(value, b[index]));

function makeHookHarness(component, props = {}, { canvas = null } = {}) {
  const slots = [];
  let cursor = 0, dirty = false, pendingEffects = [];
  const instance = {
    value: null,
    useRef(initial) {
      const index = cursor++;
      slots[index] ||= { current: initial };
      return slots[index];
    },
    useState(initial) {
      const index = cursor++;
      if (!slots[index]) {
        const slot = { value: typeof initial === "function" ? initial() : initial };
        slot.set = (next) => {
          const result = typeof next === "function" ? next(slot.value) : next;
          if (!Object.is(slot.value, result)) { slot.value = result; dirty = true; }
        };
        slots[index] = slot;
      }
      return [slots[index].value, slots[index].set];
    },
    useMemo(factory, deps) {
      const index = cursor++;
      if (!slots[index] || !equalDeps(slots[index].deps, deps)) {
        slots[index] = { value: factory(), deps: deps?.slice() };
      }
      return slots[index].value;
    },
    useCallback(callback, deps) { return instance.useMemo(() => callback, deps); },
    useEffect(effect, deps) {
      const index = cursor++;
      if (!slots[index] || !equalDeps(slots[index].deps, deps)) {
        const oldCleanup = slots[index]?.cleanup;
        const slot = { deps: deps?.slice(), cleanup: null };
        slots[index] = slot;
        pendingEffects.push(() => { oldCleanup?.(); slot.cleanup = effect(); });
      }
    },
    jsx(type, attributes, ...children) {
      if (type === "canvas" && attributes?.ref) attributes.ref.current = canvas;
      return { type, attributes, children };
    },
    flush() {
      let renders = 0;
      do {
        assert.ok(renders++ < 30, "fixture hook updates must settle");
        dirty = false; cursor = 0; pendingEffects = [];
        globalThis[HARNESS_KEY].current = instance;
        try { instance.value = component(props); }
        finally { globalThis[HARNESS_KEY].current = null; }
        for (const effect of pendingEffects) effect();
      } while (dirty);
      return instance.value;
    },
    setProps(next) { props = { ...props, ...next }; return instance.flush(); },
    unmount() { for (const slot of slots) slot?.cleanup?.(); }
  };
  instance.flush();
  return instance;
}

function makePlatform() {
  const saved = new Map();
  const set = (name, value) => {
    saved.set(name, Object.getOwnPropertyDescriptor(globalThis, name));
    Object.defineProperty(globalThis, name, { value, writable: true, configurable: true });
  };
  let now = 0, nextId = 1;
  const frames = new Map(), timers = new Map(), listeners = new Map(), sockets = [];
  const window = {
    devicePixelRatio: 1,
    requestAnimationFrame(callback) { const id = nextId++; frames.set(id, callback); return id; },
    cancelAnimationFrame(id) { frames.delete(id); },
    setTimeout(callback, delay) { const id = nextId++; timers.set(id, { at: now + delay, callback }); return id; },
    clearTimeout(id) { timers.delete(id); },
    addEventListener(type, callback) { listeners.set(callback, type); },
    removeEventListener(_type, callback) { listeners.delete(callback); },
    getComputedStyle: () => ({ getPropertyValue: () => "" })
  };
  class ArtificialWebSocket {
    constructor(url) { this.url = url; this.closed = false; sockets.push(this); }
    close() { this.closed = true; }
    open() { this.onopen?.({}); }
    message(data) { this.onmessage?.({ data: typeof data === "string" ? data : JSON.stringify(data) }); }
    disconnect() { this.onclose?.({}); }
  }
  set("window", window);
  set("performance", { now: () => now });
  set("WebSocket", ArtificialWebSocket);
  set("ResizeObserver", class { observe() {} disconnect() {} });
  set(HARNESS_KEY, { current: null });
  return {
    window, frames, timers, sockets,
    frame(delta = 16) {
      now += delta;
      const callbacks = Array.from(frames.values()); frames.clear();
      for (const callback of callbacks) callback(now);
    },
    advanceTimers(delta) {
      now += delta;
      const ready = Array.from(timers.entries()).filter(([, timer]) => timer.at <= now);
      for (const [id, timer] of ready) { timers.delete(id); timer.callback(); }
    },
    restore() {
      for (const [name, descriptor] of saved) {
        if (descriptor) Object.defineProperty(globalThis, name, descriptor);
        else delete globalThis[name];
      }
    }
  };
}

const rows = (count = 4010) => Array.from({ length: count }, (_, i) => ({
  value: 440 + i % 31, time_ms: i * 5, sample_index: i,
  source: "A0", lead: "unknown", acquisition_sampling_rate_hz: 200
}));
const csv = (input) => "value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n" +
  input.map((row) => `${row.value},${row.time_ms},${row.sample_index},A0,unknown,200`).join("\n");
const batch = (samples) => ({ type: "ecg_batch", device_id: "ARTIFICIAL-HOOK-141",
  session_id: "FIXTURE-ONLY", samples });

test('v3 replay session boundary uses original time_ms when optional original-clock columns are empty', async () => {
  const platform = makePlatform(); let harness;
  try {
    harness = makeHookHarness(useEcgReplay);
    const input = rows(2201), source = csv(input).split('\n').map((line, index) =>
      index === 0 ? `${line},time_ticks,source_time_ms` : `${line},, `).join('\n');
    await harness.value.loadCsvText(source, 'fabricated-empty-optional-clock.csv'); harness.flush();
    assert.equal(harness.value.replayState.inferenceEndTick, input.at(-1).time_ms + 1);
    const windows = observeWindows(harness.value.analyticalIngestionRef.current);
    harness.value.play(); harness.flush(); platform.frame(10050); harness.flush();
    assert.equal(windows[0].start_tick, 0);
    assert.equal(windows[0].end_tick, 10000);
    assert.deepEqual(windows[0].X, input.filter(row => row.time_ms < 10000).map(row => row.value));
  } finally { harness?.unmount(); platform.restore(); }
});

test('Replay FC gap detection uses the last delivered playback position after a device clock reset and a seek', async () => {
  const platform = makePlatform(); let harness;
  try {
    harness = makeHookHarness(useEcgReplay);
    const times = [1255000, 1255005, 1255010, 1255015, 1255020, 20, 25, 30, 35, 1832, 1837];
    await harness.value.loadCsvText(csv(rows(times.length).map((row, i) => ({ ...row, time_ms: times[i] }))), 'clock-reset.csv');
    harness.flush();
    const replay = () => harness.value.replayState;
    assert.equal(isFcReplayGap(replay()), false, 'preview alone cannot trigger a gap');
    harness.value.play(); harness.flush();
    for (const frame of [16, 4, 6, 11, 3]) {
      platform.frame(frame); harness.flush();
      assert.equal(isFcReplayGap(replay()), false, 'continuous rows on either device clock');
    }
    assert.equal(harness.value.analyticalIngestionRef.current.observation.getState().lastSample.time_ms, 35);
    assert.equal(replay().currentTimeMs, 40);
    assert.equal(replay().lastSamplePositionMs, 40);
    platform.frame(105); harness.flush();
    assert.equal(isFcReplayGap(replay()), true);
    assert.equal(replay().lastSamplePositionMs, 40);
    harness.value.pause(); harness.flush();
    harness.value.skipByMs(30); harness.flush();
    assert.equal(isFcReplayGap(replay()), true, 'seek within a recorded hole');
    harness.value.skipByMs(-145); harness.flush();
    assert.equal(isFcReplayGap(replay()), false, 'seek back onto the second clock after reset');
    harness.value.setSpeed(2); harness.flush(); harness.value.play(); harness.flush();
    platform.frame(1200); harness.flush();
    assert.equal(replay().status, 'finished');
    assert.equal(isFcReplayGap(replay()), false);
    assert.equal(replay().lastSamplePositionMs, replay().durationMs);
    harness.value.play(); harness.flush();
    assert.equal(replay().lastSamplePositionMs, null, 'playing again from EOF clears the last delivered position');
    harness.value.restart(); harness.flush();
    assert.equal(isFcReplayGap(replay()), false);
    assert.equal(replay().lastSamplePositionMs, null);
  } finally { harness?.unmount(); platform.restore(); }
});
const project = (w) => ({ start_tick: w.start_tick, end_tick: w.end_tick,
  X: w.X, samples: w.samples, availability: w.availability, reason_code: w.reason_code,
  technical_quality: w.technical_quality, expected: w.expected });

function observeWindows(ingress) {
  const output = [];
  const consumer = ingress.getConsumer();
  for (const name of ["ingest", "finish"]) {
    const original = consumer[name];
    consumer[name] = (...args) => {
      const result = original(...args);
      output.push(...result.windows.map(project));
      return result;
    };
  }
  return output;
}

async function runReplay({ speed, frameMs, discard = false }) {
  const platform = makePlatform();
  let harness;
  try {
    harness = makeHookHarness(useEcgReplay);
    const windows = observeWindows(harness.value.analyticalIngestionRef.current);
    await harness.value.loadCsvText(csv(rows()), "artificial.csv"); harness.flush();
    harness.value.setSpeed(speed); harness.flush();
    harness.value.play(); harness.flush();
    for (let i = 0; harness.value.replayState.status !== "finished"; i++) {
      assert.ok(i < 3000, "artificial replay must terminate");
      if (discard) harness.value.sampleBufferRef.current = [];
      platform.frame(frameMs); harness.flush();
    }
    assert.equal(harness.value.replayState.playedCount, 4010);
    assert.equal(harness.value.analyticalState.total_samples_received, 4010);
    assert.equal(harness.value.analyticalState.end_of_source, true);
    assert.equal(platform.frames.size, 0);
    assert.equal(windows.filter((w) => w.availability === "ready").length, 2);
    assert.equal(windows.at(-1).reason_code, "insufficient_data");
    assert.equal(windows.at(-1).samples.time_ticks.length, 10);
    return windows;
  } finally { harness?.unmount(); platform.restore(); }
}

test("actual replay hook preserves analytical windows across playback speeds, RAF groups and visual discards", async () => {
  const original = await runReplay({ speed: 1, frameMs: 100 });
  for (const variant of [{ speed: 0.5, frameMs: 333 }, { speed: 2, frameMs: 100 }, { speed: 4, frameMs: 17 },
    { speed: 8, frameMs: 5000, discard: true }]) {
    assert.deepEqual(await runReplay(variant), original);
  }
});

test("actual replay hook pause, seek-to-EOF, backward reconstruction and mode restoration preserve lifecycle", async () => {
  const platform = makePlatform();
  let harness;
  try {
    harness = makeHookHarness(useEcgReplay);
    const windows = observeWindows(harness.value.analyticalIngestionRef.current);
    await harness.value.loadCsvText(csv(rows()), "artificial.csv"); harness.flush();
    harness.value.play(); harness.flush(); platform.frame(3000); harness.flush();
    harness.value.pause(); harness.flush();
    const paused = harness.value.analyticalState.total_samples_received;
    platform.frame(9000); harness.flush();
    assert.equal(harness.value.analyticalState.total_samples_received, paused);
    assert.equal(platform.frames.size, 0);
    windows.length = 0;
    harness.value.seekToPercent(100); harness.flush();
    assert.equal(harness.value.replayState.status, "finished");
    assert.equal(harness.value.analyticalState.end_of_source, true);
    assert.equal(windows.at(-1).reason_code, "insufficient_data");
    const complete = windows.slice();
    windows.length = 0;
    harness.setProps({ enabled: false });
    harness.setProps({ enabled: true });
    assert.equal(harness.value.analyticalState.end_of_source, true);
    assert.deepEqual(windows, complete);
    const oldExecution = harness.value.analyticalState.execution_id;
    harness.value.seekToPercent(25); harness.flush();
    assert.notEqual(harness.value.analyticalState.execution_id, oldExecution);
    assert.equal(harness.value.analyticalState.end_of_source, false);
    assert.equal(harness.value.analyticalState.total_samples_received, 1003);
    harness.value.restart(); harness.flush();
    assert.equal(harness.value.analyticalState.total_samples_received, 0);
    assert.equal(harness.value.replayState.status, "ready");
  } finally { harness?.unmount(); platform.restore(); }
});

test("actual replay hook cannot keep an inactive source advancing behind a mode switch", async () => {
  const platform = makePlatform();
  let harness;
  try {
    harness = makeHookHarness(useEcgReplay);
    await harness.value.loadCsvText(csv(rows()), "artificial.csv"); harness.flush();
    harness.value.play(); harness.flush(); platform.frame(1000); harness.flush();
    harness.setProps({ enabled: false });
    const stopped = harness.value.replayState.playedCount;
    platform.frame(10000); harness.flush();
    assert.equal(harness.value.replayState.playedCount, stopped);
    assert.equal(harness.value.analyticalState.total_samples_received, 0);
    assert.equal(platform.frames.size, 0);
  } finally { harness?.unmount(); platform.restore(); }
});

test("actual replay hook rejects a late file read after source replacement and unmount cancels RAF", async () => {
  const platform = makePlatform();
  let harness;
  try {
    harness = makeHookHarness(useEcgReplay);
    let completeOldRead;
    const oldRead = harness.value.loadCsvFile({ name: "obsolete.csv", size: 1,
      text: () => new Promise((resolve) => { completeOldRead = resolve; }) });
    await harness.value.loadCsvText(csv(rows(10)), "current.csv"); harness.flush();
    completeOldRead(csv(rows())); await oldRead; harness.flush();
    assert.equal(harness.value.replayState.fileName, "current.csv");
    assert.equal(harness.value.replayState.loadedCount, 10);
    harness.value.play(); harness.flush();
    assert.equal(platform.frames.size, 1);
    harness.unmount(); harness = null;
    assert.equal(platform.frames.size, 0);
  } finally { harness?.unmount(); platform.restore(); }
});

test("el WebSocket identifica el primer lote retenido, el vaciado y la vuelta al directo", () => {
  const platform = makePlatform();
  const harness = makeHookHarness(useEcgWebSocket);
  try {
    const socket = platform.sockets[0];
    socket.open();
    const send = (index, timeMs, receivedAt, age, session = "A") => {
      socket.message({ type: "ecg_batch", device_id: "artificial", session_id: session,
        oldest_sample_age_ms: age, received_at: new Date(receivedAt).toISOString(),
        samples: [{ sample_index: index, time_ms: timeMs, value: 450 }] });
      harness.flush();
      return harness.value.monitorStats.liveBacklog;
    };
    assert.equal(send(100, 500, 10000, 91), false);
    assert.equal(send(101, 505, 14500, 92), true, "la edad inicial se tomó antes del envío bloqueado");
    assert.equal(send(102, 510, 14525, 4400), true);
    assert.equal(send(103, 515, 14550, 92), true, "continúan llegando lotes preparados antes del bloqueo");
    assert.equal(send(104, 5020, 14600, 92), false, "el extremo adquirido alcanza al recibido");
    assert.equal(send(105, 9020, 18600, 92), false, "la propia adquisición también avanzó cuatro segundos");
    assert.equal(send(106, 9025, 22600, 92, "B"), false, "otra sesión tiene su propio reloj");
    assert.equal(harness.value.sampleBufferRef.current.length, 7);
  } finally { harness.unmount(); platform.restore(); }
});

test("el retraso compara el fin de cada lote y descuenta toda la señal adquirida", () => {
  const platform = makePlatform();
  const harness = makeHookHarness(useEcgWebSocket);
  try {
    const socket = platform.sockets[0];
    socket.open();
    const send = (start, end, receivedAt) => {
      const samples = Array.from({ length: end - start + 1 }, (_, offset) => {
        const index = start + offset;
        return { sample_index: index, time_ms: index * 5, value: 450 };
      });
      socket.message({ type: "ecg_batch", device_id: "artificial", session_id: "A",
        oldest_sample_age_ms: 95, received_at: new Date(receivedAt).toISOString(), samples });
      harness.flush();
      return harness.value.monitorStats.liveBacklog;
    };
    assert.equal(send(81, 100, 10000), false);
    assert.equal(send(101, 120, 10599), false, "599 ms entre entregas menos 100 ms adquiridos dejan 499 ms");
    assert.equal(send(121, 140, 11200), true, "601 ms entre entregas menos 100 ms adquiridos dejan 501 ms");
  } finally { harness.unmount(); platform.restore(); }
});

test("actual WebSocket hook analyzes before retention and ignores obsolete callbacks across reconnect and mode change", () => {
  const platform = makePlatform();
  let harness;
  try {
    harness = makeHookHarness(useEcgWebSocket);
    const ingress = harness.value.analyticalIngestionRef.current;
    const windows = observeWindows(ingress);
    const first = platform.sockets[0]; first.open(); harness.flush();
    const obsoleteMessage = first.onmessage;
    const input = rows(MAX_BUFFER_SIZE + 2001);
    for (let index = 0; index < input.length; index += 32) {
      first.message(batch(input.slice(index, index + 32)));
    }
    harness.flush();
    assert.equal(harness.value.analyticalState.total_samples_received, input.length);
    assert.equal(harness.value.sampleBufferRef.current.length, MAX_BUFFER_SIZE);
    assert.ok(harness.value.monitorStats.droppedCount > 0);
    assert.ok(windows.filter((w) => w.availability === "ready").length >= 2);
    const beforeClear = harness.value.analyticalState;
    harness.value.clearSamples(); harness.flush();
    assert.deepEqual(harness.value.analyticalState, beforeClear);
    assert.equal(harness.value.sampleCount, 0);
    first.disconnect(); harness.flush();
    assert.equal(harness.value.connection.websocketPhase, "reconnecting");
    platform.advanceTimers(3000); harness.flush();
    assert.equal(platform.sockets.length, 2);
    const second = platform.sockets[1]; second.open(); harness.flush();
    obsoleteMessage({ data: JSON.stringify(batch(rows(2001))) }); harness.flush();
    assert.equal(harness.value.analyticalState.total_samples_received, 0);
    second.message(batch(rows(2001))); harness.flush();
    assert.equal(harness.value.analyticalState.total_samples_received, 2001);
    const lateMessage = second.onmessage;
    harness.setProps({ enabled: false });
    lateMessage({ data: JSON.stringify(batch(rows(2001))) }); harness.flush();
    assert.equal(harness.value.analyticalState.total_samples_received, 0);
    assert.equal(harness.value.connection.websocketPhase, "disabled");
    assert.equal(second.closed, true);
    assert.equal(platform.timers.size, 0);
  } finally { harness?.unmount(); platform.restore(); }
});

test("live device session changes invalidate inference before new windows, including a return on the same socket", () => {
  const platform = makePlatform(), events = [];
  let harness;
  try {
    harness = makeHookHarness(useEcgWebSocket, {
      onReset: reason => events.push(reason),
      onWindow: window => events.push(window.identity.device_session_id)
    });
    const socket = platform.sockets[0];
    socket.open();
    const samples = rows(2001);
    const packet = batch(samples);
    packet.session_id = 'A';
    packet.signal_epoch_id = 'original-epoch';
    packet.grid_origin_tick = 0;
    socket.message(packet);
    assert.deepEqual(events, ['reset', 'A']);

    // Session B first appears inside a batch. An ordinary sample gap within
    // B can affect its prediction, but does not start another session.
    socket.message({ ...packet, samples: samples.filter(row => row.sample_index !== 8)
      .map(row => ({ ...row, session_id: 'B' })) });
    assert.deepEqual(events, ['reset', 'A', 'source_changed', 'B']);

    // With no new inference requests (e.g. after STOP), the very first sample
    // from the original A still invalidates B. No completed window is needed.
    harness.setProps({ onWindow: undefined });
    socket.message({ ...packet, samples: [{ ...samples[0], session_id: 'B', sample_index: 2001, time_ms: 10005 }, samples[0]] });
    harness.flush();
    assert.deepEqual(events, ['reset', 'A', 'source_changed', 'B', 'source_changed']);
    assert.equal(harness.value.analyticalState.device_session_id, 'A');
    assert.equal(harness.value.analyticalState.total_samples_received, 1);
    assert.equal(platform.sockets.length, 1);
  } finally { harness?.unmount(); platform.restore(); }
});

test("actual WebSocket reconnect preserves explicit epoch anchors and rejects incomplete reconstruction and obsolete packets", () => {
  for (const origin of [0, 27000]) {
    const platform = makePlatform();
    let harness;
    try {
      harness = makeHookHarness(useEcgWebSocket);
      const first = platform.sockets[0]; first.open(); harness.flush();
      const packet = (start, count) => batch(rows(count).map((row, index) => ({ ...row,
        time_ms: origin + (start + index) * 5, sample_index: start + index,
        signal_epoch_id: "R3-hook-original-epoch", clock_id: "R3-hook-original-clock",
        ...(start === 0 && index === 0 ? { grid_origin_tick: origin } : {}) })));
      first.message(packet(0, 1001)); harness.flush();
      const original = harness.value.analyticalState;
      const obsolete = first.onmessage;
      first.disconnect(); harness.flush(); platform.advanceTimers(3000); harness.flush();
      const second = platform.sockets[1]; second.open(); harness.flush();
      obsolete({ data: JSON.stringify(packet(0, 2001)) }); harness.flush();
      assert.equal(harness.value.analyticalState.total_samples_received, 0);
      second.message(packet(1001, 2001)); harness.flush();
      const continued = harness.value.analyticalState;
      assert.equal(continued.signal_epoch_id, original.signal_epoch_id);
      assert.equal(continued.window_policy.grid_origin_tick, origin);
      assert.equal(continued.reason_code, "invalid_data");
      assert.equal(continued.reconstruction_verified, false);
      assert.ok(continued.flags.includes("reconstruction_not_verified"));
      assert.equal(continued.windows_emitted, 0);
      obsolete({ data: JSON.stringify(packet(0, 2001)) }); harness.flush();
      assert.deepEqual(harness.value.analyticalState, continued);
    } finally { harness?.unmount(); platform.restore(); }
  }
});

test("actual WebSocket reconnect without an original epoch starts a distinct observed segment rather than asserting original continuity", () => {
  const platform = makePlatform();
  let harness;
  try {
    harness = makeHookHarness(useEcgWebSocket);
    const first = platform.sockets[0]; first.open(); harness.flush();
    first.message(batch(rows(1001))); harness.flush();
    const oldEpoch = harness.value.analyticalState.signal_epoch_id;
    first.disconnect(); harness.flush(); platform.advanceTimers(3000); harness.flush();
    const second = platform.sockets[1]; second.open(); harness.flush();
    second.message(batch(rows(2001).map((row, index) => ({ ...row,
      time_ms: 5005 + index * 5, sample_index: 1001 + index })))); harness.flush();
    assert.notEqual(harness.value.analyticalState.signal_epoch_id, oldEpoch);
    assert.equal(harness.value.analyticalState.last_window.start_tick, 5005);
    assert.equal(harness.value.analyticalState.last_window.availability, "ready");
  } finally { harness?.unmount(); platform.restore(); }
});

test("the replay selection owner can invalidate a pending file read without publishing a stale success or error", async () => {
  for (const fail of [false, true]) {
    const platform = makePlatform();
    let harness;
    try {
      harness = makeHookHarness(useEcgReplay);
      let finishRead;
      const pending = harness.value.loadCsvFile({ name: "R4-obsolete.csv", size: 10,
        text: () => new Promise((resolve, reject) => { finishRead = fail ? reject : resolve; }) });
      harness.flush();
      assert.equal(harness.value.replayState.loading, true);
      harness.value.invalidatePendingLoad(); harness.flush();
      assert.equal(harness.value.replayState.loading, false);
      assert.equal(harness.value.replayState.status, "idle");
      finishRead(fail ? new Error("R4 artificial stale failure") : csv(rows()));
      await pending; harness.flush();
      assert.equal(harness.value.replayState.loadedCount, 0);
      assert.equal(harness.value.replayState.status, "idle");
      assert.equal(harness.value.replayState.error, null);
      assert.equal(harness.value.analyticalState.total_samples_received, 0);
    } finally { harness?.unmount(); platform.restore(); }
  }
});

function makeCanvas(width, height) {
  const calls = [];
  const context = new Proxy({}, {
    get(target, name) {
      if (!(name in target)) target[name] = (...args) => {
        for (const arg of args) if (typeof arg === "number") assert.ok(Number.isFinite(arg));
        calls.push(name === "stroke" ? [name, target.strokeStyle] : [name, ...args]);
      };
      return target[name];
    }
  });
  return { width: 0, height: 0, style: {}, parentElement: { clientWidth: width, clientHeight: height },
    getContext(type) { assert.equal(type, "2d"); return context; }, calls };
}

test("actual monitor draw path leaves analytical windows unchanged across viewport, DPR, visible duration and redraw grouping", async () => {
  const platform = makePlatform();
  let replay, monitor;
  try {
    replay = makeHookHarness(useEcgReplay);
    const windows = observeWindows(replay.value.analyticalIngestionRef.current);
    await replay.value.loadCsvText(csv(rows()), "artificial.csv"); replay.flush();
    const canvas = makeCanvas(900, 380);
    monitor = makeHookHarness(EcgMonitor, { sampleBufferRef: replay.value.sampleBufferRef,
      sampleCount: 0, lastSample: null, dataSourceMode: "replay", replayState: replay.value.replayState,
      windowSeconds: 8 }, { canvas });
    replay.value.play(); replay.flush();
    const variants = [{ width: 280, height: 210, dpr: 1, seconds: 2, delta: 17 },
      { width: 1300, height: 700, dpr: 2, seconds: 30, delta: 250 },
      { width: 640, height: 320, dpr: 3, seconds: 8, delta: 1000 }];
    for (let i = 0; replay.value.replayState.status !== "finished"; i++) {
      assert.ok(i < 300);
      const v = variants[i % variants.length];
      canvas.parentElement.clientWidth = v.width; canvas.parentElement.clientHeight = v.height;
      platform.window.devicePixelRatio = v.dpr;
      const before = structuredClone(replay.value.analyticalIngestionRef.current.getState());
      monitor.setProps({ sampleCount: replay.value.sampleCount, lastSample: replay.value.lastSample,
        windowSeconds: v.seconds, scaleMode: i % 2 ? "full" : "auto", showGrid: i % 2 === 0,
        showPeakMarkers: i % 3 === 0, colorMode: i % 2 ? "light" : "dark" });
      assert.deepEqual(replay.value.analyticalIngestionRef.current.getState(), before);
      platform.frame(v.delta); replay.flush(); monitor.flush();
    }
    platform.frame(16);
    assert.ok(canvas.calls.some(([name]) => name === "lineTo"));
    assert.ok(canvas.calls.some(([name]) => name === "setTransform"));
    assert.ok(canvas.width > canvas.parentElement.clientWidth);
    assert.deepEqual(windows, await runReplay({ speed: 1, frameMs: 100 }));
  } finally { monitor?.unmount(); replay?.unmount(); platform.restore(); }
});


test("fidelity: canvas never fabricates an X coordinate for missing original timestamps", () => {
  const platform = makePlatform(); let monitor;
  try {
    const input = [{ value: 500, time_ms: 0 }, { value: 700, time_ms: null }, { value: 501, time_ms: 10 }];
    const canvas = makeCanvas(900, 380);
    monitor = makeHookHarness(EcgMonitor, { sampleBufferRef: { current: input }, sampleCount: 3,
      lastSample: input.at(-1), dataSourceMode: "replay", scaleMode: "full", showGrid: false }, { canvas });
    platform.frame(16);
    // With no grid, the 2x2 rectangles are isolated signal samples, never the background.
    const points = canvas.calls.filter(([name, , , w, h]) => name === "fillRect" && w === 2 && h === 2);
    assert.equal(points.length, 2, "only the two original clocked points may be drawn");
  } finally { monitor?.unmount(); platform.restore(); }
});

function strokedPaths(calls, color) {
  const paths = [];
  let path = [];
  for (const call of calls) {
    const [method, argument] = call;
    if (method === 'beginPath') path = [];
    if (method === 'moveTo' || method === 'lineTo') path.push(call);
    if (method === 'stroke' && argument === color) paths.push(...path);
  }
  return paths;
}

test("fidelity: canvas strokes valid runs separately and only shows the latest timeline after a reset", () => {
  for (const kind of ['gap', 'NaN', 'clock', 'index', 'epoch', 'duplicate', 'regression']) {
    const platform = makePlatform(); let monitor;
    try {
      const input = rows(6).map((row, i) => ({
        ...row, value: i < 3 ? 0 : 1023, device_id: 'fixture', session_id: 'one'
      }));
      if (kind === 'NaN') input[2].value = NaN;
      if (kind === 'clock') input[2].time_ms = null;
      for (const row of input.slice(3)) {
        if (kind === 'gap') row.time_ms += 100;
        if (kind === 'index') row.sample_index += 5;
        if (kind === 'epoch') row.session_id = 'two';
        if (kind === 'duplicate') row.time_ms -= 5;
        if (kind === 'regression') row.time_ms -= 15;
      }
      const signalColor = '#012345';
      platform.window.getComputedStyle = () => ({
        getPropertyValue: key => key === '--monitor-signal' ? signalColor : ''
      });
      const saved = structuredClone(input), canvas = makeCanvas(900, 380);
      monitor = makeHookHarness(EcgMonitor, { sampleBufferRef: { current: input }, sampleCount: input.length,
        lastSample: input.at(-1), dataSourceMode: 'replay', scaleMode: 'full', showGrid: false,
        windowSeconds: 8 }, { canvas });
      platform.frame(16);
      const trace = strokedPaths(canvas.calls, signalColor);
      assert.ok(trace.length > 0, `missing ECG stroke: ${kind}`);
      const [, left, top, width, height] = canvas.calls.find(([method]) => method === 'rect');
      const startTime = input.at(-1).time_ms - 8000;
      const runs = [[3, 4, 5]];
      if (kind === 'gap' || kind === 'index') runs.unshift([0, 1, 2]);
      if (kind === 'NaN' || kind === 'clock') runs.unshift([0, 1]);
      const expected = runs.flatMap(run => run.map((index, offset) => [
        offset === 0 ? 'moveTo' : 'lineTo',
        left + ((input[index].time_ms - startTime) / 8000) * width,
        input[index].value === 0 ? top + height : top
      ]));
      assert.deepEqual(trace, expected, kind);
      assert.deepEqual(input, saved);
    } finally { monitor?.unmount(); platform.restore(); }
  }
});

test("fidelity: original extrema survive autoscale; missing clock cannot drive its range", () => {
  const platform = makePlatform(); let monitor;
  try {
    const input = rows(20).map((r,i) => ({...r, value: i===5 ? 0 : i===10 ? 1023 : 500}));
    const canvas = makeCanvas(900, 380);
    monitor = makeHookHarness(EcgMonitor, { sampleBufferRef: {current:input}, sampleCount:20,
      lastSample:input.at(-1), dataSourceMode:'replay', showGrid:false }, {canvas});
    platform.frame(16);
    const path = canvas.calls.filter(([name])=>name==='lineTo');
    assert.ok(path.some(([, , y])=>y===10), 'ADC 1023 remains visible');
    assert.ok(path.some(([, , y])=>y===350), 'ADC 0 remains visible');
    const before=structuredClone(canvas.calls); canvas.calls.length=0;
    input.push({value:1e9,time_ms:null});
    monitor.setProps({sampleCount:21,lastSample:input.at(-1)});platform.frame(16);
    assert.deepEqual(canvas.calls,before,'unclocked point neither drawn nor used for scale');
  } finally { monitor?.unmount(); platform.restore(); }
});

test("fidelity: RAW/derived and 5/8/10/20 seconds leave original X, FC/RR and analytical windows exact", async () => {
  const platform=makePlatform(); let replay,monitor;
  try {
    replay=makeHookHarness(useEcgReplay);const windows=observeWindows(replay.value.analyticalIngestionRef.current);
    await replay.value.loadCsvText(csv(rows()),'fidelity-artificial.csv');replay.flush();
    replay.value.seekToPercent(100);replay.flush();
    const ingress=replay.value.analyticalIngestionRef.current, raw=replay.value.sampleBufferRef;
    const original=structuredClone({raw:raw.current,windows,state:ingress.getState(),pulse:ingress.observation.pulseBufferRef.current});
    const canvas=makeCanvas(900,380);
    monitor=makeHookHarness(EcgMonitor,{sampleBufferRef:raw,sampleCount:raw.current.length,lastSample:raw.current.at(-1),dataSourceMode:'replay'}, {canvas});
    for(const visualFilter of [false,true,false])for(const windowSeconds of [5,8,10,20]){
      monitor.setProps({visualFilter,windowSeconds,sampleBufferRef:visualFilter?ingress.observation.filteredBufferRef:raw});platform.frame(16);
      assert.deepEqual({raw:raw.current,windows,state:ingress.getState(),pulse:ingress.observation.pulseBufferRef.current},original);
    }
  }finally{monitor?.unmount();replay?.unmount();platform.restore();}
});

test("fidelity: frozen live trace does not follow arriving samples; unfreeze uses current data", () => {
  const platform=makePlatform();let monitor;
  try{
    const ref={current:rows(50)}, canvas=makeCanvas(900,380);
    monitor=makeHookHarness(EcgMonitor,{sampleBufferRef:ref,sampleCount:50,lastSample:ref.current.at(-1),dataSourceMode:'live',visualizationPaused:true,showGrid:false},{canvas});platform.frame(16);
    const frozen=structuredClone(canvas.calls);canvas.calls.length=0;
    ref.current.push(...rows(10).map((r,i)=>({...r,time_ms:250+i*5,sample_index:50+i,value:900})));
    monitor.setProps({sampleCount:60,lastSample:ref.current.at(-1)});platform.frame(16);
    assert.equal(canvas.calls.length,0, 'arrivals do not redraw frozen view');
    monitor.setProps({windowSeconds:10});platform.frame(16);assert.equal(ref.current.length,60);
    canvas.calls.length=0;monitor.setProps({visualizationPaused:false});platform.frame(16);
    assert.notDeepEqual(canvas.calls,frozen);
  }finally{monitor?.unmount();platform.restore();}
});

test("fidelity: an unclocked future point cannot expose future values to autoscale", () => {
  const platform=makePlatform();let monitor;
  try {
    const input=rows(201);input[180].value=1023; // t=900, beyond initial live cursor t=850.
    const canvas=makeCanvas(900,380);
    const props={sampleBufferRef:{current:input},sampleCount:201,lastSample:input.at(-1),dataSourceMode:'live',showGrid:false};
    monitor=makeHookHarness(EcgMonitor,props,{canvas});platform.frame(16);
    const expected=structuredClone(canvas.calls);monitor.unmount();canvas.calls.length=0;
    const withUnknown=input.map(r=>({...r}));withUnknown[190].time_ms=null;
    monitor=makeHookHarness(EcgMonitor,{...props,sampleBufferRef:{current:withUnknown}},{canvas});platform.frame(16);
    assert.deepEqual(canvas.calls,expected,'neither the future outlier nor its neighbouring missing clock may affect the current view');
  } finally {monitor?.unmount();platform.restore();}
});

test('retained transport warning cannot populate live buffers or refresh pulse; normal input recovers', () => {
  const platform = makePlatform(); let harness;
  try {
    harness = makeHookHarness(useEcgWebSocket);
    const ws = platform.sockets[0]; ws.open(); harness.flush();
    const before = structuredClone(harness.value.monitorStats);
    ws.message({ type: 'mqtt_status', mqtt_connected: true, error_code: 'MQTT_RETAINED_IGNORED',
      error: 'Mensaje MQTT retenido ignorado: no acredita adquisición en directo.' }); harness.flush();
    assert.match(harness.value.connection.lastMqttError, /retenido ignorado/);
    assert.equal(harness.value.connection.mqttConnected, true);
    assert.deepEqual(harness.value.monitorStats, before);
    assert.equal(harness.value.sampleBufferRef.current.length, 0);
    assert.equal(harness.value.analyticalIngestionRef.current.observation.getState().retainedPulse, 0);
    ws.message(batch(rows(10))); harness.flush();
    assert.equal(harness.value.connection.lastMqttError, null);
    assert.equal(harness.value.monitorStats.receivedCount, 10);
  } finally { harness?.unmount(); platform.restore(); }
});


test("actual replay hook marks mode/seek reconstruction so own inference only receives newly played closed windows", async () => {
  const platform = makePlatform(), observed = [], forwarded = [];
  let harness;
  try {
    harness = makeHookHarness(useEcgReplay, {onWindow(window, context) {
      observed.push({window, context});
      // The own-model caller distinguishes prefix restoration; the historical
      // analytical consumer still receives and reconstructs every original row.
      if (!context?.reconstruction) forwarded.push(window);
    }});
    await harness.value.loadCsvText(csv(rows(8001)), "artificial-own-reconstruction.csv");harness.flush();
    harness.value.play();harness.flush();platform.frame(20050);harness.flush();
    harness.value.pause();harness.flush();
    assert.deepEqual(forwarded.map(w=>w.start_tick),[0,10000]);
    const received=harness.value.analyticalState.total_samples_received;
    observed.length=0;harness.setProps({enabled:false});harness.setProps({enabled:true});
    assert.equal(harness.value.replayState.status,'paused');
    assert.equal(harness.value.analyticalState.total_samples_received,received);
    assert.equal(observed.length,2);assert.ok(observed.every(row=>row.context.reconstruction));
    assert.equal(forwarded.length,2);assert.equal(platform.frames.size,0);
    harness.value.play();harness.flush();platform.frame(10050);harness.flush();
    harness.value.pause();harness.flush();assert.deepEqual(forwarded.map(w=>w.start_tick),[0,10000,20000]);
    observed.length=0;harness.value.seekToPercent(75);harness.flush();
    assert.ok(observed.length>=3);assert.ok(observed.every(row=>row.context.reconstruction));
    assert.equal(forwarded.length,3);assert.equal(platform.frames.size,0);
    harness.value.restart();harness.flush();assert.equal(forwarded.length,3);
    assert.equal(harness.value.analyticalState.total_samples_received,0);
    harness.value.play();harness.flush();platform.frame(10050);harness.flush();
    assert.equal(forwarded.length,4);assert.equal(forwarded.at(-1).start_tick,0);
    assert.notEqual(forwarded.at(-1).execution_id,forwarded[0].execution_id);
  } finally {harness?.unmount();platform.restore();}
});

test('v2 actual replay consumer pauses, seeks, resets and resumes without inferring reconstructed prefixes',async()=>{
  const {createInferenceClient,isOwnModelId,windowBinding}=await import('./inferenceClient.js');
  const model={id:'own-nafib-multiscale-v2',version:'20261030-v2',kind:'own_experimental',hash:'a'.repeat(64),
    manifest_sha256:'b'.repeat(64),authorized:true,loaded:true,preparation_ref:'fixture',preparation_sha256:'c'.repeat(64),
    decision_policy_id:'artificial-hook-policy',decision_policy_sha256:'d'.repeat(64),service_revision:'own-nafib-service/2.0.0',decision_delta:-1};
  const identity=Object.fromEntries(['decision_policy_id','decision_policy_sha256','service_revision','preparation_sha256'].map(key=>[key,model[key]]));
  const requests=[],platform=makePlatform();let harness;
  const client=createInferenceClient({request:async(_path,options)=>{
    const req=JSON.parse(options.body),w=req.window;requests.push(req);
    return {request_id:req.request_id,generation:req.generation,model_id:model.id,model_version:model.version,model_hash:model.hash,
      ...identity,binding:windowBinding(w),result:{contract_version:w.contract_version,result_id:`fixture-${requests.length}`,execution_id:w.execution_id,
        window_ref:w.window_id,source_ref:w.source_ref,signal_epoch_id:w.signal_epoch_id,clock_id:w.clock_id,
        interval:{start_tick:w.start_tick,end_tick:w.end_tick},decision_time:w.decision_time,model_ref:`${model.id}/${model.version}/sha256:${model.hash}`,
        ...identity,status:'unavailable',reason_code:'incompatible_input',detail_code:'artificial_worker_without_weights',predicted_class:null,
        scores:null,technical_label:null,result_kind:'model',execution_evidence:null}};
  }});
  const drain=async()=>{for(let i=0;i<15;i++)await Promise.resolve();};
  try{
    client.configure(model);
    harness=makeHookHarness(useEcgReplay,{onWindow:(w,context)=>{
      if(!(isOwnModelId(model.id)&&context?.reconstruction))client.submitWindow(w);
    },onReset:reason=>client.reset(reason)});
    await harness.value.loadCsvText(csv(rows(8001)),'artificial-v2-incremental.csv');harness.flush();
    harness.value.play();harness.flush();platform.frame(20050);harness.flush();await drain();
    harness.value.pause();harness.flush();assert.deepEqual(requests.map(r=>r.window.start_tick),[0,10000]);
    const count=requests.length;platform.frame(1000);harness.flush();await drain();assert.equal(requests.length,count);
    harness.setProps({enabled:false});harness.setProps({enabled:true});await drain();assert.equal(requests.length,count);
    harness.value.seekToPercent(75);harness.flush();await drain();assert.equal(requests.length,count);
    harness.value.restart();harness.flush();await drain();assert.equal(requests.length,count);
    harness.value.play();harness.flush();platform.frame(10050);harness.flush();await drain();
    assert.equal(requests.length,count+1);assert.equal(requests.at(-1).window.start_tick,0);
    assert.notEqual(requests.at(-1).window.execution_id,requests[0].window.execution_id);
    assert.equal(client.getState().results.at(-1).result.predicted_class,null,'Artificial worker never invents a clinical class');
  }finally{harness?.unmount();client.dispose();platform.restore();}
});
