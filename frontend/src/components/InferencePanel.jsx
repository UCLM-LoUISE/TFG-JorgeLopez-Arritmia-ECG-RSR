import { analysisPresentation, intervalPresentation, modelPresentation } from "../lib/inferencePresentation.js";

export function InferencePanel({ inference, mode, sourceKind, referenceProfile = false, example,
  analyticalState, replayState, sampleCount }) {
  const { serviceState, state, modelId, setModelId, refresh } = inference;
  const models = serviceState.capabilities?.models || [];
  const results = state.results || [];
  const presentation = analysisPresentation({ inference, mode, sourceKind, referenceProfile, example,
    analyticalState, replayState, sampleCount });
  function renderResult(entry) {
    const view = intervalPresentation(entry, { example, analyticalState, models });
    return <li key={`${entry.window.execution_id}:${entry.window.window_id}:${entry.model_id}`}
      className="interval-result" data-window-id={entry.window.window_id} data-result-kind={view.kind}>
      <div className="interval-result-heading"><strong>{view.interval}</strong><span>{view.heading}</span></div>
      <dl>
        <div><dt>{view.expected.label}</dt><dd>{view.expected.text}</dd></div>
        <div><dt>Análisis</dt><dd>{view.modelName}</dd></div>
        <div><dt>{view.outputLabel}</dt><dd>{view.output}</dd></div>
      </dl>
      {view.eof && <p className="interval-result-note">{view.eof}</p>}
    </li>;
  }
  return <section className="inference-panel" aria-labelledby="inference-title">
    <div className="metric-section-heading"><div><span className="section-eyebrow">Intervalos de 10 segundos</span><h2 id="inference-title">Resultados por intervalo</h2></div></div>
    <p className={`inference-service-state ${presentation.service.retry ? "has-error" : ""}`} role="status">{presentation.service.label}</p>
    {presentation.service.retry && <button className="tool-button" type="button" onClick={refresh}>Reintentar conexión</button>}
    <dl className="inference-context">
      <div className="inference-context-row"><dt>Fuente</dt><dd>{presentation.source.label}</dd></div>
    </dl>
    <label className="inference-model-select">Análisis seleccionado
      <select aria-label="Análisis seleccionado" value={modelId || ""} disabled={!models.length} onChange={event => setModelId(event.target.value)}>
        {!models.length && <option value="">Pendiente del servicio</option>}
        {models.map(model => {
          const view = modelPresentation(model);
          return <option value={model.id} key={model.id}>{view.name} · {view.permissionLabel.toLowerCase()}</option>;
        })}
      </select>
    </label>
    <p className="inference-analysis-note">{presentation.note}</p>
    {presentation.simulatorId && <button type="button" className="tool-button" onClick={() => setModelId(presentation.simulatorId)}>
      Usar simulador con este ejemplo
    </button>}
    {presentation.simulatorId && <p className="inference-analysis-note">Esta elección habilita una prueba de integración con salidas A/B, sin clasificación clínica.</p>}
    {results.length ? <>
      <p className="inference-order-note">Últimos recibidos, por orden de llegada. Cada tarjeta conserva su tiempo original.</p>
      <ol className="interval-results">{results.slice(-3).reverse().map(renderResult)}</ol>
      {results.length > 3 && <details className="inference-history"><summary>Intervalos anteriores ({results.length - 3})</summary><ol className="interval-results">{results.slice(0, -3).reverse().map(renderResult)}</ol></details>}
      {(state.pending > 0 || state.inFlight > 0) && <p className="inference-empty" role="status">Esperando resultados de intervalos ya disponibles.</p>}
    </> : <p className="inference-empty">{presentation.interval}</p>}
    {state.dropped > 0 && <p role="status" className="replay-error">Cola llena: {state.dropped} intervalos no procesados.</p>}
    {state.discardedHistory > 0 && <p className="inference-order-note">El historial está acotado. {state.discardedHistory} intervalos antiguos retirados de esta vista.</p>}
  </section>;
}
