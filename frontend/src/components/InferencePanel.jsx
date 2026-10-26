const REASONS = {
  warming_up: "Acumulando muestras", insufficient_data: "Ventana incompleta", gap: "Discontinuidad en la señal",
  invalid_data: "Datos o reloj no acreditados", incompatible_input: "Clasificación no habilitada para este perfil",
  source_changed: "Fuente cambiada", reset: "Reproducción reiniciada", inference_error: "No se pudo obtener el resultado"
};
const DETAILS = {
  model_not_authorized: "Modelo real pendiente de autorización", source_not_authorized: "Fuente pendiente de autorización",
  queue_full: "Cola llena: intervalo no procesado", timeout: "Tiempo de respuesta agotado",
  response_identity_mismatch: "Respuesta descartada: identidad incompatible",
  backend_unavailable: "Backend sin conexión", service_unavailable: "Servicio no disponible",
  adc_profile_not_authorized: "Clasificación no habilitada para ADC", profile_not_authorized: "Clasificación no habilitada para este perfil",
  network_error: "Conexión con el servicio interrumpida", response_mismatch: "Respuesta descartada por identidad incompatible"
};
export function InferencePanel({ inference, artificial = false, analyticalState }) {
  const { serviceState, state, modelId, setModelId, refresh } = inference;
  const models = serviceState.capabilities?.models || [];
  const results = state.results || [];
  const networkProblem = serviceState.status !== "ready" && serviceState.status !== "loading";
  const statusText = {
    loading: "Consultando servicio…", ready: "Servicio disponible · modelo real pendiente de autorización",
    backend_unavailable: "Backend sin conexión. Comprueba npm start.",
    route_unavailable: "Backend sin las rutas de inferencia. Reinicia npm start.",
    incompatible_service: "Versión del servicio incompatible. Reinicia backend y frontend.",
    invalid_response: "El servicio devolvió una respuesta no válida.", service_error: "El servicio no pudo atender la consulta."
  }[serviceState.status] || "Servicio pendiente de comprobación";
  function renderResult(entry) {
    const w = entry.window;
    const result = entry.result;
    const hz = w.ticks_per_second || 1000;
    const interval = `[${(w.start_tick / hz).toFixed(2)}, ${(w.end_tick / hz).toFixed(2)}) s`;
    const label = result.technical_label || DETAILS[result.detail_code] || REASONS[result.reason_code] || "No disponible";
    return <li key={`${w.execution_id}:${w.window_id}:${entry.model_id}`} className="interval-result" data-window-id={w.window_id}>
      <div className="interval-result-heading"><strong>{interval}</strong><span>{result.status === "available" ? "Resultado técnico" : "Sin clasificación"}</span></div>
      <dl>
        <div><dt>Referencia {artificial ? "artificial" : "anotada"}</dt><dd>{entry.expected?.expected_label || "Sin referencia"}</dd></div>
        <div><dt>{result.technical_label ? "Salida de prueba" : "Disponibilidad"}</dt><dd>{label}</dd></div>
      </dl>
    </li>;
  }
  return <section className="inference-panel" aria-labelledby="inference-title">
    <div className="metric-section-heading"><div><span className="section-eyebrow">Intervalos de 10 segundos</span><h2 id="inference-title">Resultados por intervalo</h2></div></div>
    <p className={`inference-service-state ${networkProblem ? "has-error" : ""}`} role="status">{statusText}</p>
    {networkProblem && <button className="tool-button" type="button" onClick={refresh}>Comprobar conexión</button>}
    <label className="inference-model-select">Motor
      <select aria-label="Motor de resultados" value={modelId || ""} disabled={!models.length} onChange={event => setModelId(event.target.value)}>
        {!models.length && <option value="">Pendiente del servicio</option>}
        {models.map(model => <option value={model.id} key={model.id}>{model.label || model.id}{model.kind !== "fixture" ? " · no autorizado" : ""}</option>)}
      </select>
    </label>
    <p className="inference-source-note">{artificial ? "Salida artificial para comprobar la integración; no es una predicción N/AFIB." : "No se envían capturas ni señales reales al motor de ejemplo."}</p>
    {results.length ? <>
      <ol className="interval-results">{results.slice(-3).reverse().map(renderResult)}</ol>
      {results.length > 3 && <details className="inference-history"><summary>Intervalos anteriores ({results.length - 3})</summary><ol className="interval-results">{results.slice(0, -3).reverse().map(renderResult)}</ol></details>}
    </> : <p className="inference-empty">{analyticalState?.reason_code === "invalid_data" ? REASONS.invalid_data : "Aún no hay intervalos emitidos. Reproduce una fuente; no se presume un ritmo normal."}</p>}
    {(state.dropped > 0 || state.discardedHistory > 0) && <p role="status" className="replay-error">Cola saturada: {state.dropped}. Intervalos antiguos retirados del panel: {state.discardedHistory}.</p>}
    <details className="inference-details"><summary>Detalle técnico</summary>
      <dl className="technical-inline-grid"><div><dt>En cola</dt><dd>{state.pending}</dd></div><div><dt>En curso</dt><dd>{state.inFlight}</dd></div><div><dt>Generación</dt><dd>{state.generation}</dd></div></dl>
      <p>La ventana visible del gráfico no cambia los intervalos analíticos. Cada resultado conserva su soporte y su ejecución.</p>
      {results.at(-1) && <pre>{JSON.stringify({ identity: results.at(-1).binding, model: results.at(-1).model_id, reason: results.at(-1).result.reason_code, detail: results.at(-1).result.detail_code }, null, 2)}</pre>}
    </details>
  </section>;
}
