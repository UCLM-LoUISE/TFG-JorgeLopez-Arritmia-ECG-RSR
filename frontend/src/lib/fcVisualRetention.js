import { isPulseEstimateStale, pulseReceiptExpiryAt } from './ecgPulse.js';
import { resolveFcSupport } from './eventPresentation.js';
import { ADC_CONTINUITY_LIMIT_MS } from './signalObservation.js';

export const FC_VISUAL_PERIODS = Object.freeze([1000, 500]);
export const DEFAULT_FC_VISUAL_PERIOD_MS = FC_VISUAL_PERIODS[0];

// The Replay cursor keeps advancing inside a recorded hole even though the
// last delivered original row and the estimator revision are unchanged.
export function isFcReplayGap(replayState, nominalHz = replayState?.previewSample?.acquisition_sampling_rate_hz) {
  return nominalHz === 200 &&
    replayState != null &&
    Number.isFinite(replayState.currentTimeMs) && Number.isFinite(replayState.lastSamplePositionMs) &&
    replayState.currentTimeMs - replayState.lastSamplePositionMs > ADC_CONTINUITY_LIMIT_MS;
}

// These are the existing StatusPanel guards. Receipt age is wall time;
// presentation cadence below is monotonic time. Replay retains its history.
export function resolveFcValidity(input, wallNow) {
  const { referenceProfile, dataSourceMode, connection = {}, monitorStats = {}, lastSample, pulseEstimate } = input;
  const replay = dataSourceMode === 'replay';
  const stale = !replay && isPulseEstimateStale(monitorStats.lastReceivedAt, wallNow);
  const disconnected = !replay && (!connection.websocketConnected || !connection.mqttConnected);
  const integrationError = pulseEstimate?.integrationStatus === 'error';
  const quality = pulseEstimate?.quality?.sufficient === true && !integrationError;
  const unverifiedTime = lastSample?.time_source === 'unverified';
  const replayGap = replay && input.replayGap;
  const liveBacklog = !replay && monitorStats.liveBacklog === true;
  const usableSignal = !referenceProfile && !stale && !disconnected && !unverifiedTime && !replayGap && quality;
  const usable = usableSignal && !liveBacklog;
  const delayedEstimate = usableSignal && liveBacklog && Number.isFinite(lastSample?.time_ms) &&
    pulseEstimate?.availability?.state === 'available' && Number.isFinite(pulseEstimate.pulseBpm) && pulseEstimate.pulseBpm > 0;
  const availabilityMessage = {
    no_recent_event: 'No hay eventos recientes para estimar la FC en este punto.',
    out_of_scope: 'El último intervalo queda fuera del rango del estimador.',
    no_events: 'No se han detectado eventos suficientes en este tramo.',
    collecting_intervals: 'Faltan eventos consecutivos para calcular la FC.'
  }[pulseEstimate?.availability?.state];
  const reason = referenceProfile ? 'FC no disponible para este perfil' : integrationError ? pulseEstimate.quality.reason
    : disconnected ? 'Señal interrumpida' : stale ? 'Lectura no reciente' : unverifiedTime ? 'Tiempo no verificable'
      : liveBacklog ? 'Recuperando el directo · lectura atrasada'
      : replayGap ? 'Tramo sin muestras en la grabación'
      : quality ? availabilityMessage || pulseEstimate?.availability?.reason || 'Faltan eventos consecutivos para calcular la FC.'
        : pulseEstimate?.quality?.reason || 'Faltan eventos consecutivos para calcular la FC.';
  return { usable, valid: usable && Number.isFinite(pulseEstimate?.pulseBpm) && pulseEstimate.pulseBpm > 0,
    reason, availabilityMessage, delayedEstimate };
}

export function fcPresentationContext({ mode, referenceProfile, observation, analyticalState, pulseEstimate }) {
  return JSON.stringify([mode, Boolean(referenceProfile), observation?.sourceKey ?? null,
    analyticalState?.source_ref ?? null, analyticalState?.execution_id ?? null,
    analyticalState?.signal_epoch_id ?? null, analyticalState?.clock_id ?? null,
    analyticalState?.channel_ref ?? null, pulseEstimate?.peaks?.at(-1)?.segment_id ?? null]);
}

function freeze(value) {
  if (value && typeof value === 'object') {
    Object.values(value).forEach(freeze);
    Object.freeze(value);
  }
  return value;
}

// Bounded explanation (three intervals), never a copy of the acquisition buffer.
// Called only when the estimator/identity/original observation changes.
export function createFcSnapshot(input) {
  return freeze({ contextKey: input.contextKey, value: input.pulseEstimate?.pulseBpm ?? null,
    revision: input.pulseEstimate?.revision ?? null,
    sourceTimeMs: input.lastSample?.time_ms ?? null,
    receivedAt: input.monitorStats?.lastReceivedAt ?? null,
    support: structuredClone(resolveFcSupport(input.pulseEstimate)) });
}

/** Latest-value throttle, not debounce. At most one pending timer and snapshot.
 * Timers recheck committed input, never rerun the estimator or renew its age. */
export function createFcVisualRetention({ now = () => performance.now(), wallNow = () => Date.now(),
  setTimer = (fn, delay) => setTimeout(fn, delay), clearTimer = id => clearTimeout(id), onChange = () => {} } = {}) {
  let input = null, held = null, period = DEFAULT_FC_VISUAL_PERIOD_MS;
  let publishedAt = null, timer = null, timerAt = null, generation = 0, disposed = false;
  function cancel() {
    generation++;
    if (timer !== null) clearTimer(timer);
    timer = null; timerAt = null;
  }
  function publish(snapshot, time) {
    publishedAt = snapshot ? time : null;
    if (held !== snapshot) { held = snapshot; onChange(held); }
  }
  function settle() {
    if (disposed || !input) return;
    const time = now();
    if (!resolveFcValidity(input, wallNow()).valid) {
      cancel(); publish(null, time); return;
    }
    if (!held || held.contextKey !== input.contextKey || time >= publishedAt + period) {
      if (held !== input.snapshot) publish(input.snapshot, time);
    }
    // A fresh snapshot with the same number still has distinct provenance.
    // No fresh snapshot means no fake refresh and no periodic replay wakeups.
    let due = held !== input.snapshot ? publishedAt + period : Infinity;
    if (input.dataSourceMode !== 'replay') {
      const expiry = pulseReceiptExpiryAt(input.monitorStats?.lastReceivedAt);
      if (Number.isFinite(expiry)) due = Math.min(due, time + Math.max(1, expiry - wallNow()));
    }
    if (!Number.isFinite(due)) { cancel(); return; }
    if (timer !== null && Math.abs(timerAt - due) < 1) return;
    cancel(); timerAt = due;
    const token = generation;
    timer = setTimer(() => {
      if (disposed || token !== generation) return;
      timer = null; timerAt = null;
      settle();
    }, Math.max(0, due - time));
  }
  return {
    update(next, requestedPeriod = DEFAULT_FC_VISUAL_PERIOD_MS) {
      if (disposed) return;
      if (input?.contextKey !== next.contextKey) { cancel(); held = null; publishedAt = null; }
      input = next;
      period = FC_VISUAL_PERIODS.includes(requestedPeriod) ? requestedPeriod : DEFAULT_FC_VISUAL_PERIOD_MS;
      settle();
    },
    revalidate: settle,
    getSnapshot: () => held,
    dispose() { disposed = true; cancel(); input = null; held = null; }
  };
}
