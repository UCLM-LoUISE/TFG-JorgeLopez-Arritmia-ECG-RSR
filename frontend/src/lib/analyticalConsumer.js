/** SignalFragment -> analytical windows (#141), before any visual retention.
 * Pure CPU/ESM. No model, resampling, filtering, clock-of-arrival or annotations in X.
 * The temporal identity is a NEW documentary proposal; this module does not approve it.
 */
import {canonicalJson, sha256Hex} from "./analyticalIdentity.js";
import { temporalPolicy, eligibleTemporalWindows, V3_DEFAULT_TEMPORAL_REF } from "./v3TemporalPolicy.js";

export const ANALYTICAL_CONTRACT_VERSION = "ecg_signal_inference/1.0.0";
export const TEMPORAL_POLICY_REF = V3_DEFAULT_TEMPORAL_REF;
export const ANALYTICAL_QUALITY_POLICY_REF = "issue94_conservative_raw_window_v1";
const MAX_RETAINED_EVENTS = 12000;
const MAX_WINDOWS_PER_DELIVERY = 256;
const IDENTITY_FIELDS = ["source_type", "source_id", "capture_id", "device_session_id", "record_id", "subject_id", "group_id", "device_id", "firmware_build_id"];
const SOURCES = new Set(["annotated_reference", "capture_replay", "live"]);
const finite = (value) => typeof value === "number" && Number.isFinite(value);
const integer = (value) => Number.isSafeInteger(value);
const nonempty = (value) => typeof value === "string" && value.length > 0;
const clone = (value) => value == null ? value : JSON.parse(JSON.stringify(value));
const stable = (value) => {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if (value && typeof value === "object") return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${stable(value[key])}`).join(",")}}`;
  return JSON.stringify(value);
};
const overlaps = (issue, start, end) => issue.point != null
  ? issue.point >= start && issue.point < end
  : issue.left < end && issue.right > start; // Open gap (left,right), #94 §6.

// A malformed first fragment still has a source/epoch scope when those fields
// are identifiable. Keep its rejection local, without silently repairing the
// same rejected epoch when a later fragment happens to have valid metadata.
function sourceEpochScope(signal) {
  if (!nonempty(signal?.identity?.source_id) || !SOURCES.has(signal.identity.source_type)
    || !nonempty(signal.signal_epoch_id)) return null;
  return stable([IDENTITY_FIELDS.map((field) => signal.identity[field] ?? null), signal.signal_epoch_id]);
}

function contextFrom(signal, temporalRef) {
  if (!signal || signal.contract_version !== ANALYTICAL_CONTRACT_VERSION || !nonempty(signal.fragment_id)) return {error: "invalid_data", flag: "invalid_contract"};
  const {identity, channel, timebase, provenance} = signal;
  if (!identity || IDENTITY_FIELDS.some((key) => !Object.hasOwn(identity, key)) || !SOURCES.has(identity.source_type) || !nonempty(identity.source_id) || !nonempty(signal.signal_epoch_id)
    || !channel || !Object.hasOwn(channel, "lead") || !Object.hasOwn(channel, "calibration_ref") || !nonempty(channel.channel_id) || !nonempty(channel.name) || !nonempty(channel.unit)
    || !timebase || !Object.hasOwn(timebase, "uniform_period_ticks") || !Object.hasOwn(timebase, "resolution_ticks") || !nonempty(timebase.clock_id) || !finite(timebase.ticks_per_second) || timebase.ticks_per_second <= 0
    || !nonempty(signal.raw_ref)
    || !provenance || !Object.hasOwn(provenance, "dataset_id") || !Object.hasOwn(provenance, "dataset_version")
    || !provenance.artifact_hashes || typeof provenance.artifact_hashes !== "object"
    || !provenance.identity_mapping || typeof provenance.identity_mapping !== "object"
    || !nonempty(provenance.adapter_ref) || !nonempty(provenance.origin_ref)) {
    return {error: "invalid_data", flag: "missing_identity_timebase_or_provenance"};
  }
  if (identity.source_type === "capture_replay" && !nonempty(identity.capture_id)) return {error: "invalid_data", flag: "missing_capture_identity"};
  if (identity.source_type === "annotated_reference" && !nonempty(identity.record_id)) return {error: "invalid_data", flag: "missing_record_identity"};
  if (signal.representation !== "raw" || signal.processing_ref != null) return {error: "incompatible_input", flag: "original_raw_required"};
  if (!["source_observed", "uniform_source_reconstructed"].includes(timebase.timestamp_origin)) return {error: "invalid_data", flag: "unverified_source_time"};
  if (!finite(timebase.grid_origin_tick)) return {error: "invalid_data", flag: "reconstruction_not_verified"};
  const duration = temporalPolicy(temporalRef).context_seconds * timebase.ticks_per_second;
  if (!integer(duration) || !integer(timebase.grid_origin_tick) || !integer(timebase.grid_origin_tick + duration)) return {error: "invalid_data", flag: "nonexact_temporal_materialization"};
  const nominal = signal.nominal_sampling_rate_hz;
  if (!Object.hasOwn(signal, "nominal_sampling_rate_hz") || (nominal !== null && (!finite(nominal) || nominal <= 0))
    || (timebase.resolution_ticks !== null && (!finite(timebase.resolution_ticks) || timebase.resolution_ticks <= 0))) {
    return {error: "invalid_data", flag: "invalid_declared_sampling_metadata"};
  }
  const policy = signal.continuity?.policy_ref;
  const reference = identity.source_type === "annotated_reference";
  if (reference && timebase.grid_origin_tick !== 0) {
    return {error: "incompatible_input", flag: "reference_grid_origin_must_be_zero"};
  }
  if (reference && (channel.name !== "MLII" || channel.lead !== "MLII" || channel.unit !== "mV" || !nonempty(channel.calibration_ref)
    || nominal !== 360 || timebase.resolution_ticks !== 1 || timebase.ticks_per_second !== 360
    || timebase.uniform_period_ticks !== 1 || timebase.timestamp_origin !== "uniform_source_reconstructed" || policy !== "reference_uniform_v1")) {
    return {error: "incompatible_input", flag: "unsupported_reference_profile"};
  }
  if (!reference && (policy !== "device_observed_200_v1" || (nominal !== null && nominal !== 200)
    || channel.name !== "A0" || channel.unit !== "ADC_count"
    || timebase.ticks_per_second !== 1000 || timebase.uniform_period_ticks != null || timebase.timestamp_origin !== "source_observed")) {
    return {error: "incompatible_input", flag: "unidentified_observed_continuity_policy"};
  }
  const result = clone({identity, channel, timebase, signal_epoch_id: signal.signal_epoch_id,
    representation: signal.representation, processing_ref: signal.processing_ref ?? null,
    raw_ref: signal.raw_ref, provenance, nominal_sampling_rate_hz: signal.nominal_sampling_rate_hz ?? null,
    continuity_policy_ref: policy});
  result.duration = duration;
  result.reference = reference;
  result.key = stable({identity, channel, timebase, signal_epoch_id: result.signal_epoch_id,
    representation: result.representation, processing_ref: result.processing_ref,
    continuity_policy_ref: policy, nominal_sampling_rate_hz: result.nominal_sampling_rate_hz, raw_ref: result.raw_ref, provenance: result.provenance});
  return result;
}

function materializeWindowPolicy(context, purpose, temporalRef) {
  const temporal = temporalPolicy(temporalRef);
  const policy = {
    window_policy_id: `window-policy/${encodeURIComponent(context.identity.source_id)}/${encodeURIComponent(context.signal_epoch_id)}/${encodeURIComponent(context.channel.channel_id)}/${encodeURIComponent(context.timebase.clock_id)}`,
    revision: "1.0.0", temporal_policy_ref: temporalRef,
    clock_id: context.timebase.clock_id, signal_epoch_id: context.signal_epoch_id,
    ticks_per_second: context.timebase.ticks_per_second,
    duration_ticks: context.duration, stride_ticks: temporal.stride_seconds * context.timebase.ticks_per_second,
    grid_origin_tick: context.timebase.grid_origin_tick,
    first_decision_tick: context.timebase.grid_origin_tick + Math.ceil(context.duration / (temporal.stride_seconds * context.timebase.ticks_per_second)) * temporal.stride_seconds * context.timebase.ticks_per_second,
    purpose, quality_policy_ref: ANALYTICAL_QUALITY_POLICY_REF,
    context_before_ticks: 0, context_after_ticks: 0, warmup_ticks: 0,
    context_policy: "raw_collection_without_external_context_or_stateful_preparation"
  };
  const hash = sha256Hex(canonicalJson(policy));
  return {...policy, sha256: hash,
    ref: `${policy.window_policy_id}/${policy.revision}/sha256:${hash}`};
}

export function createAnalyticalConsumer({onWindow, onState, onReset, maxSamples = 12000, purpose = "application", temporalPolicyRef = V3_DEFAULT_TEMPORAL_REF} = {}) {
  if (!temporalPolicy(temporalPolicyRef)) throw new TypeError("Unsupported temporal policy");
  let temporalRef = temporalPolicyRef, awaitingPolicyStart = false;
  if (!integer(maxSamples) || maxSamples < 1) throw new TypeError("maxSamples must be a positive safe integer");
  if (!["application", "benchmark_native", "development_duration_comparison"].includes(purpose)) throw new TypeError("Invalid WindowPolicy purpose");
  let execution = 0, executionId = "analytical-execution-0", context = null;
  let pending = [], pendingCount = 0, issues = [], last = null, ordinal = 0, precedingWindowSample = null;
  let nextEnd = null, frontier = null, anchored = false, reconstruction = "from_origin";
  let blocked = false, ended = false, disposed = false, emitted = 0, total = 0, evicted = 0;
  let lastWindow = null, reason = "warming_up", flags = [];
  let rejectedContext = false, rejectedScope = null;
  const startTick = () => nextEnd - context.duration;
  const summary = () => ({execution_id: executionId, availability: "not_ready", reason_code: reason,
    flags: [...flags], source_ref: context?.identity.source_id ?? null,
    device_session_id: context?.identity.device_session_id ?? null,
    signal_epoch_id: context?.signal_epoch_id ?? null, clock_id: context?.timebase.clock_id ?? null,
    channel_ref: context?.channel.channel_id ?? null,
    ticks_per_second: context?.timebase.ticks_per_second ?? null,
    window_policy_ref: context?.windowPolicy.ref ?? null,
    temporal_policy_ref: context ? temporalRef : null,
    data_complete_until_tick: frontier, end_of_source: ended, windows_emitted: emitted,
    total_samples_received: total, retained_samples: pending.length, pending_sample_count: pendingCount,
    maximum_retained_samples: maxSamples, retained_events: issues.length, maximum_retained_events: MAX_RETAINED_EVENTS, evicted_samples: evicted,
    reconstruction_verified: anchored && reconstruction === "from_origin", disposed,
    last_window: lastWindow ? {...lastWindow} : null,
    window_policy: context ? clone(context.windowPolicy) : null});
  const notify = () => { const state = summary(); if (typeof onState === "function") onState(state); return state; };
  const setState = (nextReason, nextFlags = []) => { reason = nextReason; flags = [...new Set(nextFlags)]; };
  function clear() {
    context = null; pending = []; pendingCount = 0; issues = []; last = null; ordinal = 0; precedingWindowSample = null;
    nextEnd = null; frontier = null; anchored = false; blocked = false; ended = false; awaitingPolicyStart = false;
    emitted = 0; total = 0; evicted = 0; lastWindow = null;
    rejectedContext = false; rejectedScope = null;
  }
  function beginExecution({reason: controlReason = "reset", reconstruction: mode = "from_origin"} = {}) {
    if (disposed) throw new Error("Analytical consumer disposed");
    if (!["reset", "source_changed"].includes(controlReason) || !["from_origin", "unverified"].includes(mode)) throw new TypeError("Invalid execution transition");
    clear(); reconstruction = mode; execution += 1; executionId = `analytical-execution-${execution}`;
    onReset?.(controlReason);
    setState(controlReason, mode === "unverified" ? ["reconstruction_not_verified"] : []); notify(); return executionId;
  }
  function issue(kind, {left = null, right = null, point = null, flag = kind,
    leftSampleRef = null, rightSampleRef = null, missingSourceSamples = null, observedTick = point} = {}) {
    const allowedKind = ["index_gap", "time_gap", "invalid_timestamp", "invalid_sample", "epoch_boundary"].includes(kind) ? kind : "invalid_sample";
    const item = {kind: allowedKind, left, right, point, flag};
    const key = canonicalJson(item);
    if (issues.length >= MAX_RETAINED_EVENTS) {blocked = true; setState("invalid_data", ["analytical_event_limit"]); return;}
    if (!issues.some((existing) => existing.key === key)) issues.push({...item, key, leftSampleRef, rightSampleRef, missingSourceSamples, observedTick});
  }
  function sampleRef(sample) {
    if (!sample || !context) return null;
    return stable([context.identity.source_id, context.signal_epoch_id, context.channel.channel_id,
      sample.index == null ? "raw_position" : "source_index", sample.index ?? sample.ordinal]);
  }
  function emitWindow(complete, output, annotations, sourceEnd = null) {
    const start = startTick(), end = nextEnd;
    const selected = pending.filter((sample) => finite(sample.tick) && sample.tick >= start && sample.tick < end);
    const related = issues.filter((item) => overlaps(item, start, end));
    const ownFlags = [...new Set(related.map((item) => item.flag))];
    let code = null;
    if (blocked) {code = reason === "incompatible_input" ? "incompatible_input" : "invalid_data"; ownFlags.push(...flags);}
    else if (!anchored || reconstruction !== "from_origin") {code = "invalid_data"; ownFlags.push("reconstruction_not_verified");}
    else if (related.some((item) => !["index_gap", "time_gap"].includes(item.kind))) code = "invalid_data";
    else if (related.some((item) => ["index_gap", "time_gap"].includes(item.kind))) code = "gap";
    else if (!complete || selected.length < 2) code = "insufficient_data";
    if (!code && context.reference && (selected.length !== context.duration || selected[0].tick !== start || selected.at(-1).tick !== end - 1
      || selected.some((sample, index) => sample.tick !== start + index))) {code = "insufficient_data"; ownFlags.push("incomplete_uniform_support");}
    if (!code && selected.some((sample) => !finite(sample.value))) {code = "invalid_data"; ownFlags.push("invalid_sample");}
    if (!code && selected.every((sample) => sample.value === selected[0].value)) {code = "invalid_data"; ownFlags.push("constant_signal");}
    if (!code && pendingCount !== selected.length) {code = "invalid_data"; ownFlags.push("analytical_buffer_limit");}
    const indices = selected.map((sample) => sample.index);
    const values = selected.map((sample) => sample.value);
    const continuityEvents = related.map((item) => ({
      event_id: `analytical-continuity:${sha256Hex(canonicalJson([context.key, item.key]))}`,
      kind: item.kind, left_sample_ref: item.leftSampleRef, right_sample_ref: item.rightSampleRef,
      left_tick: item.left, right_tick: item.point == null ? item.right : item.observedTick,
      missing_source_samples: item.missingSourceSamples, rule_ref: context.continuity_policy_ref,
      evidence: {flag: item.flag, raw_preserved: true, associated_window_start_tick: start}
    }));
    const window = {
      contract_version: ANALYTICAL_CONTRACT_VERSION,
      window_id: `window:${stable([context.key, start, end, temporalRef])}`,
      execution_id: executionId, source_ref: context.identity.source_id,
      identity: clone(context.identity), signal_epoch_id: context.signal_epoch_id,
      channel_ref: context.channel.channel_id, channel: clone(context.channel),
      clock_id: context.timebase.clock_id, timebase: clone(context.timebase),
      start_tick: start, end_tick: end, decision_time: complete ? end : null,
      window_policy_ref: context.windowPolicy.ref, window_policy: clone(context.windowPolicy),
      temporal_policy_ref: temporalRef,
      first_sample_ref: sampleRef(selected[0]), last_sample_ref: sampleRef(selected.at(-1)),
      raw_sample_count: pendingCount, prepared_sample_count: code ? null : values.length,
      raw_support_refs: selected.map(sampleRef), context_support_refs: [],
      preparation_ref: null, representation_ref: null,
      technical_quality: {policy_ref: ANALYTICAL_QUALITY_POLICY_REF, status: code ? "fail" : "pass",
        event_refs: continuityEvents.map((item) => item.event_id), flags: [...new Set(ownFlags)]},
      availability: code ? "not_ready" : "ready", reason_code: code,
      X: code ? null : [...values],
      samples: {values, source_indices: indices.every((index) => index == null) ? null : indices,
        time_ticks: selected.map((sample) => sample.tick)},
      continuity_events: continuityEvents, provenance: clone(context.provenance), raw_ref: context.raw_ref,
      annotations: clone(annotations ?? null), expected: null
    };
    // Only finishInto can attest a genuine reader EOF. The nominal ten-second
    // support stays unchanged; this incomplete tail must never enter a model.
    if (sourceEnd && !complete && code) window.source_end = sourceEnd;
    // Explicit optional input to the NEW own-model preparation only. Historical
    // #141 X/context_support_refs and policy remain context-free. Retained from
    // original ingestion, never from completed inference or the future successor.
    if (!context.reference) window.own_preparation_context = {
      profile: "own_nafib_observed_context/1.0.0",
      antecedent: precedingWindowSample ? {
        value: precedingWindowSample.value, tick: precedingWindowSample.tick,
        index: precedingWindowSample.index, sample_ref: sampleRef(precedingWindowSample),
        source_ref: context.identity.source_id, signal_epoch_id: context.signal_epoch_id,
        clock_id: context.timebase.clock_id, channel_ref: context.channel.channel_id
      } : null
    };
    output.push(window); emitted += 1;
    lastWindow = {window_id: window.window_id, start_tick: start, end_tick: end,
      availability: window.availability, reason_code: window.reason_code};
    if (typeof onWindow === "function") onWindow(window);
    const nextStart = start + context.windowPolicy.stride_ticks;
    precedingWindowSample = selected.filter(sample => sample.tick < nextStart).at(-1) ?? precedingWindowSample;
    pending = pending.filter((sample) => sample.tick >= nextStart);
    pendingCount = pending.length;
    issues = issues.filter((item) => (item.point != null ? item.point >= nextStart : item.right > nextStart));
    nextEnd += context.windowPolicy.stride_ticks;
    setState(code ?? "warming_up", ownFlags);
  }
  function advance(until, output, annotations) {
    if (!context || !anchored || blocked || reconstruction !== "from_origin") return;
    // Each emitted window consumes at least its preceding temporal extent; no retained history queue.
    while (until >= nextEnd) {
      if (output.length >= MAX_WINDOWS_PER_DELIVERY) {blocked = true; setState("invalid_data", ["analytical_window_delivery_limit"]); return;}
      emitWindow(true, output, annotations);
    }
    frontier = Math.max(frontier, until);
  }
  function ingest(delivery, {executionId: expectedExecution, annotations = null} = {}) {
    const windows = [];
    if (disposed) return {windows, state: {...summary(), reason_code: "reset", flags: ["disposed"]}};
    if (expectedExecution != null && expectedExecution !== executionId) return {windows, state: {...summary(), reason_code: "reset", flags: ["stale_execution"]}};
    const signal = delivery?.signal;
    const incoming = contextFrom(signal, temporalRef);
    const incomingScope = sourceEpochScope(signal);
    if (incoming.error) {
      if (context && incomingScope !== null && incomingScope !== sourceEpochScope(context)) {
        beginExecution({reason: "source_changed", reconstruction: "from_origin"});
      }
      rejectedContext = true; rejectedScope = incomingScope;
      blocked = true; setState(incoming.error, [incoming.flag]); return {windows, state: notify()};
    }
    if (rejectedContext) {
      if (rejectedScope !== null && incomingScope !== null && incomingScope !== rejectedScope) {
        beginExecution({reason: "source_changed", reconstruction: "from_origin"});
      } else return {windows, state: notify()};
    }
    if (context && incoming.key !== context.key) {
      beginExecution({reason: "source_changed", reconstruction: "from_origin"});
    }
    if (!context) {
      context = incoming; context.windowPolicy = materializeWindowPolicy(context, purpose, temporalRef);
      nextEnd = context.windowPolicy.first_decision_tick;
      awaitingPolicyStart = nextEnd - context.duration > incoming.timebase.grid_origin_tick;
      frontier = incoming.timebase.grid_origin_tick;
      setState("warming_up");
    }
    if (ended) {setState("invalid_data", ["data_after_end_of_source"]); blocked = true; return {windows, state: notify()};}
    if (blocked) return {windows, state: notify()};
    const arrays = signal.samples;
    if (!arrays || !Array.isArray(arrays.values) || !Array.isArray(arrays.time_ticks)
      || arrays.values.length !== arrays.time_ticks.length || !(arrays.source_indices === null || Array.isArray(arrays.source_indices))
      || (arrays.source_indices !== null && arrays.source_indices.length !== arrays.values.length)) {
      blocked = true; setState("invalid_data", ["inconsistent_sample_arrays"]); return {windows, state: notify()};
    }
    const producerEvents = signal.continuity?.events;
    if (!Array.isArray(producerEvents) || producerEvents.length > MAX_RETAINED_EVENTS || !["continuous", "discontinuous", "unknown"].includes(signal.continuity?.status)) {
      blocked = true; setState("invalid_data", ["unverified_continuity"]); return {windows, state: notify()};
    }
    for (const event of producerEvents) {
      if (!event || typeof event !== "object") {blocked = true; setState("invalid_data", ["invalid_continuity_event"]); continue;}
      if (event.kind === "epoch_boundary") {
        if (total > 0 || event.right_tick !== context.timebase.grid_origin_tick) {blocked = true; setState("invalid_data", ["undeclared_epoch_boundary"]);}
        continue;
      }
      if (event.kind === "index_gap" || event.kind === "time_gap") {
        if (finite(event.left_tick) && finite(event.right_tick) && event.right_tick > event.left_tick) issue(event.kind, {left: event.left_tick, right: event.right_tick, leftSampleRef: event.left_sample_ref ?? null, rightSampleRef: event.right_sample_ref ?? null, missingSourceSamples: event.missing_source_samples ?? null});
        else {blocked = true; setState("invalid_data", ["unlocated_continuity_event"]);}
      } else if (finite(event.right_tick) || finite(event.left_tick)) {
        issue(event.kind, {point: finite(event.right_tick) ? event.right_tick : event.left_tick, left: finite(event.left_tick) ? event.left_tick : null, observedTick: finite(event.right_tick) ? event.right_tick : null, leftSampleRef: event.left_sample_ref ?? null, rightSampleRef: event.right_sample_ref ?? null});
      } else {blocked = true; setState("invalid_data", ["unlocated_continuity_event"]);}
    }
    if (signal.continuity.status === "discontinuous" && producerEvents.length === 0) {blocked = true; setState("invalid_data", ["unlocated_discontinuity"]);}
    if (blocked) return {windows, state: notify()};
    for (let i = 0; i < arrays.values.length; i += 1) {
      const sample = {value: finite(arrays.values[i]) ? arrays.values[i] : null, tick: arrays.time_ticks[i], index: arrays.source_indices?.[i] ?? null, ordinal};
      ordinal += 1; total += 1;
      if (!integer(sample.tick) || (sample.index != null && (!integer(sample.index) || sample.index < 0))) {
        blocked = true; issue("invalid_timestamp", {point: startTick(), flag: "invalid_timestamp_or_index", observedTick: finite(sample.tick) ? sample.tick : null});
        setState("invalid_data", ["invalid_timestamp_or_index"]); continue;
      }
      if (!last) {
        anchored = reconstruction === "from_origin" && sample.tick === context.timebase.grid_origin_tick;
        if (!anchored) {blocked = true; setState("invalid_data", ["reconstruction_not_verified"]); continue;}
      }
      if (last && sample.tick <= last.tick) {
        blocked = true; issue("invalid_timestamp", {point: Math.max(startTick(), sample.tick), flag: sample.tick === last.tick ? "duplicate_timestamp" : "out_of_order_timestamp"});
        setState("invalid_data", [sample.tick === last.tick ? "duplicate_timestamp" : "out_of_order_timestamp"]); continue;
      }
      if (sample.tick < startTick() && !awaitingPolicyStart) {blocked = true; setState("invalid_data", ["late_data_after_finalization"]); continue;}
      if (last) {
        if ((last.index == null) !== (sample.index == null)) issue("invalid_sample", {point: sample.tick, flag: "source_index_presence_changed"});
        if (last.index != null && sample.index != null && sample.index !== last.index + 1) {
          if (sample.index <= last.index) issue("invalid_sample", {point: sample.tick, flag: "duplicate_or_regressed_index"});
          else issue("index_gap", {left: last.tick, right: sample.tick, leftSampleRef: sampleRef(last), rightSampleRef: sampleRef(sample), missingSourceSamples: sample.index - last.index - 1});
        }
        const expectedPeriod = context.timebase.uniform_period_ticks;
        if (expectedPeriod != null && sample.tick !== last.tick + expectedPeriod) issue("time_gap", {left: last.tick, right: sample.tick, leftSampleRef: sampleRef(last), rightSampleRef: sampleRef(sample)});
        if (expectedPeriod == null && sample.tick - last.tick > 15) issue("time_gap", {left: last.tick, right: sample.tick, leftSampleRef: sampleRef(last), rightSampleRef: sampleRef(sample)});
      }
      if (context.reference && sample.index !== sample.tick) issue("invalid_sample", {point: sample.tick, flag: "reference_index_tick_mismatch"});
      if (!finite(sample.value)) issue("invalid_sample", {point: sample.tick});
      // A policy selected while idle keeps the original origin. Wait for the
      // next aligned complete support; never repair earlier missing samples.
      if (awaitingPolicyStart && sample.tick < startTick()) {
        precedingWindowSample = sample; last = sample; continue;
      }
      awaitingPolicyStart = false;
      // The successor establishes the boundary, but its VALUE is excluded from the previous support.
      advance(sample.tick, windows, annotations);
      if (blocked) continue;
      pendingCount += 1;
      if (pending.length < maxSamples) pending.push(sample);
      else {evicted += 1; issue("invalid_sample", {point: sample.tick, flag: "analytical_buffer_limit"});}
      last = sample;
    }
    const reader = delivery.reader_state;
    if (reader && Object.hasOwn(reader, "data_complete_until_tick")) {
      const claimed = reader.data_complete_until_tick;
      const maximum = last ? last.tick + (context.timebase.uniform_period_ticks ?? 0) : context.timebase.grid_origin_tick;
      if (!finite(claimed) || claimed < frontier || claimed > maximum) {
        blocked = true; setState("invalid_data", [...flags, "unverified_or_regressed_data_frontier"]);
      } else {
        // A prefix frontier proves delivery, not continuity at its right edge.
        // Wait for a successor (whose value is outside X), or explicit EOF,
        // before finalizing an edge that a later open gap can still intersect.
        advance(Math.min(claimed, last?.tick ?? context.timebase.grid_origin_tick), windows, annotations);
        frontier = Math.max(frontier, claimed);
      }
    }
    if (reader?.end_of_source === true) finishInto(reader, windows, annotations);
    return {windows, state: notify()};
  }
  function finishInto(reader, windows, annotations) {
    if (ended) return;
    if (!context) {
      ended = true;
      if (!blocked) setState("insufficient_data", ["end_of_source"]);
      return;
    }
    const claimed = reader?.data_complete_until_tick;
    if (claimed != null) {
      const maximum = last ? last.tick + (context.timebase.uniform_period_ticks ?? 0) : context.timebase.grid_origin_tick;
      if (!finite(claimed) || claimed < frontier || claimed > maximum) {blocked = true; setState("invalid_data", [...flags, "unverified_or_regressed_data_frontier"]);}
      else advance(claimed, windows, annotations);
    } else advance(frontier, windows, annotations);
    if (pendingCount > 0) emitWindow(false, windows, annotations, !blocked && last ? {
      kind: "incomplete_eof/1.0.0", data_complete_until_tick: frontier, last_sample_tick: last.tick
    } : null);
    ended = true;
    if (!blocked) setState("insufficient_data", ["end_of_source"]);
  }
  function finish(readerState = {}, {executionId: expectedExecution} = {}) {
    const windows = [];
    if (disposed || (expectedExecution != null && expectedExecution !== executionId)) return {windows, state: {...summary(), reason_code: "reset", flags: [disposed ? "disposed" : "stale_execution"]}};
    finishInto(readerState, windows, null); return {windows, state: notify()};
  }
  function dispose() {
    clear(); disposed = true; execution += 1; executionId = `analytical-execution-${execution}`;
    setState("reset", ["disposed"]); notify();
  }
  function setTemporalPolicy(ref) {
    if (!temporalPolicy(ref)) throw new TypeError("Unsupported temporal policy");
    if (ref === temporalRef) return false;
    temporalRef = ref;
    if (context && !ended && !blocked) {
      context.duration = temporalPolicy(ref).context_seconds * context.timebase.ticks_per_second;
      context.windowPolicy = materializeWindowPolicy(context, purpose, temporalRef);
      const origin = context.timebase.grid_origin_tick;
      const first = eligibleTemporalWindows({ start_tick: last?.tick ?? origin, end_tick: last?.tick ?? origin,
        ticks_per_second: context.timebase.ticks_per_second, grid_origin_tick: origin,
        temporal_policy_ref: ref }).first_start_tick;
      precedingWindowSample = pending.filter(sample => sample.tick < first).at(-1) ?? precedingWindowSample;
      pending = pending.filter(sample => sample.tick >= first); pendingCount = pending.length;
      issues = issues.filter(item => item.point != null ? item.point >= first : item.right > first);
      nextEnd = first + context.duration; awaitingPolicyStart = true;
      execution += 1; executionId = `analytical-execution-${execution}`;
      emitted = 0; lastWindow = null; setState("warming_up");
    }
    notify(); return true;
  }
  return {beginExecution, reset: beginExecution, ingest, setTemporalPolicy,
    ingestFragment: (signal, readerState = {}, options = {}) => ingest({signal, reader_state: readerState}, options),
    finish, getState: summary, getSnapshot: summary, dispose};
}
