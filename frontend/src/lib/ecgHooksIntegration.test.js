import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transformSync } from "rolldown/utils";
import { MAX_BUFFER_SIZE } from "./ecgStream.js";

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
  for (const variant of [{ speed: 0.5, frameMs: 333 }, { speed: 4, frameMs: 17 },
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
        calls.push([name, ...args]);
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
