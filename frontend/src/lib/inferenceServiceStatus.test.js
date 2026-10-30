import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { ApiRequestError } from "./apiConfig.js";

// Production hook/client/API with a deterministic CPU hook scheduler and
// controlled HTTP promises. These snapshots are negative technical fixtures,
// never scientific equivalence or model execution evidence.
const KEY = "__issue142StatusFixture";
const dataUrl = source => `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const react = dataUrl(["useRef", "useState", "useEffect", "useCallback"].map(name =>
  `export const ${name} = (...args) => globalThis.${KEY}.current.${name}(...args);`).join("\n"));
const hookPath = new URL("../hooks/useInferenceService.js", import.meta.url);
const source = (await readFile(hookPath, "utf8")).replace(/from\s+(["'])([^"']+)\1/g,
  (_match, _quote, specifier) => `from ${JSON.stringify(specifier === "react" ? react : new URL(specifier, hookPath).href)}`);
const { useInferenceService } = await import(dataUrl(source));
const model = { id: "fixture-v1", kind: "fixture", version: "1.0.0", hash: "a".repeat(64) };
const comparisonModel = { id: "manufactured-fcn", kind: "fixture_fcn", version: "artificial-status-only", hash: "b".repeat(64) };
const snapshot = (status, count, { auth = "c", manifest = "d", sources = [] } = {}) => ({
  activated: true, descriptor: { authorization_sha256: auth.repeat(64), manifest_sha256: manifest.repeat(64), kind: "fixture" },
  campaign: { status, forwards_reserved: count }, model: comparisonModel, sources
});
const notStarted = () => ({ activated: false, descriptor: null, campaign: { status: "NOT_PREPARED", forwards_reserved: 0 }, sources: [], model: null });
const sources = [{ fixture: "artificial-source-100" }, { fixture: "artificial-source-203" }];
const drain = async () => { for (let i = 0; i < 35; i += 1) await Promise.resolve(); };
const json = value => ({ ok: true, status: 200, json: async () => value });
const capabilities = () => ({ contract_version: "ecg_signal_inference/1.0.0", service_version: "issue142/1.0.0",
  status: "operational", models: [model, comparisonModel] });
function StatusFixture() { return useInferenceService(); }

function harness() {
  const slots = [];
  let cursor = 0, dirty = true, effects = [], mounted = true;
  const h = { value: null, writesAfterUnmount: 0,
    useRef(initial) { const i = cursor++; slots[i] ||= { current: initial }; return slots[i]; },
    useState(initial) {
      const i = cursor++;
      if (!slots[i]) slots[i] = { value: typeof initial === "function" ? initial() : initial,
        set(next) {
          if (!mounted) { h.writesAfterUnmount += 1; return; }
          const value = typeof next === "function" ? next(slots[i].value) : next;
          if (!Object.is(value, slots[i].value)) { slots[i].value = value; dirty = true; }
        } };
      return [slots[i].value, slots[i].set];
    },
    useCallback(callback, deps) {
      const i = cursor++;
      if (!slots[i] || !deps.every((x, j) => Object.is(x, slots[i].deps[j]))) slots[i] = { value: callback, deps };
      return slots[i].value;
    },
    useEffect(effect, deps) {
      const i = cursor++;
      if (!slots[i] || !deps.every((x, j) => Object.is(x, slots[i].deps[j]))) {
        const old = slots[i]; slots[i] = { deps, effect, cleanup: null };
        effects.push(() => { old?.cleanup?.(); slots[i].cleanup = effect(); });
      }
    },
    flush() {
      let turns = 0;
      while (dirty) {
        assert.ok(turns++ < 30, "hook state settles without polling");
        dirty = false; cursor = 0; effects = []; globalThis[KEY].current = h;
        try { h.value = StatusFixture(); } finally { globalThis[KEY].current = null; }
        effects.forEach(effect => effect());
      }
      return h.value;
    },
    unmount() { slots.forEach(slot => slot?.cleanup?.()); mounted = false; },
    replayEffects() {
      // React StrictMode cleanup -> setup on the same refs/state.
      slots.forEach(slot => slot?.cleanup?.());
      slots.forEach(slot => { if (slot?.effect) slot.cleanup = slot.effect(); });
      h.flush();
    }
  };
  h.flush(); return h;
}

async function fixture(run, {withOwnModel = false} = {}) {
  const savedFetch = globalThis.fetch, savedFixture = globalThis[KEY];
  const requests = [];
  let holdCapabilities = false;
  let ownLoaded = true;
  const ownModel = () => ({id:'own-nafib-multiscale-v1',kind:'own_experimental',version:'20261030-v1',hash:'e'.repeat(64),
    authorized:true,loaded:ownLoaded,available:ownLoaded});
  const currentCapabilities = () => withOwnModel ? {...capabilities(),models:[...capabilities().models,ownModel()]} : capabilities();
  globalThis[KEY] = { current: null };
  globalThis.fetch = (url, options = {}) => {
    const path = new URL(url).pathname;
    if (path === "/api/inference/capabilities" && !holdCapabilities) return Promise.resolve(json(currentCapabilities()));
    holdCapabilities = false;
    let resolve, reject;
    const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
    const request = { path, options, done: false,
      resolve(value) { request.done = true; resolve(json(value)); },
      reject(error = new Error("Artificial late HTTP error")) { request.done = true; reject(error); } };
    requests.push(request);
    // Deliberately ignore AbortSignal: guards must reject stale completions even
    // when a transport cannot be cancelled or has already received the body.
    return promise;
  };
  const h = harness(); await drain(); h.flush();
  const env = {
    h, requests,
    setOwnLoaded(value) { ownLoaded = value; },
    holdNextCapabilities() { holdCapabilities = true; },
    statuses: () => requests.filter(r => r.path.endsWith("/status")),
    pending: path => requests.findLast(r => r.path === path && !r.done),
    async settle(request, value, reject = false) {
      if (reject) request.reject(value); else request.resolve(value);
      await drain(); h.flush();
    },
    async boot(value = snapshot("PENDING", 0)) { await env.settle(env.statuses()[0], value); },
    async prepare(value = snapshot("PENDING", 0, { sources })) {
      const result = h.value.prepareComparison("artificial"); await drain();
      await env.settle(env.pending("/api/inference/equivalence/start"), value);
      await env.settle(env.statuses().at(-1), { ...value, sources: [] });
      await result; h.flush();
    }
  };
  try { await run(env); }
  finally {
    h.unmount(); requests.filter(r => !r.done).forEach(r => r.resolve(notStarted()));
    await drain(); globalThis.fetch = savedFetch;
    if (savedFixture === undefined) delete globalThis[KEY]; else globalThis[KEY] = savedFixture;
  }
}

test('own seek cancellation refreshes resident availability and enables only explicit reloading', async () => fixture(async env => {
  await env.boot(notStarted());env.h.value.setModelId('own-nafib-multiscale-v1');await drain();env.h.flush();
  await env.settle(env.statuses().at(-1),notStarted());
  const {createEcgIngestion}=await import('./ecgIngestion.js');
  const pipeline=createEcgIngestion({sourceId:'fabricated-own-hook'});
  const w=pipeline.ingestMessage({type:'ecg_batch',device_id:'FABRICATED',session_id:'fixture',samples:Array.from({length:2001},(_,i)=>({
    sample_index:i,time_ms:i*5,value:500+30*Math.sin(i/10),source:'A0',lead:'unknown',acquisition_sampling_rate_hz:200}))}).windows[0];
  env.h.value.submitWindow(w);await drain();env.h.flush();
  const old=env.pending('/api/inference/windows');assert.ok(old);
  env.setOwnLoaded(false);env.h.value.reset('seek');await drain();env.h.flush();
  await env.settle(env.statuses().at(-1),notStarted());
  assert.equal(env.h.value.serviceState.capabilities.models.find(m=>m.kind==='own_experimental').loaded,false);
  assert.equal(env.requests.filter(r=>r.path==='/api/inference/model/load').length,0,'No automatic weight load');
  await env.settle(old,{stale:'artificial old response'});assert.equal(env.h.value.state.results.length,0);
  const loading=env.h.value.loadOwnModel();await drain();env.setOwnLoaded(true);
  await env.settle(env.pending('/api/inference/model/load'),{model:{loaded:true}});
  await env.settle(env.statuses().at(-1),notStarted());await loading;env.h.flush();
  assert.equal(env.h.value.serviceState.capabilities.models.find(m=>m.kind==='own_experimental').loaded,true);
  assert.equal(env.requests.filter(r=>r.path==='/api/inference/model/load').length,1);
}, {withOwnModel:true}));

for (const newerFirst of [true, false]) {
  for (const [oldStatus, oldCount, nextStatus, nextCount] of [["COMPLETED", 8, "STOPPED", 8], ["PENDING", 2, "COMPLETED", 8]]) {
    test(`comparison status keeps ${nextStatus} when ${newerFirst ? "newer" : "older"} HTTP promise resolves first (${oldStatus})`, async () => fixture(async env => {
      await env.boot();
      const a = env.h.value.refreshComparison(), old = env.statuses().at(-1);
      const b = env.h.value.refreshComparison(), latest = env.statuses().at(-1);
      if (newerFirst) { await env.settle(latest, snapshot(nextStatus, nextCount)); await env.settle(old, snapshot(oldStatus, oldCount)); }
      else { await env.settle(old, snapshot(oldStatus, oldCount)); await env.settle(latest, snapshot(nextStatus, nextCount)); }
      await Promise.all([a, b]); env.h.flush();
      assert.equal(env.h.value.comparison.campaign.status, nextStatus);
      assert.equal(env.h.value.comparison.campaign.forwards_reserved, nextCount);
    }));
  }
}

test("initial NOT_PREPARED response cannot erase an accepted preparation, selection or sources", async () => fixture(async env => {
  const initial = env.statuses()[0]; await env.prepare();
  await env.settle(initial, notStarted());
  assert.equal(env.h.value.comparison.activated, true);
  assert.equal(env.h.value.modelId, comparisonModel.id);
  assert.deepEqual(env.h.value.comparison.sources, sources);
}));

test("stop invalidates a pending status before its POST or replacement GET resolves", async () => fixture(async env => {
  await env.boot(snapshot("COMPLETED", 8));
  const a = env.h.value.refreshComparison(), old = env.statuses().at(-1);
  const stop = env.h.value.stopComparison(); await drain();
  await env.settle(env.pending("/api/inference/equivalence/stop"), {});
  await env.settle(env.statuses().at(-1), snapshot("STOPPED", 8)); await stop;
  await env.settle(old, snapshot("COMPLETED", 8)); await a; env.h.flush();
  assert.equal(env.h.value.comparison.campaign.status, "STOPPED");
}));

test("obsolete status error cannot replace a newer successful status", async () => fixture(async env => {
  await env.boot(); const a = env.h.value.refreshComparison(), old = env.statuses().at(-1);
  const b = env.h.value.refreshComparison(); await env.settle(env.statuses().at(-1), snapshot("STOPPED", 8));
  await env.settle(old, new Error("Obsolete status failure"), true); await Promise.all([a, b]); env.h.flush();
  assert.equal(env.h.value.comparison.campaign.status, "STOPPED");
  assert.equal(env.h.value.comparisonOperation.error, null);
}));

test("obsolete status error cannot overwrite the error from the current preparation", async () => fixture(async env => {
  await env.boot(); const a = env.h.value.refreshComparison(), old = env.statuses().at(-1);
  const prepare = env.h.value.prepareComparison("artificial"); await drain();
  await env.settle(env.pending("/api/inference/equivalence/start"), new ApiRequestError("preparation_failure", "Current preparation failure"), true);
  await env.settle(env.statuses().at(-1), snapshot("PENDING", 0)); await prepare;
  const currentError = env.h.value.comparisonOperation.error;
  await env.settle(old, new ApiRequestError("obsolete_failure", "Obsolete status failure"), true); await a; env.h.flush();
  assert.equal(env.h.value.comparisonOperation.error, currentError);
}));

test("unmounted responses and errors do not write state or affect a new hook session", async () => fixture(async env => {
  await env.boot(); const a = env.h.value.refreshComparison(), response = env.statuses().at(-1);
  const b = env.h.value.refreshComparison(), error = env.statuses().at(-1);
  env.h.unmount(); const second = harness(); await drain(); second.flush();
  await env.settle(env.statuses().at(-1), snapshot("STOPPED", 8)); second.flush();
  await env.settle(response, snapshot("COMPLETED", 8)); await env.settle(error, new Error("Old session error"), true);
  await Promise.all([a, b]); second.flush();
  assert.equal(env.h.writesAfterUnmount, 0); assert.equal(second.value.comparison.campaign.status, "STOPPED"); second.unmount();
}));

test("StrictMode cleanup/setup invalidates a response from the previous effect lifetime", async () => fixture(async env => {
  const old = env.statuses()[0]; env.h.replayEffects(); await drain(); env.h.flush();
  await env.settle(env.statuses().at(-1), snapshot("STOPPED", 8));
  await env.settle(old, snapshot("COMPLETED", 8));
  assert.equal(env.h.value.comparison.campaign.status, "STOPPED");
}));

test("ordinary same-campaign refresh retains sources, selection and client history without loading or inferring", async () => fixture(async env => {
  await env.boot(notStarted()); await env.prepare();
  env.h.value.submitWindow({ source_ref: "artificial-adc", window_id: "local-only", execution_id: "local", clock_id: "adc-clock",
    signal_epoch_id: "adc-epoch", channel_ref: "A0", start_tick: 0, end_tick: 2000, timebase: { ticks_per_second: 200 },
    identity: { source_type: "device_capture" }, channel: { name: "A0" }, availability: "ready" }); env.h.flush();
  const previous = env.h.value, result = env.h.value.refreshComparison();
  await env.settle(env.statuses().at(-1), snapshot("PENDING", 4)); await result; env.h.flush();
  assert.deepEqual(env.h.value.comparison.sources, sources);
  assert.equal(env.h.value.modelId, previous.modelId);
  assert.deepEqual(env.h.value.state.results, previous.state.results);
  assert.equal(env.h.value.state.generation, previous.state.generation);
  assert.ok(!env.requests.some(r => /\/model\/load$|\/windows$|\/offline$/.test(r.path)));
}));

for (const identity of ["auth", "manifest"]) test(`new ${identity} identity replaces stopped campaign without inheriting old sources`, async () => fixture(async env => {
  await env.boot(notStarted()); await env.prepare(snapshot("STOPPED", 8, { sources }));
  const previousGeneration = env.h.value.state.generation;
  const next = snapshot("PENDING", 0, { [identity]: "e" }); const request = env.h.value.refreshComparison();
  await env.settle(env.statuses().at(-1), next); await request; env.h.flush();
  assert.equal(env.h.value.comparison.campaign.status, "PENDING");
  assert.equal(env.h.value.comparison.campaign.forwards_reserved, 0);
  assert.deepEqual(env.h.value.comparison.sources, []);
  assert.ok(env.h.value.state.generation > previousGeneration, "client also separates the new campaign");
}));

test("stop supersedes an in-flight preparation and its late continuation cannot reactivate it", async () => fixture(async env => {
  await env.boot(notStarted()); const prepare = env.h.value.prepareComparison("artificial"); await drain();
  const old = env.pending("/api/inference/equivalence/start"), stop = env.h.value.stopComparison(); await drain();
  await env.settle(env.pending("/api/inference/equivalence/stop"), {});
  await env.settle(env.statuses().at(-1), snapshot("STOPPED", 0)); await stop;
  const count = env.statuses().length;
  await env.settle(old, snapshot("PENDING", 0, { sources })); env.h.flush();
  assert.equal(env.statuses().length, count, "obsolete action does not issue a follow-up status request");
  await prepare;
  assert.equal(env.h.value.comparison.campaign.status, "STOPPED");
  assert.equal(env.h.value.comparisonOperation.busy, false);
}));

test("status started during preparation is invalidated before accepted preparation is published", async () => fixture(async env => {
  await env.boot(notStarted()); const prepare = env.h.value.prepareComparison("artificial"); await drain();
  const old = env.h.value.refreshComparison(), pendingStatus = env.statuses().at(-1);
  await env.settle(env.pending("/api/inference/equivalence/start"), snapshot("PENDING", 0, { sources }));
  await env.settle(env.statuses().at(-1), snapshot("PENDING", 0)); await prepare;
  await env.settle(pendingStatus, notStarted()); await old; env.h.flush();
  assert.equal(env.h.value.comparison.activated, true); assert.deepEqual(env.h.value.comparison.sources, sources);
}));

test("old capabilities continuation cannot start a status GET in a new preparation context", async () => fixture(async env => {
  await env.boot(notStarted()); env.holdNextCapabilities();
  const old = env.h.value.refresh(), pending = env.pending("/api/inference/capabilities");
  await env.prepare(); const statusCount = env.statuses().length;
  await env.settle(pending, capabilities()); await old; env.h.flush();
  assert.equal(env.statuses().length, statusCount);
  assert.equal(env.h.value.serviceState.status, "ready");
  assert.deepEqual(env.h.value.comparison.sources, sources);
}));
