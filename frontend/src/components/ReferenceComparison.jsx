import { referenceLabel, rhythmReferenceComparison } from '../lib/referenceComparison.js';

/** Display-only. Neither this component nor the reference helper can submit a
 * window, start a session, edit a prediction, or recompute an ensemble vote. */
export function ReferenceComparison({ entry, criterionRows = [], referenceContext = null, historical = false }) {
  const view = rhythmReferenceComparison({ entry, criterionRows, referenceContext, historical });
  return <ReferenceComparisonResult view={view} />;
}

export function ReferenceComparisonResult({ view }) {
  if (!view) return null;
  const unavailable = view.reference.status === 'unavailable';
  return <section className="reference-comparison" aria-label="Comparación con referencia anotada" data-reference-status={view.reference.status}>
    <dl className="reference-comparison-grid" data-columns={view.criterion === null ? 2 : 3}>
      <div className="reference-cell"><dt>Referencia anotada</dt><dd>{referenceLabel(view.reference)}</dd></div>
      <div className="reference-cell"><dt>Predicción del ensemble</dt><dd className="rhythm-decision-output" data-result={view.v3}>{view.v3 || 'No disponible'}</dd></div>
      {view.criterion !== null && <div className="reference-cell"><dt>Criterio de expertos</dt><dd className="rhythm-decision-output" data-result={view.criterion}>{view.criterion}</dd></div>}
    </dl>
    {view.reference.status !== 'comparable' && <p className="reference-comparison-note">
      {unavailable ? 'Referencia no disponible.' : 'Referencia no comparable para esta ventana.'}
    </p>}
    {(view.agreement || view.criterionAgreement) && <p className="reference-comparison-status"
      data-match={[view.agreement, view.criterionAgreement].some(text => text?.startsWith('Discrepancia')) ? 'disagreement' : 'agreement'}>
      {view.agreement}{view.criterionAgreement ? ` · ${view.criterionAgreement}` : ''}
    </p>}
    {view.historical && view.split === 'train' && <p className="reference-comparison-note">Registro de entrenamiento · comparación ilustrativa, no evaluación independiente.</p>}
  </section>;
}
