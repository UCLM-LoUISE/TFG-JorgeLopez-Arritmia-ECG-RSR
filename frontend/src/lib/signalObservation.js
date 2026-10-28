/** Independent consumers of original, clocked input. No canvas/ML dependencies.
 * Recipe fixed in docs/architecture/issue_143_filtro_visual_fc_perfiles.md §1. */
export const VISUAL_RECIPE = Object.freeze({ id: 'visual_observed_exp/1.0.0', tauMs: 5, warmupMs: 25 });
const finite = x => typeof x === 'number' && Number.isFinite(x);
export function createSignalObservation({ referenceLeads = ['MLII'] } = {}) {
  const pulseBufferRef = { current: [] }, filteredBufferRef = { current: [] };
  let key = null, profileKey = null, last = null, start = null, filtered = null, reason = 'Esperando señal', revision = 0, lastReceivedAt = null;
  function reset() {
    key = null; profileKey = null; last = null; start = null; filtered = null; lastReceivedAt = null;
    pulseBufferRef.current = []; filteredBufferRef.current = []; reason = 'Esperando señal'; revision++;
  }
  function clearVisual() { filteredBufferRef.current = []; }
  function ingest(signal, { originalRow = null, visibleEndTick = Infinity } = {}) {
    if (!signal?.identity || !signal?.samples || !signal?.timebase || !signal?.channel) return;
    const { identity, channel, timebase, samples } = signal;
    const nextProfile = JSON.stringify([identity.source_type, identity.source_id, identity.capture_id,
      identity.device_session_id, identity.subject_id, identity.device_id, identity.record_id, channel.channel_id, channel.name, channel.unit]);
    const nextKey = JSON.stringify([nextProfile, signal.signal_epoch_id, timebase]);
    if (nextKey !== key) { reset(); key = nextKey; profileKey = identity.source_type !== "live" || identity.device_id && identity.device_session_id ? nextProfile : null; }
    const adc = channel.name === 'A0' && channel.unit === 'ADC_count' && signal.nominal_sampling_rate_hz === 200;
    const mlii = referenceLeads.includes(channel.name) && channel.unit === 'mV' && timebase.ticks_per_second === 360 && timebase.uniform_period_ticks === 1;
    const clock = typeof timebase.clock_id === 'string' && finite(timebase.ticks_per_second) && timebase.ticks_per_second > 0;
    for (let i = 0; i < samples.values.length; i++) {
      const tick = samples.time_ticks?.[i];
      if (finite(tick) && tick >= visibleEndTick) continue; // #142 successor is analytical only.
      const value = samples.values[i], index = samples.source_indices?.[i];
      const time = finite(tick) && clock ? tick * 1000 / timebase.ticks_per_second : null;
      const sample = { value, time_ms: time, source_time_ms: time, time_ticks: tick,
        sample_index: index, source: channel.name, unit: channel.unit, lead: channel.lead,
        session_id: signal.signal_epoch_id, device_id: identity.source_id,
        acquisition_sampling_rate_hz: signal.nominal_sampling_rate_hz,
        time_source: clock && finite(tick) ? 'recorded' : 'unverified',
        mode: identity.source_type === 'live' ? 'live' : 'replay',
        oldest_sample_age_ms: originalRow?.oldest_sample_age_ms };
      if (originalRow?.received_at) lastReceivedAt = originalRow.received_at;
      const valid = (adc || mlii) && signal.representation === 'raw' && clock && finite(tick) && finite(value);
      const dt = last && finite(time) ? time - last.time_ms : null;
      const consecutive = last && finite(last.value) && dt > 0 && (adc ? dt <= 15 : tick - last.time_ticks === 1) &&
        (index == null && last.sample_index == null || Number.isSafeInteger(index) && index === last.sample_index + 1);
      if (!valid || !consecutive) {
        pulseBufferRef.current = []; start = valid ? time : null; filtered = valid ? value : null;
      } else filtered += -Math.expm1(-dt / VISUAL_RECIPE.tauMs) * (value - filtered);
      const ready = valid && time - start >= VISUAL_RECIPE.warmupMs;
      reason = !valid ? 'Filtro no disponible: perfil o tiempo no acreditado' : ready ? null : 'Calentamiento del filtro visual';
      filteredBufferRef.current.push({ ...sample, value: ready ? filtered : NaN });
      if (valid && adc) pulseBufferRef.current.push(sample);
      last = sample; revision++;
      // Bounded even for a single huge delivery; no full signal copy per sample.
      const raw = pulseBufferRef.current;
      while (raw.length && (raw.length > 4096 || finite(time) && time - raw[0].time_ms > 10000)) raw.shift();
      const visual = filteredBufferRef.current;
      while (visual.length && (visual.length > 12000 || finite(time) && finite(visual[0].time_ms) && time - visual[0].time_ms > 20000)) visual.shift();
    }
  }
  return { ingest, reset, clearVisual, pulseBufferRef, filteredBufferRef,
    getState: () => ({ profileKey, sourceKey: key, revision, lastSample: last, lastReceivedAt, filterReason: reason,
      pulseBufferRef, filteredBufferRef, retainedPulse: pulseBufferRef.current.length, retainedVisual: filteredBufferRef.current.length }) };
}
