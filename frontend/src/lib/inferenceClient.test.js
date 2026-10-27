import assert from "node:assert/strict";
import test from "node:test";
import { createAnalyticalConsumer, ANALYTICAL_CONTRACT_VERSION } from "./analyticalConsumer.js";
import { alignExpected, createInferenceClient, projectWindow, recognizedExampleSources, validateInferenceResponse, windowBinding } from "./inferenceClient.js";
import { sha256Hex } from "./analyticalIdentity.js";
import { createReferenceReplay } from "./referenceReplay.js";
import { ApiRequestError, requestResearchJson, fetchDevelopment } from "./apiConfig.js";
import { analysisPresentation } from "./inferencePresentation.js";

const model = { id: "fixture-v1", version: "1.0.0", hash: "a".repeat(64) };
function referencePayload(record = "201", total = 9000, removed = null) {
  const source = `fixture-only:${record}`;
  const identity = { source_type: "annotated_reference", source_id: source, capture_id: null, device_session_id: null,
    record_id: record, subject_id: null, group_id: "fixture-201-202", device_id: null, firmware_build_id: null };
  const signal = { contract_version: ANALYTICAL_CONTRACT_VERSION, fragment_id: `${source}/whole`, identity,
    signal_epoch_id: `${source}:epoch`, channel: { channel_id: "MLII", name: "MLII", lead: "MLII", unit: "mV", calibration_ref: "fixture-calibration" },
    nominal_sampling_rate_hz: 360, timebase: { clock_id: `${source}:clock`, ticks_per_second: 360, timestamp_origin: "uniform_source_reconstructed",
      resolution_ticks: 1, grid_origin_tick: 0, uniform_period_ticks: 1 }, representation: "raw", processing_ref: null,
    raw_ref: `${source}:raw`, continuity: { policy_ref: "reference_uniform_v1", status: "continuous", events: [] },
    provenance: { adapter_ref: "artificial-test", origin_ref: source, dataset_id: "fixture-only", dataset_version: "1", artifact_hashes: {}, identity_mapping: {} } };
  const indices = Array.from({ length: total }, (_, index) => index).filter((index) => index !== removed);
  const values = indices.map((index) => Math.sin(index / 20));
  const fragments = [];
  for (let offset = 0; offset < indices.length; offset += 4096) {
    const end = Math.min(offset + 4096, indices.length);
    fragments.push({ signal: { ...signal, fragment_id: `${source}/chunk/${offset}:${end}`,
      continuity: { ...signal.continuity, events: offset ? [] : [{ kind: "epoch_boundary", right_tick: 0, left_tick: null }] }, samples: {
      values: values.slice(offset, end), time_ticks: indices.slice(offset, end), source_indices: indices.slice(offset, end)
    } }, reader_state: { data_complete_until_tick: indices[end - 1] + 1, end_of_source: end === indices.length } });
  }
  return { kind: "reference", manifest: { artificial: true, clinical_data: false }, fragments, annotations: { source_id: source, record_id: record,
    signal_epoch_id: signal.signal_epoch_id, clock_id: signal.timebase.clock_id, annotation_type: "rhythm", annotation_set_id: `${source}:labels`,
    intervals: [{ start_tick: 0, end_tick: 3600, label: "(N" }, { start_tick: 3600, end_tick: total, label: "(AFIB" }] } };
}
function windowsOf(payload = referencePayload()) {
  const output = [], consumer = createAnalyticalConsumer({ onWindow: (window) => output.push(window) });
  for (const fragment of payload.fragments) consumer.ingest(fragment, { annotations: payload.annotations });
  return output;
}
function responseFor(request, selected = model) {
  const window = request.window;
  return { request_id: request.request_id, generation: request.generation,
    model_id: selected.id, model_version: selected.version, model_hash: selected.hash, binding: windowBinding(window),
    result: { contract_version: ANALYTICAL_CONTRACT_VERSION, result_id: `result:${request.request_id}`,
      execution_id: window.execution_id, window_ref: window.window_id, source_ref: window.source_ref,
      signal_epoch_id: window.signal_epoch_id, clock_id: window.clock_id, interval: { start_tick: window.start_tick, end_tick: window.end_tick },
      decision_time: window.decision_time, model_ref: `${selected.id}/${selected.version}/sha256:${selected.hash}`,
      status: window.availability === "ready" ? "available" : "unavailable", reason_code: window.reason_code,
      predicted_class: window.availability === "ready" ? "FIXTURE_A" : null, scores: null,
      technical_label: window.availability === "ready" ? "FIXTURE_A" : null } };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));

test("#142 expected aligns full original support and never relabels transitions or beat annotations", () => {
  const payload = referencePayload(), window = windowsOf(payload)[0];
  assert.equal(alignExpected(window, payload.annotations).expected_label, "N");
  for (const changed of [
    { ...payload.annotations, record_id: "202" }, { ...payload.annotations, clock_id: "other" },
    { ...payload.annotations, annotation_type: "beat" },
    { ...payload.annotations, intervals: [{ start_tick: 0, end_tick: 1800, label: "(N" }, { start_tick: 1800, end_tick: 3600, label: "(AFIB" }] },
    { ...payload.annotations, intervals: [{ start_tick: 0, end_tick: 3599, label: "(N" }] },
    { ...payload.annotations, intervals: [{ start_tick: 0, end_tick: 3600, label: "(B" }] }
  ]) assert.equal(alignExpected(window, changed).expected_label, null);
});

test("#142 annotations distinguish unknown, outside target, transition and absence without altering X eligibility", () => {
  const payload = referencePayload(), window = windowsOf(payload)[0];
  for (const [label, reason] of [[null, "reference_unknown"], ["UNKNOWN", "reference_unknown"], ["(B", "outside_target"]]) {
    const annotation = { ...payload.annotations, intervals: [{ start_tick: 0, end_tick: 3600, label }] };
    const expected = alignExpected(window, annotation);
    assert.equal(expected.expected_label, null); assert.equal(expected.reason, reason);
    assert.equal(window.availability, "ready"); assert.equal(window.X.length, 3600);
  }
  assert.equal(alignExpected(window, null).reason, "no_reference");
  const transition = { ...payload.annotations, intervals: [
    { start_tick: 0, end_tick: 1800, label: "(N" }, { start_tick: 1800, end_tick: 3600, label: "(AFIB" }
  ] };
  assert.equal(alignExpected(window, transition).reason, "reference_transition");
});

for (const total of [3600, 7200, 9000]) test(`#142 true source EOF at ${total / 360}s reports a tail only when a partial interval exists`, () => {
  const windows = [], replay = createReferenceReplay({ onWindow: window => windows.push(window) });
  replay.load(referencePayload("201", total)); replay.advanceTo(total * 1000 / 360);
  const state = replay.getState();
  assert.equal(windows.length, Math.ceil(total / 3600));
  assert.deepEqual(windows.map(window => window.availability), total === 9000 ? ["ready", "ready", "not_ready"] : Array(total / 3600).fill("ready"));
  const view = analysisPresentation({ inference: { state: { results: [] }, serviceState: {} }, mode: "replay", referenceProfile: true,
    analyticalState: state.analyticalState, replayState: { status: "finished", loadedCount: total } });
  assert.equal(view.interval, total === 9000 ? "Reproducción finalizada. El intervalo final está incompleto" : "Reproducción finalizada");
});

function boundedDevelopmentFixture({ auxiliary = true } = {}) {
  const payload = referencePayload("100", auxiliary ? 7201 : 7200);
  payload.manifest = { artificial: false, clinical_data: true, expires_at: "2100-01-01T00:00:00Z", split: "train", label: "Artificial fixture of a bounded development delivery" };
  payload.visible_scope = { start_tick: 0, end_tick: 7200, ticks_per_second: 360 };
  if (auxiliary) payload.auxiliary_scope = { start_tick: 7200, end_tick: 7201, purpose: "causal_boundary" };
  payload.fragments.forEach(fragment => { fragment.reader_state.end_of_source = false; fragment.reader_state.source_end_tick = 650000; });
  return payload;
}

test("#142 authorized 20s prefix uses real successor causally, never in X or visual buffer, and never manufactures EOF or third window", () => {
  const outputs = [];
  for (const step of [1, 10, 32, 7200]) {
    const windows = [], bufferRef = { current: [] }, replay = createReferenceReplay({ bufferRef, visualCapacity: 8000, onWindow: window => windows.push(window) });
    const payload = boundedDevelopmentFixture(), before = structuredClone(payload);
    replay.load(payload);
    assert.equal(replay.getState().durationMs, 20000); assert.equal(replay.getState().loadedCount, 7200);
    for (let tick = 0; tick < 7200; tick += step) {
      replay.advanceTo(tick * 1000 / 360);
      assert.ok(windows.every(window => window.end_tick <= tick), "successor cannot become available before original tick");
    }
    replay.advanceTo(20000);
    const state = replay.getState();
    assert.equal(state.playedCount, 7200); assert.equal(state.analyticalState.total_samples_received, 7201);
    assert.equal(state.analyticalState.end_of_source, false); assert.equal(state.fragmentLimited, true);
    assert.deepEqual(windows.map(window => [window.start_tick, window.end_tick, window.availability]), [[0, 3600, "ready"], [3600, 7200, "ready"]]);
    assert.deepEqual(windows.flatMap(window => window.samples.time_ticks), Array.from({ length: 7200 }, (_, i) => i));
    assert.equal(bufferRef.current.length, 7200); assert.equal(bufferRef.current.at(-1).time_ticks, 7199);
    assert.deepEqual(windows.flatMap(window => window.X), before.fragments.flatMap(fragment => fragment.signal.samples.values).slice(0, 7200));
    assert.deepEqual(payload, before);
    replay.advanceTo(30000); assert.equal(windows.length, 2); assert.equal(replay.getState().currentTimeMs, 20000);
    outputs.push(windows);
  }
  for (const windows of outputs.slice(1)) assert.deepEqual(windows, outputs[0]);
});

test("#142 prefix without successor leaves its second interval pending, and excess/undeclared auxiliary samples are rejected", () => {
  const windows = [], replay = createReferenceReplay({ onWindow: window => windows.push(window) });
  replay.load(boundedDevelopmentFixture({ auxiliary: false })); replay.advanceTo(20000);
  assert.equal(windows.length, 1); assert.equal(replay.getState().analyticalState.pending_sample_count, 3600);
  assert.equal(replay.getState().analyticalState.end_of_source, false);
  const unlabelled = boundedDevelopmentFixture(); delete unlabelled.auxiliary_scope;
  assert.throws(() => replay.load(unlabelled), /fuera del soporte/);
  const extra = boundedDevelopmentFixture(); extra.auxiliary_scope.end_tick += 1;
  assert.throws(() => replay.load(extra), /Contexto causal/);
  const falseEof = boundedDevelopmentFixture(); falseEof.fragments.at(-1).reader_state.end_of_source = true;
  assert.throws(() => replay.load(falseEof), /EOF/);
});

test("#142 real-source metadata fixture never enters artificial or real inference; seek and model changes preserve zero requests", async () => {
  let requests = 0;
  const client = createInferenceClient({ request: async () => { requests += 1; throw new Error("Unexpected real inference"); } });
  const payload = boundedDevelopmentFixture();
  const replay = createReferenceReplay({ onWindow: window => client.submitWindow(window), onReset: () => client.reset() });
  client.setExample(payload); client.configure(model); replay.load(payload); replay.advanceTo(20000); await flush();
  assert.equal(requests, 0); assert.equal(client.getState().results.length, 2);
  assert.equal(client.getState().results[0].expected.expected_label, "N");
  assert.equal(client.getState().results[1].expected.expected_label, "AFIB");
  client.configure({ id: "fcn-wang", version: "1", hash: "b".repeat(64) }); replay.seek(20000); await flush();
  assert.equal(requests, 0); assert.equal(client.getState().results.length, 2);
  assert.ok(client.getState().results.every(entry => entry.result.status === "unavailable" && entry.result.predicted_class === null));
  client.dispose();
});

test("#142 request projection removes annotations/expected and keeps untouched X", () => {
  const window = windowsOf()[0]; window.expected = { secret: "must-not-leak" };
  const projected = projectWindow(window);
  assert.equal(Object.hasOwn(projected, "annotations"), false);
  assert.equal(Object.hasOwn(projected, "expected"), false);
  assert.deepEqual(projected.X, window.X);
  projected.X[0] = 100;
  assert.notEqual(projected.X[0], window.X[0]);
});

test("#142 result matching rejects each changed binding, model version/hash and mismatched support", () => {
  const request = { request_id: "one", generation: 1, model_id: model.id, window: windowsOf()[0] };
  const response = responseFor(request);
  assert.equal(validateInferenceResponse(response, request, model), true);
  for (const field of Object.keys(response.binding)) {
    assert.equal(validateInferenceResponse({ ...response, binding: { ...response.binding, [field]: "wrong" } }, request, model), false, field);
  }
  for (const field of ["request_id", "generation", "model_id", "model_version", "model_hash"]) {
    assert.equal(validateInferenceResponse({ ...response, [field]: "wrong" }, request, model), false, field);
  }
  assert.equal(validateInferenceResponse({ ...response, binding: undefined }, request, model), false);
  assert.equal(validateInferenceResponse({ ...response, result: { ...response.result, scores: { values: [0.5, 0.5] } } }, request, model), false);
  assert.equal(validateInferenceResponse({ ...response, result: { ...response.result, predicted_class: "N" } }, request, model), false);
});

test("#142 queue transmits registered artificial source only; no clinical data on missing permission", async () => {
  let calls = 0;
  const client = createInferenceClient({ request: async (_path, options) => { calls += 1; return responseFor(JSON.parse(options.body)); } });
  client.configure(model);
  client.submitWindow(windowsOf()[0]); await flush();
  assert.equal(calls, 0); assert.equal(client.getState().results[0].result.detail_code, "source_not_authorized");
  client.reset(); client.setExample(referencePayload()); client.submitWindow(windowsOf()[0]); await flush();
  assert.equal(calls, 1); assert.equal(client.getState().results[0].result.technical_label, "FIXTURE_A");
  assert.equal(client.getState().results[0].expected.expected_label, "N"); client.dispose();
});

test("#142 explicit example identity uses UTF8 CSV SHA256, never filename or client boolean", () => {
  const csv = "value,time_ms\n1,0\n2,5\n";
  assert.deepEqual([...recognizedExampleSources({ kind: "capture", csv, manifest: { artificial: true, clinical_data: false } })], [`local-csv-text:sha256:${sha256Hex(csv)}`]);
  assert.equal(recognizedExampleSources({ isFixture: true, source_id: "forged" }).size, 0);
});

test("#142 late responses cannot contaminate a new generation, source or model", async () => {
  let resolve, saved;
  const client = createInferenceClient({ request: (_path, options) => new Promise((done) => { resolve = done; saved = JSON.parse(options.body); }) });
  client.configure(model); client.setExample(referencePayload()); client.submitWindow(windowsOf()[0]);
  client.reset("seek"); resolve(responseFor(saved)); await flush();
  assert.equal(client.getState().results.length, 0); assert.equal(client.getState().inFlight, 0); client.dispose();
});

test("#142 finite queue reports saturation, keeps previous intervals and deduplicates", async () => {
  let resolve, saved;
  const client = createInferenceClient({ queueLimit: 1, request: (_path, options) => new Promise((done) => { resolve = done; saved = JSON.parse(options.body); }) });
  client.configure(model); client.setExample(referencePayload()); const windows = windowsOf();
  assert.equal(client.submitWindow(windows[0]), true); assert.equal(client.submitWindow(windows[0]), false);
  client.submitWindow(windows[1]); client.submitWindow(windows[2]);
  assert.equal(client.getState().pending, 1); assert.equal(client.getState().dropped, 1);
  assert.equal(client.getState().results[0].result.detail_code, "queue_full");
  resolve(responseFor(saved)); await flush(); client.dispose();
});

test("#142 timeout is finite, observable and distinct from backend transport failure", async () => {
  const client = createInferenceClient({ timeoutMs: 5, request: () => new Promise(() => {}) });
  client.configure(model); client.setExample(referencePayload()); client.submitWindow(windowsOf()[0]);
  await new Promise((resolve) => setTimeout(resolve, 15));
  assert.equal(client.getState().results[0].result.detail_code, "timeout"); client.dispose();
  await assert.rejects(requestResearchJson("/anything", { fetchImpl: async () => { throw new TypeError("network"); } }),
    (error) => error instanceof ApiRequestError && error.code === "backend_unavailable");
  await assert.rejects(requestResearchJson("/anything", { fetchImpl: async () => ({ ok: false, status: 404, json: async () => ({}) }) }),
    (error) => error.code === "route_unavailable");
  await assert.rejects(requestResearchJson("/anything", { fetchImpl: async () => ({ ok: true, status: 200, json: async () => { throw new Error("bad json"); } }) }),
    (error) => error.code === "invalid_response");
});

test("#142 reference Replay uses original ticks/profile and consumer before visual truncation", () => {
  const payload = referencePayload(), windows = [], bufferRef = { current: [] };
  const replay = createReferenceReplay({ bufferRef, visualCapacity: 20, onWindow: (window) => windows.push(window) });
  replay.load(payload); replay.advanceTo(25000);
  assert.equal(windows.length, 3); assert.equal(windows[0].availability, "ready");
  assert.equal(windows[2].reason_code, "insufficient_data");
  assert.equal(windows[0].X.length, 3600); assert.equal(bufferRef.current.length, 20);
  assert.equal(bufferRef.current.at(-1).time_ms, 8999 * 1000 / 360);
  assert.equal(bufferRef.current.at(-1).unit, "mV");
  assert.equal(replay.getState().analyticalState.end_of_source, true);
});

test("#142 reference delivery batch 1/10/32/full has identical complete semantics and causal windows", () => {
  const payload = referencePayload("201", 7200, 3600), outputs = [];
  for (const step of [1, 10, 32, 7200]) {
    const windows = [], replay = createReferenceReplay({ onWindow: (window) => windows.push(window) });
    replay.load(payload);
    for (let tick = 0; tick <= 7200; tick += step) {
      replay.advanceTo(tick * 1000 / 360);
      assert.ok(windows.every((window) => window.end_tick <= tick + 1 || window.decision_time === null));
    }
    replay.advanceTo(20000);
    outputs.push(windows);
  }
  for (const output of outputs.slice(1)) assert.deepEqual(output, outputs[0]);
  // #141 open gap (3599,3601) intersects BOTH half-open candidate windows.
  assert.equal(outputs[0][0].reason_code, "gap"); assert.equal(outputs[0][1].reason_code, "gap");
});

test("#142 reference seek resets before replay, preserves deterministic windows and independent 201/202 clocks", () => {
  const operations = [], replay = createReferenceReplay({ onReset: () => operations.push("reset"), onWindow: (window) => operations.push(window) });
  replay.load(referencePayload()); replay.advanceTo(21000);
  const old = operations.find((item) => typeof item === "object"); operations.length = 0;
  replay.seek(11000);
  assert.equal(operations[0], "reset");
  assert.equal(operations[1].window_id, old.window_id); assert.notEqual(operations[1].execution_id, old.execution_id);
  const firstClock = operations[1].clock_id;
  replay.load(referencePayload("202")); replay.advanceTo(11000);
  assert.notEqual(operations.at(-1).clock_id, firstClock);
});

test("#142 changing expected alone leaves original reference X unchanged", () => {
  const payload = referencePayload(), modified = structuredClone(payload); modified.annotations.intervals[0].label = "(AFIB";
  const run = (example) => { const windows = [], replay = createReferenceReplay({ onWindow: (window) => windows.push(window) });
    replay.load(example); replay.advanceTo(11000); return windows[0]; };
  const original = run(payload), changed = run(modified);
  assert.deepEqual(changed.X, original.X); assert.equal(changed.window_id, original.window_id);
  assert.notEqual(alignExpected(original, payload.annotations).expected_label, alignExpected(changed, modified.annotations).expected_label);
});

test("#142 replacing/cancelling a source unloads old reference data, while restart preserves it", () => {
  const replay = createReferenceReplay(); replay.load(referencePayload()); replay.advanceTo(11000);
  replay.reset(); assert.equal(replay.getState().loadedCount, 9000);
  replay.unload(); replay.suspend(); replay.resume();
  assert.equal(replay.getState().loadedCount, 0); assert.equal(replay.getState().sampleCount, 0);
  assert.equal(replay.getState().example, null); assert.equal(replay.getState().analyticalState.windows_emitted, 0);
});

test("#142 capped development preview does not manufacture EOF of the original record", () => {
  const payload = referencePayload(); payload.fragments.at(-1).reader_state.end_of_source = false;
  const replay = createReferenceReplay(); replay.load(payload); replay.advanceTo(25000);
  assert.equal(replay.getState().analyticalState.end_of_source, false);
  assert.equal(replay.getState().analyticalState.windows_emitted, 2);
});

test("#142 fixture proof is absent for genuine development, even with same fragments", () => {
  const real = referencePayload(); real.manifest = { artificial: false, clinical_data: true };
  assert.equal(recognizedExampleSources(real).size, 0);
});

test("#142 development transport respects granted prefix and refuses reconstruction without it before I/O", async () => {
  let calls = 0, sent;
  const fetchImpl = async (_url, options) => { calls += 1; sent = JSON.parse(options.body); return { ok: true, status: 200, json: async () => ({ artificial: "request-only-test" }) }; };
  await fetchDevelopment({ record_id: "201", split: "train", start_tick: 0, end_tick: 5000 }, { fetchImpl });
  assert.deepEqual(sent, { split: "train", start_tick: 0, count: 5000 });
  assert.throws(() => fetchDevelopment({ record_id: "201", split: "train", start_tick: 500, end_tick: 9000 }, { fetchImpl }),
    (error) => error.code === "reference_prefix_required");
  assert.equal(calls, 1);
});

test("#142 transport errors preserve status code and notify service health without a retry loop", async () => {
  await assert.rejects(requestResearchJson("/anything", { fetchImpl: async () => ({ ok: false, status: 429,
    json: async () => ({ error: "replay_busy" }) }) }), (error) => error.code === "replay_busy");
  let calls = 0, health = null;
  const client = createInferenceClient({ onServiceError: (error) => { health = error.code; }, request: async () => {
    calls += 1; throw new ApiRequestError("backend_unavailable", "fixture offline");
  } });
  client.configure(model); client.setExample(referencePayload()); const windows = windowsOf();
  client.submitWindow(windows[0]); client.submitWindow(windows[1]); await flush();
  assert.equal(health, "backend_unavailable"); assert.equal(calls, 1);
  assert.equal(client.getState().results[1].result.detail_code, "service_unavailable"); client.dispose();
});

test("#142 bounded UI history does not allow an old duplicate to become a new event", async () => {
  const client = createInferenceClient({ historyLimit: 2, queueLimit: 1, request: async (_path, options) => responseFor(JSON.parse(options.body)) });
  client.configure(model); client.setExample(referencePayload()); const original = windowsOf()[0];
  for (let i = 0; i < 10; i += 1) {
    client.submitWindow({ ...original, window_id: `${original.window_id}/${i}`, start_tick: i * 3600, end_tick: (i + 1) * 3600 }); await flush();
  }
  assert.equal(client.getState().results.length, 2); assert.equal(client.getState().discardedHistory, 8);
  assert.equal(client.submitWindow({ ...original, window_id: `${original.window_id}/0` }), false);
  client.dispose();
});

test("#142 actual artificial #125 bridge -> sliced Replay -> #141 -> backend service matches bound results", async () => {
  // Same service and authentic adapter as HTTP. Isolated service generates its
  // own temporary artificial bundle; no ECG, scientific weights or test reads.
  const { createResearchService } = await import("../../../backend/src/research/researchService.js");
  const service = createResearchService({ repoRoot: new URL("../../..", import.meta.url).pathname, isolated: true });
  const payload = await service.example("reference-201"), selected = service.capabilities().models.find((entry) => entry.id === "fixture-v1");
  const client = createInferenceClient({ request: (_path, options) => service.infer(JSON.parse(options.body)) });
  client.configure(selected); client.setExample(payload);
  const replay = createReferenceReplay({ onWindow: client.submitWindow }); replay.load(payload);
  for (let tick = 0; tick < 9000; tick += 32) replay.advanceTo(tick * 1000 / 360);
  replay.advanceTo(25000);
  for (let turn = 0; turn < 20 && (client.getState().pending || client.getState().inFlight); turn += 1) await flush();
  const results = client.getState().results;
  assert.equal(results.length, 3);
  assert.deepEqual(results.map((entry) => entry.result.status), ["available", "available", "unavailable"]);
  assert.deepEqual(results.map((entry) => entry.result.technical_label), ["FIXTURE_A", "FIXTURE_B", null]);
  assert.deepEqual(results.map((entry) => entry.expected.expected_label), ["N", "AFIB", null]);
  assert.ok(results.every((entry) => entry.result.scores === null));
  assert.ok(service.diagnostics().cache_hits > 0); client.dispose();
});

test("#142 development permission expiry invalidates cached samples and context before seek/replay without renewal", () => {
  let now = Date.parse("2026-10-26T12:00:00Z");
  const payload = boundedDevelopmentFixture(); payload.manifest.expires_at = "2026-10-26T12:00:01Z";
  const windows = [], bufferRef = { current: [] };
  const replay = createReferenceReplay({ now: () => now, bufferRef, onWindow: window => windows.push(window) });
  replay.load(payload); replay.advanceTo(11000);
  assert.equal(windows.length, 1); assert.ok(bufferRef.current.length > 0);
  now += 1000;
  replay.seek(20000);
  assert.equal(windows.length, 1); assert.equal(bufferRef.current.length, 0);
  assert.equal(replay.getState().authorizationExpired, true); assert.equal(replay.getState().example, null);
  assert.equal(replay.getState().loadedCount, 0); assert.equal(replay.getState().analyticalState.windows_emitted, 0);
  assert.throws(() => replay.load(payload), /caducado/);
  const missing = boundedDevelopmentFixture(); delete missing.manifest.expires_at;
  assert.throws(() => replay.load(missing), /ausente/);
  replay.load(referencePayload()); assert.equal(replay.getState().authorizationExpired, false);
});

const fcnModel = { id: "fcn-wang-seed42", version: "issue123_fcn_screening_01", hash: "b".repeat(64), transform_sha256: "e".repeat(64), kind: "real" };
function fcnResponse(request) {
  const value = responseFor(request, fcnModel);
  const binding = { ...windowBinding(request.window), record_id: request.window.identity.record_id, split: "train", x_sha256: "c".repeat(64), tensor_sha256: "d".repeat(64) };
  value.result = { ...value.result, channel_ref: request.window.channel_ref, interval: { ...value.result.interval, ticks_per_second: 360 }, predicted_class: "N", technical_label: null, scores: [0.5, 0.5], result_kind: "model",
    preparation_ref: "train_global_zscore_v1/sha256:" + "e".repeat(64), representation_ref: "sequence/MLII/mV/360Hz/3600/float32",
    detail_code: "authorized_bounded_comparison", execution_evidence: { status: "COMPLETED", model_id: fcnModel.id, model_version: fcnModel.version,
      checkpoint_sha256: fcnModel.hash, class_order: ["N", "AFIB"], predicted_class: "N", scores: [0.5, 0.5], logits: [0, 0], binding,
      tensor_sha256: binding.tensor_sha256, route: "web", device: "cpu", precision: "float32", batch: 1, threads: 4, batchnorm_unchanged: true,
      reused: false, consumption_key: "f".repeat(64), equivalence: { window_id: binding.window_id, status: "PENDING_PAIR", atol: 0, rtol: 0 }, campaign_status: "PENDING" } };
  return value;
}
test("#142 real response validates class order, bounded scores, logits, evidence and unavailable nulls", () => {
  const request = { request_id: "fcn-response", generation: 4, model_id: fcnModel.id, window: windowsOf(referencePayload("100"))[0] };
  const original = fcnResponse(request);
  assert.equal(validateInferenceResponse(original, request, fcnModel), true);
  const mutations = [
    r => { r.result.predicted_class = "NONEXISTENT_CLASS"; },
    r => { r.result.scores = [-1, 2]; }, r => { r.result.scores = [0.7, 0.7]; }, r => { r.result.scores = [NaN, 1]; },
    r => { r.result.scores = [0.5]; }, r => { r.result.technical_label = "FIXTURE_A"; },
    r => { r.result.execution_evidence.class_order.reverse(); }, r => { r.result.execution_evidence.predicted_class = "AFIB"; },
    r => { r.result.execution_evidence.scores = [0.4, 0.6]; }, r => { r.result.execution_evidence.logits = [0, 2]; },
    r => { r.result.execution_evidence.binding.clock_id = "other"; }, r => { r.result.execution_evidence.route = "offline"; },
    r => { r.result.execution_evidence.checkpoint_sha256 = "a".repeat(64); }, r => { r.result.execution_evidence = null; },
    r => { r.result.execution_evidence.reused = true; }, r => { r.result.execution_evidence.equivalence.status = "FAILED"; },
    r => { r.result.execution_evidence.campaign_status = "STOPPED"; }, r => { r.result.execution_evidence.equivalence.atol = 0.01; },
    r => { r.result.status = "unavailable"; r.result.reason_code = "inference_error"; },
  ];
  for (const mutate of mutations) {
    const changed = structuredClone(original); mutate(changed);
    assert.equal(validateInferenceResponse(changed, request, fcnModel), false, mutate.toString());
  }
  const unavailable = structuredClone(original);
  Object.assign(unavailable.result, { status: "unavailable", reason_code: "inference_error", predicted_class: null, scores: null, execution_evidence: null });
  assert.equal(validateInferenceResponse(unavailable, request, fcnModel), true);
  const cached = structuredClone(original); cached.result.execution_evidence.reused = true; cached.result.detail_code = "conserved_comparison_result";
  assert.equal(validateInferenceResponse(cached, request, fcnModel), true);
});


async function allowedFcnCampaign(selected = fcnModel) {
  const windows = ["100", "203"].flatMap(record => windowsOf(referencePayload(record)).slice(0, 2));
  const rows = await Promise.all(windows.map(async window => {
    const bytes = new ArrayBuffer(window.X.length * 8), view = new DataView(bytes);
    window.X.forEach((value, index) => view.setFloat64(index * 8, value, true));
    const hash = Buffer.from(await crypto.subtle.digest("SHA-256", bytes)).toString("hex");
    return { window_id: window.window_id, record_id: window.identity.record_id, split: window.identity.record_id === "100" ? "train" : "validation",
      source_ref: window.source_ref, clock_id: window.clock_id, signal_epoch_id: window.signal_epoch_id, start_tick: window.start_tick,
      end_tick: window.end_tick, x_sha256: hash, tensor_sha256: "d".repeat(64) };
  }));
  const state = { activated: true, descriptor: { schema: "issue142_campaign_descriptor/1.0.0", authorization_sha256: "9".repeat(64),
    model_id: selected.id, model_version: selected.version, artifact_hashes: { checkpoint: selected.hash }, expires_at: "2100-01-01T00:00:00Z",
    tolerances: { atol: 0, rtol: 0 }, max_forwards: 8, routes: ["offline", "web"], temporal_policy_ref: windows[0].temporal_policy_ref, windows: rows },
    campaign: { status: "PENDING" } };
  return { windows, state, response(request) {
    const value = fcnResponse(request), row = rows.find(item => item.window_id === request.window.window_id);
    Object.assign(value, { model_id: selected.id, model_version: selected.version, model_hash: selected.hash });
    Object.assign(value.result, { model_ref: `${selected.id}/${selected.version}/sha256:${selected.hash}`,
      result_kind: selected.kind === "fixture_fcn" ? "artificial_fcn" : "model" });
    Object.assign(value.result.execution_evidence, { binding: row, model_id: selected.id, model_version: selected.version, checkpoint_sha256: selected.hash });
    return value;
  } };
}
async function settleClient(client) { for (let turn = 0; turn < 80 && (client.getState().pending || client.getState().inFlight); turn += 1) await flush(); }
for (const kind of ["real", "fixture_fcn"]) test(`#142 ${kind} route requires active campaign and only transmits its exact permitted windows`, async () => {
  const selected = { ...fcnModel, kind, authorized: true, loaded: true, available: true }, proof = await allowedFcnCampaign(selected), requests = [];
  const client = createInferenceClient({ request: async (path, options) => { const request = JSON.parse(options.body); requests.push({ path, request }); return proof.response(request); } });
  client.configure(selected);
  client.submitWindow(proof.windows[0]); await settleClient(client); assert.equal(requests.length, 0, "capabilities booleans alone do not grant a source");
  client.setCampaign(proof.state); client.reset("seek");
  client.submitWindow(proof.windows[0]); await settleClient(client);
  assert.equal(requests.length, 1); assert.equal(requests[0].path, "/api/inference/windows");
  assert.equal(Object.hasOwn(requests[0].request.window, "annotations"), false);
  assert.equal(client.getState().results[0].result.predicted_class, "N");
  client.configure({ ...selected, forwards_reserved: 1 });
  assert.equal(client.getState().results.length, 1, "observational capabilities changes do not erase results");
  assert.equal(client.submitWindow(proof.windows[0]), false); assert.equal(requests.length, 1);
  client.reset("seek"); const adc = structuredClone(proof.windows[0]); adc.channel.name = "A0"; adc.channel.unit = "ADC_count";
  client.submitWindow(adc); await settleClient(client); assert.equal(requests.length, 1);
  client.reset("seek"); const unknown = structuredClone(proof.windows[0]); unknown.source_ref = "not-registered";
  client.submitWindow(unknown); await settleClient(client); assert.equal(requests.length, 1);
  client.dispose();
});
test("#142 real invalid response stops queued operations and is unavailable without a default N", async () => {
  const proof = await allowedFcnCampaign(), calls = [], stops = [];
  const client = createInferenceClient({ request: async (_path, options) => { const request = JSON.parse(options.body); calls.push(request);
    const response = proof.response(request); response.result.scores = [-1, 2]; return response; }, onProtocolError: reason => stops.push(reason) });
  client.configure({ ...fcnModel, authorized: true, loaded: true, available: true }); client.setCampaign(proof.state);
  client.submitWindow(proof.windows[0]); client.submitWindow(proof.windows[1]); await settleClient(client);
  assert.equal(calls.length, 1); assert.deepEqual(stops, ["fcn_invalid_web_response"]);
  assert.equal(client.getState().results.length, 2);
  assert.ok(client.getState().results.every(entry => entry.result.status === "unavailable" && entry.result.predicted_class === null)); client.dispose();
});
test("#142 changed X is rejected before HTTP and stops comparison; expired or stopped campaign creates no request", async () => {
  const proof = await allowedFcnCampaign(), stops = []; let calls = 0;
  const client = createInferenceClient({ request: async () => { calls += 1; }, onProtocolError: reason => stops.push(reason) });
  client.configure({ ...fcnModel, authorized: true, loaded: true, available: true }); client.setCampaign(proof.state);
  const changed = structuredClone(proof.windows[0]); changed.X[0] += 0.1; client.submitWindow(changed); await settleClient(client);
  assert.equal(calls, 0); assert.deepEqual(stops, ["fcn_input_identity_mismatch"]);
  for (const change of [state => { state.descriptor.expires_at = "2000-01-01T00:00:00Z"; }, state => { state.campaign.status = "STOPPED"; }, state => { state.activated = false; }]) {
    client.reset(); client.configure({ ...fcnModel, authorized: true, loaded: true, available: true });
    const state = structuredClone(proof.state); change(state); client.setCampaign(state);
    client.submitWindow(proof.windows[0]); await settleClient(client); assert.equal(calls, 0);
  }
  client.dispose();
});
test("#142 comparison cancellation discards late response; busy sibling does not request a campaign stop", async () => {
  const proof = await allowedFcnCampaign(), requests = [], stops = [];
  const client = createInferenceClient({ request: (_path, options) => new Promise(resolve => requests.push({ request: JSON.parse(options.body), resolve })), onProtocolError: reason => stops.push(reason) });
  client.configure({ ...fcnModel, authorized: true, loaded: true, available: true }); client.setCampaign(proof.state); client.submitWindow(proof.windows[0]);
  for (let turn = 0; turn < 80 && !requests.length; turn += 1) await flush();
  assert.equal(requests.length, 1); client.reset("source_changed"); requests[0].resolve(proof.response(requests[0].request)); await settleClient(client); await flush();
  assert.equal(client.getState().results.length, 0); client.dispose();
  for (const code of ["fcn_campaign_locked", "comparison_busy"]) {
  const busy = createInferenceClient({ request: async () => { throw Object.assign(new Error("Busy"), { code }); }, onProtocolError: reason => stops.push(reason) });
  busy.configure({ ...fcnModel, authorized: true, loaded: true, available: true }); busy.setCampaign(proof.state); busy.submitWindow(proof.windows[0]); await settleClient(busy);
  assert.deepEqual(stops, []); assert.equal(busy.getState().results[0].result.predicted_class, null); busy.dispose();
  }
});

test("#142 blocked FCN reports model permission before campaign scope; authorized out-of-scope stays a source rejection", async () => {
  let requests = 0;
  const client = createInferenceClient({ request: async () => { requests += 1; throw new Error("Must stay local"); } });
  const payload = referencePayload("100"), window = windowsOf(payload)[0];
  client.setExample(payload);
  client.configure({ ...fcnModel, authorized: false, loaded: false, available: false });
  client.submitWindow(window); await settleClient(client);
  assert.equal(client.getState().results[0].result.detail_code, "model_not_authorized");
  assert.equal(client.getState().results[0].result.predicted_class, null);
  client.reset(); client.configure({ ...fcnModel, authorized: true, loaded: true, available: true });
  client.submitWindow(window); await settleClient(client);
  assert.equal(client.getState().results[0].result.detail_code, "source_not_authorized");
  assert.equal(requests, 0); client.dispose();
});
