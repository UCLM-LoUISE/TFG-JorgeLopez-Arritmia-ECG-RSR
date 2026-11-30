// Admission never transforms samples. A device registration is resolved by the
// backend and rechecked at session creation and before every physical adaptation.
export const EXPERT_READINESS_SCHEMA = 'expert_source_readiness/1.0.0';
const text = value => typeof value === 'string' && value.length <= 1024 ? value : null;
const number = value => Number.isFinite(value) ? value : null;
const identityKeys = ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id'];
const channelKeys = ['channel_id', 'name', 'lead', 'unit', 'calibration_ref'];
const clockKeys = ['clock_id', 'ticks_per_second', 'grid_origin_tick', 'uniform_period_ticks', 'resolution_ticks', 'timestamp_origin'];
const pick = (value, keys) => Object.fromEntries(keys.filter(key => value && Object.hasOwn(value, key)).map(key => [key, value[key]]));

// Read only the original producer envelope, before any model preparation.
// Retain metadata, never ECG samples, labels, identity.subject_id or predictions.
// This attests a declared source clock, not physical calibration or admission.
export function expertOriginalSourceMetadata(window) {
  if (!['live', 'capture_replay'].includes(window?.identity?.source_type) ||
      window.availability !== 'ready' || window.technical_quality?.status !== 'pass' ||
      window.preparation_ref !== null || window.representation_ref !== null ||
      !identityKeys.every(key => text(window[key])) || window.identity.source_id !== window.source_ref ||
      window.channel?.channel_id !== window.channel_ref || window.timebase?.clock_id !== window.clock_id) return null;
  return { source_type: window.identity.source_type, ...pick(window, identityKeys),
    channel: pick(window.channel, channelKeys), timebase: pick(window.timebase, clockKeys) };
}

export function expertSourceDescriptor({ mode, referenceProfile, source, analyticalState, lastSample, originalMetadata }) {
  if (source) {
    // Whitelist the public descriptor; never transmit labels, samples or extra producer state.
    const keys = ['source_type', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id',
      'record_id', 'start_tick', 'end_tick', 'ticks_per_second', 'grid_origin_tick', 'device_identity', 'timebase', 'nominal_sampling_rate_hz'];
    return { ...Object.fromEntries(keys.filter(key => Object.hasOwn(source, key)).map(key => [key, source[key]])),
      channel: Object.fromEntries(['channel_id', 'name', 'lead', 'unit', 'index', 'calibration_ref']
        .filter(key => source.channel && Object.hasOwn(source.channel, key)).map(key => [key, source.channel[key]])) };
  }
  const a = analyticalState || {}, s = lastSample || {};
  const sourceType = mode === 'live' ? 'live' : referenceProfile ? 'annotated_reference' : 'capture_replay';
  // A source change, reconnect, seek or execution reset invalidates old proof.
  const original = originalMetadata?.source_type === sourceType && identityKeys.every(key =>
    text(a[key]) && originalMetadata[key] === a[key]) ? originalMetadata : null;
  return { source_type: sourceType,
    source_ref: text(a.source_ref), signal_epoch_id: text(a.signal_epoch_id), clock_id: text(a.clock_id),
    channel_ref: text(a.channel_ref), execution_id: text(a.execution_id), ticks_per_second: number(a.ticks_per_second),
    grid_origin_tick: number(a.window_policy?.grid_origin_tick), nominal_sampling_rate_hz: number(s.acquisition_sampling_rate_hz),
    channel: original ? pick(original.channel, channelKeys) :
      { channel_id: text(a.channel_ref), name: text(s.source), unit: text(s.unit), lead: text(s.lead), calibration_ref: text(s.calibration_ref) },
    ...(original ? { timebase: pick(original.timebase, clockKeys) } : {}) };
}
export const EXPERT_SOURCE_REASONS = Object.freeze({
  adc_calibration_unverified: 'Falta calibración ADC → mV acreditada.',
  lead_unverified: 'Falta verificar la derivación del dispositivo.',
  polarity_unverified: 'Falta verificar la polaridad de la señal.',
  device_sampling_unverified: 'Falta una frecuencia de adquisición verificada para los cuatro modelos.',
  expert_domain_policy_missing: 'Los cuatro expertos aún no tienen una preparación autorizada para este dispositivo.',
  original_clock_unverified: 'Falta acreditar el reloj original y su continuidad.',
  identity_missing: 'Todavía no hay una fuente identificada.',
  source_missing: 'Selecciona una fuente para comprobar su compatibilidad.',
  device_unit_unsupported: 'Falta identificar el canal A0 y sus unidades ADC originales.',
  device_nominal_rate_unsupported: 'La frecuencia declarada no corresponde al contrato del dispositivo.',
  mitbih_scope_unavailable: 'Se necesita un tramo autorizado de 10 s, canal MLII, mV y 360 Hz.',
  source_kind_unsupported: 'Esta procedencia no tiene un contrato de entrada del criterio.',
  source_not_authorized: 'El registro o tramo no está autorizado para este criterio.',
  source_incompatible: 'La fuente no cumple su contrato de entrada.',
  device_registry_unavailable: 'Falta registrar la caracterización física y su evidencia en el servicio.',
  e5d_registry_unavailable: 'Falta registrar la caracterización física y su evidencia en el servicio.',
  device_source_not_registered: 'Esta captura o sesión no está vinculada a un perfil físico autorizado.',
  device_calibration_pending: 'La caracterización física todavía está pendiente.',
});
export function expertSourceReadinessPresentation(descriptor, response = null, state = 'checking') {
  const adc = ['live', 'capture_replay'].includes(descriptor?.source_type);
  const hasSource = Boolean(descriptor?.source_ref);
  const codes = response?.blockers?.map(x => x.code) || [];
  // Always retain these verified physical gaps; client metadata is not accreditation.
  const admitted = response?.status === 'source_compatible' && response?.device_admission?.state === 'research_admitted';
  const requirements = adc && !admitted ? [EXPERT_SOURCE_REASONS.adc_calibration_unverified,
    EXPERT_SOURCE_REASONS.lead_unverified, EXPERT_SOURCE_REASONS.polarity_unverified,
    EXPERT_SOURCE_REASONS.device_sampling_unverified, EXPERT_SOURCE_REASONS.expert_domain_policy_missing] : [];
  for (const code of codes) if (!requirements.includes(EXPERT_SOURCE_REASONS[code]) && EXPERT_SOURCE_REASONS[code]) requirements.push(EXPERT_SOURCE_REASONS[code]);
  if (codes.some(code => !EXPERT_SOURCE_REASONS[code])) requirements.push('El servicio ha rechazado una condición de entrada; consulta la auditoría técnica.');
  return { status: state, deviceAdmission: admitted ? response.device_admission : null, message: !hasSource ? descriptor?.source_type === 'live' ? 'Esperando una fuente de señal identificada.' : 'Selecciona una fuente para comprobar su compatibilidad.'
    : admitted ? 'Perfil físico registrado; cada segmento se comprobará antes del análisis experimental.'
    : adc ? 'Entrada ADC pendiente de calibración y derivación verificadas.'
      : 'La fuente no cumple las condiciones de admisión del criterio.', requirements,
    serviceMessage: state === 'error' ? 'No se pudo comprobar el servicio de admisión. La clasificación sigue bloqueada.'
      : state === 'checking' ? 'Comprobando requisitos de entrada…' : null };
}
export function validateExpertSourceReadiness(result) {
  if (!result || result.schema !== EXPERT_READINESS_SCHEMA || result.inference_executed !== false ||
      result.context_seconds !== 10 || result.stride_seconds !== 10 || result.model_readiness !== 'not_checked' ||
      !Array.isArray(result.blockers) || result.blockers.length > 32 || result.blockers.some(x => !x || typeof x.code !== 'string') ||
      !['source_compatible', 'blocked', 'no_source'].includes(result.status)) throw Error('Invalid source admission response');
  return result;
}
// One request per source descriptor. A late reply can never overwrite a newer source.
export function createExpertSourceReadiness({ call, onChange }) {
  let generation = 0, controller = null;
  const cancel = () => { generation++; controller?.abort(); controller = null; };
  return { cancel, async check(source) {
    cancel(); const current = generation; controller = new AbortController();
    onChange({ source, status: 'checking', response: null });
    try {
      const response = validateExpertSourceReadiness(await call('/source-readiness', {
        method: 'POST', body: JSON.stringify({ source }), signal: controller.signal }));
      if (current === generation) onChange({ source, status: 'checked', response });
    } catch {
      if (current === generation) onChange({ source, status: 'error', response: null });
    }
  } };
}
