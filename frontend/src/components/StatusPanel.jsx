import { deriveAnalysisDisplay } from "../lib/ecgUiPolicy";
import { isPulseEstimateStale } from "../lib/ecgPulse";

function formatNumber(value) {
  return Number.isFinite(value) ? `${Math.round(value)}` : null;
}

function Reading({ detail, label, unit, value }) {
  const hasValue = value !== null;
  return (
    <div className={hasValue ? "compact-reading" : "compact-reading is-empty"}>
      <span>{label}</span>
      {hasValue ? <strong>{value}<small>{unit}</small></strong>
        : <strong className="empty-reading-label">Pendiente</strong>}
      <p>{detail}</p>
    </div>
  );
}

export function StatusPanel({
  connection,
  children,
  referenceProfile = false,
  dataSourceMode = "live",
  lastSample,
  monitorStats,
  pulseEstimate,
  replayState,
  now = Date.now()
}) {
  const isReplay = dataSourceMode === "replay";
  const staleEstimate = !isReplay && isPulseEstimateStale(monitorStats.lastReceivedAt, now);
  const currentValue = formatNumber(lastSample?.value);
  const pulseValue = staleEstimate ? null : formatNumber(pulseEstimate?.pulseBpm);
  const rrValue = staleEstimate ? null : formatNumber(pulseEstimate?.latestRrMs);
  const hasEstimate = pulseValue !== null;
  const insufficientQuality = staleEstimate || pulseEstimate?.quality?.sufficient === false;
  const hasSamples = monitorStats.bufferCount > 0 || Boolean(lastSample);
  const peakCount = Number.isFinite(pulseEstimate?.peakCount) ? pulseEstimate.peakCount : 0;
  const intervalsUsed = Number.isFinite(pulseEstimate?.intervalsUsed) ? pulseEstimate.intervalsUsed : 0;
  const hasRecentRange = Number.isFinite(monitorStats?.spread);
  const technicalError = !isReplay && connection.websocketConnected
    ? connection.error || connection.lastMqttError : null;
  const analysisState = deriveAnalysisDisplay({
    pulseBpm: staleEstimate ? null : pulseEstimate?.pulseBpm,
    peakCount, bufferCount: monitorStats.bufferCount
  });
  const pulseDetail = hasEstimate
    ? `Basado en ${intervalsUsed} ${intervalsUsed === 1 ? "intervalo R-R aceptado" : "intervalos R-R aceptados"} por el algoritmo.`
    : hasSamples
      ? staleEstimate ? "No hay recepción reciente; la estimación anterior ha caducado."
        : insufficientQuality ? pulseEstimate.quality.reason
          : "Se requieren al menos tres intervalos R-R consecutivos aceptables en señal continua."
      : isReplay
        ? replayState.status === "loading" ? "Preparando la captura."
          : replayState.status === "error" ? "Captura no disponible. Revisa el error de importación."
            : replayState.loadedCount > 0
              ? replayState.status === "finished" ? "Reproducción finalizada; sin estimación de pulso disponible."
                : replayState.status === "paused" ? "Reproducción pausada; todavía no hay intervalos para estimar."
                  : replayState.status === "playing" ? "Esperando intervalos R-R aceptables de la captura."
                    : "Captura preparada. Pulsa Reproducir para estimar el pulso."
              : "Selecciona una captura para estimar el pulso durante su reproducción."
        : "Esperando señal del dispositivo.";
  const peaksSummary = staleEstimate && hasSamples ? "Estimación caducada"
    : insufficientQuality && hasSamples ? "Señal insuficiente para estimar"
      : analysisState.label;

  return (
    <aside className="metrics-panel" aria-label="Análisis y contexto de la señal">
      {referenceProfile ? <>
        {children}
        <p className="reference-pulse-note">El pulso y los marcadores ADC no se aplican a esta referencia MLII.</p>
      </> : <>
        {technicalError && <section className="metrics-alert" role="alert" aria-labelledby="technical-alert-title">
          <h2 id="technical-alert-title">Incidencia de adquisición</h2>
          <p>{technicalError}</p>
        </section>}
        <section className={`pulse-metric ${hasEstimate ? "has-reading" : "is-empty"}`} aria-labelledby="pulse-title">
          <div className="metric-section-heading">
            <div>
              <span className="section-eyebrow">Frecuencia estimada</span>
              <h2 id="pulse-title">Pulso</h2>
            </div>
            <span className="experimental-tag">Algoritmo en pruebas</span>
          </div>
          {hasEstimate ? <div className="large-reading"><strong>{pulseValue}</strong><span>bpm</span></div>
            : <div className="large-reading is-empty" aria-label="Sin estimación de pulso">
              <strong>{hasSamples && insufficientQuality ? "Sin estimación" : "Pendiente"}</strong>
            </div>}
          <p className="pulse-explanation">{pulseDetail}</p>
        </section>
        <section className="paired-metrics" aria-label="Intervalo R-R y valor ADC">
          <Reading detail={rrValue !== null ? "Aceptado por el algoritmo" : "Sin intervalo aceptado"}
            label="Último R-R" unit=" ms" value={rrValue} />
          <Reading detail={currentValue !== null ? "Valor crudo sin calibrar" : "Sin muestra en el visor"}
            label="ADC actual" unit=" ADC" value={currentValue} />
        </section>
        <section className="estimation-detail compact-estimation" aria-labelledby="estimate-detail-title">
          <div className="metric-section-heading">
            <h2 id="estimate-detail-title">Picos e intervalos</h2>
            <span className={`analysis-pill ${analysisState.tone}`}>{peaksSummary}</span>
          </div>
          <details className="peak-details">
            <summary>Ver recuentos y alcance</summary>
            {hasSamples ? <dl className="analysis-metrics">
              <div><dt>Candidatos de pico</dt><dd>{peakCount}</dd></div>
              <div><dt>Intervalos aceptados</dt><dd>{intervalsUsed}</dd></div>
              <div><dt>Rango ADC reciente</dt><dd>{hasRecentRange ? `${Math.round(monitorStats.spread)} niveles` : "Calculando"}</dd></div>
            </dl> : <p>No hay muestras en el visor para calcular los recuentos.</p>}
            <p className="method-caveat">Marcadores orientativos sobre ADC crudo; no equivalen a una detección QRS clínica.</p>
          </details>
        </section>
        {children}
      </>}
    </aside>
  );
}
