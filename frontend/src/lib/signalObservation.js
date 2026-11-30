/** Independent consumers of original, clocked input. No canvas/ML dependencies.
 * Recipe fixed in docs/architecture/issue_143_filtro_visual_fc_perfiles.md §1. */
import { createPulseEvidenceTracker } from './pulseEvidence.js';
export const VISUAL_RECIPE = Object.freeze({ id: 'visual_observed_exp/1.0.0', tauMs: 5, warmupMs: 25 });
export const OBSERVATION_SCHEMA = 'signal_observation/2.0.0';
export const ADC_CONTINUITY_LIMIT_MS = 15;
const finite = x => typeof x === 'number' && Number.isFinite(x);
const nonempty = x => typeof x === 'string' && x.trim().length > 0;

/** Keep a missing/stale runtime object distinct from absent or rejected input.
 * In particular, never feed [] to a detector to hide an incompatible HMR ref. */
export function resolveObservationPulse(snapshot, { hasRaw = false, estimate } = {}) {
  const unavailable = (integrationStatus, reason) => ({
    nonDiagnostic: true, integrationStatus, pulseBpm: null, latestRrMs: null,
    averageRrMs: null, intervalsUsed: 0, peaks: [], rrIntervals: [],
    quality: { sufficient: false, reason }
  });
  const compatible = snapshot?.schema === OBSERVATION_SCHEMA &&
    Number.isSafeInteger(snapshot.revision) && snapshot.revision >= 0 &&
    Array.isArray(snapshot.pulseBufferRef?.current) && typeof snapshot.tracePulseEstimate === 'function';
  if (!compatible) return hasRaw
    ? unavailable('error', 'Señal recibida; observación de FC no inicializada o incompatible. Recarga la página.')
    : unavailable('waiting', 'Esperando señal original.');
  if (snapshot.inputIssue) {
    const reasons = {
      invalid_clock: 'Tiempo original no verificable; no se puede estimar FC.',
      incompatible_profile: 'FC no disponible: perfil de señal incompatible.',
      invalid_sample: 'Muestra original inválida; no se puede estimar FC.'
    };
    return unavailable('input_unavailable', reasons[snapshot.inputIssue] || 'No se puede estimar FC: estructura de señal original inválida.');
  }
  if (typeof estimate !== 'function') return unavailable('error', 'Detector de FC no disponible. Recarga la página.');
  const result = estimate(snapshot.pulseBufferRef.current);
  return snapshot.tracePulseEstimate(result, snapshot.revision);
}
export function createSignalObservation({ referenceLeads = ['MLII'] } = {}) {
  const pulseBufferRef = { current: [] }, filteredBufferRef = { current: [] };
  const evidence = createPulseEvidenceTracker();
  let sourceIdentity = null, sourceChannel = null;
  const observedRows = new Map();
  let duplicateRows = 0, lastValid = false;
  let lastResetReason = 'initial';
  let key = null, profileKey = null, last = null, start = null, filtered = null, reason = 'Esperando señal', revision = 0, lastReceivedAt = null, inputIssue = null;
  function reset(resetReason = 'explicit_reset') {
    evidence.reset(); sourceIdentity = null; sourceChannel = null;
    observedRows.clear(); duplicateRows = 0; lastValid = false;
    lastResetReason = resetReason;
    key = null; profileKey = null; last = null; start = null; filtered = null; lastReceivedAt = null; inputIssue = null;
    pulseBufferRef.current = []; filteredBufferRef.current = []; reason = 'Esperando señal'; revision++;
  }
  function rejectStructure(issue) {
    reset(issue); inputIssue = issue; reason = 'Filtro no disponible: estructura de señal original inválida';
  }
  function clearVisual() { filteredBufferRef.current = []; }
  function ingest(signal, { originalRow = null, visibleEndTick = Infinity } = {}) {
    if (!signal?.identity || !signal?.samples || !signal?.timebase || !signal?.channel) {
      rejectStructure('invalid_signal'); return;
    }
    const { identity, channel, timebase, samples } = signal;
    if (!Array.isArray(samples.values) || !Array.isArray(samples.time_ticks) ||
        samples.values.length !== samples.time_ticks.length ||
        samples.source_indices !== null && (!Array.isArray(samples.source_indices) || samples.source_indices.length !== samples.values.length)) {
      rejectStructure('invalid_samples'); return;
    }
    // A causal successor outside visible support does not belong to this consumer.
    // It must not reset an existing observation or change its input diagnostic.
    if (!samples.time_ticks.some(tick => !finite(tick) || tick < visibleEndTick)) return;
    const nextProfile = JSON.stringify([identity.source_type, identity.source_id, identity.capture_id,
      identity.device_session_id, identity.subject_id, identity.device_id, identity.record_id, channel.channel_id, channel.name, channel.unit]);
    const nextKey = JSON.stringify([nextProfile, signal.signal_epoch_id, timebase]);
    if (nextKey !== key) { reset('source_or_clock_change'); key = nextKey; profileKey = identity.source_type !== "live" || identity.device_id && identity.device_session_id ? nextProfile : null; }
    sourceIdentity = { ...identity, signal_epoch_id: signal.signal_epoch_id }; sourceChannel = { ...channel };
    const adc = channel.name === 'A0' && channel.unit === 'ADC_count' && signal.nominal_sampling_rate_hz === 200;
    const mlii = referenceLeads.includes(channel.name) && channel.unit === 'mV' && timebase.ticks_per_second === 360 && timebase.uniform_period_ticks === 1;
    // #94: ADC uses observed source millis, reference uses the original index grid.
    // Neither is a browser/arrival clock, and a nominal ADC rate is not a grid.
    const clock = nonempty(timebase.clock_id) && (
      adc && timebase.ticks_per_second === 1000 && timebase.timestamp_origin === 'source_observed' && timebase.uniform_period_ticks === null ||
      mlii && timebase.timestamp_origin === 'uniform_source_reconstructed' && timebase.grid_origin_tick === 0
    );
    for (let i = 0; i < samples.values.length; i++) {
      const tick = samples.time_ticks?.[i];
      if (finite(tick) && tick >= visibleEndTick) continue; // #142 successor is analytical only.
      const value = samples.values[i], index = samples.source_indices?.[i];
      const rowKey = JSON.stringify([tick, index ?? null]);
      const knownRow = observedRows.get(rowKey);
      if (clock && signal.representation === 'raw' && finite(value) && finite(tick) && knownRow === value) {
        // An identical retransmission is not a gap, a new acquisition or freshness.
        duplicateRows++; continue;
      }
      const conflictingDuplicate = knownRow !== undefined && knownRow !== value;
      const time = finite(tick) && clock ? tick * 1000 / timebase.ticks_per_second : null;
      const sample = { value, time_ms: time, source_time_ms: time, time_ticks: tick,
        sample_index: index, source: channel.name, unit: channel.unit, lead: channel.lead,
        session_id: signal.signal_epoch_id, device_id: identity.source_id,
        acquisition_sampling_rate_hz: signal.nominal_sampling_rate_hz,
        time_source: clock && finite(tick) ? 'recorded' : 'unverified',
        mode: identity.source_type === 'live' ? 'live' : 'replay',
        oldest_sample_age_ms: originalRow?.oldest_sample_age_ms };
      if (originalRow?.received_at) lastReceivedAt = originalRow.received_at;
      inputIssue = !(adc || mlii) || signal.representation !== 'raw' ? 'incompatible_profile'
        : !clock ? 'invalid_clock' : !finite(tick) || !finite(value) || conflictingDuplicate ? 'invalid_sample' : null;
      const valid = inputIssue === null;
      const dt = last && finite(time) ? time - last.time_ms : null;
      const consecutive = lastValid && last && finite(last.value) && dt > 0 && (adc ? dt <= ADC_CONTINUITY_LIMIT_MS : tick - last.time_ticks === 1) &&
        (index == null && last.sample_index == null || Number.isSafeInteger(index) && index === last.sample_index + 1);
      if (!valid || !consecutive) {
        lastResetReason = !valid ? inputIssue : last ? 'discontinuity' : lastResetReason;
        pulseBufferRef.current = []; start = valid ? time : null; filtered = valid ? value : null;
      } else filtered += -Math.expm1(-dt / VISUAL_RECIPE.tauMs) * (value - filtered);
      const ready = valid && time - start >= VISUAL_RECIPE.warmupMs;
      reason = !valid ? 'Filtro no disponible: perfil o tiempo no acreditado' : ready ? null : 'Calentamiento del filtro visual';
      filteredBufferRef.current.push({ ...sample, value: ready ? filtered : NaN });
      if (valid && adc) pulseBufferRef.current.push(sample);
      last = sample; lastValid = valid; revision++;
      if (!valid) observedRows.clear();
      if (valid) observedRows.set(rowKey, value);
      while (observedRows.size > 4096) observedRows.delete(observedRows.keys().next().value);
      // Bounded even for a single huge delivery; no full signal copy per sample.
      const raw = pulseBufferRef.current;
      while (raw.length && (raw.length > 4096 || finite(time) && time - raw[0].time_ms > 10000)) raw.shift();
      const visual = filteredBufferRef.current;
      while (visual.length && (visual.length > 12000 || finite(time) && finite(visual[0].time_ms) && time - visual[0].time_ms > 20000)) visual.shift();
    }
  }
  function tracePulseEstimate(estimate, expectedRevision = revision) {
    if (expectedRevision !== revision) return { ...estimate, pulseBpm: null, latestRrMs: null,
      peaks: [], rrIntervals: [], intervalsUsed: 0, integrationStatus: 'error',
      quality: { sufficient: false, reason: 'La observación cambió durante el cálculo de FC.' } };
    return evidence.update(estimate, { sourceKey: key, segmentId: start, revision,
      lastTime: last?.time_ms, firstTime: pulseBufferRef.current[0]?.time_ms,
      identity: sourceIdentity, channel: sourceChannel, resetReason: lastResetReason });
  }
  return { ingest, reset, clearVisual, pulseBufferRef, filteredBufferRef,
    getState: () => ({ schema: OBSERVATION_SCHEMA, inputIssue, profileKey, sourceKey: key, revision, lastResetReason, lastSample: last, lastReceivedAt, filterReason: reason,
      tracePulseEstimate,
      pulseBufferRef, filteredBufferRef, duplicateRows, retainedPulse: pulseBufferRef.current.length, retainedVisual: filteredBufferRef.current.length }) };
}
