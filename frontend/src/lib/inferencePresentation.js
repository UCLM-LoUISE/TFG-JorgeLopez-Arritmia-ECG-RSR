import { temporalPolicy } from './v3TemporalPolicy.js';
import { sha256Hex } from "./analyticalIdentity.js";
import { recognizedExampleSources } from "./inferenceClient.js";
import { OWN_V3_ID, OWN_V3_LABEL } from './ownV3Contract.js';

// A display projection only. Never changes envelopes, permission decisions,
// sample arrays, bindings, ordering or the bounded history owned by the client.
const CLASSES = { N: "N · clase de ritmo normal", AFIB: "AFIB · fibrilación auricular" };
const REASONS = {
  warming_up: "Acumulando muestras para completar un intervalo",
  insufficient_data: "Intervalo incompleto",
  gap: "Intervalo no clasificable: faltan datos",
  invalid_data: "No se puede verificar el tiempo original o la validez de los datos",
  incompatible_input: "Clasificación no habilitada para este perfil",
  source_changed: "La fuente ha cambiado", reset: "Reproducción reiniciada",
  inference_error: "No se pudo obtener el resultado"
};
const DETAILS = {
  model_not_authorized: "No realizado; modelo pendiente de habilitación",
  source_not_authorized: "Análisis no realizado; esta fuente no tiene permiso de análisis",
  queue_full: "Cola llena: este intervalo no se ha procesado",
  timeout: "Tiempo de respuesta agotado",
  response_identity_mismatch: "Respuesta descartada: no corresponde a este intervalo",
  response_mismatch: "Respuesta descartada: no corresponde a este intervalo",
  backend_unavailable: "No se puede conectar con el servicio de análisis",
  service_unavailable: "Servicio de análisis no disponible",
  adc_profile_not_authorized: "Clasificación no habilitada para estas capturas",
  profile_not_authorized: "Clasificación no habilitada para este perfil",
  network_error: "Conexión con el servicio interrumpida",
  context_limit: "Límite de contextos alcanzado; intervalo no procesado",
  service_error: "El servicio no pudo completar el análisis",
  own_explicit_load_required: "Carga el modelo seleccionado desde Configurar análisis antes de reproducir",
  OWN_V2_BUDGET_EXHAUSTED: "Cupo v2 agotado para este servicio; no se ejecuta otra inferencia",
  OWN_V2_BUDGET_BUSY: "Operación v2 reservada o interrumpida; no se inicia otra",
  OWN_V2_BUDGET_MISSING: "Registro de presupuesto v2 ausente; inferencia bloqueada",
  OWN_V2_BUDGET_INVALID: "Integridad del presupuesto v2 no acreditada; inferencia bloqueada",
  adc_saturated: "Intervalo no analizable: saturación del ADC",
  adc_out_of_range: "Intervalo no analizable: valores fuera del rango ADC declarado",
  near_constant: "Intervalo no analizable: variación de señal insuficiente",
  left_context_missing: "Calentamiento: falta la observación anterior al inicio del intervalo",
  right_edge_unsupported: "Intervalo no analizable: soporte insuficiente en el extremo final"
};
const validScale = value => Number.isFinite(value) && value > 0;
const validTick = value => Number.isSafeInteger(value) && value >= 0;
const seconds = value => value.toLocaleString("es-ES", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const hasText = value => typeof value === "string" && value.length > 0;
const fingerprint = value => hasText(value) ? `sha256:${sha256Hex(value)}` : null;
const safeToken = value => typeof value === "string" && /^[a-zA-Z0-9_.:-]{1,100}$/.test(value) ? value : null;
const sourceCache = new WeakMap();
function exampleSources(example) {
  if (!example || typeof example !== "object") return new Set();
  // Replay redraws must not hash the same complete artificial CSV every frame.
  // This cache serves display only; the client's/server's guards stay separate.
  const identity = example.kind === "capture" ? example.csv : Array.isArray(example.fragments)
    ? JSON.stringify(example.fragments.map(item => item?.signal?.identity?.source_id)) : null;
  const previous = sourceCache.get(example);
  if (previous && previous.identity === identity && previous.kind === example.kind &&
      previous.artificial === example.manifest?.artificial && previous.clinical === example.manifest?.clinical_data) return previous.sources;
  const sources = recognizedExampleSources(example);
  sourceCache.set(example, { identity, kind: example.kind, artificial: example.manifest?.artificial,
    clinical: example.manifest?.clinical_data, sources });
  return sources;
}

export function formatOriginalInterval(window) {
  if (!validTick(window?.start_tick) || !validTick(window?.end_tick) ||
      window.end_tick <= window.start_tick || !validScale(window.ticks_per_second)) return "Tiempo original no verificable";
  return `${seconds(window.start_tick / window.ticks_per_second)}–${seconds(window.end_tick / window.ticks_per_second)} s`;
}

export function servicePresentation(serviceState) {
  const state = serviceState?.status;
  if (state === "loading") return { key: "loading", label: "Comprobando disponibilidad…", retry: false };
  if (state === "ready") return { key: "ready", label: "Servicio de análisis disponible", retry: false };
  if (["backend_unavailable", "network_error", "timeout"].includes(state)) {
    return { key: "disconnected", label: "No se puede conectar con el servicio de análisis", retry: true };
  }
  if (!state) return { key: "unchecked", label: "Disponibilidad sin comprobar", retry: true };
  return { key: "error", label: "El servicio de análisis no responde correctamente", retry: true };
}

export function modelPresentation(model) {
  const permission = model?.authorized === true ? "enabled" : model?.authorized === false ? "blocked" : "unchecked";
  const kind = model?.kind === "fixture" ? "simulator" : ["real", "fixture_fcn", "own_experimental"].includes(model?.kind) ? "model" : "unknown";
  const knownName = { "fixture-v1": "Simulador de integración", "fcn-wang-seed42": "FCN-Wang",
    "own-nafib-multiscale-v1": "CNN 1D multiescala · v1",
    "own-nafib-multiscale-v2": "CNN 1D multiescala · v2", [OWN_V3_ID]: OWN_V3_LABEL }[model?.id];
  const name = knownName || (kind === "simulator" ? "Simulador de integración" : model?.label || "Análisis sin identificar");
  return { kind, permission, name, permissionLabel: DETAILS[model?.state] || { enabled: "Habilitado", blocked: "Pendiente de habilitación", unchecked: "Permiso sin comprobar" }[permission] };
}

export function ownBudgetPresentation(model) {
  const budget=model?.budget;
  if(!budget)return model?.state?.startsWith('OWN_V2_BUDGET_') ? DETAILS[model.state] || 'Presupuesto v2 bloqueado' : null;
  const stage={validation_service:'validación del servicio',archived_device:'capturas archivadas',browser:'comprobación en navegador'}[budget.stage] || 'servicio';
  const balance=`Último saldo confirmado. Cupo de ${stage}: ${budget.consumed}/${budget.limit} operaciones consumidas; ${budget.remaining} disponibles.`;
  return balance + (budget.scope==='normal_service_conservative'&&model.state==='OWN_V2_BUDGET_EXHAUSTED'
    ? ' Esta aplicación no utiliza los cupos reservados para otras comprobaciones.' : '');
}

export function sourcePresentation({ mode, referenceProfile, example, replayState, sampleCount, analyticalState } = {}) {
  const recognized = exampleSources(example);
  const artificial = recognized.size > 0;
  const loaded = mode === "live" ? sampleCount > 0 || analyticalState?.total_samples_received > 0 : replayState?.loadedCount > 0;
  if (!loaded) return { key: "none", artificial: false, loaded: false, label: mode === "live" ? "Dispositivo · esperando señal" : "Ninguna fuente seleccionada" };
  if (artificial) return { key: "artificial", artificial: true, loaded: true, label: referenceProfile ? "Referencia de prueba · datos artificiales" : "Captura de prueba · datos artificiales" };
  return { key: referenceProfile ? "reference" : "capture", artificial: false, loaded: true,
    label: referenceProfile ? "Referencia autorizada" : mode === "live" ? "Señal experimental del dispositivo" : "Captura experimental" };
}

export function analysisPresentation(context) {
  const { inference, mode, analyticalState, example, referenceProfile, replayState } = context;
  const service = servicePresentation(inference?.serviceState);
  const models = inference?.serviceState?.capabilities?.models || [];
  // A known selection can still be named when capabilities are unavailable;
  // no authorization is inferred from that display name or model ID.
  const selected = models.find(model => model.id === inference?.modelId) ?? { id: inference?.modelId };
  const model = modelPresentation(selected);
  const source = sourcePresentation(context);
  const state = inference?.state || {};
  const segmentSeconds = selected.id === OWN_V3_ID ? temporalPolicy(state.v3Session?.session?.scope?.temporal_policy_ref ?? inference?.temporalPolicyRef)?.context_seconds ?? 10 : 10;
  let note;
  if (service.key === "loading") note = "La consulta comprueba el servicio; todavía no confirma permisos de análisis.";
  else if (source.artificial && model.kind === "model" && model.permission === "blocked") note = "Datos de ejemplo · modelo real no habilitado. La señal se puede reproducir; no hay un resultado del modelo.";
  else if (source.artificial && model.kind === "simulator" && model.permission === "enabled" && referenceProfile) note = "Prueba de integración: resultados A/B técnicos, sin clasificación clínica.";
  else if (selected.kind === 'own_experimental') note = `Clasificación experimental N/AFIB por segmentos de ${segmentSeconds} s. N no descarta otras alteraciones. La eficacia sobre el dispositivo no está evaluada con etiquetas independientes.`;
  else if (source.loaded && !referenceProfile) note = "Clasificación no habilitada para estas capturas. Puedes visualizar la señal original.";
  else if (model.permission === "blocked") note = "El análisis seleccionado está pendiente de habilitación.";
  else if (source.loaded && model.kind === "simulator") note = "El simulador solo admite ejemplos artificiales registrados.";
  else note = "La disponibilidad del servicio no acredita permisos ni compatibilidad de una fuente.";
  let interval;
  if (mode === "replay" && (replayState?.status === "error" || replayState?.error)) interval = "No se pudo preparar la captura o referencia. Revisa el error de carga.";
  else if (analyticalState?.reason_code === "invalid_data") interval = REASONS.invalid_data;
  else if (analyticalState?.reason_code === "gap") interval = REASONS.gap;
  else if (mode === "replay" && (replayState?.loading || replayState?.status === "loading")) interval = "Preparando captura o referencia";
  else if (state.pending > 0 || state.inFlight > 0) interval = "Esperando el resultado de un intervalo disponible";
  else if (!source.loaded) interval = mode === "live" ? "Esperando señal del dispositivo" : "Selecciona una captura o una referencia. Usa «Registros reales de desarrollo», «Probar con datos de ejemplo», «Seleccionar CSV» o «Capturas».";
  else if (mode === "replay" && replayState?.status === "finished") interval = replayState.endReason === 'demo_range'
    ? 'Demostración finalizada; el registro original continúa'
    : replayState.fragmentLimited
    ? "Fragmento autorizado finalizado; el registro original continúa"
    : analyticalState?.last_window?.reason_code === "insufficient_data"
      ? "Reproducción finalizada. El intervalo final está incompleto" : "Reproducción finalizada";
  else if (mode === "replay" && replayState?.status === "paused") interval = !state.results?.length || analyticalState?.pending_sample_count > 0
    ? "Reproducción pausada. Intervalo todavía incompleto" : "Reproducción pausada";
  else if (analyticalState?.reason_code === "insufficient_data") interval = REASONS.insufficient_data;
  else if (mode === "replay" && replayState?.status === "ready") interval = `${referenceProfile ? "Referencia" : "Captura"} preparada. Pulsa Reproducir`;
  else if (state.results?.length) interval = "Intervalos recibidos; consulta su resultado y disponibilidad";
  else if (mode === "replay" && replayState?.status === "playing") interval = `Reuniendo muestras para el primer intervalo de ${segmentSeconds} s`;
  else if (mode === "live") interval = `Reuniendo muestras para un intervalo de ${segmentSeconds} s`;
  else interval = "Reproducción pendiente de iniciar";
  const fixture = models.find(item => item.kind === "fixture" && item.authorized === true);
  const canUseSimulator = service.key === "ready" && source.artificial && referenceProfile &&
    example?.kind === "reference" && fixture && fixture.id !== inference.modelId;
  return { service, source, model, interval, note, simulatorId: canUseSimulator ? fixture.id : null };
}

export function expectedPresentation(expected, artificial) {
  if (expected?.expected_label != null) {
    const label = expected.expected_label;
    return { label: artificial ? "Referencia de prueba" : "Referencia anotada",
      text: artificial ? `${label} — etiqueta ficticia` : label === "N" ? "N · ritmo normal anotado" : CLASSES[label] || "Clase de referencia fuera del alcance N/AFIB" };
  }
  const absent = {
    no_reference: "Sin anotación de referencia",
    incomplete_reference: "Anotación incompleta para este intervalo",
    incomplete_or_overlapping_reference: "Anotación incompleta o con solapamientos",
    transition_or_outside_target: "Sin una única clase N/AFIB de referencia",
    reference_transition: "Transición de ritmo dentro del intervalo",
    reference_unknown: "Ritmo de referencia desconocido",
    outside_target: "Ritmo anotado fuera de las clases N/AFIB",
    reference_identity_mismatch: "Referencia descartada: identidad incompatible"
  };
  return { label: artificial ? "Referencia de prueba" : "Referencia anotada", text: absent[expected?.reason] || "Sin anotación de referencia" };
}

export function originalEofNote(window, analyticalState) {
  const state = analyticalState;
  if (state?.end_of_source !== true || !validScale(window?.ticks_per_second) ||
      !validTick(state.data_complete_until_tick) || !validTick(window.start_tick) || !validTick(window.end_tick) ||
      !["source_ref", "signal_epoch_id", "clock_id"].every(key => hasText(window[key]) && window[key] === state[key]) ||
      !hasText(window.execution_id) || window.execution_id !== state.execution_id ||
      state.window_policy?.ticks_per_second !== window.ticks_per_second ||
      state.data_complete_until_tick < window.start_tick || state.data_complete_until_tick >= window.end_tick) return null;
  return `El registro termina a ${seconds(state.data_complete_until_tick / window.ticks_per_second)} s`;
}

export function intervalPresentation(entry, { example, analyticalState, models = [] } = {}) {
  const window = entry.window || {}, result = entry.result || {};
  const model = models.find(item => item.id === entry.model_id);
  const artificial = exampleSources(example).has(window.source_ref);
  const expected = expectedPresentation(entry.expected, artificial);
  const validTime = formatOriginalInterval(window) !== "Tiempo original no verificable";
  const fixtureOutput = result.status === "available" && model?.kind === "fixture" &&
    ["FIXTURE_A", "FIXTURE_B"].includes(result.technical_label);
  const realOutput = result.status === "available" && ["real", "fixture_fcn", "own_experimental"].includes(model?.kind) && CLASSES[result.predicted_class];
  let heading = fixtureOutput ? "Resultado de prueba" : realOutput ? "Resultado experimental" : "Sin clasificación";
  if (realOutput && model?.kind === "fixture_fcn") heading = "Resultado con pesos fabricados";
  if (realOutput && result.detail_code === "conserved_comparison_result") heading = "Resultado conservado de la comprobación";
  let output = fixtureOutput ? `Resultado de prueba ${result.technical_label === "FIXTURE_A" ? "A" : "B"}` :
    realOutput || DETAILS[result.detail_code] || REASONS[result.reason_code] || "Resultado no disponible";
  if (result.reason_code === "insufficient_data") { heading = "Intervalo incompleto"; output = REASONS.insufficient_data; }
  if (result.reason_code === "gap") { heading = "Intervalo no clasificable"; output = REASONS.gap; }
  if (!validTime) { heading = "Tiempo no verificable"; output = "No se puede verificar el tiempo original"; }
  if (realOutput && model?.kind === "fixture_fcn") output = `${result.predicted_class} · salida artificial, sin interpretación clínica`;
  const eof = result.reason_code === "insufficient_data" ? originalEofNote(window, analyticalState) : null;
  return { interval: formatOriginalInterval(window), heading, output, expected, eof,
    outputLabel: fixtureOutput ? "Salida del simulador" : realOutput ? "Resultado del modelo" : "Disponibilidad",
    modelName: modelPresentation(model).name, kind: fixtureOutput ? "technical" : realOutput ? "experimental" : "unavailable" };
}

// Explicit, bounded export schema: identities are fingerprints, not potentially
// personal IDs or canonical serializations. No spread of envelopes or signals.
export function technicalMetadata(inference, analyticalState) {
  const entry = inference?.state?.results?.at(-1), window = entry?.window;
  const model = inference?.serviceState?.capabilities?.models?.find(item => item.id === inference?.modelId);
  const rows = [
    ["service_status", "Servicio", safeToken(inference?.serviceState?.status)],
    ["model_id", "Análisis", safeToken(model?.id)], ["model_version", "Versión", safeToken(model?.version)],
    ["model_permission", "Permiso del análisis", modelPresentation(model).permissionLabel],
    ["model_hash", "SHA-256 del modelo", /^[a-f0-9]{64}$/.test(model?.hash || "") ? model.hash : null],
    ["decision_policy_id", "Política de decisión", safeToken(entry?.decision_policy_id ?? model?.decision_policy_id)],
    ["decision_policy_sha256", "SHA-256 de política de decisión", /^[a-f0-9]{64}$/.test((entry?.decision_policy_sha256 ?? model?.decision_policy_sha256) || "") ? (entry?.decision_policy_sha256 ?? model?.decision_policy_sha256) : null],
    ["service_revision_fingerprint", "Huella de revisión del servicio", fingerprint(entry?.service_revision ?? model?.service_revision)],
    ["source_fingerprint", "Huella de fuente", fingerprint(window?.source_ref ?? analyticalState?.source_ref)],
    ["epoch_fingerprint", "Huella de época", fingerprint(window?.signal_epoch_id ?? analyticalState?.signal_epoch_id)],
    ["clock_fingerprint", "Huella de reloj", fingerprint(window?.clock_id ?? analyticalState?.clock_id)],
    ["execution_fingerprint", "Huella de ejecución", fingerprint(window?.execution_id ?? analyticalState?.execution_id)],
    ["window_fingerprint", "Huella de intervalo", fingerprint(window?.window_id)],
    ["interval", "Soporte original", window ? formatOriginalInterval(window) : null],
    ["reason_code", "Motivo del resultado", safeToken(entry?.result?.reason_code)],
    ["detail_code", "Detalle del resultado", safeToken(entry?.result?.detail_code)],
    ["technical_label", "Código de prueba", ["FIXTURE_A", "FIXTURE_B"].includes(entry?.result?.technical_label) ? entry.result.technical_label : null],
    ["window_policy_fingerprint", "Huella de política materializada", fingerprint(window?.window_policy_ref)],
    ["temporal_policy_fingerprint", "Huella de política temporal", fingerprint(window?.temporal_policy_ref)]
  ];
  for (const [key, label] of [["generation", "Generación"], ["inFlight", "En curso"], ["pending", "En cola"], ["dropped", "Descartados por saturación"], ["discardedHistory", "Retirados del historial"]]) {
    const value = inference?.state?.[key];
    rows.push([key, label, Number.isSafeInteger(value) && value >= 0 ? value : null]);
  }
  return rows.map(([key, label, value]) => ({ key, label, value }));
}

export function technicalClipboardText(rows) {
  // Callers cannot append arbitrary fields to this export: whitelist again at
  // the final boundary. Limit both values and the complete explicit copy.
  const allowed = new Set(technicalMetadata(null, null).map(row => row.key));
  const safeRows = rows.filter(row => allowed.has(row.key) &&
    (typeof row.value === "number" && Number.isSafeInteger(row.value) && row.value >= 0 ||
      typeof row.value === "string" && row.value.length <= 120 && !/[\r\n\\/]/.test(row.value)));
  return ["Ficha técnica de intervalos · metadata sin señales", ...safeRows.map(row => `${row.key}: ${row.value}`)].join("\n").slice(0, 4096);
}
