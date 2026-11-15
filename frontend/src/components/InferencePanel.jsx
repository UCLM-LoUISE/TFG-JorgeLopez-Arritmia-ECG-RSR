import { AppDialog } from "./AppDialog";
import { ReferenceComparison } from './ReferenceComparison.jsx';
import { memo, useEffect, useRef, useState } from "react";
import { analysisPresentation, formatOriginalInterval, intervalPresentation, modelPresentation, ownBudgetPresentation } from "../lib/inferencePresentation.js";
import { OWN_V3_ID } from '../lib/ownV3Contract.js';
import { V3_DEFAULT_TEMPORAL_REF, V3_TEMPORAL_POLICIES, V3_CONTEXT_PROFILES, temporalPolicy, temporalPolicyAllowed, temporalPolicyText } from '../lib/v3TemporalPolicy.js';
import { arrhythmiaEntryKey } from '../lib/arrhythmiaOverlay.js';
import { preparationPresentation, preparationSourcePresentation } from '../lib/inferencePreparation.js';
import { analysisAutomationAction } from '../lib/analysisAutomationPresentation.js';
import { isMitbihComparisonEntry } from '../lib/referenceComparison.js';
const EMPTY_RESULTS = [];
const secondsText = milliseconds => (milliseconds / 1000).toLocaleString('es-ES', { maximumFractionDigits: 1 });

function VisibleCoverage({ item, coverage }) {
  if (!coverage || coverage.startMs !== item.startMs || coverage.endMs !== item.endMs ||
      !Array.isArray(coverage.fragments) || !Number.isFinite(coverage.visibleDurationMs)) return null;
  const duration = item.endMs - item.startMs;
  if (duration <= 0 || coverage.visibleDurationMs <= 0 || coverage.visibleDurationMs > duration) return null;
  return <>
    <span className="candidate-coverage-track" aria-hidden="true">{coverage.fragments.map(fragment =>
      <span key={`${fragment.startMs}/${fragment.endMs}`} className="candidate-coverage-fragment"
        data-start-ms={fragment.startMs} data-end-ms={fragment.endMs}
        style={{ left: `${(fragment.startMs - item.startMs) / duration * 100}%`,
          width: `${(fragment.endMs - fragment.startMs) / duration * 100}%` }} />)}</span>
    <span className="candidate-coverage-label">Visible: ≈{secondsText(coverage.visibleDurationMs)} de {secondsText(duration)} s
      {coverage.fragments.length > 1 ? ` · ${coverage.fragments.length} tramos` : ''}</span>
  </>;
}

function IntervalResult({ entry, example, analyticalState, models, overlay, inspectionRequest, historyOpen, criterionRows, referenceContext }) {
  const view = intervalPresentation(entry, { example, analyticalState, models });
  const compareReference = entry.model_id === OWN_V3_ID && isMitbihComparisonEntry(entry);
  // A failed capability refresh must not erase an already accepted output.
  // This textual fallback grants neither placement nor permission to analyse.
  if (!models.some(model => model.id === entry.model_id) && entry.result?.status === 'available' &&
      entry.result.result_kind === 'model' && ['N', 'AFIB'].includes(entry.result.predicted_class)) {
    Object.assign(view, { heading: 'Resultado conservado · modelo no disponible', kind: 'conserved',
      outputLabel: 'Salida aceptada', output: entry.result.predicted_class,
      modelName: modelPresentation({ id: entry.model_id }).name });
  }
  const selected = inspectionRequest?.key === arrhythmiaEntryKey(entry);
  const cardRef = useRef(null);
  useEffect(() => {
    if (!selected || !historyOpen) return;
    const frame = window.requestAnimationFrame(() => {
      cardRef.current?.focus({ preventScroll: true });
      cardRef.current?.scrollIntoView({ block: 'nearest' });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [selected, historyOpen, inspectionRequest?.sequence]);
  const scale = entry.window.ticks_per_second;
  const duration = Number.isFinite(scale) && scale > 0 ? (entry.window.end_tick - entry.window.start_tick) / scale : null;
  const classIndex = models.find(model => model.id === entry.model_id)?.class_order?.indexOf('AFIB');
  const score = Array.isArray(entry.result?.scores) && classIndex >= 0 ? entry.result.scores[classIndex] : null;
  return <li ref={cardRef} tabIndex={-1} className={`interval-result${selected ? ' is-inspected' : ''}`} data-window-id={entry.window.window_id} data-result-kind={view.kind}>
    <div className="interval-result-heading"><strong>{view.interval}</strong><span>{view.heading}</span></div>
    {overlay?.candidate && overlay.reasonCode !== 'artificial' && view.kind === 'experimental' && <p className="candidate-explanation"><strong>Posible AFIB</strong> · predicción para esta ventana completa.
      {' '}Sus límites no delimitan un episodio clínico.
      {!overlay.located && ` ${overlay.reason}`}</p>}
    {overlay?.candidate && view.kind === 'conserved' && <p>{overlay.reason}</p>}
    {compareReference && <ReferenceComparison entry={entry} criterionRows={criterionRows} referenceContext={referenceContext} historical />}
    <dl>
      {!compareReference && <div><dt>{view.expected.label}</dt><dd>{view.expected.text}</dd></div>}
      <div><dt>Análisis</dt><dd>{view.modelName}</dd></div>
      <div><dt>Canal</dt><dd>{entry.window.channel_ref || 'Sin identificar'}</dd></div>
      {Number.isFinite(duration) && duration > 0 && <div><dt>Duración analizada</dt><dd>{duration.toLocaleString('es-ES')} s · intervalo [inicio, fin)</dd></div>}
      {Number.isFinite(score) && view.kind === 'experimental' && <div><dt>Score AFIB</dt><dd>{score.toLocaleString('es-ES', { maximumFractionDigits: 4 })} · no es una probabilidad clínica calibrada</dd></div>}
      {entry.model_id === OWN_V3_ID && <><div><dt>Versión</dt><dd>{entry.model_version}</dd></div>
        <div><dt>Fuente</dt><dd>{entry.binding?.source_ref}</dd></div>
        <div><dt>Sesión</dt><dd>{entry.session_id}</dd></div></>}
      {entry.model_id === OWN_V3_ID && <div><dt>Política temporal</dt><dd>{temporalPolicyText(entry.temporal_policy_ref ?? entry.result?.temporal_policy_ref ?? entry.window.temporal_policy_ref)}</dd></div>}
      {Number.isFinite(entry.received_at_unix_ms) && <div><dt>Respuesta recibida en el navegador</dt><dd>{new Date(entry.received_at_unix_ms).toLocaleTimeString('es-ES')} · reloj local, distinto del soporte ECG</dd></div>}
      {entry.decision_policy_id && <div><dt>Política de decisión</dt><dd>{entry.decision_policy_id} · {entry.decision_policy_sha256?.slice(0,12)}</dd></div>}
      {!compareReference && <div><dt>{view.outputLabel}</dt><dd className="rhythm-decision-output"
        data-result={entry.result?.status === 'available' && entry.result.result_kind === 'model' ? entry.result.predicted_class : undefined}>{view.output}</dd></div>}
    </dl>
    {view.eof && <p className="interval-result-note">{view.eof}</p>}
  </li>;
}

// A playback frame changes the visible cursor and sample counters, not this
// bounded retained history. Only new results, capabilities, source or accredited
// EOF metadata require rebuilding its cards; native details has no reset handler.
const RetainedHistory = memo(function RetainedHistory({ results, example, models,
  eofSource, eofEpoch, eofClock, eofExecution, eofTick, eofScale, overlaySelection, inspectionRequest, historyOpen, criterionRows, referenceContext }) {
  const analyticalState = eofTick == null ? null : { end_of_source: true,
    source_ref: eofSource, signal_epoch_id: eofEpoch, clock_id: eofClock, execution_id: eofExecution,
    data_complete_until_tick: eofTick, window_policy: { ticks_per_second: eofScale } };
  return <ol className="interval-results">{results.slice(0, -1).reverse().map(entry =>
    <IntervalResult key={`${entry.session_id || ''}:${entry.window.execution_id}:${entry.window.window_id}:${entry.model_id}:${entry.decision_policy_sha256 || ''}`}
      entry={entry} example={example} analyticalState={analyticalState} models={models}
      overlay={overlaySelection?.entries.find(item => item.key === arrhythmiaEntryKey(entry))}
      inspectionRequest={inspectionRequest} historyOpen={historyOpen} criterionRows={criterionRows} referenceContext={referenceContext} />)}</ol>;
});

export function InferencePanel({ inference, mode, sourceKind, referenceProfile = false, compact = false, example,
  analyticalState, replayState, sampleCount, onLoadComparisonSource, onStartOwnSession, overlaySelection, visibleCandidates, cadenceSourceIssue = null,
  automation = null, criterionRows = EMPTY_RESULTS, referenceContext = null }) {
  const [dialog, setDialog] = useState(null);
  const [inspectionRequest, setInspectionRequest] = useState(null);
  const { serviceState, state, modelId, setModelId, refresh } = inference;
  const models = serviceState.capabilities?.models || [];
  const results = state.results || EMPTY_RESULTS;
  // The canvas reports only visible identities. Accepted data still belongs to
  // the client; a stale projection cannot reintroduce an old source or result.
  const visibleIntervals = sampleCount > 1 && Array.isArray(visibleCandidates?.keys) &&
    visibleCandidates.contextKey === overlaySelection?.contextKey
    ? (overlaySelection?.intervals || EMPTY_RESULTS).filter(item => visibleCandidates.keys.includes(item.key) &&
      results.some(entry => arrhythmiaEntryKey(entry) === item.key))
      .sort((a, b) => a.startMs - b.startMs || a.endMs - b.endMs || a.key.localeCompare(b.key)) : EMPTY_RESULTS;
  function inspectInterval(key) {
    setInspectionRequest(previous => ({ key, sequence: (previous?.sequence || 0) + 1 }));
    setDialog('history');
  }
  const presentation = analysisPresentation({ inference, mode, sourceKind, referenceProfile, example,
    analyticalState, replayState, sampleCount });
  const latest = results.at(-1);
  const comparison = inference.comparison, operation = inference.comparisonOperation;
  const campaignStatus = comparison?.campaign?.status;
  const realModel = models.find(item => item.kind === "real");
  const comparisonModel = models.find(item => item.id === comparison?.model?.id);
  const campaignLabels = { NOT_PREPARED: "Sin preparar", PENDING: "Pendiente de completar las dos vías", COMPLETED: "Cuatro parejas verificadas",
    STOPPED: "Comparación detenida", BLOCKED: "Comparación bloqueada", BUSY: "Operación en curso", FAILED: "Comparación con discrepancia" };
  const eof = analyticalState?.end_of_source === true;
  const showSummary = !latest || state.pending > 0 || state.inFlight > 0 ||
    ["invalid_data", "gap"].includes(analyticalState?.reason_code) ||
    mode === "replay" && (replayState?.error || ["loading", "paused", "finished", "error"].includes(replayState?.status));
  const view = latest ? intervalPresentation(latest, { example, analyticalState, models }) : null;
  const ownModel = models.find(item => item.id === modelId && item.kind === 'own_experimental');
  const v3 = modelId === OWN_V3_ID, session = state.v3Session;
  const preparation = preparationPresentation(inference);
  const sourcePreparation = preparationSourcePresentation({ mode, replayState, analyticalState, referenceProfile, sampleCount });
  const sessionRunning = ['ARMED', 'STARTING', 'ACTIVE'].includes(session?.status);
  const sourceType = mode === 'live' ? 'live' : referenceProfile ? 'annotated_reference' : 'capture_replay';
  const temporalLocked = sessionRunning || state.v3StopPending || state.v3StopUnconfirmed || state.v3CreationUnconfirmed || !!inference.stopWarning;
  const confirmedTemporal = session?.session?.scope?.temporal_policy_ref ?? latest?.temporal_policy_ref ?? latest?.result?.temporal_policy_ref
    ?? (temporalPolicy(latest?.window?.temporal_policy_ref) ? latest.window.temporal_policy_ref : null);
  const preference = inference.temporalPolicyRef ?? V3_DEFAULT_TEMPORAL_REF;
  // A confirmed active session owns its temporal contract. After STOP the
  // selected next profile owns the control; the latest receipt keeps its own
  // original profile in history and must not overwrite that next selection.
  const displayTemporalRef = temporalLocked ? confirmedTemporal ?? preference : preference;
  const displayTemporal = temporalPolicy(displayTemporalRef);
  const selectedSourceLabel = mode === 'live' ? 'Directo · sesiones delimitadas a 30 min'
    : replayState?.fileName || (sourcePreparation.canStart
      ? referenceProfile ? 'Referencia cargada' : 'Captura cargada' : sourcePreparation.label);
  const modelGroups = [
    { label: 'Modelos de análisis', items: models.filter(model => !['fixture', 'fixture_fcn'].includes(model.kind)) },
    { label: 'Pruebas de integración · datos o pesos artificiales', items: models.filter(model => ['fixture', 'fixture_fcn'].includes(model.kind)) }
  ];
  const overlapSourceCompatible = sourcePreparation.canStart && !cadenceSourceIssue;
  const overlapUnavailable = cadenceSourceIssue || (!sourcePreparation.canStart ? sourcePreparation.label :
    !temporalPolicyAllowed(ownModel, sourceType, V3_TEMPORAL_POLICIES.find(policy => policy.stride_seconds === 5).ref)
      ? 'La opción de 5 s no está disponible para esta fuente o versión del servicio.' : null);
  const cadenceAvailable = temporalPolicyAllowed(ownModel, sourceType, preference) &&
    (temporalPolicy(preference)?.stride_seconds !== 5 || overlapSourceCompatible);
  const sessionLabel = sessionRunning && !preparation.ready && !preparation.busy
    ? 'Análisis interrumpido · comprueba el modelo y detén la sesión'
    : state.inFlight > 0 ? 'Ejecutando ventana completa'
      : ({ IDLE: 'Sin iniciar · pulsa Iniciar sesión para analizar', ARMED: `Sesión preparada · esperando una ventana completa de ${temporalPolicy(preference)?.context_seconds ?? 10} s`,
        STARTING: 'Iniciando sesión', ACTIVE: 'Sesión activa · esperando la siguiente ventana',
        STOPPED: 'Detenido · puedes iniciar otra sesión', FINISHED: 'Fuente finalizada · puedes iniciar otra sesión',
        ERROR: 'Error · sesión detenida' })[session?.status] || 'Sin iniciar · pulsa Iniciar sesión para analizar';
  const incompatible = !referenceProfile && !ownModel;
  // Keep operational incidents visible. A prepared but unstarted V3 session
  // already has its own instruction; repeating the generic interval text below
  // it both uses space and can imply that classification has started.
  const showIntervalSummary = showSummary && (!v3 || sessionRunning || state.pending > 0 || state.inFlight > 0 ||
    ['invalid_data', 'gap', 'insufficient_data'].includes(analyticalState?.reason_code) ||
    Boolean(latest) && mode === 'replay' && ['paused', 'finished'].includes(replayState?.status));
  const conciseSession = state.inFlight > 0 ? 'Analizando segmento' : ({ IDLE: 'Sin iniciar', ARMED: 'Esperando segmento completo',
    STARTING: 'Iniciando', ACTIVE: 'Sesión activa', STOPPED: 'Detenido', FINISHED: 'Finalizado', ERROR: 'Sesión detenida por error' })[session?.status] || 'Sin iniciar';
  const sessionSummary = state.v3CreationUnconfirmed ? 'Inicio sin confirmar · revisa el servicio' : automation ? state.v3StopPending ? 'Deteniendo…'
    : state.v3StopUnconfirmed || inference.stopWarning ? 'Parada sin confirmar' : automation.status
    : compact && preparation.ready ? conciseSession : sessionLabel;
  const automaticAction = analysisAutomationAction(automation, {
    stopPending: state.v3StopPending, stopUnconfirmed: state.v3StopUnconfirmed || Boolean(inference.stopWarning), creationUnconfirmed: state.v3CreationUnconfirmed
  });
  const compactResult = compact && view?.kind === 'experimental' && ['N', 'AFIB'].includes(latest?.result?.predicted_class);
  const compareReference = v3 && isMitbihComparisonEntry(latest);
  // A bounded summary never removes accepted windows or their ECG overlays.
  // Show the greatest visible support (latest on ties) for every source;
  // all retained decisions remain available in the existing history dialog.
  const candidateSummary = [...visibleIntervals].sort((a, b) => {
    const coverage = item => visibleCandidates.coverage?.find(visible => visible.key === item.key)?.visibleDurationMs || 0;
    return coverage(b) - coverage(a) || b.endMs - a.endMs || b.key.localeCompare(a.key);
  }).slice(0, 1);
  return <section className={`inference-panel inference-compact${compact ? ' inference-operational' : ''}`} aria-labelledby="inference-title">
    <div className="metric-section-heading"><h2 id="inference-title">Análisis de ritmo</h2>{!v3 && <span className="fc-tag">Segmento: 10 s</span>}</div>
    <strong className="inference-model-name">{v3 ? 'CNN 1D multiescala · ensemble V3' : presentation.model.name}</strong>
    {v3 && <p className="rhythm-support" data-temporal-policy-ref={displayTemporalRef}
      data-temporal-state={temporalLocked && confirmedTemporal ? 'confirmed' : 'selected'}>
      {displayTemporal ? `${displayTemporal.context_seconds} s de ECG · cada ${displayTemporal.stride_seconds} s` : 'Perfil temporal no reconocido'}
    </p>}
    {v3 ? <>{!automation && (!sessionRunning || !preparation.ready) && <p className="rhythm-state" role="status">{preparation.label}</p>}
      {preparation.detail && <p className="rhythm-support">{preparation.detail}</p>}
      {preparation.retry && <button className="tool-button" onClick={inference.loadOwnModel}>Reintentar preparación</button>}
      {!automation && !sourcePreparation.canStart && <p className="rhythm-support">{sourcePreparation.label}</p>}
      {cadenceSourceIssue && <p className="rhythm-support" role="status">{cadenceSourceIssue}</p>}</>
      : <p className="rhythm-state">{incompatible ? "Sin clasificación · Perfil ADC no compatible" : presentation.model.permissionLabel}</p>}
    {ownModel && !compact && <p className="inference-scope-note">Experimental N/AFIB · {referenceProfile ? 'sin validación clínica' : 'sin validar en dispositivo'}.
      {' '}N no descarta otras alteraciones.</p>}
    {v3 && <><p className={automation ? 'analysis-auto-state' : 'rhythm-support'} data-phase={automation?.phase} role="status">{sessionSummary}</p>
      {inference.stopWarning && <p className="replay-error" role="alert">{inference.stopWarning}</p>}
      {session?.error && <p className="replay-error" role="alert">{session.error}</p>}
      {!automation && session?.status === 'ARMED' && mode === 'replay' && replayState?.status !== 'playing' && <p className="rhythm-support">Pulsa Reproducir para aportar las ventanas de esta sesión.</p>}</>}
    {ownBudgetPresentation(ownModel) && <p className="rhythm-support" role="status">{ownBudgetPresentation(ownModel)}</p>}
    {presentation.service.retry && <p className="inference-service-state has-error" role="status">{presentation.service.label} <button className="tool-button" onClick={refresh}>Reintentar conexión</button></p>}
    {showIntervalSummary && (!compact || !v3 || ['invalid_data', 'gap'].includes(analyticalState?.reason_code) ||
      ['paused', 'finished', 'loading', 'error'].includes(replayState?.status)) && <p className="rhythm-support">{presentation.interval}</p>}
    <div className={`inference-action-bar${v3 && (!automation || automaticAction) ? ' inference-action-bar-session' : ''}`}>
      {v3 && automation && automaticAction && <button type="button"
        className={`tool-button${automaticAction.kind === 'stop' ? ' session-stop' : ''}`}
        disabled={automaticAction.disabled || !automaticAction.run} aria-label={`${automaticAction.label} V3`}
        onClick={automaticAction.run}>{automaticAction.label}</button>}
      {v3 && !automation && !state.v3CreationUnconfirmed && (sessionRunning
        ? <button className="tool-button session-stop" onClick={() => inference.stopOwnSession('author_stop')}>Detener sesión</button>
        : <button className="tool-button" disabled={operation?.busy || !preparation.ready || !ownModel?.available ||
          !sourcePreparation.canStart || !cadenceAvailable || temporalLocked} onClick={onStartOwnSession}>Iniciar sesión</button>)}
      <button className="tool-button" aria-label="Configurar análisis" onClick={() => setDialog("configuration")}>Configurar</button>
      <button className="tool-button" onClick={() => setDialog("history")}>Historial</button>
    </div>
    {view && !incompatible && <div className="rhythm-result" data-window-id={latest.window.window_id}>
      <p className="rhythm-support">{compareReference ? `Registro ${latest.window.source_ref.split('/').at(-1)} · ` : 'Último recibido: '}<strong>{view.interval}</strong>{!compact && ` · ${view.heading}`}</p>
      {compareReference ? <ReferenceComparison entry={latest} criterionRows={criterionRows} referenceContext={referenceContext} />
        : <dl>{!compact && <div><dt>{view.expected.label}</dt><dd>{view.expected.text}</dd></div>}
          <div><dt>{view.outputLabel}</dt><dd className="rhythm-decision-output"
            data-result={latest.result?.status === 'available' && latest.result.result_kind === 'model' ? latest.result.predicted_class : undefined}>{compactResult ? latest.result.predicted_class : view.output}</dd></div></dl>}
      {view.eof && <p className="rhythm-support">{view.eof}</p>}
    </div>}
    {visibleIntervals.length > 0 && <section className="candidate-panel" aria-label="Ventanas candidatas visibles">
      <div className="candidate-panel-heading"><h3>En la gráfica · {visibleIntervals.length} {visibleIntervals.length === 1 ? 'ventana' : 'ventanas'}</h3>
        {visibleIntervals.length > 1
          ? <button type="button" className="candidate-history-button" onClick={() => inspectInterval(visibleIntervals.at(-1).key)}
              aria-label={`Ver las ${visibleIntervals.length} ventanas en el historial`}>Ver todas ({visibleIntervals.length})</button>
          : Number.isFinite(visibleCandidates.windowSeconds) && <span className="candidate-view-label">Vista {visibleCandidates.windowSeconds} s</span>}</div>
      <div className="candidate-actions">{candidateSummary.map((item, index) => <button type="button" className="candidate-button"
        key={item.key} onClick={() => inspectInterval(item.key)} data-start-ms={item.startMs} data-end-ms={item.endMs}
        aria-label={`Ver detalle: Posible AFIB, ${formatOriginalInterval(item.entry.window)}${visibleCandidates.partialKeys?.includes(item.key) ? ', parcialmente visible' : ''}`}
        aria-describedby={`candidate-coverage-${index}`}>
        <span className="candidate-button-title">Posible AFIB <span aria-hidden="true">↗</span></span>
        <span className="candidate-button-time">{formatOriginalInterval(item.entry.window)}{visibleCandidates.partialKeys?.includes(item.key) ? compact ? ' · parcial' : ' · vista parcial' : ''}</span>
        <span id={`candidate-coverage-${index}`}>
          <VisibleCoverage item={item} coverage={visibleCandidates.coverage?.find(visible => visible.key === item.key)} />
        </span>
      </button>)}</div>
    </section>}
    {state.dropped > 0 && <p role="status" className="replay-error">Cola llena: {state.dropped} intervalos no procesados.</p>}
    <AppDialog open={dialog === "configuration"} title="Configurar análisis" onClose={() => setDialog(null)} className="analysis-dialog">
      <label className="inference-model-select">Modelo seleccionado
        <select aria-label="Análisis seleccionado" value={modelId || ""}
          disabled={!models.length || temporalLocked || operation?.busy} onChange={event => setModelId(event.target.value)}>
          {!models.length && <option value="">Pendiente del servicio</option>}
          {modelGroups.filter(group => group.items.length).map(group => <optgroup key={group.label} label={group.label}>
            {group.items.map(model => <option value={model.id} key={model.id}>{model.id === OWN_V3_ID
              ? 'CNN 1D multiescala · ensemble V3' : modelPresentation(model).name}</option>)}
          </optgroup>)}
        </select>
      </label>
      {v3 && <>
        <p className="inference-config-summary">V3 combina tres redes convolucionales entrenadas para distinguir N y AFIB en segmentos ECG. Sus resultados se agregan mediante una regla fija.</p>
        <div className="inference-cadence-select">
          <label>Perfil temporal
            <select aria-label="Perfil de análisis" value={displayTemporalRef} disabled={temporalLocked}
              onChange={event => inference.setTemporalPolicyRef?.(event.target.value, sourceType)}>
              {V3_CONTEXT_PROFILES.map(policy => <option key={policy.ref} value={policy.ref}
                disabled={!temporalPolicyAllowed(ownModel, sourceType, policy.ref) || policy.stride_seconds === 5 && !overlapSourceCompatible}>
                Segmento {policy.context_seconds} s · Cada {policy.stride_seconds} s · {policy.stride_seconds === 10 ? 'referencia' : 'experimental'}
              </option>)}
            </select>
          </label>
          {temporalLocked && <p role="status">Detén la sesión y espera la confirmación de parada antes de cambiar el modelo o el perfil.</p>}
          {overlapUnavailable && (!sourcePreparation.canStart || cadenceSourceIssue || temporalPolicy(preference)?.stride_seconds === 5)
            && <p role="status">{overlapUnavailable}</p>}
          {!cadenceAvailable && <p role="alert">El perfil elegido no es compatible con esta fuente. Selecciona una opción disponible antes de iniciar.</p>}
        </div>
        <div className="inference-config-state">
          <strong>Estado</strong>
          <p role="status">{preparation.ready ? 'Modelo preparado' : preparation.label}</p>
          {preparation.detail && <p className="replay-error" role="status">{preparation.detail}</p>}
          <p className="inference-source-details">{sourcePreparation.label}</p>
        </div>
      </>}
      {!v3 && <><p className="inference-service-state">{presentation.service.label}</p><p>{presentation.note}</p></>}
      {ownModel && <div className="inference-config-actions">
        {(!v3 || preparation.retry) && <button type="button" className="tool-button"
          disabled={operation?.busy || (v3 ? !preparation.retry : !ownModel.authorized || ownModel.loaded || ownModel.load_allowed === false)}
          onClick={inference.loadOwnModel}>{v3 ? 'Reintentar preparación' : ownModel.loaded ? 'Modelo cargado' : 'Cargar modelo'}</button>}
        <button type="button" className="tool-button" disabled={operation?.busy} onClick={refresh}>Actualizar estado</button>
        {!v3 && ownModel.decision_policy_id && <p className="inference-analysis-note">Política: {ownModel.decision_policy_id} · {ownModel.decision_policy_sha256?.slice(0,12)}. Servicio: {ownModel.service_revision}.</p>}
        {!v3 && <p className="inference-analysis-note">{ownModel.authorized
          ? 'Se analizarán los próximos intervalos completos de la fuente seleccionada. La puntuación no equivale a una probabilidad clínica.'
          : 'El modelo aún no está autorizado o sus archivos no se han podido verificar. El análisis permanece desactivado.'}</p>}
        {operation?.error && <p role="alert" className="replay-error">{operation.error}</p>}
      </div>}
      {v3 && <>
        <details className="inference-model-explanation">
          <summary>Cómo funciona el modelo</summary>
          <p>Aprendizaje profundo · 3 redes convolucionales. Las tres reciben la misma señal preparada; se promedian sus scores AFIB y se aplica un corte fijo.</p>
          <p>Un perfil por sesión. La duración define la señal que recibe cada red y la cadencia define cuándo se analiza una nueva ventana completa.</p>
          <p>{automation
            ? 'La preparación es automática. El análisis empieza cuando una fuente autorizada avanza y aporta segmentos completos. Detener análisis mantiene la suspensión hasta que pulses Reanudar análisis, aunque cambies de fuente.'
            : 'La preparación es automática al abrir la aplicación. Cuando termine, pulsa «Iniciar sesión» en el panel de análisis para comenzar.'}</p>
          {overlapUnavailable && sourcePreparation.canStart && !cadenceSourceIssue && temporalPolicy(preference)?.stride_seconds !== 5
            && <p>{overlapUnavailable}</p>}
          {!confirmedTemporal && <p>El perfil visible es la selección para la próxima sesión. Su contrato se confirma al iniciar; todavía no acredita un análisis realizado.</p>}
          {temporalPolicy(preference)?.context_seconds === 7 && <p>Con origen cero, el primer soporte es de 3 a 10 s; después, de 8 a 15 s. Un inicio posterior espera al siguiente soporte completo de la rejilla original.</p>}
        </details>
        <details className="inference-analysis-note">
          <summary>Limitaciones y evaluación</summary>
          <p>{presentation.note}</p>
          <p>Los pesos se entrenaron con segmentos de 10 s. Los segmentos de 5 y 7 s son transferencia experimental de esos mismos pesos. La duración y la cadencia no garantizan un tiempo de detección.</p>
          <p>La puntuación AFIB combina las salidas de las tres redes; no es una probabilidad clínica calibrada.</p>
          <p>En la evaluación de desarrollo, 28 ventanas anotadas como N se clasificaron como AFIB: no se alcanzó el objetivo de un máximo de 20 falsos positivos.
            Los datos se reutilizaron durante el desarrollo; no constituyen una evaluación independiente de test.
            Estas cifras históricas de desarrollo no son una evaluación de eficacia de cada perfil nuevo.</p>
          {compact && view && <div className="inference-source-details">{!compareReference && <><strong>{view.expected.label} · {view.interval}</strong><p>{view.expected.text}</p></>}
            <p>La referencia anotada se consulta por separado; no es la predicción del modelo. También está disponible en el historial.</p></div>}
        </details>
      </>}
      {overlaySelection && <details className="candidate-legend"><summary>Explicación de ventanas AFIB</summary>
        <p>Las zonas resaltadas representan ventanas clasificadas como posible AFIB. No delimitan necesariamente el inicio o final de un episodio.</p>
        <p>Los recuadros señalan ventanas candidatas a AFIB, no el inicio y final de un episodio clínico.
          Las ventanas pueden solaparse; cada salida se conserva por separado y no cuenta como un episodio nuevo.
          Los bordes abiertos indican que parte del intervalo queda fuera de la vista.
          Sin resaltado no significa ritmo normal ni análisis realizado.</p>
        <p>Las vistas de 5, 8, 10 y 20 s solo cambian el tramo visible.
          El análisis utiliza la duración y la cadencia del perfil confirmado para cada sesión.
          Cada barra lateral representa un intervalo completo; la parte coloreada corresponde a la señal visible.
          Los huecos se conservan. La barra no expresa probabilidad ni duración de una arritmia.</p></details>}
      {v3 && <details className="inference-technical-details">
        <summary>Información técnica avanzada</summary>
        <p><strong>OwnRhythmNet C1</strong>: red neuronal convolucional 1D residual multiescala, desarrollada en PyTorch para clasificar segmentos de ECG en N o AFIB.</p>
        <p>El ensemble combina tres redes entrenadas con semillas 42, 43 y 44 (épocas 6, 5 y 13). Cada red tiene 54.634 parámetros; el conjunto, 163.902. Se aplica el corte fijo 0,21533401574318606.</p>
        <p>Es aprendizaje profundo convolucional. No utiliza una arquitectura Transformer. La versión v3 identifica esta combinación y su política de decisión; no implica un nuevo entrenamiento.</p>
        <p className="inference-service-state">{presentation.service.label}</p>
        <div className="inference-source-details"><p>{selectedSourceLabel}</p>
          {latest && <p>{latest.model_version} · {session?.source_label || 'Fuente de la sesión'} · sesión {latest.session_id?.slice(0, 8)}</p>}
          {ownModel?.decision_policy_id && <p>Política: {ownModel.decision_policy_id} · {ownModel.decision_policy_sha256}. Servicio: {ownModel.service_revision}.</p>}
          {ownModel?.version && <p>Versión del modelo: {ownModel.version}{ownModel.hash && ` · SHA-256: ${ownModel.hash}`}</p>}
        </div>
      </details>}
      {!v3 && !ownModel && mode === "replay" && sourceKind === "reference" && inference.prepareComparison && <details className="inference-comparison-controls"><summary>Pruebas técnicas de integración</summary>
        <p className="inference-analysis-note">Comprobación offline/web: cuatro intervalos, dos vías y ocho operaciones como máximo. No evalúa eficacia clínica.</p>
        <button type="button" className="tool-button" disabled={operation?.busy || comparison?.activated}
          onClick={() => inference.prepareComparison("artificial")}>Preparar comparación artificial</button>
        <button type="button" className="tool-button" disabled={operation?.busy || comparison?.activated || !realModel?.authorized}
          onClick={() => inference.prepareComparison("real")}>Preparar comparación real autorizada</button>
        {!realModel?.authorized && <p className="inference-analysis-note">La comparación real permanece pendiente de sus permisos específicos.</p>}
        {comparison?.activated && <>
          <p role="status" className="inference-analysis-note">{comparison.descriptor?.kind === "fixture" ? "Datos y pesos fabricados" : "Campaña real delimitada"} · {campaignLabels[campaignStatus] || "Estado sin verificar"}.
            {Number.isSafeInteger(comparison.campaign?.forwards_reserved) ? ` Operaciones consumidas: ${comparison.campaign.forwards_reserved}/8.` : " Consumo sin acreditar."}</p>
          <button type="button" className="tool-button" disabled={operation?.busy || comparisonModel?.loaded || ["STOPPED", "BLOCKED", "FAILED", "COMPLETED"].includes(campaignStatus)}
            onClick={inference.loadComparisonModel}>Cargar modelo de comparación</button>
          <button type="button" className="tool-button" disabled={operation?.busy || !comparisonModel?.loaded || ["STOPPED", "BLOCKED", "FAILED", "COMPLETED"].includes(campaignStatus)}
            onClick={() => { if (window.confirm("Ejecutar las cuatro operaciones offline de la campaña identificada. Los consumos no se reinician, incluso si una operación falla.")) inference.runOfflineComparison(); }}>Ejecutar vía offline</button>
          <p className="inference-analysis-note">Carga cada referencia y pulsa Reproducir para la vía web. La carga del archivo por sí sola no ejecuta el modelo. Las repeticiones consultan resultados conservados.</p>
          {(comparison.sources || []).map((source, index) => <button type="button" className="tool-button" key={source.fragments?.[0]?.signal?.identity?.source_id || index}
            disabled={operation?.busy || ["STOPPED", "BLOCKED", "FAILED"].includes(campaignStatus)}
            onClick={() => onLoadComparisonSource?.(source)}>Cargar caso {source.fragments?.[0]?.signal?.identity?.record_id || index + 1} de comparación</button>)}
          {comparison.campaign?.pairs?.length > 0 && <ul className="inference-analysis-note">{comparison.campaign.pairs.map(pair =>
            <li key={pair.pair_id || pair.window_id}>{pair.binding?.record_id} · {(pair.binding?.start_tick || 0) / 360}–{(pair.binding?.end_tick || 0) / 360} s: {pair.status === "PASS" ? "Vías coincidentes" : pair.status === "FAILED" ? "Discrepancia" : "Falta una vía"}</li>)}</ul>}
        </>}
        {operation?.busy && <p role="status" className="inference-analysis-note">Operación de comparación en curso…</p>}
        {operation?.error && <p role="alert" className="replay-error">{operation.error}</p>}
      </details>}
      {presentation.simulatorId && <details className="inference-simulator-controls"><summary>Prueba con simulador</summary>
        <p className="inference-analysis-note">Cambiar al simulador habilita una prueba de integración con salidas A/B, sin clasificación clínica.</p>
        <button type="button" className="tool-button" onClick={() => setModelId(presentation.simulatorId)}>Usar simulador con este ejemplo</button>
      </details>}
    </AppDialog>
    <AppDialog open={dialog === "history"} title="Historial de intervalos" onClose={() => setDialog(null)} className="history-dialog">
      <p>Por orden de llegada, conservando el tiempo original y la política de cada resultado. Las ventanas solapadas pueden discrepar; no son episodios independientes. Intervalos anteriores no representan el estado actual.</p>
      {latest && <p>Último intervalo recibido</p>}
      {latest && <ol className="interval-results"><IntervalResult entry={latest} example={example} analyticalState={analyticalState} models={models}
        overlay={overlaySelection?.entries.find(item => item.key === arrhythmiaEntryKey(latest))}
        inspectionRequest={inspectionRequest} historyOpen={dialog === 'history'} criterionRows={criterionRows} referenceContext={referenceContext} /></ol>}
      <p>Intervalos anteriores retenidos</p>
      <RetainedHistory results={results} example={example} models={models}
        overlaySelection={overlaySelection} inspectionRequest={inspectionRequest} historyOpen={dialog === 'history'}
        criterionRows={criterionRows} referenceContext={referenceContext}
        eofSource={eof ? analyticalState.source_ref : null} eofEpoch={eof ? analyticalState.signal_epoch_id : null}
        eofClock={eof ? analyticalState.clock_id : null} eofExecution={eof ? analyticalState.execution_id : null}
        eofTick={eof ? analyticalState.data_complete_until_tick : null} eofScale={eof ? analyticalState.window_policy?.ticks_per_second : null} />
      {state.discardedHistory > 0 && <p>Historial acotado: {state.discardedHistory} intervalos anteriores retirados.</p>}
      {state.previousResults?.length > 0 && <><p>Sesiones v3 anteriores · resultados históricos, no corresponden a la fuente actual</p>
        <ol className="interval-results">{state.previousResults.slice().reverse().map(entry =>
          <IntervalResult key={`${entry.session_id || ''}:${entry.window.execution_id}:${entry.window.window_id}:${entry.result.result_id || entry.result.detail_code}`}
            entry={entry} example={null} analyticalState={null} models={models} />)}</ol>
        <p>La vista conserva los últimos 30 resultados anteriores. El registro completo de las sesiones permanece en el servicio local.</p></>}
    </AppDialog>
  </section>;
}
