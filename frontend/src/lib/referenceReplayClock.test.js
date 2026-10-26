import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { createInferenceClient, windowBinding } from "./inferenceClient.js";
import { createResearchService } from "../../../backend/src/research/researchService.js";

// Production hook, controller, consumer and client; only React scheduling,
// monotonic clock/RAF and HTTP bindings are fabricated. This is a CPU test,
// not React DOM or browser validation. The bundle comes from authentic #125.
const KEY = "__issue142ReferenceClock";
const moduleUrl = source => `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const reactUrl = moduleUrl(["useRef", "useState", "useMemo", "useCallback", "useEffect"]
  .map(name => `export const ${name} = (...args) => globalThis.${KEY}.current.${name}(...args);`).join("\n"));
const hookFile = new URL("../hooks/useReferenceReplay.js", import.meta.url);
const source = (await readFile(hookFile, "utf8")).replace(/from\s+(["'])([^"']+)\1/g, (_match, _quote, specifier) =>
  `from ${JSON.stringify(specifier === "react" ? reactUrl : new URL(specifier, hookFile).href)}`);
const { useReferenceReplay } = await import(moduleUrl(source));
const service = createResearchService({ repoRoot: new URL("../../..", import.meta.url).pathname, isolated: true });
const payload = await service.example("reference-201");
const model = service.capabilities().models.find(entry => entry.id === "fixture-v1");
const sameDeps = (a, b) => a?.length === b?.length && a.every((item, i) => Object.is(item, b[i]));
const settle = () => new Promise(resolve => setImmediate(resolve));

function environment() {
  const saved = new Map(), frames = new Map(); let now = 0, serial = 0;
  const set = (name, value) => {
    saved.set(name, Object.getOwnPropertyDescriptor(globalThis, name));
    Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
  };
  set(KEY, { current: null });
  set("performance", { now: () => now });
  set("window", { requestAnimationFrame(callback) { const id = ++serial; frames.set(id, callback); return id; },
    cancelAnimationFrame(id) { frames.delete(id); } });
  set("fetch", async () => ({ ok: true, status: 200, json: async () => structuredClone(payload) }));
  return { frames,
    frame(delta = 16) { now += delta; const callbacks = [...frames.values()]; frames.clear(); callbacks.forEach(callback => callback(now)); },
    restore() { for (const [name, descriptor] of saved) {
      if (descriptor) Object.defineProperty(globalThis, name, descriptor); else delete globalThis[name];
    } }
  };
}
function hook(props) {
  function ReferenceReplayFixture() { return useReferenceReplay(props); }
  const slots = []; let cursor = 0, dirty = false, effects = [];
  const h = {
    value: null,
    useRef(initial) { const index = cursor++; return slots[index] ||= { current: initial }; },
    useState(initial) {
      const index = cursor++;
      if (!slots[index]) { const slot = { value: typeof initial === "function" ? initial() : initial };
        slot.set = next => { const value = typeof next === "function" ? next(slot.value) : next;
          if (!Object.is(value, slot.value)) { slot.value = value; dirty = true; } }; slots[index] = slot; }
      return [slots[index].value, slots[index].set];
    },
    useMemo(factory, deps) { const index = cursor++;
      if (!slots[index] || !sameDeps(slots[index].deps, deps)) slots[index] = { value: factory(), deps };
      return slots[index].value; },
    useCallback(callback, deps) { return h.useMemo(() => callback, deps); },
    useEffect(effect, deps) { const index = cursor++;
      if (!slots[index] || !sameDeps(slots[index].deps, deps)) {
        const cleanup = slots[index]?.cleanup, slot = { deps }; slots[index] = slot;
        effects.push(() => { cleanup?.(); slot.cleanup = effect(); });
      }
    },
    flush() { let passes = 0; do {
      assert.ok(++passes < 30); cursor = 0; dirty = false; effects = [];
      globalThis[KEY].current = h;
      try { h.value = ReferenceReplayFixture(); } finally { globalThis[KEY].current = null; }
      effects.forEach(effect => effect());
    } while (dirty); return h.value; },
    unmount() { slots.forEach(slot => slot.cleanup?.()); }
  };
  h.flush(); return h;
}
async function setup(speed = 1, onWindow, onReset) {
  const platform = environment(), h = hook({ enabled: true, onWindow, onReset });
  await h.value.loadExample("reference-201"); h.flush();
  h.value.setSpeed(speed); h.flush(); h.value.play(); h.flush();
  platform.frame(12000 / speed); h.flush();
  assert.equal(h.value.replayState.currentTimeMs, 12000);
  return { platform, h, close() { h.unmount(); platform.restore(); } };
}
const near = (value, expected) => assert.ok(Math.abs(value - expected) < 0.00001, `${value} should equal ${expected}`);

for (const speed of [0.5, 1, 2]) {
  for (const target of [5000, 18000]) test(`#142 playing seek ${target}ms at ${speed}x reanchors NEXT frame`, async () => {
    const ctx = await setup(speed); const { h, platform } = ctx;
    try {
      h.value.seekToPercent(target / 250); h.flush(); near(h.value.replayState.currentTimeMs, target);
      platform.frame(16); h.flush(); near(h.value.replayState.currentTimeMs, target + 16 * speed);
      assert.equal(h.value.replayState.status, "playing");
    } finally { ctx.close(); }
  });
}
test("#142 skip buttons and consecutive seeks keep the latest playing anchor", async () => {
  const ctx = await setup(); const { h, platform } = ctx;
  try {
    h.value.skipByMs(-5000); h.flush(); platform.frame(16); h.flush(); near(h.value.replayState.currentTimeMs, 7016);
    h.value.skipByMs(5000); h.flush(); platform.frame(16); h.flush(); near(h.value.replayState.currentTimeMs, 12032);
    h.value.seekToPercent(20); h.value.seekToPercent(72); h.value.seekToPercent(24); h.flush();
    platform.frame(16); h.flush(); near(h.value.replayState.currentTimeMs, 6016);
  } finally { ctx.close(); }
});
test("#142 pause, speed change, restart and EOF retain clock and cancel obsolete RAF", async () => {
  const ctx = await setup(); const { h, platform } = ctx;
  try {
    h.value.pause(); h.flush(); h.value.seekToPercent(20); h.flush(); platform.frame(16); h.flush(); near(h.value.replayState.currentTimeMs, 5000);
    h.value.play(); h.flush(); const oldFrame = [...platform.frames.values()][0];
    h.value.setSpeed(2); h.flush(); oldFrame(100000); h.flush(); near(h.value.replayState.currentTimeMs, 5000);
    platform.frame(16); h.flush(); near(h.value.replayState.currentTimeMs, 5032);
    h.value.restart(); h.flush(); platform.frame(16); h.flush(); near(h.value.replayState.currentTimeMs, 0);
    assert.equal(platform.frames.size, 0);
    h.value.play(); h.flush(); h.value.seekToPercent(99.96); h.flush(); platform.frame(16); h.flush();
    near(h.value.replayState.currentTimeMs, 25000); assert.equal(h.value.replayState.status, "finished"); assert.equal(platform.frames.size, 0);
  } finally { ctx.close(); }
});
test("#142 playing seek invalidates real client generation, late result and duplicate windows", async () => {
  const pending = [], windows = [];
  const client = createInferenceClient({ request: (_path, options) => new Promise(resolve => pending.push({ request: JSON.parse(options.body), resolve })) });
  client.configure(model); client.setExample(payload);
  const ctx = await setup(1, window => { windows.push(window); client.submitWindow(window); }, reason => client.reset(reason));
  const { h, platform } = ctx;
  try {
    assert.equal(pending.length, 1); const original = pending[0], generation = client.getState().generation;
    h.value.seekToPercent(20); h.flush(); assert.ok(client.getState().generation > generation);
    original.resolve(await service.infer(original.request)); await settle(); assert.equal(client.getState().results.length, 0);
    const count = windows.length; platform.frame(16); h.flush();
    near(h.value.replayState.currentTimeMs, 5016); assert.equal(windows.length, count);
    h.value.seekToPercent(72); h.flush(); const current = pending.at(-1);
    assert.notEqual(current.request.generation, original.request.generation);
    current.resolve(await service.infer(current.request)); await settle();
    assert.equal(client.getState().results.length, 1);
    assert.deepEqual(client.getState().results[0].binding, windowBinding(windows.at(-1)));
    const emitted = windows.length; platform.frame(16); h.flush(); assert.equal(windows.length, emitted);
    assert.equal(client.getState().results.length, 1);
  } finally { client.dispose(); ctx.close(); }
});
