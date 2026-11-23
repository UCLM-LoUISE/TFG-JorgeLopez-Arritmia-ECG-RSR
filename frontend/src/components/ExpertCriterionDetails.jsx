import { useState } from 'react';
import { archiveExpertName, archiveNumber } from '../lib/committeeArchive.js';
import { rhythmModelName } from '../lib/rhythmModelNames.js';
import { referenceSummary } from '../lib/mitbihLibrary.js';
import { expertAgreement, expertDecisionLabel, expertDiagnostic, expertInterval, expertMajorityNote, expertPercent, expertShortName, expertSourceLabel, expertTechnicalExport } from '../lib/expertCriterionPresentation.js';

function IdentityField({ label, value }) {
  const [copied, setCopied] = useState('');
  const display = value || 'No disponible';
  return <div className="expert-identity-field"><dt>{label}</dt><dd>
    <code title={display}>{value && value.length > 46 ? `${value.slice(0, 22)}…${value.slice(-12)}` : display}</code>
    {value && <button type="button" className="tool-button" aria-label={`Copiar ${label}`} onClick={async () => {
      try { await navigator.clipboard.writeText(value); setCopied('Copiado'); } catch { setCopied('No se pudo copiar'); }
    }}>Copiar</button>}<span role="status">{copied}</span>
  </dd></div>;
}

export function ExpertTechnicalDetails({ row }) {
  if (!row) return <p>Aún no hay un recibo de análisis. La información técnica aparecerá al recibir un resultado.</p>;
  const data = expertTechnicalExport(row);
  function download() {
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
    const link = document.createElement('a'); link.href = url; link.download = `criterio-expertos-${data.source.record_id || 'recibo'}.json`;
    link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const checkpoints = data.experts.reduce((count, expert) => count + expert.checkpoint_sha256s.filter(Boolean).length, 0);
  return <section className="expert-technical-details" aria-label="Información técnica del criterio">
    <p><strong>Recibo conservado</strong> · {expertSourceLabel(row)} · {expertInterval(row)}.</p>
    {row.error && <p>{expertDiagnostic(row.error)}</p>}
    <dl className="expert-detail-grid">
      <div><dt>Origen</dt><dd>{data.source.dataset} · {data.source.channel || 'canal no disponible'}</dd></div>
      <div><dt>Resultado</dt><dd>{expertDecisionLabel(row)}</dd></div>
      <div><dt>Participación</dt><dd>{data.experts.length} bloques{checkpoints > 0 ? ` / ${checkpoints} checkpoints` : ''}</dd></div>
      <div><dt>Cálculo medido</dt><dd>{archiveNumber(data.timings.total_seconds)} s</dd></div>
      <div><dt>Tiempo de las redes</dt><dd>{archiveNumber(data.timings.model_seconds)} s</dd></div>
      <div><dt>Política temporal</dt><dd>{data.policy.context_seconds ?? '—'} s de ECG · cada {data.policy.stride_seconds ?? '—'} s</dd></div>
    </dl>
    <p className="expert-detail-note">El tiempo de cálculo no incluye la adquisición de los diez segundos de ECG ni la presentación en pantalla.</p>
    <details><summary>Identificadores, preparación y verificación</summary>
      <dl className="expert-identities">
        <IdentityField label="Versión del criterio" value={data.policy.id} />
        <IdentityField label="Hash de política" value={data.policy.sha256} />
        <IdentityField label="Sesión" value={data.session_id} />
        <IdentityField label="Ventana" value={data.binding.window_id} />
        <IdentityField label="Ejecución" value={data.binding.execution_id} />
        <IdentityField label="Fuente" value={data.binding.source_ref} />
        <IdentityField label="Reloj" value={data.binding.clock_id} />
        <IdentityField label="Política temporal" value={data.binding.temporal_policy_ref} />
        <IdentityField label="Hash de recibo" value={data.execution.receipt_sha256} />
      </dl>
      {data.experts.map(expert => <details key={expert.id}><summary>{rhythmModelName(expert.id)} · preparación y checkpoints</summary>
        <dl className="expert-identities">
          <IdentityField label="Identificador del modelo" value={expert.id} />
          <IdentityField label="Preparación" value={expert.preparation_ref} />
          <IdentityField label="Hash de preparación" value={expert.preparation_sha256} />
          <IdentityField label="Preparación del tensor" value={expert.tensor_preparation_ref} />
          <IdentityField label="Hash de preparación del tensor" value={expert.tensor_preparation_sha256} />
          <IdentityField label="Hash del tensor" value={expert.tensor_sha256} />
          {expert.checkpoint_sha256s.map((value, index) => <IdentityField key={index} label={`Checkpoint ${index + 1}`} value={value} />)}
        </dl>
        {expert.members.map(child => <p key={child.id}>{archiveExpertName(child.id)} · salida N {archiveNumber(child.logits?.[0])} · salida AFIB {archiveNumber(child.logits?.[1])} · score AFIB {archiveNumber(child.scores?.[1])} · {archiveNumber(child.seconds)} s.</p>)}
      </details>)}
    </details>
    <button type="button" className="tool-button" onClick={download}>Exportar información técnica</button>
    <p className="expert-detail-note">Exportación acotada de metadatos y resultados. No incluye señales, rutas privadas ni credenciales; los recibos originales se conservan.</p>
  </section>;
}

export function ExpertDecisionExplanation({ row, selectedExpert, onSelectExpert, onTechnical }) {
  const result = row?.result;
  if (!row) return null;
  const experts = result?.experts || [], expert = experts.find(item => item.id === selectedExpert) || experts[0];
  const member = row.policy?.members?.find(item => item.id === expert?.id);
  const reference = referenceSummary(row.reference?.intervals ?? null, row.binding.start_tick, row.binding.end_tick);
  const majorityNote = expertMajorityNote(result);
  return <div className="expert-explanation-content">
    <p className="expert-detail-context">{expertSourceLabel(row)} · {expertInterval(row)} · recibo conservado</p>
    <div className="expert-explanation-summary">
      <strong className="expert-explanation-outcome">{expertDecisionLabel(row)}</strong>
      <div className="expert-explanation-summary-body">
      <p>{expertAgreement(result)}</p>
      {result?.status === 'available' ? <p>{result.decision} acumuló más peso: <strong>{expertPercent(result.vote_mass?.[result.decision], 2)}</strong> frente a {expertPercent(result.vote_mass?.[result.decision === 'N' ? 'AFIB' : 'N'], 2)}.</p>
        : <p>{result?.status === 'inconclusive' ? 'Los pesos quedaron empatados; no se asigna una clase.' : 'Falta una respuesta válida. No se asigna N ni se redistribuyen los pesos.'}</p>}
      <p>Apoyo ponderado: <strong>N {expertPercent(result?.vote_mass?.N, 2)} · AFIB {expertPercent(result?.vote_mass?.AFIB, 2)}</strong></p>
      {majorityNote && <p>{majorityNote}</p>}
      </div>
    </div>
    <p>Los pesos representan influencia matemática, <strong>no probabilidades clínicas</strong>.</p>
    {['live','capture_replay'].includes(row.source_type) && <p>Dominio experimental de dispositivo. Se conservan pesos ajustados sobre MIT-BIH; su eficacia y optimalidad en este dispositivo no se han evaluado.</p>}
    <div className="expert-contributions" role="group" aria-label="Contribuciones registradas">
      {experts.map(item => <button className={`expert-contribution${item.id === expert?.id ? ' selected' : ''}`} type="button"
        key={item.id} aria-pressed={item.id === expert?.id} onClick={() => onSelectExpert(item.id)}>
        <strong>{expertShortName(item)}</strong><span>{item.vote || 'No disponible'}</span>
        <span>{expertPercent(item.weight, 2)} de peso</span>
      </button>)}
    </div>
    {expert && <section className="expert-individual" aria-label={`Detalle de ${expertShortName(expert)}`}>
      <h3>{rhythmModelName(expert.id, expert.label || member?.label || expert.id)} · {expert.vote || 'No disponible'}</h3>
      <dl className="expert-detail-grid expert-individual-metrics">
        <div><dt>Score AFIB original</dt><dd title={String(expert.native_score)}>{archiveNumber(expert.native_score)}</dd></div>
        <div><dt>Peso fijo</dt><dd title={String(expert.weight)}>{expertPercent(expert.weight, 4)}</dd></div>
        <div><dt>Aportación a N</dt><dd>{expertPercent(expert.contribution_N, 4)}</dd></div>
        <div><dt>Aportación a AFIB</dt><dd>{expertPercent(expert.contribution_AFIB, 4)}</dd></div>
      </dl>
      {Number.isFinite(member?.native_rule?.threshold) ? <p>Regla: AFIB si el score supera <strong title={String(member.native_rule.threshold)}>{archiveNumber(member.native_rule.threshold)}</strong>. En caso contrario, N.{expert.id === 'V3' && ' El ensemble utiliza la media de las puntuaciones AFIB de sus tres redes.'}</p>
        : Array.isArray(expert.native_logits) ? <p>Regla: gana la salida mayor. Salida N: <strong>{archiveNumber(expert.native_logits[0])}</strong>; salida AFIB: <strong>{archiveNumber(expert.native_logits[1])}</strong>. Empate: N.</p>
          : <p>La regla individual no está disponible en este recibo.</p>}
      {expert.weight === 0 && <p>Su peso cero no influye en la decisión conjunta.</p>}
      <details><summary>Cómo se justificó su peso</summary>
        <p>Fiabilidad = macro-F1 × sensibilidad AFIB. Las fiabilidades se normalizaron para obtener pesos fijos antes de esta ejecución.</p>
        {member?.fit_metrics ? <dl className="expert-detail-grid">
          <div><dt>Macro-F1 de ajuste</dt><dd>{archiveNumber(member.fit_metrics.macro_f1)}</dd></div>
          <div><dt>Sensibilidad AFIB de ajuste</dt><dd>{archiveNumber(member.fit_metrics.sensitivity_AFIB)}</dd></div>
          <div><dt>Fiabilidad</dt><dd>{archiveNumber(member.reliability)}</dd></div>
          <div><dt>Ventanas de ajuste</dt><dd>{member.fit_metrics.n ?? 'No disponible'}</dd></div>
        </dl> : <p>Métricas de ajuste no disponibles en este recibo.</p>}
        <p className="expert-detail-note">Ajuste {row.policy?.weight_fit?.cohort || 'no identificado'} · registros {row.policy?.weight_fit?.participants?.join(', ') || 'no disponibles'}. Estas métricas no son una evaluación independiente ni el rendimiento de este segmento.</p>
      </details>
    </section>}
    <div className="expert-secondary-explanations">
    <details><summary>Regla y alcance de esta explicación</summary>
      <p>Se suman los pesos de los votos de cada clase. AFIB requiere más del 50 %; el empate es no concluyente. Si falta una respuesta válida no se redistribuyen los pesos.</p>
      <p>Se explica el cálculo de la decisión, no un hallazgo fisiológico. Los mapas de señal no superaron los controles de validación y no están habilitados. Atribución no calculada para esta decisión; revisión experta pendiente.</p>
      <p>Una predicción N no descarta otras alteraciones. El criterio no ha demostrado una mejora general frente al ensemble de CNN.</p>
    </details>
    <details><summary>Referencia anotada · independiente de la predicción</summary>
      {['live','capture_replay'].includes(row.source_type) ? <p>Referencia clínica independiente: no disponible.</p> : <><p>{reference?.label || 'Sin referencia anotada disponible'}.</p><p>Las anotaciones del registro no se envían al criterio ni determinan sus votos.</p></>}
    </details>
    </div>
    <button type="button" className="tool-button" onClick={onTechnical}>Información técnica de esta decisión</button>
  </div>;
}
