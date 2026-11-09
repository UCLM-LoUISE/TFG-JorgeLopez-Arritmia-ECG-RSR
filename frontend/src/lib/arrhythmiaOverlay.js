/** Presentation of the bounded, accepted results owned by inferenceClient.
 * This is not an HTTP-response validator or a classifier. Never pass raw server
 * responses here: the existing client contracts remain the acceptance boundary.
 * No score, reference annotation, wall clock or generation chooses a class.
 */
import { expectedSampleIntervalMs, isSampleDiscontinuity } from './ecgStream.js';

const CONTEXT_FIELDS = ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id'];
const POLICY_FIELDS = ['decision_policy_id', 'decision_policy_sha256', 'service_revision',
  'preparation_sha256', 'manifest_sha256', 'ensemble_sha256'];
const WINDOW_POLICIES = ['window_policy_ref', 'temporal_policy_ref'];
const hasText = value => typeof value === 'string' && value.trim().length > 0;
const finite = value => typeof value === 'number' && Number.isFinite(value);
const tick = value => Number.isSafeInteger(value) && value >= 0;

const REASONS = Object.freeze({
  not_available: 'Ventana sin clasificación disponible.',
  not_afib: 'Resultado N; no se resalta como candidato a AFIB.',
  artificial: 'Resultado de prueba; no representa una detección del modelo entrenado.',
  missing_metadata: 'No se puede situar: faltan datos de identidad o del reloj original.',
  context_mismatch: 'Pertenece a otra fuente, canal, época o ejecución.',
  model_mismatch: 'Pertenece a otro modelo o versión.',
  policy_mismatch: 'Pertenece a otra política de análisis.',
  session_mismatch: 'Pertenece a otra sesión de análisis.',
  binding_mismatch: 'No se puede situar: la identidad temporal no coincide.',
  invalid_interval: 'No se puede situar: el intervalo original no es verificable.'
});

/** Freeze identity for a view, independent of pause/STOP service bookkeeping. */
export function arrhythmiaContextKey(context, model) {
  return JSON.stringify([
    ...CONTEXT_FIELDS.map(key => context?.[key] ?? null), context?.ticks_per_second ?? null,
    ...WINDOW_POLICIES.map(key => context?.[key] ?? null),
    model?.id ?? null, model?.version ?? null, model?.hash ?? null, model?.kind ?? null,
    ...POLICY_FIELDS.map(key => model?.[key] ?? null)
  ]);
}

/** Stable window identity, including the model/policy/session provenance.
 * Request/result IDs are deliberately not used to redraw a duplicate window.
 */
export function arrhythmiaEntryKey(entry) {
  const window = entry?.window || {}, result = entry?.result || {};
  return JSON.stringify([
    ...CONTEXT_FIELDS.map(key => window[key] ?? null), window.window_id ?? null,
    window.start_tick ?? null, window.end_tick ?? null, window.ticks_per_second ?? null,
    ...WINDOW_POLICIES.map(key => window[key] ?? null),
    entry?.model_id ?? null, entry?.model_version ?? null, entry?.model_hash ?? null,
    ...POLICY_FIELDS.map(key => entry?.[key] ?? result[key] ?? result.execution_evidence?.[key] ?? null),
    entry?.session_id ?? result.session_id ?? null
  ]);
}

function locationIssue(entry, context, model, session) {
  const window = entry.window || {}, result = entry.result || {};
  if (!context || CONTEXT_FIELDS.some(key => !hasText(context[key]) || !hasText(window[key])) ||
      !hasText(window.window_id) || !hasText(entry.model_id) || !hasText(entry.model_version) ||
      !hasText(entry.model_hash) || !hasText(model?.id) || !hasText(model?.version) || !hasText(model?.hash)) {
    return 'missing_metadata';
  }
  if (CONTEXT_FIELDS.some(key => window[key] !== context[key])) return 'context_mismatch';
  if (entry.model_id !== model.id || entry.model_version !== model.version || entry.model_hash !== model.hash) return 'model_mismatch';
  if (POLICY_FIELDS.some(key => {
    if (model[key] == null) return false;
    // Versions before v3 expose some identities in the accepted evidence only.
    const supplied = [entry[key], result[key], result.execution_evidence?.[key]].filter(value => value != null);
    return supplied.length === 0 || supplied.some(value => value !== model[key]);
  }) ||
      WINDOW_POLICIES.some(key => context[key] != null && window[key] !== context[key])) return 'policy_mismatch';
  // STOP/EOF may clear the active session and increment generation, keeping
  // accepted results. Their original session remains in the entry. A *new*
  // non-null session, however, cannot inherit the old session's annotation.
  if (entry.session_id != null && result.session_id !== entry.session_id ||
      session?.session_id != null && entry.session_id !== session.session_id) return 'session_mismatch';
  if (!finite(context.ticks_per_second) || context.ticks_per_second <= 0 ||
      !finite(window.ticks_per_second) || window.ticks_per_second <= 0 ||
      !tick(window.start_tick) || !tick(window.end_tick) || window.end_tick <= window.start_tick) return 'invalid_interval';
  if (window.ticks_per_second !== context.ticks_per_second) return 'context_mismatch';
  const binding = entry.binding;
  if (!binding || CONTEXT_FIELDS.some(key => result[key] !== window[key] || binding[key] !== window[key]) ||
      result.window_ref !== window.window_id || binding.window_id !== window.window_id ||
      ['start_tick', 'end_tick'].some(key => binding[key] !== window[key] || result.interval?.[key] !== window[key]) ||
      result.interval?.ticks_per_second !== window.ticks_per_second ||
      WINDOW_POLICIES.some(key => binding[key] !== window[key]) ||
      result.model_ref !== `${model.id}/${model.version}/sha256:${model.hash}`) return 'binding_mismatch';
  return null;
}

/** Call with state.results only, never results.concat(previousResults).
 * Context must describe the signal being presented, including its channel.
 * Missing metadata is reported for the existing history; it is never guessed.
 */
export function selectArrhythmiaOverlays({ results = [], context, model, session = null, artificial = false } = {}) {
  const entries = [], intervals = [], seen = new Set();
  for (const entry of results) {
    if (!entry || typeof entry !== 'object') continue;
    const key = arrhythmiaEntryKey(entry);
    if (seen.has(key)) continue;
    seen.add(key);
    const result = entry.result || {};
    const candidate = result.status === 'available' && result.predicted_class === 'AFIB';
    const reasonCode = result.status !== 'available' ? 'not_available'
      : !model ? 'missing_metadata'
      : artificial || !['real', 'own_experimental'].includes(model.kind) || result.result_kind !== 'model'
        ? 'artificial' : !candidate ? 'not_afib' : locationIssue(entry, context, model, session);
    const located = candidate && !reasonCode;
    let interval = null;
    if (located) {
      const window = entry.window;
      interval = { key, entry, label: 'Posible AFIB', startTick: window.start_tick, endTick: window.end_tick,
        ticksPerSecond: window.ticks_per_second,
        startMs: window.start_tick * 1000 / window.ticks_per_second,
        endMs: window.end_tick * 1000 / window.ticks_per_second };
      intervals.push(interval);
    }
    entries.push({ key, entry, candidate, located, reasonCode, reason: REASONS[reasonCode] || null, interval });
  }
  return { entries, intervals, contextKey: arrhythmiaContextKey(context, model) };
}

/** Project with the renderer's original-time viewport (also when frozen).
 * Only the intersection with real visible samples can receive a background.
 * Bounds are half-open; a touching edge never creates a second rectangle.
 */
export function projectArrhythmiaOverlays(intervals, { startMs, endMs, signalStartMs, signalEndMs, x = 0, width } = {}) {
  if (![startMs, endMs, signalStartMs, signalEndMs, x, width].every(finite) ||
      endMs <= startMs || signalEndMs <= signalStartMs || width <= 0) return [];
  const low = Math.max(startMs, signalStartMs), high = Math.min(endMs, signalEndMs);
  if (high <= low) return [];
  const projected = [];
  for (const interval of intervals || []) {
    if (![interval?.startMs, interval?.endMs].every(finite) || interval.endMs <= interval.startMs) continue;
    const visibleStartMs = Math.max(interval.startMs, low), visibleEndMs = Math.min(interval.endMs, high);
    if (visibleEndMs <= visibleStartMs) continue;
    projected.push({ ...interval, visibleStartMs, visibleEndMs,
      x: x + (visibleStartMs - startMs) / (endMs - startMs) * width,
      width: (visibleEndMs - visibleStartMs) / (endMs - startMs) * width,
      continuesLeft: visibleStartMs > interval.startMs, continuesRight: visibleEndMs < interval.endMs });
  }
  return projected;
}

// Paint the union once so overlapping positive windows keep the same tint.
// Individual projected windows remain intact for borders and inspection.
export function candidateFillRanges(projected) {
  const ranges = (projected || []).filter(item => finite(item?.x) && finite(item?.width) && item.width > 0)
    .map(item => ({ x: item.x, end: item.x + item.width })).sort((a, b) => a.x - b.x || a.end - b.end);
  const merged = [];
  for (const range of ranges) {
    const previous = merged.at(-1);
    if (previous && range.x <= previous.end) previous.end = Math.max(previous.end, range.end);
    else merged.push({ ...range });
  }
  return merged.map(range => ({ x: range.x, width: range.end - range.x }));
}

function originalSampleTime(sample, ticksPerSecond) {
  if (!finite(sample?.value) || !finite(sample?.time_ms) ||
      ['adjusted', 'generated', 'unverified'].includes(sample.time_source) ||
      sample.source_time_ms != null && !finite(sample.source_time_ms) ||
      sample.time_ticks != null && !tick(sample.time_ticks)) return null;
  const explicitMs = finite(sample.source_time_ms) ? sample.source_time_ms : null;
  const tickMs = tick(sample.time_ticks) ? sample.time_ticks * 1000 / ticksPerSecond : null;
  // Both fields, when supplied, describe the same original clock. A disagreement
  // cannot be repaired by choosing whichever one produces a visible rectangle.
  if (explicitMs !== null && tickMs !== null && explicitMs !== tickMs) return null;
  if (explicitMs !== null || tickMs !== null) return explicitMs ?? tickMs;
  // Live normalized MQTT rows preserve original millis but have no time_source.
  // Other legacy/derived displays need an explicit, accredited original clock.
  if (sample.time_source === 'recorded' || sample.mode === 'live' && sample.time_source == null) return sample.time_ms;
  return null;
}

/** Preserve the trace renderer's finite runs and exact original→display offset.
 * This does not fill gaps or create signal samples. An adjusted sample is never
 * a time anchor; subsequent recorded runs may retain a known display offset.
 * A single sample has no temporal area, so it cannot create a floating box.
 */
export function projectSignalArrhythmiaOverlays(intervals, { samples, startIndex = 0, endIndex = samples?.length,
  startMs, endMs, x = 0, width } = {}) {
  if (!Array.isArray(samples) || !Array.isArray(intervals) || intervals.length === 0 ||
      !Number.isInteger(startIndex) || !Number.isInteger(endIndex) || startIndex < 0 || endIndex > samples.length ||
      endIndex <= startIndex || ![startMs, endMs, x, width].every(finite) || endMs <= startMs || width <= 0) return [];
  const ticksPerSecond = intervals[0]?.ticksPerSecond;
  if (!finite(ticksPerSecond) || ticksPerSecond <= 0 || intervals.some(interval => interval.ticksPerSecond !== ticksPerSecond)) return [];
  const expectedMs = expectedSampleIntervalMs(samples), runs = [];
  let run = null, previous = null;
  const finish = () => {
    if (run && run.sourceEndMs > run.sourceStartMs) runs.push(run);
    run = null; previous = null;
  };
  for (let index = startIndex; index < endIndex; index++) {
    const sample = samples[index], originalMs = originalSampleTime(sample, ticksPerSecond);
    if (originalMs === null) { finish(); continue; }
    const offsetMs = sample.time_ms - originalMs;
    if (isSampleDiscontinuity(previous, sample, expectedMs) || run?.offsetMs !== offsetMs) {
      finish();
      run = { sourceStartMs: originalMs, sourceEndMs: originalMs, offsetMs, firstIndex: index };
    } else run.sourceEndMs = originalMs;
    previous = sample;
  }
  finish();
  const fragments = [];
  for (const run of runs) {
    const projected = projectArrhythmiaOverlays(intervals, {
      startMs: startMs - run.offsetMs, endMs: endMs - run.offsetMs,
      signalStartMs: run.sourceStartMs, signalEndMs: run.sourceEndMs, x, width
    });
    for (const part of projected) fragments.push({ ...part,
      fragmentKey: `${part.key}/run/${run.firstIndex}/${run.sourceStartMs}`,
      displayStartMs: part.visibleStartMs + run.offsetMs,
      displayEndMs: part.visibleEndMs + run.offsetMs });
  }
  return fragments;
}
