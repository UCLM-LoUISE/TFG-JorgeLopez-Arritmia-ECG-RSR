import { useEffect, useRef, useState } from 'react';
import { AppDialog } from './AppDialog.jsx';
import { ExpertDecisionExplanation, ExpertTechnicalDetails } from './ExpertCriterionDetails.jsx';
import { analysisAutomationAction } from '../lib/analysisAutomationPresentation.js';
import { expertAction, expertAgreement, expertDecisionLabel, expertDiagnostic, expertHistoryPage, expertInterval, expertIsHistorical,
  expertPercent, expertRowKey, expertShortName, expertSourceLabel, expertStatus } from '../lib/expertCriterionPresentation.js';
import '../styles/expertCriterion.css';

const emptyView = scope => ({ scope, selectedRow: null, dialog: null, detailRow: null, selectedExpert: null, historyRows: [], pageIndex: 0 });

function historyVotes(result) {
  const counts = result?.agreement;
  if (!Number.isInteger(counts?.N) || !Number.isInteger(counts?.AFIB)) return 'Recuento no disponible';
  const votes = `${counts.N} N · ${counts.AFIB} AFIB`;
  return counts.unavailable > 0 ? `${votes} · ${counts.unavailable} sin voto` : votes;
}

export function ExpertCriterionPanel({ criterion, onStart, replayStatus, visibleSourceRef, visibleSourceKey,
  visibleSourceIdentity, sourceCompatible, sourceReadiness, automation = null }) {
  const compatible = sourceCompatible ?? visibleSourceRef !== null;
  const scope = JSON.stringify([criterion.resetGeneration ?? 0, visibleSourceKey ?? visibleSourceRef ?? null, compatible]);
  const [storedView, setView] = useState(() => emptyView(scope));
  // Clear the previous source before committing this render, not in a later effect.
  // Persist the reset so returning to the original tab cannot resurrect a dialog.
  const view = storedView.scope === scope ? storedView : emptyView(scope);
  if (storedView.scope !== scope) setView(view);
  const { selectedRow, dialog, detailRow, selectedExpert, historyRows, pageIndex } = view;
  const updateView = patch => setView(current => ({ ...(current.scope === scope ? current : emptyView(scope)), ...patch }));
  const setSelectedRow = value => updateView({ selectedRow: value });
  const setDialog = value => updateView({ dialog: value });
  const setSelectedExpert = value => updateView({ selectedExpert: value });
  const setPageIndex = value => updateView({ pageIndex: value });
  const dialogContent = useRef(null), returnToExpert = useRef(false);
  const visibleRow = item => compatible && (!visibleSourceRef || item.binding?.source_ref === visibleSourceRef) &&
    (!visibleSourceIdentity || ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref'].every(key => item.binding?.[key] === visibleSourceIdentity[key]));
  const rows = (criterion.rows || []).filter(visibleRow), latest = rows.at(-1);
  const row = selectedRow && visibleRow(selectedRow) ? selectedRow : latest;
  const activeDialog = compatible && (dialog === 'history' ? historyRows.some(visibleRow) : detailRow && visibleRow(detailRow)) ? dialog : null;
  useEffect(() => {
    if (!activeDialog) return;
    const modal = dialogContent.current?.closest('dialog');
    const body = modal?.querySelector('.dialog-body');
    if (body) body.scrollTop = 0;
    const target = activeDialog === 'explanation' && returnToExpert.current
      ? modal?.querySelector('.expert-contribution[aria-pressed="true"]') : modal?.querySelector('.dialog-header button');
    returnToExpert.current = false;
    target?.focus();
  }, [activeDialog]);
  const historical = Boolean(selectedRow) || expertIsHistorical(row, criterion, visibleSourceRef), result = row?.result;
  const action = expertAction(criterion.state);
  const visibleHistory = activeDialog === 'history' ? historyRows.filter(visibleRow) : [];
  const page = expertHistoryPage(visibleHistory, pageIndex);
  const historySources = new Set(visibleHistory.map(expertSourceLabel));
  const commonSource = historySources.size === 1 ? expertSourceLabel(visibleHistory[0]) : null;
  const decision = expertDecisionLabel(row);
  const critical = ['ERROR', 'STOP_UNCONFIRMED', 'INCOMPATIBLE'].includes(criterion.state);
  const pendingStop = ['STOPPING', 'STOP_UNCONFIRMED'].includes(criterion.state);
  const automaticAction = analysisAutomationAction(automation, {
    stopPending: criterion.state === 'STOPPING', stopUnconfirmed: criterion.state === 'STOP_UNCONFIRMED'
  });
  function explain(target = row, expertId = null) { updateView({ detailRow: target, selectedExpert: expertId, dialog: 'explanation' }); }
  function showHistory() { updateView({ historyRows: [...rows], pageIndex: 0, dialog: 'history' }); }
  return <section className={`expert-criterion${!compatible && !pendingStop ? ' expert-criterion-unavailable' : ''}`} aria-label="Criterio de expertos">
    <header className="expert-criterion-heading"><h2>Criterio de expertos</h2>
      {automation && automaticAction && (compatible || pendingStop) && <button type="button"
        className={`tool-button expert-context-action${automaticAction.kind === 'stop' ? ' session-stop' : ''}`}
        disabled={automaticAction.disabled || !automaticAction.run} aria-label={`${automaticAction.label} del Criterio de expertos`}
        onClick={() => { if (automaticAction.kind !== 'stop') setSelectedRow(null); void automaticAction.run?.(); }}>{automaticAction.label}</button>}
      {!automation && (compatible || action.stop) && <button type="button" className={`tool-button expert-context-action${action.stop ? ' session-stop' : ''}`}
        aria-label={action.name} disabled={action.disabled} onClick={() => {
          if (action.stop) void criterion.stop('stop'); else { setSelectedRow(null); void onStart(); }
        }}>{action.label}</button>}
    </header>
    <p className={`expert-criterion-status${critical && (compatible || pendingStop) ? ' expert-status-critical' : ''}${automation && compatible ? ' analysis-auto-state' : ''}`}
      data-phase={compatible ? automation?.phase : 'incompatible'} role={critical && (compatible || pendingStop) ? 'alert' : 'status'}>
      {!compatible && !pendingStop ? 'No disponible para esta fuente' : pendingStop ? automation && criterion.state === 'STOPPING' ? 'Deteniendo…' : expertStatus(criterion, replayStatus)
        : automation?.status || expertStatus(criterion, replayStatus)}{compatible && criterion.queued ? ` · ${criterion.queued} en cola` : ''}
    </p>
    {!compatible && <p className="expert-unavailable-note">{pendingStop && 'No disponible para esta fuente. '}{sourceReadiness
      ? 'Pendiente de calibración del dispositivo.' : 'Selecciona una fuente compatible para analizar.'}</p>}
    {!compatible && sourceReadiness && <details className="expert-source-requirements">
      <summary>Ver requisitos</summary>
      {sourceReadiness.message && <p>{sourceReadiness.message}</p>}
      {sourceReadiness.serviceMessage && <p>{sourceReadiness.serviceMessage}</p>}
      <ul>{sourceReadiness.requirements.map(requirement => <li key={requirement}>{requirement}</li>)}</ul>
      <p>La comprobación de entrada no ejecuta modelos. Se necesitan los cuatro expertos; no se sustituyen votos ausentes.</p>
    </details>}
    {critical && (compatible || pendingStop) && <p className="expert-status-help">{criterion.state === 'INCOMPATIBLE'
      ? expertDiagnostic(criterion.message)
      : criterion.state === 'STOP_UNCONFIRMED' ? expertDiagnostic(criterion.message || 'Parada sin confirmar')
        : expertDiagnostic(criterion.message)}</p>}
    {row ? <article className={`expert-decision-summary expert-decision-${decision === 'AFIB' ? 'afib' : decision === 'N' ? 'n' : 'unavailable'}`}>
      <div className="expert-segment-context"><span>{historical ? 'Histórico' : 'Último analizado'}</span>
        <span>{expertSourceLabel(row)} · {expertInterval(row)}</span></div>
      <div className="expert-result-line"><strong className="expert-decision-label">{decision}</strong>
        {selectedRow && <button type="button" className="expert-text-button" onClick={() => setSelectedRow(null)}>Volver al último</button>}</div>
      <p className="expert-agreement">{expertAgreement(result)}</p>
      {row.error && <p className="expert-status-help">{expertDiagnostic(row.error)}</p>}
      <ul className="expert-opinions" aria-label="Opiniones individuales">
        {(result?.experts || row.policy?.members || []).map(expert => <li key={expert.id}>
          <button type="button" className="expert-vote"
            aria-label={`Explicar voto de ${expertShortName(expert)} · ${expert.vote || 'No disponible'} · Peso ${expertPercent(expert.weight)}`}
            onClick={() => explain(row, expert.id)}>
            <span>{expertShortName(expert)}</span><strong>{expert.vote || 'No disponible'}</strong>
            <small>Peso {expertPercent(expert.weight)}</small>
          </button>
        </li>)}
      </ul>
      {result && <p className="expert-weighted-support"><span>Apoyo ponderado</span><strong>N {expertPercent(result.vote_mass?.N)} · AFIB {expertPercent(result.vote_mass?.AFIB)}</strong></p>}
    </article> : compatible && <p className="expert-empty">{['ACTIVE', 'DRAINING'].includes(criterion.state)
      ? 'El resultado aparecerá al completar el primer segmento de 10 s.'
      : automation ? 'Cuatro expertos · segmentos de 10 s. Sus votos aparecerán al analizar una ventana completa.'
        : 'Cuatro expertos · segmentos de 10 s. Inicia el criterio para consultar sus votos.'}</p>}
    {compatible && ['live', 'capture_replay'].includes(visibleSourceIdentity?.source_type) && <p className="expert-unavailable-note">Experimental · eficacia en dispositivo no evaluada. Referencia clínica independiente: no disponible.</p>}
    {compatible && <nav className="expert-criterion-links" aria-label="Consulta del criterio">
      <button type="button" className="tool-button" disabled={!row} onClick={() => explain()}>¿Por qué esta decisión?</button>
      <button type="button" className="tool-button" disabled={!rows.length} onClick={showHistory}>{`Historial (${rows.length})`}</button>
    </nav>}
    <AppDialog open={activeDialog !== null} title={activeDialog === 'history' ? 'Historial de decisiones' : activeDialog === 'technical' ? 'Información técnica del criterio' : '¿Por qué esta decisión?'}
      eyebrow="Criterio de expertos" className="expert-criterion-dialog" onClose={() => setDialog(null)}>
      <div ref={dialogContent}>
      {activeDialog === 'history' && <div className="expert-history-content">
        <div className="expert-history-toolbar">
          <div>
            <p>{commonSource && <><strong>{commonSource}</strong> · </>}{visibleHistory.length} {visibleHistory.length === 1 ? 'intervalo' : 'intervalos'}</p>
            <p className="expert-history-help">Selecciona un intervalo para verlo en el panel.</p>
          </div>
          {selectedRow && <button type="button" className="tool-button" onClick={() => { setSelectedRow(null); setDialog(null); }}>Volver al último resultado</button>}
        </div>
        <div className="expert-history-records">
          <div className="expert-history-columns" aria-hidden="true"><span>Intervalo</span><span>Resultado</span><span>Votos por clase</span></div>
          <ol className="expert-history-list" aria-label="Intervalos, del más reciente al más antiguo">{page.rows.map(item => {
            const interval = expertInterval(item), outcome = expertDecisionLabel(item), votes = historyVotes(item.result);
            const key = expertRowKey(item);
            return <li key={key}><button type="button" className="expert-history-row"
              aria-label={`Ver ${expertSourceLabel(item)} · ${interval}. Resultado: ${outcome}. Votos: ${votes}.`}
              aria-current={selectedRow && expertRowKey(selectedRow) === key ? 'true' : undefined}
              onClick={() => { setSelectedRow(item); setDialog(null); }}>
              <span className="expert-history-interval"><strong>{interval}</strong>{!commonSource && <small>{expertSourceLabel(item)}</small>}</span>
              <strong className="expert-history-result rhythm-decision-output" data-result={outcome}>{outcome}</strong>
              <span className="expert-history-votes">{votes}</span>
              <span className="expert-history-open" aria-hidden="true">›</span>
            </button></li>;
          })}</ol>
        </div>
        {page.pages > 1 && <nav className="expert-history-pagination" aria-label="Páginas del historial">
          <button type="button" className="tool-button" disabled={page.page === 0} onClick={() => setPageIndex(page.page - 1)}>Más recientes</button>
          <span role="status">Página {page.page + 1} de {page.pages}</span>
          <button type="button" className="tool-button" disabled={page.page === page.pages - 1} onClick={() => setPageIndex(page.page + 1)}>Más antiguos</button>
        </nav>}
      </div>}
      {activeDialog === 'explanation' && <ExpertDecisionExplanation row={detailRow} selectedExpert={selectedExpert}
        onSelectExpert={setSelectedExpert} onTechnical={() => setDialog('technical')} />}
      {activeDialog === 'technical' && <><button type="button" className="tool-button expert-back-button" onClick={() => { returnToExpert.current = true; setDialog('explanation'); }}><span aria-hidden="true">←</span> Volver a la explicación</button>
        <ExpertTechnicalDetails row={detailRow} /></>}
      </div>
    </AppDialog>
  </section>;
}
