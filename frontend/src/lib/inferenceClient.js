import { canonicalJson, sha256Hex } from "./analyticalIdentity.js";
import { ANALYTICAL_CONTRACT_VERSION } from "./analyticalConsumer.js";
import { requestResearchJson } from "./apiConfig.js";

export const INFERENCE_LIMITS = Object.freeze({ queue: 8, history: 30, timeoutMs: 8000 });
const BINDING_FIELDS = ["execution_id", "window_id", "source_ref", "signal_epoch_id", "clock_id", "channel_ref",
  "start_tick", "end_tick", "window_policy_ref", "temporal_policy_ref"];
const clone = (value) => JSON.parse(JSON.stringify(value));
const labels = new Map([["(N", "N"], ["(AFIB", "AFIB"], ["N", "N"], ["AFIB", "AFIB"]]);

// Annotation alignment is a sidecar. Neither this target nor annotations leave
// the browser on the predictor path, and they never change technical eligibility.
export function alignExpected(window, annotations) {
  const absent = { expected_label: null, eligible: false, reason: "no_reference" };
  if (window.identity?.source_type !== "annotated_reference" || !annotations) return absent;
  if (annotations.source_id !== window.source_ref || annotations.signal_epoch_id !== window.signal_epoch_id ||
      annotations.clock_id !== window.clock_id || annotations.record_id !== window.identity.record_id ||
      !["rhythm", "RHYTHM"].includes(annotations.annotation_type) || !Array.isArray(annotations.intervals)) {
    return { ...absent, reason: "reference_identity_mismatch" };
  }
  let frontier = window.start_tick;
  const classes = new Set();
  for (const interval of annotations.intervals) {
    if (interval.end_tick <= window.start_tick || interval.start_tick >= window.end_tick) continue;
    const start = Math.max(window.start_tick, interval.start_tick), end = Math.min(window.end_tick, interval.end_tick);
    if (start !== frontier || !(end > start)) return { ...absent, reason: "incomplete_or_overlapping_reference" };
    frontier = end;
    classes.add(labels.get(interval.label) || (interval.label == null || ["UNKNOWN", "unknown", "?", "(UNK", ""].includes(interval.label) ? "unknown" : `outside_target:${interval.label}`));
  }
  if (frontier !== window.end_tick) return { ...absent, reason: "incomplete_reference" };
  if (classes.size > 1) return { ...absent, reason: "reference_transition" };
  if (classes.has("unknown")) return { ...absent, reason: "reference_unknown" };
  if ([...classes].some(label => label.startsWith("outside_target:"))) return { ...absent, reason: "outside_target" };
  return { expected_label: [...classes][0], eligible: window.availability === "ready", reason: window.reason_code,
    annotation_set_ref: annotations.annotation_set_id, purity: 1 };
}

export function windowBinding(window) {
  return Object.fromEntries(BINDING_FIELDS.map((key) => [key, window[key]]));
}

export function projectWindow(window) {
  // Explicit feature projection: X contains only original amplitudes. Keep
  // identity, clocks and support as envelope metadata for contract validation.
  const { annotations: _annotations, expected: _expected, ...metadata } = window;
  return clone({ ...metadata, X: window.availability === "ready" ? window.X : null });
}

export function validateInferenceResponse(response, request, model) {
  if (!response || response.request_id !== request.request_id || response.generation !== request.generation ||
      response.model_id !== model.id || response.model_version !== model.version || response.model_hash !== model.hash ||
      !response.binding || BINDING_FIELDS.some((key) => response.binding[key] !== request.window[key])) return false;
  const result = response.result;
  if (!result || result.contract_version !== ANALYTICAL_CONTRACT_VERSION || typeof result.result_id !== "string" ||
      result.execution_id !== request.window.execution_id || result.window_ref !== request.window.window_id ||
      result.source_ref !== request.window.source_ref || result.signal_epoch_id !== request.window.signal_epoch_id ||
      result.clock_id !== request.window.clock_id || result.interval?.start_tick !== request.window.start_tick ||
      result.interval?.end_tick !== request.window.end_tick || result.decision_time !== request.window.decision_time ||
      result.model_ref !== `${model.id}/${model.version}/sha256:${model.hash}` ||
      !["available", "unavailable"].includes(result.status)) return false;
  if (result.status === "unavailable" && (result.predicted_class !== null || result.scores !== null || !result.reason_code)) return false;
  if (result.status === "available" && (request.window.availability !== "ready" || result.reason_code != null)) return false;
  // Technical fixture never supplies a clinical score or N/AFIB prediction.
  if (model.id === "fixture-v1" && (result.scores !== null ||
      (result.status === "available" && (!["FIXTURE_A", "FIXTURE_B"].includes(result.technical_label) ||
        result.predicted_class !== result.technical_label)))) return false;
  return true;
}

export function recognizedExampleSources(example) {
  if (example?.manifest?.artificial !== true || example?.manifest?.clinical_data !== false) return new Set();
  if (example?.kind === "reference" && Array.isArray(example.fragments)) {
    return new Set(example.fragments.map((fragment) => fragment.signal?.identity?.source_id).filter(Boolean));
  }
  if (example?.kind === "capture" && typeof example.csv === "string") {
    return new Set([`local-csv-text:sha256:${sha256Hex(example.csv)}`]);
  }
  return new Set();
}

/** One request in flight, bounded FIFO/history. Cancellation is an optimization;
 * generation and full identity checks remain authoritative for late responses.
 * No retry loop, and no automatic fixture fallback from a blocked real model. */
export function createInferenceClient({ request = requestResearchJson, onChange = () => {}, onServiceError = () => {},
  queueLimit = INFERENCE_LIMITS.queue, historyLimit = INFERENCE_LIMITS.history,
  timeoutMs = INFERENCE_LIMITS.timeoutMs } = {}) {
  let generation = 0, serial = 0, model = null, ready = false, disposed = false;
  let queue = [], results = [], active = null, dropped = 0, discardedHistory = 0;
  let exampleSources = new Set(), annotations = null;
  const seen = new Set(), deliveredFrontiers = new Map();
  const snapshot = () => ({ generation, results: [...results], pending: queue.length,
    inFlight: active ? 1 : 0, dropped, discardedHistory, limits: INFERENCE_LIMITS });
  const publish = () => { if (!disposed) onChange(snapshot()); };
  function retain(item) {
    results.push(item);
    if (results.length > historyLimit) { results.shift(); discardedHistory += 1; }
    publish();
  }
  function localResult(window, expected, detailCode) {
    return { binding: windowBinding(window), window: { ...windowBinding(window),
      ticks_per_second: window.timebase.ticks_per_second, availability: window.availability,
      reason_code: window.reason_code }, expected, model_id: model?.id || null,
      result: { status: "unavailable", reason_code: window.reason_code || "incompatible_input",
        predicted_class: null, scores: null, technical_label: null, detail_code: detailCode } };
  }
  async function pump() {
    if (disposed || active || queue.length === 0) return;
    if (!ready) {
      for (const item of queue.splice(0)) retain(localResult(item.request.window, item.expected, "service_unavailable"));
      publish();
      return;
    }
    const item = queue.shift();
    const controller = new AbortController();
    const token = { controller, generation, request: item.request };
    active = token; publish();
    let timeout;
    try {
      const response = await Promise.race([
        request("/api/inference/windows", { method: "POST", signal: controller.signal, body: JSON.stringify(item.request) }),
        new Promise((_, reject) => { token.cancel = () => reject(Object.assign(new Error("Cancelado."), { code: "cancelled" })); }),
        new Promise((_, reject) => { timeout = setTimeout(() => {
          controller.abort(); reject(Object.assign(new Error("Tiempo de espera agotado."), { code: "timeout" }));
        }, timeoutMs); })
      ]);
      if (disposed || token.generation !== generation || active !== token) return;
      if (!validateInferenceResponse(response, item.request, item.model)) {
        const local = localResult(item.request.window, item.expected, "response_identity_mismatch");
        local.result.reason_code = "inference_error";
        retain(local);
      } else retain({ ...response, expected: item.expected,
        window: { ...response.binding, ticks_per_second: item.request.window.timebase.ticks_per_second,
          availability: item.request.window.availability, reason_code: item.request.window.reason_code } });
    } catch (error) {
      if (!disposed && token.generation === generation && active === token) {
        const local = localResult(item.request.window, item.expected, error.code || "service_error");
        local.result.reason_code = "inference_error";
        retain(local);
        if (["backend_unavailable", "route_unavailable", "invalid_response", "timeout", "incompatible_service"].includes(error.code)) {
          ready = false; onServiceError(error);
        }
      }
    } finally {
      clearTimeout(timeout);
      if (active === token) { active = null; publish(); void pump(); }
    }
  }
  function reset(_reason = "reset", { clearExample = false } = {}) {
    generation += 1; active?.controller.abort(); active?.cancel?.(); active = null; queue = []; results = [];
    seen.clear(); deliveredFrontiers.clear(); dropped = 0; discardedHistory = 0;
    if (clearExample) { exampleSources.clear(); annotations = null; }
    publish();
  }
  function submitWindow(window, context = {}) {
    if (disposed) return false;
    const key = canonicalJson([generation, model?.id ?? null, window.execution_id, window.window_id]);
    if (seen.has(key)) return false;
    const scope = canonicalJson([generation, model?.id ?? null, window.execution_id, window.source_ref,
      window.signal_epoch_id, window.clock_id, window.channel_ref]);
    // The production consumer emits monotonically ordered nonoverlapping
    // windows. Remember its frontier even after UI history/dedup eviction.
    if (deliveredFrontiers.has(scope) && window.start_tick <= deliveredFrontiers.get(scope)) return false;
    if (deliveredFrontiers.size >= 32 && !deliveredFrontiers.has(scope)) {
      retain(localResult(window, { expected_label: null, eligible: false, reason: "context_limit" }, "context_limit"));
      return false;
    }
    deliveredFrontiers.set(scope, window.start_tick);
    // Replay reconstruction is capped by the consumer; this second bound also
    // keeps dedup metadata finite for long Directo sessions.
    if (seen.size >= historyLimit + queueLimit + 1) seen.delete(seen.values().next().value);
    seen.add(key);
    const expected = alignExpected(window, context.annotations ?? annotations ?? window.annotations);
    if (!exampleSources.has(window.source_ref)) {
      retain(localResult(window, expected, window.channel?.name === "A0" ? "profile_not_authorized" : "source_not_authorized"));
      return true;
    }
    if (!ready || !model) { retain(localResult(window, expected, "service_unavailable")); return true; }
    if (queue.length >= queueLimit) {
      dropped += 1;
      const local = localResult(window, expected, "queue_full"); local.result.reason_code = "inference_error";
      retain(local); return true;
    }
    const requestEnvelope = { request_id: `web-${generation}-${++serial}`, generation, model_id: model.id, window: projectWindow(window) };
    queue.push({ request: requestEnvelope, expected, model: { ...model } }); publish(); void pump(); return true;
  }
  return {
    getState: snapshot, submitWindow, reset,
    setExample(example) { exampleSources = recognizedExampleSources(example); annotations = example?.annotations ?? null; },
    configure(nextModel, available = true) {
      if (canonicalJson(model) !== canonicalJson(nextModel ?? null)) reset("model_changed");
      model = nextModel ? { ...nextModel } : null; ready = available; publish();
    },
    dispose() { reset("unmount", { clearExample: true }); disposed = true; }
  };
}
