import { rhythmModelShortName } from './rhythmModelNames.js';

// Presentation only. Decisions, opinions and masses always come from the receipt.
export const EXPERT_HISTORY_PAGE_SIZE = 10;
const finite = value => Number.isFinite(value) ? value : null;
export const expertRowKey = row => `${row?.session_id}:${row?.binding?.window_id}`;
export const expertSourceLabel = row => row?.source_type === 'live' ? 'Dispositivo · Directo' : row?.source_type === 'capture_replay' ? 'Dispositivo · Captura' : `Registro ${row?.record_id ?? 'no disponible'}`;
export const expertShortName = expert => rhythmModelShortName(expert?.id, expert?.label || expert?.id || 'Experto');
export const expertDecisionLabel = row => row?.result?.status === 'available' && ['N', 'AFIB'].includes(row.result.decision)
  ? row.result.decision : row?.result?.status === 'inconclusive' ? 'No concluyente' : 'No disponible';
export function expertPercent(value, digits = 1) {
  if (!Number.isFinite(value)) return '—';
  const percent = value * 100;
  return `${percent !== 0 && Math.abs(percent) < 10 ** -digits ? percent.toLocaleString('es-ES', { notation: 'scientific', maximumFractionDigits: 3 })
    : percent.toLocaleString('es-ES', { maximumFractionDigits: digits })} %`;
}
export function expertInterval(row) {
  const { start_tick: start, end_tick: end } = row?.binding || {};
  if (![start, end].every(Number.isFinite)) return 'Intervalo no disponible';
  const scale = row?.ticks_per_second ?? row?.result?.interval?.ticks_per_second ?? 360;
  const seconds = value => (value / scale).toLocaleString('es-ES', { maximumFractionDigits: 2 });
  return `${seconds(start)}–${seconds(end)} s`;
}
export function expertIsHistorical(row, criterion, visibleSourceRef) {
  return !row || row !== criterion.rows?.at(-1) || row.session_id !== criterion.session?.session_id ||
    !['ACTIVE', 'DRAINING'].includes(criterion.state) ||
    (visibleSourceRef !== undefined && row.binding?.source_ref !== visibleSourceRef);
}
export function expertAction(state) {
  if (state === 'STOPPING') return { label: 'Deteniendo…', name: 'Deteniendo Criterio de expertos', stop: true, disabled: true };
  if (state === 'STOP_UNCONFIRMED') return { label: 'Reintentar parada', name: 'Reintentar parada del Criterio de expertos', stop: true, disabled: false };
  if (['PREPARING', 'STARTING', 'ACTIVE', 'DRAINING'].includes(state)) return { label: 'Detener', name: 'Detener Criterio de expertos', stop: true, disabled: false };
  return { label: 'Iniciar', name: 'Iniciar Criterio de expertos', stop: false, disabled: false };
}
export function expertStatus(criterion, replayStatus) {
  const labels = { IDLE: 'Preparado para iniciar', PREPARING: 'Preparando expertos…', STARTING: 'Iniciando sesión…',
    DRAINING: 'Fin de Replay · finalizando segmentos', FINISHED: 'Replay finalizado', STOPPING: 'Confirmando parada…',
    STOPPED: 'Detenido', INCOMPATIBLE: 'Fuente no compatible', STOP_UNCONFIRMED: 'Parada sin confirmar', ERROR: 'Análisis no disponible' };
  if (criterion.state === 'STOPPED' && replayStatus === 'paused') return 'Análisis detenido · Replay en pausa';
  if (criterion.state !== 'ACTIVE') return labels[criterion.state] || 'Estado no disponible';
  if (criterion.busy) return 'Analizando segmento…';
  return replayStatus === 'playing' ? 'Activo · esperando segmento de 10 s' : 'Sesión activa · pulsa Reproducir';
}
export function expertDiagnostic(message) {
  const text = typeof message === 'string' ? message : '';
  if (/No se ha recibido la identidad de la sesión/i.test(text)) return 'No llegó el identificador de sesión. Comprueba el servicio antes de recargar; su parada no está confirmada.';
  if (/No queda un segmento completo/i.test(text)) return 'No quedan 10 s completos. Retrocede en Replay y vuelve a iniciar.';
  if (/incompleto|calidad insuficiente/i.test(text)) return 'Segmento incompleto o con calidad insuficiente; no se envió a los modelos.';
  if (/límite de cola|queue/i.test(text)) return 'Segmento omitido: se alcanzó el límite de la cola.';
  if (/identidad|identity|policy|configuración fija/i.test(text)) return 'La identidad del segmento o la política no se pudo verificar.';
  if (/tiempo|timeout|timed out/i.test(text)) return 'El servicio no respondió dentro del tiempo permitido.';
  if (/network|fetch|offline|conexión|conectar|ECONN/i.test(text)) return 'No se pudo conectar con el servicio de análisis.';
  if (/checkpoints?|modelos? no|weights|pesos/i.test(text)) return 'Los modelos requeridos no están disponibles.';
  if (/fuente|MLII|biblioteca/i.test(text)) return 'Selecciona MIT-BIH original, canal MLII. El monitor y el ensemble de CNN siguen disponibles.';
  if (/parada|STOP/i.test(text)) return 'El servicio no confirmó la parada; reinténtala antes de iniciar otra sesión.';
  return 'No se obtuvo un resultado verificable. El recibo original conserva el diagnóstico.';
}
export function expertAgreement(result) {
  if (!result) return 'Votos no disponibles';
  if (result.status === 'unavailable' || result.agreement?.unavailable > 0) return 'Falta una respuesta válida';
  const n = result.agreement?.N, afib = result.agreement?.AFIB;
  if (![n, afib].every(Number.isInteger) || n < 0 || afib < 0 || n + afib === 0) return 'Recuento de votos no disponible';
  if (result.status === 'inconclusive') return `Empate ponderado · ${n} N / ${afib} AFIB`;
  if (!['N', 'AFIB'].includes(result.decision)) return 'Decisión no disponible';
  const votes = result.decision === 'AFIB' ? afib : n;
  if (n + afib === 1) return `1 modelo vota ${afib ? 'AFIB' : 'N'}`;
  return `${votes} de ${n + afib} modelos ${votes === 1 ? 'vota' : 'votan'} ${result.decision}`;
}
export function expertMajorityNote(result) {
  if (result?.status !== 'available') return null;
  const { N: n, AFIB: afib } = result.agreement || {};
  if (![n, afib].every(Number.isFinite)) return null;
  if (n === afib) return 'Hay empate en el número de votos. Los pesos distintos permiten una decisión conjunta.';
  if ((n > afib ? 'N' : 'AFIB') !== result.decision) return 'La clase con más votos difiere del resultado porque cada modelo tiene un peso distinto.';
  return null;
}
export function expertHistoryPage(rows, requestedPage = 0) {
  const sorted = [...rows].reverse(); // Receipt acceptance order, latest first; never mix clocks.
  const pages = Math.max(1, Math.ceil(sorted.length / EXPERT_HISTORY_PAGE_SIZE));
  const page = Math.min(Math.max(0, requestedPage), pages - 1);
  return { page, pages, rows: sorted.slice(page * EXPERT_HISTORY_PAGE_SIZE, (page + 1) * EXPERT_HISTORY_PAGE_SIZE) };
}

// Strict field whitelist: never export response objects, sample vectors, raw paths or credentials.
const identifier = value => typeof value === 'string' && value.length <= 1024 &&
  /^[\w.:/|+@=,[\]"-]+$/.test(value) && !/(?:(?:^|["[,])(?:\/|[a-z]:\/)|(?:^|\/)\.\.(?:\/|$)|(?:private|home|tmp|users|artifacts)\/|token|password|credential)/i.test(value) ? value : null;
const hash = value => typeof value === 'string' && /^[a-f\d]{64}$/i.test(value) ? value : null;
const numbers = (object, keys) => Object.fromEntries(keys.map(key => [key, finite(object?.[key])]));
const list = (value, limit) => Array.isArray(value) ? value.slice(0, limit) : [];
export function expertTechnicalExport(row) {
  if (!row) return null;
  const result = row.result, policy = row.policy;
  return { schema: 'expert_criterion_readonly_export/1', historical_receipt: true,
    source: { dataset: ['live','capture_replay'].includes(row.source_type) ? 'Dispositivo ECG' : 'MIT-BIH', source_type: row.source_type ?? 'annotated_reference', record_id: /^\d{3}$/.test(row.record_id || '') ? row.record_id : null,
      channel: identifier(row.binding?.channel_ref) },
    session_id: identifier(row.session_id),
    binding: { ...Object.fromEntries(['window_id', 'execution_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref',
      'window_policy_ref', 'temporal_policy_ref'].map(key => [key, identifier(row.binding?.[key])])),
      ...numbers(row.binding, ['start_tick', 'end_tick']), ticks_per_second: row.ticks_per_second ?? result?.interval?.ticks_per_second ?? 360 },
    policy: { id: identifier(result?.policy_id || policy?.id), sha256: hash(result?.policy_sha256 || policy?.sha256),
      ...numbers(policy, ['context_seconds', 'stride_seconds']),
      weight_fit: { cohort: identifier(policy?.weight_fit?.cohort), independent_test: policy?.weight_fit?.independent_test === true,
        participants: list(policy?.weight_fit?.participants, 48).filter(item => /^\d{3}$/.test(item)) } },
    result: { status: ['available', 'inconclusive', 'unavailable'].includes(result?.status) ? result.status : 'unavailable',
      decision: result?.status === 'available' && ['N', 'AFIB'].includes(result.decision) ? result.decision : null,
      disagreement: result?.disagreement === true, vote_mass: numbers(result?.vote_mass, ['N', 'AFIB']),
      agreement: numbers(result?.agreement, ['N', 'AFIB', 'unavailable']) },
    timings: numbers(result?.timings, ['source_verification_seconds', 'preparation_seconds', 'model_seconds', 'total_seconds', 'total_ms']),
    execution: { kind: ['real', 'artificial', 'archived'].includes(result?.execution?.kind) ? result.execution.kind : null,
      receipt_sha256: hash(result?.execution?.receipt_sha256), operation_id: identifier(result?.execution?.operation_id),
      ...numbers(result?.execution, ['checkpoint_forwards', 'checkpoint_calls_attempted', 'checkpoint_calls_reserved']) },
    experts: list(result?.experts, 16).map(expert => {
      const member = policy?.members?.find(item => item.id === expert.id);
      return { id: identifier(expert.id), family: identifier(expert.family),
        status: ['available', 'unavailable'].includes(expert.status) ? expert.status : null,
        vote: ['N', 'AFIB'].includes(expert.vote) ? expert.vote : null,
        ...numbers(expert, ['weight', 'native_score', 'transformed_score', 'contribution_N', 'contribution_AFIB']),
        native_logits: Array.isArray(expert.native_logits) ? expert.native_logits.slice(0, 2).map(finite) : null,
        checkpoint_sha256s: list(expert.checkpoint_sha256s, 6).map(hash),
        preparation_ref: identifier(expert.preparation_ref), preparation_sha256: hash(expert.preparation_sha256),
        tensor_preparation_ref: identifier(expert.tensor_preparation_ref), tensor_preparation_sha256: hash(expert.tensor_preparation_sha256),
        tensor_sha256: hash(expert.tensor_sha256), model_seconds: finite(expert.timings?.model_seconds),
        members: list(expert.members, 6).map(child => ({ id: identifier(child.id), checkpoint_sha256: hash(child.checkpoint_sha256),
          logits: Array.isArray(child.logits) ? child.logits.slice(0, 2).map(finite) : null,
          scores: Array.isArray(child.scores) ? child.scores.slice(0, 2).map(finite) : null,
          tensor_sha256: hash(child.tensor_sha256), seconds: finite(child.seconds) })),
        native_rule: { threshold: finite(member?.native_rule?.threshold),
          comparison: ['>', '>='].includes(member?.native_rule?.comparison) ? member.native_rule.comparison : null,
          tie: ['N', 'AFIB'].includes(member?.native_rule?.tie) ? member.native_rule.tie : null },
        fit_metrics: numbers(member?.fit_metrics, ['macro_f1', 'sensitivity_AFIB', 'specificity_N', 'precision_AFIB', 'FP', 'FN', 'TP', 'TN', 'n']),
        reliability: finite(member?.reliability) };
    }),
    limitations: [...(['live','capture_replay'].includes(row.source_type) ? ['Política experimental de dispositivo. Pesos ajustados en MIT-BIH; eficacia en dispositivo no evaluada.', 'Referencia clínica independiente: no disponible.'] : []), 'Pesos de influencia, no probabilidades clínicas.', 'Atribución de señal no habilitada; revisión experta pendiente.'] };
}
