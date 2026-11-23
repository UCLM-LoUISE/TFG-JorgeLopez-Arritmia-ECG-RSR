import { useEffect, useRef, useState } from 'react';
import { AppDialog } from './AppDialog';
import { ARCHIVE_TITLE, WEIGHT_LABELS, LEVEL_LABELS, AGREEMENT_LABELS, OUTCOME_LABELS,
  archiveCatalog, archiveDecisions, archiveDecision, archiveExpertName, archiveInterval, archiveNumber, archiveInfluence, disagreementNote } from '../lib/committeeArchive.js';

function ExpertRows({ experts, hierarchy = false }) {
  return <div className="committee-table-scroll" role="region" aria-label={hierarchy ? 'Miembros de la familia' : 'Opiniones y aportaciones de los expertos'} tabIndex={0}>
    <table className="committee-experts"><caption>{hierarchy ? 'Hojas · peso efectivo en el conjunto completo' : 'Opiniones individuales · corte del control calibrado: score > 0,5'}</caption>
      <thead><tr><th scope="col">Experto</th><th scope="col">Voto descriptivo</th><th scope="col">Score nativo</th><th scope="col">Score transformado</th><th scope="col">Peso efectivo</th><th scope="col">Aporte w × p</th></tr></thead>
      {experts.map(expert => <tbody key={expert.id}><tr>
        <th scope="row"><span>{archiveExpertName(expert.id, expert.label)}</span>
          {!!expert.leaves?.length && <small>Media de {expert.leaves.length} semillas</small>}
          <details><summary>Procedencia y peso</summary><dl className="committee-provenance">
            <div><dt>Identidad</dt><dd>{expert.id}</dd></div>
            {expert.label && expert.label !== expert.id && <div><dt>Nombre en el archivo</dt><dd>{expert.label}</dd></div>}
            <div><dt>Familia en el archivo</dt><dd>{expert.family}</dd></div>
            <div><dt>Peso nominal{hierarchy ? ' dentro de la familia' : ''}</dt><dd>{String(expert.nominal_weight)}</dd></div>
            <div><dt>Preparación</dt><dd>{expert.preparation || 'Preparación individual de cada miembro'}</dd></div>
            <div><dt>Calibrador</dt><dd>{expert.calibrator?.id || 'Media de los miembros calibrados'}</dd></div>
            {expert.calibrator?.adjustment_participants && <div><dt>Participantes de ajuste</dt><dd>{expert.calibrator.adjustment_participants.join(', ')}</dd></div>}
            {Number.isFinite(expert.calibrator?.slope) && <div><dt>Pendiente del calibrador</dt><dd>{String(expert.calibrator.slope)}{expert.calibrator.slope < 0 ? ' · orientación invertida' : ''}</dd></div>}
          </dl></details>
        </th>
        <td><strong className={expert.vote === 'AFIB' ? 'committee-afib' : ''}>{expert.vote || 'No disponible'}</strong>{expert.effective_weight === 0 && <small>Solo descriptivo</small>}</td>
        <td title={Number.isFinite(expert.native_score) ? String(expert.native_score) : undefined}>{expert.leaves?.length ? 'Consultar miembros' : <>{archiveNumber(expert.native_score)}<small>{expert.native_kind === 'margin' ? 'Margen SVM' : expert.native_kind === 'afib_score' ? 'Score AFIB original' : expert.native_kind}</small>{expert.native_prediction && <small>Salida original: {expert.native_prediction}</small>}</>}</td>
        <td title={Number.isFinite(expert.transformed_score) ? String(expert.transformed_score) : undefined}>{archiveNumber(expert.transformed_score)}</td><td title={Number.isFinite(expert.effective_weight) ? String(expert.effective_weight) : undefined}>{archiveNumber(expert.effective_weight)}{expert.effective_weight === 0 && <small>Peso cero · sin influencia en la suma</small>}</td><td title={Number.isFinite(expert.contribution) ? String(expert.contribution) : undefined}>{archiveNumber(expert.contribution)}</td>
      </tr>{expert.leaves?.length > 0 && <tr className="committee-family-members"><td colSpan={6}>
        <details><summary>{expert.leaves.length} miembros</summary><ExpertRows experts={expert.leaves} hierarchy /></details>
      </td></tr>}</tbody>)}
    </table>
  </div>;
}
function DecisionDetails({ decision }) {
  const headingRef = useRef(null);
  useEffect(() => { headingRef.current?.focus({ preventScroll: true }); headingRef.current?.scrollIntoView({ block: 'start' }); }, [decision.id]);
  const { identity, result, agreement, weighting } = decision;
  const disagreement = disagreementNote(agreement, result.decision);
  const influence = archiveInfluence(decision.experts);
  const unit = influence.leaves ? 'bloque' : 'modelo';
  return <section className="committee-detail" aria-labelledby="committee-decision-heading">
    <h3 ref={headingRef} tabIndex={-1} id="committee-decision-heading">Registro {identity.record_id} · {archiveInterval(identity)}</h3>
    <p className="committee-support">{identity.dataset.toUpperCase()} · {identity.channel} · {identity.unit} · participante {identity.participant_id} · evaluación exploratoria {identity.split}</p>
    <p className="committee-support">Soporte archivado exacto [{identity.start_tick}, {identity.end_tick}) ticks a {identity.sample_rate} Hz. Esta vista no muestra ni reproduce una señal ECG.</p>
    <div className="committee-influence" aria-label="Modelos disponibles e influencia efectiva">
      <p><strong>{`${influence.available} ${unit}${influence.available === 1 ? '' : 's'} evaluado${influence.available === 1 ? '' : 's'}`}</strong> · {influence.available} de {influence.total} disponibles en este soporte.</p>
      <p><strong>{`${influence.positive} ${unit}${influence.positive === 1 ? '' : 's'} con peso positivo`}</strong> · {influence.zero} con peso cero.</p>
      {influence.availablePositive !== influence.positive && <p>Solo {influence.availablePositive} de los {influence.positive} {unit}s con peso positivo tienen predicción disponible. No se reconstruye una decisión con los restantes.</p>}
      {influence.leaves && <p>{influence.families} familias agrupadas y {influence.individuals} modelos individuales. Hojas: {influence.leaves.available} evaluadas de {influence.leaves.total}, {influence.leaves.positive} con peso positivo y {influence.leaves.zero} con peso cero.</p>}
      {influence.positive === 1 && <p>Solo un {unit} tiene peso positivo en este vector; los demás votos no influyen en la suma ponderada.</p>}
      {influence.zero > 0 && <p>Los pesos cero {weighting.method === 'joint' ? 'proceden de la regla de rendimiento conjunto' : 'pertenecen al vector archivado'}. No demuestran que esos modelos carezcan de utilidad fuera de este ajuste.</p>}
    </div>
    <div className="committee-summary">
      <div className="committee-summary-card"><span>Decisión ponderada del ensemble</span><strong className={result.decision === 'AFIB' ? 'committee-afib' : ''}>{result.decision || 'No disponible'}</strong><small>S = {archiveNumber(result.score)} · AFIB si S &gt; {archiveNumber(result.threshold)}; empate N</small></div>
      <div className="committee-summary-card"><span>Acuerdo descriptivo · {influence.leaves ? 'bloques' : 'modelos'}</span><strong>{AGREEMENT_LABELS[agreement.status] || 'Estado desconocido'}</strong><small>Votos sin ponderar: {agreement.counts.N} N / {agreement.counts.AFIB} AFIB · no disponibles: {agreement.counts.unavailable}. Incluye los votos de peso cero.</small><small>Masa ponderada por voto: N {archiveNumber(agreement.weight_mass.N)} · AFIB {archiveNumber(agreement.weight_mass.AFIB)}</small></div>
      <div className="committee-summary-card committee-reference"><span>Referencia anotada · independiente</span><strong>{decision.reference.label}</strong><small>Etiqueta del dataset; no interviene en la suma de scores.</small></div>
    </div>
    {decision.leaf_agreement && <p>Acuerdo descriptivo de las hojas: {AGREEMENT_LABELS[decision.leaf_agreement.status]} · N: {decision.leaf_agreement.counts.N} · AFIB: {decision.leaf_agreement.counts.AFIB} · no disponibles: {decision.leaf_agreement.counts.unavailable}. Las semillas de una misma familia no se cuentan como familias diferentes.</p>}
    {disagreement && <p className="committee-disagreement">{disagreement}</p>}
    {result.status !== 'available' && <p role="status">Decisión no disponible. Expertos ausentes: {result.missing.map(id => archiveExpertName(id, decision.experts.find(expert => expert.id === id)?.label)).join(', ') || 'Consultar incidencia'}. No se redistribuyen sus pesos.</p>}
    <h4>Cálculo de la decisión</h4>
    <p>S = Σ(wᵢ × pᵢ). La suma procede del resultado archivado validado por el backend. Los números se redondean solo en pantalla.</p>
    <p><strong>{WEIGHT_LABELS[weighting.method] || 'Método no reconocido'}.</strong> {weighting.explanation}</p>
    <p className="committee-support">Vector: {weighting.vector_id} · participantes de ajuste: {weighting.adjustment_participants.join(', ')}.</p>
    {(weighting.individual_adjustment_metrics || weighting.selection_metric) && <details className="committee-technical"><summary>Cómo se determinaron los pesos</summary>
      <p>Estas cifras pertenecen al ajuste de esta repetición, no a su bloque de evaluación.</p>
      {weighting.individual_adjustment_metrics && <dl className="committee-provenance">{Object.entries(weighting.individual_adjustment_metrics).map(([id, metrics]) => {
        const expert = decision.experts.find(item => item.id === id || item.id === `family:${id}`);
        return <div key={id}><dt>{archiveExpertName(expert?.id || id, expert?.label)}</dt><dd>Macro-F1 de ajuste: {archiveNumber(metrics.macro_f1)}{Number.isFinite(metrics.FP) ? ` · FP: ${metrics.FP}` : ''}{Number.isFinite(metrics.FN) ? ` · FN: ${metrics.FN}` : ''}</dd></div>;
      })}</dl>}
      {weighting.selection_metric && <p>Vector elegido: Macro-F1 de ajuste {archiveNumber(weighting.selection_metric.macro_f1)}{Number.isFinite(weighting.selection_metric.FP) ? ` · FP ${weighting.selection_metric.FP}` : ''}{Number.isFinite(weighting.selection_metric.FN) ? ` · FN ${weighting.selection_metric.FN}` : ''}. {weighting.selection_rule || 'Selección entre candidatos finitos, con los desempates del protocolo congelado.'}</p>}
    </details>}
    <ExpertRows experts={decision.experts} />
    <details className="committee-technical"><summary>Valores completos y trazabilidad</summary><p>Incluye hashes, calibradores, pesos, regla, población de ajuste y tiempos archivados. Los tiempos no describen una adquisición física nueva.</p><pre tabIndex={0}>{JSON.stringify(decision, null, 2)}</pre></details>
    <div className="committee-limits"><p>Atribución a la señal no calculada.</p><p>Revisión sanitaria pendiente; Carlos no ha revisado estos resultados.</p><p>Resultado experimental archivado, no validado clínicamente. El acuerdo algorítmico no equivale a consenso médico. N no excluye otras alteraciones. La evaluación utiliza validación histórica reutilizada.</p></div>
  </section>;
}

export function CommitteeArchiveDialog({ open, onClose }) {
  const [catalog, setCatalog] = useState(null), [configuration, setConfiguration] = useState('');
  const [level, setLevel] = useState(''), [method, setMethod] = useState('');
  const [filters, setFilters] = useState({ record: '', expert: '', outcome: '', start: '', end: '' });
  const [page, setPage] = useState(null), [offset, setOffset] = useState(0);
  const [facets, setFacets] = useState({ records: [], experts: [] });
  const [selected, setSelected] = useState(''), [decision, setDecision] = useState(null);
  const [loading, setLoading] = useState(false), [detailLoading, setDetailLoading] = useState(false), [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const catalogRequest = useRef(0), listRequest = useRef(0), detailRequest = useRef(0);
  useEffect(() => {
    if (!open) return undefined;
    const controller = new AbortController(), request = ++catalogRequest.current;
    setCatalog(null); setConfiguration(''); setPage(null); setSelected(''); setDecision(null); setError(''); setLoading(true);
    archiveCatalog({ signal: controller.signal }).then(value => {
      if (controller.signal.aborted || request !== catalogRequest.current) return;
      setCatalog(value); setLoading(false);
    }).catch(issue => { if (!controller.signal.aborted && request === catalogRequest.current) { setError(issue.message); setLoading(false); } });
    return () => { controller.abort(); };
  }, [open, revision]);
  useEffect(() => {
    if (!open || !configuration) return undefined;
    const controller = new AbortController(), request = ++listRequest.current;
    setPage(null); setSelected(''); setDecision(null); setLoading(true); setError('');
    archiveDecisions({ configuration, ...filters, offset }, { signal: controller.signal }).then(value => {
      if (controller.signal.aborted || request !== listRequest.current) return;
      setPage(value); setFacets({ records: value.records, experts: value.experts }); setLoading(false);
    }).catch(issue => { if (!controller.signal.aborted && request === listRequest.current) { setError(issue.message); setLoading(false); } });
    return () => { controller.abort(); };
  }, [open, configuration, filters, offset]);
  useEffect(() => {
    if (!open || !configuration || !selected || !page?.decisions.some(row => row.id === selected)) return undefined;
    const controller = new AbortController(), request = ++detailRequest.current;
    setDecision(null); setDetailLoading(true); setError('');
    archiveDecision(configuration, selected, { signal: controller.signal }).then(value => {
      if (controller.signal.aborted || request !== detailRequest.current) return;
      setDecision(value.decision); setDetailLoading(false);
    }).catch(issue => { if (!controller.signal.aborted && request === detailRequest.current) { setError(issue.message); setDetailLoading(false); } });
    return () => { controller.abort(); };
  }, [open, configuration, selected, page]);
  function changeFilter(key, value) { setFilters(previous => ({ ...previous, [key]: value })); setOffset(0); setSelected(''); setDecision(null); }
  function clearSelection() { setConfiguration(''); setPage(null); setOffset(0); setSelected(''); setDecision(null); }
  const configurations = (catalog?.configurations || []).filter(item => (!level || item.level === level) && (!method || item.weighting === method));
  return <AppDialog open={open} onClose={onClose} className="committee-dialog" title="Comité de expertos · archivo" eyebrow="E5-B · evaluación exploratoria">
    <p className="committee-archive-label"><strong>{ARCHIVE_TITLE}</strong><span>Resultado experimental archivado · no validado clínicamente</span></p>
    <p className="committee-support">Consulta decisiones guardadas. Abrir este panel no carga señales, no inicia análisis y no modifica la fuente ni la sesión operativa. No es monitorización en tiempo real.</p>
    {error && <p role="alert" className="committee-error">{error}</p>}
    {!catalog && !loading && <button type="button" className="tool-button" onClick={() => setRevision(value => value + 1)}>Reintentar archivo</button>}
    {catalog && <>
      <div className="committee-filters">
        <label>Conjunto<select value={level} onChange={event => { setLevel(event.target.value); clearSelection(); }}><option value="">Todos los conjuntos</option>{Object.entries(LEVEL_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label>Ponderación<select value={method} onChange={event => { setMethod(event.target.value); clearSelection(); }}><option value="">Todas las ponderaciones</option>{Object.entries(WEIGHT_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label className="committee-configuration">Configuración y repetición<select value={configuration} onChange={event => { setConfiguration(event.target.value); setFilters({ record: '', expert: '', outcome: '', start: '', end: '' }); setOffset(0); setSelected(''); setDecision(null); }}><option value="">Selecciona una configuración archivada</option>{configurations.map(item => <option key={item.id} value={item.id}>{item.label}{item.label.includes(item.fold) ? '' : ` · ${item.fold}`} · {item.count} soportes</option>)}</select></label>
      </div>
      {configuration && <div className="committee-filters committee-filters-secondary">
        <label>Registro<select value={filters.record} onChange={event => changeFilter('record', event.target.value)}><option value="">Todos</option>{facets.records.map(id => <option value={id} key={id}>{id}</option>)}</select></label>
        <label>Modelo<select value={filters.expert} onChange={event => changeFilter('expert', event.target.value)}><option value="">Todos los modelos</option>{facets.experts.map(item => <option value={item.id} key={item.id}>{archiveExpertName(item.id, item.label)}</option>)}</select></label>
        <label>Caso<select value={filters.outcome} onChange={event => changeFilter('outcome', event.target.value)}><option value="">Aciertos y errores</option>{Object.entries(OUTCOME_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label>Desde (s)<input type="number" min="0" value={filters.start} onChange={event => changeFilter('start', event.target.value)} /></label>
        <label>Hasta (s)<input type="number" min="0" value={filters.end} onChange={event => changeFilter('end', event.target.value)} /></label>
      </div>}
      <p className="committee-support">Archivo: {catalog.archive_id}. Las etiquetas de referencia y los errores se muestran para revisión; no son entradas de los expertos.</p>
    </>}
    {loading && <p role="status">Leyendo archivo verificado…</p>}
    {page && <section className="committee-list" aria-label="Historial archivado de segmentos">
      <p role="status">{page.total} decisiones coinciden · {page.offset + (page.decisions.length ? 1 : 0)}–{page.offset + page.decisions.length}</p>
      {!page.decisions.length && <p>No hay decisiones para estos filtros.</p>}
      <div className="committee-segments">{page.decisions.map(row => <button type="button" key={row.id} aria-pressed={selected === row.id} className="committee-segment" onClick={() => { if (selected !== row.id) { setSelected(row.id); setDecision(null); } }}>
        <strong>Registro {row.identity.record_id} · {archiveInterval(row.identity)}</strong><span>Referencia {row.reference.label} · ensemble {row.result.decision || 'no disponible'}</span>
        <small>{OUTCOME_LABELS[row.outcome]} · {AGREEMENT_LABELS[row.agreement.status]}</small>
      </button>)}</div>
      <div className="committee-pagination"><button type="button" className="tool-button" disabled={page.offset === 0} onClick={() => setOffset(value => Math.max(0, value - page.page_size))}>Anterior</button><button type="button" className="tool-button" disabled={page.offset + page.page_size >= page.total} onClick={() => setOffset(value => value + page.page_size)}>Siguiente</button></div>
    </section>}
    {detailLoading && selected && <p role="status">Leyendo desglose del segmento…</p>}
    {decision && selected === decision.id && <DecisionDetails decision={decision} />}
    {!decision && <p className="committee-support">Selecciona un segmento para ver opiniones, pesos y desacuerdos. Atribución al ECG no calculada; revisión sanitaria pendiente.</p>}
  </AppDialog>;
}
