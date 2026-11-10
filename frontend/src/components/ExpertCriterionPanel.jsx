import { useState } from 'react';
import { archiveNumber } from '../lib/committeeArchive.js';
import { referenceSummary } from '../lib/mitbihLibrary.js';

const seconds = tick => (tick / 360).toLocaleString('es-ES', { maximumFractionDigits: 2 });
const interval = row => `${seconds(row.binding.start_tick)}–${seconds(row.binding.end_tick)} s`;
const rowKey = row => `${row.session_id}:${row.binding.window_id}`;
const stateLabel = { IDLE: 'Listo para solicitar', PREPARING: 'Preparando', STARTING: 'Iniciando', ACTIVE: 'Activo',
  DRAINING: 'Finalizando', FINISHED: 'Finalizado', STOPPING: 'Deteniendo', STOPPED: 'Detenido',
  INCOMPATIBLE: 'Fuente no compatible', STOP_UNCONFIRMED: 'Parada sin confirmar', ERROR: 'No disponible' };

export function ExpertCriterionPanel({ criterion, onStart, replayStatus }) {
  const [expanded, setExpanded] = useState(false), [selected, setSelected] = useState(null);
  const running = ['PREPARING', 'STARTING', 'ACTIVE', 'DRAINING', 'STOPPING', 'STOP_UNCONFIRMED'].includes(criterion.state);
  const rows = criterion.rows || [], latest = rows.at(-1), row = rows.find(item => rowKey(item) === selected) || latest;
  const historical = row && (row !== latest || row.session_id !== criterion.session?.session_id || !['ACTIVE', 'DRAINING'].includes(criterion.state));
  const result = row?.result;
  const member = expert => row?.policy?.members?.find(item => item.id === expert.id);
  const expertLabel = expert => expert.label || member(expert)?.label || expert.id;
  const reference = row ? referenceSummary(row.reference?.intervals ?? null, row.binding.start_tick, row.binding.end_tick) : null;
  return <section className="expert-criterion" aria-label="Criterio de expertos">
    <div className="expert-criterion-actions">
      <button type="button" className="tool-button expert-criterion-start" aria-expanded={expanded}
        aria-controls="expert-criterion-content" onClick={() => { setExpanded(true); setSelected(null); if (!running) void onStart(); }}>Criterio de expertos</button>
      {running && <button type="button" className="tool-button session-stop" disabled={criterion.state === 'STOPPING'}
        onClick={() => void criterion.stop('stop')}>{criterion.state === 'STOP_UNCONFIRMED' ? 'Reintentar parada' : 'Detener criterio'}</button>}
    </div>
    {criterion.state !== 'IDLE' && <span className="expert-criterion-status" role="status">{stateLabel[criterion.state]}{criterion.queued ? ` · ${criterion.queued} en espera` : ''}</span>}
    {expanded && <div id="expert-criterion-content" className="expert-criterion-content">
      <p className="expert-criterion-message" role={['ERROR', 'STOP_UNCONFIRMED'].includes(criterion.state) ? 'alert' : undefined}>{criterion.message}</p>
      {criterion.state === 'ACTIVE' && replayStatus !== 'playing' && <p>Reproduce el ECG para reunir un segmento completo.</p>}
      <p className="expert-criterion-caption">Segmentos de 10 s · análisis cada 10 s</p>
      {row && <article className={`expert-decision expert-decision-${result?.decision === 'AFIB' ? 'afib' : 'neutral'}`}>
        <span className="expert-criterion-caption">{historical ? 'Decisión anterior · historial' : 'Último segmento analizado'}</span>
        <h3>Registro {row.record_id} · {interval(row)}</h3>
        <strong className="expert-decision-label">{result?.status === 'available' ? result.decision : result?.status === 'inconclusive' ? 'No concluyente' : 'No disponible'}</strong>
        {row.error && <p>{row.error}</p>}
        {result && <>
          <p>{result.disagreement ? 'Los expertos discrepan.' : result.status === 'available' ? 'Los expertos coinciden.' : 'No hay una decisión binaria válida.'}</p>
          <ul className="expert-opinions" aria-label="Opiniones individuales">
            {result.experts.map(expert => <li key={expert.id}>
              <span>{expertLabel(expert)}</span><strong>{expert.vote || 'No disponible'}</strong>
            </li>)}
          </ul>
          <details className="expert-explanation"><summary>¿Cómo se llegó a esta decisión?</summary>
            <p>Opiniones sin ponderar: {result.agreement?.N ?? '—'} N · {result.agreement?.AFIB ?? '—'} AFIB.
              {' '}Cada voto tiene el peso fijado antes de esta ejecución.</p>
            <dl className="expert-masses"><div><dt>Peso a favor de N</dt><dd>{archiveNumber(result.vote_mass?.N)}</dd></div>
              <div><dt>Peso a favor de AFIB</dt><dd>{archiveNumber(result.vote_mass?.AFIB)}</dd></div></dl>
            <p>Los pesos son influencia en la decisión; no representan una probabilidad clínica.</p>
            <p>Cada masa suma los pesos de quienes votaron esa clase. {typeof result.rule === 'string' ? result.rule : 'La decisión aplica la regla registrada, sin modificar votos ni redistribuir pesos.'}</p>
            <ol className="expert-breakdown">{result.experts.map(expert => <li key={expert.id}>
              <strong>{expertLabel(expert)}</strong><span>{expert.family}</span>
              <p>Voto: {expert.vote || 'no disponible'} · peso: <span title={String(expert.weight)}>{archiveNumber(expert.weight)}</span>.</p>
              <p>Score original: <span title={String(expert.native_score)}>{archiveNumber(expert.native_score)}</span>.
                {expert.transformed_score != null && <> Score transformado: {archiveNumber(expert.transformed_score)}.</>}</p>
              {Number.isFinite(member(expert)?.native_rule?.threshold) && <p>Regla del experto: AFIB si el score supera {archiveNumber(member(expert).native_rule.threshold)}; en caso contrario, N.</p>}
              {Array.isArray(expert.native_logits) && <p>Salidas originales: N {archiveNumber(expert.native_logits[0])} · AFIB {archiveNumber(expert.native_logits[1])}. Se elige la mayor; empate: N.</p>}
              <p>Aporte a N: {archiveNumber(expert.contribution_N)} · a AFIB: {archiveNumber(expert.contribution_AFIB)}.</p>
              {expert.weight === 0 && <p>Su opinión es descriptiva; su peso cero no influye en la decisión.</p>}
              <p>Explicación de la señal no disponible para este modelo.</p>
            </li>)}</ol>
            <p>{typeof result.explanation?.mathematical === 'string' ? result.explanation.mathematical : 'La decisión procede de sumar los pesos de los votos de cada clase, según la regla registrada.'}</p>
            <details><summary>Regla y procedencia de los pesos</summary>
              {typeof row.policy?.weight_basis === 'string' && <p>{row.policy.weight_basis}.</p>}
              {row.policy?.weight_fit && <p>Ajuste de los pesos: {row.policy.weight_fit.participants?.join(', ') || 'véase el registro técnico'}. Las métricas de ajuste no son una evaluación independiente.</p>}
              {(row.policy?.members || []).filter(item => item.fit_metrics).map(item => <div key={item.id} className="expert-weight-evidence">
                <strong>{item.label || item.id}</strong>
                <p>Macro-F1: {archiveNumber(item.fit_metrics.macro_f1)} · sensibilidad AFIB: {archiveNumber(item.fit_metrics.sensitivity_AFIB)}.</p>
                <p>Fiabilidad: {archiveNumber(item.reliability)} · peso normalizado: {archiveNumber(item.weight)}.</p>
              </div>)}
              <pre>{JSON.stringify({ rule: result.rule, weight_basis: row.policy?.weight_basis, members: row.policy?.members }, null, 2)}</pre>
            </details>
            <p>Revisión sanitaria pendiente. Carlos no ha revisado este resultado.</p>
          </details>
          <details className="expert-reference"><summary>Referencia anotada · independiente del modelo</summary>
            <p>{reference?.label || 'Sin referencia anotada disponible'}.</p>
            <p>Las anotaciones no se envían al criterio ni determinan sus votos.</p>
          </details>
          <details className="expert-receipt"><summary>Identidad y tiempos de ejecución</summary>
            <p>Resultado del servicio de inferencia · recibo {result.execution?.receipt_ref || 'no disponible'}.</p>
            <pre>{JSON.stringify({ binding: row.binding, session_id: row.session_id, policy_id: result.policy_id,
              policy_sha256: result.policy_sha256, execution: result.execution, timings: result.timings }, null, 2)}</pre>
          </details>
        </>}
      </article>}
      {rows.length > 0 && <details className="expert-history"><summary>Historial del criterio ({rows.length})</summary>
        <p>Consultar una decisión conservada no ejecuta modelos.</p>
        <ol>{rows.map(item => <li key={rowKey(item)}><button type="button" className="tool-button"
          onClick={() => setSelected(rowKey(item))}>
          Registro {item.record_id} · {interval(item)} · {item.result?.decision || 'No disponible'}</button></li>)}</ol>
      </details>}
      <button type="button" className="tool-button expert-hide" onClick={() => setExpanded(false)}>Ocultar detalle</button>
    </div>}
  </section>;
}
