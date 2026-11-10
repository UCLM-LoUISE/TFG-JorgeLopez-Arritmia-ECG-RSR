// Metadata-only admission and original-window inspection. This module never
// converts ADC to mV, resamples, loads weights, emits votes or grants a policy.
const { normalizeScope, requireValue, text } = require('./expertCriterionContract');
const VERSION = 'expert-source-admission/1.0.0';
const DEVICE_KINDS = new Set(['capture_replay', 'live']);
const SOURCE_KEYS = ['source_type', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id',
  'record_id', 'start_tick', 'end_tick', 'ticks_per_second', 'grid_origin_tick', 'channel', 'timebase', 'nominal_sampling_rate_hz'];
const CHANNEL_KEYS = ['channel_id', 'name', 'lead', 'unit', 'index', 'calibration_ref'];
const CLOCK_KEYS = ['clock_id', 'ticks_per_second', 'grid_origin_tick', 'uniform_period_ticks', 'resolution_ticks', 'timestamp_origin'];
const DEVICE_IDENTITY_KEYS = ['device_id', 'device_session_id', 'firmware_build_id', 'capture_sha256'];
SOURCE_KEYS.push('device_identity', 'physical_profile_id', 'physical_profile_sha256', 'hardware_id', 'hardware_revision', 'firmware_id', 'registry_sha256');
const IDENTITY = ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id'];
const object = value => value && typeof value === 'object' && !Array.isArray(value);
const keysOnly = (value, keys) => object(value) && Object.keys(value).every(key => keys.includes(key));

function descriptor(source) {
  if (source == null) return null;
  requireValue(keysOnly(source, SOURCE_KEYS), 'expert_source_descriptor_invalid');
  requireValue(Buffer.byteLength(JSON.stringify(source), 'utf8') <= 8192, 'expert_source_descriptor_invalid');
  for (const key of [...IDENTITY, 'source_type', 'record_id']) {
    requireValue(source[key] == null || text(source[key]), 'expert_source_descriptor_invalid');
  }
  for (const key of ['start_tick', 'end_tick', 'ticks_per_second', 'grid_origin_tick', 'nominal_sampling_rate_hz']) {
    requireValue(source[key] == null || Number.isFinite(source[key]), 'expert_source_descriptor_invalid');
  }
  if (source.channel != null) {
    requireValue(keysOnly(source.channel, CHANNEL_KEYS), 'expert_source_descriptor_invalid');
    for (const key of CHANNEL_KEYS.filter(k => k !== 'index')) requireValue(source.channel[key] == null || text(source.channel[key]), 'expert_source_descriptor_invalid');
    requireValue(source.channel.index == null || Number.isSafeInteger(source.channel.index), 'expert_source_descriptor_invalid');
  }
  if (source.timebase != null) {
    requireValue(keysOnly(source.timebase, CLOCK_KEYS), 'expert_source_descriptor_invalid');
    for (const key of ['clock_id', 'timestamp_origin']) requireValue(source.timebase[key] == null || text(source.timebase[key]), 'expert_source_descriptor_invalid');
    for (const key of CLOCK_KEYS.filter(k => !['clock_id', 'timestamp_origin'].includes(k))) requireValue(source.timebase[key] == null || Number.isFinite(source.timebase[key]), 'expert_source_descriptor_invalid');
  }
  if (source.device_identity != null) {
    requireValue(keysOnly(source.device_identity, DEVICE_IDENTITY_KEYS), 'expert_source_descriptor_invalid');
    for (const value of Object.values(source.device_identity)) requireValue(value == null || text(value), 'expert_source_descriptor_invalid');
  }
  return source;
}

function inspectSourceReadiness(input, { accessReader = () => null, resolvePhysical = null, operationalMitbihOnly = false } = {}) {
  const source = descriptor(input);
  const result = { schema: 'expert_source_readiness/1.0.0', adapter_version: VERSION,
    source_kind: source?.source_type || null, status: source ? 'blocked' : 'no_source', source_compatible: false,
    model_readiness: 'not_checked', context_seconds: 10, stride_seconds: 10, inference_executed: false, checks: [], blockers: [] };
  const block = (code, message) => { result.blockers.push({ code, message }); result.checks.push({ code, status: 'unmet' }); };
  if (!source) { block('source_missing', 'Selecciona una fuente para comprobar su compatibilidad.'); return result; }
  if (source.source_type === 'annotated_reference') {
    // Exactly the existing authority and scope contract; no signal/annotation
    // is opened and no worker is prepared. Readiness is not a session grant.
    const scope = Object.fromEntries(SOURCE_KEYS.filter(key => !['timebase', 'nominal_sampling_rate_hz', 'device_identity', 'physical_profile_id',
      'physical_profile_sha256', 'hardware_id', 'hardware_revision', 'firmware_id', 'registry_sha256'].includes(key))
      .filter(key => Object.hasOwn(source, key)).map(key => [key, source[key]]));
    if (scope.channel) scope.channel = Object.fromEntries(Object.entries(scope.channel).filter(([key]) => key !== 'calibration_ref'));
    try {
      if (source.timebase) requireValue(source.timebase.clock_id === scope.clock_id && source.timebase.ticks_per_second === 360
        && source.timebase.grid_origin_tick === 0 && source.timebase.uniform_period_ticks === 1 && source.timebase.resolution_ticks === 1
        && source.timebase.timestamp_origin === 'uniform_source_reconstructed', 'expert_source_unsupported');
      requireValue(source.nominal_sampling_rate_hz == null || source.nominal_sampling_rate_hz === 360, 'expert_source_unsupported');
      normalizeScope(scope, accessReader());
      result.source_compatible = true; result.status = 'source_compatible';
      result.checks.push({ code: 'mitbih_scope_authorized', status: 'met' });
    } catch (error) {
      const denied = error.code === 'expert_source_not_authorized';
      block(denied ? 'source_not_authorized' : 'mitbih_scope_unavailable', denied
        ? 'El registro o tramo no tiene permiso vigente para este análisis.'
        : 'Se requiere un registro MIT-BIH autorizado, MLII en mV a 360 Hz y un tramo completo de 10 s.');
    }
    return result;
  }
  if (!DEVICE_KINDS.has(source.source_type)) {
    block('source_kind_unsupported', 'Esta procedencia de señal no tiene un contrato de entrada del criterio.'); return result;
  }
  if (operationalMitbihOnly) {
    result.operational_scope = 'mitbih_only'; result.admission_state = 'research_inactive';
    block('expert_mitbih_only', 'El criterio de expertos está disponible únicamente para MIT-BIH. La ruta del dispositivo se conserva como investigación inactiva.');
    return result;
  }
  if (!IDENTITY.every(key => text(source[key])) || source.channel?.channel_id !== source.channel_ref) {
    block('identity_missing', 'Falta una identidad estable de fuente, canal, sesión o reloj original.');
  } else result.checks.push({ code: 'original_identity_declared', status: 'met' });
  if (source.channel?.name !== 'A0' || source.channel?.unit !== 'ADC_count') {
    block('device_unit_unsupported', 'La ruta del dispositivo requiere muestras originales A0 en cuentas ADC; no acepta una conversión declarada por el cliente.');
  }
  const clock = source.timebase;
  if (!clock || clock.clock_id !== source.clock_id || clock.ticks_per_second !== 1000 || source.ticks_per_second !== 1000
    || clock.timestamp_origin !== 'source_observed' || clock.uniform_period_ticks != null
    || !Number.isSafeInteger(clock.grid_origin_tick) || clock.grid_origin_tick !== source.grid_origin_tick || clock.resolution_ticks !== 1) {
    block('original_clock_unverified', 'Se necesitan marcas originales del dispositivo en milisegundos y continuidad comprobable; el reloj de recepción no las sustituye.');
  } else result.checks.push({ code: 'original_clock_declared', status: 'met' });
  if (source.nominal_sampling_rate_hz != null && source.nominal_sampling_rate_hz !== 200) {
    block('device_nominal_rate_unsupported', 'La frecuencia nominal declarada no corresponde al contrato A0 actual de 200 Hz.');
  }
  // E5-D authority is optional and backend-owned. An unset registry retains the
  // historical diagnostic; no client flag/reference can override it.
  if (resolvePhysical && result.blockers.length === 0) {
    try {
      const verified = resolvePhysical(source);
      result.device_admission = verified;
      result.source_compatible = true; result.status = 'source_compatible';
      result.checks.push({ code: 'device_physical_registry_verified', status: 'met' },
        { code: 'device_original_window_verification_required', status: 'pending' });
      return result;
    } catch (error) {
      result.admission_state = error.code === 'e5d_calibration_not_admitted' ? 'calibration_pending' : 'uncalibrated';
      result.admission_reason = error.code || 'e5d_registry_unavailable';
    }
  }
  block('adc_calibration_unverified', 'Falta calibración ADC→mV acreditada: referencia, ganancia y offset del circuito.');
  block('lead_unverified', 'Falta acreditar la derivación real y su compatibilidad con la entrada MLII de los cuatro expertos.');
  block('polarity_unverified', 'Falta verificar la polaridad de la señal adquirida.');
  block('device_sampling_unverified', 'Hay que medir la cadencia y continuidad de cada ventana; 200 Hz es un objetivo del firmware.');
  block('expert_domain_policy_missing', 'No hay una preparación y política de dominio acreditada para V3, C2, FCN y TCN sobre estas capturas.');
  return result;
}

function inspectDeviceWindow(window, input) {
  const source = descriptor(input), readiness = inspectSourceReadiness(source);
  requireValue(DEVICE_KINDS.has(source?.source_type), 'expert_device_source_required');
  const errors = [], reject = code => { if (!errors.includes(code)) errors.push(code); };
  const samples = window?.samples, values = samples?.values, ticks = samples?.time_ticks, indices = samples?.source_indices;
  const base = { schema: 'expert_device_window_inspection/1.0.0', adapter_version: VERSION,
    source_readiness: readiness, technical_support: 'rejected', inference_executed: false, model_input: null,
    errors, observed_sampling: null, transformation: 'none', noise_assessment: 'not_assessed' };
  if (!object(window) || !IDENTITY.every(key => window[key] === source[key])
    || window.identity?.source_id !== source.source_ref || window.identity?.source_type !== source.source_type) reject('source_identity_mismatch');
  if (window?.channel?.name !== 'A0' || window.channel.channel_id !== source.channel_ref || window.channel.unit !== 'ADC_count'
    || window.channel.lead !== source.channel?.lead || window.channel.calibration_ref !== source.channel?.calibration_ref) reject('device_channel_mismatch');
  const clock = window?.timebase;
  if (!clock || CLOCK_KEYS.some(key => clock[key] !== source.timebase?.[key])
    || readiness.blockers.some(item => item.code === 'original_clock_unverified')) reject('device_clock_mismatch');
  const start = window?.start_tick, end = window?.end_tick, origin = source.grid_origin_tick;
  const policy = window?.window_policy;
  if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || !Number.isSafeInteger(origin)
    || start < origin || (start - origin) % 10000 !== 0 || end - start !== 10000 || window?.decision_time !== end
    || policy?.duration_ticks !== 10000 || policy?.stride_ticks !== 10000 || policy?.ticks_per_second !== 1000
    || policy?.grid_origin_tick !== origin || policy?.signal_epoch_id !== source.signal_epoch_id || policy?.clock_id !== source.clock_id) reject('device_temporal_support_invalid');
  if (window?.preparation_ref !== null || window?.representation_ref !== null) reject('device_requires_original_samples');
  if (window?.availability !== 'ready' || window?.technical_quality?.status !== 'pass'
    || !Array.isArray(window?.continuity_events) || window.continuity_events.length) reject('device_continuity_or_quality_failed');
  if (!Array.isArray(values) || values.length < 2 || values.length > 5000 || !Array.isArray(ticks) || !Array.isArray(indices)
    || ticks.length !== values.length || indices.length !== values.length || window?.raw_sample_count !== values.length
    || window?.prepared_sample_count !== values.length || !Array.isArray(window?.X) || window.X.length !== values.length) {
    reject('device_sample_support_incomplete'); return base;
  }
  const deltas = [];
  for (let i = 0; i < values.length; i++) {
    if (!Number.isSafeInteger(values[i]) || values[i] < 0 || values[i] > 1023 || window.X[i] !== values[i]) reject('device_adc_values_invalid');
    if (values[i] === 0 || values[i] === 1023) reject('device_adc_rail_detected');
    if (!Number.isSafeInteger(ticks[i]) || ticks[i] < start || ticks[i] >= end) reject('device_original_ticks_invalid');
    if (!Number.isSafeInteger(indices[i]) || indices[i] < 0 || (i && indices[i] !== indices[i - 1] + 1)) reject('device_original_indices_invalid');
    if (i) {
      const delta = ticks[i] - ticks[i - 1]; deltas.push(delta);
      // Same >20 ms discontinuity boundary as device_observed_200_v1.
      if (delta <= 0 || delta > 20) reject('device_gap_or_clock_reset');
    }
  }
  if (ticks[0] - start > 20 || end - ticks.at(-1) > 20) reject('device_edge_support_incomplete');
  if (values.every(value => value === values[0])) reject('device_constant_signal');
  if (deltas.every(delta => Number.isFinite(delta) && delta > 0)) {
    const sorted = [...deltas].sort((a, b) => a - b), mid = Math.floor(sorted.length / 2);
    base.observed_sampling = { sample_count: values.length, median_interval_ms: sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2,
      maximum_interval_ms: sorted.at(-1), observed_rate_hz: (values.length - 1) * 1000 / (ticks.at(-1) - ticks[0]), physical_conversion_rate_verified: false };
  }
  // A technically consistent support still cannot execute the four experts:
  // physical calibration, source provenance and domain policy remain missing.
  base.technical_support = errors.length ? 'rejected' : 'consistent_unvalidated';
  return base;
}
module.exports = { VERSION, inspectSourceReadiness, inspectDeviceWindow };
