import { createSignalObservation } from "./signalObservation.js";
import { createAnalyticalConsumer } from "./analyticalConsumer.js";
import { createExpertDeviceProducer } from "./expertDeviceProducer.js";
import { MAX_BUFFER_SIZE, samplesFromMessage } from "./ecgStream.js";

const ADAPTER_REF = "issue141_original_ingestion/1.0.0";
const MAX_ORIGINAL_EPOCH_ANCHORS = 32;
let nextLocalIngressId = 0;
const numeric = (value) => {
  if (value === null || value === undefined || (typeof value === "string" && value.trim() === "") ||
      (typeof value !== "number" && typeof value !== "string")) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
};
const text = (value) => typeof value === "string" && value.length > 0 ? value : null;

/** Content identity of the input CSV text, not an assertion about a physical
 * device or a previously persisted file. No source data is sent over network. */
export async function csvTextSha256(csvText) {
  if (!globalThis.crypto?.subtle) return null;
  const hash = await globalThis.crypto.subtle.digest("SHA-256", new TextEncoder().encode(csvText));
  return Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

/** Production fork: original ingestion -> analysis first -> bounded visual
 * retention. The consumer never reads bufferRef, canvas or presentation time. */
export function createEcgIngestion({
  bufferRef = { current: [] }, visualCapacity = MAX_BUFFER_SIZE,
  sourceType = "live", sourceId = null, onWindow, onExpertWindow, consumerOptions = {}
} = {}) {
  if (!Number.isSafeInteger(visualCapacity) || visualCapacity < 1) throw new TypeError("Invalid visual capacity");
  const observation = createSignalObservation();
  const ingressId = `local-ingestion-${++nextLocalIngressId}`;
  const consumer = createAnalyticalConsumer({ ...consumerOptions, onWindow });
  const expert = onExpertWindow ? createExpertDeviceProducer({ onWindow: onExpertWindow }) : null;
  let context = { sourceType, sourceId: sourceId || ingressId };
  let segment = null;
  let segmentOrdinal = 0;
  const originalEpochAnchors = new Map();
  let originalAnchorHistoryTruncated = false;
  let parsed = null;
  let replayIndex = 0;
  let rawReplayIndex = 0;
  let replayFinished = false;
  let loadOrdinal = 0;

  function beginExecution(options = {}) {
    observation.reset();
    segment = null;
    // A transport reset is not evidence of a new original epoch or origin.
    // Local observed segment names remain unique over reconnects; explicit
    // original epochs retain their previously observed/declared anchor.
    expert?.beginExecution(options);
    return consumer.beginExecution(options);
  }

  function resetFromOriginalReplayPrefix() {
    // Unlike a reconnect, Replay can reconstruct the retained original source
    // from its beginning. Reusing its deterministic segment names is valid.
    segmentOrdinal = 0;
    originalEpochAnchors.clear();
    originalAnchorHistoryTruncated = false;
  }

  function appendVisual(samples) {
    // This is intentionally downstream of every analytical call below.
    const dropped = Math.max(0, bufferRef.current.length + samples.length - visualCapacity);
    if (samples.length >= visualCapacity) bufferRef.current = samples.slice(-visualCapacity);
    else {
      bufferRef.current.push(...samples);
      if (dropped) bufferRef.current.splice(0, dropped);
    }
    return dropped;
  }

  function adaptOriginalRow(row) {
    const providedTimebase = row.timebase && typeof row.timebase === "object" ? row.timebase : null;
    const originalTime = text(row.time_source) && row.time_source !== "recorded"
      ? numeric(row.source_time_ms) : numeric(row.source_time_ms) ?? numeric(row.time_ms);
    const tick = numeric(row.time_ticks) ?? originalTime;
    const deviceId = text(row.device_id);
    const deviceSession = text(row.device_session_id) || (context.sourceType === "live" ? text(row.session_id) : null);
    const sourceKey = context.sourceType === "live"
      ? `${context.sourceId}:device:${encodeURIComponent(deviceId || "unidentified")}:session:${encodeURIComponent(deviceSession || "unidentified")}`
      : context.sourceId;
    const captureId = text(context.captureId) || text(row.capture_id) ||
      (context.sourceType === "capture_replay" ? context.sourceId : null);
    const channelName = text(row.channel_name) || text(row.source);
    const unit = text(row.unit) || text(row.units) || (channelName === "A0" ? "ADC_count" : null);
    const originalEpoch = text(row.signal_epoch_id);
    const originalClock = text(row.clock_id) || text(providedTimebase?.clock_id);
    const key = JSON.stringify([sourceKey, deviceId, deviceSession, captureId,
      channelName, unit, text(row.lead) || "unknown", originalClock, originalEpoch]);
    // The epoch clock has one origin across channels/lead metadata. Those
    // fields still separate segment/window contexts, but cannot create a new
    // origin for the same source, clock and original epoch.
    const anchorKey = JSON.stringify([sourceKey, originalClock || `${sourceKey}:source-millis`, originalEpoch]);
    const declaredOrigin = numeric(providedTimebase?.grid_origin_tick) ?? numeric(row.grid_origin_tick);
    const remembered = originalEpoch ? originalEpochAnchors.get(anchorKey) : null;
    const regressed = !originalEpoch && segment?.key === key && tick !== null &&
      segment.lastTick !== null && tick < segment.lastTick;
    if (!segment || segment.key !== key || regressed) {
      segmentOrdinal += 1;
      const origin = remembered?.origin ?? declaredOrigin ??
        (originalEpoch ? null : tick);
      const originMapping = remembered?.originMapping ?? (declaredOrigin !== null
        ? "original explicit anchor" : originalEpoch && originalAnchorHistoryTruncated
          ? "original epoch anchor unavailable after bounded history eviction; reconstruction required"
          : originalEpoch ? "original epoch anchor not supplied or recovered; reconstruction_not_verified"
            : "first original tick of recoverable observed prefix; retained across batches and replay seek");
      segment = {
        key, lastTick: null,
        // Local observed segment is not a certified physical reboot identity.
        epoch: originalEpoch || `${sourceKey}:observed-segment:${segmentOrdinal}`,
        origin,
        clock: originalClock || `${sourceKey}:source-millis`,
        originMapping
      };
      if (originalEpoch && origin !== null && !remembered) {
        if (originalEpochAnchors.size >= MAX_ORIGINAL_EPOCH_ANCHORS) {
          originalEpochAnchors.delete(originalEpochAnchors.keys().next().value);
          originalAnchorHistoryTruncated = true;
        }
        originalEpochAnchors.set(anchorKey, { origin, originMapping });
      }
    }
    const epoch = segment.epoch;
    const timebase = providedTimebase || {
      clock_id: segment.clock,
      ticks_per_second: numeric(row.ticks_per_second) ?? 1000,
      timestamp_origin: "source_observed",
      resolution_ticks: 1,
      grid_origin_tick: numeric(row.grid_origin_tick) ?? segment.origin,
      uniform_period_ticks: null
    };
    const nominal = numeric(row.acquisition_sampling_rate_hz);
    const policy = text(row.continuity_policy_ref) ||
      (channelName === "A0" && nominal === 200 ? "device_observed_200_v1" : "unidentified_source_policy");
    const sourceIndex = numeric(row.sample_index);
    const value = row.original_column_count_valid === false ? null : numeric(row.value);
    const signal = {
      contract_version: "ecg_signal_inference/1.0.0",
      fragment_id: `${sourceKey}:original-row:${row.original_row_1based ?? sourceIndex ?? tick ?? "unknown"}`,
      identity: {
        source_type: context.sourceType, source_id: sourceKey,
        capture_id: captureId, device_session_id: deviceSession, record_id: null,
        subject_id: text(row.subject_id), group_id: null, device_id: deviceId,
        firmware_build_id: text(row.firmware_build_id)
      },
      signal_epoch_id: epoch,
      channel: { channel_id: `${sourceKey}:${channelName}`, name: channelName,
        lead: text(row.lead) || "unknown", unit, calibration_ref: text(row.calibration_ref) },
      nominal_sampling_rate_hz: nominal, timebase,
      samples: { values: [value], time_ticks: [tick], source_indices: sourceIndex === null ? null : [sourceIndex] },
      representation: "raw", processing_ref: null,
      raw_ref: `${sourceKey}:original-input`,
      continuity: { policy_ref: policy, status: "continuous", events: [] },
      provenance: {
        adapter_ref: ADAPTER_REF, origin_ref: `${sourceKey}:original-input`,
        dataset_id: null, dataset_version: null,
        artifact_hashes: context.artifactHash ? { csv_text_utf8: context.artifactHash } : {},
        identity_mapping: {
          source_id: "identified input stream or CSV text content identity",
          capture_id: context.sourceType === "live" ? "not applicable" :
            (context.captureId ? "capture API identity" : "local uploaded CSV content identity"),
          device_session_id: context.sourceType === "live" ? "original device_session_id/session_id" :
            "original device_session_id only; CSV session_id is not assumed a device session",
          signal_epoch_id: originalEpoch ? "original signal_epoch_id" : "adapter-observed segment, not a physical boot claim",
          clock_id: originalClock ? "original clock_id" : "source time_ms clock, qualified by original input context",
          grid_origin_tick: segment.originMapping
        }
      }
    };
    segment.lastTick = tick;
    return { signal, reader_state: { data_complete_until_tick: tick, end_of_source: false },
      anchorConflict: remembered != null && declaredOrigin !== null && declaredOrigin !== remembered.origin };
  }

  function ingestRows(rows, options = {}) {
    if (options.executionId != null && options.executionId !== consumer.getState().execution_id) {
      const stale = consumer.ingest(null, options);
      return { windows: [], analysis: stale.state };
    }
    const windows = [];
    for (const row of rows) {
      // Source/epoch changes can legitimately advance the consumer's execution
      // within this synchronous delivery. Validate the caller token once before
      // adapting any row, rather than rejecting the rest of that same delivery.
      const delivery = adaptOriginalRow(row);
      if (delivery.anchorConflict && consumer.getState().window_policy?.grid_origin_tick !== delivery.signal.timebase.grid_origin_tick) {
        // Keep the contradictory original metadata visible; an execution
        // transition marks its reconstruction unverified instead of repairing
        // the clock or accepting a replacement anchor for the same epoch.
        consumer.beginExecution({ reason: "reset", reconstruction: "unverified" });
        expert?.beginExecution({ reason: "reset", reconstruction: "unverified" });
      }
      const result = consumer.ingest(delivery, { annotations: options.annotations });
      if (row.retained !== true) expert?.ingest(delivery);
      windows.push(...result.windows);
      observation.ingest(delivery.signal, { originalRow: row });
    }
    return { windows, analysis: consumer.getState() };
  }

  function ingestMessage(message, options = {}) {
    if (options.executionId != null && options.executionId !== consumer.getState().execution_id) {
      const stale = consumer.ingest(null, options);
      return { windows: [], analysis: stale.state, incomingSamples: [], droppedCount: 0 };
    }
    let analytical;
    if (message?.signal) {
      // Contractual adapter deliveries (#125), not a reinterpretation of CSV.
      analytical = consumer.ingest(message, options);
      if (message.retained !== true) expert?.ingest(message);
      observation.ingest(message.signal, { visibleEndTick: options.visibleEndTick });
      analytical = { windows: analytical.windows, analysis: analytical.state };
    } else {
      const rows = message?.type === "ecg_batch" && Array.isArray(message.samples)
        ? message.samples.map((sample) => ({ ...message, samples: undefined, ...(sample || {}),
          value: sample?.value ?? null }))
        : message?.type === "ecg_sample" ? [message] : [];
      analytical = ingestRows(rows, options);
    }
    const incomingSamples = samplesFromMessage(message);
    const droppedCount = appendVisual(incomingSamples);
    return { ...analytical, incomingSamples, droppedCount };
  }

  function loadReplay(nextParsed, descriptor = {}) {
    if (!Array.isArray(nextParsed?.analyticalRows) || !Array.isArray(nextParsed?.analyticalEndOffsets)) {
      throw new TypeError("Replay requires original parser rows and their visual offsets");
    }
    parsed = nextParsed;
    loadOrdinal += 1;
    context = { sourceType: "capture_replay", sourceId: descriptor.sourceId || `${ingressId}:csv-load:${loadOrdinal}`,
      ...descriptor };
    replayIndex = 0; rawReplayIndex = 0; replayFinished = false;
    bufferRef.current = [];
    resetFromOriginalReplayPrefix();
    return beginExecution({ reason: "source_changed", reconstruction: "from_origin" });
  }

  function deliverReplayThrough(endIndex, { visual = true, visualTransform } = {}) {
    if (!parsed) return { windows: [], analysis: consumer.getState(), incomingSamples: [], droppedCount: 0 };
    if (!Number.isSafeInteger(endIndex) || endIndex < replayIndex || endIndex > parsed.samples.length) {
      throw new RangeError("Replay must advance in original order; use rebuildReplay for seek");
    }
    const endRow = endIndex >= parsed.samples.length ? parsed.analyticalRows.length :
      endIndex > 0 ? parsed.analyticalEndOffsets[endIndex - 1] : 0;
    const analytical = ingestRows(parsed.analyticalRows.slice(rawReplayIndex, endRow));
    const retainedStart = Math.max(replayIndex, endIndex - visualCapacity);
    const visualInput = parsed.samples.slice(retainedStart, endIndex).map((sample) => ({ ...sample }));
    const incomingSamples = typeof visualTransform === "function"
      ? visualTransform(visualInput, { startIndex: retainedStart, total: parsed.samples.length }) : visualInput;
    // The application may compact the visual side; every original row already
    // traversed the consumer, including rows invalid for display.
    const droppedCount = visual ? retainedStart - replayIndex + appendVisual(incomingSamples) : 0;
    replayIndex = endIndex; rawReplayIndex = endRow;
    return { ...analytical, incomingSamples, droppedCount };
  }

  function rebuildReplay(endIndex, options) {
    if (!parsed) return { windows: [], analysis: consumer.getState(), incomingSamples: [], droppedCount: 0 };
    resetFromOriginalReplayPrefix();
    beginExecution({ reason: "reset", reconstruction: "from_origin" });
    replayIndex = 0; rawReplayIndex = 0; replayFinished = false;
    bufferRef.current = [];
    return deliverReplayThrough(endIndex, options);
  }

  function finishReplay() {
    if (!parsed || replayFinished) return { windows: [], state: consumer.getState() };
    replayFinished = true;
    expert?.finish({ data_complete_until_tick: segment?.lastTick ?? null, end_of_source: true });
    return consumer.finish({ data_complete_until_tick: segment?.lastTick ?? null, end_of_source: true });
  }

  return { ingestMessage, ingestRows, loadReplay, deliverReplayThrough, rebuildReplay,
    finishReplay, beginExecution, observation, getState: () => consumer.getState(),
    getExpertSource: () => expert?.getSource() ?? null, getExpertState: () => expert?.getState() ?? null,
    getConsumer: () => consumer, dispose: () => { consumer.dispose(); expert?.dispose(); }, bufferRef };
}
