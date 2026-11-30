import { createEcgIngestion } from "./ecgIngestion.js";
import { buildMonitorStats, INITIAL_MONITOR_STATS, MAX_BUFFER_SIZE } from "./ecgStream.js";
import { canonicalJson } from "./analyticalIdentity.js";

export const REFERENCE_REPLAY_LIMIT = 36000; // bounded transport, at most 100 s at 360 Hz
const clamp = (value, low, high) => Math.max(low, Math.min(high, value));

/** Replay authentic #125 deliveries, not CSV reinterpretation or another reader.
 * Only delivery grouping changes; original values, ticks, IDs and annotations
 * are retained. The analytical consumer always runs before the visual branch. */
export function createReferenceReplay({ bufferRef = { current: [] }, onWindow, onReset = () => {}, visualCapacity = MAX_BUFFER_SIZE,
  now = () => Date.now() } = {}) {
  let payload = null, fragments = [], offsets = [], total = 0, count = 0, time = 0, dropped = 0, duration = 0, visibleEnd = null, visibleCount = 0;
  let authorizationExpired = false;
  const ingestion = createEcgIngestion({ bufferRef, sourceType: "annotated_reference", visualCapacity,
    onWindow: (window) => onWindow?.({ ...window, annotations: payload?.annotations ?? window.annotations }) });
  function state() {
    return { observation: ingestion.observation.getState(), analyticalState: ingestion.getState(), sampleCount: bufferRef.current.length,
      lastSample: bufferRef.current.at(-1) ?? null,
      monitorStats: total ? { ...buildMonitorStats(bufferRef.current, visibleCount, dropped), mode: "replay" } : { ...INITIAL_MONITOR_STATS, mode: "replay" },
      loadedCount: total, playedCount: visibleCount, durationMs: duration, currentTimeMs: time, example: payload,
      visibleScope: payload?.visible_scope ?? null, auxiliaryScope: payload?.auxiliary_scope ?? null,
      fragmentLimited: Boolean(payload?.visible_scope && fragments.at(-1)?.reader_state.end_of_source !== true), authorizationExpired };
  }
  function reset(reason = "reset") {
    onReset(reason);
    ingestion.beginExecution({ reason: reason === "source_changed" ? reason : "reset", reconstruction: "from_origin" });
    bufferRef.current = []; count = 0; visibleCount = 0; dropped = 0; time = 0;
  }
  function load(next) {
    if (next?.kind !== "reference" || !Array.isArray(next.fragments) || !next.fragments.length) throw new TypeError("Referencia sin fragmentos contractuales.");
    if (next.manifest?.artificial === false && (typeof next.manifest.expires_at !== "string" ||
        !Number.isFinite(Date.parse(next.manifest.expires_at)) || Date.parse(next.manifest.expires_at) <= now())) {
      throw new TypeError("Permiso de lectura ausente o caducado. Se necesita una nueva autorización del responsable.");
    }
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
      const reader = delivery.reader_state;
      if (!reader || typeof reader.end_of_source !== "boolean" || !Number.isSafeInteger(reader.data_complete_until_tick) ||
          reader.data_complete_until_tick < (samples.time_ticks[0] ?? 0) || reader.data_complete_until_tick > previousTick + 1) {
        throw new TypeError("Frontera del lector de referencia inválida.");
      }
    }
    if (!sum) throw new TypeError("Referencia vacía.");
    const scope = next.visible_scope, auxiliary = next.auxiliary_scope;
    if (next.manifest?.artificial === false && !scope) throw new TypeError("Referencia real sin soporte visible autorizado.");
    if (scope && (scope.start_tick !== 0 || !Number.isSafeInteger(scope.end_tick) || scope.end_tick <= 0 ||
        scope.ticks_per_second !== 360 || scope.end_tick > REFERENCE_REPLAY_LIMIT)) {
      throw new TypeError("Soporte visible de referencia inválido.");
    }
    if (auxiliary && (!scope || auxiliary.start_tick !== scope.end_tick || auxiliary.end_tick !== scope.end_tick + 1 ||
        auxiliary.purpose !== "causal_boundary")) throw new TypeError("Contexto causal no delimitado.");
    if (scope && previousTick >= (auxiliary?.end_tick ?? scope.end_tick)) throw new TypeError("Transporte fuera del soporte autorizado.");
    if (scope && auxiliary && previousTick !== scope.end_tick) throw new TypeError("Sucesor causal ausente.");
    if (scope && next.fragments.at(-1).reader_state.end_of_source === true && previousTick >= scope.end_tick) {
      throw new TypeError("El contexto causal no puede utilizarse como EOF del fragmento visible.");
    }
    reset("source_changed");
    authorizationExpired = false;
    payload = next; fragments = next.fragments; offsets = nextOffsets;
    visibleEnd = scope?.end_tick ?? previousTick + 1;
    total = next.fragments.reduce((n, fragment) => n + fragment.signal.samples.time_ticks.filter(tick => tick < visibleEnd).length, 0);
    duration = visibleEnd * 1000 / 360;
    return state();
  }
  function advanceTo(requestedMs) {
    if (payload?.manifest?.artificial === false && Date.parse(payload.manifest.expires_at) <= now()) return expire();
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
      ingestion.ingestMessage(delivery, { annotations: payload.annotations, visibleEndTick: visibleEnd });
      const visual = delivery.signal.samples.values.map((value, i) => ({
        type: "ecg_sample", mode: "replay", value,
        time_ms: delivery.signal.samples.time_ticks[i] * 1000 / 360,
        source_time_ms: delivery.signal.samples.time_ticks[i] * 1000 / 360,
        time_ticks: delivery.signal.samples.time_ticks[i], sample_index: delivery.signal.samples.source_indices[i],
        acquisition_sampling_rate_hz: 360, source: "MLII", channel_name: "MLII", unit: "mV", lead: "MLII",
        device_id: source.identity.source_id, session_id: source.signal_epoch_id,
        replay_position: offsets[f] + start + i + 1, replay_total: total
      })).filter(sample => sample.time_ticks < visibleEnd);
      visibleCount += visual.length;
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
  function unload() {
    reset("source_changed"); payload = null; fragments = []; offsets = []; total = 0; duration = 0;
    visibleEnd = null; authorizationExpired = false; return state();
  }
  function expire() { unload(); authorizationExpired = true; return state(); }
  return { load, advanceTo, seek, reset, getState: state, getConsumer: ingestion.getConsumer,
    unload, expire,
    clearVisual() { ingestion.observation.clearVisual(); bufferRef.current = []; return state(); },
    suspend() { onReset("reset"); ingestion.beginExecution({ reason: "source_changed", reconstruction: "unverified" }); return state(); },
    resume() { return payload ? seek(time) : state(); } };
}
