import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { ApiRequestError } from "./apiConfig.js";
import { OWN_V3_ID, OWN_V3_IDENTITY_FIELDS } from './ownV3Contract.js';
import { windowBinding } from './inferenceClient.js';
import { V3_TEMPORAL_POLICIES, temporalPolicyForStride } from './v3TemporalPolicy.js';
import { preparationPresentation, preparationSourcePresentation } from './inferencePreparation.js';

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

async function fixture(run, {withOwnModel = false, ownModelId = 'own-nafib-multiscale-v1', withV3 = false, v3Loaded = false, autoSessionStops = false, withCadence = false} = {}) {
  const savedFetch = globalThis.fetch, savedFixture = globalThis[KEY];
  const savedInterval = globalThis.setInterval, savedClearInterval = globalThis.clearInterval;
  const intervals = new Map(); let intervalId = 0;
  globalThis.setInterval = (callback, delay) => { const id = ++intervalId; intervals.set(id, { callback, delay }); return id; };
  globalThis.clearInterval = id => intervals.delete(id);
  const requests = [];
  let holdCapabilities = false;
  let ownLoaded = true;
  let loadedV3 = v3Loaded;
  let stateV3 = null;
  let legacyStateV3 = 'SESSION_REQUIRED';
  let remoteSession = null;
  const ownModel = () => ({id:ownModelId,kind:'own_experimental',version:'20261030-v1',hash:'e'.repeat(64),
    authorized:true,loaded:ownLoaded,available:ownLoaded});
  const v3Model = () => ({ id: OWN_V3_ID, kind: 'own_experimental', version: 'manufactured-v3', hash: 'e'.repeat(64),
    manifest_sha256: 'f'.repeat(64), ensemble_sha256: 'e'.repeat(64), preparation_sha256: '1'.repeat(64),
    decision_policy_id: 'manufactured-policy', decision_policy_sha256: '2'.repeat(64), service_revision: 'own-nafib-service/3.0.0',
    authorized: true, loaded: loadedV3, available: loadedV3, load_allowed: true,
    preparation_state: stateV3 || (loadedV3 ? 'READY' : 'NOT_PREPARED'),
    preparation_error: stateV3 === 'ERROR' ? 'own_v3_worker_closed' : null,
    session: remoteSession, state: legacyStateV3, ...(withCadence ? { temporal_runtime_revision: 'manufactured-runtime',
      temporal_runtime_sha256: '3'.repeat(64), temporal_policies: V3_TEMPORAL_POLICIES,
      temporal_policy_sources: { annotated_reference: V3_TEMPORAL_POLICIES.map(p => p.ref),
        capture_replay: [temporalPolicyForStride(10).ref], live: [temporalPolicyForStride(10).ref] } } : {}) });
  const currentCapabilities = () => withV3 ? { ...capabilities(), default_model_id: OWN_V3_ID, models: [model, v3Model(), ...(withOwnModel ? [ownModel()] : [])] }
    : withOwnModel ? {...capabilities(),models:[...capabilities().models,ownModel()]} : capabilities();
  globalThis[KEY] = { current: null };
  globalThis.fetch = (url, options = {}) => {
    const path = new URL(url).pathname;
    if (path === "/api/inference/capabilities" && !holdCapabilities) return Promise.resolve(json(currentCapabilities()));
    if (autoSessionStops && path === '/api/inference/session/stop') {
      const body = JSON.parse(options.body);
      requests.push({ path, options, done: true });
      if (remoteSession?.session_id === body.session_id) remoteSession = { ...remoteSession, status: 'STOPPED' };
      return Promise.resolve(json({ session: { session_id: body.session_id, status: 'STOPPED' } }));
    }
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
    setV3Loaded(value) { loadedV3 = value; }, v3Model, currentCapabilities,
    setV3State(value) { stateV3 = value; }, intervals,
    setV3Session(value) { remoteSession = value; },
    setV3LegacyState(value) { legacyStateV3 = value; },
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
    globalThis.setInterval = savedInterval; globalThis.clearInterval = savedClearInterval;
    if (savedFixture === undefined) delete globalThis[KEY]; else globalThis[KEY] = savedFixture;
  }
}

// Manufactured envelopes exercise the real client validators and session
// lifecycle. They report an unavailable input, never a real model prediction.
const recoveryWindow = index => ({ contract_version: 'ecg_signal_inference/1.0.0',
  source_ref: 'manufactured-recovery-reference', identity: { source_type: 'annotated_reference', record_id: '212' },
  execution_id: 'manufactured-recovery-execution', window_id: `manufactured-recovery-window-${index}`,
  signal_epoch_id: 'manufactured-e0', clock_id: 'manufactured-original', channel_ref: 'MLII',
  timebase: { ticks_per_second: 360 }, channel: { name: 'MLII', lead: 'MLII', unit: 'mV' },
  start_tick: index * 3600, end_tick: (index + 1) * 3600, decision_time: (index + 1) * 3600,
  window_policy_ref: 'manufactured-window-policy', temporal_policy_ref: 'manufactured-temporal-policy',
  availability: 'ready', X: Array(3600).fill(.25) });
function unavailableRecoveryResponse(request, model) {
  const w = request.window, identity = Object.fromEntries(OWN_V3_IDENTITY_FIELDS.map(key => [key, model[key]]));
  return { request_id: request.request_id, generation: request.generation, model_id: model.id,
    model_version: model.version, model_hash: model.hash, session_id: request.session_id, ...identity,
    binding: windowBinding(w), result: { contract_version: w.contract_version, result_id: `manufactured-${w.window_id}`,
      execution_id: w.execution_id, window_ref: w.window_id, source_ref: w.source_ref,
      signal_epoch_id: w.signal_epoch_id, clock_id: w.clock_id, channel_ref: w.channel_ref,
      interval: { start_tick: w.start_tick, end_tick: w.end_tick, ticks_per_second: 360 }, decision_time: w.decision_time,
      model_ref: `${model.id}/${model.version}/sha256:${model.hash}`, session_id: request.session_id, ...identity,
      status: 'unavailable', reason_code: 'insufficient_data', detail_code: 'input_not_ready',
      result_kind: 'model', predicted_class: null, scores: null, technical_label: null } };
}
async function acceptRecoveryWindow(env) {
  const pending = env.pending('/api/inference/windows'); assert.ok(pending, 'controlled window request exists');
  const request = JSON.parse(pending.options.body);
  await env.settle(pending, unavailableRecoveryResponse(request, env.v3Model()));
  assert.equal(env.h.value.state.v3Session.status, 'ACTIVE');
  assert.equal(env.h.value.state.inFlight, 0);
  assert.equal(env.h.value.state.results.at(-1).result.detail_code, 'input_not_ready', 'validator accepted the manufactured envelope');
}
async function openRecoverySession(env, index = 0, ordinal = 1) {
  assert.equal(env.h.value.startOwnSession({ end_tick: 36000 }), true);
  assert.equal(env.h.value.submitWindow(recoveryWindow(index)), true);
  await drain(); env.h.flush();
  return acceptRecoveryStart(env, ordinal);
}
async function acceptRecoveryStart(env, ordinal = 1) {
  const start = env.pending('/api/inference/session/start'); assert.ok(start);
  const scope = JSON.parse(start.options.body).scope;
  const session = { session_id: String(ordinal).padStart(32, '0'), status: 'ACTIVE',
    scope: { ...scope, max_windows: Math.ceil((scope.end_tick - scope.start_tick) / 3600), purpose: 'manual_demo', expires_at_unix_ms: Date.now() + 60000 } };
  env.setV3Session(session);
  await env.settle(start, { model: env.v3Model(), session });
  await acceptRecoveryWindow(env);
  return session;
}
const sessionAndWindowRequests = env => env.requests.filter(r => /\/session\/start$|\/windows$/.test(r.path)).length;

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

test('E1 cold start selects V3 and prepares once; the ACK is observed without starting a session or classifying', async () => fixture(async env => {
  await env.boot(notStarted());
  assert.equal(env.h.value.modelId, OWN_V3_ID);
  assert.equal(preparationPresentation(env.h.value).label, 'Preparando el modelo…');
  assert.equal(env.h.value.state.v3Session.status, 'IDLE');
  env.setV3Loaded(true);
  await env.settle(env.pending('/api/inference/model/load'), { model: env.v3Model() });
  await env.settle(env.statuses().at(-1), notStarted());
  assert.equal(preparationPresentation(env.h.value).label, 'Modelo preparado');
  assert.equal(env.requests.filter(r => r.path.endsWith('/model/load')).length, 1);
  assert.ok(!env.requests.some(r => /\/session\/|\/windows$/.test(r.path)));
  assert.equal(env.h.value.state.v3Session.status, 'IDLE');
}, { withV3: true }));

test('E1 a hot resident and ordinary refresh leave the explicit session stopped with no load or forward', async () => fixture(async env => {
  await env.boot(notStarted());
  assert.equal(preparationPresentation(env.h.value).ready, true);
  env.h.value.stopOwnSession('replay_paused'); env.h.flush();
  const refresh = env.h.value.refresh(); await drain();
  await env.settle(env.statuses().at(-1), notStarted()); await refresh; env.h.flush();
  assert.equal(env.h.value.state.v3Session.status, 'STOPPED');
  assert.ok(!env.requests.some(r => /\/model\/load$|\/session\/|\/windows$/.test(r.path)));
}, { withV3: true, v3Loaded: true }));

test('E1 a manual selection defeats a late V3 load and the service initial default', async () => fixture(async env => {
  await env.boot(notStarted()); const old = env.pending('/api/inference/model/load');
  env.h.value.setModelId('fixture-v1'); await drain(); env.h.flush();
  await env.settle(env.statuses().at(-1), notStarted());
  assert.equal(old.options.signal.aborted, true, 'only the outgoing wait was cancelled');
  env.setV3Loaded(true);
  const requests = env.requests.length;
  await env.settle(old, { model: env.v3Model() });
  assert.equal(env.h.value.modelId, 'fixture-v1');
  assert.equal(env.requests.length, requests, 'obsolete completion does not even start another refresh');
  assert.equal(env.h.value.ownPreparation.status, 'NOT_PREPARED');
}, { withV3: true }));

test('E1 preparation error has no automatic retry loop and an explicit retry recovers', async () => fixture(async env => {
  await env.boot(notStarted());
  await env.settle(env.pending('/api/inference/model/load'), new ApiRequestError('own_v3_missing_weights', 'Faltan los pesos locales.'), true);
  await env.settle(env.statuses().at(-1), notStarted());
  assert.equal(preparationPresentation(env.h.value).label, 'No se pudo preparar el modelo');
  assert.match(preparationPresentation(env.h.value).detail, /pesos/);
  assert.equal(env.requests.filter(r => r.path.endsWith('/model/load')).length, 1);
  const retry = env.h.value.loadOwnModel(); await drain(); env.h.flush();
  assert.equal(preparationPresentation(env.h.value).busy, true);
  env.setV3Loaded(true); await env.settle(env.pending('/api/inference/model/load'), { model: env.v3Model() });
  await env.settle(env.statuses().at(-1), notStarted()); await retry; env.h.flush();
  assert.equal(preparationPresentation(env.h.value).ready, true);
  assert.equal(env.h.value.state.v3Session.status, 'IDLE');
}, { withV3: true }));

test('E1 an unmounted or StrictMode old preparation cannot publish or cancel the replacement wait', async () => fixture(async env => {
  await env.boot(notStarted()); const old = env.pending('/api/inference/model/load');
  env.h.replayEffects(); await drain(); env.h.flush();
  await env.settle(env.statuses().at(-1), notStarted());
  const next = env.pending('/api/inference/model/load'); assert.notEqual(next, old);
  assert.equal(old.options.signal.aborted, true); assert.equal(next.options.signal.aborted, false);
  await env.settle(old, new Error('Obsolete preparation error'), true);
  assert.equal(preparationPresentation(env.h.value).busy, true);
  env.setV3Loaded(true); await env.settle(next, { model: env.v3Model() });
  await env.settle(env.statuses().at(-1), notStarted());
  assert.equal(preparationPresentation(env.h.value).ready, true);
  env.h.unmount(); await drain(); assert.equal(env.h.writesAfterUnmount, 0);
}, { withV3: true }));

test('E1 model readiness is independent of source eligibility across Directo and both Replay sources', () => {
  const live = { mode: 'live', sampleCount: 0 };
  const capture = { mode: 'replay', replayState: { loadedCount: 50, inferenceEndTick: null } };
  const reference = { mode: 'replay', referenceProfile: true, replayState: { loadedCount: 3600 } };
  assert.equal(preparationSourcePresentation(live).canStart, false);
  assert.equal(preparationSourcePresentation(capture).canStart, false);
  assert.equal(preparationSourcePresentation(reference).canStart, true);
  assert.equal(preparationSourcePresentation({ ...reference, analyticalState: { reason_code: 'invalid_data' } }).canStart, false);
  assert.equal(preparationSourcePresentation({ ...reference, analyticalState: { reason_code: 'incompatible_input' } }).canStart, false);
  assert.equal(preparationSourcePresentation({ ...capture, replayState: { loadedCount: 50, inferenceEndTick: 10001 } }).canStart, true);
});

test('E1 a late readiness refresh cannot erase an unconfirmed remote STOP or allow another session', async () => fixture(async env => {
  await env.boot(notStarted());
  assert.equal(env.h.value.startOwnSession({ end_tick: 10800 }), true);
  env.h.value.submitWindow({ contract_version: 'ecg_signal_inference/1.0.0', source_ref: 'manufactured-e1-reference',
    identity: { source_type: 'annotated_reference', record_id: '212' }, execution_id: 'manufactured-e1-execution',
    window_id: 'manufactured-window-0', signal_epoch_id: 'e0', clock_id: 'original', channel_ref: 'MLII',
    timebase: { ticks_per_second: 360 }, channel: { name: 'MLII', lead: 'MLII', unit: 'mV' },
    start_tick: 0, end_tick: 3600, decision_time: 3600, window_policy_ref: 'manufactured-window-policy',
    temporal_policy_ref: 'manufactured-temporal-policy', availability: 'ready', X: Array(3600).fill(.25) });
  await drain(); env.h.flush();
  const start = env.pending('/api/inference/session/start'), scope = JSON.parse(start.options.body).scope;
  await env.settle(start, { model: env.v3Model(), session: { session_id: '3'.repeat(32), status: 'ACTIVE',
    scope: { ...scope, max_windows: 3, purpose: 'manual_demo', expires_at_unix_ms: Date.now() + 60000 } } });
  assert.ok(env.pending('/api/inference/windows'), 'manufactured inference is held; no real model is called');
  env.h.value.stopOwnSession('author_stop'); await drain(); env.h.flush();
  await env.settle(env.pending('/api/inference/session/stop'), new ApiRequestError('timeout', 'Fallo de red simulado.'), true);
  await env.settle(env.statuses().at(-1), notStarted());
  assert.equal(preparationPresentation(env.h.value).ready, true, 'resident availability and stop confirmation are different');
  assert.match(env.h.value.stopWarning, /no confirmó el cierre/);
  assert.equal(env.h.value.state.v3Session.status, 'STOPPED');
  assert.equal(env.h.value.startOwnSession({ end_tick: 10800 }), false);
  const refresh = env.h.value.refresh(); await drain(); await env.settle(env.statuses().at(-1), notStarted()); await refresh;
  assert.match(env.h.value.stopWarning, /no confirmó el cierre/);
  assert.equal(env.h.value.startOwnSession({ end_tick: 10800 }), false);
}, { withV3: true, v3Loaded: true }));

test('E1 loss of an initially warm resident offers retry and never silently reloads after a STOP', async () => fixture(async env => {
  await env.boot(notStarted()); env.h.value.stopOwnSession('author_stop'); env.h.flush();
  env.setV3Loaded(false); const refresh = env.h.value.refresh(); await drain();
  await env.settle(env.statuses().at(-1), notStarted()); await refresh; env.h.flush();
  assert.equal(preparationPresentation(env.h.value).ready, false);
  assert.equal(preparationPresentation(env.h.value).retry, true);
  assert.equal(env.requests.filter(r => r.path.endsWith('/model/load')).length, 0);
  assert.equal(env.h.value.state.v3Session.status, 'STOPPED');
}, { withV3: true, v3Loaded: true }));

test('E1 malformed load identity never marks V3 ready and does not retry by itself', async () => fixture(async env => {
  await env.boot(notStarted());
  await env.settle(env.pending('/api/inference/model/load'), { model: { ...env.v3Model(), loaded: true, manifest_sha256: '0'.repeat(64) } });
  await env.settle(env.statuses().at(-1), notStarted());
  assert.equal(preparationPresentation(env.h.value).ready, false);
  assert.match(preparationPresentation(env.h.value).detail, /identidad/);
  assert.equal(env.requests.filter(r => r.path.endsWith('/model/load')).length, 1);
}, { withV3: true }));

test('E1 health/loaded alone cannot claim ready; an occupied verified resident remains prepared', () => {
  const model = { id: OWN_V3_ID, loaded: true, available: true, authorized: true };
  const view = patch => preparationPresentation({ modelId: OWN_V3_ID, serviceState: { status: 'ready',
    capabilities: { models: [{ ...model, ...patch }] } } });
  assert.equal(view({}).ready, false);
  assert.equal(view({ preparation_state: 'READY', state: 'BUSY' }).ready, true);
  assert.equal(view({ preparation_state: 'ERROR', preparation_error: 'own_v3_worker_closed' }).ready, false);
  assert.match(view({ preparation_state: 'ERROR', preparation_error: 'own_v3_worker_closed' }).detail, /proceso/);
  assert.match(view({ preparation_state: 'ERROR', preparation_error: 'ENOENT' }).detail, /archivos locales del modelo/);
});

test('E1 returning to V3 before the shared ACK reattaches without auto-retrying a failed preparation', async () => fixture(async env => {
  await env.boot(notStarted()); const old = env.pending('/api/inference/model/load');
  env.setV3State('PREPARING');
  env.h.value.setModelId('fixture-v1'); await drain(); env.h.flush();
  await env.settle(env.statuses().at(-1), notStarted());
  env.h.value.setModelId(OWN_V3_ID); await drain(); env.h.flush();
  await env.settle(env.statuses().at(-1), notStarted());
  const rejoined = env.pending('/api/inference/model/load'); assert.notEqual(rejoined, old);
  assert.equal(preparationPresentation(env.h.value).busy, true);
  env.setV3Loaded(true); env.setV3State('READY');
  await env.settle(old, { model: env.v3Model() });
  assert.equal(preparationPresentation(env.h.value).busy, true, 'the cancelled waiter cannot publish readiness');
  env.holdNextCapabilities();
  await env.settle(rejoined, { model: env.v3Model() });
  assert.equal(preparationPresentation(env.h.value).label, 'Preparando el modelo…', 'no idle flash between ACK and confirmation GET');
  await env.settle(env.pending('/api/inference/capabilities'), env.currentCapabilities());
  await env.settle(env.statuses().at(-1), notStarted());
  assert.equal(preparationPresentation(env.h.value).ready, true);
  assert.ok(!env.requests.some(r => /\/session\/|\/windows$/.test(r.path)));
}, { withV3: true }));

test('E1 periodic observation detects a lost resident without reloading or resetting the stopped session', async () => fixture(async env => {
  await env.boot(notStarted()); env.h.value.stopOwnSession('author_stop'); env.h.flush();
  const generation = env.h.value.state.generation;
  const timer = [...env.intervals.values()][0]; assert.equal(timer.delay, 5000);
  env.setV3Loaded(false); env.setV3State('ERROR'); const statusCount = env.statuses().length;
  await timer.callback(); await drain(); env.h.flush();
  assert.equal(preparationPresentation(env.h.value).ready, false);
  assert.equal(preparationPresentation(env.h.value).label, 'No se pudo preparar el modelo');
  assert.equal(env.h.value.state.generation, generation);
  assert.equal(env.h.value.state.v3Session.status, 'STOPPED');
  assert.equal(env.statuses().length, statusCount, 'the resident observer does not query or mutate comparison campaigns');
  assert.equal(env.requests.filter(r => r.path.endsWith('/model/load')).length, 0);
  env.h.value.setModelId('fixture-v1'); await drain(); env.h.flush();
  await env.settle(env.statuses().at(-1), notStarted());
  assert.equal(env.intervals.size, 0, 'a different model has no V3 polling interval');
}, { withV3: true, v3Loaded: true }));

test('E1 recovery: observed worker loss stops an ACTIVE session between windows and READY never resumes it', async () => fixture(async env => {
  await env.boot(notStarted()); const session = await openRecoverySession(env);
  const history = structuredClone(env.h.value.state.results), calls = sessionAndWindowRequests(env);
  env.setV3Loaded(false); env.setV3State('ERROR'); env.setV3Session({ ...session, status: 'STOPPED' });
  await [...env.intervals.values()][0].callback(); await drain(); env.h.flush();
  const statusAfterLoss = env.h.value.state.v3Session.status;
  assert.deepEqual(env.h.value.state.results, history);
  const load = env.h.value.loadOwnModel(); await drain(); env.h.flush();
  env.setV3Loaded(true); env.setV3State('READY');
  await env.settle(env.pending('/api/inference/model/load'), { model: env.v3Model() });
  await env.settle(env.statuses().at(-1), notStarted()); await load; env.h.flush();
  assert.equal(preparationPresentation(env.h.value).ready, true);
  assert.equal(env.h.value.state.v3Session.status, 'STOPPED', 'loading the same package cannot revive its stopped session');
  assert.equal(statusAfterLoss, 'STOPPED', 'observed resident loss invalidates the old ACTIVE session immediately');
  assert.equal(env.h.value.submitWindow(recoveryWindow(1)), false);
  assert.equal(sessionAndWindowRequests(env), calls, 'no window or session start is sent automatically');
  assert.deepEqual(env.h.value.state.results, history);
}, { withV3: true, v3Loaded: true, autoSessionStops: true }));

test('E1 recovery: another tab can restore READY without this tab seeing ERROR, but a stopped session stays stopped', async () => fixture(async env => {
  await env.boot(notStarted()); const session = await openRecoverySession(env);
  const history = structuredClone(env.h.value.state.results), calls = sessionAndWindowRequests(env);
  env.setV3Session({ ...session, status: 'STOPPED' }); // Another tab already reloaded the healthy resident.
  await [...env.intervals.values()][0].callback(); await drain(); env.h.flush();
  assert.equal(preparationPresentation(env.h.value).ready, true);
  assert.equal(env.h.value.state.v3Session.status, 'STOPPED');
  assert.equal(env.h.value.submitWindow(recoveryWindow(1)), false);
  assert.equal(sessionAndWindowRequests(env), calls);
  assert.deepEqual(env.h.value.state.results, history);
}, { withV3: true, v3Loaded: true, autoSessionStops: true }));

test('E1 recovery: only explicit rearming opens a new session and archives the interrupted history', async () => fixture(async env => {
  await env.boot(notStarted()); const session = await openRecoverySession(env);
  const history = structuredClone(env.h.value.state.results), calls = sessionAndWindowRequests(env);
  env.setV3Session({ ...session, status: 'STOPPED' });
  await [...env.intervals.values()][0].callback(); await drain(); env.h.flush();
  assert.equal(env.h.value.state.v3Session.status, 'STOPPED');
  assert.equal(sessionAndWindowRequests(env), calls);
  assert.equal(env.h.value.startOwnSession({ end_tick: 36000 }), true);
  env.h.flush(); await drain();
  assert.equal(env.h.value.state.v3Session.status, 'ARMED');
  assert.equal(sessionAndWindowRequests(env), calls, 'even arming waits for the next complete window');
  assert.deepEqual(env.h.value.state.previousResults, history);
  assert.equal(env.h.value.submitWindow(recoveryWindow(1)), true); await drain(); env.h.flush();
  const next = await acceptRecoveryStart(env, 2);
  assert.notEqual(next.session_id, session.session_id);
  assert.equal(env.h.value.state.v3Session.session.session_id, next.session_id);
  assert.deepEqual(env.h.value.state.previousResults, history);
  assert.equal(env.h.value.state.results.length, 1);
  assert.equal(env.h.value.state.results[0].session_id, next.session_id);
  assert.equal(sessionAndWindowRequests(env), calls + 2, 'exactly one new explicit session and its new window');
}, { withV3: true, v3Loaded: true, autoSessionStops: true }));

for (const outcome of ['old-error-capabilities', 'rejected']) for (const phase of ['ARMED', 'STARTING', 'ACTIVE'])
test(`E1 recovery: a ${outcome} GET started before rearming cannot degrade the new ${phase} session`, async () => fixture(async env => {
  await env.boot(notStarted()); const session = await openRecoverySession(env);
  env.setV3Session({ ...session, status: 'STOPPED' });
  await [...env.intervals.values()][0].callback(); await drain(); env.h.flush();
  assert.equal(env.h.value.state.v3Session.status, 'STOPPED');
  const oldCapabilities = structuredClone(env.currentCapabilities());
  Object.assign(oldCapabilities.models.find(item => item.id === OWN_V3_ID), {
    loaded: false, available: false, preparation_state: 'ERROR', preparation_error: 'own_v3_worker_closed' });
  env.holdNextCapabilities(); const observing = env.h.value.refresh(); await drain(); env.h.flush();
  const old = env.pending('/api/inference/capabilities'); assert.ok(old);
  assert.equal(env.h.value.startOwnSession({ end_tick: 36000 }), true); env.h.flush();
  if (phase !== 'ARMED') {
    env.h.value.submitWindow(recoveryWindow(1)); await drain(); env.h.flush();
    assert.equal(env.h.value.state.v3Session.status, 'STARTING');
  }
  if (phase === 'ACTIVE') await acceptRecoveryStart(env, 2);
  const generation = env.h.value.state.generation;
  if (outcome === 'rejected') await env.settle(old, new ApiRequestError('backend_unavailable', 'Error de red antiguo simulado.'), true);
  else await env.settle(old, oldCapabilities);
  const status = env.statuses().findLast(request => !request.done);
  if (status) await env.settle(status, notStarted());
  await observing; env.h.flush();
  assert.equal(env.h.value.state.v3Session.status, phase, 'old stopped-session observation cannot invalidate later explicit action');
  assert.equal(env.h.value.state.generation, generation);
  assert.equal(env.h.value.serviceState.status, 'ready', 'a stale failed GET cannot change service readiness');
  assert.equal(env.h.value.serviceState.error, null);
  assert.equal(preparationPresentation(env.h.value).ready, true, 'old loaded=false cannot downgrade the recovered resident');
  assert.equal(env.h.value.serviceState.capabilities.models.find(item => item.id === OWN_V3_ID).loaded, true);
  if (phase === 'ARMED') { env.h.value.submitWindow(recoveryWindow(1)); await drain(); env.h.flush(); }
  if (phase !== 'ACTIVE') await acceptRecoveryStart(env, 2);
  assert.equal(env.h.value.state.v3Session.status, 'ACTIVE');
  assert.equal(env.h.value.state.v3Session.session.session_id, '2'.padStart(32, '0'));
}, { withV3: true, v3Loaded: true, autoSessionStops: true }));

test('E1 recovery: a healthy occupied resident and hot preparation preserve the active session/history', async () => fixture(async env => {
  await env.boot(notStarted()); const session = await openRecoverySession(env);
  const history = structuredClone(env.h.value.state.results), generation = env.h.value.state.generation;
  env.setV3LegacyState('BUSY');
  const hot = env.h.value.loadOwnModel(); await drain(); env.h.flush();
  await env.settle(env.pending('/api/inference/model/load'), { model: { ...env.v3Model(), state: 'BUSY' } });
  await env.settle(env.statuses().at(-1), notStarted()); await hot; env.h.flush();
  await [...env.intervals.values()][0].callback(); await drain(); env.h.flush();
  assert.equal(env.h.value.state.v3Session.status, 'ACTIVE');
  assert.equal(env.h.value.state.v3Session.session.session_id, session.session_id);
  assert.equal(env.h.value.state.generation, generation);
  assert.deepEqual(env.h.value.state.results, history);
  assert.equal(env.requests.filter(r => r.path.endsWith('/session/start')).length, 1);
  assert.equal(env.requests.filter(r => r.path.endsWith('/windows')).length, 1);
}, { withV3: true, v3Loaded: true, autoSessionStops: true }));

test('E1 recovery: a GET captured during STARTING cannot stop its later ACTIVE session in the same generation', async () => fixture(async env => {
  await env.boot(notStarted()); const oldSession = await openRecoverySession(env);
  env.setV3Session({ ...oldSession, status: 'STOPPED' });
  await [...env.intervals.values()][0].callback(); await drain(); env.h.flush();
  assert.equal(env.h.value.state.v3Session.status, 'STOPPED');
  assert.equal(env.h.value.startOwnSession({ end_tick: 36000 }), true);
  env.h.value.submitWindow(recoveryWindow(1)); await drain(); env.h.flush();
  assert.equal(env.h.value.state.v3Session.status, 'STARTING');
  const generation = env.h.value.state.generation, oldCapabilities = structuredClone(env.currentCapabilities());
  Object.assign(oldCapabilities.models.find(item => item.id === OWN_V3_ID), {
    loaded: false, available: false, preparation_state: 'ERROR', preparation_error: 'own_v3_worker_closed' });
  env.holdNextCapabilities(); const observing = env.h.value.refresh(); await drain(); env.h.flush();
  const old = env.pending('/api/inference/capabilities'); assert.ok(old);
  const current = await acceptRecoveryStart(env, 2);
  assert.equal(env.h.value.state.generation, generation);
  await env.settle(old, oldCapabilities);
  const status = env.statuses().findLast(request => !request.done);
  if (status) await env.settle(status, notStarted());
  await observing; env.h.flush();
  assert.equal(env.h.value.state.v3Session.status, 'ACTIVE');
  assert.equal(env.h.value.state.v3Session.session.session_id, current.session_id);
  assert.equal(env.h.value.state.generation, generation);
  assert.equal(env.h.value.serviceState.status, 'ready');
  assert.equal(preparationPresentation(env.h.value).ready, true);
}, { withV3: true, v3Loaded: true, autoSessionStops: true }));

for (const ownModelId of ['own-nafib-multiscale-v1', 'own-nafib-multiscale-v2']) {
  test(`E1 recovery: a delayed selection GET updates ${ownModelId} after the model configure effect`, async () => fixture(async env => {
    await env.boot(notStarted());
    env.setOwnLoaded(false); env.holdNextCapabilities();
    env.h.value.setModelId(ownModelId);
    // Apply React's selection effect while the network is still pending.
    // An immediately resolved fake fetch does not expose this real ordering.
    env.h.flush(); await drain(); env.h.flush();
    const pending = env.pending('/api/inference/capabilities'); assert.ok(pending);
    await env.settle(pending, env.currentCapabilities());
    const comparison = env.statuses().findLast(request => !request.done);
    if (comparison) await env.settle(comparison, notStarted());
    assert.equal(env.h.value.modelId, ownModelId);
    assert.equal(env.h.value.serviceState.capabilities.models.find(item => item.id === ownModelId).loaded, false,
      'the selected model must receive the latest availability despite its configure effect');
  }, { withOwnModel: true, ownModelId }));
}

test('E1 recovery: returning from V1 to V3 accepts the delayed selection GET without waiting for another poll', async () => fixture(async env => {
  await env.boot(notStarted());
  env.h.value.setModelId('own-nafib-multiscale-v1'); await drain(); env.h.flush();
  const comparison = env.statuses().findLast(request => !request.done);
  if (comparison) await env.settle(comparison, notStarted());
  assert.equal(env.h.value.modelId, 'own-nafib-multiscale-v1');
  env.setV3Loaded(false); env.setV3State('ERROR'); env.holdNextCapabilities();
  env.h.value.setModelId(OWN_V3_ID); env.h.flush(); await drain(); env.h.flush();
  const pending = env.pending('/api/inference/capabilities'); assert.ok(pending);
  await env.settle(pending, env.currentCapabilities());
  const nextComparison = env.statuses().findLast(request => !request.done);
  if (nextComparison) await env.settle(nextComparison, notStarted());
  assert.equal(env.h.value.modelId, OWN_V3_ID);
  assert.equal(preparationPresentation(env.h.value).ready, false,
    'the first selection observation must report the lost resident');
  assert.equal(preparationPresentation(env.h.value).retry, true);
  assert.ok(!env.requests.some(request => /\/session\/|\/windows$|\/model\/load$/.test(request.path)));
}, { withOwnModel: true, withV3: true, v3Loaded: true }));


test('E4-B selecting a supported cadence is inert and is blocked while the explicit session is ARMED', async () => fixture(async env => {
  await env.boot(notStarted());
  const ten = temporalPolicyForStride(10).ref, five = temporalPolicyForStride(5).ref;
  assert.equal(env.h.value.temporalPolicyRef, ten);
  assert.equal(env.h.value.setTemporalPolicyRef(five, 'annotated_reference'), true); env.h.flush();
  assert.equal(env.h.value.temporalPolicyRef, five);
  assert.equal(sessionAndWindowRequests(env), 0);
  assert.equal(env.h.value.setTemporalPolicyRef(five, 'live'), false);
  assert.equal(env.h.value.startOwnSession({ end_tick: 18000, source_type: 'annotated_reference' }), true); env.h.flush();
  assert.equal(env.h.value.state.v3Session.status, 'ARMED');
  assert.equal(env.h.value.setTemporalPolicyRef(ten, 'annotated_reference'), false);
  assert.equal(env.h.value.temporalPolicyRef, five);
  env.h.value.stopOwnSession(); await drain(); env.h.flush();
  assert.equal(env.h.value.setTemporalPolicyRef(ten, 'annotated_reference'), true); env.h.flush();
  assert.equal(env.h.value.temporalPolicyRef, ten); assert.equal(sessionAndWindowRequests(env), 0);
}, { withV3: true, v3Loaded: true, withCadence: true }));

test('E4-B an older service retains ten-second reference and cannot enable five seconds', async () => fixture(async env => {
  await env.boot(notStarted());
  assert.equal(env.h.value.setTemporalPolicyRef(temporalPolicyForStride(5).ref, 'annotated_reference'), false);
  assert.equal(env.h.value.temporalPolicyRef, temporalPolicyForStride(10).ref);
  assert.equal(sessionAndWindowRequests(env), 0);
}, { withV3: true, v3Loaded: true }));
