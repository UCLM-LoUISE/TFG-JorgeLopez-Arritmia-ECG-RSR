import { useMemo, useState } from 'react';
import { ReferenceComparison } from './ReferenceComparison.jsx';
import { ExpertDecisionExplanation, ExpertTechnicalDetails } from './ExpertCriterionDetails.jsx';
import { reviewEntries, reviewPage, reviewScopeKey } from '../lib/operationalReview.js';
import { intervalPresentation } from '../lib/inferencePresentation.js';
import { isMitbihComparisonEntry, rhythmReferenceComparison } from '../lib/referenceComparison.js';
import { referenceSummary } from '../lib/mitbihLibrary.js';
import { temporalPolicyText } from '../lib/v3TemporalPolicy.js';
import { rhythmModelShortName } from '../lib/rhythmModelNames.js';

const EMPTY = [];
const ensembleLabel = rhythmModelShortName('V3');
const emptySelection = (scope, historyGeneration) => ({ scope, historyGeneration, kind: 'v3', selected: null, page: 0, expert: null, technical: false });

/** Read-only receipt workspace. Its sole state is presentation/selection; the
 * shared ECG and clients stay mounted and own transport, results and sessions. */
export function ReviewWorkspace({ visible, inference, criterion, context, referenceContext, example, analyticalState, libraryActive }) {
  const scope = reviewScopeKey(context, referenceContext, libraryActive, criterion?.resetGeneration);
  const historyGeneration = inference?.state?.historyGeneration ?? 0;
  const [stored, setStored] = useState(() => emptySelection(scope, historyGeneration));
  let view = stored;
  if (stored.scope !== scope || (stored.kind === 'v3' && stored.historyGeneration !== historyGeneration)) {
    view = emptySelection(scope, historyGeneration);
    setStored(view);
  }
  const update = patch => setStored(current => ({ ...current, historyGeneration, ...patch }));
  const results = inference?.state?.results || EMPTY, criterionRows = criterion?.rows || EMPTY;
  const entries = useMemo(() => reviewEntries({ results, criterionRows, context, referenceContext, libraryActive }),
    // scope contains every identity used by the pure projection. Playback
    // frontier changes must not rebuild all retained receipt rows each frame.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
    [results, criterionRows, scope]);
  const kind = libraryActive ? view.kind : 'v3', page = reviewPage(entries[kind], view.page);
  const selectHistory = next => {
    if (next !== kind) update({ kind: next, selected: null, page: 0, expert: null, technical: false });
  };
  const selected = view.selected?.kind === kind ? view.selected : null;
  const models = inference?.serviceState?.capabilities?.models || EMPTY;
  const v3View = selected?.kind === 'v3' ? intervalPresentation(selected.raw, { example, analyticalState, models }) : null;
  const pairedV3 = useMemo(() => selected?.kind === 'criterion' ? entries.v3.find(item => rhythmReferenceComparison({
    entry: item.raw, criterionRows: [selected.raw], referenceContext, historical: true
  })?.criterionRow === selected.raw) : null,
  // Pairing depends on the accepted receipts and common run, not the advancing
  // annotation frontier. ReferenceComparison still receives its fresh sidecar.
  // oxlint-disable-next-line react-hooks/exhaustive-deps
  [selected, entries.v3, scope]);
  const criterionReference = useMemo(() => selected?.kind === 'criterion' ? referenceSummary(selected.raw.reference?.intervals ?? null,
    selected.raw.binding.start_tick, selected.raw.binding.end_tick) : null, [selected]);
  return <section className="review-workspace" hidden={!visible} aria-label="Revisión de intervalos conservados">
    <div className="review-library">
      <header className="review-workspace-heading"><div><span className="eyebrow">Revisión</span><h2>Intervalos</h2></div></header>
      <p className="review-history-notice">Selecciona un intervalo para ver su resultado debajo del ECG.</p>
      <div className="review-kind-controls" role="group" aria-label="Análisis del historial">
        <button type="button" className="tool-button" aria-pressed={kind === 'v3'} onClick={() => selectHistory('v3')}>{ensembleLabel} ({entries.v3.length})</button>
        {libraryActive && <button type="button" className="tool-button" aria-pressed={kind === 'criterion'} onClick={() => selectHistory('criterion')}>Criterio de expertos ({entries.criterion.length})</button>}
      </div>
      <nav className="review-history" data-review-kind={kind} aria-label={kind === 'v3' ? 'Intervalos del ensemble de CNN' : 'Intervalos del Criterio de expertos'}>
        <div className="review-history-heading" aria-live="polite">
          <h3>{kind === 'v3' ? 'Historial del ensemble de CNN' : 'Historial del Criterio'}</h3>
          {kind === 'criterion' && <p className="review-history-notice">Decisiones ponderadas de los modelos del comité.</p>}
        </div>
        {page.items.length > 0 ? <ol className="review-history-list">{page.items.map(item => <li className="review-history-item" key={item.key}>
          <button type="button" aria-pressed={selected?.key === item.key} onClick={() => update({ selected: item, expert: null, technical: false })}>
            <span>{item.interval}</span><strong data-result={item.label}>{item.label}</strong>
          </button></li>)}</ol> : <p className="review-empty">Todavía no hay intervalos conservados para esta fuente. Un intervalo sin resultado no equivale a N.</p>}
        {page.pages > 1 && <div className="review-pagination" role="group" aria-label="Páginas del historial">
          <button type="button" className="tool-button" disabled={page.page === 0} onClick={() => update({ page: page.page - 1 })}>Más recientes</button>
          <span>Página {page.page + 1} de {page.pages}</span>
          <button type="button" className="tool-button" disabled={page.page + 1 === page.pages} onClick={() => update({ page: page.page + 1 })}>Más antiguos</button>
        </div>}
        {inference?.state?.discardedHistory > 0 && kind === 'v3' && <p className="review-history-notice">El historial está acotado; {inference.state.discardedHistory} intervalos anteriores ya no están retenidos.</p>}
      </nav>
    </div>
    <article className="review-detail" data-has-selection={Boolean(selected)} aria-label="Detalle del intervalo histórico">
        {!selected ? <div className="review-empty"><h3>Elige un intervalo {kind === 'v3' ? 'del ensemble de CNN' : 'del Criterio'}</h3><p>Pulsa un tramo de la lista para ver aquí su resultado y referencia. Consultarlo no mueve el ECG ni calcula un resultado nuevo.</p></div> : <>
          <header className="review-detail-heading"><span className="eyebrow">Resultado histórico · {kind === 'v3' ? ensembleLabel : 'Criterio de expertos'}</span>
            <h3>{selected.interval}</h3><strong data-result={selected.label}>{selected.label}</strong>
            <button type="button" className="tool-button" onClick={() => update({ selected: null, expert: null, technical: false })}>Limpiar selección</button></header>
          <p className="review-history-notice">Resultado del intervalo original indicado, no al instante actual de la gráfica. Consultarlo no mueve el ECG ni calcula un resultado nuevo.</p>
          {kind === 'v3' ? <>
            {isMitbihComparisonEntry(selected.raw) ? <ReferenceComparison entry={selected.raw} criterionRows={entries.criterion.map(item => item.raw)} referenceContext={referenceContext} historical />
              : <p>{v3View.expected.label}: {v3View.expected.text}.</p>}
            {selected.label === 'No disponible' && <p role="status">{v3View.output}</p>}
            <dl className="review-metadata"><div><dt>Canal</dt><dd>{selected.raw.window.channel_ref}</dd></div>
              <div><dt>Perfil del resultado</dt><dd>{temporalPolicyText(selected.raw.temporal_policy_ref ?? selected.raw.window.temporal_policy_ref)}</dd></div>
              <div><dt>Interpretación</dt><dd>Resultado experimental. N no descarta otras alteraciones.</dd></div>
              {Number.isFinite(selected.raw.received_at_unix_ms) && <div><dt>Recibido en el navegador</dt><dd>{new Date(selected.raw.received_at_unix_ms).toLocaleTimeString('es-ES')} · reloj local</dd></div>}
            </dl>
            {v3View.eof && <p>{v3View.eof}</p>}
          </> : <>
            {pairedV3 ? <ReferenceComparison entry={pairedV3.raw} criterionRows={[selected.raw]} referenceContext={referenceContext} historical />
              : <p>Referencia anotada independiente: {criterionReference?.label || 'No disponible'}. No hay una predicción del ensemble de CNN para ese mismo intervalo.</p>}
            <details className="review-explanation"><summary>Cómo se obtuvo esta decisión</summary>
              <ExpertDecisionExplanation row={selected.raw} selectedExpert={view.expert} onSelectExpert={expert => update({ expert })}
                technicalOpen={view.technical} onTechnical={() => update({ technical: !view.technical })} />
              {view.technical && <ExpertTechnicalDetails row={selected.raw} />}
            </details>
          </>}
        </>}
    </article>
  </section>;
}
