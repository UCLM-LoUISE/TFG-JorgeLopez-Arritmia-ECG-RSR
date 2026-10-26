import { memo } from "react";
import { analysisPresentation, intervalPresentation, modelPresentation } from "../lib/inferencePresentation.js";

function IntervalResult({ entry, example, analyticalState, models }) {
  const view = intervalPresentation(entry, { example, analyticalState, models });
  return <li className="interval-result" data-window-id={entry.window.window_id} data-result-kind={view.kind}>
    <div className="interval-result-heading"><strong>{view.interval}</strong><span>{view.heading}</span></div>
    <dl>
      <div><dt>{view.expected.label}</dt><dd>{view.expected.text}</dd></div>
      <div><dt>Análisis</dt><dd>{view.modelName}</dd></div>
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
    <IntervalResult key={`${entry.window.execution_id}:${entry.window.window_id}:${entry.model_id}`}
      entry={entry} example={example} analyticalState={analyticalState} models={models} />)}</ol>;
});

export function InferencePanel({ inference, mode, sourceKind, referenceProfile = false, example,
  analyticalState, replayState, sampleCount }) {
  const { serviceState, state, modelId, setModelId, refresh } = inference;
  const models = serviceState.capabilities?.models || [];
  const results = state.results || [];
  const presentation = analysisPresentation({ inference, mode, sourceKind, referenceProfile, example,
    analyticalState, replayState, sampleCount });
  const latest = results.at(-1);
  const eof = analyticalState?.end_of_source === true;
  const showSummary = !latest || state.pending > 0 || state.inFlight > 0 ||
    ["invalid_data", "gap"].includes(analyticalState?.reason_code) ||
    mode === "replay" && (replayState?.error || ["loading", "paused", "finished", "error"].includes(replayState?.status));
  return <section className="inference-panel" aria-labelledby="inference-title">
    <div className="metric-section-heading"><div><span className="section-eyebrow">Intervalos de 10 segundos</span><h2 id="inference-title">Resultados por intervalo</h2></div></div>
    <div className="inference-model-summary">
      <span className="inference-model-label">Análisis seleccionado</span>
      <strong className="inference-model-name">{presentation.model.name}</strong>
      <span className="inference-model-permission">{presentation.model.permissionLabel}</span>
    </div>
    <p className={`inference-service-state ${presentation.service.retry ? "has-error" : ""}`} role="status">{presentation.service.label}</p>
    {presentation.service.retry && <button className="tool-button" type="button" onClick={refresh}>Reintentar conexión</button>}
    <p className="inference-source-summary">{presentation.source.label}</p>
    <p className="inference-analysis-note">{presentation.note}</p>
    <details className="inference-configuration">
      <summary>Configurar análisis</summary>
      <label className="inference-model-select">Análisis seleccionado
        <select aria-label="Análisis seleccionado" value={modelId || ""} disabled={!models.length} onChange={event => setModelId(event.target.value)}>
          {!models.length && <option value="">Pendiente del servicio</option>}
          {models.map(model => <option value={model.id} key={model.id}>{modelPresentation(model).name}</option>)}
        </select>
      </label>
      {presentation.simulatorId && <>
        <p className="inference-analysis-note">Cambiar al simulador habilita una prueba de integración con salidas A/B, sin clasificación clínica.</p>
        <button type="button" className="tool-button" onClick={() => setModelId(presentation.simulatorId)}>Usar simulador con este ejemplo</button>
      </>}
    </details>
    {showSummary && <p className="inference-empty">{presentation.interval}</p>}
    {latest ? <>
      <p className="inference-order-note">Último intervalo recibido, por orden de llegada. Conserva su tiempo original.</p>
      <ol className="interval-results inference-latest"><IntervalResult entry={latest} example={example} analyticalState={analyticalState} models={models} /></ol>
      {results.length > 1 && <details className="inference-history">
        <summary>Historial de intervalos ({results.length - 1})</summary>
        <p className="inference-order-note">Intervalos anteriores retenidos, del último al primero.</p>
        <RetainedHistory results={results} example={example} models={models}
          eofSource={eof ? analyticalState.source_ref : null} eofEpoch={eof ? analyticalState.signal_epoch_id : null}
          eofClock={eof ? analyticalState.clock_id : null} eofExecution={eof ? analyticalState.execution_id : null}
          eofTick={eof ? analyticalState.data_complete_until_tick : null} eofScale={eof ? analyticalState.window_policy?.ticks_per_second : null} />
      </details>}
    </> : null}
    {state.dropped > 0 && <p role="status" className="replay-error">Cola llena: {state.dropped} intervalos no procesados.</p>}
    {state.discardedHistory > 0 && <p className="inference-order-note">El historial está acotado. {state.discardedHistory} intervalos antiguos retirados de esta vista.</p>}
  </section>;
}
