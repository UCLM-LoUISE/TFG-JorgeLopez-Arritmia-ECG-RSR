import { createEcgIngestion } from "./ecgIngestion.js";
import { buildMonitorStats, INITIAL_MONITOR_STATS, MAX_BUFFER_SIZE } from "./ecgStream.js";
import { canonicalJson } from "./analyticalIdentity.js";

export const REFERENCE_REPLAY_LIMIT = 36000; // bounded transport, at most 100 s at 360 Hz
const clamp = (value, low, high) => Math.max(low, Math.min(high, value));

/** Replay authentic #125 deliveries, not CSV reinterpretation or another reader.
 * Only delivery grouping changes; original values, ticks, IDs and annotations
 * are retained. The analytical consumer always runs before the visual branch. */
export function createReferenceReplay({ bufferRef = { current: [] }, onWindow, onReset = () => {}, visualCapacity = MAX_BUFFER_SIZE } = {}) {
  let payload = null, fragments = [], offsets = [], total = 0, count = 0, time = 0, dropped = 0, duration = 0;
  const ingestion = createEcgIngestion({ bufferRef, sourceType: "annotated_reference", visualCapacity,
    onWindow: (window) => onWindow?.({ ...window, annotations: payload?.annotations ?? window.annotations }) });
  function state() {
    return { analyticalState: ingestion.getState(), sampleCount: bufferRef.current.length,
      lastSample: bufferRef.current.at(-1) ?? null,
      monitorStats: total ? { ...buildMonitorStats(bufferRef.current, count, dropped), mode: "replay" } : { ...INITIAL_MONITOR_STATS, mode: "replay" },
      loadedCount: total, playedCount: count, durationMs: duration, currentTimeMs: time, example: payload };
  }
  function reset(reason = "reset") {
    onReset(reason);
    ingestion.beginExecution({ reason: reason === "source_changed" ? reason : "reset", reconstruction: "from_origin" });
    bufferRef.current = []; count = 0; dropped = 0; time = 0;
  }
  function load(next) {
    if (next?.kind !== "reference" || !Array.isArray(next.fragments) || !next.fragments.length) throw new TypeError("Referencia sin fragmentos contractuales.");
    let sum = 0, previousTick = -1;
    const identity = next.fragments[0].signal;
    const originKey = (signal) => canonicalJson([signal?.identity, signal?.signal_epoch_id, signal?.channel, signal?.timebase, signal?.provenance]);
    const key = originKey(identity), nextOffsets = [];
    for (const delivery of next.fragments) {
      const signal = delivery?.signal, samples = signal?.samples;
      if (!samples || !Array.isArray(samples.values) || !Array.isArray(samples.time_ticks) ||
          !Array.isArray(samples.source_indices) || samples.values.length !== samples.time_ticks.length ||
          samples.values.length !== samples.source_indices.length || originKey(signal) !== key ||
          signal.identity.source_type !== "annotated_reference" || signal.channel.name !== "MLII" || signal.channel.unit !== "mV" ||
          signal.timebase.ticks_per_second !== 360 || signal.timebase.grid_origin_tick !== 0) throw new TypeError("Perfil o identidad de referencia incoherentes.");
      nextOffsets.push(sum);
      for (let i = 0; i < samples.values.length; i += 1) {
        const tick = samples.time_ticks[i];
        if (!Number.isFinite(samples.values[i]) || !Number.isSafeInteger(tick) || tick <= previousTick ||
            samples.source_indices[i] !== tick) throw new TypeError("Muestras o reloj de referencia inválidos.");
        previousTick = tick;
      }
      sum += samples.values.length;
      if (sum > REFERENCE_REPLAY_LIMIT) throw new TypeError("Referencia supera el límite de transporte local.");
    }
    if (!sum) throw new TypeError("Referencia vacía.");
    reset("source_changed");
    payload = next; fragments = next.fragments; offsets = nextOffsets; total = sum;
    duration = (previousTick + 1) * 1000 / 360;
    return state();
  }
  function advanceTo(requestedMs) {
    if (!payload) return state();
    const target = clamp(Number(requestedMs) || 0, 0, duration);
    if (target < time) return seek(target);
    for (let f = 0; f < fragments.length; f += 1) {
      const original = fragments[f], source = original.signal, samples = source.samples;
      let start = Math.max(0, count - offsets[f]);
      if (start >= samples.values.length) continue;
      let end = start;
      while (end < samples.values.length && samples.time_ticks[end] * 1000 / 360 <= target) end += 1;
      if (end === start) break;
      const eof = original.reader_state.end_of_source === true && target >= duration &&
        f === fragments.length - 1 && end === samples.values.length;
      const complete = Math.min(original.reader_state.data_complete_until_tick, samples.time_ticks[end - 1] + 1);
      // Producer events belong to their original right-hand observation. A
      // source_start from the first #125 chunk must not be replayed each RAF.
      const events = (source.continuity?.events || []).filter((event) => {
        const observed = event.right_tick ?? event.left_tick;
        return observed >= samples.time_ticks[start] && observed < complete;
      });
      const delivery = { signal: { ...source,
        fragment_id: `${source.fragment_id}/delivery/${start}:${end}`,
        samples: { values: samples.values.slice(start, end), time_ticks: samples.time_ticks.slice(start, end), source_indices: samples.source_indices.slice(start, end) },
        continuity: { ...source.continuity, events, status: source.continuity?.status === "unknown" ? "unknown" :
          events.some((event) => event.kind !== "epoch_boundary") ? "discontinuous" : "continuous" }
      }, reader_state: { ...original.reader_state, delivered_end_tick: complete,
        data_complete_until_tick: complete, end_of_source: eof } };
      ingestion.ingestMessage(delivery, { annotations: payload.annotations });
      const visual = delivery.signal.samples.values.map((value, i) => ({
        type: "ecg_sample", mode: "replay", value,
        time_ms: delivery.signal.samples.time_ticks[i] * 1000 / 360,
        source_time_ms: delivery.signal.samples.time_ticks[i] * 1000 / 360,
        time_ticks: delivery.signal.samples.time_ticks[i], sample_index: delivery.signal.samples.source_indices[i],
        acquisition_sampling_rate_hz: 360, source: "MLII", channel_name: "MLII", unit: "mV", lead: "MLII",
        device_id: source.identity.source_id, session_id: source.signal_epoch_id,
        replay_position: offsets[f] + start + i + 1, replay_total: total
      }));
      bufferRef.current.push(...visual);
      const excess = Math.max(0, bufferRef.current.length - visualCapacity);
      if (excess) { bufferRef.current.splice(0, excess); dropped += excess; }
      count = offsets[f] + end;
      if (end < samples.values.length) break;
    }
    // Last sample occurs before EOF. Closing only at actual EOF prevents a
    // partial tail from being mistaken for a complete ten-second window.
    if (target >= duration && fragments.at(-1).reader_state.end_of_source === true) ingestion.getConsumer().finish({ end_of_source: true,
      data_complete_until_tick: fragments.at(-1).reader_state.data_complete_until_tick });
    time = target;
    return state();
  }
  function seek(target) { reset("reset"); return advanceTo(target); }
  return { load, advanceTo, seek, reset, getState: state, getConsumer: ingestion.getConsumer,
    unload() { reset("source_changed"); payload = null; fragments = []; offsets = []; total = 0; duration = 0; return state(); },
    clearVisual() { bufferRef.current = []; return state(); },
    suspend() { onReset("reset"); ingestion.beginExecution({ reason: "source_changed", reconstruction: "unverified" }); return state(); },
    resume() { return payload ? seek(time) : state(); } };
}
