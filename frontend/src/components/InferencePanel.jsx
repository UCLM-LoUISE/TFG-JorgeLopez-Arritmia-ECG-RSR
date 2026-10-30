import { AppDialog } from "./AppDialog";
import { memo, useState } from "react";
import { analysisPresentation, intervalPresentation, modelPresentation, ownBudgetPresentation } from "../lib/inferencePresentation.js";

function IntervalResult({ entry, example, analyticalState, models }) {
  const view = intervalPresentation(entry, { example, analyticalState, models });
  return <li className="interval-result" data-window-id={entry.window.window_id} data-result-kind={view.kind}>
    <div className="interval-result-heading"><strong>{view.interval}</strong><span>{view.heading}</span></div>
    <dl>
      <div><dt>{view.expected.label}</dt><dd>{view.expected.text}</dd></div>
      <div><dt>Análisis</dt><dd>{view.modelName}</dd></div>
      {entry.decision_policy_id && <div><dt>Política de decisión</dt><dd>{entry.decision_policy_id} · {entry.decision_policy_sha256?.slice(0,12)}</dd></div>}
      <div><dt>{view.outputLabel}</dt><dd>{view.output}</dd></div>
    </dl>
    {view.eof && <p className="interval-result-note">{view.eof}</p>}
  </li>;
}

// A playback frame changes the visible cursor and sample counters, not this
// bounded retained history. Only new results, capabilities, source or accredited
// EOF metadata require rebuilding its cards; native details has no reset handler.
const RetainedHistory = memo(function RetainedHistory({ results, example, models,
  eofSource, eofEpoch, eofClock, eofExecution, eofTick, eofScale }) {
  const analyticalState = eofTick == null ? null : { end_of_source: true,
    source_ref: eofSource, signal_epoch_id: eofEpoch, clock_id: eofClock, execution_id: eofExecution,
    data_complete_until_tick: eofTick, window_policy: { ticks_per_second: eofScale } };
  return <ol className="interval-results">{results.slice(0, -1).reverse().map(entry =>
    <IntervalResult key={`${entry.window.execution_id}:${entry.window.window_id}:${entry.model_id}:${entry.decision_policy_sha256 || ''}`}
      entry={entry} example={example} analyticalState={analyticalState} models={models} />)}</ol>;
});

export function InferencePanel({ inference, mode, sourceKind, referenceProfile = false, example,
  analyticalState, replayState, sampleCount, onLoadComparisonSource }) {
  const [dialog, setDialog] = useState(null);
  const { serviceState, state, modelId, setModelId, refresh } = inference;
  const models = serviceState.capabilities?.models || [];
  const results = state.results || [];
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
  const incompatible = !referenceProfile && !ownModel;
  return <section className="inference-panel" aria-labelledby="inference-title">
    <div className="metric-section-heading"><h2 id="inference-title">Análisis de ritmo</h2><span className="fc-tag">Ventanas de 10 s</span></div>
    <strong className="inference-model-name">{presentation.model.name}</strong>
    <p className="rhythm-state">{incompatible ? "Sin clasificación · Perfil ADC no compatible" : presentation.model.permissionLabel}</p>
    {ownModel && <p className="rhythm-support">Clasificación experimental N/AFIB. Transferencia al dispositivo sin eficacia evaluada; N no descarta otras alteraciones.</p>}
    {ownBudgetPresentation(ownModel) && <p className="rhythm-support" role="status">{ownBudgetPresentation(ownModel)}</p>}
    {presentation.service.retry && <p className="inference-service-state has-error" role="status">{presentation.service.label} <button className="tool-button" onClick={refresh}>Reintentar conexión</button></p>}
    {showSummary && <p className="rhythm-support">{presentation.interval}</p>}
    {view && !incompatible && <div className="rhythm-result" data-window-id={latest.window.window_id}>
      <p className="rhythm-support">Último recibido: <strong>{view.interval}</strong> · {view.heading}</p>
      <dl><div><dt>{view.expected.label}</dt><dd>{view.expected.text}</dd></div>
        <div><dt>{view.outputLabel}</dt><dd>{view.output}</dd></div></dl>
      {view.eof && <p className="rhythm-support">{view.eof}</p>}
    </div>}
    {state.dropped > 0 && <p role="status" className="replay-error">Cola llena: {state.dropped} intervalos no procesados.</p>}
    <div className="rhythm-actions"><button className="tool-button" onClick={() => setDialog("configuration")}>Configurar análisis</button>
      <button className="tool-button" onClick={() => setDialog("history")}>Historial</button></div>
    <AppDialog open={dialog === "configuration"} title="Configurar análisis" onClose={() => setDialog(null)} className="analysis-dialog">
      <p className="inference-service-state">{presentation.service.label}</p>
      <p>{presentation.note}</p>
      <label className="inference-model-select">Análisis seleccionado
        <select aria-label="Análisis seleccionado" value={modelId || ""} disabled={!models.length} onChange={event => setModelId(event.target.value)}>
          {!models.length && <option value="">Pendiente del servicio</option>}
          {models.map(model => <option value={model.id} key={model.id}>{modelPresentation(model).name}</option>)}
        </select>
      </label>
      {ownModel && <><button type="button" className="tool-button" disabled={operation?.busy || !ownModel.authorized || ownModel.loaded || ownModel.load_allowed === false}
        onClick={inference.loadOwnModel}>{ownModel.loaded?'Modelo propio cargado':'Cargar modelo propio'}</button>
        <button type="button" className="tool-button" disabled={operation?.busy} onClick={refresh}>Actualizar estado</button>
        {ownModel.decision_policy_id && <p className="inference-analysis-note">Política: {ownModel.decision_policy_id} · {ownModel.decision_policy_sha256?.slice(0,12)}. Servicio: {ownModel.service_revision}.</p>}
        <p className="inference-analysis-note">{ownModel.authorized ? 'Solo se clasificarán nuevas ventanas completas de la fuente seleccionada. Los valores de softmax no son probabilidades clínicas calibradas.' : 'Artefacto representativo pendiente o integridad no acreditada. No se ejecuta inferencia.'}</p>
        {operation?.error && <p role="alert" className="replay-error">{operation.error}</p>}</>}
      {!ownModel && mode === "replay" && sourceKind === "reference" && inference.prepareComparison && <div className="inference-comparison-controls">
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
      </div>}
      {presentation.simulatorId && <>
        <p className="inference-analysis-note">Cambiar al simulador habilita una prueba de integración con salidas A/B, sin clasificación clínica.</p>
        <button type="button" className="tool-button" onClick={() => setModelId(presentation.simulatorId)}>Usar simulador con este ejemplo</button>
      </>}
    </AppDialog>
    <AppDialog open={dialog === "history"} title="Historial de intervalos" onClose={() => setDialog(null)} className="history-dialog">
      <p>Por orden de llegada, conservando el tiempo original. Intervalos anteriores no representan el estado actual.</p>
      {latest && <p>Último intervalo recibido</p>}
      {latest && <ol className="interval-results"><IntervalResult entry={latest} example={example} analyticalState={analyticalState} models={models} /></ol>}
      <p>Intervalos anteriores retenidos</p>
      <RetainedHistory results={results} example={example} models={models}
        eofSource={eof ? analyticalState.source_ref : null} eofEpoch={eof ? analyticalState.signal_epoch_id : null}
        eofClock={eof ? analyticalState.clock_id : null} eofExecution={eof ? analyticalState.execution_id : null}
        eofTick={eof ? analyticalState.data_complete_until_tick : null} eofScale={eof ? analyticalState.window_policy?.ticks_per_second : null} />
      {state.discardedHistory > 0 && <p>Historial acotado: {state.discardedHistory} intervalos anteriores retirados.</p>}
    </AppDialog>
  </section>;
}
