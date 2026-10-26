import {
  deriveAnalysisDisplay,
  deriveEmptyContextDisplay
} from "../lib/ecgUiPolicy";
import { isPulseEstimateStale } from "../lib/ecgPulse";

function formatNumber(value) {
  return Number.isFinite(value) ? `${Math.round(value)}` : null;
}

function formatRelativeTime(value, now, isReplay) {
  if (!value) {
    return isReplay ? "Replay aún no iniciado" : "Aún sin recepción";
  }

  const timestamp = new Date(value).getTime();

  if (!Number.isFinite(timestamp)) {
    return "Fecha no disponible";
  }

  const elapsedSeconds = Math.max(0, Math.round((now - timestamp) / 1000));

  if (elapsedSeconds < 2) {
    return "Ahora";
  }

  if (elapsedSeconds < 60) {
    return `Hace ${elapsedSeconds} s`;
  }

  return `Hace ${Math.floor(elapsedSeconds / 60)} min`;
}

function ConnectionState({ connected, label }) {
  return (
    <div className={`connection-state ${connected ? "connected" : "disconnected"}`}>
      <span aria-hidden="true" />
      <div>
        <strong>{label}</strong>
        <small>{connected ? "Disponible" : "Sin conexión"}</small>
      </div>
    </div>
  );
}

function MetadataItem({ label, value, fallback = "No incluido" }) {
  const hasValue = value !== undefined && value !== null && value !== "";

  return (
    <div className="metadata-item">
      <dt>{label}</dt>
      <dd className={hasValue ? undefined : "is-missing"}>{hasValue ? value : fallback}</dd>
    </div>
  );
}

function Reading({ detail, label, unit, value }) {
  const hasValue = value !== null;

  return (
    <div className={hasValue ? "compact-reading" : "compact-reading is-empty"}>
      <span>{label}</span>
      {hasValue ? (
        <strong>{value}<small>{unit}</small></strong>
      ) : (
        <strong className="empty-reading-label">Pendiente</strong>
      )}
      <p>{detail}</p>
    </div>
  );
}

export function StatusPanel({
  connection,
  children,
  referenceProfile = false,
  sourceLabel = null,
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
  const peakCount = Number.isFinite(pulseEstimate?.peakCount)
    ? pulseEstimate.peakCount
    : 0;
  const intervalsUsed = Number.isFinite(pulseEstimate?.intervalsUsed)
    ? pulseEstimate.intervalsUsed
    : 0;
  const hasRecentRange = Number.isFinite(monitorStats?.spread);
  const contextSample = lastSample || (isReplay ? replayState.previewSample : null);
  const replayHasField = (field) => replayState.recognizedFields?.includes(field);
  const technicalError = !isReplay && connection.websocketConnected
    ? connection.error || connection.lastMqttError
    : null;
  const analysisState = deriveAnalysisDisplay({
    pulseBpm: staleEstimate ? null : pulseEstimate?.pulseBpm,
    peakCount,
    bufferCount: monitorStats.bufferCount
  });
  const emptyContext = deriveEmptyContextDisplay({
    dataSourceMode,
    fileName: replayState.fileName,
    replayStatus: replayState.status
  });
  const contextSessionId = !isReplay || replayHasField("session_id")
    ? contextSample?.session_id
    : null;
  const contextTitle = contextSessionId || emptyContext.title;
  const contextItems = [
    {
      label: "Dispositivo",
      value: !isReplay || replayHasField("device_id") ? contextSample?.device_id : null
    },
    {
      label: "Sujeto",
      value: !isReplay || replayHasField("subject_id") ? contextSample?.subject_id : null
    },
    {
      label: "Protocolo",
      value: !isReplay || replayHasField("protocol") ? contextSample?.protocol : null
    },
    {
      label: "Objetivo de adquisición",
      value: !isReplay || replayHasField("acquisition_sampling_rate_hz")
        ? Number.isFinite(contextSample?.acquisition_sampling_rate_hz)
          ? `${contextSample.acquisition_sampling_rate_hz} Hz`
          : Number.isFinite(monitorStats.acquisitionSamplingRateHz)
            ? `${monitorStats.acquisitionSamplingRateHz} Hz`
            : null
        : null
    },
    {
      label: "Publicación",
      value: !isReplay || replayHasField("publish_interval_ms")
        ? Number.isFinite(contextSample?.publish_interval_ms)
          ? `${contextSample.publish_interval_ms} ms`
          : Number.isFinite(monitorStats.publishIntervalMs)
            ? `${monitorStats.publishIntervalMs} ms`
            : null
        : null
    },
    {
      label: isReplay ? "Última muestra reproducida" : "Última recepción",
      value: lastSample
        ? formatRelativeTime(monitorStats.lastReceivedAt, now, isReplay)
        : null
    }
  ].filter((item) => item.value !== undefined && item.value !== null && item.value !== "");
  const pulseHeading = hasEstimate
    ? "Estimación calculada"
    : hasSamples
      ? insufficientQuality ? "Sin estimación" : "Buscando intervalos aceptables"
      : isReplay && replayState.loadedCount > 0
        ? "Análisis pendiente"
        : "Esperando señal";
  const pulseDetail = hasEstimate
    ? `Basado en ${intervalsUsed} ${intervalsUsed === 1 ? "intervalo R-R aceptado" : "intervalos R-R aceptados"} por el algoritmo.`
    : hasSamples
      ? staleEstimate ? "No hay recepción reciente; la estimación anterior ha caducado."
        : insufficientQuality ? pulseEstimate.quality.reason
        : "Se requieren al menos tres intervalos R-R consecutivos aceptables en señal continua."
      : isReplay && replayState.loadedCount > 0
        ? "Inicia la reproducción para analizar los intervalos R-R."
        : "El cálculo comenzará cuando lleguen muestras al visor.";
  const technicalSummary = isReplay
    ? "Replay local"
    : connection.websocketConnected
      ? "Conexión disponible"
      : "Revisar conexión";

  return (
    <aside className="metrics-panel" aria-label="Análisis y contexto de la señal">
      {children}
      {referenceProfile ? <section className="session-context">
        <span className="section-eyebrow">Referencia · MLII</span>
        <h2>{sourceLabel || "Referencia MIT-BIH"}</h2>
        <p className="method-caveat">Amplitud en mV · 360 Hz · reloj propio del registro. La referencia anotada se muestra separada de cualquier resultado.</p>
        <p className="method-caveat">Pulso y marcadores R?: no aplicables. El estimador experimental ADC no está validado para este perfil.</p>
      </section> : <>
      {technicalError && (
        <section className="metrics-alert" role="alert" aria-labelledby="technical-alert-title">
          <span className="section-eyebrow">Incidencia técnica</span>
          <h2 id="technical-alert-title">Revisa la conexión de adquisición</h2>
          <p>{technicalError}</p>
        </section>
      )}

      <section className={`pulse-metric ${hasEstimate ? "has-reading" : "is-empty"}`} aria-labelledby="pulse-title">
        <div className="metric-section-heading">
          <div>
            <span className="section-eyebrow">Frecuencia estimada</span>
            <h2 id="pulse-title">Pulso</h2>
          </div>
          <span className="experimental-tag">ALGORITMO EN PRUEBAS</span>
        </div>
        {hasEstimate ? (
          <div className="large-reading">
            <strong>{pulseValue}</strong>
            <span>bpm</span>
          </div>
        ) : (
          <div className="large-reading is-empty" aria-label="Sin estimación de pulso">
            <strong>{hasSamples && insufficientQuality ? "Sin estimación" : "Pendiente"}</strong>
          </div>
        )}
        <div className="reading-explanation">
          <strong>{pulseHeading}</strong>
          <p>{pulseDetail}</p>
        </div>
      </section>

      <section className="paired-metrics" aria-label="Intervalo R-R y valor ADC">
        <Reading
          detail={rrValue !== null ? "Aceptado por el algoritmo" : "Sin intervalo aceptado"}
          label="Último R-R"
          unit=" ms"
          value={rrValue}
        />
        <Reading
          detail={currentValue !== null ? "Valor crudo sin calibrar" : "Sin muestra en el visor"}
          label="ADC actual"
          unit=" ADC"
          value={currentValue}
        />
      </section>

      <section className="estimation-detail" aria-labelledby="estimate-detail-title">
        <div className="metric-section-heading">
          <h2 id="estimate-detail-title">Picos e intervalos</h2>
          <span className={`analysis-pill ${analysisState.tone}`}>{analysisState.label}</span>
        </div>
        {hasSamples ? (
          <dl className="analysis-metrics">
            <div>
              <dt>Candidatos de pico</dt>
              <dd>{peakCount}</dd>
            </div>
            <div>
              <dt>Intervalos aceptados</dt>
              <dd>{intervalsUsed}</dd>
            </div>
            <div>
              <dt>Rango ADC reciente</dt>
              <dd>{hasRecentRange ? `${Math.round(monitorStats.spread)} niveles` : "Calculando"}</dd>
            </div>
          </dl>
        ) : (
          <div className="analysis-placeholder">
            <strong>Sin señal que analizar</strong>
            <p>{isReplay && replayState.loadedCount > 0 ? "Reproduce la captura para mostrar los indicadores." : "Los indicadores aparecerán con las primeras muestras."}</p>
          </div>
        )}
        <p className="method-caveat">
          Marcadores orientativos sobre ADC crudo; no equivalen a una detección QRS clínica.
        </p>
      </section>

      <section className="session-context" aria-labelledby="session-context-title">
        <div className="metric-section-heading">
          <div>
            <span className="section-eyebrow">Contexto de adquisición</span>
            <h2 id="session-context-title">{contextTitle}</h2>
          </div>
        </div>
        {contextItems.length > 0 ? (
          <dl className="metadata-grid">
            {contextItems.map((item) => (
              <MetadataItem key={item.label} label={item.label} value={item.value} />
            ))}
          </dl>
        ) : (
          <div className="context-placeholder" role="status">
            <strong>{contextSample ? "Metadatos de contexto no incluidos" : emptyContext.heading}</strong>
            <p>{contextSample
              ? isReplay
                ? "El CSV contiene señal, pero no identifica dispositivo, sujeto, sesión ni protocolo."
                : "La muestra no identifica dispositivo, sujeto, sesión ni protocolo."
              : emptyContext.detail}</p>
          </div>
        )}
      </section>

      <details className="inline-technical">
        <summary>
          <span>{isReplay ? "Detalles del replay" : "Estado técnico"}</span>
          <small>{technicalSummary}</small>
        </summary>
        {isReplay ? (
          <p className="replay-local-note">
            La captura se reproduce en este navegador; MQTT y WebSocket no intervienen.
          </p>
        ) : (
          <div className="connection-state-list">
            <ConnectionState connected={connection.websocketConnected} label="WebSocket" />
            <ConnectionState connected={connection.mqttConnected} label="MQTT" />
          </div>
        )}
        <dl className="technical-inline-grid">
          <MetadataItem label={isReplay ? "En visor" : "Buffer"} value={`${monitorStats.bufferCount} muestras`} />
          <MetadataItem label={isReplay ? "Reproducidas" : "Recibidas"} value={monitorStats.receivedCount} />
          <MetadataItem label="Retiradas del visor" value={monitorStats.droppedCount} />
          <MetadataItem label="Frecuencia recibida reciente" value={Number.isFinite(monitorStats.effectiveSamplingRateHz)
            ? `${monitorStats.effectiveSamplingRateHz.toFixed(1)} Hz` : null} />
          <MetadataItem label="Discontinuidades recientes" value={monitorStats.gapCount} />
          <MetadataItem label="Mayor dt reciente" value={Number.isFinite(monitorStats.maxGapMs)
            ? `${monitorStats.maxGapMs} ms` : null} />
          <MetadataItem label="Overflow acumulado dispositivo" value={monitorStats.deviceDroppedSamples} />
          <MetadataItem label="Mayor dt dispositivo" value={Number.isFinite(lastSample?.max_sample_gap_ms)
            ? `${lastSample.max_sample_gap_ms} ms` : null} />
          <MetadataItem label="Máximo envío local dispositivo" value={Number.isFinite(lastSample?.max_publish_duration_ms)
            ? `${lastSample.max_publish_duration_ms} ms` : null} />
          <MetadataItem
            label={isReplay ? "Posición" : "Muestra actual"}
            value={Number.isFinite(lastSample?.sample_index) ? lastSample.sample_index : null}
          />
        </dl>
      </details>
      </>}
    </aside>
  );
}
